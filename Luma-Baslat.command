#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 not found."
  echo "Install Python 3.10+ from python.org and try again."
  read -r -p "Press Enter to close..." _
  exit 1
fi

echo "Opening Luma in your browser..."
echo "Close this window or press Ctrl+C to stop."
exec python3 luma-life/scripts/luma_life.py app
