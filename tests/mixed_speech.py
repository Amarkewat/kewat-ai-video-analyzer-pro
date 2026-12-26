"""Optional five-minute controlled stress test using only installed macOS voices."""

import os, sys, tempfile, time, subprocess, shutil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as folder:
    os.environ["KEWAT_DATA"] = folder
    from backend.core import init, register, project, run, Options, DATA
    from backend.analysis import run_analysis, get

    init()
    for voice, body in [
        (
            "Lekha",
            "नमस्कार। आज हम वीडियो में रंग और आवाज के बारे में सीखेंगे। पहला उदाहरण देखिए। स्क्रीन पर सफेद रंग का शीर्षक है।",
        ),
        (
            "Samantha",
            "Notice the title in the center of the screen. The next section explains how the background color changes. Check the position of each letter.",
        ),
    ]:
        run(["say", "-v", voice, "-o", DATA / (voice + ".aiff"), body])
    run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            DATA / "Lekha.aiff",
            "-i",
            DATA / "Samantha.aiff",
            "-filter_complex",
            "[0:a][1:a]concat=n=2:v=0:a=1,apad=pad_dur=1",
            "-ar",
            "16000",
            "-ac",
            "1",
            DATA / "cycle.wav",
        ]
    )
    run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-stream_loop",
            "-1",
            "-i",
            DATA / "cycle.wav",
            "-t",
            "300",
            DATA / "five.wav",
        ]
    )
    p = project(register(DATA / "five.wav", "five.wav")["id"])
    start = time.monotonic()
    errors = run_analysis(
        p, Options(mode="Custom", modules=["transcription"], model="small")
    )
    out = get(p, "transcription", [])
    print(
        "Seconds",
        round(time.monotonic() - start, 2),
        "Errors",
        errors,
        "Segments",
        len(out),
        "Detected",
        sorted({x["language"] for x in out}),
    )
    print("First three segments", [(i["start"], i["end"], i["text"]) for i in out[:3]])
    if out:
        print("Last speech timestamp", out[-1]["end"])
    if errors or not out:
        sys.exit(1)
