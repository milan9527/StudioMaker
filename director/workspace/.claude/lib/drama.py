"""Short dramas with animated 3D characters, on the engine of the site's drama studio (faces, expressions, lip sync, recorded human motion).

Files of a drama:
  drama/series.json             {"title","storyline","style": toy3d|cel3d|film3d|ink3d|clay3d|felt3d, "design", "aspect": "16:9"|"9:16", "characters": [{id,name,gender,voice,look,energy,habit}], "places": [{id,name,look}]}
  drama/characters/ID.py        def build_ID(): ...            drama/places/ID.py   def build_ID(mood=""): ...
  drama/shots/S01.json          {"seconds": 5.2, "lines": [{"speaker","text","emotion","wav","at": seconds}]}       drama/shots/S01.py   place(..) act(..) film(..)

  python .claude/lib/drama.py brief character|place|shot        the rules and tools for writing that kind of script: read them first
  python .claude/lib/drama.py test character:lin | place:shop | shot:S01      prepares three stills, prints the command for a GPU machine; pictures land in drama/pv/
  python .claude/lib/drama.py draft S01 [S02 ...] > jobs.txt    the same small and fast, every third frame, for the board; then: collect
  python .claude/lib/drama.py full S01 [S02 ...] > jobs.txt     lines for 'gpu farm' that render whole shots, for ALL shots named in one call; removes their old frames
  python .claude/lib/drama.py collect S01 [S02 ...]             -> fr/S01/0001.jpg ..., ready for cut.py; also writes snd/S01.wav with the dialogue
"""
import glob, json, os, shutil, sys, wave
from pathlib import Path
import numpy as np
from studiomaker import compose, config, lipsync, narration, studio3d
from studiomaker.storyboard import Character, Place
ROOT = Path("drama"); FPS = 24


def series():
    s = json.loads((ROOT / "series.json").read_text()); return s, [Character.model_validate(c) for c in s["characters"]], [Place.model_validate(p) for p in s["places"]]
def code(only=None):
    d = {f"{k[:-1]}:{p.stem}": p.read_text() for k in ("characters", "places") for p in sorted((ROOT / k).glob("*.py"))}; return studio3d.library({k: v for k, v in d.items() if not only or k in only})
def speech(name):
    """The dialogue of a shot on one track, and when each line is said."""
    f = json.loads((ROOT / "shots" / f"{name}.json").read_text()); L = [l for l in f.get("lines", []) if l.get("wav")]
    if not L: return f, None
    clips = [(l["at"], Path(l["wav"])) for l in L]; ends = [l["at"] + compose.probe_duration(Path(l["wav"])) for l in L]; Path("snd").mkdir(exist_ok=True)
    track = narration._join([(a, p) for a, p in clips], max(ends), Path("snd") / f"{name}.wav"); d = compose.NARRATION_DELAY
    return f, narration.Speech(track, [narration.Spoken(l["text"], round(l["at"] + d, 3), round(e + d, 3), l["speaker"], l.get("emotion") or "calm") for l, e in zip(L, ends)])
def write(name, setup, script, seconds, times, size, samples, blur):
    j = ROOT / "jobs" / name; (j / "frames").mkdir(parents=True, exist_ok=True); [f.unlink() for f in (j / "frames").glob("*")]; engine = ROOT / "blender"
    if not engine.exists(): shutil.copytree(studio3d.BLENDER, engine)
    (j / "set.py").write_text(setup); (j / "shot.py").write_text(script); (j / "job.json").write_text(json.dumps(dict(folder=str(j.resolve()), out=str((j / "frames").resolve()), fps=FPS, duration=seconds, width=size[0], height=size[1], samples=samples, motion_blur=blur, times=times)))
    return f"blender -b --factory-startup -P drama/blender/run.py -- {j}/job.json > {j}/log.txt 2>&1; grep -a 'SHOT_ERROR\\|SHOT_DONE' {j}/log.txt; grep -qa SHOT_DONE {j}/log.txt"
def test(target):
    s, people, places = series(); kind, name = target.split(":"); w, h = config.RESOLUTIONS[s.get("aspect", "16:9")]; size = (w * 3 // 4 // 2 * 2, h * 3 // 4 // 2 * 2); engine = studio3d.LOOKS[s["style"]]["engine"]; T = studio3d.SHEET_SECONDS
    if kind == "character": setup = studio3d.stage(code([target]), {"fps": 30, "lines": [{"speaker": name, "start": T * .3, "end": T, "emotion": "happy", "mouth": [[.5, .6]] * 90}]}, people, engine); script = studio3d.SHEET.replace("WHO", json.dumps(name))
    elif kind == "place": setup = studio3d.stage(code([target]), None, people, engine); script = studio3d.VIEWS.replace("WHERE", json.dumps(name))
    else: f, sp = speech(name); T = f["seconds"]; setup = studio3d.stage(code(), lipsync.lines_for_stage(sp, [c.id for c in people]), people, engine); script = (ROOT / "shots" / f"{name}.py").read_text()
    j = f"{kind}-{name}"; print(write(j, setup, script, T, [round(T * p, 3) for p in (.03, .5, .97)], size, 40, False) + f" && mkdir -p drama/pv && for i in 0 1 2; do cp drama/jobs/{j}/frames/0000$i.png drama/pv/{name}_$i.png; done")
def full(names, chunk=72, draft=False):
    s, people, _ = series(); w, h = config.RESOLUTIONS[s.get("aspect", "16:9")]; size = (w // 4 * 2, h // 4 * 2) if draft else (round(w * 1.5), round(h * 1.5)); engine = studio3d.LOOKS[s["style"]]["engine"]
    for name in names:
        f, sp = speech(name); setup = studio3d.stage(code(), lipsync.lines_for_stage(sp, [c.id for c in people]), people, engine); script = (ROOT / "shots" / f"{name}.py").read_text(); N = round(f["seconds"] * FPS) + 2
        for old in (ROOT / "jobs").glob(f"{name}-[0-9]*"): shutil.rmtree(old)          # frames of an earlier version must not mix with the new ones
        if draft: shutil.rmtree(Path("dr") / name, ignore_errors=True); print(write(f"{name}-draft", setup, script, f["seconds"] + .2, [i / FPS for i in range(0, N, 3)], size, 14, False)); continue
        shutil.rmtree(Path("fr") / name, ignore_errors=True)
        for a in range(0, N, chunk): print(write(f"{name}-{a:04d}", setup, script, f["seconds"] + .2, [i / FPS for i in range(a, min(N, a + chunk))], size, 64, True))
def collect(names):
    from PIL import Image
    for name in names:
        d = ROOT / "jobs" / f"{name}-draft/frames"
        if d.exists() and not list((ROOT / "jobs").glob(f"{name}-[0-9]*")):
            t = Path("dr") / name; t.mkdir(parents=True, exist_ok=True); F = sorted(d.glob("[0-9]*.png")); [Image.open(p).convert("RGB").save(t / f"{i + 1:04d}.jpg", quality=88) for i, p in enumerate(F)]; speech(name); print(name, "draft", len(F)); continue
        out = Path("fr") / name; out.mkdir(parents=True, exist_ok=True); n = 0
        for d in sorted((ROOT / "jobs").glob(f"{name}-[0-9]*")):
            for p in sorted((d / "frames").glob("[0-9]*.png")): Image.open(p).convert("RGB").save(out / f"{int(d.name[-4:]) + int(p.stem) + 1:04d}.jpg", quality=94); n += 1
        speech(name); print(name, n, "frames")
if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: print(__doc__)
    elif a[0] == "brief":
        s, _, _ = series() if (ROOT / "series.json").exists() else ({"style": "film3d"}, 0, 0); L = studio3d.LOOKS[s["style"]]; print({"character": studio3d.CHARACTER_BRIEF.replace("STYLE", L["people"]), "place": studio3d.PLACE_BRIEF.replace("STYLE", L["sets"]).replace("ACTOR", str(L["tall"])), "shot": studio3d.SHOT_BRIEF}[a[1]])
        if a[1] != "character": from studiomaker import realistic; print("\nThe kit:\n" + realistic._kit_reference() + "\n\n" + realistic._asset_reference())
    else: {"test": lambda: test(a[1]), "full": lambda: full(a[1:]), "draft": lambda: full(a[1:], draft=True), "collect": lambda: collect(a[1:])}[a[0]]()
