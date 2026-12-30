"""All timestamps use the original presentation clock, in milliseconds."""

import codecs
import csv
import hashlib
import io
import json
import math
import re
import subprocess
import tempfile
import wave
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

from .core import ff, progress, read, reserve, run, safe, source, write
from .models import locate

cv2.setNumThreads(1)


def extract(p, meta):
    reserve(meta["duration_ms"] * 32)
    dest = p / "audio/speech.wav"
    ff("-i", source(p), "-vn", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", dest)
    return dest


def speech_intervals(path, auto):
    """Favor quiet phrase boundaries so language detection can follow code switches."""
    with wave.open(str(path)) as audio:
        duration = audio.getnframes() // 16
        if duration <= 14000:
            return [(0, duration)]
        pauses = []
        while data := audio.readframes(16000 * 10):
            samples = np.frombuffer(data, dtype="<i2").astype(np.float32)
            frames = samples[: len(samples) // 320 * 320].reshape(-1, 320)
            pauses.extend(np.mean(frames**2, axis=1) < 250**2)
    changes = np.diff(np.array([False, *pauses, False], dtype=np.int8))
    points = [0]
    limit = 30000 if auto else 150000
    for begin, end in zip(np.where(changes == 1)[0], np.where(changes == -1)[0]):
        if end - begin < 10:
            continue
        cut = int(begin + end) * 10
        while cut - points[-1] > limit:
            points.append(points[-1] + limit)
        if cut - points[-1] >= (6200 if auto else 120000) and duration - cut > 2500:
            points.append(cut)
    while duration - points[-1] > limit:
        points.append(points[-1] + limit)
    points.append(duration)
    return list(zip(points, points[1:]))


def whisper_output(path):
    """Whisper byte tokens may split one UTF-8 character across JSON strings."""
    data = json.loads(
        path.read_bytes().decode("utf-8", "surrogateescape"), strict=False
    )
    for seg in data["transcription"]:
        tokens = seg.get("tokens", [])
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        for tok in tokens:
            raw = tok["text"].encode("utf-8", "surrogateescape")
            tok["text"] = decoder.decode(raw)
        if tokens:
            tokens[-1]["text"] += decoder.decode(b"", final=True)
        text = seg["text"].encode("utf-8", "surrogateescape").decode("utf-8", "replace")
        seg["text"] = text
        if "�" in text:
            seg["encoding_warning"] = True
    return data


def timed_words(tokens, start, end, origin, original):
    # Preserve pieces with missing timestamps inside a timed word. Do not
    # let an incomplete token stream replace valid speech at scene cuts.
    groups = []
    for tok in tokens:
        piece = tok["text"]
        if not groups or piece[:1].isspace():
            groups.append({"text": "", "spans": []})
        groups[-1]["text"] += piece
        span = tok.get("offsets", {})
        a, b = span.get("from", -1), span.get("to", -1)
        if 0 <= a < b:
            groups[-1]["spans"].append((a, b))
    words = []
    for g in groups:
        text = g["text"].strip()
        if not text:
            continue
        if not g["spans"]:
            return []
        a = max(start, origin + g["spans"][0][0])
        b = min(end, origin + g["spans"][-1][1])
        if a >= b:
            return []
        words.append(dict(start=a, end=b, text=text))
    if " ".join(w["text"] for w in words) != " ".join(original.split()):
        return []
    return words


def clean_speech(text):
    # Python word boundaries split vowel signs from letters in Devanagari.
    clean = re.sub(
        r"(?i)(?<![\wऀ-ॿ])(um+|uh+|erm+|हम्म|अं)(?![\wऀ-ॿ])[ ,]*", "", text
    ).strip()
    processed = re.sub(r"(?i)(?<![\wऀ-ॿ])([\wऀ-ॿ]+)(?:\s+\1)+(?![\wऀ-ॿ])", r"\1", clean)
    return processed, clean != text, processed != clean


HINDI_HINT = "हिंदी भाषा में साफ़ देवनागरी लिपि।"
ARABIC_SCRIPT = re.compile(
    r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufefc]"
)


def needs_hindi(data, opt):
    # Whisper can label Hindi correctly yet write the whole passage in Urdu.
    return (
        opt.hindi_script
        and not opt.translate
        and opt.language in ("auto", "hi", "ur")
        and (opt.language != "auto" or data["result"]["language"] in ("hi", "ur"))
        and any(ARABIC_SCRIPT.search(s["text"]) for s in data["transcription"])
    )


def hindi_decode(data, lo, hi, opt, recognize):
    """Retry only affected speech, using local weights and the original audio clock."""
    size = opt.model
    if size in ("base", "tiny") and locate("small"):
        size = "small"
    out = []
    segments = data["transcription"]
    i = 0
    while i < len(segments):
        seg = segments[i]
        i += 1
        if not ARABIC_SCRIPT.search(seg["text"]):
            out.append(seg)
            continue
        start = max(0, seg["offsets"]["from"])
        end = min(hi - lo, seg["offsets"]["to"])
        if end <= start:
            continue
        original = [seg["text"].strip()]
        # Group neighbouring phrases. Keep English runs and long pauses intact.
        while i < len(segments):
            following = segments[i]
            span = following["offsets"]
            if (
                not ARABIC_SCRIPT.search(following["text"])
                or span["from"] - end > 1000
                or span["to"] - start > 12000
            ):
                break
            end = min(hi - lo, max(end, span["to"]))
            original.append(following["text"].strip())
            i += 1

        retry = recognize(lo + start, lo + end, "hi", size, retry=True)
        corrected = []
        for part in retry["transcription"]:
            a, b = part["offsets"]["from"], min(part["offsets"]["to"], end - start)
            text = part["text"].strip()
            if b <= a or not text:
                continue
            # Whisper can echo the tail of its prompt before a short phrase.
            if not corrected:
                for prefix in (HINDI_HINT, "देवनागरी लिपि।", "लिपि।"):
                    if text.startswith(prefix):
                        text = text[len(prefix) :].strip()
                        part = dict(part, text=text, tokens=[], prompt_echo=True)
                        break
                if not text:
                    continue
            # A second pass starts at the group's origin, including token offsets.
            part = dict(
                part,
                offsets={"from": start + a, "to": start + b},
                decoder=size,
                language="hi",
                original="",
            )
            tokens = []
            for token in part.get("tokens", []):
                span = token.get("offsets", {})
                if span.get("from", -1) >= 0 and span.get("to", -1) > span["from"]:
                    token = dict(
                        token, offsets={k: span[k] + start for k in ("from", "to")}
                    )
                tokens.append(token)
            part["tokens"] = tokens
            corrected.append(part)
        text = " ".join(x["text"].strip() for x in corrected)
        if not re.search("[ऄ-हक़-ॡ]", text) or ARABIC_SCRIPT.search(text):
            raise ValueError(
                "Hindi recognition was inconclusive. Select multilingual Whisper small "
                "in Settings or disable Hindi (Devanagari) to keep original speech."
            )
        corrected[0]["original"] = " ".join(original)
        out.extend(corrected)
    return {**data, "transcription": out}


def transcribe(p, meta, opt):
    model = locate(opt.model)
    if not model:
        raise ValueError(
            "Install multilingual Whisper "
            + opt.model
            + " in Model Manager, or select an installed model."
        )
    if opt.model == "medium":
        import psutil

        if psutil.virtual_memory().available < 4 * 1024**3:
            raise ValueError("Close other apps or select a smaller speech model.")
    path = p / "audio/speech.wav"
    offset = meta.get("audio_offset_ms", 0)
    old = read(p / "transcription/segments.json", [])
    hints = opt.vocabulary.strip()
    version = "-" + hashlib.sha256(hints.encode()).hexdigest()[:16] if hints else ""
    intervals = speech_intervals(path, opt.language == "auto")
    if opt.segment is not None:
        item = old[opt.segment]
        intervals = [(max(0, item["start"] - offset), item["end"] - offset)]

    def recognize(a, b, language, size, retry=False):
        suffix = "-devanagari-v2" if retry else ""
        cached = (
            p
            / "transcription"
            / (
                f"{language}-{size}-{a}-{b}-{opt.translate}-{opt.diarize}{version}{suffix}.json"
            )
        )
        if cached.exists() and opt.segment is None and "transcription" not in opt.force:
            return read(cached)
        with tempfile.TemporaryDirectory(dir=p / "audio") as tmp:
            wav = Path(tmp) / "part.wav"
            stereo = bool(opt.diarize and meta["channels"] == 2)
            ff(
                "-ss",
                a / 1000,
                "-i",
                source(p) if stereo else path,
                "-t",
                (b - a) / 1000,
                "-ar",
                "16000",
                "-ac",
                2 if stereo else 1,
                wav,
            )
            args = [
                "whisper-cli",
                "-m",
                locate(size),
                "-f",
                wav,
                "-l",
                language,
                "-ojf",
                "-of",
                wav,
                "-t",
                "3",
                "-np",
            ]
            prompt = hints
            if retry:
                prompt = (HINDI_HINT + " " + hints).strip()
            if prompt:
                args += ["--prompt", prompt]
            if opt.translate:
                args += ["-tr"]
            if stereo:
                args += ["-di"]
            try:
                run(args, 900)
            except ValueError:
                run(args + ["-ng"], 900)
            decoded = whisper_output(Path(str(wav) + ".json"))
            write(cached, decoded)
            return decoded

    result = []
    for n, (lo, hi) in enumerate(intervals):
        progress("Whisper " + opt.model, n, len(intervals))
        # Suppress recognizer hallucinations on digitally silent source intervals.
        with wave.open(str(path)) as pcm:
            pcm.setpos(min(pcm.getnframes(), 16 * lo))
            samples = np.frombuffer(pcm.readframes(16 * (hi - lo)), dtype="<i2")
            if not samples.size or int(samples.max()) < 4 and int(samples.min()) > -4:
                continue
        data = recognize(lo, hi, opt.language, opt.model)
        if needs_hindi(data, opt):
            progress("Hindi · देवनागरी", n, len(intervals))
            data = hindi_decode(data, lo, hi, opt, recognize)
        for seg in data["transcription"]:
            s, e = seg["offsets"]["from"], seg["offsets"]["to"]
            t = seg["text"].strip()
            if not t or e <= s or s >= hi - lo:
                continue
            portion = samples[max(0, s) * 16 : e * 16]
            if not portion.size or int(portion.max()) < 4 and int(portion.min()) > -4:
                continue
            tokens = [
                tok for tok in seg.get("tokens", []) if not tok["text"].startswith("[_")
            ]
            weak = bool(tokens and np.median([i.get("p", 1) for i in tokens]) < 0.45)
            no_repeat, filler, repeated = clean_speech(t)
            start = max(0, lo + offset + s)
            end = min(meta["duration_ms"], lo + offset + min(e, hi - lo))
            if end > start:
                result.append(
                    dict(
                        start=start,
                        end=end,
                        text=t,
                        raw=seg.get("original", t),
                        clean=no_repeat,
                        words=timed_words(tokens, start, end, lo + offset, t),
                        uncertain=weak
                        or bool(seg.get("encoding_warning") or seg.get("prompt_echo")),
                        speaker=seg.get("speaker") if opt.diarize else None,
                        language=seg.get("language", data["result"]["language"]),
                        filler=filler,
                        repeated=repeated,
                        kind="Directly observed",
                        source="Whisper " + seg.get("decoder", opt.model),
                    )
                )
    if opt.segment is not None:
        if not result:
            raise ValueError("No reliable speech. Existing segment retained.")
        old[opt.segment : opt.segment + 1] = result
        result = old
    write(
        p
        / (
            "transcription/english.json"
            if opt.translate
            else "transcription/segments.json"
        ),
        result,
    )
    return result


def frames(p, m, side=1280):
    """Read raw pixels and their presentation times from the same FFmpeg pass."""
    import queue
    import threading

    scale = min(1, side / max(m["width"], m["height"]))
    w, h = [max(1, int(m[d] * scale)) for d in ("width", "height")]
    timing = queue.Queue()
    args = [
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-nostats",
        "-noautorotate",
        "-threads",
        "2",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        str(source(p)),
        "-map",
        "0:V:0",
        "-vf",
        f"scale={w}:{h},settb=1/1000,showinfo=checksum=0",
        "-fps_mode",
        "passthrough",
        "-pix_fmt",
        "bgr24",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:

        def timestamps():
            for line in proc.stderr:
                if b"showinfo" in line:
                    stamp = re.search(rb"\bpts:\s*(-?\d+)\s+pts_time:", line)
                    if stamp:
                        timing.put(int(stamp[1]))
            timing.put(None)

        reader = threading.Thread(target=timestamps, daemon=True)
        reader.start()
        try:
            while raw := proc.stdout.read(w * h * 3):
                t = timing.get(timeout=15)
                if t is None or len(raw) != w * h * 3:
                    raise ValueError("Frame timestamp unavailable")
                if 0 <= t < m["duration_ms"]:
                    yield t, np.frombuffer(raw, dtype="uint8").reshape(h, w, 3)
            if proc.wait():
                raise ValueError("Video decode failed")
        finally:
            if proc.poll() is None:
                proc.kill()
            reader.join(3)


def image(f, maxside, rotation=0):
    return np.ascontiguousarray(np.rot90(f, round(rotation / 90))) if rotation else f


def cuts(p, m):
    from scenedetect import ContentDetector, FrameTimecode

    rate = max(1, m["fps"])
    detector = ContentDetector(threshold=26, min_scene_len=max(2, int(0.22 * rate)))
    boundaries = [0]
    changes = []
    last = None
    for i, (t, f) in enumerate(frames(p, m, 256)):
        if i % 100 == 0:
            progress("Scanning frames", t, m["duration_ms"])
        b = image(f, 256)
        if (
            detector.process_frame(FrameTimecode(i, fps=float(rate)), b)
            and t - boundaries[-1] > 160
        ):
            boundaries.append(t)
        gray = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY)
        if last is not None:
            diff = float(cv2.absdiff(gray, last).mean())
            if diff > 11 and (not changes or t - changes[-1] > 160):
                changes.append(t)
        last = gray
    if last is None:
        raise ValueError("Cannot decode video frames.")
    write(p / "scenes/change.json", changes)
    return boundaries + [m["duration_ms"]]


def sample(p, m, bounds, opt):
    import bisect

    targets = set()
    dt = round(1000 / max(1, m["fps"]))
    for a, b in zip(bounds, bounds[1:]):
        targets.update([a, (a + b) // 2, max(a, b - 2 * dt)])
        interval = (
            int(float(opt.sampling) * 1000)
            if opt.sampling != "adaptive"
            else {"Deep": 500, "Quick": 5000}.get(opt.mode, 2000)
        )
        targets.update(range(a, b, interval))
    if opt.sampling == "adaptive":
        for i in read(p / "scenes/change.json", []):
            targets.add(i)
            if opt.mode == "Deep":
                targets.update([max(0, i - 100), i + 100])
    targets = sorted(targets)
    reserve(len(targets) * 100000)
    result = []
    idx = 0
    prev = -1
    for t, f in frames(p, m):
        if idx == len(targets):
            break
        if t < targets[idx] or t == prev:
            continue
        prev = t
        idx = bisect.bisect_right(targets, t, lo=idx)
        path = p / "frames" / f"{t}.jpg"
        if not path.is_file():
            if not cv2.imwrite(
                str(path),
                image(f, 1280, m.get("rotation", 0)),
                [cv2.IMWRITE_JPEG_QUALITY, 86],
            ):
                raise ValueError("Unable to save frames. Check disk space.")
        result.append(dict(time=t, file=path.name))
        if len(result) % 10 == 1:
            progress("Extracting reference frames", idx, len(targets))
    return result


def frame(p, item):
    a = cv2.imread(str(safe(p / "frames", item["file"])))
    if a is None:
        raise ValueError("Missing frame. Regenerate frames.")
    return a


def lettering(im, group, height):
    # Foreground estimates are local to each OCR word. Avoid inferring a font name.
    colors = []
    widths = []
    for word in group:
        x, y, w, h = [int(word[k]) for k in ("left", "top", "width", "height")]
        roi = im[y : y + h, x : x + w]
        if roi.size == 0:
            continue
        pixels = roi.reshape(-1, 3).astype(np.float32)
        outer = im[max(0, y - 2) : y + h + 2, max(0, x - 2) : x + w + 2]
        border = np.concatenate([outer[0], outer[-1], outer[:, 0], outer[:, -1]])
        bg = np.median(border, axis=0)
        distance = np.linalg.norm(pixels - bg, axis=1)
        threshold = np.percentile(distance, 90)
        if threshold < 32:
            return {}
        color = np.median(pixels[distance >= threshold], axis=0)
        mask = (distance > threshold * 0.5).astype(np.uint8).reshape(h, w)
        dt = cv2.distanceTransform(np.pad(mask, 1), cv2.DIST_L2, 3)
        ridges = dt[(dt >= cv2.dilate(dt, np.ones((3, 3), np.uint8))) & (dt > 0)]
        if ridges.size:
            widths.append(float(2 * np.median(ridges)))
        colors.append(dict(text=word["text"], color=hexcode(color), box=[x, y, w, h]))
    result = dict(word_colors=colors)
    if widths:
        pixels = round(float(np.median(widths)), 1)
        result.update(
            stroke_estimate_px=pixels,
            weight_suggestion="Try bold" if pixels / height >= 0.14 else "Try regular",
        )
    if len(colors) >= 3:
        rgb = np.array([list(bytes.fromhex(c["color"][1:])) for c in colors])
        diff = np.linalg.norm(rgb - np.median(rgb, axis=0), axis=1)
        if max(diff) > 85 and sorted(diff)[-2] < 45:
            result["accent_index"] = int(diff.argmax())
    return result


def ocr(p, items, opt):
    dest = p / "typography/ocr.json"
    old = read(dest, {}) if "ocr" not in opt.force else {}
    packs = [a for a in ("eng", "hin", "mar") if locate(a)]
    if not packs:
        raise ValueError("Install OCR language packs with setup.sh.")
    out = {}
    prev = None
    for i, x in enumerate(items):
        name = x["file"]
        if name in old and all("sampling_version" in line for line in old[name]):
            out[name] = old[name]
            continue
        a = frame(p, x)
        small = cv2.resize(a, (200, 120))
        if prev is not None and cv2.absdiff(prev, small).max() < 6:
            out[name] = out[items[i - 1]["file"]]
            continue
        prev = small
        progress("Reading on-screen text", i, len(items))
        h, w = a.shape[:2]
        rows = run(
            [
                "tesseract",
                p / "frames" / name,
                "stdout",
                "--tessdata-dir",
                locate(packs[0]).parent,
                "-l",
                "+".join(packs),
                "--psm",
                "11",
                "-c",
                "tessedit_create_tsv=1",
            ],
            40,
        ).decode(errors="replace")
        groups = defaultdict(list)
        for row in csv.DictReader(
            io.StringIO(rows), delimiter="\t", quoting=csv.QUOTE_NONE
        ):
            if row.get("text") and float(row["conf"]) >= 35:
                groups[(row["block_num"], row["par_num"], row["line_num"])].append(row)
        lines = []
        for group in groups.values():
            l = min(int(v["left"]) for v in group)
            top = min(int(v["top"]) for v in group)
            r = max(int(v["left"]) + int(v["width"]) for v in group)
            b = max(int(v["top"]) + int(v["height"]) for v in group)
            roi = a[top:b, l:r]
            if not roi.size:
                continue
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            fg = (
                roi[gray >= np.percentile(gray, 90)]
                if gray.mean() < 128
                else roi[gray <= np.percentile(gray, 10)]
            )
            txt = " ".join(v["text"] for v in group)
            lines.append(
                dict(
                    text=txt,
                    sampling_version=2,
                    **lettering(a, group, b - top),
                    box=[l, top, r - l, b - top],
                    canvas=[w, h],
                    color=hexcode(fg.mean(axis=0)),
                    background=hexcode(np.median(roi.reshape(-1, 3), axis=0)),
                    font="Noto Sans Devanagari" if re.search("[ऀ-ॿ]", txt) else "Inter",
                    kind="Directly observed",
                    style_kind="Suggested recreation parameter",
                )
            )
        out[name] = lines
        if i % 30 == 0:
            write(dest, old | out)
    return out


def hexcode(bgr):
    return "#" + "".join(f"{round(v):02X}" for v in bgr[::-1])


def colors(p, items):
    out = {}
    for i, x in enumerate(items):
        if i % 25 == 0:
            progress("Measuring colors", i, len(items))
        im = cv2.resize(frame(p, x), (96, 64), interpolation=cv2.INTER_AREA)
        rgb = im.reshape(-1, 3)
        _, labs, centers = cv2.kmeans(
            rgb.astype("float32"),
            5,
            None,
            (cv2.TERM_CRITERIA_MAX_ITER, 10, 1),
            1,
            cv2.KMEANS_PP_CENTERS,
        )
        palette = [
            dict(
                hex=hexcode(c),
                rgb=c[::-1].round().astype(int).tolist(),
                percent=round(float((labs == j).mean()) * 100, 2),
                kind="Measured",
                time=x["time"],
            )
            for j, c in enumerate(centers)
            if (labs == j).mean() > 0.005
        ]
        y = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        out[x["file"]] = dict(
            palette=sorted(palette, key=lambda x: -x["percent"]),
            grading=dict(
                kind="Measured",
                brightness=round(float(y.mean()), 1),
                contrast=round(float(y.std()), 1),
                shadows=int(np.percentile(y, 5)),
                highlights=int(np.percentile(y, 95)),
                saturation=round(
                    float(cv2.cvtColor(im, cv2.COLOR_BGR2HSV)[:, :, 1].mean()), 1
                ),
                red_minus_blue=round(float(rgb[:, 2].mean() - rgb[:, 0].mean()), 1),
            ),
        )
    return out


def motion(p, m, bounds, opt):
    import bisect

    res = []
    prev = None
    last = -1000
    prevscene = -1
    interval = {"Quick": 400, "Deep": 80}.get(opt.mode, 160)
    for t, f in frames(p, m, 384):
        current = bisect.bisect_right(bounds, t) - 1
        if t - last < interval and current == prevscene:
            continue
        im = cv2.cvtColor(image(f, 384, m["rotation"]), cv2.COLOR_BGR2GRAY)
        if prev is not None and prevscene == current:
            h, w = im.shape
            a = cv2.goodFeaturesToTrack(prev, 100, 0.02, 7)
            delta = cv2.absdiff(prev, im)
            luma = float(im.mean() - prev.mean())
            event = dict(
                start=last,
                end=t,
                kind="Measured",
                difference=round(float(delta.mean()), 2),
                luma_change=round(luma, 2),
                sharpness_before=round(float(cv2.Laplacian(prev, cv2.CV_32F).var()), 1),
                sharpness_after=round(float(cv2.Laplacian(im, cv2.CV_32F).var()), 1),
                sample_canvas=[w, h],
            )
            if a is not None and len(a) >= 6:
                b, st, err = cv2.calcOpticalFlowPyrLK(prev, im, a, None)
                valid = (st.ravel() == 1) & (err.ravel() < 22)
                if valid.sum() >= 6:
                    matrix, inliers = cv2.estimateAffinePartial2D(
                        a[valid], b[valid], ransacReprojThreshold=2
                    )
                    if matrix is not None and inliers.mean() > 0.6:
                        M = matrix[:, :2]
                        dx, dy = M @ [w / 2, h / 2] + matrix[:, 2] - [w / 2, h / 2]
                        sc = math.hypot(*M[0])
                        event.update(
                            dx=round(float(dx), 2),
                            dy=round(float(dy), 2),
                            scale=round(sc, 4),
                            rotation=round(math.degrees(math.atan2(*M[1, ::-1])), 2),
                            tracks=int(inliers.sum()),
                        )
                        if (
                            abs(sc - 1) > 0.025
                            or abs(dx) > w * 0.018
                            or abs(dy) > h * 0.018
                        ):
                            event["candidate"] = (
                                "Zoom-like motion"
                                if abs(sc - 1) > 0.025
                                else (
                                    "Horizontal movement"
                                    if abs(dx) > abs(dy)
                                    else "Vertical movement"
                                )
                            )
            if abs(luma) > 22:
                event["candidate"] = "Brightness transition"
            elif delta.mean() < 0.55:
                event["candidate"] = "Near-static image"
            elif delta.mean() > 14 and not event.get("candidate"):
                event["candidate"] = "Composition change"
            if (
                event.get("candidate") == "Near-static image"
                and res
                and res[-1].get("candidate") == event["candidate"]
                and res[-1]["end"] == last
            ):
                res[-1]["end"] = t
            else:
                res.append(event)
        last = t
        prev = im
        prevscene = current
        if len(res) % 40 == 0:
            progress("Tracking motion", t, m["duration_ms"])
    return res


def sound(p, meta):
    from scipy.signal import find_peaks
    from .acoustics import edge_fades, mix_dips, sweeps

    events = []
    envelope = []
    onset = []
    centroids = []
    bass = []
    low_band = []
    offset = meta.get("audio_offset_ms", 0)
    with wave.open(str(p / "audio/speech.wav")) as f:
        while raw := f.readframes(16000 * 30):
            x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
            x = np.pad(x, (0, (-len(x)) % 800)).reshape(-1, 800)
            rms = np.sqrt((x * x).mean(axis=1))
            envelope.extend(20 * np.log10(np.maximum(1e-6, rms)))
            spectrum = np.abs(np.fft.rfft(x * np.hanning(800)))
            power = (
                np.sum(spectrum[:, 2:7] ** 2, axis=1)
                * 2
                / (800 * np.sum(np.hanning(800) ** 2))
            )
            low_band.extend(10 * np.log10(np.maximum(1e-12, power)))
            onset.extend(spectrum.mean(axis=1))
            mass = spectrum.sum(axis=1) + 1e-8
            centroids.extend((spectrum @ np.arange(0, 8020, 20)) / mass)
            bass.extend(spectrum[:, :9].sum(axis=1) / mass)
    y = np.array(envelope)
    if not len(y):
        return {}

    def when(i):
        return min(meta["duration_ms"], max(0, int(i) * 50 + offset))

    speech = read(p / "transcription/segments.json", [])
    spoken = np.zeros(len(y), dtype=bool)
    for segment in speech:
        lo = max(0, (segment["start"] - offset) // 50)
        hi = max(lo, (segment["end"] - offset + 49) // 50)
        spoken[lo:hi] = True
    events.extend(edge_fades(y, when))
    events.extend(mix_dips(np.asarray(low_band), speech, when, offset))
    for sweep in sweeps(y, np.asarray(centroids), when):
        start = max(0, (sweep["start"] - offset) // 50)
        if not spoken[start : start + 20].any():
            events.append(sweep)
    silence = np.diff(np.r_[0, (y < -45).astype(int), 0])
    for a, b in zip(np.where(silence == 1)[0], np.where(silence == -1)[0]):
        if b - a >= 8:
            events.append(
                dict(
                    start=when(a),
                    end=when(b),
                    kind="Measured",
                    event="Silence below −45 dBFS",
                    duration_ms=when(b) - when(a),
                )
            )
    flux = np.maximum(0, np.diff(onset, prepend=0))
    peaks = find_peaks(flux, distance=5, prominence=max(np.percentile(flux, 90), 0.04))[
        0
    ]
    for idx, i in enumerate(peaks):
        if y[i] > -36:
            candidate = (
                "Low-frequency impact"
                if bass[i] > 0.58
                else "Bright click"
                if centroids[i] > 3200
                else "Unclassified transient"
            )
            baseline = float(np.median(y[max(0, i - 5) : i]))
            stop = min(
                len(y),
                int(i) + 12,
                int(peaks[idx + 1]) if idx + 1 < len(peaks) else len(y),
            )
            end = int(i) + 1
            while end < stop and y[end] > max(baseline + 3, y[i] - 12):
                end += 1
            duration = (end - int(i)) * 50
            if candidate == "Unclassified transient" and baseline + 10 < y[i]:
                if duration <= 100 and centroids[i] > 1200:
                    candidate = "Short pop"
                elif (
                    duration >= 250
                    and max(centroids[i:end]) - min(centroids[i:end]) > 1100
                ):
                    candidate = "Sweeping accent"
            if spoken[i:end].any():
                candidate = "Onset during speech"
            purpose = {
                "Onset during speech": "Check for emphasis or consonants before adding a sound effect",
                "Low-frequency impact": "Add weight to a cut",
                "Bright click": "Mark a small interface action",
                "Short pop": "Punctuate a label reveal",
                "Sweeping accent": "Bridge a change in motion",
            }.get(candidate, "Check against a change in the picture")
            events.append(
                dict(
                    suggested_purpose=purpose,
                    start=when(i),
                    end=when(end),
                    kind="Measured",
                    event="Transient onset",
                    duration_ms=when(end) - when(i),
                    rise_db=round(float(y[i]) - baseline, 1),
                    dbfs=round(float(y[i]), 1),
                    centroid_hz=round(float(centroids[i])),
                    candidate=candidate,
                    uncertainty="Mixed-track cue. Duration measures elevated 50 ms windows, capped at 600 ms or the next onset.",
                    suggestion="Consider a soft accent only if aligned to a visual change.",
                )
            )
    bpm = None
    beats = []
    if len(peaks) >= 12 and (y > -45).mean() > 0.2:
        import librosa

        tempo, ticks = librosa.beat.beat_track(
            onset_envelope=flux, sr=16000, hop_length=800
        )
        if len(ticks) > 4:
            beats = [when(i) for i in ticks]
            bpm = round(float(np.asarray(tempo).item()), 1)
    return dict(
        kind="Measured",
        window_ms=50,
        peak_interval_ms=500,
        offset_ms=offset,
        events=sorted(
            (e for e in events if e["end"] > e["start"]), key=lambda e: e["start"]
        ),
        estimated_bpm=bpm,
        beat_candidates_ms=beats,
        note="Mixed-track pulse estimate, possibly driven by speech. Instrument and song identity unknown.",
        peak_window_dbfs=round(float(y.max()), 1),
        rms_dbfs=round(10 * math.log10(max(1e-12, float(np.mean(10 ** (y / 10))))), 1),
        level_range_db=round(float(np.ptp(np.percentile(y[y > -45], [10, 90]))), 1)
        if np.any(y > -45)
        else None,
        level_range_note="10th to 90th percentile of windows above −45 dBFS. All levels describe the mixed track.",
        levels_dbfs=[
            round(float(np.max(y[i : i + 10])), 1) for i in range(0, len(y), 10)
        ],
    )
