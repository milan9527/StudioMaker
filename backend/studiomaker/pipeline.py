"""Render jobs: storyboard -> per-shot visuals + narration (parallel) -> segments -> final video.

The API enqueues jobs on SQS; the worker service runs them. Finished segments are kept
in S3 so a retry (on any worker) only re-renders the shots that failed.
"""
import json
import shutil
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

from . import animator, catalog, compose, config, director, narration, realistic, renderer, store
from .store import QUALITY, Job, RenderSettings, ShotState
from .storyboard import Storyboard

_sqs = boto3.client("sqs", region_name=config.AWS_REGION)
_s3 = boto3.client("s3", region_name=config.AWS_REGION)


def _work_key(job_id: str, name: str) -> str:
    return f"work/{job_id}/{name}"


def _media_key(job_id: str, name: str) -> str:
    # CloudFront forwards the full path, so /media/jobs/<id>/x maps to key media/jobs/<id>/x
    return f"media/jobs/{job_id}/{name}"


def _enqueue(job_id: str) -> None:
    try:
        _sqs.send_message(QueueUrl=config.JOBS_QUEUE_URL, MessageBody=json.dumps({"job_id": job_id}))
    except Exception:
        store.update_job(job_id, status="failed", error="任务提交失败，请重试")
        raise


def start_automatic_job(idea: str, owner: str, output: director.OutputSettings) -> Job:
    job_id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex
    # An empty board keeps existing clients able to display queued jobs. Only the worker plans it.
    placeholder = Storyboard(title=idea[:60], language="zh-CN", voice_gender="female",
                             aspect_ratio="16:9", design="", shots=[])
    job = Job(id=job_id, owner=owner, created_at=time.time(), mode="automatic",
              requirements=idea, storyboard=placeholder, shots=[],
              settings=RenderSettings(**output.model_dump()))
    store.put_job(job)
    _enqueue(job.id)
    return job


def start_job(storyboard: Storyboard, owner: str, settings: RenderSettings) -> Job:
    job_id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex
    job = Job(id=job_id, owner=owner, created_at=time.time(), storyboard=storyboard, settings=settings,
              shots=[ShotState() for _ in storyboard.shots])
    store.put_job(job)
    _enqueue(job_id)
    return job


def retry_job(job: Job) -> Job:
    """Re-queue a failed job; shots already done are reused from S3."""
    if job.status != "failed":
        return job
    job.shots = [s if s.status == "done" else ShotState() for s in job.shots]
    job.status, job.error = "queued", None
    store.put_job(job)
    _enqueue(job.id)
    return job


def delete_job(job: Job) -> None:
    """Remove a finished job and all of its files."""
    for prefix in (f"media/jobs/{job.id}/", f"work/{job.id}/"):
        keys = [{"Key": o["Key"]} for page in _s3.get_paginator("list_objects_v2").paginate(
            Bucket=config.MEDIA_BUCKET, Prefix=prefix) for o in page.get("Contents", [])]
        for i in range(0, len(keys), 1000):
            _s3.delete_objects(Bucket=config.MEDIA_BUCKET, Delete={"Objects": keys[i:i + 1000]})
    store.delete_job(job.id)


def _approve(gpu: realistic.Renderer, first: tuple[list, str], review, rounds: int, size: tuple, status, args: dict) -> str:
    """Render test stills of a script, let the model fix and improve it, and return the last version that rendered."""
    (messages, script), approved, reviews, fixes = first, None, 0, 0
    while True:
        status("test render")
        errors, stills = gpu.stills(script, *size)
        if errors:
            if fixes == config.MAX_FIX_ATTEMPTS + 1:
                if approved:
                    return approved
                raise RuntimeError("; ".join(errors[:3]))
            fixes += 1
            status(f"fixing ({fixes})")
            messages, script = realistic.fix_errors(messages, errors, **args)
            continue
        approved = script
        if reviews == rounds:
            return approved
        reviews += 1
        status("reviewing")
        messages, revised = review(messages, stills, **args)
        if revised is None:
            return approved
        script = revised


def _build_set(job: Job) -> str:
    """Model the places and props that recur in the video once, so that every shot shows the same ones."""
    key = _work_key(job.id, "set.py")
    try:       # a retry must match the shots that are already finished
        return _s3.get_object(Bucket=config.MEDIA_BUCKET, Key=key)["Body"].read().decode()
    except ClientError:
        pass
    waiting = [i for i, shot in enumerate(job.shots) if shot.status != "done"]
    if len(waiting) < 2 or len(waiting) < len(job.shots):
        return ""
    for index in waiting:
        store.update_shot(job.id, index, "building set")
    size = (4.0, *config.RESOLUTIONS[job.storyboard.aspect_ratio])
    effort, _ = QUALITY[job.settings.quality]
    args = dict(effort=effort, model=job.settings.model)
    gpu = realistic.Renderer(f"{job.id}-set", f"work/{job.id}/render", preview=True)
    try:
        code = _approve(gpu, realistic.write_set(job.storyboard, **args), realistic.review_set, 1, size, lambda text: None, args)
    except Exception:      # the shots can still be built separately, only less alike
        traceback.print_exc()
        return ""
    finally:
        gpu.close()
    _s3.put_object(Bucket=config.MEDIA_BUCKET, Key=key, Body=code.encode(), ContentType="text/x-python; charset=utf-8")
    return code


def _animate_realistic(job: Job, index: int, duration: float, clip: Path, library: str = "") -> str:
    """The model builds a Blender scene, checks test stills, and only then is the full shot path-traced."""
    sb, settings = job.storyboard, job.settings
    size = (duration, *config.RESOLUTIONS[sb.aspect_ratio])
    effort, review_rounds = QUALITY[settings.quality]
    args = dict(effort=effort, model=settings.model)
    gpu = realistic.Renderer(f"{job.id}-{index}", f"work/{job.id}/render", library)   # starts when first used

    def status(text: str) -> None:
        store.update_shot(job.id, index, text)

    try:
        status("modeling")
        first = realistic.write_shot(sb, index, *size, **args, library=library)
        # stills are cheap next to the full render: always review at least once
        script = _approve(gpu, first, realistic.review, review_rounds + 1, size, status, args)
        status("rendering 0%")
        last = [0.0]

        def progress(percent: int) -> None:
            if time.time() - last[0] > 20:
                last[0] = time.time()
                status(f"rendering {percent}%")

        errors = gpu.render(script, duration, *config.output_size(sb.aspect_ratio, settings.resolution), clip,
                            fps=settings.fps, quality=settings.quality, on_progress=progress)
        if errors:
            raise RuntimeError("; ".join(errors[:3]))
        return script
    finally:
        gpu.close()


def _animate(job: Job, index: int, duration: float, clip: Path) -> str:
    """Use the same model to write the shot, fix render errors and review keyframes."""
    sb, settings = job.storyboard, job.settings
    width, height = config.RESOLUTIONS[sb.aspect_ratio]          # CSS layout size
    scale = 1.5 if settings.resolution == "1080p" else 1.0       # output pixels = CSS * scale
    effort, review_rounds = QUALITY[settings.quality]

    def render(doc: str, out: Path) -> renderer.RenderResult:
        return renderer.render(doc, duration, width, height, out, fps=settings.fps, scale=scale)

    store.update_shot(job.id, index, "writing animation")
    messages, html = animator.write_shot(sb, index, duration, width, height, effort=effort, model=settings.model)
    result = None
    for attempt in range(config.MAX_FIX_ATTEMPTS + 1):
        store.update_shot(job.id, index, "rendering")
        result = render(html, clip)
        if not result.errors:
            break
        if attempt == config.MAX_FIX_ATTEMPTS:
            raise RuntimeError("; ".join(result.errors[:3]))
        store.update_shot(job.id, index, f"fixing ({attempt + 1})")
        messages, html = animator.fix_errors(messages, result.errors, effort=effort, model=settings.model)

    for _ in range(review_rounds):
        store.update_shot(job.id, index, "reviewing")
        messages, revised = animator.review(messages, result.keyframes, effort=effort, model=settings.model)
        if revised is None:
            break
        store.update_shot(job.id, index, "re-rendering")
        retry = render(revised, clip.with_suffix(".rev.mp4"))
        if retry.errors:  # keep the version that rendered cleanly
            break
        clip.with_suffix(".rev.mp4").replace(clip)
        html, result = revised, retry
    return html


def _render_shot(job: Job, index: int, work: Path, voice: narration.Narration, library: str = "") -> Path:
    sb, settings = job.storyboard, job.settings
    shot = sb.shots[index]
    segment = work / f"segment_{index}.mp4"
    if job.shots[index].status == "done":  # finished in a previous run
        try:
            _s3.download_file(config.MEDIA_BUCKET, _work_key(job.id, segment.name), str(segment))
            return segment
        except ClientError:
            pass  # segment expired or missing; render again

    voice_over = None
    if settings.narration and shot.narration.strip():
        # Narration first: the shot lasts as long as its voice-over
        store.update_shot(job.id, index, "voice")
        voice_over = voice.line(index)
        duration = compose.NARRATION_DELAY + compose.probe_duration(voice_over) + compose.TAIL_PADDING
    else:
        duration = shot.seconds
    duration = round(max(config.MIN_SHOT_SECONDS, duration), 2)

    clip = work / f"shot_{index}_clip.mp4"
    if catalog.is_realistic(sb.style_id):
        source, name, kind = _animate_realistic(job, index, duration, clip, library), f"shot_{index}.py", "text/x-python"
    else:
        source, name, kind = _animate(job, index, duration, clip), f"shot_{index}.html", "text/html"
    _s3.put_object(Bucket=config.MEDIA_BUCKET, Key=_work_key(job.id, name),
                   Body=source.encode(), ContentType=f"{kind}; charset=utf-8")

    store.update_shot(job.id, index, "editing")
    width, height = config.output_size(sb.aspect_ratio, settings.resolution)
    compose.render_segment(clip, voice_over, shot.narration, segment, width=width, height=height,
                           fps=settings.fps, subtitles=settings.subtitles, subtitle_size=settings.subtitle_size)
    _s3.upload_file(str(segment), config.MEDIA_BUCKET, _work_key(job.id, segment.name))
    store.update_shot(job.id, index, "done")
    return segment


def run_job(job_id: str) -> None:
    """Render a job end to end. Called by the worker for each SQS message."""
    job = store.get_job(job_id)
    if not job or job.status == "done":
        return
    work = config.WORK_DIR / job_id
    work.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    library = ""

    def task(index: int) -> Path | None:
        try:
            return _render_shot(job, index, work, voice, library)
        except Exception as e:  # keep other shots going; report per shot
            traceback.print_exc()
            store.update_shot(job_id, index, "failed", str(e)[:500])
            errors.append(f"shot {index + 1}: {e}")
            return None

    try:
        if job.mode == "automatic" and not job.storyboard.shots:
            store.update_job(job_id, status="planning", error=None)
            job.storyboard, job.settings = director.plan_video(job.requirements or "", job.settings)
            job.shots = [ShotState() for _ in job.storyboard.shots]
            # Save the plan before rendering so retries keep the same story, voice and finished shots.
            store.update_job(job_id, storyboard=job.storyboard.model_dump(),
                             settings=job.settings.model_dump(), shots=[s.model_dump() for s in job.shots])
        if not job.storyboard.shots:
            raise ValueError("没有可渲染的镜头")
        store.update_job(job_id, status="rendering", error=None)
        voice = narration.Narration(job_id, job.storyboard, job.settings,      # speaks while the set is being built
                                    [i for i, s in enumerate(job.shots) if s.status != "done"], work)
        if catalog.is_realistic(job.storyboard.style_id):
            library = _build_set(job)
        with ThreadPoolExecutor(max_workers=config.MAX_PARALLEL_SHOTS) as pool:
            segments = list(pool.map(task, range(len(job.storyboard.shots))))
        if errors:
            store.update_job(job_id, status="failed", error="; ".join(errors)[:1000])
            return

        store.update_job(job_id, status="composing")
        final = compose.concat_segments(segments, work / "final.mp4")
        thumb = compose.make_thumbnail(final, work / "thumbnail.jpg")
        _s3.upload_file(str(final), config.MEDIA_BUCKET, _media_key(job_id, "final.mp4"),
                        ExtraArgs={"ContentType": "video/mp4"})
        _s3.upload_file(str(thumb), config.MEDIA_BUCKET, _media_key(job_id, "thumbnail.jpg"),
                        ExtraArgs={"ContentType": "image/jpeg"})
        store.update_job(
            job_id, status="done", duration=round(compose.probe_duration(final), 1),
            video_url=f"{config.MEDIA_URL_PREFIX}/jobs/{job_id}/final.mp4",
            thumbnail_url=f"{config.MEDIA_URL_PREFIX}/jobs/{job_id}/thumbnail.jpg",
        )
    except Exception as e:
        traceback.print_exc()
        store.update_job(job_id, status="failed", error=str(e)[:1000])
    finally:
        shutil.rmtree(work, ignore_errors=True)
