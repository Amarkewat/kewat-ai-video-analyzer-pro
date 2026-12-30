#!/bin/bash
source "$(dirname "$0")/scripts/env.sh"
npm run build
npm test
profile='(version 1)(allow default)(deny network-outbound)(allow network-outbound (remote ip "localhost:*"))'
sandbox-exec -p "$profile" .venv/bin/python -m pytest -q tests
.venv/bin/python tests/fixture.py .run/controlled.mp4
npm run e2e
if [[ "${KEWAT_BENCHMARK:-0}" == 1 ]];then
 sandbox-exec -p "$profile" .venv/bin/python tests/benchmark.py
fi
