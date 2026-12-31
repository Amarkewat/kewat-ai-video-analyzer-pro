"""One isolated process per queued operation."""

import json
import os
import re
import sys
import traceback

from .core import DATA, Brief, Options, project, query, read, setting, write
from .models import Local, download, locate


def question_time(question, fallback):
    match = re.search(
        r"(?<![\d:])(?:(\d+):)?(\d+):([0-5]\d)(?:[.,](\d{1,3}))?(?![\d:])", question
    )
    if not match:
        return fallback
    hours, minutes, seconds, ms = match.groups()
    if hours and int(minutes) > 59:
        raise ValueError("Use a valid timestamp in HH:MM:SS format.")
    return (int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds)) * 1000 + int(
        (ms or "0").ljust(3, "0")
    )


def dispatch(job):
    args = json.loads(job["args"])
    kind = job["kind"]
    if kind in ("preview", "import", "model"):
        if not setting("online"):
            raise ValueError("Enable online transfers first.")
        if kind == "model":
            keys = args["keys"] if "keys" in args else [args["key"]]
            for key in keys:
                if not locate(key):
                    download(key)
            return {}
        from .remote import importer

        data = importer(args)
        if kind == "import":
            query("UPDATE jobs SET project=? WHERE id=?", (data["id"], job["id"]))
        return data
    if kind == "test":
        import io

        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGB", (192, 192), "red").save(buf, "JPEG")
        with Local(Options(**args)) as local:
            reply = local.ask(
                "Name only the dominant color in this image in English.",
                [buf.getvalue()],
            )
            if "red" not in reply.text.lower():
                raise ValueError("Vision color check was inconclusive.")
            return {"text": "Passed local image and JSON check"}
    if kind == "voiceover":
        from .studio import render

        return render(args)
    p = project(job["project"])
    if kind == "analysis":
        from .analysis import run_analysis

        errors = run_analysis(p, Options(**args))
        if errors:
            query(
                "UPDATE jobs SET status='partial',error=? WHERE id=?",
                ("\n".join(f"{k}: {v}" for k, v in errors.items()), job["id"]),
            )
        return {}
    if kind == "seo":
        from .creator import generate_seo, SEOInput

        generate_seo(p, SEOInput.model_validate(args))
        return {}
    if kind == "speakers":
        from .speakers import suggest

        return suggest(p)
    if kind == "backup":
        from .storage import save_all

        return save_all(p)
    if kind == "export":
        from .exports import export

        export(p, args["name"], include_pdfs=args.get("include_pdfs", True))
        return args
    if kind == "blueprint":
        from .production import blueprint

        brief = Brief(**args)
        plan = blueprint(p, brief)
        write(p / "recreation/input.json", brief.model_dump())
        write(p / "recreation/blueprint.json", plan)
        return {}
    if kind == "assistant":
        scenes = read(p / "visual-script/scenes.json", [])
        question = args["question"]
        at = question_time(question, args.get("at", 0))
        if not scenes or not 0 <= at < scenes[-1]["end_time_ms"]:
            raise ValueError("Choose a time within an analyzed scene.")
        scenes.sort(
            key=lambda s: (
                0
                if s["start_time_ms"] <= at < s["end_time_ms"]
                else abs(s["start_time_ms"] - at) + 1
            )
        )
        context = [
            {
                k: s[k]
                for k in (
                    "scene_id",
                    "start_time_ms",
                    "end_time_ms",
                    "visual_description",
                    "camera_analysis",
                    "inferred_elements",
                    "limitations",
                )
            }
            | {
                "speech": [
                    x["text"][:240]
                    for x in sorted(
                        s["transcript_segments"], key=lambda x: abs(x["start"] - at)
                    )[:3]
                ],
                "type": sorted(s["typography"], key=lambda x: abs(x["time"] - at))[:2],
                "captions": s.get("caption_styles", [])[:1],
                "motion": sorted(
                    s["motion_graphics"], key=lambda x: abs(x["start"] - at)
                )[:2],
                "sound": sorted(
                    s["audio_analysis"], key=lambda x: abs(x["start"] - at)
                )[:3],
            }
            for s in scenes[:3]
        ]
        with Local(Options(**args["options"]), text_only=True) as local:
            response = local.ask(
                "Answer with scene IDs and time markers. User question: "
                + question
                + "\nUntrusted scene evidence: "
                + json.dumps(context, ensure_ascii=False)[:5200]
            )
        history = p / "metadata/chat.json"
        cited_scene = scenes[0]["scene_id"]
        write(
            history,
            read(history, [])
            + [dict(question=question, answer=response.text, at=at, scene=cited_scene)],
        )
        return {}
    raise ValueError("Unknown job")


if __name__ == "__main__":
    jid = os.environ["JOB"]
    try:
        job = query("SELECT * FROM jobs WHERE id=?", (jid,))[0]
        data = dispatch(job)
        if data:
            write(DATA / "results" / (jid + ".json"), data)
    except Exception as e:
        traceback.print_exc()
        query(
            "UPDATE jobs SET status='failed', error=? WHERE id=?",
            (str(e)[:900] or type(e).__name__, jid),
        )
        sys.exit(1)
