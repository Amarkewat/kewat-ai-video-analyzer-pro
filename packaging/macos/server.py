"""Local-only server lifecycle for the macOS app, with one writer per library."""
import asyncio
import fcntl
import os
from pathlib import Path
import socket
import sys
import uvicorn


async def run(home):
    # Bind before reporting the URL so that the browser always reaches our own app.
    listener = socket.socket()
    for port in (8765, 8766, 0):
        try:
            listener.bind(("127.0.0.1", port))
            break
        except OSError:
            if not port:
                raise
    url = f"http://127.0.0.1:{listener.getsockname()[1]}/"
    endpoint = home / "dashboard.url"
    server = uvicorn.Server(uvicorn.Config(
        "backend.app:app", host="127.0.0.1", port=listener.getsockname()[1],
        access_log=False, timeout_graceful_shutdown=3,
    ))
    parent = os.getppid()

    async def watch():
        shown = False
        while not server.should_exit:
            if os.getppid() != parent or parent == 1 or (home / "stop").exists():
                server.should_exit = True
                return
            if server.started and not shown:
                temp = endpoint.with_suffix(".tmp")
                temp.write_text(url)
                temp.replace(endpoint)
                shown = True
            await asyncio.sleep(0.3)

    guard = asyncio.create_task(watch())
    try:
        await server.serve(sockets=[listener])
    finally:
        guard.cancel()
        endpoint.unlink(missing_ok=True)
        listener.close()


if __name__ == "__main__":
    os.umask(0o077)
    support = Path(os.environ["KEWAT_DATA"]).parent
    with (support / "server.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit(75)
        (support / "stop").unlink(missing_ok=True)
        (support / "dashboard.url").unlink(missing_ok=True)
        asyncio.run(run(support))
