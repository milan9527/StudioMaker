"""Realistic 3D people: from a description to a character who walks, talks and gestures. Runs on the modelling GPU (gpu_lab/); the steps live in human/.

design pictures (Z-Image) -> two models (Pixal3D) -> a face with expressions fitted to the picture, hair as single strands, body with joints, cloth and fingers -> one archive
that human/stage.py films in Blender.
"""
import json
import logging
import os
import shutil
import subprocess
import sys
import tarfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

log = logging.getLogger("humans")
HERE = Path(__file__).parent / "human"
BLENDER = "blender"
# "Animated film" would make dolls of them and "drama" or "game heroine" photographs; these words were compared side by side
LOOK = "3D 国漫仙侠角色设定图，次世代 CG 建模渲染，虚幻引擎质感，真人比例，{}皮肤细腻有光泽，发丝根根分明，布料刺绣皮革金属材质真实，原创角色"
BEAUTY = {"female": "国风美人，五官精致，精致妆容，淡红的嘴唇，", "male": "国风美男子，五官精致立体，眉目俊朗，成熟男子，"}
FULL = ("全身正面站姿，双臂向两侧斜下方自然张开约四十五度，双手手指自然张开空着不拿东西，双脚与肩同宽，面向镜头，表情平静，嘴巴闭合，从头顶到脚底完整入画，头顶上方和脚下都留有空白，"
        "纯浅灰色背景，均匀柔和的棚拍光，没有强烈阴影，正交视角")
FACE = ("头部和肩部正面特写，正对镜头，头部端正不歪斜，人物在画面正中，左右对称，表情平静，嘴巴闭合，双眼睁开看向镜头，额头和脸部轮廓不被头发遮挡，头顶完整入画，头顶上方留有空白，"
        "均匀柔和的棚拍光，纯浅灰色背景，长焦镜头")
DESIGNS = 6
# files of a finished person, as human/person.py expects them
MODEL = {"asset.npz": "out/asset_hero.npz", "strands.npz": "out/strands_hero.npz", "hero.npz": "out/hero.npz", "base.png": "out/hface_base.png", "mr.png": "out/hface_mr.png", "design.png": "in/hface_design.png",
         "skin.png": "in/hface_skin.png", "white.png": "in/hface_white.png", "iris_l.png": "in/iris_l.png", "iris_r.png": "in/iris_r.png", "body_base.png": "out/hfull_base.png", "body_mr.png": "out/hfull_mr.png",
         "body_front.png": "in/hfull_design.png", "body_back.png": "in/hfull_back2.png", "hands.npz": "out/hands_hero.npz", "hand_uv.npz": "out/hand_uv.npz", "person.json": "person.json",
         **{f"hands_{side}{kind}.png": f"in/hands_{side}{kind}.png" for side in ("palm", "back") for kind in ("", "_b")}}
SHAPE = {"female": {"chin": 0.2, "eyes": 1.0, "full": 0.04}, "male": {"chin": 0.0, "eyes": 0.35, "full": 0.0}}      # how much rounder than the picture chin, eyes and cheeks become
FPS = 24


class Person:
    """The folder of one person and the steps that fill it."""

    def __init__(self, folder: Path, person: dict, report=lambda text: None):
        self.folder, self.report = folder, report
        for name in ("in", "out/p1", "out/k2"):
            (folder / name).mkdir(parents=True, exist_ok=True)
        (folder / "person.json").write_text(json.dumps({"skirt": "closed", "tail": False, "shape": SHAPE[person["gender"]]} | person))
        self.person = person

    def run(self, script: str, *args, timeout: int = 1800) -> str:
        """One step, in the folder of the person."""
        env = os.environ | {"PYTHONPATH": f"{HERE}:{os.environ.get('PYTHONPATH', '')}"}
        result = subprocess.run([sys.executable, str(HERE / script), *map(str, args)], cwd=self.folder, env=env, capture_output=True, text=True, timeout=timeout)
        if result.returncode:
            raise RuntimeError(f"{script}: {(result.stderr or result.stdout)[-600:]}")
        return result.stdout

    def blender(self, script: str, *args, timeout: int = 1800, **more) -> str:
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"} | more
        result = subprocess.run([BLENDER, "-b", "--factory-startup", "-P", str(HERE / script), "--", *map(str, args)], cwd=self.folder, env=env, capture_output=True, text=True, timeout=timeout)
        if result.returncode or "Error" in result.stderr + result.stdout:
            raise RuntimeError(f"{script}: {(result.stdout + result.stderr)[-900:]}")
        return result.stdout

    def paint(self, model: str, jobs: list[dict]) -> None:
        file = self.folder / f"paint-{model}-{threading.get_ident()}.json"
        file.write_text(json.dumps({"model": model, "jobs": jobs}))
        self.run("paint.py", file)

    # ------------------------------------------------------------ design
    def design(self, choose) -> None:
        """Pictures of face and figure. choose(what, pictures) returns the index of the best one."""
        self.report("designing")
        looks, jobs = self.person["pictured"], []
        for n in range(DESIGNS):
            for kind, shot, size in (("full", FULL, (1024, 1536)), ("face", FACE, (1280, 1280))):
                jobs.append({"prompt": f"{LOOK.format(BEAUTY[self.person['gender']])}。{looks}。{shot}", "size": size, "seed": self.person.get("seed", 0) * 100 + 500 + n, "out": f"in/{kind}_{n}.png"})
        self.paint("z-image", jobs)
        for kind in ("face", "full"):
            files = [self.folder / f"in/{kind}_{n}.png" for n in range(DESIGNS)]
            best = choose(kind, [f.read_bytes() for f in files])
            shutil.copy(files[best], self.folder / f"in/h{kind}.png")

    # ------------------------------------------------------------ model
    def model(self) -> None:
        self.report("modeling")
        self.run("mask.py", "in/hface.png", "in/hface_mask.png", "in/hfull.png", "in/hfull_mask.png")
        self.run("crop.py", "hface", "hfull")
        self.run("lm.py", "in/hface_design.png", "out/lm_hface")
        box = self._face_box()
        self.paint("klein", [{"images": ["in/facecrop.png"], "size": (1536, 1536), "seed": 1, "out": "in/facecrop_clean.png", "prompt": CLEAN}])
        try:
            self.run("model3d.py", "out/p1", timeout=900)
        except subprocess.TimeoutExpired:          # unwrapping some meshes takes forever; with fewer faces it does not
            log.warning("modelling took too long, again with fewer faces")
            self.run("model3d.py", "out/p1", 300000, timeout=1500)
        self._lay_clean_face(box)
        self.run("canon.py", "hface", "out/p1/hface_1.glb")
        self.report("fitting the face")
        self.run("fit.py", "hface", "out/p1/hface_1.glb")
        self.run("eyes.py", "hface")
        self.run("prep.py", "hface", "out/p1/hface_1.glb")
        self.run("lips.py", "out/asset_hface.npz", "in/hface_skin.png")
        self.run("hair.py", "hface", "130000")
        self.report("joints and cloth")
        self.run("body1.py")
        self.run("body2.py")
        for step in ("hands.py", "close.py", "hview.py"):
            self.run(step)
        self.blender("flat.py", "out/p1/hfull_1.glb", "in")
        self.report("painting back and hands")
        hands = [{"images": [f"in/hand_{side}_{view}.png"], "size": (1024, 1024), "seed": 2, "out": f"out/k2/{side}_{view}_1.png", "prompt": HANDS[view].replace("woman", "man" if self.person["gender"] == "male" else "woman")} for side in "lr" for view in ("palm", "back")]
        self.paint("klein", [{"images": ["in/flat_back.png", "in/hfull_design.png"], "size": (1536, 1536), "seed": 1, "out": "in/hfull_back_raw.png", "prompt": BACK}, *hands])
        shutil.copy(self.folder / "in/flat_back.png", self.folder / "in/hfull_flat.png")
        self.run("backany.py")
        self.run("htex.py")
        self.run("tone.py")

    def _face_box(self) -> list[float]:
        import numpy as np
        marks = np.load(self.folder / "out/lm_hface.npy")
        centre, half = (marks[:, :2].min(0) + marks[:, :2].max(0)) / 2, (marks[:, 1].max() - marks[:, 1].min()) * .72
        box = [centre[0] - half, centre[1] - half * 1.08, centre[0] + half, centre[1] + half * .92]
        np.save(self.folder / "out/facebox.npy", box)
        Image.open(self.folder / "in/hface_design.png").transform((1024, 1024), Image.EXTENT, box, Image.BICUBIC).save(self.folder / "in/facecrop.png")
        return box

    def _lay_clean_face(self, box) -> None:
        whole = Image.open(self.folder / "in/hface_design.png").convert("RGB").resize((4096, 4096), Image.LANCZOS)
        clean = Image.open(self.folder / "in/facecrop_clean.png").convert("RGB").resize((int((box[2] - box[0]) * 2), int((box[3] - box[1]) * 2)), Image.LANCZOS)
        whole.paste(clean, (int(box[0] * 2), int(box[1] * 2)))
        whole.save(self.folder / "in/hface_clean.png")

    # ------------------------------------------------------------ hand over
    def pack(self, target: Path) -> Path:
        """All that is needed to film the person, in one archive."""
        with tarfile.open(target, "w:gz", compresslevel=3) as archive:
            for name, file in MODEL.items():
                archive.add(self.folder / file, name)
            for name in ("lash_up.png", "lash_lo.png"):
                archive.add(HERE / name, name)
        return target


CLEAN = ("Edit this image: remove the locks of hair at the left and right temples and in front of the ears, so that the bare skin of temples, cheeks and jaw is completely visible. The hair is combed back behind the ears. "
         "Keep the face exactly the same: same eyes, eyebrows, nose, lips, skin tone, head position, size and framing. Soft even light on the skin, fine natural skin texture, sharp detail.")
BACK = ("Image 1 is a 3D game character seen from directly behind, image 2 shows the same character from the front. Clean up the painting of image 1: the back of the clothes has the same fabric, colours and trimmings as in image 2, "
        "evenly coloured, without stains, smudges or blurred patches. Keep outline, pose, position, size and all forms of image 1 exactly. Even soft light.")
_HAND = "Keep the outline, the pose, the position and the size of the hand and of every finger exactly the same. {} Fair skin, soft even light, plain grey background, dark sleeve at the wrist."
HANDS = {"palm": "Edit this image: turn this plain 3D model of a hand, seen from the palm side, into a photorealistic palm of a young East Asian woman. " + _HAND.format(
             "Add natural skin: clear palm lines, the creases at every finger joint, fine skin texture, slightly rosy finger tips and rosy mounds of the palm."),
         "back": "Edit this image: turn this plain 3D model of a hand, seen from the back, into a photorealistic back of the hand of a young East Asian woman. " + _HAND.format(
             "Add natural well-kept oval finger nails with a soft pink natural shine, fine wrinkles over the knuckles and joints, subtle tendons, fine skin texture.")}


def perform(scene: dict, people: dict[str, Path], folder: Path) -> Path:
    """Work out all movements of a scene (see human/act.py). people: folder of every person as Person made it."""
    take = folder / "take"
    take.mkdir(parents=True, exist_ok=True)
    (folder / "scene.json").write_text(json.dumps(scene, ensure_ascii=False))
    step = lambda script, *args, cwd=folder, **more: _python(script, *args, cwd=cwd, **more)
    step("act.py", "scene.json", "take")

    def body(who: str) -> None:
        home, mine = people[who], take / who
        step("mocap.py", mine, cwd=home)
        step("cloth.py", mine, cwd=home)
        step("tuck.py", cwd=home, TAKE=f"{mine}/")
        for name, file in MODEL.items():
            shutil.copy(home / file, mine / name)
        for name in ("lash_up.png", "lash_lo.png"):
            shutil.copy(HERE / name, mine / name)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(body, people))
    for name in ("person.py", "fingers.py", "cloth.py", "who.py"):
        shutil.copy(HERE / name, take / name)
    return take


def _python(script: str, *args, cwd: Path, **more) -> None:
    env = os.environ | {"PYTHONPATH": f"{HERE}:{HERE.parent.parent}:{os.environ.get('PYTHONPATH', '')}"} | more
    result = subprocess.run([sys.executable, str(HERE / script), *map(str, args)], cwd=cwd, env=env, capture_output=True, text=True, timeout=1800)
    if result.returncode:
        raise RuntimeError(f"{script}: {(result.stderr or result.stdout)[-600:]}")


def shoot(take: Path, out: Path, modes: list[str]) -> None:
    """Film the take. modes: "clip:0-100" or "stills:1.5,2"; each runs in a Blender of its own at the same time."""
    out.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    logs = [open(out / f"blender-{i}.log", "w") for i in range(len(modes))]
    running = [subprocess.Popen([BLENDER, "-b", "--factory-startup", "-P", str(HERE / "stage.py"), "--", str(take), str(out), mode], stdout=f, stderr=subprocess.STDOUT, env=env, cwd=take) for mode, f in zip(modes, logs)]
    for i, process in enumerate(running):
        process.wait()
        logs[i].close()
        text = (out / f"blender-{i}.log").read_text()
        if process.returncode or "Error" in text:
            raise RuntimeError(text[-900:])


def clips(frames: int, parts: int = 3) -> list[str]:
    edges = [round(frames * i / parts) for i in range(parts + 1)]
    return [f"clip:{a}-{b}" for a, b in zip(edges, edges[1:])]


def audition(gender: str) -> dict:
    """The preview of a character: comes in, stops, lays a hand on the chest, looks up and smiles."""
    fold = {"l": [[2.75, 3.7, 99, 100, "fold_l"]], "r": [[2.8, 3.75, 99, 100, "fold_r"]], "fingers": {s: [[0, "relaxed"], [3.0, "fold"], [5.2, "folded"]] for s in "lr"}}
    return {"seconds": 6.6, "size": [720, 1280], "samples": 40, "people": {"one": {
        "place": [0, 0, 0], "level": 0, "first_look": [0, -11], "meets": 1.5, "moods": [[0, "calm"], [1.6, "tender"]], "brows": 0.8,
        "cues": [{"t": 4.5, "until": 6.5, "do": "smile", "much": 0.9}, {"t": 4.6, "do": "tilt", "much": 2.0}], "score": fold}},
        "shots": [{"t": 0, "focus": "one", "lens": 50, "fstop": 4, "from": [-1.5, -5.6, 1.25], "from2": [-1.35, -4.4, 1.2], "to": [0, -1.2, 0.95], "to2": [0, 0, 0.93]},
                  {"t": 3.3, "focus": "one", "lens": 60, "fstop": 2.8, "from": [0.75, -2.5, 1.35], "from2": [0.7, -2.4, 1.35], "to": [0, 0, 1.22]},
                  {"t": 4.7, "focus": "one", "lens": 85, "fstop": 2.2, "from": [-0.62, -1.42, 1.5], "from2": [-0.58, -1.36, 1.5], "to": [0, 0, 1.45]}]}


def sheet(height: float) -> list[dict]:
    """Cameras of the three pictures: whole figure, face, and from the side."""
    k = height / 1.7
    return [{"t": 0, "focus": "one", "lens": 50, "fstop": 5.6, "from": [-0.9, -3.9 * k, 1.15 * k], "to": [0, 0, 0.88 * k]},
            {"t": 1, "focus": "one", "lens": 85, "fstop": 2.8, "from": [-0.5, -1.45, 1.5 * k], "to": [0, 0, 1.44 * k]},
            {"t": 2, "focus": "one", "lens": 50, "fstop": 5.6, "from": [3.2 * k, 1.7 * k, 1.25 * k], "to": [0, 0, 0.92 * k]}]


def present(person: Person, work: Path) -> tuple[Path, list[bytes]]:
    """What the library shows of a person: a silent clip and three pictures."""
    from . import compose
    take = perform(audition(person.person["gender"]), {"one": person.folder}, work)
    stage = json.loads((take / "stage.json").read_text())
    shoot(take, work / "frames", clips(stage["frames"]))
    clip = work / "clip.mp4"
    subprocess.run([compose.FFMPEG, "-y", "-v", "error", "-framerate", str(FPS), "-i", str(work / "frames/f%04d.png"), "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(clip)], check=True)
    # the pictures are taken from the last second, when the person stands still
    still = stage["frames"] / FPS - 1.2
    shots = [shot | {"t": still + shot["t"] / 10} for shot in sheet(person.person["height"])]
    (take / "stage.json").write_text(json.dumps(stage | {"shots": [shots[0] | {"t": 0}, *shots[1:]], "size": [960, 1280], "samples": 64}))
    shoot(take, work / "stills", ["stills:" + ",".join(f"{shot['t'] + 0.05:.2f}" for shot in shots)])
    pictures = []
    for file in sorted((work / "stills").glob("f*.png")):
        out = file.with_suffix(".jpg")
        Image.open(file).convert("RGB").save(out, quality=92)
        pictures.append(out.read_bytes())
    return clip, pictures
