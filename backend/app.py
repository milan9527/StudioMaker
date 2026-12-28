"""StudioMaker API service (Bedrock storyboard + animation render jobs).

Served behind CloudFront at /api/*; the static frontend lives in S3.
Run locally:  uvicorn app:app --port 8000
"""
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from studiomaker import catalog, drama, drama_api, figures_api, music, pipeline, store
from studiomaker.auth import User, current_user
from studiomaker.models import MODELS, ModelError
from studiomaker.director import AutomaticRequest
from studiomaker.storyboard import EMOTIONS, Brief, Storyboard, generate_storyboard

MAX_ACTIVE_JOBS_PER_USER = 3


app = FastAPI(title="StudioMaker API", docs_url="/api/docs", openapi_url="/api/openapi.json")
app.include_router(drama_api.router)
app.include_router(figures_api.router)


class RenderRequest(BaseModel):
    storyboard: Storyboard
    settings: store.RenderSettings = Field(default_factory=store.RenderSettings)


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/me")
def me(user: User = Depends(current_user)):
    return {"sub": user.sub, "username": user.username}


@app.get("/api/catalog")
def get_catalog(user: User = Depends(current_user)):
    return {"templates": catalog.TEMPLATES, "styles": [s.model_dump(exclude={"brief"}) for s in catalog.STYLES],
            "voices": catalog.VOICES, "models": MODELS, "music": catalog.MUSIC,
            "ambience": catalog.AMBIENCE, "emotions": [{"id": id, "name": name} for id, (name, _) in EMOTIONS.items()]}


@app.post("/api/storyboard", response_model=Storyboard)
def create_storyboard(brief: Brief, user: User = Depends(current_user)):
    try:
        return generate_storyboard(brief)
    except ModelError as e:
        raise HTTPException(status_code=502, detail=str(e))


def _own_job(job_id: str, user: User) -> store.Job:
    job = store.get_job(job_id)
    if not job or job.owner != user.sub:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


def _check_capacity(user: User) -> None:
    active = [j for j in store.list_jobs(user.sub) if j.status not in ("done", "failed")]
    if len(active) >= MAX_ACTIVE_JOBS_PER_USER:
        raise HTTPException(status_code=429, detail=f"最多同时制作 {MAX_ACTIVE_JOBS_PER_USER} 个视频，请等待完成")


def _check_voice(settings: store.OutputSettings) -> None:
    if settings.voice != "auto" and not catalog.find_voice(settings.voice):
        raise HTTPException(status_code=400, detail="Unknown voice")
    if settings.music not in ("auto", "off") and settings.music not in music.MOODS:
        raise HTTPException(status_code=400, detail="Unknown music")


@app.post("/api/jobs/automatic", response_model=store.Job, status_code=202)
def create_automatic_job(req: AutomaticRequest, user: User = Depends(current_user)):
    _check_voice(req.output)
    _check_capacity(user)
    try:
        return pipeline.start_automatic_job(req.idea, owner=user.sub, output=req.output)
    except ValueError as e:        # a character that cannot be used
        raise HTTPException(status_code=400, detail=str(e)) from e


@app.post("/api/jobs", response_model=store.Job)
def create_job(req: RenderRequest, user: User = Depends(current_user)):
    if not req.storyboard.shots or len(req.storyboard.shots) > 12:
        raise HTTPException(status_code=400, detail="Storyboard needs 1-12 shots")
    _check_voice(req.settings)
    drama.settle_sound(req.storyboard)
    if req.storyboard.kind == "drama":
        try:
            drama.settle(req.storyboard)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        if catalog.is_realistic(req.storyboard.style_id):
            raise HTTPException(status_code=400, detail="短剧使用动画风格，请更换视觉风格")
    _check_capacity(user)
    return pipeline.start_job(req.storyboard, owner=user.sub, settings=req.settings)


@app.get("/api/jobs", response_model=list[store.Job])
def list_jobs(user: User = Depends(current_user)):
    return store.list_jobs(user.sub)


@app.get("/api/jobs/{job_id}", response_model=store.Job)
def get_job(job_id: str, user: User = Depends(current_user)):
    return _own_job(job_id, user)


@app.post("/api/jobs/{job_id}/retry", response_model=store.Job)
def retry_job(job_id: str, user: User = Depends(current_user)):
    job = _own_job(job_id, user)
    if job.status == "failed":
        _check_capacity(user)
    return pipeline.retry_job(job)


@app.delete("/api/jobs/{job_id}", status_code=204)
def delete_job(job_id: str, user: User = Depends(current_user)):
    job = _own_job(job_id, user)
    if job.status not in ("done", "failed"):
        raise HTTPException(status_code=409, detail="渲染中的作品不能删除，请等待完成")
    pipeline.delete_job(job)
