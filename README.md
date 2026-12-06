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

## Kullanım

```bash
# LLM'siz deneme: koşullar doğrudan JSON'dan → çözücü → grupların haftalık tablosu
python -m planlayici --kosullar veriler/ornek_kosullar.json

# Türkçe isteklerle tam zincir (LLM .env'den)
python -m planlayici "Ahmet Hoca cuma günleri gelemiyor" "2. sınıflar mümkünse sabah olsun"

# LLM bağlantı testi
python -m planlayici.llm.dene

# Deneyler (sonuç sonuclar/ altına JSON olarak yazılır)
python -m planlayici.degerlendirme --set yorumlama --yontem zincir      # yorumlama doğruluğu
python -m planlayici.degerlendirme --set senaryo   --yontem zincir      # koşul uyumu (bizim yöntem)
python -m planlayici.degerlendirme --set senaryo   --yontem sadece_llm  # koşul uyumu (kıyas)
python -m planlayici.degerlendirme --set senaryo   --yontem altin       # üst sınır (LLM'siz)
python -m planlayici.degerlendirme --set yorumlama --yontem zincir --sinir 5   # hızlı deneme
```

## Test setleri

| Dosya | İçerik |
|-------|--------|
| `deneyler/yorumlama_seti.jsonl` | 40 Türkçe istek ↔ beklenen koşul (16 kolay, 14 orta, 10 zor; 7 tipin hepsi) |
| `deneyler/senaryolar.json` | 8 senaryo: 4 çözülebilir, 4 kasıtlı çelişkili (beklenen çelişki kümesiyle) |

Senaryo etiketleri çözücüyle doğrulandı (`--yontem altin` tüm senaryolarda beklenen sonucu verir).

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
| 2 | Alan modeli + koşul şeması + örnek veri | Deniz | ✅ |
| 3 | CP-SAT çözücü + çelişki tespiti | Deniz | ✅ |
| 4 | Ajanlar + LLM arayüzü (mock + Ollama istemcisi) + sadece-LLM kıyası | Deniz | ✅ (gerçek LLM ile denenmedi) |
| 5 | Test setleri + denetleyici + metrikler + deney komutu | Deniz | ✅ |
| 6 | Yerel LLM bağlantısı, istemlerin (prompt) iyileştirilmesi | Samet | ⏳ |
| 7 | Deneylerin koşturulması (zincir vs sadece LLM), sonuç tablosu | Ekip | ⏳ |

**Açık işler / fikirler**

- Çelişki tespiti metriği: zincirin bulduğu çelişki kümesi ile `beklenen_celiski` karşılaştırması
  henüz deney komutunda yok.
- Program kalitesi: şu an yalnızca kurallar ve koşullar gözetiliyor. Bir dersin saatleri günlere
  dağınık düşebiliyor ve derslik değişebiliyor. Bunlar için çözücüye hafif tercih cezaları
  eklenebilir (ör. aynı ders aynı derslikte, gün içinde boşluk az).
- Test seti tek bölüm verisi üzerinde; ikinci bir bölüm verisiyle genelleme denenebilir.

## Dokümanlar

- **[docs/YAPILACAKLAR.md](docs/YAPILACAKLAR.md): sıradaki işler (LLM bağlantısı, istemler, deneyler); buradan başla**
- [docs/MIMARI.md](docs/MIMARI.md): bileşenler, veri akışı, tasarım kararları
- [docs/KOSUL_SEMASI.md](docs/KOSUL_SEMASI.md): koşul tipleri ve JSON formatı
- [docs/YEREL_LLM.md](docs/YEREL_LLM.md): Ollama ile yerel LLM bağlama
- [docs/KATKI.md](docs/KATKI.md): branch, commit ve PR düzeni
