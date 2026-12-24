# Etkileşimli panel

Tarayıcıda çalışan, projenin tamamını deneyip görmek için bir panel: Türkçe istekleri yazıp programı
kurdurmak, her ajana ne sorulduğunu ve ne cevap geldiğini izlemek, koşulları açıp kapatarak "ya şöyle
olsaydı?" diye denemek, hazır programa sonradan istek eklemek, çelişkileri incelemek ve deney
sonuçlarına örnek örnek bakmak. Bilgisayarınızda çalışır; ek kurulum istemez (yalnızca Python'un standart
kütüphanesi ve projenin kendi kodu).

```powershell
python -m planlayici.panel
```

Kurulum betiğiyle kurduysanız `.\baslat.cmd` (macOS / Linux: `./baslat.sh`) aynı işi yapar; sanal
ortamı etkinleştirmek gerekmez ve seçenekleri aynen geçirir. Komut tarayıcıda `http://127.0.0.1:8765`
adresini açar. Komut penceresi açık kaldığı sürece panel çalışır; kapatmak için o pencerede **Ctrl+C**.

**İlk kez açanlar:** başlangıç ekranındaki yedi karttan birine tıklayın. Form kendiliğinden dolar,
çalıştırma başlar ve sonuç aynı sayfada açılır.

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
- Sağ üstteki **LLM göstergesi** modelin durumunu söyler; tıklayınca ayrıntısı açılır: bellekteki
  modelin ne kadarı ekran kartında, bağlam penceresi kaç token (ör. "GPU %100, bağlam 8192"),
  **Modeli ısıt** ve **Diğer modelleri boşalt**. Bağlam 8192'den kısaysa gösterge sararır: Ollama uzun
  istemi hata vermeden kırpar ve sonuçlar bozulur ([YEREL_LLM.md](YEREL_LLM.md)).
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
da kayıtta. Hazır programa aynı bölümün kayıttaki herhangi bir isteği eklenebilir: her istek LLM'e
ayrı gittiği için cevabı aynıdır.

- Çözücü, doğrulama, çelişki tespiti ve önerilerin denenmesi her seferinde yeniden çalışır.
- Üst barda "Kayıttan oynatma · LLM çağrılmıyor" yazar; sonucun üstünde "LLM (kayıttan)".
- Her cevap, kaydedilirken sürdüğü kadar bekletilir; akış canlıdaki gibi izlenir. Beklemek istemezseniz
  Ayarlar'da **Kayıttaki hızda oynat**'ı kapatın, cevaplar anında gelir. Gösterilen LLM süreleri iki
  durumda da kaydın yapıldığı bilgisayarınkidir (RTX 5070 Ti).
- Kayıtta olmayan bir istek açık bir hatayla durur (*"Bu istek kayıtta yok"*); uydurma cevap yok.
- Model belleğe yüklenmez: **Modeli ısıt** bu kipte kapalıdır.
- Deney komutları kaydı hiç okumaz; raporun sayıları canlı modelle ölçüldü.

`.env`'de `LLM_KAYIT=oynat` yazılıysa (`kurulum.cmd --kayittan` öyle kurar) panel `--kayittan`'sız
da kayıttan açılır. Kaydı yenilemek, kendi akışlarınızı kaydetmek ve kurulum:
[KURULUM.md](KURULUM.md).

## Sekmeler

### Planla

**Başlangıç ekranı.** Yedi kart, tek tıkla çalışan yedi deneme:

| Kart | Ne gösterir | LLM |
|---|---|---|
| Türkçe istekten programa | üç serbest cümle, koşullar, program | gerekir |
| Program hazır, yeni istek geldi | aynı üç cümleyle program kurulur, sonra dördüncü istek eklenir; hangi derslerin yer değiştirdiği | gerekir |
| Birlikte sağlanamayan istekler | S4: çelişen çift, çözücünün bulduğu en küçük gevşetmeler, uzlaştırıcının önerileri ve denemesi | gerekir |
| Zincir ile sadece LLM yan yana | S7: aynı model programı bir de tek başına yazar, ihlalleri sayılır | gerekir |
| Başka bölüm, aynı sistem | ES4: Elektrik-Elektronik Mühendisliği | gerekir |
| LLM'siz: yalnızca çözücü | S6'nın elle etiketlenmiş koşulları doğrudan çözücüye | gerekmez |
| Koşullarla oynamak | boş program; koşulları formla siz eklersiniz | gerekmez |

LLM kapalıysa senaryo kartları altın koşullarla çalışır; model gerektiren üç kart (ilk ikisi ve kıyas)
kapalı görünür. Kartların altında **son çalıştırmalar** durur (en çok 15; yalnızca bu tarayıcıda
saklanır): tıklayınca sonuç yeniden hesaplanmadan açılır. Sayfa yenilenirse (F5) gösterilen sonuç ve
süren iş kaldığı yerden gelir.

**Form.** Soldan bölüm, isteğe bağlı bir senaryo ve istekler seçilir. Üç kip var:

| Düğme | Ne yapar | LLM |
|---|---|---|
| **LLM ile planla** (Ctrl+Enter) | İstekler ayrıştırıcı ve doğrulayıcı ajanlarla koşula çevrilir, çözücü programı kurar; çözüm yoksa uzlaştırıcı açıklar ve önerir, çözücü her öneriyi dener | gerekir |
| **Altın koşullarla çöz** | Seçili senaryonun elle etiketlenmiş koşullarıyla çözer; 1–2 saniye sürer | gerekmez |
| **Elle kur** | Boş başlar; koşulları formla eklersiniz | gerekmez |

Çalışırken **LLM ile planla**'nın yerinde **Durdur** görünür: modelin o an yazdığı cevap biter, sonraki
adımlar yapılmaz.

**Hazır programa istek eklemek.** Program kurulduktan sonra istek kutusuna yeni bir satır yazın: ana
düğme **Yeni isteği programa ekle** olur (Ctrl+Enter). LLM yalnızca yeni isteği okur; çıkan koşul
eldekilere eklenir ve program, olabildiğince az ders yer değiştirerek güncellenir. Eski satırları siler
ya da değiştirirseniz düğme **LLM ile planla**'ya döner: o zaman bütün istekler yeniden okunur, program
sıfırdan kurulur.

Ayarlar: **model**, **öz-kontrol** (doğrulayıcı her koşulu LLM'e yeniden sordurur; daha yavaş,
deneylerdeki "öz-kontrol açık" ayarı), **kalite aşaması** (aynı derslik, toplu saatler; çoğunlukla
+1–2 sn, bazı koşul birleşimlerinde 5–10 sn; açıp kapatmak programı baştan kurar) ve **sadece LLM ile
kıyasla** (aynı model programı bir de tek başına yazar). Kayıttan oynatmada bir de **kayıttaki hızda
oynat**.

**Akış şeridi.** Sonucun üstünde zincirin adımları: İstekler → Ayrıştırıcı → Doğrulayıcı → Çözücü →
Uzlaştırıcı → Program. Çalışırken canlı ilerler, bitince her adımın çağrı sayısı ve süresi kalır. Adıma
tıklayınca ilgili görünüm açılır.

**Durum bandı.** Program bulundu mu, temel kurallar, kaç zorunlu koşul ve tercih sağlandı, kalite
cezası, önceki programa göre kaç dersin yeri değişti. Sayıları çözücü değil, ondan bağımsız denetleyici
verir. İstekler bir senaryonunkilerle birebir
aynıysa LLM'in çıkardığı koşullar elle etiketlenmiş olanlarla karşılaştırılır ("Altın etiketle: birebir
aynı"); farklı olanlar tabloda işaretlenir, eksikler altında yazar.

Altında dört görünüm var:

#### Sonuç

- **Koşullar tablosu**: her koşulun Türkçe açıklaması, hangi istekten çıktığı (isteğin metni altta),
  zorunlu mu tercih mi, programda sağlanıp sağlanmadığı. **Simülasyon burada**:
  - kutucukla koşulu kapatıp açın,
  - türe tıklayarak zorunluyu tercihe (ya da tersine) çevirin,
  - × ile silin, **+ Koşul ekle** ile yeni koşul ekleyin (form koşulu yazarken Türkçe önizler).

  Program her değişiklikte güncellenir; sürerken bantta "Yeniden çözülüyor…" görünür. Baştan kurulmaz:
  yeni koşullara uyan programlardan ekrandakine en yakını gelir. Bir satırın üstüne gelince programda o
  koşulun dersleri ve gün/saatleri vurgulanır (yasak saatler taralı).
- **Ne değişti?** kutusu (bir değişiklikten sonra, programın üstünde): kaç ders yer değiştirdi, hangisi
  nereden nereye geçti, daha azıyla olur muydu. Panoda, tabloda ve listede o dersler işaretlidir; eski
  yerleri üstlerine gelince yazar. **Baştan kur** önceki programa bakmadan sıfırdan çözer, **Öncekini
  koru** geri getirir. Nasıl çalıştığı ve ölçümü: [YENIDEN_PLANLAMA.md](YENIDEN_PLANLAMA.md).
- **Çelişki kartı** (çözüm yoksa): birlikte sağlanamayan en küçük koşul kümesi, her biri için
  "Tercihe çevir" ve "Kapat" düğmeleri, uzlaştırıcının açıklaması ve önerileri. Her koşulun altında
  çözücünün bulduğu **en küçük gevşetme** ve **Uygula** düğmesi durur (ör. "Günlük sınır 3 yerine 4 saat
  olsun"): LLM'siz, saniyenin altında. Çelişki sonradan eklenen bir istekten çıktıysa, giderilince
  program çelişkiden önceki programa göre güncellenir. LLM'siz kipte kural tabanlı açıklama görünür;
  **LLM'e açıklat** uzlaştırıcı ajanı çalıştırır. Çözücü her öneriyi koşullara uygulayıp dener ve yanına sonucu yazar:
  - **✓ Çözüyor**: bu değişiklikle program kuruluyor. Yanındaki **Uygula** değişikliği koşullar
    tablosuna işler ve programı kurar; koşulun kaynağında "uzlaşmayla değişti" yazar.
  - **✗ Çözmüyor**: değişiklik geçerli ama zorunlu koşullar yine birlikte sağlanamıyor.
  - **Geçersiz öneri**: LLM'in yazdığı değişiklik okunamadı, bölüm verisine uymuyor ya da koşulu
    değiştirmiyor; nedeni altında yazar.
  - **? Karar verilemedi**: çözücü 10 sn'de karar veremedi.

  Tercihe çevirme önerisi çözse bile altında bir not çıkar: çelişkinin öbür koşulları yerinde
  kaldıkça bu koşul tercih olarak da sağlanamaz (programda "✗ sağlanmadı" görünür). Açıklama
  metninin doğruluğu ölçülmedi; önerilerin ölçümü: [UZLASMA_DENETIMI.md](UZLASMA_DENETIMI.md).
- **Program**, sınıflara, hocalara ya da dersliklere göre üç düzende:
  - **Pano**: bütün hafta tek bakışta. Kutunun üstüne gelince ayrıntısı, satır adına tıklayınca
    haftalık tablosu açılır.
  - **Haftalık tablo**: her sınıf, hoca ya da derslik için ayrı tablo; aynı dersin ardışık saatleri tek
    blok.
  - **Liste**: gün ve saat sırasıyla bütün dersler.
- **CSV indir**: Türkçe Excel'de çift tıklayınca açılan tablo. **Yazdır**: seçili görünümün haftalık
  tabloları; tarayıcının yazdırma penceresinden PDF olarak da kaydedilir.
- **JSON**: etkin koşulların JSON'u (panoya da kopyalanır). Bir dosyaya kaydedip komut satırında
  aynı koşullarla çözebilirsiniz: `python -m planlayici --kosullar dosya.json --kalite` (ikinci bölüm
  için `--veri veriler/ikinci_bolum.json` ekleyin).
- **Sayfayı indir**: ekrandaki koşulların ve programın `python -m planlayici.demo` çıktısıyla aynı
  biçimde tek sayfalık HTML'i. İnternetsiz açılır; sunumda yedek olarak kullanılabilir.

#### Program analizi

Kalite ölçütleri (derslik değişimi, parçalı gün, tek saatlik parça, sınıf boşluğu, en yoğun gün) ve dört
yoğunluk tablosu: sınıfların günlük yükü, haftanın yoğunluğu, hocaların günlük yükü, dersliklerin
doluluğu. Ölçütlerin anlamı: [PROGRAM_KALITESI.md](PROGRAM_KALITESI.md).

#### Ajan kaydı

Çalıştırmadaki her LLM çağrısı ve çözücü adımı, zaman çizelgesinde. Hangi istekten hangi koşulun çıktığı,
doğrulayıcının neye itiraz ettiği ve kaçıncı denemede düzeldiği buradan görülür. Bir çağrıya tıklayınca
**modele gönderilen istemin ve ham cevabın tamamı** açılır (sistem istemi ve JSON şeması katlanmış
durur). Tam metinler panel açık kaldığı sürece ve son 30 iş için saklanır; özet, geçmişten açılan
sonuçlarda da kalır.

#### Kıyas

Aynı isteklerin programını aynı model çözücüsüz, tek başına yazar. Yan yana: sonuç, yerleşen ders saati,
temel kural ihlali, sağlanan koşul, çağrı sayısı ve süre. Altında sadece LLM'in programı ve ihlal
listesi; ⚠ işaretli satırlarda aynı saate birden çok ders konmuştur. Ayarlardan baştan istenebilir ya
da sonuç çıktıktan sonra **Kıyası şimdi çalıştır** ile. Tek bir çalıştırmadır, ölçüm değildir; ölçüm
Deney sonuçları'nda.

### Bölüm verisi

Seçili bölümün dersleri (programdaki renkleriyle), hocaları ve haftalık yükleri, sınıfların doluluğu
ve derslikler. İstek yazarken hangi adların geçtiğine buradan bakılır.

### Deney sonuçları

`sonuclar/` klasöründeki ölçümler, üç görünümde:

- **Özet**: zincirin, sadece LLM'in ve altın koşulların verdiği programların kaçının geçerli olduğu ve
  iki bölümde modellerin yan yana sonuçları (ölçüt seçilebilir). Sayılar
  `python -m planlayici.degerlendirme.rapor --etiket faz3,faz4 --model-kiyasi` ile aynı hesaptan ve
  aynı yuvarlamayla gelir; varsayılan etiket raporun kullandığı `faz3,faz4`.
- **Örnek örnek**: yorumlama setlerinde her istek için hangi modelin kaç koşuda doğru yaptığı. Satır
  açılınca doğru cevap, modellerin yanlış cevapları ve hatanın türü görünür. Zorluğa göre ve "yalnızca
  yanlış yapılanlar" diye süzülür.
- **Senaryo senaryo**: S1–S8 ve ES1–ES6'da her yöntemin her koşudaki sonucu ve ihlalleri.

İki ayrıntılı görünümde de **Planla sekmesinde dene** isteği forma koyar. Geliştirme seti de seçilebilir;
istemler ona bakılarak düzeltildiği için oradaki oran başarı ölçüsü değildir. Test setindeki yanlışlara
bakıp istem değiştirmeyin.

### Nasıl çalışır

Zincirin adımları, koşul tipleri ve çelişki tespiti; sunumda izleyiciye göstermek için kısa anlatım.
Yanında **Ajanlara ne söyleniyor?**: dört ajanın seçili bölüm için gerçekten kullanılan sistem istemi ve
JSON şeması.

### Sistem

- **Kurulum denetimi**: `python -m planlayici.kontrol`'ün aynısı; bir şey çalışmıyorsa önce buraya
  bakın. Bilgisayarın klasör yollarını gösterdiği için ağdan bağlananlara kapalıdır.
- **Yerel modeller**: kurulu modeller, 8192 token bağlamla kapladıkları ekran kartı belleği, **Yükle** /
  **Boşalt**.
- **Başka bilgisayarda çalıştırmak**: kurulum yollarının özeti.

Üst bardaki ay/güneş düğmesi temayı değiştirir (sistemle aynı, açık, koyu).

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
- Hazır programa istek eklemek (25 Aralık 2026, öz-kontrol açık, beş istek): LLM istek başına 1,5–1,7 sn,
  çözücü 0,3–0,4 sn; çelişkide en küçük gevşetmeler 0,2 sn.
- En küçük gevşetmeyi uygulamak: 12 çelişkili senaryodaki 25 gevşetmenin 24'ünde 0,5–2,1 sn. Biri 10,6 sn:
  S4'te Matematik I'in 2 saatlik bloklara dönmesi. Orada kalite cezası 0'a inemiyor (en iyisi 2) ve çözücü
  daha iyisi olmadığını kanıtlamak için süre sınırına kadar arıyor. S4'ün öbür gevşetmesi (günlük sınır 4
  saat) 0,9 sn.
- S4 satırı öneri denetimi eklendikten sonra yeniden ölçüldü: uzlaştırıcı önerileri artık yapısal
  olarak da yazdığı için 2,1 sn'den 3,2 sn'ye çıktı; çözücünün önerileri denemesi 0,1 sn sürdü.
- Model bellekte değilken ilk istek modeli yükler: bu makinede ilk istek 7 sn sürdü; yavaş diskte
  yarım dakikayı bulabilir. Sunumdan önce LLM göstergesindeki **Modeli ısıt**'a basın.
- İki model birden bellekteyse adımlar 3–4 kat yavaşlar. Panel bunu göstergede sarıyla belirtir;
  **Diğer modelleri boşalt** seçili model dışındakileri bellekten çıkarır.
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

1. Hazırlık: `python -m planlayici.panel`, model gemma4:12b, LLM göstergesinden **Modeli ısıt**; üst
   barda "LLM hazır · gemma4:12b" görünmeli. Projeksiyonda açık tema daha okunaklıdır.
2. **İstek → program**: "Türkçe istekten programa" kartı. Akış şeridi canlı ilerler; koşullar tablosunda
   zorunlu/tercih ve ✓ görünür, bir koşulun üstüne gelince panoda ilgili dersler vurgulanır. **Ajan
   kaydı**'nda bir çağrıyı açın: modele giden istem ve ham cevap.
3. **Yeni istek**: "Program hazır, yeni istek geldi" kartı. Üç istekle kurulan programa dördüncüsü
   eklenir; 14 dersten birkaçı yer değiştirir, kutu hangilerinin nereye geçtiğini yazar. **Baştan kur**'a
   basıp farkı gösterin, sonra **Öncekini koru**. İsterseniz bir koşulu kapatarak devam edin.
4. **Çelişki**: "Birlikte sağlanamayan istekler" kartı (S4). "Çözüm yok", çelişen çift, çözücünün bulduğu
   en küçük gevşetmeler, uzlaştırıcının açıklaması ve çözücünün denediği öneriler (✓ / ✗ / geçersiz). ✓ bir
   öneride ya da "Günlük sınır 3 yerine 4 saat olsun" gevşetmesinde **Uygula**: koşul değişir ve program ~1
   sn'de çıkar (öbür gevşetme ~10 sn sürer, bkz. Ölçülen süreler). İsterseniz çelişen koşullardan birini
   **Tercihe çevir**: program yine çıkar ama tercih "✗ sağlanmadı" olur.
5. **Kıyas**: "Zincir ile sadece LLM yan yana" kartı (S7), sonra **Kıyas** görünümü. Zincirin programı
   geçerli; sadece LLM'in programında ihlaller ve çakışan satırlar.
6. **Deney sonuçları** sekmesi: 205/205 ve 0/141; modellerin yan yana sonuçları. Soru gelirse **Örnek
   örnek**'ten gerçek bir yanlış gösterin.

Bir şey ters giderse: önceki sonuçlar başlangıç ekranındaki **son çalıştırmalar**'dan tek tıkla açılır.
LLM çalışmazsa aynı akış **Altın koşullarla çöz** ile model olmadan yürür (uzlaştırıcının yerine kural
tabanlı açıklama). Ollama'sız bir bilgisayarda 2–5. adımlar kayıttaki gemma4:12b cevaplarıyla da yürür:
`--kayittan` (yukarıda). Üst barda "Kayıttan oynatma" yazar; izleyiciye söyleyin. Sayfa yedekleri için
**Sayfayı indir** ya da `python -m planlayici.demo`.

## Güvenlik ve gizlilik

- Panel varsayılan olarak yalnızca `127.0.0.1` adresinde dinler; başka bilgisayardan açılamaz. Başka
  bir adla gelen istekler de reddedilir (tarayıcı üzerinden yerel sunuculara yapılan DNS rebinding
  saldırısına karşı).
- İnternete bağlanmaz. LLM çağrıları yalnızca `.env`'deki LLM sunucusuna (varsayılan yerel Ollama)
  gider. Veriler kurgusaldır.
- `--host 0.0.0.0` ağdaki başka cihazlara açar; panelde kimlik doğrulama olmadığı için yalnızca
  güvendiğiniz ağda kullanın ([KURULUM.md](KURULUM.md), "Aynı ağdaki başka bilgisayardan açmak").
- Son çalıştırmalar, tema ve ayarlar yalnızca o tarayıcıda saklanır; liste **Listeyi temizle** ile silinir.
  Panel hiçbir çalıştırmayı dosyaya yazmaz; yalnızca `--kaydet` kipinde kayıt dosyasına ekler.

## Sorun giderme

| Belirti | Neden ve çözüm |
|---|---|
| Tarayıcı açılmadı | Komut penceresindeki adresi (`http://127.0.0.1:8765`) tarayıcıya yapıştırın |
| "portlarının hepsi dolu" | Başka bir panel açık olabilir; o pencereyi kapatın ya da `--port 9000` |
| Üst barda "LLM kapalı" | Ollama açık mı (`ollama list`)? Sonra göstergeye tıklayıp **Yenile**. LLM'siz kipler yine çalışır; Ollama'sız demo için `--kayittan` |
| Üst barda "bağlam penceresi kısa" | Ollama 8192'den kısa bağlamla çalışıyor. Windows: `setx OLLAMA_CONTEXT_LENGTH 8192`, Ollama'yı kapatıp açın, **Yenile** ([YEREL_LLM.md](YEREL_LLM.md)) |
| "Bu istek kayıtta yok" | Kayıttan oynatma açık; istek kayıtta değil. Kayıtlı senaryolardan ya da örnek isteklerden birini seçin, ya da canlı modele dönün: `.\kurulum.cmd --canli` |
| "Başka bir LLM işi sürüyor" | Aynı anda tek LLM işi çalışır (yerel model ikinciyi sırayla yapar); bitmesini bekleyin ya da **Durdur** |
| "istem ve cevapları artık sunucuda değil" | Panel yeniden başlatılmış ya da arada çok iş çalışmış; aynı isteği yeniden çalıştırın |
| Adımlar çok yavaş | Gösterge sarıysa birden çok model bellekte: tıklayıp **Diğer modelleri boşalt**. **Sistem** sekmesinde "GPU %100" yazmıyorsa model karta sığmıyor; daha küçük model seçin. `.env`'de `LLM_DUSUNME=none` olmalı |
| Deney sonuçları boş | `sonuclar/` boş: zip'i açın (EKIP_REHBERI.md, bölüm 4), sonra **Yenile** |
| Sayfa eski görünüyor | Panel kodu güncellendiyse komut penceresinde Ctrl+C ile kapatıp yeniden başlatın, tarayıcıda F5 |
| Komut penceresinde `[panel] ...` hatası | Beklenmeyen bir hata; mesajı ve ne yaptığınızı ekiple paylaşın |

## Kod

| Dosya | İçerik |
|---|---|
| `planlayici/panel/__main__.py` | Komut: portu açar, tarayıcıyı başlatır |
| `planlayici/panel/sunucu.py` | HTTP sunucusu (standart kütüphane), uç noktalar |
| `planlayici/panel/islemler.py` | HTTP'den bağımsız işlemler: çözüm, koşul doğrulama, LLM işleri, altın kıyası, sonuç özeti |
| `planlayici/panel/izleme.py` | LLM istemcisini saran izleyici: her çağrının ajanı, metni, süresi; durdurma |
| `planlayici/panel/deneyler.py` | Deney sonuçlarının örnek ve senaryo dökümü |
| `planlayici/panel/arayuz/` | Kütüphanesiz arayüz: `index.html`, `panel.css` ve altı betik: `panel.js` (form, işler, koşullar), `akis.js` (şerit, ajan kaydı), `program.js` (program, analiz, kıyas), `baslangic.js` (kartlar, geçmiş), `deney.js`, `sistem.js` |
| `planlayici/llm/kayit.py` | Kayıttan oynatma ve kaydetme; demo akışlarının listesi (`python -m planlayici.llm.kayit`) |
| `tests/test_panel.py` | İşlemler, arka plan işleri, deney dökümü ve sunucu testleri (LLM yerine mock) |
| `tests/test_panel_izleme.py` | Çağrı kaydı, durdurma, kayıttaki hız, altın kıyası, kayıttan istek ekleme; arayüz dosyalarının tutarlılığı |
| `tests/test_kayit.py` | Kaydetme / oynatma ve repodaki kaydın bütün demo akışlarını eksiksiz oynadığı |

Panel zinciri yeniden yazmaz: `planlayici.boru_hatti`, çözücü, ajanlar, `planlayici.demo` ve
`planlayici.degerlendirme.rapor` neyse onu çağırır. Bu yüzden paneldeki sonuçlar komut satırındakilerle
aynıdır. Zincire yalnızca isteğe bağlı bir ilerleme bildirimi eklendi (`isteklerden_kosullar(...,
ilerleme=...)`); varsayılan davranış değişmedi. Ajan kaydı da zincire dokunmaz: izleyici, LLM
istemcisinin dışına sarılır, soruyu ve cevabı değiştirmeden not eder.

Uç noktalar (`sunucu.py`'nin başında da yazılı):

| Uç nokta | İş |
|---|---|
| `GET /api/durum`, `GET /api/llm` | LLM sunucusu, modeller, bellekteki modeller (GPU payı, bağlam), kayıttan oynatma; bölümler, örnek istekler, süren iş |
| `GET /api/bolum/<no>`, `GET /api/senaryolar` | Bölüm verisi; S1–S8, ES1–ES6 |
| `GET /api/sonuclar?etiket=faz3,faz4` | Deney sonuçlarının özeti |
| `GET /api/deney?set=yorumlama&etiket=faz3,faz4` | Bir setin örnek ya da senaryo dökümü (`yorumlama`, `yorumlama2`, `gelistirme`, `senaryo`, `senaryo2`) |
| `GET /api/istemler/<no>` | Ajanların o bölüm için kurulan istemleri ve şemaları |
| `GET /api/kontrol` | Kurulum denetimi; yalnızca panelin çalıştığı bilgisayardan |
| `POST /api/coz`, `POST /api/kosul` | LLM'siz çözüm (`onceki` verilirse o program korunur, `koru: false` ile yalnızca kıyaslanır); tek koşulun doğrulanması |
| `POST /api/gevset` | Çelişen koşulların en küçük gevşetmeleri (LLM'siz) |
| `POST /api/planla`, `/api/ekle`, `/api/uzlas`, `/api/kiyas`, `/api/llm/isit` | LLM işleri: arka planda çalışır, `GET /api/is/<id>` ile izlenir |
| `GET /api/is/<id>/cagri/<no>`, `POST /api/is/<id>/durdur` | Bir LLM çağrısının tam metni; işi durdurma |
| `POST /api/llm/bosalt` | Modeli Ollama'nın belleğinden çıkarır |
| `POST /api/sayfa` | O anki durumu tek sayfalık HTML olarak verir |
