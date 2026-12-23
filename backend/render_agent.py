"""AgentCore HTTP runtime on a GPU instance: renders Blender scenes for StudioMaker.

POST /invocations {"op": "start", ...} queues a task and returns at once; {"op": "status", "id": ...} reports it.
Renders outlast a single invocation, so the caller polls. Results go to S3 under the caller's prefix.
"""
import logging
import os
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

import boto3
from fastapi import FastAPI
from pydantic import BaseModel

from studiomaker import render3d
from studiomaker.sandboxing import hide_environment

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("render")
hide_environment()
app = FastAPI()
WORK = Path("/tmp/render")
_pool = ThreadPoolExecutor(1)      # one GPU, one scene at a time
_tasks: dict[str, dict] = {}
_lock = threading.Lock()


class Request(BaseModel):
    op: Literal["start", "status", "diagnose"]
    id: str = ""
    kind: Literal["stills", "clip"] = "stills"
    script: str = ""
    library: str = ""
    duration: float = 0
    width: int = 0
    height: int = 0
    fps: int = 24
    quality: Literal["standard", "fine", "ultra"] = "fine"
    bucket: str = ""
    prefix: str = ""


@app.get("/ping")
async def ping():
    busy = any(t["state"] in ("queued", "running") for t in list(_tasks.values()))
    return {"status": "HealthyBusy" if busy else "Healthy"}


def _run(request: Request) -> None:
    task, work, s3 = _tasks[request.id], WORK / request.id, boto3.client("s3")
    task["state"] = "running"
    WORK.mkdir(parents=True, exist_ok=True)
    try:
        size = (request.duration, request.width, request.height)
        results = []
        if request.kind == "stills":
            errors, stills = render3d.stills(request.script, *size, work, request.library)
            for index, (t, jpeg) in enumerate(stills):
                key = f"{request.prefix}/{index}.jpg"
                s3.put_object(Bucket=request.bucket, Key=key, Body=jpeg, ContentType="image/jpeg")
                results.append({"t": t, "key": key})
        else:
            clip = WORK / f"{request.id}.mp4"
            errors = render3d.render(request.script, *size, clip, fps=request.fps, quality=request.quality, work=work,
                                     library=request.library,
                                     on_progress=lambda percent: task.update(percent=percent))
            if not errors:
                key = f"{request.prefix}/clip.mp4"
                s3.upload_file(str(clip), request.bucket, key)
                results.append({"key": key})
            clip.unlink(missing_ok=True)
        task.update(errors=errors, files=results, state="done")
    except Exception as exc:
        log.exception("task %s failed", request.id)
        task.update(error=str(exc)[-800:], state="failed")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def diagnose() -> dict:
    """What the container sees of the GPU; for troubleshooting an instance."""
    probe = ("import bpy; p = bpy.context.preferences.addons['cycles'].preferences\n"
             "for b in ('OPTIX', 'CUDA'):\n    p.compute_device_type = b; p.get_devices(); print(b, [(d.name, d.type) for d in p.devices])")
    blender = ["blender", "-b", "--factory-startup", "--python-expr", probe]
    report = {}
    for name, command in {"smi": ["nvidia-smi"], "blender": blender,
                          "sandboxed": [sys.executable, str(render3d.BLENDER_DIR / "sandbox.py"), *blender],
                          "devices": ["sh", "-c", "ls -l /dev/nvidia* /dev/dri; ldconfig -p | grep -iE 'cuda|nvoptix|nvidia'"]}.items():
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=120)
            report[name] = (result.stdout + result.stderr)[-3000:]
        except (OSError, subprocess.TimeoutExpired) as exc:
            report[name] = str(exc)
    report["env"] = sorted(k for k in os.environ if k.startswith(("NVIDIA", "CUDA", "LD_")))
    return report


@app.post("/invocations")
def invoke(request: Request):
    if request.op == "diagnose":
        return diagnose()
    if request.op == "start":
        with _lock:     # a retried start must not render twice
            if request.id not in _tasks:
                _tasks[request.id] = {"state": "queued", "percent": 0, "errors": [], "files": []}
                _pool.submit(_run, request)
    return _tasks.get(request.id, {"state": "unknown"})
