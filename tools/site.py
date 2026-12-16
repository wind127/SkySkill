"""Build the project homepage from public files. Only the reviewed film is accepted."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
from pathlib import Path
from string import Template

from PIL import Image

from skyskill import __version__

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "website"
REPO = "https://github.com/wind127/SkySkill"
HOME = "https://wind127.github.io/SkySkill/"
MOVIE_SHA256 = "1e10d63c771b827bac31d2abfc89c75102046431fcfdd82cf59a84c76710be43"


def render(zh: bool) -> str:
    suffix = ".zh-CN" if zh else ""
    readme = f"README{suffix}.md"
    poster = f"studio{suffix}.png"
    with Image.open(ROOT / "docs/assets" / poster) as image:
        width, height = image.size
    [prompt] = re.findall(
        r"\x60{3}text\n(.*?)\x60{3}", (ROOT / readme).read_text(encoding="utf-8"), re.S
    )
    skill = (ROOT / "examples/plan-field-trip/SKILL.md").read_text(encoding="utf-8")
    procedure = skill.split("## Procedure\n")[1].split("## Execution")[0]
    instructions = "\n".join(line for line in procedure.splitlines() if re.match(r"^\d+\.", line))
    words = json.loads((SITE / "strings.json").read_text(encoding="utf-8"))
    values = {key: pair[int(zh)] for key, pair in words.items()}
    values.update(
        lang="zh-CN" if zh else "en",
        base="../" if zh else "./",
        home=HOME,
        canonical=HOME + ("zh/" if zh else ""),
        otherLang="en" if zh else "zh-CN",
        languageName="English" if zh else "中文",
        alternative="../" if zh else "./zh/",
        readme=readme,
        poster=poster,
        imgWidth=width,
        imgHeight=height,
        art=f"replay{suffix}.svg",
        captionLang="zh" if zh else "en",
        captionLabel="简体中文" if zh else "English",
        repo=REPO,
        windowsURL=REPO + "/releases/latest/download/SkySkill-Windows-x64.zip",
        movie=REPO + "/releases/latest/download/SkySkill-Studio.mp4",
        prompt=prompt.strip(),
        procedure=instructions,
        help="#中文安装" if zh else "",
        version="v" + __version__,
    )
    template = Template((SITE / "index.html").read_text(encoding="utf-8"))
    return template.substitute({key: html.escape(str(value)) for key, value in values.items()})


def build(out: Path, movie: Path | None = None) -> None:
    if movie is not None and hashlib.sha256(movie.read_bytes()).hexdigest() != MOVIE_SHA256:
        raise ValueError("Only use the reviewed public SkySkill Studio clip.")
    out.mkdir(parents=True, exist_ok=False)
    (out / "zh").mkdir()
    (out / ".nojekyll").touch()
    for zh in [False, True]:
        page = out / ("zh/index.html" if zh else "index.html")
        page.write_text(render(zh), encoding="utf-8", newline="\n")
    for directory, names in (
        (SITE, ["style.css", "site.js", "flight.svg", "landscape.svg", "en.vtt", "zh.vtt"]),
        (
            ROOT / "docs/assets",
            ["studio.png", "studio.zh-CN.png", "replay.svg", "replay.zh-CN.svg"],
        ),
        (ROOT / "src/skyskill/studio_ui", ["mark.svg", "jakarta.woff2", "OFL-Jakarta.txt"]),
        (ROOT, ["LICENSE"]),
    ):
        for name in names:
            shutil.copyfile(directory / name, out / name)
    if movie is not None:
        shutil.copyfile(movie, out / "studio.mp4")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path, help="A fresh output directory")
    p.add_argument("--movie", type=Path, required=True, help="Reviewed SkySkill-Studio.mp4")
    args = p.parse_args()
    build(args.out, args.movie)
    print("Built the English and Chinese homepage in", args.out)
