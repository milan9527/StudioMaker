"""Create a stereo air and footfall track, with no external samples."""

import wave

import numpy as np
from film import caves, seconds

rng = np.random.default_rng(384)
rate = 32000
length = seconds * rate
tail = rate
carry = np.zeros((tail, 2))


def filtered(n, width):
    # Smooth the noise into a brush of sound.
    raw = np.cumsum(rng.standard_normal(n + width))
    return (raw[width:] - raw[:-width]) / np.sqrt(width)


with wave.open("ambience.wav", "wb") as out:
    out.setparams((2, 2, rate, 0, "NONE", ""))
    for i, cave in enumerate(caves):
        a = np.zeros((length + tail, 2))
        a[:tail] = carry
        t = np.arange(length + tail) / rate
        wind = np.interp(
            t, np.arange(-1, seconds + 2), rng.uniform(0.45, 1, seconds + 3)
        )
        wind *= np.clip(np.minimum(t, seconds + 1 - t), 0, 1)
        wind *= 0.7 + 0.3 * np.cos(t * 2 * np.pi / seconds)
        air = 0.009 * filtered(len(t), 100) + 0.0025 * filtered(len(t), 14)
        for ch in range(2):
            a[:, ch] += wind * (air + 0.004 * filtered(len(t), 45))
        volume = np.prod(cave["dims"])
        decay = min(0.31, 0.09 + 0.002 * volume)
        times = (
            np.arange(0.52, 5.5, 0.8)
            if cave["model"] != "龛"
            else [0.52, 1.32, 2.12, 3.72]
        )
        for j, when in enumerate(times):
            start = round(rate * (when + rng.uniform(-0.05, 0.05)))
            x = t[:rate]
            impact = filtered(rate, 97) * np.exp(-x * 21) * 0.079
            brush = (0.02 * filtered(rate, 9) + 0.008 * filtered(rate, 2)) * np.exp(
                -abs(x - 0.058) * 23
            )
            echo = filtered(rate, 63) * np.exp(-x / decay) * 0.016
            step = (
                (impact + brush + echo)
                * np.minimum(1, x * 160)
                * rng.uniform(0.68, 1.05)
            )
            step *= np.minimum(1, (1 - x) * 8)
            for lag, gain in [(0, 1), (0.038, 0.22), (0.078, 0.13), (0.157, 0.07)]:
                offset = start + round(rate * lag)
                a[offset : offset + rate] += (
                    step[:, None] * gain * ([0.8, 1] if j % 2 else [1, 0.8])
                )
        carry = a[length:]
        if i == len(caves) - 1:
            a[length - rate : length] *= np.linspace(1, 0, rate)[:, None]
        out.writeframes((np.clip(a[:length], -1, 1) * 32767).astype("<i2").tobytes())
