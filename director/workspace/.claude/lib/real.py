"""Realistic people (near-realistic Chinese 3D animation) who walk in, talk, gesture and look: made from design pictures, filmed in sets built with kit3d.

Everything runs on a GPU machine:  gpu run A 'bash $TOOLS/real.sh COMMAND ...'
  design ID [SEED]     6 faces and 6 figures from real/people/ID/person.json -> real/people/ID/faces.jpg, figures.jpg     about 3 min
  pick ID FACE FULL    choose by number (0-5)
  tidy ID ['MORE']     cleans the two chosen pictures: no loose hair at temples and ears, no red make-up; MORE: further changes in English. Look at in/hface.png, in/hfull.png afterwards
  model ID             face with expressions, hair, body, cloth, hands                                              about 15 min, one machine per person, 'gpu up --l40s' 
  audition ID          walks in, stops, hand on the heart, smiles -> real/people/ID/audition.jpg, audition.mp4         about 6 min
  perform S01          works out the movements of real/scenes/S01.json -> real/scenes/S01/take                       1-3 min
  film S01 stills 0.5,2.4      -> pv/S01_1.jpg ...              film S01 clip 0 48      -> fr/S01/0001.jpg ... (frame numbers from 0, end not included; use it in 'gpu farm')
People of the shared library need no design and no model: 'gpu run A "ls $TOOLS/human/people"'. person.json and scene files: .claude/skills/realistic-people/SKILL.md
"""
import json, os, shutil, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from studiomaker import humans
P, L, S = Path("real/people").resolve(), Path(os.environ["HUMAN"]) / "people", Path("real/scenes").resolve()


def sheet(files, out, cols, w):
    I = [Image.open(f).convert("RGB") for f in files]; I = [i.resize((w, round(i.height * w / i.width))) for i in I]; h = max(i.height for i in I); R = Image.new("RGB", (cols * w, h * -(-len(I) // cols)))
    for n, i in enumerate(I): R.paste(i, (n % cols * w, n // cols * h)); ImageDraw.Draw(R).text((n % cols * w + 6, n // cols * h + 4), str(n % cols), fill=(255, 60, 0))
    R.save(out, quality=82)
def person(id): d = P / id; return humans.Person(d, json.loads((d / "person.json").read_text()), lambda t: print("..", t, flush=True))
def home(id):
    """A copy of the person on the local disk: several machines may work with the same one."""
    src = P / id if (P / id / "out/asset_hero.npz").exists() else L / id; dst = Path("/tmp/w/people") / id
    if not (dst / ".ok").exists():
        shutil.copytree(src, dst, dirs_exist_ok=True); h = dict(np.load(dst / "out/hero.npz")); m = np.load(dst / "out/strands_hero.npz")["mask"]
        if len(m) == len(h["htint"]): h["htint"] = h["htint"] * np.clip(1 - m / .3, 0, 1); np.savez(dst / "out/hero.npz", **h)          # the skin colour of the neck must not reach the hair that hangs behind it
        (dst / ".ok").touch()
    return dst
def design(id, seed="0"):
    p = person(id); looks, jobs, n0 = p.person["pictured"], [], int(seed)
    for n in range(6):
        for kind, shot, size in (("full", humans.FULL, (1024, 1536)), ("face", humans.FACE, (1280, 1280))): jobs.append({"prompt": f"{humans.LOOK.format(p.person.get('beauty') or humans.BEAUTY[p.person['gender']])}。{looks}。{shot}", "size": size, "seed": n0 * 100 + 500 + n, "out": f"in/{kind}_{n}.png"})
    p.paint("z-image", jobs); sheet([P / id / f"in/face_{n}.png" for n in range(6)], P / id / "faces.jpg", 3, 560); sheet([P / id / f"in/full_{n}.png" for n in range(6)], P / id / "figures.jpg", 6, 330); print("DESIGNED", P / id / "faces.jpg", "figures.jpg")
def pick(id, face, full): [shutil.copy(P / id / f"in/{k}_{n}.png", P / id / f"in/h{k}.png") for k, n in (("face", face), ("full", full))]; print("picked")
def tidy(id, more=""):
    p = person(id); d = P / id / "in"; same = " Keep everything else exactly the same: same person, same face and features, same clothes, hands, pose, background and light. " + more
    for k in ("face", "full"): shutil.copy(d / f"h{k}.png", d / f"h{k}_before.png")
    p.paint("klein", [{"images": ["in/hface_before.png"], "size": (1280, 1280), "seed": 3, "out": "in/hface.png", "prompt": "Remove the loose hair strands beside the face at both temples, so that temples, cheeks, ears and neck are completely clear and all hair is combed back. Bare natural skin without red eye shadow." + same},
                      {"images": ["in/hfull_before.png"], "size": (1024, 1536), "seed": 3, "out": "in/hfull.png", "prompt": "Remove the loose hair strands hanging down beside the face." + same}]); print("TIDIED", id)
def model(id): person(id).model(); print("MODELLED", id)
def audition(id):
    d = home(id); p = humans.Person(d, json.loads((d / "person.json").read_text())); w = Path("/tmp/w/audition") / id; shutil.rmtree(w, ignore_errors=True); w.mkdir(parents=True); clip, pics = humans.present(p, w); t = P / id; t.mkdir(parents=True, exist_ok=True); shutil.copy(clip, t / "audition.mp4")
    F = sorted((w / "frames").glob("f*.png")); picks = [F[round(k * (len(F) - 1))] for k in (.15, .4, .62, .95)]; sheet(sorted((w / "stills").glob("f*.png"))[:3] + picks, t / "audition.jpg", 7, 260); print("AUDITIONED", t / "audition.jpg")
def perform(name):
    c = json.loads((S / f"{name}.json").read_text()); w = S / name; shutil.rmtree(w, ignore_errors=True); (w / "voice").mkdir(parents=True); lines = c.get("lines", [])
    for i, l in enumerate(lines): shutil.copy(l["wav"], w / "voice" / f"{i}.wav")
    if lines: (w / "voice/texts.json").write_text(json.dumps([l["text"] for l in lines], ensure_ascii=False)); humans._python("align.py", str((w / "voice").resolve()), cwd=w); c |= {"voice": str((w / "voice").resolve()), "align": str((w / "voice/align.json").resolve())}
    ids = {k: home(v.get("model", k)) for k, v in c["people"].items()}; local = Path("/tmp/w/take") / name; shutil.rmtree(local, ignore_errors=True); local.mkdir(parents=True); humans.perform(c, ids, local); shutil.copytree(local / "take", w / "take")
    st = json.loads((w / "take/stage.json").read_text()); st |= {k: c[k] for k in ("set", "look", "exposure", "floor", "haze", "live", "hide", "extra") if k in c}; st["light"] = {k: {q: v[q] for q in ("light_gain", "light_tint") if q in v} for k, v in c["people"].items()}; (w / "take/stage.json").write_text(json.dumps(st)); Path("snd").mkdir(exist_ok=True)
    if lines: shutil.copy(w / "take/dialogue.wav", f"snd/{name}.wav")
    print("PERFORMED", name, st["frames"], "frames")
def film(name, mode, a, b=None):
    src = S / name / "take"; take = Path("/tmp/w/film") / name; mark = str((src / "stage.json").stat().st_mtime)
    if not (take / ".ok").exists() or (take / ".ok").read_text() != mark: shutil.rmtree(take, ignore_errors=True); shutil.copytree(src, take); (take / ".ok").write_text(mark)
    out = Path("/tmp/w/shot") / f"{name}-{mode}-{a}"; shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True); env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    r = subprocess.run(["blender", "-b", "--factory-startup", "-P", ".claude/lib/real_stage.py", "--", str(take), str(out), f"stills:{a}" if mode == "stills" else f"clip:{a}-{b}"], capture_output=True, text=True, env=env); F = sorted(out.glob("f*.png"))
    if not F or "Error" in r.stdout + r.stderr: print((r.stdout + r.stderr)[-1800:])
    t = Path("pv" if mode == "stills" else f"fr/{name}"); t.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(F): Image.open(f).convert("RGB").save(t / (f"{name}_{i + 1}.jpg" if mode == "stills" else f"{int(f.stem[1:]) + 1:04d}.jpg"), quality=94)
    print("FILMED", name, len(F)); sys.exit(0 if F and (mode == "stills" or len(F) == min(int(b), json.loads((take / "stage.json").read_text())["frames"]) - int(a)) else 1)


a = sys.argv[1:]
{"design": design, "pick": pick, "tidy": tidy, "model": model, "audition": audition, "perform": perform, "film": film}[a[0]](*a[1:]) if a else print(__doc__)
