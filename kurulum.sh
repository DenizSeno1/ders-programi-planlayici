#!/usr/bin/env bash
# Ders programı planlayıcısı · macOS / Linux kurulumu
#
#   ./kurulum.sh [--kayittan] [--canli] [--model AD] [--model-indir] [--sonuc-zip YOL] [--test-yok] [--sessiz]
#
# Python 3.12–3.14'ü bulur (3.15 için OR-Tools paketi henüz yok), .venv'i kurar ve paketleri yükler;
# gerisini (.env, deney sonuçları, Ollama, testler, denetim) python -m planlayici.kurulum yapar.
# Yeniden çalıştırılabilir. Ayrıntılar ve sorun giderme: docs/KURULUM.md
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONUTF8=1

case "$(uname -s)" in
  MINGW* | MSYS* | CYGWIN*)
    echo "Windows'ta kurulum.cmd'yi kullanın (çift tıklayın ya da: kurulum.cmd)."
    exit 1
    ;;
esac

uygun_python() {
  local aday surum
  for aday in python3.14 python3.13 python3.12 python3 python; do
    command -v "$aday" >/dev/null 2>&1 || continue
    surum=$("$aday" -c 'import sys; print("%d%02d" % sys.version_info[:2])' 2>/dev/null) || continue
    if [ "$surum" -ge 312 ] && [ "$surum" -le 314 ]; then
      command -v "$aday"
      return 0
    fi
  done
  return 1
}

echo "Ders programı planlayıcısı · kurulum ($(uname -s))"
echo "Klasör: $(pwd)"
echo
echo "== Python 3.12–3.14"
if ! PY=$(uygun_python); then
  echo "HATA: Python 3.12, 3.13 ya da 3.14 bulunamadı (3.15 henüz desteklenmiyor: OR-Tools paketi yok)."
  if [ "$(uname -s)" = "Darwin" ]; then
    echo "Kurmak için: brew install python@3.14  ya da  https://www.python.org/downloads/"
  else
    echo "Kurmak için dağıtımınızın paketi (Ubuntu 24.04: sudo apt install python3 python3-venv) ya da https://www.python.org/downloads/"
  fi
  exit 1
fi
echo "Python: $PY ($("$PY" --version 2>&1))"

echo
echo "== Sanal ortam (.venv) ve paketler"
# Klasör başka bir bilgisayardan kopyalandıysa .venv/bin/python olmayan bir Python'u gösterir
if [ -e .venv/bin/python ] || [ -L .venv/bin/python ]; then
  if ! .venv/bin/python -c 'import sys; sys.exit(0 if (3, 12) <= sys.version_info[:2] <= (3, 14) else 1)' 2>/dev/null \
     || ! .venv/bin/python -m pip --version >/dev/null 2>&1; then
    echo "UYARI: .venv uygun olmayan ya da bozuk bir Python'la kurulmuş; yeniden oluşturuluyor."
    rm -rf .venv
  fi
fi
if [ ! -x .venv/bin/python ]; then
  if ! "$PY" -m venv .venv; then
    rm -rf .venv
    echo "HATA: .venv oluşturulamadı. Debian/Ubuntu'da venv paketi gerekir: sudo apt install python3-venv"
    exit 1
  fi
  echo ".venv oluşturuldu."
else
  echo ".venv zaten var."
fi
echo "Paketler yükleniyor (ilk kurulumda OR-Tools, numpy, pandas gibi paketler internetten iner; birkaç dakika sürebilir)."
if ! .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt; then
  echo "HATA: Paketler yüklenemedi; internet bağlantısını ve yukarıdaki hatayı kontrol edin."
  exit 1
fi
echo "Paketler hazır."

exec .venv/bin/python -m planlayici.kurulum ${@+"$@"}
