#!/usr/bin/env bash
set -euo pipefail
umask 077
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
command -v python3 >/dev/null || { echo "Install Python 3.10+ from python.org"; exit 1; }
if [[ "${1:-}" == "--core" ]]; then
  shift
  exec python3 "$ROOT_DIR/luma-core/install.py" "$@"
fi
exec python3 -B "$ROOT_DIR/luma_setup.py" "$@"
