#!/bin/bash
source "$(dirname "$0")/scripts/env.sh"
bash check_dependencies.sh
python=$(command -v python3.13 || command -v python3.12 || true)
[[ -n "$python" ]] || { echo "Install python@3.13 with Homebrew, then run setup again.";exit 1; }
[[ -x .venv/bin/python ]] || "$python" -m venv .venv
if .venv/bin/python -c 'import sys;sys.exit(sys.version_info[:2]!=(3,13))';then deps=requirements.lock;else deps=requirements.txt;fi
.venv/bin/python -m pip install --disable-pip-version-check -r "$deps"
.venv/bin/python -m pip check
npm ci --no-audit --no-fund
npm run build
.venv/bin/python -c 'from backend.models import *
from backend.core import DATA
DATA.mkdir(exist_ok=True,parents=True)
for key in ("eng","hin","mar"):
 if not locate(key):download(key)'
echo "Run bash download_models.sh for optional model installation. Run bash start.sh to launch."
