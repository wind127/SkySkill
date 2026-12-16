"""Keep GitHub, the setup prompt and the local guide consistent."""

import re
import runpy
from pathlib import Path
from xml.etree import ElementTree

import pytest
from PIL import Image
from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/wind127/SkySkill"


def _blocks(path: Path, kind: str = "bash") -> list[str]:
    return re.findall(r"\x60{3}" + kind + r"\n(.*?)\x60{3}", path.read_text(encoding="utf-8"), re.S)


def test_documentation_links_and_samples():
    commands = _blocks(ROOT / "docs/cli.md")
    assert len(commands) == 2 and _blocks(ROOT / "docs/cli.zh-CN.md") == commands
    for doc in [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md"), *ROOT.glob("examples/*/SKILL.md")]:
        source = doc.read_text(encoding="utf-8")
        for link in re.findall(r"\]\(([^)\s]+)\)", source):
            if link.startswith("https://"):
                continue
            assert (doc.parent / link.split("#")[0]).exists(), (doc.name, link)
    install = (ROOT / "INSTALL.md").read_text(encoding="utf-8")
    assert r".\Start-SkySkill.cmd --verify" in install and "sh start.sh --verify" in install
    assert "SkySkill-Windows-x64.zip" in install and "--check" in install


@pytest.mark.parametrize("suffix", ["", ".zh-CN"])
def test_readme_shows_one_copyable_prompt_and_a_worked_example(suffix):
    readme = ROOT / f"README{suffix}.md"
    body = readme.read_text(encoding="utf-8")
    [prompt] = _blocks(readme, "text")
    action, url = prompt.splitlines()
    assert len(action) <= 34 and url == REPO and len(prompt.strip()) <= 70
    assert prompt.count(REPO) == 1 and "`" not in prompt
    assert (
        body.index(prompt) < 1000
        and f"{REPO}/releases/latest/download/SkySkill-Windows-x64.zip" in body
    )
    assert "sh start.sh" in body and "Start-SkySkill.cmd" in body
    assert "SkySkill-Studio.mp4" in body and "examples/plan-field-trip/SKILL.md" in body
    home = "https://wind127.github.io/SkySkill/" + ("zh/" if suffix else "")
    assert f"]({home})" in body and body.count(f"]({home}#demo)") == 2
    illustration = runpy.run_path(str(ROOT / "tools/homepage.py"))["illustration"]
    hero = ROOT / f"docs/assets/replay{suffix}.svg"
    diagram = hero.read_text(encoding="utf-8")
    assert diagram == illustration(bool(suffix))
    assert "prefers-reduced-motion" in diagram and "SKILL.md" in diagram
    ElementTree.fromstring(diagram)
    movie = ROOT / f"docs/assets/studio{suffix}.gif"
    assert movie.stat().st_size < 1_000_000
    with Image.open(movie) as gif:
        assert gif.n_frames >= 10 and gif.width >= 900
        gif.seek(gif.n_frames - 1)
        gif.load()


@pytest.mark.browser
async def test_bilingual_offline_guide(tmp_path):
    generate = runpy.run_path(str(ROOT / "tools/guide.py"))["build"]
    page_file = tmp_path / "guide.html"
    page_file.write_text(generate(), encoding="utf-8")
    commands = _blocks(ROOT / "docs/cli.md")
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page(
            viewport={"width": 1280, "height": 800}, offline=True, reduced_motion="reduce"
        )
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        # Test the copy actions without touching a person's clipboard.
        await page.add_init_script("""
            Object.defineProperty(navigator, 'clipboard', {
                value: {writeText: async text => {window.copied = text}}
            });
        """)
        await page.goto(page_file.as_uri())
        for lang, width in (("zh", 1280), ("en", 390), ("zh", 360), ("en", 320)):
            await page.set_viewport_size({"width": width, "height": 800})
            await page.locator(f'nav a[href="#{lang}"]').click()
            article = page.locator("#" + lang)
            suffix = ".zh-CN" if lang == "zh" else ""
            prompt = _blocks(ROOT / f"README{suffix}.md", "text")[0].strip()
            await expect(article).to_be_visible()
            assert await article.locator(".flight").evaluate("el => el.naturalWidth") >= 1200
            demo = article.locator(".demo")
            assert await demo.evaluate("el => el.src.startsWith('data:image/png;')")
            assert await article.locator("table tbody tr").count() == 3
            assert await article.locator("pre code").all_text_contents() == [prompt, *commands]
            await article.locator(".prompt button").click()
            assert await page.evaluate("window.copied") == prompt
            await article.locator(":scope > button").click()
            await expect(demo).to_have_js_property("naturalWidth", 960)
            await article.locator(":scope > button").click()
            await expect(demo).to_have_js_property("naturalWidth", 1280 if lang == "zh" else 1440)
            await article.locator('a[href*="/docs/cli"]').first.click()
            await expect(article.locator("details")).to_have_attribute("open", "")
            assert await page.evaluate("document.body.scrollWidth") <= width
            await article.locator("details pre button").first.click()
            assert await page.evaluate("window.copied") == commands[0]
        await page.evaluate(
            "() => { navigator.clipboard.writeText = () => Promise.reject(new Error('denied')); }"
        )
        await article.locator(".prompt button").click()
        assert await page.evaluate("getSelection().toString()") == prompt
        assert not errors
        await browser.close()
