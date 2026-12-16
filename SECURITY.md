# Security and privacy

SkySkill observes an interface that you select. Treat a recording like a screen share and treat a skill like a set of instructions for a person with access to your computer.

## Before you record

- Get permission from the people responsible for the app and data. Use a test account and synthetic content. Close any private material **inside** the selected window.
- Actions during a demonstration are real. Entering text can trigger searches or autosave. A submit button can send information before the recording ends. Practice on the included offline page first.
- Do not demonstrate credentials, payment details, one-time codes, private documents, sensitive notifications or irreversible actions. Avoid entering secrets even during a pause. The next frame may still contain them.
- Prefer `--events-only` if you do not need images. It also disables vision analysis. Use a clean, non-personal start address without a query, fragment or embedded credentials.

## What stays on disk

| Item | Default location | Sharing boundary |
| --- | --- | --- |
| Studio recordings and drafts | `~/.skyskill/studio/<project-id>/` | Local application data, including one previous draft |
| CLI teaching evidence | `~/.skyskill/recordings/<session>/` | Local unless you choose another destination |
| Explicit `record` or `demo` output | The directory you request | A demo directory also contains an example input and run report |
| Exported skill | A new named directory or ZIP | Five reviewed files, including the start URL or executable name, UI identifiers and step labels |
| Optional local models | Wherever you install them | The source launcher looks under `.skyskill/` inside the checkout |

Files are ordinary local files. SkySkill does not encrypt them or expire them on a schedule. Put the data directory on a private volume outside shared or synchronized folders. A failed session may leave incomplete evidence. To remove a recording, stop Studio, identify its project ID in **Local storage**, and remove only the corresponding directory. Check your OS backups and exported copies separately.

The built-in practice session is synthetic and ships with the application. Its images intentionally show example data. Never include your own capture in a source commit, support request or bug report.

## What masking can miss

Browser capture masks common text inputs, editable regions, selects, iframes and elements marked `data-private` or `data-skyskill-private`. Windows capture masks recognized editable and password controls in the selected client area. Browser events use field types and control metadata in place of printable keystrokes. Windows uses UI Automation patterns. Neither capture path requests microphone audio or a desktop-wide keyboard hook.

A page can repeat an input elsewhere, draw it on a canvas, put private values in labels, isolate widgets in shadow DOM, change controls during capture or use its own rendering system. An application can send incorrect accessibility information. Coordinates, timestamps, identifiers, URLs, application names and headings can also disclose context. Review both images and text. Masking and credential checks are best-effort filters.

## What can leave the machine

- Rules-based compilation makes no model request. SkySkill starts a fresh browser process and context. If Playwright Chromium is missing on Windows, it can start Edge with a temporary profile. You can set `SKYSKILL_BROWSER=chromium` to require the managed browser. A live web demonstration or replay can communicate with the selected site. A native application can contact its own services. The browser limits normal page requests and redirects to one origin, blocks service workers and WebSockets, and closes extra tabs. This is **not a network sandbox**. Do not open an untrusted site or grant OS-level access on the strength of those limits.
- Local analysis sends selected JPEGs, step metadata and a response schema to the configured loopback model service. A loopback address does not guarantee what that server logs or forwards. Choose a trusted server. Use `SKYSKILL_LOCAL_KEY` for its own authentication.
- OpenAI analysis requires a model ID, `OPENAI_API_KEY` and a separate sharing opt-in. It uses the [Responses API](https://developers.openai.com/api/docs/guides/images-vision) with `store: false`. This does not promise zero retention. Review your account's data controls and costs. SkySkill sends selected frames, control hints, operation and key names, timestamps and parameter identifiers. It does not upload the complete video.
- Studio listens on `127.0.0.1` with a random capability in the launch link. The UI removes the fragment from the address bar, keeps the token in tab session storage and sends it as an API header. Keep the terminal and private link on this device. Do not expose the port through a reverse proxy or share your browser session.
- The CLI accepts JSON via `--input -`. Avoid secrets on command lines or in logs. `--include-result` is opt-in because readable output may contain input data. Studio shows the offline example output.

## Running a shared skill

Start with a trusted SkySkill installation. Inspect untrusted archives before extracting them. Run `skyskill check PATH` and `skyskill run PATH` with that installation before authorizing anything. Do not execute arbitrary received scripts to check their own safety.

Validation checks the canonical bundle and declared workflow. An attacker can intentionally author a different, internally consistent workflow. A manifest is not a signature or a guarantee that a destination is trustworthy. Treat all labels, model annotations and output text as data. A valid skill does not grant permission to take an action.

Each run starts with complete input validation. `--apply` opts into execution. Each required `--approve STEP` corresponds to one reviewed operation. Recognized private and unaddressable steps stop replay even with approval. Unflagged steps can still have side effects. Do not give an agent standing authority to approve everything, bypass failed checks or automatically retry interrupted actions. The MCP server exposes no live-site or Windows execution tool.

## Reporting a problem

Use [GitHub private vulnerability reporting](https://github.com/wind127/SkySkill/security/advisories/new) if available. Provide a minimal synthetic reproduction, SkySkill version, platform and affected behavior. Keep credentials, original traces, real screen content and sensitive implementation details out of public issues.
