"""Build both README editions into one offline release guide with embedded screenshots."""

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
    name = "README.zh-CN.md" if chinese else "README.md"
    body = (ROOT / name).read_text(encoding="utf-8")
    # Keep Markdown HTML off. The only raw tag in the READMEs is the title logo.
    body = "# SkySkill\n" + body.partition("\n")[2]
    content = MarkdownIt("commonmark", {"html": False}).enable("table").render(body)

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
    filename = "studio.zh-CN.png" if chinese else "studio.png"
    data = encode(ROOT / "docs/assets" / filename, "image/png")
    content = content.replace('src="docs/assets/' + filename + '"', f'src="{data}"')
    if content.count('src="data:image/png;') != 1 or content.count("<pre>") != 3:
        raise ValueError("Check guide screenshot and CLI samples.")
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
article{padding-top:44px;padding-bottom:80px}p{margin:16px 0}a{color:#154bcc;text-underline-offset:3px}
h1,h2,h3{font-weight:700;line-height:1.28;letter-spacing:-.025em;color:#101f40}
h1{margin:0;font-size:clamp(42px,7vw,66px)}h1+p{font-size:21px;color:#294dc1;margin:8px 0 18px}
h2{font-size:30px;margin:52px 0 16px;padding-top:32px;border-top:1px solid #dce3f3}
h3{margin:36px 0 15px;font-size:22px}li{margin:10px 0}ul,ol{padding-left:1.4em}li::marker{color:#2452d9}
article img{width:100%;border-radius:15px;border:1px solid #dce3f3;display:block;margin:27px 0}
code{font: .9em/1.6 ui-monospace,Consolas,monospace;overflow-wrap:anywhere;color:#193a8f;
background:#eaf0fc;border-radius:5px;padding:2px 5px}
pre{background:#102044;color:#f3f7ff;border-radius:14px;padding:48px 20px 20px;position:relative}
pre code{font-size:14px;white-space:pre-wrap;color:inherit;padding:0;background:transparent}
pre button{position:absolute;right:12px;top:10px;font-size:12px;color:#e7eeff;
background:#283f71;border:1px solid #465e8f}table{border-collapse:collapse;width:100%;font-size:.95em}
tr{border-bottom:1px solid #dce3f3}th,td{padding:11px;text-align:left}th{background:#edf2ff}
td:last-child,th:last-child{white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}
@media(max-width:550px){nav,article{padding-inline:17px}nav{gap:6px}body{font-size:16px}
nav span{font-size:12px}nav a{font-size:13px}pre{padding-inline:13px}td,th{padding-inline:6px}}
@media print{header,pre button{display:none}body{font-size:12pt}pre{color:inherit;white-space:pre-wrap}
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
  const label=zh?'复制命令':'Copy commands';button.textContent=label;
  button.onclick=async()=>{
    const code=pre.querySelector('code');
    try{await navigator.clipboard.writeText(code.textContent);
        button.textContent=zh?'已复制':'Copied';}
    catch{const range=document.createRange();range.selectNodeContents(code);
      const selection=getSelection();selection.removeAllRanges();selection.addRange(range);
      button.textContent=zh?'已选中，请手动复制':'Selected for copying';}
    setTimeout(()=>button.textContent=label,2300);
  };
  pre.append(button);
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
