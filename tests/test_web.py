import asyncio
from pathlib import Path

import imageio_ffmpeg
import pytest
from PIL import Image
from playwright.async_api import expect

from skyskill.bundle import load_trace, render
from skyskill.capture import WebCapture, demonstrate, record_web, select_sample
from skyskill.learn import learn, revise
from skyskill.models import Source, Target
from skyskill.runtime import execute, replay
from skyskill.safety import DEMO_URL, SkySkillError
from skyskill.web import WebDriver, resolve, web_page

pytestmark = pytest.mark.browser
DATA = {"trip_title": "新旅程 / 旅行", "region": "Kyoto", "include_a_map": False}


async def test_sample_select_when_arrow_navigation_does_not_commit(tmp_path):
    """Some native menus open on ArrowDown without selecting a value."""
    source = Source(kind="web", url=DEMO_URL)
    async with web_page(source) as page:
        capture = WebCapture(page, source, tmp_path / "menu", video=False, toolbar=False)
        await capture.start()
        try:
            region = page.get_by_label("Region")
            await region.evaluate("""element => {
                // Page-generated events must not be counted as demonstration steps.
                element.dispatchEvent(new Event('input', { bubbles: true }));
                element.addEventListener('keydown', event => {
                    if (event.key.startsWith('Arrow')) event.preventDefault();
                });
            }""")
            await demonstrate(page, pace=0.02)
            trace = await capture.finish()
            assert await region.input_value() == "Iceland"
            assert [e.op for e in trace.events].count("select") == 1
            await region.evaluate("element => element.querySelector('option:checked').remove()")
            with pytest.raises(SkySkillError, match="could not select"):
                await select_sample(region, "Iceland")
        finally:
            await capture.abort()


async def test_real_video_and_layout_change(tmp_path: Path):
    folder = tmp_path / "example"
    trace = await record_web(folder, sample=True, pace=0.15)
    assert trace == load_trace(folder)
    assert trace.video == "screen.webm" and len(trace.frames) >= 2
    reader = imageio_ffmpeg.read_frames(str(folder / trace.video))
    meta = next(reader)
    assert meta["size"] == (1280, 800)
    assert len(next(reader)) == 1280 * 800 * 3
    reader.close()
    assert b"Copper weekend" not in (folder / "trace.json").read_bytes()
    with Image.open(folder / trace.frames[-1].file) as last:
        color = last.convert("RGB").getpixel((220, 270))
        assert max(color) - min(color) < 40
    workflow = learn(trace, "plan-a-trip")
    assert [s.op for s in workflow.steps] == ["fill", "select", "toggle", "click", "verify"]
    assert b"Copper weekend" not in b"".join(render(workflow).values())
    workflow = revise(workflow, verify={"s05": "trip_title"})
    source = trace.source
    async with web_page(source, width=992) as page:
        await page.goto(DEMO_URL + "remix")
        result = await execute(workflow, DATA, WebDriver(page, source))
        assert result.status == "verified"
        assert result.steps[0].locator == "label"
        assert (
            await page.get_by_role("status").inner_text()
            == "Brief ready \u00a0 新旅程 / 旅行 · Kyoto · No map"
        )


async def test_pause_omit_and_resume(tmp_path):
    source = Source(kind="web", url=DEMO_URL)
    async with web_page(source) as page:
        capture = WebCapture(page, source, tmp_path / "event-only", video=False)
        await capture.start()
        assert capture.recording
        bar = page.locator("#skyskill-recording-bar")
        await expect(bar).to_have_attribute("data-paused", "no")

        async def toolbar_click(offset: int):
            rect = await bar.bounding_box()
            assert rect
            await page.mouse.click(
                rect["x"] + rect["width"] - offset, rect["y"] + rect["height"] / 2
            )

        await toolbar_click(108)
        await expect(bar).to_have_attribute("data-paused", "yes")
        assert capture.recording.paused
        elapsed = capture.recording.elapsed
        await page.get_by_label("Trip title").fill("secret placeholder")
        await asyncio.sleep(0.1)
        assert capture.recording.elapsed == elapsed and capture.recording.events == []
        await toolbar_click(108)
        await expect(bar).to_have_attribute("data-paused", "no")
        assert not capture.recording.paused
        await demonstrate(page, pace=0.02)
        await toolbar_click(38)
        await asyncio.wait_for(capture.stop.wait(), timeout=2)
        trace = await capture.finish()
        assert [e.op for e in trace.events if e.op != "focus"] == [
            "fill",
            "select",
            "toggle",
            "click",
            "verify",
        ]
        assert not trace.frames and trace.video is None
        assert "secret placeholder" not in trace.model_dump_json()
        assert not (tmp_path / "event-only/screen.webm").exists()


async def test_conflicting_and_ambiguous_targets():
    source = Source(kind="web", url=DEMO_URL)
    async with web_page(source) as page:
        await page.goto(DEMO_URL)
        with pytest.raises(SkySkillError, match="disagree"):
            await resolve(page, Target(label="Region", test_id="trip-title"), 400)
        await page.evaluate(
            "() => document.body.append(document.querySelector('button').cloneNode(true))"
        )
        with pytest.raises(SkySkillError, match="Ambiguous"):
            await resolve(page, Target(role="button", name="Preview brief"), 300)


async def test_untrusted_input_cannot_inject_actions(tmp_path):
    trace = await record_web(tmp_path / "sample", sample=True, video=False, pace=0.02)
    workflow = revise(learn(trace, "preview"), verify={"s05": "trip_title"})
    odd = '<script>location="https://example.org"</script>'
    report = await replay(workflow, DATA | {"trip_title": odd}, set())
    assert report.status == "verified"
    assert odd not in report.model_dump_json()


async def test_record_private_field_and_control_key(tmp_path):
    source = Source(kind="web", url=DEMO_URL)
    async with web_page(source) as page:
        capture = WebCapture(page, source, tmp_path / "private", video=False, toolbar=False)
        await capture.start()
        await page.evaluate("""() => {
           const e = document.createElement('input');
           e.type = 'password'; e.id = 'sensitive-demo';
           document.body.prepend(e);
        }""")
        await page.locator("#sensitive-demo").fill("example-password-123")
        await page.get_by_label("Trip title").fill("Example")
        await page.get_by_label("Trip title").press("Enter")
        await asyncio.sleep(0.15)
        trace = await capture.finish()
        assert "password" not in trace.model_dump_json()
        assert "sensitive-demo" not in trace.model_dump_json()
        workflow = learn(trace, "review-private")
        assert [s.op for s in workflow.steps] == ["review", "fill", "press", "verify"]
        with pytest.raises(SkySkillError, match="manual"):
            await replay(workflow, {"trip_title": "New"}, set(workflow.approvals))


async def test_reused_id_and_changed_field_purpose_do_not_authorize_actions(tmp_path):
    source = Source(kind="web", url=DEMO_URL)
    async with web_page(source) as page:
        cap = WebCapture(page, source, tmp_path / "sample", video=False, toolbar=False)
        await cap.start()
        await demonstrate(page, pace=0.03)
        plan = learn(await cap.finish(), "adjust")
        await page.goto(DEMO_URL)
        await page.locator("#preview").evaluate("el=>el.textContent='Delete everything'")
        report = await execute(plan, DATA, WebDriver(page, source, 350))
        assert report.status == "failed" and report.steps[-1].id == "s04"
        assert not await page.get_by_role("status").count()
        await page.goto(DEMO_URL)
        await page.locator("#trip-title").evaluate("el=>el.setAttribute('name','access_token')")
        report = await execute(plan, DATA, WebDriver(page, source, 350))
        assert report.status == "failed" and report.steps[-1].id == "s01"
        assert await page.get_by_label("Trip title").input_value() == ""


async def test_manual_pick_uses_identity_and_never_persists_echoed_text(tmp_path):
    source = Source(kind="web", url=DEMO_URL)
    async with web_page(source) as page:
        capture = WebCapture(page, source, tmp_path / "pick", video=False)
        await capture.start()
        bar = page.locator("#skyskill-recording-bar")
        await expect(bar).to_have_attribute("data-paused", "no")
        await page.get_by_label("Trip title").fill("SkySkill Echo Canary")
        await page.evaluate("""() => {
            const card = document.createElement("p");
            card.id = "card";
            card.textContent = document.querySelector("#trip-title").value;
            card.style = "position:fixed;top:20px;left:10px;z-index:18;background:white";
            document.body.append(card);
        }""")
        box = await bar.bounding_box()
        assert box
        await page.mouse.click(box["x"] + box["width"] - 202, box["y"] + box["height"] / 2)
        await page.locator("#card").click()
        trace = await capture.finish()
        assert "SkySkill Echo Canary" not in trace.model_dump_json()
        assert trace.events[-1].op == "verify"
        assert trace.events[-1].target.element_id == "card"
        assert not trace.events[-1].target.name
        assert b"Echo Canary" not in b"".join(render(learn(trace, "pick-result")).values())


async def test_empty_status_is_not_a_verified_outcome(tmp_path):
    source = Source(kind="web", url=DEMO_URL)
    async with web_page(source) as page:
        capture = WebCapture(page, source, tmp_path / "empty", video=False, toolbar=False)
        await capture.start()
        await demonstrate(page, pace=0.03)
        plan = learn(await capture.finish(), "verify-status")
        await page.goto(DEMO_URL)
        await page.locator("#preview").evaluate("""el => el.addEventListener("click", () => {
            const result = document.querySelector("#result");
            result.style.minHeight = "25px";
            result.textContent = "  ";
        })""")
        report = await execute(plan, DATA, WebDriver(page, source, 400))
        assert report.status == "failed" and report.steps[-1].id == "s05"
