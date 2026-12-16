"""Render the local app against its real API, only in a disposable library."""

import argparse
import asyncio
import secrets
import socket
import tempfile
from pathlib import Path

import uvicorn
from playwright.async_api import async_playwright, expect

from skyskill.studio import create_app


async def preview(folder: Path) -> None:
    folder.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        host = "127.0.0.1:" + str(sock.getsockname()[1])
        token = secrets.token_urlsafe(32)
        server = uvicorn.Server(
            uvicorn.Config(
                create_app(Path(tmp), token, host), log_level="warning", access_log=False
            )
        )
        job = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            while not server.started:
                if job.done():
                    await job
                    raise RuntimeError("Server failed to start")
                await asyncio.sleep(0.02)
            async with async_playwright() as p:
                browser = await p.chromium.launch()
                page = await browser.new_page(
                    viewport={"width": 1440, "height": 920}, locale="en-US", reduced_motion="reduce"
                )
                page.on("pageerror", lambda err: print("JS", err))
                page.on(
                    "console",
                    lambda msg: print(msg.type, msg.text[:120]) if msg.type == "error" else None,
                )
                page.set_default_timeout(12000)
                await page.goto("http://" + host + "/#" + token)
                await page.wait_for_load_state("networkidle")
                await page.screenshot(path=folder / "desktop.png", full_page=True)
                await page.wait_for_selector("#movie")
                await expect(page.locator("#movie")).to_have_js_property("readyState", 4)
                print(
                    "dimensions",
                    await page.evaluate(
                        """() => [document.body.scrollWidth,document.body.scrollHeight,document.querySelector('video').duration]"""
                    ),
                )
                await page.locator("[data-act=test]").click()
                await page.screenshot(path=folder / "test.png")
                await page.locator("#submit").click()
                await page.get_by_text("Result verified").wait_for()
                await page.screenshot(path=folder / "result.png")
                await page.locator("#submit").click()
                await page.locator("[data-act=lang]").click()
                await expect(page.locator("#movie")).to_have_js_property("readyState", 4)
                await page.set_viewport_size({"width": 1280, "height": 800})
                await page.screenshot(path=folder / "zh.png", full_page=True)
                await page.locator("[data-act=new]").click()
                await page.screenshot(path=folder / "new.png")
                await page.keyboard.press("Escape")
                await page.set_viewport_size({"width": 390, "height": 850})
                await page.screenshot(path=folder / "mobile.png", full_page=True)
                print("mobile width", await page.evaluate("document.body.scrollWidth"))
                await browser.close()
        finally:
            server.should_exit = True
            await job


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    asyncio.run(preview(parser.parse_args().folder))
