#!/bin/bash
source "$(dirname "$0")/scripts/env.sh"
sw_vers; uname -m; sysctl hw.memsize; df -h .
for bin in brew node npm python3.13 python3.12 ffmpeg ffprobe yt-dlp deno tesseract whisper-cli llama-server ollama;do
  command -v "$bin" || echo "Missing: $bin"
done
if [[ -d models/tessdata ]] && command -v tesseract >/dev/null; then tesseract --tessdata-dir models/tessdata --list-langs;fi
if [[ -x .venv/bin/python ]];then
 .venv/bin/python -m pip check
 .venv/bin/python -c 'from backend.models import status
for key,model in status().items():print(key,"installed" if model["installed"] else "not installed")'
fi
echo "Install missing prerequisites manually with Homebrew after review. See INSTALLATION.md. Ollama is optional."
