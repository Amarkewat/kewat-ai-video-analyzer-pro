"""Collect only selected, measured media from this project, one frame at a time."""

import io
import json
import re
from zipfile import ZIP_STORED
from PIL import Image

from .core import progress, read, reserve, safe, stamp


def pack_media(p, archive, scenes, table):
    items = []
    seen = set()
    for number, scene in enumerate(scenes, 1):
        lines = {}
        for line in scene.get("typography", []):
            lines.setdefault(line["time"], []).append(line)
        for frame in scene.get("reference_frames", []):
            name = frame["file"]
            if not re.fullmatch(r"[0-9]+\.jpg", name):
                raise ValueError("Invalid reference frame. Run frame extraction again.")
            if name in seen:
                continue
            seen.add(name)
            file = safe(p / "frames", name)
            if not file.is_file():
                raise ValueError("A reference frame is missing. Rerun the frames step.")
            t = int(frame["time"])
            items.append((f"S{number:03}", t, file, lines.get(t, [])))
    audio = p / "audio/speech.wav"
    have_audio = audio.is_file() and not audio.is_symlink()
    reserve(
        sum(f.stat().st_size for _, _, f, _ in items)
        + (audio.stat().st_size if have_audio else 0)
    )
    manifest = [
        [
            "Scene",
            "Time",
            "Frame",
            "Text sample",
            "Recognized text",
            "Left px",
            "Top px",
            "Width px",
            "Height px",
        ]
    ]
    for i, (scene, t, file, lines) in enumerate(items):
        if i % 20 == 0:
            progress("Collecting frames and text samples", i, len(items))
            reserve()
        base = f"{scene}-{t:010}"
        entry = f"Frames/{base}.jpg"
        archive.write(file, entry, compress_type=ZIP_STORED)
        manifest.append([scene, stamp(t), entry, "", "", "", "", "", ""])
        if lines:
            with Image.open(file, formats=["JPEG"]) as image:
                if image.width * image.height > 16000000:
                    raise ValueError("Unexpected reference dimensions.")
                for n, line in enumerate(lines, 1):
                    left, top, w, h = map(int, line["box"])
                    if not (
                        0 <= left < left + w <= image.width
                        and 0 <= top < top + h <= image.height
                    ):
                        continue
                    buf = io.BytesIO()
                    image.crop((left, top, left + w, top + h)).save(buf, "PNG")
                    path = f"Text samples/{base}-{n:03}.png"
                    archive.writestr(path, buf.getvalue(), compress_type=ZIP_STORED)
                    manifest.append(
                        [scene, stamp(t), entry, path, line["text"], left, top, w, h]
                    )
    if have_audio:
        progress("Packaging mixed audio")
        archive.write(audio, "Audio/Mixed_track_16kHz.wav", compress_type=ZIP_STORED)
    archive.writestr("Index.csv", table(manifest))
    archive.writestr(
        "Palettes.json",
        json.dumps(
            {s["scene_id"]: s.get("color_palette", []) for s in scenes},
            ensure_ascii=False,
            indent=2,
        ),
    )
    archive.writestr(
        "Prompts.json",
        json.dumps(
            read(p / "asset-prompts/assets.json", []), ensure_ascii=False, indent=2
        ),
    )
    archive.writestr(
        "Readme.txt",
        "These samples contain source material. Check your rights before sharing. Frames are sampled JPEGs. Text samples are crops of detected text including the visible background. Audio is the analysis mix, including speech, music and effects together. Fonts, editable layers and separate audio stems are unavailable. Prompts describe original replacements.",
    )
