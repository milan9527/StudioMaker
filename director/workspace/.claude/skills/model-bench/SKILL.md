---
name: model-bench
description: How to make a single reusable 3D model (building, scene, prop, plant, creature) in quick rounds with the user, pack it for the page's 3D view and the library, and use library models in films. Read first in model mode, and in films before using or saving a library model.
---
# The workbench

## A round
1. `gpu up --detach A` in the very first step, `gpu wait A` when the script is ready.
2. One script `scenes/NAME.py` makes the whole model. Buildings, stairs, water, plants: skill `kit3d` (read the parts of the kit you use). Animals, figures, carved or organic things: skill `sculpture`, then place the result in the script. Simple objects: plain kit3d solids, lathe, sweep, bevels.
3. Rules for a library model: metres; stands on z = 0; centre at x = y = 0; front to -Y. No ground, sky, sun or camera in it; lamps that belong to it stay. `CUR[0] = "屋顶"` before each group: these collections are the parts the user can click on. 3 to 15 parts, named in the user's language after what one sees. End with `finish("scenes/NAME.blend")`.
4. Build and pack in one command:
   `gpu run A 'blender -b --factory-startup -P scenes/NAME.py >/dev/null && blender -b --factory-startup -P .claude/lib/bench.py -- pack scenes/NAME.blend NAME 2>&1 | grep -E "PACKED|NOTE|Error|error"'`
   The first pack on a new machine takes about two minutes (shader compilation), later ones 10-30 s.
5. Read models/NAME/p1.jpg and p2.jpg (all four when the form changed much), and for a detail `bench.py view` from near. Compare with the reference side by side. Correct plain mistakes now.
6. `cp scenes/NAME.py scenes/NAME.v1.py`, then `save_model`. Two or three lines to the user. Stop.

The 3D view is thinned out to about 450 thousand triangles: thin things that share one object with large surfaces (roof tiles on their boards, bars on a wall) melt away. Keep them as objects of their own, repeated ones as instances, and compare the 3D view of the page with the pictures once.

A change to one part: edit only its lines. Check that the others did not move (same random seeds, same order of calls).

## First version
- Collect 3-8 good references unless the user gave some or the thing is common; for a real building or object always look at real pictures, and take its dimensions from a source. Five minutes, not thirty.
- Right proportions first, then the main forms with all parts present, then real materials, then ornament. A first version shows the complete thing in good materials, not a grey block.
- For the close look: bevels on every edge, joints between stones and boards, roof tiles as geometry, wear and dirt in recesses.

## If the user starts from a library model
`library get ID NAME` brings models/NAME/model.blend. If its script is not there, open the .blend in your own script (`bpy.ops.wm.open_mainfile`), change, replace or add parts in the collections, save to scenes/NAME.blend, and pack.

## The user's view
view.json is exactly the JSON of the message: `gpu run A 'blender -b --factory-startup -P .claude/lib/bench.py -- view NAME view.json pv/view1.jpg 1600 900 96'`. look: studio, morning, noon, late, back, dawn, dusk.

## In films
- People the user chose (`person`): `library get ID NAME` puts them where the engine finds them. A realistic person decides for the realistic engine, a stylised one for its style; the two are never mixed in one film. Keep face, clothes and voice.
- `library` shows what the user chose and what else there is. Chosen models are used as they are; do not rebuild them. `library get ID NAME`, then in the scene script after kit3d: `import sys, os; sys.path.insert(0, os.environ["PROJECT"] + "/.claude/lib"); from bench import place; place("NAME", x, y, z, degrees, scale)`. An instance costs nothing: a forest or a street of them is fine. Look at it once at the distance of the closest shot: a model made for the distance may need more detail.
- When something in the library fits what the film needs, say so at the concept gate and use it if the user agrees.
- What you build for the film and is worth using again: pack each building, object or creature by itself and `save_model` it once, when the user has approved the models. Not the whole set with sky and ground.
