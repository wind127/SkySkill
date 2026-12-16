# Install SkySkill locally · 本机安装

[中文步骤](#中文安装) · [Troubleshooting](#troubleshooting) · [Privacy](SECURITY.md)

## For a local coding agent

When a user asks to install SkySkill, use a fresh, writable directory under their account. Keep an existing checkout and any user data intact. Use a local terminal with desktop access. A remote workspace cannot open a tab on the user's device.

1. On **Windows x64** download the official [Windows starter](https://github.com/wind127/SkySkill/releases/latest/download/SkySkill-Windows-x64.zip) and compare its SHA-256 to [SHA256SUMS](https://github.com/wind127/SkySkill/releases/latest/download/SHA256SUMS). Extract the entire archive. On **macOS or Linux** extract the [source ZIP](https://github.com/wind127/SkySkill/archive/refs/heads/main.zip) or clone the repository. A current source checkout works on Windows with uv or Python 3.10+ as well.
2. In the extracted folder containing the launcher run **one** command. On Windows run `.\Start-SkySkill.cmd --verify`. On macOS or Linux run `sh start.sh --verify`. The first run downloads dependencies. The launcher replays the bundled, offline Fieldnotes skill with new inputs before opening Studio. Keep the process running while the user works.
3. Check for `"demo": "verified"` and `Brief ready Spring notebook · Kyoto · No map`, then confirm that the local Studio page opens. Report the installation folder and restart command. Keep the printed private link on this computer. To test without starting a server, replace `--verify` with `--check`. In a terminal without a GUI, report the check result and the local launch command instead of opening a browser remotely.

Use only the synthetic example for setup. No account, cloud API key, model download, global package install or administrator rights are needed for a standard desktop setup. Do not open an external site in the recorder. Do not change system permissions or publish a local port. Ask before installing missing system packages.

## Start it yourself

- **Windows x64** — Extract the [starter ZIP](https://github.com/wind127/SkySkill/releases/latest/download/SkySkill-Windows-x64.zip) completely. Open the SkySkill folder and double-click `Start-SkySkill.cmd`. Keep the terminal open. The starter includes [uv](https://github.com/astral-sh/uv/releases/tag/0.11.28) and the SkySkill wheel. The first run downloads Python 3.12 and pinned packages (about 122 MiB with an empty cache). It does not require a preinstalled Python or Git.
- **macOS or Linux** — Extract the [source ZIP](https://github.com/wind127/SkySkill/archive/refs/heads/main.zip). Open a terminal in the extracted folder and run `sh start.sh`. Have [uv](https://docs.astral.sh/uv/getting-started/installation/) or Python 3.10+ with `venv` and pip available. Browser recording requires a desktop session.
- **From a Windows checkout** — Open `Start-SkySkill.cmd` with uv or Python 3.10+ with Tk installed. The [optional AI launcher](docs/vision.md) is available in the source download.

SkySkill uses Playwright Chromium when installed. On Windows it can run [Microsoft Edge in a fresh session](https://playwright.dev/python/docs/browsers) when the managed browser is missing. It never attaches to your personal browser session. If neither is available, the launcher downloads Chromium. Set `SKYSKILL_BROWSER=chromium` before starting to require the Playwright build. In the Windows x64 test, installing Chromium and its media tools added about 316 MiB.

Once Studio opens, select **Plan a field trip → Test run → Run skill**. Keep the sample values to see **Result verified**, then change the title and try again. Stop the server with Ctrl+C. Run the same launcher next time. Your library stays in `~/.skyskill/studio`. If you move the starter, extract a fresh copy in the new location.

## 中文安装

- **Windows x64** 直接[下载启动包](https://github.com/wind127/SkySkill/releases/latest/download/SkySkill-Windows-x64.zip)，完整解压，双击 `Start-SkySkill.cmd`。不用预装 Python 或 Git。不要在压缩包里直接运行。
- **macOS 或 Linux** 下载并解压[源码包](https://github.com/wind127/SkySkill/archive/refs/heads/main.zip)。准备好 [uv](https://docs.astral.sh/uv/getting-started/installation/) 或带 venv 和 pip 的 Python 3.10+，在解压后的项目目录里打开终端，运行 `sh start.sh`。
- **交给本机 Agent** 时，Windows 运行 `.\Start-SkySkill.cmd --verify`，macOS 和 Linux 运行 `sh start.sh --verify`。启动器会先验证离线示例，成功后打开工作台。把 `--verify` 换成 `--check` 可只验证并退出。

首次启动需要联网。Windows x64 启动包会下载 Python 和依赖，共约 122 MiB。它优先使用已安装的 Playwright Chromium，缺少时会尝试启动独立的 Edge 会话。如果两者都不可用，还需下载约 316 MiB 的浏览器和配套工具。

练习无需账号、API 密钥或模型。看到「制作旅行简报」后点击「试运行 → 执行技能」，收到「结果检查通过」就可以换一组参数再试。请保留终端窗口，按 Ctrl+C 停止服务。下次照常启动，草稿保存在 `~/.skyskill/studio`。

如果网络中断，恢复连接后重新运行启动器。检查解压目录的写入权限。如果标签页没有自动打开，在本机浏览器打开终端打印的私有链接。请勿分享该链接。Windows 启动包不含本地视觉模型。如需接入模型，请按[视觉模型指南](docs/vision.md)使用源码版。

## Troubleshooting

| Symptom | Next step |
| --- | --- |
| Download interrupted | Confirm access to GitHub, Python package downloads and the Playwright browser CDN. Retry the same launcher in the extracted folder. |
| No browser tab | Keep the terminal running and open its private link in a browser on this machine. A new launch produces a new link. |
| Linux reports missing libraries | On a machine you administer, review `.venv-skyskill/bin/python -m playwright install-deps chromium` before running it. This changes system packages and may require elevated privileges. |
| Python lacks venv, pip or Tk | Use the Windows starter or install [uv](https://docs.astral.sh/uv/getting-started/installation/) and retry in a new folder. |
| Managed computer blocks a launcher | Follow your organization's software policy or use an approved Python environment. Keep OS security controls enabled. |

For a manual install in an activated Python 3.10+ virtual environment, run these commands from a source checkout.

```bash
python -m pip install -e ".[windows,mcp]"
skyskill start --verify
```

`skyskill doctor` checks an existing environment without installing anything. `skyskill studio` starts the local server without invoking the browser installer. Read [the CLI guide](docs/cli.md) and [the agent handoff guide](docs/agents.md) for custom workflows.
