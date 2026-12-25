"""Mouth shapes read from a recording, so that lips move with the voice in any language."""
from pathlib import Path

import numpy as np

RATE, FPS = 16000, 30
_WINDOW = 640            # 40 ms


def shapes(voice: np.ndarray) -> list[list[float]]:
    """[opening, width] of the mouth, each 0-1, for every 1/30 s of a line. voice: mono samples at RATE.

    Loud vowels open the mouth. A strong second formant (ee, eh) spreads the lips, a weak one (oo, oh) rounds them, and
    hissing consonants show almost closed teeth.
    """
    frames = int(np.ceil(len(voice) / RATE * FPS))
    padded = np.concatenate([np.zeros(_WINDOW // 2), voice, np.zeros(_WINDOW)])
    spectra = np.array([np.abs(np.fft.rfft(padded[(at := int(i / FPS * RATE)):at + _WINDOW] * np.hanning(_WINDOW))) ** 2
                        for i in range(frames)]).reshape(frames, -1)
    if not frames:
        return []
    f = np.fft.rfftfreq(_WINDOW, 1 / RATE)
    band = lambda low, high: spectra[:, (f >= low) & (f < high)].sum(1) + 1e-9
    voiced, hiss = band(150, 3500), band(4000, 8000)
    level = 10 * np.log10(voiced)
    peak = np.percentile(level, 92)
    opening = np.clip((level - peak + 24) / 24, 0, 1) ** 1.3
    opening *= 0.62 + 0.38 * np.clip(np.log2(band(550, 1100) / band(180, 450)) / 5 + 0.6, 0, 1)      # "ah" opens wider than "ee"
    width = np.clip(np.log2(band(1800, 3200) / band(650, 1300)) / 8 + 0.72, 0, 1)
    fricative = np.clip(hiss / (voiced + hiss) * 2 - 0.6, 0, 1)
    opening = opening * (1 - fricative) + 0.14 * fricative * (level > peak - 30)
    width = width * (1 - fricative) + 0.75 * fricative
    opening[level < peak - 26] = 0
    smooth = opening.copy()
    for i in range(1, frames):      # lips close a little slower than they open
        smooth[i] = max(opening[i], smooth[i - 1] * 0.45)
    width = np.convolve(np.pad(width, 1, "edge"), (0.25, 0.5, 0.25), "valid")
    smooth[-1] = 0
    return [[round(float(a), 2), round(float(b), 2)] for a, b in zip(smooth, width)]


def lines_for_stage(speech, characters: list[str]) -> dict:
    """What stage.js needs to make the characters talk: their lines, each with its mouth shapes."""
    from . import compose, narration

    if not speech:
        return {"fps": FPS, "lines": []}
    track = narration.read(Path(speech.path), RATE)
    result = []
    for line in speech.lines:
        start, end = (int((t - compose.NARRATION_DELAY) * RATE) for t in (line.start, line.end))
        if line.speaker in characters:
            result.append({"speaker": line.speaker, "start": line.start, "end": line.end, "emotion": line.emotion,
                           "mouth": shapes(track[start:end])})
    return {"fps": FPS, "lines": result}
