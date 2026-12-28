"""AgentCore runtime on a GPU instance: models the characters of the web page (3D 角色) and runs the jobs of the film lab. Lasting data is on the session's
EBS volume, everything temporary on the instance's own NVMe disk.

POST /invocations {"op": "start", "id", "name", "prefix", "files": [[hash, name], ...], "env"}   a job: main.py and files come from S3, results go there as they appear
                  {"op": "start", "id", "command"}                                             a shell command
                  {"op": "queue"}                                                              work through the queue of the web page (worker.py)
                  {"op": "status", "id"} | {"op": "cancel", "id"} | {"op": "info"}
/ping says HealthyBusy while something runs, so the idle clock of the runtime starts only when all work is done.
"""
import logging
import os
import re
import shutil
import signal
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
from fastapi import FastAPI, Request

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("gpu")
DATA = Path(os.getenv("DATA", "/mnt/data"))            # EBS volume: survives every stop
SCRATCH = Path(os.getenv("SCRATCH", "/mnt/scratch"))    # NVMe: empty after every start
BUCKET, REGION = os.environ["BUCKET"], os.getenv("AWS_REGION", "us-east-1")
KEEP_FREE = 60 * 2**30
app, tasks, lock, booted = FastAPI(), {}, threading.Lock(), time.time()
s3 = boto3.client("s3", region_name=REGION)


def _run(*command, **options):
    return subprocess.run(command, capture_output=True, text=True, **options)


def _mount_scratch() -> str:
    """The instance store, if the instance has one; otherwise the root disk."""
    SCRATCH.mkdir(parents=True, exist_ok=True)
    if "SCRATCH" in os.environ or os.path.ismount(SCRATCH):
        return "already mounted"
    for block in sorted(Path("/sys/block").glob("nvme*n1")):
        model = (block / "device/model").read_text() if (block / "device/model").exists() else ""
        if "Instance Storage" not in model:
            continue
        device = f"/dev/{block.name}"
        if not _run("blkid", device).stdout and (made := _run("mkfs.ext4", "-q", "-F", "-E", "nodiscard,lazy_itable_init=1,lazy_journal_init=1", "-m", "0", device)).returncode:
            log.warning("mkfs %s: %s", device, made.stderr[-300:])
            continue
        if (mounted := _run("mount", "-o", "noatime", device, str(SCRATCH))).returncode == 0:
            return f"{device} ({int((block / 'size').read_text()) * 512 // 10**9} GB NVMe)"
        log.warning("mount %s: %s", device, mounted.stderr[-300:])
    return "root disk"


def _repair_lib():
    """Mounting the GPU firmware replaces the image's link /lib -> usr/lib by a directory that holds nothing else; gcc (triton compiles while models load) needs the C library there."""
    if not Path("/lib").is_symlink():
        for entry in Path("/usr/lib").iterdir():
            if not (link := Path("/lib") / entry.name).exists():
                link.symlink_to(entry)


_repair_lib()
scratch = _mount_scratch()
for path in ("weights", "tr", "lab", "src"):
    (DATA / path).mkdir(parents=True, exist_ok=True)
(SCRATCH / "cache").mkdir(exist_ok=True)
(SCRATCH / "lab").mkdir(exist_ok=True)
(SCRATCH / "tmp").mkdir(exist_ok=True)
log.info("scratch on %s, data %s", scratch, "mounted" if os.path.ismount(DATA) else "NOT A VOLUME")


@app.get("/ping")
async def ping():
    busy = any(t["state"] == "running" for t in list(tasks.values()))
    return {"status": "HealthyBusy" if busy or queue["running"] else "Healthy"}


def _cached(digest: str) -> Path:
    path = SCRATCH / "cache" / digest
    if not path.exists():
        part = path.with_suffix(f".{threading.get_ident()}")
        s3.download_file(BUCKET, f"work/lab/cache/{digest}", str(part))
        part.rename(path)
    os.utime(path)
    return path


def _make_room():
    files = sorted((SCRATCH / "cache").iterdir(), key=lambda p: p.stat().st_mtime)
    while files and shutil.disk_usage(SCRATCH).free < KEEP_FREE:
        files.pop(0).unlink(missing_ok=True)


# Models fill the GPU memory: either jobs of the lab run, any number at once, or the queue of the web page. The queue goes first when both wait.
turn, queue = threading.Condition(), {"wanted": False, "running": False, "lab": 0}


def _isolated(work: Path, command: str) -> list[str]:
    """The command for a process with mounts of its own, so that every one sees the same paths, whatever else runs."""
    binds = [(work, "/lab/work"), (DATA / "weights", "/lab/hf"), (DATA / "tr", "/tr"), (DATA / "lab", "/lab/prev"), (SCRATCH / "lab", "/lab/recent")]
    script = " && ".join([f"mkdir -p {t} && mount --bind {s} {t}" for s, t in binds] + ["cd /lab/work", f"exec {command}"])
    return ["unshare", "-m", "--propagation", "private", "sh", "-c", script]


def _serve_queue():
    """Run the worker of the web application until its queue is empty, and once more if somebody asked in the meantime."""
    work = SCRATCH / "figures"
    env = os.environ | {"JOBS_QUEUE_URL": os.environ["MODEL_QUEUE_URL"], "MEDIA_BUCKET": BUCKET, "UNTIL_EMPTY": "1", "LOCAL_GPU": "1", "RENDER_POOLS": "here=here", "TTS_POOLS": "here=here",
                        "WORK_DIR": "/lab/work", "TMPDIR": str(SCRATCH / "tmp"), "HF_HOME": "/lab/hf", "HF_HUB_OFFLINE": "1", "PIXAL3D": "/tr", "HUMAN_TASKS": "/opt/human",
                        "NOT_FOR_PIXAL3D": "/lab/py:/lab/code", "PYTHONPATH": f"/srv/app:{os.environ.get('PYTHONPATH', '')}"}
    while True:
        with turn:
            if not queue["wanted"]:
                queue["running"] = False
                turn.notify_all()
                return
            queue["wanted"] = False
            turn.wait_for(lambda: queue["lab"] == 0)
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        started = time.time()
        try:                            # mounting needs the rights of the container, the worker and what it renders do not
            code = subprocess.run(_isolated(work, "setpriv --bounding-set=-all --inh-caps=-all --no-new-privs python -u /srv/app/worker.py"), env=env).returncode
            log.info("queue served in %d s, code %d", time.time() - started, code)
        except Exception:
            log.exception("queue not served")


def _job(task: dict, name: str, prefix: str, files: list, env: dict) -> int:
    work = SCRATCH / "lab" / name
    shutil.rmtree(work, ignore_errors=True)
    out = work / "out"
    out.mkdir(parents=True)
    _make_room()
    s3.download_file(BUCKET, f"{prefix}/in/main.py", str(work / "main.py"))
    with ThreadPoolExecutor(8) as pool:
        for (_, target), path in zip(files, pool.map(lambda f: _cached(f[0]), files)):
            shutil.copy(path, work / target)
    task["stage"] = "running"
    sent, stop = {}, threading.Event()

    def send(final: bool):
        found = [p for p in out.rglob("*") if p.is_file() and p not in sent and (final or (p.suffix in (".png", ".jpg") and time.time() - p.stat().st_mtime > 4))]
        with ThreadPoolExecutor(12) as pool:
            for p in pool.map(lambda p: (s3.upload_file(str(p), BUCKET, f"{prefix}/out/{p.relative_to(out)}"), p)[1], found):
                sent[p] = True
        task["files"] = len(sent)

    def watch():
        while not stop.wait(8):
            try:
                send(False)
            except Exception as exc:
                log.warning("upload: %s", exc)
    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    with open(out / "log.txt", "w") as text:
        process = subprocess.Popen(_isolated(work, "python -u main.py"), stdout=text, stderr=subprocess.STDOUT, start_new_session=True,
                                   env=os.environ | {"OUT": "/lab/work/out", "TMPDIR": str(SCRATCH / "tmp")} | env)
        task["process"] = process
        code = process.wait()
    stop.set()
    watcher.join()
    send(True)
    task["output"] = (out / "log.txt").read_text(errors="replace")
    shutil.rmtree(work, ignore_errors=True)
    return code


def _command(task: dict, command: str) -> int:
    with open(SCRATCH / "tmp" / f"{task['id']}.log", "w+") as text:
        process = subprocess.Popen(["bash", "-c", command], stdout=text, stderr=subprocess.STDOUT, start_new_session=True, env=os.environ | {"TMPDIR": str(SCRATCH / "tmp")})
        task["process"], task["log"] = process, text.name
        return process.wait()


def _lab_job(task: dict, body: dict) -> int:
    task["stage"] = "waiting for the web page's characters"
    with turn:
        turn.wait_for(lambda: not queue["running"])
        queue["lab"] += 1
    try:
        task["stage"] = "fetching"
        return _job(task, body["name"], body["prefix"], body.get("files", []), body.get("env", {}))
    finally:
        with turn:
            queue["lab"] -= 1
            turn.notify_all()


def _work(task: dict, body: dict):
    try:
        code = _command(task, body["command"]) if "command" in body else _lab_job(task, body)
        if "command" in body:
            task["output"] = Path(task["log"]).read_text(errors="replace")
        task["state"] = "done" if code == 0 else "cancelled" if task.get("cancelled") else "failed"
        task["code"] = code
    except Exception as exc:
        log.exception("task %s", task["id"])
        task.update(state="failed", output=(task.get("output") or "") + f"\n{type(exc).__name__}: {exc}")
    finally:
        task["ended"] = time.time()
        task.pop("process", None)


def _view(task: dict) -> dict:
    text = task.get("output") or ""
    if not text and task.get("log"):
        text = Path(task["log"]).read_text(errors="replace")
    lines = [l for l in text.replace("\r", "\n").split("\n") if not re.search(r"it/s|s/it|B/s", l)]
    return {k: task.get(k) for k in ("id", "state", "stage", "files", "code")} | {"seconds": round((task.get("ended") or time.time()) - task["started"]), "output": "\n".join(lines)[-6000:]}


@app.post("/invocations")
async def invoke(request: Request):
    body = await request.json()
    op = body.get("op", "info")
    if op == "queue":
        with turn:
            queue["wanted"] = True
            if not queue["running"]:
                queue["running"] = True
                threading.Thread(target=_serve_queue, daemon=True).start()
        return {"state": "running"}
    if op == "info":
        disk = lambda p: "%d of %d GB free" % (shutil.disk_usage(p).free // 10**9, shutil.disk_usage(p).total // 10**9)
        return {"up": round(time.time() - booted), "scratch": f"{scratch}: {disk(SCRATCH)}", "data": f"{'volume' if os.path.ismount(DATA) else 'NOT A VOLUME'}: {disk(DATA)}",
                "gpu": _run("sh", "-c", "nvidia-smi --query-gpu=name,memory.total,utilization.gpu --format=csv,noheader").stdout.strip(),
                "running": [t["id"] for t in tasks.values() if t["state"] == "running"] + ["queue"] * queue["running"]}
    with lock:
        task = tasks.get(body.get("id", ""))
        if op == "start" and not task:          # a start that is sent again must not run twice
            task = tasks[body["id"]] = {"id": body["id"], "state": "running", "stage": "fetching", "started": time.time()}
            threading.Thread(target=_work, args=(task, body), daemon=True).start()
    if not task:
        return {"id": body.get("id"), "state": "unknown"}
    if op == "cancel" and (process := task.get("process")):
        task["cancelled"] = True
        os.killpg(process.pid, signal.SIGTERM)
    return _view(task)
