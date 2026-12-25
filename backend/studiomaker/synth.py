"""Sound made from arithmetic: tones, shaped noise, effects, ambience and instruments. No samples, so nothing to license.

Everything is a float32 array at RATE. Effects and notes are mono, ambience and reverb are stereo (n, 2).
"""
import functools

import numpy as np

RATE = 48000


# ---------------------------------------------------------------- building blocks
def _samples(seconds: float) -> int:
    return max(1, int(seconds * RATE))


def _time(seconds: float) -> np.ndarray:
    return np.arange(_samples(seconds)) / RATE


def _rng(seed: int) -> np.random.Generator:
    return np.random.default_rng(seed)


def tone(frequency, seconds: float) -> np.ndarray:
    """A sine wave; frequency is a number or one value per sample."""
    n = _samples(seconds)
    return np.sin(2 * np.pi * np.cumsum(np.broadcast_to(frequency, n)) / RATE)


def decay(seconds: float, half: float, attack: float = 0.003) -> np.ndarray:
    """An envelope that rises within attack seconds and then halves every half seconds."""
    t = _time(seconds)
    shape = np.minimum(1, t / attack) * 0.5 ** (np.maximum(0, t - attack) / half)
    return shape * np.minimum(1, (seconds - t) / 0.01)      # end at zero


def glide(start: float, end: float, seconds: float, bend: float = 1.0) -> np.ndarray:
    """Frequencies moving from start to end; bend > 1 moves late, < 1 moves early."""
    return start * (end / start) ** (np.linspace(0, 1, _samples(seconds)) ** bend)


def noise(seconds: float, low: float, high: float, seed: int = 0, tilt: float = 0.0, channels: int = 1) -> np.ndarray:
    """Noise between two frequencies, falling tilt dB per octave above low. Scaled to an RMS of 0.2."""
    n = _samples(seconds)
    size = 2 ** int(np.ceil(np.log2(n)))
    f = np.maximum(np.fft.rfftfreq(size, 1 / RATE), 1)
    gain = 1 / np.sqrt(1 + (low / f) ** 6) / np.sqrt(1 + (f / high) ** 6)
    gain *= 10 ** (-tilt * np.log2(np.maximum(f, low) / low) / 20)
    white = _rng(seed).standard_normal((channels, size))
    out = np.fft.irfft(np.fft.rfft(white) * gain, size)[:, :n]
    out *= 0.2 / max(1e-9, np.sqrt((out ** 2).mean()))
    return out[0] if channels == 1 else out.T


def swept_noise(seconds: float, center, octaves: float = 1.0, seed: int = 0) -> np.ndarray:
    """Noise in a band around a moving frequency (one value per sample), such as a whoosh or a gust."""
    n, size, hop = _samples(seconds), 1024, 256
    center = np.broadcast_to(center, n)
    white = _rng(seed).standard_normal(n + size)
    f, window = np.maximum(np.fft.rfftfreq(size, 1 / RATE), 1), np.hanning(size)
    out = np.zeros(n + size)
    for start in range(0, n, hop):
        band = np.exp(-0.5 * (np.log2(f / center[start]) / octaves) ** 2)
        out[start:start + size] += np.fft.irfft(np.fft.rfft(white[start:start + size] * window) * band) * window
    out = out[size // 2:size // 2 + n]
    return out * 0.2 / max(1e-9, np.sqrt((out ** 2).mean()))


def place(target: np.ndarray, sound: np.ndarray, at: float, gain: float = 1.0) -> None:
    """Add a sound into target, starting at a time in seconds; what does not fit is dropped."""
    start = int(at * RATE)
    if start < 0:
        sound, start = sound[-start:], 0
    n = min(len(sound), len(target) - start)
    if n > 0:
        target[start:start + n] += sound[:n] * gain


def layers(seconds: float, *parts: tuple[float, np.ndarray]) -> np.ndarray:
    out = np.zeros(_samples(seconds))
    for at, sound in parts:
        place(out, sound, at)
    return out


@functools.lru_cache(8)
def _room(seconds: float, brightness: float) -> np.ndarray:
    t = _time(seconds)
    tail = noise(seconds, 150, brightness, seed=5, channels=2) * (10 ** (-3 * t / seconds))[:, None]
    tail *= np.minimum(1, t / 0.012)[:, None]
    return tail / np.sqrt((tail ** 2).sum(0))


def reverb(sound: np.ndarray, seconds: float = 1.8, wet: float = 0.25, brightness: float = 5000) -> np.ndarray:
    """Place a sound in a room. The result is stereo and as long as the input."""
    dry = sound if sound.ndim == 2 else np.repeat(sound[:, None], 2, axis=1)
    tail = _room(seconds, brightness)
    size = 2 ** int(np.ceil(np.log2(len(dry) + len(tail))))
    wash = np.fft.irfft(np.fft.rfft(dry, size, axis=0) * np.fft.rfft(tail, size, axis=0), size, axis=0)[:len(dry)]
    return dry * (1 - wet * 0.4) + wash * wet


# ---------------------------------------------------------------- effects
def _whoosh():
    return swept_noise(0.55, glide(350, 3200, 0.55, 0.8), 0.8) * np.sin(np.pi * np.linspace(0, 1, _samples(0.55)) ** 0.7) ** 2


def _swish():
    return swept_noise(0.26, glide(5500, 1600, 0.26), 0.7) * np.sin(np.pi * np.linspace(0, 1, _samples(0.26)) ** 0.5) ** 2


def _riser():
    s = 1.8
    level = np.linspace(0, 1, _samples(s)) ** 2.2 * np.minimum(1, (s - _time(s)) / 0.04)
    return (swept_noise(s, glide(300, 6000, s, 1.4), 0.7, 3) + 0.10 * tone(glide(110, 440, s, 1.6), s)) * level


def _impact():
    return layers(1.6, (0, tone(glide(120, 38, 1.6, 0.25), 1.6) * decay(1.6, 0.18)), (0, 1.4 * noise(0.5, 60, 1800, 4, 4) * decay(0.5, 0.05)))


def _thud():
    return layers(0.5, (0, tone(glide(140, 55, 0.5, 0.3), 0.5) * decay(0.5, 0.05)), (0, 1.6 * noise(0.2, 80, 900, 6, 3) * decay(0.2, 0.025)))


def _pop():
    return tone(glide(320, 950, 0.09, 0.6), 0.09) * decay(0.09, 0.022, 0.002)


def _click():
    return layers(0.06, (0, 2.5 * noise(0.012, 1800, 9000, 1) * decay(0.012, 0.002, 0.0005)), (0, 0.4 * tone(1900, 0.03) * decay(0.03, 0.005, 0.0005)))


def _tick():
    return 0.7 * tone(2600, 0.05) * decay(0.05, 0.007, 0.0005) + noise(0.05, 3000, 10000, 2) * decay(0.05, 0.003, 0.0005)


def _clock():
    out = np.zeros(_samples(4.0))
    for i in range(4):
        body = tone(2100 if i % 2 else 2500, 0.08) * decay(0.08, 0.01, 0.0005) + 1.5 * noise(0.08, 1500, 8000, i) * decay(0.08, 0.004, 0.0005)
        place(out, body, i)
    return out


def _bell(pitch: float, seconds: float, half: float) -> np.ndarray:
    return sum(a * tone(pitch * r, seconds) * decay(seconds, half / (1 + i), 0.002)
               for i, (r, a) in enumerate([(1, 1), (2.0, 0.45), (3.01, 0.25), (4.7, 0.12)]))


def _ding():
    return _bell(1318.5, 1.4, 0.22)


def _chime():
    return layers(1.8, *[(i * 0.09, 0.7 * _bell(p, 1.3, 0.2)) for i, p in enumerate((1046.5, 1318.5, 1568, 2093))])


def _success():
    return layers(1.2, (0, _bell(783.99, 0.7, 0.12)), (0.12, _bell(1174.66, 1.0, 0.2)))


def _error():
    square = lambda f, s: np.tanh(4 * tone(f, s)) * np.minimum(1, _time(s) / 0.005) * np.minimum(1, (s - _time(s)) / 0.02)
    return 0.6 * layers(0.5, (0, square(196, 0.16)), (0.2, square(147, 0.28)))


def _notification():
    return layers(0.9, (0, 0.8 * _bell(1760, 0.4, 0.06)), (0.11, _bell(2217.5, 0.7, 0.12)))


def _sparkle():
    r = _rng(8)
    return layers(1.5, *[(t, 0.5 * _bell(p, 0.5, 0.07)) for t, p in zip(np.sort(r.uniform(0, 0.95, 14)), r.uniform(2200, 5200, 14))])


def _coin():
    return layers(0.8, (0, 0.8 * _bell(1975.5, 0.12, 0.05)), (0.07, _bell(2637, 0.7, 0.12)))


def _keys(count: int, gap: float, seed: int) -> np.ndarray:
    r, t, parts = _rng(seed), 0.0, []
    for i in range(count):
        body = 2.2 * r.uniform(0.6, 1) * noise(0.05, r.uniform(700, 1500), r.uniform(4000, 8000), i) * decay(0.05, 0.007, 0.001)
        parts.append((t, body))
        t += gap * r.uniform(0.6, 1.5)
    return layers(t + 0.1, *parts)


def _typing():
    return _keys(11, 0.115, 3)


def _knock():
    hit = lambda i: layers(0.25, (0, tone(glide(260, 170, 0.2, 0.4), 0.2) * decay(0.2, 0.022, 0.001)), (0, 1.8 * noise(0.08, 300, 2600, i) * decay(0.08, 0.01, 0.001)))
    return layers(0.9, (0, hit(1)), (0.2, 0.9 * hit(2)), (0.4, hit(3)))


def _door_open():
    s = 0.9
    creak = np.tanh(3 * tone(glide(170, 330, s, 1.3) * (1 + 0.05 * np.sin(2 * np.pi * 7 * _time(s))), s)) * (0.5 + 0.5 * tone(31, s)) * np.sin(np.pi * np.linspace(0, 1, _samples(s)))
    latch = 2.5 * noise(0.05, 900, 5000, 5) * decay(0.05, 0.008, 0.001)
    return layers(1.1, (0, latch), (0.08, latch), (0.15, 0.22 * creak))


def _door_slam():
    return layers(1.0, (0, 1.3 * _thud()), (0, 2.4 * noise(0.35, 120, 3500, 7, 4) * decay(0.35, 0.035, 0.001)), (0.09, 0.8 * noise(0.1, 1000, 5000, 8) * decay(0.1, 0.015)))


def _footsteps():
    step = lambda i: layers(0.2, (0, 0.8 * tone(glide(130, 70, 0.12, 0.4), 0.12) * decay(0.12, 0.018)), (0, 1.3 * noise(0.12, 400, 3000, i, 3) * decay(0.12, 0.012)))
    return layers(2.2, *[(i * 0.52, (1 if i % 2 else 0.85) * step(i)) for i in range(4)])


def _heartbeat():
    beat = lambda f: tone(glide(f, f * 0.6, 0.25, 0.4), 0.25) * decay(0.25, 0.045, 0.008)
    return layers(2.4, *[(i * 0.8 + d, g * beat(f)) for i in range(3) for d, f, g in ((0, 72, 1), (0.24, 60, 0.75))])


def _phone_ring():
    ring = (tone(480, 0.9) + tone(620, 0.9)) * (0.6 + 0.4 * np.sign(tone(22, 0.9))) * np.minimum(1, _time(0.9) / 0.01) * np.minimum(1, (0.9 - _time(0.9)) / 0.04)
    return layers(2.3, (0, ring), (1.3, ring))


def _phone_buzz():
    buzz = np.tanh(2.5 * tone(155, 0.45)) * (0.7 + 0.3 * tone(24, 0.45)) * np.minimum(1, _time(0.45) / 0.02) * np.minimum(1, (0.45 - _time(0.45)) / 0.03)
    return layers(1.3, (0, buzz), (0.7, buzz))


def _camera():
    snap = lambda i: 2.6 * noise(0.05, 1200, 9000, i) * decay(0.05, 0.007, 0.0005)
    return layers(0.25, (0, snap(1)), (0.085, 0.8 * snap(2)))


def _page():
    return swept_noise(0.45, glide(1800, 5200, 0.45), 1.1, 9) * np.sin(np.pi * np.linspace(0, 1, _samples(0.45)) ** 1.6) ** 1.5


def _glass():
    r = _rng(12)
    shards = [(t, r.uniform(0.2, 0.6) * _bell(p, 0.6, 0.04)) for t, p in zip(0.45 * r.random(26) ** 2, r.uniform(2400, 7600, 26))]
    return layers(1.2, (0, 2.6 * noise(0.3, 2000, 12000, 13) * decay(0.3, 0.025, 0.001)), *shards)


def _slap():
    return layers(0.3, (0, 3 * noise(0.16, 700, 7000, 15, 2) * decay(0.16, 0.014, 0.0008)), (0, 0.6 * tone(glide(300, 120, 0.1), 0.1) * decay(0.1, 0.015)))


def _boing():
    s = 0.75
    return np.tanh(1.6 * tone(glide(170, 420, s, 0.7) * (1 + 0.16 * np.sin(2 * np.pi * glide(15, 9, s) * _time(s)) * np.linspace(1, 0.2, _samples(s))), s)) * decay(s, 0.2, 0.004)


def _fail():
    note = lambda f, s, end=1.0: np.tanh(2 * tone(glide(f, f * end, s, 2) * (1 + 0.012 * np.sin(2 * np.pi * 6 * _time(s))), s)) * np.minimum(1, _time(s) / 0.03) * np.minimum(1, (s - _time(s)) / 0.08)
    return 0.7 * layers(1.9, (0, note(311, 0.3)), (0.34, note(293.7, 0.3)), (0.68, note(277.2, 0.3)), (1.02, note(261.6, 0.85, 0.9)))


def _sting():
    chord = sum(np.tanh(1.5 * tone(f, 2.2)) * decay(2.2, 0.5, 0.004) for f in (73.4, 110, 146.8, 155.6, 220)) * 0.32
    return layers(2.2, (0, chord), (0, _impact()))


def _gong():
    r = _rng(20)
    return 0.5 * sum(a * tone(98 * k * (1 + 0.004 * r.standard_normal()), 4.0) * decay(4.0, 0.9 / k ** 0.35, 0.02 + 0.03 * i)
                     for i, (k, a) in enumerate([(1, 1), (1.52, 0.8), (2.0, 0.6), (2.74, 0.5), (3.6, 0.35), (4.8, 0.25)]))


def _splash():
    r = _rng(21)
    drops = [(t, 0.35 * tone(glide(p, p * 1.7, 0.07), 0.07) * decay(0.07, 0.015)) for t, p in zip(r.uniform(0.15, 0.8, 14), r.uniform(500, 1500, 14))]
    return layers(1.1, (0, 1.8 * noise(0.8, 500, 7000, 22, 2) * decay(0.8, 0.09, 0.02)), *drops)


def _thunder():
    s = 3.6
    rolls = np.interp(_time(s), np.sort(_rng(24).uniform(0, s, 16)), _rng(25).uniform(0.3, 1, 16))
    return layers(s, (0, 2.6 * noise(s, 35, 260, 26, 6) * decay(s, 0.75, 0.05) * rolls), (0.05, 1.2 * noise(0.5, 200, 4000, 27, 5) * decay(0.5, 0.06)))


def _car_horn():
    honk = lambda s: np.tanh(1.8 * (tone(415, s) + tone(523, s))) * np.minimum(1, _time(s) / 0.015) * np.minimum(1, (s - _time(s)) / 0.05)
    return 0.7 * layers(1.0, (0, honk(0.22)), (0.32, honk(0.55)))


def _car_pass():
    s, t = 2.4, np.linspace(-1, 1, _samples(2.4))
    return (swept_noise(s, 700 - 260 * np.tanh(4 * t), 1.3, 30) + 0.25 * np.tanh(3 * tone(88 - 14 * np.tanh(4 * t), s))) * np.exp(-6 * t ** 2)


def _alarm():
    beep = tone(1000, 0.11) * np.minimum(1, _time(0.11) / 0.004) * np.minimum(1, (0.11 - _time(0.11)) / 0.01)
    return layers(1.6, *[(k * 0.8 + i * 0.16, beep) for k in range(2) for i in range(3)])


# id: (what it is, loudness in dB relative to a full-strength effect, maker). Descriptions are read by the models.
EFFECTS = {
    "whoosh": ("large element or camera moves fast; scene transition", -5, _whoosh),
    "swish": ("small quick move, turn, hand wave", -8, _swish),
    "riser": ("1.8 s build-up that peaks at its end, before a reveal", -7, _riser),
    "impact": ("deep hit for a big reveal or title", -2, _impact),
    "thud": ("something heavy lands, a body or bag drops", -5, _thud),
    "pop": ("bubble, card or icon pops up", -9, _pop),
    "click": ("button or mouse click, switch", -10, _click),
    "tick": ("counter step, list item, small mechanical tick", -13, _tick),
    "clock": ("4 s of a ticking clock", -12, _clock),
    "ding": ("single bright bell: idea, correct answer, lift arrives", -10, _ding),
    "chime": ("rising magical chime: logo, wish, discovery", -9, _chime),
    "success": ("two-note success tone", -10, _success),
    "error": ("two low buzzes: wrong, refused", -11, _error),
    "notification": ("phone message arrives", -10, _notification),
    "sparkle": ("glitter, magic, clean shine", -13, _sparkle),
    "coin": ("coin or payment received", -11, _coin),
    "typing": ("1.3 s of keyboard typing", -12, _typing),
    "knock": ("three knocks on a door", -5, _knock),
    "door-open": ("latch and creaking door", -8, _door_open),
    "door-slam": ("door slams shut", -3, _door_slam),
    "footsteps": ("four steps over 2 s", -10, _footsteps),
    "heartbeat": ("three slow heartbeats over 2.4 s, tension", -4, _heartbeat),
    "phone-ring": ("phone rings twice", -11, _phone_ring),
    "phone-buzz": ("phone vibrates twice", -11, _phone_buzz),
    "camera": ("camera shutter", -9, _camera),
    "page": ("paper or page turned", -11, _page),
    "glass": ("glass breaks", -6, _glass),
    "slap": ("slap or clap", -5, _slap),
    "boing": ("comic spring", -9, _boing),
    "fail": ("comic sad trombone, 1.9 s", -10, _fail),
    "sting": ("dramatic chord for a shock or plot twist", -3, _sting),
    "gong": ("deep gong, ceremonial or ancient setting", -5, _gong),
    "splash": ("something falls into water", -7, _splash),
    "thunder": ("rolling thunder, 3.6 s", -3, _thunder),
    "car-horn": ("car horn, two honks", -11, _car_horn),
    "car-pass": ("car drives past, 2.4 s", -8, _car_pass),
    "alarm": ("alarm clock beeps", -12, _alarm),
}


@functools.lru_cache(None)
def effect(name: str) -> np.ndarray:
    """A ready-to-mix stereo effect whose loudest moment is at its catalogued level."""
    _, level, make = EFFECTS[name]
    raw = np.concatenate([make(), np.zeros(_samples(0.5))])
    out = reverb(raw, 0.9, 0.12)
    window = _samples(0.05)      # judge loudness by the loudest 50 ms, as short clicks have high peaks but little power
    power = np.convolve((out ** 2).mean(1), np.ones(window) / window, "same").max()
    out *= 0.25 / np.sqrt(power) * 10 ** (level / 20)
    return (np.tanh(out * 1.1) / 1.1).astype(np.float32)


# ---------------------------------------------------------------- ambience
def _slow(seconds: float, period: float, low: float, high: float, seed: int) -> np.ndarray:
    """A level wandering between low and high, one bend about every period seconds."""
    points = int(seconds / period) + 4
    values = _rng(seed).uniform(low, high, points)
    x = _time(seconds) / period
    i, f = x.astype(int), x % 1
    f = f * f * (3 - 2 * f)
    return values[i] * (1 - f) + values[i + 1] * f


def _sprinkle(seconds: float, per_second: float, seed: int, make) -> np.ndarray:
    """Many small random sounds, spread over time and across the stereo field."""
    r = _rng(seed)
    out = np.zeros((_samples(seconds), 2))
    variants = [make(r) for _ in range(24)]
    for at in r.uniform(0, seconds, int(seconds * per_second)):
        pan = r.uniform(0.15, 0.85)
        place(out, variants[r.integers(24)][:, None] * np.sqrt([1 - pan, pan]), at, r.uniform(0.3, 1))
    return out


def _rain(s, seed):
    drop = lambda r: tone(glide(p := r.uniform(1500, 5000), p * 0.7, 0.02), 0.02) * decay(0.02, 0.004, 0.001) * 0.25
    return noise(s, 500, 9000, seed, 2, 2) * _slow(s, 5, 0.8, 1, seed)[:, None] + _sprinkle(s, 28, seed, drop)


def _storm(s, seed):
    out = 0.8 * _rain(s, seed) + _wind(s, seed + 1) * 0.6
    for i, at in enumerate(np.arange(2.5, s, 13)):
        place(out, reverb(_thunder(), 2.5, 0.5), at + (i % 3), 0.7)
    return out


def _wind(s, seed):
    side = lambda k: swept_noise(s, _slow(s, 2.5, 260, 750, seed + k), 0.7, seed + k) * _slow(s, 3, 0.35, 1, seed + 2)
    return np.stack([side(0), side(1)], 1) + 0.3 * noise(s, 60, 300, seed + 3, 3, 2)


def _ocean(s, seed):
    phase = np.cumsum(_slow(s, 6, 0.09, 0.14, seed)) / RATE
    swell = (0.5 - 0.5 * np.cos(2 * np.pi * phase)) ** 1.8
    return noise(s, 250, 5000, seed, 4, 2) * (0.15 + 1.1 * swell)[:, None] + 0.5 * noise(s, 40, 300, seed + 1, 3, 2)


def _stream(s, seed):
    bubble = lambda r: tone(glide(p := r.uniform(450, 1700), p * r.uniform(1.1, 1.6), 0.06), 0.06) * decay(0.06, 0.013, 0.004) * 0.3
    return 0.5 * noise(s, 500, 5000, seed, 4, 2) + _sprinkle(s, 34, seed, bubble)


def _night(s, seed):
    def cricket(r):
        pitch, pulse = r.uniform(4100, 4900), np.zeros(_samples(0.5))
        for i in range(r.integers(3, 6)):
            place(pulse, tone(pitch, 0.035) * np.hanning(_samples(0.035)), i * 0.052)
        return pulse * 0.12
    return 0.10 * noise(s, 150, 1500, seed, 4, 2) + _sprinkle(s, 3.2, seed, cricket)


def _birds(s, seed):
    def bird(r):
        song, t = np.zeros(_samples(1.1)), 0.0
        base, bend, length = r.uniform(2400, 4600), r.uniform(0.75, 1.4), r.uniform(0.05, 0.13)
        for _ in range(r.integers(2, 7)):
            place(song, tone(glide(base, base * bend, length), length) * np.hanning(_samples(length)), t)
            t += length * r.uniform(1.2, 2)
        return song * 0.12
    return 0.12 * noise(s, 250, 3500, seed, 3, 2) + reverb(_sprinkle(s, 0.9, seed, bird), 1.4, 0.35)


def _city(s, seed):
    out = noise(s, 50, 900, seed, 5, 2) * _slow(s, 4, 0.6, 1, seed)[:, None]
    for i, at in enumerate(np.arange(1.5, s, 5.5)):
        pan = 0.3 if i % 2 else 0.7
        place(out, _car_pass()[:, None] * np.sqrt([1 - pan, pan]), at, 0.35)
    return out


def _room_tone(s, seed):
    return noise(s, 60, 700, seed, 6, 2)


def _office(s, seed):
    hum = sum(a * tone(f, s) for f, a in ((100, 0.02), (200, 0.012), (300, 0.006)))
    key = lambda r: 1.2 * noise(0.04, 900, 6000, int(r.integers(99))) * decay(0.04, 0.006, 0.001) * 0.3
    return noise(s, 90, 1500, seed, 5, 2) + hum[:, None] + 0.5 * _sprinkle(s, 1.6, seed, key)


def _fire(s, seed):
    crack = lambda r: noise(0.03, 1200, 9000, int(r.integers(99))) * decay(0.03, r.uniform(0.002, 0.006), 0.0005) * 2
    return 0.6 * noise(s, 50, 500, seed, 3, 2) * _slow(s, 0.7, 0.6, 1, seed)[:, None] + _sprinkle(s, 11, seed, crack)


def _space(s, seed):
    drone = sum(tone(f, s) * _slow(s, 7, 0.2, 1, seed + i) for i, f in enumerate((55, 55.4, 82.5, 110.6, 165.2))) * 0.05
    return drone[:, None] + 0.5 * noise(s, 30, 220, seed, 4, 2) + 0.06 * noise(s, 2000, 6000, seed + 9, 0, 2) * _slow(s, 5, 0, 1, seed + 8)[:, None]


def _underwater(s, seed):
    bubble = lambda r: tone(glide(p := r.uniform(220, 600), p * 1.8, 0.1), 0.1) * decay(0.1, 0.025, 0.008) * 0.3
    return noise(s, 40, 260, seed, 3, 2) * _slow(s, 3, 0.6, 1, seed)[:, None] + _sprinkle(s, 1.6, seed, bubble)


def _train(s, seed):
    out = noise(s, 45, 700, seed, 4, 2)
    joint = 1.2 * noise(0.12, 120, 1600, 41, 3) * decay(0.12, 0.018)
    for at in np.arange(0.3, s, 1.05):
        for offset in (0, 0.14):
            place(out, np.repeat(joint[:, None], 2, 1), at + offset, 0.8)
    return out


AMBIENCE = {
    "rain": ("steady rain", 0, _rain), "storm": ("heavy rain, wind and thunder", 1, _storm),
    "wind": ("wind outdoors, on a height or in a desert", -2, _wind), "ocean": ("waves on a shore", 0, _ocean),
    "stream": ("brook or fountain", -3, _stream), "night": ("crickets at night", -5, _night),
    "birds": ("birdsong by day: park, garden, countryside", -4, _birds), "city": ("distant traffic in a street", -2, _city),
    "room": ("quiet room, corridor, lift", -7, _room_tone), "office": ("office hum and a few keystrokes", -6, _office),
    "fire": ("crackling fire", -3, _fire), "space": ("deep drone: space, laboratory, dream, mystery", -4, _space),
    "underwater": ("under water", -3, _underwater), "train": ("inside a moving train or metro", -2, _train),
}


def ambience(name: str, seconds: float, seed: int = 0) -> np.ndarray:
    """Stereo background of the given length, at an RMS of 0.1 plus its catalogued level."""
    _, level, make = AMBIENCE[name]
    out = make(seconds, seed)
    return (out * 0.1 / max(1e-9, np.sqrt((out ** 2).mean())) * 10 ** (level / 20)).astype(np.float32)
