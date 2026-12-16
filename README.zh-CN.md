# <img src="src/skyskill/studio_ui/mark.svg" width="36" alt=""> SkySkill

**Demonstrate once. Automate forever.**\
演示一次，往后自动执行。

[English](README.md) · [下载](https://github.com/wind127/SkySkill/releases/latest) · [示例技能](examples/plan-field-trip/SKILL.md) · [评测方法与结果](docs/evaluation.md) · [隐私说明](SECURITY.md)

在浏览器或 Windows 应用里完整演示一次操作，SkySkill 就能把它整理成可复用的[智能体技能（Agent Skill）](https://agentskills.io/specification)。每个输入参数都有明确的数据类型。你可以检查和修改步骤，换一组参数值，再让智能体执行工作流。

比如，你演示如何填写行程标题、选择地区、勾选地图选项并预览简报。下次，智能体就能换一个标题，把目的地改成京都，取消地图，再检查生成的简报。分享时只需交付包含五个文件的技能目录，录屏保留在自己的电脑上。

![SkySkill 中文工作台展示 Fieldnotes 旅行简报的录屏、时间轴、五个步骤和三个可编辑参数](docs/assets/studio.zh-CN.png)

[下载 41 秒工作台演示视频](https://github.com/wind127/SkySkill/releases/latest/download/SkySkill-Studio.mp4) · [下载中英双语离线指南](https://github.com/wind127/SkySkill/releases/latest/download/SkySkill-guide.html)

## 开始使用

安装完成后，内置的 Fieldnotes 练习页可以离线运行。无需 API 密钥，也无需下载模型。

**Windows 用户**可以从[最新发布页](https://github.com/wind127/SkySkill/releases/latest)下载并解压源码 ZIP。电脑上装有 Python 3.10 或更新版本，或装有 uv，即可双击 [Start-SkySkill.cmd](Start-SkySkill.cmd)。首次启动会在项目目录里准备运行环境，并安装 Playwright 所需的 Chromium。使用工作台期间，请保持终端窗口开启。

**从源码安装**时，先激活 Python 3.10 或更新版本的虚拟环境，再运行以下命令。

```bash
git clone https://github.com/wind127/SkySkill.git
cd SkySkill
python -m pip install -e ".[windows,mcp]"
python -m playwright install chromium
skyskill doctor
skyskill studio
```

精简版 Linux 可能还缺少 Chromium 依赖的系统库。如果你具备安装系统依赖的权限，可执行 `python -m playwright install --with-deps chromium`。网页工作流通过 Playwright 运行，桌面窗口录制目前仅支持 Windows。

### 用一分钟录制第一个技能

1. 打开「制作旅行简报」，点击「试运行」。换一个标题和地区，工作台会在独立的浏览器会话中执行步骤并显示检查结果。
2. 选择「新建录制 → 练习页」。在新窗口中填写标题，切换地区，勾选 **Include a map**，点击 **Preview brief**。看到简报后，点击录制条上的 **Finish**。
3. 选择一个步骤，视频会跳到对应画面。你可以重命名参数、移除误操作，也可以要求最终结果包含本次输入的行程标题。切换到「SKILL.md」和「工作流」查看生成的文件。
4. 换一组参数试运行，核对结果，再点击「导出技能」。分享 ZIP 前，请检查目标地址和控件标签。

录制自己的流程时，选择「网页」或「窗口」。演示中的操作会在实际应用里生效，请先使用测试数据。你也可以试试 [Windows 练习窗口](docs/windows.md)，或[接入本地视觉模型](docs/vision.md)。

## 使用命令行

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

## 工作原理

- **观察操作**。在独立的 Chromium 会话或选定的 Windows UI Automation 窗口内，按时间顺序记录结构化操作事件，保存经遮挡处理的无声 WebM 录屏。使用 `--events-only` 可以只保留事件，不保存画面。
- **提取步骤**。本地规则合并连续输入，识别参数，保留步骤与原始事件的对应关系。还可以让本地视觉模型或 OpenAI Responses API 结合操作事件和关键帧，完善任务意图、参数名和步骤说明。模型不能新增可执行动作。
- **审核与重放**。运行时按控件特征定位。如果语义标签保持稳定，布局变化后仍有机会重放成功。控件不唯一、缺少参数或存在未处理的人工步骤时，执行会停止。练习页以外的每次点击，以及回车操作，都需要逐项授权。
- **分享技能**。导出的五个文件为 `SKILL.md`、`workflow.json`、`parameters.schema.json`、`scripts/run.py` 和 `manifest.json`。编辑工作流后可使用 `skyskill build` 重新生成技能。运行脚本的设备需要安装可信的 SkySkill 运行环境。

[架构与数据格式](docs/architecture.md) · [智能体接入与 MCP](docs/agents.md) · [视觉模型配置](docs/vision.md)

### 录完自动用本地模型分析

如果兼容的视觉模型已在本机回环地址上提供服务，可以运行 `skyskill studio --local-model MODEL_ID --local-port 8080`，在录制窗口中勾选「录制完成后自动分析」。即便模型分析失败，仍可继续编辑本地规则生成的草稿。[Start-SkySkill-AI.cmd](Start-SkySkill-AI.cmd) 也能在你[安装可选模型文件](docs/vision.md#launch-a-temporary-cpu-server)后启动临时 CPU 推理服务。仓库和发布包均不附带模型文件。

### 适用范围

首版适合**在一个网站或一个窗口内按顺序执行的流程**。网站需要能在没有跨源依赖的情况下运行。Windows 应用需要提供受支持的控件。SkySkill 不复用现有的浏览器用户配置，暂不支持跨应用编排和任意桌面手势，也不支持仅凭屏幕坐标重放操作。

遮挡处理无法覆盖所有敏感内容，页面可能在标题或结果中再次显示输入。录屏、本地草稿和选项文字都可能涉及隐私。使用视觉模型前请先检查画面和操作事件，分享前请核对导出文件。云端分析需要单独授权，可能产生费用。接触真实数据前请阅读[安全与隐私说明](SECURITY.md)。

## 评测

运行 `skyskill eval` 可执行离线浏览器评测。`skyskill eval --quick` 只跑确定性检查。`skyskill eval --quick --native` 会另外测试 Windows 原生窗口。

| 合成任务中的实测项目 | 结果 |
| --- | ---: |
| 准确编译操作轨迹，包括输入类型和授权要求 | 18/18 |
| 执行限制与导出检查 | 18/18 |
| 更换输入，在原布局和改版布局重放 | 14/14 |
| 控件变化或结果错误时在预期步骤停止 | 7/7 |
| 一个 Win32 窗口上的检查项 | 8/8 |
| 本地 Qwen3-VL-2B 意图识别及重放检查 | 7/7 |

其中两个换算任务的控件完全相同。只有画面里的上下文能表明一个页面处理英里，另一个处理摄氏度。本地模型正确区分了两者。详见[评测方法、原始数据、失败案例和局限](docs/evaluation.md)。这些用例构成一套回归测试，尚未评估在其他应用中的表现。

## 项目信息

SkySkill 受 [OpenAI Skydive](https://openai.com/index/meet-skydive/) 启发，是独立的开源项目，与 OpenAI 无隶属关系。

[参与开发](CONTRIBUTING.md) · [版本计划](docs/plan.md) · [更新记录](CHANGELOG.md) · [MIT 许可证](LICENSE)

工作台使用 [Plus Jakarta Sans 字体](src/skyskill/studio_ui/OFL-Jakarta.txt)和 [Lucide 图标](src/skyskill/studio_ui/LICENSE-Lucide.txt)，分别遵循各自的许可证。
