import asyncio
import json
import logging
import os
import platform
import re
import secrets
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

import psutil
from fastapi import FastAPI, Form, Request, UploadFile

from . import studio
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .core import (
    DATA,
    LIMIT,
    MODELS,
    ROOT,
    STAGES,
    Brief,
    Options,
    db,
    enqueue,
    ff,
    init,
    project,
    query,
    read,
    register,
    reserve,
    safe,
    setting,
    source,
    uid,
    write,
)
from .exports import available, restore, subtitle_cues
from .report import markdown_report
from .checkpoints import applicable, pending
from .models import catalog, status
from .production import EDITORS, SKILLS
from .remote import normalize_source
from .voice import voice_script
from .creator import (
    SEO_PATH,
    PROMPT_PATH,
    SEOInput,
    SEOContent,
    PromptSettings,
    build_seo,
    scene_prompts,
)
from .speakers import assign, labeled
from .storage import project_storage, remove_project, backup_root

TOKEN = secrets.token_urlsafe(32)
# Browser cookies share a host across ports. Keep the installed app independent.
COOKIE = "kewat_mac" if os.getenv("KEWAT_MAC_APP") == "1" else "kewat"
BASE = "/api/v1"
STOP = threading.Event()
PROFILE = '(version 1)(allow default)(deny network-outbound)(allow network-outbound (remote ip "localhost:*"))'
if os.getenv("KEWAT_MAC_APP") == "1":
    # The Homebrew GGML build probes its original plugin directory first.
    # Loading those plugins into the bundled runtime mixes two OpenMP copies.
    PROFILE += '(deny file-read* (subpath "/opt/homebrew/Cellar/ggml"))'
ACTIVE = ("running", "queued", "cancelling")
log = logging.getLogger("uvicorn.error")


def queue_db(operation, *args):
    """Retry scheduler database operations without ever relaunching a worker."""
    delay = 0.5
    while True:
        try:
            result = operation(*args)
        except sqlite3.OperationalError as exc:
            if delay == 0.5:
                log.warning("Job queue waiting for local database: %s", exc)
            if STOP.wait(delay):
                return None
            delay = min(delay * 2, 10)
        else:
            if delay > 0.5:
                log.info("Job queue reconnected to local database")
            return result


def claim_job():
    jobs = query("SELECT * FROM jobs WHERE status='queued' ORDER BY created LIMIT 1")
    if not jobs:
        return None
    job = jobs[0]
    with db() as con:
        changed = con.execute(
            "UPDATE jobs SET status='running',started=?,stage='Starting' WHERE id=? AND status='queued'",
            (time.time(), job["id"]),
        ).rowcount
    return job if changed else None


def scheduler():
    while not STOP.wait(0.22):
        job = queue_db(claim_job)
        if not job:
            continue
        jid = job["id"]
        transfer = job["kind"] in ("import", "preview", "model")
        cancelled = False
        try:
            cmd = [sys.executable, "-m", "backend.worker"]
            if not transfer and sys.platform == "darwin":
                cmd = ["/usr/bin/sandbox-exec", "-p", PROFILE] + cmd
            env = dict(
                os.environ,
                JOB=jid,
                OMP_NUM_THREADS="2",
                OPENBLAS_NUM_THREADS="1",
                VECLIB_MAXIMUM_THREADS="2",
                NUMBA_NUM_THREADS="2",
            )
            proc = subprocess.Popen(cmd, cwd=ROOT, env=env, start_new_session=True)
            while proc.poll() is None:
                rows = queue_db(query, "SELECT status FROM jobs WHERE id=?", (jid,))
                if (
                    STOP.is_set()
                    or not rows
                    or rows[0]["status"] == "cancelling"
                    or (transfer and not queue_db(setting, "online"))
                ):
                    cancelled = True
                    try:
                        os.killpg(proc.pid, signal.SIGTERM)
                        proc.wait(3)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    break
                time.sleep(0.2)
            code = proc.wait()
            result = "cancelled" if cancelled else "failed" if code else "complete"
            if STOP.is_set() and not transfer and cancelled:
                result = "interrupted"
            queue_db(
                query,
                "UPDATE jobs SET status=?,error=? WHERE id=? AND status IN ('running','cancelling')",
                (
                    result,
                    "Worker stopped. Check memory and retry."
                    if result == "failed"
                    else "",
                    jid,
                ),
            )
        except Exception as e:
            queue_db(
                query,
                "UPDATE jobs SET status='failed',error=? WHERE id=?",
                (str(e), jid),
            )
        finally:
            queue_db(query, "UPDATE jobs SET ended=? WHERE id=?", (time.time(), jid))
            if job["kind"] == "voiceover":
                studio.cleanup(json.loads(job["args"]))
            if job["kind"] == "backup" and cancelled:
                try:
                    part = backup_root() / (".kewat-" + jid + ".part")
                    part.unlink(missing_ok=True)
                except (OSError, ValueError) as exc:
                    log.warning("Could not remove partial backup: %s", exc)
            if transfer:
                queue_db(query, "UPDATE settings SET value='false' WHERE key='online'")
                for d in DATA.glob("transfer-*"):
                    shutil.rmtree(d, ignore_errors=True)


@asynccontextmanager
async def lifetime(app):
    init()
    studio.clean_interrupted()
    STOP.clear()
    runner = threading.Thread(target=scheduler, daemon=True)
    runner.start()
    yield
    STOP.set()
    runner.join(5)


app = FastAPI(lifespan=lifetime, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def protect(req: Request, call_next):
    host = req.headers.get("host", "")
    if not re.fullmatch(r"127\.0\.0\.1(:\d+)?", host):
        return Response(status_code=403)
    if req.headers.get("origin") not in (None, "http://" + host):
        return Response(status_code=403)
    if req.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
        return Response(status_code=403)
    if req.url.path.startswith(BASE) and req.url.path != BASE + "/session":
        if (
            req.cookies.get(COOKIE) != TOKEN
            or req.method != "GET"
            and req.headers.get("x-kewat") != "local"
        ):
            return JSONResponse({"detail": "Refresh the local app to reconnect"}, 403)
    if int(req.headers.get("content-length", "0")) > LIMIT + 100000:
        return JSONResponse({"detail": "File too large"}, 413)
    resp = await call_next(req)
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; media-src 'self' blob:; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    )
    resp.headers["X-Content-Type-Options"] = "nosniff"
    if req.url.path.startswith(BASE):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.exception_handler(ValueError)
@app.exception_handler(IndexError)
@app.exception_handler(KeyError)
@app.exception_handler(OSError)
async def bad(request, e):
    return JSONResponse({"detail": str(e)}, 400)


@app.exception_handler(sqlite3.OperationalError)
async def unavailable(request, exc):
    return JSONResponse(
        {
            "detail": "Local database unavailable. Check access to the data folder and try again."
        },
        503,
    )


@app.get(BASE + "/session")
def session():
    resp = JSONResponse(
        {
            "stages": STAGES,
            "skills": SKILLS,
            "editors": list(EDITORS),
            "models": status(),
        }
    )
    resp.set_cookie(COOKIE, TOKEN, httponly=True, samesite="strict")
    return resp


def jobs_list():
    jobs = query(
        "SELECT id,project,kind,status,stage,done,total,error,created,started,ended,"
        " CASE WHEN kind IN ('import','preview') THEN json_extract(args, '$.platform') END AS platform"
        " FROM jobs ORDER BY created DESC LIMIT 80"
    )
    for job in jobs:
        job["result"] = read(DATA / "results" / (job["id"] + ".json"), {})
    return jobs


@app.get(BASE + "/events")
async def events(request: Request):
    async def updates():
        last = ""
        while not await request.is_disconnected():
            try:
                content = json.dumps(jobs_list())
            except sqlite3.OperationalError:
                yield ": waiting for local database\n\n"
                await asyncio.sleep(2)
                continue
            if content != last:
                yield "data: " + content + "\n\n"
                last = content
            else:
                yield ": heartbeat\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(updates(), media_type="text/event-stream")


@app.get(BASE + "/state")
def state():
    projects = query("SELECT id,name,created,meta FROM projects ORDER BY created DESC")
    for item in projects:
        item["meta"] = json.loads(item["meta"])
        item["profile"] = read(project(item["id"]) / "style-profile/profile.json")
    mem = psutil.virtual_memory()
    native = []
    for child in psutil.Process().children(recursive=True):
        try:
            if child.name() in ["whisper-cli", "llama-server", "ollama"]:
                native.append({"name": child.name(), "bytes": child.memory_info().rss})
        except psutil.Error:
            pass
    return dict(
        projects=projects,
        jobs=jobs_list(),
        online=setting("online"),
        models=status(),
        system=dict(
            native=native,
            cpu=psutil.cpu_percent(),
            memory=mem.percent,
            total=mem.total,
            available=mem.available,
            disk=shutil.disk_usage(DATA).free,
            platform=platform.mac_ver()[0],
            arch=platform.machine(),
            root=str(DATA),
            tools={
                k: bool(shutil.which(k))
                for k in "brew node npm ffmpeg ffprobe yt-dlp whisper-cli llama-server ollama tesseract deno".split()
            },
        ),
    )


@app.post(BASE + "/network")
def network(enabled: bool = False):
    query("UPDATE settings SET value=? WHERE key='online'", (json.dumps(enabled),))
    return {"online": enabled}


@app.post(BASE + "/transfer")
def transfer(body: dict):
    if not setting("online") or not body.get("approved"):
        raise ValueError("Enable transfers and confirm this request first.")
    if query(
        "SELECT id FROM jobs WHERE kind IN ('preview','model','import') AND status IN ('running','queued')"
    ):
        raise ValueError("One remote operation at a time")
    if body.get("key") == "vision-pair":
        missing = [
            key for key in ("vision", "projector") if not status()[key]["installed"]
        ]
        if not missing:
            raise ValueError("Both vision files are already installed.")
        reserve(sum(catalog[key][3] for key in missing))
        return enqueue("", "model", dict(keys=missing))
    if body.get("key") in catalog:
        return enqueue("", "model", dict(key=body["key"]))
    if body.get("quality") not in ["360", "480", "720", "1080", "best", "audio"]:
        raise ValueError("Invalid import quality")
    url, platform = normalize_source(body.get("url"), body.get("platform"))
    preview = bool(body.get("preview"))
    return enqueue(
        "",
        "preview" if preview else "import",
        dict(
            url=url,
            platform=platform,
            quality="best" if platform == "instagram" else body["quality"],
            preview=preview,
        ),
    )


@app.post(BASE + "/models/test")
def model_test(opt: Options):
    return enqueue("", "test", opt.model_dump())


@app.delete(BASE + "/models/{key}")
def remove_model(key: str):
    if not status()[key]["managed"]:
        raise ValueError("Only managed models can be deleted")
    (MODELS / catalog[key][0]).unlink()
    return {}


@app.post(BASE + "/jobs/{jid}/{action}")
def jobs(jid: str, action: str):
    job = query("SELECT * FROM jobs WHERE id=?", (jid,))[0]
    if action == "cancel":
        query(
            "UPDATE jobs SET status=CASE status WHEN 'queued' THEN 'cancelled' ELSE 'cancelling' END WHERE id=? AND status IN ('queued','running')",
            (jid,),
        )
        if job["kind"] == "voiceover" and job["status"] == "queued":
            updated = query("SELECT status FROM jobs WHERE id=?", (jid,))
            if updated and updated[0]["status"] == "cancelled":
                studio.cleanup(json.loads(job["args"]))
        if job["kind"] in ("import", "preview", "model") and job["status"] == "queued":
            query("UPDATE settings SET value='false' WHERE key='online'")
        return {}
    if action == "retry":
        if job["kind"] == "voiceover":
            raise ValueError("Generate a new take in Voice Studio.")
        if job["kind"] in ("import", "preview", "model"):
            raise ValueError(
                "Return to the transfer page and confirm the import again."
            )
        return enqueue(job["project"], job["kind"], json.loads(job["args"]))
    raise ValueError("Invalid action")


@app.get(BASE + "/studio")
def voice_library():
    return studio.library()


@app.post(BASE + "/studio/profiles")
def add_voice(
    file: UploadFile,
    name: str = Form(...),
    transcript: str = Form(...),
    start: float = Form(...),
    length: float = Form(...),
    consent: bool = Form(...),
):
    return studio.store_profile(file.file, name, transcript, start, length, consent)


@app.post(BASE + "/studio/generate")
def generate_voice(spec: studio.Narration):
    return studio.submit(spec)


@app.delete(BASE + "/studio/{group}/{key}")
def forget_voice(group: str, key: str):
    return studio.remove(group, key)


@app.get(BASE + "/studio/{group}/{key}/{name}")
def studio_audio(group: str, key: str, name: str, download: bool = False):
    audio = studio.media(group, key, name)
    filename = (
        f"AI-Voiceover-{key[:8]}{audio.suffix}"
        if download and group == "takes"
        else None
    )
    return FileResponse(
        audio,
        filename=filename,
        media_type="audio/mpeg" if name.endswith(".mp3") else "audio/wav",
    )


@app.post(BASE + "/projects")
def upload(file: UploadFile):
    with tempfile.TemporaryDirectory(dir=DATA) as d:
        path = Path(d) / "input"
        with path.open("wb") as dest:
            while chunk := file.file.read(1024**2):
                dest.write(chunk)
                if dest.tell() > LIMIT:
                    raise ValueError("File too large")
                reserve()
        if (file.filename or "").lower().endswith(".zip"):
            try:
                return restore(path)
            except Exception as e:
                raise ValueError("Invalid project archive. " + str(e))
        return register(path, file.filename or "")


@app.get(BASE + "/projects/{pid}")
def details(pid: str):
    p = project(pid)
    result = {
        key: read(p / path, default)
        for key, path, default in [
            ("meta", "metadata/media.json", {}),
            ("transcript", "transcription/segments.json", []),
            ("english", "transcription/english.json", []),
            ("scenes", "visual-script/scenes.json", []),
            ("stages", "metadata/status.json", {}),
            ("assets", "asset-prompts/assets.json", []),
            ("profile", "style-profile/profile.json", {}),
            ("checklist", "asset-prompts/checklist.json", {}),
            ("brief", "recreation/input.json", {}),
            ("blueprint", "recreation/blueprint.json", {}),
            ("sound", "audio-analysis/sound.json", {}),
            ("chat", "metadata/chat.json", []),
            ("seo", SEO_PATH, None),
            ("prompt_settings", PROMPT_PATH, {}),
        ]
    }
    result["applicable"] = applicable(result["meta"])
    result["transcript"] = labeled(p, result["transcript"])
    result["subtitles"] = subtitle_cues(result["transcript"])
    result["voice"] = voice_script(result["transcript"], result["meta"]["duration_ms"])
    result["pending"] = pending(p, result["meta"], result["stages"])
    return dict(id=pid, **result, exports=available(p))


@app.post(BASE + "/seo")
def topic_draft(body: SEOInput):
    if body.options is not None:
        raise ValueError("Select a project for local AI.")
    return build_seo(None, body)


@app.post(BASE + "/projects/{pid}/seo")
def youtube_draft(pid: str, body: SEOInput):
    project(pid)
    return enqueue(pid, "seo", body.model_dump())


@app.get(BASE + "/projects/{pid}/scene-prompts")
def prompt_list(pid: str):
    p = project(pid)
    return scene_prompts(
        p,
        read(p / "visual-script/scenes.json", []),
        read(p / "metadata/media.json", {}),
    )


@app.get(BASE + "/projects/{pid}/media")
def media(pid: str):
    file = source(project(pid))
    return FileResponse(file)


@app.get(BASE + "/projects/{pid}/fallback/{t}")
def still(pid: str, t: int):
    p = project(pid)
    return Response(
        ff(
            "-ss",
            max(0, t) / 1000,
            "-i",
            source(p),
            "-frames:v",
            "1",
            "-vf",
            "scale=720:-2",
            "-f",
            "mjpeg",
            "pipe:1",
        ),
        media_type="image/jpeg",
    )


@app.get(BASE + "/projects/{pid}/files/{folder}/{file}")
def files(pid: str, folder: str, file: str):
    p = project(pid)
    if not (
        folder == "metadata"
        and file == "cover.jpg"
        or folder == "frames"
        and re.fullmatch(r"\d+\.jpg", file)
        or folder == "audio"
        and file == "speech.wav"
        or folder == "exports"
        and not file.startswith(".")
    ):
        raise ValueError("Invalid artifact")
    path = safe(p / folder, file)
    if not path.is_file():
        return Response(status_code=404)
    return FileResponse(path, filename=file if folder == "exports" else None)


@app.post(BASE + "/projects/{pid}/analysis")
def analyze(pid: str, opt: Options):
    project(pid)
    if opt.segment is not None and "transcription" not in opt.force:
        raise ValueError("Choose transcription to regenerate a segment")
    return enqueue(pid, "analysis", opt.model_dump())


@app.post(BASE + "/projects/{pid}/blueprint")
def plan(pid: str, brief: Brief):
    project(pid)
    return enqueue(pid, "blueprint", brief.model_dump())


@app.get(BASE + "/projects/{pid}/markdown")
def preview_markdown(pid: str, scene: str | None = None):
    p = project(pid)
    return markdown_report(
        p,
        read(p / "visual-script/scenes.json", []),
        read(p / "transcription/segments.json", []),
        scene,
    )


@app.post(BASE + "/projects/{pid}/export")
def export(pid: str, name: str, include_pdfs: bool = False):
    project(pid)
    return enqueue(pid, "export", {"name": name, "include_pdfs": include_pdfs})


@app.post(BASE + "/projects/{pid}/speakers")
def speaker_review(pid: str):
    project(pid)
    return enqueue(pid, "speakers", {})


@app.post(BASE + "/projects/{pid}/assistant")
def ask(pid: str, body: dict):
    project(pid)
    return enqueue(
        pid,
        "assistant",
        dict(
            question=str(body["question"])[:1800],
            at=int(body.get("at", 0)),
            options=Options(**body["options"]).model_dump(),
        ),
    )


@app.get(BASE + "/projects/{pid}/storage")
def storage(pid: str):
    return project_storage(pid)


@app.post(BASE + "/projects/{pid}/backup")
def backup(pid: str):
    project(pid)
    return enqueue(pid, "backup", {})


@app.post(BASE + "/projects/{pid}/edit")
def edit(pid: str, body: dict):
    p = project(pid)
    if query(
        "SELECT id FROM jobs WHERE project=? AND status IN ('running','queued','cancelling')",
        (pid,),
    ):
        raise ValueError("Wait for processing or cancel it before editing.")
    action = body["action"]
    value = body.get("value", "")
    if action == "rename":
        if not value.strip():
            raise ValueError("Enter a project name")
        query("UPDATE projects SET name=? WHERE id=?", (value.strip()[:160], pid))
        return {}
    if action == "duplicate":
        row = query("SELECT * FROM projects WHERE id=?", (pid,))[0]
        dup = uid()
        shutil.copytree(p, p.parent / dup)
        query(
            "INSERT INTO projects VALUES(?,?,?,?,?,?)",
            (
                dup,
                row["name"] + " copy",
                time.time(),
                row["hash"],
                row["media"],
                row["meta"],
            ),
        )
        return dict(id=dup)
    if action == "delete":
        return remove_project(pid, body)
    if action == "seo":
        saved = read(p / SEO_PATH)
        if not saved:
            raise ValueError("Generate a draft first.")
        saved["content"] = SEOContent.model_validate(value).model_dump()
        saved["engine"] = "Edited"
        write(p / SEO_PATH, saved)
        return {}
    if action == "prompt_settings":
        write(p / PROMPT_PATH, PromptSettings.model_validate(value).model_dump())
        return {}
    if action == "check":
        path = p / "asset-prompts/checklist.json"
        write(path, read(path, {}) | {body["key"]: bool(value)})
        return {}
    idx = int(body["index"])
    if action == "speaker":
        assign(p, idx, str(value))
        return {}
    status_file = p / "metadata/status.json"
    stages = read(status_file, {})
    force = ["script"]
    if action == "segment":
        path = p / "transcription/segments.json"
        arr = read(path)
        arr[idx].update(text=str(value), clean=str(value), edited=True)
        write(path, arr)
    elif action == "notes":
        path = p / "visual-script/notes.json"
        key = str(read(p / "visual-script/scenes.json")[idx]["start_time_ms"])
        write(path, read(path, {}) | {key: str(value)})
    elif action == "boundary":
        path = p / "scenes/bounds.json"
        arr = read(path)
        if not 0 < idx < len(arr) - 1 or not arr[idx - 1] < int(value) < arr[idx + 1]:
            raise ValueError("Place the boundary between adjacent scenes.")
        arr[idx] = int(value)
        write(path, arr)
        write(
            p / "scenes/manual.json", read(p / "scenes/manual.json", []) + [int(value)]
        )
        force += ["frames", "motion"]
        stages.pop("vision", None)
    else:
        raise ValueError("Unsupported operation")
    write(status_file, stages)
    return enqueue(
        pid,
        "analysis",
        dict(mode="Custom", modules=["assets", "blueprint"], force=force),
    )


if (ROOT / "dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "dist", html=True))
