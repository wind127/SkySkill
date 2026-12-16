"""Visible, opt-in recording inside a fresh Chromium context."""

from __future__ import annotations

import asyncio
import io
import json
from contextlib import suppress
from pathlib import Path
from typing import Any

from PIL import Image
from playwright.async_api import Error, Locator, Page
from pydantic import ValidationError

from .media import FPS, Recording
from .models import Event, Source, Target, Trace
from .safety import DEMO_URL, SkySkillError, clean_label, credential, origin
from .web import MASK, STATIC, same_origin, web_page


def decode_event(payload: dict[str, Any], timestamp: int) -> Event:
    """Only admit known metadata. Web content cannot supply a URL, code, or input value."""
    review = Event(t=timestamp, op="review", reason="Unsupported or private control omitted")
    if payload.get("op") == "review":
        return review
    raw = payload.get("target")
    if not isinstance(raw, dict):
        return review
    try:
        values: dict[str, Any] = {
            key: clean_label(raw.get(key)) for key in Target.model_fields if key != "submit"
        }
        values["submit"] = raw.get("submit") is True
        target = Target(**values)
        if credential(target.evidence) or any(
            raw.get(k) and not v for k, v in values.items() if k != "submit"
        ):
            return review
        event = Event(
            t=timestamp,
            target=target,
            **{key: payload[key] for key in ("op", "x", "y", "field", "key") if key in payload},
        )
    except (ValueError, TypeError, ValidationError):
        return review
    return event


class WebCapture:
    def __init__(
        self,
        page: Page,
        source: Source,
        directory: Path,
        *,
        video: bool = True,
        toolbar: bool = True,
    ):
        size = page.viewport_size
        if not source.url or not size:
            raise SkySkillError("Recording requires a bounded browser viewport.")
        self.page = page
        self.source = source
        self.directory = directory
        self.video = video
        self.toolbar = toolbar
        self.width, self.height = size["width"], size["height"]
        self.stop = asyncio.Event()
        self.recording: Recording | None = None
        self.sampler: asyncio.Task[None] | None = None
        self._initial_status = False
        self._missed = 0

    def receive(self, caller: dict[str, Any], message: Any) -> bool:
        rec = self.recording
        # The toolbar is installed at DOMContentLoaded, before the first frame.
        if rec is None:
            return False
        if rec.closed or self.stop.is_set():
            return True
        if (
            caller["page"] is not self.page
            or caller["frame"] is not self.page.main_frame
            or not same_origin(self.page.url, self.source)
            or not isinstance(message, dict)
        ):
            return True
        control = message.get("control")
        if control == "finish":
            self.stop.set()
        elif control in ("pause", "resume"):
            rec.pause(control == "pause")
        elif control is None and not rec.paused:
            rec.add(decode_event(message, rec.elapsed))
        return rec.paused

    async def start(self) -> None:
        config = {"origin": origin(self.source.url or ""), "toolbar": self.toolbar}
        script = (
            (STATIC / "recorder.js")
            .read_text(encoding="utf-8")
            .replace("__SKYSKILL_SETTINGS__", json.dumps(config))
        )
        await self.page.expose_binding("__skySkillEvent", self.receive)
        await self.page.add_init_script(script=script)
        self.page.on("close", lambda _: self.stop.set())
        await self.page.goto(self.source.url or "", wait_until="domcontentloaded")
        if not same_origin(self.page.url, self.source):
            raise SkySkillError("The page left the selected origin before recording began.")
        self._initial_status = await self._status()
        self.recording = Recording(
            self.directory, self.source, self.width, self.height, video=self.video
        )
        try:
            if self.video:
                await self._frame()
            self.sampler = asyncio.create_task(self._sample())
        except BaseException:
            self.recording.close()
            raise

    async def _frame(self, final: bool = False) -> None:
        rec = self.recording
        if not rec or rec.paused or not same_origin(self.page.url, self.source):
            return
        data = await self.page.screenshot(
            type="jpeg",
            quality=88,
            scale="css",
            timeout=3500,
            mask=[self.page.locator(MASK).filter(visible=True)],
            mask_color="#bdc9d4",
            style="#skyskill-recording-bar { opacity: 0 !important; }",
        )
        if not rec.paused and same_origin(self.page.url, self.source):
            with Image.open(io.BytesIO(data)) as screenshot:
                rec.sample(screenshot, final=final)

    async def _sample(self) -> None:
        rec = self.recording
        assert rec
        loop = asyncio.get_running_loop()
        while not self.stop.is_set():
            deadline = loop.time() + 1 / FPS
            if rec.full or self.page.is_closed():
                self.stop.set()
                break
            if not same_origin(self.page.url, self.source):
                rec.add(
                    Event(t=rec.elapsed, op="review", reason="Recording left its selected origin")
                )
                self.stop.set()
                break
            if self.video and not rec.paused:
                try:
                    await self._frame()
                except Error:
                    self._missed += 1
                    if self._missed > 8:
                        self.stop.set()
                        break
                except Exception:
                    self.stop.set()
                    raise
            await asyncio.sleep(max(0.015, deadline - loop.time()))

    async def _status(self) -> bool:
        status = self.page.get_by_role("status").filter(visible=True)
        return await status.count() == 1 and bool((await status.inner_text(timeout=1000)).strip())

    async def finish(self) -> Trace:
        rec = self.recording
        if not rec:
            raise SkySkillError("Recording has not started yet.")
        self.stop.set()
        try:
            if self.sampler:
                await self.sampler
            if (
                not self.page.is_closed()
                and not rec.paused
                and same_origin(self.page.url, self.source)
            ):
                with suppress(Error):
                    if (
                        rec.events
                        and rec.events[-1].op not in {"verify", "review"}
                        and not self._initial_status
                        and await self._status()
                    ):
                        rec.add(Event(t=rec.elapsed, op="verify", target=Target(role="status")))
                    if self.video:
                        await self._frame(final=True)
            if self._missed > 8:
                rec.add(Event(t=rec.elapsed, op="review", reason="Repeated screen capture failure"))
            return rec.finish()
        finally:
            rec.close()

    async def abort(self) -> None:
        self.stop.set()
        if self.sampler:
            with suppress(Exception):
                await self.sampler
        if self.recording:
            self.recording.close()


async def select_sample(control: Locator, value: str) -> None:
    """Choose an option in our sample pages using its unique first letter."""
    # ArrowDown can open a native menu without committing a choice. Type-ahead
    # produces the trusted input event that the recorder needs on every platform.
    await control.focus()
    await control.press(value[0].lower())
    if await control.input_value() != value:
        raise SkySkillError("The demonstration could not select the expected option.")


async def demonstrate(page: Page, *, pace: float = 0.12) -> None:
    """An actual, synthetic user demonstration on Fieldnotes. No external requests."""
    await asyncio.sleep(pace)
    title = page.get_by_label("Trip title")
    await title.click()
    await title.press_sequentially("Copper weekend", delay=max(1, int(pace * 240)))
    await asyncio.sleep(pace)
    await select_sample(page.get_by_label("Region"), "Iceland")
    await asyncio.sleep(pace)
    await page.get_by_label("Include a map").check()
    await asyncio.sleep(pace)
    await page.get_by_role("button", name="Preview brief").click()
    await page.get_by_role("status").wait_for()
    await asyncio.sleep(pace)


async def record_web(
    directory: Path,
    url: str = DEMO_URL,
    *,
    video: bool = True,
    sample: bool = False,
    pace: float = 0.12,
) -> Trace:
    source = Source(kind="web", url=url)
    if sample and not source.is_demo:
        raise SkySkillError("The sample can only target the offline practice page.")
    async with web_page(source, headed=not sample) as page:
        capture = WebCapture(page, source, directory, video=video, toolbar=not sample)
        await capture.start()
        try:
            if sample:
                await demonstrate(page, pace=pace)
            else:
                await capture.stop.wait()
            return await capture.finish()
        finally:
            await capture.abort()
