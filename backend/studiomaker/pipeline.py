"""Render jobs: storyboard -> per-shot visuals + narration (parallel) -> segments -> final video.

The API enqueues jobs on SQS; the worker service runs them. Finished segments are kept
in S3 so a retry (on any worker) only re-renders the shots that failed.
"""
import json
import shutil
import time
import traceback
import uuid
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

from . import (animator, cast, catalog, compose, config, director, drama, figures, lipsync, narration, realistic, renderer,
               soundtrack, store, studio, studio3d)
from .store import QUALITY, Job, RenderSettings, ShotState
from .storyboard import Storyboard

DRAMA_TAIL = 0.45        # seconds after the last word of a shot before the cut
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
              settings=RenderSettings(**output.model_dump()), actors=figures.hire(output.actors, owner, f"media/jobs/{job_id}"))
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


def _saved(job: Job, name: str) -> str:
    """A text file kept from an earlier run of this job, or ""."""
    try:
        return _s3.get_object(Bucket=config.MEDIA_BUCKET, Key=_work_key(job.id, name))["Body"].read().decode()
    except ClientError:
        return ""


def _build_cast(job: Job) -> str:
    """Draw the characters and places of a drama once and return them as a script for every shot."""
    code = _saved(job, "cast.js")
    if code:                   # a retry must match the shots that are already finished
        return code
    for index, shot in enumerate(job.shots):
        if shot.status != "done":
            store.update_shot(job.id, index, "designing characters")
    sb, settings = job.storyboard, job.settings
    with ThreadPoolExecutor(max_workers=8) as pool:
        drawings = [pool.submit(studio.draw, sb, thing, settings.quality, settings.model) for thing in [*sb.characters, *sb.places]]
        code = cast.library([drawing.result()[0] for drawing in drawings])
    _s3.put_object(Bucket=config.MEDIA_BUCKET, Key=_work_key(job.id, "cast.js"), Body=code.encode(),
                   ContentType="text/javascript; charset=utf-8")
    return code


def _build_puppets(job: Job) -> tuple[str, list[dict]]:
    """The 3D characters and places of a video: those from the library as they are, the others modelled once. Returns (script for every shot, what the directors must know)."""
    sb, settings = job.storyboard, job.settings
    things = {f"character:{c.id}": c for c in sb.characters} | {f"place:{p.id}": p for p in sb.places}
    saved = json.loads(_saved(job, "puppets.json") or "{}")          # a retry must match the shots that are already finished
    for actor in job.actors:
        saved.setdefault(f"character:{actor.character.id}", {"source": actor.source, "previews": actor.previews})
    for index, shot in enumerate(job.shots):
        if shot.status != "done":
            store.update_shot(job.id, index, "building set")

    def model(target: str) -> None:
        stem = f"media/jobs/{job.id}/{target.replace(':', '-')}"
        code, pictures = studio3d.draw(sb, things[target], settings.quality, settings.model, session=f"{job.id}-{target.replace(':', '-')}")
        for name, body, kind in [(f"{stem}.txt", code.encode(), "text/plain; charset=utf-8"), *((f"{stem}-{i}.jpg", p, "image/jpeg") for i, p in enumerate(pictures))]:
            _s3.put_object(Bucket=config.MEDIA_BUCKET, Key=name, Body=body, ContentType=kind)
        saved[target] = {"source": f"{stem}.txt", "previews": [f"/{stem}-{i}.jpg" for i in range(len(pictures))]}

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(model, [t for t in things if t not in saved]))
    _s3.put_object(Bucket=config.MEDIA_BUCKET, Key=_work_key(job.id, "puppets.json"), Body=json.dumps(saved).encode(), ContentType="application/json")
    read = lambda name: _s3.get_object(Bucket=config.MEDIA_BUCKET, Key=name)["Body"].read()
    codes = {t: read(saved[t]["source"]).decode() for t in things}
    extra = studio3d.briefing(sb, {t: [read(url[1:]) for url in saved[t]["previews"]] for t in things}, {t: studio3d.facts(t, code) for t, code in codes.items()})
    extra[-1] = {**extra[-1], "cache_control": {"type": "ephemeral"}}
    return studio3d.library(codes), extra


def _animate_puppets(job: Job, index: int, duration: float, clip: Path, library: str, extra: list[dict], speech: narration.Speech | None) -> str:
    """The model directs the 3D characters, checks stills, and then the shot is rendered in full."""
    sb, settings, last = job.storyboard, job.settings, [0.0]
    talking = speech if sb.kind == "drama" else None           # a narrator moves nobody's lips
    script = cast.script(sb, index, speech) if sb.kind == "drama" else (
        "Nobody speaks on screen and nobody's lips move. A narrator says meanwhile:\n" + "\n".join(f"- {line.start:.2f}-{line.end:.2f} {line.text}" for line in speech.lines)
        + "\nLet the action illustrate these words at the right moments." if speech else "Nobody speaks in this shot; tell it with action, looks and light.")
    source, _ = studio3d.shoot(sb, index, duration, settings, library, extra, script, talking, on_status=lambda text: store.update_shot(job.id, index, text), session=f"{job.id}-{index}")
    store.update_shot(job.id, index, "rendering 0%")

    def progress(percent: int) -> None:
        if time.time() - last[0] > 20:
            last[0] = time.time()
            store.update_shot(job.id, index, f"rendering {percent}%")

    studio3d.render(sb, duration, settings, library, source, talking, clip, progress, f"{job.id}-{index}-final")
    return source


def _extras(job: Job, library: str) -> list[dict]:
    """Instructions that go with every shot of the video besides the storyboard."""
    texts = []
    sb = job.storyboard
    if job.settings.sounds:
        comment = "# sound: knock 1.20" if catalog.is_realistic(sb.style_id) else "<!-- sound: knock 1.20 --> or, in a script, // sound: knock 1.20"
        texts.append(soundtrack.effects_brief(comment))
    blocks = [{"type": "text", "text": text} for text in texts]
    if sb.kind == "drama":
        blocks += studio.briefing(sb, library)
    if blocks:
        blocks[-1] = {**blocks[-1], "cache_control": {"type": "ephemeral"}}
    return blocks


def _add_sound(job: Job, segments: list[Path], video: Path, out: Path) -> Path:
    """Put music, ambience and effects under the finished video."""
    sb, settings, shots = job.storyboard, job.settings, []
    for index, (shot, segment) in enumerate(zip(sb.shots, segments)):
        duration = compose.probe_duration(segment)
        mood = shot.music or sb.music if settings.music == "auto" else settings.music
        name = f"shot_{index}.py" if catalog.in_blender(sb.style_id) else f"shot_{index}.html"
        shots.append(soundtrack.ShotSound(
            duration, music=mood, ambience=shot.ambience if settings.sounds else "",
            cues=soundtrack.cues(_saved(job, name), duration) if settings.sounds else []))
    try:
        return soundtrack.add(video, shots, out, seed=zlib.crc32(job.id.encode()) % 10000)
    except Exception:          # better a video without music than none
        traceback.print_exc()
        return video


def _build_set(job: Job) -> str:
    """Model the places and props that recur in the video once, so that every shot shows the same ones."""
    code = _saved(job, "set.py")
    if code:                   # a retry must match the shots that are already finished
        return code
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
    _s3.put_object(Bucket=config.MEDIA_BUCKET, Key=_work_key(job.id, "set.py"), Body=code.encode(), ContentType="text/x-python; charset=utf-8")
    return code


def _animate_realistic(job: Job, index: int, duration: float, clip: Path, library: str = "", extra: list[dict] = ()) -> str:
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
        first = realistic.write_shot(sb, index, *size, **args, library=library, extra=extra)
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


def _animate(job: Job, index: int, duration: float, clip: Path, library: str = "", extra: list[dict] = (),
             speech: narration.Speech | None = None) -> str:
    source, _ = studio.shoot(job.storyboard, index, duration, clip, job.settings, library, extra, speech,
                             on_status=lambda text: store.update_shot(job.id, index, text))
    return source


def _render_shot(job: Job, index: int, work: Path, voice: narration.Narration, library: str = "", extra: list[dict] = ()) -> Path:
    sb, settings = job.storyboard, job.settings
    shot = sb.shots[index]
    segment = work / f"segment_{index}.mp4"
    if job.shots[index].status == "done":  # finished in a previous run
        try:
            _s3.download_file(config.MEDIA_BUCKET, _work_key(job.id, segment.name), str(segment))
            return segment
        except ClientError:
            pass  # segment expired or missing; render again

    is_drama = sb.kind == "drama"
    tail = DRAMA_TAIL if is_drama else compose.TAIL_PADDING
    if shot.lines if is_drama else settings.narration and shot.narration.strip():
        store.update_shot(job.id, index, "voice")
    speech = voice.speech(index)         # speech first: a shot lasts at least as long as what is said in it
    if is_drama:
        duration = max(2.0, shot.seconds, speech.end + tail if speech else 0)
    else:
        duration = max(config.MIN_SHOT_SECONDS, speech.end + tail if speech else shot.seconds)
    duration = round(duration, 2)

    clip = work / f"shot_{index}_clip.mp4"
    if catalog.is_puppet(sb.style_id):
        source, name, kind = _animate_puppets(job, index, duration, clip, library, extra, speech), f"shot_{index}.py", "text/x-python"
    elif catalog.is_realistic(sb.style_id):
        source, name, kind = _animate_realistic(job, index, duration, clip, library, extra), f"shot_{index}.py", "text/x-python"
    else:
        source, name, kind = _animate(job, index, duration, clip, library, extra, speech), f"shot_{index}.html", "text/html"
    _s3.put_object(Bucket=config.MEDIA_BUCKET, Key=_work_key(job.id, name),
                   Body=source.encode(), ContentType=f"{kind}; charset=utf-8")

    store.update_shot(job.id, index, "editing")
    width, height = config.output_size(sb.aspect_ratio, settings.resolution)
    style = {}
    if is_drama:        # straight cuts within the story, and a subtitle colour for each character
        style = dict(colors={c.id: color for c, color in zip(sb.characters, compose.SPEAKER_COLORS)}, tail=tail,
                     fade_in=compose.FADE if index == 0 else 0, fade_out=0.5 if index == len(sb.shots) - 1 else 0)
    compose.render_segment(clip, speech, segment, width=width, height=height, fps=settings.fps,
                           subtitles=settings.subtitles, subtitle_size=settings.subtitle_size, **style)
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
    library, extra = "", []

    def task(index: int) -> Path | None:
        try:
            return _render_shot(job, index, work, voice, library, extra)
        except Exception as e:  # keep other shots going; report per shot
            traceback.print_exc()
            store.update_shot(job_id, index, "failed", str(e)[:500])
            errors.append(f"shot {index + 1}: {e}")
            return None

    try:
        if job.mode == "automatic" and not job.storyboard.shots:
            store.update_job(job_id, status="planning", error=None)
            job.storyboard, job.settings = director.plan_video(job.requirements or "", job.settings, job.actors)
            job.shots = [ShotState() for _ in job.storyboard.shots]
            # Save the plan before rendering so retries keep the same story, voice and finished shots.
            store.update_job(job_id, storyboard=job.storyboard.model_dump(),
                             settings=job.settings.model_dump(), shots=[s.model_dump() for s in job.shots])
        if not job.storyboard.shots:
            raise ValueError("没有可渲染的镜头")
        store.update_job(job_id, status="rendering", error=None)
        voice = narration.Narration(job_id, job.storyboard, job.settings,      # speaks while the set is being built
                                    [i for i, s in enumerate(job.shots) if s.status != "done"], work)
        puppets = catalog.is_puppet(job.storyboard.style_id)
        if puppets:
            library, extra = _build_puppets(job)
        elif job.storyboard.kind == "drama":
            drama.settle(job.storyboard)
            library = _build_cast(job)
        elif catalog.is_realistic(job.storyboard.style_id):
            library = _build_set(job)
        if not puppets:
            extra = _extras(job, library)
        with ThreadPoolExecutor(max_workers=config.MAX_PARALLEL_SHOTS) as pool:
            segments = list(pool.map(task, range(len(job.storyboard.shots))))
        if errors:
            store.update_job(job_id, status="failed", error="; ".join(errors)[:1000])
            return

        store.update_job(job_id, status="composing")
        final = compose.concat_segments(segments, work / "final.mp4")
        final = _add_sound(job, segments, final, work / "sound.mp4")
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
