"""Local generated signals only, never real speaker profiles."""

import io
import json
import os
import wave
from pathlib import Path

import numpy as np
import pytest

from backend import studio
from backend.core import DATA, init, query
from backend.speech_engine import parts


@pytest.fixture
def library(tmp_path, monkeypatch):
    assert DATA.name.startswith("kewat-unit-") and os.path.samefile(
        DATA, os.environ["KEWAT_DATA"]
    )
    init()
    monkeypatch.setattr(studio, "STORE", tmp_path / "studio")
    yield tmp_path


def recording(silent=False):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as f:
        f.setparams((1, 2, 24000, 0, "NONE", "NONE"))
        a = np.arange(24000 * 5) / 24000
        f.writeframes(
            (np.sin(2 * np.pi * a * 310) * (0 if silent else 5200))
            .astype("<i2")
            .tobytes()
        )
    buf.seek(0)
    return buf


def profile():
    return studio.store_profile(
        recording(), "Test", "A synthetic reference", 1, 3.5, True
    )


def test_private_clip_and_forgetting(library):
    p = profile()
    key = p["id"]
    assert studio.library()["profiles"] == [p]
    assert p["duration"] == 3.5
    assert "synthetic" not in json.dumps(studio.library())
    for name in ("../info.json", "info.json", "words.txt", "voice.mp3"):
        with pytest.raises(ValueError):
            studio.media("profiles", key, name)
    with pytest.raises(ValueError):
        studio.remove("profiles", "../profiles")
    assert studio.media("profiles", key, "reference.wav").is_file()
    studio.remove("profiles", key)
    assert not studio.folder("profiles", key).exists()


def test_voice_requires_a_valid_sample(library):
    for start, length, consent, quiet in [
        (0, 4, False, False),
        (0, 2, True, False),
        (0, 21, True, False),
        (4, 4, True, False),
        (0, 3, True, True),
    ]:
        with pytest.raises(ValueError):
            studio.store_profile(
                recording(quiet), "Test", "Test", start, length, consent
            )
    assert not studio.library()["profiles"]


def test_voice_queue_no_script_in_database(library, monkeypatch):
    key = profile()["id"]
    spec = studio.Narration(profile=key, text="हिंदी का एक वाक्य।")
    monkeypatch.setattr(studio, "runtime", lambda: (None, None))
    with pytest.raises(ValueError):
        studio.submit(spec)
    monkeypatch.setattr(studio, "runtime", lambda: (Path("py"), Path("model")))
    jid = studio.submit(spec)
    try:
        args = json.loads(query("SELECT args FROM jobs WHERE id=?", (jid,))[0]["args"])
        assert set(args) == {"request", "profile"}
        with pytest.raises(ValueError):
            studio.remove("profiles", key)
        studio.clean_interrupted()
        work = studio.folder("pending", args["request"])
        assert work.exists()
        query("UPDATE jobs SET status='interrupted' WHERE id=?", (jid,))
        studio.clean_interrupted()
        assert not work.exists()
        studio.remove("profiles", key)
    finally:
        query("DELETE FROM jobs WHERE id=?", (jid,))


def test_long_text_and_voice_settings(library):
    text = "आज हम सीखेंगे। " * 55 + "\nLine two!"
    chunks = list(parts(text))
    assert all(0 < len(t) <= 175 for t, _ in chunks)
    assert sum(end for _, end in chunks) == 2
    assert " ".join(t for t, _ in chunks) == " ".join(text.split())
    for opts in (
        {"pitch": 6},
        {"speed": 0},
        {"language": "zz"},
        {"pause_ms": 10001},
    ):
        with pytest.raises(ValueError):
            studio.Narration(profile="b" * 32, text="Hello", **opts)
    with pytest.raises(ValueError):
        studio.Narration(profile="x" * 32, text="   ")


def test_take_encoder_wav_and_mp3(library):
    p = library / "out"
    p.mkdir()
    (p / "raw.wav").write_bytes(recording().read())
    spec = studio.Narration(profile="b" * 32, text="Test", pitch=1, speed=1.25)
    key = studio.finish_take(p, spec, "Voice")
    assert abs(studio.library()["takes"][0]["duration"] - 4) < 0.1
    assert studio.media("takes", key, "voice.wav").read_bytes()[:4] == b"RIFF"
    assert studio.media("takes", key, "voice.mp3").stat().st_size > 1024
    studio.remove("takes", key)
    assert not studio.library()["takes"]
