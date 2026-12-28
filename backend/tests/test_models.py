"""Offline tests of the model library and the projects of the director's API (director/api/handler.py)."""
import importlib.util
import json
import os
import unittest
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fakes import S3, Table

with patch.dict(os.environ, {"TABLE": "t", "SERIES_TABLE": "s", "AWS_DEFAULT_REGION": "us-east-1"}):
    source = importlib.util.spec_from_file_location("director_api", Path(__file__).parents[2] / "director/api/handler.py")
    handler = importlib.util.module_from_spec(source)
    source.loader.exec_module(handler)


class ModelLibraryTests(unittest.TestCase):
    def setUp(self):
        self.table, self.people, self.s3, self.sent = Table(), Table("id"), S3(), []
        self.enterContext(patch.dict(os.environ, {"MEDIA_BUCKET": "b", "SESSION": "s", "RUNTIME": "r"}))
        for name, value in (("table", self.table), ("figures", self.people), ("s3", self.s3), ("functions", SimpleNamespace(invoke=lambda **k: self.sent.append(json.loads(k["Payload"]))))):
            self.enterContext(patch.object(handler, name, value))

    def ask(self, path, body=None, user="alice", status=200):
        event = {"rawPath": "/" + path, "body": json.dumps(body) if body is not None else None,
                 "requestContext": {"http": {"method": "GET" if body is None else "POST"}, "authorizer": {"jwt": {"claims": {"sub": user}}}}}
        reply = handler.main(event, None)
        self.assertEqual(reply["statusCode"], status, reply["body"])
        return json.loads(reply["body"])

    def made(self, project, n=5, name="pav", version=1):
        """What the agent leaves after save_model."""
        folder = f"/media/director/{project}/models/{name}/{version}-"
        event = {"pk": project, "sk": f"e#{n:08d}", "n": n, "kind": "model", "at": Decimal(n), "name": name, "title": "四角亭", "type": "building", "note": "第一版", "version": version, "sources": ["图纸"],
                 "web": folder + "web.glb", "blend": folder + "model.blend", "pictures": [folder + "p1.jpg"], "info": {"size": [Decimal(8), Decimal(8), Decimal(9)]}}
        self.table.put_item(Item=event)
        self.s3.files |= {k.lstrip("/"): f"{name}{version}".encode() for k in (event["web"], event["blend"], *event["pictures"])}

    def kept(self, user="alice"):
        project = self.ask("projects", {"mode": "model", "kind": "building", "text": "四角亭"}, user, 201)["id"]
        self.made(project)
        return project, self.ask(f"projects/{project}/keep", {"n": 5}, user, 201)

    def test_a_version_goes_into_the_library_and_a_later_one_replaces_it_without_touching_the_old_files(self):
        project, first = self.kept()
        self.assertTrue(first["blend"].startswith(f"/media/models/{first['pk']}/"))
        self.made(project, 9, version=2)
        second = self.ask(f"projects/{project}/keep", {"n": 9}, status=201)
        self.assertEqual((second["pk"], second["version"]), (first["pk"], 2))
        self.assertEqual([self.s3.files[m["blend"].lstrip("/")] for m in (first, second)], [b"pav1", b"pav2"])
        self.assertEqual([m["version"] for m in self.ask("models")["own"]], [2])
        self.ask(f"projects/{project}/keep", {"n": 1}, status=404)

    def test_models_are_private_until_they_are_shared(self):
        _, m = self.kept()
        self.assertEqual(self.ask("models", user="bob"), {"own": [], "public": []})
        self.ask(f"models/{m['pk']}", user="bob", status=404)
        self.ask(f"models/{m['pk']}/update", {"public": True, "title": "凉亭"})
        self.assertEqual([x["title"] for x in self.ask("models", user="bob")["public"]], ["凉亭"])
        self.ask(f"models/{m['pk']}/update", {"title": "我的"}, "bob", 403)
        self.ask(f"models/{m['pk']}/delete", {}, "bob", 403)
        self.ask(f"models/{m['pk']}/update", {"public": False})
        self.assertEqual(self.ask("models", user="bob")["public"], [])
        self.ask(f"models/{m['pk']}/delete", {})
        self.assertEqual(self.ask("models")["own"], [])

    def test_a_project_gets_only_models_its_owner_may_use(self):
        _, mine = self.kept()
        _, others = self.kept("bob")
        project = self.ask("projects", {"text": "雨中亭", "models": [mine["pk"], others["pk"], "p-1", "m-none"]}, status=201)["id"]
        given = [i for (p, sk), i in self.table.items.items() if p == project and sk.startswith("lib#")]
        self.assertEqual([i["id"] for i in given], [mine["pk"]])
        self.assertEqual([m["id"] for m in self.table.items[(project, "catalog")]["models"]], [mine["pk"]])
        self.assertIn(mine["pk"], self.sent[-1]["data"]["text"])
        self.assertNotIn(others["pk"], self.sent[-1]["data"]["text"])
        self.ask(f"projects/{project}/use", {"models": [others["pk"]]}, status=404)

    def test_a_person_of_the_character_library_goes_along_in_the_chosen_version(self):
        def figure(id, owner, chosen=2):
            self.people.put_item(Item={"id": id, "sk": "meta", "owner": owner + "#figures", "name": "沈砚秋", "style_id": "real3d", "wish": "茶馆掌柜", "character": {"id": "shen", "voice": "role-young-man"}})
            for n in (1, 2):
                self.people.put_item(Item={"id": id, "sk": f"take#figure#{n:03d}", "number": n, "chosen": n == chosen, "status": "ready", "source": f"media/figures/{id}/{n}.tar.gz", "previews": [f"/media/figures/{id}/{n}.mp4", f"/media/figures/{id}/{n}-0.jpg"]})
                self.s3.files[f"media/figures/{id}/{n}.tar.gz"] = f"{id}{n}".encode()
        figure("c1", "alice"), figure("c2", "bob"), figure("c3", "alice", chosen=0)
        project = self.ask("projects", {"mode": "drama", "text": "茶馆", "models": ["c1", "c2", "c3"]}, status=201)["id"]
        given = [i for (p, sk), i in self.table.items.items() if p == project and sk.startswith("lib#")]
        self.assertEqual([(i["id"], i["kind"], i["pictures"]) for i in given], [("c1", "person", ["/media/figures/c1/2-0.jpg"])])
        self.assertTrue(given[0]["blend"].startswith(f"/media/director/{project}/library/"))
        self.assertEqual(self.s3.files[given[0]["blend"].lstrip("/")], b"c12")

    def test_settings_reach_the_director_in_words(self):
        self.ask("projects", {"text": "应县木塔", "seconds": 60, "links": ["https://a.example/x", "javascript:alert(1)"], "research": {"depth": "full", "kinds": ["history", "film", "gossip"], "review": True}}, status=201)
        text = self.sent[-1]["data"]["text"]
        for part in ("搜集资料：全面", "范围：史料、视频；", "propose_sources", "约 60 秒", "https://a.example/x"):
            self.assertIn(part, text)
        self.assertNotIn("javascript", text)
        self.ask("projects", {"text": "应县木塔", "research": {"depth": "none"}}, status=201)
        self.assertNotIn("范围", self.sent[-1]["data"]["text"])
        self.ask("projects", {"text": "应县木塔"}, status=201)
        self.assertEqual(self.sent[-1]["data"]["text"], "应县木塔")

    def test_the_choice_of_sources_is_an_answer(self):
        project = self.ask("projects", {"text": "应县木塔"}, status=201)["id"]
        self.ask(f"projects/{project}/answer", {"sources": {"use": ["S1", "S3"], "drop": ["S2"]}, "text": "多用老照片"})
        self.assertEqual(self.sent[-1]["op"], "answer")
        self.assertEqual(self.sent[-1]["data"]["text"], "采用的资料：S1、S3。不采用：S2。\n多用老照片")
        self.ask(f"projects/{project}/answer", {"sources": {"use": ["S1"], "more": True}, "text": "梁思成的手稿"})
        self.assertIn("请继续找资料", self.sent[-1]["data"]["text"])

    def test_large_files_get_a_signed_form_for_the_folder_of_the_project(self):
        project = self.ask("projects", {"text": "应县木塔", "draft": True}, status=201)["id"]
        form = self.ask(f"projects/{project}/upload_link", {"name": "../../旧 film.MP4"})
        self.assertTrue(form["path"].startswith(f"/media/director/{project}/user/"))
        self.assertNotIn("/..", form["path"].replace("..film", ""))
        self.assertEqual(form["fields"]["Content-Type"], "video/mp4")
        self.ask(f"projects/{project}/upload_link", {"name": "x.html"}, status=415)
        self.ask(f"projects/{project}/upload_link", {"name": "x.mp4"}, "bob", 404)

    def test_changes_on_the_board_reach_the_director_as_data_and_the_page_in_words(self):
        project = self.ask("projects", {"text": "应县木塔"}, status=201)["id"]
        change = {"board": 3, "names": {"s02": "第 2 镜"}, "shots": {
            "s02": {"seconds": 5, "look": "late", "moves": ["closer", "sideways"], "camera": {"from": {"p": [1, -2, 3], "q": [0, 0, 1], "lens": 900}, "to": {"p": [1, 2]}}, "lines": {"n02": "它站了九百年。", "n03": ""}},
            "s03": {"look": "neon", "note": ""}}, "render": "draft"}
        self.ask(f"projects/{project}/edit", change)
        data = json.loads(self.sent[-1]["data"]["text"].split("\n", 1)[1])
        self.assertEqual(data, {"board": 3, "render": "draft", "shots": {"s02": {"seconds": 5, "look": "late", "moves": ["closer"], "camera": {"from": {"p": [1, -2, 3], "q": [0, 0, 1], "lens": 200}}, "lines": {"n02": "它站了九百年。", "n03": ""}}}})
        said = [i for (p, sk), i in self.table.items.items() if p == project and sk.startswith("u#")][-1]["text"]
        self.assertEqual(said, "第 2 镜：5 秒；傍晚光线；镜头推近；用我选的机位；改词“它站了九百年。”；删掉一句词")
        self.ask(f"projects/{project}/edit", {"board": 3, "render": "final"})
        self.assertIn('"render": "final"', self.sent[-1]["data"]["text"])
        for nothing in ({"board": 3}, {"shots": {"s01": {"seconds": "x"}}}, {"shots": {"s01": 5}}):
            self.ask(f"projects/{project}/edit", nothing, status=400)

    def test_a_draft_waits_for_its_pictures(self):
        project = self.ask("projects", {"mode": "model", "kind": "prop", "text": "香囊", "draft": True}, status=201)["id"]
        self.assertEqual((self.sent, self.ask("projects")), ([], []))
        self.ask(f"projects/{project}/message", {"text": "?"}, status=409)
        self.ask(f"projects/{project}/start", {"files": [f"/media/director/{project}/user/a.jpg", "/media/director/p-other/user/b.jpg"]})
        self.assertIn(f"{project}/user/a.jpg", self.sent[0]["data"]["text"])
        self.assertNotIn("p-other", self.sent[0]["data"]["text"])
        self.assertEqual(self.ask("projects")[0]["kind"], "prop")
        self.ask(f"projects/{project}", user="bob", status=404)


if __name__ == "__main__":
    unittest.main()
