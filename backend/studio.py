"""Private, project-independent speaker references and generated narration."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import wave
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .core import DATA, enqueue, ff, probe, progress, query, read, reserve, uid, write

STORE = DATA / "voice-studio"
LOCK = threading.Lock()
ACTIVE = "status IN ('queued','running','cancelling')"
MAX_UPLOAD = 32 * 1024**2
KEY = r"^[0-9a-f]{32}$"


class Narration(BaseModel):
    profile: str = Field(pattern=KEY)
    text: str = Field(min_length=1, max_length=40000)
    language: Literal["hi", "en", "mr"] = "hi"
    speed: float = Field(default=1, ge=0.75, le=1.25)
    pitch: int = Field(default=0, ge=-3, le=3)
    pause_ms: int = Field(default=350, ge=0, le=2000)

    @field_validator("text")
    @classmethod
    def readable(cls, value):
        if not any(c.isalnum() for c in value):
            raise ValueError("Enter a script with words to read.")
        return value.strip()


def runtime():
    """Only explicit configuration or locally installed runtimes. Never download."""
    home = Path.home()
    app_support = home / "Library/Application Support"
    py = os.getenv("KEWAT_VOICE_PYTHON")
    candidates = (
        [Path(py).expanduser()]
        if py
        else [
            app_support / name / "runtime/project/.venv/bin/python"
            for name in ("VoiceStudio Pro", "VoiceStudio")
        ]
    )
    interpreter = next(
        (
            x
            for x in candidates
            if x.is_absolute() and x.is_file() and os.access(x, os.X_OK)
        ),
        None,
    )
    model = os.getenv("KEWAT_OMNIVOICE_MODEL")
    snapshots = home / ".cache/huggingface/hub/models--k2-fsa--OmniVoice/snapshots"
    roots = (
        [Path(model).expanduser()]
        if model
        else sorted(snapshots.glob("*"), reverse=True)
    )
    files = (
        "model.safetensors",
        "config.json",
        "tokenizer.json",
        "audio_tokenizer/config.json",
        "audio_tokenizer/model.safetensors",
        "audio_tokenizer/preprocessor_config.json",
    )
    checkpoint = next(
        (x for x in roots if x.is_absolute() and all((x / f).is_file() for f in files)),
        None,
    )
    return interpreter, checkpoint


def folder(group, key):
    if group not in ("profiles", "takes", "pending") or not re.fullmatch(KEY, key):
        raise ValueError("Invalid voice item.")
    parent = STORE / group
    dest = parent / key
    if STORE.is_symlink() or parent.is_symlink() or dest.is_symlink():
        raise ValueError("Unexpected voice library location.")
    return dest


def ensure(group):
    folder(group, "0" * 32)
    STORE.mkdir(mode=0o700, exist_ok=True)
    (STORE / group).mkdir(mode=0o700, exist_ok=True)


def entries(group):
    for p in (STORE / group).glob("*/info.json"):
        if not re.fullmatch(KEY, p.parent.name) or p.is_symlink():
            continue
        info = read(folder(group, p.parent.name) / "info.json")
        if info:
            yield info


def library():
    python, model = runtime()
    with LOCK:
        return {
            "runtime": bool(python),
            "model": bool(model),
            "profiles": sorted(entries("profiles"), key=lambda x: -x["created"]),
            "takes": sorted(entries("takes"), key=lambda x: -x["created"]),
        }


def store_profile(stream, name, transcript, start, length, consent):
    name = name.strip()
    transcript = transcript.strip()
    if not consent:
        raise ValueError("Confirm you have permission to use this voice.")
    if (
        not 1 <= len(name) <= 50
        or not 1 <= len(transcript) <= 1200
        or not any(c.isalnum() for c in transcript)
    ):
        raise ValueError(
            "Enter the voice name and the words spoken in the selected clip."
        )
    if not (0 <= start <= 3600 and 3 <= length <= 20):
        raise ValueError("Choose a 3–20 second voice sample.")
    ensure("profiles")
    key = uid()
    with tempfile.TemporaryDirectory(dir=STORE) as tmp:
        source = Path(tmp) / "upload"
        with source.open("wb") as f:
            while data := stream.read(1024**2):
                if f.tell() + len(data) > MAX_UPLOAD:
                    raise ValueError("Choose a recording up to 32 MB.")
                f.write(data)
        info = probe(source)
        if not info["audio"] or (start + length) * 1000 > info["duration_ms"] + 100:
            raise ValueError("Choose a range inside the recording.")
        final = Path(tmp) / "profile"
        final.mkdir(mode=0o700)
        clip = final / "reference.wav"
        ff(
            "-format_whitelist",
            "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,wav,mp3",
            "-ss",
            str(start),
            "-i",
            source,
            "-t",
            str(length),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "24000",
            "-map_metadata",
            "-1",
            "-af",
            f"aresample=24000,volume=-5dB,afade=t=in:d=0.012,afade=t=out:st={length - 0.026}:d=0.025",
            "-c:a",
            "pcm_s16le",
            clip,
            timeout=40,
        )
        import numpy as np

        with wave.open(str(clip), "rb") as audio:
            seconds = audio.getnframes() / audio.getframerate()
            samples = np.frombuffer(
                audio.readframes(audio.getnframes()), dtype="<i2"
            ).astype(float)
        if not 2.99 <= seconds <= 20.0 or np.sqrt(np.mean(samples**2)) < 20:
            raise ValueError(
                "Sample too short or quiet. Choose a section with clear speech."
            )
        record = {"id": key, "name": name, "duration": seconds, "created": time.time()}
        write(final / "info.json", record)
        (final / "words.txt").write_text(transcript)
        with LOCK:
            final.rename(folder("profiles", key))
    return record


def media(group, key, name):
    if name not in {
        "profiles": {"reference.wav"},
        "takes": {"voice.wav", "voice.mp3"},
    }.get(group, set()):
        raise ValueError("Invalid audio file.")
    file = folder(group, key) / name
    if not file.is_file() or file.is_symlink():
        raise ValueError("Audio no longer available.")
    return file


def remove(group, key):
    if group not in ("profiles", "takes"):
        raise ValueError("Invalid voice item.")
    with LOCK:
        target = folder(group, key)
        if not (target / "info.json").is_file():
            raise ValueError("Voice item not found.")
        if group == "profiles" and query(
            f"SELECT id FROM jobs WHERE kind='voiceover' AND {ACTIVE} AND json_extract(args,'$.profile')=?",
            (key,),
        ):
            raise ValueError("Wait for this voiceover or cancel it first.")
        shutil.rmtree(target)
    return {}


def cleanup(args):
    shutil.rmtree(folder("pending", args["request"]), ignore_errors=True)


def clean_interrupted():
    live = {
        json.loads(j["args"])["request"]
        for j in query(f"SELECT args FROM jobs WHERE kind='voiceover' AND {ACTIVE}")
    }
    for p in (STORE / "pending").glob("*"):
        if re.fullmatch(KEY, p.name) and p.name not in live:
            cleanup({"request": p.name})


def submit(spec):
    if not all(runtime()):
        raise ValueError("The local OmniVoice model or runtime is unavailable.")
    reserve(256 * 1024**2)
    with LOCK:
        media("profiles", spec.profile, "reference.wav")
        ensure("pending")
        # Keep the script out of job history, process arguments and project exports.
        args = {"request": uid(), "profile": spec.profile}
        try:
            write(
                folder("pending", args["request"]) / "request.json", spec.model_dump()
            )
            return enqueue("", "voiceover", args)
        except Exception:
            cleanup(args)
            raise


def finish_take(dest, spec, name):
    ensure("takes")
    key = uid()
    factor = 2 ** (spec.pitch / 12)
    rate = round(24000 * factor)
    fx = f"asetrate={rate},aresample=24000,atempo={spec.speed / factor:.6f},alimiter=limit=0.93:level=false:latency=1"
    wav = dest / "voice.wav"
    tags = ("-metadata", "comment=AI-generated voiceover · Kewat AI")
    ff("-i", dest / "raw.wav", "-af", fx, *tags, "-c:a", "pcm_s16le", wav)
    ff("-i", wav, *tags, "-codec:a", "libmp3lame", "-b:a", "128k", dest / "voice.mp3")
    (dest / "raw.wav").unlink()
    info = dict(
        id=key,
        name=name,
        created=time.time(),
        duration=probe(wav)["duration_ms"] / 1000,
        **spec.model_dump(exclude={"profile"}),
    )
    write(dest / "info.json", info)
    dest.rename(folder("takes", key))
    return key


def render(args):
    python, model = runtime()
    if not python or not model:
        raise ValueError("The local OmniVoice model or runtime is unavailable.")
    work = folder("pending", args["request"])
    spec = Narration.model_validate(read(work / "request.json"))
    speaker = folder("profiles", spec.profile)
    dest = work / "output"
    dest.mkdir(mode=0o700)
    progress("Loading OmniVoice")
    env = dict(
        os.environ,
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
        TOKENIZERS_PARALLELISM="false",
        HF_HUB_DISABLE_PROGRESS_BARS="1",
        PYTORCH_ENABLE_MPS_FALLBACK="1",
    )
    cmd = [
        python,
        "-I",
        "-B",
        "-u",
        Path(__file__).with_name("speech_engine.py"),
        model,
        speaker,
        work,
    ]
    with subprocess.Popen(
        cmd, stdin=subprocess.DEVNULL, env=env, stdout=subprocess.PIPE, text=True
    ) as proc:
        try:
            for line in proc.stdout:
                if match := re.fullmatch(r"progress (\d+) (\d+)", line.strip()):
                    i, n = map(int, match.groups())
                    progress(
                        f"Reading part {i + 1} of {n}"
                        if i < n
                        else "Encoding WAV and MP3",
                        i,
                        n + 1,
                    )
        except BaseException:
            proc.kill()
            raise
    if proc.returncode:
        raise ValueError(
            "Voice generation stopped. Check the OmniVoice environment and try a shorter script."
        )
    key = finish_take(dest, spec, read(speaker / "info.json")["name"])
    progress("Voiceover ready", 1, 1)
    return {"take": key, "text": "Voiceover ready · Open Voice Studio"}
