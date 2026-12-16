# 录制第一个技能

[English](cli.md) · [安装](../INSTALL.md#中文安装) · [首页](../README.zh-CN.md)

## 用工作台录制

1. 打开「制作旅行简报」，点击「试运行」。换一个标题和地区，工作台会在独立的浏览器会话中执行步骤并显示检查结果。
2. 选择「新建录制 → 练习页」。在新窗口中填写标题，切换地区，勾选 **Include a map**，点击 **Preview brief**。看到简报后，点击录制条上的 **Finish**。
3. 选择一个步骤，视频会跳到对应画面。你可以重命名参数、移除误操作，也可以要求最终结果包含本次输入的行程标题。切换到「SKILL.md」和「工作流」查看生成的文件。
4. 换一组参数试运行，核对结果，再点击「导出技能」。分享 ZIP 前，请检查目标地址和控件标签。

录制自己的流程时，选择「网页」或「窗口」。演示中的操作会在实际应用里生效，请先使用测试数据。你也可以试试 [Windows 练习窗口](windows.md)，或[接入本地视觉模型](vision.md)。

## 使用命令行

如果使用 [Windows 启动包](../INSTALL.md#中文安装)，首次启动成功后，可以在启动器所在的目录中用 `.\runtime\env\Scripts\skyskill.exe` 代替 `skyskill`。

以下命令需要在安装了 SkySkill 的终端环境下运行。使用源码启动器安装后，可以在项目根目录打开 PowerShell 并用 `.\.venv-skyskill\Scripts\skyskill.exe` 代替 `skyskill`。在 macOS 或 Linux 上使用 `.venv-skyskill/bin/skyskill`。

下面是一组可复现的操作。`demo` 命令会实际启动浏览器，录制一次演示，生成并校验技能，再换一组输入重放。请为 `demo` 指定尚不存在的目录。

```bash
skyskill demo --out skyskill-demo
skyskill run skyskill-demo/skills/plan-field-trip
skyskill run skyskill-demo/skills/plan-field-trip --input skyskill-demo/inputs.json --apply --include-result
```

示例返回 `verified`，结果文字为 `Brief ready Spring notebook · Kyoto · No map`。`run` 默认只预览，加上 `--apply` 才会执行。`--include-result` 可选，返回的文字可能包含输入内容。

要亲自演示一次，可运行 `skyskill teach --name make-brief`。省略网址时会打开练习页。如果要录制已获授权的网站，请将下例中的网址换成不带查询参数或片段的 HTTPS 地址。

```bash
skyskill record --url https://example.org/ --out recordings/first
skyskill learn recordings/first --name my-workflow --out skills
skyskill check skills/my-workflow
skyskill run skills/my-workflow
skyskill pack skills/my-workflow --out my-workflow.zip
```

结束前，可点击 **Pick result** 选取一个可见的结果控件。如果网页新出现一条非空的状态提示，且页面上只有这一条，录制器可以自动添加检查。只看控件是否可见，很难判断内容是否正确。如果工作流里有步骤 `s05` 和参数 `trip_title`，可以在编译时加上 `--verify s05=trip_title`，要求结果包含这次输入的标题。没有最终检查时，执行成功只会返回 `completed`。
