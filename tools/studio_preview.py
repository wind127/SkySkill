"""Render the local app against its real API, only in a disposable library."""

import argparse
import asyncio
import secrets
import socket
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
import uvicorn
from playwright.async_api import Browser, async_playwright, expect

from skyskill.studio import create_app


async def clip(browser: Browser, url: str, folder: Path, zh: bool) -> None:
    """Select key moments in the real recording and skip the replay wait."""
    from studio_tour import POINTER

    path = folder / ("studio.zh-CN.gif" if zh else "studio.gif")
    page = await browser.new_page(
        locale="zh-CN" if zh else "en-US",
        viewport={"width": 960, "height": 740},
        reduced_motion="reduce",
    )
    await page.goto(url, wait_until="networkidle")
    await page.evaluate("document.fonts.ready")
    await page.evaluate(POINTER)
    await expect(page.locator("#movie")).to_have_js_property("readyState", 4, timeout=20000)
    frames = []

    async def hold(ticks: int) -> None:
        frames.extend([await page.screenshot()] * ticks)

    async def click(target: str) -> None:
        control = page.locator(target)
        await control.hover()
        await hold(1)
        await control.click()

    for instant in [0.2, 4.3, 5.6, 6.6, 8.6, 10.7, 12.9, 14.7]:
        await page.locator("#movie").evaluate(
            """(video, t) => new Promise(resolve => {
                video.addEventListener('seeked', () => requestAnimationFrame(() => resolve()), {once:true});
                video.currentTime=t;
            })""",
            instant,
        )
        await hold(3 if instant in (0.2, 14.7) else 1)
    await click('[data-id="params"]')
    await hold(4)
    await click('[data-id="skill"]')
    await expect(page.locator("#source")).to_contain_text("trip_title")
    await hold(5)
    await click('[data-act="test"]')
    await hold(6)
    await click("#submit")
    await expect(page.locator("#dialog-title")).to_have_text(
        "结果检查通过" if zh else "Result verified", timeout=60000
    )
    await expect(page.locator(".dialog-body")).to_contain_text("Kyoto")
    await hold(9)
    await page.close()
    filters = (
        "split[frames][src];[src]palettegen[p];"
        "[frames][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
    )
    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-v",
            "error",
            "-n",
            "-threads",
            "2",
            "-framerate",
            "4",
            "-f",
            "image2pipe",
            "-c:v",
            "png",
            "-i",
            "-",
            "-filter_complex_threads",
            "2",
            "-filter_complex",
            filters,
            "-loop",
            "0",
            str(path),
        ],
        input=b"".join(frames),
        check=True,
    )
    print(path, path.stat().st_size, "bytes", flush=True)


async def preview(folder: Path, clips: bool = False) -> None:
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
                if clips:
                    for zh in (False, True):
                        await clip(browser, "http://" + host + "/#" + token, folder, zh)
                    await browser.close()
                    return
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
    parser.add_argument("--clips", action="store_true", help="Capture the two README GIFs")
    args = parser.parse_args()
    asyncio.run(preview(args.folder, args.clips))
