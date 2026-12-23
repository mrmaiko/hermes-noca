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
