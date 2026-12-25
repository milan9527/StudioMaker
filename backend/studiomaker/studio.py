"""The steps of drama production that can be repeated: every call makes one more candidate of a character, a place or a shot."""
from pathlib import Path

from pydantic import BaseModel, Field

from . import animator, cast, config, lipsync, models, renderer, sets
from .narration import Speech
from .store import QUALITY, RenderSettings
from .storyboard import Character, Place, Storyboard

# reasoning effort and rounds of self-review per quality tier
EFFORT = {"standard": ("medium", 1), "fine": ("high", 1), "ultra": ("xhigh", 2)}


def draw(sb: Storyboard, thing: Character | Place, quality: str, model: models.ModelId, note: str = "", on_status=lambda text: None) -> tuple[str, list[bytes]]:
    """Draw a character or a place: written, checked in the engine, looked at and improved. Returns (code, pictures of it)."""
    effort, rounds = EFFORT[quality]
    args = dict(effort=effort, model=model)
    person = isinstance(thing, Character)
    art = cast if person else sets

    def look(code: str) -> tuple[list[str], list[bytes]]:
        code = cast.library([code])
        return cast.sheets([thing.id], code) if person else sets.views(thing.id, code, sb.aspect_ratio)

    on_status("drawing")
    messages, code = art.write(sb, thing, **args, note=note)
    approved, pictures, fixes, reviews = None, [], 0, 0
    while True:
        errors, seen = look(code)
        if errors:
            if fixes == config.MAX_FIX_ATTEMPTS + 1:
                if approved:
                    return approved, pictures
                raise RuntimeError(f"「{thing.name}」设计失败：" + "; ".join(errors[:3]))
            fixes += 1
            on_status("fixing")
            messages, code = art.fix_errors(messages, errors, **args, code=code)
            continue
        approved, pictures = code, seen
        if reviews == rounds:
            return approved, pictures
        reviews += 1
        on_status("reviewing")
        messages, revised = art.review(messages, pictures[0] if person else pictures, **args, code=code)
        if revised is None:
            return approved, pictures
        code = revised


def briefing(sb: Storyboard, library: str) -> list[dict]:
    """What the director of a shot needs besides the script: the rules, and pictures of the cast and the places."""
    blocks = [{"type": "text", "text": cast.brief()}]
    errors, sheets = cast.sheets([c.id for c in sb.characters], library)
    if errors:
        raise RuntimeError("; ".join(errors[:3]))
    for character, sheet in zip(sb.characters, sheets):
        blocks += [{"type": "text", "text": f"Character \"{character.id}\" ({character.name}):"}, animator.as_image_blocks([(0.0, sheet)])[1]]
    for place in sb.places:
        errors, views = sets.views(place.id, library, sb.aspect_ratio)
        if errors:
            raise RuntimeError("; ".join(errors[:3]))
        blocks += [{"type": "text", "text": f"Place \"{place.id}\" ({place.name}), whole stage and with a grey figure for scale. {sets.layout(library, place.id)}"},
                   *[block for block in animator.as_image_blocks([(0.0, view) for view in views[:2]]) if block["type"] == "image"]]
    return blocks


def shoot(sb: Storyboard, index: int, duration: float, clip: Path, settings: RenderSettings, library: str = "", extra: list[dict] = (),
          speech: Speech | None = None, note: str = "", on_status=lambda text: None) -> tuple[str, list[tuple[float, bytes]]]:
    """Write the animation of a shot, fix render errors and review keyframes. Returns (its source, keyframes of the clip and for dramas a film strip).

    library: the characters and places of a drama. note: how this version should differ.
    """
    width, height = config.RESOLUTIONS[sb.aspect_ratio]          # CSS layout size
    scale = 1.5 if settings.resolution == "1080p" else 1.0       # output pixels = CSS * scale
    effort, review_rounds = QUALITY[settings.quality]
    args = dict(effort=effort, model=settings.model)
    setup, script, is_drama = "", "", sb.kind == "drama"
    if is_drama:
        setup = cast.setup(library, lipsync.lines_for_stage(speech, [c.id for c in sb.characters]), cast.manners(sb.characters), cast.energies(sb.characters),
                           cast.habits(sb.characters))
        script, review_rounds = cast.script(sb, index, speech), max(1, review_rounds)
    if note:
        script += f"\nDirection for this version: {note}"

    def render(doc: str, out: Path) -> renderer.RenderResult:
        return renderer.render(doc, duration, width, height, out, fps=settings.fps, scale=scale, setup=setup)

    on_status("writing animation")
    messages, html = animator.write_shot(sb, index, duration, width, height, **args, extra=extra, script=script)
    result = None
    for attempt in range(config.MAX_FIX_ATTEMPTS + 1):
        on_status("rendering")
        result = render(html, clip)
        if not result.errors:
            break
        if attempt == config.MAX_FIX_ATTEMPTS:
            raise RuntimeError("; ".join(result.errors[:3]))
        on_status(f"fixing ({attempt + 1})")
        messages, html = animator.fix_errors(messages, result.errors, **args, html=html)

    for _ in range(review_rounds):
        on_status("reviewing")
        messages, revised = animator.review(messages, result.keyframes, **args, html=html, drama=is_drama, strip=(result.strip, result.strip_step))
        if revised is None:
            break
        on_status("re-rendering")
        retry = render(revised, clip.with_suffix(".rev.mp4"))
        if retry.errors:  # keep the version that rendered cleanly
            break
        clip.with_suffix(".rev.mp4").replace(clip)
        html, result = revised, retry
    return html, [*result.keyframes, *([(duration, result.strip)] if is_drama and result.strip else [])]


# How versions of the same shot differ, so that a second draw is a real alternative and not a small variation
DIRECTIONS = [
    ("戏剧感", "Let the drama lead: hold the wide or two-shot to set the tension, then cut to close-ups on the strongest words and on reactions."),
    ("贴近人物", "Stay close to the people: mostly close and extreme close pictures, slow push-ins, small changes of gaze and expression carry the shot."),
    ("动感运镜", "Let the camera tell it: longer pictures connected by moves (push, pull, pan between the actors), strong foreground, a dynamic start and end picture."),
    ("空间与氛围", "Let the place tell it: wide and full pictures, silhouettes, light and weather, one single close-up at the decisive moment."),
]


class Verdict(BaseModel):
    """A judge's opinion on one candidate."""
    story: int = Field(ge=0, le=25, description="The action, feelings and lines of the script are all there and readable")
    picture: int = Field(ge=0, le=25, description="Composition, faces large enough, nothing cut off, overlapping, floating or empty")
    acting: int = Field(ge=0, le=25, description="Expressions, gestures and gazes fit the words; listeners react; the film strip shows living, natural movement, not frozen poses")
    continuity: int = Field(ge=0, le=25, description="Characters, place, props, light and sizes match the references")
    remarks: str = Field(description="One or two sentences for the producer, in the drama's language: its strength and its worst flaw")

    @property
    def total(self) -> int:
        return self.story + self.picture + self.acting + self.continuity


class Verdicts(BaseModel):
    candidates: list[Verdict] = Field(description="One entry per candidate, in the order shown")


JUDGE_PROMPT = """You are the producer who selects the takes for an animated short drama. You see several candidates and choose what the audience will see.
Judge only what is visible in the frames. The pictures of a shot are samples in order of time; between them the shot goes on, often with other camera angles. Call something missing only if it had to be visible in these very moments. A sheet of many small frames is a film strip that shows the movement. Be strict and use the whole scale: 90 and more is ready for release, 75-89 is good with small flaws, 60-74 has a flaw
viewers notice, below 60 must be made again. Candidates of the same quality may get the same score. Technical notes from the automatic check are given; take them seriously."""


def judge(sb: Storyboard, what: str, candidates: list[tuple[list[bytes], str]], model: models.ModelId, reference: list[dict] = ()) -> list[Verdict]:
    """Score candidates against each other. candidates: (pictures, notes of the automatic check)."""
    content: list[dict] = [*reference, {"type": "text", "text": f"Drama: {sb.title}\nDesign: {sb.design}\n\n{what}"}]
    for number, (pictures, notes) in enumerate(candidates, 1):
        content.append({"type": "text", "text": f"Candidate {number}." + (f" Automatic check: {notes}" if notes else "")})
        content += [block for block in animator.as_image_blocks([(float(i), p) for i, p in enumerate(pictures)]) if block["type"] == "image"]
    verdicts = models.provider(model).parse(system=JUDGE_PROMPT, messages=[{"role": "user", "content": content}], output_format=Verdicts).candidates
    if len(verdicts) != len(candidates):
        raise models.ModelError("the judge did not score every candidate")
    return verdicts
