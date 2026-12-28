"""The library of 3D characters: designed once, then cast in any number of dramas and videos.

A figure is made like a character of a drama (studio3d.py): the model invents it from the user's wish, models several versions, and the best one
or the one a person picks is kept. READY are the characters that come with the site; anyone may use them or start from them.
"""
import json
import re
from pathlib import Path

import boto3

from . import catalog, config, drama, series
from .series import Actor
from .storyboard import Character

FOLDER = Path(__file__).parent / "figures"
READY = {f["id"]: f for f in json.loads((FOLDER / "ready.json").read_text(encoding="utf-8"))} if config.RENDER_POOLS else {}
TARGET = "figure"              # of its takes
_s3 = boto3.client("s3", region_name=config.AWS_REGION)


def key(figure_id: str, name: str) -> str:
    return f"media/figures/{figure_id}/{name}"


def _read(name: str) -> str:
    return _s3.get_object(Bucket=config.MEDIA_BUCKET, Key=name)["Body"].read().decode()


def _put_code(name: str, code: str) -> str:
    _s3.put_object(Bucket=config.MEDIA_BUCKET, Key=name, Body=code.encode(), ContentType="text/plain; charset=utf-8")
    return name


def ready_code(figure_id: str) -> str:
    return (FOLDER / f"{figure_id}.py").read_text(encoding="utf-8")


# ---------------------------------------------------------------- casting
def renamed(code: str, old: str, new: str) -> str:
    """The script of a character under another id."""
    return re.sub(rf"\bbuild_{re.escape(old)}\b", f"build_{new}", re.sub(rf"(make_doll\(\s*(?:name\s*=\s*)?)([\"']){re.escape(old)}\2", rf'\g<1>"{new}"', code))


def lend(figure_id: str, user: str, folder: str) -> Actor:
    """A copy of a library character for a series or video, whose files live in folder. Raises KeyError if the user has no such character."""
    if ready := READY.get(figure_id):
        code, pictures, character = ready_code(figure_id), ready["previews"], Character.model_validate(ready["character"])
        style, copies = ready["style_id"], []
        for i, url in enumerate(u for u in pictures if u.endswith(".jpg")):
            name = f"{folder}/actor-{figure_id}-{i}.jpg"
            _s3.put_object(Bucket=config.MEDIA_BUCKET, Key=name, Body=(FOLDER / url[1:]).read_bytes(), ContentType="image/jpeg")
            copies.append("/" + name)
    else:
        figure = series.figure(figure_id)
        take = series.chosen(figure_id, TARGET).get(TARGET) if figure and figure.owner == user + series.OWNED else None
        if not take:
            raise KeyError(figure_id)
        code, character, style = _read(take.source), figure.character, figure.style_id
        copies = []
        for i, url in enumerate(u for u in take.previews if u.endswith(".jpg")):
            name = f"{folder}/actor-{figure_id}-{i}.jpg"
            _s3.copy_object(Bucket=config.MEDIA_BUCKET, Key=name, CopySource={"Bucket": config.MEDIA_BUCKET, "Key": url[1:]})
            copies.append("/" + name)
    return Actor(figure=figure_id, style_id=style, character=character, source=_put_code(f"{folder}/actor-{figure_id}.txt", code), previews=copies)


def hire(figure_ids: list[str], user: str, folder: str) -> list[Actor]:
    """Library characters for one production: all of one style, each with an id of its own. Raises ValueError with a message for the user."""
    try:
        actors = [lend(id, user, folder) for id in dict.fromkeys(figure_ids)]
    except KeyError as exc:
        raise ValueError("选择的 3D 角色不存在，或还没有做好") from exc
    if any(catalog.is_human(a.style_id) for a in actors):
        raise ValueError("写实国漫角色暂时还不能用于短剧和视频")
    if len({a.style_id for a in actors}) > 1:
        raise ValueError("同一部作品的 3D 角色需要是同一种画风")
    taken: set[str] = set()
    for actor in actors:
        old, new, n = actor.character.id, actor.character.id, 2
        while new in taken:
            new, n = f"{old}{n}", n + 1
        taken.add(new)
        if new != old:
            actor.source = _put_code(actor.source.replace(".txt", f"-{new}.txt"), renamed(_read(actor.source), old, new))
            actor.character = actor.character.model_copy(update={"id": new})
    return actors


def describe(actors: list[Actor]) -> list[dict]:
    """For the writers."""
    return [a.character.model_dump(include={"id", "name", "gender", "voice", "look", "energy"}) for a in actors]


def settle(characters: list[Character], actors: list[Actor]) -> list[Character]:
    """The cast with the library characters exactly as they are in the library, whatever the writer made of them."""
    theirs = {a.character.id: a.character for a in actors}
    written = {c.id: c for c in characters}
    return ([c.model_copy(update={"energy": written[id].energy, "habit": written[id].habit} if id in written else {}) for id, c in theirs.items()]
            + [c for c in characters if c.id not in theirs])[:drama.MAX_CHARACTERS]
