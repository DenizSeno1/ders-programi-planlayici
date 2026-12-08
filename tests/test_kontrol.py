"""Kurulum denetimi (planlayici.kontrol), kurulum adımları (planlayici.kurulum) ve kurulum betikleri."""

import io
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from planlayici import kontrol, kurulum
from planlayici.panel import islemler

KOK = Path(__file__).resolve().parents[1]


# --- kontrol ------------------------------------------------------------------------------------


@pytest.mark.parametrize("surum,durum", [((3, 12), "tamam"), ((3, 14), "tamam"), ((3, 15), "hata"), ((3, 11), "hata")])
def test_python_surumu(surum, durum):
    b = kontrol.python_surumu(surum)
    assert b.durum == durum
    if surum == (3, 15):
        assert "OR-Tools" in b.ayrinti


def test_bu_ortam_destekleniyor():
    assert kontrol.python_surumu().durum == "tamam"
    assert kontrol.paketler().durum == "tamam"
    b = kontrol.cozucu()
    assert b.durum == "tamam" and "40 ders saati" in b.ayrinti


def test_yol_uzunlugu():
    assert kontrol.yol_uzunlugu(Path("C:/projeler/ders-programi-planlayici"), windows=True).durum == "tamam"
    uzun = Path("C:/Users/" + "x" * 90 + "/ders-programi-planlayici")
    assert kontrol.yol_uzunlugu(uzun, windows=True).durum == "uyari"
    assert kontrol.yol_uzunlugu(uzun, windows=False) is None
    b = kontrol.yol_uzunlugu(Path("/home/a/OneDrive/ders-programi-planlayici"), windows=False)
    assert b.durum == "uyari" and "OneDrive" in b.ayrinti


AYAR = {"kayit": "", "base_url": "http://localhost:11434/v1", "model": "gemma4:12b"}


def _llm(monkeypatch, yuklu, modeller=("gemma4:12b",), ulasilabilir=True):
    monkeypatch.setattr(islemler, "llm_durumu", lambda: {
        "ulasilabilir": ulasilabilir, "modeller": list(modeller), "yuklu": yuklu, "hata": None})
    return kontrol.llm(AYAR)


def test_llm_baglam_penceresi(monkeypatch):
    kisa = _llm(monkeypatch, [{"ad": "gemma4:12b", "gpu_yuzde": 100, "baglam": 4096}])
    assert kisa[-1].durum == "hata" and "4096" in kisa[-1].baslik and "OLLAMA_CONTEXT_LENGTH=8192" in kisa[-1].cozum
    iyi = _llm(monkeypatch, [{"ad": "gemma4:12b", "gpu_yuzde": 100, "baglam": 8192}])
    assert [b.durum for b in iyi] == ["tamam", "tamam"]
    yari = _llm(monkeypatch, [{"ad": "gemma4:12b", "gpu_yuzde": 60, "baglam": 8192}])
    assert yari[-1].durum == "uyari" and "%60" in yari[-1].ayrinti
    eski = _llm(monkeypatch, [{"ad": "gemma4:12b", "gpu_yuzde": None, "baglam": None}])
    assert eski[-1].durum == "bilgi"


def test_llm_diger_durumlar(monkeypatch):
    kapali = _llm(monkeypatch, [], modeller=(), ulasilabilir=False)
    assert [b.durum for b in kapali] == ["uyari"] and "--kayittan" in kapali[0].cozum
    yok = _llm(monkeypatch, [], modeller=("qwen3.5:9b",))
    assert yok[-1].durum == "uyari" and "ollama pull gemma4:12b" in yok[-1].cozum
    bellekte_degil = _llm(monkeypatch, [])
    assert bellekte_degil[-1].durum == "bilgi" and "--model-yukle" in bellekte_degil[-1].cozum
    iki = _llm(monkeypatch, [{"ad": "gemma4:12b", "gpu_yuzde": 100, "baglam": 8192},
                             {"ad": "qwen3.5:9b", "gpu_yuzde": 100, "baglam": 8192}])
    assert iki[-1].durum == "uyari" and "2 model" in iki[-1].baslik
    assert kontrol.llm({**AYAR, "kayit": "oynat"})[0].durum == "bilgi"


def test_denetle_paket_yoksa_erken_biter(monkeypatch):
    monkeypatch.setattr(kontrol, "paketler", lambda: kontrol.Bulgu("hata", "Paketler eksik"))
    monkeypatch.setattr(kontrol, "cozucu", lambda: pytest.fail("paketsiz çözücü denenmemeli"))
    assert [b.baslik for b in kontrol.denetle(llmsiz=True)][1] == "Paketler eksik"


def test_kontrol_komutu(capsys):
    assert kontrol.main(["--llmsiz"]) == 0
    cikti = capsys.readouterr().out
    assert "[TAMAM] Paketler" in cikti and "Demo kaydı" in cikti and "Sonuç: 0 hata" in cikti


# --- kurulum adımları ---------------------------------------------------------------------------


def _ornek_env(klasor: Path) -> None:
    shutil.copy(KOK / ".env.example", klasor / ".env.example")


def test_env_olustur(tmp_path):
    _ornek_env(tmp_path)
    env = kurulum.env_olustur(False, "gemma4:12b", tmp_path)
    satirlar = env.read_text(encoding="utf-8").splitlines()
    for beklenen in ("LLM_SAGLAYICI=openai_uyumlu", "LLM_MODEL=gemma4:12b", "LLM_DUSUNME=none", "LLM_KAYIT="):
        assert beklenen in satirlar
    assert kurulum.env_olustur(True, "x", tmp_path) is None  # var olana dokunmaz
    assert kurulum.env_degeri("LLM_MODEL", tmp_path) == "gemma4:12b"

    (tmp_path / ".env").unlink()
    kurulum.env_olustur(True, "gemma4:12b", tmp_path)
    assert kurulum.env_degeri("LLM_KAYIT", tmp_path) == "oynat"


def test_zip_bul_ve_ac(tmp_path):
    for ad in ("sonuclar_yedek_2026-12-01.zip", "sonuclar_yedek_2026-12-08.zip"):
        with zipfile.ZipFile(tmp_path / ad, "w") as z:
            z.writestr("BENIOKU.txt", "oku beni")
            z.writestr("sonuclar/faz4_a.json", "{}")
            z.writestr("demo_sayfalari/s4.html", "<html></html>")
    (tmp_path / "baska.zip").write_bytes(b"")
    bulunan = kurulum.zip_bul([tmp_path])
    assert bulunan.name == "sonuclar_yedek_2026-12-08.zip"
    hedef = tmp_path / "sonuclar"
    assert kurulum.zip_ac(bulunan, hedef) == (3, 0)
    assert sorted(p.relative_to(hedef).as_posix() for p in hedef.rglob("*") if p.is_file()) == [
        "BENIOKU.txt", "demo_sayfalari/s4.html", "faz4_a.json"]
    assert kurulum.zip_ac(bulunan, hedef) == (0, 3)  # ikinci kez: hepsi zaten var
    assert kurulum.zip_bul([tmp_path / "yok"]) is None


def test_zip_klasor_disina_cikamaz(tmp_path):
    with zipfile.ZipFile(tmp_path / "kotu.zip", "w") as z:
        z.writestr("../disari.txt", "x")
    with pytest.raises(ValueError, match="dışına"):
        kurulum.zip_ac(tmp_path / "kotu.zip", tmp_path / "sonuclar")
    assert not (tmp_path / "disari.txt").exists()


def test_baglam_yeterli_ve_soru(monkeypatch, capsys):
    assert kurulum.baglam_yeterli("8192") and kurulum.baglam_yeterli("32768")
    assert not kurulum.baglam_yeterli("4096") and not kurulum.baglam_yeterli(None)
    assert not kurulum.baglam_yeterli("sekiz")
    assert kurulum.sor("?", sessiz=True, varsayilan=True) is True
    assert kurulum.sor("?", sessiz=True) is False
    # Sistem ayarı (setx) ne sessizken ne de konsol yokken sorulmadan değişir
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    assert kurulum.sor("?", sessiz=True, varsayilan=True, sorulamazsa=False) is False
    assert kurulum.sor("?", sessiz=False, varsayilan=True, sorulamazsa=False) is False
    calisan = []
    monkeypatch.setattr(kurulum.subprocess, "run",
                        lambda *a, **k: calisan.append(a) or subprocess.CompletedProcess(a, 0, "", ""))
    monkeypatch.setattr(kurulum, "windows_baglam_ayari", lambda: "4096")
    monkeypatch.delenv("OLLAMA_CONTEXT_LENGTH", raising=False)
    kurulum.baglam_adimi(sessiz=True)
    kurulum.baglam_adimi(sessiz=False)
    assert calisan == []
    assert "OLLAMA_CONTEXT_LENGTH" in capsys.readouterr().out


# --- betikler -----------------------------------------------------------------------------------


def test_betiklerin_kodlamasi():
    ps1 = (KOK / "kurulum.ps1").read_bytes()
    assert ps1.startswith(b"\xef\xbb\xbf"), "kurulum.ps1 UTF-8 BOM'lu olmalı (PowerShell 5.1 Türkçe karakterler)"
    ps1.decode("utf-8")
    for ad in ("kurulum.cmd", "baslat.cmd"):
        (KOK / ad).read_bytes().decode("ascii")  # cmd.exe için yalnızca ASCII
    for ad in ("kurulum.sh", "baslat.sh"):
        veri = (KOK / ad).read_bytes()
        assert veri.startswith(b"#!/usr/bin/env bash") and b"\r\n" not in veri
    ozellik = (KOK / ".gitattributes").read_text(encoding="utf-8")
    assert "*.cmd text eol=crlf" in ozellik and "*.sh text eol=lf" in ozellik
    assert "LLM_KAYIT=" in (KOK / ".env.example").read_text(encoding="utf-8")


@pytest.mark.skipif(os.name == "nt", reason="çalıştırma izni yalnızca macOS/Linux'ta anlamlı")
def test_kabuk_betikleri_calistirilabilir():
    for ad in ("kurulum.sh", "baslat.sh"):
        assert os.access(KOK / ad, os.X_OK), f"{ad} çalıştırılabilir değil (git add --chmod=+x)"


@pytest.mark.skipif(os.name == "nt" or shutil.which("bash") is None, reason="macOS/Linux'ta denetlenir")
def test_kabuk_betiklerinin_sozdizimi():
    for ad in ("kurulum.sh", "baslat.sh"):
        r = subprocess.run(["bash", "-n", str(KOK / ad)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr


@pytest.mark.skipif(sys.platform != "win32" or shutil.which("powershell") is None, reason="Windows PowerShell yok")
def test_powershell_betiginin_sozdizimi():
    komut = (
        "$h = $null; $t = $null; [void][System.Management.Automation.Language.Parser]::ParseFile("
        f"'{KOK / 'kurulum.ps1'}', [ref]$t, [ref]$h); $h.Count"
    )
    r = subprocess.run(["powershell", "-NoProfile", "-Command", komut], capture_output=True, text=True, timeout=60)
    assert r.stdout.strip() == "0", r.stdout + r.stderr
