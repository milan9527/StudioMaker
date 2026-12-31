"""filmcheck.py: technical faults of a finished film. python filmcheck.py film.mp4 [cuts.json] [sheet.jpg]

cuts.json: list of the times of the cuts in seconds (a change there is wanted). sheet.jpg: one picture a second on one page.
Black, frozen and odd pictures (one that is unlike both neighbours while these are alike), jumps outside the cuts, loudness, clipping, long silence."""
import json, subprocess, sys, numpy as np
from PIL import Image
import imageio_ffmpeg
FF = imageio_ffmpeg.get_ffmpeg_exe()

def pictures(f, w=320, h=180):
    p = subprocess.Popen([FF, "-v", "error", "-i", f, "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE); o = []
    while len(b := p.stdout.read(w * h * 3)) == w * h * 3: o.append(np.frombuffer(b, np.uint8).reshape(h, w, 3))
    return np.array(o)

def check(f, cuts=(), sheet=None):
    r = imageio_ffmpeg.read_frames(f); meta = next(r); r.close(); fps = meta["fps"]; P = pictures(f); G = P.mean(3); n = len(G); bad = []; near = lambda i: any(abs(i / fps - c) < 1.6 / fps for c in cuts)
    d = np.abs(np.diff(G, axis=0)).mean((1, 2)); lum = G.mean((1, 2)); runs = lambda m: [(a, b) for a, b in zip(*[np.flatnonzero(np.diff(np.r_[0, m.astype(int), 0]) == s) for s in (1, -1)])]
    for a, b in runs(lum < 4):
        if .3 < a / fps and b < n - fps: bad.append(f"black {a / fps:.2f}-{b / fps:.2f} s")
    for a, b in runs(d < .02):
        if (b - a) / fps > .4 and lum[a] > 6: bad.append(f"frozen {a / fps:.2f}-{b / fps:.2f} s")
    odd = np.abs(G[1:-1] - (G[2:] + G[:-2]) / 2).mean((1, 2)); calm = np.abs(G[2:] - G[:-2]).mean((1, 2))
    for a, b in runs((odd > 2.5) & (odd > 1.6 * calm)):          # a long row of them is something that swings: waves, flames
        if b - a <= 2: bad.append(f"odd picture {a + 1} at {(a + 1) / fps:.2f} s ({odd[a:b].max():.1f})")
    med = np.array([np.median(d[max(0, i - 12):i + 13]) for i in range(len(d))])
    for i in np.flatnonzero((d > 9) & (d > 6 * med)):
        if not near(i + 1): bad.append(f"jump at {(i + 1) / fps:.2f} s ({d[i]:.0f}); a cut?")
    w = np.frombuffer(subprocess.run([FF, "-v", "error", "-i", f, "-f", "s16le", "-ac", "1", "-ar", "48000", "-"], capture_output=True).stdout, np.int16) / 32768
    if not len(w): bad.append("no sound")
    else:
        s = np.array([20 * np.log10(max(np.sqrt((w[i:i + 24000]**2).mean()), 1e-6)) for i in range(0, len(w) - 1, 24000)])
        if (np.abs(w) > .995).sum() > 40: bad.append(f"clipped samples {(np.abs(w) > .995).sum()}")
        for a, b in runs(s < -60):
            if (b - a) / 2 > 1.5: bad.append(f"silence {a / 2:.1f}-{b / 2:.1f} s")
        if abs(len(w) / 48000 - n / fps) > .3: bad.append(f"sound {len(w) / 48000:.2f} s, pictures {n / fps:.2f} s")
        print("loudness by second, dB:", *[int(x) for x in s[::2]])
    if sheet:
        k = [P[min(int(i * fps + fps / 2), n - 1)] for i in range(int(n / fps))]; c = 6; o = np.zeros((-(-len(k) // c) * 180, c * 320, 3), np.uint8)
        for i, x in enumerate(k): o[i // c * 180:i // c * 180 + 180, i % c * 320:i % c * 320 + 320] = x
        im = Image.fromarray(o); im.thumbnail((1600, 1600)); im.save(sheet, quality=86)
    print(f"{f}: {n / fps:.2f} s, {meta['size'][0]}x{meta['size'][1]}, {fps} pictures a second"); print("\n".join(bad) if bad else "no technical faults; now look at it yourself (skill film-check)"); return bad

if __name__ == "__main__":
    a = sys.argv[1:]; check(a[0], json.load(open(a[1])) if len(a) > 1 and a[1].endswith(".json") else (), next((x for x in a[1:] if x.endswith((".jpg", ".png"))), None))
