"""Exercise the published film, chapter navigation and mobile layout."""

import sys

from playwright.sync_api import sync_playwright

base = sys.argv[1].rstrip("/")
with sync_playwright() as pw:
    browser = pw.chromium.launch(args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base + "/", wait_until="domcontentloaded")
    page.locator('.gate-actions a[href="/kizil.html"]').click()
    page.wait_for_function("document.querySelector('video')?.duration === 2088")
    page.locator("#begin").click()
    page.wait_for_function("film.currentTime > 0.2")
    page.locator("#current").click()
    page.wait_for_selector("#rows button")
    assert page.locator("#rows button").count() == 348
    assert page.evaluate("film.paused")
    assert (
        page.locator('#info a[href="https://www.clevelandart.org/art/1967.39"]').count()
        == 1
    )
    assert "kizil-reborn-v2/" in page.evaluate("film.currentSrc")
    page.fill("#search", "38")
    page.locator("#rows button").first.click()
    page.wait_for_function(
        "film.currentTime > 330 && film.currentTime < 335 && !film.paused"
    )
    page.locator("#loop").click()
    page.evaluate("film.currentTime = 335.8")
    page.wait_for_function("film.currentTime < 332 && film.currentTime >= 330")
    page.locator("#loop").click()
    page.locator("#next").click()
    page.wait_for_function("film.currentTime > 336 && film.currentTime < 342")
    page.locator("#look").click()
    page.wait_for_function("film.paused && !cube.hidden && frame && !pending")
    page.mouse.move(800, 300)
    page.mouse.down()
    page.mouse.move(400, 530, steps=6)
    page.mouse.up()
    page.wait_for_function("yaw > 35 && pitch > 25 && !pending")
    assert page.evaluate("frame.data.every((n, i) => i % 4 !== 3 || n === 255)")
    page.keyboard.press("ArrowUp")
    page.wait_for_function("pitch > 32 && !pending")
    page.set_viewport_size({"width": 320, "height": 660})
    page.locator("#current").click()
    page.locator("#info summary").click()
    assert "38A" in page.locator("#info summary").inner_text()
    assert page.evaluate("document.documentElement.scrollWidth <= 320")
    page.locator("#rows button").last.click()
    page.wait_for_function(
        "active === 347 && !cube.hidden && !pending && cube.width === 320"
    )
    assert page.locator("#next").is_disabled()
    page.locator("#prev").click()
    page.wait_for_function("active === 346 && !cube.hidden && !pending")
    page.locator("#next").click()
    page.wait_for_function("active === 347 && !cube.hidden && !pending")
    page.locator("#look").click()
    page.wait_for_function(
        "film.currentTime > 2082 && film.readyState >= 2 && !film.paused"
    )
    assert page.evaluate(
        "!film.error && film.videoWidth === 1280 && film.videoHeight === 720"
    )
    assert not errors, errors
    browser.close()
    print(
        "PASS 348 scenes, 2088 s, 720p, seek, repeat, next, panorama, drag, mobile, last scene"
    )
