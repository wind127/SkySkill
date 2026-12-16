"""Record the included, entirely synthetic Fieldnotes example. Run from the repo root."""

from __future__ import annotations

import argparse
import asyncio
import io
import math
from pathlib import Path

from PIL import Image

from skyskill.capture import WebCapture
from skyskill.models import Source
from skyskill.safety import DEMO_URL
from skyskill.web import web_page


class PracticeCapture(WebCapture):
    """Show typed sample data in this one fixture. Never used by the production recorder."""

    async def _frame(self, final: bool = False) -> None:
        assert self.recording and self.source.is_demo and self.page.url == DEMO_URL
        data = await self.page.screenshot(type="png")
        with Image.open(io.BytesIO(data)) as image:
            self.recording.sample(image, final=final)


async def bake(directory: Path) -> None:
    surface = Source(kind="web", url=DEMO_URL)
    async with web_page(surface) as page:
        capture = PracticeCapture(page, surface, directory, toolbar=False)
        await capture.start()
        try:
            await page.evaluate("""() => {
                const arrow = document.createElement('div');
                arrow.style.cssText = 'position:fixed;left:0;top:0;z-index:1000;pointer-events:none;display:none';
                arrow.innerHTML = '<svg width="32" height="38" style="filter:drop-shadow(1px 2px 2px #1123)" viewBox="0 0 32 38"><path d="M3 2v29l8-8 6 13 6-3-6-12h12Z" fill="#173665" stroke="white" stroke-linejoin="round" stroke-width="2"/></svg>';
                document.body.appendChild(arrow);
                document.addEventListener('mousemove', e => {
                   arrow.style.display = 'block';
                   arrow.style.transform = 'translate('+(e.clientX-3)+'px,'+(e.clientY-2)+'px)';
                });
            }""")
            pos = [550.0, 440.0]

            async def move(x: int, y: int) -> None:
                ox, oy = pos
                for index in range(12):
                    wave = (1 - math.cos(math.pi * (index + 1) / 12)) / 2
                    await page.mouse.move(ox + (x - ox) * wave, oy + (y - oy) * wave)
                    await asyncio.sleep(0.031)
                pos[:] = [x, y]

            await asyncio.sleep(0.3)
            await move(232, 356)
            await page.mouse.click(232, 356)
            await page.get_by_label("Trip title").press_sequentially("Nordic weekend", delay=60)
            await asyncio.sleep(0.4)
            await move(467, 466)
            region = page.get_by_label("Region")
            await region.focus()
            await region.press("ArrowDown")
            await asyncio.sleep(0.5)
            await move(121, 533)
            await page.get_by_label("Include a map").check()
            await asyncio.sleep(0.4)
            await move(327, 599)
            await page.get_by_role("button", name="Preview brief").click()
            await page.get_by_role("status").wait_for()
            await move(476, 686)
            await asyncio.sleep(0.65)
            trace = await capture.finish()
            print(trace.duration_ms, [e.op for e in trace.events])
        finally:
            await capture.abort()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    asyncio.run(bake(parser.parse_args().directory))
