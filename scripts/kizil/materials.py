"""Build a tour manifest and seamless or framed textures from the KIS + Commons cache."""

import hashlib
import json
import math
import random
import time
from pathlib import Path
from urllib.parse import unquote
from urllib.request import Request, urlopen

import numpy as np
from figures import references
from PIL import Image, ImageDraw, ImageEnhance, ImageOps

sources = json.loads(Path(__file__).with_name("sources.json").read_text())
art = Path("art")
art.mkdir(exist_ok=True)


def fetch(number, name):
    path = art / str(number)
    if path.exists():
        return
    # Commons shards original images by the MD5 of the normalized file name.
    prefix = hashlib.md5(unquote(name).encode(), usedforsecurity=False).hexdigest()
    url = f"https://upload.wikimedia.org/wikipedia/commons/{prefix[0]}/{prefix[:2]}/{name}"
    req = Request(
        url,
        headers={
            "User-Agent": "StudioMaker/1.0 (https://github.com/milan9527/StudioMaker)"
        },
    )
    tmp = path.with_suffix(".tmp")
    with urlopen(req, timeout=90) as response:
        tmp.write_bytes(response.read())
    with Image.open(tmp) as im:
        im.verify()
    tmp.replace(path)
    time.sleep(1)


out = Path("textures")
out.mkdir(exist_ok=True)
cn = ["僧房窟", "方形窟", "中心柱窟", "窟型未定", "储藏窟", "其他类型", "龛", "大像窟"]
rcn = [
    "顶式未载",
    "纵券顶",
    "横券顶",
    "平顶",
    "穹窿顶",
    "覆斗顶",
    "券顶",
    "套斗顶",
    "平棋顶",
]
local = {
    7: 206,
    8: 140,
    14: 122,
    17: 218,
    27: 224,
    34: 230,
    38: 235,
    47: 242,
    60: 254,
    63: 259,
    69: 268,
    76: 59,
    77: 79,
    81: 283,
    83: 46,
    84: 50,
    85: 293,
    99: 299,
    100: 300,
    104: 302,
    110: 305,
    114: 307,
    117: 312,
    118: 39,
    123: 178,
    171: 344,
    172: 346,
    175: 352,
    176: 355,
    179: 361,
    180: 363,
    181: 147,
    182: 148,
    184: 372,
    185: 375,
    186: 377,
    189: 383,
    193: 387,
    198: 391,
    205: 398,
    206: 400,
    212: 407,
    219: 411,
    224: 414,
}
crop = {
    140: (0.06, 0.52, 0.66, 0.88),
    46: (0.08, 0.46, 0.68, 0.94),
    50: (0.15, 0.26, 0.74, 0.9),
    59: (0.024, 0.05, 0.975, 0.95),
    242: (0.24, 0.06, 0.91, 0.74),
    259: (0.06, 0.14, 0.74, 0.93),
    300: (0.03, 0.23, 0.95, 0.96),
    355: (0.18, 0.13, 0.84, 0.94),
    372: (0.02, 0.06, 0.94, 0.8),
    375: (0.11, 0.05, 0.91, 0.94),
    377: (0, 0.03, 0.84, 0.97),
    398: (0.21, 0.2, 0.76, 0.86),
    400: (0.09, 0.065, 0.928, 0.91),
    414: (0.19, 0.02, 0.94, 0.94),
    391: (0.02, 0.02, 0.9, 0.95),
    224: (0.03, 0.12, 0.96, 0.98),
}
caves = sources["caves"]
assert len(caves) == 348
used = set()
with open("jobs", "w") as jobs:
    for i, s in enumerate(caves):
        n = s["n"]
        num = s["num"]
        r = random.Random(431 + i)
        typ = s["kind"]
        ref = (
            267
            if n.startswith("Xin")
            else local.get(num, 0)
            if "-" not in n and (n.isdigit() or "[" in n)
            else 0
        )
        if typ in [3, 5]:
            typ = 1 if ref else r.choice([0, 1, 1, 2, 4])
        if typ == 6 and max(s["measure"]) > 2.3:
            typ = 1
        donors = [
            a for a in caves if a["kind"] == typ and all(a["measure"]) and a["roof"]
        ]
        if not donors:
            donors = [a for a in caves if a["kind"] == typ and all(a["measure"])]

        def dist(a, s=s, num=num, r=r):
            return (
                sum(
                    abs(math.log(v / w))
                    for v, w in zip(s["measure"], a["measure"])
                    if v
                )
                + 0.012 * abs(num - a["num"])
                + 0.55 * (a["roof"] != s["roof"] and bool(s["roof"]))
                + 0.25 * r.random()
            )

        d = min(donors, key=dist)
        dims = [
            v or round(w * r.uniform(0.87, 1.13), 2)
            for v, w in zip(s["measure"], d["measure"])
        ]
        roof = s["roof"] or d["roof"] or 1
        if i >= 314:
            s["region"] = "谷西增编"
        if typ in (0, 4) and not ref:
            arts = [0, 0, 0, 0]
        else:
            a, b = r.sample(
                [
                    59,
                    235,
                    230,
                    128,
                    224,
                    122,
                    148,
                    352,
                    383,
                    344,
                    355,
                    305,
                    400,
                    218,
                    387,
                    391,
                    363,
                    398,
                    414,
                ],
                2,
            )
            arts = [
                ref or a,
                b,
                {38: 119, 85: 293, 118: 39}.get(
                    num, r.choice([119, 293, 363, 119, 119, 383])
                ),
                r.choice([178, 254, 79]),
            ]
            if num == 38:
                arts[1] = 27
            if num == 17:
                arts[1] = 128
            if num == 77:
                arts[3] = 79
            if num == 100:
                arts[:2] = arts[1::-1]
        # Keep a separate front panel and avoid duplicating a single panel
        # across the entire width of a wall.
        front = 0
        if arts[0]:
            front = r.choice([k for k in (230, 235, 148, 218, 344, 352, 387, 398) if k not in arts])
        s["walls"] = [*arts, front]
        used.add(front)
        used.update(arts)
        s.update(
            model=cn[typ],
            type=cn[s["kind"]],
            vault=rcn[roof],
            shape=rcn[s["roof"]],
            dims=dims,
            donor=d["n"] if not (all(s["measure"]) and s["roof"]) else "",
            art=list(dict.fromkeys(filter(bool, s["walls"]))),
            own=ref,
            same=list(dict.fromkeys(filter(bool, [ref, *{
                17: [128], 38: [27, 119], 77: [79], 85: [293], 118: [39]
            }.get(num, [])]))),
        )
        figure = 0
        if typ in (2, 6, 7) or (typ == 1 and i % 4 != 2):
            figure = (
                13 + i % 2 if typ == 7 or i % 5 == 1 else [10, 11, 12, 10, 11][i % 5]
            )
            s["figure"] = references[figure]
        print(i, typ, roof, *dims, s["spring"], *s["corr"], *arts, figure, front, file=jobs)
credits = {i: sources["files"][str(i)] for i in used if i}
for i, credit in credits.items():
    fetch(i, credit[0])
print({x[2] for x in credits.values()})
Path("tour.json").write_text(
    json.dumps(
        {"caves": caves, "files": credits}, ensure_ascii=False, separators=(",", ":")
    )
)
rng = np.random.default_rng(453)
N = 1024


def noise(x=1, y=1):
    a = np.zeros((N, N), "f")
    for n, w in [
        (5, 12),
        (12, 9),
        (22, 6),
        (48, 5),
        (95, 5),
        (185, 5),
        (448, 6),
        (1024, 6),
    ]:
        h, b = max(2, int(n * y)), max(2, int(n * x))
        t = np.pad(rng.normal(size=(h, b)).astype("f"), 2, mode="wrap")
        a += w * np.array(
            Image.fromarray(t).resize((N, N), 3, box=(2, 2, 2 + b, 2 + h))
        )
    return a


def surface(name):
    # Poly Haven, CC0. Preserve the local contrast of the scanned surface.
    path = Path(name + ".jpg")
    if not path.exists():
        url = f"https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/{name}/{name}_diff_1k.jpg"
        with urlopen(url, timeout=90) as response:
            path.write_bytes(response.read())
    a = np.asarray(Image.open(path).convert("L").resize((N, N)), dtype=float)
    return (a - a.mean()) / a.std()


stone = (
    surface("clay_plaster") * 14 + surface("rough_plaster_broken") * 14 + noise() * 0.21
)


def save(i, a):
    np.clip(a, 0, 255).astype("uint8").tofile(out / str(i))


def tone(i, field, color):
    save(i, (1 + field[:, :, None] / 145) * color)


tone(0, stone, [173, 145, 114])
tone(1, surface("wood_table_worn") * 39, [109, 70, 46])
tone(2, surface("sandstone_cracks") * 26, [165, 142, 117])
Y, X = np.mgrid[:N, :N]
tone(
    3,
    stone
    + 18 * np.sin(0.3927 * X)
    + 12 * np.cos(0.09817 * Y) * np.sign(np.sin(0.19635 * X)),
    [190, 145, 91],
)
tone(4, surface("old_sandstone_02") * 23, [173, 135, 91])
for i in sorted(used - {0}):
    p = Image.open(art / str(i)).convert("RGB")
    p = p.crop(
        tuple(
            int(t * l)
            for t, l in zip(crop.get(i, (0.025, 0.025, 0.975, 0.975)), p.size * 2)
        )
    )
    # Preserve fine pigment and outlines for zooming in WebGL.
    if max(p.size) > N:
        hd = p.copy()
        hd.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
        hd = ImageEnhance.Color(ImageOps.autocontrast(hd, cutoff=0.7)).enhance(1.08)
        grain = np.asarray(Image.fromarray(stone.astype("f")).resize(hd.size))
        pixels = np.asarray(hd) * [0.81, 0.78, 0.73] + [17, 12, 9] + grain[..., None] * 0.52
        Image.fromarray(pixels.clip(0, 255).astype("uint8")).save(f"textures/{i}.webp", quality=93)
    p = p.resize((N, N), 1)
    p = ImageEnhance.Color(ImageOps.autocontrast(p, cutoff=0.7)).enhance(1.08)
    save(i, np.array(p) * [0.81, 0.78, 0.73] + [17, 12, 9] + stone[:, :, None] * 0.52)
# Beaded lotus frieze and concentric mandorla
for i in [5, 6, 9]:
    p = Image.new("RGB", (N, N), "#163c50" if i == 5 else "#852e1b")
    dr = ImageDraw.Draw(p)

    def disk(x, y, r, c, dr=dr):
        dr.ellipse((x - r, y - r, x + r, y + r), fill=c)

    def lotus(x, y, R, k, dr=dr):
        for j in range(k):
            a = 2 * math.pi * j / k

            def pt(u, v, a=a):
                return x + R * (u * math.cos(a) - v * math.sin(a)), y + R * (
                    u * math.sin(a) + v * math.cos(a)
                )

            for size, c in [(1, "#ffc567"), (0.82, "#bb4823"), (0.62, "#fdd885")]:
                dr.polygon(
                    [
                        pt(0.08, 0),
                        pt(0.56, -1.55 * size / k),
                        pt(0.79 * size, -1.1 * size / k),
                        pt(size, 0),
                        pt(0.79 * size, 1.1 * size / k),
                        pt(0.56, 1.55 * size / k),
                    ],
                    c,
                )
        for q, c in [
            (0.28, "#11373c"),
            (0.24, "#e3a54b"),
            (0.17, "#722820"),
            (0.12, "#ffd985"),
        ]:
            disk(x, y, q * R, c)

    if i == 6:
        for q, c in [
            (512, "#f2ae42"),
            (493, "#62271d"),
            (478, "#f9d176"),
            (470, "#204653"),
            (428, "#eaa040"),
            (412, "#912819"),
            (388, "#d77126"),
        ]:
            disk(512, 512, q, c)
        for j in range(96):
            disk(
                512 + 449 * math.cos(j * math.pi / 48),
                512 + 449 * math.sin(j * math.pi / 48),
                9,
                "#fed47b",
            )
        lotus(512, 512, 380, 32)
    else:
        for j in range(2):
            lotus(256 + 512 * j, 512, 245, 12)
        for j in range(2):
            for y, t, c in [
                (0, 39, "#58241b"),
                (39, 24, "#ffca6a"),
                (63, 80, "#962d1c"),
                (143, 18, "#ffd581"),
                (161, 81, "#133836"),
                (242, 11, "#deb667"),
            ]:
                y = y if j == 0 else N - t - y
                dr.rectangle((0, y, N, y + t), fill=c)
            for x in range(32, N, 64):
                disk(x, 102 if j == 0 else N - 102, 21, "#ffe296")
    save(
        i,
        np.array(ImageEnhance.Color(p).enhance(0.63)) * 0.67 + stone[:, :, None] * 0.73,
    )
