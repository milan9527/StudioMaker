"""HTTP API of the short-drama studio (/api/dramas). Steps are queued for the worker; the page polls the series."""
import json
import re
import time
from typing import Literal

import boto3
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import catalog, config, drama, figures, series
from .auth import User, current_user
from .genres import GENRE_BY_ID, GENRES
from .models import ModelId
from .series import Bible, Episode, Series
from .storyboard import AspectRatio, Storyboard

router = APIRouter(prefix="/api/dramas")
_sqs = boto3.client("sqs", region_name=config.AWS_REGION)
_s3 = boto3.client("s3", region_name=config.AWS_REGION)
MAX_BUSY = 3                 # series of one user that may be in production at the same time
MAX_TAKES = 4                # candidates per target and request


class NewSeries(BaseModel):
    idea: str = Field(min_length=4, max_length=4000)
    genre_id: str
    style_id: str
    aspect_ratio: AspectRatio = "9:16"
    episode_count: int = Field(default=1, ge=1, le=12)
    seconds: int = Field(default=60, ge=20, le=120)
    model: ModelId = ModelId.CLAUDE
    quality: Literal["standard", "fine", "ultra"] = "fine"
    resolution: Literal["720p", "1080p"] = "1080p"
    actors: list[str] = Field(default=[], max_length=4)        # characters of the library who play in it
    auto: bool = False        # carry on to the finished episodes without stopping


class StepRequest(BaseModel):
    step: Literal["develop", "draw", "write", "speak", "shoot", "finish", "audit", "assemble", "auto"]
    number: int | None = Field(default=None, ge=1, le=12)          # episode
    targets: list[str] | None = Field(default=None, max_length=60)
    count: int = Field(default=0, ge=0, le=MAX_TAKES)
    note: str = Field(default="", max_length=500)


class Choice(BaseModel):
    target: str
    number: int


class Changes(BaseModel):
    """What a person may edit: the bible, or the script of an episode."""
    bible: Bible | None = None
    number: int | None = None
    storyboard: Storyboard | None = None
    locked: bool | None = None
    approved: bool | None = None


def _own(series_id: str, user: User) -> Series:
    s = series.get(series_id)
    if not s or s.owner != user.sub:
        raise HTTPException(status_code=404, detail="没有找到这部短剧")
    return s


def _view(series_id: str) -> dict:
    s, episodes, takes = series.everything(series_id)
    return {"series": s, "episodes": episodes, "takes": [t.model_dump(exclude={"source", "media"}) for t in takes]}


def _busy(s: Series) -> bool:
    return bool(s.task) or any(e.task for e in series.episodes(s.id))


def _queue(s: Series, step: str, **args) -> None:
    record = series.episode(s.id, args["number"]) if "number" in args else s
    if not record:
        raise HTTPException(status_code=404, detail="没有这一集")
    series.update(s.id, record, task=step, error=None)
    try:
        _sqs.send_message(QueueUrl=config.JOBS_QUEUE_URL, MessageBody=json.dumps({"series": s.id, "step": step, "args": args}))
    except Exception:
        series.update(s.id, record, task="", error="任务提交失败，请重试")
        raise


def _styles() -> dict[str, catalog.Style]:
    """Styles in which characters can act."""
    suited = {style for genre in GENRES for style in genre.styles}
    return {s.id: s for s in [*catalog.DRAMA_STYLES, *catalog.STYLES] if s.id in suited}


@router.get("/options")
def options(user: User = Depends(current_user)):
    return {"genres": [g.model_dump(include={"id", "name", "description", "styles", "example"}) for g in GENRES],
            "styles": [s.model_dump(exclude={"brief"}) for s in _styles().values()]}


@router.get("")
def list_series(user: User = Depends(current_user)):
    return series.by_owner(user.sub)


@router.post("", status_code=201)
def create(req: NewSeries, user: User = Depends(current_user)):
    if req.genre_id not in GENRE_BY_ID or req.style_id not in _styles():
        raise HTTPException(status_code=400, detail="请选择剧情风格和画风")
    if sum(_busy(s) for s in series.by_owner(user.sub, 10)) >= MAX_BUSY:
        raise HTTPException(status_code=429, detail=f"最多同时制作 {MAX_BUSY} 部短剧，请等待完成")
    s = Series(id=series.new_id(), owner=user.sub, created_at=time.time(), title=req.idea.strip()[:40], **req.model_dump(exclude={"auto", "actors"}))
    try:
        s.actors = figures.hire(req.actors, user.sub, f"media/series/{s.id}")
        if any(a.style_id != s.style_id for a in s.actors):
            raise ValueError("画风需要和选用的 3D 角色一致")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    series.put(s.id, s)
    _queue(s, "auto" if req.auto else "develop")
    return _view(s.id)


@router.get("/{series_id}")
def get(series_id: str, user: User = Depends(current_user)):
    _own(series_id, user)
    return _view(series_id)


@router.post("/{series_id}/steps", status_code=202)
def start(series_id: str, req: StepRequest, user: User = Depends(current_user)):
    s = _own(series_id, user)
    if _busy(s):
        raise HTTPException(status_code=409, detail="正在制作，请等这一步完成")
    args: dict = {}
    if req.step in ("write", "speak", "shoot", "finish", "audit", "assemble"):
        if not req.number:
            raise HTTPException(status_code=400, detail="请指定第几集")
        args["number"] = req.number
    if req.step != "develop" and not s.bible and req.step != "auto":
        raise HTTPException(status_code=409, detail="请先完成策划")
    if req.step in ("draw", "speak", "shoot"):
        args["count"] = req.count
    if req.step == "shoot":
        if req.targets:
            args["indexes"] = [int(t.split(":")[2]) for t in req.targets if re.fullmatch(rf"shot:{req.number}:\d+", t)]
    elif req.step in ("draw", "speak") and req.targets:
        args["targets"] = req.targets
    if req.step == "auto" and req.number:
        args = {"numbers": [req.number]}
    if req.step in ("develop", "write", "draw", "shoot") and req.note:
        args["note"] = req.note.strip()
    _queue(s, req.step, **args)
    return _view(s.id)


@router.post("/{series_id}/choose")
def choose(series_id: str, req: Choice, user: User = Depends(current_user)):
    _own(series_id, user)
    take = next((t for t in series.takes(series_id, req.target + "#") if t.number == req.number), None)
    if not take or take.status != "ready":
        raise HTTPException(status_code=404, detail="这个版本还不能选用")
    series.choose(series_id, req.target, req.number, by_user=True)
    return _view(series_id)


@router.patch("/{series_id}")
def edit(series_id: str, req: Changes, user: User = Depends(current_user)):
    s = _own(series_id, user)
    if _busy(s):
        raise HTTPException(status_code=409, detail="正在制作，暂时不能修改")
    try:
        if req.bible:
            drama.settle_cast(req.bible.characters, s.language)
            drama.check_ids([p.id for p in req.bible.places], "场景")
            if not req.bible.places or len(req.bible.episodes) != s.episode_count:
                raise ValueError("场景或分集不完整")
            series.update(s.id, s, bible=req.bible, title=req.bible.title)
        if req.number:
            e = series.episode(s.id, req.number)
            if not e:
                raise HTTPException(status_code=404, detail="没有这一集")
            if req.storyboard:
                if not s.bible:
                    raise ValueError("请先完成策划")
                req.storyboard.characters, req.storyboard.places, req.storyboard.kind = s.bible.characters, s.bible.places, "drama"
                if not 1 <= len(req.storyboard.shots) <= 20:
                    raise ValueError("每集需要 1–20 个镜头")
                series.update(s.id, e, storyboard=drama.settle(drama.settle_sound(req.storyboard)), audit=None)
            if req.locked is not None:
                series.update(s.id, e, locked=req.locked)
            if req.approved is not None and e.audit:
                series.update(s.id, e, audit=e.audit.model_copy(update={"approved": req.approved}))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _view(s.id)


@router.delete("/{series_id}", status_code=204)
def delete(series_id: str, user: User = Depends(current_user)):
    s = _own(series_id, user)
    if _busy(s):
        raise HTTPException(status_code=409, detail="正在制作，请等这一步完成后再删除")
    for prefix in (f"media/series/{s.id}/", f"work/{s.id}/"):
        for page in _s3.get_paginator("list_objects_v2").paginate(Bucket=config.MEDIA_BUCKET, Prefix=prefix):
            if keys := [{"Key": o["Key"]} for o in page.get("Contents", [])]:
                _s3.delete_objects(Bucket=config.MEDIA_BUCKET, Delete={"Objects": keys})
    series.delete(s.id)
