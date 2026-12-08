#!/usr/bin/env bash
# Paneli açar: ./baslat.sh   (Ollama'sız bilgisayarda: ./baslat.sh --kayittan; diğer seçenekler: --help)
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo "Önce kurulumu yapın: ./kurulum.sh"
  exit 1
fi
export PYTHONUTF8=1
exec .venv/bin/python -m planlayici.panel ${@+"$@"}
