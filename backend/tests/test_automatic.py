"""Offline regression tests for queued automatic production and recovery.

Run: PYTHONPATH=backend .venv/bin/python -m unittest discover -s backend/tests -v
"""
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

from fastapi.testclient import TestClient
from pydantic import ValidationError

import app
from studiomaker import catalog, claude, director, gpt, llm, pipeline, store
from studiomaker.auth import User, current_user
from studiomaker.errors import ModelError
from studiomaker.storyboard import Storyboard


def sample_plan(**changes):
    values = dict(
        storyboard=Storyboard.model_validate(catalog.TEMPLATE_BY_ID["bedtime-story"].storyboard).model_dump(),
        style_id="papercut", narration=True, voice="Zhiyu", speech_rate=90, subtitles=True,
    )
    values.update(changes)
    return director.VideoPlan.model_validate(values)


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
        with patch.object(director.llm, "parse", return_value=sample_plan(narration=False)) as parse:
            board, settings = director.plan_video("无旁白睡前故事", store.RenderSettings(resolution="720p", fps=24, quality="standard", model="gpt"))
        self.assertEqual(parse.call_args.args, ("gpt",))
        self.assertEqual(settings.model, "gpt")
        self.assertEqual((settings.resolution, settings.fps, settings.quality), ("720p", 24, "standard"))
        self.assertFalse(settings.narration)
        self.assertEqual(board.style_id, "papercut")
        self.assertIn("无旁白睡前故事", parse.call_args.kwargs["messages"][0]["content"])


class ModelTests(unittest.TestCase):
    def test_model_defaults_to_claude_and_rejects_unknown(self):
        self.assertEqual(store.RenderSettings.model_validate({"resolution": "720p"}).model, "claude")
        with self.assertRaises(ValidationError):
            store.RenderSettings(model="other")

    def test_calls_are_routed_to_the_selected_model(self):
        for model, module in [("claude", claude), ("gpt", gpt)]:
            with self.subTest(model=model), patch.object(module, "complete", return_value=("x", [])) as call:
                llm.complete(model, system="s", messages=[])
                call.assert_called_once()

    def test_claude_refusal_uses_fallback_model(self):
        replies = [SimpleNamespace(stop_reason="refusal", content=[]), SimpleNamespace(stop_reason="end_turn", content=[])]
        with patch.object(claude, "_stream", side_effect=replies) as stream:
            claude.complete(system="s", messages=[])
        self.assertEqual([c.args[0] for c in stream.call_args_list], list(claude.MODELS))

    def test_gpt_schema_is_strict(self):
        def walk(node):
            if isinstance(node, dict):
                if isinstance(node.get("properties"), dict) and "type" in node:
                    self.assertEqual(node["required"], list(node["properties"]))
                    self.assertIs(node["additionalProperties"], False)
                for value in node.values():
                    walk(value)
        schema = gpt._strict(director.VideoPlan.model_json_schema())
        walk(schema)
        self.assertIn("title", schema["$defs"]["Storyboard"]["properties"])

    def test_gpt_filtered_reply_is_an_error(self):
        with patch.object(gpt, "_stream", return_value=("", "content_filtered")), self.assertRaises(ModelError):
            gpt.complete(system="s", messages=[])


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
