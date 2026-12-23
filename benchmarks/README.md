# Desktop Export Benchmark

This is a comparison of two configured input and screenshot paths. It measures a small foreground task with known coordinates. It cannot estimate a model’s planning time, accuracy on unfamiliar interfaces or speed on a host desktop.

| Host | Guest | Hermes | NOCA Lite Median | Hermes CUA Median | Exact Receipts |
| --- | --- | --- | ---: | ---: | ---: |
| Windows x64 | Ubuntu 24.04 x86-64 in WSL 2 | 1.0.0 | 1.141 s | 3.079 s | 20/20 |
| macOS ARM64 | Ubuntu 24.04 ARM64 in Lima | 1.0.4 | 0.198 s | 3.146 s | 20/20 |

Each host used plugin 0.2.0, NVIDIA NOCA v0.0.2 and cua-driver 0.73.7. [Raw trial data](results.csv) records milliseconds in execution order within each host. Each median averages the fifth and sixth sorted durations. The two machines have different hardware. Compare drivers within a row.

## What We Timed

1. Start the guest application and both drivers. Exclude this setup from the timer.
2. Read the existing export records independently. Choose a new synthetic ID.
3. Start a monotonic timer. Capture the form, type the ID, capture the updated form, click **Export Report** once and capture the result. Stop the timer. The harness also writes screenshot evidence during this interval.
4. Check that the file contains exactly the previous records followed by one new line equal to the supplied ID. Count a missing, mismatched or duplicate line as a failure.
5. Alternate which driver runs first over ten pairs per host. Keep the guest running. Shut it down after the final receipt check.

The NOCA path dispatched through the Hermes plugin registry. NOCA captured the full 1024 × 768 desktop and clicked at (490, 332). Its worker ran inside WSL on Windows and used a loopback SSH tunnel from macOS. The baseline called Hermes’s CUA backend directly, capturing the 560 × 300 application window and clicking at (280, 152) in window coordinates with foreground delivery. The Linux driver ran over stdio through WSL or SSH. The CUA cursor overlay was visible in the Windows guest. Receipt checks were independent of screen visibility.

In one separate Windows cold-start check, the first frame took 7.84 seconds. A separate local vision-model trial on macOS needed four pointer attempts to hit the button. Neither observation is part of the scripted timing sample.

## Run the Fixture

Use an isolated Linux X11 desktop with Python 3, Tk, DejaVu fonts, Openbox, `xprop` and `xdotool`. Launch `python3 benchmarks/fixture.py` as the desktop user. The form appends test IDs to `~/exports.txt` when you press Enter or click the button. It performs no network operation. Use an empty test home and check the location and size of the window before using coordinates. Only run one copy.

The fixture and raw measurements are included. Guest provisioning, the CUA transport adapter and independent file access depend on your environment.
