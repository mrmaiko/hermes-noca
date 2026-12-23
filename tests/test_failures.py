import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

from test_desktop import plugin, worker


class FailureTests(unittest.IsolatedAsyncioTestCase):
    async def test_focus_refusal_is_actionable_without_disclosing_controller_messages(self):
        api = AsyncMock()
        api.view.return_value = dict(
            session_id="owner", state_id="prior", width=80, height=60, screenshot="xx"
        )
        api.request.return_value = {
            "status_code": 200,
            "body": {
                "ok": True,
                "data": {
                    "results": [
                        {
                            "admitted": True,
                            "dispatched": False,
                            "execution": {"status": "refused", "native_call_started": False},
                            "error": {
                                "code": "visual_focus_precondition_failed",
                                "message": "private controller data",
                            },
                        }
                    ]
                },
            },
        }
        desktop = worker.Desktop(api, "owner")
        await desktop.view()
        result = await desktop.run(
            dict(session_id="owner", action="type", text="a", state_id="prior")
        )
        self.assertFalse(result["ok"])
        self.assertIn("focus", result["error"])
        self.assertNotIn("private", str(result))
        self.assertIsNone(desktop.state)

    async def test_no_spawn_when_user_supplies_executable(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = plugin.Client(Path(tmp))
            self.assertFalse(json.loads(client(dict(action="start", python="/bin/false")))["ok"])
            self.assertIsNone(client.process)

    @unittest.skipIf(os.name == "nt", "POSIX host check")
    async def test_private_root_permissions_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            root.chmod(0o755)
            with self.assertRaises(PermissionError):
                plugin.Client(root).spawn()

    @unittest.skipIf(os.name == "nt", "POSIX host check")
    async def test_absolute_python_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config.json").write_text('{"python":"python3"}')
            with self.assertRaises(ValueError):
                plugin.Client(root).spawn()

    async def test_previous_transaction_not_accepted(self):
        item = {"dispatched": True, "admitted": True}
        data = {"results": [item], "replayed_result": True}
        self.assertFalse(
            worker.dispatched({"status_code": 200, "body": {"ok": True, "data": data}})
        )

    async def test_short_handles_keep_native_state_private(self):
        api = AsyncMock()
        api.view.return_value = dict(
            session_id="internal", state_id="native", width=80, height=60, screenshot="xx"
        )
        api.request.return_value = {
            "status_code": 200,
            "body": {"ok": True, "data": {"results": [{"dispatched": True, "admitted": True}]}},
        }
        handles = worker.Handles(worker.Desktop(api, "internal"))
        frame = await handles.start()
        self.assertNotIn("internal", str(frame))
        self.assertNotIn("native", str(frame))
        self.assertLessEqual(len(frame["session_id"]), 12)
        args = dict(
            session_id=frame["session_id"], action="type", text="a", state_id=frame["state_id"]
        )
        self.assertFalse((await handles.run(args | {"session_id": "other"}))["ok"])
        result = await handles.run(args)
        self.assertTrue(result["ok"])
        self.assertNotEqual(frame["state_id"], result["state_id"])
        self.assertFalse((await handles.run(args))["ok"])
        self.assertEqual(api.request.await_count, 1)
        self.assertEqual(api.request.await_args.args[1]["state_id"], "native")

    async def test_hermes_owns_session_without_model_supplied_session_ids(self):
        self.assertNotIn("session_id", plugin.SCHEMA["parameters"]["properties"])
        client = plugin.Client(Path("/unused"))
        self.assertFalse(json.loads(client({"action": "start"}))["ok"])
        client.owner = "owner"
        self.assertFalse(json.loads(client({"action": "view"}, session_id="someone"))["ok"])
        args = {"action": "finish", "outcome": "succeeded", "session_id": "owner"}
        self.assertFalse(json.loads(client(args, session_id="owner"))["ok"])
