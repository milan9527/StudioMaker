"""Photorealistic shots: the model builds each one as a Blender scene, path-traced on a GPU.

The model writes Python against blender/kit.py and reviews a few stills before the full shot is rendered.
Rendering happens in AgentCore Runtime (render_agent.py, render3d.py); this module writes scenes and drives it.
"""
import ast
import itertools
import json
import logging
import re
import time
import uuid
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from . import config, models
from .animator import as_image_blocks, context_block, shot_block
from .storyboard import Storyboard

BLENDER_DIR = Path(__file__).parent / "blender"
ASSETS = json.loads((BLENDER_DIR / "assets.json").read_text())
START_TIMEOUT = 2700     # seconds to wait for a GPU instance to boot, or for capacity
FATAL = {"AccessDeniedException", "ValidationException", "ResourceNotFoundException"}
log = logging.getLogger("realistic")
_runtime = boto3.client("bedrock-agentcore", region_name=config.AWS_REGION,
                        config=Config(read_timeout=900, retries={"total_max_attempts": 1}))
_s3 = boto3.client("s3", region_name=config.AWS_REGION)


# ---------------------------------------------------------------- prompt
def _kit_reference() -> str:
    """Signatures and docstrings of the kit, read from its source so the prompt never goes stale."""
    out = []
    for node in ast.parse((BLENDER_DIR / "kit.py").read_text()).body:
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            doc = " ".join((ast.get_docstring(node) or "").split())
            out.append(f"kit.{node.name}({ast.unparse(node.args)})" + (f"  # {doc}" if doc else ""))
    return "\n".join(out)


def _asset_reference() -> str:
    items = []
    for name, m in ASSETS["models"].items():
        size = "x".join(f"{v:g}" for v in m["size_m"])
        items.append(name + (" [set of separate variants]" if m["set"] else f" {size}m"))
    return (f"HDRIs: {', '.join(ASSETS['hdris'])}\n"
            f"Scanned materials: {', '.join(ASSETS['textures'])}\n"
            f"Scanned models (width x depth x height): {'; '.join(items)}")


SYSTEM_PROMPT = f"""You are a senior 3D artist and cinematographer. You build one shot of a video as a Blender scene in
Python; it is path-traced with Cycles, so it must look like footage from a real camera. Reply with one
```python code block containing the whole script, nothing else.

Environment: `bpy`, `kit`, `math`, `random`, `mathutils`, `Vector`, DURATION (seconds) and ASPECT (width/height) are
predefined; the scene starts empty. Render engine, resolution, sampling, colour management and denoising are set for
you: never touch scene.render or scene.cycles. For your own modelling use bpy.data, bpy.ops.mesh / object / curve,
modifiers, shader nodes and bmesh. The script is checked before it runs and rejected if it contains: imports other
than bmesh, colorsys and the modules above; any operator not written out as bpy.ops.mesh.x, bpy.ops.object.x,
bpy.ops.curve.x or bpy.ops.transform.x (no alias for bpy.ops, no bpy.ops.wm / ed / uv / material); getattr, setattr,
type, eval, open; classes; attributes starting with an underscore; drivers, handlers, files, images or fonts.
Units are metres, +Z is up, the camera usually looks toward +Y. Times are seconds from the start of the shot.

The kit:
{_kit_reference()}

{_asset_reference()}

What makes a shot look real:
- Scale: keep true sizes. A cup is 0.09 m, a table top 0.75 m high. Close-ups of small things need the camera within
  0.3-1 m. Objects must rest exactly on their surface: assets and kit shapes are placed by their base centre.
- Scanned assets beat hand-made geometry. Use them for anything they cover, and model only what is missing (kit.lathe
  for round things, kit.box, or bmesh), always with bevelled edges and real wall thickness.
- Light: one HDRI for ambience plus at most three shaped lights with a clear key direction; warm key against cooler
  fill. Expose for the subject: with an HDRI at strength 1 a softbox 1 m from a small product needs about 10-40 W, a
  room 100-400 W. Studio HDRIs: studio_small_08, studio_small_09, photo_studio_01, brown_photostudio_02. The
  *_puresky ones have no ground; the others show a photographed place, which makes a convincing distant background
  outdoors when the camera is about 1.6 m high and depth of field is shallow.
- Dress the set: a real surface, two to five supporting props at natural angles, foreground and background layers.
- Camera: 35 mm for spaces, 50-85 mm for objects, fstop 1.8-4 for close-ups and 5.6-8 for wide shots. One slow, simple
  move (push-in, slide or gentle arc of about 5-20% of the subject distance). Keep the camera outside objects and
  the subject clear of the bottom 14% of the frame, where subtitles go. In 9:16 frames step back, as width is narrow.
- Motion: slow and physical, using kit.animate, kit.spin or kit.water. No teleporting or bouncing.
- On-screen text only if the scene asks for it, as physical lettering with kit.text.
- Budget: at most 400 scattered items; no volumetrics, particles, hair, cloth or fluid simulation."""


def _extract(text: str) -> str:
    m = re.search(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    code = (m.group(1) if m else text).strip()
    if "kit.camera" not in code and "camera" not in code:
        raise models.ModelError("Model did not return a Blender script")
    return code


def _ask(messages: list, effort: str | None, model: models.ModelId) -> tuple[list, str]:
    text, content = models.provider(model).complete(system=SYSTEM_PROMPT, messages=messages, effort=effort)
    return messages + [{"role": "assistant", "content": content}], text


def write_shot(sb: Storyboard, index: int, duration: float, width: int, height: int,
               effort: str | None = None, *, model: models.ModelId) -> tuple[list, str]:
    """Returns (conversation so far, script)."""
    messages, text = _ask([{"role": "user", "content": [
        context_block(sb), shot_block(sb, index, duration, width, height)]}], effort, model)
    return messages, _extract(text)


def fix_errors(messages: list, errors: list[str], effort: str | None = None, *, model: models.ModelId) -> tuple[list, str]:
    messages, text = _ask(messages + [{"role": "user", "content":
        "The script failed:\n" + "\n".join(f"- {e}" for e in errors[:10]) +
        "\n\nFix the cause and reply with the complete corrected script."}], effort, model)
    return messages, _extract(text)


def review(messages: list, stills: list[tuple[float, bytes]], effort: str | None = None, *,
           model: models.ModelId) -> tuple[list, str | None]:
    """Show the model its test stills; returns a revised script, or None if it approves."""
    messages, text = _ask(messages + [{"role": "user", "content": as_image_blocks(stills) + [{"type": "text", "text": (
        "Test stills from your scene. Judge them as a cinematographer who must pass this off as real footage: is the "
        "subject clearly visible, well framed and in focus; is anything floating, sunk into a surface, intersecting, "
        "wrongly scaled or upside down; is the exposure right (not murky, not blown out); do materials and props look "
        "real; does it show the scene described; is the bottom 14% clear? If it is convincing, reply with exactly "
        "APPROVED. Otherwise reply with the complete improved script.")}]}], effort, model)
    if "```" not in text and "APPROVED" in text:
        return messages, None
    return messages, _extract(text)


# ---------------------------------------------------------------- GPU renderer (AgentCore Runtime)
class Renderer:
    """A GPU instance for one shot, so shots render in parallel. It boots on first use; always call close()."""

    def __init__(self, name: str, prefix: str):
        self.name = f"studiomaker-{name}"[:80]
        self.prefix = prefix               # where results are exchanged in the media bucket
        self.pool: tuple[str, str] | None = None     # (runtime ARN, capacity provider id) once an instance runs
        self.session = ""

    def _call(self, pool: tuple[str, str], session: str, payload: dict) -> dict:
        response = _runtime.invoke_agent_runtime(
            agentRuntimeArn=pool[0], runtimeSessionId=session, contentType="application/json",
            accept="application/json", payload=json.dumps(payload).encode())
        return json.loads(response["response"].read())

    def _ensure_started(self) -> None:
        """Boot a GPU instance, going round the pools (and their Availability Zones) while types are sold out."""
        deadline = time.time() + START_TIMEOUT
        pools = itertools.cycle(config.RENDER_POOLS)
        while self.pool is None:
            pool, session = next(pools), f"{self.name}-{uuid.uuid4().hex[:16]}"
            try:
                self._call(pool, session, {"op": "status"})
                self.pool, self.session = pool, session
            except (BotoCoreError, ClientError, ValueError) as exc:
                log.warning("no GPU from %s: %s", pool[1], exc)
                self._release(pool, session)
                if time.time() > deadline or (isinstance(exc, ClientError) and exc.response["Error"]["Code"] in FATAL):
                    raise RuntimeError("GPU 资源暂时紧张，请稍后重试") from exc
                time.sleep(5)

    def _invoke(self, **payload) -> dict:
        self._ensure_started()
        for attempt in range(8):
            try:
                return self._call(self.pool, self.session, payload)
            except (BotoCoreError, ClientError, ValueError) as exc:
                if attempt == 7:
                    raise RuntimeError(f"GPU 渲染服务连接中断，请重试（{exc}）") from exc
                time.sleep(15)

    def _run(self, on_progress=None, **task) -> dict:
        task_id = uuid.uuid4().hex
        task = dict(task, op="start", id=task_id, bucket=config.MEDIA_BUCKET, prefix=f"{self.prefix}/{task_id}")
        self._invoke(**task)
        last = time.time()
        while True:
            time.sleep(3)
            state = self._invoke(op="status", id=task_id)
            if state["state"] == "unknown":      # the instance was replaced: start the task again there
                if time.time() - last > START_TIMEOUT:
                    raise RuntimeError("GPU 渲染中断，请重试")
                self._invoke(**task)
                continue
            last = time.time()
            if state["state"] == "done":
                return state
            if state["state"] == "failed":
                raise RuntimeError(state["error"])
            if on_progress and state["state"] == "running":
                on_progress(state["percent"])

    def stills(self, code: str, duration: float, width: int, height: int) -> tuple[list[str], list[tuple[float, bytes]]]:
        """Quick test frames for review; returns (errors, [(time, jpeg)])."""
        state = self._run(kind="stills", script=code, duration=duration, width=width, height=height)
        return state["errors"], [(f["t"], _s3.get_object(Bucket=config.MEDIA_BUCKET, Key=f["key"])["Body"].read())
                                 for f in state["files"]]

    def render(self, code: str, duration: float, width: int, height: int, out_path: Path, *, fps: int, quality: str,
               on_progress=None) -> list[str]:
        """Render the approved scene to a clip; returns errors."""
        state = self._run(on_progress, kind="clip", script=code, duration=duration, width=width, height=height,
                          fps=fps, quality=quality)
        if not state["errors"]:
            _s3.download_file(config.MEDIA_BUCKET, state["files"][0]["key"], str(out_path))
        return state["errors"]

    @staticmethod
    def _release(pool: tuple[str, str], session: str) -> None:
        try:
            _runtime.delete_capacity_provider_session(capacityProviderId=pool[1], sessionId=session)
        except (BotoCoreError, ClientError) as exc:
            log.warning("could not release GPU session %s: %s", session, exc)

    def close(self) -> None:
        """Terminate the GPU instance now, so it stops billing; the idle timeout is only the safety net."""
        if self.pool:
            self._release(self.pool, self.session)
