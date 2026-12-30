"""Readable Markdown from saved evidence, independent of PDF and model runtimes."""

import re
from collections import Counter, defaultdict

from .core import read, stamp
from .voice import voice_script
from .creator import SEO_PATH, scene_prompts

REPORT = "Complete_Video_Analysis.md"


def inline(value):
    """Keep media, OCR and user text inside a single Markdown line."""
    text = " ".join(str(value or "").split())
    return re.sub(r"([\\\[\]<>\x60*_])", r"\\\1", text)


def literal(text):
    # A spoken line can itself contain Markdown or a closing fence.
    fence = "`" * max(3, 1 + max(map(len, re.findall(r"`+", text)), default=0))
    return f"{fence}text\n{text}\n{fence}"


def interval(start, end):
    return f"{stamp(start)} – {stamp(end)}"


def scene_summary(scene):
    """One entry per shot. Keep per-frame measurements in the detailed exports."""
    lines = [
        f"### {inline(scene['scene_id'])} · "
        + interval(scene["start_time_ms"], scene["end_time_ms"]),
        "",
    ]

    def add(label, value):
        if value:
            lines.append(f"- **{label}** · {inline(value)}")

    add("Speech", " ".join(x["text"] for x in scene.get("transcript_segments", [])))
    add("Notes", scene.get("notes"))
    for key, label in (
        ("visual_description", "Visual"),
        ("camera_analysis", "Camera"),
        ("inferred_elements", "Graphics and context"),
        ("visual_effects", "Effect"),
        ("editing_techniques", "Edit"),
        ("recreation_instructions", "Direction"),
    ):
        findings = scene.get(key, [])
        if (
            key in ("visual_effects", "editing_techniques", "recreation_instructions")
            and len(findings) > 2
        ):
            label += " sample"
            findings = findings[:2]
        for finding in findings:
            add(label, f"({finding['kind']}) {finding['text']}")

    # Repeated OCR and motion records can outnumber the actual shots by thousands.
    samples = Counter(
        " ".join(item["text"].split())
        for item in scene.get("typography", [])
        if item.get("text", "").strip()
    )
    add(
        "On-screen text samples", " · ".join(t[:120] for t, _ in samples.most_common(4))
    )
    for label, key in (("Motion", "motion_graphics"), ("Audio", "audio_analysis")):
        events = Counter(
            item.get("candidate") or item.get("event") for item in scene.get(key, [])
        )
        add(label + " candidates", ", ".join(k for k in events if k))
    add("Palette", " · ".join(c["hex"] for c in scene.get("color_palette", [])))
    add("Limitations", " ".join(scene.get("limitations", [])))
    return "\n".join(lines)


def asset_lines(items):
    # Many OCR boxes yield near-identical font prompts at different coordinates.
    # Give each represented category space, leaving the full list in Asset_Prompts.md.
    by_category = {}
    for item in items:
        prompt = (
            item.get("video_prompt")
            or item.get("image_prompt")
            or item.get("audio_prompt")
        )
        if prompt:
            by_category.setdefault(item.get("category", "Asset"), prompt)
    if not by_category:
        return []
    return ["", "#### Asset prompts · one example per category", ""] + [
        f"- **{inline(category)}** · {inline(prompt)}"
        for category, prompt in by_category.items()
    ]


def cue_lines(cue, index, shared):
    lines = [
        "",
        f"### Clip {index} · {interval(cue['start'], cue['end'])}"
        + (f" · Reference {inline(cue['reference'])}" if cue.get("reference") else ""),
        "",
    ]
    for key in (
        "voiceover",
        "storyboard",
        "b_roll",
        "animation",
        "typography",
        "transition",
        "effects",
        "sound",
        "palette",
        "grading",
        "graphics_prompt",
        "background_prompt",
    ):
        if cue.get(key) and key not in shared:
            label = key.replace("_", " ").capitalize()
            lines.append(f"- **{label}** · {inline(cue[key])}")
    return lines


def seo_markdown(draft):
    content = draft["content"]
    sections = [
        "## YouTube SEO",
        "### Title ideas",
        *[literal(title) for title in content["titles"]],
    ]
    for key in ("description", "tags", "hashtags"):
        sections.extend(["### " + key.capitalize(), literal(content[key])])
    return "\n\n".join(sections) + "\n"


def prompt_markdown(row):
    return "\n\n".join(
        [
            "#### Image prompt",
            literal(row["image"]),
            "#### Video prompt",
            literal(row["video"]),
        ]
    )


def prompts_markdown(p, scenes):
    rows = scene_prompts(p, scenes, read(p / "metadata/media.json", {}))
    lines = ["# Scene to AI Prompt"]
    for scene, row in zip(scenes, rows):
        lines.extend(
            [
                "## "
                + inline(row["scene_id"])
                + " · "
                + interval(scene["start_time_ms"], scene["end_time_ms"]),
                prompt_markdown(row),
            ]
        )
    return "\n\n".join(lines) + "\n"


def markdown_report(p, scenes, words, scene_id=None):
    """Build the complete report or a self-contained excerpt for one reference shot."""
    meta = read(p / "metadata/media.json")
    if scene_id is not None:
        scenes = [s for s in scenes if s["scene_id"] == scene_id]
        if not scenes:
            raise ValueError("Scene not found in this project.")
    voice = voice_script(words, meta["duration_ms"]) if scene_id is None else None
    seo = read(p / SEO_PATH) if scene_id is None else None
    if not scenes and not voice and not seo:
        raise ValueError("Transcribe the audio or analyze scenes first.")

    heading = (
        "Complete video analysis" if scene_id is None else f"Scene {inline(scene_id)}"
    )
    lines = [f"# {heading}", ""]
    info = [f"Source duration {stamp(meta['duration_ms'])}"]
    if meta.get("width") and meta.get("height"):
        info.append(
            f"{meta['width']} × {meta['height']} · {inline(meta.get('aspect'))}"
        )
    if meta.get("fps"):
        info.append(f"{meta['fps']} fps")
    if scene_id is None:
        info.append(f"{len(scenes)} scenes")
    lines.append(" · ".join(info))
    if scene_id is None:
        lines.extend(["", "## Full voice script", ""])
        if voice:
            lines.append(literal(voice["text"]))
            lines.extend(
                [
                    "",
                    f"{voice['words']} words · {voice['average_wpm']} words per minute",
                ]
            )
            if voice["uncertain_segments"]:
                lines.append(
                    f"Speech segments to review · {voice['uncertain_segments']}"
                )
        else:
            lines.append("No transcribed speech available.")
    if seo:
        lines.extend(["", seo_markdown(seo)])
    if not scenes:
        return "\n".join(lines) + "\n"

    profile = read(p / "style-profile/profile.json", {})
    style = []
    for key, label in (("palette", "Palette"), ("font_suggestions", "Suggested fonts")):
        if profile.get(key):
            style.append(f"- **{label}** · " + ", ".join(map(inline, profile[key])))
    if profile.get("mean_scene_ms"):
        style.append(
            f"- **Average shot** · {profile['mean_scene_ms'] / 1000:g} seconds"
        )
    if style:
        lines.extend(["", "## Visual style", "", *style])

    assets = defaultdict(list)
    for item in read(p / "asset-prompts/assets.json", []):
        assets[item.get("scene_id")].append(item)
    lines.extend(["", "## Scene breakdown"])
    prompts = scene_prompts(p, scenes, meta)
    for index, scene in enumerate(scenes):
        lines.extend(["", scene_summary(scene)])
        if prompts:
            lines.extend(["", prompt_markdown(prompts[index])])
        lines.extend(
            asset_lines(
                assets.get(scene["scene_id"]) or scene.get("asset_requirements", [])
            )
        )

    plan = read(p / "recreation/blueprint.json", {})
    cues = [
        (i, cue)
        for i, cue in enumerate(plan.get("scenes", []), 1)
        if scene_id is None or cue.get("reference") == scene_id
    ]
    if plan and (scene_id is None or cues):
        lines.extend(["", "## Recreation blueprint", ""])
        for key in ("timing", "master_prompt", "limitations"):
            if plan.get(key):
                lines.extend([inline(plan[key]), ""])
        for step in plan.get("editor_steps", []):
            lines.append(f"- {inline(step)}")
        # Put identical production settings in one place for multi-clip briefs.
        shared = set()
        if len(cues) > 1:
            for key in (
                "effects",
                "palette",
                "grading",
                "graphics_prompt",
                "background_prompt",
            ):
                value = cues[0][1].get(key)
                if value and all(cue.get(key) == value for _, cue in cues):
                    shared.add(key)
                    label = key.replace("_", " ").capitalize()
                    lines.append(f"- **{label} for all clips** · {inline(value)}")
        for i, cue in cues:
            lines.extend(cue_lines(cue, i, shared))
    return "\n".join(lines).rstrip() + "\n"
