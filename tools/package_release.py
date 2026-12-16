"""Validate release archives, assemble the source ZIP, example, guide and SHA-256 list.

Run from a clean checkout after "uv build". The output directory must already
contain just the new wheel, sdist and optionally the Studio walkthrough.
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

from skyskill import __version__
from skyskill.bundle import archive, check_skill

ROOT = Path(__file__).resolve().parents[1]
VERSION = __version__
PACKAGE = f"skyskill-{VERSION}"
SOURCE = f"SkySkill-{VERSION}"
EXTRA = {
    "README.md",
    "README.zh-CN.md",
    "LICENSE",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "CHANGELOG.md",
    "Start-SkySkill.cmd",
    "Start-SkySkill-AI.cmd",
    "start.sh",
    "INSTALL.md",
    "tools/windows_starter.py",
    "uv.lock",
    "pyproject.toml",
    "docs/vision.md",
    "docs/results/qwen3-vl-2b.json",
    "docs/results/windows.json",
    "docs/assets/studio.png",
    "docs/assets/studio.zh-CN.png",
    "docs/assets/studio.gif",
    "docs/assets/studio.zh-CN.gif",
    "docs/assets/replay.svg",
    "docs/assets/replay.zh-CN.svg",
    "docs/cli.md",
    "docs/cli.zh-CN.md",
    "tools/homepage.py",
    "tools/site.py",
    "website/index.html",
    "website/style.css",
    "website/site.js",
    "website/strings.json",
    "website/flight.svg",
    "website/landscape.svg",
    "website/en.vtt",
    "website/zh.vtt",
    "tools/local_ai.py",
    "tools/generated.py",
    "schemas/trace.schema.json",
    "schemas/workflow.schema.json",
    "examples/plan-field-trip/manifest.json",
    "examples/inputs.json",
    "tests/test_live_studio.py",
}
BLOCKED = {
    ".scratch",
    ".skyskill",
    ".env",
    "recordings",
    "__pycache__",
    ".venv",
    "node_modules",
    "sessions",
}
SUFFIXES = {".exe", ".dll", ".pem", ".gguf", ".pyc", ".key", ".log", ".har", ".mp4"}


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def safe(names: set[str]) -> None:
    for item in names:
        path = PurePosixPath(item)
        if path.is_absolute() or ".." in path.parts or "\\" in item or ":" in item:
            raise ValueError(f"Unsafe archive path: {item}")
        if BLOCKED.intersection(path.parts) or path.suffix.lower() in SUFFIXES:
            raise ValueError(f"Unexpected local file: {item}")
        if (
            path.suffix.lower() in {".webm", ".jpg"} or path.name == "trace.json"
        ) and "/assets/practice/" not in item:
            raise ValueError(f"Unexpected recording: {item}")


def validate(dist: Path) -> None:
    tracked = {p for p in git("ls-files", "-z").decode().split("\0") if p}
    safe(tracked)
    package = {p.removeprefix("src/") for p in tracked if p.startswith("src/skyskill/")}
    required = {
        "skyskill/assets/practice/screen.webm",
        "skyskill/studio_ui/jakarta.woff2",
        "skyskill/benchmarks/lab.html",
        "skyskill/benchmarks/trace_cases.json",
    }
    if required - package:
        raise ValueError(f"Missing source assets: {required - package}")
    with zipfile.ZipFile(dist / f"{PACKAGE}-py3-none-any.whl") as wheel:
        names = set(wheel.namelist())
        safe(names)
        payload = {p for p in names if p.startswith("skyskill/")}
        if payload != package:
            raise ValueError(f"Wheel and source tree differ: {payload ^ package}")
        if wheel.testzip():
            raise ValueError("Wheel CRC check failed")
        for name in package:
            if wheel.read(name) != (ROOT / "src" / name).read_bytes():
                raise ValueError(f"Stale wheel contents: {name}")
    with tarfile.open(dist / f"{PACKAGE}.tar.gz") as source:
        items = {entry.name.removeprefix(PACKAGE + "/") for entry in source if entry.isfile()}
        safe(items)
        expected = EXTRA | {"src/" + p for p in package}
        if expected - items:
            raise ValueError(f"Incomplete source distribution: {expected - items}")
    print(f"Checked {len(package)} package files and {len(items)} source distribution files.")


def prepare(folder: Path, windows_uv: Path | None = None) -> None:
    if git("status", "--porcelain"):
        raise SystemExit("Commit the reviewed changes before assembling a release.")
    inputs = {f"{PACKAGE}-py3-none-any.whl", f"{PACKAGE}.tar.gz", "SkySkill-Studio.mp4"}
    if any(not path.is_file() or path.name not in inputs for path in folder.iterdir()):
        raise ValueError(
            "Choose a fresh build directory with just this version's distribution files."
        )
    validate(folder)
    zipped = folder / f"{SOURCE}-source.zip"
    git("archive", "--format=zip", f"--prefix={SOURCE}/", "--output", str(zipped.resolve()), "HEAD")
    with zipfile.ZipFile(zipped) as source:
        paths = {p.removeprefix(SOURCE + "/") for p in source.namelist() if not p.endswith("/")}
        safe(paths)
        if EXTRA - paths or source.testzip():
            raise ValueError("Source ZIP validation failed.")
    plan = check_skill(ROOT / "examples/plan-field-trip")
    (folder / (plan.name + ".zip")).write_bytes(archive(plan))
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools/guide.py"),
            "--out",
            str(folder / "SkySkill-guide.html"),
        ],
        check=True,
    )
    if windows_uv is not None:
        from windows_starter import build_starter

        build_starter(folder, windows_uv)
    files = sorted(folder.iterdir(), key=lambda p: p.name)
    with (folder / "SHA256SUMS").open("x", encoding="utf-8", newline="\n") as stream:
        for path in files:
            line = f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}"
            print(line)
            stream.write(line + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument(
        "--windows-uv", type=Path, help="Directory with pinned uv Windows ZIP and both licenses"
    )
    args = parser.parse_args()
    if args.check_only:
        validate(args.dist)
    else:
        prepare(args.dist, args.windows_uv)
