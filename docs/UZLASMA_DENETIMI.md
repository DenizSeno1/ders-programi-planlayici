# Uzlaşma önerilerinin çözücüyle denetimi

Bu belge ölçümün ayarlarını ve ölçütlerini **test koşusundan önce** sabitler (önceden kayıt).
Sonuçlar ölçümden sonra en alta eklenir; yukarıdaki bölümler sonuçlara bakılarak değiştirilmez.

(25 Aralık 2026 notu: panel artık LLM'in önerilerinin yanında çözücünün kendi bulduğu en küçük gevşetmeyi
de gösteriyor. Bu ölçümden sonra eklendi, buradaki sayıları etkilemiyor: [YENIDEN_PLANLAMA.md](YENIDEN_PLANLAMA.md).)

## Soru

Çözülemez isteklerde uzlaştırıcının (LLM) önerdiği değişiklikler çelişkiyi gerçekten gideriyor mu?
Özellikle: koşulu silmeden ya da tercihe çevirmeden, **değiştirerek** çözen bir öneri ne sıklıkla var?

Ana deney uzlaştırıcıyı ölçmedi: açıklama ve öneriler yalnızca metindi, doğruluğu ölçülmemişti
(RAPOR_TASLAGI §6). Artık her öneri tek bir koşul değişikliği olarak da yazılıyor ve çözücü onu
deniyor; böylece önerinin işe yarayıp yaramadığı ölçülebilir.

## Nasıl çalışır

1. Çözücü çözüm bulamazsa en küçük çelişen kümeyi verir (silme yöntemi).
2. Uzlaştırıcı açıklamayı ve 2-3 öneri yazar. Her öneri, çelişen kümedeki bir koşulda tek bir
   değişikliktir: `degistir` (koşulu gevşet, yeni hali JSON olarak), `tercihe_cevir` ya da `kapat`.
3. Okuma kuralları (`degisiklik_oku`): numara çelişen kümede olmalı; yeni koşul şemaya ve bölüm
   verisine uymalı; tipi, hedefi ve zorunluluğu eskisiyle aynı olmalı; eskisinden farklı olmalı.
   Uymayan öneri `gecersiz` sayılır ve LLM'in yazdığı hali kayda geçer.
4. Denetim (`onerileri_denetle`): değişiklik koşul listesine uygulanır, çözücü **temel kurallar
   ve zorunlu koşullar** birlikte sağlanabiliyor mu diye bakar. Tercihler bu soruyu etkilemez
   (tercih programı imkânsız kılmaz). Sağlanıyorsa `cozuyor`, sağlanmıyorsa `cozmuyor`, süre
   sınırında karar çıkmazsa `belirsiz`.

**Tercihe çevirme neden ayrı sayılır?** Önerilen koşul çelişen kümenin üyesidir. Kümenin öbür
koşulları zorunlu kaldıkça o koşul hiçbir programda sağlanamaz: tercihe çevirmek kapatmakla aynı
programları verir. Kümede tek çelişki varken ikisi de tanım gereği çözer. Bu yüzden "en az bir
öneri çözüyor" oranı neredeyse kesin 1 çıkar ve asıl ölçüt olamaz. Kullanıcının isteğini kısmen
koruyan tek eylem `degistir`dir; ana ölçüt ona bakar. Panel de tercihe çevirme önerisinin altında
bunu yazar ("bu koşul tercih olarak da sağlanamaz").

## Sabit ayarlar

| Ayar | Değer |
|---|---|
| Modeller | gemma4:12b, qwen3.5:9b, qwen3.5:4b, qwen3.5:2b (Ollama 0.40.21) |
| Sıcaklık | 0 |
| JSON modu | `sema` (yapısal cevap şeması) |
| Düşünme | kapalı (`LLM_DUSUNME=none`), ana deneydeki gibi |
| İstem | `uzlastirici_sistem_istemi(yapisal=True)`, `istem_surumu` `ad8c28f51d` |
| Çelişen küme | altın koşullarla, çözücü 30 sn |
| Denetim | öneri başına bir uygunluk araması, 10 sn sınır, tek iş parçacığı, tohum 0 |
| Kaynak metin | koşulun kaynak metni senaryonun istek cümlesidir (zincirde de böyle) |

Altın koşullar kullanılır: yorumlama hatası ölçüme karışmasın diye LLM'in çıkardığı koşullar
kullanılmaz. Gerçek zincirde uzlaştırıcı LLM'in çıkardığı koşulları görür.

## Setler

- **Geliştirme** (`deneyler/uzlasma_gelistirme.json`, UG1–UG5): bu ölçüm için yazıldı. İstem
  yalnızca bunlara bakılarak ayarlandı (aşağıda).
- **Test**: ana deneyin çözülemez senaryoları, S1–S4 (ilk bölüm) ve ES1–ES3 (ikinci bölüm),
  7 senaryo. İstem ayarlanırken bunlarda LLM çalıştırılmadı. Çözücü düzeltmesi (aşağıda) denenirken
  bu senaryoların altın koşulları da kullanıldı; LLM çıktısına bakılmadı.
- Her model test setinde **3 kez** koşulur (`--set test --tekrar 3 --etiket uzlasma-v1`).

## Ölçütler (önceden belirlendi)

Bir **koşu** = bir senaryo × bir tekrar. Yedeğe düşen koşu (LLM cevabı kullanılamadı, kural tabanlı
açıklama gösterildi) çözmemiş sayılır.

**Ana ölçüt: değiştirerek çözen koşu oranı** (`en_az_bir_cozen_degistir_orani`): en az bir `degistir`
önerisinin `cozuyor` çıktığı koşular / bütün koşular. Model başına verilir.

Belirsizlik: oranın yanında Wilson %95 aralığı verilir; **n = senaryo sayısı (7)**, koşu sayısı
(21) değil. Sıcaklık 0'da tekrarlar birbirinden bağımsız değildir, aralığı daraltmamalı.

Yan ölçütler (yalnızca betimleyici):

- `cozen_orani`: çözen öneri / bütün öneriler (geçersizler paydada)
- `gecerli_yapi_orani`: çözücüye verilebilen öneri / bütün öneriler
- `en_az_bir_cozen_orani`: herhangi bir önerisi çözen koşu oranı (yukarıdaki nedenle ≈ 1 beklenir)
- Eylem dağılımı ve eylem başına çözen öneri; yedeğe düşen koşu sayısı; LLM süresi
- Senaryo bazında: her senaryoda kaç tekrarda değiştirerek çözen öneri çıktı

Model kıyası için önceden bir hipotez testi yazılmadı: 7 senaryoyla güç çok düşük. Kıyas
yapılırsa senaryo bazında çoğunluk sonucu (3 tekrarın en az 2'si) üzerinde kesin McNemar testi
kullanılır ve keşif amaçlı diye işaretlenir.

## Kurallar

1. İstem (`ad8c28f51d`), kod ve ayarlar test koşusundan önce donduruldu; test sonuçlarına bakılarak
   değişmez.
2. Test seti bir kez koşulur (4 model × 3 tekrar). Bütün koşular raporlanır, hiçbiri atılmaz.
3. Altyapı hatası çıkarsa (çökme, bağlantı kopması) düzeltilir, test koşusunun tamamı baştan
   koşulur ve hata raporlanır.
4. Ölçülmeyenler: açıklama metninin doğruluğu; önerinin metniyle yapısal değişikliğinin uyumu;
   çözen önerinin kullanıcı için kabul edilebilir olup olmadığı (ör. günlük sınırı 8 saate çıkarmak
   da çözer). "Çözüyor" yalnızca "bu değişiklikle program kuruluyor" demektir.

## Geliştirme süreci (yalnız geliştirme seti, gemma4:12b)

| Sürüm | İstem | Öneri | Çözen | Geçersiz | Belirsiz | Değiştirerek çözen koşu |
|---|---|---|---|---|---|---|
| v1 | `4aec7c9671` | 14 | 11 | 2 | 1 | 4/5 |
| v2 | `d2bec30d19` | 14 | 13 | 1 | 0 | 4/5 |
| v3, koşu 1 | `ad8c28f51d` | 13 | 10 | 2 | 0 | 3/5 |
| v3, koşu 2–4 (birebir aynı) | `ad8c28f51d` | 13 | 11 | 0 | 0 | 4/5 |

- **v1 → v2.** UG3'te tercihe çevirme önerisi `belirsiz` çıktı: tercih eklenen modelde tek iş
  parçacıklı arama, sağlanamayacak tercihi sağlamaya uğraşırken 10 sn'yi doldurdu. Denetim,
  tercihleri yok sayan uygunluk aramasına çevrildi (yukarıdaki 4. adım). Aynı takılma panelde
  "Tercihe çevir" düğmesinde de vardı (S1'in ikinci koşulunda 30 sn zaman aşımı); çözücüye
  `zorunlu_ipucu` eklendi (aşağıda). İki geçersiz öneri istemle ele alındı: UG4'te liste alanı
  boşaltılmıştı, UG5'te başka tipte koşul yazılmıştı → "yeni koşul eskisinin kopyasıdır, yalnızca
  gevşetilen alan değişir; liste boş olamaz, son değeri çıkarmak kapatmaktır". Ayrıca `degistir`
  ile koşulu tercihe çevirmek geçersiz sayıldı (tercihe çevirmenin kendi eylemi var; yoksa ana
  ölçüt şişerdi).
- **v2 → v3.** UG2'de hiç `degistir` önerisi yoktu ve bir tercihe çevirme önerisinin metni "dersi
  Cuma dışına kaydırın" diyordu (metin yapılan değişikliği anlatmıyordu). İstem: "mümkünse en az
  bir öneri degistir olsun; metin yalnızca yapılan değişikliği anlatır".
- **v3** dört kez koşuldu. İlk koşu ötekilerden ayrıldı (UG5'teki iki `degistir` önerisi geçersiz);
  sonraki üçü birebir aynı. Sıcaklık 0'da bile koşudan koşuya oynama var; test bu yüzden 3 tekrarla
  koşulur. Kalan hata UG2'de: iki `degistir` önerisi ("dersi 09:00 yerine 10:00'da başlatın")
  kulağa makul geliyor ama çelişkiyi gidermiyor. Denetimin yakaladığı tam olarak bu tür öneri.
  İstem burada donduruldu.

## Çözücü düzeltmesi: `zorunlu_ipucu`

Çelişen kümenin bir üyesi tercihe çevrilince (panelde "Tercihe çevir" ya da tercihe çevirme
önerisinde "Uygula") çözücü bazı senaryolarda 30 sn'yi doldurup program döndüremiyordu: altın
koşullarla 28 durumdan 3'ünde zaman aşımı (UG1, UG3, S1), 2'sinde 11-15 sn. `coz(...,
zorunlu_ipucu=True)` iki ön adım ekler: (1) yalnız zorunlularla bulunan program tercihli aramaya
ipucu olarak verilir; (2) zorunlularla birlikte tek başına bile sağlanamayan tercih baştan
"sağlanmadı" diye sabitlenir (en iyi tercih cezası değişmez). Aynı 28 durumun hepsi çözüldü, en
uzunu 9 sn (kalite aşamasıyla). Panel ve demo bunu kullanır; deneyler varsayılanla (`False`) eski
sonuçlarını aynen üretir.

## Sonuçlar

8 Aralık 2026, commit `56df62b` (çalışma ağacı temiz), istem `ad8c28f51d`, 4 model × 3 tekrar × 7
senaryo = 84 koşu. Hiçbir koşu atılmadı; çözücü hiçbir öneride süre sınırına takılmadı (`belirsiz` 0).
Tablo: `python -m planlayici.degerlendirme.rapor --uzlasma --etiket uzlasma-v1`.

| Ölçüt | qwen3.5:2b | qwen3.5:4b | qwen3.5:9b | gemma4:12b |
|---|---|---|---|---|
| **Değiştirerek çözen koşu** [Wilson %95, n = 7] | 0.14 [0.03–0.51] | 0.67 [0.32–0.89] | 0.81 [0.44–0.96] | 0.71 [0.36–0.92] |
| Herhangi bir önerisi çözen koşu | 0.76 [0.40–0.94] | 0.81 [0.44–0.96] | 0.95 [0.59–1.00] | 1.00 [0.65–1.00] |
| Çözen öneri / öneri | 31/39 (0.79) | 48/62 (0.77) | 57/60 (0.95) | 50/57 (0.88) |
| Geçerli yapı / öneri | 34/39 (0.87) | 57/62 (0.92) | 57/60 (0.95) | 53/57 (0.93) |
| Değiştirme önerisi: çözen / önerilen | 3/11 | 16/30 | 19/22 | 17/24 |
| Tercihe çevirme: çözen / önerilen | 13/13 | 22/22 | 20/20 | 33/33 |
| Kapatma: çözen / önerilen | 15/15 | 10/10 | 18/18 | – |
| Yedeğe düşen koşu (cevap uzunluk sınırında kesildi) | 5 | 0 | 1 | 0 |
| LLM süresi (sn / koşu) | 8.5 | 3.4 | 7.9 | 2.9 |

Senaryo bazında, değiştirerek çözen tekrar / 3:

| Senaryo | qwen3.5:2b | qwen3.5:4b | qwen3.5:9b | gemma4:12b |
|---|---|---|---|---|
| S1 | 0 | 3 | 3 | 3 |
| S2 | 0 | 0 | 3 | 0 |
| S3 | 0 | 0 | 0 | 3 |
| S4 | 0 | 3 | 3 | 3 |
| ES1 | 0 | 2 | 2 | 3 |
| ES2 | 0 | 3 | 3 | 0 |
| ES3 | 3 | 3 | 3 | 3 |

Bulgular:

1. **Ana ölçüt.** qwen3.5:9b, gemma4:12b ve qwen3.5:4b'de koşuların üçte ikisinden fazlasında koşulu
   değiştirerek çözen bir öneri var (0.67–0.81); qwen3.5:2b'de 0.14. Aralıklar çok geniş: 7 senaryoyla
   ilk üç model ayırt edilemiyor. Model çiftleri için kesin McNemar (keşif amaçlı, senaryo bazında
   çoğunluk) hiçbir çiftte 0.05'in altına inmedi; en küçüğü 2b ile 9b arasında (p = 0.062).
2. **Denetim, makul görünen yanlış önerileri yakaladı.** Değiştirme önerilerinden 3'ü (gemma4:12b),
   9'u (qwen3.5:4b) ve 3'ü (qwen3.5:2b) geçerli bir koşuldu ama çelişkiyi gidermiyordu. Örnek:
   gemma4:12b S2'de üç tekrarda da 3. sınıfın gelebildiği günleri artırmayı önerdi ("3. sınıfın okula
   gelebildiği günlere Perşembe günü de eklensin"); S2'deki çelişki bununla kalkmıyor. Denetimden önce
   öneriler yalnızca metindi ve bu tür öneri de öbürleri gibi gösteriliyordu; artık ✗ rozeti ve
   nedeniyle çıkıyor.
3. **Tercihe çevirme ve kapatma her zaman çözdü** (131/131), önceden yazıldığı gibi. "Herhangi bir
   önerisi çözen koşu" yalnızca iki durumda 1'in altına düştü: cevap kesilip yedeğe düşüldü
   (qwen3.5:2b 5, qwen3.5:9b 1 koşu) ya da bütün öneriler çözmeyen veya geçersiz `degistir` idi
   (qwen3.5:4b, S2'de 3 ve ES1'de 1 koşu). Bu ölçüt, modelin çelişkiyi anlamasından çok tercihe
   çevirme ya da kapatma önerip önermediğini gösteriyor.
4. **Geçersiz önerilerin çoğu "değişiklik yok".** Metin bir değişiklik anlatıyor ama yazılan yeni
   koşul eskisinin aynısı: qwen modellerinde 13 geçersiz önerinin 11'i, gemma4:12b'de 4'ün 1'i (ör.
   S2'de "...derslerinin aynı gün olabileceği şekilde kuralı gevşetilsin"). gemma4:12b'nin öteki 3'ü
   bölüm verisine uymuyordu (S4'te haftada 4 saatlik derse 3 saatlik blok); qwen3.5:2b'nin 2'si
   koşulun hedefini değiştirdi. Metinle yapısal değişikliğin uyumu ölçüt değildi; bu gözlem sonradan.
5. **Yapısal cevap uzun.** qwen3.5:2b'nin 21 cevabından 5'i (S4'te 3, ES1'de 2), qwen3.5:9b'nin 1'i
   (ES1) uzunluk sınırında kesildi; uzlaştırıcı kural tabanlı yedeğe düştü (öneri yok; kural gereği
   ana ölçütte çözmemiş sayıldı).
6. **Geliştirme setiyle tutarlı.** gemma4:12b donmuş istemle geliştirme setinde dört koşuda 3/5 ve
   4/5 vermişti; testte 0.71.

Sınırlılık: "çözüyor" yalnızca program kurulduğunu söyler. Önerinin kullanıcı için kabul edilebilir
olup olmadığı ve açıklama metninin doğruluğu ölçülmedi. 7 senaryo az: aralıklar geniş, modellerin
sırası (2b dışında) bu ölçümle söylenemez.
