"""Render a time-seekable HTML animation to MP4 with headless Chromium + ffmpeg.

Each frame: seek all CSS/Web Animations and SVG SMIL to t, call window.renderFrame(t),
screenshot, and pipe the JPEG into ffmpeg. Network access is blocked: the page runs
model-generated code and must be self-contained.
"""
import contextlib
import io
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageStat
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from . import config
from .compose import FFMPEG

# Seeded Math.random so pages that ignore the "seed your randomness" rule still render stably
INIT_SCRIPT = """
(() => {
  let s = 0x9e3779b9;
  Math.random = () => { s |= 0; s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
})();
"""

SEEK = """t => {
  for (const a of document.getAnimations()) { a.pause(); a.currentTime = t * 1000; }
  for (const svg of document.querySelectorAll('svg')) {
    if (svg.pauseAnimations) { svg.pauseAnimations(); svg.setCurrentTime(t); }
  }
  if (typeof window.renderFrame === 'function') window.renderFrame(t);
}"""

KEYFRAME_POSITIONS = (0.12, 0.4, 0.7, 0.97)
MAX_ERRORS = 20
FRAME_TIMEOUT_MS = 30_000      # one frame taking longer than this is a broken page
MAX_AVG_FRAME_SECONDS = 3.0    # sustained slower rendering means the page is too expensive
SLOW_PAGE_HINT = ("The page is too expensive to render frame by frame in software-rendered headless "
                  "Chromium. Remove or simplify costly effects: large SVG blur/drop-shadow filters, "
                  "feTurbulence/displacement on big areas, backdrop-filter, huge canvases redrawn each "
                  "frame, or thousands of animated DOM nodes. Prefer gradients, opacity and transforms.")


@dataclass
class RenderResult:
    errors: list[str] = field(default_factory=list)
    keyframes: list[tuple[float, bytes]] = field(default_factory=list)
    strip: bytes = b""           # many small frames in one picture, to judge movement
    strip_step: float = 0.0      # seconds between them


STRIP_FRAMES = 24


def film_strip(frames: list[Image.Image], columns: int = 8) -> bytes:
    """Frames in reading order on one sheet."""
    width, height = frames[0].size
    sheet = Image.new("RGB", (columns * (width + 4), -(-len(frames) // columns) * (height + 4)), "white")
    for i, frame in enumerate(frames):
        sheet.paste(frame, (i % columns * (width + 4), i // columns * (height + 4)))
    out = io.BytesIO()
    sheet.save(out, "JPEG", quality=82)
    return out.getvalue()


def _frame_issues(keyframes: list[tuple[float, bytes]]) -> list[str]:
    stats = [ImageStat.Stat(Image.open(io.BytesIO(jpeg)).convert("L")) for _, jpeg in keyframes]
    if all(s.stddev[0] < 4 for s in stats):
        return ["Every sampled frame is blank (a single flat color); nothing is visible"]
    if len({jpeg for _, jpeg in keyframes}) == 1:
        return ["All sampled frames are identical; the animation does not move"]
    return []


@contextlib.contextmanager
def _open_page(width: int, height: int, scale: float, setup: str, errors: list[str]):
    """A page without network access whose script errors are collected. setup runs before the page's own scripts."""
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--disable-dev-shm-usage", "--font-render-hinting=none"])
        try:
            context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=scale)
            context.route("**/*", lambda route: route.continue_()
                          if route.request.url.startswith(("data:", "about:", "blob:")) else route.abort())
            context.add_init_script(INIT_SCRIPT + setup)      # before the page exists: set_content does not load a new one
            page = context.new_page()
            page.on("pageerror", lambda e: errors.append(f"JavaScript error: {e}"))
            page.on("console", lambda m: m.type == "error" and errors.append(f"console.error: {m.text}"))
            yield page
        finally:
            browser.close()


def stills(pages: list[str], width: int, height: int, *, setup: str = "", check: str = "") -> tuple[list[str], list[bytes]]:
    """One screenshot per static page; returns (errors, JPEGs). check: an expression that returns a list of problems."""
    errors: list[str] = []
    images = []
    with _open_page(width, height, 1, setup, errors) as page:
        for number, html in enumerate(pages):
            try:
                page.set_content(html, wait_until="load", timeout=30000)
                if number == 0 and check and not errors:
                    errors += page.evaluate(check)
                images.append(page.screenshot(type="jpeg", quality=90))
            except PlaywrightError as e:
                errors.append(e.message.splitlines()[0])
            if errors:
                return list(dict.fromkeys(errors)), []
    return [], images


def evaluate(expression: str, setup: str = ""):
    """Run an expression in an empty page after setup; returns (errors, value)."""
    errors: list[str] = []
    with _open_page(100, 100, 1, setup, errors) as page:
        page.set_content("<html><body></body></html>")
        return errors, None if errors else page.evaluate(expression)


def render(html: str, duration: float, width: int, height: int, out_path: Path, *,
           fps: int = config.FPS, scale: float = 1.0, setup: str = "") -> RenderResult:
    """width/height are CSS pixels; the output is width*scale x height*scale. setup: script to run before the page's own."""
    result = RenderResult()
    total = max(1, round(duration * fps))
    every, small = max(1, round(total / STRIP_FRAMES)), []
    keyframe_at = {min(total - 1, int(p * total)) for p in KEYFRAME_POSITIONS}

    ffmpeg = subprocess.Popen(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(fps),
         "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
         "-pix_fmt", "yuv420p", str(out_path)],
        stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        with _open_page(width, height, scale, setup, result.errors) as page:
            page.set_content(html, wait_until="load", timeout=30000)
            page.evaluate("document.fonts.ready.then(() => true)")
            if result.errors:
                return result

            started = time.monotonic()
            for i in range(total):
                t = i / fps
                try:
                    page.evaluate(SEEK, t)
                except PlaywrightTimeoutError:
                    result.errors.append(f"renderFrame({t:.2f}) did not finish in time. {SLOW_PAGE_HINT}")
                    return result
                except PlaywrightError as e:
                    result.errors.append(f"renderFrame({t:.2f}) threw: {e.message.splitlines()[0]}")
                    return result
                try:
                    jpeg = page.screenshot(type="jpeg", quality=92, animations="allow", caret="initial",
                                           timeout=FRAME_TIMEOUT_MS)
                except PlaywrightTimeoutError:
                    result.errors.append(f"The frame at t={t:.2f}s took over {FRAME_TIMEOUT_MS // 1000}s to paint. {SLOW_PAGE_HINT}")
                    return result
                elapsed = time.monotonic() - started
                if elapsed > 20 and elapsed / (i + 1) > MAX_AVG_FRAME_SECONDS:
                    result.errors.append(f"Frames take {elapsed / (i + 1):.1f}s each to paint. {SLOW_PAGE_HINT}")
                    return result
                if len(result.errors) >= MAX_ERRORS:      # the page fails on every frame
                    result.errors = list(dict.fromkeys(result.errors))
                    return result
                ffmpeg.stdin.write(jpeg)
                if i % every == every // 2 and len(small) < STRIP_FRAMES:
                    frame = Image.open(io.BytesIO(jpeg)).convert("RGB")
                    frame.thumbnail((240, 240))
                    small.append(frame)
                if i in keyframe_at:
                    result.keyframes.append((t, jpeg))
    finally:
        ffmpeg.stdin.close()
        ffmpeg.wait()

    if ffmpeg.returncode != 0:
        result.errors.append("ffmpeg failed: " + ffmpeg.stderr.read().decode()[-500:])
    result.errors += _frame_issues(result.keyframes)
    if small:
        result.strip, result.strip_step = film_strip(small), every / fps
    return result
