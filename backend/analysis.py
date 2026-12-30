"""Compose independent measurements without silently filling missing fields."""

import time
import traceback

from . import media as M
from .acoustics import sound_assets, vocal_pacing
from .core import STAGES, Brief, Finding, Scene, progress, read, stamp, write
from .models import Description, Local
from .techniques import enrich, speech_slice, story

from .checkpoints import FILES, VERSIONS, applicable, current

deps = dict(
    audio=["metadata"],
    transcription=["audio"],
    scenes=["metadata"],
    frames=["scenes"],
    ocr=["frames"],
    color=["frames"],
    motion=["scenes"],
    sound=["audio"],
    vision=["frames"],
    script=["scenes"],
    assets=["script"],
    blueprint=["assets"],
    skills=["script"],
)


def get(p, k, default=None):
    return read(p / FILES[k], default)


def overlap(arr, a, b):
    return [x for x in arr if x["start"] < b and x["end"] > a]


def vision(p, opt):
    items = get(p, "frames", [])
    bounds = get(p, "scenes")
    out = get(p, "vision", {})
    transcript = get(p, "transcription", [])
    ocr = get(p, "ocr", {})
    configuration = [opt.report, opt.runtime, opt.ollama, opt.mode, opt.sampling]
    intervals = [
        (a, b, f"{a}-{b}")
        for n, (a, b) in enumerate(zip(bounds, bounds[1:]))
        if not opt.scene or opt.scene == f"S{n + 1:03}"
    ]
    pending = [
        item
        for item in intervals
        if "vision" in opt.force
        or out.get(item[2], {}).get("configuration") != configuration
    ]
    if not pending:
        return out
    total = len(intervals)
    done = total - len(pending)
    stage = "Local vision · " + (opt.scene or "scene")
    with Local(opt) as local:
        progress(stage, done, total)
        for a, b, key in pending:
            subset = [x for x in items if a <= x["time"] < b]
            if not subset:
                continue
            indices = sorted(
                {len(subset) // 2}
                if opt.mode == "Quick"
                else {0, len(subset) // 2, len(subset) - 1}
            )
            pics = []
            times = []
            for j in indices:
                im = M.frame(p, subset[j])
                # Repeated stills add inference cost without adding motion evidence.
                if (
                    pics
                    and M.cv2.absdiff(M.cv2.resize(im, (64, 36)), previous).mean()
                    < 0.75
                ):
                    continue
                previous = M.cv2.resize(im, (64, 36))
                h, w = im.shape[:2]
                ratio = min(1, 640 / max(h, w))
                im = M.cv2.resize(im, (int(w * ratio), int(h * ratio)))
                pics.append(M.cv2.imencode(".jpg", im)[1].tobytes())
                times.append(subset[j]["time"])
            speech = " ".join(z["text"] for z in overlap(transcript, a, b))[:650]
            observed = []
            for frame in subset:
                if frame["time"] not in times:
                    continue
                for line in ocr.get(frame["file"], [])[:3]:
                    x, y, w, h = line["box"]
                    cw, ch = line["canvas"]
                    observed.append(
                        f"{line['text'][:48]} centered at {round(100 * (x + w / 2) / cw)}% from left, {round(100 * (y + h / 2) / ch)}% from top"
                    )
            prompt = (
                "Use one short sentence per field, at most four layers. Cite geometry only when measured. A single frame does not establish animation. Observed text boxes "
                + str(observed)[:440]
                + ". "
                f"Ordered frame times in ms {times}. Describe foreground, background, layout, subject, lighting, framing, actions, text and animation only where visible. Infer a possible purpose and back-to-front layers. Give practical steps using original assets. Transcript evidence: "
                + speech
            )
            out[key] = dict(
                description=local.ask(prompt, pics, Description).model_dump(),
                times=times,
                language=opt.report,
                configuration=configuration,
            )
            write(p / FILES["vision"], out)
            done += 1
            progress(stage, done, total)
    return out


def layer_category(layer, index):
    label = layer.casefold()
    for group, words in {
        "Fonts": (
            "editable type",
            "title",
            "text",
            "caption",
            "subtitle",
            "शीर्षक",
            "मजकूर",
        ),
        "Icons": ("icon", "आइकन", "चिह्न"),
        "Animations": ("animation", "animated", "motion graphic", "एनिमेशन"),
        "Visual effects": ("glow", "blur", "particle", "flare", "vignette", "चमक"),
        "Footage": ("footage", "video", "b-roll", "वीडियो", "व्हिडिओ"),
        "Backgrounds": ("background", "backdrop", "पृष्ठभूमि", "पार्श्वभूमी"),
        "Graphics": ("chart", "illustration", "diagram", "map", "graphic", "overlay"),
    }.items():
        if any(term in label for term in words):
            return group
    return "Footage" if not index else "Graphics"


def asset(scene, no, category, description, position, colors, ratio):
    motion = (
        "Match the measured motion intervals in "
        + scene.scene_id
        + " where present. Keep still otherwise."
    )
    palette = ", ".join(colors[:3]) or "choose contrasting colors"
    prompt = f"Create original {category.lower()} for {ratio}. {description}. Placement {position}. Palette {palette}. Use a distinct subject and layout. Leave caption space."
    if category == "Fonts":
        font = (
            scene.typography[0]["font"]
            if scene.typography and description == "Editable type"
            else "a licensed sans serif"
        )
        prompt = f"Set new wording in {font} at {position}. Test the glyphs and line breaks at {ratio}. Keep text editable. Palette {palette}."
        description += " · " + font
    return dict(
        id=f"{scene.scene_id}-{no:02}",
        scene_id=scene.scene_id,
        start=scene.start_time_ms,
        end=scene.end_time_ms,
        category=category,
        description=description,
        position=position,
        aspect=ratio,
        colors=colors,
        image_prompt=prompt,
        video_prompt=prompt + " " + motion,
        motion_prompt=motion,
        negative_prompt="No copied logos, watermarks, protected characters or reference lettering.",
        keywords=category + " " + description[:60],
        format={
            "Backgrounds": "PNG",
            "Fonts": "OTF / TTF",
            "Footage": "MP4",
            "Animations": "MOV / SVG",
            "Visual effects": "MOV with alpha",
            "Sound effects": "WAV",
        }.get(category, "SVG"),
        license="Use original or appropriately licensed material. Record the license before publication.",
        kind="Suggested recreation parameter",
    )


def compose(p):
    meta = get(p, "metadata")
    bounds = get(p, "scenes", [0, meta["duration_ms"]])
    refs = get(p, "frames", [])
    words = get(p, "transcription", [])
    ocr = get(p, "ocr", {})
    color = get(p, "color", {})
    motion = get(p, "motion", [])
    sound = get(p, "sound", {})
    visiondata = get(p, "vision", {})
    notes = read(p / "visual-script/notes.json", {})
    manual = read(p / "scenes/manual.json", [])
    result = []
    for n, (a, b) in enumerate(zip(bounds, bounds[1:])):
        scene = Scene(
            scene_id=f"S{n + 1:03}",
            start_time_ms=a,
            end_time_ms=b,
            duration_ms=b - a,
            method="Manual"
            if a in manual
            else ("PySceneDetect content change" if n else "Start of file"),
            notes=notes.get(str(a), ""),
        )
        fs = [x for x in refs if a <= x["time"] < b]
        scene.reference_frames = fs
        scene.transcript_segments = speech_slice(words, a, b)
        scene.audio_analysis = overlap(sound.get("events", []), a, b)
        tracks = overlap(motion, a, b)
        key = f"{a}-{b}"
        ai = visiondata.get(key, {})
        palette = []
        scene.evidence = (
            [f"frame:{x['time']}" for x in fs]
            + [f"speech:{i['start']}" for i in scene.transcript_segments]
            + [f"audio:{i['start']}" for i in scene.audio_analysis]
        )

        def finding(text, sources, kind="Measured", uncertainty=""):
            return Finding(
                text=text, kind=kind, sources=sources, uncertainty=uncertainty
            )

        def suggest(text):
            return finding(text, [], "Suggested recreation parameter")

        def layer(name, position="Full canvas", size=None, animation=None):
            scene.estimated_layers.append(
                dict(
                    kind="Suggested recreation parameter",
                    name=name,
                    position=position,
                    dimensions=size,
                    start=a,
                    end=b,
                    animation=animation or "Hold unless evidence indicates motion",
                    opacity=None,
                    rotation=None,
                    scale=None,
                    method="Build separately with original assets. Verify placement against the cited frame.",
                )
            )

        if fs:
            mid = fs[len(fs) // 2]
            sample = color.get(mid["file"], {})
            scene.color_palette = sample.get("palette", [])
            scene.grading = sample.get("grading", {})
            palette = [x["hex"] for x in scene.color_palette]
            if palette:
                scene.visual_description.append(
                    finding(
                        "Mid-scene palette "
                        + ", ".join(palette[:3])
                        + f". Dominant cluster covers {scene.color_palette[0]['percent']}% of the sampled pixels.",
                        ["frame:" + str(mid["time"])],
                    )
                )
                scene.recreation_instructions.append(
                    suggest(
                        f"Use {palette[0]} as a palette anchor. Set the tonal range near {scene.grading['shadows']}–{scene.grading['highlights']} on an 8-bit luma scale. Check legibility before applying a grade."
                    )
                )
        if ai:
            d = Description.model_validate(ai["description"])
            sources = ["frame:" + str(i) for i in ai["times"]]
            for text in [d.composition, d.action]:
                scene.visual_description.append(
                    finding(
                        text,
                        sources,
                        "AI-inferred",
                        "Check text position against the measured OCR boxes in Typography."
                        if fs and any(ocr.get(frame["file"]) for frame in fs)
                        else "Compare with the cited frames.",
                    )
                )
            scene.camera_analysis.append(finding(d.camera, sources, "AI-inferred"))
            for text in [d.graphics, d.purpose]:
                scene.inferred_elements.append(finding(text, sources, "AI-inferred"))
            for name in d.layers:
                layer(name, "Verify against sampled frames")
            scene.recreation_instructions.append(suggest(d.instructions))
        elif meta["video"]:
            scene.limitations.append(
                "Scene semantics, hidden layers and subject identities unknown. No validated local vision result."
            )
        if not scene.estimated_layers and fs:
            layer("Original base footage", size=[meta["width"], meta["height"]])
        previous = None
        last_boxes = []
        for x in fs:
            t = x["time"]
            lines = ocr.get(x["file"], [])
            signature = " ".join(l["text"] for l in lines)
            boxes = [(l["box"], l.get("accent_index")) for l in lines]
            if signature != previous and (signature or previous) or boxes != last_boxes:
                scene.visual_events.append(
                    dict(
                        start=t,
                        end=t,
                        kind="Directly observed",
                        event="Text sampled: " + signature
                        if signature
                        else "Text no longer detected",
                        source=f"frame:{t}",
                    )
                )
                for l in lines:
                    scene.typography.append(dict(l, time=t))
            previous = signature
            last_boxes = boxes
        if scene.typography:
            first = scene.typography[0]
            x, y, w, h = first["box"]
            cw, ch = first["canvas"]
            position = f"{100 * x / cw:.1f}% left, {100 * y / ch:.1f}% top"
            layer("Editable type", position, [w, h])
            for line in scene.typography[1:]:
                if line["time"] != first["time"]:
                    break
                lx, ly, lw, lh = line["box"]
                layer(
                    "Editable type",
                    f"{100 * lx / cw:.1f}% left, {100 * ly / ch:.1f}% top",
                    [lw, lh],
                )
            scene.recreation_instructions.append(
                suggest(
                    f"Place original wording at {position}. Try {first['font']} with glyph height {100 * h / ch:.1f}% of frame height, sampled foreground {first['color']}. Match line breaks by eye."
                )
            )
            scene.observed_elements = [
                dict(kind="Directly observed", text=i["text"], time=i["time"])
                for i in scene.typography
            ]
        for ev in tracks:
            if not ev.get("candidate"):
                continue
            item = dict(
                ev,
                event=ev["candidate"],
                interpretation="Possible cause only. Screen-space movement can also be subject motion.",
            )
            scene.visual_events.append(item)
            scene.evidence.append(f"motion:{ev['start']}")
            if "scale" in ev and ev["candidate"] in [
                "Zoom-like motion",
                "Horizontal movement",
                "Vertical movement",
            ]:
                anim = dict(
                    item,
                    suggestion=dict(
                        kind="Suggested recreation parameter",
                        easing="Linear between these samples. Refine after comparing intermediate frames.",
                        keyframes=[
                            dict(time=ev["start"], x=0, y=0, scale=1, rotation=0),
                            dict(
                                time=ev["end"],
                                x=ev["dx"],
                                y=ev["dy"],
                                scale=ev["scale"],
                                rotation=ev["rotation"],
                            ),
                        ],
                    ),
                )
                scene.motion_graphics.append(anim)
            if ev["candidate"] == "Brightness transition":
                scene.visual_effects.append(
                    finding(
                        f"Luma changed {ev['luma_change']:+.1f} units. Compare adjacent frames before using an exposure ramp.",
                        [f"motion:{ev['start']}"],
                    )
                )
        if scene.motion_graphics:
            mv = max(
                scene.motion_graphics,
                key=lambda v: (
                    abs(v["scale"] - 1) + abs(v["dx"]) / v["sample_canvas"][0]
                ),
            )
            scene.camera_analysis.append(
                finding(
                    f"Tracked displacement ({mv['dx']}, {mv['dy']}) px on {mv['sample_canvas']} samples, scale ×{mv['scale']}, rotation {mv['rotation']}°. Camera origin unknown.",
                    [f"motion:{mv['start']}"],
                )
            )
        scene.visual_events.extend(scene.audio_analysis)
        enrich(scene, tracks, sound)
        scene.editing_techniques.append(
            finding(f"{scene.method}. Duration {stamp(b - a)}.", [f"interval:{a}-{b}"])
        )
        scene.recreation_instructions.append(
            suggest(
                f"Allocate {stamp(b - a)} for this beat. Align the new narration to the visible change points. "
                + (
                    "Check for a cut into the next beat."
                    if n < len(bounds) - 2
                    else "Leave room for a closing hold."
                )
            )
        )
        if meta["video"]:
            for i, l in enumerate(scene.estimated_layers):
                typ = layer_category(l["name"], i)
                req = asset(
                    scene, i + 1, typ, l["name"], l["position"], palette, meta["aspect"]
                )
                req["dimensions"] = l["dimensions"] or [meta["width"], meta["height"]]
                req["dimension_basis"] = (
                    "Layer estimate" if l["dimensions"] else "Suggested project canvas"
                )
                l["asset"] = req["id"]
                scene.asset_requirements.append(req)
        if sound:
            sound_assets(scene, sound, meta["duration_ms"])
        if not scene.transcript_segments:
            scene.limitations.append("No transcribed speech in this interval.")
        if not fs:
            scene.limitations.append("No sampled video frame.")
        scene.limitations.append(
            "Event times reflect sampling. Layer order, font matches and easing are reconstruction suggestions."
        )
        result.append(scene.model_dump())
    return result


def profile(scenes, sound, words=None):
    durations = [s["duration_ms"] for s in scenes]
    from collections import Counter

    colors = Counter(c["hex"] for s in scenes for c in s["color_palette"])
    text = [i for s in scenes for i in s["typography"]]
    motion = Counter(v["event"] for s in scenes for v in s["motion_graphics"])
    return dict(
        scene_count=len(scenes),
        mean_scene_ms=round(sum(durations) / len(scenes)),
        palette=list(dict(colors.most_common(8))),
        font_suggestions=sorted({x["font"] for x in text}),
        caption_changes=len({x["time"] for x in text}),
        caption_candidates=dict(
            Counter(c["candidate"] for s in scenes for c in s.get("caption_styles", []))
        ),
        motion=dict(motion),
        transition_methods=dict(Counter(s["method"] for s in scenes)),
        pulse_estimate_bpm=sound.get("estimated_bpm"),
        opening_changes=sum(1 for s in scenes if s["start_time_ms"] < 3000),
        speech_words_per_minute=round(
            60000
            * sum(
                len(z["text"].split())
                for s in scenes
                for z in s["transcript_segments"]
                if z.get("partial") or s["start_time_ms"] <= z["start"]
            )
            / sum(durations)
        ),
        storytelling=story(scenes),
        voiceover=vocal_pacing(words, sum(durations), sound.get("events", [])),
        limitations="OCR includes titles. Changes and pacing are not viewer retention data.",
    )


def run_analysis(p, opt):
    meta = get(p, "metadata")
    requested = set(
        opt.modules
        if opt.fill_missing
        else {
            "Quick": "metadata audio transcription scenes frames ocr color vision script".split(),
            "Professional": STAGES[:-1],
            "Deep": STAGES,
            "Custom": opt.modules,
        }[opt.mode]
    )
    requested.update(opt.force)
    if not requested.issubset(STAGES):
        raise ValueError("Unknown module")
    for stage in reversed(STAGES):
        if stage in requested:
            requested.update(deps.get(stage, []))
    requested.intersection_update(applicable(meta))
    manifest = p / "metadata/status.json"
    status = read(manifest, {})
    errors = {}
    if opt.translate:
        if not (p / FILES["audio"]).exists():
            M.extract(p, meta)
        M.transcribe(p, meta, opt)
        return {}
    for step in STAGES:
        if step not in requested:
            continue
        path = p / FILES[step]
        key = dict(
            transcription=[opt.language, opt.model, opt.diarize]
            + ([opt.vocabulary.strip()] if opt.vocabulary.strip() else [])
            + ([] if opt.hindi_script else [{"hindi_script": False}]),
            frames=[opt.sampling, opt.mode],
            motion=["motion-v2", opt.mode],
            **VERSIONS,
            vision=[opt.report, opt.runtime, opt.ollama, opt.mode, opt.sampling],
        ).get(step, True)
        if (
            step not in opt.force
            and current(p, step, status)
            and (
                opt.fill_missing or step == "metadata" or status[step].get("key") == key
            )
        ):
            continue
        if any(
            d in errors
            for d in deps.get(step, [])
            if d in ("frames", "scenes", "audio", "script")
        ):
            errors[step] = "Required input unavailable"
            continue
        progress(step.title())
        try:
            if step == "metadata":
                data = meta
            elif step == "audio":
                M.extract(p, meta)
                data = None
            elif step == "transcription":
                data = M.transcribe(p, meta, opt)
            elif step == "scenes":
                data = M.cuts(p, meta) if meta["video"] else [0, meta["duration_ms"]]
            elif step == "frames":
                data = M.sample(p, meta, get(p, "scenes"), opt)
            elif step == "ocr":
                data = M.ocr(p, get(p, "frames"), opt)
            elif step == "color":
                data = M.colors(p, get(p, "frames"))
            elif step == "motion":
                data = M.motion(p, meta, get(p, "scenes"), opt)
            elif step == "sound":
                data = M.sound(p, meta)
            elif step == "vision":
                data = vision(p, opt)
            elif step == "script":
                data = compose(p)
                write(
                    p / "style-profile/profile.json",
                    profile(data, get(p, "sound", {}), get(p, "transcription", [])),
                )
            elif step == "assets":
                data = [x for s in get(p, "script") for x in s["asset_requirements"]]
            elif step == "blueprint":
                from .production import blueprint

                brief = Brief(**read(p / "recreation/input.json", {}))
                data = blueprint(p, brief)
            elif step == "skills":
                from .production import SKILLS, skill_files

                data = SKILLS
                sample = get(p, "script")[0]
                for name in SKILLS:
                    for file, body in skill_files(p, name, sample).items():
                        dest = p / "ai-skills" / file
                        dest.parent.mkdir(exist_ok=True, parents=True)
                        dest.write_text(body)
            if data is not None:
                write(path, data)
            status[step] = dict(key=key, completed=time.time())
            for child, parents in deps.items():
                if step in parents and child in status:
                    status.pop(child)
            if step in (
                "ocr",
                "transcription",
                "frames",
                "motion",
                "sound",
                "color",
                "vision",
                "scenes",
            ):
                for k in ("script", "assets", "blueprint", "skills"):
                    status.pop(k, None)
            if step == "transcription":
                status.pop("sound", None)
            if step == "scenes":
                status.pop("vision", None)
        except Exception as ex:
            if not isinstance(ex, ValueError):
                traceback.print_exc()
            errors[step] = str(ex)[:750] or type(ex).__name__
            status[step] = dict(error=errors[step])
        write(manifest, status)
    return errors
