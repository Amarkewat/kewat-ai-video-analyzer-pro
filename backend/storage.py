"""Portable verified snapshots and explicitly confirmed project removal."""

import hashlib
import json
import os
import re
import shutil
import time
import zipfile
from pathlib import Path

from .core import (
    DATA,
    DIRS,
    LIMIT,
    Scene,
    db,
    progress,
    project,
    query,
    read,
    source,
    uid,
)


def backup_root():
    root = (
        Path(
            os.environ.get("KEWAT_BACKUPS")
            or Path.home() / "Downloads" / "Kewat Backups"
        )
        .expanduser()
        .resolve()
    )
    if root.is_relative_to((DATA / "projects").resolve()) or root.is_relative_to(
        (DATA / "results").resolve()
    ):
        raise ValueError("Choose a backup directory outside the project library.")
    return root


def inventory(p):
    """Include saved exports, never partial files. No filesystem links in backups."""
    files = []
    for path in sorted(p.rglob("*")):
        if path.is_symlink():
            raise ValueError(
                "Project contains a symbolic link. Remove the link before saving."
            )
        rel = path.relative_to(p)
        if not path.is_file() or any(part.startswith(".") for part in rel.parts):
            continue
        if rel.parts[0] not in DIRS or len(rel.parts) < 2:
            raise ValueError(f"Unexpected project file: {rel}")
        stat = path.stat()
        files.append((rel.as_posix(), stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))
    return files


def snapshot(p, name):
    files = inventory(p)
    sizes = {"original": 0, "frames": 0, "audio": 0, "exports": 0, "analysis": 0}
    for rel, length, *_ in files:
        folder = rel.split("/")[0]
        sizes[folder if folder in sizes else "analysis"] += length
    revision = hashlib.sha256(json.dumps([name, files]).encode()).hexdigest()
    return dict(
        name=name,
        revision=revision,
        total=sum(sizes.values()),
        sizes=sizes,
        count=len(files),
    ), files


def project_storage(pid):
    p = project(pid)
    rows = query("SELECT name FROM projects WHERE id=?", (pid,))
    if not rows:
        raise ValueError("Project not found")
    details, _ = snapshot(p, rows[0]["name"])
    return {
        **details,
        "directory": str(backup_root()),
        "busy": bool(
            query(
                "SELECT 1 FROM jobs WHERE project=? AND status IN ('running','queued','cancelling')",
                (pid,),
            )
        ),
    }


def fingerprint(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def save_all(p):
    # Write directly to the destination volume, never keep an extra project-sized ZIP in the library.
    from .exports import validate_member

    root = backup_root()
    root.mkdir(parents=True, exist_ok=True)
    row = query("SELECT name,hash FROM projects WHERE id=?", (p.name,))[0]
    info, files = snapshot(p, row["name"])
    if info["total"] > LIMIT or info["count"] >= 100000:
        raise ValueError(
            "Project exceeds the restore limit. Increase KEWAT_MAX_GB or reduce the project before archiving."
        )
    if shutil.disk_usage(root).free < info["total"] + 128 * 1024**2:
        raise ValueError(
            "Insufficient space for a complete backup. Free disk space or set KEWAT_BACKUPS to another volume."
        )
    if fingerprint(source(p)) != row["hash"]:
        raise ValueError("The imported source changed. Local files have been kept.")
    for scene in read(p / "visual-script/scenes.json", []):
        Scene.model_validate(scene)
    stem = re.sub(r"[^\w .-]+", "_", row["name"])[:36].strip(". ") or "Project"
    dest = root / f"{stem} - {time.strftime('%Y%m%d-%H%M%S')} - {uid()[:8]}.zip"
    tmp = root / (".kewat-" + os.environ.get("JOB", uid()) + ".part")
    try:
        with tmp.open("xb") as f:
            with zipfile.ZipFile(
                f, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3
            ) as z:
                for index, (rel, *_) in enumerate(files):
                    validate_member(Path(rel))
                    if index % 40 == 0:
                        progress("Saving project files", index, len(files))
                    store = Path(rel).suffix.lower() in {
                        ".jpg",
                        ".zip",
                        ".pdf",
                        ".mp4",
                        ".mkv",
                        ".webm",
                        ".mov",
                        ".m4a",
                        ".mp3",
                        ".m4v",
                    }
                    z.write(
                        p / rel,
                        rel,
                        compress_type=zipfile.ZIP_STORED
                        if store
                        else zipfile.ZIP_DEFLATED,
                    )
                z.writestr(
                    "metadata/project.json",
                    json.dumps({"name": row["name"], "version": 1}, ensure_ascii=False),
                )
            f.flush()
            os.fsync(f.fileno())
        progress("Verifying backup")
        with zipfile.ZipFile(tmp) as z:
            if (
                len(z.infolist()) != len(files) + 1
                or sum(x.file_size for x in z.infolist()) > LIMIT
                or tmp.stat().st_size > LIMIT
            ):
                raise ValueError("Backup exceeds the restore limit. Project kept.")
            if z.testzip() is not None:
                raise ValueError("Backup integrity check failed. Project kept.")
        if project_storage(p.name)["revision"] != info["revision"]:
            raise ValueError("The project changed during backup. Save it again.")
        digest = fingerprint(tmp)
        # Link only into a new filename. Existing backups must never be overwritten.
        if dest.exists():
            raise ValueError("Backup filename already exists. Please retry.")
        tmp.rename(dest)
        return dict(
            path=str(dest),
            size=dest.stat().st_size,
            sha256=digest,
            revision=info["revision"],
            count=len(files),
        )
    finally:
        tmp.unlink(missing_ok=True)


def remove_project(pid, body):
    if body.get("confirm") != pid or body.get("mode") not in ("saved", "direct"):
        raise ValueError("Confirm permanent removal of this project.")
    p = project(pid)
    info = project_storage(pid)
    if info["busy"]:
        raise ValueError("Wait for processing to finish or cancel the active job.")
    if body["mode"] == "saved":
        jid = body.get("backup")
        if not query(
            "SELECT id FROM jobs WHERE id=? AND project=? AND kind='backup' AND status='complete'",
            (jid, pid),
        ):
            raise ValueError("A verified backup of this project is required.")
        receipt = read(DATA / "results" / (jid + ".json"), {})
        path = Path(receipt.get("path", ""))
        if (
            receipt.get("revision") != info["revision"]
            or path.parent != backup_root()
            or path.is_symlink()
            or not path.is_file()
            or fingerprint(path) != receipt.get("sha256")
        ):
            raise ValueError(
                "The backup is missing, changed or out of date. Save again before deleting."
            )
    staged = DATA / (".deleting-" + pid + "-" + uid())
    try:
        with db() as con:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute("SELECT name FROM projects WHERE id=?", (pid,)).fetchone()
            if not row:
                raise ValueError("Project already removed")
            if con.execute(
                "SELECT 1 FROM jobs WHERE project=? AND status IN ('running','queued','cancelling')",
                (pid,),
            ).fetchone():
                raise ValueError("This project is processing. Try later.")
            if (
                body.get("revision") != info["revision"]
                or snapshot(p, row["name"])[0]["revision"] != info["revision"]
            ):
                raise ValueError(
                    "Project changed. Review its current size and contents before deleting."
                )
            result_ids = [
                r["id"]
                for r in con.execute("SELECT id FROM jobs WHERE project=?", (pid,))
            ]
            p.rename(staged)
            con.execute("DELETE FROM jobs WHERE project=?", (pid,))
            con.execute("DELETE FROM projects WHERE id=?", (pid,))
    except Exception:
        if staged.exists() and not p.exists():
            staged.rename(p)
        raise
    shutil.rmtree(staged)
    for jid in result_ids:
        (DATA / "results" / (jid + ".json")).unlink(missing_ok=True)
    return {"removed": info["total"]}
