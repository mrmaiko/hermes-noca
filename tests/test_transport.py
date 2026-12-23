import io
import threading
import unittest
from pathlib import Path

from test_desktop import plugin


class TransportTests(unittest.TestCase):
    def test_wsl_command_uses_named_guest_without_shell(self):
        cmd = plugin.wsl_command("HermesNoca", Path("/windows"))
        self.assertEqual(cmd[1:5], ["--distribution", "HermesNoca", "--user", "noca"])
        self.assertIn("--exec", cmd)
        self.assertIn("-I", cmd)
        self.assertEqual(cmd[-2:], ["/opt/hermes-noca/worker.py", "/home/noca/desktop"])
        self.assertNotIn("bash", cmd)

    def test_invalid_distribution_rejected(self):
        for value in ("", None, "--help", "name --root", "../x", "Ubuntu;echo", "a" * 65):
            with self.assertRaises(ValueError):
                plugin.wsl_command(value, Path("/windows"))

    def test_unicode_and_large_screenshot_pipe(self):
        data = '{"data":"' + "a" * 131072 + '","word":"你好"}'
        self.assertEqual(plugin.read_response(io.StringIO(data + "\n"), 1)["word"], "你好")

    def test_timeout_never_replays_request(self):
        done = threading.Event()

        class Stall:
            def readline(self):
                done.wait(1)
                return "{}"

        try:
            with self.assertRaises(TimeoutError):
                plugin.read_response(Stall(), 0.02)
        finally:
            done.set()

    def test_pipe_eof_and_garbage_fail_closed(self):
        for value in ("", "bad", "[]"):
            with self.assertRaises((EOFError, ValueError)):
                plugin.read_response(io.StringIO(value), 1)


class TextVisionTests(unittest.TestCase):
    def setUp(self):
        self.frame = dict(
            ok=True,
            state_id="frame-3",
            width=500,
            height=200,
            screenshot="aW1hZ2U=",
            dispatched="click",
        )

    def test_auxiliary_returns_text_and_frame_without_image(self):
        result = plugin.render(self.frame, describe=lambda encoded: "Exported EXAMPLE")
        self.assertIn("Exported EXAMPLE", result)
        self.assertIn("frame-3", result)
        self.assertNotIn("aW1hZ2U=", result)

    def test_failure_hides_secrets_and_invalidates_frame_for_model(self):
        def failed(encoded):
            raise RuntimeError("private information")

        result = plugin.render(self.frame, describe=failed)
        self.assertIn("view", result)
        self.assertNotIn("frame-3", result)
        self.assertNotIn("private", result)
        self.assertNotIn("aW1hZ2U=", result)
        self.assertIn("click", result)

    def test_cleanup_on_vision_error(self):
        import tempfile

        with tempfile.TemporaryDirectory() as d:

            def analyze(path):
                self.assertEqual(Path(path).read_bytes(), b"image")
                raise TimeoutError

            with self.assertRaises(TimeoutError):
                plugin.describe_frame(Path(d), "aW1hZ2U=", analyze)
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_only_explicit_opt_in(self):
        self.assertEqual(plugin.image_mode({}), "native")
        self.assertEqual(plugin.image_mode({"image_mode": "auxiliary"}), "auxiliary")
        with self.assertRaises(ValueError):
            plugin.image_mode({"image_mode": "unknown"})
