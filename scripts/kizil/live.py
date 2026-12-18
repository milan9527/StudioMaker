"""Encode relief masks and surface textures, gzip the WebGL meshes in place."""
import gzip
import shutil
from pathlib import Path

from PIL import Image

Path("surfaces").mkdir(exist_ok=True)
for path in Path("textures").iterdir():
    if path.name.isdigit():
        high_res = path.with_suffix(".webp")
        if high_res.exists():
            shutil.copyfile(high_res, Path("surfaces") / high_res.name)
            continue
        image = Image.frombytes("RGB", (1024, 1024), path.read_bytes())
        mask = path.with_suffix(".alpha")
        if mask.exists():
            image.putalpha(Image.frombytes("L", image.size, mask.read_bytes()))
        image.save(f"surfaces/{path.name}.webp", quality=92, method=5)
for i in range(348):
    path = Path(f"mesh/{i}.bin")
    data = path.read_bytes()
    if not data.startswith(b"\x1f\x8b"):
        path.write_bytes(gzip.compress(data, compresslevel=5, mtime=0))
