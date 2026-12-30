"""Controlled examples for reconstruction suggestions and checkpoint reuse."""

import json
import numpy as np
import pytest

from backend.acoustics import edge_fades, sound_assets, vocal_pacing
from backend.analysis import run_analysis, layer_category
from backend.checkpoints import pending
from backend.core import Options, Scene, write, read
from backend.media import whisper_output, timed_words
from backend.patterns import motion_runs
from backend.techniques import enrich


def scene():
    return Scene(scene_id="S001", start_time_ms=0, end_time_ms=4000, duration_ms=4000)


def test_vision_progress_counts_saved_scenes_and_single_retries(tmp_path, monkeypatch):
    from contextlib import nullcontext
    from types import SimpleNamespace
    from backend import analysis
    from backend.checkpoints import FILES

    updates = []
    monkeypatch.setattr(analysis, "progress", lambda *args: updates.append(args))
    model = SimpleNamespace(ask=lambda *args: SimpleNamespace(model_dump=lambda: {}))
    monkeypatch.setattr(analysis, "Local", lambda opt: nullcontext(model))
    monkeypatch.setattr(
        analysis.M, "frame", lambda *args: np.zeros((36, 64, 3), dtype=np.uint8)
    )
    write(tmp_path / FILES["scenes"], [0, 1000, 2000, 3000])
    write(
        tmp_path / FILES["frames"],
        [dict(time=t, file=f"{t}.jpg") for t in (0, 1000, 2000)],
    )
    analysis.vision(tmp_path, Options(scene="S003", force=["vision"]))
    assert updates == [("Local vision · S003", 0, 1), ("Local vision · S003", 1, 1)]
    updates.clear()
    analysis.vision(tmp_path, Options())
    assert updates == [("Local vision · scene", n, 3) for n in (1, 2, 3)]


def test_byte_split_devanagari(tmp_path):
    # Mimic individual native UTF-8 byte tokens, including an untimed piece.
    path = tmp_path / "words.json"
    word = "मराठी"
    data = {
        "transcription": [
            {
                "text": " " + word + " video",
                "tokens": [
                    {"text": " XX", "offsets": {"from": 0, "to": 300}},
                    {"text": "YY", "offsets": {"from": -1, "to": -1}},
                    {"text": "ZZ", "offsets": {"from": 300, "to": 600}},
                    {"text": " video", "offsets": {"from": 600, "to": 1000}},
                ],
            }
        ]
    }
    raw = word.encode()
    path.write_bytes(
        json.dumps(data, ensure_ascii=False)
        .encode()
        .replace(b"XX", raw[:1])
        .replace(b"YY", raw[1:5])
        .replace(b"ZZ", raw[5:])
    )
    with pytest.raises(UnicodeDecodeError):
        path.read_bytes().decode()
    output = whisper_output(path)
    seg = output["transcription"][0]
    assert timed_words(seg["tokens"], 20, 1020, 20, seg["text"]) == [
        {"start": 20, "end": 620, "text": "मराठी"},
        {"start": 620, "end": 1020, "text": "video"},
    ]
    assert "�" not in json.dumps(output, ensure_ascii=False)
    write(path, output)
    assert read(path) == output
    assert timed_words(seg["tokens"][:-1], 20, 1020, 20, seg["text"]) == []


@pytest.mark.parametrize(
    "text,expected",
    [
        (["first", "second", "third"], "Word-by-word captions"),
        (["ल", "ला", "लाल"], "Progressive text reveal"),
        (["hello world", "next example", "thank you"], "Phrase captions"),
        (["STATIC", "STATIC", "STATIC"], None),
    ],
)
def test_captions(text, expected):
    s = scene()
    s.typography = [
        dict(text=t, canvas=[640, 360], box=[220 + i, 280, 200, 36], time=500 * i)
        for i, t in enumerate(text)
    ]
    enrich(s, [], {})
    if expected:
        assert s.caption_styles[0]["candidate"] == expected
        assert "10.0%" in s.caption_styles[0]["instructions"]
        assert s.caption_styles[0]["sources"] == ["frame:0", "frame:500", "frame:1000"]
    else:
        assert not s.caption_styles


def test_measured_easing_and_discontinuity():
    def make(deltas):
        s = scene()
        s.motion_graphics = [
            dict(
                event="Horizontal movement",
                start=i * 100,
                end=i * 100 + 100,
                dx=dx,
                dy=0,
                rotation=0,
                scale=1,
                sample_canvas=[300, 200],
                suggestion={},
            )
            for i, dx in enumerate(deltas)
        ]
        motion_runs(s)
        return s.motion_graphics[0]["suggestion"].get("sequence")

    seq = make([7, 21, 35, 49])
    assert seq["easing"] == "ease-in" and seq["direction"] == "right"
    assert seq["duration_ms"] == 400 and seq["keyframes"][-1]["dx"] == 112
    assert make([-7] * 4)["easing"] == "linear"
    assert make([7, 21, -35, 49]) is None
    assert make([7, 7, 7, 80])["easing"] == "Uncertain"


def test_track_fades_and_pacing():
    levels = np.r_[
        np.linspace(-50, -10, 20), np.full(20, -10), np.linspace(-10, -50, 20)
    ]
    events = edge_fades(levels, lambda i: i * 50)
    assert [e["candidate"] for e in events] == ["Fade-in", "Fade-out"]
    assert events[0]["change_db"] > 0 and events[1]["change_db"] < 0
    assert not edge_fades(np.r_[np.full(20, -90), np.full(20, -10)], lambda i: i * 50)
    pace = vocal_pacing(
        [
            {"start": 0, "end": 1000, "text": "hello world"},
            {"start": 1500, "end": 2500, "text": "मराठी भाषा"},
        ],
        3000,
        events,
    )
    assert pace["median_gap_ms"] == 500 and pace["words_per_minute_in_segments"] == 120
    assert not vocal_pacing([], 3000, events)


def test_replacement_assets_need_evidence():
    s = scene()
    s.audio_analysis = [
        dict(
            event="Transient onset",
            start=900,
            end=1000,
            rise_db=8,
            candidate="Bright click",
        )
    ]
    sound_assets(s, {}, 4000)
    assert s.asset_requirements == []
    s.visual_events = [dict(event="Text sampled: example", start=1000)]
    sound_assets(
        s, dict(beat_candidates_ms=list(range(0, 4000, 500)), estimated_bpm=120), 4000
    )
    assert [a["category"] for a in s.asset_requirements] == ["Music", "Sound effects"]
    assert "soft click" in s.asset_requirements[1]["audio_prompt"]
    assert s.asset_requirements[1]["sources"] == ["audio:900", "visual:1000"]
    assert layer_category("Animated icon", 1) == "Icons"
    assert layer_category("पार्श्वभूमी", 0) == "Backgrounds"


def test_fill_missing_preserves_transcript_and_refreshes_reports(tmp_path):
    p = tmp_path
    meta = dict(video=False, audio=True, duration_ms=3000)
    saved = [dict(text="मराठी video", raw="video", edited=True, start=250, end=1800)]
    write(p / "metadata/media.json", meta)
    write(p / "transcription/segments.json", saved)
    write(p / "scenes/bounds.json", [0, 3000])
    (p / "audio").mkdir()
    (p / "audio/speech.wav").write_bytes(b"unchanged")
    status = {
        k: dict(completed=1, key=True)
        for k in ["transcription", "scenes", "audio", "script", "sound"]
    }
    write(p / "visual-script/scenes.json", [])
    write(p / "audio-analysis/sound.json", {})
    write(p / "metadata/status.json", status)
    todo = pending(p, meta, status)
    assert (
        "script" in todo
        and "sound" in todo
        and "transcription" not in todo
        and "vision" not in todo
    )
    assert not run_analysis(
        p,
        Options(
            fill_missing=True,
            modules=["transcription", "script", "assets"],
            model="medium",
        ),
    )
    assert read(p / "transcription/segments.json") == saved
    assert read(p / "visual-script/scenes.json")[0]["transcript_segments"] == saved
    assert "script" not in pending(p, meta, read(p / "metadata/status.json"))


def test_time_selection_and_pair_download(monkeypatch):
    from backend import worker

    assert worker.question_time("Explain 01:03:08.50.", 10) == 3788500
    assert worker.question_time("Explain 01:03,017.", 10) == 63017
    assert worker.question_time("Current", 10) == 10
    attempted = []
    monkeypatch.setattr(worker, "setting", lambda k: False)
    monkeypatch.setattr(worker, "download", attempted.append)
    monkeypatch.setattr(worker, "locate", lambda key: key == "vision")
    job = dict(kind="model", args=json.dumps(dict(keys=["vision", "projector"])))
    with pytest.raises(ValueError, match="online transfers"):
        worker.dispatch(job)
    assert not attempted
    monkeypatch.setattr(worker, "setting", lambda k: True)
    worker.dispatch(job)
    assert attempted == ["projector"]


def test_subtitles_keep_original_and_use_real_word_boundaries():
    from backend.exports import subtitle_cues, subtitle

    sentence = (
        "आज हम video में हर पंक्ति की timing का अभ्यास करेंगे फिर मराठी शब्द भी पढ़ेंगे".split()
    )
    words = [
        dict(start=i * 550, end=(i + 1) * 550, text=t) for i, t in enumerate(sentence)
    ]
    segment = dict(text=" ".join(sentence), start=0, end=words[-1]["end"], words=words)
    cues = subtitle_cues([segment])
    assert len(cues) > 1
    assert " ".join(c["text"] for c in cues).split() == sentence
    assert cues[0]["start"] == 0 and cues[-1]["end"] == segment["end"]
    assert all(c["end"] - c["start"] <= 6000 for c in cues)
    assert all(c["end"] == d["start"] for c, d in zip(cues, cues[1:]))
    assert subtitle([segment], True).count("-->") == len(cues)
    edited = {**segment, "text": "मानवी दुरुस्ती", "edited": True}
    assert subtitle_cues([edited])[0]["text"] == edited["text"]
    assert len(subtitle_cues([edited])) == 1


def test_voice_script_minute_boundaries_and_silence():
    from backend.voice import voice_script

    rows = [
        dict(
            start=58000,
            end=62500,
            text="एक video आहे!",
            words=[
                dict(text="एक", start=58500),
                dict(text="video", start=60000),
                dict(text="आहे!", start=61400),
            ],
        ),
        dict(start=1, end=4000, text="नमस्ते world —", uncertain=True),
        dict(start=180000, end=187000, text="मराठी 123", edited=True, raw="old"),
    ]
    result = voice_script(rows, 187000)
    assert result["text"] == "नमस्ते world —\n\nएक video आहे!\n\nमराठी 123"
    assert result["uncertain_segments"] == 1 and result["edited_segments"] == 1
    minutes = result["minutes"]
    assert [m["words"] for m in minutes] == [3, 2, 0, 2]
    assert [m["start"] for m in minutes] == [0, 60000, 120000, 180000]
    assert minutes[-1]["end"] == 187000 and minutes[1]["text"] == "video आहे!"
    assert result["words"] == 7 and result["average_wpm"] == 2.2
    assert all(not row["estimated"] for row in minutes)
    assert voice_script([], 60000) is None
    assert voice_script([dict(start=0, end=200, text=" ")], 60000) is None


def test_translated_voice_preserves_paragraphs_and_review_flags():
    from backend.voice import voice_script

    result = voice_script(
        [
            dict(start=0, end=1000, text="नदी बहती है।"),
            dict(
                start=1000,
                end=2000,
                text="यह पुल है।",
                kind="Translated",
                edited=True,
                uncertain=True,
                paragraph_start=True,
            ),
        ],
        2000,
    )
    assert result["text"] == "नदी बहती है।\n\nयह पुल है।"
    assert result["uncertain_segments"] == 1


def test_voice_script_flags_estimates_without_reusing_old_word_times():
    from backend.voice import voice_script

    row = dict(
        start=59000,
        end=61000,
        text="one two तीन चार",
        edited=True,
        words=[
            dict(text=t, start=59000 + i)
            for i, t in enumerate("one two तीन चार".split())
        ],
    )
    minutes = voice_script([row], 120000)["minutes"]
    assert [m["text"] for m in minutes] == ["one two", "तीन चार"]
    assert all(m["estimated"] and m["words"] == 2 for m in minutes)
    result = voice_script([dict(start=0, end=60000, text="एक दो")], 60000)
    assert len(result["minutes"]) == 1 and not result["minutes"][0]["estimated"]


def test_voice_downloads_before_visual_analysis(tmp_path):
    import csv, io
    from backend.exports import export, available

    p = tmp_path
    (p / "exports").mkdir()
    write(p / "metadata/media.json", dict(duration_ms=68900))
    assert "Words_Per_Minute.csv" not in available(p)
    write(
        p / "transcription/segments.json",
        [
            dict(start=250, end=3000, text="माझा test"),
            dict(start=61500, end=62300, text="=SUM(A1) १२"),
        ],
    )
    for name in (
        "Full_Voice_Script.txt",
        "Words_Per_Minute.csv",
        "Complete_Video_Analysis.md",
    ):
        assert name in available(p)
        export(p, name)
    report = (p / "exports/Complete_Video_Analysis.md").read_text()
    assert "माझा test\n\n=SUM(A1) १२" in report
    assert "## Scene breakdown" not in report
    assert (
        p / "exports/Full_Voice_Script.txt"
    ).read_text() == "माझा test\n\n=SUM(A1) १२"
    rows = list(
        csv.DictReader(
            io.StringIO(
                (p / "exports/Words_Per_Minute.csv").read_text(encoding="utf-8-sig")
            )
        )
    )
    assert [r["Words"] for r in rows] == ["2", "2"]
    assert rows[-1]["Seconds"] == "8.9" and rows[-1]["Transcript"].startswith("'=")


def test_markdown_visual_only_and_repeated_ocr(tmp_path):
    from backend.report import markdown_report

    write(tmp_path / "metadata/media.json", {"duration_ms": 5500})
    scene = {
        "scene_id": "S001",
        "start_time_ms": 0,
        "end_time_ms": 5500,
        "typography": [{"text": "एक test"}] * 5000,
        "notes": "Review\n![image](https://example.invalid)",
    }
    body = markdown_report(tmp_path, [scene], [])
    assert body.count("एक test") == 1
    assert "No transcribed speech" in body and "![image]" not in body
    assert len(body) < 1000


def test_resume_hash_and_full_response(tmp_path, monkeypatch):
    import httpx, hashlib
    from backend import core, models

    # The disk space check must use the same disposable folder as the transfer.
    monkeypatch.setattr(core, "DATA", tmp_path)
    data = b"first second third"
    monkeypatch.setattr(models, "MODELS", tmp_path)
    monkeypatch.setitem(
        models.catalog,
        "example",
        (
            "local.bin",
            "https://example.invalid/",
            hashlib.sha256(data).hexdigest(),
            len(data),
        ),
    )
    part = tmp_path / "local.part"
    part.write_bytes(data[:6])

    def transfer(method, url, **kwargs):
        assert kwargs["headers"]["Range"] == "bytes=6-"
        return httpx.Response(
            206,
            request=httpx.Request(method, url),
            content=data[6:],
            headers={"Content-Range": "bytes 6-17/18"},
        )

    from contextlib import nullcontext

    monkeypatch.setattr(
        models.httpx, "stream", lambda *a, **kw: nullcontext(transfer(*a, **kw))
    )
    models.download("example")
    assert not part.exists() and (tmp_path / "local.bin").read_bytes() == data
    part.write_bytes(b"broken")
    monkeypatch.setattr(
        models.httpx,
        "stream",
        lambda *a, **kw: nullcontext(
            httpx.Response(200, request=httpx.Request(*a), content=data)
        ),
    )
    models.download("example")
    assert (tmp_path / "local.bin").read_bytes() == data
    part.write_bytes(b"x" * len(data))
    with pytest.raises(ValueError, match="Checksum"):
        models.download("example")
    assert not part.exists() and (tmp_path / "local.bin").read_bytes() == data


def test_media_without_filename():
    from backend.remote import direct_suffix

    assert direct_suffix("/download", "video/mp4; codecs=avc1") == ".mp4"
    assert direct_suffix("/listen", "audio/mpeg") == ".mp3"
    assert direct_suffix("/movie.MKV", "application/octet-stream") == ".mkv"
    with pytest.raises(ValueError):
        direct_suffix("/login.mp4", "text/html")


def test_acoustic_groups_and_manual_labels(tmp_path):
    import wave
    from backend.speakers import suggest, assign, labeled, split_voices

    assert split_voices(np.ones((10, 9))) == {}
    (tmp_path / "audio").mkdir()
    words = []
    t = np.arange(16000) / 16000
    with wave.open(str(tmp_path / "audio/speech.wav"), "wb") as out:
        out.setparams((1, 2, 16000, 0, "NONE", ""))
        for i, freq in enumerate([115, 212, 119, 223, 117, 218, 114, 216]):
            words.append(dict(start=i * 1000, end=(i + 1) * 1000, text=str(i)))
            out.writeframes(
                (9000 * np.sin(2 * np.pi * freq * t)).astype("<i2").tobytes()
            )
    write(tmp_path / "transcription/segments.json", words)
    assign(tmp_path, 0, "Host")
    suggest(tmp_path)
    result = labeled(tmp_path, words)
    assert result[0]["speaker_label"] == "Host"
    assert (
        result[1]["speaker_label"]
        == result[3]["speaker_label"]
        != result[2]["speaker_label"]
    )
    assert read(tmp_path / "transcription/segments.json") == words
    assign(tmp_path, 0, "")
    assert "speaker_label" not in labeled(tmp_path, words)[0]


def test_word_highlight_and_conservative_effect_cues():
    from backend.media import lettering

    s = scene()
    words = ["one", "two", "three"]
    for i in range(3):
        img = np.zeros((90, 300, 3), dtype=np.uint8)
        group = []
        for j, txt in enumerate(words):
            x = j * 80 + 20
            img[51:67, x + 4 : x + 32] = [0, 255, 255] if i == j else [255] * 3
            group.append(dict(left=x, top=50, width=36, height=19, text=txt))
        details = lettering(img, group, 19)
        assert details["accent_index"] == i
        s.typography.append(
            dict(
                text="one two three",
                time=i * 450,
                box=[20, 50, 196, 19],
                canvas=[300, 90],
                **details,
            )
        )
    tracks = [
        dict(
            start=i * 150,
            end=(i + 1) * 150,
            luma_change=0,
            dx=dx,
            sample_canvas=[350, 240],
            scale=scale,
            sharpness_before=cur,
            sharpness_after=nxt,
        )
        for i, (dx, scale, cur, nxt) in enumerate(
            [
                (7, 1.11, 225, 38),
                (-8, 0.90, 38, 235),
                (6, 1, 235, 237),
                (-7, 1, 237, 226),
            ]
        )
    ]
    enrich(s, tracks, {})
    assert s.caption_styles[0]["candidate"] == "Moving word highlight"
    assert len(s.visual_effects) == 3
    assert s.caption_styles[0]["samples"][2]["word"] == "three"


def test_audio_cues_reject_steady_background():
    from backend.acoustics import mix_dips, sweeps

    when = lambda i: int(i) * 50
    data = np.full(44, -32.0)
    speech = [dict(start=550, end=1650)]
    assert mix_dips(data, speech, when, 0) == []
    data[11:33] = -42
    assert mix_dips(data, speech, when, 0)[0]["change_db"] == -10
    assert (
        sweeps(np.arange(-40, -20), np.arange(20) * 60, when)[0]["candidate"] == "Riser"
    )
    assert not sweeps(np.arange(-40, -20), np.ones(20), when)


def test_speech_hints_and_clean_script():
    from backend.media import clean_speech

    assert clean_speech("अंग्रेज़ी आणि आणि मराठी video video आहे") == (
        "अंग्रेज़ी आणि मराठी video आहे",
        False,
        True,
    )
    assert clean_speech("अं, हम्म, hello") == ("hello", True, False)
    assert Options(vocabulary="MPSC, मराठी, video").vocabulary.endswith("video")
    with pytest.raises(ValueError):
        Options(vocabulary="x\x00y")


def test_hindi_repair_is_specific_to_hindi_or_urdu_speech():
    from backend.media import needs_hindi

    data = dict(result={"language": "hi"}, transcription=[{"text": "یہ ویڈیو"}])
    assert needs_hindi(data, Options())
    assert not needs_hindi(data, Options(translate=True))
    assert not needs_hindi(data, Options(hindi_script=False))
    assert not needs_hindi(data, Options(language="ar"))
    data["result"]["language"] = "ur"
    assert needs_hindi(data, Options())
    data["result"]["language"] = "ar"
    assert not needs_hindi(data, Options())
    assert needs_hindi(data, Options(language="hi"))
    data["transcription"][0]["text"] = "आज हम camera और प्रकाश शिकूया"
    assert not needs_hindi(data, Options(language="hi"))


def test_hindi_second_pass_keeps_original_audio_clock_and_english(
    tmp_path, monkeypatch
):
    import wave
    from backend import media
    from backend.exports import render, subtitle
    from backend.report import markdown_report

    def piece(text, a, b):
        return dict(text=text, offsets={"from": a, "to": b})

    meta = dict(duration_ms=61000, audio_offset_ms=58000, channels=1)
    write(tmp_path / "metadata/media.json", meta)
    (tmp_path / "audio").mkdir()
    with wave.open(str(tmp_path / "audio/speech.wav"), "wb") as f:
        f.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        f.writeframes(np.full(48000, 500, dtype="<i2").tobytes())
    calls = []
    monkeypatch.setattr(media, "locate", lambda key: key)
    monkeypatch.setattr(media, "ff", lambda *args: None)

    def run(args, timeout):
        calls.append((args[args.index("-l") + 1], args[args.index("-m") + 1]))
        if len(calls) == 1:
            parts = [
                piece("video", 0, 1000),
                piece("یہ", 1000, 2000),
                piece("ہے", 2000, 3000),
            ]
        else:
            assert "--prompt" in args
            parts = [
                dict(
                    piece("यह है", 0, 2000),
                    tokens=[piece(" यह", 0, 1000), piece(" है", 1000, 2000)],
                )
            ]
        write(
            args[args.index("-of") + 1].with_suffix(".wav.json"),
            dict(result={"language": "hi"}, transcription=parts),
        )

    monkeypatch.setattr(media, "run", run)
    words = media.transcribe(tmp_path, meta, Options())
    assert words == media.transcribe(tmp_path, meta, Options())
    assert calls == [("auto", "base"), ("hi", "small")]
    assert words[1]["raw"] == "یہ ہے"
    assert words[1]["start"] == 59000
    assert words[1]["words"][1]["start"] == 60000
    assert render(tmp_path, "Full_Voice_Script.txt", [], words) == "video यह है"
    assert "यह है" in subtitle(words, False)
    report = markdown_report(tmp_path, [], words)
    assert "video यह है" in report and "یہ" not in report
    raw = media.transcribe(tmp_path, meta, Options(hindi_script=False))
    assert raw[1]["text"] == "یہ" and len(calls) == 2


@pytest.mark.parametrize("text", ["", "یہ ہے", "कुछ ہے", "लिपि।"])
def test_failed_hindi_retry_cannot_replace_saved_speech(text, monkeypatch):
    from backend import media

    monkeypatch.setattr(media, "locate", lambda key: None)
    part = {"text": "یہ", "offsets": {"from": 0, "to": 900}}
    original = dict(result={"language": "hi"}, transcription=[part])

    def decode(a, b, lang, model, retry):
        assert (lang, model, retry) == ("hi", "base", True)
        return dict(transcription=[dict(part, text=text)])

    with pytest.raises(ValueError, match="Hindi"):
        media.hindi_decode(original, 0, 900, Options(), decode)
    assert original["transcription"][0]["text"] == "یہ"


def test_hindi_prompt_echo_is_not_narration(monkeypatch):
    from backend import media

    monkeypatch.setattr(media, "locate", lambda key: None)
    span = {"from": 0, "to": 1000}
    data = {"transcription": [{"text": "یہ", "offsets": span}]}

    def decode(*args, **kwargs):
        return {"transcription": [{"text": " लिपि। यह वीडियो", "offsets": span}]}

    (part,) = media.hindi_decode(data, 0, 1000, Options(), decode)["transcription"]
    assert part["text"] == "यह वीडियो"
    assert part["prompt_echo"] and not part["tokens"]
