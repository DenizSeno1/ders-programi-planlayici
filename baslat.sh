#!/usr/bin/env bash
# Paneli açar: ./baslat.sh   (Ollama'sız bilgisayarda: ./baslat.sh --kayittan; diğer seçenekler: --help)
set -euo pipefail
cd "$(dirname "$0")"
# .venv başka bilgisayardan kopyalandıysa ya da kurulum yarıda kaldıysa panel açılmaz; baştan söyle
if ! .venv/bin/python -c "import sys, importlib.util as u; sys.exit(not all(map(u.find_spec, ('ortools', 'pydantic', 'openai', 'dotenv'))))" 2>/dev/null; then
  echo "Bu bilgisayarda kurulum yapılmamış ya da yarıda kalmış (klasör başka bir bilgisayardan"
  echo "kopyalandıysa kurulum yeniden gerekir). Önce ./kurulum.sh, sonra ./baslat.sh çalıştırın."
  exit 1
fi
export PYTHONUTF8=1
exec .venv/bin/python -m planlayici.panel ${@+"$@"}
