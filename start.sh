#!/bin/bash
source "$(dirname "$0")/scripts/env.sh"
[[ -x .venv/bin/python && -f dist/index.html ]] || { echo "Run bash setup.sh first."; exit 1; }
if [[ -f .run/pid ]] && kill -0 "$(cat .run/pid)" 2>/dev/null && [[ -s .run/url ]]; then
  echo "Already running at $(cat .run/url)"
  exit 0
fi
port=$(.venv/bin/python - <<'PY'
import socket, os
with socket.socket() as sock:
    sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    try:sock.bind(("127.0.0.1",int(os.getenv("KEWAT_PORT","8765"))))
    except OSError:sock.bind(("127.0.0.1",0))
    print(sock.getsockname()[1])
PY
)
url="http://127.0.0.1:$port"
pid=$(.venv/bin/python - "$port" <<'PY_START'
import subprocess,sys
with open(".run/server.log","w") as log:
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","backend.app:app","--host","127.0.0.1","--port",sys.argv[1],"--timeout-graceful-shutdown","4","--no-access-log"],start_new_session=True,stdin=subprocess.DEVNULL,stdout=log,stderr=log)
    print(proc.pid)
PY_START
)
echo "$pid" >.run/pid
echo "$url" >.run/url
for n in {1..100}; do
  if ! kill -0 "$pid" 2>/dev/null; then cat .run/server.log; exit 1; fi
  if curl --noproxy '*' --silent --fail "$url/api/v1/session" >/dev/null; then
    echo "Kewat AI Video Analyzer Pro · $url"
    if [[ "${KEWAT_OPEN:-1}" == 1 ]]; then open "$url"; fi
    exit 0
  fi
  sleep .25
done
echo "Startup not confirmed. Inspect .run/server.log."
exit 1
