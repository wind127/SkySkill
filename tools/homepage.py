"""Render the two README illustrations from the original Fieldnotes artwork.

These are explanatory diagrams, not Studio screenshots. The two real destinations,
map settings and titles match the practice recording and bundled replay.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src/skyskill"
SOURCE = (ASSETS / "assets/fieldnotes.html").read_text(encoding="utf-8")
PLANE = (ASSETS / "studio_ui/mark.svg").read_text(encoding="utf-8")


def mountains(region: str) -> str:
    """Reuse just the original illustration's landscape and region palette."""
    section = SOURCE.split(f'body[data-region="{region}"]' + "{")[1].split("}")[0]
    palette = dict(re.findall(r"(--\w+):(#[0-9a-f]+)", section))
    start = SOURCE.index('<path d="M0 269')
    shapes = SOURCE[start : SOURCE.index('<g fill="none" stroke="var(--forest)"', start)]
    for key, color in palette.items():
        shapes = shapes.replace("var(" + key + ")", color)
    return shapes.strip()


def illustration(zh: bool) -> str:
    left, right = (
        ("你演示一次", "Agent 换参执行") if zh else ("You demonstrate", "Your agent replays")
    )
    a, b = ("冰岛", "京都") if zh else ("Iceland", "Kyoto")
    first = "周末之旅 · 附地图" if zh else "Nordic weekend · Map on"
    second = "春日手记 · 无地图" if zh else "Spring notebook · Map off"
    small_left, small_right = ("你演示", "Agent 执行") if zh else ("You show", "Agent runs")
    map_on, map_off = ("附带地图", "不附地图") if zh else ("Map on", "Map off")
    title = "同一份技能，换一组输入" if zh else "One skill, different inputs"
    tree = re.search(r'<path id="tree".+?/>', SOURCE)[0]
    mark = PLANE.split(">", 1)[1].split("</svg>")[0]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
  width="1240" height="396" viewBox="0 0 1240 396" role="img">
<title>{title}</title>
<desc>{left} · {a} · {first} → SKILL.md → {right} · {b} · {second}</desc>
<defs>
  <linearGradient id="sky"><stop stop-color="#95c8f6"/><stop offset=".43" stop-color="#dcefff"/><stop offset=".55" stop-color="#e5f0ff"/><stop offset="1" stop-color="#ffc59b"/></linearGradient>
  <linearGradient id="haze" x2="0" y2="1"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".88" stop-color="#fff" stop-opacity=".77"/></linearGradient>
  <linearGradient id="land"><stop stop-color="#1a3555"/><stop offset=".48" stop-color="#20436a"/><stop offset="1" stop-color="#452e4a"/></linearGradient>
  <clipPath id="view"><rect width="1240" height="396" rx="23"/></clipPath>
  <path id="puff" d="M0 24q15-14 35-9 7-19 22-14t14 13q13-2 19 5 19-3 26 5Z"/>
  {tree}
  <g id="plane">{mark}</g>
  <style>
    text{{font-family:'Segoe UI',Arial,'PingFang SC','Microsoft YaHei',sans-serif;font-weight:650;fill:#102653}}
    .caption{{font-size:27px}}
    .short{{display:none}}
    @media(max-width:600px){{
      .long{{display:none}}
      .short{{display:inline;font-size:43px}}
      .value.short{{font-size:38px}}
    }}
    .place{{font-weight:750;letter-spacing:-2.5px;font-size:72px}}
    .value{{fill:#fff;font-size:23px;font-weight:550}}
    .flight{{animation:fly 7.5s ease-in-out infinite}}
    .route{{animation:dash 14s linear infinite}}
    .pulse{{animation:beat 7.5s ease-in-out infinite}}
    .done{{animation:confirm 7.5s ease-in-out infinite}}
    @keyframes fly{{0%,12%,88%,100%{{transform:translate(620px,89px) rotate(31deg)}}25%{{transform:translate(674px,78px) rotate(48deg)}}44%{{transform:translate(822px,148px) rotate(72deg)}}47%{{opacity:1}}53%,58%{{opacity:0;transform:translate(852px,164px) rotate(67deg)}}59%{{opacity:0;transform:translate(389px,175px) rotate(16deg)}}68%{{opacity:1}}}}
    @keyframes dash{{to{{stroke-dashoffset:-198}}}}
    @keyframes beat{{0%,58%,74%,100%{{opacity:1}}64%,70%{{opacity:.33}}}}
    @keyframes confirm{{0%,42%,66%,100%{{transform:scale(1)}}53%{{transform:scale(1.2)}}}}
    @media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
  </style>
</defs>
<g clip-path="url(#view)">
  <rect width="1240" height="396" fill="url(#sky)"/>
  <rect width="1240" height="396" fill="url(#haze)"/>
  <circle cx="1161" cy="151" r="49" fill="#fc653d"/>
  <circle cx="1161" cy="151" r="65" fill="none" stroke="#fff3cf" stroke-opacity=".6"/>
  <g fill="white" opacity=".76">
    <use xlink:href="#puff" transform="translate(-45 133) scale(1.6)"/>
    <use xlink:href="#puff" transform="translate(339 102)"/>
    <use xlink:href="#puff" transform="translate(688 131) scale(1.45)"/>
    <use xlink:href="#puff" transform="translate(1098 128) scale(1.8)"/>
    <use xlink:href="#puff" transform="translate(756 26) scale(.7)"/>
  </g>
  <path fill="#7daac9" opacity=".45" d="M0 226 177 174 279 228 433 181 552 219 611 199 691 244 864 161 1090 262 1240 218v178H0"/>
  <path fill="#5e84af" d="M0 299 393 203 557 253 603 241 723 284 938 222 1240 255v141H0"/>
  <path fill="#2c527f" d="M0 309q250-146 560-14t680-34v135H0"/>
  <path fill="url(#land)" d="M0 314q317-51 548-2t692-51v135H0"/>
  <g transform="translate(-10 94) scale(1.05 .58)">{mountains("Iceland")}</g>
  <g transform="translate(1250 94) scale(-1.05 .58)">{mountains("Kyoto")}</g>
  <path fill="url(#land)" d="M0 352q141-42 296-18t302 4q156-25 287-13t355 22v60H0Z"/>
  <g stroke="#294f97" stroke-width="3" fill="none" stroke-linecap="round" stroke-dasharray="7 11" class="route">
    <path d="M365 173C466 102 534 73 620 73S754 97 869 166"/>
  </g>
  <g transform="translate(46 38)">
    <circle cx="13" cy="14" r="13" fill="white"/>
    <circle cx="13" cy="14" r="8" fill="#e34140" class="pulse"/>
    <text x="38" y="23" class="caption long">{left}</text>
    <text x="42" y="29" class="short">{small_left}</text>
    <text x="-2" y="103" class="place">{a}</text>
  </g>
  <g transform="translate(895 38)">
    <g transform="translate(13 14)"><g class="done">
      <circle r="14" fill="#06785f"/><path d="m-6 0 4 4 8-9" fill="none" stroke="white" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>
    </g></g>
    <text x="40" y="23" class="caption long">{right}</text>
    <text x="42" y="29" class="short">{small_right}</text>
    <text x="-2" y="103" class="place">{b}</text>
  </g>
  <g class="flight" transform="translate(620 89) rotate(31)"><use xlink:href="#plane" transform="translate(-49 -49) scale(2.04)"/></g>
  <g transform="translate(514 145)">
    <path fill="#102653" opacity=".15" d="M0 22Q0 7 16 7H164L212 55V180Q212 196 196 196H16Q0 196 0 180Z"/>
    <path fill="#fff" d="M0 16Q0 0 16 0H164L212 48V173Q212 189 196 189H16Q0 189 0 173Z"/>
    <path fill="#bdd4ff" d="M164 0v34q0 14 14 14h34"/>
    <path d="M34 42h51m-51 23h105M34 88h79" stroke="#5a8aef" stroke-width="10" stroke-linecap="round"/>
    <path d="M0 116H212V173Q212 189 196 189H16Q0 189 0 173Z" fill="#2553d4"/>
    <text x="106" y="165" text-anchor="middle" style="fill:white;font-size:37px;font-weight:700">SKILL.md</text>
  </g>
  <text x="46" y="372" class="value long">{first}</text>
  <text x="1194" y="372" text-anchor="end" class="value long">{second}</text>
  <text x="46" y="376" class="value short">{map_on}</text>
  <text x="1194" y="376" text-anchor="end" class="value short">{map_off}</text>
</g></svg>
""".replace(' href="#tree"', ' xlink:href="#tree"')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for zh in [False, True]:
        target = ROOT / "docs/assets" / ("replay.zh-CN.svg" if zh else "replay.svg")
        data = illustration(zh)
        ElementTree.fromstring(data)
        if args.check:
            if target.read_text(encoding="utf-8") != data:
                raise SystemExit(f"Regenerate {target.name} with python tools/homepage.py.")
        else:
            target.write_text(data, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
