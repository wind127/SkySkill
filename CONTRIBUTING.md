# Contributing

Use synthetic data throughout development. Do not attach personal screen recordings, access tokens, real input files or private application URLs to an issue or pull request. See [SECURITY.md](SECURITY.md) for private disclosures.

## Set up

From a clean checkout with [uv](https://docs.astral.sh/uv/) installed, use the lockfile to create a project environment.

```bash
uv sync --locked --all-extras --python 3.12
uv run --no-sync python -m playwright install chromium
uv run --no-sync skyskill doctor
```

Use `python -m playwright install --with-deps chromium` when managing dependencies on a new Linux runner. Windows UI Automation tests require an interactive Windows desktop and the native extra. The bundled Win32 fixture never uses a user's open application.

## Validate a change

```bash
uv run --no-sync ruff check src tests tools
uv run --no-sync ruff format --check src tests tools
uv run --no-sync mypy src/skyskill
uv run --no-sync python tools/generated.py --check
uv run --no-sync python -m pytest -q
uv run --no-sync skyskill eval --quick
uv build
```

The default pytest run exercises browser recordings, changed layouts, counterfactual failures, actual loopback HTTP requests, Studio, exported scripts and MCP stdio. It skips the real model test unless explicitly configured. `python tools/local_ai.py --test-studio` starts a trusted local model for that test when the optional [vision files](docs/vision.md) are available.

To debug a narrow slice, use `python -m pytest -m "not browser and not native"`, `python -m pytest -m browser` or `python -m pytest -m native` inside the activated environment. For machine-readable benchmark output use `skyskill eval --out artifacts/report.json`. Choose a new filename on each run.

## Contracts and examples

- Read the [architecture](docs/architecture.md). Keep captured text, images and model annotations untrusted. Changes to the driver must not allow a model-authored command or blind coordinate fallback.
- Add a small reproducer and expected failure before changing behavior. Distinguish visibility from a result bound to the supplied input. Check that reports omit input values by default.
- For a contract change, review schema compatibility and regenerate with `python tools/generated.py`. Commit the [example bundle](examples/plan-field-trip) and the [schemas](schemas) together. A directory checked out from Git must still pass `skyskill check`.
- New benchmark tasks need a demonstration, independent expected output, new replay values, ordered operations and expected approval IDs. Avoid changing an oracle to make a failing implementation pass. Document any limitations. See [the methodology](docs/evaluation.md).
- The checked-in practice video and stills are **synthetic**. `tools/bake_demo.py` uses only the included fixture. Never substitute private media. `python tools/studio_preview.py artifacts/previews` renders the working UI against a disposable library.
- The static UI needs no Node runtime. See `tools/vendor_assets.py` for the pinned asset sources. Preserve the upstream license files. Format the Studio JavaScript, CSS and HTML with Prettier using a print width of 108 when changing them.
- Keep the English and Chinese guides consistent. Check commands, UI names, images and measured counts in both.

## Pull requests

Explain the behavior change, include a synthetic reproduction and list the platforms and tests you actually exercised. Flag any new network permission, additional captured data, compatibility break or effect on an approval gate.

## Releasing from a clean checkout

Build the distributions with `uv build`. Use `python tools/package_release.py --check-only` to compare runtime files with Git. The optional walkthrough can be recorded with `python tools/studio_tour.py artifacts/tour` and copied to the build directory as `SkySkill-Studio.mp4` after inspection. Use `python tools/package_release.py` to create a source ZIP, example ZIP, bilingual offline guide and SHA-256 list from a clean commit. No command in these tools publishes files.
