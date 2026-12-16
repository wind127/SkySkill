"""Regenerate the checked-in example skill and machine-readable public contracts."""

from __future__ import annotations

import argparse
from pathlib import Path

from skyskill.bundle import check_skill, json_bytes, render
from skyskill.cli import SAMPLE_INPUT
from skyskill.library import practice
from skyskill.models import Trace, Workflow

ROOT = Path(__file__).resolve().parents[1]


def files() -> dict[Path, bytes]:
    skill = practice()
    artifacts = {
        ROOT / "examples" / skill.name / name: data for name, data in render(skill).items()
    }
    artifacts[ROOT / "examples" / "inputs.json"] = json_bytes(SAMPLE_INPUT)
    artifacts[ROOT / "schemas" / "trace.schema.json"] = json_bytes(Trace.model_json_schema())
    artifacts[ROOT / "schemas" / "workflow.schema.json"] = json_bytes(Workflow.model_json_schema())
    return artifacts


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Verify without changing files")
    check = parser.parse_args().check
    invalid = []
    for path, content in files().items():
        if path.is_file() and path.read_bytes() == content:
            continue
        if check:
            invalid.append(str(path.relative_to(ROOT)))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    if invalid:
        raise SystemExit("Regenerate with python tools/generated.py: " + ", ".join(invalid))
    check_skill(ROOT / "examples" / "plan-field-trip")
    print("Example and schemas verified.")


if __name__ == "__main__":
    main()
