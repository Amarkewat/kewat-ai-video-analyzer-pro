#!/bin/bash
source "$(dirname "$0")/scripts/env.sh"
[[ -f .run/pid ]] || { echo "Already stopped";exit 0; }
pid=$(cat .run/pid)
if [[ "$pid" =~ ^[0-9]+$ ]] && ps -p "$pid" -o command= | grep -q 'uvicorn backend.app:app'; then
 kill -TERM "$pid"
 for n in {1..60};do kill -0 "$pid" 2>/dev/null || break; sleep .2; done
 if kill -0 "$pid" 2>/dev/null; then echo "Server is still shutting down";exit 1;fi
fi
rm -f .run/{pid,url}
echo 'Stopped'
