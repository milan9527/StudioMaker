"""Turn a user's brief into a shot-by-shot storyboard.

The storyboard fixes one design system for the whole video so that shots, which
are animated independently and in parallel, still look like one piece.
"""
from typing import List, Literal

from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema

from . import catalog, models, soundtrack

AspectRatio = Literal["16:9", "9:16", "1:1"]
Kind = Literal["narrated", "drama"]
Emotion = Literal["calm", "happy", "angry", "sad", "scared", "surprised", "tender"]
EMOTIONS = {      # id: (name shown to users, meaning for the models)
    "calm": ("平静", "neutral, everyday"), "happy": ("开心", "delighted, laughing, excited"), "angry": ("愤怒", "furious, accusing"),
    "sad": ("悲伤", "grief, close to tears"), "scared": ("害怕", "afraid, tense, hushed"),
    "surprised": ("震惊", "shocked, disbelief"), "tender": ("温柔", "soft, comforting, intimate"),
}


class Character(BaseModel):
    id: str = Field(description="Short lowercase latin name, e.g. lin")
    name: str = Field(description="Name in the video's language")
    gender: Literal["female", "male"]
    voice: str = Field(default="", description="ID of a listed voice")
    look: str = Field(description="Exact appearance (English)")
    energy: float = Field(default=0.7, ge=0, le=1, description="How much this person moves and gestures: 0.15 cold or controlled, 0.5 quiet, 1 lively")
    habit: Literal["", "work", "hold", "crossed", "hips"] = Field(default="", description="What the hands do when nothing else happens: work (busy at a table), hold (carry something in front), "
                                                                     "crossed, hips; empty for natural movement")
    voice_fixed: SkipJsonSchema[bool] = False      # chosen by the user, so it may be shared or unusual


class Place(BaseModel):
    id: str = Field(description="Short lowercase latin name, e.g. shop")
    name: str = Field(description="Name in the video's language")
    look: str = Field(description="The set, exactly (English): layout from left to right and front to back, colours, light, furniture, recurring props and signs with their lettering")


class Line(BaseModel):
    speaker: str = Field(description="Character id")
    text: str = Field(description="What is said, in the video's language")
    emotion: Emotion = "calm"
    pause: float = Field(default=0.3, description="Seconds of silence before the line")


class Shot(BaseModel):
    scene: str = Field(description="What the animation shows and how it moves (English)")
    narration: str = Field(description="Voice-over line for this shot in the video's language; empty when narration is off")
    seconds: float = Field(default=5.0, description="Shot length in seconds when narration is off (3-10)")
    lines: List[Line] = Field(default=[], description="Dialogue of this shot; short dramas only")
    place: str = Field(default="", description="Id of the place the shot plays in; short dramas only")
    ambience: str = Field(default="", description="ID of a listed ambience that fits the place, or empty")
    music: str = Field(default="", description="Empty to keep the video's music; another listed mood, or \"none\", when this shot needs a change")


class Storyboard(BaseModel):
    title: str
    language: str = Field(description="BCP-47 code of the video language, e.g. zh-CN, en-US")
    voice_gender: Literal["female", "male"]
    voice: str = Field(default="", description="ID of the listed narrator voice that suits the content; empty when none is listed")
    aspect_ratio: AspectRatio
    design: str = Field(description="Shared design system for every shot (English)")
    shots: List[Shot]
    storyline: str = Field(default="", description="Concise narrative arc in the video's language: opening, development, ending")
    style_id: str = Field(default="", description="Visual style ID from the provided style catalog")
    kind: Kind = Field(default="narrated", description="\"drama\" only for a short drama with characters who speak")
    characters: List[Character] = Field(default=[], description="Cast of a short drama; otherwise empty")
    places: List[Place] = Field(default=[], description="Sets of a short drama, one to three; otherwise empty")
    music: str = Field(default="", description="ID of the listed music mood that suits the video")


class Brand(BaseModel):
    name: str = Field(default="", max_length=60)
    slogan: str = Field(default="", max_length=120)
    call_to_action: str = Field(default="", max_length=120)
    colors: List[str] = Field(default_factory=list, max_length=6)


class Brief(BaseModel):
    model: models.ModelId = models.ModelId.CLAUDE
    idea: str = Field(min_length=2, max_length=4000)
    template_id: str | None = None
    style_id: str | None = None                       # None / "auto": model chooses
    aspect_ratio: AspectRatio | None = None
    shots: int | None = Field(default=None, ge=1, le=12)
    target_seconds: int | None = Field(default=None, ge=10, le=180)
    language: str | None = None                       # e.g. zh-CN; None: follow the idea's language
    audience: str = Field(default="", max_length=200)
    tone: str = Field(default="", max_length=100)
    pacing: Literal["calm", "standard", "fast"] | None = None
    narration: bool = True
    kind: Kind | None = None                          # None: the template's kind
    brand: Brand | None = None


SYSTEM_PROMPT = """You are the creative director of a motion-design studio. Every shot of the video
is later built as a code-driven animation (HTML, CSS, SVG, Canvas 2D — no photos, no video
footage, no external assets) by an animator who sees only the design system and that one shot's
description. A TTS voice reads the narration and subtitles are burned in at the bottom.

Plan the video:
- Organize the supplied material into a coherent story: a hook, logical development, and a
  useful conclusion. Write this arc in storyline, in the video's language. Preserve supplied
  facts; do not invent customer testimonials, statistics, sources, prices or contact details.
- Follow the brief's template structure, style direction, brand, shot count, aspect ratio,
  target length, audience, tone and pacing whenever they are given. Otherwise choose 4-8 shots
  and 16:9 (9:16 for vertical/short-video platforms such as TikTok, Douyin, Reels, Shorts).
- Choose a visual approach that code animates well: kinetic typography, flat or isometric
  illustration built from shapes, icons, charts and data visualisation, diagrams, maps, particle
  and generative effects, UI mockups, geometric abstraction, paper-cut or line-art styles.
  Photorealism is not possible; translate real-world subjects into a stylised illustration.

design (English, about 80-150 words) — everything shots must share:
- palette as 4-6 hex colors with roles (background, primary, accent, text...); use the brand
  colors when given
- typography (weights, scale; fonts available are "Noto Sans CJK SC" / "Noto Serif CJK SC" and
  generic families only)
- illustration style, recurring characters or objects described precisely enough to redraw
  identically, motion language (easing, pacing, transition style between shots)
- express every size as a proportion of the frame (e.g. "headline about 9% of frame height",
  "60% of frame width"), never in pixels: the animator's canvas size is chosen at render time

scene (English, 40-90 words) for each shot: layout, the elements on screen, how they enter,
move and exit, and what on-screen text (if any) appears, in the video's language. Keep on-screen
text short (titles, numbers, labels) unless narration is off. Each shot should end in a state
that flows into the next.

narration (in the video's language): one continuous script with a hook at the start and a clear
ending. 1-3 sentences per shot; a shot lasts as long as its narration (about 4 Chinese characters
or 2.5 English words per second at normal pace). Size the script to the target length.

Pacing: calm = longer shots, slower easing, breathing room; standard; fast = short punchy
lines, snappy motion, frequent changes.

Sound: choose one music mood for the video from the list, and an ambience for each shot whose place has a sound of its own
(leave it empty for graphics, charts and abstract shots). Change the music for a single shot only at a real turn of the story.
SOUND_LIST

When a brand is given, end with a brand card (name, slogan, call to action) unless the template
says otherwise. Content must be suitable for a general audience.""".replace("SOUND_LIST", soundtrack.plan_brief())

REALISTIC_PROMPT = """

The "realistic" style changes how shots are made: each one is a physically based 3D scene path-traced in Blender
and must pass for live-action footage. For that style the rules above about illustration, flat shapes and
kinetic typography do not apply. Instead:
- Plan 3-5 shots of 4-8 seconds; about 30 seconds in total unless the brief asks for something else.
- Write each scene as a filmable shot: one place, one clear subject, two to five props, time of day and light
  direction, lens feel (close-up, medium, wide), one slow camera move. Keep props, materials and light
  consistent across shots.
- These scanned objects are available and look real; build scenes around them: armchairs, sofas, tables,
  bookshelf, lamps, lanterns, candles, picture frames, mirror, potted plants, vases, books, clocks, pocket and
  wrist watch, film camera, laptop, radio, kettle, tea set, bowls, pans, croissant, cakes, apples, pears, pomegranate,
  lemons, bananas, wine bottles and barrel, basket, suitcases, chess set, marble bust, Chinese tea table, armchair and
  screen, trees, ferns, shrubs, grass, flowers, boulders, mossy rocks, cliff, moon rocks, tree stump, fire pit,
  picnic table, bench, street lamp, crates, treasure chest, sailing ships, pier, compass, ball, ukulele. Simple objects
  can also be modelled: cups, bottles, boxes, packaging, plates, jewellery-like forms, buildings blocks, planets, water.
- Never show people, faces, hands, animals, vehicles in traffic, crowds, smoke, fire simulation or splashing liquids.
- Avoid on-screen text except a short physical sign or a final title; narration and subtitles carry the words.
- design then describes the film look: palette, light, materials, lenses, recurring set and props with real sizes
  in metres, camera language. Do not specify fonts or proportions of the frame."""

NO_NARRATION = """Narration is OFF for this video: set every narration to "" and give each shot
`seconds` (3-10). The on-screen text must carry the message, so write the exact on-screen copy
into each scene and keep it readable within the shot's length."""

def _brief_text(brief: Brief, drama_voices: list[dict] | None = None) -> str:
    parts = [f"Idea: {brief.idea.strip()}"]
    template = catalog.TEMPLATE_BY_ID.get(brief.template_id or "")
    if template:
        parts.append(f"Template: {template.name} ({template.category}). Structure: {template.structure}")
    style = catalog.STYLE_BY_ID.get(brief.style_id or "")
    if style:
        parts.append(f"Visual style ID {style.id} ({style.name}): {style.brief}")
    else:
        parts.append("Choose a style ID from: " + "; ".join(f"{s.id}: {s.name}" for s in catalog.STYLES
                                                            if s.renderer != "blender"))
    if brief.aspect_ratio:
        parts.append(f"Aspect ratio: {brief.aspect_ratio}")
    if brief.shots:
        parts.append(f"Number of shots: exactly {brief.shots}")
    if brief.target_seconds:
        parts.append(f"Target length: about {brief.target_seconds} seconds")
    if brief.language:
        parts.append(f"Video language: {brief.language}")
    if brief.audience:
        parts.append(f"Audience: {brief.audience}")
    if brief.tone:
        parts.append(f"Tone: {brief.tone}")
    if brief.pacing:
        parts.append(f"Pacing: {brief.pacing}")
    b = brief.brand
    if b and (b.name or b.slogan or b.call_to_action or b.colors):
        brand = [f"name: {b.name}" if b.name else "", f"slogan: {b.slogan}" if b.slogan else "",
                 f"call to action: {b.call_to_action}" if b.call_to_action else "",
                 f"brand colors: {', '.join(b.colors)}" if b.colors else ""]
        parts.append("Brand: " + "; ".join(x for x in brand if x))
    if drama_voices:
        parts.append("Character voices: " + "; ".join(
            f"{v['id']} ({v['name']}, {v['gender']}): {v.get('description', '')}" for v in drama_voices))
    elif not brief.narration:
        parts.append(NO_NARRATION)
    else:
        voices = [v for v in catalog.CASTING if v["language"] == (brief.language or "zh-CN") and "description" in v]
        if voices:
            parts.append("Narrator voices for " + voices[0]["language"] + ": " + "; ".join(
                f"{v['id']} ({v['name']}, {v['gender']}): {v['description']}" for v in voices))
    return "\n".join(parts)


def generate_storyboard(brief: Brief) -> Storyboard:
    from . import drama      # needs the classes above

    template = catalog.TEMPLATE_BY_ID.get(brief.template_id or "")
    is_drama = (brief.kind or (template.kind if template else "narrated")) == "drama"
    if not brief.style_id and template and (is_drama or catalog.is_realistic(template.style_id)):
        brief = brief.model_copy(update={"style_id": template.style_id})
    if is_drama and (not brief.style_id or catalog.is_realistic(brief.style_id)):
        brief = brief.model_copy(update={"style_id": "comic"})      # characters are drawn
    realistic = catalog.is_realistic(brief.style_id or "")
    language = brief.language or "zh-CN"
    sb = models.provider(brief.model).parse(
        system=SYSTEM_PROMPT + (drama.prompt() + drama.REQUIRED if is_drama else REALISTIC_PROMPT if realistic else ""),
        messages=[{"role": "user", "content": _brief_text(brief, drama.voices(language) if is_drama else None)}],
        output_format=Storyboard,
    )
    if realistic or is_drama:   # the style decides how the job is rendered, so don't leave it to the model
        sb.style_id = brief.style_id
    drama.settle_sound(sb)
    if is_drama:
        sb.kind = "drama"
        try:
            return drama.settle(sb)
        except ValueError as e:
            raise models.ModelError(f"剧本不完整，请重试：{e}") from e
    sb.kind, sb.characters, sb.places = "narrated", [], []
    for shot in sb.shots:
        shot.lines = []
        if not brief.narration:
            shot.narration = ""
            shot.seconds = min(10.0, max(3.0, shot.seconds))
    return sb
