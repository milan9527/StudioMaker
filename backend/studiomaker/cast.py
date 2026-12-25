"""The characters of a short drama, drawn once as code so that every shot shows the same people.

The model writes a drawing function for each character; stage.js moves them. Their look is checked on model sheets.
"""
import json
import re
from pathlib import Path

from . import edits, models, renderer
from .animator import as_image_blocks
from .storyboard import EMOTIONS, Character, Storyboard

STAGE = (Path(__file__).parent / "stage.js").read_text(encoding="utf-8")
MOTION = (Path(__file__).parent / "motion" / "library.json").read_text(encoding="utf-8")
SHEET_SIZE = (1280, 720)

SYSTEM_PROMPT = """You are a character designer in an animation studio. You draw one character of a short drama as SVG, in code. An
engine then calls your drawing for every frame to make the character talk and act, so all shots show the same person.
Colleagues draw the other characters at the same time; the house style below makes them look like one series.

Write JavaScript that adds your character to the existing global object CAST:

CAST.lin = (s) => `...SVG markup...`;
CAST.lin.head = { x: 200, y: 150, r: 85 };   // centre and radius of the face, hair not included

Box: 400 x 1000 units, feet on y = 1000, centred on x = 200. An adult fills about y 40-1000 with a head about 170-190 tall (hair
included); children are smaller and stand on the same y = 1000 (a seven-year-old starts at about y = 380, with a larger head in
proportion). Draw each character in a three-quarter view facing slightly to the RIGHT; the engine mirrors it when needed.

s describes the moment. Use all of it:
- s.mouth(x, y, width, lipColor): returns the finished mouth for this frame, with lip sync and expression. Insert it at the mouth's
  centre, inside the head group. width is the width of the relaxed mouth, about 0.4 of the face's radius... 0.55 for a wide mouth. Never
  draw a mouth yourself.
- s.emotion: one of EMOTION_IDS. Brows, eye shape, eyelids, cheeks and small signs (tear, sweat drop, blush, shadow over the eyes)
  must make each one readable at a glance and clearly different from the others.
- s.blink: 0 open - 1 closed. Close the eyelids accordingly; at 1 the eye is one curved lash line.
- s.gaze.x, s.gaze.y: -1 to 1. Shift iris and highlight within the eye (positive x = to the right, towards where the face is turned).
- s.breathe: -1 to 1, move the chest by a unit or two; s.shoulders: units (-10 to 20), move both shoulders and upper arms up by this much: fear and shrugs live here.
- s.joint(name, x, y): the transform of a movable part whose joint is at (x, y). The engine moves the figure with recorded human motion, so every joint must exist. Draw every limb hanging
  straight down, one group per part, nested as in a body:
  <g transform="${s.joint("legL", 172, 560)}"> thigh from (172,560) to (172,760)
    <g transform="${s.joint("shinL", 172, 760)}"> shin to the ankle (172,935)
      <g transform="${s.joint("footL", 172, 935)}"> shoe, sole on y = 1000, toe to the right </g></g></g>
  the same for "legR", "shinR", "footR" around x = 226, and
  <g transform="${s.joint("chest", 200, 545)}"> torso above the waist, both arms, neck and head:
    <g transform="${s.joint("armR", 268, 335)}"> upper arm to the elbow (268,475)
      <g transform="${s.joint("foreR", 268, 475)}"> forearm to the wrist (268,600)
        <g transform="${s.joint("handR", 268, 600)}"> hand, fingers down to about y = 650 </g></g></g>  ("armL", "foreL", "handL" around x = 132)
    <g transform="${s.joint("head", 205, 262)}"> neck, face, hair </g></g>
  Adapt the coordinates to your figure; the example is an adult. "L" and "R" are the left and right of the picture. The hips, belt and the lower part of a coat or robe stay outside "chest".
- Loose things swing: put hanging hair, plaits and long ribbons into <g transform="${s.joint("hair", x, y)}">, their ends or a second tail into "tail" (both inside "head"), a skirt,
  coat or robe below the belt into "skirt", the hanging part of a wide sleeve into "sleeveL"/"sleeveR" (inside the forearm, joint at the wrist), and a carried object such as a lantern or bag
  into "propL"/"propR" (inside the hand, joint at the grip); it hangs down whatever the arm does.
- Overlap parts at the joints with round forms of the same colour: knee and elbow bend up to 130 degrees, arms rise above the head, limbs shorten a little when they point at the viewer.
  No outline may cross a joint. Under a long robe the legs still exist: at least the shins and shoes are visible below the hem, and the hem is wide enough for a stride.

House style (units of the box): outlines in one very dark tone of the design system, 5 wide around body and hair, 3.5 inside clothes, 3 in
the face, round joins; eyes about 0.34 r tall and 0.30 r wide (r = head.r; older people and tough men 0.7 of that), their centres on
y = head.y + 0.08 r at x = head.x - 0.22 r and head.x + 0.44 r (the far eye slightly narrower); nose a small stroke at
(head.x + 0.24 r, head.y + 0.34 r); mouth centre at (head.x + 0.16 r, head.y + 0.60 r); shadows fall on the left side; skin has one shadow tone.

Quality: this must look like a professional webtoon, not clip-art. Follow the design system's drawing style and the
character's look exactly.
- Natural proportions and a graceful outline drawn with curves (C and Q commands), not stacked rectangles and ellipses. Neck, shoulders,
  waist, folds, collars, cuffs, shoes.
- Face: jaw and chin shape typical of age and character; large expressive eyes with upper lash line, iris gradient, pupil and highlight; a
  small nose; ears; brows as tapered shapes. Older people get wrinkles, softer cheeks, grey hair.
- Hair in layers: a back part behind the head and front locks over the forehead, base colour, one shadow tone and highlight strands.
- One shadow tone per colour on the side away from the light, and thin dark outlines of varying width.
- Order: back hair, legs, torso, arms, neck, head with face and front hair (arms may go last).
- Keep the drawing under about 160 elements and avoid filters, masks, <image> and <text>. Gradient ids must be unique per character
  (prefix them with the character id) and defined inside its markup.

Code rules: plain JavaScript that only defines constants, helper functions and the one CAST entry, a pure function of s. No DOM access,
no Math.random, no timers.

Reply with only the complete code in a single ```js code block.""".replace("EMOTION_IDS", ", ".join(EMOTIONS))

BRIEF = """Rules for shots of this drama; they replace the ones about fades, narration, backgrounds and illustrated people above.
Characters and places are finished drawings (see the images). You are the director: you place the actors, let them act, move the camera, and add the few props
and effects this shot needs. Never draw people or rebuild the place. Your document needs little more than one script:

  const stage = Stage.scene("shop", { time: "night" });          // the place fills the page; time or mood as the design system defines
  const lin = stage.actor("lin"), chen = stage.actor("chen");
  window.renderFrame = (t) => {
    lin.at(t, { x: "door", facing: "right", gaze: [0.6, 0], emotion: t < 1.8 ? "calm" : "surprised", gesture: [[0, "rest"], [1.4, "point"]] });
    chen.at(t, { x: 1300, facing: "left" });
    stage.camera(t, [[0, { on: ["lin", "chen"], size: "medium" }], [1.6, { on: "lin", size: "close" }], [3.2, { on: "lin", size: "extreme" }, "move", 1.5]]);
    stage.frame(t);
  };

- Order inside renderFrame: actors, then camera, then your own props, then stage.frame(t).
- stage.actor(id).at(t, options). x: a mark of the place or a number in stage units (people talking to each other stand 340-480 apart, in 9:16 rather 340-400). y (feet, default the
  floor) and height (1 = an adult) only for sitting or raised positions. facing "left" | "right". Lip sync, blinking, breathing, small movements while talking and
  the emotion of the spoken line happen by themselves. emotion overrides it; set it for listeners and over time. Emotions: {emotions}.
  Bodies move by themselves with recorded human motion: people shift their weight, talk with their hands in the mood of the line, and walk with real steps whenever x changes: 250-400
  units per second, eased only at the start and end (Stage.step with a duration that fits the distance). So use gestures sparingly, for actions that carry the story:
  gesture: [[time, name], ...]: point, wave, hands-up, hips, phone, think, crossed, shrug, reach, chest, plead; "rest" returns to natural movement. Never hold one longer than 2 seconds,
  except work (both hands busy at a table) and hold (both hands carry something in front), which may last. energy (0-1) overrides how lively the character is by nature, for an outburst.
  weep: true (with emotion "sad") and laugh: true play whole-body crying and laughing. gaze: [x, y] from -1 to 1, x towards the facing side. tilt, lean: degrees. eyesClosed, opacity.
- stage.camera(t, script, {{ shake, drift }}). script: [time, picture, "cut" or "move", seconds of the move]. picture: {{ on: actor, [actors] or an x, size: "wide" | "full" |
  "medium" | "close" | "extreme", side: -0.2..0.2 shifts the frame so the actor looks into free space, up }} or exact {{ x, y, width }} in stage units.
  Cut like a drama: a new picture every 1.5-3 seconds, on a line or a reaction. A speaker's face must be large enough to read the lips. Two people
  fit into one picture at "medium" or wider. In 9:16 never ask for a "close" of two people. shake 0-1 only at a shock.
- stage.behind and stage.before are SVG groups in stage units, behind and in front of the actors: add the props of this shot there (created once, moved in
  renderFrame). A full-screen insert, such as a phone message, is an SVG or HTML element over the page, shown for its seconds only.
- stage.mark("door") gives an x; Stage.step([[0, 300], [1.5, 420]], t, 0.8) blends numbers; Stage.lineAt("lin", t) tells whether someone is speaking.
- Light changes: a semi-transparent rectangle with a gradient over the page, mix-blend-mode multiply or screen, below any insert.
- Listeners react: change their emotion, gaze and posture at the right word. Nobody stands frozen or stares past the partner.
- The bottom 18% belongs to the subtitles. No subtitles, speech bubbles, names or narration text. Shots are joined by straight cuts: no fades, and the picture is
  complete at t = 0."""


def brief() -> str:
    return BRIEF.replace("{emotions}", ", ".join(EMOTIONS)).replace("{{", "{").replace("}}", "}")


def script(sb: Storyboard, index: int, speech) -> str:
    """The dialogue of a shot with its recorded times."""
    if not speech:
        return "Nobody speaks in this shot; tell it with action, looks and light."
    names = {c.id: c.name for c in sb.characters}
    return "Dialogue, already recorded (seconds from the start of the shot):\n" + "\n".join(
        f"- {line.start:.2f}-{line.end:.2f} {line.speaker} ({names.get(line.speaker, '?')}), {line.emotion}: {line.text}" for line in speech.lines)


def manners(characters: list[Character]) -> dict[str, str]:
    """How each character stands and walks: man, woman, elder or child."""
    def kind(c: Character) -> str:
        if re.search(r"grand(pa|ma)|elder", c.voice) or re.search(r"\b([6-9]\d|elderly|old (man|woman))\b", c.look[:160], re.I):
            return "elder"
        if "child" in c.voice or re.search(r"\b(boy|girl|child) (of|aged) \d\b", c.look[:160], re.I):
            return "child"
        return "man" if c.gender == "male" else "woman"
    return {c.id: kind(c) for c in characters}


def energies(characters: list[Character]) -> dict[str, float]:
    return {c.id: c.energy for c in characters}


def habits(characters: list[Character]) -> dict[str, str]:
    return {c.id: c.habit for c in characters if c.habit}


def setup(library: str, stage_speech: dict | None = None, manner: dict[str, str] | None = None, energy: dict[str, float] | None = None,
          habit: dict[str, str] | None = None) -> str:
    """The script a page of the drama needs before its own: speech, motion, engine and characters."""
    data = json.dumps(stage_speech or {"fps": 30, "lines": []}, ensure_ascii=False)
    return f"window.SPEECH = {data};\nwindow.MOTION = {MOTION};\nwindow.MANNER = {json.dumps(manner or {})};\nwindow.ENERGY = {json.dumps(energy or {})};\nwindow.HABIT = {json.dumps(habit or {})};\n{STAGE}\n{library}"


def _extract(text: str, needed: str = "CAST") -> str:
    m = re.search(r"```(?:javascript|js)?\s*\n(.*?)```", text, re.S)
    code = (m.group(1) if m else text).strip()
    if needed not in code:
        raise models.ModelError("Model did not return a drawing")
    return code


def _ask(messages: list, effort: str | None, model: models.ModelId) -> tuple[list, str]:
    text, content = models.provider(model).complete(system=SYSTEM_PROMPT, messages=messages, effort=effort)
    return messages + [{"role": "assistant", "content": content}], text


def write(sb: Storyboard, character: Character, effort: str | None = None, *, model: models.ModelId, note: str = "") -> tuple[list, str]:
    """Returns (conversation so far, code of one character)."""
    people = "\n".join(f"- {c.id} ({c.name}, {c.gender}): {c.look}" for c in sb.characters)
    messages, text = _ask([{"role": "user", "content":
        f"Drama: {sb.title}\nStory: {sb.storyline}\n\nDesign system:\n{sb.design}\n\nCast:\n{people}\n\n"
        f"Draw {character.id} ({character.name}): CAST.{character.id}." + (f"\n\nWish for this version: {note}" if note else "")}], effort, model)
    return messages, _extract(text)


def fix_errors(messages: list, errors: list[str], effort: str | None = None, *, model: models.ModelId, code: str) -> tuple[list, str]:
    question = "The code failed:\n" + "\n".join(f"- {e}" for e in errors[:10]) + "\n\nFix the cause. " + edits.HOW
    return edits.revise(lambda m: _ask(m, effort, model), messages + [{"role": "user", "content": question}], code, _extract)


def review(messages: list, sheet: bytes, effort: str | None = None, *, model: models.ModelId, code: str) -> tuple[list, str | None]:
    """Show the model its character; returns revised code, or None if it approves."""
    content = as_image_blocks([(0.0, sheet)])
    content.append({"type": "text", "text": (
        "Model sheet of your character: standing, in mid-stride towards the left while pointing, then the seven emotions while talking, with "
        "different gestures. Judge it as an art director would: are proportions natural and is the face attractive and in keeping with "
        "age and role; does the hair sit properly on the head; are neck, shoulders, arms, hands, knees and feet connected without gaps in every pose, and do limbs bend like a body and not like sticks; are "
        "the eyes aligned and the mouth in the right place and size; is every emotion readable and different; does it match the "
        "description; would it pass in a published webtoon? If it is ready for filming, reply with exactly APPROVED. "
        "Otherwise improve it. " + edits.HOW)})
    return edits.revise(lambda m: _ask(m, effort, model), messages + [{"role": "user", "content": content}], code, _extract, may_approve=True)


def library(drawings: list[str]) -> str:
    """Drawings together, each with its own helpers."""
    return "\n".join(f"(() => {{\n{code}\n}})();" for code in drawings)


CHECK = """ids => ids.flatMap(id => {
  const draw = CAST[id];
  if (typeof draw !== 'function') return [`CAST.${id} is missing`];
  if (!draw.head || !(draw.head.r > 20)) return [`CAST.${id}.head is missing`];
  const seen = new Set(), pose = (emotion, extra) => { const s = Stage.state(id, 0, { emotion, mouth: { open: 0.5, wide: 0.5 }, ...extra }), joint = s.joint; s.joint = (n, x, y) => { seen.add(n); return joint(n, x, y); }; return draw(s); };
  const all = EMOTIONS.map((e) => pose(e)), errors = [];
  if (all.some((m) => typeof m !== 'string' || !m.trim().startsWith('<'))) return [`CAST.${id} must return SVG markup`];
  if (all.some((m) => /undefined|NaN/.test(m))) errors.push(`CAST.${id} writes undefined or NaN into its markup`);
  if (!all[0].includes('clip-path="url(#m')) errors.push(`CAST.${id} does not use s.mouth`);
  const missing = ["chest", "head", "armL", "foreL", "handL", "armR", "foreR", "handR", "legL", "shinL", "footL", "legR", "shinR", "footR"].filter((n) => !seen.has(n));
  if (missing.length) errors.push(`CAST.${id} has no s.joint(...) for ${missing.join(", ")}`);
  if (pose('calm') === pose('calm', { eyesClosed: true })) errors.push(`CAST.${id} ignores s.blink`);
  const faces = new Set(all.map((m) => m.replace(/<clipPath id="m[\\s\\S]*?stroke-linejoin="round"\\/>/, '')));
  if (faces.size < all.length) errors.push(`CAST.${id} draws the same face for different emotions`);
  return errors;
})""".replace("EMOTIONS", json.dumps(list(EMOTIONS)))

SHEET = """<html><body style="margin:0;background:#dfe3ea"><svg id="s" width="1280" height="720" viewBox="0 0 1280 720"></svg><script>{
const id = ID, s = document.getElementById('s'), put = (x, y, height, t, p) => {
  const g = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); s.appendChild(g); g.style.overflow = 'visible';
  Stage.actor(id, g).at(t, { x, y, height, ...p }); return g; };
put(130, 700, 660, 0, { emotion: 'calm', gesture: 'rest' });
{ const g = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); s.appendChild(g); g.style.overflow = 'visible'; const a = Stage.actor(id, g);
  for (let i = 0; i <= 30; i++) a.at(i / 30, { x: 490 - i * 3.6, y: 700, height: 660, emotion: 'angry', facing: 'left', gesture: [[0, 'rest'], [0.55, 'point']] }); }
const h = CAST[id].head, unit = 62 / h.r;
EMOTIONS.forEach((emotion, i) => {
  const x = 600 + (i % 4) * 190, top = i < 4 ? 0 : 360, g = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  g.setAttribute('x', x - 92); g.setAttribute('y', top + 6); g.setAttribute('width', 184); g.setAttribute('height', 348);
  g.innerHTML = '<rect width="184" height="348" fill="#f6f7f9"/>'; s.appendChild(g);
  Stage.actor(id, g).at(0, { x: 92, y: 150 + (1000 - h.y) * unit, height: unit * 1000, emotion, mouth: { open: [0, .5, .9, .3, .5, .7, .2][i], wide: [.5, .9, .7, .4, .6, .2, .5][i] },
    gesture: ['rest', 'wave', 'hips', 'chest', 'plead', 'hands-up', 'phone'][i] });
});
}</script></body></html>""".replace("EMOTIONS", json.dumps(list(EMOTIONS)))


def sheets(ids: list[str], code: str) -> tuple[list[str], list[bytes]]:
    """Check characters and draw a model sheet of each; returns (errors, JPEGs)."""
    pages = [SHEET.replace("ID", json.dumps(i), 1) for i in ids]
    return renderer.stills(pages, *SHEET_SIZE, setup=setup(code), check=f"({CHECK})({json.dumps(ids)})")
