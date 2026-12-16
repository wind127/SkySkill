# How SkySkill learns a task

A recording describes one route through an interface. The compiler makes that route inspectable and repeatable with different inputs. A different branch needs its own demonstration or a reviewed workflow change.

```mermaid
flowchart LR
    Web["Chromium session"] --> Trace["Private trace + optional WebM"]
    Win["One Windows window"] --> Trace
    Trace --> Learn["Group events and bind fields"]
    Trace -. "Selected frames only" .-> Vision["Optional vision model"]
    Learn --> Draft["Typed draft"]
    Vision -. "Names and intent" .-> Draft
    Draft --> Review["Review in Studio or CLI"]
    Review --> Skill["Five-file skill"]
    Skill --> Preview["Validate and preview"]
    Preview --> Gate{"Inputs and approvals valid?"}
    Gate -- Yes --> Execute["Resolve and act"]
    Gate -- No --> Stop["Stop"]
    Execute --> Check["Report checks and last step"]
```

## Evidence

[Trace schema](../schemas/trace.schema.json) · [Capture](../src/skyskill/capture.py) · [Browser listener](../src/skyskill/assets/recorder.js) · [Windows adapter](../src/skyskill/native.py)

- Chromium starts in a fresh non-persistent context. Listeners observe trusted events in the main frame at the selected origin. They emit control metadata, clicks, focus changes, input kinds and a small set of control keys. Ordinary typed characters do not travel in these event payloads. The observed site still processes real input.
- On Windows, UI Automation notifications describe value changes, toggles and invocations in a selected window. The driver holds the original process identity during use. It never subscribes to a system-wide keyboard hook.
- The [media track](../src/skyskill/media.py) stores masked, audio-free WebM at a target of four frames per second, plus JPEG keyframes for visual changes, action boundaries and periodic context. Pausing excludes elapsed time and new samples. Resuming can reveal what is **still on screen**.
- A session stops after 15 active minutes or the event limit. A truncated session gets a blocking review step. A closed or minimized Windows target can end recording early. Screen images can contain private text. Read [the disclosure guide](../SECURITY.md) before recording.

A directory contains `trace.json`, optional `screen.webm` and optional `frames/`. It is private working material. The [Studio library](../src/skyskill/library.py) also keeps the current and previous workflow revisions. Studio compares the revision when editing, exporting, analyzing or running a draft.

## From events to steps

[Compiler](../src/skyskill/learn.py) · [Model interface](../src/skyskill/vision.py) · [Workflow schema](../schemas/workflow.schema.json)

1. Discard focus and scroll noise. Group consecutive edits to the same target. Keep deliberate repeated button clicks and separate edits interrupted by another action.
2. Turn each editable field into a required parameter. Derive a short identifier from its visible label, accessible name, placeholder or stable ID. Disambiguate collisions with a suffix. Use `text`, `multiline`, `email`, `date`, `number`, `boolean` or `option` as the input kind. Selects accept the exact visible option label. Option lists may be private and are not harvested.
3. Carry zero-based event references, a timestamp, the target and any recorded key into each typed step. Preserve unknown and recognized private interactions as `review` steps. A coordinate alone is insufficient for execution.
4. Optionally rank frames by time coverage, visual difference and proximity to actions. A vision model receives the selected images and compact observations. Validate its proposed intent, step titles and parameter names against the existing graph. Retain deterministic titles for gated steps and keystrokes. The model cannot add a step, change a destination, rewrite a target or waive approval.
5. Review the draft. A rename updates both the step binding and all dependent result checks. Removing a step removes unused parameters. A check referencing a removed field must also be changed. The contract is validated again before export.

Rule-based inference is deterministic. It cannot reliably distinguish two forms with identical controls and different surrounding instructions. One demonstration also cannot tell which typed values are permanent. SkySkill treats each edit as variable to avoid freezing sample inputs into the skill.

## Distribution

[Renderer and integrity checks](../src/skyskill/bundle.py) · [Worked example](../examples/plan-field-trip)

| File | Consumer | Contents |
| --- | --- | --- |
| `SKILL.md` | Agent or person | Discovery metadata, destination, procedure, execution and approval instructions |
| `workflow.json` | SkySkill runtime | Versioned actions, identifiers, parameter bindings and evidence references |
| `parameters.schema.json` | Input forms and tools | Required names, types, limits and formats |
| `scripts/run.py` | Agent with Python | A fixed launcher for an installed runtime |
| `manifest.json` | Verifier | SHA-256 of the other four files |

`skyskill check` parses the workflow, regenerates the canonical bytes and compares all five files. A renamed directory, modified launcher, extra file or link fails validation. `skyskill pack` creates a deterministic ZIP from the validated plan. No media is copied. A valid bundle can still describe an unwanted action. Review the destination, steps and data before trusting it.

To customize a skill, make a working copy of `workflow.json` outside the skill directory. Edit the intent, titles, selectors or bindings and validate the result with `skyskill build edited.json --out revised`. This regenerates all derived files. The runtime treats workflow data as declarative input. There is no shell step, expression interpreter or arbitrary selector script.

## Execution

[Input validation](../src/skyskill/inputs.py) · [Runner](../src/skyskill/runtime.py) · [Browser driver](../src/skyskill/web.py) · [MCP interface](../src/skyskill/agent.py)

`run` defaults to a side-effect-free preview. Applying a plan validates the complete input object, refuses unresolved manual steps and requires the precise set of flagged step IDs. Approval is derived from the current typed steps. Every click outside the offline example, Enter and other flagged controls require review. A user or agent must decide separately whether the task is authorized.

The browser driver looks for visible candidates by test ID, label, role and accessible name, placeholder, element ID or text. Present candidates must agree. A replaced ID with a missing recorded semantic identity fails. The driver rechecks sensitive field purposes and form submission before acting. Playwright handles element readiness. A separate [Chromium protocol session](https://playwright.dev/python/docs/api/class-cdpsession) checks HTTP request hops, including redirects. Single-origin constraints can break sites relying on third-party assets, identity providers or sockets.

On Windows, the caller supplies the current exact title. The driver verifies the executable basename recorded in the workflow, resolves a single UIA control and invokes its supported pattern. Never treat an executable name as proof of publisher identity.

| Status | Meaning |
| --- | --- |
| `preview` | The plan is available for review. No target was opened. |
| `verified` | All steps ran and the **final recorded assertion** passed. Visibility alone is a weak check. |
| `completed` | All steps ran without a final assertion. Verify the outcome separately. |
| `failed` | An action or check failed. Inspect the reported last step before any retry. |
| `error` | Input, environment, authorization or contract validation prevented progress. |

A browser status or alert check requires visible, nonblank content. Binding a check to a previous input adds a substring assertion. Result text is omitted by default. Effects before an error are not rolled back. Do not retry a potentially completed action automatically.
