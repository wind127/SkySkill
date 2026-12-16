"""Keep the two user guides and the standalone release file consistent."""

import re
import runpy
from pathlib import Path

import pytest
from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


def _blocks(path: Path) -> list[str]:
    return re.findall(r"\x60{3}bash\n(.*?)\x60{3}", path.read_text(encoding="utf-8"), re.S)


def test_documentation_links_and_samples():
    commands = _blocks(ROOT / "README.md")
    assert len(commands) == 3 and _blocks(ROOT / "README.zh-CN.md") == commands
    for doc in [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md"), *ROOT.glob("examples/*/SKILL.md")]:
        source = doc.read_text(encoding="utf-8")
        for link in re.findall(r"\]\(([^)\s]+)\)", source):
            if link.startswith("https://"):
                continue
            assert (doc.parent / link.split("#")[0]).exists(), (doc.name, link)


@pytest.mark.browser
async def test_bilingual_offline_guide(tmp_path):
    generate = runpy.run_path(str(ROOT / "tools/guide.py"))["build"]
    page_file = tmp_path / "guide.html"
    page_file.write_text(generate(), encoding="utf-8")
    commands = _blocks(ROOT / "README.md")
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 800}, offline=True)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        # Test the button without touching a person's clipboard.
        await page.add_init_script("""
            Object.defineProperty(navigator, 'clipboard', {
                value: {writeText: async text => {window.copied = text}}
            });
        """)
        await page.goto(page_file.as_uri())
        for lang, width in (("zh", 1280), ("en", 390), ("zh", 360)):
            await page.set_viewport_size({"width": width, "height": 800})
            await page.locator(f'nav a[href="#{lang}"]').click()
            article = page.locator("#" + lang)
            await expect(article).to_be_visible()
            assert await article.locator("img").evaluate("el => el.naturalWidth") >= 1200
            assert await article.locator("table tbody tr").count() == 6
            assert await article.locator("pre code").all_text_contents() == commands
            assert await page.evaluate("document.body.scrollWidth") <= width
            await article.locator("pre button").nth(1).click()
            assert await page.evaluate("window.copied") == commands[1]
        assert not errors
        await browser.close()
