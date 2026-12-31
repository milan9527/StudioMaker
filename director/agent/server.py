"""The director's runtime: one microVM per project. Keeps an agent session alive, passes messages between it and the user, and picks up where it stopped.

POST /invocations {"op": "start" | "message" | "answer" | "resume" | "stop" | "status", "project": id, ...} returns at once; everything that happens goes to DynamoDB as events.
Projects in mode "free" are led by creator.py and have a live line to the page as well (/ws, live.py).
/ping says HealthyBusy while the agent works, so the session lives; while it waits for the user the session may end, and the next message continues the project from EFS.
"""
import asyncio
import hashlib
import json
import logging
import os
import pwd
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path

from claude_agent_sdk import (AssistantMessage, ClaudeAgentOptions, ClaudeSDKClient, HookMatcher, PermissionResultAllow, PermissionResultDeny, ResultMessage, TextBlock, ToolUseBlock)
from fastapi import FastAPI, WebSocket

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("director")
app = FastAPI()
ROOT, WORKSPACE = Path("/mnt/work"), Path("/app/workspace")
TOOLS = ["Bash", "Read", "Write", "Edit", "Glob", "Grep", "WebFetch", "Skill", "Agent", "Task", "TodoWrite", "TaskCreate", "TaskUpdate", "TaskList", "NotebookEdit",
         *(f"mcp__studio__{t}" for t in ("web_search", "duckduckgo", "commons_images", "archives", "save_reference", "show_user", "save_model", "show_board", "publish"))]          # propose_sources waits for the user: permission()
NUDGE = "继续。片子还没有发布：完成剩下的步骤、检查，然后用 publish 交片。如果有绕不过去的障碍，用 AskUserQuestion 说明。"
MAX_NUDGES = 6
STEP = {"Bash": "description", "Read": "file_path", "Write": "file_path", "Edit": "file_path", "WebFetch": "url", "Skill": "skill", "Agent": "description", "Task": "description"}
_director, _opening = None, asyncio.Lock()


def shrink(path: str) -> str | None:
    """Large pictures are read as a copy of at most 1000 px: they are sent again with every request and would fill it."""
    from PIL import Image, ImageOps
    if not path.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif")) or not os.path.exists(path):
        return None
    im = Image.open(path)
    if max(im.size) <= 1000 and os.path.getsize(path) <= 120_000:
        return None
    out = Path("/tmp/view") / (hashlib.sha256(f"{path}{os.stat(path).st_mtime_ns}".encode()).hexdigest()[:20] + ".jpg")
    if not out.exists():
        out.parent.mkdir(exist_ok=True)
        im = ImageOps.exif_transpose(im).convert("RGBA")
        im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im).convert("RGB")
        im.thumbnail((1000, 1000))
        im.save(out, quality=72)
    return str(out)


class Director:
    def __init__(self, id: str):
        from store import Project
        self.project = Project(id)
        self.uid = 20000 + int(hashlib.sha256(id.encode()).hexdigest(), 16) % 40000
        self._become_owner()
        self.home = self._folder()
        self.busy, self.client, self.loop, self.question, self.nudges = False, None, None, None, 0
        self._prepare()

    def _become_owner(self) -> None:
        """EFS knows no root (infra/lib/director-stack.ts): this process works as the project's own system user from here on. Its real user stays root, so the agent cannot stop it."""
        try:
            pwd.getpwuid(self.uid)
        except KeyError:
            subprocess.run(["useradd", "--no-create-home", "--home-dir", "/nonexistent", "--uid", str(self.uid), "--shell", "/bin/bash", f"p{self.uid}"], check=True)
        os.setgroups([])
        os.setegid(self.uid)
        os.seteuid(self.uid)

    def _folder(self) -> Path:
        """The project's folder on EFS. Its name is a secret of this project: ids stand in the links of published films, and whoever knows the path could read it from a GPU machine.
        Nobody can list the folder above it. Projects from before are moved once."""
        name = self.project.meta.get("folder")
        if name:
            return ROOT / "projects" / name
        name = f"f-{uuid.uuid4().hex}{uuid.uuid4().hex[:8]}"
        old, new = ROOT / "projects" / self.project.id, ROOT / "projects" / name
        if old.is_dir():
            old.rename(new)
            talks = new / ".claude-state/projects"          # Claude Code keeps conversations under the path they were held in
            code = lambda p: re.sub(r"[^A-Za-z0-9]", "-", str(p))
            if (talks / code(old)).is_dir():
                (talks / code(old)).rename(talks / code(new))
            for file in new.rglob("*"):
                if file.suffix in (".json", ".py", ".md", ".txt") and ".claude-state" not in file.parts and file.is_file() and file.stat().st_size < 5_000_000:
                    text = file.read_text(errors="ignore")
                    if str(old) in text:
                        file.write_text(text.replace(str(old), str(new)))
        self.project.set(folder=name)
        return new

    def _prepare(self) -> None:
        self.home.mkdir(mode=0o700, exist_ok=True)
        shutil.copytree(WORKSPACE, self.home, dirs_exist_ok=True)       # skills and tools of the current release
        os.chmod(self.home, 0o700)          # copytree has given it the mode of the workspace
        for name in (".home", ".claude-state", "ref", "work", "out"):
            (self.home / name).mkdir(exist_ok=True)
        (self.home / ".project.json").write_text(json.dumps({"id": self.project.id, "uid": self.uid, "folder": self.home.name}))

    def options(self) -> ClaudeAgentOptions:
        import tools
        meta = self.project.meta
        bench = meta.get("mode") == "model"
        return ClaudeAgentOptions(
            system_prompt={"type": "preset", "preset": "claude_code", "append": (Path(__file__).parent / ("prompt-model.md" if bench else "prompt.md")).read_text().replace("{{MODE}}", meta.get("mode", "video"))
                           .replace("{{AUTO}}", "on" if meta.get("auto") else "off")},
            cwd=str(self.home), user=f"p{self.uid}", model=os.environ["MODEL"], effort=os.environ.get("EFFORT_MODEL", "medium") if bench else os.environ.get("EFFORT", "high"), setting_sources=["project"], skills="all",
            permission_mode="default", allowed_tools=TOOLS, can_use_tool=self.permission, mcp_servers={"studio": tools.server(self.project, self.home)},
            hooks={"PreToolUse": [HookMatcher(matcher="Read", hooks=[self._read])]}, resume=meta.get("session"), max_buffer_size=64 * 1024 * 1024,
            stderr=lambda line: log.info("cli: %s", line[:500]),
            env={"CLAUDE_CODE_USE_BEDROCK": "1", "AWS_REGION": os.environ["AWS_REGION"], "HOME": str(self.home / ".home"), "CLAUDE_CONFIG_DIR": str(self.home / ".claude-state"),
                 "ANTHROPIC_DEFAULT_OPUS_MODEL": os.environ["MODEL"], "ANTHROPIC_DEFAULT_HAIKU_MODEL": os.environ["SMALL_MODEL"], "ANTHROPIC_DEFAULT_SONNET_MODEL": os.environ["SMALL_MODEL"],
                 "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1", "BASH_DEFAULT_TIMEOUT_MS": "600000", "BASH_MAX_TIMEOUT_MS": "7200000", "MCP_TOOL_TIMEOUT": "300000",
                 "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "DISABLE_AUTOUPDATER": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "USER": f"p{self.uid}",
                 "PYTHONPATH": "/app:" + str(self.home / ".claude" / "lib"), "PROJECT": str(self.home), "PATH": f"{self.home}/.claude/bin:/usr/local/bin:/usr/bin:/bin"})

    async def _read(self, data, tool_use_id, context):
        args = data.get("tool_input", {})
        path = os.path.join(data.get("cwd") or str(self.home), args.get("file_path", ""))
        try:
            if not Path(path).resolve().is_relative_to(self.home.resolve()):
                return {}
            small = await asyncio.to_thread(shrink, path)
        except Exception:
            return {}
        if not small:
            return {}
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow", "updatedInput": {**args, "file_path": small},
                                       "additionalContext": f"{path} is shown as a copy of at most 1000 px. For fine detail cut out the region to a new file and read that."}}

    async def permission(self, name, args, context):
        if name.endswith("__propose_sources"):
            return await self._sources(args)
        if name != "AskUserQuestion":
            return PermissionResultAllow(updated_input=args)
        questions = args.get("questions", [])
        if self.project.meta.get("auto"):
            answers = {q["question"]: q["options"][0]["label"] for q in questions}
            self.project.event("ask", questions=questions, auto=True)
            self.project.event("answer", answers=answers, auto=True)
            return PermissionResultAllow(updated_input={"questions": questions, "answers": answers})
        self.project.event("ask", questions=questions)
        reply = await self._reply(questions)
        return PermissionResultAllow(updated_input={"questions": questions, "answers": reply.get("answers") or {}, **({"response": reply["text"]} if reply.get("text") else {})})

    async def _reply(self, questions) -> dict:
        """Wait for the user. The session may end meanwhile; then their answer comes as a message to the next one."""
        self.question = asyncio.get_running_loop().create_future()
        self.project.set(status="asking", questions=questions)
        self.busy = False
        reply = await self.question
        self.question, self.busy = None, True
        self.project.set(status="working", questions=None)
        return reply

    async def _sources(self, args) -> PermissionResultAllow | PermissionResultDeny:
        import tools
        try:
            cards = await asyncio.to_thread(tools.source_cards, self.project, self.home, args)
        except Exception as e:
            return PermissionResultDeny(message=f"The cards could not be shown: {e}")
        auto = bool(self.project.meta.get("auto"))
        self.project.event("sources", auto=auto, **cards)
        if auto:
            self.project.choice = "Automatic mode: use the recommended ones."
        else:
            self.project.choice = (await self._reply(None)).get("text") or "The user accepts the recommended sources."
        return PermissionResultAllow(updated_input=args)

    async def run(self, first: str) -> None:
        self.busy = True
        self.project.set(status="working", heartbeat=time.time())
        beat = asyncio.create_task(self._beat())
        try:
            for attempt in range(4):
                try:
                    async with ClaudeSDKClient(self.options()) as self.client:
                        await self.client.query(first)
                        async for message in self.client.receive_messages():
                            await self._handle(message)
                    break
                except Exception as e:
                    log.exception("agent stopped")
                    if attempt == 3:
                        self.project.event("error", text=f"{type(e).__name__}: {e}"[:600])
                        self.project.set(status="failed")
                        break
                    await asyncio.sleep(10 * (attempt + 1))
                    first = "（刚才的运行中断了，请从停下的地方继续。）" if self.project.meta.get("session") else first
        finally:
            beat.cancel()
            self.client, self.busy = None, False

    async def _beat(self):
        while True:
            await asyncio.sleep(60)
            if self.busy or getattr(self, "tasks", None):
                await asyncio.to_thread(self.project.set, heartbeat=time.time())

    async def _handle(self, message) -> None:
        if isinstance(message, AssistantMessage):
            self.busy = True
            for block in message.content:
                if isinstance(block, TextBlock) and block.text.strip() and not message.parent_tool_use_id:
                    self.project.event("say", text=block.text[:8000])
                elif isinstance(block, ToolUseBlock) and block.name != "AskUserQuestion":
                    detail = str(block.input.get(STEP.get(block.name, ""), "") or block.input.get("query") or block.input.get("name") or "")
                    self.project.event("step", tool=block.name.split("__")[-1], text=detail.replace(str(self.home) + "/", "")[:240], sub=bool(message.parent_tool_use_id))
        self._session(message)
        if isinstance(message, ResultMessage):
            await self._result(message)

    def _session(self, message) -> None:
        session = getattr(message, "session_id", None) or (getattr(message, "data", None) or {}).get("session_id")
        if session and session != self.project.meta.get("session"):
            before = {"cost_before": self.project.meta.get("cost") or 0} if self.project.meta.get("session") else {}          # another conversation counts from zero again
            self.project.set(session=session, **before)

    async def _result(self, message) -> None:
        done = bool(self.project.meta.get("published"))
        cost = round((self.project.meta.get("cost_before") or 0) + (message.total_cost_usd or 0), 2)          # the total of a conversation goes on when it is resumed
        self.project.set(cost=cost)
        if message.is_error:
            self.project.event("error", text=str(message.result)[:600])
        if not done and self.project.meta.get("auto") and self.nudges < MAX_NUDGES:
            self.nudges += 1
            await asyncio.sleep(20 if message.is_error else 1)
            await self.client.query(NUDGE)
            return
        self.busy = False
        self.project.set(status="done" if done else "waiting")
        if done:
            await asyncio.to_thread(subprocess.run, ["gpu", "down", "--all"], cwd=self.home, env={**os.environ, "PROJECT": str(self.home), "PATH": f"{self.home}/.claude/bin:/usr/local/bin:/usr/bin:/bin"}, capture_output=True)

    async def stop(self) -> None:
        if self.client:
            await self.client.interrupt()
            self.busy = False
            self.project.set(status="waiting")

    async def send(self, text: str) -> None:
        self.nudges = 0
        if self.question and not self.question.done():
            self.question.set_result({"text": text})
        elif self.client:
            self.busy = True
            self.project.set(status="working")
            await self.client.query(text)
        else:
            self.loop = asyncio.create_task(self.run(text))


@app.get("/ping")
async def ping():
    return {"status": "HealthyBusy" if _director and (_director.busy or getattr(_director, "tasks", None)) else "Healthy"}


async def open_director(id: str):
    """The one director of this session. Requests that arrive together during the start must share it."""
    global _director
    if not id.startswith("p-") or not id.replace("-", "").isalnum():
        return None
    async with _opening:
        if _director is None:
            from store import Project
            free = (await asyncio.to_thread(Project, id)).meta.get("mode") == "free"
            from creator import Creator
            _director = await asyncio.to_thread(Creator if free else Director, id)
            if free:
                from live import Line
                _director.line = Line(_director)
    return _director if _director.project.id == id else None


@app.websocket("/ws")
async def live(socket: WebSocket):
    """The page's live line. Who may open it is decided by the API, which signs the address for one session."""
    await socket.accept()
    d = await open_director(socket.headers.get("x-amzn-bedrock-agentcore-runtime-session-id") or os.environ.get("LOCAL_PROJECT", ""))
    if d is None or not getattr(d, "line", None):
        return await socket.close(1008)
    await d.line.serve(socket)


@app.post("/invocations")
async def invoke(request: dict):
    op, d = request.get("op"), await open_director(str(request.get("project") or ""))
    if d is None:
        return {"error": "no such project in this session"}
    if hasattr(d, "refresh") and request.get("refresh"):
        await d.refresh()
    if op == "start":
        if not d.client and not d.loop:
            d.loop = asyncio.create_task(d.run(request["text"]))
    elif op == "message":
        await d.send(request["text"])
    elif op == "answer":
        if d.question and not d.question.done():
            d.question.set_result({"answers": request.get("answers"), "text": request.get("text")})
        else:           # the session had ended while the user was thinking
            d.project.set(questions=None)
            await d.send("用户对你刚才问题的回答：" + json.dumps(request.get("answers") or request.get("text"), ensure_ascii=False))
    elif op == "resume":
        if not d.client and (d.loop is None or d.loop.done()):
            d.loop = asyncio.create_task(d.run("（运行环境重启过，文件都还在。请从停下的地方继续。GPU 会话已经结束，需要时重新启动。）"))
    elif op == "stop":
        await d.stop()
    return {"busy": d.busy, "status": d.project.meta.get("status")}
