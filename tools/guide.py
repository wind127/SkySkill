"""Build one bilingual, offline guide with the launch prompt, short demo and CLI."""

from __future__ import annotations

import argparse
import base64
import html
import re
from pathlib import Path

from markdown_it import MarkdownIt

from skyskill import __version__

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = f"https://github.com/wind127/SkySkill/blob/v{__version__}/"


def encode(path: Path, mime: str) -> str:
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def edition(chinese: bool) -> str:
    suffix = ".zh-CN" if chinese else ""
    name = f"README{suffix}.md"
    body = (ROOT / name).read_text(encoding="utf-8")
    # Keep Markdown HTML off. The only raw tag in the READMEs is the title logo.
    body = "# SkySkill\n" + body.partition("\n")[2]
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    content = md.render(body)
    more = (ROOT / f"docs/cli{suffix}.md").read_text(encoding="utf-8").split("\n", 4)[4]
    more = more.replace("](../INSTALL.md", "](INSTALL.md")
    more = re.sub(r"\]\((windows|vision)\.md\)", r"](docs/\1.md)", more)
    label = "录制第一个技能与命令行用法" if chinese else "First recording and CLI commands"
    top, _, bottom = content.rpartition("<h2>")
    content = (
        top + f"<details><summary>{label}</summary>{md.render(more)}</details>" + "<h2>" + bottom
    )

    def anchor(match: re.Match[str]) -> str:
        path = html.unescape(match[1])
        if path in {"README.zh-CN.md", "README.md"}:
            value = "#zh" if "zh-CN" in path else "#en"
        elif path.startswith("https://"):
            value = path
        elif not path.startswith("/") and (ROOT / path.split("#")[0]).is_file():
            value = ORIGIN + path
        else:
            raise ValueError(f"Unresolved documentation link {path!r}")
        return f'href="{html.escape(value, quote=True)}"'

    content = re.sub('href="([^"]+)"', anchor, content)
    assets = ROOT / "docs/assets"
    hero = f"replay{suffix}.svg"
    clip, still = f"studio{suffix}.gif", f"studio{suffix}.png"
    content = content.replace(
        f'src="docs/assets/{hero}"',
        f'class="flight" src="{encode(assets / hero, "image/svg+xml")}"',
    )
    animated = encode(assets / clip, "image/gif")
    screenshot = encode(assets / still, "image/png")
    content = content.replace(
        f'src="docs/assets/{clip}"', f'class="demo" src="{screenshot}" data-clip="{animated}"'
    )
    if (
        content.count('class="flight"') != 1
        or content.count('class="demo"') != 1
        or content.count('class="language-text"') != 1
        or content.count('class="language-bash"') != 2
        or 'src="docs/' in content
    ):
        raise ValueError("Check the guide's illustrations, agent prompt and CLI samples.")
    return content


TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>SkySkill · Guide / 使用指南</title>
<link rel="icon" href="@@logo@@">
<style>
*{box-sizing:border-box}body{margin:0;background:#fbfcff;color:#1a2946;font:17px/1.78 system-ui,
"Segoe UI","Microsoft YaHei",sans-serif}header{background:#fff;border-bottom:1px solid #e1e7f4}
nav,article{max-width:912px;margin:auto;padding:0 28px}
nav{height:64px;display:flex;align-items:center;gap:12px;font-size:14px}
nav img{width:30px}nav b{font-size:19px}nav span{color:#576784;margin-right:auto}
nav a,button{padding:6px 10px;background:#edf2ff;border-radius:7px;font-weight:600;border:none;
text-decoration:none;cursor:pointer;font-size:14px}
nav a[aria-current]{background:#224adb;color:white}
article{padding-top:26px;padding-bottom:60px}p{margin:14px 0}a{color:#154bcc;text-underline-offset:3px}
button{color:#133a97}button:hover,nav a:hover{filter:brightness(.95)}
:focus-visible{outline:3px solid #f88447;outline-offset:4px}
h1,h2,h3{font-weight:700;line-height:1.28;letter-spacing:-.025em;color:#101f40}
h1{margin:0;font-size:clamp(36px,6vw,55px)}h1+p{font-size:16px;margin:4px 0 17px}
h1+p strong{font-size:20px;color:#2149c4}
h2{font-size:28px;margin:40px 0 16px;padding-top:28px;border-top:1px solid #dce3f3}
h2:first-of-type{margin:20px 0 8px;padding-top:0;border:0}
h3{margin:36px 0 15px;font-size:22px}li{margin:10px 0}ul,ol{padding-left:1.4em}li::marker{color:#2452d9}
article img{width:100%;display:block;margin:17px 0}
article .demo{border-radius:15px;border:1px solid #dce3f3;margin-bottom:9px}
details{margin-top:28px;border:1px solid #dce3f3;border-radius:12px;padding:15px 20px}
summary{cursor:pointer;color:#193a8f;font-weight:650}details h2{font-size:23px}
code{font: .9em/1.6 ui-monospace,Consolas,monospace;overflow-wrap:anywhere;color:#193a8f;
background:#eaf0fc;border-radius:5px;padding:2px 5px}
pre{background:#102044;color:#f3f7ff;border-radius:14px;padding:48px 20px 20px;position:relative}
pre code{font-size:14px;white-space:pre-wrap;color:inherit;padding:0;background:transparent}
pre button{position:absolute;right:12px;top:10px;font-size:13px;color:#e7eeff;
background:#283f71;border:1px solid #465e8f}table{border-collapse:collapse;width:100%;font-size:.95em}
pre.prompt{padding:20px 18px;display:flex;align-items:center;gap:15px;justify-content:space-between}
pre.prompt code{font:500 16px/1.6 system-ui,"Microsoft YaHei",sans-serif;white-space:pre-wrap}
pre.prompt button{position:static;flex:none;background:#335ced;border:0;padding:10px 15px;color:white}
tr{border-bottom:1px solid #dce3f3}th,td{padding:11px;text-align:left}th{background:#edf2ff}
th:first-child,td:first-child{width:20%;font-weight:650}
@media(max-width:720px){pre.prompt{flex-direction:column;align-items:stretch}
table,tbody,tr,td{display:block}thead{position:absolute;clip-path:inset(50%);width:1px;overflow:hidden}
td:first-child{width:auto;color:#2149c4;font-size:17px}td{padding:4px 0}
td:nth-child(2){color:#596883}tr{padding:9px 0}h1+p strong{font-size:clamp(15px,4.5vw,20px)}}
@media(max-width:550px){nav,article{padding-inline:17px}nav{gap:6px}body{font-size:16px}
nav span{font-size:12px}nav a{font-size:13px}pre{padding-inline:13px}h2{font-size:23px}
nav img{width:24px}nav b{font-size:17px}pre.prompt code{font-size:clamp(13px,4vw,16px)}h1+p{font-size:14px}details{padding:12px}}
@media print{header,button{display:none}body{font-size:12pt}pre{color:inherit;white-space:pre-wrap}
pre,table,img{break-inside:avoid}article{padding:0}h2,h3{break-after:avoid}}
</style></head>
<body><header><nav><img src="@@logo@@" alt=""><b>SkySkill</b><span>v@@version@@</span>
<a href="#zh">中文</a><a href="#en">English</a></nav></header>
<main><article id="zh" lang="zh-CN">@@zh@@</article><article id="en" lang="en" hidden>@@en@@</article></main>
<script>
const articles=[...document.querySelectorAll('article')];
function show(){
  const name=location.hash==='#en'?'en':'zh';
  document.documentElement.lang=name==='zh'?'zh-CN':'en';
  for(const article of articles) article.hidden=article.id!==name;
  document.querySelectorAll('nav a').forEach(a=>{
    if(a.hash==='#'+name)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
  });
  window.scrollTo(0,0);
}
for(const pre of document.querySelectorAll('pre')){
  const button=document.createElement('button'),zh=pre.closest('article').id==='zh';
  const code=pre.querySelector('code'),prompt=code.className==='language-text';
  const label=prompt?(zh?'复制部署提示词':'Copy prompt'):(zh?'复制命令':'Copy commands');
  if(prompt){pre.className='prompt';code.textContent=code.textContent.trim();}
  button.textContent=label;button.setAttribute('aria-live','polite');
  button.onclick=async()=>{
    try{await navigator.clipboard.writeText(code.textContent);
        button.textContent=zh?'已复制':'Copied';}
    catch{const range=document.createRange();range.selectNodeContents(code);
      const selection=getSelection();selection.removeAllRanges();selection.addRange(range);
      button.textContent=zh?'已选中，请手动复制':'Selected for copying';}
    setTimeout(()=>button.textContent=label,2300);
  };
  pre.append(button);
}
for(const article of articles){
  const demo=article.querySelector('.demo'),still=demo.src,zh=article.id==='zh';
  const toggle=document.createElement('button');
  function play(active){
    demo.src=active?demo.dataset.clip:still;
    toggle.textContent=active?(zh?'查看静态截图':'Show still image'):(zh?'播放操作演示':'Play demo');
  }
  toggle.onclick=()=>play(demo.src===still);
  demo.closest('p').after(toggle);
  play(!matchMedia('(prefers-reduced-motion: reduce)').matches);
  const help=article.querySelector('details');
  for(const link of article.querySelectorAll('a[href*="/docs/cli"]')){
    link.onclick=e=>{e.preventDefault();help.open=true;help.querySelector('summary').focus();help.scrollIntoView();};
  }
}
window.addEventListener('hashchange',show);
window.addEventListener('load',show);show();
</script></body></html>
"""


def build() -> str:
    logo = encode(ROOT / "src/skyskill/studio_ui/mark.svg", "image/svg+xml")
    return (
        TEMPLATE.replace("@@logo@@", logo)
        .replace("@@version@@", __version__)
        .replace("@@zh@@", edition(True))
        .replace("@@en@@", edition(False))
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist/SkySkill-guide.html")
    destination = parser.parse_args().out
    guide = build()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x", encoding="utf-8", newline="\n") as f:
        f.write(guide)
    print(destination)
