#!/bin/sh
# Run with "sh start.sh" from an extracted release or checkout.
set -eu
cd -P "$(dirname "$0")"
export PYTHONUTF8=1 PLAYWRIGHT_SKIP_BROWSER_GC=1
envdir=.venv-skyskill
python="$envdir/bin/python"

if [ -x "$python" ] && "$python" -I -c 'from skyskill.cli import _prepare; import playwright' 2>/dev/null; then
    exec "$python" -I -m skyskill start "$@"
fi

echo "SkySkill | Preparing a private environment. First use needs internet." >&2
if command -v uv >/dev/null 2>&1; then
    UV_PROJECT_ENVIRONMENT="$envdir" uv sync --locked --all-extras --no-dev --inexact --python 3.12 \
        --group build --no-build-isolation-package skyskill
elif command -v python3 >/dev/null 2>&1 && python3 -I -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
    python3 -I -m venv "$envdir"
    "$python" -I -m pip install -e ".[mcp]"
else
    echo "Install uv or Python 3.10+ with venv, then run this command again. See INSTALL.md." >&2
    exit 1
fi
exec "$python" -I -m skyskill start "$@"
