"""Start Studio or run the benchmark with a temporary local vision server.

No download, key or cloud service is needed. Only pass trusted executables and models.
Run this from a SkySkill development environment with Chromium already installed.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

import httpx

from skyskill.bundle import json_bytes
from skyskill.cli import HOME
from skyskill.evaluation import evaluate

PRIVATE = Path(__file__).resolve().parents[1] / ".skyskill"
EXECUTABLE = "llama-server.exe" if sys.platform == "win32" else "llama-server"


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def wait_for_server(process: subprocess.Popen, port: int, key: str) -> None:
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}",
        timeout=3,
        trust_env=False,
        headers={"Authorization": f"Bearer {key}"},
    ) as client:
        for _ in range(180):
            if process.poll() is not None:
                raise SystemExit("llama-server exited. Check the selected build and models.")
            try:
                if client.get("/health").status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.5)
    raise SystemExit("Timed out waiting for llama-server.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--server", type=Path, default=PRIVATE / "llama" / EXECUTABLE, help="Path to llama-server"
    )
    parser.add_argument(
        "--weights",
        type=Path,
        default=PRIVATE / "models" / "Qwen3VL-2B-Instruct-Q4_K_M.gguf",
        help="Vision model GGUF",
    )
    parser.add_argument(
        "--projector",
        type=Path,
        default=PRIVATE / "models" / "mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf",
        help="Matching mmproj GGUF",
    )
    parser.add_argument("--model", default="Qwen3-VL-2B-Instruct")
    parser.add_argument("--threads", default=3, type=int)
    parser.add_argument(
        "--data", type=Path, default=HOME / "studio", help="Private Studio data directory"
    )
    parser.add_argument(
        "--no-open", action="store_true", help="Print the private link without opening a tab"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--test-studio",
        action="store_true",
        help="Run the opt-in Studio integration test with pytest",
    )
    mode.add_argument(
        "--benchmark",
        "--out",
        dest="out",
        type=Path,
        help="Run the full benchmark instead of Studio",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="Check startup, model access and shutdown without recording",
    )
    args = parser.parse_args()
    if args.out and args.out.exists():
        parser.error("The report requires a new path.")
    if not 1 <= args.threads <= 64:
        parser.error("Choose 1-64 threads.")
    paths = {"server": args.server, "weights": args.weights, "projector": args.projector}
    if not all(p.is_file() for p in paths.values()):
        parser.error("Supply an existing llama-server, model and projector. See docs/vision.md.")
    hashes = {}
    if args.out:
        print("Computing SHA-256 for the executable and weights.", flush=True)
        hashes = {name: digest(file) for name, file in paths.items()}
    with closing(socket.socket()) as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    options = [
        "--no-webui",
        "--threads",
        str(args.threads),
        "--parallel",
        "1",
        "-c",
        "4096",
        "-b",
        "128",
        "-ub",
        "64",
        "--no-warmup",
        "-ngl",
        "0",
    ]
    command = [
        str(args.server.resolve()),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "-m",
        str(args.weights.resolve()),
        "--mmproj",
        str(args.projector.resolve()),
        "--alias",
        args.model,
        *options,
    ]
    key = secrets.token_urlsafe(28)
    previous = os.environ.get("SKYSKILL_LOCAL_KEY")
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    env = os.environ.copy()
    env.pop("OPENAI_API_KEY", None)
    env["LLAMA_API_KEY"] = key
    process = subprocess.Popen(
        command, env=env, creationflags=flags, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        print("Starting a local model on this device...", flush=True)
        wait_for_server(process, port, key)
        os.environ["SKYSKILL_LOCAL_KEY"] = key
        if args.test_studio:
            test = Path(__file__).resolve().parents[1] / "tests/test_live_studio.py"
            return subprocess.run(
                [sys.executable, "-I", "-m", "pytest", "-q", "--tb=short", str(test)],
                env={
                    **os.environ,
                    "SKYSKILL_TEST_MODEL": args.model,
                    "SKYSKILL_TEST_PORT": str(port),
                },
                check=False,
            ).returncode
        if args.check:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as client:
                rejected = client.get("/v1/models")
                allowed = client.get("/v1/models", headers={"Authorization": f"Bearer {key}"})
                allowed.raise_for_status()
                ids = [item["id"] for item in allowed.json()["data"]]
                if rejected.status_code not in {401, 403} or args.model not in ids:
                    raise SystemExit(
                        "The server must require authentication and expose the configured model."
                    )
                print(json.dumps({"status": "ready", "model": args.model, "authentication": True}))
                return 0
        if not args.out:
            from skyskill.studio import LocalModel, serve

            serve(
                args.data,
                open_browser=not args.no_open,
                local=LocalModel(model=args.model, port=port),
            )
            return 0
        print(
            "Running the full benchmark on synthetic recordings. CPU inference may take minutes.",
            flush=True,
        )
        start = time.perf_counter()
        report = asyncio.run(evaluate(local_vision=True, local_port=port, model=args.model))
        report["vision"]["server"] = {
            "runtime": "llama.cpp",
            "arguments": options,
            "sha256": hashes,
        }
        report["elapsed_s"] = round(time.perf_counter() - start, 2)
    finally:
        if previous is None:
            os.environ.pop("SKYSKILL_LOCAL_KEY", None)
        else:
            os.environ["SKYSKILL_LOCAL_KEY"] = previous
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("xb") as stream:
        stream.write(json_bytes(report))
    for section in report["suites"]:
        print(f"{section} {report[section]['passed']}/{report[section]['total']}")
    print("Report saved to", args.out)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
