"""Reads motion-capture recordings (BVH)."""
from pathlib import Path

import numpy as np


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
