"""Offline tests of the director's supervisor (director/agent/server.py): whose files are whose."""
import importlib
import json
import os
import stat
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

AGENT = str(Path(__file__).parents[2] / "director/agent")
sdk = types.ModuleType("claude_agent_sdk")          # not installed here
for name in "AssistantMessage ClaudeAgentOptions ClaudeSDKClient HookMatcher PermissionResultAllow PermissionResultDeny ResultMessage TextBlock ToolUseBlock AgentDefinition StreamEvent SystemMessage ToolResultBlock UserMessage".split():
    setattr(sdk, name, type(name, (), {}))
with patch.dict(sys.modules, {"claude_agent_sdk": sdk}), patch.object(sys, "path", [AGENT, *sys.path]):
    server = importlib.import_module("server")
OLD = "p-0123456789abcdef0123456789abcdef-01234567"


class FolderTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.root / "projects").mkdir()
        workspace = self.root / "workspace"
        workspace.mkdir()
        (workspace / "CLAUDE.md").write_text("rules")
        for name, value in (("ROOT", self.root), ("WORKSPACE", workspace)):
            self.enterContext(patch.object(server, name, value))
        self.enterContext(patch.object(server.Director, "_become_owner"))

    def open(self, id, **meta):
        project = SimpleNamespace(id=id, meta=dict(meta))
        project.set = project.meta.update
        with patch.dict(sys.modules, {"store": SimpleNamespace(Project=lambda _: project)}):
            return server.Director(id)

    def test_the_folder_of_a_new_project_cannot_be_guessed_from_its_id(self):
        d = self.open(OLD)
        self.assertEqual(d.home.parent, self.root / "projects")
        self.assertNotIn(OLD[2:20], d.home.name)
        self.assertEqual(stat.S_IMODE(d.home.stat().st_mode), 0o700)
        self.assertEqual(json.loads((d.home / ".project.json").read_text()), {"id": OLD, "uid": d.uid, "folder": d.home.name})
        self.assertEqual((d.home / "CLAUDE.md").read_text(), "rules")
        self.assertEqual(self.open(OLD, folder=d.home.name).home, d.home)

    def test_an_older_project_moves_with_its_conversation(self):
        old = self.root / "projects" / OLD
        talk = old / ".claude-state/projects" / "".join(c if c.isalnum() else "-" for c in str(old))
        talk.mkdir(parents=True)
        (talk / "s.jsonl").write_text("words")
        (old / "job.json").write_text(json.dumps({"folder": f"{old}/work"}))
        d = self.open(OLD)
        self.assertFalse(old.exists())
        self.assertEqual((d.home / ".claude-state/projects" / "".join(c if c.isalnum() else "-" for c in str(d.home)) / "s.jsonl").read_text(), "words")
        self.assertEqual(json.loads((d.home / "job.json").read_text())["folder"], f"{d.home}/work")


class CostTests(unittest.IsolatedAsyncioTestCase):
    async def total(self, meta, *results):
        project = SimpleNamespace(meta=meta, event=lambda *a, **k: None)
        project.set = lambda **fields: project.meta.update(fields)
        d = server.Director.__new__(server.Director)
        d.project, d.client, d.question, d.nudges, d.busy = project, None, None, 0, True
        for session, total in results:
            message = sdk.ResultMessage()
            message.total_cost_usd, message.is_error, message.session_id = total, False, session
            await d._handle(message)
        return project.meta["cost"]

    async def test_a_conversation_that_goes_on_is_not_counted_twice(self):
        self.assertEqual(await self.total({}, ("a", 1.5), ("a", 2.0)), 2.0)
        self.assertEqual(await self.total({"session": "a", "cost": 4.31}, ("a", 5.2), ("a", 6.05)), 6.05)
        self.assertEqual(await self.total({"session": "a", "cost": 4.31}, ("b", .2), ("b", .5)), 4.81)


if __name__ == "__main__":
    unittest.main()
