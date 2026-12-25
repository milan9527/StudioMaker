"""Render model-written Blender scenes on this machine. Runs inside the GPU container (render_agent.py)."""
import ast
import json
import logging
import os
import queue
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageStat

from .compose import FFMPEG

log = logging.getLogger("render")
BLENDER_DIR = Path(__file__).parent / "blender"
STILL_POSITIONS = (0.03, 0.5, 0.97)
STILL_SAMPLES = 32
SAMPLES = {"standard": 32, "fine": 64, "ultra": 128}     # per pixel, by quality tier
BUILD_TIMEOUT = 420      # seconds without a finished frame before the render counts as stuck
_blender = threading.Lock()   # one GPU: shots of a video take turns


# ---------------------------------------------------------------- script check
MODULES = {"bpy", "bmesh", "math", "random", "mathutils", "colorsys", "kit"}
OPERATORS = {"mesh", "object", "curve", "transform"}
BLOCKED_NAMES = {"eval", "exec", "compile", "open", "getattr", "setattr", "delattr", "globals", "locals", "vars",
                 "input", "breakpoint", "memoryview", "help", "exit", "quit", "type"}
# Parts of bpy that reach files, other code or the interpreter, plus frame and code internals
BLOCKED_ATTRIBUTES = {
    "app", "utils", "props", "msgbus", "path", "wm", "window_manager", "texts", "libraries", "sounds",
    "movieclips", "images", "fonts", "cache_files", "volumes", "scripts", "handlers", "timers", "driver_add", "driver_remove",
    "drivers", "expression", "as_module", "run", "load", "save", "save_render", "write", "filepath", "filepath_raw",
    "open", "execfile", "script", "use_nodes_script", "render", "cycles", "preferences", "gi_frame", "cr_frame",
    "ag_frame", "tb_frame", "f_globals", "f_locals", "f_builtins", "f_back", "gi_code", "ASSETS", "CATALOG", "FONTS",
    "Path", "json"}


def check_script(code: str) -> list[str]:
    """Reject anything beyond scene building. Returns readable errors for the model."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"SyntaxError: {e.msg} (line {e.lineno})"]
    errors = []
    allowed_ops = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr in OPERATORS}
    allowed_ops |= {id(n) for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "bmesh"}
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [node.module or ""] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
            if isinstance(node, ast.ImportFrom):
                names += [f"{node.module}.{a.name}" for a in node.names
                          if a.name in BLOCKED_ATTRIBUTES | {"ops", "data"} or a.name.startswith("_") or a.name == "*"]
            errors += [f"import of {n} is not allowed (line {line})" for n in names if n not in MODULES
                       and n not in {"mathutils.noise"}]
        elif isinstance(node, ast.Name) and (node.id in BLOCKED_NAMES or node.id.startswith("__")):
            errors.append(f"{node.id} is not allowed (line {line})")
        elif isinstance(node, ast.ClassDef):
            errors.append(f"classes are not allowed (line {line})")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("_") or node.attr in BLOCKED_ATTRIBUTES:
                errors.append(f".{node.attr} is not allowed (line {line})")
            elif node.attr == "ops" and id(node) not in allowed_ops:
                errors.append(f"only bpy.ops.{' / '.join(sorted(OPERATORS))} are allowed (line {line})")
    return sorted(set(errors))


# ---------------------------------------------------------------- rendering
@dataclass
class RenderResult:
    errors: list[str] = field(default_factory=list)
    frames: list[Path] = field(default_factory=list)


def _size(width: int, height: int, longer: int) -> tuple[int, int]:
    scale = longer / max(width, height)
    return round(width * scale / 2) * 2, round(height * scale / 2) * 2


def _run(code: str, duration: float, size: tuple[int, int], times: list[float], samples: int, work: Path,
         motion_blur: bool, on_frame=None, library: str = "") -> RenderResult:
    """library: the video's shared set, whose functions the shot's code calls."""
    errors = check_script(library) + check_script(code)
    if errors:
        return RenderResult(errors=errors)
    out, scratch = work / "frames", work / "scratch"
    for folder in (out, scratch):
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.iterdir():
            old.unlink()
    for name, source in (("set.py", library), ("shot.py", code)):
        (work / name).write_text(source, encoding="utf-8")
    (work / "job.json").write_text(json.dumps({
        "folder": str(work), "out": str(out), "fps": 24, "duration": duration,
        "width": size[0], "height": size[1], "samples": samples, "motion_blur": motion_blur, "times": times}))
    env = {key: value for key, value in os.environ.items()      # GPU driver locations, but no AWS settings
           if key in ("PATH", "LD_LIBRARY_PATH") or key.startswith(("NVIDIA_", "CUDA_"))}
    env |= {"HOME": str(work), "LANG": "C.UTF-8", "TMPDIR": str(scratch)}
    with _blender:
        process = subprocess.Popen(
            [sys.executable, str(BLENDER_DIR / "sandbox.py"), "blender", "-b", "--factory-startup",
             "--disable-autoexec", "-P", str(BLENDER_DIR / "run.py"), "--", str(work / "job.json")],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=env, cwd=work)
        lines: queue.Queue = queue.Queue()

        def pump() -> None:
            for text in process.stdout:
                lines.put(text)
            lines.put(None)

        threading.Thread(target=pump, daemon=True).start()
        tail, error, done, finished = [], None, False, 0
        started = time.time()
        deadline = started + BUILD_TIMEOUT
        try:
            while True:
                line = lines.get(timeout=max(0.1, deadline - time.time()))
                if line is None:
                    break
                if line.startswith("SHOT_FRAME"):
                    finished, deadline = finished + 1, time.time() + BUILD_TIMEOUT
                    if on_frame:
                        on_frame(finished, len(times))
                elif line.startswith("SHOT_DEVICE"):
                    device = line[12:].strip()
                    log.info("%d frames at %dx%d, %d samples on %s", len(times), *size, samples, device)
                    if device == "CPU" and os.environ.get("ALLOW_CPU") != "1":
                        raise RuntimeError("GPU 渲染服务没有检测到显卡")
                elif line.startswith("SHOT_ERROR"):
                    error = json.loads(line.split(" ", 1)[1])
                elif line.startswith("SHOT_DONE"):
                    done = True
                elif line.strip() and not line.startswith(("Fra:", "Saved", "Time:")):
                    tail = (tail + [line.strip()])[-6:]
        except queue.Empty:
            error = f"rendering took over {BUILD_TIMEOUT} s for one frame; simplify the scene"
        finally:
            process.kill()
            process.wait()
    if error or not done:
        return RenderResult(errors=[error or f"Blender stopped: {' | '.join(tail)[-600:]}"])
    log.info("rendered %d frames in %.0f s", len(times), time.time() - started)
    return RenderResult(frames=[out / f"{i:05d}.png" for i in range(len(times))])


def stills(code: str, duration: float, width: int, height: int, work: Path,
           library: str = "") -> tuple[list[str], list[tuple[float, bytes]]]:
    """Quick test frames as JPEG for review; returns (errors, [(time, jpeg)])."""
    times = [round(duration * p, 3) for p in STILL_POSITIONS]
    result = _run(code, duration, _size(width, height, 960), times, STILL_SAMPLES, work, False, library=library)
    if result.errors:
        return result.errors, []
    images, spread = [], []
    for t, path in zip(times, result.frames):
        image = Image.open(path).convert("RGB")
        spread.append(max(ImageStat.Stat(image.convert("L")).stddev))
        jpeg = work / "still.jpg"
        image.save(jpeg, quality=90)
        images.append((t, jpeg.read_bytes()))
    if max(spread) < 3:
        return ["every frame is a single flat colour: the camera sees nothing or the scene is unlit"], []
    return [], images


def render(code: str, duration: float, width: int, height: int, out_path: Path, *, fps: int, quality: str,
           work: Path, on_progress=None, library: str = "") -> list[str]:
    """Render the approved scene to a clip at the output frame rate; returns errors."""
    times = [i / fps for i in range(max(2, round(duration * fps)))]

    def report(finished: int, total: int) -> None:
        if on_progress:
            on_progress(int(100 * finished / total))

    result = _run(code, duration, (width, height), times, SAMPLES[quality], work, True, report, library)
    if result.errors:
        return result.errors
    process = subprocess.run(
        [FFMPEG, "-hide_banner", "-y", "-framerate", str(fps), "-i", str(work / "frames" / "%05d.png"),
         "-vf", "noise=alls=2:allf=t,format=yuv420p",     # light grain hides banding in smooth gradients
         "-t", f"{duration:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "15", str(out_path)],
        capture_output=True, text=True)
    if process.returncode:
        raise RuntimeError(process.stderr[-800:])
    return []
