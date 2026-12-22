"""Run in the working directory containing walk, ffmpeg, jobs and tour.json."""

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

tour = json.loads(Path("tour.json").read_text())
caves = tour["caves"]
count = len(caves)
batch = 8
seconds = 6
size = (1280, 720)


def encode(start):
    stop = min(start + batch, count) - 1
    dest = Path(f"clips/{start:03}.mp4")
    if not dest.exists():
        tmp = dest.with_suffix(".tmp.mp4")
        subprocess.run(
            [
                "bash",
                "-o",
                "pipefail",
                "-c",
                (
                    f"./walk {start} {stop} | ./ffmpeg -loglevel error -f rawvideo "
                    f"-pixel_format rgb0 -video_size 1280x720 -framerate 18 -i - "
                    f"-c:v libx264 -preset veryfast -crf 19 -threads 2 -pix_fmt yuv420p "
                    f"-g 108 -sc_threshold 0 -y {tmp}"
                ),
            ],
            check=True,
        )
        tmp.replace(dest)
    print(dest, flush=True)
    return dest


def stills():
    sheet = Image.new("RGB", (160 * 10, 90 * ((count + 9) // 10)))
    with subprocess.Popen(
        ["./walk", "0", str(count - 1), ".60"], stdout=subprocess.PIPE
    ) as proc:
        for i in range(count):
            frame = proc.stdout.read(4 * size[0] * size[1])
            shot = Image.frombytes("RGB", size, frame, "raw", "RGBX")
            sheet.paste(
                shot.resize((160, 90), Image.Resampling.LANCZOS),
                (i % 10 * 160, i // 10 * 90),
            )
    sheet.save("sheet.jpg", quality=88)
    frame = subprocess.check_output(["./walk", "5", "5", ".41"])
    Image.frombytes("RGB", size, frame, "raw", "RGBX").save("poster.jpg", quality=96)


if __name__ == "__main__":
    Path("clips").mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:
        parts = list(pool.map(encode, range(0, count, batch)))
    Path("playlist.txt").write_text("".join(f"file '{p}'\n" for p in parts))
    Path("chapters.txt").write_text(
        ";FFMETADATA1\n"
        + "".join(
            f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={i * 6000}\nEND={(i + 1) * 6000}\ntitle={c['n']} 窟\n"
            for i, c in enumerate(caves)
        )
    )
