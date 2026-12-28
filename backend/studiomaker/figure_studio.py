"""Making characters for the library (figures.py): invent, model in several versions, change by request, film. Runs in the worker."""
import io
import json
import logging
import re
import shutil
from pathlib import Path

from PIL import Image
from pydantic import BaseModel, Field

from . import animator, catalog, config, drama, humans, models, production, realistic, series, studio3d
from .figures import READY, TARGET, key, ready_code
from .production import _Failed, _fail, _fingerprint, _judge, _put, _read, _s3, _url, _with_second_chance
from .series import Figure, Take
from .storyboard import Character, Shot, Storyboard

log = logging.getLogger("figures")
FORMAT = "9:16"
FILM_SECONDS = 6.4
DESIGN_PROMPT = """You are the character designer of an animation studio with a library of 3D characters that appear in many dramas and videos. Turn the user's wish into one character.
- Keep everything the user asks for. Decide what is missing so that the person becomes interesting and unmistakable at first sight: silhouette, hair, a colour scheme of three or four colours with one accent, one
  distinguishing item. The style is given; think within it.
- look (English, 60-100 words): age, build, face, skin tone, eyes, hair, clothes with exact hex colours, the distinguishing item. Only the person: no scene, no pose, nobody else.
- id: short lowercase latin name. name: in Chinese unless the wish asks for another language; use the user's name if there is one. voice: an ID from the list that fits gender, age and temperament.
- The character is original. If the wish names a real person, a celebrity or a character from an existing work, take over only the general type (age, trade, mood) and invent face, clothes and name anew.
- Suitable for a general audience; decent clothes; children look and dress like children.
- If an existing character is given, keep what the wish does not touch."""

FILM = """
kit.backdrop((0.62, 0.70, 0.74), 14, 5, 8)
kit.softbox((-1.8, -2.6, 2.6), (0, 0, 0.9), 1.6, 160)
kit.softbox((2.4, -1.6, 1.8), (0, 0, 0.9), 1.4, 45, (0.85, 0.92, 1))
kit.softbox((1.2, 2.2, 2.6), (0, 0, 1.0), 1.0, 170, (1, 0.93, 0.85))
act(WHO, [(0, {"facing": 0}), (2.5, {"emotion": "happy", "gesture": "wave"}), (4.3, {"emotion": "calm", "gesture": "rest"}), (5.2, {"emotion": "surprised"})])
film([(0, {"on": WHO, "size": "full", "angle": -40}), (0.2, {"on": WHO, "size": "full", "angle": 75}, "move", 2.0), (2.4, {"on": WHO, "size": "medium", "angle": 20}), (4.3, {"on": WHO, "size": "close", "angle": -18})], fstop=8)
"""


def _board(f: Figure) -> Storyboard:
    style = catalog.STYLE_BY_ID[f.style_id]
    return Storyboard(title=f.name, language="zh-CN", voice_gender=f.character.gender, aspect_ratio=FORMAT, design=style.brief, style_id=f.style_id, kind="drama",
                      characters=[f.character], shots=[Shot(scene="Model sheet of the character.", narration="")])


def design(f: Figure, count: int = 0) -> None:
    """Invent the character from the wish, then model it."""
    if catalog.is_human(f.style_id):
        return draw_human(f, count)
    style, base = catalog.STYLE_BY_ID[f.style_id], READY.get(f.base)
    if base and not f.wish:
        raise _Failed("请写下想怎么改")
    context = {"wish": f.wish, "style": {"name": style.name, "direction": style.brief}, "voices": catalog.describe_voices(drama.voices("zh-CN"))}
    if base:
        context["existing_character"] = base["character"]
    character = production._ask(f, DESIGN_PROMPT, context, Character)
    character.id = re.sub(r"[^a-z0-9_]", "", character.id.lower())[:20] or "figure"
    if not character.id[0].isalpha():
        character.id = "c" + character.id
    character.name = f.name or character.name
    try:
        drama.settle_cast([character], "zh-CN")
    except ValueError as exc:
        raise _Failed(f"角色设计不完整，请重试：{exc}") from exc
    if base:                     # its script goes on under the same name
        character.id = base["character"]["id"]
    series.update(f.id, f, character=character, name=character.name)
    draw(f, count, f.wish if base else "", start=ready_code(f.base) if base else "")


def draw(f: Figure, count: int = 0, note: str = "", start: str = "") -> None:
    """More versions. With a note the chosen version is changed; without one every version is a new design."""
    if catalog.is_human(f.style_id):
        return draw_human(f, count, note)
    if not f.character:
        return design(f, count)
    board = _board(f)
    if note and not start and (chosen := series.chosen(f.id, TARGET).get(TARGET)):
        start = _read(chosen.source).decode()
    new = lambda: (series.add_take(f.id, TARGET, note=note, basis=_fingerprint(f.character.look, f.style_id)),)

    def work(job) -> None:
        take, = job
        try:
            stem = key(f.id, str(take.number))
            code, pictures = studio3d.draw(board, f.character, f.quality, f.model, note, lambda text: series.update(f.id, take, status=text), f"{f.id}-{take.number}", start=start)
            source = _put(f"{stem}.txt", code.encode(), "text/plain; charset=utf-8")
            previews = [_url(_put(f"{stem}-{i}.jpg", picture, "image/jpeg")) for i, picture in enumerate(pictures)]
            series.update(f.id, take, source=source, previews=previews, status="ready")
        except Exception as exc:
            _fail(f, take, exc)

    _with_second_chance(f, [new() for _ in range(count or production.BUDGET[f.quality])], work, 4, lambda job: new())
    _judge(f, board, TARGET, f"Model sheets of the character \"{f.character.name}\": {f.character.look}\nJudge appeal, craftsmanship and how well it matches the description." + (f"\nThe user's wish: {note or f.wish}"))
    if TARGET not in (chosen := series.chosen(f.id, TARGET)):
        raise _Failed("这次没有做出可用的版本，请再试一次")
    show(f, chosen[TARGET])


def show(f: Figure, take: Take) -> None:
    """The picture of the character in lists follows the chosen version."""
    pictures = [u for u in take.previews if u.endswith(".jpg")]
    series.update(f.id, f, cover=pictures[min(1, len(pictures) - 1)])


def film(f: Figure) -> None:
    """A short clip of the chosen version: turned round, waving, talking."""
    take = series.chosen(f.id, TARGET).get(TARGET)
    if not take:
        raise _Failed("请先选定一个版本")
    if catalog.is_human(f.style_id):          # its clip was made together with it
        return
    work = config.WORK_DIR / f"{f.id}-film"
    work.mkdir(parents=True, exist_ok=True)
    try:
        clip = work / "clip.mp4"
        turntable(f.character, f.style_id, _read(take.source).decode(), clip, f"{f.id}-film")
        name = key(f.id, f"{take.number}.mp4")
        _s3.upload_file(str(clip), config.MEDIA_BUCKET, name, ExtraArgs={"ContentType": "video/mp4"})
        series.update(f.id, take, media=name, previews=[_url(name), *(u for u in take.previews if u.endswith(".jpg"))])
    finally:
        shutil.rmtree(work, ignore_errors=True)


def turntable(character: Character, style_id: str, code: str, clip: Path, session: str) -> None:
    talk = {"fps": 30, "lines": [{"speaker": character.id, "start": 2.7, "end": 5.6, "emotion": "happy", "mouth": [[round(0.1 + 0.5 * abs((n * 7 % 11) / 11 - 0.4), 2), 0.6] for n in range(87)]}]}
    gpu = realistic.Renderer(session, "work/studio3d", studio3d.stage(studio3d.library({f"character:{character.id}": code}), talk, [character], studio3d.LOOKS[style_id]["engine"]))
    try:
        errors = gpu.render(FILM.replace("WHO", json.dumps(character.id)), FILM_SECONDS, *config.RESOLUTIONS[FORMAT], clip, fps=24, quality="standard")
    finally:
        gpu.close()
    if errors:
        raise RuntimeError("; ".join(errors[:3]))


# ---------------------------------------------------------------- realistic people
class Human(Character):
    pictured: str = Field(description="The person as a picture is described to a painter, in Chinese, 80-140 characters: age, face, skin, eyes, brows, nose, mouth, expression, hair, costume with colours and materials, belt, shoes")
    height_cm: int = Field(ge=120, le=205)


class Choice(BaseModel):
    best: int = Field(description="Number of the best picture, from 1")
    reason: str


HUMAN_PROMPT = DESIGN_PROMPT + """

This character will be a near-photorealistic 3D person in a costume drama. pictured must follow these rules, because the 3D model is made from the picture:
- An attractive adult or teenager by the taste of a Chinese audience: soft oval face, gentle clear eyes, relaxed brows, natural make-up. Never a pointed chin, never a fierce look unless the wish asks for it.
- The painter turns childlike words into a cartoon doll. Always give the age as an adult or eighteen and older, eyes and head of natural size, natural cheeks; never write round face, big eyes, cute, chubby, dimples, petite, blushing or broad smile. Put cheerfulness into colours and a slight smile, roundness into "soft jaw line".
- Every person needs a face of their own: name at least four features that set this face apart (shape of face and jaw, brows, form and distance of the eyes, bridge and tip of the nose, breadth and fullness of the lips, a mole) and avoid the standard beauty with phoenix eyes, thin lips and narrow face unless asked for.
- Black or dark brown hair, combed back from face, ears and shoulders: a bun or crown on top; long hair falls behind the back. Say explicitly that no hair hangs before face, shoulders and chest.
- A traditional robe with crossed collar, closed all round without slits, down to the calves, over dark boots; sleeves gathered in dark bracers at the wrist, hands free. Silk or fine cloth, not linen or cotton. The robe is clearly lighter than hair and boots. No cape, no loose ribbons, no weapon, nothing in the hands.
- If the wish contradicts these rules, keep its idea and colours and translate it into such a costume."""
PICK = {"face": "Which close-up is the best basis for a 3D head of this character? Needed: the face exactly frontal and upright, eyes open, mouth closed, ears or their place visible, no hair before the face, the whole head in the picture. Never a cartoon or doll-like face with oversized eyes or head. Among the others: the most attractive, gentle and lifelike face.",
        "full": "Which full-length picture is the best basis for a 3D body of this character? Needed: from the crown of the head to the soles in the picture, frontal, both arms well away from the body, open empty hands with five fingers, robe closed without slits, no hair before the chest. Never cartoon proportions with a big head. Among the others: the best proportions and costume."}


def _jpeg(picture: bytes) -> bytes:
    """What the models look at: smaller, and in the format that is announced."""
    image, out = Image.open(io.BytesIO(picture)).convert("RGB"), io.BytesIO()
    image.thumbnail((1024, 1024))
    image.save(out, "JPEG", quality=90)
    return out.getvalue()


def _choose(f: Figure, person: Human):
    def choose(kind: str, pictures: list[bytes]) -> int:
        content = [{"type": "text", "text": f"{PICK[kind]}\nThe character: {person.pictured}"}]
        for number, picture in enumerate(pictures, 1):
            content.append({"type": "text", "text": f"Picture {number}."})
            content += [b for b in animator.as_image_blocks([(0.0, _jpeg(picture))]) if b["type"] == "image"]
        answer = models.provider(f.model).parse(system="You choose pictures for the modelling department of an animation studio.", messages=[{"role": "user", "content": content}], output_format=Choice)
        return min(max(answer.best, 1), len(pictures)) - 1
    return choose


def draw_human(f: Figure, count: int = 0, note: str = "") -> None:
    """One realistic person per version: designed, modelled, and filmed at once. If one fails, another is made from new pictures."""
    wanted, spare = max(1, count), 1
    while wanted > 0:
        wanted -= 1
        context = {"wish": f.wish, "voices": catalog.describe_voices(drama.voices("zh-CN"))}
        if note and f.character:
            context |= {"existing_character": f.character.model_dump(), "change": note, "pictured_before": _read(key(f.id, "pictured.txt")).decode()}
        person = production._ask(f, HUMAN_PROMPT, context, Human)
        character = Character.model_validate(person.model_dump(exclude={"pictured", "height_cm"}))
        character.id = re.sub(r"[^a-z0-9_]", "", character.id.lower())[:20] or "figure"
        character.name = f.name or character.name
        series.update(f.id, f, character=character, name=character.name)
        _put(key(f.id, "pictured.txt"), person.pictured.encode(), "text/plain; charset=utf-8")
        take = series.add_take(f.id, TARGET, note=note, basis=_fingerprint(character.look, f.style_id))
        report = lambda text: series.update(f.id, take, status=text)
        work = config.WORK_DIR / f"{f.id}-{take.number}"
        try:
            human = humans.Person(work / "one", {"gender": character.gender, "height": person.height_cm / 100, "pictured": person.pictured, "seed": take.number}, report)
            human.design(_choose(f, person))
            human.model()
            stem = key(f.id, str(take.number))
            report("rendering")
            clip, pictures = humans.present(human, work)
            _s3.upload_file(str(human.pack(work / "model.tar.gz")), config.MEDIA_BUCKET, f"{stem}.tar.gz", ExtraArgs={"ContentType": "application/gzip"})
            _s3.upload_file(str(clip), config.MEDIA_BUCKET, f"{stem}.mp4", ExtraArgs={"ContentType": "video/mp4"})
            previews = [_url(f"{stem}.mp4"), *(_url(_put(f"{stem}-{i}.jpg", picture, "image/jpeg")) for i, picture in enumerate(pictures))]
            series.update(f.id, take, source=f"{stem}.tar.gz", media=f"{stem}.mp4", previews=previews, status="ready")
        except Exception as exc:
            _fail(f, take, exc)
            wanted, spare = wanted + spare, 0
        finally:
            shutil.rmtree(work, ignore_errors=True)
    production._pick(f, TARGET)
    if TARGET not in (chosen := series.chosen(f.id, TARGET)):
        raise _Failed("这次没有做出可用的版本，请再试一次")
    show(f, chosen[TARGET])


STEPS = {"design": design, "draw": draw, "film": film}


MAX_ATTEMPTS = 2


def run(message: dict, attempt: int = 1) -> None:
    """Carry out one queued step. Failures are recorded on the figure. A step comes back with a higher attempt when the instance went away in the middle of it."""
    f = series.figure(message["figure"])
    if not f or message["step"] not in STEPS:
        return
    for take in series.takes(f.id):              # a figure has one step at a time: what is unfinished now was left behind
        if take.status not in ("ready", "failed"):
            series.update(f.id, take, status="failed", error="制作中断，没有完成")
    if attempt > MAX_ATTEMPTS:
        series.update(f.id, f, task="", error="制作多次中断，请重试")
        return
    try:
        STEPS[message["step"]](f, **message.get("args", {}))
        failure = None
    except _Failed as exc:
        failure = str(exc)
    except Exception as exc:
        log.exception("step %s of %s failed", message["step"], f.id)
        failure = f"制作中断，请重试（{exc}）"[:500]
    series.update(f.id, f, task="", error=failure)
