"""Offline child process. Import the optional speech stack only when generating."""

import json
import re
import sys
import textwrap
from pathlib import Path


def parts(text, limit=175):
    """Bound working memory, preserving paragraph breaks for custom pauses."""
    for paragraph in text.splitlines():
        buf = ""
        for line in re.split(r"(?<=[।!?;.])\s+", paragraph.strip()):
            for section in textwrap.wrap(line, width=limit, break_on_hyphens=False):
                if buf and len(buf) + len(section) + 1 > limit:
                    yield buf, False
                    buf = ""
                buf = (buf + " " + section).strip()
        if buf:
            yield buf, True


def run(model_dir, speaker, work):
    import soundfile as sf
    import torch
    from omnivoice import OmniVoice

    torch.set_num_threads(3)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    spec = json.loads((work / "request.json").read_text())
    segments = list(parts(spec["text"]))
    if not segments:
        raise ValueError("Empty voice script.")
    model = OmniVoice.from_pretrained(
        str(model_dir),
        device_map=device,
        dtype=torch.float16 if device == "mps" else torch.float32,
        local_files_only=True,
        load_asr=False,
    ).eval()
    audio, rate = sf.read(speaker / "reference.wav", dtype="float32")
    prompt = model.create_voice_clone_prompt(
        ref_audio=(torch.from_numpy(audio), rate),
        ref_text=(speaker / "words.txt").read_text(),
    )
    hz = model.sampling_rate
    if hz != 24000:
        raise ValueError("Expected the 24 kHz OmniVoice model.")
    with sf.SoundFile(
        work / "output" / "raw.wav",
        mode="w",
        samplerate=hz,
        channels=1,
        subtype="PCM_16",
    ) as output:
        for index, (text, paragraph_end) in enumerate(segments):
            print("progress", index, len(segments), flush=True)
            audio = model.generate(
                text=text,
                language=spec["language"],
                voice_clone_prompt=prompt,
                num_step=32,
                seed=42 + index,
                speed=0.97,
            )[0]
            y = torch.as_tensor(audio).float().cpu().reshape(-1)
            if not y.numel() or not torch.isfinite(y).all() or y.abs().max() < 0.001:
                raise ValueError("The model returned no usable speech.")
            output.write(y.numpy() * float(0.89 / y.abs().max()))
            if index < len(segments) - 1:
                # The final tempo adjustment applies to the inserted silence too.
                ms = spec["pause_ms"] if paragraph_end else 80
                output.write(torch.zeros(round(ms * hz * spec["speed"] / 1000)).numpy())
            del audio, y
            if device == "mps":
                torch.mps.empty_cache()
    print("progress", len(segments), len(segments), flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
