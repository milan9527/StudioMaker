"""Offline tests of the short-drama studio.  Run: PYTHONPATH=backend .venv/bin/python -m unittest discover -s backend/tests"""
import io
import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from test_automatic import drama_board          # also sets the offline environment

from botocore.exceptions import ClientError
from fastapi.testclient import TestClient

import app
import worker
from studiomaker.models import ModelError
from studiomaker import catalog, compose, drama_api, edits, genres, narration, production, render3d, series, sets, storyboard, studio, studio3d
from studiomaker.auth import User, current_user
from studiomaker.series import Audit, Bible, EpisodePlan, Note, ScriptReview, Series


class Table:
    """The few DynamoDB calls that series.py makes."""

    def __init__(self):
        self.items = {}

    def put_item(self, Item, ConditionExpression=None):
        key = (Item["id"], Item["sk"])
        if ConditionExpression and key in self.items:
            raise ClientError({"Error": {"Code": "ConditionalCheckFailedException"}}, "PutItem")
        self.items[key] = json.loads(json.dumps(Item, default=float))

    def get_item(self, Key, **_):
        item = self.items.get((Key["id"], Key["sk"]))
        return {"Item": dict(item)} if item else {}

    def update_item(self, Key, ExpressionAttributeNames, ExpressionAttributeValues, **_):
        item = self.items[Key["id"], Key["sk"]]
        item.update({name: json.loads(json.dumps(ExpressionAttributeValues[":" + name], default=float)) for name in ExpressionAttributeNames.values()})

    def query(self, KeyConditionExpression, IndexName=None, **_):
        if IndexName:
            owner = KeyConditionExpression.get_expression()["values"][1]
            return {"Items": [dict(i) for i in self.items.values() if i.get("owner") == owner]}
        values = KeyConditionExpression.get_expression()["values"]
        prefix = ""
        if hasattr(values[0], "get_expression"):
            prefix, values = values[1].get_expression()["values"][1], values[0].get_expression()["values"]
        return {"Items": [dict(self.items[k]) for k in sorted(self.items) if k[0] == values[1] and k[1].startswith(prefix)]}

    def batch_writer(self):
        table = self

        class Batch:
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def delete_item(self, Key): table.items.pop((Key["id"], Key["sk"]), None)
        return Batch()


def bible():
    board = drama_board()
    place = storyboard.Place(id="shop", name="便利店", look="shop")
    return Bible(title="便利店", logline="重逢", storyline="重逢", design="comic", music="sad", characters=board.characters, places=[place],
                 episodes=[EpisodePlan(title="一", synopsis="重逢", hook="h", turn="t", ending="e")])


class StudioTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.table, self.files, self.sent = Table(), {}, []

        def upload(path, bucket, key, ExtraArgs=None):
            self.files[key] = Path(path).read_bytes()

        self.s3 = SimpleNamespace(put_object=lambda Bucket, Key, Body, ContentType: self.files.update({Key: Body}), upload_file=upload,
                                  get_object=lambda Bucket, Key: {"Body": io.BytesIO(self.files[Key])},
                                  download_file=lambda bucket, key, path: Path(path).write_bytes(self.files[key]))
        enter = stack.enter_context
        enter(patch.object(series, "_table", self.table))
        enter(patch.object(production, "_s3", self.s3))
        enter(patch.object(production.config, "WORK_DIR", Path(enter(tempfile.TemporaryDirectory()))))
        enter(patch.object(production.config, "MAX_PARALLEL_SHOTS", 1))
        enter(patch.object(production.compose, "probe_duration", return_value=2.0))
        enter(patch.object(production.compose, "render_segment", side_effect=lambda clip, speech, out, **k: out.write_bytes(b"segment")))
        enter(patch.object(narration, "master", side_effect=lambda raw, wav, **k: wav.write_bytes(b"wav")))
        enter(patch.object(narration, "_join", side_effect=lambda clips, seconds, target: target))
        enter(patch.object(studio, "briefing", return_value=[{"type": "text", "text": "rules"}]))
        self.draw = enter(patch.object(studio, "draw", side_effect=lambda board, thing, *a, **k: (f"code of {thing.id}", [b"picture"])))
        self.shoot = enter(patch.object(studio, "shoot", side_effect=self.film))
        self.scores = {}
        enter(patch.object(studio, "judge", side_effect=self.judge))
        session = enter(patch.object(production.gpu, "Session"))
        session.return_value.run.side_effect = self.record
        self.session = session
        self.answers = {Bible: lambda _: bible(), storyboard.Storyboard: lambda _: drama_board(), Audit: lambda _: Audit(passed=True, notes=[]),
                        ScriptReview: lambda _: ScriptReview(hook=8, conflict=8, turn=8, dialogue=8, ending=8, drawable=8, notes=[])}
        enter(patch.object(production, "_ask", side_effect=lambda s, system, content, output: self.answers[output](content)))
        self.assembled = enter(patch.object(production, "assemble"))
        self.s = Series(id="s1", owner="alice", created_at=1, title="t", idea="i", genre_id="suspense", style_id="comic", quality="fine")
        series.put("s1", self.s)

    def record(self, lines):
        self.files |= {f"raw/{i}": b"raw" for i in range(len(lines))}
        return {"files": [{"key": f"raw/{i}"} for i in range(len(lines))]}

    def film(self, sb, index, seconds, clip, settings, library, extra, speech, note, on_status):
        clip.write_bytes(b"clip")
        return f"<html>{note}</html>", [(0.0, b"a"), (1.0, b"b")]

    def judge(self, board, what, candidates, model):
        return [studio.Verdict(story=20, picture=20, acting=20, continuity=(i * 5) % 25, remarks="ok") for i in range(len(candidates))]

    def fresh(self):
        return series.get("s1")

    def test_one_go_makes_the_episode_and_picks_the_best_takes(self):
        production.run({"series": "s1", "step": "auto"})
        s = self.fresh()
        self.assertEqual((s.task, s.error), ("", None))
        chosen = series.chosen("s1")
        self.assertEqual(set(chosen), {"character:lin", "character:chen", "place:shop", "line:1:0:0", "line:1:0:1", "shot:1:0", "shot:1:1"})
        self.assertEqual({chosen[t].number for t in ("character:lin", "shot:1:0")}, {2})      # the second candidate scored higher
        self.assertEqual({t.direction for t in series.takes("s1", "shot:1:0#")}, {d[0] for d in studio.DIRECTIONS[:2]})
        self.assertIn("code of lin", self.shoot.call_args.args[5])
        self.assembled.assert_called_once()
        self.session.return_value.close.assert_called_once()

    def test_repeating_a_step_only_makes_what_is_missing_or_out_of_date(self):
        production.auto(self.s)
        calls = self.shoot.call_count
        production.shoot(self.fresh(), 1)
        production.speak(self.fresh(), 1)
        self.assertEqual(self.shoot.call_count, calls)
        e = series.episode("s1", 1)
        e.storyboard.shots[0].lines[0].text = "真的是你？"
        series.update("s1", e, storyboard=e.storyboard)
        production.audit(self.fresh(), 1)
        self.assertFalse(series.episode("s1", 1).audit.passed)
        production.speak(self.fresh(), 1)
        self.assertEqual(len(self.session.return_value.run.call_args.kwargs["lines"]), 1)
        production.shoot(self.fresh(), 1)
        self.assertEqual({call.args[1] for call in self.shoot.call_args_list[calls:]}, {0})
        production.audit(self.fresh(), 1)
        self.assertTrue(series.episode("s1", 1).audit.passed)

    def test_a_persons_choice_is_kept(self):
        production.auto(self.s)
        series.choose("s1", "shot:1:0", 1, by_user=True)
        production.shoot(self.fresh(), 1, [0], 2, "更近一点")
        self.assertEqual(series.chosen("s1", "shot:1:0")["shot:1:0"].number, 1)
        self.assertIn("更近一点", self.shoot.call_args.args[8])
        self.assertEqual(len(series.takes("s1", "shot:1:0#")), 4)

    def test_what_the_reviewer_rejects_is_made_again_once(self):
        audits = iter([Audit(passed=False, notes=[Note(level="must", where="2", text="手机上的字错了")]), Audit(passed=True, notes=[])])
        self.answers[Audit] = lambda _: next(audits)
        production.auto(self.s)
        self.assertEqual(len(series.takes("s1", "shot:1:1#")), 3)
        self.assertIn("手机上的字错了", self.shoot.call_args.args[8])
        self.assertTrue(series.episode("s1", 1).audit.passed)

    def test_a_target_gets_a_second_chance_when_its_only_candidate_fails(self):
        self.s = self.s.model_copy(update={"quality": "standard"})       # one candidate each
        failed = []

        def film(*args, **kwargs):
            if not failed:
                failed.append(1)
                raise RuntimeError("model down")
            return self.film(*args, **kwargs)

        self.shoot.side_effect = film
        production.auto(self.s)
        shots = [take for take in series.takes("s1", "shot:1:")]
        self.assertEqual(sum(t.status == "failed" for t in shots), 1)
        self.assertTrue(all(t.chosen or t.status == "failed" for t in shots))

    def test_weak_scripts_are_revised_once(self):
        weak = ScriptReview(hook=4, conflict=8, turn=8, dialogue=8, ending=8, drawable=8, notes=[Note(level="must", where="1", text="开头太慢")])
        strong = weak.model_copy(update={"hook": 8, "notes": []})
        reviews, contexts = iter([weak, strong]), []
        self.answers[ScriptReview] = lambda _: next(reviews)
        self.answers[storyboard.Storyboard] = lambda content: contexts.append(content) or drama_board()
        production.develop(self.s)
        production.write(self.fresh(), 1)
        self.assertEqual(len(contexts), 2)
        self.assertIn("开头太慢", contexts[1]["wishes"])
        self.assertEqual(series.episode("s1", 1).review.hook, 8)

    def test_one_failed_candidate_does_not_stop_the_others(self):
        attempts = iter([RuntimeError("model down")] + [None] * 20)

        def film(*args, **kwargs):
            if (problem := next(attempts)):
                raise problem
            return self.film(*args, **kwargs)

        self.shoot.side_effect = film
        production.auto(self.s)
        self.assertEqual([t.status for t in series.takes("s1", "shot:1:0#")], ["failed", "ready"])
        self.assertEqual(series.chosen("s1", "shot:1:0")["shot:1:0"].number, 2)

    def test_3d_shots_are_stills_until_one_is_chosen(self):
        self.s = self.s.model_copy(update={"style_id": "toy3d"})
        series.put("s1", self.s)
        rendered = []

        def render(sb, duration, settings, code, source, speech, clip, progress, session):
            rendered.append(source)
            clip.write_bytes(b"clip")

        with patch.multiple(studio3d, draw=lambda board, thing, *a: (f"def build_{thing.id}(): pass", [b"p"]), render=render,
                            shoot=lambda sb, i, *a: (f"film({i})", [b"1", b"2", b"3"])), \
                patch.object(compose, "sample_frames", lambda clip, count, work: [b"f"] * count):
            production.develop(self.s)
            production.draw(self.fresh())
            production.write(self.fresh(), 1)
            production.speak(self.fresh(), 1)
            production.shoot(self.fresh(), 1)
            self.assertEqual(rendered, [])
            production.run({"series": "s1", "step": "audit", "args": {"number": 1}})
            self.assertIn("正式渲染", series.episode("s1", 1).error)
            production.finish(self.fresh(), 1)
            production.finish(self.fresh(), 1)
            production.audit(self.fresh(), 1)
        self.assertEqual(sorted(rendered), ["film(0)", "film(1)"])       # one of two candidates each, and only once
        shown = series.chosen("s1", "shot:1:0")["shot:1:0"].previews
        self.assertTrue(shown[0].endswith(".mp4"))
        self.assertEqual(len([p for p in shown if "-frame-" in p]), production.REVIEW_FRAMES)       # reviewers see the clip, not the test stills
        self.shoot.assert_not_called()

    def test_missing_groundwork_is_reported_to_the_user(self):
        production.run({"series": "s1", "step": "draw"})
        self.assertEqual(self.fresh().error, "请先完成策划")
        production.develop(self.s)
        production.run({"series": "s1", "step": "speak", "args": {"number": 1}})
        self.assertIn("剧本", series.episode("s1", 1).error)

    def test_worker_tells_steps_from_jobs(self):
        with patch.object(worker.production, "run") as step, patch.object(worker.pipeline, "run_job") as job, \
                patch.object(worker, "set_scale_in_protection"), patch.object(worker.signal, "signal"), patch.object(worker, "sqs") as sqs:
            bodies = iter([{"series": "s1", "step": "draw"}, {"job_id": "j1"}])

            def receive(**_):
                body = next(bodies, None)
                if body is None:
                    worker.stopping = True
                    return {}
                return {"Messages": [{"Body": json.dumps(body), "ReceiptHandle": "r"}]}

            sqs.receive_message.side_effect = receive
            try:
                worker.main()
            finally:
                worker.stopping = False
        step.assert_called_once_with({"series": "s1", "step": "draw"})
        job.assert_called_once_with("j1")

    def test_api(self):
        app.app.dependency_overrides[current_user] = lambda: User("alice", "alice")
        self.addCleanup(app.app.dependency_overrides.clear)
        client = TestClient(app.app)
        with patch.object(drama_api, "_sqs") as sqs, patch.object(drama_api, "_s3"):
            self.assertGreater(len(client.get("/api/dramas/options").json()["genres"]), 8)
            self.assertEqual(client.post("/api/dramas", json={"idea": "便利店重逢", "genre_id": "suspense", "style_id": "realistic"}).status_code, 400)
            made = client.post("/api/dramas", json={"idea": "便利店重逢", "genre_id": "suspense", "style_id": "comic"}).json()["series"]
            self.assertEqual(json.loads(sqs.send_message.call_args.kwargs["MessageBody"])["step"], "develop")
            path = f"/api/dramas/{made['id']}"
            self.assertEqual(client.post(path + "/steps", json={"step": "draw"}).status_code, 409)       # still developing
            production.run({"series": made["id"], "step": "auto"})
            view = client.get(path).json()
            self.assertEqual(view["series"]["title"], "便利店")
            self.assertNotIn("source", view["takes"][0])
            self.assertEqual(client.post(path + "/choose", json={"target": "shot:1:0", "number": 1}).status_code, 200)
            script = view["episodes"][0]["storyboard"]
            script["shots"][0]["lines"][0]["text"] = ""
            script["shots"][0]["lines"][1]["speaker"] = "nobody"
            self.assertEqual(client.patch(path, json={"number": 1, "storyboard": script}).status_code, 400)
            self.assertEqual(client.post(path + "/steps", json={"step": "shoot", "number": 1, "targets": ["shot:1:1"], "count": 2}).status_code, 202)
            self.assertEqual(json.loads(sqs.send_message.call_args.kwargs["MessageBody"])["args"], {"number": 1, "count": 2, "indexes": [1]})
            production.run({"series": made["id"], "step": "audit", "args": {"number": 1}})
            app.app.dependency_overrides[current_user] = lambda: User("bob", "bob")
            self.assertEqual(client.get(path).status_code, 404)
            app.app.dependency_overrides[current_user] = lambda: User("alice", "alice")
            self.assertEqual(client.delete(path).status_code, 204)
            self.assertEqual(client.get(path).status_code, 404)


class EditTests(unittest.TestCase):
    CODE = "const a = 1;\nconst b = 2;  \nconst c = 1;\n"

    def ask(self, *replies):
        replies = iter(replies)
        return lambda messages: (messages + [{"role": "assistant", "content": "x"}], next(replies))

    def test_edits_change_only_their_passages(self):
        reply = "Two changes:\n<<<<<<< SEARCH\nconst a = 1;\nconst b = 2;\n=======\nconst a = 5;\nconst b = 6;\n>>>>>>> REPLACE\nand\n<<<<<<< SEARCH\nconst c = 1;\n=======\n>>>>>>> REPLACE"
        _, code = edits.revise(self.ask(reply), [], self.CODE, str)
        self.assertEqual([line.rstrip() for line in code.split("\n")[:2]], ["const a = 5;", "const b = 6;"])
        self.assertNotIn("const c", code)

    def test_a_reply_without_code_is_asked_for_again(self):
        def extract(text):
            return studio3d._extract(text, "film(")
        self.assertEqual(edits.revise(self.ask("First I will plan.", "```python\nfilm([])\n```"), [], "", extract)[1], "film([])")
        with self.assertRaises(ModelError):
            edits.revise(self.ask("Plan.", "Still a plan."), [], "", extract)
        self.assertEqual(extract("```python\nfade()\n```\nand\n```python\nfilm([1])\n```"), "film([1])")

    def test_whole_documents_approval_and_edits_that_do_not_fit(self):
        self.assertEqual(edits.revise(self.ask("```js\nnew\n```"), [], self.CODE, lambda t: "read")[1], "read")
        self.assertIsNone(edits.revise(self.ask("APPROVED"), [], self.CODE, str, may_approve=True)[1])
        wrong = "<<<<<<< SEARCH\n = 1;\n=======\n = 9;\n>>>>>>> REPLACE"
        messages, code = edits.revise(self.ask(wrong, "complete"), [], self.CODE, lambda t: t)
        self.assertEqual(code, "complete")
        self.assertIn("occurs 2 times", messages[1]["content"])


class PuppetTests(unittest.TestCase):
    def test_engine_and_artists_scripts_stay_apart_and_pass_the_sandbox(self):
        one = "SIZE = 1\n\ndef helper():\n    return SIZE\n\ndef build_lin():\n    \"\"\"A figure.\n    Two lines.\"\"\"\n    return {'size': helper()}"
        code = studio3d.stage(studio3d.library({"character:lin": one, "character:chen": one.replace("SIZE = 1", "SIZE = 2").replace("lin", "chen"),
                                                "place:shop": "def build_shop(mood=''):\n    return {'a': (0, 0)}"}))
        self.assertEqual(render3d.check_script(code), [])
        start = code.index("def make_lin")
        scope = {}
        exec(code[start:], scope)
        self.assertEqual([scope["BUILDERS"][n]()["size"] for n in ("lin", "chen")], [1, 2])
        self.assertEqual(render3d.check_script(studio3d.SHEET.replace("WHO", '"lin"')), [])

    def test_artists_get_the_house_style_and_a_finished_example(self):
        brief = studio3d.CHARACTER_BRIEF
        for part in ("- make_doll(name, height", "- robe(doll, material", "def build_pei()", "srgb("):
            self.assertIn(part, brief)
        for left in ("SIGNATURES", "EXAMPLE", "import bpy"):
            self.assertNotIn(left, brief)
        for style, look in studio3d.LOOKS.items():
            self.assertEqual(catalog.STYLE_BY_ID[style].renderer, "puppet")
            self.assertIn(f'"{look["engine"]}": {{"face"', studio3d.ENGINE)
        self.assertEqual({s.id for s in catalog.DRAMA_STYLES}, set(studio3d.LOOKS))
        example = (studio3d.BLENDER / "character_example.py").read_text(encoding="utf-8")
        self.assertEqual(render3d.check_script(studio3d.stage(studio3d.library({"character:pei": example}))), [])


class StageTests(unittest.TestCase):
    PLACE = """SETS.shop = { width: 2400, height: 1800, floor: 1500, person: 900, marks: { door: 500, counter: 1300 }, layers: [
        { depth: 0.6, draw: (s) => `<rect x="-600" y="-300" width="3600" height="2400" fill="#cde"/>` },
        { depth: 1.1, draw: (s, t) => `<rect x="${900 + 10 * t}" y="1300" width="500" height="600" fill="#543"/>` }] };"""

    def test_places_are_checked_and_shown_through_the_camera(self):
        errors, views = sets.views("shop", self.PLACE)
        self.assertEqual((errors, len(views)), ([], 3))
        self.assertEqual(len({bytes(v) for v in views}), 3)
        self.assertIn("door 500, counter 1300", sets.layout(self.PLACE, "shop"))
        errors, _ = sets.views("shop", self.PLACE.replace("${900 + 10 * t}", "${s.nothing}"))
        self.assertIn("undefined", errors[0])

    def test_every_genre_names_existing_styles_and_moods(self):
        from studiomaker import music
        for genre in genres.GENRES:
            self.assertTrue(genre.styles and all(s in catalog.STYLE_BY_ID for s in genre.styles), genre.id)
            self.assertIn(genre.music, music.MOODS)


if __name__ == "__main__":
    unittest.main()
