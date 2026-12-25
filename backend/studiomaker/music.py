"""Background music composed and played by code: a mood sets key, tempo, harmony and instruments, a seed the tune."""
import functools
from dataclasses import dataclass

import numpy as np

from .synth import RATE, _samples, _time, decay, noise, place, reverb, tone, glide

MAJOR, MINOR = (0, 2, 4, 5, 7, 9, 11), (0, 2, 3, 5, 7, 8, 10)
DORIAN, PENTATONIC = (0, 2, 3, 5, 7, 9, 10), (0, 2, 4, 7, 9)


@dataclass(frozen=True)
class Mood:
    name: str
    description: str                      # read by the models
    tempo: int
    key: int                              # MIDI note of the tonic, around middle C
    scale: tuple
    chords: tuple                         # progressions as scale degrees, one chord per bar; the first is the main one
    lead: str                             # instrument of the tune; "" for none
    comp: str                             # instrument of the accompaniment
    pattern: str                          # accompaniment figure, see PATTERNS
    pad: float = 0.5                      # level of the sustained strings
    bass: float = 0.6
    drums: str = ""                       # see DRUMS
    busy: float = 0.5                     # how many notes the tune has, 0-1
    brightness: float = 0.5


MOODS = {
    "warm": Mood("温暖日常", "everyday warmth, family, lifestyle, gentle optimism", 88, 60, MAJOR, ((0, 4, 5, 3), (3, 0, 1, 4)),
                 "piano", "guitar", "arpeggio", 0.4, 0.5, "soft", 0.45),
    "tender": Mood("深情细腻", "intimate, moving, heartfelt confession, healing", 68, 62, MAJOR, ((0, 2, 3, 4), (5, 2, 3, 4)),
                   "piano", "piano", "slow", 0.55, 0.4, "", 0.35, 0.35),
    "romantic": Mood("浪漫甜蜜", "romance, sweetness, wedding", 78, 65, MAJOR, ((0, 5, 3, 4), (3, 4, 2, 5)),
                     "celesta", "piano", "arpeggio", 0.6, 0.45, "", 0.5, 0.5),
    "playful": Mood("轻松俏皮", "comedy, cute, light-hearted, mischief, children", 116, 60, MAJOR, ((0, 3, 0, 4), (5, 1, 4, 0)),
                    "marimba", "pizzicato", "bounce", 0.0, 0.5, "light", 0.7, 0.6),
    "upbeat": Mood("明快活力", "energetic, promotion, youth, sport, travel", 120, 62, MAJOR, ((0, 4, 5, 3), (3, 4, 0, 5)),
                   "celesta", "guitar", "drive", 0.35, 0.7, "pop", 0.55, 0.7),
    "tech": Mood("科技感", "technology, product, data, explanation, business", 104, 57, DORIAN, ((0, 5, 2, 6), (3, 5, 0, 6)),
                 "", "pluck", "pulse", 0.45, 0.6, "electro", 0.4, 0.6),
    "epic": Mood("恢弘史诗", "grand, heroic, history, triumph", 84, 50, MINOR, ((0, 5, 2, 6), (0, 3, 5, 6)),
                 "horn", "strings", "march", 0.9, 0.8, "taiko", 0.35, 0.6),
    "chinese": Mood("国风", "ancient China, tea, ink painting, costume story", 72, 62, PENTATONIC, ((0, 3, 4, 0), (4, 3, 0, 0)),
                    "zither", "zither", "slow", 0.4, 0.35, "", 0.6, 0.55),
    "sad": Mood("悲伤", "grief, parting, regret, loneliness", 60, 57, MINOR, ((0, 5, 2, 6), (0, 3, 5, 4)),
                "piano", "piano", "slow", 0.65, 0.4, "", 0.3, 0.3),
    "tense": Mood("紧张悬疑", "suspense, danger, conflict, investigation, countdown", 96, 50, MINOR, ((0, 0, 5, 5), (0, 0, 3, 4)),
                  "", "strings", "ostinato", 0.45, 0.8, "pulse", 0.2, 0.4),
    "mysterious": Mood("神秘空灵", "mystery, dream, space, wonder, the unknown", 66, 57, DORIAN, ((0, 3, 0, 6), (5, 3, 0, 0)),
                       "celesta", "bell", "sparse", 0.8, 0.45, "", 0.3, 0.45),
    "calm": Mood("宁静氛围", "calm, meditation, nature, night, sleep", 60, 60, MAJOR, ((0, 3, 0, 3), (5, 3, 0, 4)),
                 "", "piano", "sparse", 0.9, 0.35, "", 0.2, 0.3),
}

# Accompaniment figures for a 4-beat bar: (beat, chord note index, strength). Index 3 and up is the chord an octave higher.
PATTERNS = {
    "arpeggio": [(i / 2, n, v) for i, (n, v) in enumerate(zip((0, 1, 2, 3, 4, 3, 2, 1), (1, .6, .7, .65, .85, .6, .7, .6)))],
    "slow": [(0, 0, 1), (1, 1, .6), (2, 2, .75), (3, 3, .6)],
    "sparse": [(0, 0, .9), (1.5, 2, .6), (3, 4, .5)],
    "bounce": [(0, 0, 1), (1, 1, .6), (1, 2, .6), (2, 0, .85), (3, 1, .6), (3, 2, .6), (3.5, 3, .5)],
    "drive": [(i / 2, n, 1 if i % 4 == 0 else .6) for i in range(8) for n in ((0, 1, 2) if i in (0, 3, 6) else (1, 2))],
    "pulse": [(i / 4, (0, 2, 3, 1, 4, 2, 3, 2)[i % 8], .9 if i % 4 == 0 else .5) for i in range(16)],
    "march": [(0, 0, 1), (0, 2, .9), (1.5, 0, .6), (2, 0, .9), (2, 1, .8), (3, 2, .7), (3.5, 0, .6)],
    "ostinato": [(i / 2, (0, 0, 1, 0, 2, 0, 1, 0)[i], 1 if i % 4 == 0 else .6) for i in range(8)],
}

# Drum figures: (beat, drum, strength)
DRUMS = {
    "soft": [(0, "kick", .5), (2, "kick", .4), *[(i + .5, "shaker", .4) for i in range(4)]],
    "light": [(0, "kick", .5), (1, "wood", .5), (2, "kick", .45), (3, "wood", .5), (3.5, "wood", .3)],
    "pop": [(0, "kick", .9), (1, "clap", .6), (2, "kick", .8), (2.5, "kick", .5), (3, "clap", .6), *[(i / 2, "shaker", .45) for i in range(8)]],
    "electro": [(0, "kick", .8), (1.5, "kick", .5), (2, "kick", .7), (1, "tick", .5), (3, "tick", .5), *[(i / 2 + .25, "shaker", .25) for i in range(8)]],
    "taiko": [(0, "taiko", 1), (1.5, "taiko", .5), (2, "taiko", .8), (3, "taiko", .55), (3.5, "taiko", .6)],
    "pulse": [(0, "kick", .7), (.35, "kick", .45), (2, "kick", .7), (2.35, "kick", .45)],
}

# Rhythms of a two-bar phrase in beats, from calm to busy
RHYTHMS = ([(0, 3), (4, 3)], [(0, 2), (2, 2), (4, 4)], [(0, 1.5), (1.5, .5), (2, 2), (4, 3)], [(0, 1), (1, 1), (2, 2), (4, 1), (5, 1), (6, 2)],
           [(0, 1), (1, .5), (1.5, .5), (2, 1), (3, 1), (4, 1.5), (5.5, .5), (6, 2)])


def _hz(note: int) -> float:
    return 440 * 2 ** ((note - 69) / 12)


def _partials(f: float, seconds: float, amounts, half: float, stretch: float = 0.0, damp: float = 0.35, attack: float = 0.003):
    """Harmonics that ring down, the higher ones sooner."""
    out = np.zeros(_samples(seconds))
    for i, amount in enumerate(amounts):
        k = i + 1
        p = f * k * np.sqrt(1 + stretch * k * k)
        if p > 11000 or amount < 0.002:
            continue
        out += amount * tone(p, seconds) * decay(seconds, half / (1 + damp * i), attack)
    return out


def _release(sound: np.ndarray, held: float, seconds: float) -> np.ndarray:
    t = np.arange(len(sound)) / RATE
    return sound * 0.5 ** (np.maximum(0, t - held) / seconds)


@functools.lru_cache(1024)
def _note(instrument: str, pitch: int, held: float, soft: bool) -> np.ndarray:
    f = _hz(pitch)
    if instrument == "piano":
        s = min(held + 0.7, 5)
        tones = [np.exp(-k * (0.42 if soft else 0.26)) / (k + 1) ** 0.4 for k in range(12)]
        half = 1.1 * (262 / f) ** 0.45
        out = _partials(f, s, tones, half, 0.0004) + 0.5 * _partials(f * 1.0007, s, tones, half * 1.6, 0.0004)
        place(out, 0.35 * noise(0.03, 200, 2500, pitch) * decay(0.03, 0.005), 0)
        return _release(out, held, 0.09) * 0.8
    if instrument in ("guitar", "pluck", "zither", "pizzicato"):
        point, half, s = {"guitar": (0.18, 0.5, held + 0.6), "pluck": (0.3, 0.13, 0.7), "zither": (0.12, 0.6, held + 1.2),
                          "pizzicato": (0.25, 0.07, 0.45)}[instrument]
        tones = [abs(np.sin(np.pi * k * point)) / k ** (1.25 if soft else 1.05) for k in range(1, 15)]
        out = _partials(f, min(s, 4), tones, half * (262 / f) ** 0.4, 0.00008, 0.3, 0.002)
        if instrument == "zither":       # a small bend into the note
            out = _partials(1, min(s, 4), [0], 1) + sum(
                a * tone(f * k * (1 + 0.012 * np.exp(-_time(min(s, 4)) / 0.03)), min(s, 4)) * decay(min(s, 4), half * (262 / f) ** 0.4 / (1 + 0.3 * k), 0.002)
                for k, a in enumerate(tones, 1) if f * k < 11000)
        return out * 0.75
    if instrument in ("celesta", "bell"):
        s = 2.2
        return sum(a * tone(f * r, s) * decay(s, h, 0.002) for r, a, h in ((1, .8, .45), (2, .22, .3), (4.02, .16, .12), (6.8, .05, .05)) if f * r < 12000)
    if instrument == "marimba":
        return sum(a * tone(f * r, 0.8) * decay(0.8, h, 0.002) for r, a, h in ((1, .9, .11), (3.95, .25, .035), (9.4, .08, .012)) if f * r < 12000)
    if instrument in ("strings", "horn"):
        s = held + 0.35
        t = _time(s)
        wobble = 1 + 0.0035 * np.sin(2 * np.pi * 5.3 * t) * np.minimum(1, t / 0.5)
        cut = (2600 if soft else 4200) if instrument == "strings" else 1700
        out = sum(sum(tone(f * k * d * wobble, s) for d in ((0.998, 1.002) if instrument == "strings" else (1,))) / k / (1 + (f * k / cut) ** 2)
                  for k in range(1, 12) if f * k < 9000)
        return out * np.minimum(1, t / 0.07) * np.minimum(1, (s - t) / 0.3) * (0.35 if instrument == "strings" else 0.6)
    raise ValueError(instrument)


@functools.lru_cache(256)
def _pad(pitch: int, seconds: float, bright: float) -> np.ndarray:
    """One sustained string-section note, stereo, fading in and out so that chords overlap."""
    f, t = _hz(pitch), _time(seconds)
    out = np.zeros((len(t), 2))
    for i, (detune, pan) in enumerate(((0.9965, 0.2), (1, 0.5), (1.0035, 0.8))):
        wobble = 1 + 0.0018 * np.sin(2 * np.pi * (4.6 + 0.4 * i) * t + i)
        voice = sum(tone(f * k * detune * wobble, seconds) / k / (1 + (f * k / (500 + 1300 * bright)) ** 2) for k in range(1, 9) if f * k < 6000)
        out += voice[:, None] * np.sqrt([1 - pan, pan])
    edge = min(0.9, seconds / 3)
    return out * (np.sin(np.pi / 2 * np.minimum(1, t / edge)) * np.sin(np.pi / 2 * np.minimum(1, (seconds - t) / edge)))[:, None] * 0.22


@functools.lru_cache(16)
def _drum(name: str) -> np.ndarray:
    if name == "kick":
        return tone(glide(115, 45, 0.3, 0.25), 0.3) * decay(0.3, 0.06)
    if name == "taiko":
        return tone(glide(105, 62, 1.1, 0.2), 1.1) * decay(1.1, 0.13) + 1.2 * noise(1.1, 80, 900, 3, 4) * decay(1.1, 0.03)
    if name == "clap":
        return 1.6 * noise(0.2, 900, 6000, 4) * decay(0.2, 0.025)
    if name == "shaker":
        return 0.7 * noise(0.08, 5000, 13000, 5) * decay(0.08, 0.014, 0.012)
    if name == "wood":
        return tone(920, 0.08) * decay(0.08, 0.012, 0.001)
    return 0.9 * noise(0.05, 3500, 9000, 6) * decay(0.05, 0.006, 0.001)      # tick


def _brighten(sound: np.ndarray, decibels: float) -> np.ndarray:
    """Lift everything above about 1.5 kHz and drop rumble, which clouds speech."""
    size = 2 ** int(np.ceil(np.log2(len(sound))))
    f = np.fft.rfftfreq(size, 1 / RATE)
    gain = 1 + (10 ** (decibels / 20) - 1) / (1 + (1500 / np.maximum(f, 1)) ** 2)
    gain *= 1 / np.sqrt(1 + (50 / np.maximum(f, 1)) ** 4)
    return np.fft.irfft(np.fft.rfft(sound, size, axis=0) * gain[:, None], size, axis=0)[:len(sound)]


def _pitch(mood: Mood, degree: int, octave: int = 0) -> int:
    n = len(mood.scale)
    return mood.key + 12 * (octave + degree // n) + mood.scale[degree % n]


def _chord(mood: Mood, degree: int) -> list[int]:
    """Triad on a scale degree, kept near the tonic so that chords move smoothly."""
    steps = (0, 2, 4) if len(mood.scale) == 7 else (0, 2, 3)
    notes = [_pitch(mood, degree + s) for s in steps]
    notes = [n - 12 if n > mood.key + 11 else n for n in notes]
    return sorted(notes)


def _tune(mood: Mood, chords: list[int], r: np.random.Generator) -> list[tuple[float, float, int]]:
    """(beat, length, scale degree) for an 8-bar melody: a two-bar idea, its answer, the idea again, a close."""
    pool = RHYTHMS[max(0, int(mood.busy * 5) - 1):int(mood.busy * 5) + 1] or RHYTHMS[:1]
    idea, answer = (pool[r.integers(len(pool))] for _ in range(2))
    steps = {id(x): [int(r.choice([-2, -1, 1, 1, 2])) for _ in x] for x in (idea, answer)}
    n, third = len(mood.scale), 2
    notes, degree = [], int(r.choice([2, 4]))
    for phrase, rhythm in enumerate((idea, answer, idea, answer)):
        for i, (beat, length) in enumerate(rhythm):
            chord = chords[(phrase * 2 + int(beat // 4)) % len(chords)]
            degree += steps[id(rhythm)][i]
            degree = degree - 2 if degree > n + 2 else degree + 2 if degree < 0 else degree
            if beat % 2 == 0:      # strong beats rest on the chord
                tones = [chord + s + n * o for s in ((0, third, 4) if n == 7 else (0, 2, 3)) for o in (-1, 0, 1)]
                degree = min(tones, key=lambda x: (abs(x - degree), x))
            notes.append((phrase * 8 + beat, length, degree))
    beat, length, _ = notes[-1]
    notes[-1] = (beat, max(length, 2), 0 if chords[7 % len(chords)] == 0 else notes[-1][2])
    return notes


@functools.lru_cache(4)
def compose(mood_id: str, seconds: float, seed: int = 0) -> np.ndarray:
    """A piece of exactly the given length with an opening, a body and an ending. Stereo, RMS 0.1."""
    mood, r = MOODS[mood_id], np.random.default_rng(seed)
    total = _samples(seconds)
    ending = min(4.0, seconds * 0.25)                       # the last chord rings out here
    bars = max(1, round((seconds - ending) / (240 / mood.tempo)))
    bar = max(1.2, (seconds - ending) / bars)               # stretch the tempo slightly so that the music ends with the video
    beat = bar / 4
    dry, wide = np.zeros((total, 2)), np.zeros((total, 2))

    def play(sound, at, gain, pan=0.5):
        place(dry, sound[:, None] * np.sqrt([1 - pan, pan]) * 1.41, at, gain)

    main, second = mood.chords
    form = [main if (b // 8) % 3 != 1 else second for b in range(bars)]
    chords = [form[b][b % 4] for b in range(bars)]
    tunes = {id(p): _tune(mood, [p[i % 4] for i in range(8)], r) for p in (main, second)}
    human = lambda: float(r.normal(0, 0.006))
    for b in range(bars):
        start, chord, position = b * bar, _chord(mood, chords[b]), b / max(1, bars - 1)
        intro = b < min(2, bars // 4)
        level = 0.7 if intro else 0.85 + 0.15 * np.sin(np.pi * position)
        notes = chord + [c + 12 for c in chord]
        if mood.pad:
            for c in chord:
                place(wide, _pad(c, round(bar + 0.9, 3), mood.brightness), max(0, start - 0.3), mood.pad * level * 0.5)
        root = chord[0] if chord[0] % 12 == _pitch(mood, chords[b]) % 12 else _pitch(mood, chords[b])
        low = root - 12 * max(1, round((root - 40) / 12))
        if mood.bass and not intro:
            tones = (1, .5, .25, .1)
            for at, strength in ((0, 1), (2, .8)) if mood.pattern in ("drive", "pulse", "bounce", "march", "ostinato") else ((0, 1),):
                play(_release(_partials(_hz(low), min(3, bar), tones, 0.7, attack=0.012), bar / 2, 0.15), start + at * beat, 0.5 * mood.bass * strength)
        for at, index, strength in PATTERNS[mood.pattern]:
            if intro and at % 1:
                continue
            octave = {"strings": 0, "piano": 0, "bell": 12, "zither": 0}.get(mood.comp, 0)
            held = {"strings": beat * 0.45, "guitar": beat * 1.5}.get(mood.comp, beat * 2)
            play(_note(mood.comp, notes[index] + octave, round(held, 3), strength < 0.7), start + at * beat + abs(human()),
                 0.30 * strength * level * r.uniform(0.9, 1.05), 0.38 + 0.06 * index)
        if mood.drums and not intro:
            for at, drum, strength in DRUMS[mood.drums]:
                play(_drum(drum), start + at * beat, 0.42 * strength * level, 0.62 if drum in ("shaker", "wood", "tick") else 0.5)
        if mood.lead and not intro and b % 8 == 0 or mood.lead and b == min(2, bars // 4) and b:
            offset = b % 8
            for at, length, degree in tunes[id(form[b])]:
                at -= offset * 4
                if at < 0 or b + at / 4 >= bars - 0.01:
                    continue
                pitch = _pitch(mood, degree, {"celesta": 1, "marimba": 1, "horn": 0, "zither": 1}.get(mood.lead, 1))
                play(_note(mood.lead, pitch, round(length * beat, 3), False), start + at * beat + abs(human()), 0.42 * r.uniform(0.88, 1.05), 0.55)
    final, end = _chord(mood, 0), bars * bar
    for i, c in enumerate([final[0] - 12, *final, final[0] + 12]):
        play(_note("piano" if mood.comp in ("strings", "pluck") else mood.comp, c, 3.0, True), end + 0.05 * i, 0.17, 0.4 + 0.05 * i)
    if mood.pad:
        for c in final:
            place(wide, _pad(c, round(max(1.0, seconds - end + 0.3), 3), mood.brightness), max(0, end - 0.3), mood.pad * 0.36)
    mix = _brighten(reverb(dry, 2.2, 0.35) + reverb(wide, 2.8, 0.4), 4 + 8 * mood.brightness)
    t = np.arange(total) / RATE
    mix *= (np.minimum(1, t / 0.4) * np.minimum(1, (seconds - t) / min(1.6, seconds / 3)))[:, None]
    mix *= 0.1 / max(1e-9, np.sqrt((mix ** 2).mean()))
    return (np.tanh(mix * 1.2) / 1.2).astype(np.float32)
