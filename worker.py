"""Run in NOCA's dedicated Python environment. The only transport is stdio."""

import asyncio
import json
import os
import secrets
import select
import subprocess
import sys
from pathlib import Path

KEYS = ("enter", "tab", "escape", "backspace", "up", "down", "left", "right")
FIELDS = {
    "click": {"x", "y"},
    "type": {"text"},
    "key": {"key"},
    "scroll": {"x", "y", "direction", "amount"},
}
IDLE_SECONDS = 600


def error(reason):
    return {"ok": False, "error": reason}


def endpoint(port):
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("invalid port")
    return f"https://127.0.0.1:{port}"


def mutation(args, width, height):
    action = args["action"]
    if action not in FIELDS or set(args) != FIELDS[action] | {"action", "session_id", "state_id"}:
        raise ValueError
    payload = {"state_id": args["state_id"]}
    if action in ("click", "scroll"):
        x, y = args["x"], args["y"]
        if type(x) is not int or type(y) is not int or not (0 <= x < width and 0 <= y < height):
            raise ValueError
        payload["target"] = {"point": {"space": "capture_px", "x": x, "y": y}}
        if action == "scroll":
            amount = args["amount"]
            if (
                args["direction"] not in ("up", "down")
                or type(amount) is not int
                or not 1 <= amount <= 5
            ):
                raise ValueError
            payload.update(amount=amount, direction=args["direction"])
        return "/mouse/" + action, payload
    payload["target"] = {"focused": True}
    if action == "type":
        text = args["text"]
        if not isinstance(text, str) or not 1 <= len(text) <= 256 or not text.isprintable():
            raise ValueError
        return "/keyboard/type", dict(payload, text=text)
    if args["key"] not in KEYS:
        raise ValueError
    return "/keyboard/keyPress", dict(payload, key=args["key"])


def dispatched(response):
    body = response.get("body")
    if (
        response.get("status_code") != 200
        or not isinstance(body, dict)
        or body.get("ok") is not True
    ):
        return False
    data = body.get("data", {})
    results = data.get("results", [])
    return (
        not data.get("replayed_result")
        and len(results) == 1
        and results[0].get("dispatched") is True
        and results[0].get("admitted") is True
    )


class Desktop:
    def __init__(self, api, session_id):
        self.api = api
        self.session = session_id
        self.state = None
        self.outcome = None

    async def view(self):
        self.state = None
        data = await self.api.view()
        if data["session_id"] != self.session or not data["state_id"] or not data["screenshot"]:
            raise ValueError
        frame = {k: data[k] for k in ("session_id", "state_id", "width", "height", "screenshot")}
        self.width, self.height = frame["width"], frame["height"]
        self.state = frame["state_id"]
        return dict(frame, ok=True)

    async def run(self, args):
        if args.get("session_id") != self.session:
            return error("Session mismatch. Only the owner may continue this desktop.")
        action = args.get("action")
        if action == "finish" and set(args) == {"action", "session_id", "outcome"}:
            if args["outcome"] in ("succeeded", "failed", "interrupted"):
                self.outcome = args["outcome"]
                return {"ok": True, "outcome": self.outcome}
        if action == "view" and set(args) == {"action", "session_id"}:
            try:
                return await self.view()
            except Exception:
                return error("Capture failed. Inspect the controller or finish the session.")
        if not self.state or args.get("state_id") != self.state:
            return error("Missing or stale state. Use view before acting.")
        try:
            path, body = mutation(args, self.width, self.height)
        except (KeyError, ValueError, TypeError):
            return error("Invalid action or parameters for this screenshot.")
        # A failed response can still mean that an event was delivered.
        self.state = None
        try:
            reply = await self.api.request(path, body)
            results = reply.get("body", {}).get("data", {}).get("results", [])
            if len(results) == 1 and results[0].get("dispatched") is False:
                item = results[0]
                if (
                    item.get("execution", {}).get("native_call_started") is False
                    and item.get("error", {}).get("code") == "visual_focus_precondition_failed"
                ):
                    return error(
                        "Input refused. Use view, confirm field focus and the target window."
                    )
            if dispatched(reply):
                return dict(await self.view(), dispatched=action)
        except Exception:
            pass
        return error(
            "Action outcome uncertain. Use view and verify before any further action. Do not replay."
        )


class Handles:
    """Keep long NOCA identifiers out of the model's copy-and-paste loop."""

    def __init__(self, desktop):
        self.desktop = desktop
        self.session = secrets.token_hex(6)
        self.frame = 0

    def expose(self, result):
        if "screenshot" not in result:
            return result
        self.frame += 1
        return dict(result, session_id=self.session, state_id=f"{self.session[:6]}-{self.frame}")

    async def start(self):
        return self.expose(await self.desktop.view())

    async def run(self, args):
        if args.get("session_id") != self.session:
            return error("Session mismatch. Copy session_id from the start result.")
        request = dict(args, session_id=self.desktop.session)
        if "state_id" in args:
            if args["state_id"] != f"{self.session[:6]}-{self.frame}" or not self.desktop.state:
                return error("Stale screenshot. Use view and the newest state_id.")
            request["state_id"] = self.desktop.state
        return self.expose(await self.desktop.run(request))


class Lite:
    def __init__(self, root, port):
        from noca_agent import lite
        from noca_agent.config import ServiceSettings, Settings

        self.lite = lite
        self.settings = Settings(
            state_dir=root / "state",
            services=ServiceSettings(
                computer_use_url=endpoint(port),
                ca_file=root / "cert.pem",
                auth_token=(root / "token").read_text().strip(),
            ),
        )
        self.store = lite.LiteStore(self.settings.state_dir)

    async def view(self):
        return await self.lite.view(self.settings, self.store)

    async def request(self, path, body):
        return await self.lite.request(
            self.settings,
            self.store,
            service="computer",
            method="POST",
            path=path,
            params=[],
            body=body,
            timeout=10,
        )


def lifecycle(root, name):
    hook = root / name
    if hook.exists():
        subprocess.run(
            [str(hook)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=75,
            check=True,
        )


def emit(value):
    print(json.dumps(value, separators=(",", ":")), flush=True)


async def serve(root):
    import fcntl

    info = root.stat()
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError("Worker directory must be private to its owner.")
    # Serialize multiple Hermes processes sharing this dedicated Lite store.
    with (root / "desktop.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            emit(error("Another session owns the desktop."))
            return
        if json.loads(sys.stdin.readline()) != {"action": "start"}:
            emit(error("Start a session first."))
            return
        api = Lite(root, json.loads((root / "config.json").read_text())["port"])
        # The lock excludes other plugin workers. Recover only this private store.
        session = api.store.start(None, force=True)["session_id"]
        desktop = Desktop(api, session)
        handles = Handles(desktop)
        try:
            lifecycle(root, "desktop-up")
            emit(await asyncio.wait_for(handles.start(), 20))
            while select.select([sys.stdin], [], [], IDLE_SECONDS)[0]:
                line = sys.stdin.readline()
                if not line:
                    break
                result = await asyncio.wait_for(handles.run(json.loads(line)), 25)
                if desktop.outcome:
                    break
                emit(result)
        finally:
            try:
                api.store.terminate(desktop.outcome or "interrupted")
            finally:
                lifecycle(root, "desktop-down")
        if desktop.outcome:
            emit(result)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        asyncio.run(serve(Path(sys.argv[1])))
    except Exception:
        emit(error("NOCA worker stopped. Check local setup and desktop status before restarting."))
