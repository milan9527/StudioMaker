"""Everything that is said in a video: a narrator's lines, or the dialogue of a short drama.

Languages with a Qwen3-TTS voice are spoken on a GPU, all lines in one go so that the voices stay the same. Anything
else, or a failure there, uses Amazon Polly; a Mandarin drama fails instead, as Polly has a single Mandarin voice.
"""
import logging
import subprocess
import threading
import wave
from concurrent.futures import Future
from dataclasses import dataclass, field
from pathlib import Path

import boto3
import numpy as np
from botocore.exceptions import BotoCoreError, ClientError

from . import catalog, compose, config, gpu, tts
from .store import RenderSettings
from .storyboard import Storyboard

log = logging.getLogger("narration")
_s3 = boto3.client("s3", region_name=config.AWS_REGION)
LANGUAGES = {"zh": "Chinese"}
START_TIMEOUT = 600      # an ordinary video should not wait longer for a GPU before Polly takes over
LOUDNESS = {"calm": -17, "happy": -15.5, "angry": -14, "sad": -18, "scared": -18.5, "surprised": -15, "tender": -19}
RATE = 48000


@dataclass
class Spoken:
    """One line as it was recorded, in seconds from the start of its shot."""
    text: str
    start: float
    end: float
    speaker: str = ""        # character id in a drama
    emotion: str = "calm"


@dataclass
class Speech:
    """All that is said in a shot. The recording starts at compose.NARRATION_DELAY."""
    path: Path
    lines: list[Spoken] = field(default_factory=list)

    @property
    def end(self) -> float:
        return self.lines[-1].end


@dataclass
class _Line:
    key: str                 # file name, unique within the job
    text: str
    voice: dict | None
    emotion: str = ""
    speaker: str = ""
    pause: float = 0.0


def choose_voice(sb: Storyboard, voice: str) -> dict | None:
    """The catalog entry to use: the user's choice, else the storyboard's, else the first of its language and gender."""
    language = "zh-CN" if sb.language.lower().startswith("zh") else sb.language
    chosen, cast = catalog.find_voice(voice), catalog.find_voice(sb.voice)
    if chosen or (cast and cast["language"] == language):
        return chosen or cast
    voices = [v for v in catalog.VOICES if v["language"] == language and not v.get("role")]
    return next((v for v in voices if v["gender"] == sb.voice_gender), voices[0] if voices else None)


class Narration:
    """Speaks the given shots in the background; speech(index) waits for one of them."""

    def __init__(self, job_id: str, sb: Storyboard, settings: RenderSettings, indexes: list[int], work: Path):
        self.job_id, self.sb, self.settings, self.work = job_id, sb, settings, work
        self.drama = sb.kind == "drama"
        self.lines = {i: self._script(i) for i in indexes}
        self._done: Future = Future()
        generated = [line for lines in self.lines.values() for line in lines if line.voice and line.voice.get("engine") == "qwen"]
        if generated:
            threading.Thread(target=self._prepare, args=(generated,), daemon=True).start()
        else:
            self._done.set_result({})

    def _script(self, index: int) -> list[_Line]:
        shot = self.sb.shots[index]
        if self.drama:
            voices = {c.id: catalog.find_voice(c.voice) for c in self.sb.characters}
            return [_Line(f"dialogue_{index}_{k}", line.text, voices.get(line.speaker), line.emotion, line.speaker, line.pause)
                    for k, line in enumerate(shot.lines)]
        if not self.settings.narration or not shot.narration.strip():
            return []
        return [_Line(f"narration_{index}", shot.narration.strip(), choose_voice(self.sb, self.settings.voice))]

    def speech(self, index: int) -> Speech | None:
        """What is said in a shot, or None if nobody speaks."""
        recorded, spoken_lines, at = self._done.result(), [], 0.0
        clips = []
        for line in self.lines[index]:
            clip = recorded.get(line.key) or self._polly(line)
            at += line.pause
            length = compose.probe_duration(clip)
            start = compose.NARRATION_DELAY + at
            spoken_lines.append(Spoken(line.text, round(start, 3), round(start + length, 3), line.speaker, line.emotion or "calm"))
            clips.append((at, clip))
            at += length
        if not clips:
            return None
        if not self.drama:
            return Speech(clips[0][1], spoken_lines)
        return Speech(_join(clips, at, self.work / f"speech_{index}.wav"), spoken_lines)

    def _polly(self, line: _Line) -> Path:
        voice = "auto" if not line.voice or line.voice.get("engine") == "qwen" else line.voice["id"]
        gender = line.voice["gender"] if self.drama and line.voice else self.sb.voice_gender
        return tts.synthesize(line.text, self.sb.language, gender, self.work / f"{line.key}.mp3", voice=voice,
                              rate=self.settings.speech_rate)

    def _key(self, line: _Line) -> str:
        return f"work/{self.job_id}/{line.key}.wav"

    def _prepare(self, lines: list[_Line]) -> None:
        paths: dict[str, Path] = {}
        try:
            for line in lines:      # spoken in an earlier run of this job
                path = self.work / f"{line.key}.wav"
                try:
                    _s3.download_file(config.MEDIA_BUCKET, self._key(line), str(path))
                    paths[line.key] = path
                except ClientError:
                    pass
            missing = [line for line in lines if line.key not in paths]
            if missing:
                paths |= self._speak(missing)
        except Exception as exc:
            if self.drama:
                log.exception("GPU dialogue failed")
                self._done.set_exception(RuntimeError(f"角色配音失败，请稍后重试（{exc}）"))
                return
            log.exception("GPU narration failed; using Amazon Polly")
            paths = {}           # one voice for the whole video
        self._done.set_result(paths)

    def _speak(self, lines: list[_Line]) -> dict[str, Path]:
        session = gpu.Session(config.TTS_POOLS, f"{self.job_id}-voice", f"work/{self.job_id}/voice",
                              gpu.START_TIMEOUT if self.drama else START_TIMEOUT)
        try:
            state = session.run(lines=[{
                "text": spoken(line.text), "voice": line.voice["id"], "language": LANGUAGES[line.voice["language"][:2]],
                "emotion": line.emotion} for line in lines])
        finally:
            session.close()
        paths = {}
        for line, file in zip(lines, state["files"], strict=True):
            raw, path = self.work / f"{line.key}.raw.wav", self.work / f"{line.key}.wav"
            _s3.download_file(config.MEDIA_BUCKET, file["key"], str(raw))
            master(raw, path, self.settings.speech_rate, LOUDNESS.get(line.emotion, -16))
            _s3.upload_file(str(path), config.MEDIA_BUCKET, self._key(line))
            paths[line.key] = path
        return paths


def spoken(text: str) -> str:
    """Write characters that speech models tend to skip the way they are said."""
    return text.replace("〇", "零")


def master(source: Path, target: Path, rate: int = 100, loudness: float = -16) -> None:
    """Apply the speech rate without changing pitch, and bring the line to its loudness."""
    result = subprocess.run([compose.FFMPEG, "-hide_banner", "-y", "-i", str(source), "-af",
                             f"atempo={rate / 100:.2f},loudnorm=I={loudness}:TP=-1.5:LRA=11", "-ar", str(RATE), str(target)],
                            capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr[-500:])


def read(path: Path, rate: int = RATE) -> np.ndarray:
    """Any audio file as mono samples."""
    result = subprocess.run([compose.FFMPEG, "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"],
                            capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")[-500:])
    return np.frombuffer(result.stdout, np.float32)


def _join(clips: list[tuple[float, Path]], seconds: float, target: Path) -> Path:
    """Put the lines of a dialogue on one track, each at its time."""
    track = np.zeros(int((seconds + 0.05) * RATE), np.float32)
    for at, clip in clips:
        sound, start = read(clip), int(at * RATE)
        n = min(len(sound), len(track) - start)
        track[start:start + n] += sound[:n]
    with wave.open(str(target), "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(RATE)
        f.writeframes((np.clip(track, -1, 1) * 32767).astype("<i2").tobytes())
    return target
