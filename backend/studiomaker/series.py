"""Projects of the short-drama studio in DynamoDB: a series, its episodes, and every candidate made for it.

One partition per series, so that parallel work on different candidates never overwrites anything:
  meta              the series and its bible (cast, places, plan of episodes)
  ep#001            an episode: script, review, audit and finished video
  take#<target>#<n> one candidate for a target: a character, a place, a line of dialogue or a shot
Targets: character:lin, place:shop, line:1:0:2 (episode, shot, line), shot:1:0 (episode, shot).

The character library (figures.py) uses the same table: a figure is a partition with a "meta" record and takes for the target "figure".
"""
import json
import time
import uuid
from decimal import Decimal
from typing import Literal

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError
from pydantic import BaseModel, Field

from . import config
from .models import ModelId
from .storyboard import AspectRatio, Character, Place, Storyboard

_table = boto3.resource("dynamodb", region_name=config.AWS_REGION).Table(config.SERIES_TABLE)


class EpisodePlan(BaseModel):
    title: str
    synopsis: str = Field(description="What happens, in the series' language: who wants what, what stands in the way, what changes for good")
    hook: str = Field(description="The first three seconds")
    turn: str = Field(description="What the audience believed and what turns out to be true")
    ending: str = Field(description="How the episode ends and which question keeps people watching")


class Actor(BaseModel):
    """A character of the library that plays in a series or video: a copy, so that the library may change later."""
    figure: str                    # id in the library
    style_id: str
    character: Character
    source: str                    # key of its code in the media bucket
    previews: list[str] = []


class Bible(BaseModel):
    """What stays the same through all episodes."""
    title: str
    logline: str = Field(description="One sentence that makes people want to watch, in the series' language")
    storyline: str = Field(description="The arc of the whole series, in its language")
    rule: str = Field(default="", description="The one rule of this world the audience must know, or empty")
    design: str = Field(description="Shared look of the series (English)")
    music: str = Field(default="", description="ID of the listed music mood that suits the series")
    characters: list[Character]
    places: list[Place]
    episodes: list[EpisodePlan]


class Series(BaseModel):
    id: str
    owner: str
    created_at: float
    title: str
    idea: str
    genre_id: str
    style_id: str
    aspect_ratio: AspectRatio = "9:16"
    episode_count: int = Field(default=1, ge=1, le=12)
    seconds: int = Field(default=60, ge=20, le=120)       # per episode
    language: str = "zh-CN"
    model: ModelId = ModelId.CLAUDE
    quality: Literal["standard", "fine", "ultra"] = "fine"
    resolution: Literal["720p", "1080p"] = "1080p"
    fps: Literal[24, 30] = 24
    actors: list[Actor] = []       # from the character library; everybody else is designed for the series
    bible: Bible | None = None
    bible_locked: bool = False
    task: str = ""                 # what a worker is doing for the series as a whole, "" when idle
    error: str | None = None


class Note(BaseModel):
    """One remark of a reviewer, human or not."""
    level: Literal["must", "should", "ok"]      # redo it / better redo it / fine or harmless
    where: str = Field(default="", description="Shot number such as \"3\", or empty for the whole episode")
    text: str = Field(description="What is wrong and how to put it right, in the series' language")


class ScriptReview(BaseModel):
    hook: int = Field(ge=1, le=10, description="Does the opening make people stay?")
    conflict: int = Field(ge=1, le=10, description="Clear wants and obstacles, rising stakes")
    turn: int = Field(ge=1, le=10, description="A surprising but fair reversal")
    dialogue: int = Field(ge=1, le=10, description="Speakable, in character, short, with subtext")
    ending: int = Field(ge=1, le=10, description="Payoff or cliffhanger")
    drawable: int = Field(ge=1, le=10, description="Can be shown with these characters, places and simple acting")
    notes: list[Note]


class Audit(BaseModel):
    passed: bool
    notes: list[Note]
    approved: bool = False         # by a person


class Episode(BaseModel):
    number: int
    storyboard: Storyboard | None = None
    review: ScriptReview | None = None
    locked: bool = False
    audit: Audit | None = None
    video_url: str | None = None
    thumbnail_url: str | None = None
    duration: float | None = None
    task: str = ""
    error: str | None = None


class Take(BaseModel):
    """A candidate. status: queued | drawing | rendering | judging | ... | ready | failed"""
    target: str
    number: int
    status: str = "queued"
    direction: str = ""            # what makes this candidate different
    note: str = ""                 # the user's wish for it
    basis: str = ""                # fingerprint of what it was made from; a different one now means it is out of date
    chosen: bool = False
    chosen_by_user: bool = False
    score: int | None = None
    remarks: str = ""
    previews: list[str] = []       # URLs of pictures, clips or recordings
    source: str = ""               # key of its code in the media bucket
    media: str = ""                # key of its clip or recording; a 3D shot has none until it is rendered in full
    seconds: float | None = None
    error: str | None = None


class Figure(BaseModel):
    """A 3D character of the library."""
    id: str
    owner: str                     # user + OWNED, so that figures and series are listed separately
    created_at: float
    name: str
    style_id: str
    wish: str = ""                 # what the user asked for
    base: str = ""                 # the ready-made character it started from
    model: ModelId = ModelId.CLAUDE
    quality: Literal["standard", "fine", "ultra"] = "fine"
    character: Character | None = None
    cover: str = ""                # picture of the chosen version
    task: str = ""
    error: str | None = None


OWNED = "#figures"


def _item(value: dict) -> dict:
    return json.loads(json.dumps(value), parse_float=Decimal)


def _plain(item: dict) -> dict:
    return json.loads(json.dumps(item, default=float))


def new_id(kind: str = "s") -> str:
    return kind + time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:16]


def _sort_key(record: BaseModel) -> str:
    if isinstance(record, (Series, Figure)):
        return "meta"
    return f"ep#{record.number:03d}" if isinstance(record, Episode) else f"take#{record.target}#{record.number:03d}"


def put(series_id: str, record: Series | Figure | Episode | Take) -> None:
    item = _item(record.model_dump(mode="json")) | {"id": series_id, "sk": _sort_key(record)}
    _table.put_item(Item=item)


def update(series_id: str, record: Series | Figure | Episode | Take, **fields) -> None:
    """Write some fields and mirror them on the record."""
    for name, value in fields.items():
        setattr(record, name, value)
    values = record.model_dump(mode="json", include=set(fields))
    _table.update_item(Key={"id": series_id, "sk": _sort_key(record)},
                       UpdateExpression="SET " + ", ".join(f"#{k} = :{k}" for k in values),
                       ExpressionAttributeNames={f"#{k}": k for k in values},
                       ExpressionAttributeValues=_item({f":{k}": v for k, v in values.items()}))


def _query(series_id: str, prefix: str = "") -> list[dict]:
    condition = Key("id").eq(series_id)
    if prefix:
        condition &= Key("sk").begins_with(prefix)
    items, start = [], {}
    while True:
        page = _table.query(KeyConditionExpression=condition, ConsistentRead=True, **start)
        items += page["Items"]
        if "LastEvaluatedKey" not in page:
            return [_plain(i) for i in items]
        start = {"ExclusiveStartKey": page["LastEvaluatedKey"]}


def _meta(id: str) -> dict | None:
    item = _table.get_item(Key={"id": id, "sk": "meta"}, ConsistentRead=True).get("Item")
    return _plain(item) if item else None


def get(series_id: str) -> Series | None:
    item = _meta(series_id)
    return Series.model_validate(item) if item and not item["owner"].endswith(OWNED) else None


def figure(figure_id: str) -> Figure | None:
    item = _meta(figure_id)
    return Figure.model_validate(item) if item and item["owner"].endswith(OWNED) else None


def episode(series_id: str, number: int) -> Episode | None:
    item = _table.get_item(Key={"id": series_id, "sk": f"ep#{number:03d}"}, ConsistentRead=True).get("Item")
    return Episode.model_validate(_plain(item)) if item else None


def episodes(series_id: str) -> list[Episode]:
    return [Episode.model_validate(i) for i in _query(series_id, "ep#")]


def takes(series_id: str, prefix: str = "") -> list[Take]:
    return [Take.model_validate(i) for i in _query(series_id, f"take#{prefix}")]


def everything(series_id: str) -> tuple[Series | None, list[Episode], list[Take]]:
    items = _query(series_id)
    meta = next((i for i in items if i["sk"] == "meta"), None)
    return (Series.model_validate(meta) if meta else None, [Episode.model_validate(i) for i in items if i["sk"].startswith("ep#")],
            [Take.model_validate(i) for i in items if i["sk"].startswith("take#")])


def add_take(series_id: str, target: str, **fields) -> Take:
    """Append a candidate under the next free number."""
    number = max((t.number for t in takes(series_id, target + "#")), default=0) + 1
    while True:
        take = Take(target=target, number=number, **fields)
        try:
            _table.put_item(Item=_item(take.model_dump(mode="json")) | {"id": series_id, "sk": _sort_key(take)},
                            ConditionExpression="attribute_not_exists(sk)")
            return take
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
            number += 1


def choose(series_id: str, target: str, number: int, by_user: bool) -> Take:
    """Make one candidate the chosen one of its target."""
    found = None
    for take in takes(series_id, target + "#"):
        if take.number == number:
            found = take
            update(series_id, take, chosen=True, chosen_by_user=by_user)
        elif take.chosen:
            update(series_id, take, chosen=False, chosen_by_user=False)
    if not found:
        raise KeyError(target)
    return found


def chosen(series_id: str, prefix: str = "") -> dict[str, Take]:
    return {t.target: t for t in takes(series_id, prefix) if t.chosen}


def _owned(owner: str, limit: int) -> list[dict]:
    found = _table.query(IndexName="by_owner", KeyConditionExpression=Key("owner").eq(owner), ScanIndexForward=False, Limit=limit)
    return [_plain(i) for i in found["Items"]]


def by_owner(owner: str, limit: int = 50) -> list[Series]:
    return [Series.model_validate(i) for i in _owned(owner, limit)]


def figures(user: str, limit: int = 100) -> list[Figure]:
    return [Figure.model_validate(i) for i in _owned(user + OWNED, limit)]


def delete(series_id: str) -> None:
    with _table.batch_writer() as batch:
        for item in _query(series_id):
            batch.delete_item(Key={"id": series_id, "sk": item["sk"]})
