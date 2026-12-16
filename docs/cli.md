# Your first skill

[简体中文](cli.zh-CN.md) · [Install](../INSTALL.md) · [Home](../README.md)

## Record in Studio

1. Open **Plan a field trip** and press **Test run**. Try a new title and region. A fresh browser runs the steps and displays the checked result.
2. Choose **New recording → Practice**. Enter a title, change the region, toggle **Include a map**, choose **Preview brief**, then **Finish** in the recording bar.
3. Select a step to jump to its frame. Rename a parameter, remove an accidental action or strengthen the last check by requiring the new trip title to appear. Inspect **SKILL.md** and **Workflow**.
4. Try different inputs, review the result and choose **Export skill**. Check the destination and labels before sharing the ZIP.

For a new task, select **Website** or **Window**. Demonstration actions happen in the real application. Use sample data. [Try the Windows practice form](windows.md) or [connect a local vision model](vision.md).

## Use the CLI

In the [Windows starter](../INSTALL.md) folder, use `.\runtime\env\Scripts\skyskill.exe` in place of `skyskill` after the first successful launch.

Run these commands in an environment where SkySkill is installed. After using a source launcher, you can replace `skyskill` with `.\.venv-skyskill\Scripts\skyskill.exe` on Windows or `.venv-skyskill/bin/skyskill` on macOS or Linux, from the project root.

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
