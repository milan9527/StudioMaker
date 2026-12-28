"""Offline regression tests for queued automatic production and recovery.

Run: PYTHONPATH=backend .venv/bin/python -m unittest discover -s backend/tests -v
"""
import asyncio
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ["AWS_ACCESS_KEY_ID"] = "offline-test"
os.environ["AWS_SECRET_ACCESS_KEY"] = "offline-test"
os.environ["AWS_EC2_METADATA_DISABLED"] = "true"
os.environ["RENDER_POOLS"] = "arn:runtime/first=pool-1,arn:runtime/second=pool-2"
os.environ["TTS_POOLS"] = "arn:runtime/tts=pool-1"

import httpx
import numpy as np
import openai
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient
from pydantic import ValidationError

import agent
import app
import render_agent
import worker
from studiomaker import (astra, cast, catalog, claude, compose, config, director, drama, gpu, lipsync, models, music, narration, pipeline,
                         realistic, remote, render3d, renderer, soundtrack, store, storyboard, synth)
from studiomaker.auth import User, current_user
from studiomaker.storyboard import Storyboard


def sample_plan(**changes):
    values = dict(
        storyboard=Storyboard.model_validate(catalog.TEMPLATE_BY_ID["bedtime-story"].storyboard).model_dump(),
        style_id="papercut", narration=True, voice="Zhiyu", speech_rate=90, subtitles=True,
    )
    values.update(changes)
    return director.VideoPlan.model_validate(values)


class ModelTests(unittest.TestCase):
    def test_ids_from_earlier_releases_use_current_models(self):
        for old, new in [("anthropic.claude-opus-5-5", models.ModelId.CLAUDE), ("claude", models.ModelId.CLAUDE),
                         ("openai.gpt-6.3-astra", models.ModelId.ASTRA), ("gpt", models.ModelId.ASTRA)]:
            with self.subTest(old=old):
                self.assertEqual(store.RenderSettings.model_validate({"model": old}).model, new)
        with self.assertRaises(ValidationError):
            store.RenderSettings(model="other")

    def test_errors_inside_a_stream_are_retried(self):
        def error(kind):
            response = httpx.Response(200, request=httpx.Request("POST", "https://example.com"))
            return claude.anthropic.APIStatusError(kind, response=response, body={"type": "error", "error": {"type": kind}})
        self.assertTrue(claude._retryable(error("internalServerException")))
        self.assertFalse(claude._retryable(error("invalid_request_error")))

    def test_claude_refusal_uses_fallback_model(self):
        replies = [SimpleNamespace(stop_reason=r, content=[]) for r in ("refusal", "end_turn")]
        with patch.object(claude, "_stream", side_effect=replies) as stream:
            claude.complete(system="s", messages=[])
        self.assertEqual([c.args[0] for c in stream.call_args_list], list(claude.MODELS))


class RealisticTests(unittest.TestCase):
    def test_scene_scripts_are_limited_to_scene_building(self):
        fine = ("import bmesh\nfrom mathutils import noise\nfor _ in range(3):\n"
                "    bpy.ops.mesh.primitive_cube_add(size=1)\nkit.asset('croissant')\n"
                "bpy.context.object.modifiers.new('b', 'BEVEL').width = 0.01")
        self.assertEqual(render3d.check_script(fine), [])
        for code in ["import os", "from bpy import app", "open('/etc/passwd')", "().__class__", "getattr(bpy, 'x')",
                     "bpy.ops.wm.save_mainfile()", "o = bpy.ops\no.wm", "bpy.data.libraries.load('x')",
                     "bpy.data.texts.new('x').as_module()", "kit.Path('/')", "kit._load('x')", "import bpy.ops as o",
                     "obj.driver_add('location')", "class A(bpy.types.Operator): pass", "x = ("]:
            with self.subTest(code=code):
                self.assertTrue(render3d.check_script(code))

    @unittest.skipUnless(sys.platform == "linux", "seccomp is Linux only")
    def test_sandbox_blocks_the_network_but_not_local_sockets(self):
        code = ("import ctypes, os, socket\n"
                "def tried(call):\n"
                "    try: call(); return 'ok'\n"
                "    except PermissionError: return 'denied'\n"
                "print(tried(lambda: socket.socket(socket.AF_INET)), tried(lambda: socket.socket(socket.AF_INET6)),"
                " tried(lambda: socket.socket(socket.AF_NETLINK, socket.SOCK_RAW)), tried(lambda: socket.socket(socket.AF_UNIX)),"
                " tried(lambda: os.listdir('/')), ctypes.CDLL(None).ptrace(0, 0, 0, 0))")
        run = subprocess.run([sys.executable, str(render3d.BLENDER_DIR / "sandbox.py"), sys.executable, "-c", code],
                             capture_output=True, text=True, check=True)
        self.assertEqual(run.stdout.split(), ["denied", "denied", "denied", "ok", "ok", "-1"])

    def test_prompt_lists_kit_and_assets(self):
        self.assertIn("kit.camera(keys", realistic.SYSTEM_PROMPT)
        self.assertIn("croissant", realistic.SYSTEM_PROMPT)
        self.assertNotIn("kit._", realistic.SYSTEM_PROMPT)

    def test_storyboards_get_the_live_action_brief_only_for_the_realistic_style(self):
        board = Storyboard.model_validate(catalog.TEMPLATE_BY_ID["real-moon"].storyboard)
        for brief, expected in [(dict(style_id="realistic"), True), (dict(template_id="real-moon"), True),
                                (dict(style_id="flat"), False)]:
            with self.subTest(brief=brief), patch.object(claude, "parse", return_value=board.model_copy(deep=True)) as parse:
                storyboard.generate_storyboard(storyboard.Brief(idea="月球", **brief))
                self.assertEqual(storyboard.REALISTIC_PROMPT in parse.call_args.kwargs["system"], expected)

    def test_style_is_hidden_without_a_gpu_renderer(self):
        code = "from studiomaker import catalog; print(len(catalog.TEMPLATES), 'realistic' in catalog.STYLE_BY_ID)"
        env = {**os.environ, "RENDER_POOLS": "", "TTS_POOLS": "", "PYTHONPATH": str(Path(app.__file__).parent)}
        out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.strip(), "33 False")


class GpuRendererTests(unittest.TestCase):
    """The worker's client against the real agent, with AgentCore, S3 and Blender replaced."""

    def setUp(self):
        self.agent = TestClient(render_agent.app)
        self.sessions, self.stored = [], {}
        self.fail_first = 0

        def invoke(**request):
            self.sessions.append((request["agentRuntimeArn"], request["runtimeSessionId"]))
            if self.fail_first:
                self.fail_first -= 1
                raise ClientError({"Error": {"Code": "RuntimeClientError", "Message": "no capacity"}}, "InvokeAgentRuntime")
            reply = self.agent.post("/invocations", json=json.loads(request["payload"]))
            reply.raise_for_status()
            return {"response": io.BytesIO(reply.content)}

        s3 = SimpleNamespace(put_object=lambda Bucket, Key, Body, **k: self.stored.update({Key: Body}),
                             get_object=lambda Bucket, Key: {"Body": io.BytesIO(self.stored[Key])},
                             upload_file=lambda path, bucket, key: self.stored.update({key: Path(path).read_bytes()}),
                             download_file=lambda bucket, key, path: Path(path).write_bytes(self.stored[key]))
        for target in (patch.object(gpu, "_runtime"), patch.object(realistic, "_s3", s3),
                       patch.object(render_agent.boto3, "client", return_value=s3), patch.object(gpu.time, "sleep")):
            mock = target.start()
            self.addCleanup(target.stop)
            if target.attribute == "_runtime":
                self.runtime = mock
        self.runtime.invoke_agent_runtime.side_effect = invoke
        self.gpu = realistic.Renderer("20261223-000000-abc-0", "work/20261223-000000-abc/render")

    def test_stills_and_clip_round_trip(self):
        self.fail_first = 1     # the first pool is sold out
        self.gpu.library = "SHARED = 1"
        with patch.object(render3d, "stills", return_value=([], [(0.1, b"one"), (2.5, b"two")])), \
                patch.object(render3d, "render", side_effect=lambda *a, **k: a[4].write_bytes(b"clip") and []), \
                tempfile.TemporaryDirectory() as folder:
            self.assertEqual(self.gpu.stills("code", 5, 1280, 720), ([], [(0.1, b"one"), (2.5, b"two")]))
            out = Path(folder) / "shot.mp4"
            self.assertEqual(self.gpu.render("code", 5, 1280, 720, out, fps=30, quality="fine"), [])
            self.assertEqual(out.read_bytes(), b"clip")
        (first, failed), *rest = self.sessions
        self.assertEqual((first, {arn for arn, _ in rest}), ("arn:runtime/first", {"arn:runtime/second"}))
        self.assertEqual({session for _, session in rest}, {self.gpu.session})   # one instance for the whole shot
        self.assertTrue(33 <= len(self.gpu.session) <= 100)
        release = self.runtime.delete_capacity_provider_session.call_args
        self.assertEqual(release.kwargs, {"capacityProviderId": "pool-1", "sessionId": failed})
        self.assertTrue(all(key.startswith("work/20261223-000000-abc/render/") for key in self.stored))
        self.assertEqual(self.agent.get("/ping").json(), {"status": "Healthy"})

    def test_script_errors_are_returned_and_crashes_raise(self):
        self.assertTrue(self.gpu.stills("import os", 5, 1280, 720)[0])
        with patch.object(render3d, "stills", side_effect=RuntimeError("disk full")), \
                self.assertRaisesRegex(RuntimeError, "disk full"):
            self.gpu.stills("code", 5, 1280, 720)

    def test_close_deletes_the_instance_session(self):
        self.gpu.close()
        self.runtime.delete_capacity_provider_session.assert_not_called()    # nothing was started
        self.gpu._ensure_started()
        self.gpu.close()
        self.assertEqual(self.runtime.delete_capacity_provider_session.call_args.kwargs,
                         {"capacityProviderId": "pool-1", "sessionId": self.gpu.session})


class NarrationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work, self.stored = Path(folder.name), {}
        self.board = Storyboard.model_validate(catalog.TEMPLATE_BY_ID["bedtime-story"].storyboard)

        def download(bucket, key, path):
            if key not in self.stored:
                raise ClientError({"Error": {"Code": "404"}}, "HeadObject")
            Path(path).write_bytes(self.stored[key])

        s3 = SimpleNamespace(download_file=download, upload_file=lambda path, bucket, key: self.stored.update(
            {key: Path(path).read_bytes()}))
        self.addCleanup(patch.stopall)
        self.polly = patch.object(narration.tts, "synthesize", return_value=Path("polly.mp3")).start()
        patch.object(narration, "_s3", s3).start()
        patch.object(narration.compose, "probe_duration", return_value=2.0).start()
        patch.object(narration, "master", lambda source, target, rate, loudness: target.write_bytes(source.read_bytes())).start()
        self.session = patch.object(narration.gpu, "Session").start()

    def speak(self, lines):
        for i, line in enumerate(lines):
            self.stored[f"out/{i}"] = line["text"].encode()
        return {"files": [{"key": f"out/{i}"} for i in range(len(lines))]}

    def test_chinese_is_spoken_on_the_gpu_in_one_task_and_kept_for_retries(self):
        self.session.return_value.run.side_effect = self.speak
        settings = store.RenderSettings()
        voice = narration.Narration("job", self.board, settings, [0, 1, 2], self.work)
        self.assertEqual(voice.speech(1).path.read_text(), self.board.shots[1].narration)
        lines = self.session.return_value.run.call_args.kwargs["lines"]
        self.assertEqual({(line["voice"], line["language"]) for line in lines}, {("sleep-female", "Chinese")})
        self.session.return_value.close.assert_called_once()
        again = narration.Narration("job", self.board, settings, [1], self.work)
        self.assertEqual(again.speech(1).path.read_text(), self.board.shots[1].narration)
        self.session.return_value.run.assert_called_once()
        self.polly.assert_not_called()

    def test_polly_takes_over_when_the_gpu_fails(self):
        self.session.return_value.run.side_effect = RuntimeError("no capacity")
        voice = narration.Narration("job", self.board, store.RenderSettings(voice="doc-male"), [0], self.work)
        self.assertEqual(voice.speech(0).path, Path("polly.mp3"))
        self.assertEqual(self.polly.call_args.kwargs["voice"], "auto")
        self.session.return_value.close.assert_called_once()

    def test_other_languages_and_polly_voices_do_not_start_a_gpu(self):
        english = self.board.model_copy(update={"language": "en-US"})
        for board, name in [(english, "auto"), (self.board, "Zhiyu")]:
            voice = narration.Narration("job", board, store.RenderSettings(voice=name), [0], self.work)
            self.assertEqual(voice.speech(0).path, Path("polly.mp3"))
        self.session.assert_not_called()

    def test_voice_is_the_users_then_the_storyboards_then_the_default(self):
        def chosen(setting="auto", **changes):
            return narration.choose_voice(self.board.model_copy(update=changes), setting)["id"]
        self.assertEqual(chosen("Zhiyu"), "Zhiyu")
        self.assertEqual(chosen("UncleFu"), "doc-male")          # id from an earlier release
        self.assertEqual(chosen(), "sleep-female")               # cast for this template
        self.assertEqual(chosen(voice=""), "elegant-female")
        self.assertEqual(chosen(voice="", voice_gender="male"), "doc-male")
        self.assertEqual(chosen(language="en-US"), "Ruth")       # the cast voice does not speak English

    def test_characters_models_skip_are_spelled_out(self):
        self.assertEqual(narration.spoken("一八六〇年"), "一八六零年")

    def test_every_designed_voice_is_complete(self):
        folder = Path(catalog.__file__).parent / "voices"
        voices = json.loads((folder / "voices.json").read_text(encoding="utf-8"))
        self.assertEqual({v["id"] for v in voices} | {f"{v['id']}.{e}" for v in voices for e in v.get("takes", {})},
                         {f.stem for f in folder.glob("*.flac")})
        for v in voices:
            if v.get("role"):
                self.assertEqual({"calm", *v["takes"]}, set(storyboard.EMOTIONS))
        self.assertTrue(all(v["says"] and v["description"] for v in voices))
        self.assertLessEqual({t.storyboard["voice"] for t in catalog.TEMPLATES if t.kind != "drama"}, {v["id"] for v in voices})
        self.assertLessEqual({c["voice"] for t in catalog.TEMPLATES for c in t.storyboard.get("characters", [])}, {v["id"] for v in voices if v.get("role")})


class WorkerTests(unittest.TestCase):
    def run_worker(self, polls):
        polls = iter(polls)
        events = []

        def receive(**kwargs):
            self.assertEqual(kwargs["VisibilityTimeout"], worker.LEASE_SECONDS)
            batch = next(polls)
            if batch == "stop":
                worker.stopping = True
                return {}
            if batch == "stop+job":
                worker.stopping, batch = True, "late"
            return {"Messages": [{"Body": json.dumps({"job_id": batch}), "ReceiptHandle": batch}]} if batch else {}

        with patch.object(worker, "stopping", False), patch.object(worker, "sqs") as sqs, \
                patch.object(worker.signal, "signal"), \
                patch.object(worker, "set_scale_in_protection", side_effect=lambda on: events.append(on)), \
                patch.object(worker.pipeline, "run_job", side_effect=events.append):
            sqs.receive_message.side_effect = receive
            worker.main()
        return events, sqs

    def test_protection_is_kept_between_back_to_back_jobs(self):
        events, _ = self.run_worker(["a", "b", None, "stop"])
        self.assertEqual(events, [True, "a", True, "b", False])

    def test_on_the_modelling_gpu_the_worker_ends_with_the_queue(self):
        with patch.object(worker.config, "UNTIL_EMPTY", True):
            events, _ = self.run_worker(["a", "b", None])          # another poll would fail
        self.assertEqual([e for e in events if isinstance(e, str)], ["a", "b"])

    def test_job_received_while_stopping_is_returned_to_the_queue(self):
        events, sqs = self.run_worker(["stop+job"])
        self.assertEqual(events, [])
        self.assertEqual(sqs.change_message_visibility.call_args.kwargs["VisibilityTimeout"], 0)
        sqs.delete_message.assert_not_called()


class AgentCoreTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(agent.app)
        self.arn = "arn:aws:bedrock-agentcore:us-east-1:123456789012:runtime/test"
        self.args = dict(system="画面", messages=[{"role": "user", "content": "纸飞机"}], effort="high")

    def round_trip(self, **request):
        self.assertEqual(request["agentRuntimeArn"], self.arn)
        self.assertEqual(request["accept"], "text/event-stream")
        # AgentCore and ECS run in separate containers with different environments.
        with patch.object(config, "AGENT_RUNTIME_ARN", ""):
            response = self.client.post("/invocations", json=json.loads(request["payload"]))
        response.raise_for_status()
        self.assertTrue(response.headers["content-type"].startswith("text/event-stream"))
        return {"response": io.BytesIO(response.content)}

    def test_remote_models(self):
        plan = sample_plan()
        answer = ("HTML", [{"type": "text", "text": "HTML"}])
        with patch.object(config, "AGENT_RUNTIME_ARN", self.arn), \
                patch.object(remote.runtime, "invoke_agent_runtime", side_effect=self.round_trip) as invoke, \
                patch.object(astra, "parse", return_value=plan) as parse, \
                patch.object(claude, "complete", return_value=answer) as complete:
            model = models.provider(models.ModelId.ASTRA)
            self.assertEqual(model.parse(output_format=director.VideoPlan, **self.args), plan)
            parse.assert_called_once_with(output_format=director.VideoPlan, **self.args)
            self.assertEqual(models.provider(models.ModelId.CLAUDE).complete(**self.args), answer)
            complete.assert_called_once_with(**self.args)
            self.assertEqual(len({call.kwargs["runtimeSessionId"] for call in invoke.call_args_list}), 2)

    def test_busy_during_stream(self):
        async def check():
            request = agent.Invocation(model=models.ModelId.ASTRA, stream=True, **self.args)
            with patch.object(agent, "_run", return_value={"result": "ok"}):
                response = await agent.invoke(request)
                self.assertEqual((await agent.ping())["status"], "HealthyBusy")
                events = [chunk async for chunk in response.body_iterator]
                self.assertEqual(remote._decode_response(b"".join(events)), {"result": "ok"})
                self.assertEqual((await agent.ping())["status"], "Healthy")
        asyncio.run(check())

    def test_heartbeat_until_result(self):
        async def check():
            future = asyncio.get_running_loop().create_future()
            events = agent._events(future)
            with patch.object(agent, "HEARTBEAT_SECONDS", 0):
                first = await anext(events)
                second = await anext(events)
            self.assertTrue(first.startswith(b":"))
            self.assertEqual(first, second)
            result = {"result": ["a\nb", "画面"]}
            future.set_result(result)
            self.assertEqual(remote._decode_response(first + second + await anext(events)), result)
            with self.assertRaises(StopAsyncIteration):
                await anext(events)
        asyncio.run(check())

    def test_legacy_json_and_interrupted_stream(self):
        with patch.object(astra, "complete", return_value=("ok", "ok")):
            response = self.client.post("/invocations", json=dict(model=models.ModelId.ASTRA, **self.args))
        self.assertEqual(remote._decode_response(response.content), {"result": ["ok", "ok"]})
        for raw in [b"", b": keep-alive\n\n", b"data: {}\n\ndata: {}\n\n", b"{}"]:
            with self.assertRaises(models.ModelError):
                remote._decode_response(raw)

    def test_timeout_message(self):
        error = ClientError({"Error": {"Code": "RuntimeClientError",
                                       "Message": "Runtime initialization time exceeded."}}, "InvokeAgentRuntime")
        with patch.object(remote.runtime, "invoke_agent_runtime", side_effect=error):
            with self.assertRaisesRegex(models.ModelError, "首次响应超时"):
                remote.RemoteModel(models.ModelId.ASTRA).complete(**self.args)

    def test_errors_and_unsupported_formats(self):
        with patch.object(config, "AGENT_RUNTIME_ARN", self.arn), \
                patch.object(remote.runtime, "invoke_agent_runtime", side_effect=self.round_trip), \
                patch.object(astra, "complete", side_effect=models.ModelError("拒绝访问")):
            with self.assertRaisesRegex(models.ModelError, "拒绝访问"):
                remote.RemoteModel(models.ModelId.ASTRA).complete(**self.args)
        response = self.client.post("/invocations", json=dict(
            model=models.ModelId.ASTRA, output_format="Unknown", **self.args))
        self.assertEqual(response.status_code, 422)


class DirectorTests(unittest.TestCase):
    def test_catalog_has_unique_complete_templates(self):
        self.assertEqual(len(catalog.TEMPLATES), 47)
        self.assertEqual(len(catalog.TEMPLATE_BY_ID), len(catalog.TEMPLATES))
        for template in catalog.TEMPLATES:
            with self.subTest(template=template.id):
                board = Storyboard.model_validate(template.storyboard)
                self.assertEqual(len(board.shots), template.shots)
                self.assertEqual(board.aspect_ratio, template.aspect_ratio)
                self.assertIn(template.style_id, catalog.STYLE_BY_ID)
                self.assertTrue(all(s.scene.strip() and (template.kind == "drama" or s.narration.strip()) for s in board.shots))

    def test_no_narration_clears_all_voice_lines(self):
        plan = sample_plan(narration=False)
        self.assertTrue(all(s.narration == "" for s in plan.storyboard.shots))

    def test_voice_is_matched_to_language(self):
        plan = sample_plan(voice="Matthew")
        self.assertEqual(plan.voice, "elegant-female")
        self.assertEqual(plan.storyboard.voice_gender, "female")

    def test_invalid_plans_cannot_start_rendering(self):
        for field, value in [("style_id", "unknown"), ("speech_rate", 200)]:
            with self.subTest(field=field), self.assertRaises(ValidationError):
                sample_plan(**{field: value})
        board = sample_plan().storyboard.model_dump()
        for update in [{"shots": []}, {"shots": board["shots"] * 3}, {"storyline": ""},
                       {"language": "unknown"}, {"shots": [{"scene": "", "narration": "hello"}]}]:
            with self.subTest(update=update), self.assertRaises(ValidationError):
                sample_plan(storyboard={**board, **update})

    def test_whitespace_requirements_are_rejected(self):
        with self.assertRaises(ValidationError):
            director.AutomaticRequest(idea="   ")

    def test_chosen_look_is_enforced(self):
        for look, answer, expected, offered in [
                ("auto", "realistic", "realistic", {"realistic", "papercut"}), ("auto", "papercut", "papercut", {"realistic", "papercut"}),
                ("realistic", "papercut", "realistic", {"realistic"}), ("animation", "papercut", "papercut", {"papercut"}),
                ("animation", "realistic", None, {"papercut"})]:
            with self.subTest(look=look, answer=answer), \
                    patch.object(claude, "parse", return_value=sample_plan(style_id=answer)) as parse:
                board, _ = director.plan_video("故事", store.RenderSettings(look=look))
                styles = {s["id"] for s in json.loads(parse.call_args.kwargs["messages"][0]["content"])["styles"]}
                self.assertEqual(styles & {"realistic", "papercut"}, offered)
                self.assertEqual(catalog.is_realistic(board.style_id), expected == "realistic")
                if expected:
                    self.assertEqual(board.style_id, expected)
                self.assertEqual(storyboard.REALISTIC_PROMPT in parse.call_args.kwargs["system"], look != "animation")

    def test_chosen_voice_reaches_the_plan(self):
        with patch.object(claude, "parse", return_value=sample_plan(voice="gentle-female")) as parse:
            _, settings = director.plan_video("故事", store.RenderSettings(voice="doc-male"))
        self.assertEqual(settings.voice, "doc-male")
        voices = json.loads(parse.call_args.kwargs["messages"][0]["content"])["voices"]
        self.assertEqual([v["id"] for v in voices], ["doc-male"])
        self.assertIn("doc-male", parse.call_args.kwargs["system"])
        # The language can still differ when the text demands it; the voice then has to follow
        with patch.object(claude, "parse", return_value=sample_plan(voice="gentle-female")):
            _, settings = director.plan_video("故事", store.RenderSettings(voice="Matthew"))
        self.assertEqual(settings.voice, "gentle-female")

    def test_every_voice_has_a_recorded_preview(self):
        frontend = Path(app.__file__).parents[1] / "frontend"
        for voice in catalog.VOICES:
            self.assertGreater((frontend / voice["sample"].lstrip("/")).stat().st_size, 5000, voice["id"])

    def test_output_preferences_survive_automatic_choices(self):
        with patch.object(claude, "parse", return_value=sample_plan(narration=False)) as parse:
            board, settings = director.plan_video("无旁白睡前故事", store.RenderSettings(resolution="720p", fps=24, quality="standard"))
        self.assertEqual((settings.resolution, settings.fps, settings.quality), ("720p", 24, "standard"))
        self.assertFalse(settings.narration)
        self.assertEqual(board.style_id, "papercut")
        self.assertIn("无旁白睡前故事", parse.call_args.kwargs["messages"][0]["content"])


def drama_board(**changes):
    people = [dict(id="lin", name="林夏", gender="female", voice="role-young-woman", look="woman"),
              dict(id="chen", name="陈屿", gender="male", voice="role-ceo", look="man")]
    values = dict(title="便利店", language="zh-CN", voice_gender="female", aspect_ratio="9:16", design="comic", storyline="重逢",
                  style_id="comic", kind="drama", music="sad", characters=people, shots=[
                      dict(scene="They meet", narration="", seconds=3, ambience="room", lines=[
                          dict(speaker="lin", text="怎么是你？", emotion="surprised", pause=0.5),
                          dict(speaker="chen", text="好久不见。", emotion="tender", pause=0.4)]),
                      dict(scene="A phone lights up", narration="", seconds=2, music="tense")])
    return Storyboard.model_validate({**values, **changes})


STICK_FIGURE = """CAST.lin = (s) => {
  const limb = (name, side, x, y, length, inner = "") => `<g transform="${s.joint(name + side, x, y)}"><rect x="${x - 18}" y="${y - 18}" width="36" height="${length + 36}" rx="18"/>${inner}</g>`;
  const leg = (side, x) => limb("leg", side, x, 560, 200, limb("shin", side, x, 760, 175, limb("foot", side, x, 935, 40)));
  const arm = (side, x) => limb("arm", side, x, 335, 140, limb("fore", side, x, 475, 125, limb("hand", side, x, 600, 30)));
  return `<g>${leg("L", 172)}${leg("R", 226)}<g transform="${s.joint("chest", 200, 545)}">${arm("L", 138)}${arm("R", 262)}<g transform="${s.joint("head", 203, 280)}">
    <circle cx="205" cy="160" r="86" fill="#fcb"/><circle cx="220" cy="150" r="${9 * (1 - s.blink)}" data-e="${s.emotion}"/>${s.mouth(225, 205, 50, "#a44")}</g></g></g>`;
};
CAST.lin.head = { x: 205, y: 160, r: 86 };"""


class SoundTests(unittest.TestCase):
    def test_every_sound_can_be_made(self):
        for name in synth.EFFECTS:
            sound = synth.effect(name)
            self.assertTrue(np.isfinite(sound).all() and 0.02 < abs(sound).max() <= 1, name)
        for name in synth.AMBIENCE:
            self.assertEqual(synth.ambience(name, 1.5).shape, (72000, 2), name)
        for name in music.MOODS:
            self.assertEqual(music.compose(name, 3.5, 1).shape, (168000, 2), name)
        self.assertTrue(np.array_equal(music.compose("warm", 12.0, 3), music.compose.__wrapped__("warm", 12.0, 3)))     # repeatable

    def test_catalog_names_match_the_synthesizer(self):
        self.assertEqual({a["id"] for a in catalog.AMBIENCE}, set(synth.AMBIENCE))
        self.assertTrue(all((Path(catalog.__file__).parents[2] / "frontend" / m["sample"][1:]).stat().st_size > 1000 for m in catalog.MUSIC))
        self.assertLessEqual({t.storyboard["music"] for t in catalog.TEMPLATES}, set(music.MOODS))

    def test_cues_are_read_from_any_source_and_checked(self):
        source = "<!-- sound: knock 1.20 -->\n// sound: pop 0.5\n# sound: nonsense 1\n/* sound: door-slam 9.0 */ sound: click"
        self.assertEqual(soundtrack.cues(source, 5.0), [("pop", 0.5), ("knock", 1.2)])

    def test_music_makes_room_for_speech_and_stops_when_told(self):
        rate = 48000
        speech = np.zeros((10 * rate, 2), np.float32)
        speech[4 * rate:7 * rate] = 0.2 * np.sin(np.arange(3 * rate) * 0.05)[:, None]
        shots = [soundtrack.ShotSound(4, music="warm"), soundtrack.ShotSound(3, music="warm"), soundtrack.ShotSound(3)]
        bed = soundtrack.build(speech, shots)
        level = lambda a, b: float(np.sqrt((bed[int(a * rate):int(b * rate)] ** 2).mean()))
        self.assertGreater(level(2, 3.4), 1.7 * level(4.5, 6.5))
        self.assertLess(level(8.5, 10), 0.001)
        with_effect = soundtrack.build(speech, [soundtrack.ShotSound(10, cues=[("impact", 1.0)])])
        self.assertLess(abs(with_effect[:rate]).max(), 1e-6)
        self.assertGreater(abs(with_effect[rate:rate + 9600]).max(), 0.1)

    def test_a_video_without_sound_plan_is_left_alone(self):
        self.assertEqual(soundtrack.add(Path("a.mp4"), [soundtrack.ShotSound(5)], Path("b.mp4")), Path("a.mp4"))


class DramaTests(unittest.TestCase):
    def test_script_is_repaired_or_rejected(self):
        board = drama_board()
        board.characters[1].voice = "role-young-woman"           # taken, and the wrong gender
        board.shots[0].ambience, board.music = "disco", "polka"
        drama.settle(drama.settle_sound(board))
        voices = [catalog.find_voice(c.voice) for c in board.characters]
        self.assertEqual([v["gender"] for v in voices], ["female", "male"])
        self.assertTrue(all(v["role"] for v in voices))
        self.assertEqual((board.shots[0].ambience, board.music), ("", ""))
        self.assertEqual(drama._punctuate("昨晚八块,今早七块! 用了3,000元?!"), "昨晚八块，今早七块！ 用了3,000元？！")
        for broken in (dict(characters=[]), dict(shots=[dict(scene="x", narration="")]),
                       dict(shots=[dict(scene="x", narration="", lines=[dict(speaker="nobody", text="喂")])])):
            with self.subTest(broken=broken), self.assertRaises(ValueError):
                drama.settle(drama_board(**broken))

    def test_drama_in_another_language_uses_its_voices(self):
        board = drama.settle(drama_board(language="en-US"))
        self.assertEqual(len({c.voice for c in board.characters}), 2)
        self.assertTrue(all(catalog.find_voice(c.voice)["language"] == "en-US" for c in board.characters))

    def test_plan_keeps_the_drama_and_never_path_traces_it(self):
        plan = director.VideoPlan(storyboard=drama_board(), style_id="realistic", narration=False, voice="", speech_rate=100, subtitles=True)
        with patch.object(models, "provider") as provider:
            provider.return_value.parse.return_value = plan
            board, settings = director.plan_video("两个人的短剧", store.RenderSettings(kind="drama", voice="doc-male"))
            request = provider.return_value.parse.call_args.kwargs
        self.assertFalse(catalog.is_realistic(board.style_id))
        self.assertEqual((settings.kind, settings.narration, board.shots[0].lines[0].speaker), ("drama", True, "lin"))
        self.assertIn("SHORT DRAMA", request["system"])
        self.assertIn("role-ceo", request["messages"][0]["content"])
        with patch.object(models, "provider") as provider:
            provider.return_value.parse.return_value = sample_plan()
            with self.assertRaises(models.ModelError):
                director.plan_video("两个人的短剧", store.RenderSettings(kind="drama"))
            director.plan_video("讲解光合作用", store.RenderSettings(kind="narrated"))
            self.assertNotIn("SHORT DRAMA", provider.return_value.parse.call_args.kwargs["system"])

    def test_dialogue_is_joined_with_its_pauses(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)

            def download(bucket, key, path):
                if "dialogue" in key:
                    raise ClientError({"Error": {"Code": "404"}}, "HeadObject")
                with narration.wave.open(path, "wb") as f:
                    f.setnchannels(1), f.setsampwidth(2), f.setframerate(24000)
                    f.writeframes((8000 * np.sin(np.arange(24000) * 0.06)).astype("<i2").tobytes())

            with patch.object(narration, "_s3", SimpleNamespace(download_file=download, upload_file=lambda *a: None)), \
                    patch.object(narration.gpu, "Session") as session:
                session.return_value.run.side_effect = lambda lines: {"files": [{"key": f"out/{i}"} for i in range(len(lines))]}
                voices = narration.Narration("job", drama_board(), store.RenderSettings(), [0, 1], work)
                speech, silent = voices.speech(0), voices.speech(1)
                sent = session.return_value.run.call_args.kwargs["lines"]
            self.assertIsNone(silent)
            self.assertEqual([(line["voice"], line["emotion"]) for line in sent], [("role-young-woman", "surprised"), ("role-ceo", "tender")])
            first, second = speech.lines
            self.assertAlmostEqual(first.start, compose.NARRATION_DELAY + 0.5, 2)
            self.assertAlmostEqual(second.start - first.end, 0.4, 2)
            self.assertAlmostEqual(compose.probe_duration(speech.path), second.end - compose.NARRATION_DELAY, 1)
            stage = lipsync.lines_for_stage(speech, ["lin", "chen"])
            self.assertEqual([line["speaker"] for line in stage["lines"]], ["lin", "chen"])
            self.assertGreater(max(opening for opening, _ in stage["lines"][0]["mouth"]), 0.3)

    def test_mandarin_dialogue_fails_rather_than_sharing_one_voice(self):
        s3 = SimpleNamespace(download_file=lambda *a: (_ for _ in ()).throw(ClientError({"Error": {"Code": "404"}}, "HeadObject")))
        with patch.object(narration, "_s3", s3), patch.object(narration.gpu, "Session") as session:
            session.return_value.run.side_effect = RuntimeError("no capacity")
            with self.assertRaisesRegex(RuntimeError, "角色配音失败"):
                narration.Narration("job", drama_board(), store.RenderSettings(), [0], Path("/tmp")).speech(0)

    def test_mouth_is_closed_in_silence(self):
        voice = np.concatenate([np.zeros(8000), 0.3 * np.sign(np.sin(np.arange(16000) * 2 * np.pi * 180 / 16000)), np.zeros(8000)])
        shapes = lipsync.shapes(voice)
        self.assertEqual(len(shapes), 60)
        self.assertEqual(max(o for o, _ in shapes[:12] + shapes[-8:]), 0)
        self.assertGreater(min(o for o, _ in shapes[20:40]), 0.2)

    def test_actors_move_like_people(self):
        """Feet stay where they stand, knees bend, hands accompany speech and nobody is ever quite still."""
        speech = {"fps": 30, "lines": [{"speaker": "lin", "start": 4.0, "end": 7.0, "emotion": "angry", "mouth": [[0.5, 0.5]] * 90}]}
        script = """(() => { const g = document.createElementNS("http://www.w3.org/2000/svg", "svg"), a = Stage.actor("lin", g), rows = [];
            for (let i = 0; i < 168; i++) { const t = i / 24; a.at(t, { x: 100 + 220 * Math.min(t, 2.5), y: 560, height: 900 });
              const angle = (name) => { const s = Stage.state("lin", t, {}, undefined, { amount: t < 2.5 ? 1 : 0, phase: t * 0.9, swing: 0, tail: 0 }); return s.world[name].angle; };
              rows.push([a.feet[0].x, a.feet[0].up, a.feet[1].x, a.feet[1].up, angle("shinL") - angle("legL"), angle("foreR")]); } return rows; })()"""
        errors, rows = renderer.evaluate(script, cast.setup(STICK_FIGURE, speech, {"lin": "woman"}))
        self.assertEqual(errors, [])
        rows = np.array(rows)
        walk = rows[12:56]
        for foot in (0, 2):
            standing = np.flatnonzero((walk[:-1, foot + 1] < 8) & (walk[1:, foot + 1] < 8))
            self.assertLess(np.median(np.abs(np.diff(walk[:, foot])[standing])) * 24, 0.3 * 220)
        self.assertGreater(np.ptp(walk[:, 4]), 35)                         # degrees of the knee
        self.assertGreater(np.ptp(rows[100:165, 5]), 40)                   # degrees of a forearm while quarrelling
        self.assertGreater(np.ptp(rows[70:90, 5]), 0.1)

    def test_characters_are_checked_in_the_engine(self):
        good = STICK_FIGURE
        errors, sheets = cast.sheets(["lin", "chen"], cast.library([good, good.replace("CAST.lin", "CAST.chen")]))
        self.assertEqual((errors, len(sheets)), ([], 2))
        errors, _ = cast.sheets(["lin"], cast.library([good.replace("s.mouth(225, 205, 50, \"#a44\")", "''").replace("s.blink", "0").replace('limb("fore"', 'limb("arm"')]))
        self.assertIn("CAST.lin does not use s.mouth", errors)
        self.assertIn("CAST.lin ignores s.blink", errors)
        self.assertIn("CAST.lin has no s.joint(...) for foreL, foreR", errors)
        page = """<html><body style="margin:0"><svg width="90" height="160"><rect width="90" height="160" fill="#abc"/><g id="p"></g></svg><script>
            const a = Stage.actor("lin", document.getElementById("p")); window.renderFrame = (t) => a.at(t, { x: 45 + 20 * t, framing: "medium",
            gesture: [[0, "rest"], [0.2, "point"]] });</script></body></html>"""
        with tempfile.TemporaryDirectory() as folder:
            result = renderer.render(page, 0.5, 90, 160, Path(folder) / "a.mp4", fps=8, setup=cast.setup(cast.library([good])))
        self.assertEqual(result.errors, [])


class ProductionTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.jobs = {}
        self.updates = []
        self.sqs = self.stack.enter_context(patch.object(pipeline, "_sqs"))
        self.s3 = self.stack.enter_context(patch.object(pipeline, "_s3"))
        self.s3.get_object.side_effect = ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        self.stack.enter_context(patch.object(pipeline.soundtrack, "add", side_effect=lambda video, shots, out, seed: video))
        self.stack.enter_context(patch.object(pipeline.narration, "Narration"))
        self.stack.enter_context(patch.object(store, "put_job", side_effect=self.put))
        self.stack.enter_context(patch.object(store, "get_job", side_effect=lambda jid: self.jobs[jid].model_copy(deep=True)))
        self.stack.enter_context(patch.object(store, "update_job", side_effect=self.update))
        self.stack.enter_context(patch.object(store, "update_shot", side_effect=self.update_shot))
        self.stack.enter_context(patch.object(store, "list_jobs", side_effect=lambda owner: [
            j.model_copy(deep=True) for j in self.jobs.values() if j.owner == owner]))
        temp = self.stack.enter_context(tempfile.TemporaryDirectory())
        self.stack.enter_context(patch.object(pipeline.config, "WORK_DIR", Path(temp)))
        self.stack.enter_context(patch.object(pipeline.config, "MAX_PARALLEL_SHOTS", 1))
        self.stack.enter_context(patch.object(pipeline.compose, "concat_segments", side_effect=lambda segments, out: out))
        self.stack.enter_context(patch.object(pipeline.compose, "make_thumbnail", side_effect=lambda video, out: out))
        self.stack.enter_context(patch.object(pipeline.compose, "probe_duration", return_value=40.0))

    def put(self, job):
        self.jobs[job.id] = job.model_copy(deep=True)

    def update(self, job_id, **fields):
        self.updates.append(fields)
        data = {**self.jobs[job_id].model_dump(), **fields}
        self.jobs[job_id] = store.Job.model_validate(data)

    def update_shot(self, job_id, index, status, error=None):
        self.jobs[job_id].shots[index] = store.ShotState(status=status, error=error)

    def create(self):
        return pipeline.start_automatic_job("给孩子讲萤火虫的故事", "alice", director.OutputSettings())

    def planned(self, *args):
        plan = sample_plan()
        return plan.storyboard, store.RenderSettings(voice=plan.voice)

    def rendered(self, job, index, work, voice, library="", extra=()):
        self.update_shot(job.id, index, "done")
        return work / f"segment_{index}.mp4"

    def realistic_job(self):
        board = Storyboard.model_validate(catalog.TEMPLATE_BY_ID["real-moon"].storyboard)
        return pipeline.start_job(board, "alice", store.RenderSettings(quality="fine"))

    def test_realistic_shot_is_tested_on_stills_before_the_full_render(self):
        job = self.realistic_job()
        steps = []
        gpu = SimpleNamespace(
            stills=lambda code, *a: steps.append(("stills", code)) or (["boom"] if code == "v1" else [], []),
            render=lambda code, *a, **k: steps.append(("render", code)) or [], close=lambda: steps.append("closed"))
        with patch.multiple(realistic, Renderer=lambda *a: gpu,
                            write_shot=lambda *a, **k: ([], "v1"), fix_errors=lambda m, e, **k: ([], "v2"),
                            review=lambda m, st, **k: ([], None if steps[-1] == ("stills", "v3") else "v3")):
            source = pipeline._animate_realistic(job, 0, 5.0, Path("/tmp/none.mp4"))
            gpu.stills = lambda *a: (_ for _ in ()).throw(RuntimeError("gpu lost"))
            with self.assertRaisesRegex(RuntimeError, "gpu lost"):
                pipeline._animate_realistic(job, 0, 5.0, Path("/tmp/none.mp4"))
        self.assertEqual(steps.pop(), "closed")    # released after failures too
        self.assertEqual(steps, [("stills", "v1"), ("stills", "v2"), ("stills", "v3"), ("render", "v3"), "closed"])
        self.assertEqual(source, "v3")

    def test_drama_draws_its_cast_once_and_gives_it_to_every_shot(self):
        files, seen = {}, []
        self.s3.get_object.side_effect = lambda Bucket, Key: {"Body": io.BytesIO(files[Key])} if Key in files else (_ for _ in ()).throw(
            ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject"))
        self.s3.put_object.side_effect = lambda Bucket, Key, Body, **k: files.update({Key: Body})

        def shot(job, index, work, voice, library="", extra=()):
            seen.append((library, [b["type"] for b in extra]))
            if len(seen) == 1:
                raise RuntimeError("lost")
            return self.rendered(job, index, work, voice)

        with patch.multiple(cast, write=lambda sb, c, *a, **k: ([], f"draw {c.id}"), sheets=lambda ids, code: ([], [b"jpeg"] * len(ids)),
                            review=lambda messages, sheet, *a, **k: ([], None)), \
                patch.multiple(pipeline.studio.sets, write=lambda sb, p, *a, **k: ([], f"draft {p.id}"), layout=lambda code, i: "marks",
                               views=lambda i, code, ratio: ([], [b"jpeg"] * 3),
                               review=lambda messages, views, *a, **k: ([], "better set")), \
                patch.object(pipeline.config, "MAX_PARALLEL_SHOTS", 1), patch.object(pipeline, "_render_shot", side_effect=shot):
            job = pipeline.start_job(drama_board(), "alice", store.RenderSettings())
            pipeline.run_job(job.id)
            self.assertEqual(self.jobs[job.id].status, "failed")
            pipeline.retry_job(self.jobs[job.id])
            pipeline.run_job(job.id)
        self.assertEqual(self.jobs[job.id].status, "done")
        self.assertEqual(len({library for library, _ in seen}), 1)
        for part in ("draw lin", "draw chen", "better set"):
            self.assertIn(part, seen[0][0])
        self.assertEqual(seen[0][1].count("image"), 4)      # two characters, two views of the place
        planned = pipeline.soundtrack.add.call_args.args[1]
        self.assertEqual([(s.music, s.ambience) for s in planned], [("sad", "room"), ("tense", "")])

    def test_shared_set_is_built_once_and_reused_on_retry(self):
        files = {}

        def get(Bucket, Key):
            if Key not in files:
                raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
            return {"Body": io.BytesIO(files[Key])}

        self.s3.get_object.side_effect = get
        self.s3.put_object.side_effect = lambda Bucket, Key, Body, **k: files.update({Key: Body})
        libraries = []

        def shot(job, index, work, voice, library="", extra=()):
            libraries.append(library)
            if len(libraries) == 1:
                raise RuntimeError("gpu lost")
            return self.rendered(job, index, work, voice)

        gpu = SimpleNamespace(stills=lambda *a: ([], []), close=lambda: None)
        with patch.multiple(realistic, Renderer=lambda *a, **k: gpu, review_set=lambda m, st, **k: ([], None)), \
                patch.object(realistic, "write_set", return_value=([], "def preview(): pass")) as write, \
                patch.object(pipeline, "_render_shot", side_effect=shot):
            job = self.realistic_job()
            pipeline.run_job(job.id)
            self.assertEqual(self.jobs[job.id].status, "failed")
            pipeline.retry_job(self.jobs[job.id])
            pipeline.run_job(job.id)
        self.assertEqual(self.jobs[job.id].status, "done")
        write.assert_called_once()
        self.assertEqual(set(libraries), {"def preview(): pass"})

    def test_video_is_still_made_when_the_shared_set_fails(self):
        self.s3.get_object.side_effect = ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        with patch.object(realistic, "write_set", side_effect=RuntimeError("model down")), \
                patch.object(pipeline, "_render_shot", side_effect=self.rendered) as render:
            job = self.realistic_job()
            pipeline.run_job(job.id)
        self.assertEqual(self.jobs[job.id].status, "done")
        self.assertEqual({call.args[4] for call in render.call_args_list}, {""})

    def test_submission_queues_without_calling_model(self):
        with patch.object(director, "plan_video") as plan:
            job = self.create()
        plan.assert_not_called()
        self.assertEqual(job.status, "queued")
        self.assertEqual(job.shots, [])
        self.assertEqual(job.owner, "alice")
        self.assertEqual(job.requirements, "给孩子讲萤火虫的故事")
        self.sqs.send_message.assert_called_once()

    def test_worker_plans_saves_then_renders(self):
        job = self.create()
        def render(saved_job, index, work, voice, library="", extra=()):
            self.assertTrue(self.jobs[job.id].storyboard.shots)
            self.assertEqual(saved_job.settings.voice, "Zhiyu")
            return self.rendered(saved_job, index, work, voice)
        with patch.object(director, "plan_video", side_effect=self.planned) as plan, \
             patch.object(pipeline, "_render_shot", side_effect=render):
            pipeline.run_job(job.id)
        self.assertEqual(self.jobs[job.id].status, "done")
        self.assertEqual([u["status"] for u in self.updates if "status" in u],
                         ["planning", "rendering", "composing", "done"])
        self.assertIn("/final.mp4", self.jobs[job.id].video_url)
        plan.assert_called_once()

    def test_failed_planning_can_be_retried(self):
        job = self.create()
        with patch.object(director, "plan_video", side_effect=RuntimeError("temporary model error")):
            pipeline.run_job(job.id)
        failed = self.jobs[job.id]
        self.assertEqual(failed.status, "failed")
        self.assertEqual(failed.shots, [])
        retried = pipeline.retry_job(failed)
        self.assertEqual(retried.status, "queued")
        with patch.object(director, "plan_video", side_effect=self.planned), \
             patch.object(pipeline, "_render_shot", side_effect=self.rendered):
            pipeline.run_job(job.id)
        self.assertEqual(self.jobs[job.id].status, "done")

    def test_render_retry_preserves_plan_and_completed_shots(self):
        job = self.create()
        def fail_one(saved_job, index, work, voice, library="", extra=()):
            if index == 1:
                raise RuntimeError("renderer failed")
            return self.rendered(saved_job, index, work, voice)
        with patch.object(director, "plan_video", side_effect=self.planned), \
             patch.object(pipeline, "_render_shot", side_effect=fail_one):
            pipeline.run_job(job.id)
        failed = self.jobs[job.id]
        self.assertEqual(failed.status, "failed")
        expected = failed.storyboard.model_dump()
        pipeline.retry_job(failed)
        self.assertEqual(self.jobs[job.id].shots[0].status, "done")
        self.assertEqual(self.jobs[job.id].shots[1].status, "pending")
        with patch.object(director, "plan_video") as plan, \
             patch.object(pipeline, "_render_shot", side_effect=self.rendered):
            pipeline.run_job(job.id)
        plan.assert_not_called()
        self.assertEqual(self.jobs[job.id].storyboard.model_dump(), expected)
        self.assertEqual(self.jobs[job.id].status, "done")

    def test_queue_failure_is_visible_as_failed(self):
        self.sqs.send_message.side_effect = RuntimeError("queue unavailable")
        with self.assertRaises(RuntimeError):
            self.create()
        self.assertEqual(next(iter(self.jobs.values())).status, "failed")

    def test_manual_selection_and_legacy_job(self):
        app.app.dependency_overrides[current_user] = lambda: User("alice", "alice")
        self.addCleanup(app.app.dependency_overrides.clear)
        client = TestClient(app.app)
        self.assertEqual(client.get("/api/catalog").json()["models"], models.MODELS)
        invalid = client.post("/api/storyboard", json={"idea": "故事", "model": "unknown"})
        self.assertEqual(invalid.status_code, 422)
        with patch.object(astra.client.responses, "create") as create:
            create.return_value.status = "completed"
            create.return_value.output_text = sample_plan().storyboard.model_dump_json()
            board = client.post("/api/storyboard", json={"idea": "故事", "model": models.ModelId.ASTRA})
            self.assertEqual(board.status_code, 200)
            self.assertEqual(create.call_args.kwargs["model"], "us.openai.gpt-6.2-astra")
            self.assertTrue(create.call_args.kwargs["text"]["format"]["strict"])
        job = client.post("/api/jobs", json={"storyboard": board.json(),
                                             "settings": {"model": models.ModelId.ASTRA}}).json()
        self.assertEqual(job["settings"].pop("model"), models.ModelId.ASTRA)
        self.assertEqual(store.Job.model_validate(job).settings.model, models.ModelId.CLAUDE)

    def test_astra_access_denied(self):
        app.app.dependency_overrides[current_user] = lambda: User("alice", "alice")
        self.addCleanup(app.app.dependency_overrides.clear)
        denied = openai.AuthenticationError("unavailable", body=None, response=httpx.Response(
            401, request=httpx.Request("POST", "https://example.com/v1/responses")))
        with patch.object(astra.client.responses, "create", side_effect=denied):
            response = TestClient(app.app).post("/api/storyboard", json={
                "idea": "故事", "model": models.ModelId.ASTRA})
        self.assertEqual(response.status_code, 502)
        self.assertIn("模型访问权限", response.json()["detail"])

    def test_astra_automatic_retry(self):
        app.app.dependency_overrides[current_user] = lambda: User("alice", "alice")
        self.addCleanup(app.app.dependency_overrides.clear)
        response = TestClient(app.app).post("/api/jobs/automatic", json={
            "idea": "故事", "output": {"model": models.ModelId.ASTRA}})
        self.assertEqual(response.status_code, 202)
        jid = response.json()["id"]
        with patch.object(astra.client.responses, "create") as create, \
                patch.object(pipeline, "_render_shot", side_effect=self.rendered):
            create.return_value.status = "incomplete"
            pipeline.run_job(jid)
            self.assertEqual(self.jobs[jid].status, "failed")
            pipeline.retry_job(self.jobs[jid])
            create.return_value.status = "completed"
            create.return_value.output_text = sample_plan().model_dump_json()
            pipeline.run_job(jid)
            self.assertEqual(create.call_count, 2)
            self.assertEqual(self.jobs[jid].status, "done")
            self.assertEqual(self.jobs[jid].settings.model, models.ModelId.ASTRA)

    def test_astra_animation_repair_and_review(self):
        job = pipeline.start_job(sample_plan().storyboard, owner="alice",
                                 settings=store.RenderSettings(model=models.ModelId.ASTRA))
        with patch.object(pipeline.renderer, "render") as render, \
                patch.object(astra.client.responses, "stream") as stream:
            render.side_effect = [SimpleNamespace(errors=["bad frame"]),
                                  SimpleNamespace(errors=[], keyframes=[(0.0, b"jpeg")], strip=b"", strip_step=0)]
            stream.return_value.__enter__.return_value.get_final_response.side_effect = [
                SimpleNamespace(status="completed", output_text=t)
                for t in ("<html>first</html>", "<html>fixed</html>", "APPROVED")]
            self.assertEqual(pipeline._animate(job, 0, 5, Path("unused.mp4")), "<html>fixed</html>")
            self.assertEqual(stream.call_count, 3)
            turns = stream.call_args.kwargs["input"]
            self.assertEqual(turns[-2], {"role": "assistant", "content": "<html>fixed</html>"})
            self.assertEqual(turns[-1]["content"][1]["image_url"], "data:image/jpeg;base64,anBlZw==")

    def test_api_validation_capacity_and_ownership(self):
        app.app.dependency_overrides[current_user] = lambda: User("alice", "alice")
        self.addCleanup(app.app.dependency_overrides.clear)
        client = TestClient(app.app)
        response = client.post("/api/jobs/automatic", json={"idea": "讲一个故事"})
        self.assertEqual(response.status_code, 202)
        jid = response.json()["id"]
        self.assertEqual(client.post("/api/jobs/automatic", json={"idea": " "}).status_code, 422)
        self.assertEqual(client.post("/api/jobs/automatic", json={"idea": "故事", "output": {"fps": 60}}).status_code, 422)
        self.create(); self.create()
        self.assertEqual(client.post("/api/jobs/automatic", json={"idea": "更多故事"}).status_code, 429)
        self.assertEqual(client.delete(f"/api/jobs/{jid}").status_code, 409)
        self.update(jid, status="failed")
        self.create()
        self.assertEqual(client.post(f"/api/jobs/{jid}/retry").status_code, 429)
        app.app.dependency_overrides[current_user] = lambda: User("bob", "bob")
        self.assertEqual(client.get(f"/api/jobs/{jid}").status_code, 404)
        self.assertEqual(client.post(f"/api/jobs/{jid}/retry").status_code, 404)


if __name__ == "__main__":
    unittest.main()
