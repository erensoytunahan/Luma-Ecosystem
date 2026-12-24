#!/usr/bin/env bash
cd "$(dirname "$0")" || exit 1
echo "Close Luma before setup."
bash install.sh
status=$?
if [[ -t 0 ]]; then read -r -p "Press Enter to close... " _; fi
exit "$status"
