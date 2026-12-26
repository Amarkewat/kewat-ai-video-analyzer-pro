"""Build the portable source archive without local media, models or configuration."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "Kewat AI Video Analyzer Pro/"
ARCHIVE = ROOT / "Kewat-AI-Video-Analyzer-Pro-Source.zip"


def sources():
    for path in (ROOT / "packaging/macos").glob("*"):
        if path.is_file() and not path.is_symlink() and path.suffix in {
            ".m", ".c", ".py", ".sh", ".conf", ".txt", ".md"
        }:
            yield path
    guide = ROOT / "output/pdf/Kewat-AI-Mac-User-Guide-Hindi.pdf"
    if guide.is_file() and not guide.is_symlink():
        yield guide
    for name in ("backend", "src", "tests", "scripts", "public"):
        for p in (ROOT / name).rglob("*"):
            rel = p.relative_to(ROOT)
            if any(part.startswith(".") or part == "__pycache__" for part in rel.parts):
                continue
            if (
                p.is_file()
                and not p.is_symlink()
                and p.suffix in (".py", ".ts", ".tsx", ".css", ".sh", ".svg", ".html")
            ):
                yield p
    for name in (
        "benchmark.txt",
        "benchmark-review.txt",
        "mixed-speech.txt",
        "mixed-speech-review.txt",
        "test-results.txt",
        "test-hi.pdf",
        "workspace.png",
        "assets.png",
        "storage.png",
        "confirmed.png",
        "dashboard.png",
        "instagram-dashboard.png",
        "instagram.png",
        "voice-script.png",
        "find-tools.png",
        "local-ai.txt",
        "materials.png",
        "audio-map.png",
        "minute-timeline.png",
        "script-shortcut.png",
        "export-center.png",
    ):
        p = ROOT / "verification" / name
        if p.is_file() and not p.is_symlink():
            yield p
    for p in ROOT.iterdir():
        if (
            p.is_file()
            and not p.is_symlink()
            and (
                p.suffix in (".ts", ".sh", ".html", ".md")
                or p.name
                in (
                    ".env.example",
                    ".gitignore",
                    "package-lock.json",
                    "package.json",
                    "tsconfig.json",
                    "requirements.lock",
                    "requirements.txt",
                )
            )
        ):
            yield p


def main():
    tmp = ARCHIVE.with_suffix(".part")
    try:
        with ZipFile(tmp, "w", compression=ZIP_DEFLATED, compresslevel=8) as z:
            for p in sorted(sources()):
                z.write(p, PREFIX + p.relative_to(ROOT).as_posix())
        with ZipFile(tmp) as z:
            if z.testzip() is not None:
                raise ValueError("Source archive integrity check failed")
            for item in (
                "backend/app.py",
                "backend/checkpoints.py",
                "src/main.tsx",
                "src/imports.tsx",
                "src/voice.tsx",
                "backend/voice.py",
                "src/review.tsx",
                "tests/test_review.py",
                "setup.sh",
                "package-lock.json",
                "requirements.lock",
                "verification/test-results.txt",
            ):
                z.getinfo(PREFIX + item)
            count = len(z.namelist())
        tmp.replace(ARCHIVE)
        print(
            f"Verified {count} files · {ARCHIVE.name} · {ARCHIVE.stat().st_size:,} bytes"
        )
    finally:
        tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
