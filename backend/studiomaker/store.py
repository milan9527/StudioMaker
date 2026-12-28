"""Job state in DynamoDB, shared by the API and worker services."""
import json
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key
from typing import Literal

from pydantic import BaseModel, Field

from . import config
from .models import ModelId
from .storyboard import Storyboard
from .series import Actor


# quality tier -> (reasoning effort, keyframe review rounds)
QUALITY = {"standard": ("medium", 0), "fine": ("high", 1), "ultra": ("xhigh", 2)}


class OutputSettings(BaseModel):
    model: ModelId = ModelId.CLAUDE
    look: Literal["auto", "animation", "realistic"] = "auto"    # automatic jobs: who picks between 2D and 3D
    resolution: Literal["720p", "1080p"] = "1080p"
    fps: Literal[24, 30] = 30
    quality: Literal["standard", "fine", "ultra"] = "fine"
    voice: str = "auto"                                # voice id from the catalog, or "auto"
    kind: Literal["auto", "narrated", "drama"] = "auto"         # automatic jobs: narrated video or short drama
    music: str = "auto"                                # mood id, "auto" (the storyboard's choice) or "off"
    sounds: bool = True                                # effects and ambience
    actors: list[str] = Field(default=[], max_length=4)         # automatic jobs: characters of the library who appear


class RenderSettings(OutputSettings):
    narration: bool = True
    speech_rate: int = Field(default=100, ge=70, le=140)  # percent
    subtitles: bool = True
    subtitle_size: Literal["s", "m", "l"] = "m"


class ShotState(BaseModel):
    status: str = "pending"         # pending | voice | writing animation | rendering | ... | done | failed
    error: str | None = None


class Job(BaseModel):
    id: str
    owner: str = ""                 # Cognito user sub
    status: str = "queued"          # queued | planning | rendering | composing | done | failed
    mode: str = "animation"
    requirements: str | None = None  # original request for automatic jobs; retained for planning retries
    settings: RenderSettings = Field(default_factory=RenderSettings)
    created_at: float
    storyboard: Storyboard
    shots: list[ShotState]
    actors: list[Actor] = []        # copies of the library characters
    error: str | None = None
    video_url: str | None = None
    thumbnail_url: str | None = None
    duration: float | None = None


_table = boto3.resource("dynamodb", region_name=config.AWS_REGION).Table(config.JOBS_TABLE)


def _to_item(value):
    return json.loads(json.dumps(value), parse_float=Decimal)


def _from_item(item: dict) -> Job:
    return Job.model_validate(json.loads(json.dumps(item, default=float)))


def put_job(job: Job) -> None:
    _table.put_item(Item=_to_item(job.model_dump()))


def get_job(job_id: str) -> Job | None:
    item = _table.get_item(Key={"id": job_id}, ConsistentRead=True).get("Item")
    return _from_item(item) if item else None


def list_jobs(owner: str, limit: int = 30) -> list[Job]:
    resp = _table.query(IndexName="by_owner", KeyConditionExpression=Key("owner").eq(owner),
                        ScanIndexForward=False, Limit=limit)
    jobs = []
    for item in resp["Items"]:
        try:
            jobs.append(_from_item(item))
        except ValueError:  # job from an older storyboard schema
            continue
    return jobs


def update_job(job_id: str, **fields) -> None:
    names = {f"#{k}": k for k in fields}
    values = {f":{k}": _to_item(v) for k, v in fields.items()}
    _table.update_item(
        Key={"id": job_id},
        UpdateExpression="SET " + ", ".join(f"#{k} = :{k}" for k in fields),
        ExpressionAttributeNames=names, ExpressionAttributeValues=values,
    )


def update_shot(job_id: str, index: int, status: str, error: str | None = None) -> None:
    # Per-element update so parallel shots don't overwrite each other
    _table.update_item(
        Key={"id": job_id},
        UpdateExpression=f"SET shots[{index}] = :s",
        ExpressionAttributeValues={":s": {"status": status, "error": error}},
    )


def delete_job(job_id: str) -> None:
    _table.delete_item(Key={"id": job_id})
