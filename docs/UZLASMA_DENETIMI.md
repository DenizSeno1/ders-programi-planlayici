# Uzlaşma önerilerinin çözücüyle denetimi

Bu belge ölçümün ayarlarını ve ölçütlerini **test koşusundan önce** sabitler (önceden kayıt).
Sonuçlar ölçümden sonra en alta eklenir; yukarıdaki bölümler sonuçlara bakılarak değiştirilmez.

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

Test koşusundan sonra eklenecek.
