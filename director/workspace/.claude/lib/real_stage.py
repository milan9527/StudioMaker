# blender -b -P real_stage.py -- TAKE OUT stills:t,..|clip:a-b|draft      People in a set: stage.json names the .blend of the set; the people are built in it, each with lights of its own that fall on nobody else.
import bpy, sys, math, json, os, glob
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]; D0, O, MODE = a[:3]; sys.path[:0] = [D0, os.path.dirname(os.path.abspath(__file__))]; C = json.load(open(D0 + "/stage.json")); FPS = 24
import shoot3d, real_fix
kit = {}; exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit3d.py")).read(), kit)
if C.get("set"): bpy.ops.wm.open_mainfile(filepath=os.path.abspath(C["set"]))
else: bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
for o in [o for o in s.objects if o.type == "CAMERA"]: bpy.data.objects.remove(o)
look = shoot3d.LOOKS.get(C.get("look")) if isinstance(C.get("look"), str) else C.get("look")          # a look adds sky and sun; a set lit by its own lamps needs none
if look: kit["sky"](**look["sky"])
elif not s.world: s.world = bpy.data.worlds.new("w"); s.world.use_nodes = True; s.world.node_tree.nodes["Background"].inputs[0].default_value = (.03, .045, .065, 1)
shoot3d.setup(*C["size"], C.get("samples", 64), C.get("exposure", .10), False)
s.view_settings.view_transform = "Khronos PBR Neutral"; s.view_settings.look = "None"; s.cycles.max_bounces = 6; s.render.image_settings.file_format = "PNG"          # AgX would grey the skin
if C.get("haze") or (look and look.get("haze") and C.get("haze", 1)): shoot3d._haze(C["haze"] if isinstance(C.get("haze"), list) else look["haze"])
FLOOR = [o for o in s.objects if o.type == "MESH" and o.name.split(".")[0] in C.get("floor", [])]
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(cam); s.camera = cam; cam.data.dof.use_dof = True; cam.data.clip_start = .05; cam.data.clip_end = 3000
code = compile(open(D0 + "/person.py").read(), "person", "exec"); WHO = {}
for p in C["people"]:
    g = dict(__name__="person", D=f"{D0}/{p['id']}", TAKE=f"{D0}/{p['id']}", FPS=FPS, s=s, PLACE=p["place"], FLOOR=FLOOR, cam=cam); exec(code, g); WHO[p["id"]] = g; q = C.get("light", {}).get(p["id"], {})
    for l in [*g["KEY"], g["SOFT"], *g["RIM"]]: l.data.energy *= q.get("light_gain", 1.); l.data.color = [x * y for x, y in zip(l.data.color, q.get("light_tint", (1, 1, 1)))]
    print("built", p["id"], flush=True)
LIVE = {"bpy": bpy, "math": math, "Vector": Vector}
if C.get("live"): exec(open(C["live"]).read(), LIVE)          # defines live(i): what moves in the set at frame i (rain, flames, curtains)
for o in s.objects:
    if o.name in C.get("hide", []) or o.name.split(".")[0] in C.get("hide", []): o.hide_render = True
fixed = real_fix.apply(WHO, s, cam)
if C.get("extra"): exec(open(C["extra"]).read())          # corrections of the people themselves, with everything of this file in reach (WHO, s, cam); may define after_pose(i)
N = C["frames"]; ease = lambda u: u * u * (3 - 2 * u)
def frame(i):
    t = i / FPS; k = max(j for j, x in enumerate(C["shots"]) if x["t"] <= t + 1e-6); S = C["shots"][k]; e = C["shots"][k + 1]["t"] if k + 1 < len(C["shots"]) else N / FPS; u = ease(min(max((t - S["t"]) / (e - S["t"]), 0), 1)); mix = lambda key: Vector(S[key]).lerp(Vector(S.get(key + "2", S[key])), u)
    p, q = mix("from"), mix("to"); d = (q - p).normalized(); cam.location = p; cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); cam.data.lens = S["lens"]; cam.data.dof.aperture_fstop = S.get("fstop", 2.8); bpy.context.view_layer.update()
    for g in WHO.values(): g["pose"](min(i, g["n"] - 1))
    fixed(i)
    if "live" in LIVE: LIVE["live"](i)
    if "after_pose" in globals(): after_pose(i)
    f = WHO[S["focus"]]["eyes"]() if S.get("focus") in WHO else q; cam.data.dof.focus_distance = max((f - p).dot(d), .2)
if MODE == "draft": s.render.resolution_x, s.render.resolution_y = s.render.resolution_x // 6 * 2, s.render.resolution_y // 6 * 2; s.cycles.samples = 14
for i in [int(float(x) * FPS) for x in MODE[7:].split(",")] if MODE.startswith("stills") else range(0, N, 3) if MODE == "draft" else range(*map(int, MODE[5:].split("-"))):
    if i < N: frame(i); s.render.filepath = f"{O}/f{i:04d}.png"; bpy.ops.render.render(write_still=True); print("FRAME", i, flush=True)
