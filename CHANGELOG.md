# Changelog

## [0.1.2](https://github.com/wind127/SkySkill/releases/tag/v0.1.2) · 2026-12-16

- Fix the automated sample recording on macOS. The trip and parcel demonstrations now type the initial of the intended option and check that the browser selected it. They stop with an explicit error if selection fails. This preserves all five steps of the trip workflow.
- Run setup, offline restart, recording, replay and package checks on macOS alongside Windows and Ubuntu. Add a regression test for menus where an arrow key opens the list without selecting a new value.

## [0.1.1](https://github.com/wind127/SkySkill/releases/tag/v0.1.1) · 2026-12-16

- See a workflow go from Iceland to Kyoto in the new [English](https://wind127.github.io/SkySkill/) and [Chinese](https://wind127.github.io/SkySkill/zh/) project pages. Both include a short Studio recording and one copyable setup prompt.
- Download the [Windows x64 starter](https://github.com/wind127/SkySkill/releases/download/v0.1.1/SkySkill-Windows-x64.zip), extract it and double-click `Start-SkySkill.cmd`. The starter includes a pinned uv executable, upstream licenses, a wheel and a hash-locked dependency list. It installs a private Python environment on first use.
- On macOS and Linux, run `sh start.sh` in an extracted checkout with uv or Python 3.10+ and venv. See [installation](INSTALL.md) for details.
- Run `skyskill start --verify` to check an actual offline replay before opening Studio. Use `--check` instead to exit after verification. Existing `doctor` and `studio` commands never install a browser.
- Reuse an installed Playwright browser. When missing on Windows, try a new isolated Edge process. Otherwise, install one Chromium build for both recording and replay. The override `SKYSKILL_BROWSER=chromium` requires the Playwright build.

## [0.1.0](https://github.com/wind127/SkySkill/releases/tag/v0.1.0) · 2026-12-16

First public release.

- Record an isolated Chromium workflow or UI Automation changes in one selected Windows window. Save time-aligned events and optional masked, audio-free video.
- Turn a demonstration into a typed workflow. Review and rename parameters, remove steps and bind a result check to an input.
- Use rules offline, connect a local vision model or opt into OpenAI analysis. Keep the recorded action graph in control of execution.
- Preview, run and export skills from the English or Chinese Studio, CLI and a limited MCP stdio bridge.
- Distribute the [example skill](examples/plan-field-trip), [open schemas](schemas), [test fixtures](src/skyskill/benchmarks) and [measured results](docs/evaluation.md).
- Include offline practice surfaces for the browser and Windows, a Windows setup launcher and an optional local CPU model launcher.

This release supports linear tasks on one surface. Read the [privacy and execution limits](SECURITY.md) before recording.
