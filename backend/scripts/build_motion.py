"""Turn motion-capture recordings into the motion library of the drama actors: studiomaker/motion/library.json.

Usage: python -m scripts.build_motion <folder with CMU .bvh files>   (from https://github.com/una-dinosauria/cmu-mocap, data/<subject>/<take>.bvh)
The recordings come from mocap.cs.cmu.edu, free for research and commercial use; see studiomaker/motion/README.md.

Each frame holds unit directions of the body's segments as (left, up, forward) in a frame that turns with the hips, so that the same motion fits a drawn figure and a 3D puppet.
"""
import base64
import json
import sys
from pathlib import Path

import numpy as np

FPS = 15
PARTS = ("spine", "headup", "headfwd", "uaL", "faL", "haL", "uaR", "faR", "haR", "thL", "shL", "ftL", "thR", "shR", "ftR")
JOINTS = {"uaL": ("LeftArm", "LeftForeArm"), "faL": ("LeftForeArm", "LeftHand"), "haL": ("LeftHand", "LeftHandIndex1_end"),
          "uaR": ("RightArm", "RightForeArm"), "faR": ("RightForeArm", "RightHand"), "haR": ("RightHand", "RightHandIndex1_end"),
          "thL": ("LeftUpLeg", "LeftLeg"), "shL": ("LeftLeg", "LeftFoot"), "ftL": ("LeftFoot", "LeftToeBase"),
          "thR": ("RightUpLeg", "RightLeg"), "shR": ("RightLeg", "RightFoot"), "ftR": ("RightFoot", "RightToeBase")}
# name: (take, start, end in seconds)
CLIPS = {
    "idle": ("137_41", 3.0, 11.0), "idle_soft": ("77_02", 0.6, 7.0), "idle_shift": ("111_28", 0.3, 2.5),
    "talk": ("19_08", 0.9, 17.0), "talk_low": ("18_11", 1.0, 15.5), "argue": ("19_10", 0.6, 14.6), "argue2": ("19_11", 0.5, 15.0), "argue3": ("80_48", 1.6, 8.2),
    "weep": ("79_71", 0.9, 8.0), "afraid": ("79_73", 0.8, 5.6), "laugh": ("13_14", 1.2, 6.6), "shrug": ("141_21", 0.45, 1.6), "wave": ("141_16", 0.2, 2.1),
}
WALKS = {"walk": "137_29", "walk_soft": "07_04", "walk_sad": "91_13", "walk_afraid": "91_32"}


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)


def load(path: Path, fps: float):
    """World positions and orientations of all joints of a BVH file."""
    lines, joints, stack, channels, i = path.read_text().split("\n"), [], [], 0, 0
    while "MOTION" not in lines[i]:
        t = lines[i].split()
        if t and t[0] in ("ROOT", "JOINT", "End"):
            joints.append({"name": t[1] if t[0] != "End" else joints[stack[-1]]["name"] + "_end", "parent": stack[-1] if stack else -1, "channels": []})
            stack.append(len(joints) - 1)
        elif t and t[0] == "OFFSET":
            joints[stack[-1]]["offset"] = np.array(t[1:4], float)
        elif t and t[0] == "CHANNELS":
            joints[stack[-1]]["channels"] = [(channels + k, c) for k, c in enumerate(t[2:])]
            channels += int(t[1])
        elif t and t[0] == "}":
            stack.pop()
        i += 1
    step = 1 / fps / float(lines[i + 2].split()[-1])
    data = np.array([line.split() for line in lines[i + 3:] if line.strip()], float)[1:]       # the first frame is a T-pose
    data = data[np.round(np.arange(0, len(data) - 1, step)).astype(int)]
    n, at, turn = len(data), {}, {}
    for j, joint in enumerate(joints):
        rotation, offset = np.broadcast_to(np.eye(3), (n, 3, 3)), np.broadcast_to(joint["offset"], (n, 3)).copy()
        for c, name in joint["channels"]:
            axis = "XYZ".index(name[0])
            if name.endswith("rotation"):
                a, m = np.radians(data[:, c]), np.zeros((n, 3, 3))
                p, q = (axis + 1) % 3, (axis + 2) % 3
                m[:, axis, axis], m[:, p, p], m[:, q, q], m[:, p, q], m[:, q, p] = 1, np.cos(a), np.cos(a), -np.sin(a), np.sin(a)
                rotation = rotation @ m
            else:
                offset[:, axis] = data[:, c] + joint["offset"][axis]
        up = joint["parent"]
        at[j] = offset if up < 0 else at[up] + np.einsum("nij,nj->ni", turn[up], offset)
        turn[j] = rotation if up < 0 else turn[up] @ rotation
    names = [joint["name"] for joint in joints]
    return {name: at[j] for j, name in enumerate(names)}, {name: turn[j] for j, name in enumerate(names)}


def smooth(a, k):
    w = np.hanning(k + 2)[1:-1]
    w /= w.sum()
    padded = np.pad(a, ((k // 2, k - 1 - k // 2), (0, 0)), "edge")
    return np.stack([np.convolve(padded[:, i], w, "valid") for i in range(a.shape[1])], 1)


def directions(path: Path, fps: float):
    at, turn = load(path, fps)
    side = at["LeftUpLeg"] - at["RightUpLeg"]
    side[:, 1] = 0
    side = unit(smooth(unit(side), int(2 * fps) | 1))
    up = np.broadcast_to([0.0, 1.0, 0.0], side.shape)
    body = np.stack([side, up, np.cross(side, up)], 1)
    local = lambda v: np.einsum("nij,nj->ni", body, v)
    out = {"spine": local(unit(at["Neck"] - at["Hips"])), "headup": local(turn["Head"][:, :, 1]), "headfwd": local(turn["Head"][:, :, 2])}
    for part, (a, b) in JOINTS.items():
        out[part] = local(unit(at[b] - at[a]))
    leg = sum(np.linalg.norm(at[a] - at[b], axis=1).mean() for a, b in (("LeftUpLeg", "LeftLeg"), ("LeftLeg", "LeftFoot")))
    return np.stack([out[p] for p in PARTS], 1), at["Hips"], leg


def pack(frames) -> str:
    return base64.b64encode(np.clip(np.round(frames * 127), -127, 127).astype(np.int8).tobytes()).decode()


def cycle(path: Path):
    """One average stride of a walk, resampled to 32 frames, and its length in leg lengths."""
    fps = 60
    frames, hips, leg = directions(path, fps)
    swing = smooth(frames[:, PARTS.index("thL"), 2:3], 9)[:, 0]
    speed = np.linalg.norm(np.gradient(smooth(hips[:, [0, 2]], 31), axis=0), axis=1) * fps
    peaks = [i for i in range(5, len(swing) - 5) if swing[i] == swing[i - 5:i + 6].max() and swing[i] > np.percentile(swing, 80)]
    strides = [(a, b) for a, b in zip(peaks, peaks[1:]) if 0.7 * fps < b - a < 2.4 * fps and speed[a:b].min() > 0.55 * np.percentile(speed, 75)]
    strides = sorted(strides, key=lambda s: abs((s[1] - s[0]) - np.median([b - a for a, b in strides])))[:5]
    phase = np.linspace(0, 1, 33)[:-1]
    mean, length = np.zeros((32, len(PARTS), 3)), []
    for a, b in strides:
        source = np.linspace(0, 1, b - a + 1)
        mean += np.stack([[np.interp(phase, source, frames[a:b + 1, p, c]) for c in range(3)] for p in range(len(PARTS))]).transpose(2, 0, 1) / len(strides)
        length.append(np.linalg.norm(hips[b, [0, 2]] - hips[a, [0, 2]]) / leg)
    gap = mean[0] - (2 * mean[-1] - mean[-2])                  # close the loop
    mean += (np.linspace(0, 1, 33)[:-1] ** 3)[:, None, None] * gap
    return unit(mean), float(np.mean(length)), len(strides)


def main(folder: Path) -> None:
    library = {"fps": FPS, "parts": PARTS, "clips": {}}
    for name, (take, start, end) in CLIPS.items():
        frames, _, _ = directions(folder / f"{take}.bvh", FPS)
        frames = frames[int(start * FPS):int(end * FPS)]
        frames = unit(smooth(frames.reshape(len(frames), -1), 3).reshape(frames.shape))      # recordings tremble at this frame rate
        library["clips"][name] = {"n": len(frames), "data": pack(frames)}
        print(name, len(frames), "frames")
    for name, take in WALKS.items():
        frames, length, count = cycle(folder / f"{take}.bvh")
        library["clips"][name] = {"n": 32, "stride": round(length, 3), "data": pack(frames)}
        print(name, "stride", round(length, 2), "leg lengths, averaged over", count)
    out = Path(__file__).resolve().parents[1] / "studiomaker" / "motion" / "library.json"
    out.write_text(json.dumps(library))
    print(out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
