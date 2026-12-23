"""Synthetic desktop test target with an independent append-only test receipt."""

import os
import subprocess
import tkinter as tk
from pathlib import Path

window = tk.Tk()
window.title("Export Test")
window.geometry("560x300+210+160")
window.resizable(False, False)
receipt = Path.home() / "exports.txt"


def export():
    with receipt.open("a") as out:
        print(ref.get() or "SAMPLE", file=out, flush=True)
    msg.config(text="Exported " + (ref.get() or "SAMPLE"))
    ref.delete(0, tk.END)


tk.Label(window, text="Sample Report", font=("DejaVu Sans", 18)).pack(pady=18)
ref = tk.Entry(window, font=("DejaVu Sans", 14))
ref.pack(pady=6)
ref.focus_set()
tk.Button(window, text="Export Report", font=("DejaVu Sans", 14), command=export).pack(
    ipadx=20, ipady=7, pady=15
)
msg = tk.Label(window, text="Ready", font=("DejaVu Sans", 12))
msg.pack()
window.bind("<Return>", lambda _: export())
# Tk on X11 does not publish the EWMH PID needed to verify keyboard focus.
window.update()
subprocess.run(
    [
        "xprop",
        "-id",
        subprocess.check_output(
            ["xdotool", "search", "--onlyvisible", "--name", "^Export Test$"], text=True
        ).strip(),
        "-f",
        "_NET_WM_PID",
        "32c",
        "-set",
        "_NET_WM_PID",
        str(os.getpid()),
    ],
    check=True,
)
window.mainloop()
