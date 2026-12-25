"""The places of a short drama, drawn once as layered stages, so that every shot plays in the same room.

The model draws a wide stage in layers; stage.js moves a camera over it and puts the characters on its floor.
"""
import json

from . import edits, models, renderer
from .animator import as_image_blocks
from .cast import _extract, setup
from .storyboard import Place, Storyboard

SYSTEM_PROMPT = """You are the background artist of an animation studio. You draw one place of a short drama as a layered stage, in SVG code. An
engine puts the actors on its floor and moves a camera over it, so every shot of the series shows the same place.

Write JavaScript that adds your place to the existing global object SETS:

SETS.shop = {
  width: 2600, height: 1900,        // size of the stage in units; between 2200 and 3400 wide, 1700-2000 high
  floor: 1560,                      // y on which the actors' feet stand
  person: 900,                      // height of a standing adult in units; draw doors, tables and chairs to this scale
  marks: { door: 420, counter: 1300, shelf: 2050 },   // x of 3-6 useful standing positions, at least 420 apart
  layers: [                         // from far to near; the actors stand at depth 1
    { depth: 0.55, draw: (s) => `...sky, distant buildings...` },
    { depth: 0.85, draw: (s) => `...back wall, windows, shelves...` },
    { depth: 0.96, draw: (s, t) => `...things just behind the actors, with small movement such as rain or a flickering lamp...` },
    { depth: 1.15, draw: (s) => `...a few things in front of the actors: table edge, plant, railing...` },
  ],
};

- draw returns SVG markup in stage units. s.time may be "" or a mood such as "night", "cold" or "dawn": tint light and windows accordingly where the
  description asks for changes. Only layers whose function takes t are redrawn for every frame: keep those under about 40 elements, everything else static.
- Each layer covers the full width of the stage plus 500 units beyond both sides, and the back layers the full height plus 200 units above and below, as
  layers slide against each other when the camera moves. The floor must reach the bottom.
- The camera shows anything from the whole stage height down to a face: draw detail that holds up in close-ups behind a head (y 650-1000), with a clear,
  calmer area there so that faces stand out. No important object may stand where an actor's face will be at a mark.
- Front layers stay below y = floor - 0.45 * person, except slim things at the far left or right edge. If people talk across a counter or table, draw it in
  front (depth 1.02-1.1), waist-high, so that actors stand behind it, and say so in a comment with the mark names.

Quality: a professional background, not clip-art. Follow the design system and the description of the place exactly.
- One clear perspective: a frontal view with a horizon at about y = floor - 0.8 * person; floor boards or tiles converge towards its centre.
- Light tells the time and mood: visible light sources with soft pools and gradients, darker corners, one shadow direction, rim light on edges, light on the floor.
- Rich but ordered: large shapes first, then furniture with thickness, then props in groups, then small signs of life. Exact lettering for signs,
  in "Noto Sans CJK SC" or "Noto Serif CJK SC".
- Outlines as in the design system: thinner (3) and less dark in the back layers than on the characters (5), so that people stand out.
- 150-420 elements in total. Repeat things with small loops and vary them by index. No filters except at most two feGaussianBlur glows in static layers, no
  masks, no <image>. Gradient ids start with the id of the place.

Code rules: plain JavaScript with constants, helper functions and the one SETS entry. No DOM access, no Math.random (use a seeded helper), no timers.
Never draw people. Reply with only the complete code in a single ```js code block."""

# A grey figure for scale, and three camera positions
SHEET = """<html><body style="margin:0;background:#000"><script>{
CAST._ = (s) => '<g fill="#9aa3b2" stroke="#5b6475" stroke-width="5"><path d="M120 1000 L150 520 L130 300 Q200 240 270 300 L250 520 L280 1000 L215 1000 L200 620 L185 1000 Z"/><circle cx="200" cy="150" r="88"/></g>';
CAST._.head = { x: 200, y: 150, r: 85 };
const stage = Stage.scene(ID), names = Object.keys(stage.set.marks), a = stage.actor("_");
a.at(0, { x: names[Math.min(1, names.length - 1)] }); stage.frame(1.2);
stage.camera(0, [[0, VIEW]], { drift: 0 });
}</script></body></html>"""
VIEWS = ('{ on: stage.set.width / 2, size: "wide" }', '{ on: "_", size: "full" }', '{ on: "_", size: "medium" }')

CHECK = """id => {
  const s = SETS[id], errors = [];
  if (!s) return [`SETS.${id} is missing`];
  for (const k of ["width", "height", "floor", "person"]) if (!(s[k] > 0)) errors.push(`SETS.${id}.${k} is missing`);
  if (!s.marks || Object.values(s.marks).filter((x) => x > 0 && x < s.width).length < 2) errors.push(`SETS.${id}.marks needs at least two positions inside the stage`);
  if (!Array.isArray(s.layers) || s.layers.length < 2 || !s.layers.some((l) => l.depth < 1)) return [...errors, `SETS.${id}.layers needs at least two layers, one of them behind the actors`];
  s.layers.forEach((l, i) => { const m = l.draw({ time: "" }, 0.5);
    if (typeof m !== "string" || !m.trim().startsWith("<")) errors.push(`layer ${i} must return SVG markup`);
    else if (/undefined|NaN/.test(m)) errors.push(`layer ${i} writes undefined or NaN into its markup`); });
  return errors;
}"""


def write(sb: Storyboard, place: Place, effort: str | None = None, *, model: models.ModelId, note: str = "") -> tuple[list, str]:
    """Returns (conversation so far, code of one place)."""
    scenes = "\n".join(f"- {s.scene}" for s in sb.shots if s.place in ("", place.id))
    messages = [{"role": "user", "content":
        f"Drama: {sb.title}\nStory: {sb.storyline}\n\nDesign system:\n{sb.design}\n\nPicture format: {sb.aspect_ratio}\n\n"
        f"Draw {place.id} ({place.name}): SETS.{place.id}.\n{place.look}\n\nWhat happens here:\n{scenes or '-'}" + (f"\n\nWish for this version: {note}" if note else "")}]
    text, content = models.provider(model).complete(system=SYSTEM_PROMPT, messages=messages, effort=effort)
    return messages + [{"role": "assistant", "content": content}], _extract(text, "SETS")


def _ask(messages: list, effort: str | None, model: models.ModelId) -> tuple[list, str]:
    text, reply = models.provider(model).complete(system=SYSTEM_PROMPT, messages=messages, effort=effort)
    return messages + [{"role": "assistant", "content": reply}], text


def fix_errors(messages: list, errors: list[str], effort: str | None = None, *, model: models.ModelId, code: str) -> tuple[list, str]:
    question = "The code failed:\n" + "\n".join(f"- {e}" for e in errors[:10]) + "\n\nFix the cause. " + edits.HOW
    return edits.revise(lambda m: _ask(m, effort, model), messages + [{"role": "user", "content": question}], code, lambda t: _extract(t, "SETS"))


def review(messages: list, views: list[bytes], effort: str | None = None, *, model: models.ModelId, code: str) -> tuple[list, str | None]:
    """Show the model its place; returns revised code, or None if it approves."""
    content = as_image_blocks([(float(i), view) for i, view in enumerate(views)])
    content.append({"type": "text", "text": (
        "Your stage: as a whole, with a full figure, and waist up. The grey figure shows the scale of an adult. Judge it as an art director: is it "
        "beautiful and does it set the mood; is the perspective consistent; do furniture and doors fit the figure; does the figure stand "
        "on the floor and stand out from the background, with nothing growing out of its head; are there gaps, floating objects or hard edges where a layer "
        "ends; is lettering correct; does it match the description? If it is ready for filming, reply with exactly APPROVED. "
        "Otherwise improve it. " + edits.HOW)})
    return edits.revise(lambda m: _ask(m, effort, model), messages + [{"role": "user", "content": content}], code, lambda t: _extract(t, "SETS"), may_approve=True)


def views(place_id: str, code: str, aspect_ratio: str = "9:16") -> tuple[list[str], list[bytes]]:
    """Check a place and look at it through the camera; returns (errors, JPEGs)."""
    width, height = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (960, 960)}[aspect_ratio]
    pages = [SHEET.replace("ID", json.dumps(place_id), 1).replace("VIEW", view) for view in VIEWS]
    return renderer.stills(pages, width, height, setup=setup(code), check=f"({CHECK})({json.dumps(place_id)})")


def layout(code: str, place_id: str) -> str:
    """The measurements of a place that a director has to know."""
    _, facts = renderer.evaluate(f"(() => {{ const s = SETS[{json.dumps(place_id)}]; return `Stage units: ${{s.width}} x ${{s.height}}, floor y ${{s.floor}}, "
                                 f"adult ${{s.person}} tall. Marks (x): ${{Object.entries(s.marks).map(([k, v]) => k + ' ' + v).join(', ')}}.`; }})()", setup(code))
    return facts or ""
