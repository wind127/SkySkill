"""Isolated web sessions and strict, semantic Playwright replay."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Any, cast
from urllib.parse import urljoin, urlsplit

from playwright.async_api import (
    BrowserContext,
    Error,
    Locator,
    Page,
    Route,
    WebSocketRoute,
    async_playwright,
    expect,
)

from .inputs import Bindings
from .models import Source, Step, Target
from .safety import SkySkillError, origin

STATIC = Path(__file__).parent / "assets"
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
        # Re-check the origin on every redirect instead of authorizing a chain.
        response = await route.fetch(max_redirects=0, timeout=15_000)
        location = response.headers.get("location")
        if location and not same_origin(urljoin(request.url, location), source):
            await route.abort("blockedbyclient")
            return
        await route.fulfill(response=response)

    async def block_socket(socket: WebSocketRoute) -> None:
        await socket.close()

    await context.route("**/*", handle)
    await context.route_web_socket("**/*", block_socket)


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
            browser = await playwright.chromium.launch(headless=not headed)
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
    while True:
        matches: list[tuple[str, Locator]] = []
        for kind, locator in options:
            count = await locator.count()
            if count == 1:
                matches.append((kind, locator))
            elif count > 1:
                ambiguous = True
        if matches:
            kind, choice = matches[0]
            for _, other in matches[1:]:
                if await choice.and_(other).count() != 1:
                    raise SkySkillError("Locators disagree. Refusing to guess the target.")
            return kind, choice
        if time.monotonic() >= until:
            reason = "Ambiguous target." if ambiguous else "Target was not found."
            raise SkySkillError(reason + " Review the step and record a stable control.")
        await asyncio.sleep(0.075)


class WebDriver:
    def __init__(self, page: Page, source: Source, timeout_ms: int = 5000):
        self.page = page
        self.source = source
        self.timeout_ms = timeout_ms

    async def perform(self, step: Step, params: Bindings) -> str:
        if not same_origin(self.page.url, self.source):
            raise SkySkillError("The page left the recorded origin.")
        strategy, element = await resolve(self.page, step.target, self.timeout_ms)
        value = params[step.param] if step.param else None
        private_or_file = await element.evaluate(
            """el => !!el.closest('input[type=password],input[type=file],[data-skyskill-private],'
            + '[data-private],[autocomplete=current-password],[autocomplete=new-password],'
            + '[autocomplete=one-time-code],[autocomplete^="cc-"]')"""
        )
        if private_or_file:
            raise SkySkillError("The selected control is private or accepts files.")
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
            if step.contains:
                await expect(element).to_contain_text(
                    str(params[step.contains]), timeout=self.timeout_ms
                )
        else:
            raise SkySkillError("Unsupported browser action.")
        if not same_origin(self.page.url, self.source):
            raise SkySkillError("The page left the recorded origin.")
        return strategy
