"""Offline tests of what the director's own tools do before something is shown (director/agent/tools.py, archives.py)."""
import importlib
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

AGENT = str(Path(__file__).parents[2] / "director/agent")
sdk = types.ModuleType("claude_agent_sdk")          # not installed here; the decorators only have to exist
sdk.tool, sdk.create_sdk_mcp_server = (lambda *a: lambda f: f), (lambda name, tools: tools)
with patch.dict(os.environ, {"MEDIA_BUCKET": "b", "AWS_DEFAULT_REGION": "us-east-1"}), patch.dict(sys.modules, {"claude_agent_sdk": sdk}), patch.object(sys, "path", [AGENT, *sys.path]):
    archives, tools = importlib.import_module("archives"), importlib.import_module("tools")


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.home / "ref").mkdir()
        (self.home / "ref/a.jpg").write_bytes(b"x")
        self.sent = []
        self.enterContext(patch.object(tools, "_s3", SimpleNamespace(upload_file=lambda path, bucket, key, ExtraArgs: self.sent.append(key))))

    def cards(self, *sources):
        base = {"id": "S1", "kind": "picture", "title": "老照片", "origin": "1933", "finding": "全塔正面", "use": "film", "recommended": True}
        return tools.source_cards(SimpleNamespace(id="p-1"), self.home, {"summary": "s", "sources": [base | s for s in sources]})["sources"]

    def test_cards_are_checked_and_their_pictures_uploaded(self):
        a, b = self.cards({"file": "ref/a.jpg", "link": "https://x.example"}, {"id": "S2", "use": "whatever", "link": "javascript:alert(1)", "recommended": False})
        self.assertTrue(a["picture"].startswith("/media/director/p-1/sources/"))
        self.assertEqual((b["use"], b["link"], b["recommended"]), ("look", "", False))
        for bad in ({"kind": "rumour"}, {"finding": ""}, {"file": "../secret"}, {"file": "/etc/passwd"}):
            with self.assertRaises(ValueError):
                self.cards(bad)
        with self.assertRaises(ValueError):
            self.cards({}, {})          # the same id twice

    def test_only_free_licences_may_appear_in_the_film(self):
        for licence, free in {"CC BY-SA 4.0": True, "CC0": True, "Public domain": True, "http://creativecommons.org/licenses/by/3.0/": True, "No known restrictions on publication.": True, "CC BY-NC 2.0": False,
                              "http://creativecommons.org/licenses/by-nc-nd/3.0/": False, "http://creativecommons.org/licenses/by-nd/3.0/": False, "CC BY-NC-SA": False, "": False, "All rights reserved": False}.items():
            self.assertEqual(archives.usable(licence).startswith("may"), free, licence)


if __name__ == "__main__":
    unittest.main()
