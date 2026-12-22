"""Offline regression tests for queued automatic production and recovery.

Run: PYTHONPATH=backend .venv/bin/python -m unittest discover -s backend/tests -v
"""
import asyncio
import io
import json
import os
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ["AWS_ACCESS_KEY_ID"] = "offline-test"
os.environ["AWS_SECRET_ACCESS_KEY"] = "offline-test"
os.environ["AWS_EC2_METADATA_DISABLED"] = "true"

import httpx
import openai
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient
from pydantic import ValidationError

import agent
import app
import worker
from studiomaker import astra, catalog, claude, config, director, models, pipeline, remote, store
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

    def test_claude_refusal_uses_fallback_model(self):
        replies = [SimpleNamespace(stop_reason=r, content=[]) for r in ("refusal", "end_turn")]
        with patch.object(claude, "_stream", side_effect=replies) as stream:
            claude.complete(system="s", messages=[])
        self.assertEqual([c.args[0] for c in stream.call_args_list], list(claude.MODELS))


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
        self.assertEqual(len(catalog.TEMPLATES), 33)
        self.assertEqual(len(catalog.TEMPLATE_BY_ID), len(catalog.TEMPLATES))
        for template in catalog.TEMPLATES:
            with self.subTest(template=template.id):
                board = Storyboard.model_validate(template.storyboard)
                self.assertEqual(len(board.shots), template.shots)
                self.assertEqual(board.aspect_ratio, template.aspect_ratio)
                self.assertIn(template.style_id, catalog.STYLE_BY_ID)
                self.assertTrue(all(s.scene.strip() and s.narration.strip() for s in board.shots))

    def test_no_narration_clears_all_voice_lines(self):
        plan = sample_plan(narration=False)
        self.assertTrue(all(s.narration == "" for s in plan.storyboard.shots))

    def test_voice_is_matched_to_language(self):
        plan = sample_plan(voice="Matthew")
        self.assertEqual(plan.voice, "Zhiyu")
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

    def test_output_preferences_survive_automatic_choices(self):
        with patch.object(claude, "parse", return_value=sample_plan(narration=False)) as parse:
            board, settings = director.plan_video("无旁白睡前故事", store.RenderSettings(resolution="720p", fps=24, quality="standard"))
        self.assertEqual((settings.resolution, settings.fps, settings.quality), ("720p", 24, "standard"))
        self.assertFalse(settings.narration)
        self.assertEqual(board.style_id, "papercut")
        self.assertIn("无旁白睡前故事", parse.call_args.kwargs["messages"][0]["content"])


class ProductionTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.jobs = {}
        self.updates = []
        self.sqs = self.stack.enter_context(patch.object(pipeline, "_sqs"))
        self.s3 = self.stack.enter_context(patch.object(pipeline, "_s3"))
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

    def rendered(self, job, index, work):
        self.update_shot(job.id, index, "done")
        return work / f"segment_{index}.mp4"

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
        def render(saved_job, index, work):
            self.assertTrue(self.jobs[job.id].storyboard.shots)
            self.assertEqual(saved_job.settings.voice, "Zhiyu")
            return self.rendered(saved_job, index, work)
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
        def fail_one(saved_job, index, work):
            if index == 1:
                raise RuntimeError("renderer failed")
            return self.rendered(saved_job, index, work)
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
                                  SimpleNamespace(errors=[], keyframes=[(0.0, b"jpeg")])]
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
