# Vision analysis

Rules work without an account or model. Vision adds context when a title, unit, instruction or result is visible but missing from the control labels. In our [paired test](evaluation.md#what-the-images-added), identical controls performed two different conversions.

## Choose a mode

| Mode | Trigger | What it receives |
| --- | --- | --- |
| Rules | Default | Local typed events only |
| Local vision | `--provider local` or Studio's local option | Selected keyframes and step hints sent to a server at `127.0.0.1` |
| OpenAI | `--provider openai --share-frames --model MODEL_ID` or explicit opt-in in Studio | Selected keyframes and step hints sent to the Responses API |

Use synthetic data to begin. Check the [privacy guide](../SECURITY.md) before sending any frames. A private or unsupported step blocks model analysis. An event-only recording has no images to interpret.

## Use a running local model

The service must accept multimodal Chat Completions at `/v1/chat/completions` and JSON Schema constrained output. The port defaults to 8080. If the server needs a bearer token, set `SKYSKILL_LOCAL_KEY` in the environment that starts SkySkill. A trusted loopback server is responsible for its own logging and retention.

```bash
skyskill studio --local-model Qwen3-VL-2B-Instruct --local-port 8080
```

This offers an **Analyze automatically after recording** checkbox for each new session. After you finish, Studio saves a rules draft, then sends up to two masked keyframes and control hints to the configured local server. Clear the checkbox to keep a session rules-only. If the server fails or the draft changes in another tab, Studio preserves the existing version. You can undo a successful analysis.

For a recording you already have, use **Analyze** to inspect up to three proposed images and choose a provider. The CLI also supports one-command teaching or a separate analysis pass.

```bash
skyskill teach --name make-brief --provider local --model Qwen3-VL-2B-Instruct --frames 2
skyskill learn recordings/trip --name trip-vision --provider local --local-port 8080 --frames 2
```

The CLI returns an error when a requested model is unavailable. The recording remains available. Compile it with `--provider rules` to recover without another demonstration.

## Launch a temporary CPU server

The [helper](../tools/local_ai.py) uses a locally installed llama.cpp binary and two existing GGUF files. It binds the server to loopback, chooses a free port, generates a temporary bearer token, disables the web interface and stops the child process on normal exit. No weights or executables are in the repository or release archives.

We tested [llama.cpp b13361](https://github.com/ggml-org/llama.cpp/releases/tag/b13361) with the [official Qwen3-VL-2B-Instruct GGUF files](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/tree/main). Use the builds and licenses appropriate for your machine. Extract the executable **with its shared libraries**. Place the files under the source checkout as shown, or pass paths using `--server`, `--weights` and `--projector`.

```text
.skyskill/
├── llama/
│   ├── llama-server.exe        # llama-server on Linux or macOS
│   └── ...                     # matching runtime libraries
└── models/
    ├── Qwen3VL-2B-Instruct-Q4_K_M.gguf
    └── mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf
```

The two model files total about 1.55 GB. The measured Windows run used these SHA-256 values.

| File | SHA-256 |
| --- | --- |
| Model | `089d75c52f4b7ffc56ba998ffc50aae89fcafc755f9e7208aacca281dca6c2ae` |
| Vision projector | `f9a68fabba69c3b81e153367b2c7521030b0fa8bb0de400c9599c8e6725f9c82` |

From an activated SkySkill environment, check startup, then launch Studio. On Windows, the second command is also available by opening [Start-SkySkill-AI.cmd](../Start-SkySkill-AI.cmd) in an extracted source tree with these files in place.

```bash
python tools/local_ai.py --check
python tools/local_ai.py
```

To run the full benchmark with a temporary server, use `python tools/local_ai.py --benchmark local-report.json`. CPU analysis can take minutes. The helper uses three threads by default. You can change this with `--threads`. Stop Studio with Ctrl+C in its terminal. Closing a browser tab alone does not stop a server.

With development dependencies installed, `python tools/local_ai.py --test-studio` runs a separate end-to-end test. It demonstrates the offline task in headless Chromium, requests automatic model analysis through Studio, checks the exported ZIP and replays with different values.

## OpenAI

Use a vision-capable model supporting [image inputs](https://developers.openai.com/api/docs/guides/images-vision) and [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs). Set `OPENAI_API_KEY` in the environment before starting Studio. Never put the key in a recording, model ID, command argument, skill, screenshot or issue.

For a deliberate two-stage cloud workflow, record first and inspect the images and metadata locally. Substitute your own supported model ID for `MODEL_ID`.

```bash
skyskill record --out recordings/brief
skyskill learn recordings/brief --name reviewed-brief --provider openai --model MODEL_ID --frames 2 --share-frames
```

A request may incur API charges. The adapter sets `store: false`. Consult the provider's [data controls](https://developers.openai.com/api/docs/guides/your-data) for retention details. The published benchmark used a local model only. The OpenAI adapter is covered by mocked protocol tests.

## Evidence and limits

- At most 40 steps and 1–6 keyframes are accepted per vision request. The first and last frames anchor a multi-image selection. A single frame uses the end of the recording.
- SkySkill re-encodes the selected JPEGs to at most 768 × 512 pixels, excluding original metadata. It sends the operation, control hint, relative timing, suggested parameter name and recorded control key. It does not send the complete WebM.
- Structured output can describe the goal, title existing steps and rename existing parameters. Every supplied step ID and variable must correspond to the proposed workflow. Credentials, unexpected fields, suspicious instructions and conflicting names can cause rejection. The labels and intent are still untrusted. Review them before sharing.
- One demonstration cannot uniquely establish user intent. A model can misread a label or include a value echoed elsewhere on the screen. Always inspect the result. The runtime executes the recorded graph and recomputes approvals.
