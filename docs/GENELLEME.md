# Genelleme ve model kıyası (Faz 4)

Bu belge deneyin ayarlarını ve kurallarını **ölçümlerden önce** sabitler (önceden kayıt).
Sonuçlar ölçümden sonra en alta eklenir; yukarıdaki bölümler sonuçlara bakılarak değiştirilmez.
Faz 3'ün protokolü ve sonuçları: [ANA_DENEY.md](ANA_DENEY.md).

## Sorular

1. **Genelleme.** İstemler ilk bölümün verisine ve geliştirme setine bakılarak ayarlandı. İstemlerin
   hiç görmediği ikinci bir bölümde yorumlama doğruluğu ne kadar düşüyor? Zincirin sadece LLM'e
   üstünlüğü (Faz 3) sürüyor mu?
2. **Model boyutu ve ailesi.** Aynı istemlerle qwen3.5'in 2b, 4b ve 9b sürümleri ve başka bir
   aileden gemma4:12b nasıl sonuç veriyor? Zincirde küçük bir model yetiyor mu?
3. **Maliyet.** Model başına süre ve LLM çağrısı.

## Sabit ayarlar

| Ayar | Değer | Neden |
|---|---|---|
| Modeller | qwen3.5:2b (2,7 GB), qwen3.5:4b (3,3 GB), qwen3.5:9b (6,6 GB), gemma4:12b (8,0 GB); Ollama 0.40.21, RTX 5070 Ti 16 GB | Aynı aileden üç boy ve başka bir aile |
| Sıcaklık | 0 | Faz 3 ile aynı |
| JSON modu | `sema` | Faz 3 ile aynı |
| Düşünme | kapalı (`LLM_DUSUNME=none`) | Faz 3 ile aynı. Dört modelde de bu ayarın düşünmeyi kapattığı ölçümden önce denendi |
| Bağlam | 8192 (`OLLAMA_CONTEXT_LENGTH`) | Faz 3 ile aynı |
| İstem | v2 (`istem_surumu` `ca80d8a1cf`) | Değişmez. Modellere göre istem ayarı yapılmaz |
| Çözücü süre sınırı | 30 sn | Varsayılan |

## İkinci bölüm verisi ve setleri

| | Bölüm 1 (`veriler/ornek_bolum.json`) | Bölüm 2 (`veriler/ikinci_bolum.json`) |
|---|---|---|
| Bölüm | Bilgisayar Mühendisliği (örnek) | Elektrik-Elektronik Mühendisliği (kurgusal) |
| Hoca / derslik / grup | 6 / 4 (1 lab) / 3 | 8 / 5 (2 lab) / 4 |
| Ders (lab dersi) | 14 (3) | 18 (4) |
| Haftalık ders saati | 40 | 50 |
| Yorumlama seti | 40 istek (16 kolay, 14 orta, 10 zor) | 20 istek (8 kolay, 7 orta, 5 zor), 24 koşul, 9'u tercih |
| Senaryo seti | 8 (4 çözülebilir, 4 çözülemez) | 6 (3 çözülebilir, 3 çözülemez) |

- **Kimlikler ilk bölümle hiç çakışmıyor** (EH1, EG1, EEM201, Z10...). İstemlerdeki örnekler ilk
  bölümün kimliklerini kullanıyor; onları kopyalayan model ikinci bölümde yanlış çıkar, şans eseri
  doğru sayılmaz.
- **Yorumlama seti 2** (`deneyler/ikinci_bolum/yorumlama_seti.jsonl`) yedi koşul tipinin hepsini en az
  ikişer kez içeriyor. Zorluk oranı test setiyle aynı.
- **Senaryo seti 2** (`deneyler/ikinci_bolum/senaryolar.json`):
  - ES1: istek metninde görünmeyen derslik kapasitesi çelişkisi. 1. ve 2. sınıfın sınıf derslerine
    yalnızca Z-10 yetiyor; ikisinin dersleri de yalnızca pazartesi ve çarşambaya konunca 21 saat
    16 dilime sığmıyor. İlk isteğin çelişkiyle ilgisi yok.
  - ES2: üç koşullu çelişki. 4. sınıfın dört dersi ayrı günlerde olsun, cuma ve pazartesi ders olmasın;
    bu üç koşuldan herhangi ikisi birlikte sağlanabiliyor.
  - ES3: doğrudan çelişki; iki zorunlu koşulun arasında bir tercih var.
  - ES4–ES6: çözülebilir; blok, derslik, günlük sınır, boş gün ve tercih koşulları.
  - Beklenen çelişki kümeleri [1, 2], [1, 2, 3] ve [0, 2]. İlk senaryo setinde dördü de [0, 1] idi.
- Altın etiketler `altin` yöntemiyle sınandı: çözülebilir senaryolarda çözüm var, çözülemezlerde yok
  ve çelişki kümesi beklenenle aynı. `tests/test_degerlendirme.py` bunu, kimlik ayrılığını,
  referansları ve sızıntıyı (aşağıda) her `pytest`'te denetliyor.

### Benzerlik ve sızıntı

İstemler yalnızca geliştirme setine bakılarak ayarlandı. Yeni setlerin geliştirme setine benzerliği
(difflib oranı) yorumlama seti 2'de en çok 0,63, senaryo seti 2'de en çok 0,73; sınır 0,8 ve testle
denetleniyor. Hiçbir isteğin dört kelimelik bir parçası istemlerde geçmiyor.

Test setleri ise istem ayarında hiç kullanılmadı. Yeni setlerin bir kısmı onların **paralel biçimi**:
- Yorumlama seti 2'nin 6 isteği ilk test setinde bir istekle 0,70'ten fazla benzer (en çok 0,86).
- Senaryo seti 2 bilerek ilk senaryo setinin paralel biçimi: 10 isteği ilk setteki bir istekle
  0,70'ten fazla benzer (en çok 0,96, yalnızca ders adı değişmiş). Bölüm verisi ve çelişkilerin yapısı
  farklı.

Bu yüzden iki bölüm arasındaki fark çoğunlukla **yeni veriden** (adlar, kimlikler, ders ve derslik
yapısı) gelir. Yeni cümle kalıplarına genelleme bu setlerle yalnızca kısmen ölçülüyor.

## Ölçüm planı

| Model | Bölüm 1 | Bölüm 2 |
|---|---|---|
| qwen3.5:9b | Faz 3 koşuları (`faz3`, yeniden koşulmaz) | `faz4` |
| qwen3.5:2b, qwen3.5:4b, gemma4:12b | `faz4` | `faz4` |

- Her model ve bölüm için Faz 3'teki ölçümler, her biri **3 tekrar**: senaryo setinde sadece LLM,
  zincir öz-kontrol kapalı ve açık; yorumlama setinde zincir öz-kontrol kapalı ve açık.
- Altın yöntem LLM kullanmadığı için modelden bağımsız: bölüm 2'de bir kez (3 tekrar) koşulur.
  Bölüm 1'inki Faz 3'te koşuldu.
- Sıra: altın (bölüm 2), qwen3.5:9b (bölüm 2), qwen3.5:4b, qwen3.5:2b, gemma4:12b (her biri önce
  bölüm 1, sonra bölüm 2). Her model ve bölümde ölçüm sırası Faz 3'teki gibi: sadece LLM, zincir
  kapalı, zincir açık (senaryo); zincir kapalı, zincir açık (yorumlama). Toplam 108 yeni koşu
  (altın 3, qwen3.5:9b 15, diğer üç model 30'ar).
- qwen3.5:9b'nin bölüm 1 sayıları Faz 3'ten alınır: istem, ayarlar ve zincir kodu aynı (`2f0e60b`
  ile bu dal arasında `planlayici/` altında değişen yalnızca deney komutu ve rapor).

## Kurallar

1. Ölçümler başladıktan sonra istem, kod, ayar ve setler değişmez. Sonuçlara bakarak hiçbir şey
   ayarlanmaz.
2. Altyapı hatası çıkarsa (çökme, bağlantı kopması) düzeltilir, o modelin **bütün** koşuları baştan
   koşulur ve hata raporlanır. Bir modelin şemaya uymayan ya da kesilen cevap vermesi altyapı hatası
   değil, sonuçtur.
3. Bütün koşular raporlanır; hiçbir koşu atılmaz.
4. Ana ölçütler:
   - Yorumlama setinde **tam eşleşme oranı** ve mikro F1
   - Çözülebilir senaryolarda **tam uyumlu program oranı**
   - Çözülemez senaryolarda **doğru çelişki kümesi** oranı; sadece LLM için çözülemezde yine de
     program verme oranı
   - Senaryo ve istek başına **süre**
5. Her ölçüt ortalama ± örneklem standart sapması (n = 3). Genelleme için qwen3.5:9b'nin iki bölümü
   yan yana, model kıyası için her bölümde modeller yan yana verilir.

## Beklentiler (ölçümden önce yazıldı)

1. qwen3.5:9b'nin yorumlama tam eşleşmesi bölüm 2'de bölüm 1'dekinden (0,95) düşük çıkar.
2. Zincirin bütün modellerde verdiği programlar temel kurallara uyar (bunu çözücü garanti ediyor).
   Tam uyum ve çelişki kümesi, yorumlama doğruluğuyla birlikte düşer.
3. Sadece LLM bölüm 2'de de geçerli program veremez; bölüm 2 daha büyük (50 saat, 4 grup).
4. Model küçüldükçe yorumlama doğruluğu düşer; en çok 2b'de.

## Komutlar

```bash
export LLM_DUSUNME=none                      # PowerShell: $env:LLM_DUSUNME = "none"
python -m planlayici.degerlendirme --set senaryo2 --yontem altin --tekrar 3 --etiket faz4

# Her model için (ör. export LLM_MODEL=qwen3.5:4b) ve her bölüm için
# (bölüm 1: senaryo / yorumlama, bölüm 2: senaryo2 / yorumlama2):
python -m planlayici.degerlendirme --set senaryo2   --yontem sadece_llm               --tekrar 3 --etiket faz4
python -m planlayici.degerlendirme --set senaryo2   --yontem zincir --llm-kontrol-yok --tekrar 3 --etiket faz4
python -m planlayici.degerlendirme --set senaryo2   --yontem zincir                   --tekrar 3 --etiket faz4
python -m planlayici.degerlendirme --set yorumlama2 --yontem zincir --llm-kontrol-yok --tekrar 3 --etiket faz4
python -m planlayici.degerlendirme --set yorumlama2 --yontem zincir                   --tekrar 3 --etiket faz4

# Tablolar (Faz 3'ün sonuç dosyaları da aynı sonuclar/ klasöründe olmalı):
python -m planlayici.degerlendirme.rapor --etiket faz3,faz4 --model-kiyasi --cikti faz4_modeller.md
python -m planlayici.degerlendirme.rapor --etiket faz4 --tekrarli --bolum 2 --model qwen3.5:9b --cikti faz4_bolum2.md
```

Her set kendi bölüm verisiyle koşulur (`yorumlama2` ve `senaryo2` → `veriler/ikinci_bolum.json`);
sonuç dosyasında `ayarlar.veri` hangi verinin kullanıldığını gösterir.

## Önceden bilinen sınırlar

- **Setler bağımsız değil.** İkinci bölümün verisini, setlerini ve etiketlerini istemleri ayarlayan
  araç (Claude Code) yazdı; ekipten biri etiketleri henüz gözden geçirmedi. Etiketler çözücüyle
  sınanıyor ama istek ile altın koşulun anlamca örtüşmesini ancak bir insan denetleyebilir.
- **Küçük setler.** Yorumlama seti 2'de bir istek oranın 0,05'i; senaryo seti 2'de çözülebilir ya da
  çözülemez grubunda bir senaryo 0,33'ü. Bölümler ve modeller arasındaki farklar bu ölçekte okunmalı.
- **İstemler qwen3.5:9b ile ayarlandı.** Diğer modeller için ayar yapılmadı. Küçük modellerin düşük
  çıkması kısmen bundan olabilir; sonuç "model X yetersiz" değil, "bu istemlerle model X" diye okunmalı.
- Düşünme bütün modellerde kapalı. Düşünmenin küçük modellere katkısı ölçülmüyor.
- İki bölüm de küçük ve kurgusal (40 ve 50 ders saati). Gerçek bir fakültenin ölçeği denenmiyor.
- Yeni cümle kalıplarına genelleme kısmen ölçülüyor (yukarıda, "Benzerlik ve sızıntı").
- Ölçümlerden önce üç yeni model, bölüm 2 verisiyle ve setlerde olmayan iki uydurma istekle bir kez
  denendi (duman testi). Üçü de zincirde uçtan uca çalıştı ve geçerli program verdi. 2b "salı
  sabahları"nı yalnızca 9–10 saatleri diye çıkardı ve "B-201'de yapılsın" isteğini tercih saydı;
  4b ve gemma4:12b ikisini de 9–12 ve zorunlu diye çıkardı. Sadece LLM'in programı üçünde de geçersizdi
  (2b 2 atama, 4b 38 atama, gemma4:12b 50 atama ve 2 temel kural ihlali). gemma4:12b en yavaşıydı:
  zincir 33 sn, sadece LLM 75 sn (ilk çağrı modelin yüklenmesini de içeriyor). Bu deneme hiçbir ayarı
  değiştirmedi.

## Sonuçlar

7 Aralık 2026, 18:53–20:27. Bütün koşular `f9329de`'de, çalışma ağacında değişiklik yokken ve istem
`ca80d8a1cf` ile koşuldu. Plandaki 108 koşunun hepsi tamamlandı: altyapı hatası çıkmadı, hiçbir koşu
atılmadı ya da yeniden koşulmadı. Altın yöntem bölüm 2'nin etiketlerini üç tekrarda da doğruladı.
qwen3.5:9b'nin bölüm 1 sayıları Faz 3'ün koşularından (`faz3`). Ölçüm sürerken aynı makinede başka
dallarda kod yazıldı ve testler koştu; süreler bundan biraz etkilenmiş olabilir, doğruluk ölçütlerinin
etkilenmesi beklenmez.

### Tablolar

Tablolar yukarıdaki iki rapor komutunun çıktısından derlendi (ortalama ± örneklem standart sapması,
n = 3). Sapması 0 olan yerlerde ± yazılmadı; tam tablolar komutlarla yeniden üretilir. "Kapalı / açık"
öz-kontrolün iki ayarı.

**Genelleme: qwen3.5:9b iki bölümde**

| Ölçüt | Bölüm 1 (Faz 3) | Bölüm 2 |
|---|---|---|
| Yorumlama tam eşleşme, kapalı / açık | 0.95 / 0.94 ± 0.01 | **0.55** / 0.62 ± 0.03 |
| Yorumlama mikro F1, kapalı / açık | 0.97 / 0.96 ± 0.01 | 0.63 / 0.70 ± 0.03 |
| Tam uyumlu program, zincir kapalı / açık | 0.75 / 1.00 | 1.00 / 1.00 |
| Doğru çelişki kümesi, zincir kapalı / açık | 1.00 / 1.00 | 0.67 / 0.67 |
| Tam uyumlu program, sadece LLM | 0.00 | 0.00 |
| Çözülemezde yine de program verme, sadece LLM (düşük iyi) | 0.50 | 0.67 |
| Süre (sn / senaryo): zincir kapalı / açık / sadece LLM | 6.0 ± 1.7 / 16.4 ± 1.9 / 23.6 ± 0.2 | 7.0 / 17.9 ± 5.6 / 6.6 ± 0.9 |
| LLM çağrısı / senaryo: zincir kapalı / açık | 3.9 / 10.5 ± 0.5 | 5.8 ± 0.1 / 10.9 ± 0.2 |

Bölüm 2'de senaryo bazında (başarılı tekrar / 3; iki öz-kontrol ayarında aynı): ES1 ve ES2'de "çözüm
yok" ve doğru küme 3/3; ES3'te "çözüm yok" 3/3 ama küme 0/3; ES4, ES5 ve ES6 tam uyumlu 3/3. Sadece LLM
çözülebilir senaryoların hiçbirinde tam uyumlu program vermedi; ES1'de üç tekrarda da "çözüm yok" dedi,
ES2 ve ES3'te program uydurdu.

**Model kıyası, bölüm 1** (40 istek, 8 senaryo)

| Ölçüt | qwen3.5:2b | qwen3.5:4b | qwen3.5:9b (Faz 3) | gemma4:12b |
|---|---|---|---|---|
| Yorumlama tam eşleşme, kapalı / açık | 0.42 / 0.42 | 0.90 / 0.82 ± 0.05 | 0.95 / 0.94 ± 0.01 | **0.97 / 0.97** |
| Yorumlama mikro F1, kapalı / açık | 0.48 / 0.48 | 0.93 / 0.83 ± 0.07 | 0.97 / 0.96 ± 0.01 | 0.99 / 0.99 |
| Tam uyumlu program, zincir kapalı / açık | 0.25 / 0.25 | 1.00 / 0.83 ± 0.29 | 0.75 / 1.00 | 1.00 / 1.00 |
| Doğru çelişki kümesi, zincir kapalı / açık | 0.00 / 0.00 | 1.00 / 0.75 | 1.00 / 1.00 | 1.00 / 1.00 |
| Çözülemezde yine de program verme, zincir kapalı / açık (düşük iyi) | 0.75 / 0.75 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 |
| Tam uyumlu program, sadece LLM | 0.00 | 0.00 | 0.00 | 0.00 |
| Çözülemezde yine de program verme, sadece LLM (düşük iyi) | 1.00 | 1.00 | 0.50 | 0.25 |
| Süre, yorumlama (sn / istek), kapalı / açık | 0.6 / 0.8 | 0.8 / 7.6 ± 1.6 | 1.2 / 11.2 ± 0.7 | 0.7 / 1.4 |
| Süre, senaryo (sn): zincir kapalı / açık / sadece LLM | 5.3 / 5.8 / 7.3 ± 0.2 | 3.8 ± 0.1 / 19.9 ± 1.7 / 6.9 ± 0.1 | 6.0 ± 1.7 / 16.4 ± 1.9 / 23.6 ± 0.2 | 3.7 ± 0.4 / 5.5 / 6.2 ± 0.4 |
| Uzunluk sınırında kesilen LLM cevabı (15 koşu, toplam) | 3 | 10 | 17 | 0 |

**Model kıyası, bölüm 2** (20 istek, 6 senaryo)

| Ölçüt | qwen3.5:2b | qwen3.5:4b | qwen3.5:9b | gemma4:12b |
|---|---|---|---|---|
| Yorumlama tam eşleşme, kapalı / açık | 0.25 / 0.25 | 0.90 / 0.78 ± 0.06 | 0.55 / 0.62 ± 0.03 | **0.95 / 0.95** |
| Yorumlama mikro F1, kapalı / açık | 0.26 / 0.26 | 0.94 / 0.82 ± 0.01 | 0.63 / 0.70 ± 0.03 | 0.98 / 0.98 |
| Tam uyumlu program, zincir kapalı / açık | 0.67 / 0.67 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| Doğru çelişki kümesi, zincir kapalı / açık | 0.00 / 0.00 | 1.00 / 0.56 ± 0.38 | 0.67 / 0.67 | 1.00 / 1.00 |
| Çözülemezde yine de program verme, zincir kapalı / açık (düşük iyi) | 1.00 / 1.00 | 0.00 / 0.22 ± 0.19 | 0.00 / 0.00 | 0.00 / 0.00 |
| Tam uyumlu program, sadece LLM | 0.00 | 0.00 | 0.00 | 0.00 |
| Çözülemezde yine de program verme, sadece LLM (düşük iyi) | 1.00 | 1.00 | 0.67 | 0.67 |
| Süre, yorumlama (sn / istek), kapalı / açık | 0.9 / 1.0 | 0.9 / 5.6 ± 1.2 | 2.0 / 4.6 ± 1.5 | 0.8 / 1.4 |
| Süre, senaryo (sn): zincir kapalı / açık / sadece LLM | 2.8 / 3.4 / 4.7 ± 0.1 | 4.3 / 16.9 ± 3.8 / 5.3 | 7.0 / 17.9 ± 5.6 / 6.6 ± 0.9 | 3.9 ± 0.1 / 6.3 ± 0.3 / 8.8 |
| Uzunluk sınırında kesilen LLM cevabı (15 koşu, toplam) | 0 | 4 | 3 | 0 |

**Sadece LLM'in programları** ("çözüm yok" dediği koşular hariç; bölüm 1 / bölüm 2)

| | qwen3.5:2b | qwen3.5:4b | qwen3.5:9b | gemma4:12b |
|---|---|---|---|---|
| Verilen program | 18 / 18 | 24 / 18 | 18 / 15 | 15 / 15 |
| Temel kurallara uyan | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Ortalama atama (gereken: 40 / 50 ders saati) | 18.1 / 17.6 | 27.9 / 22.3 | 30.2 / 19.6 | 39.8 / 50.0 |
| Program başına temel kural ihlali | 15.8 / 25.8 | 17.6 / 26.4 | 26.5 / 26.5 | 5.4 / 6.1 |

Zincirin verdiği 205 programın (dört model, iki bölüm, iki öz-kontrol ayarı) hepsi temel kurallara
uydu.

### Bulgular

1. **İkinci bölümde qwen3.5:9b'nin yorumlaması belirgin düştü (0,95 → 0,55); düşüşün çoğu tek bir
   hatadan.** Öz-kontrol kapalıyken bölüm 2'de yanlış olan 9 isteğin 5'i (EY04, EY07, EY10, EY16, EY17;
   8 koşul) boş kaldı. Model kimliği başı kırpılmış yazdı (EH7 yerine H7, EG4 yerine G4; EH5 ve EH8 için
   de aynı). Doğrulayıcı "hoca 'H7' bölümde yok" diye geri bildirim verdi. Bölüm verisi istemde olduğu
   halde model üç denemede de aynı kimliği yazdı ve koşul atıldı. Bu koşulların kimlik dışındaki
   alanlarının doğru olup olmadığını sonuç dosyası göstermiyor. Kalan dört hata:
   - EY01: "Aydın Hoca" için yanlış hoca (EH1 yerine EH7); öz-kontrol açıkken 3/3 düzeldi.
   - EY02: 2 yerine 4 saatlik blok; öz-kontrolle 1/3 düzeldi.
   - EY19: yanlış ders (EEM105 yerine EEM205).
   - EY18: izin cümlesinden ("sabaha konmasa da olur") fazladan bir tercih. Bölüm 1'deki Y33'ün
     paralel biçimi; Y33 ve EY18'i dört model de bütün koşularda yanlış çıkardı.
2. **Senaryolarda bu düşüş görünmedi; bu iyimser bir görüntü.** Zincir bölüm 2'de bütün çözülebilir
   senaryolarda tam uyumlu program verdi (1,00). Aynı kimlik hatası senaryo setinde her koşuda iki
   koşulda çıktı ve ikisi de atıldı:
   - ES1'in ilk isteği ("Orhan Hoca salı günleri gelemiyor") çelişkiyle ilgisizdi.
   - ES5'teki "Orhan Hoca günde en fazla 3 saat ders versin" koşulunu çözücünün programı şans eseri
     sağladı.

   Atılan koşul uyarı olarak bildiriliyor, sessizce kaybolmuyor; ama program o koşul gözetilmeden
   kuruldu. Bölüm 2'de zincirin güvenilirliğini yorumlama sonucu (0,55) senaryo sonucundan (1,00) daha
   doğru gösteriyor. ES3'teki küme hatası kimlikle ilgisiz: çelişki doğru yerde bulundu ama çelişen
   koşullardan biri altından farklı saatlerle çıkarıldı.
3. **gemma4:12b iki bölümde de en iyisi.** İstemler qwen3.5:9b ile ayarlandığı halde yorumlamada 0,97
   ve 0,95 aldı; tek hatası iki sette de aynı izin cümlesi (Y33, EY18). Zincirde bütün senaryolar doğru
   (tam uyum ve çelişki kümesi 1,00); atılan koşul ve kesilen cevap yok. Öz-kontrol gemma4:12b'de hiçbir
   isteği reddetmedi: sonuç aynı, yorumlama süresi iki katı (0,7 → 1,4 sn / istek). En büyük model
   olduğu halde zincirde senaryo başına 3,7–6,3 sn ile en hızlılardan.
4. **qwen3.5:4b öz-kontrolsüz iyi, öz-kontrolle kötü.** Öz-kontrol kapalıyken iki bölümde de 0,90 aldı
   ve zincirde bütün senaryolar doğru çıktı; bölüm 2'de 9b'den iyi. Öz-kontrol açıkken:
   - Yorumlama 0,82 ve 0,78'e düştü.
   - Bölüm 1'de iki çözülebilir senaryo birer tekrarda bozuldu (S5'te program yok, S7'de tam uyum yok).
   - Bölüm 2'de çözülemez senaryoların 9 koşusunun 2'sinde program verildi; çelişki kümesi 0,56'ya indi.

   Nedeni: 4b'nin öz-kontrolü bölüm 1'de isteklerin 93/120'sini (%78) üç denemenin sonuna kadar
   reddetti. Her redden sonra model istekte olmayan koşullar ekledi (laboratuvar dersine derslik ve
   blok, "günde en çok 8 saat" gibi); fazladan koşul koşu başına 1,0'dan 8,7'ye çıktı. Senaryo başına
   süre de 4 sn'den 17–20 sn'ye çıktı.
5. **qwen3.5:2b zincirde de yetersiz ve zincirin güvencesinin sınırını gösteriyor.** Yorumlama 0,42 ve
   0,25. Çelişen koşulları yanlış ya da hiç çıkarmadığı için çözücü çelişki bulamıyor: zincir çözülemez
   senaryolarda da program verdi (bölüm 1'de 0,75, bölüm 2'de 1,00) ve çelişki kümesi hiç doğru
   çıkmadı. Bu programlar temel kurallara uyuyor ama altın zorunlu koşullara uyum 0,77 ve 0,78 (öteki
   modellerde 0,90–1,00). Zincirin "geçerli program" güvencesi yalnızca doğru anlaşılan koşullar için
   geçerli. 2b'nin öz-kontrolü hiçbir şeyi değiştirmedi: sonuçlar ve deneme sayıları iki ayarda birebir
   aynı.
6. **Sadece LLM hiçbir modelde ve bölümde geçerli program vermedi** (141 programın hiçbiri).
   gemma4:12b bütün saatleri yerleştiriyor ama program başına 5–6 temel kural ihlali var (çoğu uygun
   olmayan derslik ve derslik çakışması; hoca ve sınıf çakışmaları da var). qwen modellerinin
   programlarında ortalama atama sayısı gereken saatlerin %35–75'i kadar; en sık ihlal eksik ders
   saati. Çözülemez senaryolarda "çözüm yok" demeye en
   yakın yine gemma4:12b (program verme 0,25 ve 0,67). Zincirin sadece LLM'e üstünlüğü (Faz 3) iki
   bölümde ve dört modelde de sürüyor.
7. **Öz-kontrolün etkisi modele bağlı.** 9b'de küçük kazanç (bölüm 2'de 0,55 → 0,62; Faz 3'te S5'i
   düzeltmişti), 4b'de zarar, gemma4:12b ve 2b'de etki yok. Bedeli 4b ve 9b'de senaryo başına 10–16 sn;
   bu iki modelde uzunluk sınırında kesilen cevapların hepsi öz-kontrollü koşularda.
8. **Süre.** Öz-kontrol kapalı zincir dört modelde de senaryo başına 3–7 sn sürdü. qwen3.5:9b
   yorumlamada en yavaşı (istek başına 1,2–2,0 sn); bölüm 2'deki ek süre, kimlik hatasında yapılan üç
   denemeden.

### Beklentilerin kontrolü

| # | Beklenti (ölçümden önce yazıldı) | Sonuç |
|---|---|---|
| 1 | qwen3.5:9b'nin tam eşleşmesi bölüm 2'de bölüm 1'dekinden düşük çıkar | **Tuttu**, beklenenden büyük: 0,95 → 0,55 (öz-kontrol açık 0,94 → 0,62). Düşüşün çoğu kimlik kırpmasından (bulgu 1). |
| 2 | Zincirin programları temel kurallara uyar; tam uyum ve çelişki kümesi yorumlamayla birlikte düşer | **İlk kısım tuttu**: 205 programın hepsi geçerli. **İkinci kısım kısmen**: 2b'de hepsi birlikte düştü. 9b'de bölüm 2 yorumlaması 0,55'e inerken tam uyum 1,00 kaldı (bulgu 2), çelişki kümesi 0,67'ye indi. 4b'de yorumlama iki bölümde aynıyken öz-kontrolle senaryolar bozuldu. |
| 3 | Sadece LLM bölüm 2'de de geçerli program veremez | **Tuttu**: dört modelde de 66 programın hiçbiri geçerli değil. |
| 4 | Model küçüldükçe yorumlama düşer; en çok 2b'de | **Kısmen**: 2b iki bölümde de en düşük. Bölüm 1'de sıra boyla uyumlu (2b < 4b < 9b), bölüm 2'de değil (4b 0,90 > 9b 0,55). Başka aileden gemma4:12b ikisinde de en yüksek. |

### Sonradan yapılan analiz: atılan koşullar

Bu analiz ölçümden sonra, sonuçlara bakılarak yapıldı. Protokolde yoktu ve hiçbir ayarı değiştirmedi.
`python -m planlayici.degerlendirme.hatalar --atlanan --etiket faz3,faz4` zincir sonuçlarındaki
"Koşul atlandı" uyarılarını sayar. Bölümde olmayan bir kimlik, bölümdeki tek bir kimliğin sonuyla
örtüşüyorsa (EH7 yerine H7) "başı kırpılmış" sayılır.

Tabloda koşu başına atılan koşul sayısı var; parantez içinde başı kırpılmış kimlik yüzünden atılanlar.
İki öz-kontrol ayarı farklıysa "kapalı / açık" yazıldı.

| Model | Yorumlama, bölüm 1 | Senaryo, bölüm 1 | Yorumlama, bölüm 2 | Senaryo, bölüm 2 |
|---|---|---|---|---|
| qwen3.5:2b | 1.0 (0) | 1.0 (0) | 5.0 (4.0) | 1.3 / 1.0 (1.3 / 1.0) |
| qwen3.5:4b | 0 | 0 / 0.7 (0) | 0 | 0 / 0.7 (0) |
| qwen3.5:9b | 0 | 0 | 8.0 (8.0) | 2.0 (2.0) |
| gemma4:12b | 0 | 0 | 0 | 0 |

- Kimlik kırpması yalnızca bölüm 2'de ve yalnızca qwen3.5:9b ile 2b'de görüldü; 4b ve gemma4:12b'de
  hiç yok. Bölüm 1'in kimlikleri istem örnekleriyle aynı kalıpta (H1, G1) olduğu için bu hata orada
  ortaya çıkamaz.
- Olası bir açıklama: istemdeki örnekler bölüm 1'in kimliklerini kullanıyor ve model o kalıba uyuyor.
  Bu sınanmadı.
- Akla gelen çözümler (hiçbiri denenmedi):
  - doğrulayıcının geri bildiriminde en yakın geçerli kimliği önermek ("'H7' yok; 'EH7' mi?");
  - istem örneklerinde bölümden bağımsız kimlikler kullanmak;
  - sonu tek bir geçerli kimliğe uyan kimliği kodla düzeltmek.

  Hepsi istemi ya da doğrulayıcıyı değiştirir; bu fazda yapılmadı (kural 1). Denenecekse geliştirme
  setinde ayarlanıp yeni bir protokolle ölçülmeli. Şimdiki geliştirme seti bölüm 1'den olduğu için bu
  hatayı göstermiyor.

### Yorumlarken dikkat

- **Setler küçük.** Bölüm 2'de bir istek oranın 0,05'i, bir senaryo 0,33'ü. ± değerleri yalnızca
  tekrarlar arasındaki oynamayı gösteriyor. Set seçiminden gelen belirsizlik çok daha büyük: 20 istekte
  0,55 için standart hata kabaca ±0,11. 4b ile 9b arasındaki bölüm 2 farkı 7 istekten geliyor ve
  bunun 5'i tek bir hata türü.
- **Etiketler bağımsız değil.** Bölüm 2'nin setlerini ve etiketlerini istemleri ayarlayan araç yazdı;
  ekip henüz gözden geçirmedi. Y33 ve EY18'i dört model de bütün koşularda yanlış çıkardı. Bu izin
  cümlelerinin etiketi ("bu kısım için koşul yok") ekipçe gözden geçirilmeli.
- **İstemler qwen3.5:9b ile ayarlandı.** Buna rağmen gemma4:12b daha iyi çıktı. Diğer modeller için
  istem ayarı yapılsa sıralama değişebilir; sonuçlar "bu istemlerle model X" diye okunmalı.
- **"Büyük model daha iyi" sonucu bu verilerden çıkmıyor.** Bölüm 2'de 4b 9b'yi geçti; fark modele
  özgü bir davranıştan (kimlik kırpma) geliyor.
- Düşünme bütün modellerde kapalıydı; düşünmenin etkisi ölçülmedi.
- Süreler tek bir makinede, ölçüm sırasında başka işler de çalışırken alındı.
- Sonuç JSON'ları (`sonuclar/*_faz4_*.json`, 108 dosya) repoya girmiyor.

### Sonuç

- **Zincirin temel üstünlüğü genelleşiyor.** Dört model ve iki bölümde zincirin programlarının hepsi
  geçerli; sadece LLM'inkilerin hiçbiri geçerli değil.
- **İsteklere uyulması yorumlamaya bağlı** ve yorumlama modele ve bölüme göre çok değişiyor
  (0,25–0,97). Yorumlama kötüyse zincir yine geçerli bir program verir ama program isteklere
  uymayabilir; çelişki de kaçabilir (2b).
- qwen3.5:9b'nin ikinci bölümdeki düşüşü, istemlerin ilk bölüme bağımlı bir zaafını gösterdi (kimlik
  kırpma).
- **Bu istemlerle en iyi seçenek gemma4:12b**: iki bölümde de en doğru, öz-kontrole ihtiyaç duymuyor
  ve hızlı. Projede şimdiye kadar qwen3.5:9b kullanıldı. Varsayılan modelin değişip değişmeyeceği ve
  öz-kontrolün varsayılan olup olmayacağı ekibin kararı; bu fazda hiçbir varsayılan değiştirilmedi.
