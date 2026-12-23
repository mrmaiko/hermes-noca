<p align="center">
  <img src="docs/assets/hermes-noca.png" alt="Hermes NOCA with Pocket Whale, a teal whale with coral wings and a smiling app window for a face" width="100%">
</p>

<p align="center">
  <strong>Give Hermes Agent a desktop of its own.</strong><br>
  Let Hermes use a Linux app while you keep control of your mouse and keyboard.
</p>

<p align="center">
  <a href="#setup">Setup</a> ·
  <a href="#try-it">Try It</a> ·
  <a href="docs/tool.md">Tool Reference</a> ·
  <a href="#desktop-benchmark">Benchmark</a>
</p>

**Hermes NOCA** adds one tool, `noca_desktop`, to [Hermes Agent](https://github.com/NousResearch/hermes-agent). Hermes reads the screen and decides what to do. [NVIDIA NOCA Lite](https://github.com/NVIDIA/NOCA/blob/v0.0.2/agent/docs/guides/lite.md) carries out each action on a separate desktop and sends back a fresh screenshot.

You can ask Hermes to fill out a form, check an export or walk through an app that has no API. Your existing Hermes tools and permissions stay in place.

## Setup

1. [Set up your own Ubuntu 24.04 guest](docs/setup.md#prepare-the-desktop) with X11 and the NOCA v0.0.2 computer controller.
2. Install the worker and plugin for [Windows with WSL 2](docs/setup.md#windows-with-wsl-2) or [macOS](docs/setup.md#macos). Use a vision-capable model or [set up auxiliary vision](docs/setup.md#text-only-models) for a text-only model.
3. [Verify the connection](docs/setup.md#verify-the-installation) in a fresh Hermes session. Check that Hermes sees the right desktop.

> [!IMPORTANT]
> Hermes can interact with any app the guest user can access. Use test data and keep private accounts off the guest. Screenshots can reach your model provider. NOCA saves screenshots and request history locally. [Review isolation and retention](docs/setup.md#isolation-and-retention).

## Try It

Name your first report `WHALE42` after **Pocket Whale**, the winged app window above. The goal is to export it exactly once.

On the guest desktop, run one copy of the [sample form](benchmarks/fixture.py) from the repository root. It uses Python 3, Tk, `xdotool` and `xprop`.

```sh
python3 benchmarks/fixture.py
```

Leave the empty field focused. Paste this into Hermes on your host.

```text
Use only noca_desktop.
Start a session. Find Sample Report.
If the status is Ready and the
empty field has focus, type WHALE42.
If the field reads WHALE42,
press Enter once.
Read the status below Export Report.
If unsure, use view.
Never submit twice.
Finish the session and report back.
```

**Check the screen.** The form should say **Exported WHALE42**.

**Check the file.** The guest’s `~/exports.txt` should have exactly one new line containing `WHALE42`. A second submission with an empty field would add an extra line containing `SAMPLE`.

## How It Works

- **Look.** `start` opens a session. Each screenshot has a short `state_id`. Use `view` to get a fresh one without touching the app.
- **Act once.** `click`, `type`, `key` and `scroll` require the latest ID. The worker consumes it before sending input. If a response times out, inspect the screen before deciding what to do next.
- **Finish.** `finish` closes the session and runs the optional shutdown hook. Without a hook, you manage the guest yourself.

The worker rejects stale IDs, competing sessions and out-of-bounds clicks. The tool has no fields for shell commands, controller URLs or executable paths.

[See an example sequence](docs/tool.md#example-sequence) · [Recover an interrupted session](docs/tool.md#recovery)

## Desktop Benchmark

**40 exports, 40 matching receipts.** We ran the same scripted task ten times per driver on each host. Each run took three screenshots, typed a unique ID and clicked **Export Report** once. We checked the guest file after every run.

![Median export times in seconds. Windows with WSL 2 — NOCA Lite 1.141, Hermes CUA 3.079. macOS with Lima — NOCA Lite 0.198, Hermes CUA 3.146. Pocket Whale holds a stopwatch.](docs/assets/benchmark.png)

Compare drivers within each host. The v0.2.0 benchmark timed input and capture on a running Linux guest. It excluded startup, model reasoning, vision analysis and the file check. NOCA captured the desktop and Hermes CUA captured the app window. The drivers also used different transports.

[Read the method](benchmarks/README.md) · [Inspect all 40 timings](benchmarks/results.csv)

## Development

Run the unit tests from the repository root.

```sh
python3 -m unittest discover -s tests
```

The tests use the Python standard library and simulated controller responses. Live testing requires a configured guest.

---

Hermes NOCA is an independent community plugin under the [MIT License](LICENSE). [Hermes Agent](https://github.com/NousResearch/hermes-agent) and [NVIDIA NOCA](https://github.com/NVIDIA/NOCA) have their own licenses.
