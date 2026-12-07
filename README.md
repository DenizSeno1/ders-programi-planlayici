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

Gereken: **Python 3.12, 3.13 veya 3.14** ve git. Kurulacakların tam listesi ve model önerileri:
[docs/YOL_HARITASI.md](docs/YOL_HARITASI.md#2-kurulacaklar)

**Windows (PowerShell):**

```powershell
git clone https://github.com/DenizSeno1/ders-programi-planlayici.git
cd ders-programi-planlayici
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

> Windows'ta repoyu kısa bir yola klonlayın (ör. `C:\projeler\`). Klasör yolu çok uzunsa ortools
> yüklenirken *"Dosya adı veya uzantısı çok uzun"* hatası alınır.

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
python -m planlayici.degerlendirme --set gelistirme --yontem zincir     # yorumlama doğruluğu (geliştirme seti: istem ayarı)
python -m planlayici.degerlendirme --set yorumlama --yontem zincir      # yorumlama doğruluğu (test seti: en sonda)
python -m planlayici.degerlendirme --set senaryo   --yontem zincir      # koşul uyumu (bizim yöntem)
python -m planlayici.degerlendirme --set senaryo   --yontem sadece_llm  # koşul uyumu (kıyas)
python -m planlayici.degerlendirme --set senaryo   --yontem altin       # üst sınır (LLM'siz)
python -m planlayici.degerlendirme --set gelistirme --yontem zincir --sinir 5   # hızlı deneme
python -m planlayici.degerlendirme --set gelistirme --yontem zincir --etiket istem-v2  # adlandırılmış deneme

# Sonuçları Markdown tabloya dök (yöntem kıyası + model bazında yorumlama)
python -m planlayici.degerlendirme.rapor
python -m planlayici.degerlendirme.rapor --model qwen3.5:9b --cikti tablo.md

# Yorumlama hatalarını türüne göre say (yanlış tip/hedef, gün/saat, zorunlu/tercih, eksik/fazla)
python -m planlayici.degerlendirme.hatalar                 # en son yorumlama sonucu
python -m planlayici.degerlendirme.hatalar sonuclar/X.json --ornekler
```

Her sonuç dosyası model, LLM ayarları, istem sürümü (`istemler.py` özeti) ve git commit'ini
kaydeder. Senaryo deneyleri çelişki tespitini de ölçer: çözülemez senaryoda bulunan çelişen
koşullar beklenen kümeyle (`beklenen_celiski`) karşılaştırılır.

## Deney setleri

| Dosya | İçerik |
|-------|--------|
| `deneyler/gelistirme_seti.jsonl` | **Geliştirme seti.** 40 istek ↔ beklenen koşul, test setiyle aynı dağılım (16/14/10; 7 tipin hepsi), cümleler ve altın koşullar farklı. İstemler bu sette ayarlanır |
| `deneyler/yorumlama_seti.jsonl` | **Test seti.** 40 Türkçe istek ↔ beklenen koşul (16 kolay, 14 orta, 10 zor; 7 tipin hepsi) |
| `deneyler/senaryolar.json` | 8 senaryo: 4 çözülebilir, 4 kasıtlı çelişkili (beklenen çelişki kümesiyle) |

Senaryo etiketleri çözücüyle doğrulandı (`--yontem altin` tüm senaryolarda beklenen sonucu verir).

İstemler test setinin hatalarına bakılarak düzeltilirse test skoru iyimser çıkar. Bu yüzden
istem ayarı geliştirme setinde yapılır; test seti istemler bittiğinde bir kez ölçülür.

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

## Dokümanlar

- **[docs/YAPILACAKLAR.md](docs/YAPILACAKLAR.md): sıradaki işler (LLM bağlantısı, istemler, deneyler); buradan başla**
- [docs/YOL_HARITASI.md](docs/YOL_HARITASI.md): kurulacaklar, fazlar, takvim, riskler, görev dağılımı
- [docs/MIMARI.md](docs/MIMARI.md): bileşenler, veri akışı, tasarım kararları
- [docs/KOSUL_SEMASI.md](docs/KOSUL_SEMASI.md): koşul tipleri ve JSON formatı
- [docs/YEREL_LLM.md](docs/YEREL_LLM.md): Ollama ile yerel LLM bağlama
- [docs/KATKI.md](docs/KATKI.md): branch, commit ve PR düzeni
