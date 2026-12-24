# Etkileşimli panel

Tarayıcıda çalışan, sistemi denemek ve sunmak için bir panel: Türkçe istekleri yazıp programı görmek,
çıkan koşulları açıp kapatarak "ya şöyle olsaydı?" diye denemek, çelişkileri incelemek ve deney
sonuçlarına bakmak. Bilgisayarınızda çalışır; ek kurulum istemez (yalnızca Python'un standart
kütüphanesi ve projenin kendi kodu).

```powershell
python -m planlayici.panel
```

Kurulum betiğiyle kurduysanız `.\baslat.cmd` (macOS / Linux: `./baslat.sh`) aynı işi yapar; sanal
ortamı etkinleştirmek gerekmez ve seçenekleri aynen geçirir. Komut tarayıcıda `http://127.0.0.1:8765` adresini açar. Komut penceresi açık kaldığı sürece panel
çalışır; kapatmak için o pencerede **Ctrl+C**.

| Seçenek | Anlamı |
|---|---|
| `--port 9000` | Başka port. Varsayılan 8765; doluysa sonraki 9 port denenir |
| `--acma` | Tarayıcıyı kendiliğinden açma (adresi kendiniz açarsınız) |
| `--sonuclar KLASOR` | Deney sonuçlarının okunacağı klasör. Varsayılan `sonuclar/` |
| `--kayittan` | Ollama'sız: LLM'in cevapları kayıttan gelir (aşağıda, "Kayıttan oynatma") |
| `--kaydet` | Canlı modelin her cevabını kayda da yazar; kendi demonuzu kayıttan oynatmak için |
| `--host 0.0.0.0` | Aynı ağdaki başka bilgisayarlar da tarayıcıdan açabilir; verilecek adresi yazar. Parola yok (aşağıda, "Güvenlik ve gizlilik") |

## Ne gerekir

- Kurulum: [KURULUM.md](KURULUM.md) (tek komut: `kurulum.cmd`, macOS / Linux'ta `./kurulum.sh`).
  Panel için başka paket gerekmez.
- **LLM'siz kipler** (altın koşullar, elle kurulan koşullar) model olmadan çalışır.
- **LLM ile planlamak** için Ollama açık olmalı. Panel `.env`'deki `LLM_BASE_URL` adresine bakar
  (varsayılan `http://localhost:11434/v1`) ve kurulu modelleri listeler; model panelden seçilir.
  `LLM_SAGLAYICI=mock` olsa bile panel Ollama'yı bulur. Düşünme `LLM_DUSUNME` belirtilmemişse kapalı
  (`none`) çalışır; qwen3.5'te açık bırakmak her adımı çok yavaşlatır.
- Önerilen model **gemma4:12b**: Faz 4'te en doğru model ve demoda en hızlısı. `.env`'de
  `LLM_MODEL=gemma4:12b` yazarsanız panel onu seçili açar.
- Üst bar, bellekteki modelin ne kadarının ekran kartında olduğunu ve bağlam penceresini de gösterir
  (ör. "GPU %100, bağlam 8192"). Bağlam 8192'den kısaysa sarı uyarı çıkar: Ollama uzun istemi hata
  vermeden kırpar ve sonuçlar bozulur ([YEREL_LLM.md](YEREL_LLM.md)).
- **Ollama yoksa** panel, gerçek modelin kaydedilmiş cevaplarıyla da çalışabilir (aşağıda).
- **Deney sonuçları** sekmesi `sonuclar/` klasöründeki JSON dosyalarını okur. Dosyalar repoya girmez:
  ekipte paylaşılan `sonuclar_yedek_2026-12-08.zip`'i açın (EKIP_REHBERI.md, bölüm 4).

## Kayıttan oynatma (Ollama'sız)

```powershell
python -m planlayici.panel --kayittan
```

LLM'e gidecek her soru `veriler/demo_kaydi.json`'dan cevaplanır. Bu kayıt gemma4:12b ile, düşünme
kapalıyken yapıldı. Kayıtta S1–S8 ve ES1–ES6'nın istekleri ile paneldeki üç örnek istek var.
Öz-kontrol ve kıyas her bileşimde oynar. Çelişkili senaryolarda altın koşullarla **LLM'e açıklat**
da kayıtta.

- Çözücü, doğrulama, çelişki tespiti ve önerilerin denenmesi her seferinde yeniden çalışır.
- Üst barda "Kayıttan oynatma · LLM çağrılmıyor" yazar; sonuç bandında "LLM (kayıttan)".
- Adımlar anında biter; canlı süreler aşağıda, "Ölçülen süreler".
- Kayıtta olmayan bir istek açık bir hatayla durur (*"Bu istek kayıtta yok"*); uydurma cevap yok.
- Model belleğe yüklenmez: **Modeli ısıt** bu kipte kapalıdır.
- Deney komutları kaydı hiç okumaz; raporun sayıları canlı modelle ölçüldü.

`.env`'de `LLM_KAYIT=oynat` yazılıysa (`kurulum.cmd --kayittan` öyle kurar) panel `--kayittan`'sız
da kayıttan açılır. Kaydı yenilemek, kendi akışlarınızı kaydetmek ve kurulum:
[KURULUM.md](KURULUM.md).

## Sekmeler

### Planla

Soldan bölüm, isteğe bağlı bir senaryo ve istekler seçilir. Üç kip var:

| Düğme | Ne yapar | LLM |
|---|---|---|
| **LLM ile planla** (Ctrl+Enter) | İstekler ayrıştırıcı ve doğrulayıcı ajanlarla koşula çevrilir, çözücü programı kurar; çözüm yoksa uzlaştırıcı açıklar ve önerir, çözücü her öneriyi dener. Her adım canlı görünür | gerekir |
| **Altın koşullarla çöz** | Seçili senaryonun elle etiketlenmiş koşullarıyla çözer. Bir saniyenin altında | gerekmez |
| **Koşulları elle kur** | Boş başlar; koşulları formla eklersiniz | gerekmez |

Ayarlar: **öz-kontrol** (doğrulayıcı her koşulu LLM'e yeniden sordurur; daha yavaş, deneylerdeki
"öz-kontrol açık" ayarı), **kalite aşaması** (aynı derslik, toplu saatler; çoğunlukla +1–2 sn, bazı
koşul birleşimlerinde 5–10 sn) ve **sadece LLM ile kıyasla** (aynı model programı bir de tek başına
yazar).

Sonuç alanında:

- **Durum bandı**: program bulundu mu, çözücü süresi, temel kurallar, kaç tercih sağlandı, kalite
  cezası, hangi kipte üretildiği, LLM çağrısı ve süresi.
- **Koşullar tablosu**: her koşulun Türkçe açıklaması, hangi istekten çıktığı (isteğin metni altta),
  zorunlu mu tercih mi, programda sağlanıp sağlanmadığı. **Simülasyon burada**:
  - kutucukla koşulu kapatıp açın,
  - türe tıklayarak zorunluyu tercihe (ya da tersine) çevirin,
  - × ile silin, **+ Koşul ekle** ile yeni koşul ekleyin (form koşulu yazarken Türkçe önizler).

  Program her değişiklikte yeniden kurulur; sürerken bantta "Yeniden çözülüyor…" görünür. Bir satırın
  üstüne gelince programda o koşulun dersleri ve gün/saatleri vurgulanır (yasak saatler taralı).
- **Çelişki kartı** (çözüm yoksa): birlikte sağlanamayan en küçük koşul kümesi, her biri için
  "Tercihe çevir" ve "Kapat" düğmeleri, uzlaştırıcının açıklaması ve önerileri. LLM'siz kipte kural
  tabanlı açıklama görünür; **LLM'e açıklat** uzlaştırıcı ajanı çalıştırır. Çözücü her öneriyi
  koşullara uygulayıp dener ve yanına sonucu yazar:
  - **✓ Çözüyor**: bu değişiklikle program kuruluyor. Yanındaki **Uygula** değişikliği koşullar
    tablosuna işler ve programı kurar; koşulun kaynağında "uzlaşmayla değişti" yazar.
  - **✗ Çözmüyor**: değişiklik geçerli ama zorunlu koşullar yine birlikte sağlanamıyor.
  - **Geçersiz öneri**: LLM'in yazdığı değişiklik okunamadı, bölüm verisine uymuyor ya da koşulu
    değiştirmiyor; nedeni altında yazar.
  - **? Karar verilemedi**: çözücü 10 sn'de karar veremedi.

  Tercihe çevirme önerisi çözse bile altında bir not çıkar: çelişkinin öbür koşulları yerinde
  kaldıkça bu koşul tercih olarak da sağlanamaz (programda "✗ sağlanmadı" görünür). Açıklama
  metninin doğruluğu ölçülmedi; önerilerin ölçümü: [UZLASMA_DENETIMI.md](UZLASMA_DENETIMI.md).
- **Program**: sınıflara, hocalara ya da dersliklere göre haftalık tablo. Aynı dersin ardışık saatleri
  tek blok görünür.
- **Kıyas kartı**: sadece LLM'in programı, ihlal listesi ve tablosu. Çakışan hücreler kırmızı
  çerçeveli; ⚠ işaretli sınıf, hoca ya da derslikte çakışma var ve ilk çakışma kendiliğinden açılır.
- **JSON**: etkin koşulların JSON'u (panoya da kopyalanır). Bir dosyaya kaydedip komut satırında
  aynı koşullarla çözebilirsiniz: `python -m planlayici --kosullar dosya.json --kalite` (ikinci bölüm
  için `--veri veriler/ikinci_bolum.json` ekleyin).
- **Sayfayı indir**: o anki durumun `python -m planlayici.demo` çıktısıyla aynı biçimde tek sayfalık
  HTML'i. İnternetsiz açılır; sunumda yedek olarak kullanılabilir.

### Bölüm verisi

Seçili bölümün dersleri (programdaki renkleriyle), hocaları ve haftalık yükleri, sınıfların doluluğu
ve derslikler. İstek yazarken hangi adların geçtiğine buradan bakılır.

### Deney sonuçları

`sonuclar/` klasöründeki ölçümlerin özeti: zincirin, sadece LLM'in ve altın koşulların verdiği
programların kaçının geçerli olduğu ve iki bölümde modellerin yan yana sonuçları (ölçüt seçilebilir).
Sayılar `python -m planlayici.degerlendirme.rapor --etiket faz3,faz4 --model-kiyasi` ile aynı hesaptan
ve aynı yuvarlamayla gelir; varsayılan etiket raporun kullandığı `faz3,faz4`.

### Nasıl çalışır

Zincirin adımları, koşul tipleri ve çelişki tespiti; sunumda izleyiciye göstermek için kısa anlatım.

## Ölçülen süreler

8 Aralık 2026'da Samet'in bilgisayarında (RTX 5070 Ti 16 GB) panelin API'siyle, gemma4:12b ısınmış ve
tek başına yüklüyken, kalite aşaması açık:

| Senaryo | Ayar | Toplam | Adımlar |
|---|---|---|---|
| S7 (4 istek, çözülebilir) | öz-kontrol açık | 6,7 sn | yorumlama 6,1 · çözücü 0,4 |
| S7 | öz-kontrol kapalı | 4,1 sn | yorumlama 3,3 · çözücü 0,4 |
| S4 (3 istek, çözülemez) | öz-kontrol açık | 8,7 sn | yorumlama 5,1 · çözücü 0,2 · uzlaştırıcı 3,2 · öneri denetimi 0,1 (3 öneri: 2 ✓, 1 geçersiz) |
| ES4 (ikinci bölüm, 4 istek) | öz-kontrol açık | 8,2 sn | yorumlama 6,8 · çözücü 0,9 |
| S7 | öz-kontrol açık, kıyas açık | 13,8 sn | yorumlama 4,9 · çözücü 0,4 · sadece LLM 8,3 (3 ihlal) |
| S5 (3 istek) | öz-kontrol açık, kıyas açık | 13,3 sn | yorumlama 3,7 · çözücü 0,6 · sadece LLM 8,9 (8 ihlal) |

- Bunlar demo denemeleri, ölçüm değil. Altısında da çıkan koşullar altın etiketlerle aynıydı; doğruluk
  ölçümleri [ANA_DENEY.md](ANA_DENEY.md) ve [GENELLEME.md](GENELLEME.md)'de.
- S4 satırı öneri denetimi eklendikten sonra yeniden ölçüldü: uzlaştırıcı önerileri artık yapısal
  olarak da yazdığı için 2,1 sn'den 3,2 sn'ye çıktı; çözücünün önerileri denemesi 0,1 sn sürdü.
- Model bellekte değilken ilk istek modeli yükler: bu makinede ilk istek 7 sn sürdü; yavaş diskte
  yarım dakikayı bulabilir. Sunumdan önce **Modeli ısıt**'a basın.
- İki model birden bellekteyse adımlar 3–4 kat yavaşlar. Panel bunu üst bardaki göstergede sarıyla
  belirtir; **Diğer modelleri boşalt** seçili model dışındakileri bellekten çıkarır.
- LLM'siz çözüm: altın koşullarla 0,4–1,8 sn (kalite aşaması dahil). Elle değişiklikten sonraki
  yeniden çözüm koşullara göre değişir: S4'te Matematik I'in bloğu tercihe çevrilince 5,6 sn sürdü
  (kalite aşaması kapalıyken 0,1 sn); S1'de Ayşe Hoca'nın günlük sınırı tercihe çevrilince 1,1 sn.
  Önerideki **Uygula** S4'te: günlük sınırı 4 saate çıkarmak 0,7 sn, tercihe çevirmek 1,8 sn.
- Çelişen bir koşul tercihe çevrilince arama, sağlanamayacak tercihi sağlamaya uğraşırken 30 sn'yi
  doldurabiliyordu (önceden S1'de zaman aşımı, S4'te 8 sn). Panel artık önce yalnız zorunlularla bir
  program bulup aramaya ipucu olarak veriyor ve tek başına bile sağlanamayan tercihi baştan
  "sağlanmadı" sayıyor (`zorunlu_ipucu`); en iyi tercih cezası değişmiyor.

## Demo akışı (panelle, ~5 dk)

Ayrıntılı sunum planı [SUNUM_TASLAGI.md](SUNUM_TASLAGI.md)'de. Panelle önerilen akış:

1. Hazırlık: `python -m planlayici.panel`, model gemma4:12b, **Modeli ısıt**; üst barda
   "LLM hazır · gemma4:12b" görünmeli.
2. **İstek → program**: örnek isteklerden ikisini ekleyip **LLM ile planla**. Adımlar canlı akar;
   koşullar tablosunda zorunlu/tercih ve ✓ görünür, programda bir koşulun üstüne gelinince ilgili
   dersler vurgulanır.
3. **Simülasyon**: bir koşulu kapatın ya da tercihe çevirin; program saniyeler içinde yeniden kurulur.
4. **Çelişki**: senaryo S4, **LLM ile planla**. "Çözüm yok", çelişen çift, uzlaştırıcının açıklaması
   ve çözücünün denediği öneriler (✓ / ✗ / geçersiz). ✓ bir öneride **Uygula**: koşul değişir
   ("uzlaşmayla değişti") ve program çıkar. İsterseniz çelişen koşullardan birini **Tercihe çevir**:
   program yine çıkar ama tercih "✗ sağlanmadı" olur.
5. **Kıyas**: senaryo S7, **sadece LLM ile kıyasla** açık, **LLM ile planla**. Zincirin programı
   geçerli; aşağıda sadece LLM'in programı, ihlalleri ve çakışan hücreleri.
6. **Deney sonuçları** sekmesi: 205/205 ve 0/141; modellerin yan yana sonuçları.

LLM çalışmazsa aynı akış **Altın koşullarla çöz** ile model olmadan yürür (uzlaştırıcının yerine kural
tabanlı açıklama). Ollama'sız bir bilgisayarda 2–5. adımlar kayıttaki gemma4:12b cevaplarıyla da yürür:
`--kayittan` (yukarıda). Üst barda "Kayıttan oynatma" yazar; izleyiciye söyleyin. Sayfa yedekleri için
**Sayfayı indir** ya da `python -m planlayici.demo`.

## Güvenlik ve gizlilik

- Panel varsayılan olarak yalnızca `127.0.0.1` adresinde dinler; başka bilgisayardan açılamaz. Başka bir adla gelen
  istekler de reddedilir (tarayıcı üzerinden yerel sunuculara yapılan DNS rebinding saldırısına karşı).
- İnternete bağlanmaz. LLM çağrıları yalnızca `.env`'deki LLM sunucusuna (varsayılan yerel Ollama)
  gider. Veriler kurgusaldır.
- `--host 0.0.0.0` ağdaki başka cihazlara açar; panelde kimlik doğrulama olmadığı için yalnızca
  güvendiğiniz ağda kullanın ([KURULUM.md](KURULUM.md), "Aynı ağdaki başka bilgisayardan açmak").

## Sorun giderme

| Belirti | Neden ve çözüm |
|---|---|
| Tarayıcı açılmadı | Komut penceresindeki adresi (`http://127.0.0.1:8765`) tarayıcıya yapıştırın |
| "portlarının hepsi dolu" | Başka bir panel açık olabilir; o pencereyi kapatın ya da `--port 9000` |
| Üst barda "LLM kapalı" | Ollama açık mı (`ollama list`)? Sonra Yerel LLM kartında **Yenile**. LLM'siz kipler yine çalışır; Ollama'sız demo için `--kayittan` |
| Üst barda "bağlam penceresi kısa" | Ollama 8192'den kısa bağlamla çalışıyor. Windows: `setx OLLAMA_CONTEXT_LENGTH 8192`, Ollama'yı kapatıp açın, **Yenile** ([YEREL_LLM.md](YEREL_LLM.md)) |
| "Bu istek kayıtta yok" | Kayıttan oynatma açık; istek kayıtta değil. Kayıtlı senaryolardan ya da örnek isteklerden birini seçin, ya da canlı modele dönün: `.\kurulum.cmd --canli` |
| "Başka bir LLM işi sürüyor" | Aynı anda tek LLM işi çalışır (yerel model ikinciyi sırayla yapar); bitmesini bekleyin |
| Adımlar çok yavaş | Üst bar sarıysa birden çok model bellekte: **Diğer modelleri boşalt**. `.env`'de `LLM_DUSUNME=none` olmalı |
| Deney sonuçları boş | `sonuclar/` boş: zip'i açın (EKIP_REHBERI.md, bölüm 4), sonra **Yenile** |
| Sayfa eski görünüyor | Panel kodu güncellendiyse komut penceresinde Ctrl+C ile kapatıp yeniden başlatın, tarayıcıda F5 |
| Komut penceresinde `[panel] ...` hatası | Beklenmeyen bir hata; mesajı ve ne yaptığınızı ekiple paylaşın |

## Kod

| Dosya | İçerik |
|---|---|
| `planlayici/panel/__main__.py` | Komut: portu açar, tarayıcıyı başlatır |
| `planlayici/panel/sunucu.py` | HTTP sunucusu (standart kütüphane), uç noktalar |
| `planlayici/panel/islemler.py` | HTTP'den bağımsız işlemler: çözüm, koşul doğrulama, LLM işleri, sonuç özeti |
| `planlayici/panel/arayuz/` | `index.html`, `panel.css`, `panel.js` (kütüphanesiz) |
| `planlayici/llm/kayit.py` | Kayıttan oynatma ve kaydetme; demo akışlarının listesi (`python -m planlayici.llm.kayit`) |
| `tests/test_panel.py` | İşlemler, arka plan işleri ve sunucu testleri (LLM yerine mock) |
| `tests/test_kayit.py` | Kaydetme / oynatma ve repodaki kaydın bütün demo akışlarını eksiksiz oynadığı |

Panel zinciri yeniden yazmaz: `planlayici.boru_hatti`, çözücü, ajanlar, `planlayici.demo` ve
`planlayici.degerlendirme.rapor` neyse onu çağırır. Bu yüzden paneldeki sonuçlar komut satırındakilerle
aynıdır. Zincire yalnızca isteğe bağlı bir ilerleme bildirimi eklendi (`isteklerden_kosullar(...,
ilerleme=...)`); varsayılan davranış değişmedi.

Uç noktalar (`sunucu.py`'nin başında da yazılı):

| Uç nokta | İş |
|---|---|
| `GET /api/durum`, `GET /api/llm` | LLM sunucusu, modeller, bellekteki modeller (GPU payı, bağlam), kayıttan oynatma; bölümler, örnek istekler |
| `GET /api/bolum/<no>`, `GET /api/senaryolar` | Bölüm verisi; S1–S8, ES1–ES6 |
| `GET /api/sonuclar?etiket=faz3,faz4` | Deney sonuçlarının özeti |
| `POST /api/coz`, `POST /api/kosul` | LLM'siz çözüm; tek koşulun doğrulanması |
| `POST /api/planla`, `/api/uzlas`, `/api/llm/isit` | LLM işleri: arka planda çalışır, `GET /api/is/<id>` ile izlenir |
| `POST /api/llm/bosalt` | Modeli Ollama'nın belleğinden çıkarır |
| `POST /api/sayfa` | O anki durumu tek sayfalık HTML olarak verir |
