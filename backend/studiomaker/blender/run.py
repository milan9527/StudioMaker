"""Build one shot from a model-written script and render it. Runs inside Blender: blender -b -P run.py -- job.json

Cycles path-traces on the GPU (OptiX), Open Image Denoise cleans each frame, and AgX gives it a film response.
"""
import json
import math
import random
import sys
import time
import traceback
from pathlib import Path

import bpy
import mathutils

sys.path.insert(0, str(Path(__file__).parent))
import kit  # noqa: E402

def pick_device():
    """Use the GPU through OptiX or CUDA when there is one, else the CPU. Returns the backend's name."""
    preferences = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            preferences.compute_device_type = backend
            preferences.get_devices()
        except TypeError:       # backend missing from this build
            continue
        devices = [d for d in preferences.devices if d.type == backend]
        for device in preferences.devices:
            device.use = device.type == backend
        if devices:
            return f"{backend} {devices[0].name}"
    preferences.compute_device_type = "NONE"
    return "CPU"


def configure(job):
    scene = bpy.context.scene
    render, cycles = scene.render, scene.cycles
    render.engine = "CYCLES"
    device = pick_device()
    cycles.device = "CPU" if device == "CPU" else "GPU"
    print("SHOT_DEVICE " + device, flush=True)
    cycles.samples = job["samples"]
    cycles.use_adaptive_sampling, cycles.adaptive_threshold = True, 0.03
    cycles.adaptive_min_samples = min(16, job["samples"])
    cycles.use_denoising, cycles.denoiser = True, "OPENIMAGEDENOISE"
    cycles.denoising_input_passes, cycles.denoising_prefilter = "RGB_ALBEDO_NORMAL", "ACCURATE"
    cycles.denoising_use_gpu = device != "CPU"
    cycles.max_bounces, cycles.diffuse_bounces, cycles.glossy_bounces = 8, 3, 4
    cycles.transmission_bounces, cycles.transparent_max_bounces = 8, 12
    cycles.sample_clamp_indirect = 6.0          # no fireflies
    cycles.caustics_reflective = cycles.caustics_refractive = False
    cycles.seed = 7
    render.resolution_x, render.resolution_y, render.resolution_percentage = job["width"], job["height"], 100
    render.fps = 1000                            # unused: timing comes from kit.FPS
    render.use_persistent_data = True            # keep the BVH between frames when only the camera moves
    render.use_motion_blur = job["motion_blur"]
    render.motion_blur_shutter = 0.5
    render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode, render.image_settings.compression = "RGB", 10


def check(scene):
    if scene.camera is None:
        raise ValueError("the scene has no camera: call kit.camera(...)")
    if not any(o.type == "MESH" for o in scene.objects):
        raise ValueError("the scene is empty")


def main():
    job = json.loads(Path(sys.argv[-1]).read_text())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    kit.FPS = job["fps"]
    random.seed(1)
    env = {"bpy": bpy, "kit": kit, "math": math, "random": random, "mathutils": mathutils,
           "Vector": mathutils.Vector, "DURATION": job["duration"], "ASPECT": job["width"] / job["height"],
           "__name__": "shot"}
    try:
        for name in ("set.py", "shot.py"):      # the video's shared set, then this shot, in one namespace
            source = Path(job["folder"]) / name
            if source.exists():
                exec(compile(source.read_text(), name, "exec"), env)
        scene = bpy.context.scene
        check(scene)
    except Exception as exc:
        lines = [f"line {f.lineno} of {f.filename}" for f in traceback.extract_tb(exc.__traceback__)
                 if f.filename in ("set.py", "shot.py")]
        where = f" ({', called from '.join(reversed(lines[-2:]))})" if lines else ""
        print("SHOT_ERROR " + json.dumps(f"{type(exc).__name__}: {exc}{where}"), flush=True)
        return

    configure(job)
    for index, t in enumerate(job["times"]):
        started = time.time()
        frame = kit._frame(t)
        scene.frame_set(int(frame), subframe=frame % 1)
        # Rename into place so a half-written frame is never picked up
        partial = Path(job["out"]) / "partial.png"
        scene.render.filepath = str(partial)
        bpy.ops.render.render(write_still=True)
        partial.rename(Path(job["out"]) / f"{index:05d}.png")
        print(f"SHOT_FRAME {index} {time.time() - started:.1f}", flush=True)
    print("SHOT_DONE", flush=True)


main()
