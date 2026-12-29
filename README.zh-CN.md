# <img src="src/skyskill/studio_ui/mark.svg" width="36" alt=""> SkySkill

[English](README.md) · **简体中文** · [项目主页](https://wind127.github.io/SkySkill/zh/) · [41 秒演示](https://wind127.github.io/SkySkill/zh/#demo) · [示例技能](examples/plan-field-trip/SKILL.md)

**录一次带地图的冰岛行程，换成京都、取消地图，再跑一遍。** SkySkill 把重复的网页或 Windows 操作转成可编辑的 [Agent Skill](https://agentskills.io/specification)，让运营和测试人员换参数就能重放并检查结果。

[![工作台实录，先回看冰岛行程，再检查参数和 SKILL.md。用新输入重放后，京都行程通过结果检查。](docs/assets/studio.zh-CN.gif)](docs/assets/studio.zh-CN.png)

## 快速开始

首次启动需要联网下载依赖，内置练习无需账号、API 密钥或模型。

### 一句话部署

将下面两行一起复制给能在本机执行命令的编程助手。

```text
请用以下仓库在本机验证京都示例的 No map 和工作台并报告结果
https://github.com/wind127/SkySkill
```

按[本机部署说明](INSTALL.md#for-a-local-coding-agent)安装 SkySkill，报告京都示例的结果和工作台能否打开。请勿分享工作台的私有链接。

### 自己运行同一项检查

选择对应平台，在解压后包含启动脚本的目录里运行一条命令。

**Windows x64** · [下载启动包（27 MB）](https://github.com/wind127/SkySkill/releases/latest/download/SkySkill-Windows-x64.zip)，对照 [SHA256SUMS](https://github.com/wind127/SkySkill/releases/latest/download/SHA256SUMS) 核验 SHA-256 后完整解压。无需预装 Python。若可用 Edge，首次启动还需下载约 122 MiB。

在 PowerShell 中运行 `.\Start-SkySkill.cmd --verify`。

**macOS / Linux** · [下载源码](https://github.com/wind127/SkySkill/archive/refs/heads/main.zip)并解压。需要 uv 或带 venv 和 pip 的 Python 3.10+。

在终端运行 `sh start.sh --verify`。

**核对两项结果。** 终端先显示 `Spring notebook · Kyoto · No map`，随后浏览器打开工作台。使用期间保持终端运行，不要分享本机私有链接。只想验证示例并退出时，把 `--verify` 换成 `--check`，工作台就不会打开。

[安装与排错](INSTALL.md#中文安装) · [录制第一个技能](docs/cli.zh-CN.md) · [接入本地视觉模型](docs/vision.md)

![privacy](https://img.shields.io/badge/privacy-local--first-007f72?style=flat-square) ![stack](https://img.shields.io/badge/stack-Python%203.10%2B%20%7C%20MCP-3265bc?style=flat-square) [![release](https://img.shields.io/badge/release-v0.1.3-2b7a4b?style=flat-square)](https://github.com/wind127/SkySkill/releases/tag/v0.1.3) [![license](https://img.shields.io/badge/license-MIT-536579?style=flat-square)](LICENSE) [![Verify](https://github.com/wind127/SkySkill/actions/workflows/verify.yml/badge.svg)](https://github.com/wind127/SkySkill/actions/workflows/verify.yml)

## 哪些操作可以交给 Agent？

| 你在做什么 | 每次都要重做的事 | 有了 SkySkill 之后 |
| --- | --- | --- |
| 运营录入 | 换个项目，就要重新选地区、填标题、勾选选项 | 把这些字段变成参数，只换本次的值 |
| 软件测试 | 每次改版都要重走表单，再核对最后的提示 | 换数据重放。控件不唯一或结果不符时，停在对应的步骤 |
| 给团队搭建 Agent | 把同一套操作写成提示词、脚本和交接文档 | 导出可审阅的技能包，交给另一个 Agent [调用或修改](docs/agents.md) |

## 一次录制，两份旅行简报

在内置练习「制作旅行简报」里，第一次演示选择冰岛并附带地图。工作台从中整理出 **5 个步骤、3 个参数**。点击「试运行」，把标题改成「春日手记」，地区选 Kyoto，取消地图，再点「执行技能」。

[![你演示一次冰岛行程，附带地图。SkySkill 生成 SKILL.md，Agent 用同一技能制作不带地图的京都行程。](docs/assets/replay.zh-CN.svg)](https://wind127.github.io/SkySkill/zh/#demo)

工作台实录节选自离线示例，省略了等待时间。[查看高清截图](docs/assets/studio.zh-CN.png) · [下载视频](https://github.com/wind127/SkySkill/releases/download/v0.1.2/SkySkill-Studio.mp4) · [下载生成的技能包](https://github.com/wind127/SkySkill/releases/latest/download/plan-field-trip.zip) · [查看输入样例](examples/inputs.json)

### 分享技能，录屏留在本机

导出的 ZIP 只有五个文件。Agent 读 [`SKILL.md`](examples/plan-field-trip/SKILL.md) 理解流程，按 [`parameters.schema.json`](examples/plan-field-trip/parameters.schema.json) 准备输入，由 `scripts/run.py` 启动工作流。你可以编辑 [`workflow.json`](examples/plan-field-trip/workflow.json)，重新生成技能和校验清单 `manifest.json`。执行脚本需要安装 SkySkill。

默认用本地规则整理步骤。可选的视觉模型会结合关键帧和操作事件识别意图、改进参数名，不能凭空添加操作。[接入 Agent 和 MCP](docs/agents.md) · [工作原理](docs/architecture.md)

### 使用前了解这些限制

适合在**单个网站或一个 Windows 窗口**内按顺序执行的任务。网页使用独立 Chromium 会话，网站须能在同源限制下工作。Windows 应用须提供受支持的控件。暂不支持跨应用流程。

演示时的操作会真实生效。重放真实流程时，点击和回车需逐项授权。遮挡可能漏掉页面回显的内容，分享前请核对目标地址、文字标签和截图。云端分析需另行授权，可能产生费用。[安全与隐私](SECURITY.md)

## 实测表现

在公开的合成任务中，7 个网页流程各换一组输入，分别在原布局和改版布局重放，**14 次都得到了预期结果**。另有 7 个故意换错控件或输出的用例，全部在预期步骤停止。测试覆盖范围有限，不能据此推断其他应用的成功率。

[评测方法与原始数据](docs/evaluation.md) · [持续集成](https://github.com/wind127/SkySkill/actions/workflows/verify.yml) · [双语离线指南](https://github.com/wind127/SkySkill/releases/latest/download/SkySkill-guide.html)

## 项目

SkySkill 受 [OpenAI Skydive](https://openai.com/index/meet-skydive/) 启发，是独立开源项目，与 OpenAI 无隶属关系。

[参与开发](CONTRIBUTING.md) · [开发计划](docs/plan.md) · [更新记录](CHANGELOG.md) · [MIT 许可证](LICENSE) · [Plus Jakarta Sans 字体](src/skyskill/studio_ui/OFL-Jakarta.txt) · [Lucide 图标](src/skyskill/studio_ui/LICENSE-Lucide.txt)
