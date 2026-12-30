"""All integration cases use a temporary library and real native tools."""

import io
import json
import os
import shutil
import time
import zipfile

import pytest
import yaml
from fastapi.testclient import TestClient
from pypdf import PdfReader

from fixture import fixture

from backend.analysis import get, run_analysis
from backend.app import app
from backend.core import (
    DATA,
    STAGES,
    Brief,
    Finding,
    Options,
    Scene,
    enqueue,
    ff,
    init,
    probe,
    project,
    query,
    register,
    run,
    safe,
    setting,
)
from backend.exports import (
    FILES,
    PACKS,
    available,
    export,
    pdf,
    restore,
    subtitle,
    table,
)
from backend.models import Description, Local, locate
from backend.production import EDITORS, SKILLS, blueprint, skill_files
from backend.remote import check


if (
    os.path.realpath(os.environ.get("KEWAT_DATA", ".")) != str(DATA)
    or not DATA.name.startswith("kewat-unit-")
):
    raise RuntimeError("Integration tests require the temporary library in conftest.py")
init()


@pytest.fixture(scope="session")
def media():
    path = DATA / "fixture.mp4"
    fixture(path)
    return path


@pytest.fixture(scope="session")
def example(media):
    src = DATA / "copy.mp4"
    shutil.copy(media, src)
    p = project(register(src, "controlled.mp4")["id"])
    options = Options(
        mode="Custom",
        modules=[x for x in STAGES if x != "vision"],
        model="small" if locate("small") else "base",
    )
    errors = run_analysis(p, options)
    assert not errors, errors
    return p


def test_local_media(example):
    m = get(example, "metadata")
    assert m["width"] == 640 and m["height"] == 360 and m["duration_ms"] == 11000
    assert get(example, "scenes") == [0, 5500, 11000]
    assert all(
        (example / "frames" / r["file"]).stat().st_size > 0
        for r in get(example, "frames")
    )
    assert probe(example / "audio/speech.wav")["sample_rate"] == "16000"
    assert get(example, "sound")["levels_dbfs"]
    assert get(example, "motion")
    assert get(example, "color")["0.jpg"]["palette"][0]["percent"] > 85


def test_transcription_and_subtitles(example):
    words = get(example, "transcription")
    assert "fellow americans" in " ".join(w["text"] for w in words).lower()
    assert words[0]["start"] >= 0 and words[-1]["end"] <= 11000
    assert "," in subtitle(words, False) and subtitle(words, True).startswith("WEBVTT")
    assert get(example, "ocr")["0.jpg"][0]["text"] == "FIRST STEP"
    assert get(example, "ocr")["5500.jpg"][0]["text"] == "NEXT STEP"


def test_scene_schema(example):
    for s in get(example, "script"):
        assert Scene.model_validate(s).evidence
        assert s["estimated_layers"][0]["asset"]
        assert s["typography"][0]["box"]
    with pytest.raises(ValueError):
        Scene(scene_id="S", start_time_ms=0, end_time_ms=10, duration_ms=50)
    with pytest.raises(ValueError):
        Finding(kind="Measured", text="uncited")
    with pytest.raises(ValueError):
        Description.model_validate({"composition": "incomplete"})


def test_resumption(example):
    before = (example / "frames/0.jpg").stat().st_mtime_ns
    assert (
        run_analysis(example, Options(mode="Custom", modules=["motion", "assets"]))
        == {}
    )
    assert (example / "frames/0.jpg").stat().st_mtime_ns == before
    assert not list((example / "frames").glob("*.part"))


def test_original_plan(example):
    for editor in EDITORS:
        plan = blueprint(
            example,
            Brief(
                topic="Solar energy",
                script="Light is energy. A cell converts it.",
                editor=editor,
                duration=22,
            ),
        )
        assert (
            plan["scenes"][-1]["end"] == 22000
            and plan["editor_guide"] == EDITORS[editor]
        )
        assert (
            plan["timing"].startswith("Estimated")
            and "Solar energy" in plan["master_prompt"]
        )
    voice = blueprint(example, Brief(voiceover=example.name, duration=45))
    assert voice["duration_ms"] == 11000 and voice["timing"].startswith("Measured")


def test_skills(example):
    assert len(SKILLS) == 21
    for name in SKILLS:
        files = skill_files(example, name)
        assert len(files) == 13
        meta = yaml.safe_load(files[name + "/SKILL.md"].split("---")[1])
        assert meta["name"] == name and meta["description"]
        for k, v in files.items():
            if k.endswith(".json"):
                assert json.loads(v)


def test_real_downloads(example):
    assert set(available(example)) == set(PACKS + FILES)
    for name in available(example):
        export(example, name)
        path = example / "exports" / name
        assert path.stat().st_size > 0
        if name.endswith(".zip"):
            with zipfile.ZipFile(path) as z:
                assert z.testzip() is None and z.namelist()
        if name.endswith(".json"):
            json.loads(path.read_text())
        if name.endswith(".pdf"):
            assert PdfReader(path).pages
    result = restore(example / "exports/Complete_Project.zip")
    assert get(project(result["id"]), "script") == get(example, "script")


def test_markdown_report_and_fast_zip(example, monkeypatch):
    from backend import exports
    from backend.report import REPORT
    from backend.voice import voice_script

    def unexpected_pdf(*args):
        pytest.fail("The fast download must not generate PDFs.")

    with monkeypatch.context() as patch:
        patch.setattr(exports, "pdf", unexpected_pdf)
        export(example, REPORT)
        export(example, "Complete_Video_Analysis.zip")
    text = (example / "exports" / REPORT).read_text()
    script = voice_script(get(example, "transcription"), 11000)["text"]
    assert script in text and "FIRST STEP" in text and "NEXT STEP" in text
    assert "#### Asset prompts" in text and "## Recreation blueprint" in text
    assert "### S001" in text and "### S002" in text
    assert str(example) not in text
    path = example / "exports/Complete_Video_Analysis.zip"
    with zipfile.ZipFile(path) as z:
        assert not any(n.endswith(".pdf") for n in z.namelist())
        assert z.read(REPORT).decode() == text
        assert json.loads(z.read("Visual_Script.json")) == get(example, "script")
    export(example, path.name, include_pdfs=True)
    with zipfile.ZipFile(path) as z:
        assert all(k in z.namelist() for k in FILES)
        assert z.read(REPORT).decode() == text
        assert PdfReader(io.BytesIO(z.read("Visual_Script.pdf"))).pages
    uri = f"/api/v1/projects/{example.name}/markdown"
    with TestClient(app, base_url="http://127.0.0.1") as client:
        assert client.get(uri).status_code == 403
        client.get("/api/v1/session")
        assert client.get(uri).json() == text
        excerpt = client.get(uri, params={"scene": "S002"}).json()
        assert "NEXT STEP" in excerpt and "FIRST STEP" not in excerpt
        assert "## Full voice script" not in excerpt and "### S001" not in excerpt
        assert client.get(uri, params={"scene": "invalid"}).status_code == 400


def test_devanagari_fonts():
    proof = pdf("प्रश्न उत्तर", [("मराठी शिकण्यासाठी अभ्यास करा. हिन्दी में शिक्षण", None)])
    doc = PdfReader(io.BytesIO(proof))
    fonts = [
        x.get_object()
        for x in doc.pages[0]["/Resources"]["/Font"].get_object().values()
    ]
    font = next(f for f in fonts if "Indic" in f["/BaseFont"])
    assert "/FontFile2" in font["/DescendantFonts"][0].get_object()["/FontDescriptor"]
    assert "मराठी" in doc.pages[0].extract_text()


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "http://127.0.0.1/a",
        "https://localhost/a.mp4",
        "https://[::1]/a",
        "https://10.1.1.1/a",
        "https://user:pw@example.invalid",
        "https://127.0.0.1:23/x",
    ],
)
def test_private_urls(url):
    with pytest.raises(ValueError):
        check(url)


def test_safe_paths():
    with pytest.raises(ValueError):
        safe(DATA, "../anywhere")
    with pytest.raises(ValueError):
        project("../")
    with pytest.raises(ValueError):
        Options(language="hi;unexpected")
    path = DATA / "bad.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("../outside", "x")
    with pytest.raises(ValueError):
        restore(path)
    assert b"'=SUM" in table([["=SUM"]])


def test_fail_closed():
    assert not setting("online")
    if not locate("vision"):
        with pytest.raises(ValueError, match="Vision weights"):
            with Local(Options()):
                pass


def test_model_if_installed():
    if not (locate("vision") and locate("projector")):
        pytest.skip("No approved local vision weights")
    from backend.worker import dispatch

    assert dispatch({"kind": "test", "args": "{}"})["text"].startswith("Passed")


def test_queue_recovery():
    jid = enqueue("", "analysis", {})
    query("UPDATE jobs SET status='running' WHERE id=?", (jid,))
    init()
    assert query("SELECT status FROM jobs WHERE id=?", (jid,))[0]["status"] == "queued"
    query("DELETE FROM jobs WHERE id=?", (jid,))


def test_queue_reconnects_after_database_outage(monkeypatch, media, tmp_path):
    import sqlite3
    from backend import app as service

    src = tmp_path / "queue.mp4"
    shutil.copy(media, src)
    pid = register(src, src.name, allow_duplicate=True)["id"]
    failures = ["SELECT * FROM jobs WHERE status='queued'", "UPDATE jobs SET status=?,error=?"]
    launches = []
    popen = service.subprocess.Popen

    def unstable_query(sql, args=()):
        if failures and sql.startswith(failures[0]):
            failures.pop(0)
            raise sqlite3.OperationalError("unable to open database file")
        return query(sql, args)

    def launch(*args, **kwargs):
        launches.append(kwargs["env"]["JOB"])
        return popen(*args, **kwargs)

    monkeypatch.setattr(service, "query", unstable_query)
    monkeypatch.setattr(service.subprocess, "Popen", launch)
    with TestClient(app, base_url="http://127.0.0.1"):
        jid = enqueue(pid, "analysis", {"mode": "Custom", "modules": ["scenes"]})
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            row = query("SELECT status,ended,error FROM jobs WHERE id=?", (jid,))[0]
            if row["ended"]:
                break
            time.sleep(0.1)
        assert row["ended"] and row["status"] == "complete", row
        assert get(project(pid), "scenes") == [0, 5500, 11000]
        assert not failures and launches == [jid]


def test_api_upload_cancel_and_reopen(media):
    with TestClient(app, base_url="http://127.0.0.1") as c:
        assert c.get("/api/v1/state").status_code == 403
        assert c.get("/api/v1/session").is_success
        assert (
            c.get(
                "/api/v1/state", headers={"origin": "https://other.invalid"}
            ).status_code
            == 403
        )
        c.headers.update({"x-kewat": "local"})
        assert (
            c.post(
                "/api/v1/transfer", json={"approved": True, "key": "base"}
            ).status_code
            == 400
        )
        assert (
            c.post(
                "/api/v1/projects", files={"file": ("bad.mp4", b"invalid")}
            ).status_code
            == 400
        )
        first = c.post(
            "/api/v1/projects", files={"file": ("first.mp4", media.read_bytes())}
        ).json()
        assert c.post(
            "/api/v1/projects", files={"file": ("second.mp4", media.read_bytes())}
        ).json()["duplicate"]
        uri = "/api/v1/projects/" + first["id"]
        assert c.get(uri + "/media", headers={"Range": "bytes=0-99"}).status_code == 206
        jid = c.post(
            uri + "/analysis",
            json={"mode": "Deep", "force": ["transcription"], "model": "small"},
        ).json()
        assert c.post("/api/v1/jobs/" + jid + "/cancel").is_success
        for _ in range(50):
            if (
                query("SELECT status FROM jobs WHERE id=?", (jid,))[0]["status"]
                == "cancelled"
            ):
                break
            time.sleep(0.1)
        assert (
            query("SELECT status FROM jobs WHERE id=?", (jid,))[0]["status"]
            == "cancelled"
        )
        assert c.get(uri).json()["meta"]["width"] == 640


def test_no_audio(media):
    src = DATA / "silent.mp4"
    ff("-i", media, "-an", "-c:v", "copy", src)
    p = project(register(src, src.name)["id"])
    assert (
        run_analysis(
            p,
            Options(
                mode="Custom",
                modules=["transcription", "sound", "scenes", "frames", "script"],
            ),
        )
        == {}
    )
    assert get(p, "transcription") is None and len(get(p, "script")) == 2


def test_audio_only():
    src = DATA / "tone.wav"
    run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=220:duration=2",
            src,
        ]
    )
    p = project(register(src, src.name)["id"])
    assert (
        run_analysis(
            p,
            Options(
                mode="Custom", modules=["audio", "sound", "frames", "ocr", "script"]
            ),
        )
        == {}
    )
    assert not get(p, "script")[0]["reference_frames"]
    assert get(p, "sound")["levels_dbfs"]


def test_cross_cut_words(example):
    scenes = get(example, "script")
    first, second = [s["transcript_segments"][0] for s in scenes]
    if first["words"] and first["end"] > 5500:
        assert first["text"] != second["text"]
        assert all(w["start"] < 5500 for w in first["words"])
        assert all(w["start"] >= 5500 for w in second["words"])


def test_invalid_model_responses_are_bounded():
    class Invalid:
        calls = 0

        def post(self, *args, **kwargs):
            self.calls += 1
            return self

        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": "{invalid}"}}]}

    model = Local(Options())
    model.client = Invalid()
    model.url = "offline"
    with pytest.raises(ValueError, match="two retries"):
        model.ask("Test")
    assert model.client.calls == 3


def test_corrupt_archive_and_traversal():
    path = DATA / "bad-frames.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("frames/../../forbidden.txt", "x")
    with pytest.raises(ValueError):
        restore(path)


def test_mixed_script_kept_in_subtitles():
    speech = "आज हम camera movement और प्रकाश शिकूया."
    result = subtitle([{"start": 120, "end": 2100, "text": speech}], False)
    assert speech in result and "00:00:00,120" in result


def test_mixed_language_pause_split():
    import wave
    import numpy as np
    from backend.media import speech_intervals

    path = DATA / "intervals.wav"
    audio = np.full(16000 * 18, 1100, dtype="<i2")
    audio[8 * 16000 : 8 * 16000 + 4800] = 0
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        f.writeframes(audio.tobytes())
    assert speech_intervals(path, True) == [(0, 8150), (8150, 18000)]
    assert speech_intervals(path, False) == [(0, 18000)]


def test_backup_keeps_all_material_and_removes_only_confirmed_project(
    example, tmp_path, monkeypatch
):
    from backend.storage import save_all, project_storage, remove_project
    from backend.core import write, read
    from pathlib import Path

    monkeypatch.setenv("KEWAT_BACKUPS", str(tmp_path / "backups"))
    # Use a distinct copy so other tests and other projects cannot be modified.
    copy = DATA / "to-archive.mp4"
    shutil.copy(next((example / "original").glob("*.mp4")), copy)
    pid = register(copy, copy.name, allow_duplicate=True)["id"]
    p = project(pid)
    for name in (
        "scenes",
        "visual-script",
        "frames",
        "transcription",
        "audio",
        "asset-prompts",
        "ai-skills",
    ):
        shutil.copytree(example / name, p / name, dirs_exist_ok=True)
    write(p / "metadata/chat.json", [{"question": "One", "answer": "Two", "at": 0}])
    write(p / "asset-prompts/checklist.json", {"S001-01": True})
    query("UPDATE projects SET name=? WHERE id=?", ("Tutorial · परीक्षण", pid))
    export(p, "Asset_Checklist.csv")
    export(p, "Complete_Video_Analysis.md")
    export(p, "Complete_Video_Analysis.zip")
    expected = project_storage(pid)
    assert expected["sizes"]["frames"] > 0 and expected["sizes"]["audio"] > 0
    jid = enqueue(pid, "backup", {})
    with pytest.raises(ValueError):
        enqueue(pid, "analysis", {})
    with pytest.raises(ValueError):
        remove_project(
            pid, {"confirm": pid, "mode": "direct", "revision": expected["revision"]}
        )
    result = save_all(p)
    backup = Path(result["path"])
    assert backup.is_file() and backup.parent == tmp_path / "backups"
    with zipfile.ZipFile(backup) as z:
        assert z.testzip() is None
        assert (
            z.read("exports/Complete_Video_Analysis.md")
            == (p / "exports/Complete_Video_Analysis.md").read_bytes()
        )
        assert (
            z.read("exports/Asset_Checklist.csv")
            == (p / "exports/Asset_Checklist.csv").read_bytes()
        )
        assert (
            z.read("exports/Complete_Video_Analysis.zip")
            == (p / "exports/Complete_Video_Analysis.zip").read_bytes()
        )
    receipt = DATA / "results" / (jid + ".json")
    write(receipt, result)
    query("UPDATE jobs SET status='complete' WHERE id=?", (jid,))
    confirmation = {
        "confirm": pid,
        "mode": "saved",
        "backup": jid,
        "revision": expected["revision"],
    }
    with pytest.raises(ValueError):
        remove_project(pid, {})
    with pytest.raises(ValueError):
        remove_project(pid, confirmation | {"backup": "different"})
    old = backup.read_bytes()
    backup.write_bytes(b"broken")
    with pytest.raises(ValueError):
        remove_project(pid, confirmation)
    backup.unlink()
    with pytest.raises(ValueError):
        remove_project(pid, confirmation)
    backup.write_bytes(old)
    query("UPDATE projects SET name='Changed' WHERE id=?", (pid,))
    with pytest.raises(ValueError):
        remove_project(pid, confirmation)
    query("UPDATE projects SET name=? WHERE id=?", (expected["name"], pid))
    assert p.is_dir() and receipt.is_file()
    assert remove_project(pid, confirmation)["removed"] == expected["total"]
    assert (
        not p.exists()
        and not receipt.exists()
        and example.is_dir()
        and backup.is_file()
    )
    assert not query("SELECT 1 FROM jobs WHERE project=?", (pid,))
    reopened = project(restore(backup)["id"])
    assert project_storage(reopened.name)["name"] == expected["name"]
    assert read(reopened / "metadata/chat.json")[0]["answer"] == "Two"
    assert read(reopened / "asset-prompts/checklist.json")["S001-01"]
    assert (reopened / "exports/Complete_Video_Analysis.zip").is_file()
    assert get(reopened, "script") == get(example, "script")


def test_failed_backup_keeps_project(example, tmp_path, monkeypatch):
    from backend.storage import save_all

    monkeypatch.setenv("KEWAT_BACKUPS", str(tmp_path))
    monkeypatch.setattr(zipfile.ZipFile, "testzip", lambda self: "damaged")
    with pytest.raises(ValueError, match="integrity"):
        save_all(example)
    assert example.exists() and not list(tmp_path.iterdir())


def test_no_backup_inside_library(example, monkeypatch):
    from backend.storage import save_all

    monkeypatch.setenv("KEWAT_BACKUPS", str(example / "exports"))
    with pytest.raises(ValueError, match="outside"):
        save_all(example)


@pytest.mark.parametrize(
    "source,canonical",
    [
        ("https://instagram.com/reel/Ab-c_123/?igsh=private#abc", "reel/Ab-c_123"),
        ("https://m.instagram.com/creator.name/reels/Abcd0/", "reel/Abcd0"),
        ("https://www.instagram.com/p/Test_1", "p/Test_1"),
        ("https://www.instagram.com/tv/Blah-21/", "tv/Blah-21"),
    ],
)
def test_instagram_permalinks(source, canonical):
    from backend.remote import normalize_source
    from yt_dlp.extractor.instagram import InstagramIE

    url, platform = normalize_source(source)
    assert url == "https://www.instagram.com/" + canonical + "/"
    assert platform == "instagram" and InstagramIE.suitable(url)


@pytest.mark.parametrize(
    "bad",
    [
        "https://instagram.com/",
        "https://instagram.com/stories/demo/123/",
        "https://instagram.com/share/stories/test/",
        "https://instagram.com/reels/audio/1234/",
        "https://instagram.com.evil.invalid/p/Test01/",
        "https://127.0.0.1/p/test/",
        "https://instagram.com:8888/p/test/",
        "https://me@instagram.com/reel/abcd/",
        "http://www.instagram.com/p/abcdef",
        "https://instagram.com/reel/%2funsafe",
    ],
)
def test_instagram_url_rejections(bad):
    from backend.remote import normalize_source

    with pytest.raises(ValueError):
        normalize_source(bad, "instagram")


def test_instagram_transfer_and_cancel():
    from backend import app as service

    payload = dict(
        url="https://instagram.com/reel/abcdABC123/?igsh=hidden",
        platform="instagram",
        quality="best",
        approved=True,
        preview=True,
    )
    with pytest.raises(ValueError, match="confirm"):
        service.transfer(payload)
    service.network(True)
    try:
        with pytest.raises(ValueError, match="confirm"):
            service.transfer({**payload, "approved": False})
        with pytest.raises(ValueError, match="Instagram"):
            service.transfer({**payload, "url": "https://example.invalid/movie.mp4"})
        jid = service.transfer(payload)
        row = query("SELECT args FROM jobs WHERE id=?", (jid,))[0]
        assert "hidden" not in row["args"] and "igsh" not in row["args"]
        assert (
            next(j for j in service.jobs_list() if j["id"] == jid)["platform"]
            == "instagram"
        )
        service.jobs(jid, "cancel")
        assert setting("online") == False
    finally:
        service.network(False)


def test_instagram_import_offline(monkeypatch, media, tmp_path):
    """Supply a controlled extractor result and local video. No real network transfer."""
    import subprocess
    from types import SimpleNamespace
    from pathlib import Path
    from backend import remote

    result = dict(
        title="Vertical lesson",
        channel="demo",
        formats=[dict(protocol="https", vcodec="h264", height=1920)],
    )
    for extra in (
        {"entries": []},
        {"availability": "private"},
        {"is_live": True},
        {"has_drm": True},
        {"formats": [dict(protocol="https", vcodec="none")]},
    ):
        with pytest.raises(ValueError):
            remote.instagram_metadata(result | extra)
    vertical = tmp_path / "vertical.mp4"
    ff("-i", media, "-vf", "transpose=1", "-t", "2", "-c:v", "libx264", vertical)
    calls = []
    canonical = "https://www.instagram.com/reel/Abc_1/"

    def probe(cmd, **kwargs):
        assert cmd[-1] == canonical and "-J" in cmd
        assert "--ignore-config" in cmd and "--proxy" in cmd
        assert "--cookies" not in cmd and "--cookies-from-browser" not in cmd
        assert cmd[cmd.index("--use-extractors") + 1] == "Instagram"
        calls.append("probe")
        return subprocess.CompletedProcess(cmd, 0, json.dumps(result).encode(), b"")

    class Download:
        def __init__(self, cmd, **kwargs):
            assert cmd[-1] == canonical and "height<=" not in cmd[cmd.index("-f") + 1]
            calls.append("video")
            shutil.copy(vertical, Path(cmd[cmd.index("-o") + 1]).parent / "media.mp4")
            self.stdout = ["100|100|10 MB/s|0"]

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def wait(self):
            return 0

    monkeypatch.setattr(remote, "public", lambda host: None)
    monkeypatch.setattr(
        remote,
        "subprocess",
        SimpleNamespace(
            run=probe, Popen=Download, PIPE=subprocess.PIPE, STDOUT=subprocess.STDOUT
        ),
    )
    payload = dict(platform="instagram", url=canonical + "?igsh=test", quality="best")
    info = remote.importer(payload | dict(preview=True))
    assert info["creator"] == "demo" and calls == ["probe"]
    stored = remote.importer(payload)
    meta = get(project(stored["id"]), "metadata")
    assert meta["remote"]["platform"] == "Instagram" and (
        meta["width"],
        meta["height"],
    ) == (360, 640)
    assert remote.importer(payload) == {"id": stored["id"], "duplicate": True}
    assert not list(DATA.glob("transfer-*"))


def test_instagram_share_redirect():
    import httpx
    from backend.remote import normalize_source, resolve_instagram_share

    source, _ = normalize_source("https://instagram.com/share/reel/ABcd12/?igsh=hidden")
    assert source == "https://www.instagram.com/share/reel/ABcd12/"
    for target in [
        "/reel/Abc321/?igsh=hidden",
        "https://example.invalid/reel/Abc321/",
        "https://127.0.0.1/reel/Abc321/",
        "/accounts/login/",
        source,
    ]:
        calls = []

        def respond(request):
            calls.append(request.url)
            assert str(request.url) == source and "cookie" not in request.headers
            return httpx.Response(
                302, headers={"location": target, "set-cookie": "test=cookie; Path=/"}
            )

        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            if target.startswith("/reel/"):
                assert (
                    resolve_instagram_share(source, client)
                    == "https://www.instagram.com/reel/Abc321/"
                )
            else:
                with pytest.raises(ValueError):
                    resolve_instagram_share(source, client)
        assert len(calls) == (3 if target == source else 1)


def test_materials_include_real_frames_text_audio(example):
    from PIL import Image

    export(example, "Extracted_Assets.zip")
    with zipfile.ZipFile(example / "exports/Extracted_Assets.zip") as z:
        assert (
            z.read("Audio/Mixed_track_16kHz.wav")
            == (example / "audio/speech.wav").read_bytes()
        )
        assert (
            z.read("Frames/S001-0000000000.jpg")
            == (example / "frames/0.jpg").read_bytes()
        )
        assert "FIRST STEP" in z.read("Index.csv").decode()
        with Image.open(
            io.BytesIO(z.read("Text samples/S001-0000000000-001.png"))
        ) as im:
            assert list(im.size) == get(example, "ocr")["0.jpg"][0]["box"][2:]
        assert {
            "Palettes.json",
            "Prompts.json",
            "Audio_Events.csv",
            "Full_Voice_Script.txt",
            "Speaker_Transcript.csv",
            "Asset_Checklist.csv",
        } <= set(z.namelist())
        assert not any("original/" in file for file in z.namelist())


def test_creator_drafts_in_complete_export_and_project_backup(example, tmp_path):
    from backend.core import read, write
    from backend.creator import (
        PROMPT_FILE, PROMPT_PATH, SEO_FILE, SEO_PATH, SEOInput, generate_seo,
    )

    p = tmp_path / "creator"
    shutil.copytree(example, p)
    generate_seo(p, SEOInput(topic="How to read title cards", keywords="captions"))
    write(p / PROMPT_PATH, {"style": "Watercolor", "ratio": "9:16"})
    export(p, "Complete_Video_Analysis.zip")
    with zipfile.ZipFile(p / "exports/Complete_Video_Analysis.zip") as archive:
        assert "How to read title cards" in archive.read(SEO_FILE).decode()
        prompts = archive.read(PROMPT_FILE).decode()
        assert "9:16" in prompts and prompts.count("#### Video prompt") == 2
        full = archive.read("Complete_Video_Analysis.md").decode()
        assert "## YouTube SEO" in full and full.count("#### Image prompt") == 2
    export(p, "Complete_Project.zip")
    restored = project(restore(p / "exports/Complete_Project.zip")["id"])
    assert read(p / SEO_PATH) == read(restored / SEO_PATH)
    assert read(p / PROMPT_PATH) == read(restored / PROMPT_PATH)
