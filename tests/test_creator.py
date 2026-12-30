"""Portable tests. All media evidence is synthetic."""

from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from backend import creator
from backend.core import read, write, Options
from backend.creator import (
    SEO_PATH,
    SEO_FILE,
    PROMPT_FILE,
    PROMPT_PATH,
    SEOInput,
    PromptSettings,
    generate_seo,
    build_seo,
    scene_prompts,
)
from backend.exports import available, export, validate_member
from backend.models import SearchSuggestions
from backend.report import markdown_report, prompts_markdown


def test_topic_only_keeps_unicode_tags_and_rejects_empty_request():
    draft = build_seo(
        None,
        SEOInput(
            topic="पौधों की देखभाल", keywords="सिंचाई, बगीचा, #सिंचाई", language="Hindi"
        ),
    )
    body = draft["content"]
    assert len(set(body["titles"])) == 3
    assert all("पौधों" in x and len(x) <= 100 for x in body["titles"])
    assert body["tags"].count("सिंचाई") == 1
    assert body["hashtags"].split().count("#सिंचाई") == 1
    assert "#पौधोंकीदेखभाल" in body["hashtags"]
    assert "पौधों" in body["description"]
    assert draft["source"] == "Topic"
    with pytest.raises(ValueError, match="topic"):
        build_seo(None, SEOInput(topic="   ", keywords="##"))


def test_seo_uses_edited_speech_and_ignores_raw_recognition(tmp_path):
    write(tmp_path / "metadata/media.json", dict(duration_ms=2000, audio="aac"))
    words = [
        dict(
            start=0,
            end=2000,
            text="Focusing a camera. Tap the leaf to focus the camera.",
            raw="Never use this incorrect text",
        )
    ]
    write(tmp_path / "transcription/segments.json", words)
    generate_seo(tmp_path, SEOInput())
    saved = read(tmp_path / SEO_PATH)
    assert saved["source"] == "Transcript"
    assert "camera" in saved["content"]["tags"]
    assert SEO_FILE in available(tmp_path) and PROMPT_FILE not in available(tmp_path)
    (tmp_path / "exports").mkdir()
    export(tmp_path, SEO_FILE)
    doc = (tmp_path / "exports" / SEO_FILE).read_text()
    assert doc.strip() in markdown_report(tmp_path, [], words)
    assert "Tap the leaf" in doc and "incorrect" not in doc
    validate_member((tmp_path / "exports" / SEO_FILE).relative_to(tmp_path))


def test_local_ai_receives_bounded_evidence_and_preserves_good_draft(
    tmp_path, monkeypatch
):
    write(
        tmp_path / "transcription/segments.json",
        [dict(text="Intro " + "word " * 30000 + "End of clip")],
    )
    args = []

    def ask(prompt, schema):
        args.append(prompt)
        return schema(
            titles=["Guide to light", "A lighting tutorial", "Light a room"],
            description="Explore light at home.",
            keywords=["indoor lighting", "light"],
        )

    def local(opt, text_only):
        assert text_only and opt.report == "English"
        return nullcontext(SimpleNamespace(ask=ask))

    monkeypatch.setattr(creator, "Local", local)
    generate_seo(tmp_path, SEOInput(topic="Light", options=Options(report="Hindi")))
    assert len(args[0]) < 3000 and "End of clip" in args[0]
    saved = read(tmp_path / SEO_PATH)
    assert (
        saved["engine"] == "Local AI" and "indoor lighting" in saved["content"]["tags"]
    )

    def bad(*args, **kwargs):
        raise ValueError("model unavailable")

    monkeypatch.setattr(creator, "Local", bad)
    with pytest.raises(ValueError):
        generate_seo(tmp_path, SEOInput(topic="New topic", options=Options()))
    assert read(tmp_path / SEO_PATH) == saved


def test_cross_language_model_output_and_invalid_settings_rejected():
    output = SearchSuggestions(
        titles=["एक", "दो", "तीन"], description="वीडियो", keywords=["ज्ञान"]
    )
    output.check_language("Hindi")
    with pytest.raises(ValueError):
        output.check_language("English")
    with pytest.raises(ValidationError):
        PromptSettings(ratio="3:0")


def test_scene_prompts_have_shot_specific_evidence_and_exports(tmp_path):
    meta = dict(duration_ms=7000, width=1920, height=1080, rotation=90, video="h264")
    scenes = [
        dict(
            scene_id="S001",
            start_time_ms=0,
            end_time_ms=2750,
            visual_description=[
                dict(kind="Measured", text="Mid-scene palette"),
                dict(kind="AI-inferred", text="A plant at the window"),
                dict(kind="AI-inferred", text="Leaves sway"),
            ],
            camera_analysis=[dict(text="Low angle", kind="AI-inferred")],
            color_palette=[dict(hex="#226644")],
            motion_graphics=[
                dict(candidate="Zoom-like motion", scale=1.08, start=0, end=2000)
            ],
        ),
        dict(
            scene_id="S002",
            start_time_ms=2750,
            end_time_ms=7000,
            typography=[dict(text="WATER DAILY")],
        ),
    ]
    write(tmp_path / "metadata/media.json", meta)
    write(tmp_path / "visual-script/scenes.json", scenes)
    a, b = scene_prompts(tmp_path, scenes, meta)
    assert "9:16" in a["image"] and "#226644" in a["image"]
    assert "plant" in a["image"] and "Leaves sway" not in a["image"]
    assert (
        "2.75-second" in a["video"]
        and "Leaves sway" in a["video"]
        and "Low angle" in a["video"]
    )
    assert "Ease in" in a["video"] and "WATER DAILY" in b["image"]
    assert "4.25-second" in b["video"] and "plant" not in b["image"]
    write(
        tmp_path / PROMPT_PATH,
        dict(style="Watercolor", ratio="1:1", direction="Use peach tones"),
    )
    report = markdown_report(tmp_path, scenes, [], "S002")
    assert "peach tones" in report and "watercolor" in report and "1:1" in report
    assert "WATER DAILY" in report and "plant" not in report
    assert PROMPT_FILE in available(tmp_path) and SEO_FILE not in available(tmp_path)
    (tmp_path / "exports").mkdir()
    export(tmp_path, PROMPT_FILE)
    assert (tmp_path / "exports" / PROMPT_FILE).read_text() == prompts_markdown(
        tmp_path, scenes
    )
    assert scene_prompts(tmp_path, scenes, dict(video=None)) == []


def test_prompt_fallback_does_not_invent_subjects():
    scene = dict(scene_id="S001", start_time_ms=0, end_time_ms=1000)
    prompt = creator.scene_prompt(scene, {}, PromptSettings())
    assert prompt["source"] == "Frame reference" and "S001" in prompt["image"]
    scene["transcript_segments"] = [dict(text="A fern in shade")]
    prompt = creator.scene_prompt(scene, {}, PromptSettings())
    assert prompt["source"] == "Speech" and "fern" in prompt["image"]
