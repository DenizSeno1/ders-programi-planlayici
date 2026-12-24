# Program kalitesi: isteğe bağlı kalite aşaması

Çözücü temel kurallara ve koşullara uyan **herhangi bir** programı verir. Bu program geçerlidir ama
dağınık olabilir: aynı ders her gün başka derslikte, tek saatlik parçalar halinde. Kalite aşaması
çözüm bulunduktan sonra programı toplar. İsteğe bağlıdır (`--kalite`); Faz 3 ve Faz 4 ölçümleri
bu aşama **olmadan** yapıldı.

```bash
python -m planlayici --kalite "Ahmet Hoca cuma günleri gelemiyor"
python -m planlayici --kalite --kosullar veriler/ornek_kosullar.json        # LLM'siz
python -m planlayici.degerlendirme --set senaryo --yontem zincir --kalite   # deneylerde
python -m planlayici.degerlendirme.kalite --sinirlar 1,5,15 --rastgele 10   # aşağıdaki tablolar
```

## Ne cezalandırılıyor

| Ölçüt | Tanım | Örnek |
|---|---|---|
| Derslik değişimi | dersin kullandığı her ek derslik | Fizik I bir gün D-101'de, bir gün Amfi'de: 1 |
| Parçalı gün | dersin aynı gündeki her ek bloğu | pazartesi 9–10 ve 14–15: 1 |
| Tek saatlik parça | iki yanı da boş olan tek ders saati | salı yalnızca 11:00: 1 |

Kalite cezası bu üçünün toplamı. Her biri 1 puan: ağırlıklar eşit ve keyfî, ekipçe tartışılmadı.
İki ölçüt daha **ölçülür ama enazlanmaz**, yan etkiyi görmek için: grup boşluğu (bir sınıfın aynı
gündeki iki dersi arasındaki boş saatler) ve en yoğun gün (bir sınıfın bir günde en çok kaç saat
dersi olduğu).

## Nasıl çalışıyor

1. İlk çözüm her zamanki gibi: temel kurallar ve zorunlu koşullar kesin, tercihler cezalı. Çözüm
   yoksa kalite aşaması hiç çalışmaz; durum ve çelişki kümesi aynen kalır.
2. İkinci çözümde amaç `M × tercih cezası + kalite cezası`. M, kalite cezasının alabileceği en büyük
   değerden büyük: kalite hiçbir zaman bir tercihin önüne geçmez. Ayrıca tercih cezası ilk
   çözümdekinden kötü olamaz (kısıt). İlk çözüm ipucu olarak verilir.
3. Süre **deterministik zamanla** sınırlanır (varsayılan 15). Tek işçi ve sabit tohumla sonuç makinenin
   hızına ve o anki yüküne bağlı değildir (testte sınanıyor). Başka bir işletim sisteminde çözücü başka
   bir program bulabilir (25 Aralık 2026'da CI'da görüldü). Bu makinede deterministik zamanın 1 birimi
   duvar saatinde yaklaşık 1,1–1,4 sn sürdü; çözücü en iyiyi ispatlarsa daha erken biter.
4. Bildirilen kalite cezası programdan hesaplanır. Yeni program ilkinden kötü çıkarsa ilki kalır.

Kod: `planlayici/cozucu/cpsat.py` (`_kalite_cezasi`, `_kaliteyi_iyilestir`). Ölçütler çözücüden
bağımsız olarak `planlayici/degerlendirme/kalite.py`'de yeniden hesaplanır.

### Gevşek ve kesin biçim

Yardımcı değişkenler (blok başlangıcı, tek saat, kullanılan derslik) yalnızca alttan sınırlanır
(gevşek biçim): amaç değeri gerçek cezanın üst sınırıdır, en iyi çözümde ona eşittir. İki yönden
sınırlanan kesin biçim de denendi; her ara çözümde doğru değeri verir ama aramada belirgin kötü
sonuç verdi (aşağıdaki senaryo vakalarında kalite cezası; deneme kodu repoda tutulmadı):

| Bölüm | Vaka | Gevşek, 1 sn | Gevşek, 5 sn | Kesin, 1 sn | Kesin, 5 sn |
|---|---|---|---|---|---|
| 1 | koşulsuz | 0 | 0 | 5 | 4 |
| 1 | S5 | 0 | 0 | 8 | 6 |
| 1 | S6 | 0 | 0 | 11 | 7 |
| 1 | S7 | 0 | 0 | 6 | 6 |
| 1 | S8 | 0 | 0 | 7 | 6 |
| 2 | koşulsuz | 9 | 9 | 10 | 9 |
| 2 | ES4 | 0 | 0 | 13 | 12 |
| 2 | ES5 | 6 | 0 | 11 | 9 |
| 2 | ES6 | 0 | 0 | 10 | 8 |

## Değerlendirme (LLM'siz)

`python -m planlayici.degerlendirme.kalite --sinirlar 1,5,15 --rastgele 10` (7 Aralık 2026). Her
bölümde iki grup vaka, altın koşullarla:

- **senaryo:** koşulsuz program ve çözülebilir senaryolar (bölüm 1'de 5, bölüm 2'de 4 vaka).
- **rastgele:** bölümün yorumlama setinin altın koşullarından rastgele 3'erli 10 küme (tohum 0).
  Bölüm 1'de geliştirme seti kullanıldı. 20 kümenin 20'si de çözülebilir çıktı.

| Bölüm | Vakalar | Kalite aşaması | Vaka | Geçerli | Kalite cezası | Derslik değişimi | Parçalı gün | Tek saatlik parça | Grup boşluğu | En yoğun gün | Tercih cezası | Süre ort. / en çok (sn) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | senaryo | kapalı | 5 | 5/5 | 224 | 22 | 33 | 169 | 107 | 6 | 0 | 0.1 / 0.1 |
| 1 | senaryo | 1 sn | 5 | 5/5 | 0 | 0 | 0 | 0 | 16 | 6 | 0 | 0.6 / 0.8 |
| 1 | senaryo | 5 sn | 5 | 5/5 | 0 | 0 | 0 | 0 | 16 | 6 | 0 | 0.6 / 0.8 |
| 1 | senaryo | 15 sn | 5 | 5/5 | 0 | 0 | 0 | 0 | 16 | 6 | 0 | 0.6 / 0.8 |
| 1 | rastgele | kapalı | 10 | 10/10 | 439 | 51 | 50 | 338 | 265 | 6 | 0 | 0.1 / 0.1 |
| 1 | rastgele | 1 sn | 10 | 10/10 | 3 | 0 | 0 | 3 | 35 | 7 | 0 | 0.7 / 0.8 |
| 1 | rastgele | 5 sn | 10 | 10/10 | 0 | 0 | 0 | 0 | 34 | 7 | 0 | 0.8 / 1.3 |
| 1 | rastgele | 15 sn | 10 | 10/10 | 0 | 0 | 0 | 0 | 34 | 7 | 0 | 0.8 / 1.3 |
| 2 | senaryo | kapalı | 4 | 4/4 | 215 | 11 | 24 | 180 | 144 | 6 | 0 | 0.1 / 0.1 |
| 2 | senaryo | 1 sn | 4 | 4/4 | 15 | 1 | 0 | 14 | 36 | 6 | 0 | 1.0 / 1.2 |
| 2 | senaryo | 5 sn | 4 | 4/4 | 9 | 0 | 1 | 8 | 26 | 7 | 0 | 1.9 / 4.3 |
| 2 | senaryo | 15 sn | 4 | 4/4 | 0 | 0 | 0 | 0 | 18 | 7 | 0 | 2.2 / 5.5 |
| 2 | rastgele | kapalı | 10 | 10/10 | 522 | 26 | 65 | 431 | 342 | 6 | 0 | 0.1 / 0.1 |
| 2 | rastgele | 1 sn | 10 | 10/10 | 36 | 0 | 2 | 34 | 63 | 8 | 0 | 1.0 / 1.3 |
| 2 | rastgele | 5 sn | 10 | 10/10 | 2 | 0 | 0 | 2 | 54 | 7 | 0 | 1.3 / 2.5 |
| 2 | rastgele | 15 sn | 10 | 10/10 | 2 | 0 | 0 | 2 | 54 | 7 | 0 | 1.3 / 2.5 |

Kalite cezası, grup boşluğu ve tercih cezası vakaların toplamı; en yoğun gün vakaların en büyüğü.
Çözülemez 7 senaryonun 7'sinde de kalite açıkken durum ve çelişki kümesi aynı kaldı.

### Bulgular

1. **Kalite cezası program başına 34–59'dan (kapalı) 15 sn sınırla 29 vakanın 27'sinde 0'a, kalan
   ikisinde 1'e indi.** Kapalıyken cezanın çoğu tek saatlik parçalardan geliyor: çözücü saatleri
   dağınık bırakıyor.
2. **Tercihler bozulmadı.** Bütün vakalarda tercih cezası kalite açıkken de 0 (bu vakalarda zaten
   0'dı; tercihin kaliteyle çatıştığı bir vaka bu ölçümde yok). Bütün programlar geçerli.
3. **Yan etkiler:** grup boşluğu belirgin azaldı (ör. bölüm 2 senaryolarında 144'ten 18'e), çünkü toplu
   saatler boşlukları da kapatıyor. Buna karşılık bazı günler yoğunlaştı: kapalıyken hiçbir vakada bir
   sınıfın günlük dersi 6 saati geçmiyordu; 15 sn sınırla 29 vakanın 5'inde bir sınıfın bir günü 7 saat
   (1 sn sınırla bir vakada 8).
4. **Süre:** kapalıyken vaka başına 0,1 sn; 15 sn sınırla ortalama 0,6–2,2 sn, en çok 5,5 sn. Çözücü
   en iyiyi (0) bulunca erken bitiyor; ceza 0'a inemeyen vakada sınırın sonuna kadar sürer.
5. **Sınır seçimi:** 5 sn sınır bölüm 2'nin koşulsuz vakasında 9'da kaldı; 15 sn bütün senaryo
   vakalarında 0'a indi. Varsayılan bu yüzden 15.

### Yorumlarken dikkat

- **Biçim (gevşek) ve varsayılan süre (15) senaryo vakalarına bakılarak seçildi.** Bu vakalar ayrıca
  bir geliştirme seti değil. Rastgele kümeler bu seçimlerden sonra, ayrı bir denetim olarak koşuldu
  ve aynı tabloyu verdi.
- Ölçütler bu projenin tanımı. "Tek saatlik parça" cezası 3 saatlik dersleri tek blokta toplar; 2 + 1
  bölünme isteyen bir bölüm için uygun değil. Öğle arası, hocanın günlük yükü ya da derslikler arası
  yürüme mesafesi gibi ölçütler yok.
- Grup boşluğu ve en yoğun gün enazlanmıyor; yalnızca raporlanıyor.
- LLM'li zincirde kalite aşaması ölçülmedi. Zincir yalnızca koşulları üretir ve programı aynı çözücü
  kurar; kalite aşaması koşullar aynıyken aynı sonucu verir. Süre her senaryoya yukarıdaki kadar eklenir.
- Ölçümler sürerken aynı makinede LLM deneyleri (Faz 4) koşuyordu. Kalite sonuçları deterministik
  zamanla sınırlı olduğu için etkilenmez; süreler biraz uzamış olabilir.
