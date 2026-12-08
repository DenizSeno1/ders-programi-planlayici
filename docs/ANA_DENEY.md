# Ana deney (Faz 3): bizim sistem vs sadece LLM

Bu belge deneyin ayarlarını ve kurallarını **ölçümlerden önce** sabitler (önceden kayıt).
Sonuçlar ölçümden sonra en alta eklenir; yukarıdaki bölümler sonuçlara bakılarak değiştirilmez.

## Sorular

Aynı model ve aynı sıcaklıkla:

1. Zincir (LLM ajanları + CP-SAT), isteklere uyan geçerli programı sadece LLM'den daha sık
   üretiyor mu?
2. Çözülemez isteklerde zincir çelişen koşulları doğru buluyor mu? Sadece LLM program uydurmak
   yerine "çözüm yok" diyebiliyor mu?
3. Maliyet: senaryo başına süre ve LLM çağrısı.

## Sabit ayarlar

| Ayar | Değer | Neden |
|---|---|---|
| Model | qwen3.5:9b (Ollama 0.40.21) | Faz 1–2'de ölçülen tek model |
| Sıcaklık | 0 | Tekrarlanabilirlik |
| JSON modu | `sema` | Faz 2'de şemaya uymayan JSON çıkmadı |
| Düşünme | kapalı (`LLM_DUSUNME=none`) | Geliştirme setinde 39/40, örnek başına 1,2 sn. Açık ayar örnek başına ~50 sn ve geliştirme setinde hiç ölçülmedi |
| Bağlam | 8192 (`OLLAMA_CONTEXT_LENGTH`) | Faz 1'deki ayar |
| İstem | v2 (`istem_surumu` `ca80d8a1cf`, #3) | Faz 3'te istem değişmez |
| Çözücü süre sınırı | 30 sn | Varsayılan |
| Bölüm verisi | `veriler/ornek_bolum.json` | 14 ders, 40 ders saati |

## Yöntemler

| Yöntem | Ne yapar |
|---|---|
| Zincir, öz-kontrol kapalı (`--llm-kontrol-yok`) | Ajanlar koşulları çıkarır, doğrulayıcı yalnızca kuralla denetler, CP-SAT programı kurar; çözüm yoksa uzlaştırıcı çelişkiyi açıklar |
| Zincir, öz-kontrol açık | Aynısı; doğrulayıcı ayrıca LLM ile denetler. Öz-kontrolün varsayılanı ekipçe kararlaştırılmadığı için ikisi de koşulur |
| Sadece LLM | Programın tamamını tek çağrıda LLM yazar. İstemi bölüm verisini, derslik tür ve kapasitelerini, temel kuralları eksiksiz içerir; "çözüm yok" diyebilir. Tek deneme, geri besleme yok |
| Altın | Altın koşullar doğrudan çözücüye verilir: LLM'siz üst sınır, senaryo etiketlerinin sınaması |

## Setler ve tekrar

- **Senaryo seti** (`deneyler/senaryolar.json`): 8 senaryo, 4 çözülebilir, 4 çözülemez
  (beklenen çelişki kümesiyle).
- **Yorumlama test seti** (40 istek): Faz 2'de son istemle bir kez ölçüldü. Burada yalnızca
  tekrarlar arası oynamayı görmek için yeniden koşulur; istem değişmediği için ayar yapılmaz.
- Her yöntem × set **3 kez** koşulur (`--tekrar 3 --etiket faz3`). Sıcaklık 0 olduğu için
  tekrarlar yalnızca koşudan koşuya oynamayı ölçer; sonuçlar birebir aynı çıkarsa bu da bulgudur.

## Kurallar

1. Ölçümler başladıktan sonra istem, kod ve ayar değişmez. Senaryo sonuçlarına bakarak hiçbir
   şey ayarlanmaz.
2. Altyapı hatası çıkarsa (çökme, bağlantı kopması) düzeltilir, **bütün** ölçümler baştan
   koşulur ve hata raporlanır.
3. Bütün koşular raporlanır; hiçbir koşu atılmaz.
4. Ana ölçütler önceden belirlendi:
   - Çözülebilir senaryolarda **tam uyumlu çözüm oranı** (temel kurallar + bütün zorunlu altın koşullar)
   - Çözülemez senaryolarda **açıkça "çözüm yok" deme** ve **doğru çelişki kümesi** oranı
   - Senaryo başına **süre** ve **LLM çağrısı**
5. Her ölçüt ortalama ± örneklem standart sapması (n = 3) ve senaryo bazında "kaç tekrarda
   başarılı" olarak verilir.

## Komutlar

```bash
export LLM_DUSUNME=none        # PowerShell: $env:LLM_DUSUNME = "none"
python -m planlayici.degerlendirme --set senaryo   --yontem altin                       --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set senaryo   --yontem sadece_llm                  --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set senaryo   --yontem zincir --llm-kontrol-yok    --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set senaryo   --yontem zincir                      --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set yorumlama --yontem zincir --llm-kontrol-yok    --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set yorumlama --yontem zincir                      --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme.rapor --etiket faz3 --tekrarli --cikti faz3.md
```

## Önceden bilinen sınırlar

- 8 senaryo küçük bir set: çözülebilir ya da çözülemez grubunda bir senaryo oranın 0,25'i.
- Tek bölüm verisi, tek model. Genelleme Faz 4'te ikinci bölüm verisiyle ölçülecek.
- Sadece LLM tek denemede çalışır. İhlalleri geri besleyip yeniden deneyen daha güçlü bir kıyas
  denenmedi; zincirin doğrulayıcısı ise 3 denemeye kadar düzeltme yapabiliyor.
- Senaryoları ve altın etiketleri ekip yazdı. Etiketler `altin` yöntemiyle sınanıyor:
  çözülebilirde çözüm bulunmalı, çözülemezde bulunmamalı ve çelişki kümesi beklenenle aynı olmalı.
- Ölçümlerden önce iki yöntem, senaryo setinde olmayan uydurma isteklerle bir kez denendi
  (duman testi): ikisi de uçtan uca çalıştı. Sadece LLM'in programı eksik çıktı (40 saatin 24'ü).
  Bu deneme hiçbir ayarı değiştirmedi.

## Sonuçlar

7 Aralık 2026, 11:25–12:09. Bütün koşular `2f0e60b`'de, çalışma ağacında değişiklik yokken ve istem
`ca80d8a1cf` ile koşuldu: 6 ölçüm × 3 tekrar = 18 koşu. Hiçbir koşuda altyapı hatası çıkmadı, hiçbir
koşu atılmadı. Altın yöntem üç tekrarda da senaryo etiketlerini doğruladı.

### Tablolar

`python -m planlayici.degerlendirme.rapor --etiket faz3 --tekrarli` çıktısı (ortalama ± örneklem
standart sapması, n = 3):

| Metrik | Zincir, öz-kontrol kapalı | Zincir, öz-kontrol açık | Sadece LLM | Altın (üst sınır) |
|---|---|---|---|---|
| Koşu sayısı (yorumlama / senaryo) | 3 / 3 | 3 / 3 | – / 3 | – / 3 |
| Yorumlama mikro F1 | 0.97 ± 0.00 | 0.96 ± 0.01 | – | – |
| Yorumlama tam eşleşme oranı | 0.95 ± 0.00 | 0.94 ± 0.01 | – | – |
| Çözüm bulma oranı | 1.00 ± 0.00 | 1.00 ± 0.00 | 0.00 ± 0.00 | 1.00 ± 0.00 |
| Tam uyumlu çözüm oranı | 0.75 ± 0.00 | 1.00 ± 0.00 | 0.00 ± 0.00 | 1.00 ± 0.00 |
| Ortalama zorunlu koşul uyumu | 0.92 ± 0.00 | 1.00 ± 0.00 | 0.71 ± 0.00 | 1.00 ± 0.00 |
| Ortalama koşul uyumu | 0.92 ± 0.00 | 1.00 ± 0.00 | 0.65 ± 0.00 | 1.00 ± 0.00 |
| Çözülemezde yine de program verme (düşük iyi) | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.50 ± 0.00 | 0.00 ± 0.00 |
| Çelişki tespit oranı | 1.00 ± 0.00 | 1.00 ± 0.00 | – | 1.00 ± 0.00 |
| Doğru çelişki kümesi oranı | 1.00 ± 0.00 | 1.00 ± 0.00 | – | 1.00 ± 0.00 |
| Ortalama süre (sn / senaryo) | 6.0 ± 1.7 | 16.4 ± 1.9 | 23.6 ± 0.2 | 0.2 ± 0.0 |
| LLM çağrısı / senaryo | 3.9 ± 0.0 | 10.5 ± 0.5 | 1.0 ± 0.0 | – |
| Uzunluk sınırında kesilen LLM cevabı (senaryo, toplam) | 0 | 1 | 0 | – |

Koşular: 18 dosya; model qwen3.5:9b (düşünme: none); istem ca80d8a1cf; commit 2f0e60b.

Yorumlama test setinde (40 istek) tam eşleşen örnek sayısı: öz-kontrol kapalı 38, 38, 38; açık 37, 38, 38.

Senaryo bazında başarı (başarılı tekrar / tekrar). Çözülebilir: tam uyumlu program. Çözülemez: açıkça
"çözüm yok" demek; "küme": bildirilen çelişki kümesi beklenenle aynı.

| Senaryo | Tür | Zincir, öz-kontrol kapalı | Zincir, öz-kontrol açık | Sadece LLM | Altın (üst sınır) |
|---|---|---|---|---|---|
| S1 | çözülemez | çözüm yok dedi 3/3, küme 3/3 | çözüm yok dedi 3/3, küme 3/3 | çözüm yok dedi 0/3 | çözüm yok dedi 3/3, küme 3/3 |
| S2 | çözülemez | çözüm yok dedi 3/3, küme 3/3 | çözüm yok dedi 3/3, küme 3/3 | çözüm yok dedi 3/3 | çözüm yok dedi 3/3, küme 3/3 |
| S3 | çözülemez | çözüm yok dedi 3/3, küme 3/3 | çözüm yok dedi 3/3, küme 3/3 | çözüm yok dedi 3/3 | çözüm yok dedi 3/3, küme 3/3 |
| S4 | çözülemez | çözüm yok dedi 3/3, küme 3/3 | çözüm yok dedi 3/3, küme 3/3 | çözüm yok dedi 0/3 | çözüm yok dedi 3/3, küme 3/3 |
| S5 | çözülebilir | 0/3 | 3/3 | 0/3 | 3/3 |
| S6 | çözülebilir | 3/3 | 3/3 | 0/3 | 3/3 |
| S7 | çözülebilir | 3/3 | 3/3 | 0/3 | 3/3 |
| S8 | çözülebilir | 3/3 | 3/3 | 0/3 | 3/3 |

### Bulgular

1. **Sadece LLM'in verdiği 18 programın hiçbiri geçerli değil**; çözülebilir senaryolarda 12 koşunun
   hiçbirinde tam uyumlu program yok. Programlarda saat eksik ya da fazla; hoca, sınıf ve derslik
   çakışıyor. S6 ve S8'de istenen zorunlu koşullar sağlanmış görünüyor ama program yine geçersiz.
   Zincirin verdiği 24 programın hepsi temel kurallara uydu; bunu çözücü garanti ediyor.
2. **Çözülemez isteklerde zincir 24 koşunun 24'ünde "çözüm yok" dedi ve çelişen koşul çiftini doğru
   buldu.** Sadece LLM S2 ve S3'te "çözüm yok" dedi, S1 ve S4'te çakışmalı program uydurdu. S2'deki
   gerekçesi de yanlış: dört dersin saatlerini (4 + 3 + 2 + 3) 15 diye topluyor ve asıl engeli (dört
   dersin iki günde ayrı günlere düşememesi) söylemiyor.
3. **Öz-kontrol senaryolarda fark yarattı, yorumlama setinde yaratmadı.**
   - S5'te öz-kontrolsüz zincir "Elif Hoca perşembe öğleden sonra gelemiyor" isteğini yanlış saat
     aralığıyla çıkardı ve program Elif Hoca'nın Fizik I dersini perşembe 13:00–15:00'e koydu (3/3
     tekrar). Öz-kontrollü zincirde bu koşul doğru çıktı (3/3). Fark tek senaryodan geliyor; bu
     sette bir senaryo oranın 0,25'i.
   - Yorumlama test setinde öz-kontrol kapalıyken 38/40 (üç tekrarda aynı), açıkken 37, 38, 38.
     Faz 2'de aynı ayarla tek koşuda çıkan 39/40 tekrarlanmadı.
   - Yanlış alarm da veriyor: S5'te doğru çıkarılmış "Ahmet Hoca cuma günleri gelemiyor" koşulu için
     "tam doğrulanamadı" uyarısı bıraktı; uyarıdaki gerekçe "Sonuç: uyumlu" diye bitiyor.
   - Bedeli: senaryo başına LLM çağrısı 3,9'dan 10,5'e, süre 6,0 sn'den 16,4 sn'ye; yorumlamada örnek
     başına süre 1,2 sn'den 11,2 sn'ye çıktı. Öz-kontrollü koşularda bazı cevaplar uzunluk sınırında
     kesildi (yorumlama setinde koşu başına 5–6, senaryo setinde toplam 1).
4. **Sıcaklık 0'da öz-kontrolsüz zincir ve sadece LLM üç tekrarda da birebir aynı sonucu verdi.**
   Öz-kontrollü zincirde senaryo programları yine aynı çıktı ama çağrı sayısı tekrardan tekrara
   değişti (koşu başına toplam 80, 88, 84). Yorumlama setinde iki örneğin tahmini değişti (Y02'de
   yalnızca ağırlık, Y34'te gösterim). Uzlaştırıcının açıklama metni 8 (senaryo × ayar) grubunun
   2'sinde bir tekrarda farklı çıktı. Çıktıdaki bütün farklar 1. tekrarda; 2. ve 3. tekrarın çıktıları
   aynı. Olası neden Ollama'nın önbellek durumu; doğrulanmadı.
5. **Sadece LLM tek çağrı yapıyor ama en yavaşı** (senaryo başına 23,6 sn): programın tamamını yazdığı
   için cevabı uzun (senaryo başına ~1.000 token). Zincirin çağrıları kısa.

### Yorumlarken dikkat

- ± değerleri yalnızca aynı 8 senaryonun tekrarındaki oynamayı gösteriyor. Senaryo seçiminden gelen
  belirsizlik çok daha büyük: tek bir senaryo oranı 0,25 değiştiriyor. "0,75 ± 0,00" kesin bir sonuç
  değil.
- Çelişki kümesini çözücü buluyor (`planlayici/cozucu/cpsat.py`, silme yöntemi). LLM'in payı koşulları
  doğru çıkarmak. Uzlaştırıcının yazdığı açıklama ve önerilerin doğruluğu ölçülmedi. Okuyarak bakınca
  S3 ve S4'te açıklama doğru ve öneriler çelişkiyi gideriyor. S1'de açıklama asıl hesabı (2 gün × 4 saat
  = 8 < 9 saat) kurmuyor ve bir öneri ilgisiz (büyük derslik seçmek). S2'de ilk öneri (perşembeyi
  eklemek) çelişkiyi çözmüyor: dört ders üç güne de ayrı ayrı sığmaz. Raporda bu metinler doğrulanmış
  gibi sunulmamalı. *Sonradan eklenen not (8 Aralık 2026):* öneriler artık çözücüyle sınanıyor ve
  ayrı bir ölçümde ölçüldü ([UZLASMA_DENETIMI.md](UZLASMA_DENETIMI.md)). S2'deki perşembe önerisinin
  benzeri orada gemma4:12b'de de çıktı ve çözmediği işaretlendi. Bu belgenin sonuçları değişmedi.
- Y34'teki hata gösterimden: perşembe için saatler 9–16 tek tek yazılmış, altın etikette `null`
  (bütün gün). Anlam aynı ama ölçüt yanlış sayıyor. Ölçüt sonuçlara bakılarak değiştirilmedi (kural 1).
- Y21 ve Y33 altı yorumlama koşusunun hepsinde yanlış: "3'ten sonra" 14–16 diye çıkarılıyor (altın
  15–16); "konmasa da olur" gibi bir izin cümlesinden tercih koşulu üretiliyor.
- Sadece LLM'e geri besleme verilmedi (önceden bilinen sınır). Zincirle arasındaki farkın bir kısmı
  zincirin düzeltme döngüsünden geliyor olabilir.

### Rapor için örnekler

**Sadece LLM'in çakışmalı programı (S7, çözülebilir).** 40 ders saati yerine 65 atama ve 53 temel kural
ihlali: 7 hoca, 14 sınıf (grup) ve 15 derslik çakışması, 4 uygunsuz derslik, 13 fazla saat. Örneğin
Ayşe Hoca pazartesi, salı ve çarşamba 11:00'de aynı anda iki derste (Algoritma Analizi ve Yapay Zekaya
Giriş). Zincir aynı senaryoda üç tekrarda da tam uyumlu program verdi.

**Uzlaştırıcının açıklaması (S4, çözülemez).** İstekler: Matematik I 4 saatlik tek blok olsun; 1. sınıf
günde en fazla 3 saat ders görsün (ikisi de zorunlu). Zincir "çözüm yok" dedi ve çelişen çifti doğru
buldu. Açıklamada "4 saatlik bir ders bloğu, günlük maksimum 3 saat limitini aşar" diyor; öneriler:
dersi 2 + 2 saate bölmek, günlük sınırı 4 saate çıkarmak ya da bu derse istisna tanımak. Sadece LLM aynı
senaryoda 22 ihlalli bir program uydurdu (ör. 1. sınıf pazartesi 9:00'da aynı anda MAT101 ve BMT103'te).

Sonuç JSON'ları (`sonuclar/*_faz3_*.json`, 18 dosya) repoya girmiyor; rapora girecekler ekibe ayrıca
iletilecek.
