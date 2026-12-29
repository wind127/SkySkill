# <img src="src/skyskill/studio_ui/mark.svg" width="36" alt=""> SkySkill

**English** · [简体中文](README.zh-CN.md) · [Website](https://wind127.github.io/SkySkill/) · [41s demo](https://wind127.github.io/SkySkill/#demo) · [Example skill](examples/plan-field-trip/SKILL.md)

**Record an Iceland trip with a map. Replay it for Kyoto without one.** Operations and QA teams can use this workflow recorder to turn browser or Windows tasks into an editable [Agent Skill](https://agentskills.io/specification), change the inputs and verify the result.

[![The Studio recording changes to the extracted parameters and SKILL.md. A test run verifies the new Kyoto brief.](docs/assets/studio.gif)](docs/assets/studio.png)

## Quick start

The first launch downloads dependencies. The built-in practice needs no account, API key or model.

### Install with one prompt

Paste both lines into a coding assistant that can run commands on your computer.

```text
Run INSTALL.md checks locally for
https://github.com/wind127/SkySkill
```

Use the [local setup instructions](INSTALL.md#for-a-local-coding-agent) to install SkySkill and report the Kyoto result and whether Studio opens. Keep the Studio link private.

### Run the same check yourself

Pick your platform and run one command in the extracted folder containing the launcher.

**Windows x64** · [Download the starter ZIP (27 MB)](https://github.com/wind127/SkySkill/releases/latest/download/SkySkill-Windows-x64.zip), check its SHA-256 against [SHA256SUMS](https://github.com/wind127/SkySkill/releases/latest/download/SHA256SUMS) and extract all files. No Python setup is required. Expect about 122 MiB of first-run downloads with Edge available.

In PowerShell, run `.\Start-SkySkill.cmd --verify`.

**macOS / Linux** · [Download the source ZIP](https://github.com/wind127/SkySkill/archive/refs/heads/main.zip) and extract it. Use uv or Python 3.10+ with venv and pip.

In Terminal, run `sh start.sh --verify`.

**Check both results.** The terminal should show `Spring notebook · Kyoto · No map`, then Studio should open in your browser. Keep the terminal open while using Studio and keep the local link private. To verify the example and exit without opening Studio, replace `--verify` with `--check`.

[Setup help](INSTALL.md#troubleshooting) · [Record your first skill](docs/cli.md) · [Add local vision](docs/vision.md)

![privacy](https://img.shields.io/badge/privacy-local--first-007f72?style=flat-square) ![stack](https://img.shields.io/badge/stack-Python%203.10%2B%20%7C%20MCP-3265bc?style=flat-square) [![release](https://img.shields.io/badge/release-v0.1.3-2b7a4b?style=flat-square)](https://github.com/wind127/SkySkill/releases/tag/v0.1.3) [![license](https://img.shields.io/badge/license-MIT-536579?style=flat-square)](LICENSE) [![Verify](https://github.com/wind127/SkySkill/actions/workflows/verify.yml/badge.svg)](https://github.com/wind127/SkySkill/actions/workflows/verify.yml)

## What can you stop repeating?

| Who | What keeps coming back | What changes with SkySkill |
| --- | --- | --- |
| Operations teams | Fill out the same form for every booking | Turn the title, region and options into inputs. Supply just the new values. |
| QA engineers | Walk through a form and check the final message after each redesign | Replay it with fresh data. See which step stopped on an ambiguous control or incorrect result. |
| Agent builders | Describe every click in a prompt, then maintain a script and a handoff guide | Export one reviewable folder that another agent can [inspect, edit and run](docs/agents.md). |

## One recording, two trip briefs

The recorded trip brief uses **Iceland** with a map. SkySkill finds **five steps and three inputs**. In Studio choose **Plan a field trip → Test run**, enter “Spring notebook”, choose **Kyoto**, leave the map off and press **Run skill**.

[![One demonstration builds an Iceland brief with a map. SkySkill generates SKILL.md. The agent reuses it for Kyoto without a map.](docs/assets/replay.svg)](https://wind127.github.io/SkySkill/#demo)

Studio recording from the offline example with the wait shortened. [Full screenshot](docs/assets/studio.png) · [Download video](https://github.com/wind127/SkySkill/releases/download/v0.1.2/SkySkill-Studio.mp4) · [Download the generated skill](https://github.com/wind127/SkySkill/releases/latest/download/plan-field-trip.zip) · [See the inputs](examples/inputs.json)

### Share the skill and keep the recording local

The ZIP contains five files. Your agent reads [`SKILL.md`](examples/plan-field-trip/SKILL.md), checks inputs against [`parameters.schema.json`](examples/plan-field-trip/parameters.schema.json) and launches the workflow through `scripts/run.py`. Edit [`workflow.json`](examples/plan-field-trip/workflow.json) to rebuild the skill and its `manifest.json` integrity checks. The launcher needs a trusted SkySkill installation.

Local rules extract the steps by default. An optional vision model can use keyframes and control events to infer intent and improve input names. The model cannot add actions. [Agent integration and MCP](docs/agents.md) · [Architecture](docs/architecture.md)

### Where it works

Use a linear workflow on **one site or in one Windows window**. The browser runs in a fresh Chromium session and limits requests to one origin. Windows apps must expose supported UI Automation controls. Cross-app workflows are out of scope.

Demonstration actions are real. Replaying clicks and Enter keypresses outside the practice app requires per-step approval. Masking can miss private content. Check destinations, labels and images before sharing. Cloud analysis requires explicit consent and may cost money. [Security and privacy](SECURITY.md)

## How well does it work?

Seven synthetic web tasks ran with new inputs on both the original and a rearranged layout. **All 14 replays returned the expected result.** Seven additional cases deliberately broke a control or result. All stopped at the expected step. These fixtures do not measure performance on arbitrary apps.

[Benchmarks and raw data](docs/evaluation.md) · [CI](https://github.com/wind127/SkySkill/actions/workflows/verify.yml) · [Bilingual offline guide](https://github.com/wind127/SkySkill/releases/latest/download/SkySkill-guide.html)

## Project

SkySkill is an independent open-source project inspired by [OpenAI Skydive](https://openai.com/index/meet-skydive/). It has no affiliation with OpenAI.

[Contributing](CONTRIBUTING.md) · [Plan](docs/plan.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE) · [Plus Jakarta Sans](src/skyskill/studio_ui/OFL-Jakarta.txt) · [Lucide icons](src/skyskill/studio_ui/LICENSE-Lucide.txt)
