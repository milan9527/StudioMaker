---
name: sculpture
description: How to get faithful sculptures, animals, figures, carved ornaments and vessels as 3D models from reference photographs or engravings (picture with FLUX.2-klein, model with Pixal3D, finish in Blender).
---
# Sculpture from pictures

1. **Clean picture of one object.** jobs.json, then `gpu run A 'bash $TOOLS/pictures.sh jobs.json'` -> pic/NAME_SEED.jpg (first call on a machine about 1 min, then 3 s per picture).
   `[{"name":"lion","images":["ref/lion_crop.png"],"prompt":"Isolate the bronze lion of the picture. Same view, complete, ... The object is alone, complete, centred with margin on every side, on a perfectly flat uniform saturated blue background (#2050C0). No stand, no other objects, no text. Soft even studio light without hard shadows, long lens, sharp everywhere.","width":1024,"height":1024,"seeds":[1,2]}]`
   - Crop the reference tightly. An engraving works as well: "The 1786 engraving shows ... Create this ... carved from white marble, photograph of a real sculpture."
   - One picture per object. A second animal in the inputs leaks into the result (horns, snouts). For things without a picture use words only.
   - Three-quarter view for heads, front view for symmetrical ornaments, side view for running animals. Tall objects: 640x1536.
   - Look at all results next to the reference, choose, repeat with a better prompt.
2. **Model.** list.json: `[{"name":"lion","picture":"pic/lion_1.jpg","faces":300000}]`, `gpu run A 'bash $TOOLS/sculpt.sh list.json'` -> glb/NAME.glb. About 1 min per object, needs the whole GPU. 250-500 thousand faces; 1 million for a facade.
3. **Finish** in the scene: `sculpt(name, h=height, mat=BZ, rot=pi, tex=lambda im: bronze("bz_lion", .5, .9, im))` gives an object standing on z=0, facing -Y, with the fine lines of the picture as relief (tex; for stone marble(..., img=im, rel=.03)). It replaces the picture's colours by real materials.
   Then turn it round: check from four sides and in close-up. Holes, loose crumbs, a tilted base (the picture was taken from above: level it), wrong scale.
- What it does well: heads, bodies in robes, animals, shells, capitals, vases. What it does badly: long straight architecture, thin rods, dense foliage close to the camera. Build those with kit3d.
- Whole figures: model body and head separately if the head is seen close; join at a collar.
- Shared library, usable by name with sculpt(): lion stag hound dolphin shell baroque ornaments and twelve zodiac figures of the Yuanmingyuan film (`gpu run A 'ls $TOOLS/library/*'`).
