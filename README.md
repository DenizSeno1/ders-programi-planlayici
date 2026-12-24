# LLM ve Optimizasyon ile Ders Programı Planlama

Kullanıcının **Türkçe** ifade ettiği istekleri (ör. *"Ahmet Hoca cuma günleri ders vermesin"*)
LLM ajanları yapılandırılmış koşullara dönüştürür ve doğrular. Bu koşullar **Google OR-Tools
(CP-SAT)** ile çözülerek bir üniversite bölümü için haftalık ders programı üretilir.
Çözüm bulunamazsa sistem birbiriyle çelişen koşulları tespit eder ve kullanıcıya
**uzlaşma önerileri** sunar; her öneri çözücüyle denenir, işe yarayanlar tek tıkla uygulanır.
Program hazırken yeni bir istek gelirse baştan kurulmaz: olabildiğince az ders yer değiştirir.

Sistemin başarısı, **yalnızca LLM kullanan** bir yaklaşımla karşılaştırılarak ölçülür:

- **Yorumlama doğruluğu:** Türkçe isteklerin doğru koşula çevrilme oranı
- **Koşul uyumu:** üretilen programın belirlenen koşullara uyma oranı

> **Ekip için:** kurulum, komutları deneme, sonuçları yeniden üretme ve teslime kadar kalan işler
> [docs/EKIP_REHBERI.md](docs/EKIP_REHBERI.md)'de.

## Mimari (özet)

```
Türkçe istek ─► Ayrıştırıcı ajan ─► JSON koşullar ─► Doğrulayıcı ajan ─► CP-SAT çözücü
                    (LLM)                              (şema + LLM)          │
                                                             çözüm var ──────┴────── çözüm yok
                                                                 │                       │
                                                          ders programı          Uzlaştırıcı ajan
                                                                                 (çelişen koşullar
                                                                                  → Türkçe öneri,
                                                                                  çözücüyle sınanır)

Kıyas yöntemi: Sadece LLM ─► programı doğrudan LLM yazar
Her iki yöntemin çıktısı aynı, bağımsız denetleyiciyle ölçülür.
```

Ayrıntılar: [docs/MIMARI.md](docs/MIMARI.md)

## Kurulum

Gereken: **Python 3.12, 3.13 veya 3.14** ve git. Kurulacakların tam listesi ve model önerileri:
[docs/YOL_HARITASI.md](docs/YOL_HARITASI.md#2-kurulacaklar)

Python 3.15 henüz desteklenmiyor: OR-Tools'un 3.15 için paketi yok. Kurulum betiği uygun Python'u
bulur, `.venv`'i kurar, paketleri yükler, `.env`'i oluşturur, Ollama'yı ve bağlam penceresini denetler,
testleri çalıştırır. Yeniden çalıştırılabilir.

**Windows (PowerShell).** Repoyu kısa bir yola klonlayın; uzun yolda OR-Tools yüklenemiyor.

```powershell
New-Item -ItemType Directory -Force C:\projeler | Out-Null
cd C:\projeler
git clone https://github.com/DenizSeno1/ders-programi-planlayici.git
cd ders-programi-planlayici
git switch ozellik/yeniden-planlama
.\kurulum.cmd
```

**macOS / Linux:**

```bash
git clone https://github.com/DenizSeno1/ders-programi-planlayici.git
cd ders-programi-planlayici
git switch ozellik/yeniden-planlama
./kurulum.sh
```

Kurulum bitince paneli açın: Windows'ta `.\baslat.cmd`, macOS / Linux'ta `./baslat.sh`.

- `git switch` satırı PR'lar birleşene kadar gerekli.
- LLM'siz kipler model kurulmadan çalışır. Ollama'sız bir bilgisayarda (ör. sunum) panel, gerçek
  modelin kaydedilmiş cevaplarıyla demonun bütün akışını gösterir: `.\kurulum.cmd --kayittan`.
- Kurulumu sonradan denetlemek için: `python -m planlayici.kontrol`.
- git'siz (zip ile), elle ya da internetsiz kurulum, aynı ağdaki başka bilgisayardan açmak, seçenekler ve
  sorun giderme: [docs/KURULUM.md](docs/KURULUM.md).
- Yerel LLM: [docs/YEREL_LLM.md](docs/YEREL_LLM.md).

## Kullanım

macOS'ta (zsh) `#` ile başlayan açıklamaları kopyalamayın ya da önce `setopt interactivecomments` yazın.

```bash
# Etkileşimli panel (tarayıcıda): istek yaz, ajanları izle, programı gör, koşullarla oyna, deney sonuçlarına bak
python -m planlayici.panel

# LLM'siz deneme: koşullar doğrudan JSON'dan → çözücü → grupların haftalık tablosu
python -m planlayici --kosullar veriler/ornek_kosullar.json

# Türkçe isteklerle tam zincir (LLM .env'den)
python -m planlayici "Ahmet Hoca cuma günleri gelemiyor" "2. sınıflar mümkünse sabah olsun"

# Programı kaydet; koşullar değişince en az dersi oynatarak güncelle (LLM'siz de çalışır)
python -m planlayici --kosullar veriler/ornek_kosullar.json --kalite --kaydet program.json
python -m planlayici --kosullar yeni_kosullar.json --kalite --onceki program.json

# LLM bağlantı testi
python -m planlayici.llm.dene

# Kurulum denetimi: Python, paketler, çözücü, .env, Ollama ve bağlam penceresi, demo kaydı, sonuçlar
python -m planlayici.kontrol --model-yukle

# Panel, Ollama'sız: LLM'in cevapları gerçek modelin kaydından (veriler/demo_kaydi.json)
python -m planlayici.panel --kayittan
python -m planlayici.llm.kayit --denetle        # bütün demo akışları kayıttan oynuyor mu (LLM'siz)
python -m planlayici.llm.kayit --kaydet         # istemler değişince: canlı modelle yeniden kaydet

# Demo: istekler, çıkarılan koşullar ve program tek HTML sayfada (sonuclar/demo.html)
python -m planlayici.demo "Ahmet Hoca cuma günleri gelemiyor" "2. sınıflar mümkünse sabah olsun" --ac
python -m planlayici.demo --senaryo S1 --altin --ac      # LLM'siz: çelişkili senaryo ve açıklaması
python -m planlayici.demo --senaryo ES4 --kiyas --ac     # ikinci bölüm; sadece LLM'in programı da

# Deneyler (sonuç sonuclar/ altına JSON olarak yazılır)
python -m planlayici.degerlendirme --set gelistirme --yontem zincir     # yorumlama doğruluğu (geliştirme seti: istem ayarı)
python -m planlayici.degerlendirme --set yorumlama --yontem zincir      # yorumlama doğruluğu (test seti: en sonda)
python -m planlayici.degerlendirme --set senaryo   --yontem zincir      # koşul uyumu (bizim yöntem)
python -m planlayici.degerlendirme --set senaryo   --yontem sadece_llm  # koşul uyumu (kıyas)
python -m planlayici.degerlendirme --set senaryo   --yontem altin       # üst sınır (LLM'siz)
python -m planlayici.degerlendirme --set gelistirme --yontem zincir --sinir 5   # hızlı deneme
python -m planlayici.degerlendirme --set gelistirme --yontem zincir --etiket istem-v2  # adlandırılmış deneme
python -m planlayici.degerlendirme --set senaryo   --yontem zincir --tekrar 3 --etiket faz3  # 3 tekrar, 3 dosya
python -m planlayici.degerlendirme --set senaryo2  --yontem zincir      # ikinci bölüm (genelleme)

# Sonuçları Markdown tabloya dök (yöntem kıyası + model bazında yorumlama)
python -m planlayici.degerlendirme.rapor
python -m planlayici.degerlendirme.rapor --model qwen3.5:9b --cikti tablo.md
python -m planlayici.degerlendirme.rapor --etiket faz3 --tekrarli --cikti faz3.md   # ortalama ± sapma
python -m planlayici.degerlendirme.rapor --etiket faz4 --tekrarli --bolum 2          # ikinci bölüm
python -m planlayici.degerlendirme.rapor --etiket faz3,faz4 --model-kiyasi           # modeller yan yana
python -m planlayici.degerlendirme.rapor --etiket faz3,faz4 --guven                  # Wilson aralıkları, McNemar
python -m planlayici.degerlendirme.rapor --etiket uzlasma-v1 --uzlasma               # uzlaşma önerilerinin denetimi

# Program kalitesi (aynı derslik, toplu saatler): çözücünün isteğe bağlı kalite aşaması, LLM'siz kıyas
python -m planlayici.degerlendirme.kalite --sinirlar 1,5,15 --rastgele 10

# Yeni istek gelince programın ne kadarı değişiyor; çelişkide en küçük gevşetme (LLM'siz)
python -m planlayici.degerlendirme.yeniden_planlama
python -m planlayici.degerlendirme.yeniden_planlama --gevsetme

# Anlamsal eşleşme (ikincil ölçüt): aynı anlamın farklı yazılışını doğru sayar; kayıtlı sonuçlardan
python -m planlayici.degerlendirme.anlamsal --etiket faz3,faz4

# Yorumlama hatalarını türüne göre say (yanlış tip/hedef, gün/saat, zorunlu/tercih, eksik/fazla)
python -m planlayici.degerlendirme.hatalar                 # en son yorumlama sonucu
python -m planlayici.degerlendirme.hatalar sonuclar/X.json --ornekler

# Altın etiket düzeltilince kayıtlı yorumlama sonuçlarını LLM'siz yeniden puanla (--yaz ile dosyalara yazar)
python -m planlayici.degerlendirme.yeniden_puanla --etiket faz3,faz4

# Uzlaşma önerilerinin ölçümü: çözülemez senaryolarda öneriler çözücüyle denenir
python -m planlayici.degerlendirme.uzlasma --set test --tekrar 3 --etiket uzlasma-v1 --model gemma4:12b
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
| `deneyler/ikinci_bolum/` | **Genelleme setleri** (`--set yorumlama2`, `--set senaryo2`): ikinci bölüm verisi (`veriler/ikinci_bolum.json`) için 20 istek ve 6 senaryo. İstemler bu bölümü hiç görmedi |

Senaryo etiketleri çözücüyle doğrulandı (`--yontem altin` tüm senaryolarda beklenen sonucu verir).
Geliştirme setini ve ikinci bölümün setlerini bir yapay zekâ aracı yazdı; etiketlerini henüz bir insan
kontrol etmedi. Kontrol formu: [docs/ETIKET_KONTROLU.md](docs/ETIKET_KONTROLU.md).

İstemler test setinin hatalarına bakılarak düzeltilirse test skoru iyimser çıkar. Bu yüzden
istem ayarı geliştirme setinde yapılır; test seti istemler bittiğinde bir kez ölçülür.

Ana deneyin (Faz 3) sabit ayarları, kuralları ve sonuçları: [docs/ANA_DENEY.md](docs/ANA_DENEY.md).
Genelleme ve model kıyası (Faz 4): [docs/GENELLEME.md](docs/GENELLEME.md).
Program kalitesi (isteğe bağlı kalite aşaması): [docs/PROGRAM_KALITESI.md](docs/PROGRAM_KALITESI.md).
Uzlaşma önerilerinin çözücüyle denetimi: [docs/UZLASMA_DENETIMI.md](docs/UZLASMA_DENETIMI.md).
Güven aralıkları ve kıyas testleri: [docs/BELIRSIZLIK.md](docs/BELIRSIZLIK.md).
Yeniden planlama ve en küçük gevşetme: [docs/YENIDEN_PLANLAMA.md](docs/YENIDEN_PLANLAMA.md).

## Klasör yapısı

```
planlayici/            # ana Python paketi
  alan.py              # alan modeli: ders, hoca, derslik, öğrenci grubu, zaman dilimi
  kosullar.py          # koşul şeması (LLM ↔ çözücü sözleşmesi)
  llm/                 # LLM istemci arayüzü: mock + OpenAI uyumlu (Ollama)
  ajanlar/             # ayrıştırıcı, doğrulayıcı, uzlaştırıcı ajanlar
  cozucu/              # OR-Tools CP-SAT modeli, çelişki tespiti, önceki programı koruma, en küçük gevşetme
  sadece_llm/          # kıyas yöntemi: programı yalnızca LLM üretir
  degerlendirme/       # bağımsız program denetleyicisi + metrikler
  boru_hatti.py        # uçtan uca zincir
  oneri_denetimi.py    # uzlaşma önerilerini çözücüyle dener
  cozucu_onerileri.py  # çelişen koşullar için çözücünün bulduğu en küçük gevşetmeler (LLM'siz)
  girdi.py             # komutların okuduğu JSON dosyaları; hatalı dosyada anlaşılır mesaj
  demo.py              # sunum için tek sayfalık HTML çıktı
  panel/               # etkileşimli panel: yerel web sunucusu + arayüz (ek paket yok)
  llm/kayit.py         # panel demosu için LLM cevaplarını kaydetme / kayıttan oynatma
  kontrol.py           # kurulum denetimi (python -m planlayici.kontrol)
  kurulum.py           # kurulum betiklerinin ortak adımları
kurulum.cmd, .ps1, .sh # tek komutla kurulum (Windows / macOS, Linux)
kisitlar.txt           # denenmiş paket sürümleri (requirements.txt okur)
baslat.cmd, baslat.sh  # paneli açar
.github/workflows/     # CI: üç işletim sistemi x Python 3.12–3.14'te testler ve kurulum betiği
veriler/               # bölüm verileri (dersler, hocalar, derslikler ...): örnek + ikinci bölüm
                       # demo_kaydi.json: kayıttan oynatma için gemma4:12b'nin cevapları
deneyler/              # Türkçe istek ↔ beklenen koşul setleri; ikinci_bolum/: genelleme setleri
sonuclar/              # deney çıktıları (repoya girmez)
tests/                 # pytest testleri
docs/                  # rehber dokümanlar
```

## Dokümanlar

- **[docs/YAPILACAKLAR.md](docs/YAPILACAKLAR.md): sıradaki işler (LLM bağlantısı, istemler, deneyler); buradan başla**
- [docs/MIMARI.md](docs/MIMARI.md): bileşenler, veri akışı, tasarım kararları
- [docs/KOSUL_SEMASI.md](docs/KOSUL_SEMASI.md): koşul tipleri ve JSON formatı
- [docs/YEREL_LLM.md](docs/YEREL_LLM.md): Ollama ile yerel LLM bağlama
- [docs/ANA_DENEY.md](docs/ANA_DENEY.md): ana deney (Faz 3): bizim sistem vs sadece LLM
- [docs/GENELLEME.md](docs/GENELLEME.md): genelleme (ikinci bölüm) ve model kıyası (Faz 4)
- [docs/PROGRAM_KALITESI.md](docs/PROGRAM_KALITESI.md): çözücünün isteğe bağlı kalite aşaması (`--kalite`)
- [docs/ANLAMSAL_METRIK.md](docs/ANLAMSAL_METRIK.md): yorumlamada ikincil ölçüt, anlamsal eşleşme
- [docs/RAPOR_TASLAGI.md](docs/RAPOR_TASLAGI.md): rapor taslağı (Faz 5): bölümler, tablolar, aday kaynakça
- [docs/SUNUM_TASLAGI.md](docs/SUNUM_TASLAGI.md): slaytlar ve 5 dakikalık demo akışı
- [docs/PANEL.md](docs/PANEL.md): etkileşimli panel (`python -m planlayici.panel`): kullanım, demo, süreler
- [docs/UZLASMA_DENETIMI.md](docs/UZLASMA_DENETIMI.md): uzlaşma önerilerinin çözücüyle denetimi (ön kayıt ve sonuçlar)
- [docs/BELIRSIZLIK.md](docs/BELIRSIZLIK.md): güven aralıkları (Wilson) ve kıyas testleri (McNemar)
- [docs/YENIDEN_PLANLAMA.md](docs/YENIDEN_PLANLAMA.md): hazır programı en az değişiklikle güncellemek; çelişkide en küçük gevşetme
- [docs/ETIKET_KONTROLU.md](docs/ETIKET_KONTROLU.md): araçla yazılan setlerin etiket kontrol formu, Y33/EY18 kararı
- [docs/EKIP_REHBERI.md](docs/EKIP_REHBERI.md): kurulum, çalıştırma, deneme ve teslime kadar kalan işler
- [docs/KURULUM.md](docs/KURULUM.md): başka bilgisayarda kurulum (git, zip, elle, internetsiz), kayıttan oynatma (Ollama'sız demo), denetim, CI
- [docs/KATKI.md](docs/KATKI.md): branch, commit ve PR düzeni
