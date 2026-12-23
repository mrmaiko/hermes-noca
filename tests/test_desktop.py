import asyncio
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import worker

spec = importlib.util.spec_from_file_location("plugin", Path(__file__).parents[1] / "__init__.py")
plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin)


class FakeLite:
    def __init__(self):
        self.calls = []
        self.number = 0
        self.reply = {
            "status_code": 200,
            "body": {"ok": True, "data": {"results": [{"admitted": True, "dispatched": True}]}},
        }

    async def view(self):
        self.number += 1
        return dict(
            session_id="session",
            state_id=f"s{self.number}",
            width=500,
            height=200,
            screenshot="aW1hZ2U=",
            path="/private/example",
            secret="private",
        )

    async def request(self, path, body):
        self.calls.append((path, body))
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeLite()
        self.desktop = worker.Desktop(self.api, "session")
        self.frame = self.run_action("view")

    def run_action(self, action, **kw):
        return asyncio.run(self.desktop.run(dict(action=action, session_id="session") | kw))

    def test_multimodal_and_no_file_or_secret(self):
        output = plugin.render(self.frame)
        self.assertTrue(output["_multimodal"])
        self.assertIn("state_id", output["text_summary"])
        self.assertNotIn("private", json.dumps(output))
        self.assertEqual(output["content"][1]["image_url"]["url"], "data:image/png;base64,aW1hZ2U=")

    def test_one_click_and_new_observation(self):
        result = self.run_action("click", state_id="s1", x=499, y=0)
        self.assertEqual(result["state_id"], "s2")
        self.assertEqual(
            self.api.calls,
            [
                (
                    "/mouse/click",
                    {
                        "state_id": "s1",
                        "target": {"point": {"space": "capture_px", "x": 499, "y": 0}},
                    },
                )
            ],
        )
        self.assertFalse(self.run_action("click", state_id="s1", x=0, y=0)["ok"])
        self.assertEqual(len(self.api.calls), 1)

    def test_session_is_exclusive(self):
        for action in ("view", "finish", "click"):
            self.assertFalse(self.run_action(action, session_id="wrong")["ok"])
        self.assertFalse(self.run_action("start")["ok"])
        self.assertEqual(self.api.calls, [])

    def test_disallow_other_services_targets_and_invalid_values(self):
        for x in (-1, 500, True, 1.5, "100"):
            self.assertFalse(self.run_action("click", state_id="s1", x=x, y=2)["ok"])
        for action, args in [
            ("terminal", {}),
            ("click", {"x": 1, "y": 1, "url": "https://example.org"}),
            ("type", {"text": "a\nb"}),
            ("type", {"text": "x" * 257}),
            ("key", {"key": "alt+f2"}),
            ("scroll", {"x": 1, "y": 1, "direction": "down", "amount": 100}),
        ]:
            self.assertFalse(self.run_action(action, state_id="s1", **args)["ok"])
        self.assertEqual(self.api.calls, [])

    def test_focused_input_and_scroll(self):
        self.run_action("type", state_id="s1", text="sample")
        self.run_action("key", state_id="s2", key="enter")
        self.run_action("scroll", state_id="s3", x=45, y=92, direction="down", amount=2)
        self.assertEqual(
            [c[0] for c in self.api.calls],
            ["/keyboard/type", "/keyboard/keyPress", "/mouse/scroll"],
        )
        self.assertEqual(self.api.calls[0][1]["target"], {"focused": True})

    def test_timeout_and_nested_errors_never_replayed(self):
        for reply in [
            TimeoutError("private"),
            {"status_code": 403, "body": {"ok": True}},
            {"status_code": 200, "body": {"ok": False, "error": "private"}},
            {
                "status_code": 200,
                "body": {"ok": True, "data": {"results": [{"dispatched": False}]}},
            },
        ]:
            self.api.reply = reply
            state = self.run_action("view")["state_id"]
            before = len(self.api.calls)
            for _ in range(2):
                result = self.run_action("click", state_id=state, x=1, y=2)
                self.assertFalse(result["ok"])
                self.assertNotIn("private", str(result))
            self.assertEqual(len(self.api.calls), before + 1)

    def test_bad_setup_rejected(self):
        for x in ["443", 0, 65536, True, "https://example.org"]:
            with self.assertRaises(ValueError):
                worker.endpoint(x)
        self.assertEqual(worker.endpoint(8000), "https://127.0.0.1:8000")

    def test_hermes_registration(self):
        class Context:
            def register_tool(self, **kwargs):
                self.tool = kwargs

        ctx = Context()
        home = SimpleNamespace(get_hermes_home=Path.home)
        with patch.dict(sys.modules, {"hermes_constants": home}):
            plugin.register(ctx)
        self.assertEqual(ctx.tool["name"], "noca_desktop")
        self.assertEqual(ctx.tool["schema"]["name"], "noca_desktop")
        self.assertTrue(callable(ctx.tool["handler"]))
