---
name: kit3d
description: The Blender kit for buildings, gardens, water, materials, light and filming - what functions exist, how to run them on a GPU machine, how to write scenes. Read before modelling or filming anything in 3D.
---
# kit3d, shoot3d

Blender 4.5 runs only on GPU machines (`gpu run A 'blender -b --factory-startup -P scenes/x.py'`). A scene script:

```python
import bpy, os; bpy.ops.wm.read_factory_settings(use_empty=True)
exec(open(os.environ["PROJECT"] + "/.claude/lib/kit3d.py").read())
import sys; sys.path.insert(0, os.environ["PROJECT"] + "/.claude/lib"); from shoot3d import setup, still
MATS(); CMATS()
... build ...
finish("scenes/x.blend")                       # hides the library parts and saves
if "test" in sys.argv: sky(**LOOK); camera((40,-60,20), (0,0,15), 35); setup(1280, 720, 40); still("pv/x_a.jpg")
```
Read the source of what you use: `.claude/lib/kit3d.py` (100 short functions). Complete scenes: `examples/` (dsf = baroque fountain, arch = palaces in European style with glazed roofs, fhsj = Chinese lakeside palaces, shots = cameras, edit = cut; they use old paths, take them as patterns).

- Frame: metres, Z up, fronts face -Y. `with at(T(x,y,z,degrees)):` places everything built inside. `CUR[0]="name"` chooses the collection. `inst(obj, loc, rot, scale)` for every repeated part: thousands of instances cost nothing, copies do. Parts made with lib=True or via `_lib(key, fn)` are hidden originals.
- Solids: box, extr (outline in XZ with holes), plan (outline in XY), lathe (turned; sq=4 for square), sweep (moulding along a path with mitred corners; "out" is to the right of travel), tube, join, bevel. Ornament: shell, volute, leaf (acanthus), flower, cluster (garland), vinecol, relief, fret.
- Europe: wall with openings (kind arch|flat|ped|seg), pilaster, rail (balustrade), CORN and DADO profiles, tile_roof, hip_roof, finial.
- China: storey (columns, painted architraves, brackets, lattice), tower2, croof (kind xs hip-and-gable, cj pyramid, skirt lower eave; lift = rise of the corners), dougong, crail and base (white marble), wrail, gallery, pavilion, cstairs, beast, chiwen. Qing official style: for other periods write new brackets and proportions (Liao/Song: brackets large, about half the column height; few of them; flat long eaves; unpainted or plain red timber; no lattice walls of the Qing type).
- Materials: MA marble, MD darker, MW wet, BZ bronze, GY GG GB glazed tiles, WL plaster, WO GO, PV PV2 paving, PB pebbles, RK rock, SO soil, GR grass; CMATS: RL red lacquer, RD, GN, BL, GD gilt. Make your own with marble(), bronze(), glaze(), flat(), paving(), or the class N.
- Water: water() for surfaces, Jets for fountains (droplets are a pure function of the frame; on=-900 for spouts that a shot starts later with start_water), curtain for falling sheets.
- Nature: tree(name,p,h) with pine_tree_01 fir_tree_01 tree_small_02 island_tree_02/03; plant, rocks, hedge, cone, dome, forest(n,x0,x1,y0,y1,keep), farhills().
- Light and camera: shoot3d.LOOKS (morning noon late back rake dawn dusk); see the top of `.claude/lib/shoot3d.py` for shots, previews and rendering.

Traps: a new object links into the scene only through link/inst/mesh; evaluate modifiers with evalmesh (never the depsgraph of the big scene, it gets slow). `sweep` with the profile on the wrong side shows its back: reverse the path. Thin parts under 2 cm vanish in wide shots, fine, but check them in close ones. Keep a scene under about 30 M faces apart from instances. A build should take under 2 minutes.
