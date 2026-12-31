"""Offline tests of the free creation agent (director/agent/creator.py, live.py): what the user sees of its work, talking while something runs, team and toolbox."""
import asyncio
import importlib
import json
import os
import sys
import tarfile
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

AGENT = str(Path(__file__).parents[2] / "director/agent")
sdk = types.ModuleType("claude_agent_sdk")


def shape(name, *fields):
    def __init__(self, *a, **k):
        for f in fields:
            setattr(self, f, None)
        for f, v in {**dict(zip(fields, a)), **k}.items():
            setattr(self, f, v)
    return type(name, (), {"__init__": __init__})


for name, fields in {"AssistantMessage": "content parent_tool_use_id", "UserMessage": "content parent_tool_use_id", "SystemMessage": "subtype data", "StreamEvent": "event parent_tool_use_id", "ResultMessage": "is_error result total_cost_usd subtype terminal_reason",
                     "TextBlock": "text", "ToolUseBlock": "id name input", "ToolResultBlock": "tool_use_id content is_error", "AgentDefinition": "description prompt model", "ClaudeAgentOptions": "", "ClaudeSDKClient": "", "HookMatcher": "", "PermissionResultAllow": "", "PermissionResultDeny": ""}.items():
    setattr(sdk, name, shape(name, *fields.split()))
with patch.dict(sys.modules, {"claude_agent_sdk": sdk}), patch.object(sys, "path", [AGENT, *sys.path]):
    for name in ("server", "live", "creator"):
        sys.modules.pop(name, None)
    creator = importlib.import_module("creator")
    live, server = sys.modules["live"], sys.modules["server"]
    for name in ("server", "live", "creator"):
        sys.modules.pop(name, None)
ID = "p-0123456789abcdef0123456789abcdef-01234567"


class Project:
    def __init__(self, meta, kit=()):
        self.id, self.meta, self.items, self.listeners, self.events = ID, {"mode": "free", **meta}, list(kit), [], []

    def set(self, **k):
        self.meta.update(k)

    def kit(self):
        return self.items

    def event(self, kind, **data):
        self.events.append({"n": len(self.events) + 1, "kind": kind, **data})
        return len(self.events)

    def amend(self, n, **data):
        self.events[n - 1].update(data)


class CreatorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.root / "projects").mkdir()
        roles = self.root / "workspace/.claude/skills/team/agents"
        roles.mkdir(parents=True)
        for n in ("writer", "reviewer"):
            (roles / f"{n}.md").write_text(f"---\nname: {n}\ntitle: {n.title()}\ndescription: does it\n---\nYou are the {n}.")
        for name, value in (("ROOT", self.root), ("WORKSPACE", self.root / "workspace")):
            self.enterContext(patch.object(server, name, value))
        self.enterContext(patch.object(server.Director, "_become_owner"))
        self.enterContext(patch.dict(os.environ, {"MEDIA_BUCKET": "b"}))

    def open(self, kit=(), **meta):
        self.project = Project(meta, kit)
        with patch.dict(sys.modules, {"store": SimpleNamespace(Project=lambda _: self.project)}):
            c = creator.Creator(ID)
        c.client = SimpleNamespace(query=AsyncMock(), interrupt=AsyncMock(), stop_task=AsyncMock())
        return c

    async def use(self, c, id, name, args, by=None):
        await c._handle(sdk.AssistantMessage([sdk.ToolUseBlock(id, name, args)], by))

    async def test_a_step_shows_what_was_done_and_what_came_of_it_but_not_the_secret_folder(self):
        c = self.open()
        await self.use(c, "1", "Bash", {"command": f"cd {c.home}; ls {c.home}/pv", "description": "看看"})
        await c._handle(sdk.UserMessage([sdk.ToolResultBlock("1", [{"type": "text", "text": f"{c.home}/pv/a.jpg"}], False)]))
        e = self.project.events[0]
        self.assertEqual((e["tool"], e["text"], e["detail"], e["out"], e["ok"]), ("Bash", "看看", "cd .; ls pv", "pv/a.jpg", True))
        self.assertNotIn(c.home.name, json.dumps(self.project.events))

    async def test_the_user_can_talk_while_something_runs_and_the_session_stays_alive(self):
        c = self.open()
        c.busy = True
        await self.use(c, "1", "Bash", {"command": "render", "description": "渲染", "run_in_background": True})
        await c._handle(sdk.UserMessage([sdk.ToolResultBlock("1", "running in background", False)]))
        self.assertNotIn("seconds", self.project.events[0])          # it still runs
        await c._handle(sdk.SystemMessage("background_tasks_changed", {"tasks": [{"task_id": "b1", "description": "渲染"}]}))
        await c._handle(sdk.ResultMessage(is_error=False, total_cost_usd=1))
        self.assertEqual((c.busy, self.project.meta["status"], [t["text"] for t in c.tasks]), (False, "working", ["渲染"]))
        await c.send("还要多久？")
        c.client.query.assert_awaited_with("还要多久？")
        await c.send("算了")          # while it answers
        self.assertTrue(c.client.query.await_args.args[0].endswith("\n算了"))
        await c._handle(sdk.SystemMessage("task_notification", {"tool_use_id": "1", "status": "completed"}))
        await c._handle(sdk.SystemMessage("background_tasks_changed", {"tasks": []}))
        self.assertTrue(self.project.events[0]["ok"])
        await c._handle(sdk.ResultMessage(is_error=False, total_cost_usd=2))
        self.assertEqual(self.project.meta["status"], "waiting")

    async def test_stop_ends_the_turn_or_else_the_work_in_the_background(self):
        c = self.open()
        c.busy = True
        await c.stop()
        c.client.interrupt.assert_awaited()
        await c._handle(sdk.ResultMessage(is_error=True, total_cost_usd=0))
        self.assertEqual([e["kind"] for e in self.project.events], ["note"])          # no alarm about what the user wanted
        c.tasks = [{"id": "b1", "text": "x"}]
        await c.stop()
        c.client.stop_task.assert_awaited_with("b1")

    async def test_only_the_chosen_roles_of_the_chosen_flow_work_and_speak_under_their_names(self):
        self.assertEqual(self.open().roles, {})
        c = self.open(flow={"name": "team", "title": "Team"}, team=["writer"])
        self.assertEqual({n: r.prompt for n, r in c.roles.items()}, {"writer": f"You are the writer.\n\n{creator.COMMON}"})
        await self.use(c, "9", "Agent", {"subagent_type": "writer", "description": "剧本", "prompt": "write"})
        await c._handle(sdk.AssistantMessage([sdk.TextBlock("done")], "9"))
        self.assertEqual([(e["kind"], e.get("title"), e.get("by")) for e in self.project.events], [("role", "Writer", None), ("say", None, "Writer")])

    async def test_the_plan_follows_the_task_list(self):
        c = self.open()
        await self.use(c, "1", "TaskCreate", {"subject": "写剧本"})
        await c._handle(sdk.UserMessage([sdk.ToolResultBlock("1", "Task #4 created successfully: 写剧本", False)]))
        await self.use(c, "2", "TaskUpdate", {"taskId": "4", "status": "in_progress"})
        self.assertEqual(self.project.meta["todo"], [{"text": "写剧本", "status": "in_progress"}])
        self.assertEqual(self.project.events, [])

    async def test_the_toolbox_is_unpacked_once_and_nothing_leaves_its_folder(self):
        pack = self.root / "p.tgz"
        with tarfile.open(pack, "w:gz") as t:
            t.add(self.root / "workspace/.claude/skills/team/agents/writer.md", "SKILL.md")
        got = []
        s3 = SimpleNamespace(download_file=lambda b, k, to: (got.append(k), Path(to).write_bytes(pack.read_bytes())))
        with patch.object(creator.boto3, "client", lambda _: s3):
            kit = [{"type": "skill", "name": "rain", "title": "Rain", "pack": "k1"}, {"type": "skill", "name": "../x", "title": "X", "pack": "k2"}, {"type": "tool", "name": "music", "title": "Music", "url": "https://m/", "headers": {"A": "b"}}]
            c = self.open(kit)
            self.assertFalse(c._unpack())
        self.assertEqual(got, ["k1"])
        self.assertTrue((c.home / ".claude/skills/rain/SKILL.md").is_file())
        self.assertEqual(c.mcp, {"music": {"type": "http", "url": "https://m/", "headers": {"A": "b"}}})

    async def test_what_is_switched_off_is_gone_and_comes_back(self):
        own = self.root / "workspace/.claude"
        (own / "bin").mkdir()
        for f in ("bin/say", "bin/gpu", "skills/rain/SKILL.md"):
            (own / f).parent.mkdir(exist_ok=True)
            (own / f).write_text("x")
        c = self.open(flow={"name": "team", "title": "Team"}, off={"skills": ["rain", "team"], "tools": ["voice", "search", "nonsense"]})
        there = lambda f: (c.home / ".claude" / f).exists()
        self.assertEqual([there(f) for f in ("bin/say", "bin/gpu", "skills/rain", "skills/team")], [False, True, False, True])          # the chosen flow stays
        self.assertEqual(c.off, {"skills": ["rain"], "tools": ["search", "voice"]})
        self.project.meta["off"] = {"skills": [], "tools": ["search"]}
        self.assertTrue(c._unpack())          # the conversation has to be opened again
        self.assertEqual([there(f) for f in ("bin/say", "skills/rain")], [True, True])
        self.assertFalse(c._unpack())

    async def test_a_skill_taken_out_of_a_project_leaves_its_folder(self):
        c = self.open()
        for f in (".kit/rain", ".claude/skills/rain/SKILL.md", ".claude/skills/made-here/SKILL.md"):
            (c.home / f).parent.mkdir(parents=True, exist_ok=True)
            (c.home / f).write_text("x")
        c._unpack()
        self.assertEqual([(c.home / ".claude/skills" / n).exists() for n in ("rain", "made-here")], [False, True])

    def test_new_files_are_seen_and_frames_only_counted(self):
        c = self.open()
        w = live.Watcher(c.home)
        w.look()
        for f in ("pv/a.txt", "pv/b.wav", ".secret/k.wav", "fr/s01/0001.jpg", "fr/s01/0002.jpg"):
            (c.home / f).parent.mkdir(parents=True, exist_ok=True)
            (c.home / f).write_text("x")
            os.utime(c.home / f, (1, 1))
        seen = w.look()
        self.assertEqual([(m["t"], m.get("path") or m.get("shot"), m.get("count")) for m in seen], [("file", "pv/b.wav", None), ("frames", "fr/s01", 2)])
        self.assertEqual(w.look(), [])

    async def test_a_file_outside_the_project_or_hidden_is_not_opened(self):
        c = self.open()
        (c.home / ".project.json").write_text("{}")
        (c.home / "a.md").write_text("words")
        line = live.Line(c)

        def inside(path):
            p = (c.home / path).resolve()
            if not p.is_relative_to(c.home.resolve()) or not p.is_file():
                raise ValueError("no")
            return p
        with patch.dict(sys.modules, {"tools": SimpleNamespace(desk=lambda *_: (inside, None))}):
            self.assertEqual((await line.open("a.md"))["text"], "words")
            for path in (".project.json", "../../workspace/x.md", "/etc/hosts"):
                with self.assertRaises(ValueError):
                    await line.open(path)


if __name__ == "__main__":
    unittest.main()
