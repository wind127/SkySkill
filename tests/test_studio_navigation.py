"""Exercise Studio navigation while a previous project's save is in flight."""

import asyncio
import secrets
from urllib.parse import urlsplit

import httpx
import pytest
from playwright.async_api import async_playwright, expect

from skyskill.learn import revise
from skyskill.library import Library
from skyskill.studio import create_app


@pytest.mark.browser
@pytest.mark.parametrize("delayed", ["undo", "catalogue"])
async def test_undo_cannot_replace_a_different_project_or_close_its_form(
    tmp_path, trace, workflow, delayed
):
    library = Library(tmp_path)
    first, second = "a" * 32, "b" * 32
    for key in (first, second):
        folder = library.recording(key)
        folder.mkdir(parents=True)
        (folder / "trace.json").write_text(trace.model_dump_json(), encoding="utf-8")
    library.save(first, revise(workflow, name="edited-trip"), workflow)
    library.save(second, revise(workflow, name="other-trip"))

    # Intercept every request. The local app handles the actual undo and catalogue reads.
    host = "studio.example.test"
    secret = secrets.token_urlsafe(32)
    app = create_app(tmp_path, secret, host)
    paused, release = asyncio.Event(), asyncio.Event()
    undone = False
    async with (
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://" + host,
            headers={"X-SkySkill-Token": secret},
        ) as client,
        async_playwright() as pw,
    ):
        browser = await pw.chromium.launch()
        page = await browser.new_page(locale="en-US")

        async def respond(route):
            nonlocal undone
            request = route.request
            url = urlsplit(request.url)
            assert url.hostname == host
            headers = (
                {"content-type": request.headers["content-type"]}
                if request.method == "POST"
                else {}
            )
            response = await client.request(
                request.method, url.path, headers=headers, content=request.post_data_buffer
            )
            undo = url.path.endswith("/undo")
            if undo:
                undone = True
            if (delayed == "undo" and undo) or (
                delayed == "catalogue" and undone and url.path == "/api/library"
            ):
                paused.set()
                await release.wait()
            await route.fulfill(
                status=response.status_code,
                content_type=response.headers.get("content-type"),
                body=response.content,
            )

        try:
            await page.route("**/*", respond)
            await page.goto("http://" + host)
            original = page.locator(f'#items [data-id="{first}"]')
            await original.click()
            await expect(page.locator(".current")).to_have_text("edited-trip")
            await page.locator("[data-act=undo]").click()
            await asyncio.wait_for(paused.wait(), timeout=10)
            await page.locator(f'#items [data-id="{second}"]').click()
            await expect(page.locator(".current")).to_have_text("other-trip")
            await page.locator("[data-act=rename]").click()
            await page.locator("[name=name]").fill("pending-draft")
            release.set()
            await expect(original).to_have_attribute("title", workflow.name)
            await expect(page.locator(".current")).to_have_text("other-trip")
            await expect(page.locator("dialog")).to_be_visible()
            await expect(page.locator("[name=name]")).to_have_value("pending-draft")
            # The save can succeed even if its follow-up catalogue request fails.
            await page.route("**/api/library", lambda route: route.fulfill(status=503, json={}))
            await page.locator("#submit").click()
            await expect(page.locator(".current")).to_have_text("pending-draft")
            await expect(page.locator("#toast")).to_contain_text("Draft saved")
            await expect(page.locator("#items [aria-current]")).to_have_attribute(
                "title", "pending-draft"
            )
            assert library.load(first) == workflow
            assert library.load(second).name == "pending-draft"
            await page.unroute("**/api/library")
            await page.locator("[data-act=undo]").click()
            await expect(page.locator(".current")).to_have_text("other-trip")
            assert library.load(second).name == "other-trip"
        finally:
            release.set()
            await browser.close()
