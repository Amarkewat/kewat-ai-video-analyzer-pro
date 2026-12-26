"""Opt-in local checks using an isolated project and installed weights only."""

import json
import os
import tempfile
import threading
import time
from pathlib import Path

import psutil
from fixture import fixture


def verify():
    from backend.core import DATA, Options, Brief, init, project, register, read
    from backend.analysis import run_analysis, get
    from backend.worker import dispatch
    from backend.production import blueprint

    init()
    media = DATA / "controlled.mp4"
    fixture(media, speech=False)
    pid = register(media, media.name)["id"]
    p = project(pid)
    options = Options(
        mode="Custom",
        modules=["ocr", "color", "vision", "script", "assets"],
        sampling="2",
    )
    errors = run_analysis(p, options)
    assert not errors, errors
    entries = get(p, "vision")
    assert len(entries) == 2
    for key, item in entries.items():
        print("Scene", key, item["description"]["composition"], flush=True)
    dispatch(
        dict(
            project=pid,
            kind="assistant",
            args=json.dumps(
                dict(
                    options=options.model_dump(),
                    at=0,
                    question="What exact title appears at 00:06? Give its scene ID and text only.",
                )
            ),
        )
    )
    answer = read(p / "metadata/chat.json")[-1]["answer"]
    print("Answer", answer, flush=True)
    plan = blueprint(
        p,
        Brief(
            topic="How to label a notebook",
            duration=12,
            language="Hindi",
            generate_narration=True,
            options=options,
        ),
    )
    draft = plan["original_voiceover"]
    print("Hindi draft", draft, flush=True)
    assert any("ऀ" <= c <= "ॿ" for c in draft)
    assert "NEXT STEP" in answer.upper()


if __name__ == "__main__":
    samples = []
    done = threading.Event()

    def monitor():
        while not done.wait(0.25):
            for child in psutil.Process().children(recursive=True):
                try:
                    if child.name() == "llama-server":
                        samples.append(child.memory_info().rss)
                except psutil.Error:
                    pass

    threading.Thread(target=monitor, daemon=True).start()
    start = time.monotonic()
    try:
        with tempfile.TemporaryDirectory() as root:
            os.environ["KEWAT_DATA"] = str(Path(root).resolve())
            verify()
    finally:
        done.set()
        print(
            "Seconds",
            round(time.monotonic() - start, 1),
            "max observed llama-server RSS MiB",
            round(max(samples, default=0) / 1024**2),
        )
