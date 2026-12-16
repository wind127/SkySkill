"""Capture a release walkthrough of the actual app with synthetic data only."""

from __future__ import annotations

import argparse
import asyncio
import math
import secrets
import socket
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path

import imageio_ffmpeg
import uvicorn
from playwright.async_api import Page, async_playwright, expect

from skyskill.studio import create_app

POINTER = """() => {
  const cursor = document.createElement('div');
  cursor.style.cssText='position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;display:none';
  cursor.innerHTML='<svg width="28" height="34" style="filter:drop-shadow(1px 2px 2px #0003)" viewBox="0 0 32 38"><path d="M3 2v29l8-8 6 13 6-3-6-12h12Z" fill="#173665" stroke="white" stroke-linejoin="round" stroke-width="2"/></svg>';
  addEventListener('mousemove',e=>{
    (document.querySelector('dialog[open]')||document.body).append(cursor);
    cursor.style.display='block';
    cursor.style.transform='translate('+(e.clientX-3)+'px,'+(e.clientY-2)+'px)';
  },true);
  addEventListener('mousedown',()=>cursor.firstChild.style.opacity='0.55',true);
  addEventListener('mouseup',()=>cursor.firstChild.style.opacity='1',true);
}"""


async def walkthrough(page: Page, start: float) -> tuple[float, float, float]:
    await expect(page.locator("#movie")).to_have_js_property("readyState", 4, timeout=20000)
    await page.evaluate(POINTER)
    await page.evaluate("document.fonts.ready")
    begin = time.perf_counter() - start + 0.1
    pos = [765.0, 743.0]

    async def click(selector: str, after: float = 0.85) -> None:
        control = page.locator(selector)
        await control.wait_for()
        bounds = await control.bounding_box()
        assert bounds
        x, y = (bounds["x"] + bounds["width"] * 0.54, bounds["y"] + bounds["height"] * 0.55)
        ox, oy = pos
        for n in range(18):
            f = (1 - math.cos(math.pi * (n + 1) / 18)) / 2
            await page.mouse.move(ox + (x - ox) * f, oy + (y - oy) * f)
            await asyncio.sleep(0.022)
        pos[:] = [x, y]
        await asyncio.sleep(0.18)
        await page.mouse.click(x, y, delay=110)
        await asyncio.sleep(after)

    await asyncio.sleep(1.2)
    await click("#speed", 0.15)
    await click("#toggle", 0.18)
    await expect(page.locator("#movie")).to_have_js_property("ended", True, timeout=45000)
    await asyncio.sleep(0.8)
    await click('[data-id="params"]', 1.6)
    await click('[data-id="skill"]', 2)
    await click('[data-act="test"]', 1.85)
    await click("#submit", 0.55)
    waiting = time.perf_counter() - start
    await expect(page.locator("#dialog-title")).to_have_text("Result verified", timeout=60000)
    ready = time.perf_counter() - start
    await expect(page.locator(".dialog-body")).to_contain_text("Spring notebook")
    await asyncio.sleep(2.6)
    await click("#submit", 0.45)
    await click('[data-act="export"]', 2.4)
    async with page.expect_download(timeout=20000) as event:
        await click("#submit", 1.3)
    downloaded = await event.value
    with zipfile.ZipFile(await downloaded.path()) as bundle:
        assert "plan-field-trip/SKILL.md" in bundle.namelist() and len(bundle.namelist()) == 5
    return begin, waiting, ready


async def record(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / "SkySkill-Studio.mp4"
    if destination.exists():
        raise SystemExit("Choose an unused destination.")
    with tempfile.TemporaryDirectory(prefix="skyskill-tour-") as tmp, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        host = f"127.0.0.1:{sock.getsockname()[1]}"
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
                    raise RuntimeError("Studio did not start.")
                await asyncio.sleep(0.02)
            async with async_playwright() as pw:
                browser = await pw.chromium.launch()
                size = {"width": 1440, "height": 920}
                context = await browser.new_context(
                    viewport=size,
                    locale="en-US",
                    record_video_dir=folder,
                    record_video_size=size,
                    reduced_motion="reduce",
                )
                page = await context.new_page()
                start = time.perf_counter()
                video = page.video
                assert video is not None
                try:
                    await page.goto(
                        f"http://{host}/#{token}", wait_until="networkidle", timeout=45000
                    )
                    begin, wait, ready = await walkthrough(page, start)
                finally:
                    await context.close()
                    await browser.close()
                path = await video.path()
        finally:
            server.should_exit = True
            await job
    # Keep the genuine UI interactions and condense only the replay wait.
    pause_end = max(wait, ready - 0.12)
    filters = (
        f"select='gte(t,{begin:.3f})*not(between(t,{wait:.3f},{pause_end:.3f}))',setpts=N/(25*TB)"
    )
    print("Captured", path.name, "trim points", begin, wait, ready, flush=True)
    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-v",
            "error",
            "-nostdin",
            "-n",
            "-i",
            str(path),
            "-an",
            "-vf",
            filters,
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-preset",
            "fast",
            "-threads",
            "2",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(destination),
        ],
        check=True,
    )
    print("Saved", destination)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    asyncio.run(record(p.parse_args().folder))
