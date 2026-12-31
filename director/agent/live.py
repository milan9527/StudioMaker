"""The live line to the page: a WebSocket of the session (/ws on AgentCore Runtime). Down: words while they are written, steps, finished events, new files with a small picture.
Up: requests about files and "stop". Everything that must last is an event in DynamoDB; this line may break at any time and the page asks the API again."""
import asyncio
import base64
import io
import json
import os
import subprocess
import time
from pathlib import Path

PICTURES, FILMS, SOUNDS, TEXTS, MODELS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}, {".mp4", ".webm", ".mov"}, {".wav", ".mp3", ".m4a"}, {".md", ".txt", ".json", ".py", ".sh", ".csv", ".srt", ".html"}, {".glb"}
HIDDEN = {"node_modules", "__pycache__", "tools", "user"}
FRAME = 60_000          # AgentCore closes the line for frames above 64 KB


def kind(path: Path) -> str | None:
    s = path.suffix.lower()
    return next((k for k, group in (("picture", PICTURES), ("film", FILMS), ("sound", SOUNDS), ("model", MODELS), ("text", TEXTS)) if s in group), None)


def small(path: Path, side: int = 420) -> str | None:
    """A picture of the file as data URL below 25 KB."""
    from PIL import Image
    try:
        if path.suffix.lower() in FILMS:
            import imageio_ffmpeg
            raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-ss", "0.5", "-i", str(path), "-frames:v", "1", "-vf", f"scale={side}:-2", "-f", "image2pipe", "-c:v", "mjpeg", "-"], capture_output=True, timeout=30).stdout
            if not raw:
                return None
            im = Image.open(io.BytesIO(raw))
        else:
            im = Image.open(path)
            im.draft("RGB", (side * 2, side * 2))
        im = im.convert("RGB")
        im.thumbnail((side, side))
        for quality in (72, 50, 30):
            out = io.BytesIO()
            im.save(out, "JPEG", quality=quality)
            if out.tell() < 25_000:
                break
        return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
    except Exception:          # half written, or not a picture after all
        return None


class Watcher:
    """Sees what appears in the project's folder. Frames of a shot are counted, not listed: there are thousands."""

    def __init__(self, home: Path):
        self.home, self.seen, self.frames, self.started = home, {}, {}, False

    def _walk(self, folder: Path, depth: int = 0):
        try:
            entries = list(os.scandir(folder))
        except OSError:
            return
        for e in entries:
            if e.name.startswith(".") or e.name in HIDDEN:
                continue
            if e.is_dir(follow_symlinks=False):
                if folder == self.home and e.name in ("fr", "dr"):
                    yield from self._shots(Path(e.path))
                elif depth < 4:
                    yield from self._walk(Path(e.path), depth + 1)
            elif kind(Path(e.name)):
                yield Path(e.path), e

    def _shots(self, folder: Path):
        for shot in os.scandir(folder):
            if shot.is_dir():
                names = [n for n in os.listdir(shot.path) if n.endswith((".jpg", ".png")) and ".tmp" not in n]
                if names:
                    self.frames[f"{folder.name}/{shot.name}"] = (len(names), str(Path(shot.path) / max(names)))
        return iter(())

    def look(self) -> list[dict]:
        """New and changed files since the last look, the newest last; the first look returns only the latest ones."""
        found, counts = [], dict(self.frames)
        for path, entry in self._walk(self.home):
            try:
                st = entry.stat()
            except OSError:
                continue
            if self.seen.get(str(path)) != st.st_mtime_ns and time.time() - st.st_mtime > .7:          # not in the middle of writing
                self.seen[str(path)] = st.st_mtime_ns
                found.append((st.st_mtime, path, st.st_size))
            if len(self.seen) > 6000:
                break
        found.sort(key=lambda f: f[0])
        first, self.started = not self.started, True
        read = lambda p: p.suffix == ".md" and p.relative_to(self.home).parts[0] in ("team", "out")          # texts that are results
        shown = [f for f in found if kind(f[1]) != "text" or read(f[1])][-(24 if first else 12):]
        out = [{"t": "file", "path": str(p.relative_to(self.home)), "kind": kind(p), "size": size, "at": at, "small": small(p) if kind(p) in ("picture", "film") else None} for at, p, size in shown]
        for shot, (count, newest) in self.frames.items():
            if counts.get(shot, (0,))[0] != count and not first:
                out.append({"t": "frames", "shot": shot, "count": count, "small": small(Path(newest), 320)})
        return out

    def listing(self) -> list[dict]:
        files = []
        for path, entry in self._walk(self.home):
            try:
                st = entry.stat()
            except OSError:
                continue
            files.append({"path": str(path.relative_to(self.home)), "kind": kind(path), "size": st.st_size, "at": round(st.st_mtime)})
            if len(files) >= 3000:
                break
        return sorted(files, key=lambda f: -f["at"])


class Line:
    """All open pages of one project."""

    def __init__(self, creator):
        self.creator, self.pages, self.loop, self.watcher, self.task, self.links = creator, set(), asyncio.get_running_loop(), Watcher(creator.home), None, {}
        self.writing = {}          # words being written now, by speaker: a page that comes late gets them too
        creator.project.listeners.append(lambda what, data: self.loop.call_soon_threadsafe(self._changed, what, data))

    def _changed(self, what: str, data: dict) -> None:
        if what == "event" and data["kind"] == "say":
            self.writing.pop(data.get("by") or "", None)
        if data:
            self.send({"t": what, "e" if what == "event" else "d": data})

    def send(self, message: dict) -> None:
        text = json.dumps(message, ensure_ascii=False, default=float)
        if len(text.encode()) > FRAME:          # a long event: the page fetches it from the API
            text = json.dumps({"t": "fetch"})
        for page in list(self.pages):
            if page.qsize() > 1500:
                self.pages.discard(page)
            else:
                page.put_nowait(text)

    def words(self, by: str, text: str) -> None:
        self.writing[by] = self.writing.get(by, "") + text
        self.send({"t": "words", "by": by, "text": text})

    async def _watch(self) -> None:
        active = time.time()
        while self.pages:
            try:
                for f in await asyncio.to_thread(self.watcher.look):
                    self.send(f)
            except Exception as e:
                print("watch", repr(e)[:200], flush=True)
            if self.creator.busy or self.creator.tasks:
                active = time.time()
            await asyncio.sleep(2.5 if time.time() - active < 40 else 12)
        self.task, self.watcher = None, Watcher(self.creator.home)

    async def serve(self, socket) -> None:
        page = asyncio.Queue()
        c = self.creator
        page.put_nowait(json.dumps({"t": "hello", "busy": c.busy, "tasks": c.tasks, "todo": c.todo_list(), "writing": self.writing}, ensure_ascii=False))
        self.pages.add(page)
        if not self.task:
            self.task = asyncio.create_task(self._watch())

        async def down():
            while page in self.pages:
                await socket.send_text(await page.get())
        sender = asyncio.create_task(down())
        try:
            async for text in socket.iter_text():
                try:
                    answer = await self.asked(json.loads(text))
                except Exception as e:
                    answer = {"t": "problem", "text": str(e)[:300]}
                if answer:
                    page.put_nowait(json.dumps(answer, ensure_ascii=False))
        finally:
            self.pages.discard(page)
            sender.cancel()

    async def asked(self, m: dict) -> dict | None:
        op = m.get("op")
        if op == "files":
            files = await asyncio.to_thread(self.watcher.listing)
            for i in range(0, max(len(files), 1), 250):
                self.send({"t": "files", "first": i == 0, "files": files[i:i + 250]})
        elif op == "open":
            return {"t": "opened", "id": m.get("id"), **await self.open(str(m["path"]))}
        elif op == "stop":
            await self.creator.stop()
        elif op == "ping":
            return {"t": "pong"}

    async def open(self, path: str) -> dict:
        """The full file for the page."""
        import tools
        inside, upload = tools.desk(self.creator.project, self.creator.home)
        f = inside(path)
        what = kind(f)
        if any(part.startswith(".") for part in Path(path).parts) or not what:
            raise ValueError("这个文件不能打开")
        if what == "text":
            return {"path": path, "kind": what, "text": f.read_text(errors="replace")[:14_000]}
        key = f"{path}:{f.stat().st_mtime_ns}"
        if key not in self.links:
            self.links[key] = await asyncio.to_thread(upload, f, "view")
        return {"path": path, "kind": what, "link": self.links[key], "size": f.stat().st_size}
