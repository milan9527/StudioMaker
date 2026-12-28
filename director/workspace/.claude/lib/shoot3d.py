"""Films a .blend scene. A film's shots are written in a small file of its own, e.g. film/shots.py:

    import sys; from shoot3d import *
    SHOTS = {
      "s01": shot("scenes/pagoda.blend", "late", 6.0, [K(0, (40,-60,18), (0,0,20), 30), K(1, (12,-38,3), (0,0,26), 28)]),      # K(time 0-1, camera, target, lens mm, fstop, roll)
      "s02": shot("scenes/pagoda.blend", "noon", 5.0, [...], before=lambda scene, shot: ...) }          # before: change the opened scene for this shot (hide, start water, move)
    main(SHOTS)

  gpu run A 'blender -b --factory-startup -P film/shots.py -- s01 still 0.05,0.5,0.95'      -> pv/s01_050.jpg ... (960x540, seconds each)
  gpu run A 'blender -b --factory-startup -P film/shots.py -- s01,s02 draft'               -> dr/s01/0001.jpg ... (640x360, every third frame, about 0.3 s each): the moving preview for the board
  gpu farm jobs.txt A B C      with lines such as:  blender -b --factory-startup -P film/shots.py -- s01 full 1 72      -> fr/s01/0001.jpg ... (existing frames are kept: delete fr/s01 before you render a changed shot)
farm_lines(SHOTS) prints such lines. The first full frame on a new machine takes 1-2 minutes (shader compilation), then about 5-12 s each.
Two keys: straight move with soft start and end. Three or more: smooth curve that never overshoots. "level" as target: camera level, looking along +Y, shift = vertical shift (for matching old engravings).
"""
import json, math, os, sys, time
import bpy
from mathutils import Quaternion, Vector as V
FPS, SIZE = 24, (1920, 1080)
_H = "kloofendal_48d_partly_cloudy_puresky"
# sun_az: where the sun comes from, 0 = +Y (north), clockwise; rot turns the sky picture; haze: colour, start, depth in metres, amount
LOOKS = dict(
    morning=dict(sky=dict(sun_el=24, sun_az=128, strength=.62, sun=4.3, hdri=_H, rot=40, col=(1, .84, .64)), exp=-.10, haze=((.52, .60, .70), 40, 900, .50)),
    noon=dict(sky=dict(sun_el=46, sun_az=205, strength=.62, sun=4.4, hdri=_H, rot=0, col=(1, .93, .80)), exp=-.18, haze=((.50, .60, .72), 40, 900, .46)),
    late=dict(sky=dict(sun_el=21, sun_az=236, strength=.55, sun=4.8, hdri=_H, rot=120, col=(1, .74, .46)), exp=.10, haze=((.62, .60, .58), 35, 800, .50)),
    back=dict(sky=dict(sun_el=24, sun_az=38, strength=.50, sun=5.2, hdri=_H, rot=200, col=(1, .80, .55)), exp=.60, haze=((.66, .62, .56), 25, 700, .52)),          # against the light: water, silhouettes
    rake=dict(sky=dict(sun_el=36, sun_az=209, strength=.42, sun=5.2, hdri=_H, rot=120, col=(1, .80, .55)), exp=.05, haze=((.62, .60, .58), 35, 800, .50)),          # grazing light for carving seen from the south-east
    dawn=dict(sky=dict(sun_el=13, sun_az=112, strength=.55, sun=4.6, hdri=_H, rot=60, col=(1, .70, .42)), exp=.20, haze=((.60, .60, .62), 60, 1000, .55)),
    dusk=dict(sky=dict(sun_el=7, sun_az=250, strength=.50, sun=2.6, hdri="belfast_sunset_puresky", rot=0, col=(1, .55, .32)), exp=.1, haze=((.62, .60, .58), 35, 800, .50)))


def K(t, p, q, lens=35, f=0, roll=0, shift=0, focus=None): return dict(t=t, p=tuple(p), q=q if isinstance(q, str) else tuple(q), lens=lens, f=f, roll=roll, shift=shift, focus=focus)
def shot(blend, look, seconds, keys, before=None, **more): return dict(blend=blend, look=look, seconds=seconds, keys=keys, before=before, **more)
def farm_lines(shots, script="film/shots.py", chunk=80):
    for n, s in shots.items():
        N = round(s["seconds"] * FPS) + 2
        for a in range(1, N + 1, chunk): print(f"blender -b --factory-startup -P {script} -- {n} full {a} {min(N, a + chunk - 1)}")


def setup(w=1920, h=1080, samples=72, exp=0., mb=False, look="AgX - Medium High Contrast", threshold=.03):
    s = bpy.context.scene; r, c = s.render, s.cycles; r.engine = "CYCLES"; p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "OPTIX"; p.get_devices()
    for d in p.devices: d.use = d.type != "CPU"          # never the CPU as well: it would build every BVH twice
    c.device = "GPU"; c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = threshold; c.adaptive_min_samples = min(16, samples); c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"; c.denoising_use_gpu = True
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"; c.max_bounces = 8; c.diffuse_bounces = c.glossy_bounces = 3; c.transmission_bounces = 6; c.transparent_max_bounces = 16; c.sample_clamp_indirect = 6; c.caustics_reflective = c.caustics_refractive = False; c.use_light_tree = True
    r.resolution_x, r.resolution_y, r.fps = w, h, FPS; r.use_persistent_data = True; r.use_motion_blur = mb; r.motion_blur_shutter = .5; s.view_settings.view_transform = "AgX"; s.view_settings.look = look; s.view_settings.exposure = exp
    r.image_settings.file_format = "JPEG"; r.image_settings.quality = 93


def still(path, frame=60):
    t = time.time(); os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True); s = bpy.context.scene; s.frame_set(frame); s.render.filepath = os.path.abspath(path); bpy.ops.render.render(write_still=True); print("SHOT", path, round(time.time() - t, 1), "s", flush=True)


def _haze(h):
    """Aerial perspective from depth and a soft bloom, in the compositor."""
    colour, near, depth, amount = h; s = bpy.context.scene; vl = s.view_layers[0]; vl.use_pass_mist = vl.use_pass_z = True; m = s.world.mist_settings; m.start, m.depth, m.falloff = near, depth, "QUADRATIC"; s.use_nodes = True; t = s.node_tree; t.nodes.clear(); N, L = t.nodes.new, t.links.new
    def math_(op, a, b):
        n = N("CompositorNodeMath"); n.operation = op; L(a, n.inputs[0]); L(b, n.inputs[1]) if hasattr(b, "is_output") else setattr(n.inputs[1], "default_value", b); return n.outputs[0]
    r = N("CompositorNodeRLayers"); f = math_("MULTIPLY", math_("MULTIPLY", r.outputs["Mist"], math_("LESS_THAN", r.outputs["Depth"], 9000)), amount); x = N("CompositorNodeMixRGB"); L(f, x.inputs[0]); L(r.outputs["Image"], x.inputs[1]); x.inputs[2].default_value = (*[q * .75 for q in colour], 1)
    g = N("CompositorNodeGlare"); g.glare_type = "BLOOM"
    for k, v in (("Threshold", 1.3), ("Strength", .22), ("Size", .5)):
        if k in g.inputs: g.inputs[k].default_value = v
    L(x.outputs[0], g.inputs[0]); L(g.outputs[0], N("CompositorNodeComposite").inputs[0]); s.render.compositor_device = "GPU"


def _between(keys, u):
    v = lambda x: tuple(x) if hasattr(x, "__len__") else (x,)
    T = [k["t"] for k in keys]
    def value(name):
        Y = [v(k[name]) for k in keys]; out = []
        for c in range(len(Y[0])):
            y = [q[c] for q in Y]; d = [(b - a) / (q - p) for a, b, p, q in zip(y, y[1:], T, T[1:])]; m = [d[0]] + [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(d, d[1:])] + [d[-1]]
            i = max(0, min(len(d) - 1, sum(u > t for t in T[1:-1]))); h = T[i + 1] - T[i]; w = max(0, min(1, (u - T[i]) / h)); out.append(y[i] * (2 * w ** 3 - 3 * w * w + 1) + m[i] * h * (w ** 3 - 2 * w * w + w) + y[i + 1] * (3 * w * w - 2 * w ** 3) + m[i + 1] * h * (w ** 3 - w * w))
        return tuple(out)
    return value


def main(shots, looks=None, argv=None):
    A = argv or sys.argv[sys.argv.index("--") + 1:]; mode = A[1]
    with open("film/cameras.json.new", "w") as f: json.dump({n: {k: v for k, v in s.items() if k in ("blend", "look", "seconds", "keys")} for n, s in shots.items()}, f, ensure_ascii=False, default=str)          # for the board
    os.replace("film/cameras.json.new", "film/cameras.json")
    for name in A[0].split(","): _film(shots, looks, name, mode, A)


def _film(shots, looks, name, mode, A):
    s = shots[name]; look = {**LOOKS, **(looks or {})}[s["look"]] if isinstance(s["look"], str) else s["look"]; n = round(s["seconds"] * FPS) + 2
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(s["blend"])); ns = {}; exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit3d.py")).read(), ns); scene = bpy.context.scene
    ns["sky"](**look["sky"]); cam = ns["camera"]((0, 0, 0), (0, 1, 0)); c = cam.data; cam.rotation_mode = "QUATERNION"; level = isinstance(s["keys"][0]["q"], str)
    for i in range(n):
        t = i / max(1, n - 1); u = t * t * (3 - 2 * t) * .6 + t * .4; at = _between(s["keys"], u); f = i + 1; p = V(at("p")); cam.location = p
        q = Quaternion((1, 0, 0), math.radians(90)) if level else (V(at("q")) - p).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), math.radians(at("roll")[0])); cam.rotation_quaternion = q; c.lens = at("lens")[0]; c.shift_y = at("shift")[0]
        if s["keys"][0]["f"]: c.dof.use_dof = True; c.dof.aperture_fstop = at("f")[0]; c.dof.focus_distance = at("focus")[0] if s["keys"][0]["focus"] else (V(at("q")) - p).length; c.dof.keyframe_insert("focus_distance", frame=f); c.dof.keyframe_insert("aperture_fstop", frame=f)
        cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_quaternion", frame=f); c.keyframe_insert("lens", frame=f); c.keyframe_insert("shift_y", frame=f)
    full = mode == "full"; setup(*(SIZE if full else (SIZE[0] // 2, SIZE[1] // 2)), 72 if full else 40, look["exp"] + s.get("exp", 0), full); _haze(look["haze"]) if look.get("haze") else None
    if s.get("before"): s["before"](scene, s)
    if full:
        for f in range(int(A[2]), min(int(A[3]), n) + 1):
            out = f"fr/{name}/{f:04d}.jpg"
            if not os.path.exists(out): still(out[:-4] + ".tmp.jpg", f); os.replace(out[:-4] + ".tmp.jpg", out)
    else:
        if mode == "draft":
            scene.render.resolution_x, scene.render.resolution_y = SIZE[0] // 3, SIZE[1] // 3; scene.cycles.samples = 14; scene.cycles.adaptive_min_samples = 8; os.makedirs(f"dr/{name}", exist_ok=True); [os.remove(f"dr/{name}/{f}") for f in os.listdir(f"dr/{name}")]
            for k, f in enumerate(range(1, n + 1, 3)): still(f"dr/{name}/{k + 1:04d}.jpg", f)
            return
        for q in A[2].split(","): still(f"pv/{name}_{round(float(q) * 100):03d}.jpg", max(1, round(float(q) * n)))


def start_water(scene, name, at):
    """For before=: a Jets object that was built with on=-900 starts to flow at a time of the shot (seconds); None: not at all."""
    o = bpy.data.objects.get(name); core = [x for x in bpy.data.objects if x.name.startswith("core_" + name)]
    if at is None:
        for x in [o] + core: x.hide_render = True
        return
    a = o.data.attributes["on"]; b = [0.] * len(a.data); a.data.foreach_get("value", b); a.data.foreach_set("value", [at + v + 900 for v in b])
    for x in core:
        for f, hide in ((1, at > -.6), (max(2, round((at + .62) * FPS)), False)): x.hide_render = hide; x.keyframe_insert("hide_render", frame=f)
