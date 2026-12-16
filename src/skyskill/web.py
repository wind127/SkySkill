"""Isolated web sessions and strict, semantic Playwright replay."""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlsplit

from playwright.async_api import (
    Browser,
    BrowserContext,
    Error,
    Locator,
    Page,
    Playwright,
    Route,
    WebSocketRoute,
    async_playwright,
    expect,
)

from .inputs import Bindings
from .models import Source, Step, Target
from .safety import SkySkillError, clean_label, credential, origin

STATIC = Path(__file__).parent / "assets"
WINDOWS = sys.platform == "win32"
MASK = (
    "input:not([type=button]):not([type=submit]):not([type=reset]):not([type=checkbox])"
    ":not([type=radio]), textarea, select, [contenteditable]:not([contenteditable=false]), "
    "[data-skyskill-private], [autocomplete=one-time-code], iframe, [data-private], "
    "[role=textbox], [role=searchbox], [role=combobox]"
)


def same_origin(url: str, source: Source) -> bool:
    try:
        return bool(source.url and origin(url) == origin(source.url))
    except ValueError:
        return False


async def restrict(context: BrowserContext, source: Source) -> None:
    async def handle(route: Route) -> None:
        request = route.request
        if not same_origin(request.url, source):
            await route.abort("blockedbyclient")
            return
        if source.is_demo:
            path = urlsplit(request.url).path
            if path in ("/", "/remix"):
                html = (STATIC / "fieldnotes.html").read_text(encoding="utf-8")
                await route.fulfill(content_type="text/html; charset=utf-8", body=html)
            else:
                await route.fulfill(status=404, body="No fixture for this URL")
            return
        await route.continue_()

    async def block_socket(socket: WebSocketRoute) -> None:
        await socket.close()

    await context.route("**/*", handle)
    await context.route_web_socket("**/*", block_socket)


async def restrict_hops(page: Page, source: Source) -> None:
    """Check the browser-resolved URL on *each* HTTP hop, including redirects.

    Playwright's routing layer can skip later requests in a redirect chain.
    Let the browser handle methods, cookies and relative URLs natively.
    """
    session = await page.context.new_cdp_session(page)

    async def inspect(event: dict[str, Any]) -> None:
        request_id = event["requestId"]
        with suppress(Error):  # A page teardown may cancel an outstanding request.
            if same_origin(event["request"]["url"], source):
                await session.send("Fetch.continueRequest", {"requestId": request_id})
            else:
                await session.send(
                    "Fetch.failRequest", {"requestId": request_id, "errorReason": "BlockedByClient"}
                )

    session.on("Fetch.requestPaused", inspect)
    await session.send(
        "Fetch.enable", {"patterns": [{"urlPattern": "*", "requestStage": "Request"}]}
    )


async def launch_browser(playwright: Playwright, *, headed: bool) -> tuple[Browser, str]:
    """Choose an engine before any action. Never attach to a personal profile."""
    engine = playwright.chromium
    if (
        WINDOWS
        and os.getenv("SKYSKILL_BROWSER") != "chromium"
        and not Path(engine.executable_path).is_file()
    ):
        try:
            return await engine.launch(channel="msedge", headless=not headed), "msedge"
        except Error:
            # Edge may be unavailable. Only the explicit start command can install Chromium.
            pass
    try:
        return await engine.launch(headless=not headed), "chromium"
    except Error:
        if headed or not Path(engine.executable_path).is_file():
            raise
        # One full Chromium download can handle both recording and headless replay.
        return await engine.launch(headless=True, channel="chromium"), "chromium"


@asynccontextmanager
async def web_page(
    source: Source,
    *,
    headed: bool = False,
    timeout_ms: int = 5000,
    width: int = 1280,
    height: int = 800,
) -> AsyncIterator[Page]:
    if source.kind != "web":
        raise SkySkillError("Expected a web source.")
    try:
        async with async_playwright() as playwright:
            browser, _ = await launch_browser(playwright, headed=headed)
            try:
                context = await browser.new_context(
                    viewport={"width": width, "height": height},
                    service_workers="block",
                    accept_downloads=False,
                    reduced_motion="reduce",
                )
                context.set_default_timeout(timeout_ms)
                context.set_default_navigation_timeout(max(timeout_ms, 15000))
                await restrict(context, source)
                page = await context.new_page()
                if not source.is_demo:
                    await restrict_hops(page, source)

                async def close_popup(extra: Page) -> None:
                    with suppress(Error):
                        await extra.close()

                context.on("page", close_popup)
                yield page
            finally:
                await browser.close()
    except Error:
        raise SkySkillError(
            "Chromium could not open the selected page. Check the URL, origin and browser install "
            "(python -m playwright install chromium)."
        ) from None


def candidates(page: Page, target: Target) -> list[tuple[str, Locator]]:
    locators: list[tuple[str, Locator]] = []
    if target.test_id:
        locators.append(("test_id", page.get_by_test_id(target.test_id)))
    if target.label:
        locators.append(("label", page.get_by_label(target.label, exact=True)))
    if target.role and (target.name or target.role in {"status", "alert"}):
        locators.append(
            ("role", page.get_by_role(cast(Any, target.role), name=target.name or None, exact=True))
        )
    if target.placeholder:
        locators.append(("placeholder", page.get_by_placeholder(target.placeholder, exact=True)))
    if target.element_id:
        value = json.dumps(target.element_id, ensure_ascii=False)
        locators.append(("id", page.locator(f"[id={value}]")))
    if target.name and not target.role:
        locators.append(("text", page.get_by_text(target.name, exact=True)))
    return [(kind, item.filter(visible=True)) for kind, item in locators]


async def resolve(page: Page, target: Target, timeout_ms: int) -> tuple[str, Locator]:
    options = candidates(page, target)
    until = time.monotonic() + timeout_ms / 1000
    ambiguous = False
    lost_identity = False
    semantic_kinds = {"label", "role", "text"}
    had_identity = any(kind in semantic_kinds for kind, _ in options)
    while True:
        matches: list[tuple[str, Locator]] = []
        present: list[tuple[str, Locator]] = []
        for kind, locator in options:
            count = await locator.count()
            if count:
                present.append((kind, locator))
            if count == 1:
                matches.append((kind, locator))
            elif count > 1:
                ambiguous = True
        lost_identity = (
            bool(matches)
            and had_identity
            and not any(kind in semantic_kinds for kind, _ in present)
        )
        if matches and not lost_identity:
            kind, choice = matches[0]
            for other_kind, other in present:
                if other_kind == kind:
                    continue
                # Preserve all agreeing constraints until the action. A reused ID must
                # never turn a button with a new purpose into the recorded target.
                choice = choice.and_(other)
                if await choice.count() != 1:
                    raise SkySkillError("Locators disagree. Refusing to guess the target.")
            return kind, choice
        if time.monotonic() >= until:
            if lost_identity:
                raise SkySkillError("The control's accessible identity changed. Review the step.")
            reason = "Ambiguous target." if ambiguous else "Target was not found."
            raise SkySkillError(reason + " Review the step and record a stable control.")
        await asyncio.sleep(0.075)


class WebDriver:
    def __init__(
        self, page: Page, source: Source, timeout_ms: int = 5000, *, result_step: str | None = None
    ):
        self.page = page
        self.source = source
        self.timeout_ms = timeout_ms
        self.result_step = result_step
        self.result_text: str | None = None

    async def perform(self, step: Step, params: Bindings) -> str:
        if not same_origin(self.page.url, self.source):
            raise SkySkillError("The page left the recorded origin.")
        strategy, element = await resolve(self.page, step.target, self.timeout_ms)
        value = params[step.param] if step.param else None
        safety = await element.evaluate(
            """el => ({
              private: !!el.closest('input[type=password],input[type=file],[data-skyskill-private],'
                + '[data-private],[autocomplete*=password],[autocomplete=one-time-code],[autocomplete^="cc-"]'),
              purpose: ['id','name','aria-label','autocomplete','placeholder','data-testid']
                .map(k => el.getAttribute(k)||'').join(' '),
              submit: Boolean(el.form && el.type==='submit')
            })"""
        )
        if safety["private"] or credential(safety["purpose"]):
            raise SkySkillError("The selected control is private or accepts files.")
        if step.op == "click" and safety["submit"] and not step.target.submit:
            raise SkySkillError("The button now submits a form. Review the changed action.")
        if step.op == "fill":
            await element.fill(str(value))
            if await element.evaluate("el => 'value' in el"):
                await expect(element).to_have_value(str(value), timeout=self.timeout_ms)
            else:
                await expect(element).to_have_text(str(value), timeout=self.timeout_ms)
        elif step.op == "select":
            await element.select_option(label=str(value))
            await expect(element.locator("option:checked")).to_have_text(
                str(value), timeout=self.timeout_ms
            )
        elif step.op == "toggle":
            await element.set_checked(bool(value))
            await expect(element).to_be_checked(checked=bool(value), timeout=self.timeout_ms)
        elif step.op == "click":
            await element.click()
        elif step.op == "press" and step.key:
            await element.press(step.key)
        elif step.op == "verify":
            await expect(element).to_be_visible(timeout=self.timeout_ms)
            if step.target.role in {"status", "alert"}:
                await expect(element).to_have_text(re.compile(r"\S"), timeout=self.timeout_ms)
            if step.contains:
                await expect(element).to_contain_text(
                    str(params[step.contains]), timeout=self.timeout_ms
                )
            if step.id == self.result_step and (
                self.source.is_demo or not await element.locator(MASK).count()
            ):
                text = await element.inner_text(timeout=self.timeout_ms)
                self.result_text = clean_label(text, 1000) or None
        else:
            raise SkySkillError("Unsupported browser action.")
        if not same_origin(self.page.url, self.source):
            raise SkySkillError("The page left the recorded origin.")
        return strategy
