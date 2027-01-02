---
name: realistic-people
description: Near-realistic people (the look of a Chinese 3D animation film) with faces that talk and feel, hands that gesture, cloth that hangs - for dramas where people must look like people. Casting from the library or new persons from a description, acting, filming in your own kit3d sets.
---
# Realistic people

The other engine (`drama.py`) makes stylised figures. This one makes people with real proportions, skin, hair strands, lip movements from the recorded voice, moods, glances and hands. Commands: head of `.claude/lib/real.py`; everything runs on GPU machines: `gpu run A 'bash $TOOLS/real.sh COMMAND ...'`.

**Movement:** every realistic person can get a real human skeleton and recorded human motion (walks, turns, sitting, bows): skill `human-motion`. Use it for walking and for every gesture this engine lacks, and measure it there (sway, raised shoulders) before you show it.

## What it can and cannot do
Good at: 1-2 people who walk in, stand, talk, listen, look away, look down, nod, smile, tilt the head, lay a hand on the heart, offer something, fold hands. Near faces. Period stories.
Not possible: sitting, lying, running, fighting, touching each other, handling objects on camera, short hair or fair hair, modern tight clothes, children, animals. Write the story so that it needs none of this: things happen in looks, words, pauses and in cutaways of objects and places (kit3d, `sculpture`).
Acting rules: restrained. A mood changes on a thought, not on every line. Hands rest while people speak seriously; at most one gesture per scene and never one that mimes the words. People stand firmly. Make-up light, no rouge patches.

## Casting
Shared library (`gpu run A 'ls $TOOLS/human/people'`), approved by the user, no waiting time:
- `shenzhao` woman, about 20, 1.70 m, high pony tail with a silver crown, white and teal martial robe, boots: resolute, wounded pride
- `guhuaijin` man, about 30, 1.82 m, hair knot, purple robe: kind, tired, carries a secret. His face at rest smiles a little: not for villains or grief
Use them when the roles fit; `audition ID` shows how they look. A new person costs about 20 min of one machine:
1. `real/people/ID/person.json`: `{"gender": "female|male", "height": 1.68, "skirt": "closed|slit", "tail": false, "pictured": "..."}`; pictured is Chinese prose for the picture model: age, face shape, eyes, nose, lips, at least three own features which nobody else has (a mole under the left eye, narrow single-lidded eyes, a broken eyebrow), dark hair and how it is worn (off the face), a long robe with sleeves, its cloth and colours. beauty: how handsome and made up, replaces the default, which paints twenty-year-old dolls with red eyes: write age and bare skin, e.g. "三十五岁的成熟女性，端庄耐看，有岁月感，素颜，没有眼影，没有口红，". tail: hair hanging loose behind. slit: robe open in front with trousers.
2. `design ID`, look at faces.jpg and figures.jpg: choose the face that fits the role and is not the usual doll, straight to the camera, ears and temples free; the figure with arms away from the body and ten good fingers, same clothes and hair as the face. None good: `design ID 1` (new seeds) or better words. `pick ID FACE FULL`, then `tidy ID` (loose hair at the temples and ears spoils the model), and compare before and after.
3. `model ID` on a machine from `gpu up --l40s` that does nothing else (it needs all of its GPU memory and disk; `gpu down` it afterwards and film on others), then `audition ID` on another; look at audition.jpg: like the picture, eyes even, lips closed, hair without holes, hands with five fingers, cloth not through the body.
   `model` ends with an automatic finishing (`refine`: skin, seams, neck, hair gaps, collar) that measures everything on the person. Then `check ID` and look at check.jpg at 100 %: front, half side, side beside the casting picture, and the table of proportions. Correct in person.json, then `refine ID` (only for "refine") and `check ID` again:
   - `"refine": {"moles": [[x, y, mm]]}` own moles which it missed or `[]` against wrong ones, measured from the middle between the eyes in distances of the eyes, y up; `"tone": [r,g,b]`, `"soft"` 0-1, `"blush"` 0-.1, `"lining": false`, `"cloth": false`.
   - `"acting": {"wide": .35}` opens the eyes more (women .18, men .10 without it; +.17 gives about 5 % of the eye height); also squint, frown, press (lips together).
   - `"shape": {"eyes": 0, "chin": 0, "full": .04}`: 0 is the face of the picture, eyes up to 1 makes them larger, full rounds the cheeks.
   Two rounds at most; what still disturbs and cannot be hidden by the choice of cameras: `repairs/README.md`. Bad material does not get good by finishing: loose strands before temples and ears mean a new `pick` or `tidy`.
**Gate**: audition pictures of all roles to the user; ask for approval.

## A scene: real/scenes/S01.json
One take of at most 15 s with several cameras; cut long dialogues into several scenes. Voices first (`say`), then times.
```json
{"seconds": 9, "size": [1920, 1080], "samples": 64, "set": "scenes/court.blend", "floor": ["court"], "exposure": 0.1, "look": null,
 "lines": [{"who": "shenzhao", "wav": "snd/L01.wav", "text": "...", "t": 2.0}],
 "people": {"shenzhao": {"place": [-0.6, 0, 90], "level": 4, "skip": 3.3, "moods": [[0, "calm"], [4.6, "surprised"]],
    "cues": [{"t": 4.2, "do": "nod"}, {"t": 6, "until": 7.5, "do": "down"}],
    "score": {"l": [], "r": [[3.0, 3.9, 6.0, 6.8, "heart"]], "fingers": {"l": [[0, "relaxed"]], "r": [[0, "relaxed"], [3.2, "chest"]]}}}},
 "shots": [{"t": 0, "focus": "shenzhao", "lens": 35, "fstop": 4, "from": [0, -5.2, 1.4], "from2": [0, -4.7, 1.4], "to": [0, 0, 1.15]}]}
```
- place x, y, degrees: 0 looks towards -Y (the front), 90 towards +X, -90 towards -X. Two who talk: 1.2-1.7 m apart, turned to each other (90 and -90), a little open to the camera (75 and -75) looks better in a two-shot.
- The first 3.25 s of a take are walking in from behind and stopping; `skip: 3.3` begins with a standing person, `skip: 0` shows the arrival. level: how many degrees higher the eyes of the other are (taller partner: +4, the taller one: -4).
- moods calm tender sad surprised happy; cues smile down away nod close blink tilt (t, until, much 0-1). score: [from, there, until, gone, gesture] with gestures heart count offer fold_l fold_r; finger poses relaxed together soft open offer three point fist orchid chest clutch fold folded hold.
- shots: t start; from/to camera and target in metres, from2/to2 where they arrive; focus: a person or null (then the target is sharp). Eyes are at 0.93 of the height. Near: 70-85 mm from about 1.6-2.4 m, a little beside the look of the person, shoulder of the other out of the picture or clearly in it. Keep all cameras on one side of the line between the two.
- `"live": "scenes/live.py"`: a file with `live(i)` that moves the set at frame i (rain, flames); `"hide": ["name"]`: objects of the set that are gone in this scene.
- `"extra": "work/lining.py"`: code run inside real_stage.py after the people are built (corrections of the people), may define `after_pose(i)`.
- set: a scene of kit3d after `finish()`, with its lamps (night, interior) or with `look` (names in shoot3d.LOOKS: sky, sun and haze). People need level ground at z = 0 where they stand; `floor` names its object. Each person carries soft lights of their own that fall on nobody else: `"light_gain": 0.6` in a dark place, 1.5 in full sun, `"light_tint": [1, 0.8, 0.6]` by candles, so that they belong into the set. `light`: turns these lights (degrees).
- Order: `perform S01` (1-3 min; again after every change of people, lines or shots), `film S01 stills 0.5,2.4,5` (pv/S01_1.jpg ...), look, correct, then lines like `bash $TOOLS/real.sh film S01 clip 0 48` in jobs.txt for `gpu farm` (chunks of about 50 frames; building the people takes 1-2 min for each chunk). Frames go to fr/S01, the voices of the scene with their times to snd/S01.wav (starts with frame 1, no extra delay).

Learned in earlier films: near shots tight (hair knot may touch the upper edge, eyes in the upper third); `guhuaijin` opens his mouth little when he speaks softly: check his mouth on the first words; subtitles start where the voice is heard, recordings may begin with half a second of silence; about 8 s per frame with trees and snow in the set, so 6-8 machines for a minute of film.

Look closely before the full render, at 100 %: lips closed when silent and open on the vowels, both eyes in the same direction and at the partner, no lashes through lids, fingers, feet on the ground, hair off the face, people as bright as the set around them.

A lead whose face fills the picture and must pass for a filmed actor: read the skill `lifelike-people` (form and skin from a rebuilt portrait, posture, hands, gaze, hair; functions in `.claude/lib/lifelike.py`).
