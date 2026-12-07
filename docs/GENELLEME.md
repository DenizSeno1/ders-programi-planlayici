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

Ölçümden sonra eklenecek.
