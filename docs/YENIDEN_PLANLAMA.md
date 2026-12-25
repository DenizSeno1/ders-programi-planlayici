# Yeniden planlama: hazır programı en az değişiklikle güncellemek

Program kurulduktan sonra yeni bir istek geldiğinde ("Emre Hoca salı da gelemiyor") problemi baştan
çözmek geçerli bir program verir ama neredeyse her dersin yerini değiştirir: çözücünün eski programa
benzemek için bir nedeni yoktur. İlan edilmiş bir programda bu istenmez. Bu belge iki eklemeyi
anlatıyor:

1. **Önceki programı koruma.** Yeni koşullara uyan programlardan eldekine en yakın olanı aranır.
2. **En küçük gevşetme.** Yeni istek eskilerle çelişiyorsa, çelişen her koşulun en az ne kadar gevşemesi
   gerektiğini çözücü bulur.

İkisi de çözücüdedir, LLM kullanmaz. İstemler, koşul şeması ve deneylerin çözüm yolu değişmedi; Faz 3 ve
Faz 4'ün sayıları bunlardan etkilenmez.

```bash
python -m planlayici --kosullar kosullar.json --kalite --kaydet program.json        # programı sakla
python -m planlayici --kosullar yeni.json --kalite --onceki program.json            # koruyarak güncelle
python -m planlayici.degerlendirme.yeniden_planlama                                 # aşağıdaki ölçüm (~1 dk)
python -m planlayici.degerlendirme.yeniden_planlama --gevsetme                      # gevşetme tablosu (~7 sn)
```

## Önceki programı korumak

### Ne enazlanıyor

Koşulları sağlayan programlar şu sırayla karşılaştırılır; üstteki her zaman önce gelir:

| Sıra | Ölçüt | Not |
|---|---|---|
| 1 | tercih cezası | sağlanabilen bir tercih, program bozulmasın diye feda edilmez |
| 2 | saati değişen ders sayısı | en az bir saati başka gün ya da saate geçen ders |
| 3 | yalnızca dersliği değişen ders sayısı | saatleri aynı kalan ders |
| 4 | kalite cezası | kalite aşaması açıksa ([PROGRAM_KALITESI.md](PROGRAM_KALITESI.md)) |
| 5 | taşınan ders saati | eşitlikte daha az saat oynasın |
| 6 | dersliği değişen ders saati | yerinde kalan saat eski dersliğinde, taşınan saat mümkünse dersin eskiden kullandığı derslikte olsun |

**Neden saat değil ders sayılıyor?** Haftada üç saatin biri de üçü de taşınsa değişiklik o dersi alan
herkese duyurulur. Birim saat olsaydı çözücü bir dersin tek saatini koparıp başka güne koymayı, dersi
bütün halinde taşımaya yeğlerdi. Bu bir tasarım tercihidir; kullanıcılarla sınanmadı. Değişikliği kaç
öğrencinin duyduğu da hesaba katılmıyor.

### Nasıl çalışıyor

1. İlk çözüm her zamanki gibi, önceki programa bakmadan. Program yoksa sonuç aynıdır: çelişen küme.
2. Ara çözüm: tercih cezası ilkinden kötü olamaz (kısıt), amaç önceki programa uzaklık. Süre kalite
   aşamasındaki gibi deterministik zamanla sınırlıdır; aynı girdi aynı bilgisayarda aynı programı verir.
   Başka bir işletim sisteminde çözücü başka bir program bulabiliyor (CI'da görüldü); önceki program
   aynıysa en az olduğu kanıtlanan sayılar değişmez.
3. Kalite aşaması (açıksa) bulunan değişim sayısını aşamaz. Önceki program olduğu gibi kalabildiyse hiç
   çalışmaz.
4. Değişen dersleri çözücüden bağımsız `planlayici/degerlendirme/degisim.py` yeniden sayar. Paneldeki
   "ne değişti?" listesi de oradan gelir.

Çözücü en iyiyi ispatladıysa `degisim_kanitli` doğrudur ve panel "daha az dersi değiştirerek olmuyor;
çözücü bunu kanıtladı" yazar; ispatlayamadıysa öyle yazmaz. İspat, ilk çözümün tercih cezasına görelidir.

Kod: `planlayici/cozucu/cpsat.py` (`_degisim_ifadeleri`, `_degisimi_azalt`), `coz(..., onceki=program)`.

### Sınırlar

- **Sonuç geçmişe bağlıdır.** Aynı koşullara farklı yollardan gelinirse farklı programlar çıkabilir. Art
  arda çok sayıda istekte kalite birikerek düşebilir; ölçüm tek adımlıktır, bu ölçülmedi. Panelde
  **Baştan kur** her zaman elde.
- **En az değişiklik en iyi değişiklik olmayabilir.** Sayı eşit olduğunda hangi dersin oynayacağını
  çözücü seçer; "şu ders kesin kalsın" demek için o ders bir koşulla sabitlenir.
- Bölüm verisi de değişmiş olabilir (yeni ders, kapanan derslik, azalan saat): eski programda olmayan ya
  da bölümden kalkan ders değişim sayılmaz, öbürleri yine korunur. Başka bölümün programı verilirse
  komut hata verir.

## Hazır programa Türkçe istek eklemek

Panelde program kurulduktan sonra istek kutusuna yazılan yeni satır **Yeni isteği programa ekle** ile
eklenir ([PANEL.md](PANEL.md)). LLM yalnızca yeni isteği okur, çıkan koşullar eldekilere katılır, program
yukarıdaki gibi güncellenir. Zincir istekleri zaten tek tek LLM'e gönderdiği için yeni isteğin yorumu,
bütün istekler baştan okunsaydı alacağı yorumla aynı sorudan gelir. Eski isteklerin koşulları (elle
yapılan değişiklikler dahil) olduğu gibi kalır.

Canlı deneme (25 Aralık 2026, commit `dba4161`, gemma4:12b, öz-kontrol açık): üç istekle kurulmuş programa
kayıtta ve setlerde olmayan beş cümle sırayla eklendi. Beşi de doğru koşula çevrildi; istek başına LLM
1,5–1,7 sn, çözücü 0,3–0,4 sn sürdü. İlk dördünde sırasıyla 0, 0, 1 ve 3 dersin saati değişti; beşincisi
çelişti, önerilen gevşetme uygulanınca program 1 ders oynayarak kuruldu. Cümleleri panelin yazarı seçti; bu
bir doğruluk ölçümü değil, akışın gerçek modelle çalıştığını gösterir.

Yeni istek eskilerle çelişirse çelişki kartı çıkar. Çelişki giderilince program, çelişkiden önceki son
programa göre güncellenir.

## Ölçüm: programın ne kadarı yer değiştiriyor?

Vaka: bölümün yorumlama setinin altın koşullarından rastgele dört farklı koşul çekilir (bölüm 1'de
geliştirme seti). İlk üçüyle program kurulur, dördüncüsü sonradan gelen istektir (80 vakanın 53'ünde
zorunlu koşul, 27'sinde tercih). Dört koşulla program iki yoldan kurulur: **baştan** (panelin önceki
davranışı) ve **koruyarak**. Ayarlar panelinkilerdir: kalite aşaması açık.

25 Aralık 2026, commit `d63c12c` (çalışma ağacı temiz), tohum 100, bölüm başına 40 vaka, 4 süreç,
Samet'in bilgisayarı. Tasarım sırasında tohum 1 ve 2'ye bakıldı, 100 yalnızca ölçümde kullanıldı. Ölçüm iki
kez koşuldu; süreler dışında bütün sayılar aynı çıktı.

| Bölüm | Vakalar | Yol | Saati değişen ders (ort. / ortanca / en çok) | Yalnızca dersliği değişen (ort.) | Taşınan saat (ort.) | Dersliği değişen saat (ort.) | Kalite cezası (ort. / en çok) | Tercih cezası (toplam) | Süre ort. / en çok (sn) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | hepsi (40) | baştan | 13.5 / 14 / 14 | 0.2 | 36.1 | 18.4 | 0.0 / 0 | 0 | 1.0 / 2.5 |
| 1 | hepsi (40) | koruyarak | 0.4 / 0 / 2 | 0.1 | 1.1 | 0.2 | 0.0 / 1 | 0 | 0.4 / 0.6 |
| 1 | önceki program yetmeyenler (17) | baştan | 13.4 / 14 / 14 | 0.3 | 35.9 | 19.5 | 0.0 / 0 | 0 | 1.1 / 2.5 |
| 1 | önceki program yetmeyenler (17) | koruyarak | 1.0 / 1 / 2 | 0.2 | 2.5 | 0.5 | 0.1 / 1 | 0 | 0.4 / 0.6 |
| 2 | hepsi (40) | baştan | 17.1 / 18 / 18 | 0.2 | 45.0 | 13.6 | 0.2 / 1 | 0 | 1.8 / 5.7 |
| 2 | hepsi (40) | koruyarak | 0.3 / 0 / 1 | 0.0 | 0.5 | 0.0 | 0.2 / 1 | 0 | 0.4 / 0.6 |
| 2 | önceki program yetmeyenler (11) | baştan | 17.5 / 18 / 18 | 0.3 | 46.6 | 12.6 | 0.4 / 1 | 0 | 1.8 / 3.4 |
| 2 | önceki program yetmeyenler (11) | koruyarak | 1.0 / 1 / 1 | 0.0 | 1.8 | 0.0 | 0.4 / 1 | 0 | 0.5 / 0.6 |

- Bölüm 1 (14 ders): 40 vakanın 40'ı ölçüldü. Önceki program 23 vakada yeni koşulu zaten sağlıyordu.
  Koruyarak saati değişen ders → vaka: 0 → 26, 1 → 11, 2 → 3.
- Bölüm 2 (18 ders): 40 vakanın 40'ı ölçüldü. Önceki program 29 vakada zaten yetiyordu. 0 → 29, 1 → 11.
- 160 programın 160'ı geçerli ve bütün zorunlu koşulları sağlıyor (bağımsız denetleyici). En az değişiklik
  80 vakanın 80'inde kanıtlandı.

Bulgular:

1. **Önceki program yetmediğinde ortalama bir dersin saati değişiyor**, en çok ikisinin. Aynı vakalarda
   baştan kurunca bölüm 1'de 14 dersin en az 12'si, bölüm 2'de 18 dersin en az 17'si yer değiştiriyor.
   Bölüm 1'deki 17 vakanın 3'ünde hiçbir saat oynamadı, bir dersin dersliğini değiştirmek yetti.
2. **Bedeli küçük.** Tercih cezası iki yolda da 0. Önceki programın yetmediği 28 vakanın 27'sinde kalite
   cezası baştan kurulanla aynı, birinde 1 puan kötü.
3. **Daha kısa sürüyor**: ortalama 0,4–0,5 sn; baştan kurmak 1,0–1,8 sn. Önceki program kalabildiyse kalite
   aşaması hiç çalışmıyor, kalamadıysa arama alanı küçülüyor.
4. **Derslikler de korunuyor.** Aynı 28 vakada yalnızca 9 ders saati başka dersliğe geçti; üç vakadaki bu
   saatlerde yeni koşulun kendisi dersi başka dersliğe istiyordu. 6. ölçüt ilk sürümde yoktu: saati değişen
   dersin yerinde kalan saatleri de boş yere derslik değiştirebiliyordu (13 vakada 43 saat). Eksiği CI'ın
   Linux'ta düşen bir testi gösterdi; ölçüt eklenince öbür sayılar vaka vaka aynı kaldı.

### Nasıl okunmalı

- Koruyan yolun daha az ders değiştirmesi **tasarımın gereğidir**, bulgu değildir. Ölçülen, farkın
  büyüklüğü ve karşılığında ne ödendiğidir.
- "Baştan" yolu bir insanın yapacağı şey değildir; panelin önceki davranışıdır. Elle güncelleyen birinin
  kaç dersi oynatacağı ölçülmedi.
- Vakaların çoğunda (80'in 52'si) önceki program yeni koşulu zaten sağlıyordu. Bu kolay vakalar ortalamayı
  düşürdüğü için tabloda ayrı satır var; asıl bakılacak olan "önceki program yetmeyenler".
- Koşullar rastgele çekildi, gerçek istek sırası değil; iki kurgusal bölüm, tek adımlık değişiklik. Daha
  sıkışık bir bölümde daha çok ders oynayabilir.
- Süreler dört süreç aynı anda çalışırken ölçüldü.

## En küçük gevşetme

Çelişen küme hangi koşulların birlikte sağlanamadığını söyler, ne yapılacağını söylemez. Uzlaştırıcı ajan
(LLM) öneri yazar, çözücü önerinin yetip yetmediğini dener ([UZLASMA_DENETIMI.md](UZLASMA_DENETIMI.md)).
Burada öneriyi bulan da çözücüdür: kümedeki tek bir koşul modele gevşetilebilir haliyle konur, öbür
zorunlu koşullar aynen kalır ve yeten **en küçük** gevşetme aranır. Sonuç aynı tipte, aynı hedefli bir
koşuldur; panelde her çelişen koşulun altında **Uygula** düğmesiyle çıkar.

| Tip | Nasıl gevşer | Küçüklüğün ölçüsü |
|---|---|---|
| `gunluk_max_saat` | sınır artar | kaç saat arttığı |
| `zaman_yasak` | yasaktan gün ya da saat çıkar | serbest kalan gün × saat dilimi |
| `zaman_zorunlu` | izinliye gün ya da saat eklenir | eklenen gün × saat dilimi |
| `ayni_gun_olmasin` | listeden ders çıkar | çıkan ders sayısı |
| `ders_blok` | başka blok uzunluğu | uzunluk farkı |
| `ders_derslik` | başka uygun derslik | kapasite farkı |
| `bos_gun` | gevşek bir hali yok | – |

### Çelişkili senaryolarda ne buluyor?

Uzlaşma ölçümünün 12 senaryosunda (geliştirme UG1–UG5, test S1–S4 ve ES1–ES3), altın koşullarla:

| | Senaryo | Çelişen koşul | Yeten gevşetme bulunan | En küçük olduğu kanıtlanan | En az bir gevşetmesi olan senaryo |
|---|---|---|---|---|---|
| Test (S1–S4, ES1–ES3) | 7 | 15 | 15 | 15 | 7 |
| Geliştirme (UG1–UG5) | 5 | 13 | 10 | 10 | 5 |

Commit `dba4161`; senaryo başına süre ortalama 0,3, en çok 0,4 sn. Yeten bir gevşetmesi olmayan üç koşul: bir
`bos_gun` (UG1), tek saatlik bir yasak (UG2) ve bir dersin yalnızca sabah olması (UG4). Test senaryolarında
bulunanlar:

| Senaryo | Çelişen koşul | Çözücünün önerisi |
|---|---|---|
| S1 | Ayşe Kaya: dersler yalnızca salı, çarşamba | Pazartesi günü de ders olabilsin |
| S1 | Ayşe Kaya: günde en çok 4 saat | Günlük sınır 4 yerine 5 saat olsun |
| S2 | BMT301, BMT303, BMT305, BMT307: aynı gün olmasın | BMT305 ve BMT307 listeden çıksın; BMT301 ve BMT303 yine ayrı günlerde olsun |
| S2 | 3. sınıf: dersler yalnızca salı, çarşamba | Pazartesi ve Perşembe günleri de ders olabilsin |
| S3 | BMT101: yalnızca pazartesi 09:00–13:00 | Salı günü 09:00–13:00 arasında da ders olabilsin |
| S3 | 1. sınıf: pazartesi bütün gün ders olmasın | Pazartesi günü 09:00–12:00 arasında ders olabilsin |
| S4 | MAT101: 4 saatlik bloklar | 4 saatlik yerine 2 saatlik bloklar olsun |
| S4 | 1. sınıf: günde en çok 3 saat | Günlük sınır 3 yerine 4 saat olsun |
| ES1 | 1. sınıf: yalnızca pazartesi, çarşamba | Salı günü de ders olabilsin |
| ES1 | 2. sınıf: yalnızca pazartesi, çarşamba | Salı günü de ders olabilsin |
| ES2 | EEM401, EEM403, EEM405, EEM407: aynı gün olmasın | EEM405 listeden çıksın; EEM401, EEM403 ve EEM407 yine ayrı günlerde olsun |
| ES2 | 4. sınıf: cuma bütün gün ders olmasın | Cuma günü 15:00–17:00 arasında ders olabilsin |
| ES2 | 4. sınıf: pazartesi bütün gün ders olmasın | Pazartesi günü 09:00–11:00 arasında ders olabilsin |
| ES3 | EEM305: dersler yalnızca 09:00–13:00 | Her gün 13:00–14:00 arasında da ders olabilsin |
| ES3 | Selin Yurt: her gün 09:00–13:00 ders olmasın | Pazartesi günü 09:00–13:00 arasında ders olabilsin |

**Bu tablo LLM'in önerileriyle yarış değildir.** Uzlaşma ölçümünde modeller aynı test senaryolarında
koşuların 0,14–0,81'inde koşulu değiştirerek çözen bir öneri verdi; çözücünün bulduğu gevşetme ise tanım
gereği çözer. Bu yöntem o ölçümden sonra, sonuçları bilinirken eklendi ve ön kaydı yok. Ayrıca iki yöntem
aynı işi yapmıyor: uzlaştırıcı çelişkiyi anlatır, çözücü yalnızca en küçük değişikliği bulur. Panel ikisini
yan yana, kaynağını yazarak gösterir.

### Sınırlar

- **En küçük, en makul demek değildir.** "Pazartesi günü de ders olabilsin" en küçük gevşetmedir; hoca
  pazartesi gelemiyor olabilir. Hangisinin kabul edilebilir olduğuna kullanıcı karar verir. Eşit
  küçüklükteki seçeneklerden yalnızca biri gösterilir (saatleri bitişik olan yeğlenir).
- Zaman koşulları şemada gün × saat çarpımıdır. "Perşembe bütün gün, cuma sabah" tek koşulla yazılamadığı
  için en küçük gevşetme bu biçimin içinde aranır.
- Tek koşul gevşetilir; iki koşulu birden biraz gevşetmek aranmaz. Bir koşul tek başına yetmiyorsa öyle
  yazar.
- Koşullarda bundan bağımsız ikinci bir çelişki varsa gevşetme yalnızca bu çelişkiyi giderir; yanında
  yazar.
- Hiçbir şeyi kısıtlamayan bir "gevşetme" (haftada 5 saat dersi olana günde en çok 5 saat) koşulu kapatmakla
  aynıdır; sayılmaz.

Kod: `planlayici/cozucu/gevsetme.py` (arama), `planlayici/cozucu_onerileri.py` (Türkçe metin ve son denetim).

## Doğrulama

"En az" ve "en küçük" çözücünün kendi iddiasıdır; amaç işlevini kullanmayan ayrı bir yoldan da sınandı:

- **En az değişiklik.** 200 rastgele vakada (yalnızca zorunlu koşullar; bölüm 1'den 120, bölüm 2'den 80) en
  az iki dersin saati değişen 33 vaka çıktı. Her birinde bir eksik sayıda dersin her seçimi serbest bırakılıp
  öbürleri eski saatlerine sabitlendi: hiçbiri program vermedi.
- **En küçük gevşetme.** 12 senaryonun 28 koşulunda, bulunandan küçük bütün gevşetmeler (107 aday) tek tek
  denendi: hiçbiri program vermedi.

İki denetimin küçük birer kesiti testlerde (`tests/test_yeniden_planlama.py`, `tests/test_gevsetme.py`)
her PR'da, üç işletim sisteminde çalışır. Dersliği değişen saatin en az olduğu da orada ayrı bir modelle
sınanır.

## İlgili çalışmalar

Değişen bir problem için ilk çözüme olabildiğince yakın yeni bir çözüm aramak yazında *minimal
perturbation problem* adıyla geçiyor. Müller, Rudová ve Barták (2005) bunu ders programına uyguladı ve
Purdue Üniversitesi'nin büyük ölçekli programında yinelemeli bir arama algoritmasıyla denedi. Phillips ve
ark. (2017) aynı problemi üniversite ders programları için tam sayılı programlamayla ele alıyor. Buradaki
iş çok daha küçük ölçekli; yeni bir algoritma önermiyor, CP-SAT modeline sıralı bir amaç ekliyor.

- Müller, T., Rudová, H., & Barták, R. (2005). Minimal perturbation problem in course timetabling. In E.
  Burke & M. Trick (Eds.), *Practice and Theory of Automated Timetabling V* (LNCS 3616, pp. 126–146).
  Springer. https://doi.org/10.1007/11593577_8
- Phillips, A. E., Walker, C. G., Ehrgott, M., & Ryan, D. M. (2017). Integer programming for minimal
  perturbation problems in university course timetabling. *Annals of Operations Research, 252*(2),
  283–304. https://doi.org/10.1007/s10479-015-2094-z
