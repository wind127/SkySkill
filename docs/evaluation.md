# Evaluation

SkySkill v0.1.0 was tested on **synthetic tasks**. We recorded each browser task once and changed both inputs and page layout at replay time. The figures below describe a small, public regression suite. They do not estimate the success rate on arbitrary applications.

[Browser and local vision report](results/qwen3-vl-2b.json) · [Windows report](results/windows.json) · [Trace labels](../src/skyskill/benchmarks/trace_cases.json) · [Browser tasks and outcome oracles](../src/skyskill/browser_eval.py)

## Measured results

| Test | Result | Passing condition |
| --- | ---: | --- |
| Trace compilation | 18/18 | Exact ordered actions, typed parameter set and flagged step IDs |
| Ordered actions | 60/60 | Micro F1 1.0000 over operation, control and key |
| Parameter extraction | 26/26 | Micro F1 1.0000 over exact name and type pairs |
| Policy and export checks | 18/18 | Expected accept or reject result, including a changed launcher |
| Chromium replay | 14/14 | Seven tasks on two layouts with new input and an exact DOM outcome |
| Counterfactual replay | 7/7 | Execution failed at the expected step |
| Local Qwen3-VL annotations | 7/7 | Topic matched, checked sample literals absent, structure preserved, shifted-layout replay correct |
| Windows UI Automation | 8/8 checks | One independent Win32 form tested for identity, masks, events, approval and replay |

Do not sum the rows. The two raw reports repeat the trace and policy suites. The model replay reuses the shifted-layout tasks. A pass in the negative suite is an **expected failure** in the runner.

## Reproduce

Install the checkout and Chromium as described in the [README](../README.md). Use new report paths for each run. No real accounts or external websites are required for the default suite.

```bash
skyskill eval --quick --out quick.json
skyskill eval --out browser.json
```

Additional opt-in suites run on the appropriate machine.

```bash
skyskill eval --quick --native --out windows.json
python tools/local_ai.py --benchmark vision.json
```

The Windows command needs an interactive Windows desktop and the Windows extra. The second command requires [local model files](vision.md#launch-a-temporary-cpu-server). To reuse an existing trusted server, run `skyskill eval --local-vision --local-port 8080 --model Qwen3-VL-2B-Instruct --out vision.json`. The benchmark never calls a paid API. A failed case sets the report status to `failed` and the process exits with code 1. Setup or contract errors can prevent a report from being written.

For unit and integration coverage, use `python -m pytest -q` with the development dependencies. Tests include a real loopback HTTP form, multi-hop redirects, a browser-driven Studio session, bundle validation, generated launchers and an MCP stdio client. Some tests deliberately alter the reference answer to ensure the scorer reports a mismatch.

On Windows with Python 3.12.11, the standard run passed 94 tests with 84% statement coverage. The one opt-in test passed separately via `python tools/local_ai.py --test-studio`. It used a real local model between recording and export, validated the downloaded bundle and checked the changed-input result in Studio. A clean Python 3.10.5 environment also installed the wheel, recorded the demo and ran the generated launcher successfully.

The included example passed the [Agent Skills reference validator](https://github.com/agentskills/agentskills/tree/83021e2be457a9b6679148719c1f6074f0ad975e/skills-ref) with `skills-ref validate examples/plan-field-trip`. This checks the skill format. The separate runtime tests check its behavior.

## What is measured

### Trace extraction

The [scorer](../src/skyskill/evaluation.py) consumes hand-labelled traces covering edit noise, repeated actions, changed fields, Unicode labels, manual steps, native controls and approval gates. It computes an order-preserving longest common subsequence of predicted and expected actions. This retains duplicate actions and penalizes reordering. Parameters use set intersection over exact name and type pairs.

We aggregate matched items `M`, predictions `P` and references `R` over the suite. Precision is `M / P`, recall is `M / R` and F1 is `2M / (P + R)`. A whole case passes only on exact equality of all three checks, including approval IDs. The labels were written for this project. They are visible to contributors and have informed implementation changes.

### End-to-end web replay

The runner opens an isolated Chromium context, exercises the real recorder and compiles the resulting trace. Fixtures use the bundled [Fieldnotes page](../src/skyskill/assets/fieldnotes.html) and [benchmark pages](../src/skyskill/benchmarks/lab.html). Playwright supplies the demonstration events. Fixture pages are served from memory. The replay driver gets only typed workflow steps and new values.

| Demonstration | Held-out outcome |
| --- | --- |
| Travel brief with title, region and map | `Brief ready Spring notebook · Kyoto · No map` |
| Catalogue search using Enter | `Found 1 · Small Things Like These` |
| Parcel count, weight and delivery service | `Total 7.5 kg · Express` |
| Two-step Chinese project form with delayed second panel | `青山 · 检查图例` |
| Workshop schedule | `Room Orchard · second@example.test` |
| Distance conversion | `8.05 kilometers` |
| Temperature conversion | `68 degrees Fahrenheit` |

For each task, the evaluator validates operation order, required bindings and approval IDs, then reads the rendered status independently of the runtime report. Whitespace is normalized. The assertion requires the full expected string. The shifted condition reduces the viewport from 1280 to 916 pixels, changes styling and replaces element IDs while preserving semantic labels.

As a diagnostic, literal recorded IDs or test IDs uniquely identified a visible element at 20 of 21 eligible observation points on the original layouts and 0 of 21 on shifted layouts. The delayed second panel may affect the original count on another machine. This measures locator availability on states reached by the actual driver. It is not an independent baseline agent run.

### What the images added

Two forms have identical control descriptors, parameter types and action sequences. Each demonstration enters `10` in `Value`, clicks `Convert` and checks a status. The task-specific information appears in the surrounding screen content. The vision request omits page URLs. The recorded controls are checked for equality in the regression tests.

| Form | Rules-only intent | Local model intent | Verified new value |
| --- | --- | --- | --- |
| A | Convert using Value | convert miles to kilometers | 5 → 8.05 kilometers |
| B | Convert using Value | convert temperature from Celsius to Fahrenheit | 20 → 68 degrees Fahrenheit |

Both rules-only workflows executed correctly. The visual information helped name the task. The topic check matched 5/7 rule descriptions and 7/7 model descriptions. Those are keyword tests on seven examples. They cannot establish full semantic accuracy or a general advantage over a text-only model. The two conversion parameters both remained named `value`.

The recorded run used Windows, Python 3.12.11, Playwright 1.66.0, Chromium 160.0.8195.19, llama.cpp build 13361 and Qwen3-VL-2B-Instruct Q4_K_M with the Q8_0 vision projector. Each task supplied two masked frames. The server used three CPU threads, a 4096-token context and temperature zero. Per-case model analysis plus the extra browser replay took 65.79–110.50 seconds, with a median of 83.67 seconds. The entire combined run took 737.79 seconds. Timings vary by machine. The report includes model digests and server arguments.

### Failure cases and changes made during development

| Problem observed | Change | Regression check |
| --- | --- | --- |
| A button retained its ID after its purpose changed. | Require the recorded semantic identity and agreement among present locators. | Reused, missing, duplicate and conflicting targets stop before acting. |
| A field or button changed its purpose. | Recheck field metadata and form submission immediately before the action. | Sensitive-purpose input stops at `s01` and newly submitting control at `s04`. |
| A status was visible but wrong. | Allow checks bound to an input and require nonblank status text. | The wrong-output case stops at `s05`. A separate integration test covers blank output. |
| A model paraphrased a recorded Enter as a click. | Keep deterministic titles on key and approval steps. | Compare those titles to the source plan on every vision task. |
| A second redirect escaped the first routing check. | Check each browser-resolved request hop. | A second loopback listener receives no request in the multi-hop test. |
| Windows scaling misaligned edit masks. | Match the target DPI context and mask bounds on both sides of capture. | Check pixels near four edges on the native form. |

### Windows

The [Windows suite](../src/skyskill/native_eval.py) starts a separate non-activating [Win32 form](../src/skyskill/windows_practice.py). It observes a value change, checkbox toggle and button invocation. It records client-area video and checks a separate text element. Replay changes the name and disables the map. The oracle reads `Ready Second trip 0` from the application. Eight checks on one fixture provide narrower evidence than eight independent applications would.

### Remaining limits

The suite does not cover arbitrary third-party applications, real credentials, purchases, external messages, cross-site sessions, closed-loop error recovery or complex branches. Browser layout changes preserve meaningful labels. A new language, changed label or replacement widget may correctly stop replay. Masking does not guarantee a private image. The OpenAI transport uses mocked contract tests only. No remote model score is reported.
