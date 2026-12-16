"""Collect a small offline subset from pinned, unmodified upstream packages.

npm install --prefix .scratch/vendor --ignore-scripts --no-audit --no-fund \
    @fontsource-variable/plus-jakarta-sans@5.3.1 lucide-static@1.93.0
"""

from pathlib import Path
from shutil import copyfile

root = Path(".scratch/vendor/node_modules")
out = Path("src/skyskill/studio_ui")
out.mkdir(exist_ok=True)
font = root / "@fontsource-variable/plus-jakarta-sans"
icons = root / "lucide-static"
copyfile(font / "files/plus-jakarta-sans-latin-wght-normal.woff2", out / "jakarta.woff2")
copyfile(font / "LICENSE", out / "OFL-Jakarta.txt")
copyfile(icons / "LICENSE", out / "LICENSE-Lucide.txt")
names = [
    "activity",
    "archive",
    "arrow-down",
    "arrow-left",
    "arrow-right",
    "arrow-up-right",
    "audio-lines",
    "badge-check",
    "book-open",
    "box",
    "braces",
    "check",
    "check-check",
    "check-circle-2",
    "chevron-down",
    "chevron-left",
    "chevron-right",
    "chevrons-up-down",
    "circle",
    "circle-alert",
    "circle-check",
    "circle-dot",
    "circle-help",
    "circle-pause",
    "circle-play",
    "circle-stop",
    "clapperboard",
    "clipboard-list",
    "cloud",
    "cloud-off",
    "code-xml",
    "command",
    "compass",
    "copy",
    "download",
    "ellipsis",
    "external-link",
    "eye",
    "file-code",
    "file-down",
    "file-text",
    "film",
    "folder",
    "folder-open",
    "globe",
    "grip-vertical",
    "hard-drive",
    "history",
    "house",
    "info",
    "keyboard",
    "languages",
    "layers",
    "list",
    "list-checks",
    "loader-circle",
    "lock",
    "map",
    "maximize",
    "message-square",
    "monitor",
    "mouse-pointer-2",
    "mouse-pointer-click",
    "notebook-pen",
    "package",
    "panel-left",
    "panel-right",
    "pause",
    "pencil",
    "pencil-line",
    "play",
    "plus",
    "radio",
    "refresh-cw",
    "rotate-ccw",
    "scan",
    "search",
    "settings-2",
    "shield-check",
    "shield-alert",
    "sliders-horizontal",
    "sparkles",
    "square",
    "square-check",
    "square-pen",
    "terminal",
    "timer",
    "toggle-left",
    "trash-2",
    "type",
    "undo-2",
    "variable",
    "video",
    "wand-sparkles",
    "x",
    "zoom-in",
]
svg = ['<svg xmlns="http://www.w3.org/2000/svg">']
for name in sorted(set(names)):
    path = icons / "icons" / f"{name}.svg"
    if not path.is_file():
        print("Skipped unavailable icon", name)
        continue
    content = (
        path.read_text(encoding="utf-8")
        .split("<svg", 1)[1]
        .split(">", 1)[1]
        .split("</svg>")[0]
        .strip()
    )
    svg.append(f'<symbol id="{name}" viewBox="0 0 24 24">{content}</symbol>')
svg.append("</svg>")
(out / "icons.svg").write_text("\n".join(svg) + "\n", encoding="utf-8", newline="\n")
