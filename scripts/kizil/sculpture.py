"""Prepare textured reliefs from CC0 Cleveland Museum of Art photographs."""

import hashlib
from pathlib import Path
from urllib.request import urlretrieve

import numpy as np
import onnxruntime as ort
from figures import references
from PIL import Image
from scipy import ndimage as ndi


def cached(path, url, sha=None):
    path = Path(path)
    if not path.exists():
        tmp = path.with_suffix(".partial")
        urlretrieve(url, tmp)
        tmp.replace(path)
    if sha and hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise ValueError(f"Invalid model digest for {path}")
    return str(path)


def infer(model, image, size, mean, std):
    rgb = np.asarray(image.resize(size, Image.Resampling.LANCZOS)) / 255
    x = ((rgb - mean) / std).transpose(2, 0, 1)[None].astype("float32")
    pred = model.run(None, {model.get_inputs()[0].name: x})[0].squeeze()
    return np.asarray(
        Image.fromarray(pred).resize(image.size, Image.Resampling.BICUBIC)
    )


segment = ort.InferenceSession(
    cached(
        "mask.onnx",
        "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx",
        "60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a",
    )
)
depth = ort.InferenceSession(
    cached(
        "depth.onnx",
        "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx",
        "afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c",
    )
)

for i, accession in references.items():
    image = Image.open(
        cached(
            f"{accession}.jpg",
            f"https://openaccess-cdn.clevelandart.org/{accession}/{accession}_print.jpg",
        )
    ).convert("RGB")
    image.thumbnail((1600, 1800))
    cache = Path(f"{accession}.npz")
    if not cache.exists():
        matte = infer(segment, image, (1024, 1024), 0.5, 1)
        z = infer(
            depth,
            image,
            (14 * round(42 * image.width / image.height), 588),
            [0.485, 0.456, 0.406],
            [0.229, 0.224, 0.225],
        )
        np.savez(cache, matte=matte, z=z)
    data = np.load(cache)
    matte, z = data["matte"], data["z"]
    m = matte > 0.65
    components, _ = ndi.label(m)
    m = components == (1 + np.argmax(np.bincount(components.ravel())[1:]))
    crop = ndi.find_objects(m, 1)[0]
    silhouette = m[crop]
    H, W = silhouette.shape
    # Pull colours and depths in from the stone to avoid studio background halos.
    dist = ndi.distance_transform_edt(m)[crop]
    nearest = tuple(
        ndi.distance_transform_edt(
            dist < 4, return_distances=False, return_indices=True
        )
    )
    gray = np.array(image.convert("L"), dtype=float)[crop][nearest]
    lo, hi = np.percentile(gray[silhouette], [1, 99.7])
    gray = (gray - lo) / (hi - lo)
    gray += 0.35 * (gray - ndi.gaussian_filter(gray, 2))
    gold = (gray[..., None] * [210, 178, 136] + [39, 28, 20]).clip(0, 255)
    folder = Path("textures")
    original = Image.fromarray(gold.astype("uint8"))
    rgb = original.resize((1024, 1024), 1)
    original.putalpha(Image.fromarray(silhouette.astype("uint8") * 255))
    original.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
    original.save(folder / f"{i}.webp", quality=94)
    (folder / str(i)).write_bytes(rgb.tobytes())
    alpha = Image.fromarray(silhouette.astype("uint8") * 255).resize((1024, 1024), 1)
    (folder / f"{i}.alpha").write_bytes(alpha.tobytes())

    depth_map = z[crop][nearest]
    lo, hi = np.percentile(depth_map[silhouette], [3, 97])
    volume = np.clip((depth_map - lo) / (hi - lo), 0, 1)
    volume = 0.62 * volume + 0.38 * np.sqrt(np.clip(dist / (W * 0.19), 0, 1))
    fine = (193, 273)
    grid = np.array(Image.fromarray(volume.astype("f")).resize(fine, 3))
    outside = np.array(alpha.resize(fine, 2)) < 128
    grid[ndi.binary_erosion(outside, iterations=2)] = -1
    with open(folder / f"{i}.mesh", "wb") as f:
        np.array([W / H], dtype="<f4").tofile(f)
        grid.astype("<f4").tofile(f)
