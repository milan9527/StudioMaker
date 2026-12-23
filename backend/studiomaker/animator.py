"""The selected model writes each shot as a deterministic, code-driven HTML animation.

The contract mirrors frame-accurate renderers such as Remotion: every frame is a pure
function of time, so a headless browser can seek to any t and screenshot it.
"""
import base64
import re

from . import models
from .storyboard import Storyboard

SYSTEM_PROMPT = """You are a senior motion designer who builds animations in code. You write one
self-contained HTML document per shot of a video; a headless Chromium renders it frame by frame.

Rendering contract (follow exactly; violations break the render):
- The page is exactly WIDTH x HEIGHT CSS pixels (given per shot). Set html/body to that size,
  margin 0, overflow hidden, and paint the full background yourself.
- Everything is inline: HTML, CSS, SVG, Canvas 2D, JavaScript. No network: no external fonts,
  scripts, images or CDNs. data: URIs are fine. Fonts: "Noto Sans CJK SC", "Noto Serif CJK SC",
  sans-serif, serif, monospace; emoji render with Noto Color Emoji.
- Time is controlled by the renderer, never by the clock. For each frame it pauses every CSS
  animation / Web Animation (document.getAnimations()) and seeks it to t, seeks SVG SMIL to t,
  then calls window.renderFrame(t) if you define it (t in seconds, 0 <= t <= DURATION).
  - Use CSS @keyframes animations (animation-delay to sequence them, fill-mode both) and/or
    window.renderFrame(t) for JS-driven motion (canvas drawing, counters, generative art).
  - renderFrame must be a pure function of t: compute state from t, never accumulate between
    calls; seed any randomness (e.g. mulberry32) and pre-compute particles once at load.
  - Never use requestAnimationFrame, setTimeout/setInterval, Date, performance.now, CSS
    transitions, or create animations inside renderFrame.
- The shot lasts DURATION seconds. Content should be visible from about t=0.2s; reach the final
  composition by about DURATION-0.6s and hold it with only subtle motion. The editor adds a
  0.25s fade at both ends, so do not add your own fade to black.
- Subtitles are burned into the bottom 18% of the frame: keep that band free of text and key
  elements (background is fine). Keep 6% safe margins on the other sides.

Performance: every frame is screenshotted by software-rendered headless Chromium (no GPU), at up to
1.5x pixel density, so each frame must paint in well under a second. Avoid large SVG blur or
drop-shadow filters, feTurbulence/displacement maps over big areas, backdrop-filter, and redrawing
huge canvases; get softness from gradients and opacity instead, and keep animated nodes to a few
hundred.

Craft:
- Follow the video's design system exactly (palette, type, illustration style, recurring
  elements) so separately-built shots look like one film. If it gives sizes in pixels for a different canvas,
  scale them proportionally to WIDTH x HEIGHT.
- Real motion design: eased curves (cubic-bezier), staggered entrances, overlapping action,
  layered depth and parallax, and continuous subtle motion (drift, breathing, particles) so no
  frame looks frozen. One clear focal point at a time.
- Text must be large, high-contrast and never overflow its container; CJK text needs
  word-break: keep-all or explicit line breaks. On-screen text is in the video's language.
- Build illustrations from SVG shapes and gradients; make them rich and polished, not clip-art.

Reply with only the complete HTML document in a single ```html code block."""


def context_block(sb: Storyboard) -> dict:
    """Video-wide context shared by every shot request (cached prefix)."""
    shots = "\n".join(f"{i + 1}. scene: {s.scene}\n   narration: {s.narration}" for i, s in enumerate(sb.shots))
    text = (f"Video title: {sb.title}\nLanguage: {sb.language}\nAspect ratio: {sb.aspect_ratio}\n\n"
            f"Design system:\n{sb.design}\n\nAll shots, for continuity:\n{shots}")
    return {"type": "text", "text": text, "cache_control": {"type": "ephemeral"}}


def shot_block(sb: Storyboard, index: int, duration: float, width: int, height: int) -> dict:
    shot = sb.shots[index]
    return {"type": "text", "text": (
        f"Build shot {index + 1} of {len(sb.shots)}.\n"
        f"WIDTH={width} HEIGHT={height} DURATION={duration:.2f}\n"
        f"Scene: {shot.scene}\n"
        + (f"Narration (read by TTS over this shot): {shot.narration}" if shot.narration
           else "No narration: the on-screen text carries the message and the bottom band is free."))}


def as_image_blocks(frames: list[tuple[float, bytes]]) -> list:
    content: list = []
    for t, jpeg in frames:
        content.append({"type": "text", "text": f"Frame at t={t:.1f}s:"})
        content.append({"type": "image", "source": {
            "type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(jpeg).decode()}})
    return content


def extract_html(text: str) -> str:
    m = re.search(r"```(?:html)?\s*\n(.*?)```", text, re.S)
    html = (m.group(1) if m else text).strip()
    if "<html" not in html.lower() and "<body" not in html.lower() and "<svg" not in html.lower():
        raise models.ModelError("Model did not return an HTML document")
    return html


def write_shot(sb: Storyboard, index: int, duration: float, width: int, height: int,
               effort: str | None = None, *, model: models.ModelId) -> tuple[list, str]:
    """Returns (conversation so far, html) so follow-up fixes can continue the same thread."""
    messages = [{"role": "user", "content": [context_block(sb), shot_block(sb, index, duration, width, height)]}]
    text, content = models.provider(model).complete(system=SYSTEM_PROMPT, messages=messages, effort=effort)
    return messages + [{"role": "assistant", "content": content}], extract_html(text)


def fix_errors(messages: list, errors: list[str], effort: str | None = None, *, model: models.ModelId) -> tuple[list, str]:
    """Send render errors back to the model and get a corrected document."""
    report = "\n".join(f"- {e}" for e in errors[:15])
    messages = messages + [{"role": "user", "content":
        f"Rendering this shot failed or looked wrong:\n{report}\n\n"
        "Fix the problems and reply with the complete corrected HTML document."}]
    text, content = models.provider(model).complete(system=SYSTEM_PROMPT, messages=messages, effort=effort)
    return messages + [{"role": "assistant", "content": content}], extract_html(text)


def review(messages: list, keyframes: list[tuple[float, bytes]],
           effort: str | None = None, *, model: models.ModelId) -> tuple[list, str | None]:
    """Show the model rendered keyframes; returns a revised HTML document, or None if it approves."""
    content = as_image_blocks(keyframes)
    content.append({"type": "text", "text": (
        "These are frames rendered from your HTML. Check them critically: text overflowing or "
        "clipped, elements overlapping, content in the bottom subtitle band, empty or unbalanced "
        "frames, illegible text, broken or crude illustrations, and fidelity to the scene and "
        "design system. If the shot is good, reply with exactly APPROVED. Otherwise reply with "
        "the complete improved HTML document in a ```html block.")})
    messages = messages + [{"role": "user", "content": content}]
    text, content = models.provider(model).complete(system=SYSTEM_PROMPT, messages=messages, effort=effort)
    if "```" not in text and "APPROVED" in text:
        return messages, None
    return messages + [{"role": "assistant", "content": content}], extract_html(text)
