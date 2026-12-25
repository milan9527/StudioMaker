"""Music, ambience and sound effects under a finished video, whatever kind of video it is.

The storyboard names the music and each shot's ambience. Effects are timed by whoever builds the shot: the source of a
shot carries comments such as "sound: knock 1.20" (seconds from the start of the shot). Speech always stays on top.
"""
import re
import subprocess
import wave
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import music, synth
from .compose import FFMPEG, ComposeError

RATE = synth.RATE
CUE = re.compile(r"\bsound:\s*([a-z][a-z-]*)\s+(\d+(?:\.\d+)?)")
MAX_CUES = 24            # per shot
CROSSFADE = 1.0
# Levels in dB, added to material at an RMS of -20 dB (music, ambience). Speech is mastered to about -16 LUFS.
MUSIC_UNDER_SPEECH, MUSIC_BETWEEN, MUSIC_ALONE = -15.0, -7.0, 1.0
AMBIENCE_UNDER_SPEECH, AMBIENCE_ALONE = -19.0, -11.0
EFFECTS_UNDER_SPEECH = -4.0
SPEECH = -19.5           # RMS of the speech itself, in dB; quieter recordings (Amazon Polly) are raised to it

EFFECTS_BRIEF = ("Sound effects are added by the editor from cues in your source. For each visible action that should be heard, "
                 "write one comment with the effect and the second at which it starts, counted from the start of the shot: "
                 "{example}. Time it to the exact moment the action happens on screen. Use only what the picture "
                 "calls for, usually 1-6 per shot and never two at once; leave quiet shots quiet. There is music and ambience "
                 "already, so do not cue those. Effects: ")


def effects_brief(example: str) -> str:
    return EFFECTS_BRIEF.format(example=example) + "; ".join(f"{k} ({v[0]})" for k, v in synth.EFFECTS.items()) + "."


def plan_brief() -> str:
    """What the storyboard writer needs to choose music and ambience."""
    return ("Music moods: " + "; ".join(f"{k} ({m.description})" for k, m in music.MOODS.items())
            + ". Ambience: " + "; ".join(f"{k} ({v[0]})" for k, v in synth.AMBIENCE.items()) + ".")


def cues(source: str, duration: float) -> list[tuple[str, float]]:
    """The effect cues in a shot's source that exist and fall inside the shot."""
    found = {(name, float(at)) for name, at in CUE.findall(source) if name in synth.EFFECTS and float(at) < duration - 0.05}
    return sorted(found, key=lambda cue: cue[1])[:MAX_CUES]


@dataclass
class ShotSound:
    duration: float                      # of the finished segment
    ambience: str = ""
    music: str = ""                      # mood, or "" for none
    cues: list[tuple[str, float]] = field(default_factory=list)


def _db(value) -> np.ndarray:
    return 10 ** (np.asarray(value) / 20)


def _read(video: Path) -> np.ndarray:
    result = subprocess.run([FFMPEG, "-v", "error", "-i", str(video), "-vn", "-ac", "2", "-ar", str(RATE), "-f", "f32le", "-"],
                            capture_output=True)
    if result.returncode:
        raise ComposeError(result.stderr.decode(errors="replace")[-500:])
    return np.frombuffer(result.stdout, np.float32).reshape(-1, 2)


def _speaking(speech: np.ndarray, n: int) -> np.ndarray:
    """0-1 per sample: 1 while someone speaks. Opens just before a word and closes slowly after it."""
    hop = RATE // 50
    frames = n // hop + 1
    level = np.zeros(frames)
    mono = (speech ** 2).mean(1)[:frames * hop]
    whole = len(mono) // hop
    level[:whole] = np.sqrt(mono[:whole * hop].reshape(-1, hop).mean(1))
    active = (level > 0.012).astype(float)
    gate, value = np.zeros(frames), 0.0
    for i in range(frames):              # look 0.2 s ahead, hold through short pauses
        target = active[max(0, i - 15):i + 11].max()
        value += (target - value) * (0.25 if target > value else 0.045)
        gate[i] = value
    return np.interp(np.arange(n), np.arange(frames) * hop, gate)


def _runs(values: list[str]) -> list[tuple[str, int, int]]:
    """Group neighbouring equal values: (value, first index, index after the last)."""
    runs: list[tuple[str, int, int]] = []
    for i, value in enumerate(values):
        if runs and runs[-1][0] == value:
            runs[-1] = (value, runs[-1][1], i + 1)
        else:
            runs.append((value, i, i + 1))
    return runs


def _lay(target: np.ndarray, sound: np.ndarray, at: float, fade_in: float, fade_out: float) -> None:
    n, edge = len(sound), np.ones(len(sound))
    for seconds, side in ((fade_in, slice(None)), (fade_out, slice(None, None, -1))):
        k = min(n, int(seconds * RATE))
        if k:
            edge[side][:k] *= np.sin(np.pi / 2 * np.linspace(0, 1, k))
    synth.place(target, sound * edge[:, None], at)


def build(speech: np.ndarray, shots: list[ShotSound], seed: int = 0) -> np.ndarray:
    """The bed to mix under the speech track (as long as the video)."""
    starts = np.concatenate([[0], np.cumsum([s.duration for s in shots])])
    total, n = starts[-1], int(starts[-1] * RATE)
    speaking = _speaking(speech, n)
    silent_film = speaking.max() < 0.5
    tracks = {"music": np.zeros((n, 2)), "ambience": np.zeros((n, 2)), "effects": np.zeros((n, 2))}
    for kind in ("music", "ambience"):
        for i, (name, first, last) in enumerate(_runs([getattr(s, kind) for s in shots])):
            known = music.MOODS if kind == "music" else synth.AMBIENCE
            if name not in known:
                continue
            begin = max(0.0, starts[first] - (CROSSFADE / 2 if first else 0))
            finish = min(total, starts[last] + (CROSSFADE / 2 if last < len(shots) else 0))
            make = music.compose if kind == "music" else synth.ambience
            _lay(tracks[kind], make(name, float(finish - begin), seed + i), begin, CROSSFADE if first else 0.4,
                 CROSSFADE if last < len(shots) else 0.8)
    for start, shot in zip(starts, shots):
        for name, at in shot.cues:
            synth.place(tracks["effects"], synth.effect(name), start + at)
    between = MUSIC_ALONE if silent_film else MUSIC_BETWEEN
    bed = tracks["music"] * _db(between + (MUSIC_UNDER_SPEECH - between) * speaking)[:, None]
    bed += tracks["ambience"] * _db(AMBIENCE_ALONE + (AMBIENCE_UNDER_SPEECH - AMBIENCE_ALONE) * speaking)[:, None]
    bed += tracks["effects"] * _db(EFFECTS_UNDER_SPEECH * speaking)[:, None]
    return bed.astype(np.float32)


def add(video: Path, shots: list[ShotSound], out_path: Path, seed: int = 0) -> Path:
    """Mix the bed into a finished video without touching its picture. Returns the video unchanged if there is nothing to add."""
    if not any(s.cues or s.ambience in synth.AMBIENCE or s.music in music.MOODS for s in shots):
        return video
    speech = _read(video)
    bed = build(speech, shots, seed)
    spoken = speech[np.abs(speech).max(1) > 0.01]
    boost = np.clip(SPEECH - 20 * np.log10(np.sqrt((spoken ** 2).mean())), 0, 9) if len(spoken) > RATE else 0
    track = out_path.with_suffix(".bed.wav")
    with wave.open(str(track), "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(RATE)
        f.writeframes((np.clip(bed, -1, 1) * 32767).astype("<i2").tobytes())
    result = subprocess.run(
        [FFMPEG, "-v", "error", "-y", "-i", str(video), "-i", str(track), "-filter_complex",
         f"[0:a]aresample=48000,aformat=channel_layouts=stereo,volume={boost:.1f}dB[v];"
         "[v][1:a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89:level=0[a]",
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out_path)],
        capture_output=True, text=True)
    track.unlink()
    if result.returncode:
        raise ComposeError(result.stderr[-500:])
    return out_path
