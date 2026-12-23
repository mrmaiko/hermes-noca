<p align="center">
  <img src="docs/assets/hermes-noca.png" alt="Hermes NOCA — a winged cursor in flight" width="100%">
</p>

<p align="center">
  <strong>Give Hermes Agent a desktop of its own.</strong><br>
  See the screen, take one action, and inspect the result with NVIDIA NOCA Lite.
</p>

<p align="center">
  <a href="docs/setup.md">Setup</a> &nbsp;·&nbsp;
  <a href="#try-it">First Run</a> &nbsp;·&nbsp;
  <a href="docs/tool.md">Tool Reference</a> &nbsp;·&nbsp;
  <a href="benchmarks/">Benchmarks</a> &nbsp;·&nbsp;
  <a href="LICENSE">MIT License</a>
</p>

**Hermes NOCA** adds one tool, `noca_desktop`, to [Hermes Agent](https://github.com/NousResearch/hermes-agent). A vision-capable model can fill out a test form, walk through a desktop app, or check an export on a separate Linux display. Your usual mouse, keyboard and Hermes computer-use tool stay available.

The plugin uses [NOCA Lite](https://github.com/NVIDIA/NOCA/blob/v0.0.2/agent/docs/guides/lite.md) directly. Hermes makes the decisions. NOCA handles screenshots and input. With a vision-capable main model, that’s all you need. A [text-only configuration](docs/setup.md#text-only-models) can use the auxiliary vision service already configured in Hermes.

## Try It

You’ll need a dedicated Linux desktop running the NOCA computer controller. The plugin connects to that desktop. You provision it and decide which apps and data it can access.

| Where Hermes Runs | Where the Worker Runs | Get Started |
| --- | --- | --- |
| Windows | A dedicated WSL 2 distribution | [Windows setup](docs/setup.md#windows-with-wsl-2) |
| macOS | A separate Python environment on the Mac | [macOS setup](docs/setup.md#macos) |

After setup, open the [sample form](benchmarks/fixture.py) in the guest and start a new Hermes conversation. Try this prompt.

> Use only noca_desktop. Start the desktop and confirm you see Sample Report. Type TEST4321 in the focused field and press Enter once. Read the status below Export Report. Finish the session and tell me exactly what you saw.

You should see **Exported TEST4321**. The sample also appends a line to `~/exports.txt` inside the guest so you can check whether the action happened exactly once.

## How It Works

| Step | What Happens |
| --- | --- |
| **Observe** | A session claims the desktop. Hermes receives a screenshot and a short frame ID. |
| **Act** | A click, keystroke, scroll or text entry requires the current frame ID. The worker consumes it before dispatch. |
| **Verify** | A successful input returns a fresh screenshot. After an uncertain outcome, request a new view before deciding what to do. |
| **Finish** | The worker closes the Lite session and runs the optional shutdown hook. |

The plugin rejects stale frames, overlapping sessions and out-of-bounds clicks. The model cannot supply a shell command, controller URL or executable path. See the [tool reference](docs/tool.md) for the seven actions and failure behavior.

## Desktop Benchmark

We timed the same scripted export on two hosts. Both drivers typed a unique ID, clicked once and captured the result. Each run produced exactly one matching receipt.

![Median time in seconds. Windows with WSL 2 — NOCA Lite 1.141 and Hermes CUA 3.079. macOS with Lima — NOCA Lite 0.198 and Hermes CUA 3.146. Each driver completed ten runs on each host.](docs/assets/benchmark.png)

These timings cover input and screen capture on a running guest with v0.2.0. They exclude startup, model decisions, auxiliary image analysis and the independent receipt check. The drivers use different transports and capture areas. A model can still miss a button, so verify the outcome before repeating an action.

[Read the method](benchmarks/README.md) · [Inspect all 40 timings](benchmarks/results.csv)

## Before You Connect

Use a disposable guest with synthetic data. The desktop user can interact with any app available to that account. Screenshots can reach your configured model provider, and NOCA stores screenshots and request history locally. Keep credentials and personal data off the guest. [Review the isolation and retention notes](docs/setup.md#isolation-and-retention).

## Development

Run `python -m unittest discover -s tests -v` from the repository root. The unit tests use the standard library and simulated controller responses. Live testing requires a configured guest.

Independent community plugin. [Hermes Agent](https://github.com/NousResearch/hermes-agent) and [NVIDIA NOCA](https://github.com/NVIDIA/NOCA) are separate projects with their own licenses.
