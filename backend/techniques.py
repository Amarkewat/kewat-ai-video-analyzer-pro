"""Conservative candidate extraction from time-aligned measurements."""

import math

from .core import Finding, stamp
from .patterns import caption_rules, motion_runs, highlight_runs, effect_runs


def enrich(scene, tracks, sound):
    # A candidate is a practical suggestion. The measurements are kept separately.
    def event(a, b, title, why, direction, collection):
        ref = f"interval:{a}-{b}"
        scene.evidence.append(ref)
        scene.visual_events.append(
            dict(
                start=a,
                end=b,
                kind="Suggested recreation parameter",
                event=title,
                source=ref,
                reason=why,
            )
        )
        collection.append(
            Finding(
                kind="Suggested recreation parameter",
                text=f"{stamp(a)}–{stamp(b)} · {title}. {why} {direction}",
                sources=[ref],
                uncertainty="The original cause cannot be determined from a flattened video.",
            )
        )

    a, b = scene.start_time_ms, scene.end_time_ms
    ticks = sound.get("beat_candidates_ms", [])
    if ticks and a > 0:
        nearest = min(ticks, key=lambda x: abs(x - a))
        if abs(nearest - a) <= 100:
            event(
                a,
                min(a + 100, b),
                "Potential pulse-aligned cut",
                f"The closest pulse candidate is {abs(nearest - a)} ms from the boundary.",
                "Check against a licensed replacement track.",
                scene.editing_techniques,
            )
    if scene.transcript_segments and scene.transcript_segments[0]["start"] < a:
        event(
            a,
            min(b, scene.transcript_segments[0]["end"]),
            "Speech bridge",
            "A transcript segment crosses the visual cut.",
            "Maintain voice continuity across the cutaway.",
            scene.editing_techniques,
        )
    deltas = []
    for i, tr in enumerate(tracks):
        if tr.get("candidate") == "Near-static image":
            if tr["end"] - tr["start"] >= 700:
                event(
                    tr["start"],
                    tr["end"],
                    "Possible hold",
                    "Consecutive sampled images changed very little.",
                    "Hold the original replacement still while narration continues.",
                    scene.editing_techniques,
                )
        if (
            i
            and tr["end"] - tracks[i - 1]["start"] <= 450
            and abs(tr["luma_change"]) > 28
            and tr["luma_change"] * tracks[i - 1]["luma_change"] < -750
        ):
            event(
                tracks[i - 1]["start"],
                tr["end"],
                "Brief brightness reversal",
                "Two opposing luminance changes were measured.",
                "Compare adjacent frames before adding a subtle exposure pulse.",
                scene.visual_effects,
            )
        v = tr["luma_change"]
        if abs(v) >= 3 and (not deltas or v * deltas[-1]["luma_change"] > 0):
            deltas.append(tr)
        else:
            deltas = [tr] if abs(v) >= 3 else []
        if len(deltas) >= 3 and abs(sum(d["luma_change"] for d in deltas)) >= 40:
            event(
                deltas[0]["start"],
                tr["end"],
                "Fade-like change",
                "Mean frame brightness shifted consistently across at least three measurements.",
                "Try a gradual " + ("lift" if v > 0 else "drop") + " in exposure.",
                scene.editing_techniques,
            )
            deltas = []
    last = {}
    for line in scene.typography:
        w, h = line["canvas"]
        x, y, bw, bh = line["box"]
        line.update(
            relative_box=[round(t, 4) for t in (x / w, y / h, bw / w, bh / h)],
            alignment_hint="center"
            if abs((x + bw / 2) / w - 0.5) < 0.08
            else "left"
            if (x + bw / 2) < w / 2
            else "right",
            suggested_height_px=bh,
            font_match="Suggested only. Exact weight, stroke and shadow unknown.",
        )
        key = line["text"].lower().strip()
        old = last.get(key)
        if (
            old
            and 0 < line["time"] - old["time"] <= 1200
            and old["canvas"] == line["canvas"]
        ):
            u, v, ow, oh = old["box"]
            if math.hypot(x - u, y - v) > 6 or abs(bh - oh) > 3:
                scene.motion_graphics.append(
                    dict(
                        kind="Measured",
                        event="Matching OCR text boxes",
                        start=old["time"],
                        end=line["time"],
                        text=line["text"],
                        sample_canvas=[w, h],
                        initial_box=old["box"],
                        final_box=line["box"],
                        dx=x - u,
                        dy=y - v,
                        scale=round(bh / max(oh, 1), 2),
                        uncertainty="Separate occurrences of the same text can resemble a moving title.",
                        suggestion=dict(
                            kind="Suggested recreation parameter",
                            easing="Use linear interpolation as a starting point.",
                            keyframes=[
                                dict(time=old["time"], box=old["box"]),
                                dict(time=line["time"], box=line["box"]),
                            ],
                        ),
                    )
                )
        last[key] = line
    effect_runs(scene, tracks, event)
    caption_rules(scene)
    highlight_runs(scene)
    motion_runs(scene)
    for style in scene.caption_styles:
        event(
            style["start"],
            style["end"],
            "Possible " + style["candidate"].lower(),
            f"Observed {style['changes']} caption changes.",
            style["instructions"],
            scene.editing_techniques,
        )
    for mv in scene.motion_graphics[:3]:
        w, h = mv["sample_canvas"]
        scene.recreation_instructions.append(
            Finding(
                kind="Suggested recreation parameter",
                text=f"Between {stamp(mv['start'])} and {stamp(mv['end'])}, try an offset of {100 * mv['dx'] / w:+.1f}% horizontally and {100 * mv['dy'] / h:+.1f}% vertically, scaling to {100 * mv['scale']:.1f}%. Compare the result with both samples before choosing an easing curve.",
                sources=[f"interval:{mv['start']}-{mv['end']}"],
            )
        )
    scene.visual_events.sort(key=lambda x: x["start"])


def speech_slice(words, a, b):
    """Use timed words when a transcript interval spans a visual cut."""
    out = []
    for entry in words:
        if entry["end"] <= a or entry["start"] >= b:
            continue
        if (
            (entry["start"] < a or entry["end"] > b)
            and entry.get("words")
            and not entry.get("edited")
        ):
            tokens = [w for w in entry["words"] if a <= w["start"] < b]
            if tokens:
                out.append(
                    {
                        **entry,
                        "text": " ".join(i["text"] for i in tokens),
                        "words": tokens,
                        "partial": True,
                    }
                )
                continue
            if entry["words"][-1]["end"] >= entry["end"] - 100:
                continue
        out.append(entry)
    return out


def story(scenes):
    speech = [
        z
        for s in scenes
        for z in s["transcript_segments"]
        if z.get("partial") or z["start"] >= s["start_time_ms"]
    ]
    opening = " ".join(x["text"] for x in speech if x["start"] < 3000)
    total = scenes[-1]["end_time_ms"]
    pauses = [
        e
        for s in scenes
        for e in s["audio_analysis"]
        if "Silence" in e["event"] and e["start"] >= s["start_time_ms"]
    ]
    cta = [
        x["start"]
        for x in speech
        if any(
            word in x["text"].lower()
            for word in [
                "subscribe",
                "follow",
                "comment",
                "click",
                "सब्सक्राइब",
                "शेयर",
                "टिप्पणी",
            ]
        )
    ]
    return dict(
        opening_speech_segments=opening[:320],
        possible_cta_segment_ms=cta,
        measured_pauses=len(pauses),
        longest_pause_ms=max([p["end"] - p["start"] for p in pauses], default=0),
        scene_changes_per_min=round((len(scenes) - 1) * 60000 / total, 2),
        suggested_recording="Record an original script. Align significant pauses with concept changes and leave room to read each new title.",
        suggestion="Review the first three seconds for a visible payoff. Keep demonstrations readable before introducing a new step.",
    )
