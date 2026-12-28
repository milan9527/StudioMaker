"""Offline tests of the 3D character library.  Run: PYTHONPATH=backend .venv/bin/python -m unittest discover -s backend/tests"""
import importlib.util
import io
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from test_studio import Table, bible          # also sets the offline environment

from PIL import Image
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient

import app
from studiomaker import catalog, config, director, figure_studio, figures, figures_api, modeling, models, pipeline, production, series, store, storyboard, studio, studio3d
from studiomaker.auth import User, current_user
from studiomaker.series import Figure, Series

STYLE = catalog.Style(id="toy3d", name="3D 潮玩", description="", renderer="puppet", swatch=[], brief="toys")
CODE = 'def build_mei():\n    d = make_doll("mei", height=1.4)\n    return d'


def person(**changes):
    return storyboard.Character(**{"id": "mei", "name": "阿梅", "gender": "female", "voice": "role-queen", "look": "Woman of 25"} | changes)


class FigureTests(unittest.TestCase):
    def setUp(self):
        self.table, self.files, self.jobs = Table(), {}, []
        put = lambda Bucket, Key, Body, ContentType: self.files.update({Key: Body})
        self.s3 = SimpleNamespace(put_object=put, get_object=lambda Bucket, Key: {"Body": io.BytesIO(self.files[Key])}, upload_file=lambda path, b, key, ExtraArgs=None: self.files.update({key: Path(path).read_bytes()}),
                                  copy_object=lambda Bucket, Key, CopySource: self.files.update({Key: self.files[CopySource["Key"]]}) or True)
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (folder / "ready-mei.py").write_text(CODE)
        for i in range(3):
            (folder / f"figure-mei-{i}.jpg").write_bytes(b"site")
        ready = {"ready-mei": {"id": "ready-mei", "style_id": "toy3d", "description": "", "previews": ["/figure-mei.mp4", *(f"/figure-mei-{i}.jpg" for i in range(3))], "character": person().model_dump()}}
        for target, name, value in [(series, "_table", self.table), (production, "_s3", self.s3), (figures, "_s3", self.s3), (figures_api, "_s3", self.s3), (figure_studio, "_s3", self.s3), (figures, "FOLDER", folder),
                                    (catalog, "DRAMA_STYLES", [STYLE]), (config, "WORK_DIR", folder), (config, "MODEL_QUEUE_URL", "queue"), (modeling, "submit", self.jobs.append), (modeling, "wake", lambda: None)]:
            self.enterContext(patch.object(target, name, value))
        self.enterContext(patch.dict(catalog.STYLE_BY_ID, {"toy3d": STYLE}))
        self.enterContext(patch.dict(figures.READY, ready))
        self.enterContext(patch.object(studio, "judge", side_effect=lambda board, what, candidates, model: [studio.Verdict(story=20, picture=20, acting=20, continuity=i, remarks="ok") for i in range(len(candidates))]))
        self.asked = self.enterContext(patch.object(production, "_ask", side_effect=lambda s, system, content, output: person()))
        self.draw = self.enterContext(patch.object(studio3d, "draw", return_value=(CODE, [b"a", b"b", b"c"])))
        app.app.dependency_overrides[current_user] = lambda: User(sub="alice", username="alice")
        self.addCleanup(app.app.dependency_overrides.clear)
        self.web = TestClient(app.app)

    def make(self, **body):
        made = self.web.post("/api/figures", json={"wish": "银发女侠", "style_id": "toy3d"} | body)
        self.assertEqual(made.status_code, 201, made.text)
        figure_studio.run(self.jobs.pop())
        return made.json()["figure"]["id"]

    def test_a_wish_becomes_a_character_in_several_versions(self):
        id = self.make(name="霜降")
        view = self.web.get(f"/api/figures/{id}").json()
        self.assertEqual((view["figure"]["name"], view["figure"]["task"], view["figure"]["error"]), ("霜降", "", None))
        self.assertEqual([(t["number"], t["chosen"]) for t in view["takes"]], [(1, False), (2, True)])
        self.assertTrue(view["figure"]["cover"].endswith("/2-1.jpg"))
        self.assertNotIn("source", view["takes"][0])
        self.assertEqual(self.web.post(f"/api/figures/{id}/choose", json={"number": 1}).json()["figure"]["cover"][-8:], "/1-1.jpg")
        self.assertEqual(len(self.web.get("/api/figures").json()), 1)
        self.assertEqual(series.by_owner("alice"), [])               # the lists of dramas and characters are separate
        self.assertIsNone(series.get(id))

    def test_a_note_changes_the_chosen_version_and_a_base_is_the_start(self):
        id = self.make()
        self.assertEqual(self.draw.call_args.kwargs["start"], "")
        self.web.post(f"/api/figures/{id}/steps", json={"step": "draw", "note": "头发更长", "count": 1})
        figure_studio.run(self.jobs.pop())
        self.assertEqual((self.draw.call_args.kwargs["start"], self.draw.call_args.args[4]), (CODE, "头发更长"))
        self.make(base="ready-mei", wish="红色斗篷", style_id="")
        self.assertEqual((self.draw.call_args.kwargs["start"], self.draw.call_args.args[4]), (CODE, "红色斗篷"))

    def test_a_realistic_person_is_painted_modelled_and_filmed(self):
        human = catalog.Style(id="real3d", name="写实国漫", description="", renderer="human", swatch=[], brief="")
        made = figure_studio.Human(**person().model_dump(), pictured="青衫", height_cm=168)
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ("clip.mp4", "model.tar.gz"):
            (folder / name).write_bytes(name.encode())
        body = SimpleNamespace(design=lambda choose: self.assertEqual(choose("face", [png, png]), 1), model=lambda: None, pack=lambda target: folder / "model.tar.gz")
        brain = SimpleNamespace(parse=lambda system, messages, output_format: output_format(best=2, reason="kind face"))
        png = io.BytesIO()
        Image.new("RGB", (8, 8)).save(png, "PNG")
        png = png.getvalue()
        with patch.object(catalog, "HUMAN_STYLES", [human]), patch.dict(catalog.STYLE_BY_ID, {"real3d": human}), patch.object(production, "_ask", return_value=made), patch.object(models, "provider", return_value=brain), \
                patch.object(figure_studio.animator, "as_image_blocks", side_effect=lambda frames: self.assertTrue(frames[0][1].startswith(b"\xff\xd8")) or []), patch.object(figure_studio.humans, "Person", return_value=body) as built, \
                patch.object(figure_studio.humans, "present", return_value=(folder / "clip.mp4", [b"1", b"2", b"3"])):
            self.assertEqual(self.web.get("/api/figures/options").json()["styles"][0]["id"], "real3d")
            id = self.make(style_id="real3d")
            view = self.web.get(f"/api/figures/{id}").json()
            self.assertEqual(built.call_args.args[1]["height"], 1.68)
            self.assertEqual((view["figure"]["error"], len(view["takes"]), view["takes"][0]["chosen"], len(view["takes"][0]["previews"])), (None, 1, True, 4))
            self.assertEqual(self.files[f"media/figures/{id}/1.tar.gz"], b"model.tar.gz")
            with self.assertRaisesRegex(ValueError, "写实国漫"):          # the drama studio cannot film them yet
                figures.hire([id], "alice", "media/x")

    def test_failures_are_shown_and_strangers_see_nothing(self):
        self.draw.side_effect = RuntimeError("broken")
        id = self.make()
        self.assertIn("没有做出可用的版本", series.figure(id).error)
        app.app.dependency_overrides[current_user] = lambda: User(sub="bob", username="bob")
        self.assertEqual(self.web.get(f"/api/figures/{id}").status_code, 404)
        with self.assertRaises(ValueError):
            figures.hire([id], "bob", "media/x")

    def test_library_characters_play_in_a_drama_without_being_drawn_again(self):
        own = self.make()
        with patch("studiomaker.drama_api._styles", return_value={"toy3d": STYLE}), patch("studiomaker.drama_api._sqs"):
            made = self.web.post("/api/dramas", json={"idea": "雨夜重逢", "genre_id": "suspense", "style_id": "toy3d", "actors": [own, "ready-mei"]})
            wrong = self.web.post("/api/dramas", json={"idea": "雨夜重逢", "genre_id": "suspense", "style_id": "toy3d", "actors": ["nobody"]})
        self.assertEqual((made.status_code, wrong.status_code), (201, 400), made.text)
        s = series.get(made.json()["series"]["id"])
        self.assertEqual([a.character.id for a in s.actors], ["mei", "mei2"])         # same name in the library, two people on the set
        self.assertIn("build_mei2", self.files[s.actors[1].source].decode())
        self.assertIn('make_doll("mei2"', self.files[s.actors[1].source].decode())
        self.asked.side_effect = lambda s, system, content, output: bible()
        production.develop(s)
        cast = series.get(s.id).bible.characters
        self.assertEqual([c.id for c in cast][:2], ["mei", "mei2"])                    # even if the writer forgot them
        self.draw.reset_mock()
        production.draw(series.get(s.id))
        chosen = series.chosen(s.id)
        self.assertEqual((chosen["character:mei"].source, chosen["character:mei"].chosen_by_user), (s.actors[0].source, True))
        self.assertNotIn("mei", {c.args[1].id for c in self.draw.call_args_list})

    def test_a_video_with_library_characters_is_planned_and_built_in_their_style(self):
        place = storyboard.Place(id="shop", name="店", look="shop")
        board = storyboard.Storyboard(title="t", language="zh-CN", voice_gender="female", aspect_ratio="16:9", design="d", storyline="s", places=[place], shots=[storyboard.Shot(scene="she waves", narration="你好")])
        plan = SimpleNamespace(parse=lambda system, messages, output_format: self.assertIn("mei", messages[0]["content"]) or output_format(
            storyboard=board, style_id="toy3d", narration=True, voice="auto", speech_rate=100, subtitles=True))
        actors = figures.hire(["ready-mei"], "alice", "media/jobs/j")
        with patch.object(models, "provider", return_value=plan):
            sb, settings = director.plan_video("介绍咖啡", store.RenderSettings(kind="narrated", actors=["ready-mei"]), actors)
        self.assertEqual((sb.style_id, sb.kind, [c.id for c in sb.characters], sb.shots[0].place), ("toy3d", "narrated", ["mei"], "shop"))
        job = store.Job(id="j", created_at=1, storyboard=sb, shots=[store.ShotState()], actors=actors, settings=settings)
        self.draw.return_value = ("def build_shop():\n    return {}", [b"p"])
        with patch.object(pipeline, "_s3", self.s3), patch.object(pipeline, "_saved", return_value=""), patch.object(store, "update_shot"):
            library, extra = pipeline._build_puppets(job)
        self.assertEqual([c.args[1].id for c in self.draw.call_args_list], ["shop"])
        self.assertIn('BUILDERS = {"mei": build_mei}', library)
        self.assertTrue(any(b["type"] == "image" for b in extra))

    def test_a_character_of_a_drama_can_be_kept(self):
        s = Series(id="s1", owner="alice", created_at=1, title="t", idea="i", genre_id="suspense", style_id="toy3d")
        s.bible = bible().model_copy(update={"characters": [person()]})
        series.put("s1", s)
        self.files |= {"media/series/s1/a.txt": CODE.encode(), "media/series/s1/a.jpg": b"p"}
        ask = lambda: self.web.post("/api/figures/from-drama", json={"series_id": "s1", "character_id": "mei"})
        self.assertEqual(ask().status_code, 409)
        series.add_take("s1", "character:mei", status="ready", source="media/series/s1/a.txt", previews=["/media/series/s1/a.jpg"], chosen=True)
        kept = ask().json()
        self.assertTrue(kept["takes"][0]["chosen"])
        self.assertEqual(self.files[kept["figure"]["cover"][1:]], b"p")

    def test_a_step_that_was_interrupted_runs_once_more_and_then_gives_up(self):
        id = self.make()
        series.update(id, series.figure(id), task="draw")
        series.add_take(id, "figure", status="modeling")
        message = {"figure": id, "step": "draw", "args": {"count": 1}}
        with patch.object(studio3d, "draw", side_effect=AssertionError("must not run")):
            figure_studio.run(message, attempt=3)
        self.assertEqual((series.figure(id).task, series.figure(id).error), ("", "制作多次中断，请重试"))
        self.assertEqual(series.takes(id)[-1].status, "failed")
        series.add_take(id, "figure", status="modeling")
        figure_studio.run(message, attempt=2)
        self.assertIsNone(series.figure(id).error)
        self.assertEqual([t.status for t in series.takes(id)][-2:], ["failed", "ready"])

    def test_a_realistic_person_that_fails_is_made_once_more_from_new_pictures(self):
        made = []

        class Person:
            def __init__(self, folder, person, report):
                self.seed = person["seed"]

            def design(self, choose):
                pass

            def model(self):
                made.append(self.seed)
                if self.seed in broken:
                    raise RuntimeError("no hand")

            def pack(self, target):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"model")
                return target

        def present(human, work):
            work.mkdir(parents=True, exist_ok=True)
            (work / "c.mp4").write_bytes(b"clip")
            return work / "c.mp4", [b"a", b"b"]
        human = figure_studio.Human(**person().model_dump(), pictured="三十岁", height_cm=168)
        style = STYLE.model_copy(update={"id": "real3d", "renderer": "human"})
        with patch.object(catalog, "HUMAN_STYLES", [style]), patch.dict(catalog.STYLE_BY_ID, {"real3d": style}), patch.object(figure_studio.humans, "Person", Person), patch.object(figure_studio.humans, "present", present), \
                patch.object(production, "_ask", return_value=human):
            broken = {1}
            id = self.make(style_id="real3d", count=1)
            self.assertEqual((made, [t.status for t in series.takes(id)], series.figure(id).error), ([1, 2], ["failed", "ready"], None))
            made.clear()
            broken = {1, 2, 3}
            id = self.make(style_id="real3d", count=1)
            self.assertEqual((made, series.figure(id).error), ([1, 2], "这次没有做出可用的版本，请再试一次"))

    def test_looking_at_a_waiting_character_wakes_the_gpu(self):
        made = self.web.post("/api/figures", json={"wish": "银发女侠", "style_id": "toy3d"}).json()["figure"]["id"]
        with patch.object(modeling, "wake") as wake:
            self.web.get("/api/figures"), self.web.get(f"/api/figures/{made}")
            self.assertEqual(wake.call_count, 2)
            figure_studio.run(self.jobs.pop())
            self.web.get("/api/figures"), self.web.get(f"/api/figures/{made}")
            self.assertEqual(wake.call_count, 2)


class GpuCallTests(unittest.TestCase):
    """modeling.py against a runtime that has no GPU at first."""

    def call(self, *answers):
        calls, answers = [], iter(answers)

        def invoke(**request):
            calls.append((request["runtimeSessionId"], json.loads(request["payload"])))
            if code := next(answers):
                raise ClientError({"Error": {"Code": code, "Message": ""}}, "InvokeAgentRuntime")
            return {"response": io.BytesIO(b"{}")}

        with patch.object(modeling, "_core", SimpleNamespace(invoke_agent_runtime=invoke)), patch.object(modeling.time, "sleep"), patch.object(config, "GPU_RUNTIME_ARN", "arn"), \
                patch.object(config, "GPU_SESSION", "session"), patch.object(modeling.threading, "Thread", side_effect=lambda target, daemon: SimpleNamespace(start=target)):
            WAKE(force=True)
            WAKE()                    # too soon after the last call
        self.assertFalse(modeling._calling.locked())
        return calls

    def test_it_asks_until_a_gpu_is_free(self):
        self.assertEqual(self.call("RuntimeClientError", "ThrottlingException", None), [("session", {"op": "queue"})] * 3)

    def test_it_does_not_repeat_what_cannot_work(self):
        self.assertEqual(len(self.call("AccessDeniedException", None)), 1)


class GpuServerTests(unittest.TestCase):
    """gpu_lab/server.py with its processes replaced."""

    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict("os.environ", {"BUCKET": "b", "MODEL_QUEUE_URL": "queue", "DATA": f"{folder}/data", "SCRATCH": f"{folder}/scratch"}))
        source = importlib.util.spec_from_file_location("gpu_server", Path(__file__).parent.parent / "gpu_lab/server.py")
        self.server = importlib.util.module_from_spec(source)
        source.loader.exec_module(self.server)
        self.web = TestClient(self.server.app)

    def ask(self, **body):
        return self.web.post("/invocations", json=body).json()

    def until(self, condition):
        deadline = time.time() + 5
        while not condition():
            self.assertLess(time.time(), deadline)
            time.sleep(0.01)

    def test_page_and_lab_take_turns_and_the_idle_clock_waits_for_both(self):
        server, happened, go = self.server, [], {"queue": threading.Semaphore(0), "lab": threading.Semaphore(0)}
        def process(name):
            happened.append(name)
            go[name].acquire()
        busy = lambda: self.web.get("/ping").json()["status"] == "HealthyBusy"
        with patch.object(server.subprocess, "run", side_effect=lambda command, env: self.assertEqual(env["JOBS_QUEUE_URL"], "queue") or process("queue") or SimpleNamespace(returncode=0)), \
                patch.object(server, "_job", side_effect=lambda *a: process("lab") or 0):
            self.assertFalse(busy())
            self.ask(op="queue")
            self.until(lambda: happened == ["queue"])
            self.ask(op="start", id="1", name="n", prefix="p")
            self.ask(op="queue")                                   # a job that came while the worker was finishing
            go["queue"].release()
            self.until(lambda: happened == ["queue", "queue"])     # the page goes first
            self.assertTrue(busy())
            go["queue"].release()
            self.until(lambda: happened[2:] == ["lab"])
            self.ask(op="queue")
            time.sleep(0.05)
            self.assertEqual(len(happened), 3)                     # the lab job has the GPU
            go["lab"].release()
            self.until(lambda: happened[3:] == ["queue"])
            self.assertEqual(self.ask(op="status", id="1")["state"], "done")
            go["queue"].release()
            self.until(lambda: not busy())


WAKE = modeling.wake

if __name__ == "__main__":
    unittest.main()
