"""Rules for reusable text treatments and sampled screen-space motion."""

import math
from collections import Counter
from statistics import median

from .core import Finding, stamp


def caption_rules(scene):
    # Pick at most one lower-third line per frame. A stationary footer or
    # fluctuating OCR boxes must not count as successive caption changes.
    states = []
    for line in scene.typography:
        x, y, w, h = line["relative_box"]
        if y < 0.55 or h < 0.018 or not line["text"].strip():
            continue
        if states and line["time"] == states[-1]["time"]:
            if w * h > math.prod(states[-1]["relative_box"][2:]):
                states[-1] = line
            continue
        states.append(line)

    runs = []
    for line in states:
        if runs:
            prev = runs[-1][-1]
            dt = line["time"] - prev["time"]
            if (
                dt <= 2400
                and abs(line["relative_box"][1] - prev["relative_box"][1]) <= 0.08
            ):
                runs[-1].append(line)
                continue
        runs.append([line])
    for run in runs:
        changes = [
            v
            for i, v in enumerate(run)
            if i == 0 or v["text"].casefold() != run[i - 1]["text"].casefold()
        ]
        if len({v["text"].casefold() for v in changes}) < 3:
            continue
        gaps = [b["time"] - a["time"] for a, b in zip(changes, changes[1:])]
        times = [v["time"] for v in changes]
        text = [v["text"].strip().casefold() for v in changes]
        count = sum(b.startswith(a) for a, b in zip(text, text[1:]))
        style = "Phrase captions"
        action = "Replace each phrase at a natural speech boundary."
        if count >= 0.75 * len(gaps) and median(gaps) <= 700:
            style = "Progressive text reveal"
            action = "Reveal the phrase in short increments. Compare intermediate frames before choosing a mask or a typewriter effect."
        elif median(gaps) <= 850 and all(len(s.split()) == 1 for s in text):
            style = "Word-by-word captions"
            action = (
                "Place each word on its own cue and align it with the recorded voice."
            )
        height = round(100 * median(v["relative_box"][3] for v in run), 1)
        top = round(100 * median(v["relative_box"][1] for v in run), 1)
        align = Counter(v["alignment_hint"] for v in run).most_common(1)[0][0]
        gap = round(median(gaps))
        rule = f"{action} Try {align} alignment at {top}% from the top with glyphs {height}% of frame height. Use {gap} ms between changes as a starting point."
        refs = [f"frame:{t}" for t in (times[0], times[len(times) // 2], times[-1])]
        scene.caption_styles.append(
            dict(
                kind="Suggested recreation parameter",
                candidate=style,
                start=times[0],
                end=times[-1],
                changes=len(gaps),
                median_interval_ms=gap,
                sources=refs,
                instructions=rule,
                uncertainty="Sampled lower-third text may include interface labels. Verify each cue against speech.",
            )
        )
        scene.recreation_instructions.append(
            Finding(
                kind="Suggested recreation parameter",
                text=f"{stamp(times[0])} · Possible {style.lower()}. {rule}",
                sources=refs,
            )
        )


def motion_runs(scene):
    """Fit simple curves to consecutive transforms, without crossing a cut or reversal."""
    runs = []
    for mv in scene.motion_graphics:
        axis = {
            "Horizontal movement": "dx",
            "Vertical movement": "dy",
            "Zoom-like motion": "scale",
        }.get(mv["event"])
        if not axis:
            continue
        delta = mv[axis] - (1 if axis == "scale" else 0)
        key = (axis, delta > 0, mv["sample_canvas"])
        if not runs or key != runs[-1][0] or runs[-1][1][-1]["end"] != mv["start"]:
            runs.append((key, []))
        runs[-1][1].append(mv)
    for (axis, positive, _), run in runs:
        if len(run) < 4:
            continue
        a, b = run[0]["start"], run[-1]["end"]
        if b <= a:
            continue
        # Compose the transforms around the sample canvas centre.
        centre, rot, scale = 0j, 0, 1
        frames = [dict(time=a, dx=0, dy=0, scale=1, rotation=0)]
        for mv in run:
            theta = math.radians(mv["rotation"])
            centre = centre * mv["scale"] * complex(
                math.cos(theta), math.sin(theta)
            ) + complex(mv["dx"], mv["dy"])
            rot += mv["rotation"]
            scale *= mv["scale"]
            frames.append(
                dict(
                    time=mv["end"],
                    dx=round(centre.real, 2),
                    dy=round(centre.imag, 2),
                    scale=round(scale, 4),
                    rotation=round(rot, 2),
                )
            )
        change = frames[-1][axis] - frames[0][axis]
        if abs(change) < 0.001:
            continue
        samples = [
            ((f["time"] - a) / (b - a), (f[axis] - frames[0][axis]) / change)
            for f in frames[1:-1]
        ]
        curves = {
            "linear": lambda t: t,
            "ease-in": lambda t: t * t,
            "ease-out": lambda t: 2 * t - t * t,
            "ease-in-out": lambda t: t * t * (3 - 2 * t),
        }
        fits = sorted(
            (
                math.sqrt(sum((func(t) - v) ** 2 for t, v in samples) / len(samples)),
                label,
            )
            for label, func in curves.items()
        )
        error, name = fits[0]
        if error > 0.075 or fits[1][0] - error < 0.02:
            name = "Uncertain"
        direction = {
            "dx": ("left", "right"),
            "dy": ("up", "down"),
            "scale": ("zoom out", "zoom in"),
        }[axis][positive]
        keyframes = [frames[round(i * len(run) / 4)] for i in range(5)]
        hint = (
            "Match the sampled keyframes manually."
            if name == "Uncertain"
            else f"Start with {name} interpolation and check the intermediate keyframes."
        )
        run[0]["suggestion"]["sequence"] = dict(
            kind="Suggested recreation parameter",
            start=a,
            end=b,
            duration_ms=b - a,
            direction=direction,
            layer="Tracked image plane",
            easing=name,
            best_fit_rms_fraction=round(error, 4),
            intervals=len(run),
            keyframes=keyframes,
            instructions=hint,
            uncertainty="Tracked motion may follow the subject. The original curve and opacity are unknown.",
        )
        scene.recreation_instructions.append(
            Finding(
                kind="Suggested recreation parameter",
                text=f"{stamp(a)}–{stamp(b)} · Screen motion toward {direction} across {len(run)} samples. {hint}",
                sources=[f"motion:{a}", f"motion:{run[-1]['start']}"],
            )
        )


def highlight_runs(scene):
    """Require the same phrase and a moving color accent in successive samples."""
    groups = {}
    for line in scene.typography:
        mark = line.get("accent_index")
        if mark is None or line["relative_box"][1] < 0.45:
            continue
        groups.setdefault(line["text"].casefold(), []).append(line)
    for lines in groups.values():
        run = []
        for line in lines:
            if run:
                last = run[-1]
                if (
                    line["time"] - last["time"] > 1400
                    or abs(line["relative_box"][1] - last["relative_box"][1]) > 0.035
                    or line["accent_index"] < last["accent_index"]
                ):
                    run = []
                elif line["accent_index"] == last["accent_index"]:
                    continue
            run.append(line)
            if len(run) < 3:
                continue
            stamps = [x["time"] for x in run]
            refs = [f"frame:{t}" for t in stamps]
            rule = "Try a separate accent color for each spoken word. Match the visible highlight changes to the recorded voice."
            scene.caption_styles.append(
                dict(
                    candidate="Moving word highlight",
                    kind="Suggested recreation parameter",
                    start=stamps[0],
                    end=stamps[-1],
                    changes=len(run) - 1,
                    sources=refs,
                    median_interval_ms=round(
                        median(b - a for a, b in zip(stamps, stamps[1:]))
                    ),
                    instructions=rule,
                    samples=[
                        dict(
                            time=x["time"],
                            word=x["word_colors"][x["accent_index"]]["text"],
                            color=x["word_colors"][x["accent_index"]]["color"],
                        )
                        for x in run
                    ],
                    uncertainty="Color changes can come from the background. Verify speech synchronization before treating this as karaoke.",
                )
            )
            scene.recreation_instructions.append(
                Finding(kind="Suggested recreation parameter", text=rule, sources=refs)
            )
            break


def effect_runs(scene, tracks, event):
    last_end = {}

    def emit(start, end, title, reason, action):
        if start < last_end.get(title, 0):
            return
        last_end[title] = end
        event(start, end, title, reason, action, scene.visual_effects)

    for i, t in enumerate(tracks):
        if not i:
            continue
        prev = tracks[i - 1]
        a, b = prev["start"], t["end"]
        if t["start"] != prev["end"] or b - a > 900:
            continue
        initial = prev.get("sharpness_before", 0)
        low = prev.get("sharpness_after", 0)
        final = t.get("sharpness_after", 0)
        if (
            min(initial, final) > 90
            and low < min(initial, final) * 0.32
            and max(abs(prev["luma_change"]), abs(t["luma_change"])) < 12
        ):
            emit(
                a,
                b,
                "Blur and recovery",
                f"Edge variance changed from {initial:g} to {low:g} to {final:g} at similar brightness.",
                "Compare action and focus before adding a short blur pulse.",
            )
        x, y = prev.get("scale", 1), t.get("scale", 1)
        if x > 1.05 and y < 0.96 and abs(x * y - 1) < 0.055:
            emit(
                a,
                b,
                "Punch zoom candidate",
                f"Tracked scale rose by {(x - 1) * 100:.1f}% and then fell by {(1 - y) * 100:.1f}%.",
                "Set a scale peak at the middle sample and return toward the original framing.",
            )
        if i < 3:
            continue
        window = tracks[i - 3 : i + 1]
        if b - window[0]["start"] > 1050 or any(
            left["end"] != right["start"] for left, right in zip(window, window[1:])
        ):
            continue
        for axis, index in (("dx", 0), ("dy", 1)):
            values = [
                m.get(axis, 0) / max(1, m.get("sample_canvas", [1, 1])[index])
                for m in window
            ]
            if min(map(abs, values)) > 0.009 and all(
                u * v < 0 for u, v in zip(values, values[1:])
            ):
                emit(
                    window[0]["start"],
                    b,
                    "Shake candidate",
                    f"Tracked {axis} reversed direction three times within one shot.",
                    "Compare against handheld movement before keyframing short alternating offsets.",
                )
                break
