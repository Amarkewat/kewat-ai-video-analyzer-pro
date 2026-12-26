"""Controlled long-file workload, separately from full speech/vision benchmarks."""

import os
import resource
import sys
import tempfile
import time
from pathlib import Path

from fixture import fixture

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as d:
    os.environ["KEWAT_DATA"] = d
    from backend.analysis import get, run_analysis
    from backend.core import DATA, Options, init, project, register

    init()
    for minutes in (5, 15, 30):
        fixture(DATA / "reference.mp4", minutes * 60, False)
        p = project(register(DATA / "reference.mp4", "signal.mp4")["id"])
        started = time.monotonic()
        errors = run_analysis(
            p,
            Options(
                mode="Custom",
                modules=[
                    "ocr",
                    "color",
                    "motion",
                    "sound",
                    "script",
                    "assets",
                    "blueprint",
                ],
                sampling="5",
            ),
        )
        print(
            dict(
                minutes=minutes,
                wall=round(time.monotonic() - started, 2),
                peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                frames=len(get(p, "frames", [])),
                cuts=get(p, "scenes"),
                errors=errors,
            ),
            flush=True,
        )
        if errors or get(p, "scenes") != [0, minutes * 30000, minutes * 60000]:
            raise SystemExit("Controlled test failed for a known two-scene clip.")
