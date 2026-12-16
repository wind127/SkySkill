# First release plan

A user should be able to demonstrate a task once, inspect what was learned, and give a second agent enough information to repeat the task with different inputs. A successful run needs observable evidence.

## Acceptance tests

1. **Learn.** Record a real, isolated browser session and one explicitly selected Windows window. Keep video and time-aligned evidence local. Represent editable fields as parameters without writing keystrokes into the trace.
2. **Compile.** Consolidate focus and typing noise. Keep selectors and event references. Allow a vision model to interpret sampled frames and name the task and inputs. Reject any proposal that tries to introduce executable actions.
3. **Share.** Produce a directory matching the [Agent Skills specification](https://agentskills.io/specification). Include a human-readable procedure, a versioned workflow, parameter schema and a tested launcher. Export from an allowlist.
4. **Replay.** Preview without side effects, validate every binding, require approval for consequential actions, and stop on ambiguous targets. Exercise a changed input and a changed layout. Distinguish completion from verification.
5. **Review.** Provide a local Studio with a usable first-run task, video scrubbing, step inspection, editing, export and test replay. Keep the CLI usable independently.
6. **Evaluate.** Publish cases, ground truth, explicit denominators and reproducible results. Include negative controls and failures. Separate deterministic tests, actual browser outcomes, native integration and live model results.
7. **Ship.** Check formatting, types, tests and wheel contents. Install in a fresh environment and run its sample. Review the public tree for local artifacts before publishing source and release files.

## Scope

The first version focuses on linear workflows. A demonstration is evidence of one path. It cannot establish all branches or grant permission to act. Preserve uncertain steps for review. Never fall back to a blind coordinate click.
