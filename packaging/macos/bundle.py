"""Build the private Apple Silicon app from the project's installed, pinned environment."""
from pathlib import Path
import hashlib
import os
import plistlib
import shutil
import subprocess
import sys
import sysconfig

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT / ".run/macos"
IMAGE = WORK / "image"
NAME = "Kewat AI Video Analyzer Pro"
APP = IMAGE / (NAME + ".app")
CONTENTS = APP / "Contents"
RES = CONTENTS / "Resources"
SITE = RES / "web"
RUNTIME = RES / "runtime"
LIB = RUNTIME / "lib"
BIN = RUNTIME / "bin"
BREW = Path("/opt/homebrew")
LICENSES = RES / "Licenses"
V = f"python{sys.version_info.major}.{sys.version_info.minor}"
FRAMEWORK = Path(sys.base_prefix).resolve()
codesigned = set()
origins = {}
packages = set()


def run(*args):
    proc = subprocess.run([str(x) for x in args], capture_output=True, text=True)
    if proc.returncode:
        raise RuntimeError(f"{args[0]} failed: {proc.stderr[-1800:]} {proc.stdout[-650:]}")
    return proc.stdout


def sign(path):
    run("codesign", "--force", "--sign", "-", "--timestamp=none", path)


def copy(src, dest, executable=False):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    dest.chmod(0o755 if executable else 0o644)


def add_binary(src, dst):
    src = src.resolve(strict=True)
    if dst in origins:
        if origins[dst] != src:
            raise ValueError(f"Conflicting libraries: {src}, {origins[dst]}")
        return
    if not src.is_relative_to(BREW / "Cellar"):
        raise ValueError(f"Unexpected external dependency {src}")
    origins[dst] = src
    packages.add(BREW / "Cellar" / Path(*src.relative_to(BREW / "Cellar").parts[:2]))
    copy(src, dst, True)


def fix_binary(dest, src, deps):
    changes = []
    if dest.is_relative_to(LIB / V / "site-packages"):
        # macOS wheels carry their own relative libraries. The first dylib
        # entry is often an install ID, not an external dependency.
        deps = [d for d in deps if d.startswith(("@loader_path/", "/opt/homebrew/"))]
    for name in deps:
        if name.startswith(("/usr/lib/", "/System/Library/", "/Library/Apple/")):
            continue
        if name.startswith("@loader_path/"):
            if not (dest.parent / name[13:]).is_file():
                raise ValueError(f"Missing relative library {dest.name}: {name}")
            continue
        if name.startswith("@rpath/"):
            relative = name[len("@rpath/"):]
            options = [src.parent / relative, src.parent.parent / "lib" / relative, BREW / "lib" / relative]
            original = next(x for x in options if x.exists())
        elif name.startswith("/opt/homebrew/"):
            original = Path(name)
        else:
            raise ValueError(f"Unexpected library {dest.name}: {name}")
        if original.resolve() == src.resolve():
            continue
        target = LIB / original.name
        add_binary(original, target)
        new = ("@loader_path/" if dest.parent == LIB else "@executable_path/../lib/") + target.name
        changes.extend(["-change", name, new])
    if dest.parent == LIB and (dest.suffix == ".dylib" or dest.name == "Python"):
        changes.extend(["-id", "@rpath/" + dest.name])
    if changes:
        dest.chmod(0o755)
        run("install_name_tool", *changes, dest)
    if changes:
        sign(dest)
    elif subprocess.run(["codesign", "-v", dest], capture_output=True).returncode:
        sign(dest)
    codesigned.add(dest)


def relocate():
    more = sorted(p for p in LIB.rglob("*") if p.suffix in {".so", ".dylib"} and p.is_file())
    while more or set(origins) - codesigned:
        batch = sorted((set(more) | set(origins)) - codesigned)[:60]
        more = [p for p in more if p not in batch]
        deps = {path: [] for path in batch}
        for line in run("otool", "-arch", "arm64", "-L", *batch).splitlines():
            if not line.startswith("\t"):
                key = Path(line.split(" (architecture")[0].removesuffix(":"))
            else:
                lib = line.strip().split(" (compatibility version")[0]
                if lib not in deps[key]:
                    deps[key].append(lib)
        for path in batch:
            fix_binary(path, origins.get(path, path), deps[path])
    print(f"Native libraries and programs checked: {len(codesigned)}", flush=True)


def install_runtime():
    if sys.version_info[:2] != (3, 13) or os.uname().machine != "arm64":
        raise ValueError("Build with the project's Python 3.13 on Apple Silicon")
    print("Copying Python and application dependencies", flush=True)
    ignored = shutil.ignore_patterns("site-packages", "__pycache__", "*.pyc", "*.pyo", "*.a", "test", "tests", "idlelib", "ensurepip", "tkinter", "turtledemo", "libpython*.dylib", ".DS_Store")
    shutil.copytree(FRAMEWORK / "lib" / V, LIB / V, ignore=ignored)
    packages_path = Path(sysconfig.get_path("purelib"))
    shutil.copytree(packages_path, LIB / V / "site-packages",
        ignore=shutil.ignore_patterns("*.pyc", "*.pyo", "__pycache__", "tests", "pip", "pip-*.dist-info", "_pytest", "pytest", "pytest-*.dist-info", ".DS_Store", "*.pth"))
    add_binary(FRAMEWORK / "Python", LIB / "Python")
    # Use CPython's normal entry point without the framework's Python.app redirect.
    run("clang", "-arch", "arm64", "-O2", HERE / "python.c", FRAMEWORK / "Python",
        "-Wl,-headerpad_max_install_names", "-o", BIN / V)
    for tool in ["ffmpeg", "ffprobe", "llama-server", "whisper-cli", "tesseract", "deno"]:
        add_binary(BREW / "bin" / tool, BIN / tool)
    for file in (BREW / "opt/ggml/libexec").glob("libggml-*.so"):
        add_binary(file, BIN / file.name)
    for name in ["libgobject-2.0.0", "libpango-1.0.0", "libpangoft2-1.0.0", "libharfbuzz.0",
                 "libharfbuzz-subset.0", "libharfbuzz-vector.0", "libfontconfig.1"]:
        file = name + ".dylib"
        add_binary(BREW / "lib" / file, LIB / file)
    # Explicit paths for dlopen even when sandbox-exec strips DYLD_* variables.
    ffi = LIB / V / "site-packages/weasyprint/text/ffi.py"
    code = ffi.read_text()
    start = "def _dlopen(ffi, *names, allow_fail=False):"
    assert code.count(start) == 1
    code = code.replace(start, start + '''
    # Resolve the packaged copy before searching the host.
    from pathlib import Path
    lib = Path(__file__).resolve().parents[4]
    for name in names:
        if name.endswith(".dylib"):
            full = lib / name
            if not full.exists():
                full = lib / name.replace(".dylib", ".0.dylib")
            if full.is_file():
                return ffi.dlopen(str(full), ffi.RTLD_NOW)
''')
    ffi.write_text(code)
    copy(HERE / "fonts.conf", RUNTIME / "fonts.conf")
    relocate()
    fix_binary(BIN / V, BIN / V, [str(BREW / "opt/python@3.13/Frameworks/Python.framework/Versions/3.13/Python")])
    for package in sorted(packages):
        for src in package.iterdir():
            if src.name.upper().startswith(("LICENSE", "COPYING", "NOTICE", "COPYRIGHT", "AUTHORS")) and src.is_file():
                copy(src, LICENSES / package.parent.name / src.name)
    (LICENSES / "Native components.txt").write_text(
        "Local Apple Silicon build. Native components from Homebrew.\n" +
        "\n".join(f"{p.parent.name} {p.name}" for p in sorted(packages)) + "\n"
    )


def install_models():
    sys.path.insert(0, str(ROOT))
    from backend.models import catalog
    print("Checking and copying only approved model files", flush=True)
    names = []
    for key in ("tiny", "base", "vision", "projector", "eng", "hin", "mar"):
        filename, url, digest, size = catalog[key]
        path = ROOT / "models" / filename
        if path.is_symlink() or not path.is_file():
            raise RuntimeError(f"Missing model {filename}")
        with path.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != digest:
                raise RuntimeError(f"Unverified model {filename}")
        copy(path, SITE / "models" / filename)
        names.append(f"{filename}\n{url}{filename}\nSHA-256 {digest}\n")
    (LICENSES / "Model sources.txt").write_text("\n".join(names))


def update():
    for path in (SITE / "backend", SITE / "dist"):
        if path.exists():
            shutil.rmtree(path)
    for src in (ROOT / "backend").glob("*.py"):
        copy(src, SITE / "backend" / src.name)
    shutil.copytree(ROOT / "dist", SITE / "dist", ignore=shutil.ignore_patterns(".DS_Store"))
    font = Path("node_modules/@fontsource/noto-sans-devanagari/files/noto-sans-devanagari-devanagari-400-normal.woff")
    copy(ROOT / font, SITE / font)
    for package in ("@fontsource/noto-sans-devanagari", "@fontsource-variable/inter", "lucide-react", "react", "react-dom", "tailwindcss"):
        for src in (ROOT / "node_modules" / package).glob("LICENSE*"):
            copy(src, LICENSES / package / src.name)
    copy(HERE / "server.py", SITE / "mac_server.py")
    copy(HERE / "Read Me.txt", IMAGE / "Read Me.txt")
    copy(HERE / "Read Me.txt", RES / "Read Me.txt")
    copy(ROOT / "output/pdf/Kewat-AI-Mac-User-Guide-Hindi.pdf", RES / "User Guide.pdf")
    copy(RES / "User Guide.pdf", IMAGE / "User Guide.pdf")
    with (CONTENTS / "Info.plist").open("wb") as file:
        plistlib.dump(dict(CFBundleName=NAME, CFBundleDisplayName=NAME, CFBundlePackageType="APPL",
            CFBundleExecutable="Kewat", CFBundleIdentifier="com.kewatai.videoanalyzerpro",
            CFBundleShortVersionString="1.1.0", CFBundleVersion="2",
            CFBundleIconFile="Kewat.icns", LSMinimumSystemVersion="27.0",
            LSUIElement=True, NSHighResolutionCapable=True,
            NSDownloadsFolderUsageDescription="Save verified backups to your Downloads folder."), file)
    run("clang", "-O2", "-arch", "arm64", "-fobjc-arc", "-framework", "Cocoa",
        HERE / "Launcher.m", "-o", CONTENTS / "MacOS/Kewat")
    run("clang", "-O2", "-fobjc-arc", "-framework", "Cocoa", HERE / "Icon.m", "-o", WORK / "icon")
    run(WORK / "icon", WORK / "Kewat.iconset")
    run("iconutil", "-c", "icns", WORK / "Kewat.iconset", "-o", RES / "Kewat.icns")
    if any(p.is_symlink() for p in APP.rglob("*")):
        raise RuntimeError("Unexpected symlink inside app")
    sign(APP)
    run("codesign", "--verify", "--deep", "--strict", APP)
    print("Verified", APP, flush=True)


if __name__ == "__main__":
    os.umask(0o022)
    if "--update" not in sys.argv:
        if IMAGE.exists():
            shutil.rmtree(IMAGE)
        for x in (LIB, BIN, SITE, CONTENTS / "MacOS", LICENSES):
            x.mkdir(parents=True, exist_ok=True)
        (IMAGE / "Applications").symlink_to("/Applications", target_is_directory=True)
        install_runtime()
        install_models()
    if "--runtime" not in sys.argv:
        update()
