"""Offline tests of the free creation agent's API: the toolbox, material from earlier projects, what a project is given, the live line."""
import base64
import importlib
import io
import json
import os
import sys
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import fakes

API = str(Path(__file__).parents[2] / "director/api")
ENV = dict(TABLE="t", MEDIA_BUCKET="b", RUNTIME="director", RUNTIME_FREE="creator", SERIES_TABLE="s", SESSION="x", AWS_REGION="us-east-1", AWS_DEFAULT_REGION="us-east-1", AWS_ACCESS_KEY_ID="k", AWS_SECRET_ACCESS_KEY="s", AWS_SESSION_TOKEN="t")
with patch.dict(os.environ, ENV), patch.object(sys, "path", [API, *sys.path]):
    handler = importlib.import_module("handler")
    kit = importlib.import_module("kit")


class S3(fakes.S3):
    def get_object(self, Bucket, Key):
        return {"Body": io.BytesIO(self.files[Key]), "ContentLength": len(self.files[Key])}


def zipped(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return base64.b64encode(out.getvalue()).decode()


class FreeTests(unittest.TestCase):
    def setUp(self):
        self.table, self.s3, self.sent = fakes.Table(), S3(), []
        lambdas = SimpleNamespace(invoke=lambda Payload, **_: self.sent.append(json.loads(Payload)))
        for name, value in (("table", self.table), ("s3", self.s3), ("functions", lambdas), ("figures", fakes.Table("id"))):
            self.enterContext(patch.object(handler, name, value))
        self.enterContext(patch.dict(os.environ, ENV))

    def ask(self, path, body=None, user="ann", ok=True):
        r = handler.main({"rawPath": path, "body": json.dumps(body) if body is not None else None, "requestContext": {"http": {"method": "GET" if body is None else "POST"}, "authorizer": {"jwt": {"claims": {"sub": user}}}}}, None)
        data = json.loads(r["body"])
        self.assertEqual(r["statusCode"] < 300, ok, data)
        return data

    def flow(self, **more):
        return self.ask("/kit", {"type": "flow", "title": "Ink poems", "summary": "from a poem to a film", "body": "# Ink\n1. read the poem", **more})

    def test_a_flow_is_kept_with_a_head_that_claude_code_can_read(self):
        k = self.flow()
        self.assertEqual(k["name"], "ink-poems")
        text = self.ask(f"/kit/{k['pk']}")["files"][0]["text"]
        self.assertTrue(text.startswith("---\nname: ink-poems\ndescription: from a poem to a film\n---\n# Ink"))
        self.assertNotEqual(self.flow()["name"], "ink-poems")          # a second one of this title
        self.assertFalse(self.flow(title="短剧", name="short-drama")["name"] == "short-drama")          # never in the place of a built-in one

    def test_nobody_sees_or_changes_the_toolbox_of_another(self):
        k = self.flow()
        self.assertEqual(self.ask("/kit", user="bob"), [])
        for path, body in ((f"/kit/{k['pk']}", None), (f"/kit/{k['pk']}", {"title": "x"}), (f"/kit/{k['pk']}/delete", {})):
            self.ask(path, body, user="bob", ok=False)
        id = self.ask("/projects", {"text": "a film", "mode": "free", "flow": k["pk"], "kit": [k["pk"]]}, user="bob")["id"]
        self.assertIsNone(self.table.get_item(Key={"pk": id, "sk": "meta"})["Item"]["flow"])
        self.assertFalse([i for i in self.table.items if i[0] == id and i[1].startswith("kit#")])

    def test_a_skill_comes_from_a_zip_and_a_harmful_one_does_not(self):
        k = self.ask("/kit/import", {"name": "grain.zip", "type": "skill", "data": zipped({"grain/SKILL.md": "---\nname: grain\ndescription: film grain\n---\n# Grain\nrun it", "grain/scripts/g.sh": "true", "__MACOSX/x": ""})})
        self.assertEqual((k["name"], k["summary"]), ("grain", "film grain"))
        self.assertEqual([f["path"] for f in self.ask(f"/kit/{k['pk']}")["files"]], ["SKILL.md", "scripts/g.sh"])
        for bad in ({"../x/SKILL.md": "# x"}, {"a/SKILL.md": "# x", "a/../../y": "1"}, {"readme.md": "x"}):
            self.ask("/kit/import", {"name": "bad.zip", "data": zipped(bad)}, ok=False)
        self.ask("/kit/import", {"name": "bad.zip", "data": base64.b64encode(b"no").decode()}, ok=False)

    def test_a_connected_tool_keeps_its_key_to_itself(self):
        for url in ("http://a.example/mcp", "https://169.254.169.254/x", "https://localhost/x", "https://x.internal/", "https://[::1]/"):
            self.ask("/kit", {"type": "tool", "title": "t", "url": url}, ok=False)
        k = self.ask("/kit", {"type": "tool", "title": "Music", "url": "https://music.example/mcp", "secret": "s3cret"})
        self.assertNotIn("s3cret", json.dumps([k, self.ask("/kit"), self.ask(f"/kit/{k['pk']}")]))
        self.assertTrue(self.ask(f"/kit/{k['pk']}")["has_key"])
        self.ask(f"/kit/{k['pk']}", {"title": "Music 2"})          # without a new key the old one stays
        id = self.ask("/projects", {"text": "a film", "mode": "free", "kit": [k["pk"]]})["id"]
        self.assertEqual(self.table.items[(id, "kit#music")]["headers"], {"Authorization": "Bearer s3cret"})
        self.assertNotIn("s3cret", json.dumps(self.ask(f"/projects/{id}")))

    def test_a_flow_with_roles_and_the_team_the_user_wants(self):
        k = self.ask("/kit/import", {"name": "team.zip", "type": "flow", "data": zipped({"SKILL.md": "# Team\nwork", "agents/writer.md": "---\nname: writer\ntitle: Writer\ndescription: writes\n---\nYou write."})})
        self.assertEqual(k["roles"], [{"name": "writer", "title": "Writer", "description": "writes"}])
        id = self.ask("/projects", {"text": "a film", "mode": "free", "flow": k["pk"], "team": ["writer"]})["id"]
        meta = self.table.items[(id, "meta")]
        self.assertEqual((meta["flow"]["name"], meta["team"]), (k["name"], ["writer"]))
        self.assertTrue(self.table.items[(id, f"kit#{k['name']}")]["pack"].startswith(f"work/director/{id}/kit/"))
        self.assertEqual(self.sent[-1]["op"], "start")
        built = self.ask("/projects", {"text": "b", "mode": "free", "flow": "team-production"})["id"]
        self.assertEqual(self.table.items[(built, "meta")]["flow"]["title"], "团队制作")

    def test_things_are_added_while_the_work_goes_on(self):
        id, k = self.ask("/projects", {"text": "a film", "mode": "free"})["id"], self.flow(type="skill")
        self.ask(f"/projects/{id}/add", {}, ok=False)
        self.ask(f"/projects/{id}/add", {"kit": [k["pk"]], "text": "use this"})
        self.assertTrue(self.sent[-1]["data"]["refresh"])
        self.assertIn(".claude/skills/ink-poems/SKILL.md", self.sent[-1]["data"]["text"])
        self.assertIn((id, "kit#ink-poems"), self.table.items)

    def test_skills_and_tools_are_ticked_and_unticked_and_the_agent_hears_of_it_with_the_next_words(self):
        k = self.flow(type="skill")
        id = self.ask("/projects", {"text": "a film", "mode": "free", "kit": [k["pk"]], "off": {"skills": ["kit3d", "../x"], "tools": ["gpu", "bash"]}})["id"]
        meta = lambda: self.table.items[(id, "meta")]
        self.assertEqual(meta()["off"], {"skills": ["kit3d"], "tools": ["gpu"]})
        sent = len(self.sent)
        self.assertTrue(self.ask(f"/projects/{id}/choose", {"off": {"skills": ["kit3d"], "tools": ["voice"]}, "kit": []})["changed"])
        self.assertEqual((len(self.sent), meta()["kit"], (id, "kit#ink-poems") in self.table.items), (sent, [], False))
        self.assertEqual([e["text"] for e in self.ask(f"/projects/{id}")["events"] if e["kind"] == "note"], ["关掉配音；打开3D 和渲染；去掉Ink poems"])
        self.ask(f"/projects/{id}/message", {"text": "go on"})
        self.assertIn("关掉配音", self.sent[-1]["data"]["text"])
        self.assertTrue(self.sent[-1]["data"]["refresh"])
        self.ask(f"/projects/{id}/message", {"text": "and on"})
        self.assertEqual(self.sent[-1]["data"], {"text": "and on"})
        self.assertFalse(self.ask(f"/projects/{id}/choose", {"off": {"skills": ["kit3d"], "tools": ["voice"]}, "kit": []})["changed"])
        self.ask(f"/projects/{id}/choose", {"off": {}, "kit": [k["pk"]]})
        self.assertEqual([i["name"] for i in meta()["kit"]], ["ink-poems"])
        self.ask(f"/projects/{id}/choose", {"off": {}}, user="bob", ok=False)

    def test_what_the_agent_offers_is_kept_and_kept_again_as_its_new_version(self):
        id = self.ask("/projects", {"text": "a film", "mode": "free"})["id"]
        self.s3.files["work/director/x/kit-1.tgz"] = kit.packed({"SKILL.md": b"---\nname: rain\ndescription: d\n---\n# Rain\nmake it", "s/a.py": b"1"})
        self.table.put_item({"pk": id, "sk": "e#00000003", "kind": "kit", "type": "skill", "name": "rain", "title": "Rain", "summary": "rain on glass", "pack": "work/director/x/kit-1.tgz", "size": 40})
        first, again = (self.ask(f"/projects/{id}/keep_kit", {"n": 3}) for _ in range(2))
        self.assertEqual(first["pk"], again["pk"])
        self.assertEqual(len(self.ask("/kit")), 1)
        self.ask(f"/projects/{id}/keep_kit", {"n": 9}, ok=False)

    def test_material_of_earlier_projects_only_from_the_same_user(self):
        old, new = (self.ask("/projects", {"text": t, "mode": "free"})["id"] for t in "ab")
        link = f"/media/director/{old}/show/1-a.jpg"
        self.s3.files[link[1:]] = b"p"
        self.table.put_item({"pk": old, "sk": "e#00000001", "n": 1, "at": 2, "kind": "show", "caption": "c", "files": [link]})
        self.assertEqual(self.ask(f"/projects/{old}/material"), [{"link": link, "text": "c"}])
        lent = self.ask(f"/projects/{new}/borrow", {"links": [link, "/media/director/../x", "/etc/passwd"]})["files"]
        self.assertEqual(len(lent), 1)
        self.assertTrue(lent[0].startswith(f"/media/director/{new}/user/"))
        theirs = self.ask("/projects", {"text": "c", "mode": "free"}, user="bob")["id"]
        self.assertEqual(self.ask(f"/projects/{theirs}/borrow", {"links": [link]}, user="bob")["files"], [])

    def test_the_live_line_is_signed_for_the_owner_and_one_session(self):
        id = self.ask("/projects", {"text": "a film", "mode": "free"})["id"]
        url = self.ask(f"/projects/{id}/live")["url"]
        self.assertTrue(url.startswith("wss://bedrock-agentcore.us-east-1.amazonaws.com/runtimes/creator/ws?"))
        self.assertIn(f"Session-Id={id}", url)
        self.assertIn("X-Amz-Signature=", url)
        self.ask(f"/projects/{id}/live", user="bob", ok=False)
        self.ask(f"/projects/{self.ask('/projects', {'text': 'v', 'mode': 'video'})['id']}/live", ok=False)

    def test_each_agent_has_its_own_runtime(self):
        self.assertEqual([handler.runtime_of({"mode": m}) for m in ("free", "video", "drama", "model")], ["creator", "director", "director", "director"])


if __name__ == "__main__":
    unittest.main()
