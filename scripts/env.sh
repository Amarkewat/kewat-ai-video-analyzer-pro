set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export DYLD_FALLBACK_LIBRARY_PATH="/opt/homebrew/lib:/usr/local/lib:/usr/lib"
export PYTHONNOUSERSITE=1
umask 077
if [[ -f .env ]]; then
  while IFS='=' read -r key val || [[ -n "$key" ]]; do
    case "$key" in KEWAT_DATA|KEWAT_PORT|KEWAT_MAX_GB|KEWAT_BACKUPS) [[ -n "${!key:-}" ]] || export "$key=$val";; esac
  done < .env
fi
mkdir -p .run
