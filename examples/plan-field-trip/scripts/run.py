#!/usr/bin/env python3
"""Run this skill via an installed SkySkill runtime. Preview is the default."""

import sys
from pathlib import Path

if __name__ == "__main__":
    try:
        from skyskill.cli import main
    except ImportError:
        raise SystemExit("Install SkySkill from https://github.com/wind127/SkySkill first.") from None

    directory = Path(__file__).resolve().parents[1]
    raise SystemExit(main(["run", str(directory), *sys.argv[1:]]))
