#!/bin/bash
source "$(dirname "$0")/scripts/env.sh"
.venv/bin/python -c '
from backend.models import *
from backend.core import DATA
import sys
DATA.mkdir(exist_ok=True,parents=True)
for key in sys.argv[1:] or ["base","vision","projector"]:
    if key not in catalog:raise SystemExit("Unknown model. Options: "+", ".join(catalog))
    if locate(key):print("Already installed",key);continue
    if input(f"Download {catalog[key][0]} ({catalog[key][3]/1e6:.1f} MB) now? [y/N] ").lower() in ("y","yes"):download(key)
' "$@"
