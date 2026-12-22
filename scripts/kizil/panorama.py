"""Pack six 90-degree cubemap faces into one JPEG per scene."""

import json
import subprocess
from pathlib import Path

from PIL import Image

out = Path("panorama")
out.mkdir(exist_ok=True)
count = len(json.loads(Path("tour.json").read_text())["caves"])
size = 1024
with subprocess.Popen(["./cube", "0", str(count - 1)], stdout=subprocess.PIPE) as proc:
    for i in range(count):
        sheet = Image.new("RGB", (size * 3, size * 2))
        for face in range(6):
            buf = proc.stdout.read(4 * size * size)
            view = Image.frombytes("RGB", (size, size), buf, "raw", "RGBX")
            sheet.paste(view, (face % 3 * size, face // 3 * size))
        sheet.save(out / f"{i}.jpg", quality=92)
    if proc.wait():
        raise RuntimeError("cubemap render failed")
