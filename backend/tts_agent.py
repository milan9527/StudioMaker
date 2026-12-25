"""AgentCore HTTP runtime on a GPU instance: speaks a video's narration with Qwen3-TTS.

Each voice is a short recording in voices/ (see voices.json) that the model imitates, so it stays the same person.

Same protocol as render_agent.py: {"op": "start", "id": ..., "lines": [...]} queues a task, {"op": "status", "id": ...}
reports it, and the audio goes to S3 under the caller's prefix.
"""
import io
import json
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

import boto3
import numpy as np
import soundfile
from fastapi import FastAPI
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("tts")
app = FastAPI()
_pool = ThreadPoolExecutor(1)
_tasks: dict[str, dict] = {}
_lock = threading.Lock()
ATTEMPTS = 3
VOICES = Path(__file__).parent / "voices"
# Plausible speaking speed, in characters per second for Chinese/Japanese/Korean and for alphabetic languages.
# Generated speech outside it has usually skipped, repeated or trailed off, so the line is spoken again.
PACE = {True: (2.2, 7.5), False: (7.0, 24.0)}


class Line(BaseModel):
    text: str
    voice: str           # id in voices.json
    language: str        # as the model names it: Chinese, English, ...
    emotion: str = ""    # for voices recorded in several moods
    seed: int = 11       # one seed keeps the voice steady from line to line; another gives a different reading


class Request(BaseModel):
    op: Literal["start", "status"]
    id: str = ""
    lines: list[Line] = []
    bucket: str = ""
    prefix: str = ""


def _load():
    import torch
    from qwen_tts import Qwen3TTSModel

    if not torch.cuda.is_available():
        raise RuntimeError("no GPU available")
    model = Qwen3TTSModel.from_pretrained("/opt/qwen-tts", device_map="cuda:0", dtype=torch.bfloat16,
                                          attn_implementation="sdpa")
    log.info("model ready on %s", torch.cuda.get_device_name(0))
    return model


_model = _pool.submit(_load)      # load while the caller is still sending its request


def _trim(wave: np.ndarray, rate: int) -> np.ndarray:
    """Cut silence at both ends, keeping a short breath."""
    loud = np.flatnonzero(np.abs(wave) > 0.01)
    if not loud.size:
        return wave[:0]
    margin = int(0.08 * rate)
    return wave[max(0, loud[0] - margin):loud[-1] + margin]


def _imitate(model, voice: str, emotion: str):
    """The model's representation of a voice, made from its recording and what is said in it.

    Characters have a recording per emotion, by the same speaker; the model takes over how it is said as well.
    """
    entry = next(v for v in json.loads((VOICES / "voices.json").read_text(encoding="utf-8")) if v["id"] == voice)
    text = entry.get("takes", {}).get(emotion)
    wave, rate = soundfile.read(VOICES / (f"{voice}.{emotion}.flac" if text else f"{voice}.flac"), dtype="float32")
    return model.create_voice_clone_prompt(ref_audio=(wave, rate), ref_text=text or entry["says"])


def _speak(model, prompt, line: Line, seed: int) -> tuple[np.ndarray, int]:
    import torch

    letters = sum(ch.isalnum() for ch in line.text)
    dense = line.language in ("Chinese", "Japanese", "Korean")
    low, high = PACE[dense]
    best = None
    for attempt in range(ATTEMPTS):
        torch.manual_seed(seed + attempt)
        waves, rate = model.generate_voice_clone(text=line.text, language=line.language, voice_clone_prompt=prompt,
                                                 max_new_tokens=2048)
        wave = _trim(np.asarray(waves[0], np.float32), rate)
        pace = letters / max(len(wave) / rate, 0.01)
        miss = max(low - pace, pace - high, 0) / (high - low)
        if best is None or miss < best[0]:
            best = (miss, wave, rate)
        if miss == 0:
            break
        log.warning("implausible pace %.1f chars/s, attempt %d", pace, attempt + 1)
    if best[0] > 0.5:
        raise RuntimeError("the narration could not be spoken correctly")
    return best[1], best[2]


def _run(request: Request) -> None:
    task = _tasks[request.id]
    task["state"] = "running"
    try:
        model, s3 = _model.result(), boto3.client("s3")
        prompts = {part: _imitate(model, *part) for part in {(line.voice, line.emotion) for line in request.lines}}
        for index, line in enumerate(request.lines):
            wave, rate = _speak(model, prompts[line.voice, line.emotion], line, seed=line.seed)
            audio, key = io.BytesIO(), f"{request.prefix}/{index}.wav"
            soundfile.write(audio, wave, rate, format="WAV", subtype="PCM_16")
            s3.put_object(Bucket=request.bucket, Key=key, Body=audio.getvalue(), ContentType="audio/wav")
            task["files"].append({"key": key})
            task["percent"] = int(100 * (index + 1) / len(request.lines))
        task["state"] = "done"
        log.info("spoke %d lines", len(request.lines))
    except Exception as exc:
        log.exception("task %s failed", request.id)
        task.update(error=str(exc)[-800:], state="failed")


@app.get("/ping")
async def ping():
    busy = any(t["state"] in ("queued", "running") for t in list(_tasks.values()))
    return {"status": "HealthyBusy" if busy else "Healthy"}


@app.post("/invocations")
def invoke(request: Request):
    if request.op == "start":
        with _lock:     # a retried start must not run twice
            if request.id not in _tasks:
                _tasks[request.id] = {"state": "queued", "percent": 0, "errors": [], "files": []}
                _pool.submit(_run, request)
    return _tasks.get(request.id, {"state": "unknown"})
