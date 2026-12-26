"""An explicit import session. Only public HTTPS endpoints, no cookie or credential sources."""

import ipaddress
import json
import os
import re
import select
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from .core import DATA, FORMATS, LIMIT, ff, progress, register, reserve

INSTAGRAM_HOSTS = {"instagram.com", "www.instagram.com", "m.instagram.com"}
INSTAGRAM_SHARE = re.compile(r"/share/(?:reel/|p/)?[A-Za-z0-9_-]{3,64}/?")
INSTAGRAM_PATH = re.compile(
    r"/(?:(?!share/)[A-Za-z0-9_][A-Za-z0-9_.]{0,29}/)?(reels?|p|tv)/([A-Za-z0-9_-]{3,28})/?"
)
INSTAGRAM_HELP = (
    "Paste a public Instagram Reel or single video post link ending in /reel/…, /p/… or /tv/…. "
    "You can also choose a saved video."
)


def public(host):
    if not host or host.endswith(".local") or "%" in host:
        raise ValueError("A public host is required")
    result = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    for _, _, _, _, addr in result:
        ip = ipaddress.ip_address(addr[0])
        if not ip.is_global or ip.is_multicast or ip.is_reserved:
            raise ValueError("Private and reserved network addresses are blocked")
    return result[0]


def normalize_source(url, expected=None):
    """Validate before enqueueing. Keep Instagram tracking tokens out of job history."""
    if (
        not isinstance(url, str)
        or len(url) > 8192
        or any(ord(c) < 32 or ord(c) == 127 for c in url)
    ):
        raise ValueError("Enter a valid HTTPS video link.")
    url = url.strip()
    u = urlsplit(url)
    if (
        u.scheme != "https"
        or not u.hostname
        or u.port not in (443, None)
        or u.username is not None
        or "\\" in url
        or any(c.isspace() for c in url)
    ):
        raise ValueError("Enter an authorized public HTTPS URL without credentials")
    if expected == "instagram" or u.hostname in INSTAGRAM_HOSTS:
        if u.hostname in INSTAGRAM_HOSTS and INSTAGRAM_SHARE.fullmatch(u.path):
            return "https://www.instagram.com" + u.path.rstrip("/") + "/", "instagram"
        match = INSTAGRAM_PATH.fullmatch(u.path)
        if u.hostname not in INSTAGRAM_HOSTS or not match or match[2] == "audio":
            raise ValueError(INSTAGRAM_HELP)
        kind = "reel" if match[1] == "reels" else match[1]
        return f"https://www.instagram.com/{kind}/{match[2]}/", "instagram"
    yt = u.hostname in (
        "youtube.com",
        "www.youtube.com",
        "music.youtube.com",
        "m.youtube.com",
        "youtu.be",
    )
    if yt and (u.path in ("/playlist", "/live", "/channel") or u.path.startswith("/@")):
        raise ValueError("Enter one video, not a channel or playlist")
    return url, "youtube" if yt else "direct"


def check(url, expected=None):
    url, platform = normalize_source(url, expected)
    public(urlsplit(url).hostname)
    return url, platform


def resolve_instagram_share(url, client):
    """Follow only Instagram share redirects leading to one video permalink."""
    message = "Open the Instagram post and copy its full Reel or video link, or choose a saved video."
    for _ in range(3):
        with client.stream("GET", url, follow_redirects=False) as response:
            if not response.has_redirect_location:
                raise ValueError(message)
            target = urljoin(url, response.headers["location"])
        client.cookies.clear()
        try:
            url, _ = normalize_source(target, "instagram")
        except ValueError:
            raise ValueError(message) from None
        if not INSTAGRAM_SHARE.fullmatch(urlsplit(url).path):
            return url
    raise ValueError(message)


def instagram_metadata(data):
    if data.get("_type") in ("playlist", "multi_video") or "entries" in data:
        raise ValueError(
            "This is a carousel. Choose a saved copy of the individual video."
        )
    if (
        data.get("is_live")
        or data.get("has_drm")
        or data.get("availability")
        in ("private", "needs_auth", "premium_only", "subscriber_only")
    ):
        raise ValueError(
            "This Instagram video is restricted or live. Choose a public video you can import."
        )
    if not any(
        f.get("vcodec") != "none"
        and not f.get("has_drm")
        and f.get("protocol") == "https"
        for f in data.get("formats") or []
    ):
        raise ValueError(
            "No supported video found in this Instagram post. Choose a Reel or a saved video."
        )
    return {
        "platform": "Instagram",
        "title": data.get("title") or "Instagram video",
        "creator": data.get("channel") or data.get("uploader"),
        "duration": data.get("duration"),
        "description": data.get("description"),
        "upload_date": data.get("upload_date"),
        "width": data.get("width"),
        "height": data.get("height"),
        "filesize_approx": data.get("filesize") or data.get("filesize_approx"),
    }


class Gateway(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_CONNECT(self):
        try:
            hostname, port = self.path.rsplit(":", 1)
            if port != "443":
                raise ValueError()
            fam, t, proto, _, addr = public(hostname.strip("[]"))
            with socket.socket(fam, t, proto) as remote:
                remote.settimeout(30)
                remote.connect(addr)
                self.send_response(200)
                self.end_headers()
                pair = [self.connection, remote]
                while True:
                    ready = select.select(pair, [], [], 45)[0]
                    if not ready:
                        return
                    for conn in ready:
                        chunk = conn.recv(65536)
                        if not chunk:
                            return
                        (remote if conn == pair[0] else pair[0]).sendall(chunk)
        except (OSError, ValueError):
            self.send_error(403)


def direct_suffix(path, content_type):
    media = content_type.split(";")[0].strip().lower()
    suffix = {
        "video/mp4": ".mp4",
        "video/x-m4v": ".m4v",
        "video/webm": ".webm",
        "video/x-matroska": ".mkv",
        "video/quicktime": ".mov",
        "video/x-msvideo": ".avi",
        "audio/mpeg": ".mp3",
        "audio/mp4": ".m4a",
        "audio/wav": ".wav",
        "audio/x-wav": ".wav",
    }.get(media)
    if suffix:
        return suffix
    ext = Path(path).suffix.lower()
    if (
        media in ("", "application/octet-stream", "binary/octet-stream")
        and ext[1:] in FORMATS
    ):
        return ext
    raise ValueError(
        "This link did not return a supported audio or video file. Use the public media link, YouTube or Instagram import, or choose a saved file."
    )


def importer(args):
    url, platform = check(args["url"], args.get("platform"))
    instagram = platform == "instagram"
    import httpx

    with (
        ThreadingHTTPServer(("127.0.0.1", 0), Gateway) as server,
        tempfile.TemporaryDirectory(dir=DATA, prefix="transfer-") as tmp,
    ):
        threading.Thread(target=server.serve_forever, daemon=True).start()
        proxy = f"http://127.0.0.1:{server.server_port}"
        try:
            if instagram and INSTAGRAM_SHARE.fullmatch(urlsplit(url).path):
                with httpx.Client(proxy=proxy, trust_env=False, timeout=15) as client:
                    url = resolve_instagram_share(url, client)
            if platform in ("youtube", "instagram"):
                env = dict(os.environ, NO_PROXY="", no_proxy="")
                cmd = [
                    sys.executable,
                    "-m",
                    "yt_dlp",
                    "--ignore-config",
                    "--no-plugin-dirs",
                    "--no-playlist",
                    "--no-remote-components",
                    "--proxy",
                    proxy,
                    "--no-cache-dir",
                    "--socket-timeout",
                    "20",
                    "--retries",
                    "2",
                    "--no-warnings",
                    "--max-filesize",
                    str(LIMIT),
                    "--match-filter",
                    "!is_live & !has_drm",
                ]
                if instagram:
                    cmd += ["--use-extractors", "Instagram", "--playlist-items", "1"]
                if sys.platform == "darwin":
                    cmd = [
                        "sandbox-exec",
                        "-p",
                        f'(version 1)(allow default)(deny network-outbound)(allow network-outbound (remote ip "localhost:{server.server_port}"))',
                    ] + cmd
                try:
                    probe = subprocess.run(
                        cmd + ["-J", "--", url],
                        capture_output=True,
                        timeout=120,
                        env=env,
                    )
                except subprocess.TimeoutExpired:
                    raise ValueError(
                        "Video lookup timed out. Try the public link again or choose a saved video."
                    ) from None
                if probe.returncode or not probe.stdout.strip():
                    if instagram:
                        raise ValueError(
                            "Instagram could not provide a public video. Check the link or choose a saved video. Private and login-only posts are unsupported."
                        )
                    raise ValueError(
                        "Video unavailable or access restricted. Use an authorized local file. "
                        + probe.stderr.decode(errors="replace")[-250:]
                    )
                d = json.loads(probe.stdout)
                info = (
                    instagram_metadata(d)
                    if instagram
                    else {
                        key: d.get(key)
                        for key in [
                            "title",
                            "channel",
                            "duration",
                            "description",
                            "upload_date",
                            "filesize_approx",
                            "thumbnail",
                        ]
                    }
                )
                if not instagram:
                    info["subtitles"] = list(d.get("subtitles") or {})
                    info["resolutions"] = sorted(
                        {x["height"] for x in d.get("formats", []) if x.get("height")}
                    )
                if args.get("preview"):
                    return info
                q = args["quality"]
                height = (
                    "" if q == "best" else f"[height<={int(q)}]" if q != "audio" else ""
                )
                fmt = (
                    "best[ext=mp4][protocol=https]/best[protocol=https]/bestvideo[protocol=https]+bestaudio[protocol=https]/bestvideo[protocol=https]"
                    if instagram
                    else "bestaudio[ext=m4a]/bestaudio"
                    if q == "audio"
                    else f"bestvideo{height}[ext=mp4][protocol=https]+bestaudio[ext=m4a][protocol=https]/best{height}[protocol=https]/bestvideo{height}[protocol=https]+bestaudio[protocol=https]"
                )
                args2 = cmd + [
                    "--newline",
                    "--progress",
                    "--progress-template",
                    "download:%(progress.downloaded_bytes)s|%(progress.total_bytes_estimate)s|%(progress._speed_str)s|%(progress._eta_str)s",
                    "-f",
                    fmt,
                    "-o",
                    str(Path(tmp) / "media.%(ext)s"),
                    "--merge-output-format",
                    "mkv",
                    "--",
                    url,
                ]
                with subprocess.Popen(
                    args2,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    env=env,
                ) as proc:
                    last = ""
                    for line in proc.stdout:
                        last = line.strip()
                        data = last.split("|")
                        if len(data) == 4 and data[0].isdigit():
                            progress(
                                "Download · " + data[2] + " · ETA " + data[3],
                                int(data[0]),
                                int(data[1]) if data[1].isdigit() else 0,
                            )
                        if (
                            sum(
                                x.stat().st_size
                                for x in Path(tmp).glob("*")
                                if x.is_file()
                            )
                            > LIMIT
                        ):
                            proc.kill()
                            raise ValueError("File size limit exceeded")
                    if proc.wait():
                        if instagram:
                            raise ValueError(
                                "Instagram download failed. Try the public post link again or choose a saved video."
                            )
                        raise ValueError(
                            "Import failed. Try another resolution or upload a local file. "
                            + last[-300:]
                        )
                files = [
                    x
                    for x in Path(tmp).glob("media.*")
                    if x.is_file() and x.suffix[1:] in FORMATS | {"opus"}
                ]
                if len(files) != 1:
                    raise ValueError(
                        "A single playable file was not returned. Choose a saved video."
                    )
                path = files[0]
                if path.suffix == ".opus":
                    ff("-i", path, "-vn", Path(tmp) / "audio.m4a")
                    path = Path(tmp) / "audio.m4a"
            else:
                file = Path(urlsplit(url).path).name
                with (
                    httpx.Client(
                        proxy=proxy, trust_env=False, follow_redirects=True, timeout=45
                    ) as c,
                    c.stream("GET", url) as r,
                ):
                    r.raise_for_status()
                    suffix = direct_suffix(
                        r.url.path or file, r.headers.get("content-type", "")
                    )
                    path = Path(tmp) / ("media" + suffix)
                    total = int(r.headers.get("content-length", 0))
                    reserve(total)
                    info = dict(title=Path(file).stem, filesize_approx=total)
                    if args.get("preview"):
                        return info
                    start = time.time()
                    with path.open("wb") as f:
                        for chunk in r.iter_bytes(1024**2):
                            f.write(chunk)
                            if f.tell() > LIMIT:
                                raise ValueError("Download limit exceeded")
                            reserve()
                            speed = f.tell() / max(0.01, time.time() - start)
                            progress(
                                f"Downloading · {speed / 1e6:.1f} MB/s"
                                + (
                                    f" · ETA {int((total - f.tell()) / speed)}s"
                                    if total
                                    else ""
                                ),
                                f.tell(),
                                total,
                            )
            return register(
                path, (info["title"] or "Import").replace("/", "-") + path.suffix, info
            )
        finally:
            server.shutdown()
