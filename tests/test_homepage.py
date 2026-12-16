"""Check both languages at a project subpath, without GitHub or the real clipboard."""

import re
import runpy
from pathlib import Path

import pytest
from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
SITE = runpy.run_path(str(ROOT / "tools/site.py"))
ORIGIN = "https://example.test/SkySkill/"


def test_site_requires_reviewed_video_and_matching_captions(tmp_path):
    unknown = tmp_path / "unreviewed.mp4"
    unknown.write_bytes(b"This is not the public tour.")
    with pytest.raises(ValueError, match="reviewed"):
        SITE["build"](tmp_path / "public", unknown)
    assert not (tmp_path / "public").exists()
    tracks = []
    for lang in ("en", "zh"):
        data = (ROOT / f"website/{lang}.vtt").read_text(encoding="utf-8")
        assert data.startswith("WEBVTT\n\n")
        times = re.findall(r"^00:(\d\d\.\d{3}) --> 00:(\d\d\.\d{3})\n\S", data, re.M)
        assert len(times) == 10
        previous = 0.0
        for start, end in times:
            assert previous <= float(start) < float(end) <= 41.32
            previous = float(end)
        tracks.append(times)
    assert tracks[0] == tracks[1]


@pytest.mark.browser
async def test_project_homepage(tmp_path):
    site = tmp_path / "site"
    SITE["build"](site)
    errors = []

    async def local_asset(route):
        url = route.request.url
        path = site / url.removeprefix(ORIGIN)
        if url.endswith("/"):
            path = path / "index.html"
        if not url.startswith(ORIGIN) or not path.resolve().is_relative_to(site):
            errors.append(f"Unexpected external request: {url}")
            return await route.abort()
        if path.name == "studio.mp4":
            # The release video stays out of source control. Check the player wiring here.
            return await route.fulfill(status=200, content_type="video/mp4", body=b"")
        if not path.is_file():
            errors.append(f"Missing local file: {path.name}")
            return await route.abort()
        return await route.fulfill(path=path)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page(reduced_motion="reduce")
        page.on("pageerror", lambda error: errors.append(str(error)))
        await page.route("**/*", local_asset)
        await page.add_init_script("""
            Object.defineProperty(navigator, 'clipboard', {
                value: {writeText: async text => {window.copied = text}}
            });
        """)
        await page.goto(ORIGIN)
        for lang, prefix, suffix in (("en", "", ""), ("zh-CN", "zh/", ".zh-CN")):
            await expect(page).to_have_url(ORIGIN + prefix)
            await expect(page.locator("html")).to_have_attribute("lang", lang)
            readme = (ROOT / f"README{suffix}.md").read_text(encoding="utf-8")
            prompt = re.search(r"\x60{3}text\n(.*?)\n\x60{3}", readme, re.S)[1]
            assert await page.locator("#prompt").text_content() == prompt
            assert await page.locator(".poster").evaluate("img => img.naturalWidth >= 1200")
            assert not await page.locator("#movie").get_attribute("src")
            for width in [1280, 390, 320]:
                await page.set_viewport_size({"width": width, "height": 850})
                await page.locator(".intro [data-copy]").click()
                assert await page.evaluate("window.copied") == prompt
                await page.locator("#ops").click()
                await page.keyboard.press("ArrowDown")
                await expect(page.locator("#verify")).to_be_visible()
                await page.keyboard.press("End")
                await expect(page.locator("#skill")).to_be_visible()
                assert len((await page.locator("#skill pre").inner_text()).splitlines()) == 5
                await page.locator("[data-show=unix]").click()
                await page.locator("[data-copy=command]").click()
                assert await page.evaluate("window.copied") == "sh start.sh"
                await page.locator("#unix").press("ArrowLeft")
                win = page.locator("#win-setup a")
                await expect(win).to_be_visible()
                assert (await win.get_attribute("href")).endswith("/SkySkill-Windows-x64.zip")
                assert await page.evaluate("document.body.scrollWidth") <= width
            await page.evaluate(
                "() => { navigator.clipboard.writeText = () => Promise.reject(new Error('denied')); }"
            )
            await page.locator(".intro [data-copy]").click()
            await expect(page.locator("#prompt")).to_be_visible()
            assert await page.evaluate("getSelection().toString()") == prompt
            await page.goto(ORIGIN + prefix + "#demo")
            await expect(page.locator("#theater")).to_be_visible()
            await expect(page.locator("#movie")).to_have_attribute("src", re.compile("studio.mp4$"))
            await page.keyboard.press("Escape")
            await expect(page).to_have_url(ORIGIN + prefix)
            await page.locator("#play").click()
            await page.locator(".close").click()
            await expect(page.locator("#theater")).not_to_be_visible()
            await page.locator("a.lang").click()
        await expect(page).to_have_url(ORIGIN)
        assert not errors
        await browser.close()
