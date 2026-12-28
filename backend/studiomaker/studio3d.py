"""Animated 3D dramas: characters, places and shots as Blender scripts, path-traced on the GPU renderer.

The same steps as in studio.py. blender/puppet.py makes the characters talk and act and moves the camera. Candidates of a shot are
three stills; only the chosen one is rendered in full, which is where the GPU time goes.
"""
import base64
import json
import re
import textwrap
from pathlib import Path

from . import cast, config, edits, lipsync, models, realistic, soundtrack
from .animator import as_image_blocks, context_block
from .narration import Speech
from .store import RenderSettings
from .storyboard import EMOTIONS, Character, Place, Storyboard
from .studio import EFFORT

BLENDER = Path(__file__).parent / "blender"
ENGINE = "\n\n".join((BLENDER / name).read_text(encoding="utf-8") for name in ("looks.py", "puppet.py", "doll.py"))      # substance of the look, movement and camera, figures
SHEET_SECONDS = 3.0


def _motion() -> str:
    """The motion library as a Python literal that needs no module to decode: one character per number."""
    library = json.loads((Path(__file__).parent / "motion" / "library.json").read_text(encoding="utf-8"))
    for clip in library["clips"].values():
        clip["text"] = "".join(chr(384 + (b - 256 if b > 127 else b)) for b in base64.b64decode(clip.pop("data")))
    return repr(library)


MOTION = _motion()

# What each 3D style asks of its artists. "engine" names the look in blender/looks.py, which gives all materials their substance; "tall": the usual height of a grown-up.
LOOKS = {
    "toy3d": {"engine": "figure", "tall": 1.45, "people": "collectible anime figurines: a big smooth head on a small body, large printed eyes, satin surfaces. Proportions: grown-ups height 1.40-1.52, "
              "head 0.50; children 1.05; old people 1.28.", "sets": "rounded and slightly chunky, like a fine miniature set, with rich materials."},
    "cel3d": {"engine": "toon", "tall": 1.65, "people": "characters of a high-class anime series, drawn in 3D: the engine paints every material in two flat tones and adds the ink lines. Proportions: elegant and "
              "slender, grown-ups height 1.60-1.74, head 0.36-0.38, chin 0.7-0.9; children height 1.20, head 0.37; old people 1.50. Hair in dynamic pointed locks with a bold silhouette; clothes with a "
              "good cut, broad shoulders and a drawn-in waist (half width there about 0.75 * d[\"shoulder_width\"]). Plain clear colours; no fine texture, no tiny details, for each edge becomes a line.",
              "sets": "the painted background of an anime film: clear shapes, plain colours, crisp edges, atmosphere through light and colour; avoid tiny repeated geometry, for every edge becomes an ink line."},
    "film3d": {"engine": "film", "tall": 1.58, "people": "characters of an animated feature film for the whole family: a modelled nose, soft skin, combed hair and woven cloth, which the engine adds to the materials. "
               "Proportions: grown-ups height 1.54-1.66, head 0.41-0.43; children height 1.15, head 0.42; old people 1.42. Natural layered clothes with seams, folds, rolled sleeves and a waist (half width there about "
               "0.85 * d[\"shoulder_width\"]); hair in broad soft volumes.", "sets": "believable, lived-in and simplified, with natural materials and cinematic light: a clear key, a coloured rim, gentle depth."},
    "ink3d": {"engine": "ink", "tall": 1.65, "people": "figures of a Chinese ink-wash animation: the engine turns all materials into thinned ink with uneven edges, draws brush lines and lays them on rice paper. Proportions: elegant "
              "and slender, grown-ups height 1.60-1.74, head 0.36-0.38, chin 0.7-0.9; children height 1.20, head 0.37; old people 1.50. Large quiet shapes, long flowing hair, sleeves and ribbons; near-black, "
              "grey and white, with one accent in cinnabar, indigo or malachite green. No patterns or small details.", "sets": "an ink landscape or room: few large shapes and much empty space, dark near things, "
              "layers of paler ones behind (cut-out mountains, roofs, trees, 10 to 40 m away) that dissolve into the white of the paper; floor and sky pale; one small accent of cinnabar. No clutter."},
    "clay3d": {"engine": "clay", "tall": 1.30, "people": "puppets of a stop-motion film modelled from clay; the engine adds dents, fingerprints and small bead eyes, and moves them picture by picture. Proportions: "
               "grown-ups height 1.24-1.36, head 0.52, body_width 1.2-1.35; children height 1.0. Everything looks pressed and rolled by hand: thick rounded forms, hair as a few fat rolls or flat slabs, collars "
               "and buttons as separate lumps, soft edges, slight asymmetry, warm earthy colours. Nothing thin or sharp.", "sets": "a hand-built table-top set of clay, wood and card: thick, wobbly, "
               "rounded, slightly crooked, without glass or chrome."},
    "felt3d": {"engine": "felt", "tall": 1.30, "people": "needle-felted wool dolls; the engine adds fibres, fuzz and small bead eyes, and moves them picture by picture. Proportions: grown-ups height 1.24-1.36, "
               "head 0.52, body_width 1.2; children height 1.0. Soft plump forms, hair as thick rolls and buns of wool, clothes of felt with visible blanket stitches as small separate pieces, wooden or "
               "cloth buttons. Muted natural colours with one warm accent. Nothing thin, sharp or shiny.", "sets": "a sewn miniature world of felt, cotton wool, thread and wood: padded, rounded, cosy, without "
               "glass or chrome."},
}

NOT_REAL = """This is NOT a photorealistic shot: you work on an animated 3D series, stylised and path-traced to the standard of a theatrical feature. The rules above about
live-action footage, about never showing people and about scanned assets do not apply; the kit functions do. """

CHARACTER_BRIEF = NOT_REAL + """You are its character artist. All characters of the series share one style:
STYLE
The body frame, head and complete face with all its expressions are already made by make_doll(); never model eyes, nose, mouth, brows, eyelids or a head yourself. You design what
makes this character an individual: colours, hair, clothes, accessories.

Write a function build_ID() (with the character's id) that starts with d = make_doll("ID", ...), adds hair, clothes, hands, shoes and props, and returns d. Tools, all available without import:
SIGNATURES

- Units are metres; feet stand on z = 0; the figure faces -Y; its LEFT side is +X. Every part is parented to a joint and placed in that joint's own coordinates: d["head"] (at the base of the
  neck; d["middle"] is the middle of the skull seen from it, d["size"] the height of the bare head), d["torso"] (at the hips; useful heights: d["shoulder_z"], d["neck_z"]; half width d["shoulder_width"]),
  d["arm_l"], d["fore_l"], d["hand_l"], d["leg_l"], d["shin_l"], d["foot_l"] and the same with _r. Limbs hang along -Z with the lengths d["arm_length"], d["fore_length"], d["thigh_length"],
  d["shin_length"]. The engine turns the joints with recorded human motion, so nothing may bridge two joints except by overlapping round ends.
- d["face_point"](x, z, lift): a point on the front of the head, in head heights from its middle. The eyes lie at x = +-0.20, z = -0.085, brows end at about z = 0.14, the mouth at z = -0.30.
  Hair must leave eyes and mouth free: fringe tips stay above z = 0.05 between x = -0.32 and 0.32.
- d["swinging"] = [(joint, softness 0..1), ...]: loose parts (ponytail, ribbons, beard, skirt), each hanging from its own joint("name", location, parent); the engine lets them swing.
- d["hanging"] = [(joint, "l" or "r")]: a lantern or bag whose joint is a child of that hand; it hangs down along -Z.
- Faces of different people must differ: eye_shape, eye colour, skin, chin, hair colour, age and height. Keep to the proportions of the style given above.
- Animals and creatures use the same doll: skin is the colour of the fur; add ears, tail, a small muzzle pad under the nose, paws.

WHAT MAKES IT BEAUTIFUL
- Hair decides the silhouette: hair_cap first, then 15-45 broad overlapping lock() pieces in large clear shapes: fringe, side locks, back. Few big forms, not many thin ones. No bald spots.
- Three or four harmonious, clear colours as in the description, with one strong accent that is repeated (ribbon, collar, hem).
- Clothes fit the time and the person: robe() for historic dress; for modern dress loft() for shirt, jacket or skirt with collar, buttons, pocket, and trousers(). Add two or three telling details.
- srgb("#rrggbb") gives colours; shade(name, colour, roughness, ...) materials: hair 0.5, cloth 0.8, leather 0.5, metal with metallic. Every material name is unique to this character.
- At most 900,000 faces. No camera, no light, no floor. bmesh.ops is not available.

A finished character of the figurine style as the standard to reach (yours must look different, with the proportions and forms of your own style):

EXAMPLE

Only the function and its helpers inside it or before it; no other code runs. No `global`. Reply with the complete script."""


def _tools() -> str:
    """The helpers for artists with their descriptions, from the source."""
    source = (BLENDER / "doll.py").read_text(encoding="utf-8")
    wanted = ("shade", "solid", "joint", "make_doll", "loft", "lock", "hair_cap", "on_head", "limb_tube", "hands", "shoes", "robe", "sleeves", "trousers")
    found = re.findall(r'^def (\w+)(\([^\n]*\)):\n(?:    """([\s\S]*?)""")?', source, re.M)
    return "\n".join(f"- {name}{args}" + (": " + re.sub(r"\s+", " ", text) if text else "") for name, args, text in found if name in wanted)


CHARACTER_BRIEF = CHARACTER_BRIEF.replace("SIGNATURES", _tools()).replace("EXAMPLE", (BLENDER / "character_example.py").read_text(encoding="utf-8"))

PLACE_BRIEF = NOT_REAL + """You are its set designer. Build one place of the series entirely in code.

Write a function build_ID(mood="") (with the place's id) that builds the set with its light and returns a dict of 3-6 marks: name -> (x, y), standing positions for actors on the floor z = 0, at
least 0.9 m apart, with 0.6 m of free space around each and free sight from the -Y side.
- Units are metres, +Z up. Actors are about ACTOR m tall: scale doors, tables and chairs to them. The camera stands on the -Y side, usually 2-7 m away and at eye level, and turns up to 40 degrees
  to either side: build floor, a back wall and side parts wide and high enough that no picture shows the void (at least 9 m wide, 5 m deep behind the marks, 4.5 m high, or an open landscape
  with sky and distance), and leave the camera side open.
- Style, shared with the characters: STYLE A harmonious palette from the design system. Bevel everything. Kit assets may be used
  where they fit the stylised look.
- Light: a soft key from the front side that flatters faces at every mark, a coloured rim or window light from behind, practical lamps that glow, gentle fill; darker corners. No flat light, no black
  faces. mood (such as "night" or "cold") changes colour and strength where the description asks for it.
- Depth: something in front at the edges, the acting area, a detailed background that stays calm behind heads.
- Exact lettering of signs with kit.text. No people, no camera.
- bmesh.ops is not available; build meshes from vertices and faces with consistent outward winding.

Only the function and its helpers; no other code runs. No `global`. Reply with the complete script."""

SHOT_BRIEF = NOT_REAL + """You are the director. Characters and places are finished (see the images) and an engine makes the characters act; you call its functions. Your script is short:

place("shop", "night")
act("lin", [(0, {"at": "door", "facing": "chen", "gaze": (0.2, 0)}), (1.4, {"gesture": "point", "emotion": "angry"})])
act("chen", [(0, {"at": (0.6, 0.2), "facing": "lin", "emotion": "calm"}), (2.1, {"emotion": "sad", "gaze": (0, -0.6), "tilt": 6})])
film([(0, {"on": ["lin", "chen"], "size": "medium"}), (1.4, {"on": "lin", "size": "close", "angle": 22}), (3.0, {"on": "chen", "size": "extreme", "angle": -18}, "move", 1.6)], lens=70, fill=1.0)

- place(name, mood) first; it returns the marks. Then act() for every character in the shot, then your own additions, film() last, exactly once.
- act(name, steps, walk): each step (time, changes) blends in within 0.4 s and stays. Changes: "at" (mark or (x, y); people who talk stand 0.75-1.1 m apart), "facing" (a character's name, or
  degrees: 0 towards the camera side, 90 towards +X), "gesture" (GESTURE_IDS; "rest" is natural movement), "emotion" (EMOTION_IDS), "gaze" ((x, z), -1..1, x towards the character's
  own left), "energy" (overrides how lively the character is by nature, for an outburst), "tilt", "lean", "turn" (head, degrees), "eyes_closed", "z". walk=[(start, end)] while "at" changes: the step with the new "at" has time = start (about 0.9 m per second).
  Bodies move with recorded human motion: people shift their weight, talk with their hands in the mood of the line and take real steps whenever "at" changes. Use gestures sparingly, for
  actions that carry the story, never longer than 2 seconds except "work" (hands busy at a table) and "hold" (carrying something). Lip sync, blinking and the emotion of the spoken line happen by themselves; set emotion for listeners and over time.
- People in conversation turn towards each other but cheat towards the camera: use degrees such as 40 and -40 instead of names when both faces must be seen.
- film(script, lens, fstop, shake, fill): fill is the soft light that travels with the camera and keeps faces clear (1.0 by day, 0.5 in dark, moody scenes). script: (time, picture, "cut" or "move", seconds). A new picture every 1.5-3 seconds, on a line or a reaction. picture: "on" (name, [two names] or a point), "size" (wide, full,
  medium, close, extreme), "angle" (degrees round the subject; 15-35 gives a three-quarter face), "high" (metres above eye level), "side" (-0.3..0.3); or "from" and "at" as exact points.
  In 9:16 show two people at "medium" or wider. Stay on the -Y side.
- Add only what the shot needs beyond the place: a prop on the table, a phone screen, an extra light accent. Props held by characters are not possible unless they belong to the figure.
- Before you answer, check with the numbers of the set that no counter, cake, lantern or other object stands between the camera and a face that speaks: raise the camera ("high") or move it aside.
- Lettering that changes, such as a card that is opened: hide the old text completely before the new one shows; important writing stays readable, upright and uncovered for at least a second.
- Listeners react at the right word. The bottom 18% of the picture belongs to subtitles. No text except physical lettering.

Reply with the complete script.""".replace("EMOTION_IDS", ", ".join(EMOTIONS)).replace("GESTURE_IDS", ", ".join(re.findall(r'"([a-z-]+)": \{(?:"|\})', ENGINE[ENGINE.index("GESTURES = "):ENGINE.index("# How people talk")])))

SHEET = """
kit.backdrop((0.62, 0.70, 0.74), 14, 5, 8)
kit.softbox((-1.8, -2.6, 2.6), (0, 0, 0.9), 1.6, 160)
kit.softbox((2.4, -1.6, 1.8), (0, 0, 0.9), 1.4, 45, (0.85, 0.92, 1))
kit.softbox((1.2, 2.2, 2.6), (0, 0, 1.0), 1.0, 170, (1, 0.93, 0.85))
act(WHO, [(0, {"facing": 0}), (DURATION * 0.3, {"emotion": "happy", "gesture": "wave"}), (DURATION * 0.72, {"emotion": "angry", "gesture": "point", "turn": -14})])
film([(0, {"on": WHO, "size": "full", "angle": 26}), (DURATION * 0.3, {"on": WHO, "size": "close", "angle": 20}), (DURATION * 0.72, {"on": WHO, "size": "medium", "angle": -24})], fstop=8)
"""

VIEWS = """
marks = place(WHERE)
spots = list(marks.values())
for i, (x, y) in enumerate(spots[:3]):
    kit.lathe([(0.001, 0), (0.17, 0.02), (0.15, 0.55), (0.19, 0.85), (0.06, 0.98), (0.13, 1.08), (0.15, 1.2), (0.1, 1.34), (0.001, 1.38)], (x, y, 0), kit.paint((0.6, 0.63, 0.7), 0.6))
mx, my = sum(s[0] for s in spots) / len(spots), sum(s[1] for s in spots) / len(spots)
film([(0, {"from": (mx, my - 6.2, 1.5), "at": (mx, my, 1.35)}), (DURATION * 0.3, {"from": (mx - 2.4, my - 3.6, 1.35), "at": (mx + 0.4, my + 0.3, 1.0)}),
      (DURATION * 0.72, {"from": (spots[0][0] + 0.9, spots[0][1] - 2.1, 1.3), "at": (spots[0][0], spots[0][1], 1.1)})], lens=50)
"""


def _isolated(code: str, name: str) -> str:
    """The script in a function of its own, so that helpers of different artists do not overwrite each other."""
    return f"def make_{name}():\n{textwrap.indent(code, '    ')}\n    return build_{name}\n\n\nbuild_{name} = make_{name}()\n"


def library(drawings: dict[str, str]) -> str:
    """Characters and places together. drawings: "character:lin" or "place:shop" -> script."""
    kinds: dict[str, list[str]] = {"character": [], "place": []}
    parts = []
    for target, code in drawings.items():
        kind, name = target.split(":")
        kinds[kind].append(name)
        parts.append(_isolated(code, name))
    table = lambda names: "{" + ", ".join(f'"{n}": build_{n}' for n in names) + "}"
    return "\n\n".join(parts) + f"\n\nBUILDERS = {table(kinds['character'])}\nPLACES = {table(kinds['place'])}\n"


def stage(code: str, speech: dict | None = None, characters: list[Character] = (), look: str = "figure") -> str:
    """Everything that runs before a shot's own script."""
    return (f"SPEECH = {json.dumps(speech or {'fps': 30, 'lines': []}, ensure_ascii=False)}\nMANNER = {json.dumps(cast.manners(characters))}\nENERGY = {json.dumps(cast.energies(characters))}\nHABIT = {json.dumps(cast.habits(characters))}\nMOTION = {MOTION}\nLOOK = {json.dumps(look)}\n"
            f"{ENGINE}\n\n{code}")


def _extract(text: str, needed: str) -> str:
    blocks = [b for b in re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S) if needed in b]
    code = (max(blocks, key=len) if blocks else text if "```" not in text else "").strip()
    if needed not in code:
        raise models.ModelError("Model did not return a script")
    return code


def _develop(messages: list, needed: str, look, question_of_art: str, effort: str, rounds: int, model: models.ModelId, on_status, name: str,
             start: str = "") -> tuple[str, list[bytes]]:
    """Write a script, repair it until it renders, show the model its stills and let it improve them. start: an existing script that is to be changed."""
    on_status("modeling")
    ask, extract = lambda m: realistic._ask(m, effort, model), lambda t: _extract(t, needed)
    messages, code = edits.revise(ask, messages, start, extract) if start else edits.whole(ask, *ask(messages), extract)
    approved, pictures, fixes, reviews = None, [], 0, 0
    while True:
        on_status("test render")
        errors, stills = look(code)
        if errors:
            if fixes == config.MAX_FIX_ATTEMPTS + 1:
                if approved:
                    return approved, pictures
                raise RuntimeError(f"「{name}」制作失败：" + "; ".join(errors[:3]))
            fixes += 1
            on_status("fixing")
            question = "The script failed:\n" + "\n".join(f"- {e}" for e in errors[:10]) + "\n\nFix the cause. " + edits.HOW
            messages, code = edits.revise(ask, messages + [{"role": "user", "content": question}], code, extract)
            continue
        approved, pictures = code, [jpeg for _, jpeg in stills]
        if reviews == rounds:
            return approved, pictures
        reviews += 1
        on_status("reviewing")
        try:
            messages, revised = edits.revise(ask, messages + [{"role": "user", "content": as_image_blocks(stills) + [{"type": "text", "text": question_of_art}]}], code, extract,
                                             may_approve=True)
        except models.ModelError:          # what is there works; better that than nothing
            revised = None
        if revised is None:
            return approved, pictures
        code = revised


def draw(sb: Storyboard, thing: Character | Place, quality: str, model: models.ModelId, note: str = "", on_status=lambda text: None,
         session: str = "", start: str = "") -> tuple[str, list[bytes]]:
    """Model a character or a place. start: the script of an existing version, which is changed as the note says. Returns (script, pictures of it)."""
    effort, rounds = EFFORT[quality]
    person = isinstance(thing, Character)
    style = LOOKS[sb.style_id]
    brief = (CHARACTER_BRIEF.replace("STYLE", style["people"]) if person else PLACE_BRIEF.replace("STYLE", style["sets"]).replace("ACTOR", str(style["tall"]))).replace("build_ID", f"build_{thing.id}")
    look_text = (f"Drama: {sb.title}\nStory: {sb.storyline}\n\nDesign system:\n{sb.design}\n\nPicture format: {sb.aspect_ratio}\n\n"
                 f"{'Character' if person else 'Place'} {thing.id} ({thing.name}{', ' + thing.gender if person else ''}):\n{thing.look}" + (f"\n\nWish for this version: {note}" if note else ""))
    if start:
        look_text += f"\n\nIt exists already:\n```python\n{start}\n```\nChange what the wish and the description ask for and keep everything else exactly as it is. " + edits.HOW
    question = (("Your character in the engine: standing; waving with a happy face while talking; pointing with an angry face. Judge it like the art director of a theatrical 3D "
                 "animated film: is it appealing at first sight; is the hair full, with a clear silhouette, and are both eyes free of it; are clothes, colours and details as described; "
                 "does anything float, come apart, intersect badly or cover the face when posed?") if person else
                ("Your place, with grey figures on the first marks for scale: the whole, from the side, and close to a figure. Judge it like an art director: is it beautiful with a clear mood; does the "
                 "scale fit; is a face at the marks well lit and clear of clutter behind it; is there any void, floating or intersecting object, flat or burnt-out light?"))
    gpu = realistic.Renderer(session or f"model-{thing.id}", "work/studio3d")
    size = config.RESOLUTIONS[sb.aspect_ratio]
    target = f"{'character' if person else 'place'}:{thing.id}"

    def look(code: str):
        gpu.library = stage(library({target: code}), {"fps": 30, "lines": [{"speaker": thing.id, "start": SHEET_SECONDS * 0.3, "end": SHEET_SECONDS, "emotion": "happy",
                                                                             "mouth": [[0.5, 0.6]] * 90}]} if person else None, sb.characters, style["engine"])
        return gpu.stills((SHEET.replace("WHO", json.dumps(thing.id)) if person else VIEWS.replace("WHERE", json.dumps(thing.id))), SHEET_SECONDS, *size)

    try:
        return _develop([{"role": "user", "content": brief + "\n\n" + look_text}], f"def build_{thing.id}", look,
                        question + " If it is ready for production, reply with exactly APPROVED. Otherwise improve it. " + edits.HOW,
                        effort, rounds, model, on_status, thing.name, start)
    finally:
        gpu.close()


def briefing(sb: Storyboard, pictures: dict[str, list[bytes]], marks: dict[str, str]) -> list[dict]:
    """The rules for shots, and what the characters and places look like."""
    blocks = [{"type": "text", "text": SHOT_BRIEF}, {"type": "text", "text": soundtrack.effects_brief("# sound: knock 1.20")}]
    for kind, things in (("character", sb.characters), ("place", sb.places)):
        for thing in things:
            blocks.append({"type": "text", "text": f"{kind.capitalize()} \"{thing.id}\" ({thing.name}). {marks.get(f'{kind}:{thing.id}', '')}"})
            blocks += [b for b in as_image_blocks([(0.0, p) for p in pictures[f"{kind}:{thing.id}"][:2]]) if b["type"] == "image"]
    return blocks


def facts(target: str, code: str) -> str:
    """What a director must know about a model: the end of its script, where the marks or measurements are returned."""
    tail = code[code.rfind("return"):] if "return" in code else ""
    return f"It returns:\n{tail[:900]}" if target.startswith("place") else ""


def shoot(sb: Storyboard, index: int, duration: float, settings: RenderSettings, code: str, extra: list[dict], script: str, speech: Speech | None,
          note: str = "", on_status=lambda text: None, session: str = "shot") -> tuple[str, list[bytes]]:
    """A candidate for a shot: its script and three stills."""
    effort, rounds = EFFORT[settings.quality]
    shot = sb.shots[index]
    gpu = realistic.Renderer(session, "work/studio3d", stage(code, lipsync.lines_for_stage(speech, [c.id for c in sb.characters]), sb.characters, LOOKS[sb.style_id]["engine"]))
    size = config.RESOLUTIONS[sb.aspect_ratio]
    task = {"type": "text", "text": f"Shot {index + 1} of {len(sb.shots)}, DURATION={duration:.2f} s, format {sb.aspect_ratio}.\nPlace: {shot.place}\nScene: {shot.scene}\n{script}"
                                    + (f"\nDirection for this version: {note}" if note else "")}
    try:
        return _develop([{"role": "user", "content": [context_block(sb), *extra, task]}], "film(", lambda c: gpu.stills(c, duration, *size),
                        "Stills of your shot near its beginning, middle and end. Judge them as the director of an animated film: do they tell the moment; are faces large, lit and in frame, not cut off or "
                        "hidden; do people face each other and react; is anything intersecting or floating; is the bottom 18% free? If it is ready for the full render, reply with exactly "
                        "APPROVED. Otherwise improve it. " + edits.HOW, effort, rounds, settings.model, on_status, f"镜头 {index + 1}")
    finally:
        gpu.close()


def render(sb: Storyboard, duration: float, settings: RenderSettings, code: str, source: str, speech: Speech | None, clip: Path, on_progress=None,
           session: str = "final") -> None:
    """The full render of a chosen candidate."""
    gpu = realistic.Renderer(session, "work/studio3d", stage(code, lipsync.lines_for_stage(speech, [c.id for c in sb.characters]), sb.characters, LOOKS[sb.style_id]["engine"]))
    try:
        errors = gpu.render(source, duration, *config.output_size(sb.aspect_ratio, settings.resolution), clip, fps=settings.fps, quality=settings.quality, on_progress=on_progress)
    finally:
        gpu.close()
    if errors:
        raise RuntimeError("; ".join(errors[:3]))
