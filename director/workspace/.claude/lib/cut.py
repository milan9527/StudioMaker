"""Cuts a film: pictures, dissolves, captions, subtitles, voice, music, ambience. A film's cut is a small file of its own, e.g. film/edit.py:

    from cut import Film
    f = Film(title="...", size=(1920, 1080))
    f.clip("s01", 6.0)                                    # frames fr/s01/0001.jpg ...; until they exist the previews pv/s01_*.jpg stand in
    f.clip("s02", 7.0, dissolve=.5, label="大水法")        # small caption at the top left: what it is, what it is based on
    f.clip("S01b", 3.0, src="S01", start=4.2)             # a later part of fr/S01, e.g. after a cutaway; its voice: at=("S01", 0) goes on under the cutaway if the parts leave out exactly its length
    f.still("plate", "ref/plate.jpg", 5.0, a=(cx, cy, width), b=(cx, cy, width), dissolve=1)      # slow move over a picture, in its own pixels
    f.card("end", 3.0, "重现圆明园", "记住它的样子", dissolve=1)
    f.voice("n01", "snd/n01.wav", "第一句旁白。", at=("s01", .5))        # seconds after the start of a clip; the text becomes subtitles; speaker colour: colour=(r,g,b)
    f.subtitle("台词", ("S01", 1.2), 1.8, colour=(255,230,180))      # words without a recording of their own, e.g. dialogue
    f.big("z01", "子 鼠", "原件现藏 ...")                    # large name in a clip
    f.music("chinese", 0, ("s09", 1.5)); f.music("epic", ("s09", -1), None)          # moods: warm tender romantic playful upbeat tech epic chinese sad tense mysterious calm
    f.ambience("stream", "s02", gain=.5); f.effect("whoosh", ("s02", 0))
    f.go({"s01": "塔从老照片里升起", ...})                   # what one sees in each clip, for the user. python film/edit.py draft: small and fast from drafts (dr/) -> out/draft.mp4;
                                                          # python film/edit.py: full size from fr/ -> out/film.mp4; both write the board (out/board.json, out/board/) that the tool show_board puts on the page
    # f.run("out/film.mp4") only cuts; f.plan() prints times, overlapping lines and missing frames
"""
import glob, hashlib, json, os, subprocess, sys, wave
from multiprocessing import Pool
import imageio_ffmpeg, numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from studiomaker import music, synth
FF, RATE, DRAFT_FPS = imageio_ffmpeg.get_ffmpeg_exe(), 48000, 8
def _font(size, bold=False):
    f = sorted(glob.glob(f"/usr/share/fonts/**/Noto*CJK-{'Bold' if bold else 'Regular'}.ttc", recursive=True), key=lambda p: "Serif" in p) or glob.glob("/usr/share/fonts/**/*CJK*", recursive=True); return ImageFont.truetype(f[0], size, index=2)
def read(path): return np.frombuffer(subprocess.run([FF, "-v", "error", "-i", path, "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32).copy()
def pauses(x, least=.10, level=.012):
    """Silent stretches (start, end) in samples, to cut a recording of a list into its items."""
    e = np.sqrt(np.convolve(x ** 2, np.ones(960) / 960, "same")) < level; d = np.flatnonzero(np.diff(np.r_[0, e.astype(int), 0])); return [(a, b) for a, b in zip(d[::2], d[1::2]) if b - a > least * RATE]
def _split(s):
    out, b = [], ""
    for c in s:
        b += c
        if c in "，。；？！、" and len(b) >= (1 if c in "。？！" else 9): out.append(b); b = ""
    out += [b] if b else []; m = []
    for x in out:
        if m and len(m[-1]) + len(x) < 16 and m[-1][-1] not in "。？！": m[-1] += x
        else: m.append(x)
    return [x.rstrip("，。；、").replace("。", "　").replace("，", "，") for x in m]


class Film:
    def __init__(self, title="", size=(1920, 1080), fps=24, mark="AI 辅助创作", subtitles=True):
        self.title, self.size, self.fps, self.mark, self.subs_on = title, size, fps, mark, subtitles; self.t = 0.; self.C, self.V, self.M, self.A, self.E, self.B, self.S = [], [], [], [], [], {}, []; self._img = {}
    def _add(self, name, seconds, dissolve, kind, **k): a = max(0, self.t - dissolve); self.C.append(dict(name=name, at=a, d=seconds, x=dissolve, kind=kind, **k)); self.t = a + seconds
    def clip(self, name, seconds, dissolve=0., label="", src=None, start=0.): self._add(name, seconds, dissolve, "clip", label=label, src=src or name, start=start)
    def still(self, name, path, seconds, a=None, b=None, dissolve=0., label="", hold=(.8, .4)): self._add(name, seconds, dissolve, "still", path=path, a=a, b=b, label=label, hold=hold)
    def card(self, name, seconds, text, small="", dissolve=0.): self._add(name, seconds, dissolve, "card", text=text, small=small, label="")
    def when(self, at):
        if at is None: return self.t
        if isinstance(at, (int, float)): return float(at)
        return next(c["at"] for c in self.C if c["name"] == at[0]) + at[1]
    def voice(self, id, wav, text="", at=0., colour=(255, 255, 255)): self.V.append(dict(id=id, wav=wav, text=text, at=at, colour=colour))
    def subtitle(self, text, at, seconds, colour=(255, 255, 255)): self.T = getattr(self, "T", []); self.T.append((at, seconds, text, colour))
    def big(self, clip, text, small=""): self.B[clip] = (text, small)
    def music(self, mood, start=0., end=None, gain=1., seed=7): self.M.append((mood, start, end, gain, seed))
    def ambience(self, name, clip, gain=.5): self.A.append((name, clip, gain))
    def effect(self, name, at, gain=1.): self.E.append((name, at, gain))
    # ---- sound
    def _voices(self): return sorted([(self.when(v["at"]), read(v["wav"]) if isinstance(v["wav"], str) else v["wav"], v) for v in self.V], key=lambda q: q[0])
    def _sound(self, VO, path):
        n = int(self.t * RATE); sp = np.zeros(n); mix = np.zeros((n, 2))
        for a, s, _ in VO: i = int(a * RATE); s = s[:max(0, n - i)]; sp[i:i + len(s)] += s
        w = np.hanning(RATE // 2); act = np.convolve(np.clip(np.convolve((abs(sp) > .01).astype(float), np.ones(int(.35 * RATE)) / (.35 * RATE), "same") * 3, 0, 1), w / w.sum(), "same"); duck = 10 ** (-9.5 * act / 20)
        def lay(s, a, gain, fi, fo, power=1.):
            i = max(0, int(a * RATE)); s = np.asarray(s, float); s = np.c_[s, s] if s.ndim == 1 else s; s = s[:max(0, n - i)]; e = np.ones(len(s)); k, q = min(len(s), int(fi * RATE)), min(len(s), int(fo * RATE)); e[:k] *= np.linspace(0, 1, k) if k else 1; e[len(s) - q:] *= np.linspace(1, 0, q) if q else 1; mix[i:i + len(s)] += s * e[:, None] * gain * duck[i:i + len(s), None] ** power
        for mood, a, b, g, seed in self.M: a, b = max(0, self.when(a)), min(self.t, self.when(b)); lay(music.compose(mood, b - a, seed), a, .68 * g, 1.5, 2.5)
        for name, clip, g in self.A: c = next(c for c in self.C if c["name"] == clip); lay(synth.ambience(name, c["d"] + .3, len(clip) + int(c["at"])), c["at"], .55 * g, max(.15, c["x"]), .3, .6)
        for name, at, g in self.E: lay(synth.effect(name), self.when(at), g, 0, .05, .4)
        mix += sp[:, None]; mix *= .93 / max(.93, abs(mix).max()); k = min(n, int(1.2 * RATE)); mix[-k:] *= np.linspace(1, 0, k)[:, None]
        with wave.open(path, "wb") as f: f.setnchannels(2); f.setsampwidth(2); f.setframerate(RATE); f.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())
    # ---- picture
    def _open(self, p):
        if p not in self._img: self._img[p] = Image.open(p).convert("RGB")
        return self._img[p]
    def _pic(self, c, t):
        W, H = self.size
        if c["kind"] == "card": return Image.new("RGB", (W, H), (8, 8, 9))
        if c["kind"] == "still":
            im = self._open(c["path"]); fit = min(im.width, im.height * W / H); a = c["a"] or (im.width / 2, im.height / 2, fit); b = c["b"] or a; u = min(1, max(0, (t - c["hold"][0]) / max(.1, c["d"] - sum(c["hold"])))); u = u ** 3 * (u * (6 * u - 15) + 10); x, y, w = [p + (q - p) * u for p, q in zip(a, b)]; h = w * H / W
            return im.transform((W, H), Image.AFFINE, (w / W, 0, x - w / 2, 0, h / H, y - h / 2), Image.BICUBIC)
        F = sorted(glob.glob(f"fr/{c['src']}/[0-9]*[0-9].jpg")); i = int((t + c["start"]) * self.fps + 1e-4)
        if F: return Image.open(F[min(i, len(F) - 1)]).convert("RGB").resize((W, H))
        F = sorted(glob.glob(f"dr/{c['src']}/[0-9]*[0-9].jpg"))          # a draft: every third frame, small
        if F: return Image.open(F[min(int((t + c["start"]) * DRAFT_FPS + 1e-4), len(F) - 1)]).convert("RGB").resize((W, H))
        P = sorted(glob.glob(f"pv/{c['src']}_*.jpg")); return Image.open(P[min(len(P) - 1, int(t / c["d"] * len(P)))]).convert("RGB").resize((W, H)) if P else Image.new("RGB", (W, H), (45, 45, 60))
    def _text(self, im, xy, s, font, fill=(255, 255, 255), anchor="mm", a=1.):
        l = Image.new("L", im.size, 0); ImageDraw.Draw(l).text(xy, s, font=font, fill=255, anchor=anchor); im.paste((0, 0, 0), (2, 2), l.filter(ImageFilter.GaussianBlur(5)).point(lambda v: int(min(255, v * 1.8) * a * .8))); im.paste(fill, (0, 0), l.point(lambda v: int(v * a)))
    def _frame(self, i):
        t = i / self.fps; W, H = self.size; k = min(W, H) / 1080; L = [c for c in self.C if c["at"] <= t < c["at"] + c["d"]] or [self.C[-1]]; c = L[-1]; im = self._pic(c, t - c["at"])
        if len(L) > 1 and t - c["at"] < c["x"]: w = (t - c["at"]) / c["x"]; im = Image.blend(self._pic(L[-2], t - L[-2]["at"]), im, w * w * (3 - 2 * w))
        if t < .5: im = Image.blend(Image.new("RGB", (W, H)), im, t / .5)
        for q in L:
            u = t - q["at"]
            if q["label"]: a = min(1, (u - .5) / .5, (min(q["d"], 5.4) - .4 - u) / .5); a > 0 and self._text(im, (int(66 * k), int(66 * k)), q["label"], _font(int(30 * k)), (244, 236, 216), "lm", a)
            if q is c and q["name"] in self.B: b, s = self.B[q["name"]]; a = min(1, u / .18); self._text(im, (int(110 * k), H - int(330 * k)), b, _font(int(92 * k), True), (248, 232, 196), "lm", a); s and self._text(im, (int(114 * k), H - int(256 * k)), s, _font(int(28 * k)), (232, 226, 212), "lm", a)
            if q["kind"] == "card": a = min(1, max(0, (u - q["x"]) / .7)); self._text(im, (W // 2, H // 2 - int(40 * k)), q["text"], _font(int(100 * k), True), (240, 226, 194), "mm", a); q["small"] and self._text(im, (W // 2, H // 2 + int(62 * k)), q["small"], _font(int(38 * k)), (205, 196, 178), "mm", a)
        for a, b, s, col in self.S:
            if a <= t < b: self._text(im, (W // 2, H - int(92 * k)), s, _font(int(46 * k), True), col, "mm", min(1, (t - a) / .12))
        if self.mark: self._text(im, (W - int(36 * k), int(38 * k)), self.mark, _font(int(22 * k)), (235, 235, 235), "rm", .55)
        im.save(f"cut/{i:05d}.jpg", quality=94)
    def _subs(self, VO):
        self.S = [(self.when(a), self.when(a) + d, x, c) for a, d, x, c in getattr(self, "T", [])]
        for a, s, v in VO:
            if v["text"] and self.subs_on:
                P = _split(v["text"]); T = sum(len(p) + 1.5 for p in P); u = a
                for p in P: w = len(s) / RATE * (len(p) + 1.5) / T; self.S.append((u, u + w + (.25 if p is P[-1] else 0), p, v["colour"])); u += w
    def plan(self):
        VO = self._voices(); print(f"length {self.t:.1f} s")
        for c in self.C: F = len(glob.glob(f"fr/{c.get('src')}/[0-9]*[0-9].jpg")) - round(c.get("start", 0) * self.fps); print(f"{c['at']:7.2f}-{c['at'] + c['d']:.2f} {c['name']}" + (f"  frames {F}/{round(c['d'] * self.fps)}" if c["kind"] == "clip" else ""))
        for (a, s, v), nxt in zip(VO, VO[1:] + [(self.t, None, dict(id="the end"))]): e = a + len(s) / RATE; print(f"   {a:7.2f}-{e:.2f} {v['id']} {v['text']}" + (f"   << OVERLAPS {nxt[2]['id']}" if e > nxt[0] else ""))
    def run(self, out="out/film.mp4", crf=19):
        self.plan(); VO = self._voices(); self._subs(VO); os.makedirs("cut", exist_ok=True); os.makedirs(os.path.dirname(out) or ".", exist_ok=True); [os.remove(f) for f in glob.glob("cut/*")]; self._sound(VO, "cut/mix.wav"); self._img = {}
        with Pool(max(2, os.cpu_count() - 1)) as p: list(p.imap_unordered(self._frame, range(int(self.t * self.fps)), 16))
        subprocess.run([FF, "-y", "-v", "error", "-framerate", str(self.fps), "-i", "cut/%05d.jpg", "-i", "cut/mix.wav", "-vf", "noise=alls=2:allf=t,scale=out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-color_range", "tv", "-maxrate", "16M", "-bufsize", "32M", "-c:a", "aac", "-b:a", "192k", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-movflags", "+faststart", "-shortest", out], check=True); print("FILM", out, os.path.getsize(out) // 2 ** 20, "MB")
    # ---- the board: the film shot by shot, for the user to change
    def go(self, about, out="out/film.mp4"):
        draft = "draft" in sys.argv
        if draft: self.size, self.fps, out = (self.size[0] // 4 * 2, self.size[1] // 4 * 2), 12, "out/draft.mp4"
        self.run(out, 24 if draft else 19); self.board(about, out, "draft" if draft else "final")
    def _state(self, c):
        """What a clip is made of now: frames of the film, a draft, single pictures, or nothing yet."""
        if c["kind"] != "clip": return "final"
        if len(glob.glob(f"fr/{c['src']}/[0-9]*[0-9].jpg")) >= int((c["d"] + c["start"]) * 24) - 2: return "final"
        return "draft" if glob.glob(f"dr/{c['src']}/*.jpg") else "still" if glob.glob(f"pv/{c['src']}_*.jpg") else "none"
    def board(self, about, film, stage):
        cams = json.load(open("film/cameras.json")) if os.path.exists("film/cameras.json") else {}; VO = self._voices(); os.makedirs("out/board", exist_ok=True); shots = []; [os.remove(f) for f in glob.glob("out/board/*")]
        for n, c in enumerate(self.C):
            nxt = self.C[n + 1]["at"] if n + 1 < len(self.C) else self.t; a, b = c["at"], max(nxt, c["at"] + .2); f = f"out/board/{n:02d}-{c['name']}"
            subprocess.run([FF, "-y", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", film, "-vf", "scale=960:-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", f + ".mp4"], check=True)
            subprocess.run([FF, "-y", "-v", "error", "-ss", f"{a + min((b - a) * .5, max(0, b - a - .1)):.3f}", "-i", film, "-frames:v", "1", "-vf", "scale=480:-2", "-q:v", "4", f + ".jpg"], check=True)
            lines = [dict(id=v["id"], text=v["text"], at=round(t - a, 2), seconds=round(len(s) / RATE, 2)) for t, s, v in VO if a <= t < b] + [dict(id=f"t{k}", text=x, at=round(self.when(t) - a, 2), seconds=d) for k, (t, d, x, _) in enumerate(getattr(self, "T", [])) if a <= self.when(t) < b]
            k = cams.get(c.get("src")) or {}; shots.append(dict(id=c["name"], kind=c["kind"], about=about.get(c["name"], ""), at=round(a, 2), seconds=c["d"], dissolve=c["x"], label=c.get("label", ""), state=self._state(c), lines=lines, video=f + ".mp4", poster=f + ".jpg", **({"look": k["look"]} if isinstance(k.get("look"), str) else {}),
                              **({"camera": k["keys"]} if k.get("keys") and not isinstance(k["keys"][0]["q"], str) else {}), **({"stage": g} if k.get("blend") and os.path.exists(g := f"stages/{os.path.basename(k['blend'])[:-6]}.glb") else {})))
        missing = [s["id"] for s in shots if not s["about"]]; json.dump(dict(title=self.title, stage=stage, seconds=round(self.t, 2), film=film, size=self.size, shots=shots), open("out/board.json", "w"), ensure_ascii=False, indent=1)
        print("BOARD", stage, len(shots), "shots;", ", ".join(f"{s['id']} {s['state']}" for s in shots), "| WITHOUT ABOUT: " + str(missing) if missing else "")


def check(folder="fr"):
    """Finds black frames, jumps and gaps in rendered shots; run it before every final cut."""
    def small(p): im = Image.open(p); im.draft("L", (480, 270)); return np.asarray(im.convert("L").resize((240, 135)), float)
    for d in sorted(glob.glob(folder + "/*/")):
        F = sorted(glob.glob(d + "[0-9]*[0-9].jpg")); X = [small(f) for f in F]
        if len(X) < 3: continue
        b = [x.mean() for x in X]; m = np.array([abs(p - q).mean() for p, q in zip(X, X[1:])]); num = [int(os.path.basename(f)[:-4]) for f in F]; gap = sorted(set(range(1, num[-1] + 1)) - set(num)); jump = [i + 1 for i, v in enumerate(m) if v > 2.2 * np.median(m[max(0, i - 6):i + 7]) + 1]
        print(d, len(X), "frames, brightness %.0f-%.0f" % (min(b), max(b)), "motion %.1f" % np.median(m), "JUMPS at " + str(jump[:8]) if jump else "", "MISSING " + str(gap[:8]) if gap else "", "BLACK" if min(b) < 4 else "")


def sheet(files, out="pv/sheet.jpg", cols=3, width=333):
    """Contact sheet, numbered, for a look at many pictures at once (at most 1000 px wide in total)."""
    I = [Image.open(f).convert("RGB") for f in files]; I = [i.resize((width, round(i.height * width / i.width))) for i in I]; R = [I[k:k + cols] for k in range(0, len(I), cols)]; H = [max(i.height for i in r) for r in R]; S = Image.new("RGB", (cols * width, sum(H))); y = n = 0
    for r, h in zip(R, H):
        for x, i in enumerate(r): S.paste(i, (x * width, y)); ImageDraw.Draw(S).text((x * width + 4, y + 3), f"{n} {os.path.basename(files[n])}", fill=(255, 60, 0)); n += 1
        y += h
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True); S.save(out, quality=74); print(out, S.size)
