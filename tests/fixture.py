"""Deterministic test signals, never displayed as analysis results."""

import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def fixture(path, duration=11, speech=True):
    path = Path(path).absolute()
    with tempfile.TemporaryDirectory() as folder:
        d = Path(folder)
        for i, (color, fg, txt) in enumerate(
            [("#051533", "white", "FIRST STEP"), ("#eaad55", "#181125", "NEXT STEP")]
        ):
            img = Image.new("RGB", (640, 360), color)
            f = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 48)
            ImageDraw.Draw(img).text((100, 145), txt, font=f, fill=fg)
            img.save(d / f"{i}.png")
        wave = Path("/opt/homebrew/share/whisper.cpp/jfk.wav")
        audio = (
            ["-i", str(wave)]
            if speech and wave.exists()
            else ["-f", "lavfi", "-i", "sine=frequency=330:sample_rate=16000"]
        )
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-loop",
                "1",
                "-framerate",
                "10",
                "-t",
                str(duration / 2),
                "-i",
                str(d / "0.png"),
                "-loop",
                "1",
                "-framerate",
                "10",
                "-t",
                str(duration / 2),
                "-i",
                str(d / "1.png"),
                *audio,
                "-filter_complex",
                "[0:v][1:v]concat=n=2:v=1:a=0[out]",
                "-map",
                "[out]",
                "-map",
                "2:a",
                "-t",
                str(duration),
                "-pix_fmt",
                "yuv420p",
                "-c:v",
                "libx264",
                "-threads",
                "2",
                "-c:a",
                "aac",
                str(path),
            ],
            check=True,
        )


if __name__ == "__main__":
    fixture(sys.argv[1])
