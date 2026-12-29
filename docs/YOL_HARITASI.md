# Yol Haritası

Projenin bundan sonraki adımları: kurulacak araçlar, fazlar, takvim, ölçülecekler, riskler ve
görev dağılımı. Günlük iş listesi için [YAPILACAKLAR.md](YAPILACAKLAR.md); mimari için
[MIMARI.md](MIMARI.md).

> Takvimdeki tarihler **öneridir** (7 Aralık 2026 başlangıçlı). Teslim tarihi netleşince
> kaydırın. Görev dağılımı da öneridir; ekipte konuşup netleştirin.

---

## 1. Neredeyiz?

> **Durum (25 Aralık 2026):** Faz 1–4 bitti; rapor ve sunum taslağı hazır. Uzlaşma önerilerinin çözücüyle
> denetimi, tek komutla kurulum, bütün zinciri gösteren etkileşimli panel ve hazır programı en az
> değişiklikle güncelleme de eklendi. Teslime kadar
> kalan işler, kimin ne yapacağı ve her şeyin nasıl kurulup çalıştırılacağı:
> [EKIP_REHBERI.md](EKIP_REHBERI.md).

**Bitenler** (main, 6 Aralık 2026):

- [x] Alan modeli ve koşul şeması (7 koşul tipi, kanonik yazım kuralları)
- [x] OR-Tools CP-SAT çözücü: temel kurallar, zorunlu koşullar, ağırlıklı tercihler,
      çözümsüzlükte minimal çelişen koşul kümesi
- [x] Ajanlar: ayrıştırıcı, doğrulayıcı, uzlaştırıcı (şu an **mock** LLM ile)
- [x] Kıyas yöntemi: programı yalnızca LLM'in yazması
- [x] Çözücüden bağımsız denetleyici ve metrikler
- [x] Test setleri: 40 Türkçe istek (16 kolay, 14 orta, 10 zor), 8 senaryo (4 çözülebilir,
      4 kasıtlı çelişkili)
- [x] Komut satırı ve deney komutu. 59 test geçiyor. LLM'siz demo ve `--yontem altin` deneyi
      beklenen sonucu veriyor. Çözücünün bulduğu çelişki kümeleri 4 çelişkili senaryonun
      hepsinde etiketle aynı.

**Sonra yapılanlar** (6–25 Aralık 2026):

- [x] Gerçek LLM bağlantısı ve ilk ölçüm (PR #2)
- [x] İstem iyileştirme döngüsü ve model seçimi: geliştirme seti, qwen3.5:9b (PR #3)
- [x] Ana deney: zincir ↔ sadece LLM ↔ altın, çelişki tespiti metriği dahil (PR #4,
      [ANA_DENEY.md](ANA_DENEY.md))
- [x] İkinci bölüm verisi ve dört modelin kıyası (PR #5, [GENELLEME.md](GENELLEME.md)); program
      kalitesi (PR #6); anlamsal eşleşme metriği (PR #7)
- [x] Demo (PR #8); rapor ve sunum taslağı (PR #9, #10)
- [x] Etkileşimli panel (PR #12, [PANEL.md](PANEL.md)); uzlaşma önerilerinin çözücüyle denetimi ve
      ölçümü, güven aralıkları (PR #13, [UZLASMA_DENETIMI.md](UZLASMA_DENETIMI.md),
      [BELIRSIZLIK.md](BELIRSIZLIK.md))
- [x] Tek komutla kurulum (Windows, macOS, Linux), kurulum denetimi, Ollama'sız demo için kayıttan
      oynatma, GitHub'da otomatik testler (PR #14, [KURULUM.md](KURULUM.md))
- [x] Panelin ayrıntılı arayüzü: canlı akış, modele giden istemler ve cevaplar, haftalık pano, örnek örnek
      deney sonuçları (PR #15, [PANEL.md](PANEL.md))
- [x] Hazır programa sonradan istek ekleme: program baştan kurulmuyor, en az ders oynatılarak
      güncelleniyor; çelişkide en küçük gevşetmeyi çözücü buluyor (PR #16,
      [YENIDEN_PLANLAMA.md](YENIDEN_PLANLAMA.md))

**Kalanlar:** etiket kontrolü, raporun ve sunumun son hâli, demo provası. Ayrıntı ve görev dağılımı:
[EKIP_REHBERI.md](EKIP_REHBERI.md).

---

## 2. Kurulacaklar

> Kurulum artık tek komutla yapılıyor: Windows'ta `kurulum.cmd`, macOS / Linux'ta `./kurulum.sh`.
> Ayrıntı: [KURULUM.md](KURULUM.md). Bu bölüm başlangıçtaki plan.

### 2.1 Uygulamalar

| # | Araç | Ne için | Gerekli mi? | Kurulum (Windows) | Boyut (yaklaşık) |
|---|------|---------|-------------|-------------------|------------------|
| 1 | Git | Repo, branch, PR | Evet | `winget install Git.Git` | 70 MB |
| 2 | Python 3.12 / 3.13 / 3.14 | Projenin kendisi | Evet | `winget install Python.Python.3.13` | 30 MB |
| 3 | Python paketleri | ortools, pydantic, openai, python-dotenv, pytest | Evet | `pip install -r requirements.txt` | 60 MB indirme |
| 4 | **Ollama** | Yerel LLM sunucusu (OpenAI uyumlu uç nokta) | LLM deneyleri için evet | https://ollama.com/download → `OllamaSetup.exe` ya da `winget install Ollama.Ollama` | 2,0 GB |
| 5 | **LLM modeli** (1–3 adet) | Ajanlar ve kıyas yöntemi | Evet | `ollama pull <model>` | model başına 4–14 GB |
| 6 | VS Code + Python eklentisi | Kod yazma, hata ayıklama | Önerilir | `winget install Microsoft.VisualStudioCode` | 100 MB |
| 7 | GitHub CLI (`gh`) | Terminalden PR açma/inceleme | İsteğe bağlı | `winget install GitHub.cli` | 40 MB |

Python 3.14 ile de test edildi (59/59). Paket sürümleri `requirements.txt`'de sabit.

### 2.2 Model seçimi

LLM'den iki şey bekleniyor: **Türkçe anlama** ve **şemaya uygun JSON**. Modelin GPU belleğine
(VRAM) tamamen sığması hız için önemli; taşarsa CPU'ya kayar ve çok yavaşlar
(`ollama ps` çıktısındaki PROCESSOR sütunu gösterir).

| Model | İndirme | Uygun VRAM | Not |
|-------|---------|------------|-----|
| `qwen3.5:9b` | 6,6–7,6 GB | 10 GB+ | **Önerilen başlangıç.** Yeni, 201 dil. Düşünen model |
| `gemma4:12b` | 7,7–8,0 GB | 12 GB+ | Farklı model ailesi, kıyas için iyi. Düşünen model |
| `qwen3:14b` | 9,3 GB | 12 GB+ | Olgun ve yaygın. Bağlam sınırı 40K |
| `gpt-oss:20b` | 14 GB | 16 GB (sınırda) | Akıl yürütmesi güçlü; düşünme tamamen kapatılamaz |
| `qwen3.5:4b` | 3,3–4,0 GB | 6 GB+ | Küçük model: zincirin zayıf modele katkısını göstermek için |

Boyutlar ollama.com etiket sayfalarından (Aralık 2026). Öneri: **en az iki model**, ideali
küçük + orta + büyük üçlü. "Çözücü, zayıf LLM'in açığını ne kadar kapatıyor?" sorusu raporda
güçlü bir bulgu olur.

Ekipte GPU'su zayıf olanlar modeli kendileri çalıştırmak zorunda değil. Güçlü makinedeki
Ollama ağa açılabilir: o makinede `OLLAMA_HOST=0.0.0.0`, diğerlerinde
`LLM_BASE_URL=http://<o-makinenin-ip-adresi>:11434/v1`. Bunu yalnızca güvenilir ağda yapın.

### 2.3 Kritik ayar: bağlam penceresi

Ollama, 24 GB'tan az VRAM'de varsayılan olarak **4K token** bağlam kullanır. Ayrıştırıcı
ajanın sistem istemi tek başına yaklaşık **2–2,5K token**. Doğrulayıcının geri bildirim
turları ve düşünen modellerin düşünce metni eklenince 4K aşılabilir. Bu durumda Ollama hata
vermez, istemi **sessizce kırpar**. Skorlar açıklanamayan biçimde düşer.

Bağlamı en az 8K yapın:

```powershell
setx OLLAMA_CONTEXT_LENGTH 8192
# Sonra Ollama'yı sistem tepsisinden kapatıp yeniden açın.
```

Ya da Ollama uygulamasında **Settings → Context length** kaydırıcısını kullanın. OpenAI uyumlu
uç noktada bağlam istek başına ayarlanamaz; sunucu tarafında ayarlanması gerekir.

### 2.4 Windows'ta uzun klasör yolu

Repoyu kısa bir yola klonlayın, ör. `C:\projeler\ders-programi-planlayici`. Klasör yolu çok
uzunsa Windows'un 260 karakter sınırı aşılır ve ortools yüklenirken
*"DLL load failed ... Dosya adı veya uzantısı çok uzun"* hatası çıkar.

---

## 3. Takvim

> Gerçekleşen: Faz 1–4 öngörülenden erken, 6–7 Aralık'ta bitti; rapor taslağı 8 Aralık'ta hazırdı.
> Aşağıdaki takvim ilk plan olarak duruyor.

```mermaid
gantt
    title Yol haritası (öneri takvim)
    dateFormat YYYY-MM-DD
    axisFormat %d.%m
    section Hazırlık
    Faz 0 Kurulum ve doğrulama           :f0, 2026-12-07, 2d
    Faz 1 LLM bağlantısı                 :f1, 2026-12-08, 3d
    İlk ölçüm (başlangıç skoru)          :milestone, m1, 2026-12-11, 0d
    section Deney
    Faz 2 Yorumlama ve istem iyileştirme :f2, 2026-12-11, 12d
    Model ve istemler donduruldu         :milestone, m2, 2026-12-23, 0d
    Faz 3 Ana deney                      :f3, 2026-12-23, 7d
    Deney sonuçları hazır                :milestone, m3, 2026-12-30, 0d
    section İsteğe bağlı
    Faz 4 Genelleme ve program kalitesi  :f4, 2026-12-21, 10d
    section Rapor
    Faz 5 Rapor yazımı                   :f5, 2026-12-14, 24d
    Rapor taslağı                        :milestone, m4, 2027-01-04, 0d
    Sunum ve demo provası                :f6, 2027-01-04, 5d
```

---

## 4. Fazlar

### Faz 0 · Kurulum ve doğrulama (herkes, 1–2 gün)

- [ ] Repoyu kısa bir yola klonla, `.venv` kur, `pip install -r requirements.txt`, `.env` oluştur
- [ ] `pytest` → 59 test geçmeli
- [ ] LLM'siz demo: `python -m planlayici --kosullar veriler/ornek_kosullar.json`

**Bitti sayılır:** Herkesin makinesinde testler yeşil.

### Faz 1 · LLM bağlantısı (Samet, 2–3 gün)

- [ ] Ollama'yı kur, bağlamı 8192 yap (bkz. 2.3), bir model indir (bkz. 2.2)
- [ ] `.env`: `LLM_SAGLAYICI=openai_uyumlu`, `LLM_MODEL=<ollama list'teki ad>`
- [ ] `python -m planlayici.llm.dene` → iki cevap da gelmeli
- [ ] Zinciri dene: `python -m planlayici "Ahmet Hoca cuma günleri gelemiyor" "2. sınıflar mümkünse sabah olsun"`
- [ ] Hızlı ölçüm: `python -m planlayici.degerlendirme --set yorumlama --yontem zincir --sinir 5`
- [ ] 40 örneğin hepsi: ilk ölçümü (başlangıç skoru) not et

**Bitti sayılır:** 40 örneklik yorumlama ölçümü hatasız tamamlanıyor ve skor kayıtlı.

### Faz 2 · Yorumlama doğruluğu ve istem iyileştirme (Samet, 1,5–2 hafta)

```mermaid
flowchart LR
    A["Ölç"] --> B["Hatalı örneklere bak"]
    B --> C["Hata türünü belirle"]
    C --> D["istemler.py'yi düzelt"]
    D --> A
```

- [ ] Hataları türüne göre say: yanlış tip, yanlış hedef (id), gün/saat, zorunlu/tercih, eksik
      ya da fazla koşul. Sonuç JSON'undaki `tip_ve_hedef_eslesen` alanı tip+hedef doğru ama
      ayrıntı yanlış olanları gösterir.
- [ ] Düzeltmeleri **yalnızca** `planlayici/ajanlar/istemler.py` içinde yap.
- [ ] ⚠️ `deneyler/` içindeki test cümlelerini istemlere **koyma**. Yeni örnekleri kendin uydur.
      Aksi halde ölçüm şişer ve sonuç geçersiz olur.
- [ ] 2–3 modeli dene; sonuçları [YEREL_LLM.md](YEREL_LLM.md)'deki "Denenen modeller"
      tablosuna yaz.
- [ ] Ablasyon (bileşen katkısı) ölçümleri: doğrulayıcının LLM kontrolü açık/kapalı
      (`--llm-kontrol-yok`), düşünen modelde düşünme açık/kapalı.
- [ ] Seçilen model ve istemleri dondur: bir git etiketi koy (ör. `git tag deney-v1`).

**Bitti sayılır:** Model ve istem sürümü seçildi. İki tur üst üste anlamlı iyileşme yoksa
dondurun.

### Faz 3 · Ana deney (Samet + Deniz, ~1 hafta)

Dondurulan model ve istemlerle:

```bash
python -m planlayici.degerlendirme --set yorumlama --yontem zincir
python -m planlayici.degerlendirme --set senaryo   --yontem zincir
python -m planlayici.degerlendirme --set senaryo   --yontem sadece_llm
python -m planlayici.degerlendirme --set senaryo   --yontem altin
```

- [ ] Her ölçümü **3 kez** tekrarla. Yerel modeller sıcaklık 0'da bile küçük oynamalar
      yapabilir; raporda ortalama ± sapma verin.
- [ ] Çelişki tespiti: çözülemez senaryolarda zincirin bulduğu çelişki kümesi, beklenenle
      (`beklenen_celiski`) aynı mı?
- [ ] Süre ve LLM çağrı sayısı: iki yöntemin maliyet kıyası.
- [ ] Rapor için 1–2 çarpıcı örnek seç: sadece LLM'in çakışmalı ürettiği bir program ve
      uzlaştırıcının bir çelişkiyi açıkladığı bir çıktı.

**Kıyasın adil olması için:**

- İki yöntemde **aynı model** ve aynı sıcaklık kullanılır.
- Sadece LLM yöntemine de "çözüm yok" deme imkânı verilir. Yoksa çelişkili senaryolarda program
  uydurmaya zorlanır ve kıyas taraflı olur.
- Test cümleleri hiçbir istemde örnek olarak geçmez.
- Her sonuç dosyasında model, istem sürümü ve commit kayıtlı olur.

**Bitti sayılır:** Sonuç tablosu ve örnekler rapor ekibine verildi.

### Faz 4 · Genelleme ve program kalitesi (isteğe bağlı, Faz 2–3 ile paralel)

- [ ] **İkinci bölüm verisi:** 15–20 derslik başka bir bölüm, 15–20 yeni Türkçe istek ve 4–6
      senaryo. Test seti tek bölüme dayandığı için genelleme ölçümü raporu güçlendirir.
- [ ] **Program kalitesi:** Aynı dersin aynı derslikte ve toplu (blok) işlenmesi için çözücüye
      hafif tercih cezaları. Şu an çözücü bir dersin ardışık iki saatini farklı dersliklere
      koyabiliyor (ör. demoda MAT101 pazartesi 14:00 D-101, 15:00 Amfi).
- [ ] **Anlamsal eşleşme metriği:** Aynı dilimleri kısıtlayan farklı yazımları eşdeğer saymak
      (ör. "yalnızca salı ve çarşamba" ↔ "pazartesi, perşembe ve cuma yasak"). Kanonik
      eşleşmenin yanında ikinci bir yorumlama metriği olarak raporlanabilir.
- [ ] **Demo arayüzü:** Sunum için basit bir web arayüzü (ör. Streamlit). Yeni paket gerektirir.

### Faz 5 · Rapor ve sunum (Faz 2'den itibaren paralel)

Rapor bölümleri:

1. Giriş ve motivasyon
2. İlgili çalışmalar: ders programı problemi (UCTP), kısıt programlama, LLM + optimizasyon
   yaklaşımları, LLM'lerde yapılandırılmış (JSON) çıktı
3. Yöntem: mimari, koşul şeması, ajanlar, CP-SAT modeli, çelişki tespiti
4. Deney düzeni: bölüm verisi, test setleri, metrikler, modeller, kıyas yöntemi
5. Sonuçlar: tablolar, grafikler, örnek çıktılar
6. Tartışma ve sınırlılıklar: tek bölüm verisi, kanonik eşleşmenin katılığı, yerel model boyutu
7. Sonuç ve gelecek çalışmalar

Şekiller: mimari diyagramı, örnek haftalık program tablosu, yöntem kıyas grafikleri.

Demo senaryosu (5 dk): Türkçe istek → program; çelişkili istek → çelişen koşullar ve uzlaşma
önerisi; aynı istekler için sadece LLM'in ürettiği program ve ihlalleri.

---

## 5. Ölçülecekler

| Metrik | Yöntemler | Sonuç dosyasındaki alan |
|--------|-----------|-------------------------|
| Yorumlama doğruluğu (mikro F1, tam eşleşme) | zincir | `mikro_f1`, `tam_eslesme_orani` |
| Zorluğa göre kırılım | zincir | `zorluga_gore` |
| Çözüm bulma oranı | hepsi | `cozum_bulma_orani` |
| Tam uyumlu çözüm oranı | hepsi | `tam_uyumlu_cozum_orani` |
| Ortalama koşul uyumu | hepsi | `ortalama_kosul_uyum` |
| Çözülemez senaryoda yine de program verme (düşük iyi) | hepsi | `cozulemezde_program_orani` |
| Çelişki tespiti doğruluğu | zincir, altın | deney komutuna eklenecek |
| Süre / LLM çağrısı | zincir, sadece LLM | örnek başına `sure_sn` |

---

## 6. Riskler ve önlemler

| Risk | Belirti | Önlem |
|------|---------|-------|
| Bağlam penceresi küçük | Skorlar beklenmedik derecede düşük; model veriyi "bilmiyor" gibi | `OLLAMA_CONTEXT_LENGTH=8192` (bkz. 2.3) |
| Model yavaş | 40 örnek saatler sürüyor | Önce `--sinir 5`; düşünmeyi kapat; daha küçük model; `--llm-kontrol-yok` |
| JSON hataları | Çok sayıda yeniden deneme, `AyristirmaHatasi` | Şemalı çıktı açık kalsın; küçük modelde basit JSON modu |
| Test setine aşırı uyum | Test setinde yüksek, yeni cümlelerde düşük skor | Test cümlelerini istemlere koymama; ikinci veri seti (Faz 4) |
| Tekrarlanamayan sonuç | Aynı ayarla farklı skor | Sıcaklık 0, 3 tekrar, sonuçta model ve istem sürümü kaydı |
| GPU belleği yetmiyor | `ollama ps`'te CPU payı | Daha küçük model ya da daha küçük bağlam |
| Windows uzun yol | ortools DLL hatası | Kısa klasör yolu (bkz. 2.4) |
| Zaman darlığı | Rapor sona sıkışıyor | Faz 4 isteğe bağlı; rapor Faz 2'den itibaren paralel |

---

## 7. Görev dağılımı (öneri)

| Kişi | Sorumluluk |
|------|------------|
| Deniz | Koşul şeması ve çözücü, PR incelemeleri, program kalitesi (Faz 4) |
| Samet | LLM bağlantısı, istemler, deneyler, sonuç tablosu (Faz 1–3) |
| Göktuğ | Rapor: giriş, ilgili çalışmalar, yöntem; şekiller |
| Furkan | İkinci bölüm verisi ve ek test cümleleri (Faz 4); rapor: deney ve sonuç bölümleri; sunum |

Şema (`planlayici/kosullar.py`) değişikliği gerekirse önce Deniz'le konuşulur. Çözücü,
denetleyici ve test seti şemaya bağlı. Branch ve PR düzeni için [KATKI.md](KATKI.md).

---

## 8. Kilometre taşları

- [ ] **M1:** Herkeste kurulum tamam, testler yeşil (tek komut: `kurulum.cmd` ya da `./kurulum.sh`;
      [EKIP_REHBERI.md](EKIP_REHBERI.md), bölüm 2)
- [x] **M2:** Gerçek LLM ile ilk yorumlama ölçümü (başlangıç skoru): 6 Aralık, PR #2
- [x] **M3:** Model ve istemler donduruldu (`deney-v1` etiketi): 7 Aralık. Etiket Faz 3 protokolünün
      commit'ini (2f0e60b) gösteriyor; Faz 4'ünki `deney-v1-faz4` (f9329de)
- [x] **M4:** Ana deney sonuçları ve tablo hazır: 7 Aralık, PR #4 (Faz 4: PR #5)
- [x] **M5:** Rapor taslağı: 7–8 Aralık, PR #9 ve #10
- [ ] **M6:** Sunum ve demo provası
- [ ] **Teslim:** ____ (tarih ekipçe yazılacak)
