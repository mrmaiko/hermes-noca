# Setup Guide

Hermes NOCA 0.2.1 connects to an existing [NVIDIA NOCA Lite](https://github.com/NVIDIA/NOCA/blob/v0.0.2/agent/docs/guides/lite.md) computer controller. The worker imports the Python API from NOCA v0.0.2. Use that release for both components. The plugin does not download a virtual machine, open a host desktop or install a model.

## Prepare the Desktop

- Provision a dedicated Ubuntu 24.04 guest and an unprivileged desktop user. Use X11, a window manager and a test application. The [sample form](../benchmarks/fixture.py) uses Tk, xdotool and xprop.
- Follow the [controller documentation](https://github.com/NVIDIA/NOCA/tree/v0.0.2/controllers) for the [matching release](https://github.com/NVIDIA/NOCA/releases/tag/v0.0.2). Run the computer controller alone. Set `DISPLAY` and provide access to the guest display. Use a distinct controller account when possible.
- Set `COMPUTER_INTERACTION_HOST=127.0.0.1` and `COMPUTER_INTERACTION_PORT=18443` on the controller. Point `NOCA_SERVICE_TLS_CERT_FILE`, `NOCA_SERVICE_TLS_KEY_FILE` and `NOCA_SERVICE_AUTH_TOKEN_FILE` at private controller files. The certificate must be valid for the IP address `127.0.0.1`. Generate a fresh, high-entropy service token.
- The worker needs the public CA certificate and a copy of the token. Keep the TLS private key on the controller. The examples use placeholder paths for the CA and token. Replace those paths before running the commands.
- Install [uv](https://docs.astral.sh/uv/) on the worker machine. Use a vision-capable model in Hermes or configure [auxiliary vision](#text-only-models). Check the active Hermes profile before installing the plugin.

## Windows With WSL 2

Hermes runs natively on Windows. The worker and controller run inside a dedicated WSL 2 distribution. The plugin starts a fixed program through `wsl.exe` using a non-root Linux account named `noca`. It exchanges JSON over standard input and output. The controller token stays inside the distribution.

### Configure the Worker

Use a [separate WSL distribution](https://learn.microsoft.com/en-us/windows/wsl/use-custom-distro). The example name is `HermesNoca`. Disable Windows drive mounts and Windows executable interop in that distribution’s [wsl.conf](https://learn.microsoft.com/en-us/windows/wsl/wsl-config). Apply the change by terminating only that distribution, after saving any work inside it, and starting it again. Confirm Windows drives are absent.

```ini
[automount]
enabled=false
mountFsTab=false

[interop]
enabled=false
appendWindowsPath=false
```

From a **Linux shell in the new distribution**, create the dedicated worker account and install into unused paths. These examples assume uv is on your path and that the separate controller is ready on guest loopback.

```sh
sudo useradd --system --create-home --shell /bin/bash noca
sudo install -d -m 755 /opt/hermes-noca
git clone --depth 1 --branch v0.2.1 https://github.com/mrmaiko/hermes-noca.git
sudo install -m 644 hermes-noca/worker.py /opt/hermes-noca/worker.py
git clone --depth 1 --branch v0.0.2 https://github.com/NVIDIA/NOCA.git
sudo cp -R NOCA/agent /opt/agent
(cd /opt/agent && sudo "$(command -v uv)" sync --frozen --no-dev --python /usr/bin/python3)
sudo -Hu noca /opt/agent/.venv/bin/python -I -c 'from noca_agent import lite'

data=/home/noca/desktop
sudo install -d -o noca -g noca -m 700 "$data"
sudo install -o noca -g noca -m 400 /path/to/controller-ca.pem "$data/cert.pem"
sudo install -o noca -g noca -m 400 /path/to/service-token "$data/token"
echo '{"port":18443}' | sudo -Hu noca tee "$data/config.json" >/dev/null
```

The Windows client expects the exact Linux paths above. On upgrades, update both the Windows plugin and the guest copy of `worker.py`.

### Install the Windows Plugin

In PowerShell on Windows, use the profile your Hermes gateway actually runs. Keep the profile private to your Windows account.

```powershell
git clone --depth 1 --branch v0.2.1 https://github.com/mrmaiko/hermes-noca.git
Set-Location hermes-noca
if (-not $env:HERMES_HOME) { $env:HERMES_HOME = Join-Path $HOME '.hermes' }
$plugin = Join-Path $env:HERMES_HOME 'plugins\hermes-noca'
$data = Join-Path $env:HERMES_HOME 'plugin-data\hermes-noca'
New-Item -ItemType Directory -Force -Path $plugin,$data | Out-Null
Copy-Item -Path plugin.yaml,__init__.py,worker.py -Destination $plugin
'{"wsl_distribution":"HermesNoca"}' | Set-Content -Encoding utf8 (Join-Path $data 'config.json')
hermes plugins enable hermes-noca --no-allow-tool-override
hermes plugins list
```

Change only the distribution name if you chose a different one. Continue to [Verify the Installation](#verify-the-installation).

## macOS

Run the worker in a separate Python environment on the Mac. Forward an unused Mac loopback port to the guest controller using an authenticated tunnel. For example, replace `guest` with your configured SSH host and keep this tunnel running during the session.

```sh
ssh -NT -o ExitOnForwardFailure=yes -L 127.0.0.1:18443:127.0.0.1:18443 guest
```

In a second terminal, install into the intended Hermes profile. Keep the NOCA checkout in place after installation.

```sh
git clone --depth 1 --branch v0.2.1 https://github.com/mrmaiko/hermes-noca.git
git clone --depth 1 --branch v0.0.2 https://github.com/NVIDIA/NOCA.git
(cd NOCA/agent && uv sync --frozen --no-dev --python 3.13)

export HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
data="$HERMES_HOME/plugin-data/hermes-noca"
plugin="$HERMES_HOME/plugins/hermes-noca"
install -d -m 700 "$data" "$plugin"
install -m 600 /path/to/controller-ca.pem "$data/cert.pem"
install -m 600 /path/to/service-token "$data/token"
install -m 600 hermes-noca/plugin.yaml hermes-noca/__init__.py hermes-noca/worker.py "$plugin/"
python3 - "$data" "$PWD/NOCA/agent/.venv/bin/python" <<'PY'
import json, pathlib, sys
path = pathlib.Path(sys.argv[1]) / "config.json"
path.write_text(json.dumps({"python": sys.argv[2], "port": 18443}))
path.chmod(0o600)
PY
hermes plugins enable hermes-noca --no-allow-tool-override
hermes plugins list
```

## Text-Only Models

The default `native` mode returns the screenshot directly to a vision-capable main model. If your main model expects text and you have already configured Hermes’s `auxiliary.vision` service, set `"image_mode": "auxiliary"` in the **host** profile’s `plugin-data/hermes-noca/config.json`. Keep the other keys. A Windows host configuration might look like this.

```json
{
  "wsl_distribution": "HermesNoca",
  "image_mode": "auxiliary"
}
```

On macOS, add the same `image_mode` field alongside `python` and `port`. Finish any existing desktop session and start a new one to pick up the change. This mode uses Hermes’s `vision_analyze_tool` and requires that service to return a text analysis.

**Privacy and cost.** Each returned screenshot goes to your configured vision service, which may be remote or metered. The plugin deletes its temporary host image after analysis. Hermes, the provider and the guest’s Lite store have their own retention policies. The description can be wrong. Check critical outcomes independently.

If analysis fails, the plugin withholds the frame ID and returns a text error. Request a new view or finish. Never repeat the previous action just because the description failed.

## Verify the Installation

Start a new Hermes session after enabling the plugin. If the gateway reports that a restart is required, wait until it is idle. Check the `noca` toolset if you use an explicit platform allowlist. Default platforms are CLI and Telegram. Hermes may expose this tool through tool search.

Ask Hermes to use `noca_desktop`, run `start`, describe the visible window and run `finish` with outcome `succeeded`. Try the [sample export](../README.md#try-it) only after confirming the right guest is visible. If a service is unavailable, verify the controller, certificate, token, X11 permissions and configured port. See [recovery steps](tool.md#recovery).

## Isolation and Retention

- The model sees screenshots. Hermes history and the configured provider may retain them. The worker stores screenshots and the Lite request log under its private `state` directory. Input text can appear in logs. Remove unneeded test data when no session is running.
- Use a fresh guest with no private accounts, shared folders or host clipboard integration. Limit guest network access. WSL distributions share infrastructure. Treat WSL as a convenience for trusted test workloads. Use a separate hardened VM when stronger isolation is required.
- The plugin adds a tool. It leaves existing Hermes permissions unchanged. Restrict the rest of the toolset separately when a session must use only this desktop.
- Optional executable hooks `desktop-up` and `desktop-down` live next to the worker’s `config.json`. The worker runs them with no arguments under its own account and a 75-second timeout each. Use trusted idempotent scripts. Without hooks, you start and stop the controller and guest yourself. Finishing a session alone does not erase the guest or its logs.
- To disable the plugin, finish any session first, then run `hermes plugins disable hermes-noca` in the same profile. Stop the guest and any tunnel separately.
