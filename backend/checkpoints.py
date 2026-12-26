"""Check saved analysis outputs without importing the video processing stack."""

from .core import STAGES

FILES = dict(
    metadata="metadata/media.json",
    audio="audio/speech.wav",
    transcription="transcription/segments.json",
    scenes="scenes/bounds.json",
    frames="scenes/frames.json",
    ocr="typography/ocr.json",
    color="color-analysis/frames.json",
    motion="motion-graphics/tracks.json",
    sound="audio-analysis/sound.json",
    vision="visual-script/vision.json",
    script="visual-script/scenes.json",
    assets="asset-prompts/assets.json",
    blueprint="recreation/blueprint.json",
    skills="ai-skills/index.json",
)
VERSIONS = {"script": "patterns-v3", "sound": "levels-v3", "ocr": "word-color-v2"}


def applicable(meta):
    omitted = set()
    if not meta["audio"]:
        omitted.update(("audio", "transcription", "sound"))
    if not meta["video"]:
        omitted.update(("frames", "ocr", "color", "motion", "vision"))
    return [s for s in STAGES if s not in omitted]


def current(p, step, status):
    row = status.get(step, {})
    return (p / FILES[step]).is_file() and (
        step == "metadata"
        or (
            bool(row.get("completed"))
            and not row.get("error")
            and (
                step != "motion"
                or isinstance(row.get("key"), list)
                and row["key"][:1] == ["motion-v2"]
            )
            and (step not in VERSIONS or row.get("key") == VERSIONS[step])
        )
    )


def pending(p, meta, status):
    return [s for s in applicable(meta) if not current(p, s, status)]
