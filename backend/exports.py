import base64
import csv
import html
import io
import json
import re
import shutil
import zipfile
from pathlib import Path

from .core import (
    DATA,
    DIRS,
    FORMATS,
    ROOT,
    Scene,
    progress,
    query,
    project,
    read,
    register,
    reserve,
    safe,
    source,
    stamp,
)
from .production import SKILLS, skill_files
from .report import (
    REPORT,
    markdown_report,
    scene_summary,
    seo_markdown,
    prompts_markdown,
)
from .creator import SEO_PATH, SEO_FILE, PROMPT_FILE
from .voice import voice_script
from .speakers import labeled

DOCS = {
    "Motion_Graphics": "motion_graphics",
    "Animation_Parameters": "motion_graphics",
    "Visual_Effects": "visual_effects",
    "Typography": "typography",
    "Cinematography": "camera_analysis",
    "Editing_Techniques": "editing_techniques",
    "Sound_Design": "audio_analysis",
    "Color_Palette": "color_palette",
    "Color_Grading": "grading",
    "Micro_Timeline": "visual_events",
    "Layer_Breakdown": "estimated_layers",
}
FILES = """Complete_Transcription.txt Complete_Transcription.json Complete_Transcription.pdf Complete_Transcription.md Clean_Transcription.md Subtitles.srt Subtitles.vtt Visual_Script.md Visual_Script.pdf Visual_Script.json Visual_Script.csv Micro_Timeline.md Layer_Breakdown.json Scene_Analysis.json Storyboard.pdf Motion_Graphics.md Animation_Parameters.json Visual_Effects.md Typography.md Cinematography.md Editing_Techniques.md Sound_Design.md Music_Analysis.md Color_Palette.json Color_Grading.md Asset_Prompts.md Asset_Checklist.csv Recreation_Blueprint.md Recreation_Blueprint.pdf Claude_Editing_Prompt.md Codex_Editing_Prompt.md Style_Profile.json SKILL.md""".split()
PACKS = """Complete_Video_Analysis.zip Visual_Script_Package.zip Asset_Prompts_Package.zip Recreation_Blueprint_Package.zip Claude_Skills.zip Codex_Skills.zip Complete_AI_Editing_Skills.zip Complete_Project.zip Extracted_Assets.zip""".split()


VOICE_FILES = [
    "Full_Voice_Script.txt",
    "Words_Per_Minute.csv",
    "Speaker_Transcript.csv",
]
FILES.extend(VOICE_FILES)
FILES.append("Audio_Events.csv")
FILES.extend([REPORT, PROMPT_FILE])
# Unlike the scene prompts, publishing metadata is an optional saved draft.
OPTIONAL_FILES = [SEO_FILE]


def dumps(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False)


def table(rows):
    f = io.StringIO()
    w = csv.writer(f)
    for row in rows:
        w.writerow(
            [
                "'" + x
                if isinstance(x, str) and x.lstrip().startswith(("=", "-", "+", "@"))
                else x
                for x in row
            ]
        )
    return f.getvalue().encode("utf-8-sig")


def subtitle_cues(segments):
    """Split long lines only where the recognizer supplied word times."""
    import textwrap

    def lines(text):
        return textwrap.wrap(
            text, width=42, break_long_words=False, break_on_hyphens=False
        )

    cues = []
    for segment in segments:
        text = " ".join(segment["text"].split())
        if not text:
            continue
        start, end = segment["start"], segment["end"]
        words = segment.get("words", [])
        trustworthy = (
            words
            and not segment.get("edited")
            and " ".join(w["text"] for w in words) == text
            and all(start <= w["start"] < w["end"] <= end for w in words)
            and all(a["end"] <= b["start"] for a, b in zip(words, words[1:]))
        )
        groups = []
        if trustworthy:
            part = []
            for word in words:
                if part and (
                    len(lines(" ".join(w["text"] for w in [*part, word]))) > 2
                    or word["end"] - part[0]["start"] > 6000
                    or word["start"] - part[-1]["end"] >= 700
                ):
                    groups.append(part)
                    part = []
                part.append(word)
            groups.append(part)
        for group in groups or [None]:
            content = lines(" ".join(w["text"] for w in group) if group else text)
            split = len(groups) > 1
            cues.append(
                dict(
                    start=group[0]["start"] if split else start,
                    end=group[-1]["end"] if split else end,
                    text="\n".join(content),
                    uncertain=bool(segment.get("uncertain")),
                    language=segment.get("language"),
                    timing="Word timestamps" if split else "Segment timestamps",
                    review_wrap=len(content) > 2
                    or any(len(line) > 42 for line in content),
                )
            )
    return cues


def subtitle(words, vtt):
    out = ["WEBVTT\n"] if vtt else []
    for i, w in enumerate(subtitle_cues(words)):
        timecode = stamp(w["start"]) + " --> " + stamp(w["end"])
        text = html.escape(w["text"])
        if text:
            out.append(
                f"{i + 1}\n"
                + (timecode if vtt else timecode.replace(".", ","))
                + "\n"
                + ("[uncertain] " if w.get("uncertain") else "")
                + text
                + "\n"
            )
    return "\n".join(out)


def describe(obj, depth=0):
    if isinstance(obj, list):
        return "\n".join(describe(o, depth) for o in obj)
    if isinstance(obj, dict):
        if "kind" in obj and "text" in obj and "sources" in obj:
            return f"- [{obj['kind']}] {obj['text']} ({', '.join(obj['sources'])})"
        return "\n".join(
            "  " * depth
            + "- **"
            + k.replace("_", " ").capitalize()
            + "** "
            + (
                ("\n" + describe(v, depth + 1))
                if isinstance(v, (dict, list))
                else str(v)
            )
            for k, v in obj.items()
            if v is not None and v != [] and v != {}
        )
    return "  " * depth + "- " + str(obj)


def scene_md(s, key=None):
    head = (
        "\n## "
        + s["scene_id"]
        + "   "
        + stamp(s["start_time_ms"])
        + " – "
        + stamp(s["end_time_ms"])
        + "\n"
    )
    if key:
        content = head + describe(s[key])
        if key == "typography" and s.get("caption_styles"):
            content += "\n### Caption style candidates\n" + describe(
                s["caption_styles"]
            )
        return content
    body = head + "\n" + " ".join(x["text"] for x in s["transcript_segments"]) + "\n"
    for k in (
        "notes",
        "visual_description",
        "inferred_elements",
        "camera_analysis",
        "editing_techniques",
        "typography",
        "caption_styles",
        "visual_events",
        "motion_graphics",
        "visual_effects",
        "estimated_layers",
        "recreation_instructions",
        "limitations",
    ):
        if s.get(k):
            body += (
                "\n### " + k.replace("_", " ").title() + "\n" + describe(s[k]) + "\n"
            )
    return body


def pdf(title, parts):
    from weasyprint import HTML

    font = (
        ROOT
        / "node_modules/@fontsource/noto-sans-devanagari/files/noto-sans-devanagari-devanagari-400-normal.woff"
    ).as_uri()
    css = (
        """@font-face{font-family:Indic;src:url('"""
        + font
        + """')}@page{size:A4;margin:18mm;@bottom-right{content:'KEWAT   /   ' counter(page);font:9pt sans-serif;color:#547572}}
    body{font:10.5pt/1.55 sans-serif,Indic;color:#172932}h1{color:#08685e}h2,h3{break-after:avoid;color:#164d56}img{max-width:75%;max-height:65mm}p{margin:4pt 0;overflow-wrap:anywhere}"""
    )
    body = "<style>" + css + "</style><h1>" + html.escape(title) + "</h1>"
    for content, img in parts:
        if img:
            body += (
                '<img src="data:image/jpeg;base64,'
                + base64.b64encode(img.read_bytes()).decode()
                + '">'
            )
        for line in content.splitlines():
            tag = (
                "h2"
                if line.startswith("## ")
                else "h3"
                if line.startswith("### ")
                else "p"
            )
            body += (
                f"<{tag}>"
                + html.escape(line.lstrip("#").replace("**", ""))
                + f"</{tag}>"
            )
    return HTML(string=body).write_pdf()


def available(p):
    have = lambda f: (p / f).is_file()
    has_speech = any(
        segment.get("text", "").strip()
        for segment in read(p / "transcription/segments.json", [])
    )
    out = []
    has_seo = have(SEO_PATH)
    for file in FILES + OPTIONAL_FILES + PACKS:
        if "Transcription" in file or "Subtitles" in file or file in VOICE_FILES:
            if not has_speech:
                continue
        elif file == SEO_FILE:
            if not has_seo:
                continue
        elif file == "Complete_Project.zip" or (
            file == REPORT and (has_speech or has_seo)
        ):
            pass
        elif not have("visual-script/scenes.json"):
            continue
        elif file == PROMPT_FILE:
            if not read(p / "metadata/media.json", {}).get("video"):
                continue
        elif "Blueprint" in file or "Editing_Prompt" in file:
            if not have("recreation/blueprint.json"):
                continue
        elif file == "Extracted_Assets.zip":
            if not (have("audio/speech.wav") or have("scenes/frames.json")):
                continue
        elif "Asset" in file and not have("asset-prompts/assets.json"):
            continue
        elif ("Music" in file or file == "Audio_Events.csv") and not have(
            "audio-analysis/sound.json"
        ):
            continue
        out.append(file)
    return out


def render(p, name, scenes, words):
    stem, ext = name.rsplit(".", 1)
    title = stem.replace("_", " ")
    if name == REPORT:
        return markdown_report(p, scenes, words)
    if name == SEO_FILE:
        return seo_markdown(read(p / SEO_PATH))
    if name == PROMPT_FILE:
        return prompts_markdown(p, scenes)
    if name == "Audio_Events.csv":
        sound = read(p / "audio-analysis/sound.json", {})
        events = sound.get("events", []) + [
            dict(
                start=t,
                end=t,
                event="Pulse candidate",
                uncertainty="Estimated from the full mix",
            )
            for t in sound.get("beat_candidates_ms", [])
        ]
        return table(
            [
                [
                    "Start",
                    "End",
                    "Event",
                    "Candidate",
                    "Level dBFS",
                    "Change dB",
                    "Possible purpose",
                    "Suggestion",
                    "Limitations",
                ]
            ]
            + [
                [
                    stamp(e["start"]),
                    stamp(e["end"]),
                    e["event"],
                    e.get("candidate"),
                    e.get("dbfs"),
                    e.get("change_db", e.get("rise_db")),
                    e.get("suggested_purpose"),
                    e.get("suggestion"),
                    e.get("uncertainty"),
                ]
                for e in sorted(events, key=lambda e: e["start"])
            ]
        )
    if name == "Speaker_Transcript.csv":
        return table(
            [["Start", "End", "Speaker", "Method", "Stereo channel", "Text"]]
            + [
                [
                    stamp(w["start"]),
                    stamp(w["end"]),
                    w.get("speaker_label", ""),
                    w.get("speaker_method", ""),
                    w.get("speaker", ""),
                    w["text"],
                ]
                for w in words
            ]
        )
    if name in VOICE_FILES:
        voice = voice_script(words, read(p / "metadata/media.json")["duration_ms"])
        if not voice:
            raise ValueError("No speech to export. Run transcription first.")
        if ext == "txt":
            return voice["text"]
        return table(
            [["Minute", "Start", "End", "Seconds", "Words", "Allocation", "Transcript"]]
            + [
                [
                    i + 1,
                    stamp(row["start"]),
                    stamp(row["end"]),
                    (row["end"] - row["start"]) / 1000,
                    row["words"],
                    "Estimated" if row["estimated"] else "Timed",
                    row["text"],
                ]
                for i, row in enumerate(voice["minutes"])
            ]
        )
    if stem == "SKILL":
        return skill_files(p, "master-video-editing", scenes[0])[
            "master-video-editing/SKILL.md"
        ]
    if stem == "Subtitles":
        return subtitle(words, ext == "vtt")
    if stem.endswith("Transcription"):
        if ext == "json":
            return dumps(words)
        content = "\n".join(
            (stamp(w["start"]) + "  " if ext in ("md", "pdf") else "")
            + ("[uncertain] " if w["uncertain"] else "")
            + w["clean" if stem.startswith("Clean") else "text"]
            for w in words
        )
    elif stem in ("Visual_Script", "Scene_Analysis", "Storyboard"):
        if ext == "json":
            return dumps(scenes)
        if ext == "csv":
            return table(
                [["Scene", "Start ms", "End ms", "Transcript", "Script"]]
                + [
                    [
                        s["scene_id"],
                        s["start_time_ms"],
                        s["end_time_ms"],
                        " ".join(w["text"] for w in s["transcript_segments"]),
                        scene_md(s),
                    ]
                    for s in scenes
                ]
            )
        if ext == "pdf":

            def parts():
                for s in scenes:
                    fs = s["reference_frames"]
                    yield (
                        scene_md(s, "visual_description")
                        if stem == "Storyboard"
                        else scene_summary(s),
                        safe(p / "frames", fs[len(fs) // 2]["file"]) if fs else None,
                    )

            return pdf(title, parts())
        content = "\n".join(scene_md(s) for s in scenes)
    elif stem in DOCS:
        key = DOCS[stem]
        if ext == "json":
            return dumps({s["scene_id"]: s[key] for s in scenes})
        content = "\n".join(
            scene_md(s, key)
            if s[key]
            else f"## {s['scene_id']}\nUnknown or no event identified."
            for s in scenes
        )
        if stem == "Sound_Design":
            pacing = read(p / "style-profile/profile.json", {}).get("voiceover")
            cues = [
                x
                for s in scenes
                for x in s["asset_requirements"]
                if x.get("audio_prompt")
            ]
            if pacing:
                content = "## Voiceover pacing\n" + describe(pacing) + "\n" + content
            if cues:
                content += "\n## Replacement sound cues\n" + describe(cues)
    elif stem == "Style_Profile":
        return dumps(read(p / "style-profile/profile.json"))
    elif stem == "Music_Analysis":
        content = describe(read(p / "audio-analysis/sound.json"))
    elif stem.startswith("Asset"):
        assets = read(p / "asset-prompts/assets.json", [])
        checked = read(p / "asset-prompts/checklist.json", {})
        if ext == "csv":
            return table(
                [
                    [
                        "Asset",
                        "Scene",
                        "Category",
                        "Description",
                        "Status",
                        "Start ms",
                        "End ms",
                        "Format",
                        "Prompt",
                        "License",
                    ]
                ]
                + [
                    [
                        x["id"],
                        x["scene_id"],
                        x["category"],
                        x["description"],
                        "Collected" if checked.get(x["id"]) else "Pending",
                        x.get("start"),
                        x.get("end"),
                        x.get("format"),
                        x.get("audio_prompt") or x.get("image_prompt"),
                        x.get("license"),
                    ]
                    for x in assets
                ]
            )
        content = describe(assets) or "No assets identified."
    else:
        plan = read(p / "recreation/blueprint.json")
        content = describe(plan)
        if "Prompt" in stem:
            content = (
                f"For {stem.split('_')[0]} · "
                + plan["master_prompt"]
                + "\n\n"
                + content
            )
    if ext == "pdf":
        return pdf(title, [(content, None)])
    return ("# " + title + "\n\n" if ext == "md" else "") + content


def export(p, name, *, include_pdfs=False):
    skill = name.removesuffix(".zip").removesuffix(".md")
    is_skill = skill in SKILLS and name in (skill + ".md", skill + ".zip")
    files = available(p)
    if name not in files and not is_skill:
        raise ValueError("Run the required analysis before exporting.")
    dest = p / "exports" / name
    # Voice-only downloads do not need to parse the entire frame analysis.
    speech_only = (
        name in VOICE_FILES + [SEO_FILE]
        or name.startswith("Subtitles.")
        or "Transcription." in name
    )
    scenes = [] if speech_only else read(p / "visual-script/scenes.json", [])
    words = labeled(p, read(p / "transcription/segments.json", []))
    tmp = dest.with_name("." + name + ".part")
    try:
        if name.endswith(".zip"):
            with zipfile.ZipFile(
                tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3
            ) as z:
                if name == "Complete_Project.zip":
                    for path in p.rglob("*"):
                        rel = path.relative_to(p)
                        if (
                            rel.parts[0] != "exports"
                            and path.is_file()
                            and not path.is_symlink()
                            and not path.name.startswith(".")
                        ):
                            z.write(
                                path,
                                rel,
                                compress_type=zipfile.ZIP_STORED
                                if path.suffix in (".jpg", ".mp4", ".mkv", ".mov")
                                else zipfile.ZIP_DEFLATED,
                            )
                elif name == "Extracted_Assets.zip":
                    from .materials import pack_media

                    pack_media(p, z, scenes, table)
                    for item in files:
                        if (
                            item in VOICE_FILES
                            or item == "Audio_Events.csv"
                            or item.startswith(
                                ("Asset_Checklist.", "Asset_Prompts.", "Subtitles.")
                            )
                        ):
                            z.writestr(item, render(p, item, scenes, words))
                elif is_skill or "Skills" in name:
                    for key in [skill] if is_skill else SKILLS:
                        for path, body in skill_files(p, key, scenes[0]).items():
                            prefix = (
                                ".agents/skills/"
                                if name.startswith("Codex")
                                else ".claude/skills/"
                                if name.startswith("Claude")
                                else ""
                            )
                            z.writestr(prefix + path, body)
                else:
                    prefixes = {
                        "Visual_Script_Package.zip": (
                            "Visual_",
                            "Micro",
                            "Layer",
                            "Scene",
                            "Storyboard",
                        ),
                        "Asset_Prompts_Package.zip": ("Asset",),
                        "Recreation_Blueprint_Package.zip": (
                            "Recreation",
                            "Claude",
                            "Codex",
                        ),
                    }
                    complete = name == "Complete_Video_Analysis.zip"
                    items = [
                        item
                        for item in files
                        if item in FILES + OPTIONAL_FILES
                        and item.startswith(prefixes.get(name, ("",)))
                        and (not complete or include_pdfs or not item.endswith(".pdf"))
                    ]
                    total = len(items) + int(complete)
                    for i, item in enumerate(items):
                        progress("Packaging " + item, i, total)
                        z.writestr(item, render(p, item, scenes, words))
                    if complete:
                        progress("Packaging editing skills", len(items), total)
                        z.write(p / "metadata/media.json", "metadata.json")
                        for key in SKILLS:
                            for path, body in skill_files(p, key, scenes[0]).items():
                                z.writestr("skills/" + path, body)
                    progress("Finishing archive", total, total)
        else:
            data = (
                skill_files(p, skill, scenes[0])[skill + "/SKILL.md"]
                if is_skill
                else render(p, name, scenes, words)
            )
            if not data:
                raise ValueError("No content to export.")
            tmp.write_bytes(data if isinstance(data, bytes) else data.encode())
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)


def validate_member(rel):
    if (
        len(rel.parts) < 2
        or rel.parts[0] not in DIRS
        or ".." in rel.parts
        or rel.is_absolute()
    ):
        raise ValueError("Invalid project path")
    if rel.parts[0] == "original":
        if (
            len(rel.parts) != 2
            or rel.stem != "reference"
            or rel.suffix[1:] not in FORMATS
        ):
            raise ValueError("Invalid source")
    elif rel.parts[0] == "frames":
        if len(rel.parts) != 2 or not re.fullmatch(r"\d+\.jpg", rel.name):
            raise ValueError("Invalid frame")
    elif rel.parts[0] == "exports":
        if len(rel.parts) != 2 or (
            rel.name not in FILES + OPTIONAL_FILES + PACKS
            and not (rel.stem in SKILLS and rel.suffix in (".zip", ".md"))
        ):
            raise ValueError("Unknown export file")
    elif rel.suffix not in (".json", ".wav", ".jpg", ".md"):
        raise ValueError("Unknown file type")


def restore(path):
    import tempfile

    with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory(dir=DATA) as folder:
        temp = Path(folder)
        info = z.infolist()
        if len(info) > 100000:
            raise ValueError("Too many files")
        reserve(sum(x.file_size for x in info))
        for x in info:
            if x.is_dir():
                raise ValueError("Unexpected directory in archive")
            validate_member(Path(x.filename))
            dest = safe(temp, x.filename)
            dest.parent.mkdir(exist_ok=True, parents=True)
            with dest.open("xb") as f, z.open(x) as src:
                shutil.copyfileobj(src, f)
        media = source(temp)
        for s in read(temp / "visual-script/scenes.json", []):
            Scene.model_validate(s)
            for ref in s["reference_frames"]:
                if not re.fullmatch(r"\d+\.jpg", ref["file"]):
                    raise ValueError("Invalid frame")
        previous = read(temp / "metadata/media.json", {})
        label = read(temp / "metadata/project.json", {}).get("name")
        filename = Path(str(previous.get("filename", media.name))).name
        if Path(filename).suffix.lower() != media.suffix:
            filename = media.name
        result = register(media, filename, previous.get("remote"), allow_duplicate=True)
        p = project(result["id"])
        try:
            for folder in DIRS:
                if folder not in ("original", "metadata") and (temp / folder).is_dir():
                    # The archive was already expanded and validated on this volume.
                    (p / folder).rmdir()
                    (temp / folder).rename(p / folder)
            for name in ("chat.json", "status.json"):
                saved = temp / "metadata" / name
                if saved.is_file():
                    saved.rename(p / "metadata" / name)
            if isinstance(label, str) and label.strip():
                query(
                    "UPDATE projects SET name=? WHERE id=?",
                    (label.strip()[:160], p.name),
                )
        except Exception:
            query("DELETE FROM projects WHERE id=?", (p.name,))
            shutil.rmtree(p, ignore_errors=True)
            raise
        return result
