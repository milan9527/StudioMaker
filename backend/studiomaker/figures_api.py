"""HTTP API of the 3D character library (/api/figures). Characters are made by the worker; the page polls them."""
import time
from typing import Literal

import boto3
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import catalog, config, modeling, series
from .auth import User, current_user
from .figures import READY, TARGET, key
from .models import ModelId
from .series import Figure

router = APIRouter(prefix="/api/figures")
_s3 = boto3.client("s3", region_name=config.AWS_REGION)
MAX_BUSY = 3                 # characters of one user in production at the same time
MAX_VERSIONS = 4


class NewFigure(BaseModel):
    wish: str = Field(min_length=2, max_length=2000)
    name: str = Field(default="", max_length=20)
    style_id: str = ""                                  # of the ready-made character if it starts from one
    base: str = ""                                      # ready-made character to start from
    model: ModelId = ModelId.CLAUDE
    quality: Literal["standard", "fine", "ultra"] = "fine"
    count: int = Field(default=0, ge=0, le=MAX_VERSIONS)


class FromDrama(BaseModel):
    """Keep a character that was designed for a drama."""
    series_id: str
    character_id: str


class StepRequest(BaseModel):
    step: Literal["draw", "film"]
    note: str = Field(default="", max_length=500)
    count: int = Field(default=0, ge=0, le=MAX_VERSIONS)


class Choice(BaseModel):
    number: int


class Changes(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=20)
    voice: str | None = None


def _own(figure_id: str, user: User) -> Figure:
    f = series.figure(figure_id)
    if not f or f.owner != user.sub + series.OWNED:
        raise HTTPException(status_code=404, detail="没有找到这个角色")
    return f


def _view(f: Figure) -> dict:
    return {"figure": f, "takes": [t.model_dump(exclude={"source", "media"}) for t in series.takes(f.id)]}


def _queue(f: Figure, step: str, **args) -> None:
    series.update(f.id, f, task=step, error=None)
    try:
        modeling.submit({"figure": f.id, "step": step, "args": args})
    except Exception:
        series.update(f.id, f, task="", error="任务提交失败，请重试")
        raise


def _check_capacity(user: User) -> None:
    if not config.MODEL_QUEUE_URL:
        raise HTTPException(status_code=503, detail="3D 建模服务还没有开通")
    if sum(bool(f.task) for f in series.figures(user.sub)) >= MAX_BUSY:
        raise HTTPException(status_code=429, detail=f"最多同时制作 {MAX_BUSY} 个角色，请等待完成")


@router.get("/options")
def options(user: User = Depends(current_user)):
    return {"ready": list(READY.values()), "styles": [s.model_dump(exclude={"brief"}) for s in [*catalog.HUMAN_STYLES, *catalog.DRAMA_STYLES]], "custom": bool(config.MODEL_QUEUE_URL)}


@router.get("")
def list_figures(user: User = Depends(current_user)):
    own = series.figures(user.sub)
    if any(f.task for f in own):
        modeling.wake()
    return own


@router.post("", status_code=201)
def create(req: NewFigure, user: User = Depends(current_user)):
    base = READY.get(req.base)
    if req.base and not base:
        raise HTTPException(status_code=400, detail="没有这个现成角色")
    style = base["style_id"] if base else req.style_id
    if style not in {s.id for s in [*catalog.HUMAN_STYLES, *catalog.DRAMA_STYLES]}:
        raise HTTPException(status_code=400, detail="请选择画风")
    _check_capacity(user)
    f = Figure(id=series.new_id("c"), owner=user.sub + series.OWNED, created_at=time.time(), name=req.name.strip() or (base["character"]["name"] if base else ""), wish=req.wish.strip(),
               style_id=style, base=req.base, model=req.model, quality=req.quality)
    series.put(f.id, f)
    _queue(f, "design", count=req.count)
    return _view(f)


@router.post("/from-drama", status_code=201)
def keep(req: FromDrama, user: User = Depends(current_user)):
    s = series.get(req.series_id)
    if not s or s.owner != user.sub or not s.bible:
        raise HTTPException(status_code=404, detail="没有找到这部短剧")
    character = next((c for c in s.bible.characters if c.id == req.character_id), None)
    take = series.chosen(s.id, f"character:{req.character_id}").get(f"character:{req.character_id}")
    if not character or not take:
        raise HTTPException(status_code=409, detail="请先选定这个角色的造型")
    if s.style_id not in {x.id for x in catalog.DRAMA_STYLES}:
        raise HTTPException(status_code=400, detail="只有 3D 画风的角色可以存入角色库")
    f = Figure(id=series.new_id("c"), owner=user.sub + series.OWNED, created_at=time.time(), name=character.name, wish=f"来自短剧《{s.title}》", style_id=s.style_id, model=s.model,
               quality=s.quality, character=character)
    copy = lambda source, name: _s3.copy_object(Bucket=config.MEDIA_BUCKET, Key=key(f.id, name), CopySource={"Bucket": config.MEDIA_BUCKET, "Key": source}) and key(f.id, name)
    pictures = [u for u in take.previews if u.endswith(".jpg")]
    previews = ["/" + copy(u[1:], f"1-{i}.jpg") for i, u in enumerate(pictures)]
    f.cover = previews[min(1, len(previews) - 1)] if previews else ""
    series.put(f.id, f)
    series.add_take(f.id, TARGET, status="ready", source=copy(take.source, "1.txt"), previews=previews, score=take.score, remarks=take.remarks, chosen=True, chosen_by_user=True)
    return _view(f)


@router.get("/{figure_id}")
def get(figure_id: str, user: User = Depends(current_user)):
    f = _own(figure_id, user)
    if f.task:
        modeling.wake()
    return _view(f)


@router.post("/{figure_id}/steps", status_code=202)
def start(figure_id: str, req: StepRequest, user: User = Depends(current_user)):
    f = _own(figure_id, user)
    if f.task:
        raise HTTPException(status_code=409, detail="正在制作，请等这一步完成")
    _check_capacity(user)
    if req.step == "film":
        if TARGET not in series.chosen(f.id, TARGET):
            raise HTTPException(status_code=409, detail="请先选定一个版本")
        _queue(f, "film")
    else:
        _queue(f, "draw", count=req.count, note=req.note.strip())
    return _view(f)


@router.post("/{figure_id}/choose")
def choose(figure_id: str, req: Choice, user: User = Depends(current_user)):
    f = _own(figure_id, user)
    take = next((t for t in series.takes(f.id, TARGET) if t.number == req.number), None)
    if not take or take.status != "ready":
        raise HTTPException(status_code=404, detail="这个版本还不能选用")
    series.choose(f.id, TARGET, req.number, by_user=True)
    pictures = [u for u in take.previews if u.endswith(".jpg")]
    series.update(f.id, f, cover=pictures[min(1, len(pictures) - 1)])
    return _view(f)


@router.patch("/{figure_id}")
def edit(figure_id: str, req: Changes, user: User = Depends(current_user)):
    f = _own(figure_id, user)
    if f.task or not f.character:
        raise HTTPException(status_code=409, detail="正在制作，暂时不能修改")
    changes = {}
    if req.name and req.name.strip():
        changes["name"] = req.name.strip()
    if req.voice:
        if not catalog.find_voice(req.voice):
            raise HTTPException(status_code=400, detail="没有这个声音")
        changes["voice"] = req.voice
    series.update(f.id, f, character=f.character.model_copy(update=changes), name=changes.get("name", f.name))
    return _view(f)


@router.delete("/{figure_id}", status_code=204)
def delete(figure_id: str, user: User = Depends(current_user)):
    f = _own(figure_id, user)
    if f.task:
        raise HTTPException(status_code=409, detail="正在制作，请等这一步完成后再删除")
    for page in _s3.get_paginator("list_objects_v2").paginate(Bucket=config.MEDIA_BUCKET, Prefix=key(f.id, "")):
        if keys := [{"Key": o["Key"]} for o in page.get("Contents", [])]:
            _s3.delete_objects(Bucket=config.MEDIA_BUCKET, Delete={"Objects": keys})
    series.delete(f.id)
