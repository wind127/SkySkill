"""Package the reviewed Windows launcher with a pinned uv and the built wheel.

No runtime binaries enter the source tree. Supply the three unmodified upstream
files listed in INPUTS in an external directory. See CONTRIBUTING.md.
"""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from skyskill import __version__

ROOT = Path(__file__).resolve().parents[1]
UV = "0.11.28"
UV_NAME = "uv-x86_64-pc-windows-msvc.zip"
INPUTS = {
    UV_NAME: "0a23463216d09c6a72ff80ef5dc5a795f07dc1575cb84d24596c2f124a441b7b",
    "LICENSE-MIT": "860e3d7a86b84e6a7012c7a635fc64df475cebc6cce34dfeb73a5982ec58176c",
    "LICENSE-APACHE": "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
}
WHEEL = f"skyskill-{__version__}-py3-none-any.whl"
STARTER = "SkySkill-Windows-x64.zip"


def require_sources(directory: Path) -> None:
    for name, expected in INPUTS.items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Unexpected uv {UV} input: {name}")


def pylock(wheel: bytes) -> bytes:
    version = subprocess.check_output(["uv", "--version"], text=True).split()
    if version[:2] != ["uv", UV]:
        raise ValueError(f"Build the Windows starter with uv {UV}.")
    pins = subprocess.check_output(
        [
            "uv",
            "export",
            "--locked",
            "--all-extras",
            "--no-dev",
            "--no-emit-project",
            "--format",
            "pylock.toml",
            "--no-header",
            "--no-annotate",
            "--quiet",
        ],
        cwd=ROOT,
    )
    if (
        b"hashes = { sha256" not in pins
        or b'"playwright"' not in pins
        or b'"pywinauto"' not in pins
    ):
        raise ValueError("Expected hashed runtime dependencies, including Windows support.")
    local = (
        f'[[packages]]\nname = "skyskill"\nversion = "{__version__}"\n'
        f'wheels = [{{ path = "{WHEEL}", hashes = {{ sha256 = "{hashlib.sha256(wheel).hexdigest()}" }} }}]\n'
    )
    return pins.replace(b"\r\n", b"\n").rstrip() + b"\n\n" + local.encode("ascii")


def starter_doc(name: str) -> bytes:
    # The starter contains the installed wheel, not a source checkout.
    text = (ROOT / name).read_text(encoding="utf-8")
    base = f"https://github.com/wind127/SkySkill/blob/v{__version__}/docs/"
    return text.replace("](docs/", "](" + base).encode("utf-8")


def build_starter(dist: Path, uv_files: Path) -> Path:
    require_sources(uv_files)
    wheel = (dist / WHEEL).read_bytes()
    with ZipFile(uv_files / UV_NAME) as upstream:
        binary = upstream.read("uv.exe")
    launcher = (ROOT / "Start-SkySkill.cmd").read_bytes().replace(b"\r\n", b"\n")
    files = {
        "Start-SkySkill.cmd": launcher.replace(b"\n", b"\r\n"),
        "runtime/uv.exe": binary,
        "runtime/uv-LICENSE-MIT": (uv_files / "LICENSE-MIT").read_bytes(),
        "runtime/uv-LICENSE-APACHE": (uv_files / "LICENSE-APACHE").read_bytes(),
        "runtime/NOTICE.txt": (
            f"SkySkill {__version__} - https://github.com/wind127/SkySkill\n"
            f"uv {UV} - https://github.com/astral-sh/uv/releases/tag/{UV}\n"
            f"Upstream archive SHA-256 {INPUTS[UV_NAME]}\n"
            "First run installs Python, locked dependencies and, if needed, Chromium. "
            "No vision model is bundled.\n"
        ).encode("ascii"),
        "runtime/LICENSE": (ROOT / "LICENSE").read_bytes(),
        "runtime/INSTALL.md": starter_doc("INSTALL.md"),
        "runtime/SECURITY.md": starter_doc("SECURITY.md"),
        "runtime/pylock.toml": pylock(wheel),
        f"runtime/{WHEEL}": wheel,
    }
    out = dist / STARTER
    with ZipFile(out, "x") as archive:
        for name, contents in files.items():
            info = ZipInfo("SkySkill/" + name)
            info.create_system = 0
            archive.writestr(info, contents, compress_type=ZIP_DEFLATED, compresslevel=6)
    with ZipFile(out) as archive:
        if archive.testzip() or len(archive.namelist()) != len(files):
            raise ValueError("Windows starter archive verification failed.")
    return out
