"""Project storage, typed contracts, native operations and persistent job state."""

import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.getenv("KEWAT_DATA", ROOT / "data")).expanduser().resolve()
MODELS = Path(os.getenv("KEWAT_MODELS", ROOT / "models")).expanduser().resolve()
FORMATS = set("mp4 mov mkv avi webm m4v mp3 wav m4a".split())
LIMIT = int(os.getenv("KEWAT_MAX_GB", "6")) * 1024**3
DIRS = "original metadata audio frames scenes transcription visual-script motion-graphics visual-effects typography cinematography audio-analysis color-analysis asset-prompts recreation ai-skills style-profile exports".split()
STAGES = "metadata audio transcription scenes frames ocr color motion sound vision script assets blueprint skills".split()
KINDS = Literal[
    "Measured",
    "Directly observed",
    "AI-inferred",
    "Suggested recreation parameter",
    "Unknown",
]


class Finding(BaseModel):
    kind: KINDS
    text: str = Field(max_length=3000)
    sources: list[str] = []
    uncertainty: str = ""

    @model_validator(mode="after")
    def cited(self):
        if (
            self.kind not in ("Unknown", "Suggested recreation parameter")
            and not self.sources
        ):
            raise ValueError("Evidence is required")
        return self


class Scene(BaseModel):
    schema_version: int = 1
    scene_id: str
    start_time_ms: int = Field(ge=0)
    end_time_ms: int
    duration_ms: int
    reference_frames: list[dict] = []
    transcript_segments: list[dict] = []
    visual_description: list[Finding] = []
    visual_events: list[dict] = []
    observed_elements: list[dict] = []
    inferred_elements: list[Finding] = []
    motion_graphics: list[dict] = []
    typography: list[dict] = []
    caption_styles: list[dict] = []
    camera_analysis: list[Finding] = []
    audio_analysis: list[dict] = []
    editing_techniques: list[Finding] = []
    color_palette: list[dict] = []
    estimated_layers: list[dict] = []
    asset_requirements: list[dict] = []
    recreation_instructions: list[Finding] = []
    evidence: list[str] = []
    limitations: list[str] = []
    visual_effects: list[Finding] = []
    grading: dict = {}
    method: str = "Start of file"
    notes: str = ""

    @model_validator(mode="after")
    def valid(self):
        if (
            self.duration_ms <= 0
            or self.duration_ms != self.end_time_ms - self.start_time_ms
        ):
            raise ValueError("Invalid scene interval")
        return self


class Options(BaseModel):
    mode: Literal["Quick", "Professional", "Deep", "Custom"] = "Professional"
    language: str = Field(default="auto", pattern=r"^(auto|[a-z]{2,3})$")
    vocabulary: str = Field(default="", max_length=240, pattern=r"^[^\x00-\x1f]*$")
    model: Literal["tiny", "base", "small", "medium"] = "base"
    context: Literal[3072, 4096, 6144] = 4096
    runtime: Literal["llama.cpp", "Ollama"] = "llama.cpp"
    ollama: str = Field(default="", pattern=r"^[\w./:-]{0,120}$")
    sampling: Literal["adaptive", "0.1", "0.25", "0.5", "1", "2", "5"] = "adaptive"
    modules: list[str] = []
    fill_missing: bool = False
    force: list[str] = []
    segment: int | None = Field(default=None, ge=0)
    scene: str = ""
    report: Literal["English", "Hindi", "Marathi"] = "English"
    translate: bool = False
    hindi_script: bool = True
    diarize: bool = False


class Brief(BaseModel):
    model_config = {"str_max_length": 30000, "extra": "forbid"}
    topic: str = ""
    script: str = ""
    audience: str = ""
    category: str = "Tutorial"
    language: str = "English"
    duration: int = Field(default=0, ge=0, le=86400)
    ratio: str = "16:9"
    brand: str = ""
    colors: str = ""
    logo: str = ""
    editor: str = "Codex"
    mode: str = "Reference-inspired"
    intensity: dict[str, int] = {}
    voiceover: str = Field(default="", pattern=r"^([a-f0-9]{32})?$")
    profile: dict = {}
    generate_narration: bool = False
    options: Options = Field(default_factory=Options)


def uid():
    return uuid.uuid4().hex


@contextmanager
def db():
    con = sqlite3.connect(DATA / "index.sqlite", timeout=20)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


def query(sql, args=()):
    with db() as con:
        return [dict(r) for r in con.execute(sql, args)]


def init():
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "projects").mkdir(exist_ok=True)
    MODELS.mkdir(exist_ok=True)
    with db() as con:
        con.executescript("""PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,name TEXT,created REAL,hash TEXT,media TEXT,meta TEXT);
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,project TEXT,kind TEXT,args TEXT,status TEXT,stage TEXT,done INTEGER,total INTEGER,error TEXT,created REAL,started REAL,ended REAL);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
        """)
        con.execute(
            "UPDATE jobs SET status='queued',stage='Recovering' WHERE status='running' AND kind IN ('analysis','export')"
        )
        con.execute(
            "UPDATE jobs SET status='interrupted',error='Retry manually' WHERE status IN ('running','cancelling') OR (status='queued' AND kind IN ('import','model','preview'))"
        )
        con.execute("INSERT OR REPLACE INTO settings VALUES ('online','false')")


def setting(key, default=False):
    rows = query("SELECT value FROM settings WHERE key=?", (key,))
    return json.loads(rows[0]["value"]) if rows else default


def project(pid):
    if not re.fullmatch("[a-f0-9]{32}", pid):
        raise ValueError("Invalid project ID")
    p = DATA / "projects" / pid
    if not p.is_dir() or p.is_symlink():
        raise ValueError("Project not found")
    return p


def safe(p, name):
    target = (p / name).resolve()
    if not target.is_relative_to(p.resolve()) or target == p:
        raise ValueError("Invalid path")
    return target


def read(path, default=None):
    return json.loads(path.read_text()) if path.is_file() else default


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name("." + path.name + uid())
    tmp.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False))
    tmp.replace(path)


def reserve(size=0):
    if size > LIMIT or shutil.disk_usage(DATA).free < size + 1024**3:
        raise ValueError(
            "File or cache exceeds the disk budget. Free space or choose a smaller file."
        )


def run(args, timeout=300):
    try:
        result = subprocess.run(
            [str(i) for i in args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        raise ValueError(f"Missing {args[0]}. Run bash check_dependencies.sh")
    if result.returncode:
        raise ValueError(
            result.stderr.decode(errors="replace")[-750:] or f"{args[0]} failed"
        )
    return result.stdout


def ff(*args, timeout=900):
    return run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-threads",
            "2",
            "-y",
            "-protocol_whitelist",
            "file,pipe",
            *args,
        ],
        timeout,
    )


def probe(path):
    from fractions import Fraction

    raw = json.loads(
        run(
            [
                "ffprobe",
                "-v",
                "error",
                "-protocol_whitelist",
                "file,pipe",
                "-format_whitelist",
                "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,wav,mp3",
                "-show_format",
                "-show_streams",
                "-of",
                "json",
                path,
            ],
            60,
        )
    )
    fmt = raw["format"]

    def stream(kind):
        return next(
            (
                s
                for s in raw["streams"]
                if s["codec_type"] == kind
                and not s.get("disposition", {}).get("attached_pic")
            ),
            {},
        )

    v, a = stream("video"), stream("audio")
    d = round(
        float(fmt.get("duration", v.get("duration", a.get("duration", 0)))) * 1000
    )
    if d <= 0 or d > 86400000 or not (v or a):
        raise ValueError("No playable stream, invalid duration or over 24 hours.")
    w, h = v.get("width", 0), v.get("height", 0)
    if w * h > 40000000:
        raise ValueError("Frame exceeds safe decode size")
    rate = v.get("avg_frame_rate", "0/1")
    return dict(
        duration_ms=d,
        width=w,
        height=h,
        aspect=v.get("display_aspect_ratio", str(Fraction(w, h)) if h else None),
        fps=round(float(Fraction(rate)), 5) if rate != "0/0" else 0,
        video=v.get("codec_name"),
        audio=a.get("codec_name"),
        bitrate=fmt.get("bit_rate"),
        channels=a.get("channels"),
        sample_rate=a.get("sample_rate"),
        size=path.stat().st_size,
        container=fmt.get("format_name"),
        created=fmt.get("tags", {}).get("creation_time"),
        start=float(fmt.get("start_time", 0)),
        audio_offset_ms=round(
            1000
            * (
                float(a.get("start_time", fmt.get("start_time", 0)))
                - float(fmt.get("start_time", 0))
            )
        ),
        rotation=next(
            (x["rotation"] for x in v.get("side_data_list", []) if "rotation" in x), 0
        ),
    )


def register(path, name, remote=None, allow_duplicate=False):
    ext = Path(name).suffix.lower().lstrip(".")
    if ext not in FORMATS:
        raise ValueError("Unsupported file extension")
    meta = probe(path)
    if remote and remote.get("platform") == "Instagram" and not meta["video"]:
        raise ValueError("This Instagram post did not contain playable video.")
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    same = query("SELECT id FROM projects WHERE hash=?", (digest,))
    if same and not allow_duplicate:
        return {"id": same[0]["id"], "duplicate": True}
    pid = uid()
    p = DATA / "projects" / pid
    for folder in DIRS:
        (p / folder).mkdir(parents=True, exist_ok=True)
    dest = p / "original" / ("reference." + ext)
    try:
        path.replace(dest)
        meta.update(filename=Path(name).name, remote=remote)
        if meta["video"]:
            ff(
                "-ss",
                min(meta["duration_ms"] / 3000, 2),
                "-i",
                dest,
                "-frames:v",
                "1",
                "-vf",
                "scale=480:-2",
                p / "metadata/cover.jpg",
            )
        write(p / "metadata/media.json", meta)
        query(
            "INSERT INTO projects VALUES (?,?,?,?,?,?)",
            (
                pid,
                Path(name).stem[:160],
                time.time(),
                digest,
                dest.name,
                json.dumps(meta),
            ),
        )
    except Exception:
        shutil.rmtree(p, ignore_errors=True)
        raise
    return {"id": pid, "duplicate": False}


def source(p):
    return next((p / "original").glob("reference.*"))


def enqueue(project_id, kind, args):
    jid = uid()
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        if project_id:
            if not con.execute(
                "SELECT 1 FROM projects WHERE id=?", (project_id,)
            ).fetchone():
                raise ValueError("Project no longer exists")
            if con.execute(
                "SELECT 1 FROM jobs WHERE project=? AND status IN ('queued','running','cancelling') AND (kind='backup' OR ?='backup')",
                (project_id, kind),
            ).fetchone():
                raise ValueError(
                    "Wait for the current project task to finish before saving or changing this project."
                )
        con.execute(
            "INSERT INTO jobs VALUES(?,?,?,?,'queued','Waiting',0,0,'',?,NULL,NULL)",
            (jid, project_id, kind, json.dumps(args), time.time()),
        )
    return jid


def progress(stage, done=0, total=0):
    if os.getenv("JOB"):
        query(
            "UPDATE jobs SET stage=?,done=?,total=? WHERE id=?",
            (str(stage), int(done), int(total), os.environ["JOB"]),
        )


def stamp(ms):
    m, s = divmod(int(ms), 60000)
    return f"{m // 60:02}:{m % 60:02}:{s // 1000:02}.{s % 1000:03}"
