"""A continuous script and non-overlapping one-minute transcript windows."""

MINUTE = 60_000


def voice_script(segments, duration):
    if not segments or duration <= 0:
        return None

    rows = [
        dict(
            start=a, end=min(a + MINUTE, duration), words=0, estimated=False, tokens=[]
        )
        for a in range(0, duration, MINUTE)
    ]
    paragraphs, paragraph = [], []
    previous_end = 0
    uncertain = 0
    edits = 0
    for segment in sorted(segments, key=lambda s: s["start"]):
        tokens = segment["text"].split()
        if not tokens:
            continue
        a = max(0, segment["start"])
        b = min(duration, segment["end"])
        if b <= a:
            continue
        if paragraph and (
            a - previous_end >= 1500
            or segment.get("paragraph_start")
            or len(paragraph) >= 90
        ):
            paragraphs.append(" ".join(paragraph))
            paragraph = []
        paragraph.extend(tokens)
        previous_end = b
        uncertain += bool(
            segment.get("uncertain")
            and (not segment.get("edited") or segment.get("kind") == "Translated")
        )
        edits += bool(segment.get("edited"))
        first, last = a // MINUTE, (b - 1) // MINUTE
        times = segment.get("words") or []
        aligned = (
            first != last
            and not segment.get("edited")
            and len(times) == len(tokens)
            and all(
                token == word.get("text") and a <= word.get("start", -1) < b
                for token, word in zip(tokens, times)
            )
            and all(u["start"] <= v["start"] for u, v in zip(times, times[1:]))
        )
        if first != last and not aligned:
            # Segment boundaries are the only evidence here. Do not save or
            # expose synthetic word timestamps in the transcript or subtitles.
            for i in range(first, last + 1):
                rows[i]["estimated"] = True
        for j, token in enumerate(tokens):
            if first == last:
                index = first
            elif aligned:
                index = times[j]["start"] // MINUTE
            else:
                index = (a + (2 * j + 1) * (b - a) // (2 * len(tokens))) // MINUTE
            row = rows[index]
            row["tokens"].append(token)
            if any(c.isalnum() for c in token):
                row["words"] += 1
    if paragraph:
        paragraphs.append(" ".join(paragraph))
    if not paragraphs:
        return None
    for row in rows:
        row["text"] = " ".join(row.pop("tokens"))
    total = sum(r["words"] for r in rows)
    return dict(
        text="\n\n".join(paragraphs),
        words=total,
        average_wpm=round(total * MINUTE / duration, 1),
        minutes=rows,
        uncertain_segments=uncertain,
        edited_segments=edits,
    )
