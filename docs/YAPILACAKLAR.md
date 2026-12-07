# Yapılacaklar: LLM Bağlantısı ve Deneyler (Samet)

> **Durum (8 Aralık 2026): bu listedeki işler bitti.** Sonuçlar: [ANA_DENEY.md](ANA_DENEY.md) (Faz 3)
> ve [GENELLEME.md](GENELLEME.md) (Faz 4). Aşağıdaki boş tablonun dolu hâli ANA_DENEY.md'de. Kurulum,
> komutlar ve teslime kadar kalan işler için: [EKIP_REHBERI.md](EKIP_REHBERI.md).

Giriş kısmı bitti. Projenin LLM'siz bütün parçaları yazıldı ve test edildi: koşul şeması,
çözücü, ajanlar, test setleri ve değerlendirme. Ajanlar şu an **mock** (sahte) LLM ile
çalışıyor. Senin işin gerçek bir LLM'i bağlamak, istemleri iyileştirmek ve deneyleri
koşturmak.

Projenin ne yaptığını anlamak için önce şunlara 10 dakika göz at:
[README.md](../README.md) → [MIMARI.md](MIMARI.md) → [KOSUL_SEMASI.md](KOSUL_SEMASI.md)

---

## 1. Kurulum (bir kez)

- [x] GitHub davetini kabul et: https://github.com/DenizSeno1/ders-programi-planlayici/invitations
- [x] README'deki **Kurulum** adımlarını uygula (clone → `.venv` → `pip install -r requirements.txt` → `.env`).
- [x] `pytest` çalıştır. Tüm testler geçmeli.
- [x] LLM'siz demo: `python -m planlayici --kosullar veriler/ornek_kosullar.json`. Üç sınıfın
      haftalık tablosu çıkmalı.

## 2. LLM'i bağla

Rehber: [YEREL_LLM.md](YEREL_LLM.md)

- [x] Ollama'yı kur, makinene uyan bir **instruct** model indir (Türkçe anlama + JSON üretme
      önemli).
- [x] `.env`: `LLM_SAGLAYICI=openai_uyumlu`, `LLM_MODEL=<ollama list'teki ad>`
- [x] `python -m planlayici.llm.dene` ile iki cevabın da geldiğini gör.
- [x] Zinciri dene:
      `python -m planlayici "Ahmet Hoca cuma günleri gelemiyor" "2. sınıflar mümkünse sabah olsun"`

> Model yerelde çok yavaşsa, OpenAI uyumlu herhangi bir servis de olur. Yalnızca `.env`'deki
> `LLM_BASE_URL`, `LLM_API_KEY` ve `LLM_MODEL` değişir, kod değişmez. API anahtarı `.env`'de
> kalır ve repoya girmez.

## 3. Yorumlama doğruluğunu ölç ve istemleri iyileştir

İş döngüsü: **ölç → hatalı örneklere bak → istemi düzelt → tekrar ölç.**

```bash
python -m planlayici.degerlendirme --set gelistirme --yontem zincir --sinir 5   # hızlı deneme
python -m planlayici.degerlendirme --set gelistirme --yontem zincir             # 40 örneğin hepsi
python -m planlayici.degerlendirme.hatalar --ornekler                           # hata türleri
```

- [x] Çıkan özetteki `mikro_f1` ve `tam_eslesme_orani`'yı not et (ilk ölçüm = başlangıç noktası).
- [x] `sonuclar/gelistirme_zincir_*.json` içinde `tam_eslesme: false` olan örneklerde
      `tahmin` ile `altin`'ı karşılaştır: model neyi yanlış anlıyor?
- [x] Düzeltmeleri **yalnızca** [`planlayici/ajanlar/istemler.py`](../planlayici/ajanlar/istemler.py)
      içinde yap (talimatlar, kurallar, örnekler).
  - ⚠️ `deneyler/` içindeki test cümlelerini istemlere örnek olarak **koyma**. Aksi halde
    ölçüm şişer ve sonuç geçersiz olur. Yeni örnekleri kendin uydur.
  - ⚠️ Bu döngü **geliştirme setinde** (`--set gelistirme`) döner. Test setinin
    (`--set yorumlama`) hatalarına bakıp istem değiştirmek de skoru iyimser yapar. Test setini
    istemler bittiğinde bir kez ölç ve o sayıyı raporla.
- [x] Denediğin modelleri ve skorlarını YEREL_LLM.md'deki **"Denenen modeller"** tablosuna yaz.
      `python -m planlayici.degerlendirme.rapor` bu tabloyu sonuç dosyalarından üretir.
- [x] Her istem değişikliğinde koşuya ad ver: `--etiket istem-v2`. Sonuç dosyası model, istem
      sürümü ve commit'i zaten kaydeder; etiket hangi denemenin ne olduğunu hatırlatır.
- [x] Doğrulayıcının LLM öz-kontrolü çok yavaşlatıyorsa `--llm-kontrol-yok` ile kıyasla.
      Yalnızca referans kontrolüyle de yeterli olabilir; bu da raporda bir bulgu olur.
- [x] Düşünen bir model kullanıyorsan `LLM_DUSUNME=none` ile düşünmeyi kapatıp kıyasla
      (hız ve doğruluk). Bkz. [YEREL_LLM.md](YEREL_LLM.md#3-yapılandırılmış-json-çıktı).

## 4. Asıl deney: bizim sistem vs sadece LLM

Seçtiğin son model ve istemlerle:

```bash
python -m planlayici.degerlendirme --set yorumlama --yontem zincir
python -m planlayici.degerlendirme --set senaryo   --yontem zincir
python -m planlayici.degerlendirme --set senaryo   --yontem sadece_llm
python -m planlayici.degerlendirme --set senaryo   --yontem altin       # üst sınır, LLM'siz
```

- [x] Sonuçları rapor ekibine şu tabloyla ver. `python -m planlayici.degerlendirme.rapor
      --model <model> --cikti tablo.md` tabloyu en son sonuç dosyalarından doldurur:

| Metrik | Zincir (bizim) | Sadece LLM | Altın (üst sınır) |
|--------|----------------|------------|-------------------|
| Yorumlama F1 / tam eşleşme | | – | – |
| Çözüm bulma oranı (`cozum_bulma_orani`) | | | 1.0 |
| Tam uyumlu çözüm oranı | | | 1.0 |
| Ortalama koşul uyumu | | | 1.0 |
| Çözülemez senaryoda yine de program verme | | | 0.0 |
| Çelişki tespiti: doğru küme oranı (`celiski_dogru_orani`) | | – | 1.0 |
| LLM çağrısı / senaryo | | | – |

- [x] Ölçümleri 3 kez tekrarla; yerel modeller sıcaklık 0'da bile biraz oynayabilir.
      `--tekrar 3 --etiket faz3` üç koşuyu ayrı dosyalara yazar;
      `python -m planlayici.degerlendirme.rapor --etiket faz3 --tekrarli` ortalama ± sapmayı ve
      senaryo bazında kaç tekrarda başarılı olunduğunu verir. Sabit ayarlar, komutların tamamı
      ve kurallar: [ANA_DENEY.md](ANA_DENEY.md).

- [x] Rapor için 1-2 çarpıcı örnek seç: sadece LLM'in çakışmalı ürettiği bir program ve
      uzlaştırıcının bir çelişkiyi açıkladığı bir çıktı.
- [x] Sonuç JSON'ları `sonuclar/` altında ve repoya girmiyor. Rapora girecek olanları ekibe ayrıca ilet.

## 5. Çalışma düzeni

- `main`'e doğrudan push yok. Bunun yerine `ozellik/ollama-istemler` gibi bir branch aç,
  PR aç, Deniz baksın. Ayrıntılar [KATKI.md](KATKI.md)'de.
- PR'dan önce `pytest` geçmeli. İstem değişince mock testleri de kırılabilir, bak.
- Takıldığın yer, kodda hata ya da şema değişikliği ihtiyacı olursa Deniz'e yaz.
  **Şemayı (`kosullar.py`) tek başına değiştirme**; çözücü, denetleyici ve test seti ona bağlı.

## İsteğe bağlı (vakit kalırsa)

- ~~Çelişki tespiti metriği~~: eklendi. Senaryo deneyinin özetinde `celiski_tespit_orani` ve
  `celiski_dogru_orani`; her senaryoda `celiski` alanı.
- ~~Program kalitesi~~: eklendi. Çözücünün isteğe bağlı kalite aşaması (`--kalite`): aynı derslik,
  toplu saatler; tercihlerden sonra gelir. Bkz. [PROGRAM_KALITESI.md](PROGRAM_KALITESI.md).
- ~~Genelleme~~: eklendi. İkinci bölüm verisi (`veriler/ikinci_bolum.json`) ve setleri
  (`--set yorumlama2`, `--set senaryo2`); protokol ve model kıyası: [GENELLEME.md](GENELLEME.md).
- ~~Demo~~: eklendi. `python -m planlayici.demo` istekleri, çıkarılan koşulları (programda
  sağlanıp sağlanmadığıyla), her sınıfın haftalık programını ve çözüm yoksa çelişkiyle
  uzlaştırıcının açıklamasını tek HTML sayfada gösterir. `--senaryo S1 --altin` LLM'siz çalışır;
  `--kiyas` sadece LLM'in programını ve ihlallerini de ekler. Sunumda canlı gösterim için.
