# Repairs of new people

**Most of this is done automatically now by `real.sh refine` (.claude/lib/refine.py, real_fix.py), with measured values.** The hand-made scripts stay as a source for special cases.

Made for the innkeeper `suniang` and the traveller `xingke` of the film 《去去就回》, whose first model had visible flaws. Working scripts, not a library: names, colours and
limits of these two are written into them. Copy them to `work/`, replace ids and numbers, always start from the originals (they keep `*_orig`), look at near stills after each step.
`gpu run A 'PYTHONPATH=/tmp/w/hpy:$PYTHONPATH python work/fixskin.py'` if a package is missing here.

| what one sees | cause | script |
|---|---|---|
| neck and head in another colour than the face | the tone is taken from the figure, not from the face picture | fixskin.py (tone, `htint`, `nc`) |
| thin dark line from the end of the brow over the temple | hairs growing at dark specks; the rim of the face is transparent where the head has a hole | fixskin.py (`islands`, `fade`) |
| grey or blue patches at eye corners, temples, in the hair | shade of the painted hair in `hface_skin.png`; cold light from behind | evenskin.py, neckfix.py, lining.py (NEUTRAL) |
| faint band over forehead and cheek | two layers with different shading and translucency; light stopped in the half faded layer | lining.py (RIMSOFT, translucency, light passes) |
| hole at the neck behind the jaw, black skin behind the ear in wide shots | the neck ends too low; soft shading taken from inside | neckfix.py, lining.py |
| holes and dark spots at the collar, coat darker inside the lapels | gaps between layers of cloth, badly painted sides | mklining.py + lining.py, fixcollar.py |
| looks older and harder than the picture, small eyes, open mouth when silent | shape of the fitted face; acting tracks (squint, worry, lids) | measure with lmk.py (eye height, cheek width, mouth width relative to the distance of the eyes: picture against a frontal still), then `shape` in person.json; polish.py after every `perform` |

Order: fixcollar, fixskin, evenskin, neckfix; then `perform`, polish; `lining.py` through `"extra": "work/lining.py"` in the scene file. stage2.sh.py shows how it was hooked in before `extra` existed.
