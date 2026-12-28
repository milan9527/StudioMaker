# after perform: finer acting for these two faces - eyes more open, less squint and worry, lips closed when silent. polish.py SCENE [json overrides]
import json, sys, os, glob, numpy as np
V = {"suniang": dict(wide=.20, narrow=.09, squint=.3, inner=.75, frown=.45, down=.60, press=.03, roll=.03), "xingke": dict(wide=.10, narrow=.05, squint=.6, inner=.85, frown=.5, down=.75, press=.03, roll=.02)}
over = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
for f in glob.glob(f"real/scenes/{sys.argv[1]}/take/*/perf.json"):
    w = os.path.basename(os.path.dirname(f)); q = V[w] | over; J = json.load(open(f)); org = f[:-5] + "_raw.json"
    if os.path.exists(org): J = json.load(open(org))
    else: json.dump(J, open(org, "w"))
    T = {k: np.array(v, float) for k, v in J["tracks"].items()}; n = len(T["eyeBlink_L"]); z = np.zeros(n)
    talk = np.clip((T.get("jawOpen", z) + T.get("mouthPucker", z) + T.get("mouthFunnel", z) - .035) / .03, 0, 1); k = np.hanning(9)[1:-1]; talk = np.convolve(np.pad(np.maximum.reduce([np.roll(talk, i) for i in range(-3, 4)]), 3, "edge"), k / k.sum(), "valid"); quiet = 1 - np.clip(talk, 0, 1)
    for s in "LR":
        b = T["eyeBlink_" + s]; low = np.minimum(b, .36); b = np.where(b > .40, b, np.maximum(low - .03, 0) * q["down"]); T["eyeBlink_" + s] = b
        T["eyeWide_" + s] = T.get("eyeWide_" + s, z) + q["wide"] * np.clip(1 - b / .5, 0, 1); T["eyeSquint_" + s] = T["eyeSquint_" + s] * q["squint"]; T["browInnerUp_" + s] = T["browInnerUp_" + s] * q["inner"]; T["mouthFrown_" + s] = T["mouthFrown_" + s] * q["frown"]
        T["mouthPress_" + s] = T.get("mouthPress_" + s, z) + q["press"] * quiet
    for r in ("mouthRollUpper", "mouthRollLower"): T[r] = T.get(r, z) + q["roll"] * quiet
    T["mouthPucker"] = T.get("mouthPucker", z) + q["narrow"] * quiet
    if "jawOpen" in T: T["jawOpen"] = T["jawOpen"] * np.clip(1 - quiet * 1.2, 0, 1)
    if "shape" in q: J["shape"] = q["shape"]
    J["tracks"] = {k: [round(float(x), 4) for x in v] for k, v in T.items()}; json.dump(J, open(f, "w")); print("POLISHED", w, "quiet", quiet.mean().round(2))
os.utime(f"real/scenes/{sys.argv[1]}/take/stage.json")
