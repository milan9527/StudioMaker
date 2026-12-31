"""Browser smoke test with fake API responses; never submits a real render job.

Run from the project root: .venv/bin/python scripts/check_frontend.py
Set SM_TEST_BROWSER to an existing Chromium executable if needed.
Set SM_TEST_SITE to verify deployed frontend assets with the same mocked API.
"""
import base64
import copy
import functools
import json
import os
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
os.environ["RENDER_POOLS"] = os.environ["TTS_POOLS"] = "arn=id"   # show the photorealistic templates
from studiomaker import catalog, models, storyboard


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(ROOT / "frontend")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    output = ROOT / "data" / "verification"
    output.mkdir(parents=True, exist_ok=True)
    board = copy.deepcopy(catalog.TEMPLATE_BY_ID["bedtime-story"].storyboard)
    job = dict(id="ui-test", status="queued", mode="automatic", requirements="自定义故事",
               created_at=time.time(), storyboard={**board, "title": "自定义故事", "shots": []},
               shots=[], settings=dict(model=models.ModelId.ASTRA, resolution="720p", fps=24, quality="standard",
                                      narration=True, voice="Zhiyu", speech_rate=90, subtitles=True, subtitle_size="m"),
               error=None, video_url=None, thumbnail_url=None, duration=None)
    submissions = []
    briefs = []
    errors = []
    reject = [True]
    job_reads = []

    def api(route):
        path = urlsplit(route.request.url).path
        if path == "/config.json":
            data = dict(authDomain="https://example.invalid", clientId="test", redirectUri="http://localhost")
        elif path == "/media/app/latest.json":
            data = {"version": "test"}
        elif path == "/api/catalog":
            data = dict(models=models.MODELS, templates=[t.model_dump() for t in catalog.TEMPLATES],
                        styles=[s.model_dump(exclude={"brief"}) for s in catalog.STYLES], voices=catalog.VOICES,
                        music=catalog.MUSIC, ambience=catalog.AMBIENCE,
                        emotions=[{"id": id, "name": name} for id, (name, _) in storyboard.EMOTIONS.items()])
        elif path == "/api/jobs/automatic":
            if reject[0]:
                reject[0] = False
                route.fulfill(status=429, json={"detail": "最多同时制作 3 个视频，请等待完成"})
                return
            submissions.append(route.request.post_data_json)
            data = job
        elif path == "/api/jobs/ui-test/retry":
            job["status"], job["error"] = "queued", None
            data = job
        elif path == "/api/jobs/ui-test":
            job_reads.append(path)
            data = job
        elif path == "/api/jobs":
            data = [job]
        elif path == "/api/figures/options":
            data = dict(ready=[], custom=True, styles=[s.model_dump(exclude={"brief"}) for s in catalog.DRAMA_STYLES])
        elif path == "/api/figures":
            data = []
        elif path == "/api/storyboard":
            briefs.append(route.request.post_data_json)
            data = board
        elif path.endswith(".mp4"):
            route.fulfill(status=204)
            return
        else:
            route.continue_()
            return
        route.fulfill(json=data)

    try:
        with sync_playwright() as playwright:
            launch = {"args": ["--no-sandbox"]}
            if os.getenv("SM_TEST_BROWSER"):
                launch["executable_path"] = os.environ["SM_TEST_BROWSER"]
            browser = playwright.chromium.launch(**launch)
            context = browser.new_context(viewport={"width": 1440, "height": 1000})
            claims = base64.b64encode(json.dumps({"email": "test@example.com"}).encode()).decode()
            token = dict(access_token="test", id_token=f"header.{claims}.signature", expires_at=9999999999999)
            context.add_init_script(
                f"localStorage.setItem('studiomaker_tokens', {json.dumps(json.dumps(token))});"
                "if (!localStorage.getItem('regression_seeded')) {"
                "localStorage.setItem('regression_seeded', '1');"
                f"localStorage.setItem('studiomaker_draft', {json.dumps(json.dumps(dict(creationMode='automatic', idea='量子力学旧草稿', storyboard=board, fromTemplate=None, jobId='ui-test'))) });"
                "}"
                "const originalInterval = window.setInterval;"
                "window.setInterval = (callback, milliseconds) => originalInterval(callback, Math.min(milliseconds, 150));"
            )
            context.route("**/*", api)
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(os.getenv("SM_TEST_SITE", f"http://127.0.0.1:{server.server_port}") + "/")
            expect(page.locator("#btnAutomatic")).to_be_visible()
            expect(page.locator("#briefChips")).to_be_hidden()
            expect(page.locator("#creationTitle")).to_have_text("一句话成片")
            expect(page.locator("#modeAutomatic")).to_be_hidden()
            expect(page.locator("#board")).to_be_hidden()
            expect(page.locator("#idea")).to_have_value("")
            expect(page.locator("#automaticProgress")).to_be_hidden()
            expect(page.locator("#videoSettings")).to_be_hidden()
            assert not job_reads, "An old job must not load on startup"
            expect(page.locator("#view-create .tpl")).to_have_count(0)
            page.screenshot(path=str(output / "automatic-create.png"), full_page=True)
            for width in (320, 390, 768):
                page.set_viewport_size({"width": width, "height": 844})
                assert not page.evaluate("document.documentElement.scrollWidth > window.innerWidth"), width
            page.set_viewport_size({"width": 390, "height": 844})
            page.screenshot(path=str(output / "automatic-create-mobile.png"), full_page=True)
            assert not page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            page.set_viewport_size({"width": 1440, "height": 1000})
            page.locator("#btnOutput").click()
            expect(page.locator("#videoSettings")).to_be_visible()
            page.locator('[data-key="resolution"] [data-value="720p"]').click()
            expect(page.locator("#outputSummary")).to_contain_text("720p")
            page.keyboard.press("Escape")
            expect(page.locator("#videoSettings")).to_be_hidden()
            page.locator("#idea").fill("我自己的一句话创意")
            page.locator("#btnChooseTemplate").click()
            expect(page.locator("#gallery .tpl")).to_have_count(len(catalog.TEMPLATES))
            page.screenshot(path=str(output / "templates-redesign.png"), full_page=True)
            page.locator("#templateSearch").fill("睡前")
            expect(page.locator("#gallery .tpl")).to_have_count(1)
            page.locator("#gallery .tpl").click()
            expect(page.locator("#lookField")).to_be_hidden()
            expect(page.locator("#btnStoryboard")).to_be_visible()
            expect(page.locator("#shots .shot")).to_have_count(5)
            expect(page.locator("#storylineBox")).to_be_visible()
            page.locator("#scene0").fill("保留我编辑过的镜头")
            # A manual template draft must never become the default creation experience on refresh.
            page.reload()
            expect(page.locator("#creationTitle")).to_have_text("一句话成片")
            expect(page.locator("#board")).to_be_hidden()
            expect(page.locator("#idea")).to_have_value("")
            page.locator("#btnChooseTemplate").click()
            page.locator("#btnResumeTemplate").click()
            expect(page.locator("#btnStoryboard")).to_be_visible()
            expect(page.locator("#scene0")).to_have_value("保留我编辑过的镜头")
            expect(page.locator("#btnOutput")).to_be_hidden()
            expect(page.locator("#optModel")).to_have_value(models.ModelId.CLAUDE.value)
            page.locator("#optModel").select_option(models.ModelId.ASTRA.value)
            page.locator('.tabs [data-tab="sound"]').click()
            page.locator("#optLanguage").select_option("ja-JP")
            page.locator("#modeAutomatic").click()
            expect(page.locator("#idea")).to_have_value("")
            expect(page.locator("#board")).to_be_hidden()
            # Even clicking the active Create tab or returning from another tab starts fresh.
            page.locator("#idea").fill("不应自动保留的创意")
            page.locator('.rail [data-view="create"]').click()
            expect(page.locator("#idea")).to_have_value("")
            page.locator("#idea").fill("另一份旧创意")
            page.locator("#btnChooseTemplate").click()
            page.locator('.rail [data-view="create"]').click()
            expect(page.locator("#idea")).to_have_value("")
            expect(page.locator("#optModel")).to_have_value(models.ModelId.CLAUDE.value)
            page.locator("#optModel").select_option(models.ModelId.ASTRA.value)
            page.locator("#idea").fill("给小学生讲光合作用，15秒竖屏，无旁白")
            page.locator("#optLook").select_option("realistic")
            expect(page.locator("#automaticHint")).to_contain_text("30–60 分钟")
            page.locator(".voice-trigger").click()
            page.locator('#voiceList [data-preview="doc-male"]').click()
            expect(page.locator('#voiceList [data-preview="doc-male"]')).to_have_attribute("aria-pressed", "true")
            page.wait_for_timeout(800)
            expect(page.locator(".toast.err", has_text="试听")).to_have_count(0)      # the recording loads and plays
            page.locator('#voiceList input[value="doc-male"]').check()
            page.screenshot(path=str(output / "voice-picker.png"))
            page.locator("#voiceClose").click()
            expect(page.locator(".voice-trigger")).to_contain_text("纪录片男声")
            page.screenshot(path=str(output / "automatic-look.png"))
            page.locator("#btnAutomatic").click()
            expect(page.locator(".toast.err").last).to_contain_text("最多同时制作")
            expect(page.locator("#btnAutomatic")).to_be_enabled()
            page.locator("#btnAutomatic").click()
            expect(page.locator("#automaticProgress")).to_be_visible()
            expect(page.locator("#board")).to_be_hidden()
            expect(page.locator("#btnAutomatic")).to_be_disabled()
            assert len(submissions) == 1
            assert set(submissions[0]) == {"idea", "output"}  # previously selected template must not leak
            assert set(submissions[0]["output"]) == {"model", "kind", "look", "voice", "music", "sounds", "resolution", "fps", "quality", "actors"}
            assert submissions[0]["output"]["voice"] == "doc-male"
            assert submissions[0]["output"]["look"] == "realistic"
            assert submissions[0]["output"]["model"] == models.ModelId.ASTRA
            expect(page.locator("#optModel")).to_be_disabled()

            # Refresh starts empty even with a submitted job. Only explicitly opening the
            # library item resumes it; the server-side job continues independently.
            page.reload()
            expect(page.locator("#idea")).to_have_value("")
            expect(page.locator("#automaticProgress")).to_be_hidden()
            expect(page.locator("#board")).to_be_hidden()
            page.locator('.rail [data-view="library"]').click()
            page.locator("#works .work").click()
            page.locator("#dlgOpen").click()
            expect(page.locator("#automaticProgress")).to_be_visible()
            expect(page.locator("#boardEmpty")).to_be_hidden()
            job["status"] = "planning"
            expect(page.locator("#automaticStatus")).to_contain_text("编排")
            job["status"], job["error"] = "failed", "测试规划失败"
            expect(page.locator("#btnPlanRetry")).to_be_visible()
            page.locator("#optModel").select_option(models.ModelId.CLAUDE.value)
            expect(page.locator("#btnPlanRetry")).to_contain_text("GPT-6.2 Astra")
            page.locator("#btnPlanRetry").click()
            expect(page.locator("#optModel")).to_have_value(models.ModelId.ASTRA.value)
            expect(page.locator("#automaticStatus")).to_contain_text("排队")
            job.update(status="rendering", storyboard=board, shots=[{"status": "voice"} for _ in board["shots"]])
            expect(page.locator("#board")).to_be_visible()
            expect(page.locator("#shots .shot")).to_have_count(5)
            expect(page.locator("#creativeChoices")).to_contain_text("知语")
            expect(page.locator("#scene0")).to_be_disabled()
            timeout = "AgentCore 请求失败：" + "x" * 130 + "Runtime initialization time exceeded."
            job.update(status="failed", error="shot 1: " + timeout,
                       shots=[{"status": "failed", "error": timeout} for _ in board["shots"]])
            expect(page.locator("#statusLine")).to_have_text(
                "失败：镜头 1、2、3、4、5：AgentCore 等待模型首次响应超时，请重试")
            page.locator("#btnRetry").click()
            expect(page.locator("#automaticStatus")).to_contain_text("排队")
            job["error"] = None
            job.update(status="done", video_url="/media/test.mp4", duration=40.0,
                       shots=[{"status": "done"} for _ in board["shots"]])
            expect(page.locator("#result")).to_be_visible()
            expect(page.locator("#scene0")).to_be_enabled()
            expect(page.locator("#download")).to_have_attribute("href", "/media/test.mp4")
            page.locator(".toast").evaluate_all("(nodes) => nodes.forEach((node) => node.remove())")
            page.screenshot(path=str(output / "automatic-result.png"), full_page=True)

            page.locator('.rail [data-view="library"]').click()
            page.locator("#works .work").click()
            page.locator("#dlgOpen").click()
            expect(page.locator("#idea")).to_have_value("自定义故事")
            expect(page.locator("#creationTitle")).to_have_text("一句话成片")
            expect(page.locator("#modeAutomatic")).to_be_hidden()
            page.set_viewport_size({"width": 390, "height": 844})
            page.screenshot(path=str(output / "automatic-mobile.png"), full_page=True)
            overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            assert not overflow, "Page overflows at phone width"
            page.locator('.rail [data-view="create"]').click()
            expect(page.locator("#idea")).to_have_value("")
            expect(page.locator("#board")).to_be_hidden()
            # Migrate old releases: manual drafts, drafts without a mode, and an automatic
            # mode toggled over an unchanged template all require explicit restoration.
            for legacy_mode in ("manual", None, "automatic"):
                page.evaluate("""(mode) => {
                    const draft = JSON.parse(localStorage.getItem('studiomaker_template_draft'));
                    if (mode === null) delete draft.creationMode; else draft.creationMode = mode;
                    localStorage.setItem('studiomaker_draft', JSON.stringify(draft));
                    localStorage.removeItem('studiomaker_template_draft');
                }""", legacy_mode)
                page.reload()
                expect(page.locator("#creationTitle")).to_have_text("一句话成片")
                expect(page.locator("#idea")).to_have_value("")
                expect(page.locator("#board")).to_be_hidden()
                page.locator("#btnChooseTemplate").click()
                page.locator("#btnResumeTemplate").click()
                expect(page.locator("#scene0")).to_have_value("保留我编辑过的镜头")
            expect(page.locator("#optModel")).to_have_value(models.ModelId.ASTRA.value)
            page.locator("#btnStoryboard").click()
            expect(page.locator("#btnStoryboard")).to_be_enabled()
            assert briefs[-1]["model"] == models.ModelId.ASTRA
            saved = json.loads((ROOT / "frontend/skills.json").read_text())["skills"]          # the page 经验库
            page.goto(f"{page.url.split('#')[0]}#/skills")
            expect(page.locator(".skill-card")).to_have_count(len(saved))
            page.locator(f'.skill-card[href="#/skills/{saved[0]["name"]}"]').click()
            expect(page.locator("#skillTitle")).to_have_text(saved[0]["title"])
            expect(page.locator("#skillBody h3").first).to_be_visible()
            assert not errors, errors
            browser.close()
        print("PASS: empty startup with legacy automatic draft, empty refresh and Create navigation, explicit template/library opening, output panel, legacy migration, templates, automatic lifecycle, 320/390/768px layouts")
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
