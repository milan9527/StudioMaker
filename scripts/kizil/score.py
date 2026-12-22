"""Original slow chamber score. Circular mixing preserves tails across the loop."""
import numpy as np
from scipy import signal
from scipy.io.wavfile import write

rate = 44100
beat = 1.125
length = int(160 * beat * rate)
mix = np.zeros((2, length), np.float32)
random = np.random.default_rng(381)


def seconds(duration):
    return np.arange(int(rate * duration)) / rate


def noise(t, low, high):
    band = signal.butter(3, [low, high], fs=rate, btype="band", output="sos")
    x = signal.sosfilt(band, random.standard_normal(len(t)))
    return x / x.std()


def add(start, sound, pan):
    offset = int(start * rate) % length
    for ch, volume in enumerate([1 - pan, 1 + pan]):
        x = np.sqrt(volume) * sound
        count = min(length - offset, len(x))
        mix[ch, offset:offset + count] += x[:count]
        mix[ch, :len(x) - count] += x[count:]


def note(start, key, voice, duration=1, strength=1):
    freq = 146.83 * 2 ** (key / 12)
    t = seconds(6 if voice == 'lute' else duration * beat)
    phase = 2 * np.pi * freq * t
    if voice == "lute":
        x = sum(np.sin(phase * k * (1 + .000065 * k**2)) *
                np.sin(.58 * k) / k * np.exp(-t * (.92 + .42 * k)) for k in range(1, 10))
        x += .09 * noise(t, 850, 3700) * np.exp(-55 * t)
        x *= 1 - np.exp(-240 * t)
        pan = -.36
    elif voice == "reed":
        phase += np.sin(29 * t) * .19 * np.minimum(t, 1) + 2 * np.exp(-12 * t)
        x = .26 * (np.sin(phase) + .21 * np.sin(phase * 2) + .07 * np.sin(phase * 3)
                   + .058 * noise(t, 950, 3100))
        x *= np.sin(np.pi * t / t[-1]) ** .8 * (1 + .045 * np.sin(28 * t))
        pan = .31
    else:
        x = sum(np.sin(phase * k) * np.exp(-t * decay) / k for k, decay in
                [(1, .52), (1.003, .58), (2.68, 1.2), (4.18, 2)])
        x *= .105 * (1 - np.exp(-60 * t))
        pan = .13
    add(start * beat, x * strength, pan)


phrases = [(0, 7, 12, 14, 15, 19), (-5, 2, 10, 12, 14, 17),
           (-2, 5, 10, 14, 17, 22), (0, 7, 10, 12, 15, 19)]
for bar in range(20):
    a, b, c, d, e, f = phrases[bar % 4]
    start = 8 * bar
    if bar in (0, 8, 16):
        note(start, 24, 'bell', 12)
    for j, (at, pitch) in enumerate([(0, a), (.67, b), (2, d), (3.5, c), (4, b), (6, e)]):
        if random.random() > .26 or j == 0:
            note(start + at + random.uniform(-.025, .025), pitch, 'lute',
                 strength=random.uniform(.49, .84) if j else 1)
    if bar % 4 in (1, 2) or bar == 0:
        for at, pitch, hold in [(1, f, 2.6), (3.58, e, .93), (4.48, d, 2.91)]:
            note(start + at, pitch, 'reed', hold)
    t = seconds(12 * beat)
    add(start * beat, (.109 * np.sin(2 * np.pi * 73.415 * t)
                       + .047 * np.sin(2 * np.pi * 110.1 * t)
                       + .013 * noise(t, 110, 550)) * np.sin(np.pi * t / t[-1])**2, 0)

# Diffuse stereo reflections with progressively darker high frequencies.
mono = mix.mean(axis=0)
for ch in range(2):
    t = seconds(3.4)
    ir = noise(t, 110, 4400) * np.exp(-4.9 * t) + noise(t, 120, 1200) * np.exp(-3 * t)
    ir[t < .029] = 0
    ir = ir / np.linalg.norm(ir) * .28
    echo = signal.oaconvolve(mono, ir.astype(np.float32))
    mix[ch] += echo[:length]
    mix[ch, :len(ir)-1] += echo[length:]
write("score.wav", rate, (mix.T * (26400 / np.max(np.abs(mix)))).astype(np.int16))
