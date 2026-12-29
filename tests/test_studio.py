import asyncio
import io
import json
import secrets
import sys
import zipfile
from pathlib import Path

import httpx
import pytest
from playwright.async_api import async_playwright, expect

from skyskill.cli import SAMPLE_INPUT
from skyskill.library import Library
from skyskill.studio import LocalModel, NewRecording, Recorder, create_app

HOST = "127.0.0.1:18634"
PATH = "/api/skills/practice"


@pytest.fixture
async def client(tmp_path):
    secret = secrets.token_urlsafe(32)
    app = create_app(tmp_path, secret, HOST)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://" + HOST,
        headers={"X-SkySkill-Token": secret},
    ) as api:
        yield api


async def test_loopback_security(client):
    for path in ["/api/library", PATH, PATH + "/media/video", PATH + "/export"]:
        for header in [
            {"X-SkySkill-Token": secrets.token_urlsafe(32)},
            {"Origin": "https://example.org"},
            {"Host": "example.org"},
        ]:
            assert (await client.get(path, headers=header)).status_code == 403
    assert (await client.get("/studio.py")).status_code == 404
    page = await client.get("/")
    assert page.status_code == 200
    assert "frame-ancestors 'none'" in page.headers["Content-Security-Policy"]
    assert "no-store" in page.headers["cache-control"]
    assert (await client.post("/api/record", json={"url": "file:///etc/passwd"})).status_code == 400
    assert (await client.post("/api/record", content="{}")).status_code == 400
    assert (await client.get(PATH + "/media/999")).status_code == 404
    assert (await client.post("/api/record", json={"auto_analyze": True})).status_code == 400


@pytest.mark.parametrize("scenario", ["success", "model-error", "edit-during-analysis"])
async def test_automatic_local_vision_is_opt_in_and_preserves_draft(
    tmp_path, monkeypatch, scenario
):
    import shutil
    from contextlib import asynccontextmanager

    from skyskill.learn import revise
    from skyskill.library import PRACTICE
    from skyskill.safety import SkySkillError

    library = Library(tmp_path)
    recorder = Recorder(library, LocalModel(model="local-fixture", port=11223))
    with pytest.raises(SkySkillError, match="requires video"):
        recorder.start(NewRecording(auto_analyze=True, video=False))
    calls = []

    @asynccontextmanager
    async def example_browser(*args, **kwargs):
        yield object()

    class ExampleCapture:
        recording = None

        def __init__(self, page, surface, folder, **kwargs):
            self.folder = folder
            self.stop = asyncio.Event()

        async def start(self):
            shutil.copytree(PRACTICE, self.folder)
            self.stop.set()

        async def finish(self):
            pass

        async def abort(self):
            pass

    def proposal(folder, name, **kwargs):
        calls.append(kwargs)
        key = folder.parent.name
        draft = library.load(key)
        if scenario == "model-error":
            raise SkySkillError("Unavailable test server.")
        if scenario == "edit-during-analysis":
            library.save(key, revise(draft, intent="Edited by the user"), draft)
        return revise(draft, intent="Suggested by local model").model_copy(
            update={"analysis": "local"}
        )

    monkeypatch.setattr("skyskill.studio.web_page", example_browser)
    monkeypatch.setattr("skyskill.studio.WebCapture", ExampleCapture)
    monkeypatch.setattr("skyskill.studio.analyze", proposal)
    recorder.start(NewRecording())
    await recorder.job
    assert not calls
    recorder.start(NewRecording(auto_analyze=True))
    await recorder.job
    assert calls == [
        {"provider": "local", "port": 11223, "model": "local-fixture", "frame_limit": 2}
    ]
    status = recorder.status()
    assert status["state"] == "ready" and not status["error"]
    draft = library.load(status["id"])
    if scenario == "success":
        assert draft.analysis == "local" and not status["warning"]
        library.undo(status["id"], library.detail(status["id"])["revision"])
        assert library.load(status["id"]).analysis == "rules"
    else:
        assert draft.analysis == "rules" and status["warning"]
        if scenario == "edit-during-analysis":
            assert draft.intent == "Edited by the user"


async def test_revision_export_undo_and_redaction(client, tmp_path):
    before = (await client.get(PATH)).json()
    assert before["media"]["video"] and before["media"]["selection"]
    assert (await client.get(PATH + "/media/0")).headers["content-type"] == "image/jpeg"
    assert (
        await client.get(PATH + "/media/video", headers={"Range": "bytes=0-15"})
    ).status_code == 206
    changes = {
        "revision": before["revision"],
        "name": "updated-trip",
        "rename": {"trip_title": "trip_name"},
    }
    after = (await client.post(PATH + "/edit", json=changes)).json()
    assert after["workflow"]["steps"][-1]["contains"] == "trip_name"
    assert after["undo"]
    assert (await client.post(PATH + "/edit", json=changes)).status_code == 400
    assert (
        await client.post(
            PATH + "/run", json={"revision": after["revision"], "apply": False, "inputs": {}}
        )
    ).status_code == 400
    bad = await client.post(
        PATH + "/run",
        json={"revision": after["revision"], "apply": True, "inputs": {"value": "private string"}},
    )
    assert bad.status_code == 400 and "private string" not in bad.text
    assert (await client.get(PATH + "/export?revision=" + before["revision"])).status_code == 400
    zipped = await client.get(PATH + "/export?revision=" + after["revision"])
    with zipfile.ZipFile(io.BytesIO(zipped.content)) as z:
        assert len(z.namelist()) == 5
        assert "updated-trip/scripts/run.py" in z.namelist()
        assert all(b"Nordic weekend" not in z.read(k) for k in z.namelist())
    restored = (await client.post(PATH + "/undo", json={"revision": after["revision"]})).json()
    assert restored["workflow"] == before["workflow"]
    assert Library(tmp_path).load("practice").name == "plan-field-trip"


async def test_reanalyze_restores_bound_check(client):
    before = (await client.get(PATH)).json()
    updated = await client.post(
        PATH + "/analyze", json={"revision": before["revision"], "provider": "rules"}
    )
    assert updated.status_code == 200
    assert updated.json()["workflow"]["steps"][-1]["contains"] == "trip_title"
    refused = await client.post(
        PATH + "/analyze", json={"revision": updated.json()["revision"], "provider": "openai"}
    )
    assert refused.status_code == 400 and "share-frames" in refused.text


@pytest.mark.browser
async def test_studio_real_recording_without_foreground(client, monkeypatch):
    from skyskill.capture import WebCapture, demonstrate
    from skyskill.web import web_page

    actual_start = WebCapture.start

    async def demonstration(self):
        await actual_start(self)
        await demonstrate(self.page, pace=0.05)
        self.stop.set()

    monkeypatch.setattr(
        "skyskill.studio.web_page", lambda surface, headed: web_page(surface, headed=False)
    )
    monkeypatch.setattr(WebCapture, "start", demonstration)
    response = await client.post("/api/record", json={"name": "practice-copy", "video": False})
    assert response.status_code == 200
    assert (await client.post("/api/record", json={})).status_code == 400
    for _ in range(200):
        status = (await client.get("/api/record")).json()
        if status["state"] in {"error", "ready"}:
            break
        await asyncio.sleep(0.1)
    assert status["state"] == "ready", status
    project = (await client.get("/api/skills/" + status["id"])).json()
    assert project["workflow"]["name"] == "practice-copy"
    assert len(project["workflow"]["steps"]) == 5
    assert not project["media"]["video"]


@pytest.mark.browser
async def test_studio_cli_and_browser(tmp_path: Path):
    proc = await asyncio.create_subprocess_exec(
        sys.executable,
        "-I",
        "-m",
        "skyskill",
        "studio",
        "--data",
        str(tmp_path),
        "--no-open",
        "--local-model",
        "fixture-model",
        "--local-port",
        "45678",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        await asyncio.wait_for(proc.stdout.readline(), timeout=20)
        link = (await asyncio.wait_for(proc.stdout.readline(), timeout=20)).decode().strip()
        assert link.startswith("http://127.0.0.1:")
        errors = []
        async with async_playwright() as pw:
            browser = await pw.chromium.launch()
            page = await browser.new_page(locale="en-US", viewport={"width": 1280, "height": 850})
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.set_default_timeout(15_000)
            await page.goto(link)
            await expect(page.locator("#movie")).to_have_js_property("readyState", 4, timeout=12000)
            assert "#" not in page.url
            search = page.locator("#search")
            switch = page.locator("[data-act=lang]")
            selected = page.locator("#items [aria-current=page]")
            await search.fill("Plan a field trip")
            await switch.click()
            await expect(search).to_have_value("Plan a field trip")
            await expect(selected).to_have_text("制作旅行简报")
            await search.fill("旅行简报")
            await switch.click()
            await expect(search).to_have_value("旅行简报")
            await expect(selected).to_have_text("Plan a field trip")
            await search.fill("not-a-match")
            await switch.click()
            await expect(search).to_have_value("not-a-match")
            await expect(page.locator("#items .blank")).to_have_text("未找到匹配的技能。")
            await search.fill("")
            await switch.click()
            await expect(selected).to_have_text("Plan a field trip")
            await expect(page.locator("#movie")).to_have_js_property("readyState", 4, timeout=12000)
            await page.locator("[data-act=seek]").nth(2).click()
            assert await page.locator("#movie").evaluate("v=>v.currentTime") > 5
            await page.locator('[data-id="skill"]').click()
            await expect(page.locator("pre")).to_contain_text("scripts/run.py")
            await page.locator('[data-id="workflow"]').click()
            assert (
                json.loads(await page.locator("pre").inner_text())["format"]
                == "skyskill.workflow/v1"
            )
            await page.locator('[data-id="params"]').click()
            await page.locator("[data-act=parameter]").first.click()
            await page.locator("input[name=name]").fill("new_title")
            await page.locator("#submit").click()
            await expect(page.locator("#inspector")).to_contain_text("new_title")
            await page.locator("[data-act=test]").click()
            async with page.expect_response(
                lambda response: response.url.endswith("/api/skills/practice/run"), timeout=60000
            ) as pending:
                await page.locator("#submit").click()
            reply = await pending.value
            application_result = await reply.json()
            assert reply.ok and application_result["status"] == "verified", application_result
            await expect(page.locator("#dialog-title")).to_have_text("Result verified")
            await expect(page.locator(".dialog-body")).to_contain_text(SAMPLE_INPUT["trip_title"])
            await page.locator("#submit").click()
            await page.locator("[data-act=export]").click()
            async with page.expect_download() as download:
                await page.locator("#submit").click()
            archive = await download.value
            assert archive.suggested_filename == "plan-field-trip.zip"
            with zipfile.ZipFile(await archive.path()) as z:
                assert (
                    json.loads(z.read("plan-field-trip/workflow.json"))["steps"][-1]["contains"]
                    == "new_title"
                )
            await page.locator("[data-act=analyze]").click()
            assert await page.locator('[name="model"]').input_value() == "fixture-model"
            assert await page.locator('[name="port"]').input_value() == "45678"
            await page.locator('[name="provider"]').select_option("openai")
            assert await page.locator('[name="model"]').input_value() == ""
            await page.keyboard.press("Escape")
            assert not await page.locator("dialog").is_visible()
            await page.locator("[data-act=lang]").click()
            await page.set_viewport_size({"width": 360, "height": 800})
            assert await page.evaluate("document.body.scrollWidth") <= 360
            assert not await page.locator("aside").is_visible()
            await page.locator(".topline [data-act=nav]").click()
            await page.get_by_text("新建录制").click()
            await expect(page.locator("#dialog-title")).to_have_text("新建录制")
            await expect(page.locator('[name="auto"]')).to_be_checked()
            await page.locator('[name="video"]').uncheck()
            await expect(page.locator('[name="auto"]')).to_be_disabled()
            await expect(page.locator('[name="auto"]')).not_to_be_checked()
            await browser.close()
        assert not errors
    finally:
        if proc.returncode is None:
            proc.terminate()
        await proc.communicate()
