"""Short dramas: a cast of characters who speak for themselves, instead of a narrator.

This module holds what the story writer is told and checks the script; cast.py draws the characters.
"""
import itertools
import re

from . import catalog, music, synth
from .storyboard import EMOTIONS, Character, Place, Storyboard

MAX_CHARACTERS = 5
MAX_LINES = 6            # per shot
PROMPT = """

This video is a SHORT DRAMA (短剧): characters act and speak for themselves. The rules above about narration, on-screen text,
hooks for explainers and brand cards do not apply. Instead:

Script
- kind is "drama". There is no narrator: every narration is "". Everything is told by what characters say and do.
- Default to 9:16, 6-10 shots, 45-90 seconds. Open in the middle of a conflict or with a line that makes people stay;
  raise the stakes quickly; turn the story at least once; end on a payoff or a cliffhanger. One storyline, one or two places.
- characters: 2-4 (at most 5). id is a short lowercase latin name used everywhere else. look (English, 40-70 words) fixes age,
  build, face, skin tone, hair, clothes with exact hex colours and one distinguishing item, so that anyone would draw
  the same person. Make silhouettes and colours clearly different from each other. energy says how much the person moves and gestures.
  voice is an ID from the character voices,
  matching gender, age and temperament; never give two characters the same voice.
- places: one to three sets, each with an id and look (English, 80-150 words) that fixes everything: what stands where from left to right,
  colours of walls, floor and furniture, light sources, and for every recurring prop or sign its shape, colour and exact lettering. Give every shot
  the id of its place. A shot that shows only an object, such as a phone screen, still belongs to the place where it lies.
- lines of a shot: who speaks (speaker = character id), what they say in the video's language, the emotion and the pause in
  seconds before it (0.1-0.4 in a quarrel, 0.6-1.5 for a loaded silence). At most 3 lines per shot, each 4-28 Chinese characters
  or up to 14 English words. Write speech, not prose: short, interrupted, with subtext, in the words that person would use. No stage
  directions, names in front, brackets or sound words inside the text. A shot may have no lines when an action or a look tells it.
- emotions: {emotions}. Let them change with the story.
- seconds: the length the action needs, 2-6; a shot is extended automatically to fit its lines.

Picture
- scene (English, 50-100 words): the place and time of day, framing (close / medium / full), who is on screen and where
  (screen left or right, facing whom), what each of them does and feels, including the listener's reaction, and the one action that
  matters. Whoever speaks should normally be on screen. Cut like a drama: establishing shot, over-the-shoulder and
  close-ups on strong lines, reaction shots. At most 3 characters on screen.
- Characters are drawn figures that can talk, change expression, blink, look around, tilt the head, lean, raise and bend
  both arms, walk and slide. Plan actions within that. Avoid fights, embraces, complicated hand work and crowds.
- design describes the drawing style of people and places, palette with hex colours, light and mood, and what changes with the story.
- On-screen text only when it exists in the scene (a phone message, a sign) or as a short title.
- The content must be suitable for a general audience: no gore, sexual content or real people."""

STYLE_HINT = "Prefer the style \"comic\" unless the requirements ask for another look."

REQUIRED = "\nThe user has chosen the short-drama format for this video."
CHOICE = """
Write a short drama only when the requirements clearly ask for one: 短剧, 情景剧, 小剧场, dialogue between characters, a
scripted conversation or a skit. Then set storyboard.kind to "drama" and follow the section below; every other video has
kind "narrated", with characters and lines left empty."""


_FULL_WIDTH = str.maketrans(",?!:;", "，？！：；")


def _punctuate(text: str) -> str:
    """Chinese text with the punctuation Chinese uses, which speech and subtitles pause at."""
    return re.sub(r"(?<=[\u3400-\u9fff…”])[,?!:;]+|[?!]+(?=$)", lambda m: m.group().translate(_FULL_WIDTH), text.strip())


def prompt() -> str:
    return PROMPT.replace("{emotions}", "; ".join(f"{k} ({v[1]})" for k, v in EMOTIONS.items()))


def voices(language: str) -> list[dict]:
    """Who can play a part: designed character voices, or whatever speaks the language."""
    speakers = [v for v in catalog.VOICES if v["language"] == language]
    return [v for v in speakers if v.get("role")] or speakers


def settle_cast(characters: list[Character], language: str) -> None:
    """Check a cast and give everyone a voice of their own. Raises ValueError for what cannot be repaired."""
    if not 1 <= len(characters) <= MAX_CHARACTERS:
        raise ValueError(f"短剧需要 1–{MAX_CHARACTERS} 个角色")
    _check_ids([c.id for c in characters], "角色")
    if any(not c.name.strip() or not c.look.strip() for c in characters):
        raise ValueError("每个角色都需要名字和外形")
    available = [v for v in catalog.VOICES if v["language"] == language]
    if not available:
        raise ValueError("短剧选择了暂不支持的语言")
    taken: set[str] = set()
    for c in characters:
        voice = catalog.find_voice(c.voice)
        if not voice or voice["language"] != language or (voice["id"] in taken and not c.voice_fixed):
            pool = voices(language) + available
            same = [v for v in pool if v["gender"] == c.gender]
            voice = next((v for v in itertools.chain(same, pool) if v["id"] not in taken), (same or pool)[0])
        c.voice = voice["id"]
        taken.add(voice["id"])


def _check_ids(ids: list[str], what: str) -> None:
    if len(set(ids)) != len(ids) or not all(re.fullmatch(r"[a-z][a-z0-9_]{0,23}", i) for i in ids):
        raise ValueError(f"{what}编号重复或无效")


def settle(sb: Storyboard) -> Storyboard:
    """Repair what can be repaired in a script and raise ValueError for what cannot. Changes sb."""
    settle_cast(sb.characters, sb.language)
    ids = [c.id for c in sb.characters]
    sb.places = sb.places[:4]
    if not sb.places:       # scripts written before places existed: one room that is described by the design
        sb.places = [Place(id="main", name="主场景", look="The main set of the story, as the design system and the scenes describe it.")]
    rooms = [p.id for p in sb.places]
    _check_ids(rooms, "场景")
    spoken = 0
    for shot in sb.shots:
        shot.narration = ""
        shot.place = shot.place if shot.place in rooms else rooms[0]
        shot.lines = [line for line in shot.lines if line.text.strip()]
        if not shot.scene.strip():
            raise ValueError("短剧里有镜头缺少画面描述")
        if len(shot.lines) > MAX_LINES:
            raise ValueError(f"每个镜头最多 {MAX_LINES} 句台词")
        for line in shot.lines:
            if sb.language.startswith(("zh", "yue")):
                line.text = _punctuate(line.text)
            if line.speaker not in ids:
                raise ValueError(f"台词的角色「{line.speaker}」不存在")
            line.pause = min(3.0, max(0.0, line.pause))
        spoken += len(shot.lines)
        shot.seconds = min(10.0, max(2.0, shot.seconds))
    if not spoken:
        raise ValueError("短剧至少需要一句台词")
    return sb


def settle_sound(sb: Storyboard) -> Storyboard:
    """Drop names of music and ambience that do not exist. Applies to every kind of video."""
    sb.music = sb.music if sb.music in music.MOODS else ""
    for shot in sb.shots:
        shot.ambience = shot.ambience if shot.ambience in synth.AMBIENCE else ""
        shot.music = shot.music if shot.music in (*music.MOODS, "none") else ""
    return sb
