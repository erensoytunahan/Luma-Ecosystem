#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 bulunamadi / Python 3 not found."
  echo "Lutfen python.org adresinden Python 3.9+ kurun ve tekrar deneyin."
  read -r -p "Kapatmak icin Enter tusuna basin..." _
  exit 1
fi

echo "Luma aciliyor... Tarayiciniz otomatik olarak acilacak."
echo "Kapatmak icin bu pencereyi kapatabilir veya Ctrl+C basabilirsiniz."
exec python3 luma-life/scripts/luma_life.py app
