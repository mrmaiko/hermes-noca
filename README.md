<p align="center">
  <img src="docs/assets/hermes-noca.png" alt="Hermes NOCA — high-speed computer control for Hermes Agent, featuring Pocket Whale" width="100%">
</p>

**Give [Hermes Agent](https://github.com/NousResearch/hermes-agent) high-speed control of its own Linux desktop.** Ask it to export a report from an app with no API. [NVIDIA NOCA Lite](https://github.com/NVIDIA/NOCA/blob/v0.0.2/agent/docs/guides/lite.md) handles the clicks and keystrokes while you keep working.

<p align="center">
  <picture>
    <source media="(max-width: 767px)" srcset="docs/assets/benchmark-mobile.png">
    <img src="docs/assets/benchmark.png" width="100%" alt="Median scripted export time for NOCA Lite vs Hermes CUA. macOS with Lima, 198 ms vs 3.146 s, a 15.9× speedup. Windows with WSL 2, 1.141 s vs 3.079 s, a 2.7× speedup.">
  </picture>
</p>

**Three screenshots, a typed ID and a click in 198 ms.** That’s our macOS median for a scripted export, excluding startup and model time. On [both hosts](benchmarks/README.md#timing-ranges), the slowest NOCA run beat the fastest Hermes CUA run.

<p align="center">
  <a href="#setup">Get Started</a> ·
  <a href="#try-it">Try It</a> ·
  <a href="#desktop-benchmark">Benchmark</a> ·
  <a href="benchmarks/results.csv">All 40 Runs</a>
</p>

## What Hermes Can Do

- **Use apps without integrations.** Point Hermes at a desktop-only reporting tool and ask it to set a date range, run the report and read back the total.
- **Test the interface your users see.** Have Hermes enter a sample order and check what the confirmation screen actually says.
- **Work alongside you.** The guest has its own screen, pointer and keyboard focus. You can switch tabs or keep writing without interrupting Hermes.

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

Hermes NOCA adds one tool, [`noca_desktop`](docs/tool.md). Hermes decides what to do. NOCA Lite sends the input and returns a fresh screenshot after each action. Your other Hermes tools and permissions stay in place.

- **Look.** `start` opens a session. Each screenshot has a short `state_id`. Use `view` to get a fresh one without touching the app.
- **Act once.** `click`, `type`, `key` and `scroll` require the latest ID. The worker consumes it before sending input. If a response times out, inspect the screen before deciding what to do next.
- **Finish.** `finish` closes the session and runs the optional shutdown hook. Without a hook, you manage the guest yourself.

The worker rejects stale IDs, competing sessions and out-of-bounds clicks. The tool has no fields for shell commands, controller URLs or executable paths.

[See an example sequence](docs/tool.md#example-sequence) · [Recover an interrupted session](docs/tool.md#recovery)

## Desktop Benchmark

**40 exports, 40 matching receipts.** Each driver ran the same script ten times per host. We captured the form, typed a unique ID, captured the filled field, clicked **Export Report** once and captured the result. After each run, we checked the guest file for exactly one new line matching that ID.

| Host and Guest | NOCA Lite Median | Hermes CUA Median | Speedup |
| --- | ---: | ---: | ---: |
| macOS · Lima | 198 ms | 3.146 s | **15.9×** |
| Windows · WSL 2 | 1.141 s | 3.079 s | **2.7×** |

Compare drivers within each row. These v0.2.0 results measure scripted desktop control at known coordinates. NOCA captured the full desktop and Hermes CUA captured the app window. The drivers used different transports. Startup, model reasoning, vision analysis and the file check were outside the timer.

[Read the method](benchmarks/README.md) · [Inspect all 40 timings](benchmarks/results.csv)

## Development

Run the unit tests from the repository root.

```sh
python3 -m unittest discover -s tests
```

The tests use the Python standard library and simulated controller responses. Live testing requires a configured guest.

---

Hermes NOCA is an independent community plugin under the [MIT License](LICENSE). [Hermes Agent](https://github.com/NousResearch/hermes-agent) and [NVIDIA NOCA](https://github.com/NVIDIA/NOCA) have their own licenses.
