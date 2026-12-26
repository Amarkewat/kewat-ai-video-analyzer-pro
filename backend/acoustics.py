"""Interpret short-window levels on a mixed track. No source separation."""

from statistics import median
import numpy as np

from .core import stamp


def edge_fades(levels, when):
    # Look for a sustained ramp at a track edge. Ignore digital silence
    # followed by an abrupt attack and speech with many level reversals.
    out = []
    active = np.flatnonzero(levels > -60)
    if len(active) < 16:
        return out
    for reverse, label in [(False, "Fade-in"), (True, "Fade-out")]:
        i = int(active[-1] if reverse else active[0])
        values = levels[: i + 1][::-1] if reverse else levels[i:]
        if (len(levels) - 1 - i if reverse else i) > 20:
            continue
        for n in (60, 40, 30, 20, 16):
            if len(values) < n:
                continue
            trend = np.median(values[:n].reshape(-1, 2), axis=1)
            steps = np.diff(trend)
            if (
                trend[-1] - trend[0] < 12
                or np.min(trend) < -60
                or np.mean(steps > 0) < 0.75
                or np.min(steps) < -2.5
                or max(steps) > 0.6 * (trend[-1] - trend[0])
            ):
                continue
            a, b = (i - n + 1, i + 1) if reverse else (i, i + n)
            change = float(trend[-1] - trend[0]) * (-1 if reverse else 1)
            out.append(
                dict(
                    kind="Measured",
                    event="Sustained level ramp",
                    start=when(a),
                    end=when(b),
                    duration_ms=when(b) - when(a),
                    change_db=round(change, 1),
                    candidate=label,
                    uncertainty="The entire mix changes level. An editorial fade is only one possible cause.",
                    suggestion="Try a gain ramp on the replacement audio and listen for clipped speech.",
                )
            )
            break
    return out


def vocal_pacing(words, duration, events):
    if not words:
        return {}
    spans = []
    for seg in sorted(words, key=lambda s: s["start"]):
        if not spans or seg["start"] > spans[-1][1]:
            spans.append([seg["start"], seg["end"]])
        else:
            spans[-1][1] = max(spans[-1][1], seg["end"])
    total = sum(b - a for a, b in spans)
    count = sum(len(s["text"].split()) for s in words)
    if not total or not count:
        return {}
    gaps = [
        (end, start)
        for (_, end), (start, _) in zip(spans, spans[1:])
        if start - end >= 250
    ]
    pauses = [end - a for a, end in gaps]
    quiet = [e for e in events if e["event"].startswith("Silence")]
    rate = round(count * 60000 / total)
    gap = round(median(pauses)) if pauses else None
    return dict(
        kind="Measured",
        transcript_words=count,
        transcript_coverage_percent=round(100 * total / duration, 1),
        words_per_minute_in_segments=rate,
        median_segment_ms=round(median(s["end"] - s["start"] for s in words)),
        gaps_over_250_ms=len(gaps),
        median_gap_ms=gap,
        silent_intervals=len(quiet),
        longest_gaps=[
            dict(start=a, end=b, duration_ms=b - a)
            for a, b in sorted(gaps, key=lambda g: g[0] - g[1])[:5]
        ],
        recording_suggestion=f"Rehearse original lines around {rate} words per minute during speech."
        + (
            f" Try {gap} ms between phrases where the demonstration needs space."
            if gap
            else " Leave room at visual changes."
        ),
        limitation="Word counts use whitespace and recognition timestamps. Segment gaps may contain music or untranscribed speech. Vocal identity and isolated voice energy are unknown.",
    )


def sound_assets(scene, sound, duration):
    def cue(code, category, description, prompt, start, end, keywords, refs):
        scene.asset_requirements.append(
            dict(
                id=f"{scene.scene_id}-{code}",
                scene_id=scene.scene_id,
                start=start,
                end=end,
                category=category,
                description=description,
                audio_prompt=prompt,
                keywords=keywords,
                format="WAV",
                license="Use an original recording or a licensed track. Keep the license with the project.",
                kind="Suggested recreation parameter",
                sources=refs,
                uncertainty="Optional replacement based on the mixed track. Check by ear before adding a new layer.",
            )
        )

    beats = sound.get("beat_candidates_ms", [])
    bpm = sound.get("estimated_bpm")
    if scene.start_time_ms == 0 and bpm and len(beats) >= 8:
        cue(
            "BED",
            "Music",
            f"Project-wide instrumental bed near {bpm:g} BPM",
            f"Audition an original {duration / 1000:g} second instrumental bed near {bpm:g} BPM. Keep it sparse during narration. Check the pulse by ear since speech can also drive the estimate.",
            0,
            duration,
            f"instrumental minimal {round(bpm)} bpm",
            [f"pulse:{t}" for t in beats[:3]],
        )
    anchors = set(
        e["start"]
        for e in scene.visual_events
        if e["event"].startswith(
            ("Text sampled", "Brightness transition", "Composition change")
        )
    )
    if scene.start_time_ms:
        anchors.add(scene.start_time_ms)
    if not anchors:
        return
    # One candidate per reveal. Ordinary narration can produce hundreds of onsets.
    candidates = [
        e
        for e in scene.audio_analysis
        if e["event"] == "Transient onset"
        and e.get("candidate") != "Onset during speech"
        and e.get("rise_db", 0) >= 6
        and scene.start_time_ms <= e["start"] < scene.end_time_ms
    ]
    last = -1000
    for e in candidates:
        t = e["start"]
        if t - last < 800:
            continue
        near = min(anchors, key=lambda i: abs(t - i))
        if abs(near - t) > 120:
            continue
        effect = {
            "Bright click": "soft click",
            "Low-frequency impact": "muted low hit",
        }.get(e.get("candidate"), "short accent")
        cue(
            f"FX{t}",
            "Sound effects",
            f"Optional {effect} at {stamp(t)}",
            f"Record a {effect} for the change at {stamp(near)}. The onset at {stamp(t)} rose {e['rise_db']:g} dB above the preceding window median. Check the attack under narration and shorten any distracting tail.",
            t,
            e["end"],
            effect + " transition",
            [f"audio:{t}", f"visual:{near}"],
        )
        last = t


def mix_dips(level, spans, when, offset):
    """Look for a low-band dip under speech bracketed by similar level gaps."""
    dips = []
    for i, seg in enumerate(spans):
        a = (seg["start"] - offset) // 50
        b = (seg["end"] - offset) // 50
        if a < 10 or b + 10 > len(level) or b - a < 12:
            continue
        if i and spans[i - 1]["end"] > seg["start"] - 500:
            continue
        if i + 1 < len(spans) and spans[i + 1]["start"] < seg["end"] + 500:
            continue
        left, mid, right = level[a - 10 : a], level[a + 1 : b - 1], level[b : b + 10]
        before, after = map(float, (np.median(left), np.median(right)))
        if (
            min(before, after) < -52
            or abs(before - after) > 3
            or max(np.std(left), np.std(right)) > 3
        ):
            continue
        change = min(before, after) - np.percentile(mid, 70)
        if change >= 5 and np.median(mid) > -85:
            dips.append(
                dict(
                    kind="Measured",
                    event="Low-band level dip during speech",
                    candidate="Possible ducking",
                    start=when(a),
                    end=when(b),
                    duration_ms=when(b) - when(a),
                    change_db=-round(float(change), 1),
                    uncertainty="The 40–120 Hz band fell and recovered. Music, speech and other sound sources overlap.",
                    suggestion="Audition a gentle gain reduction under narration on the licensed background track.",
                )
            )
    return dips


def sweeps(level, hz, when):
    sounds = []
    skip = 0
    for i in range(0, len(level) - 19, 4):
        if i < skip:
            continue
        y = level[i : i + 20]
        c = hz[i : i + 20]
        if min(y) < -55 or y[-1] - y[0] < 8 or c[-1] - c[0] < 550:
            continue
        if (np.diff(y) >= -0.75).mean() < 0.8 or (np.diff(c) >= -40).mean() < 0.78:
            continue
        sounds.append(
            dict(
                start=when(i),
                end=when(i + 20),
                duration_ms=when(i + 20) - when(i),
                kind="Measured",
                event="Rising brightness and level",
                candidate="Riser",
                change_db=round(float(y[-1] - y[0]), 1),
                uncertainty="A rising musical or vocal note can create the same sweep.",
                suggestion="Try a subtle rising accent leading into a reveal.",
            )
        )
        skip = i + 20
    return sounds
