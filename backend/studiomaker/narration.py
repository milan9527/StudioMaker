"""Voice-over for a whole video.

Languages with a Qwen3-TTS voice are spoken on a GPU, all lines in one go so that the voice stays the same. Anything
else, or a failure there, uses Amazon Polly.
"""
import logging
import subprocess
import threading
from concurrent.futures import Future
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from . import catalog, compose, config, gpu, tts
from .store import RenderSettings
from .storyboard import Storyboard

log = logging.getLogger("narration")
_s3 = boto3.client("s3", region_name=config.AWS_REGION)
LANGUAGES = {"zh": "Chinese"}
START_TIMEOUT = 600      # an ordinary video should not wait longer for a GPU before Polly takes over


def choose_voice(sb: Storyboard, voice: str) -> dict | None:
    """The catalog entry to use: the user's choice, else the storyboard's, else the first of its language and gender."""
    language = "zh-CN" if sb.language.lower().startswith("zh") else sb.language
    chosen, cast = catalog.find_voice(voice), catalog.find_voice(sb.voice)
    if chosen or (cast and cast["language"] == language):
        return chosen or cast
    voices = [v for v in catalog.VOICES if v["language"] == language]
    return next((v for v in voices if v["gender"] == sb.voice_gender), voices[0] if voices else None)


class Narration:
    """Speaks the given shots in the background; line(index) waits for one of them."""

    def __init__(self, job_id: str, sb: Storyboard, settings: RenderSettings, indexes: list[int], work: Path):
        self.job_id, self.sb, self.settings, self.work = job_id, sb, settings, work
        self.voice = choose_voice(sb, settings.voice)
        self._done: Future = Future()
        lines = {i: sb.shots[i].narration.strip() for i in indexes if settings.narration and sb.shots[i].narration.strip()}
        if lines and self.voice and self.voice.get("engine") == "qwen":
            threading.Thread(target=self._prepare, args=(lines,), daemon=True).start()
        else:
            self._done.set_result({})

    def line(self, index: int) -> Path:
        path = self._done.result().get(index)
        if path:
            return path
        voice = self.settings.voice
        if self.voice and self.voice.get("engine") == "qwen":
            voice = "auto"      # Polly does not know this speaker
        return tts.synthesize(self.sb.shots[index].narration, self.sb.language, self.sb.voice_gender,
                              self.work / f"shot_{index}.mp3", voice=voice, rate=self.settings.speech_rate)

    def _key(self, index: int) -> str:
        return f"work/{self.job_id}/narration_{index}.wav"

    def _prepare(self, lines: dict[int, str]) -> None:
        paths: dict[int, Path] = {}
        try:
            for index in lines:      # spoken in an earlier run of this job
                path = self.work / f"shot_{index}.wav"
                try:
                    _s3.download_file(config.MEDIA_BUCKET, self._key(index), str(path))
                    paths[index] = path
                except ClientError:
                    pass
            missing = [i for i in lines if i not in paths]
            if missing:
                paths |= self._speak(missing, lines)
        except Exception:
            log.exception("GPU narration failed; using Amazon Polly")
            paths = {}           # one voice for the whole video
        self._done.set_result(paths)

    def _speak(self, indexes: list[int], lines: dict[int, str]) -> dict[int, Path]:
        session = gpu.Session(config.TTS_POOLS, f"{self.job_id}-voice", f"work/{self.job_id}/voice", START_TIMEOUT)
        try:
            state = session.run(lines=[{
                "text": spoken(lines[i]), "voice": self.voice["id"], "language": LANGUAGES[self.voice["language"][:2]]}
                for i in indexes])
        finally:
            session.close()
        paths = {}
        for index, file in zip(indexes, state["files"], strict=True):
            raw, path = self.work / f"shot_{index}.raw.wav", self.work / f"shot_{index}.wav"
            _s3.download_file(config.MEDIA_BUCKET, file["key"], str(raw))
            master(raw, path, self.settings.speech_rate)
            _s3.upload_file(str(path), config.MEDIA_BUCKET, self._key(index))
            paths[index] = path
        return paths


def spoken(text: str) -> str:
    """Write characters that speech models tend to skip the way they are said."""
    return text.replace("〇", "零")


def master(source: Path, target: Path, rate: int = 100) -> None:
    """Apply the speech rate without changing pitch, and bring every line to the same loudness."""
    result = subprocess.run([compose.FFMPEG, "-hide_banner", "-y", "-i", str(source), "-af",
                             f"atempo={rate / 100:.2f},loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", str(target)],
                            capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr[-500:])
