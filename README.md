# LLM ve Optimizasyon ile Ders Programı Planlama

Kullanıcının **Türkçe** ifade ettiği istekleri (ör. *"Ahmet Hoca cuma günleri ders vermesin"*)
LLM ajanları yapılandırılmış koşullara dönüştürür ve doğrular. Bu koşullar **Google OR-Tools
(CP-SAT)** ile çözülerek bir üniversite bölümü için haftalık ders programı üretilir.
Çözüm bulunamazsa sistem birbiriyle çelişen tercihleri tespit eder ve kullanıcıya
**uzlaşma önerileri** sunar.

Sistemin başarısı, **yalnızca LLM kullanan** bir yaklaşımla karşılaştırılarak ölçülür:

- **Yorumlama doğruluğu:** Türkçe isteklerin doğru koşula çevrilme oranı
- **Koşul uyumu:** üretilen programın belirlenen koşullara uyma oranı

## Mimari (özet)

```
Türkçe istek ─► Ayrıştırıcı ajan ─► JSON koşullar ─► Doğrulayıcı ajan ─► CP-SAT çözücü
                    (LLM)                              (şema + LLM)          │
                                                             çözüm var ──────┴────── çözüm yok
                                                                 │                       │
                                                          ders programı          Uzlaştırıcı ajan
                                                                                 (çelişen koşullar
                                                                                  → Türkçe öneri)

Kıyas yöntemi: Sadece LLM ─► programı doğrudan LLM yazar
Her iki yöntemin çıktısı aynı, bağımsız denetleyiciyle ölçülür.
```

Ayrıntılar: [docs/MIMARI.md](docs/MIMARI.md)

## Kurulum

Gereken: **Python 3.12 veya 3.13** ve git.

**Windows (PowerShell):**

```powershell
git clone https://github.com/DenizSeno1/ders-programi-planlayici.git
cd ders-programi-planlayici
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

**macOS / Linux:**

```bash
git clone https://github.com/DenizSeno1/ders-programi-planlayici.git
cd ders-programi-planlayici
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Kurulumu doğrulamak için testleri çalıştırın:

```bash
pytest
```

`.env` içinde varsayılan `LLM_SAGLAYICI=mock` olduğu için proje **LLM kurulmadan da** çalışır.
Yerel LLM bağlamak için: [docs/YEREL_LLM.md](docs/YEREL_LLM.md)

## Klasör yapısı

```
planlayici/            # ana Python paketi
  alan.py              # alan modeli: ders, hoca, derslik, öğrenci grubu, zaman dilimi
  kosullar.py          # koşul şeması (LLM ↔ çözücü sözleşmesi)
  llm/                 # LLM istemci arayüzü: mock + OpenAI uyumlu (Ollama)
  ajanlar/             # ayrıştırıcı, doğrulayıcı, uzlaştırıcı ajanlar
  cozucu/              # OR-Tools CP-SAT modeli + çelişki tespiti
  sadece_llm/          # kıyas yöntemi: programı yalnızca LLM üretir
  degerlendirme/       # bağımsız program denetleyicisi + metrikler
  boru_hatti.py        # uçtan uca zincir
veriler/               # örnek bölüm verisi (dersler, hocalar, derslikler ...)
deneyler/              # Türkçe istek ↔ beklenen koşul test seti
sonuclar/              # deney çıktıları (repoya girmez)
tests/                 # pytest testleri
docs/                  # rehber dokümanlar
```

## Durum

| # | Adım | Sorumlu | Durum |
|---|------|---------|-------|
| 1 | Repo iskeleti, ortam, rehberler | Deniz | ✅ |
| 2 | Alan modeli + koşul şeması + örnek veri | Deniz | ⏳ |
| 3 | CP-SAT çözücü + çelişki tespiti | Deniz | ⏳ |
| 4 | Ajan iskeleti + LLM arayüzü (mock) | Deniz | ⏳ |
| 5 | Test seti + değerlendirme düzeneği | Deniz | ⏳ |
| 6 | Yerel LLM bağlantısı, istemlerin (prompt) iyileştirilmesi | Samet | ⏳ |
| 7 | Sadece-LLM kıyası ve deneylerin koşturulması | Ekip | ⏳ |

## Dokümanlar

- [docs/MIMARI.md](docs/MIMARI.md): bileşenler, veri akışı, tasarım kararları
- [docs/KOSUL_SEMASI.md](docs/KOSUL_SEMASI.md): koşul tipleri ve JSON formatı
- [docs/YEREL_LLM.md](docs/YEREL_LLM.md): Ollama ile yerel LLM bağlama
- [docs/KATKI.md](docs/KATKI.md): branch, commit ve PR düzeni
