# <img src="src/skyskill/studio_ui/mark.svg" width="36" alt=""> SkySkill

**Demonstrate once. Automate forever.**

[简体中文](README.zh-CN.md) · [Download](https://github.com/wind127/SkySkill/releases/latest) · [Example skill](examples/plan-field-trip/SKILL.md) · [Benchmarks](docs/evaluation.md) · [Privacy](SECURITY.md)

Show SkySkill how to do a task in a browser or Windows app. It turns one demonstration into a reusable [Agent Skill](https://agentskills.io/specification) with editable steps, typed inputs and an executable workflow.

For example, enter a trip title, choose a region, tick a checkbox and preview a brief. On the next run an agent can supply a different title, select Kyoto, leave the map off and check the resulting brief. The skill travels as a five-file folder. Your recording stays on your computer.

![SkySkill Studio showing the recorded Fieldnotes workflow, its timeline, five steps and three editable inputs](docs/assets/studio.png)

[Download the 41-second Studio walkthrough](https://github.com/wind127/SkySkill/releases/latest/download/SkySkill-Studio.mp4) · [Get the bilingual offline guide](https://github.com/wind127/SkySkill/releases/latest/download/SkySkill-guide.html)

## Try it

The included Fieldnotes practice app runs offline after installation. No API key or model download is required.

**Windows** · Download and extract the [latest source ZIP](https://github.com/wind127/SkySkill/releases/latest). With Python 3.10+ or uv installed, double-click [Start-SkySkill.cmd](Start-SkySkill.cmd). On first use it prepares an environment in the project folder and installs Playwright's Chromium. Keep the terminal open while you use Studio.

**From source** · Use an activated Python 3.10+ virtual environment.

```bash
git clone https://github.com/wind127/SkySkill.git
cd SkySkill
python -m pip install -e ".[windows,mcp]"
python -m playwright install chromium
skyskill doctor
skyskill studio
```

On a minimal Linux system, Chromium may also need OS libraries. Playwright provides `python -m playwright install --with-deps chromium` for hosts where you manage those dependencies. Browser workflows run with Playwright. Desktop window capture currently requires Windows.

### Your first minute in Studio

1. Open **Plan a field trip** and press **Test run**. Try a new title and region. A fresh browser runs the steps and displays the checked result.
2. Choose **New recording → Practice**. Enter a title, change the region, toggle **Include a map**, choose **Preview brief**, then **Finish** in the recording bar.
3. Select a step to jump to its frame. Rename a parameter, remove an accidental action or strengthen the last check by requiring the new trip title to appear. Inspect **SKILL.md** and **Workflow**.
4. Try different inputs, review the result and choose **Export skill**. Check the destination and labels before sharing the ZIP.

For a new task, select **Website** or **Window**. Demonstration actions happen in the real application. Use sample data. [Try the Windows practice form](docs/windows.md) or [connect a local vision model](docs/vision.md).

## Use the CLI

A reproducible first run records an actual browser session, compiles a skill, validates its contents and replays it with changed inputs. Give `demo` a new directory.

```bash
skyskill demo --out skyskill-demo
skyskill run skyskill-demo/skills/plan-field-trip
skyskill run skyskill-demo/skills/plan-field-trip --input skyskill-demo/inputs.json --apply --include-result
```

The included example returns `verified` and `Brief ready Spring notebook · Kyoto · No map`. By default, `run` only previews. `--apply` performs the actions. `--include-result` is optional and can echo inputs.

Record a demonstration yourself with `skyskill teach --name make-brief`. Without a URL it opens the practice app. For an authorized website, substitute a clean HTTPS address in the following example.

```bash
skyskill record --url https://example.org/ --out recordings/first
skyskill learn recordings/first --name my-workflow --out skills
skyskill check skills/my-workflow
skyskill run skills/my-workflow
skyskill pack skills/my-workflow --out my-workflow.zip
```

Use **Pick result** to identify a visible result before finishing. When a unique non-empty status appears, the browser recorder can add a check automatically. A recorded visibility check is weak. Bind it to a previous field with `--verify s05=trip_title` when those identifiers appear in your workflow. A run with no final assertion reports `completed`.

## How it works

- **Observe** one fresh Chromium session or one explicitly selected Windows UI Automation window. Record a masked, audio-free WebM and a timeline of structured interactions. Use `--events-only` to omit all screen media.
- **Learn** from the events and optional keyframes. Local rules merge typing noise, infer inputs and keep evidence references. A local vision model or the OpenAI Responses API can refine intent, parameter names and descriptions. The model cannot add executable actions.
- **Review and replay** by control identity. Changed layouts can work if semantic labels survive. Ambiguous targets, missing inputs and unresolved manual steps stop execution. Each click outside the offline example and each Enter keypress requires specific approval.
- **Share** a standard `SKILL.md`, `workflow.json`, `parameters.schema.json`, `scripts/run.py` and `manifest.json`. Rebuild an edited workflow with `skyskill build`. The generated launcher needs a trusted SkySkill installation.

[Architecture and contracts](docs/architecture.md) · [Agent integration and MCP](docs/agents.md) · [Vision setup](docs/vision.md)

### Automatic local AI

With a compatible loopback vision server running, start `skyskill studio --local-model MODEL_ID --local-port 8080`. The recording dialog offers automatic local analysis. If analysis fails, you keep the editable rules draft. [Start-SkySkill-AI.cmd](Start-SkySkill-AI.cmd) can launch a temporary CPU server after you [install the optional model files](docs/vision.md#launch-a-temporary-cpu-server). No model binaries are distributed here.

### Boundaries

The first version handles **linear, single-surface workflows**. Use one site that works without cross-origin dependencies, or a Windows application exposing supported controls. There is no existing browser profile, cross-app orchestration, blind coordinate replay or general desktop gesture interpreter.

Masking is best effort. Pages can echo input in headings or results. Recordings, local drafts and option labels may be sensitive. Inspect the evidence before enabling a model and review the exported text before sharing. Cloud analysis requires explicit opt-in and may cost money. Read [SECURITY.md](SECURITY.md) before using real data.

## Evaluation

Run `skyskill eval` for the offline browser benchmark, `skyskill eval --quick` for the deterministic checks and `skyskill eval --quick --native` for an additional Windows form test.

| Measured on synthetic tasks | Result |
| --- | ---: |
| Exact trace compilation, including typed inputs and approvals | 18/18 |
| Policy and export checks | 18/18 |
| Changed inputs across original and shifted browser layouts | 14/14 |
| Expected stops on changed targets or wrong output | 7/7 |
| Windows checks on one Win32 form | 8/8 |
| Local Qwen3-VL-2B intent and replay checks | 7/7 |

Two conversion tasks had identical recorded controls. Only the screen content distinguished miles from Celsius. The local model identified both tasks. See [methods, raw results, failures and limitations](docs/evaluation.md). These fixtures are a regression suite. Performance on other applications remains unmeasured.

## Project

Inspired by [OpenAI Skydive](https://openai.com/index/meet-skydive/). SkySkill is an independent open-source project. It has no affiliation with OpenAI.

[Contributing](CONTRIBUTING.md) · [Release plan](docs/plan.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)

The local interface includes [Plus Jakarta Sans](src/skyskill/studio_ui/OFL-Jakarta.txt) and [Lucide icons](src/skyskill/studio_ui/LICENSE-Lucide.txt) under their respective licenses.
