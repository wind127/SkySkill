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
- Regenerate the homepage artwork with `python tools/homepage.py`. Capture short GIFs from the bundled practice library with `python tools/studio_preview.py artifacts/clips --clips`. Inspect both languages before copying the GIFs to `docs/assets`.
- Set `SKYSKILL_TEST_SETUP=1` to run the fresh-install and offline-restart test. It uses a disposable source checkout and can download dependencies. CI runs it on every supported runner. The uv launchers install the locked `build` group before building SkySkill in their private environment. This [two-phase install](https://docs.astral.sh/uv/concepts/projects/config/) avoids looking up a new Hatchling version on each fresh install.

## Public homepage

The static English and Chinese editions live on the `gh-pages` branch. Build them in a new folder with `python tools/site.py artifacts/home --movie artifacts/tour/SkySkill-Studio.mp4`. Use the [reviewed public walkthrough](https://github.com/wind127/SkySkill/releases/download/v0.1.0/SkySkill-Studio.mp4). The builder only accepts that file's digest. For a new clip, review every frame, revise both caption tracks and update the digest after review. The two copy buttons use the exact setup prompt from each README.

Preview with `python -m http.server 8040 --bind 127.0.0.1 --directory artifacts/home`. Check the English root, `/zh/` and the direct `#demo` links. Only the builder's allowlisted output belongs in the Pages branch.

## Pull requests

Explain the behavior change, include a synthetic reproduction and list the platforms and tests you actually exercised. Flag any new network permission, additional captured data, compatibility break or effect on an approval gate.

## Releasing from a clean checkout

Build the distributions with `uv build`. Use `python tools/package_release.py --check-only` to compare runtime files with Git. The optional walkthrough can be recorded with `python tools/studio_tour.py artifacts/tour` and copied to the build directory as `SkySkill-Studio.mp4` after inspection. Use `python tools/package_release.py` to create a source ZIP, example ZIP, bilingual offline guide and SHA-256 list from a clean commit. No command in these tools publishes files.

For the complete release, include the walkthrough and use `python tools/package_release.py --windows-uv artifacts/uv` in place of the last command. Use uv 0.11.28 on the build host. Put the unmodified [upstream x64 ZIP](https://github.com/astral-sh/uv/releases/download/0.11.28/uv-x86_64-pc-windows-msvc.zip), [LICENSE-MIT](https://raw.githubusercontent.com/astral-sh/uv/0.11.28/LICENSE-MIT) and [LICENSE-APACHE](https://raw.githubusercontent.com/astral-sh/uv/0.11.28/LICENSE-APACHE) in `artifacts/uv` using their original names. The packager checks their SHA-256 digests before including uv.exe and the licenses in the separate Windows starter. The starter installs from a hashed `pylock.toml` exported from `uv.lock` plus the exact release wheel. Do not commit binaries or publish a release missing a download linked from the README.

On Windows x64, test the extracted starter first in an empty folder using `.\Start-SkySkill.cmd --check`. Expect `"demo": "verified"`. Then try `--verify`, confirm that Studio opens, and verify that a second launch works with the package cache offline. Check both language editions of the standalone guide and download every published asset to compare it with `SHA256SUMS`.
