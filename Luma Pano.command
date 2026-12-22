#!/bin/bash
set -eu
cd "$(dirname "$0")"
exec python3 ./luma-life/scripts/luma_life.py dashboard
