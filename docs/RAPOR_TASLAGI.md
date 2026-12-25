# Rapor taslağı

**Çalışma başlığı:** Türkçe isteklerden ders programı: LLM ajanları ve kısıt programlama

**Ders:** Yapay Zekaya Giriş · **Dönem:** [EKİP] · **Danışman:** [EKİP]

**Ekip** (soyadına göre): Göktuğ Gezer, Furkan İşeri, Samet Karaca, Deniz Şenol

Bu taslak repodaki belgelerden derlendi. Sayılar ilgili belgelerin tablolarından alındı ve her
bölümde kaynağı gösterildi; sayı değişirse önce o belge düzeltilir. Ekip metni kendi cümleleriyle
yeniden yazmalı. **[EKİP]** işaretli yerler ekibin kararını ya da bilgisini ister.

- [EKİP] Dönem ve danışman (yukarıda)
- [EKİP] Raporun biçimi (sayfa sınırı, şablon, dil)
- [EKİP] Kaynakça APA 7 biçiminde (Ek B). Künyeler 8 ve 25 Aralık 2026'da yayıncı sayfası, DOI, bildiri
  kitabı ya da arXiv kaydından tek tek kontrol edildi; kontrolü ve biçim çevirisini bir yapay zekâ
  aracı (Claude Code) web aramasıyla yaptı. Teslimden önce biriniz bağlantıları açıp bakmalı; ders
  başka bir biçim (IEEE vb.) istiyorsa çevirin.

## Özet

Bölümlerde haftalık ders programı çoğunlukla elle hazırlanır ve hocaların, sınıfların istekleri
dağınık Türkçe cümlelerle gelir ("Ahmet Hoca cuma günleri gelemiyor"). Büyük dil modelleri (LLM)
bu cümleleri anlayabilir ama birbirine bağlı onlarca kısıtı aynı anda sağlayan bir programı
güvenilir biçimde kuramaz. Bu çalışmada iş ikiye bölündü: LLM ajanları Türkçe istekleri sabit bir
koşul şemasına çevirir, OR-Tools CP-SAT çözücüsü programı kurar. Çözüm yoksa çözücü birlikte
sağlanamayan en küçük koşul kümesini bulur, bir LLM ajanı bunu Türkçe açıklar ve uzlaşma önerir.
Sistem, programın tamamını LLM'e yazdıran bir yöntemle aynı yerel modelle (qwen3.5:9b) kıyaslandı.
Ölçümler önceden kaydedilmiş bir protokolle ve 3 tekrarla yapıldı. 40 isteklik test setinde istekler
%95 oranında altın koşullarla birebir eşleşti. Dört çözülebilir senaryoda zincirin verdiği 24 programın
(iki ayar × 3 tekrar) hepsi temel kurallara uydu; dört çözülemez senaryonun hepsinde çelişen koşullar
doğru bulundu. Sadece LLM'in verdiği 18 programın hiçbiri geçerli değildi. İkinci bir bölümde ve dört
yerel modelde (qwen3.5 2b, 4b, 9b ve gemma4:12b) de zincirin 205 programının hepsi geçerli, sadece
LLM'in 141 programının hiçbiri geçerli çıktı. Ancak isteklerin doğru uygulanması modele bağlı:
yorumlama doğruluğu 0,25 ile 0,97 arasında değişti ve qwen3.5:9b ikinci bölümde kimlikleri kırparak
0,55'e düştü. Sonradan eklenen ayrı bir ölçümde uzlaştırıcının önerileri çözücüyle sınandı: üç modelde
çözülemez senaryo koşularının 0,67–0,81'inde koşulu kaldırmadan, değiştirerek çözen bir öneri vardı ve
çelişkiyi gidermeyen öneriler ayıklandı. Setler küçük (3–7 senaryo) olduğundan güven aralıkları geniş:
sadece LLM hiçbir senaryoda zincirden iyi çıkmadı, ama tek tek kıyaslar istatistiksel olarak anlamlı
değil.

## 1. Giriş ve motivasyon

- **Problem.** Bir bölümün haftalık programı: dersler, hocalar, derslikler ve öğrenci grupları
  5 gün × 8 saatlik ızgaraya yerleştirilir. Temel kurallar (çakışma yok, derslik uygun, her ders
  saatini tam alır) her zaman geçerlidir; üstüne hocaların ve bölümün istekleri gelir.
- **Neden zor.** İstekler serbest Türkçe: "mümkünse", "kesinlikle", "öğleden sonra", "3'ten sonra"
  gibi ifadelerin kesin bir karşılığa çevrilmesi gerekir. Programın kendisi ise bir kısıt sağlama
  problemidir; ders sayısı arttıkça elle denemek zorlaşır.
- **Fikir.** LLM'in güçlü olduğu işi (dili anlamak) çözücünün güçlü olduğu işten (kısıtları kesin
  sağlamak) ayırmak. Aradaki sözleşme, pydantic ile tanımlı 7 tipli bir koşul şeması.
- **Katkılar**
  1. Türkçe istekleri koşul şemasına çeviren, şema ve referans denetimiyle kendini düzelten bir
     ajan zinciri ve CP-SAT modeli.
  2. Çözüm yoksa en küçük çelişki kümesi (çözücü), bunun Türkçe açıklaması ve uzlaşma önerileri
     (LLM); her öneri çözücüyle sınanıyor.
  3. İki kurgusal bölüm verisi, 40'ar isteklik geliştirme ve test setleri, ikinci bölüm için 20
     isteklik yorumlama seti ve 8 + 6 senaryo (beklenen çelişki kümeleriyle).
  4. Önceden kaydedilmiş protokollerle deneyler: zincir ile sadece LLM'in kıyası (Faz 3), ikinci
     bölüme genelleme ve dört yerel modelin kıyası (Faz 4), uzlaşma önerilerinin ölçümü.
  5. Açık kod: Windows, macOS ve Linux'ta tek komutla kurulum; tek komutla tekrarlanan deneyler;
     299 test (GitHub Actions'ta üç işletim sisteminde); sunum için HTML demo ve etkileşimli panel.

## 2. İlgili çalışmalar

Her başlık için kaynaklar. Künyeler ve bağlantılar Ek B'de.

- **Otomatik ders programı.** Üniversite ders programı problemi (UCTP) uzun süredir çalışılıyor.
  Genel bakış: Schaerf (1999); Burke ve Petrovic (2002). Karşılaştırmalı kıyas: İkinci Uluslararası
  Ders Programı Yarışması, ITC 2007 (McCollum vd., 2010). Bu çalışmalarda kısıtlar biçimsel olarak
  verilir; doğal dilden kısıt çıkarma konuları değildir.
- **Kısıt programlama ve çelişki açıklama.** CP-SAT, OR-Tools'un SAT tabanlı kısıt çözücüsü
  (Perron ve Didier, 2026; Perron vd., 2023). Çözümsüz bir kısıt kümesinde en küçük çelişen alt kümeyi silme
  yöntemiyle bulmak: Chinneck ve Dravnieks (1991). Tercihli açıklama: Junker (2004, QuickXplain).
- **Yeniden planlama.** Problem değişince ilk çözüme olabildiğince yakın yeni bir çözüm aramak (*minimal
  perturbation problem*) ders programında Müller, Rudová ve Barták (2005) ile Phillips vd. (2017)
  tarafından çalışıldı.
- **LLM ile optimizasyon modelleme.** Doğal dil tanımından optimizasyon modeli kurma: NL4Opt
  yarışması (Ramamonjison vd., 2022), OptiMUS (AhmadiTeshnizi vd., 2024), Chain-of-Experts (Xiao vd.,
  2024). Doğal dilden kısıt modeline: Tsouros vd. (2023). Bu çalışmalarda LLM çoğunlukla modelin
  kendisini (kod ya da matematiksel model) yazar.
- **LLM'lerin planlama sınırları.** LLM'ler tek başına planlama ve kısıt sağlamada zayıf: PlanBench
  (Valmeekam vd., 2023), TravelPlanner (Xie vd., 2024). LLM'i dış bir doğrulayıcıyla birlikte
  kullanma önerisi: LLM-Modulo (Kambhampati vd., 2024).
- **Yapılandırılmış çıktı.** JSON şemasıyla kısıtlı üretim (Willard ve Louf, 2023). Bu çalışmada
  Ollama'nın (Ollama, 2026) şema destekli çıktısı kullanıldı.

**Bu çalışmanın yeri.** LLM model ya da kod yazmıyor; sabit bir şemaya uygun koşul listesi üretiyor.
Bu sayede her koşul tek tek doğrulanabiliyor ve altın etiketle karşılaştırılabiliyor. Problem Türkçe
ve ders programına özgü; yerel, küçük modellerle (2B–12B) çalışılıyor. Çelişki açıklaması ve sadece
LLM kıyası aynı denetleyiciyle ölçülüyor.

## 3. Yöntem

Kaynak: [MIMARI.md](MIMARI.md), [KOSUL_SEMASI.md](KOSUL_SEMASI.md), `planlayici/cozucu/cpsat.py`.

### 3.1 Mimari

```mermaid
flowchart TD
    I["Türkçe istekler"] --> A["Ayrıştırıcı ajan (LLM)<br/>istek + bölüm verisi → koşul JSON'ı"]
    A --> D{"Doğrulayıcı<br/>şema · referans · LLM öz-kontrolü"}
    D -- "hata: geri bildirimle yeniden (en çok 3 deneme)" --> A
    D -- "geçerli koşullar" --> C["CP-SAT çözücü (LLM yok)<br/>temel kurallar + zorunlu koşullar kesin<br/>tercihler ağırlıklı ceza"]
    C -- "çözüm var" --> P["Haftalık program"]
    C -- "çözüm yok" --> K["Çelişki tespiti<br/>en küçük zorunlu koşul kümesi"]
    K --> U["Uzlaştırıcı ajan (LLM)<br/>Türkçe açıklama + öneriler"]
    U --> O["Öneri denetimi (çözücü)<br/>öneri uygulanınca program kuruluyor mu?"]
    I -.-> S["Kıyas: sadece LLM<br/>programın tamamını tek çağrıda yazar"]
    P --> V["Bağımsız denetleyici"]
    S --> V
```

Şekil 1. Zincir ve kıyas yöntemi. İki yöntemin programı da çözücüden bağımsız aynı denetleyiciyle
ölçülür.

### 3.2 Koşul şeması

| Tip | Anlamı | Örnek istek |
|---|---|---|
| `zaman_yasak` | Hedefin hiçbir dersi bu dilimlere konmaz | "Ahmet Hoca cuma günleri gelemiyor." |
| `zaman_zorunlu` | Hedefin tüm dersleri yalnızca bu dilimlerde olur | "2. sınıfların dersleri mümkünse sabah olsun." |
| `ders_blok` | Dersin işlendiği her gün tam N saat art arda | "Algoritma Analizi ikişer saat blok halinde işlensin." |
| `ders_derslik` | Dersin tüm saatleri bu derslikte | "Matematik I Amfi'de yapılsın." |
| `gunluk_max_saat` | Hoca ya da grubun bir günde en çok N saat dersi | "Ayşe Hoca günde en fazla 4 saat ders versin." |
| `bos_gun` | Hoca ya da grubun en az bir günü tamamen boş | "3. sınıfların bir günü boş olsun." |
| `ayni_gun_olmasin` | Listelenen derslerin hiçbir ikisi aynı gün olmaz | "Matematik I ile Fizik I aynı gün olmasın." |

- Her koşul **zorunlu** (sağlanmazsa çözüm yok) ya da **tercih** (1–10 ağırlıklı ceza).
- Hedef hoca ya da grupsa koşul onun bütün derslerine uygulanır.
- Kanonik yazım kuralları ("sabah" = 9–12, "3'ten sonra" = 15–16 ...) aynı anlamın hep aynı JSON'la
  yazılmasını sağlar; yorumlama doğruluğu buna göre ölçülür.

### 3.3 Ajanlar

- **Ayrıştırıcı.** İstek ve bölüm verisinin özetini (kimlik ↔ ad eşlemesi) alır, şemaya uygun JSON
  üretir. Az örnekli (few-shot) istem; örnekler deney setlerinden alınmaz (testle denetleniyor).
- **Doğrulayıcı.** Üç denetim: pydantic şeması, referanslar (olmayan hoca, bölünemeyen blok, türü
  uymayan derslik), isteğe bağlı LLM öz-kontrolü (koşul isteğin anlamını karşılıyor mu). Hata varsa
  ayrıştırıcıya geri bildirimle döner, en çok 3 deneme.
- **Uzlaştırıcı.** Çözüm yoksa çelişen koşulları alır, Türkçe açıklama ve 2-3 uzlaşma önerisi yazar.
  Her öneri çelişen kümedeki bir koşulda tek bir değişikliktir ve metnin yanında yapısal olarak da
  yazılır: koşulu gevşetmek (`degistir`, yeni hali JSON), tercihe çevirmek ya da kaldırmak. Kümede
  olmayan koşula dokunan, bölüm verisine uymayan ya da koşulu değiştirmeyen öneri geçersiz sayılır.
  Geçerli öneriyi çözücü dener (§3.4); panel sonucu rozetle gösterir, çözen öneriye "Uygula"
  düğmesi koyar. LLM cevap veremezse kural tabanlı yedek açıklama kullanılır. Faz 3 ve 4'te öneriler
  yalnızca metindi; yapısal öneri ve denetim sonradan eklendi (§5.8).
- Çerçeve (LangChain vb.) yok; zincir `boru_hatti.py`'de düz Python. LLM tek bir arayüzün arkasında
  (`mock` ya da OpenAI uyumlu sunucu, ör. Ollama).

### 3.4 CP-SAT modeli

- Değişkenler: `x[ders, gün, saat, derslik]` ikili; `y[ders, gün, saat]` = derslikler üzerinden toplam.
- Temel kurallar kesin kısıt: hoca, derslik ve grup başına bir dilimde en çok bir ders; derslik türü
  ve kapasitesi uygun; her ders haftalık saatini tam alır.
- Her kullanıcı koşulu için bir `e_i` değişkeni: koşulun kısıtları yalnızca `e_i` doğruysa geçerli.
  Zorunlu koşulda `e_i = 1`; tercihte amaç fonksiyonu sağlanmayan tercihlerin ağırlıklarını enazlar.
- Tek işçi ve sabit tohumla aynı bilgisayarda deterministik; süre sınırı 30 sn.
- **Çelişki tespiti.** Çözüm yoksa önce koşulsuz model denenir (koşulsuz da çözüm yoksa sorun bölüm
  verisindedir). Sonra silme yöntemi: zorunlu koşullar tek tek çıkarılır; çıkarınca çözüm bulunuyorsa
  koşul kümeye geri konur. Kalan küme en küçüktür (herhangi biri kaldırılırsa çözüm var).
- **Öneri denetimi.** Uzlaşma önerisi koşul listesine uygulanır ve yalnızca temel kurallarla zorunlu
  koşulların birlikte sağlanıp sağlanmadığına bakılır (tercih programı imkânsız kılmaz; 10 sn sınır).
  Sonuç `cozuyor`, `cozmuyor` ya da süre dolarsa `belirsiz`.
- **Panelde tercihe çevirme (`zorunlu_ipucu`).** Çelişen kümenin bir üyesi tercihe çevrilince arama,
  sağlanamayacak tercihi sağlamaya uğraşırken bazı senaryolarda 30 sn'yi dolduruyordu. Panel ve demo
  önce yalnız zorunlularla bir program bulup ipucu olarak veriyor ve zorunlularla birlikte tek başına
  bile sağlanamayan tercihi baştan "sağlanmadı" diye sabitliyor; en iyi tercih cezası değişmiyor.
  Deneyler bu adım olmadan yapıldı.
- **Program kalitesi (isteğe bağlı).** Çözüm bulunduktan sonra ikinci bir çözümde aynı dersi aynı
  derslikte ve toplu saatlerde işlemeye çalışır. Amaç `M × tercih cezası + kalite cezası`; kalite hiçbir
  tercihin önüne geçmez. Bkz. [PROGRAM_KALITESI.md](PROGRAM_KALITESI.md). Faz 3 ve 4 ölçümleri bu aşama
  olmadan yapıldı.
- **Önceki programı koruma (panelde).** Koşullar değişince eldeki programdan en az uzaklaşan program
  aranır: tercih cezası kötüleşmeden önce saati değişen, sonra yalnızca dersliği değişen ders sayısı
  enazlanır. Hazır programa istek eklenince LLM yalnızca yeni isteği okur.
- **En küçük gevşetme (panelde).** Çelişen her koşul için, öbür zorunlular aynen kalırken programı kurduran
  en küçük gevşetme ayrı bir en iyileme problemi olarak çözülür. Bu iki ekleme deneylerden sonra yapıldı;
  Bölüm 5'teki sayıları etkilemiyor. Tasarım ve ölçüm: [YENIDEN_PLANLAMA.md](YENIDEN_PLANLAMA.md).

### 3.5 Kıyas yöntemi: sadece LLM

Bölüm verisi, derslik tür ve kapasiteleri, temel kurallar ve istekler tek bir isteme konur; LLM
programın tamamını JSON olarak yazar. "Çözüm yok" deme seçeneği vardır (`cozum_var=false` ve
açıklama). Tek deneme, geri besleme yok.

## 4. Deney düzeni

### 4.1 Bölüm verileri

| | Bölüm 1 | Bölüm 2 |
|---|---|---|
| Bölüm | Bilgisayar Mühendisliği (örnek) | Elektrik-Elektronik Mühendisliği |
| Hoca / derslik / grup | 6 / 4 (1 lab) / 3 | 8 / 5 (2 lab) / 4 |
| Ders (lab dersi) | 14 (3) | 18 (4) |
| Haftalık ders saati | 40 | 50 |

İkisi de kurgusal; kişiler gerçek değil. Bölüm 2'nin kimlikleri bölüm 1'le hiç çakışmıyor.

### 4.2 Setler

| Set | Boyut | Kullanım |
|---|---|---|
| Geliştirme seti | 40 istek (16 kolay, 14 orta, 10 zor) | İstemler yalnızca bu sette ayarlandı |
| Test seti | 40 istek, aynı dağılım | İstemler bitince ölçüldü; Faz 3'te tekrarlandı |
| Senaryo seti | 8 senaryo (4 çözülebilir, 4 çözülemez) | Faz 3 |
| Yorumlama seti 2 | 20 istek (bölüm 2) | Faz 4, genelleme |
| Senaryo seti 2 | 6 senaryo (3 + 3, bölüm 2) | Faz 4, genelleme |

- Her istek için altın koşul listesi, her senaryo için beklenen sonuç ve çelişki kümesi var. Senaryo
  etiketleri çözücüyle sınandı (altın koşullarla çözülebilirde çözüm var, çözülemezde yok ve küme
  beklenenle aynı).
- Sızıntı denetimi: istemlerde hiçbir set cümlesinin dört kelimelik bir parçası geçmiyor; yeni setlerin
  geliştirme setine benzerliği 0,8'in altında (testlerle denetleniyor).

### 4.3 Ölçütler

| Ölçüt | Tanım |
|---|---|
| Yorumlama tam eşleşme (ana) | Üretilen koşul listesi altın listeyle kanonik olarak aynı |
| Mikro F1 | Koşul düzeyinde kesinlik ve duyarlılık |
| Anlamsal tam eşleşme (ikincil) | Koşulların çözücüye getirdiği kısıt aynı ([ANLAMSAL_METRIK.md](ANLAMSAL_METRIK.md)) |
| Tam uyumlu program | Çözülebilir senaryoda temel kurallar ve bütün zorunlu altın koşullar sağlanıyor |
| Çözülemezde program verme | Çözülemez senaryoda yine de program üretmek (düşük iyi) |
| Doğru çelişki kümesi | Bildirilen çelişen koşullar beklenen kümeyle aynı |
| Değiştirerek çözen koşu (§5.8) | Çözülemez senaryoda en az bir `degistir` önerisiyle temel kurallar ve zorunlu koşullar birlikte sağlanıyor |
| Süre, LLM çağrısı | Senaryo ya da istek başına |

Programlar çözücüden bağımsız bir denetleyiciyle ölçülür; çözücü kendini notlamaz.

### 4.4 Modeller ve ayarlar

- Ollama 0.40.21, RTX 5070 Ti 16 GB; sıcaklık 0, bağlam 8192, düşünme kapalı, JSON şeması zorunlu.
  Çözücü OR-Tools 9.15'in CP-SAT'ı (Perron ve Didier, 2026).
- Modeller: Qwen3.5 (Qwen Team, 2026) ve Gemma 4 (Gemma Team, 2026). Faz 3: qwen3.5:9b. Faz 4: ayrıca
  qwen3.5:2b, qwen3.5:4b ve gemma4:12b. İstemler yalnızca qwen3.5:9b ile ayarlandı.

### 4.5 Protokol

- Her deneyin ayarları, kuralları ve beklentileri ölçümden önce yazılıp commit'lendi
  ([ANA_DENEY.md](ANA_DENEY.md), [GENELLEME.md](GENELLEME.md)); sonuçlar belgelerin sonuna eklendi.
- Her ölçüm 3 tekrar; ortalama ± örneklem standart sapması. Hiçbir koşu atılmadı.
- Her sonuç dosyası model, istem sürümü, git commit'i ve çalışma ağacında değişiklik olup olmadığını
  kaydeder.
- Güven aralıkları ve kıyas testleri (§5.7) ölçümlerden sonra eklendi; yeni koşu yapılmadı. Uzlaşma
  önerilerinin ölçümü (§5.8) kendi ön kaydıyla yapıldı ([UZLASMA_DENETIMI.md](UZLASMA_DENETIMI.md)).

## 5. Sonuçlar

### 5.1 İstem geliştirme (Faz 2)

Kaynak: [YEREL_LLM.md](YEREL_LLM.md#denenen-modeller). qwen3.5:9b, test seti (40 istek), tam eşleşme:

| İstem | Düşünme kapalı, öz-kontrol kapalı | Düşünme kapalı, öz-kontrol açık | Düşünme açık, öz-kontrol açık |
|---|---|---|---|
| v0 | 36/40 | 36/40 | 39/40 |
| v2 | 38/40 | 39/40 | 37/40 |

- Düşünme açıkken örnek başına ~50 sn, kapalıyken 1,2 sn. Ana deneyde düşünme kapalı kullanıldı.
- Tek koşuluk ölçümler; Faz 3'teki tekrarlarda açık ayarın 39'u tekrarlanmadı (37, 38, 38).

### 5.2 Ana deney: zincir ve sadece LLM (Faz 3)

Kaynak: [ANA_DENEY.md](ANA_DENEY.md#sonuçlar). qwen3.5:9b, 3 tekrar, ortalama ± sapma:

| Ölçüt | Zincir, öz-kontrol kapalı | Zincir, öz-kontrol açık | Sadece LLM | Altın (üst sınır) |
|---|---|---|---|---|
| Yorumlama tam eşleşme (test seti) | 0.95 ± 0.00 | 0.94 ± 0.01 | – | – |
| Tam uyumlu program (çözülebilir) | 0.75 ± 0.00 | 1.00 ± 0.00 | 0.00 ± 0.00 | 1.00 ± 0.00 |
| Çözülemezde yine de program verme | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.50 ± 0.00 | 0.00 ± 0.00 |
| Doğru çelişki kümesi | 1.00 ± 0.00 | 1.00 ± 0.00 | – | 1.00 ± 0.00 |
| Süre (sn / senaryo) | 6.0 ± 1.7 | 16.4 ± 1.9 | 23.6 ± 0.2 | 0.2 ± 0.0 |
| LLM çağrısı / senaryo | 3.9 ± 0.0 | 10.5 ± 0.5 | 1.0 ± 0.0 | – |

```mermaid
xychart-beta
    title "Çözülebilir senaryolarda tam uyumlu program oranı (Faz 3)"
    x-axis ["Zincir, öz-kontrol kapalı", "Zincir, öz-kontrol açık", "Sadece LLM", "Altın"]
    y-axis "Oran" 0 --> 1
    bar [0.75, 1.00, 0.00, 1.00]
```

Şekil 2. 4 çözülebilir senaryo × 3 tekrar.

Bulgular:

1. **Sadece LLM'in verdiği 18 programın hiçbiri geçerli değil.** Saatler eksik ya da fazla; hoca,
   sınıf ve derslik çakışıyor. Zincirin 24 programının hepsi temel kurallara uydu (çözücü garanti
   ediyor).
2. **Çözülemez senaryoların hepsinde zincir "çözüm yok" dedi ve çelişen koşulları doğru buldu.** Sadece
   LLM dört çözülemez senaryonun ikisinde çakışmalı program uydurdu.
3. **Öz-kontrol tek bir senaryoda fark yarattı (S5).** Öz-kontrolsüz zincir "Elif Hoca perşembe
   öğleden sonra gelemiyor" isteğini yanlış saat aralığıyla çıkardı. Öz-kontrol bunu düzeltti ama
   çağrı sayısını 2,7 katına, süreyi 2,7 katına çıkardı ve yanlış alarm da verdi. Bu sette bir senaryo
   oranın 0,25'i.
4. **Sıcaklık 0'da öz-kontrolsüz zincir ve sadece LLM üç tekrarda birebir aynı sonucu verdi.**

Rapor için örnekler (ayrıntısı ANA_DENEY.md'de):

- **S7, sadece LLM:** 40 ders saati yerine 65 atama, 53 temel kural ihlali. Ayşe Hoca pazartesi,
  salı ve çarşamba 11:00'de aynı anda iki derste. Zincir aynı senaryoda üç tekrarda da tam uyumlu
  program verdi (aynı koşullarla kurulan program Şekil 4'te).
- **S4, uzlaştırıcı:** "Matematik I 4 saatlik tek blok olsun" ve "1. sınıf günde en fazla 3 saat ders
  görsün" birlikte sağlanamıyor. Zincir çelişen çifti doğru buldu; açıklama "4 saatlik bir ders bloğu,
  günlük maksimum 3 saat limitini aşar" diyor ve dersi 2 + 2 saate bölmeyi öneriyor. Faz 3'te öneri
  yalnızca metindi; uzlaşma ölçümünde qwen3.5:9b aynı öneriyi yapısal olarak da yazdı ve çözücü üç
  tekrarda da çözdüğünü doğruladı (§5.8).
- Şekil önerisi: `python -m planlayici.demo --senaryo S4 --altin --ac` ve
  `python -m planlayici.demo --senaryo S7 --kiyas --ac` sayfalarının ekran görüntüleri. Canlı koşuda
  sadece LLM'in sayıları modele ve koşuya göre değişiyor ([SUNUM_TASLAGI.md](SUNUM_TASLAGI.md)).

### 5.3 Genelleme: ikinci bölüm (Faz 4)

Kaynak: [GENELLEME.md](GENELLEME.md#sonuçlar). qwen3.5:9b, 3 tekrar; bölüm 1'in sayıları Faz 3'ten.
"Kapalı / açık" öz-kontrolün iki ayarı.

| Ölçüt | Bölüm 1 | Bölüm 2 |
|---|---|---|
| Yorumlama tam eşleşme, kapalı / açık | 0.95 / 0.94 | 0.55 / 0.62 |
| Tam uyumlu program, zincir kapalı / açık | 0.75 / 1.00 | 1.00 / 1.00 |
| Doğru çelişki kümesi, zincir kapalı / açık | 1.00 / 1.00 | 0.67 / 0.67 |
| Tam uyumlu program, sadece LLM | 0.00 | 0.00 |
| Çözülemezde yine de program verme, sadece LLM | 0.50 | 0.67 |

1. **Yorumlama ikinci bölümde belirgin düştü; düşüşün çoğu tek bir hatadan.** Model bölüm 2'nin
   kimliklerini başı kırpılmış yazdı (EH7 yerine H7). Doğrulayıcı "hoca 'H7' bölümde yok" diye geri
   bildirim verdi ama model üç denemede de düzeltmedi; 20 isteğin 5'i boş kaldı. Bu analiz ölçümden
   sonra yapıldı, protokolde yoktu. Olası neden istem örneklerinin bölüm 1'in kimliklerini kullanması;
   sınanmadı. Geliştirme seti tek bölümden olduğu için bu zaaf istem ayarında görünmedi.
2. **Senaryo sonuçları bu düşüşü göstermiyor.** Senaryolarda atılan iki koşuldan biri çelişkiyle
   ilgisizdi, öbürünü çözücünün programı şans eseri sağladı. Bölüm 2 için yorumlama sonucu daha doğru
   bir gösterge.
3. **Önceden yazılan dört beklenti:**
   - bölüm 2'de yorumlamanın düşmesi: tuttu, beklenenden büyük;
   - zincirin programlarının geçerli olması: tuttu; tam uyum ve çelişki kümesinin yorumlamayla birlikte
     düşmesi: kısmen;
   - sadece LLM'in bölüm 2'de de geçerli program verememesi: tuttu;
   - model küçüldükçe yorumlamanın düşmesi: kısmen (bölüm 2'de 4b, 9b'yi geçti).

### 5.4 Model kıyası (Faz 4)

Kaynak: [GENELLEME.md](GENELLEME.md#sonuçlar). Aynı istemler (qwen3.5:9b ile ayarlandı), 3 tekrar.
Değerler öz-kontrol kapalıyken; açıkken farklıysa parantez içinde. B1 / B2: bölüm 1 / bölüm 2.

| Ölçüt | qwen3.5:2b | qwen3.5:4b | qwen3.5:9b | gemma4:12b |
|---|---|---|---|---|
| Yorumlama tam eşleşme, B1 | 0.42 | 0.90 (0.82) | 0.95 (0.94) | 0.97 |
| Yorumlama tam eşleşme, B2 | 0.25 | 0.90 (0.78) | 0.55 (0.62) | 0.95 |
| Tam uyumlu program, B1 / B2 | 0.25 / 0.67 | 1.00 / 1.00 (0.83 / 1.00) | 0.75 / 1.00 (1.00 / 1.00) | 1.00 / 1.00 |
| Doğru çelişki kümesi, B1 / B2 | 0.00 / 0.00 | 1.00 / 1.00 (0.75 / 0.56) | 1.00 / 0.67 | 1.00 / 1.00 |
| Zincir çözülemezde program verdi, B1 / B2 (düşük iyi) | 0.75 / 1.00 | 0.00 / 0.00 (0.00 / 0.22) | 0.00 / 0.00 | 0.00 / 0.00 |
| Sadece LLM: geçerli / verilen program | 0 / 36 | 0 / 42 | 0 / 33 | 0 / 30 |
| Süre, zincir (sn / senaryo), B1 / B2 | 5.3 / 2.8 | 3.8 / 4.3 (19.9 / 16.9) | 6.0 / 7.0 (16.4 / 17.9) | 3.7 / 3.9 (5.5 / 6.3) |

```mermaid
xychart-beta
    title "Yorumlama tam eşleşme, öz-kontrol kapalı (Faz 4)"
    x-axis ["2b B1", "2b B2", "4b B1", "4b B2", "9b B1", "9b B2", "gemma B1", "gemma B2"]
    y-axis "Oran" 0 --> 1
    bar [0.42, 0.25, 0.90, 0.90, 0.95, 0.55, 0.97, 0.95]
```

Şekil 3. Bölüm 1'de 40, bölüm 2'de 20 istek; üç tekrarda da aynı.

Bulgular:

1. **gemma4:12b iki bölümde de en iyisi**, istemler onunla ayarlanmadığı halde. Tek hatası iki sette
   de aynı izin cümlesi (Y33 ve EY18: "X sabaha konmasa da olur; ama Y kesinlikle ... olmalı"). Etiket
   yalnızca ikinci yarıyı koşula çeviriyor; ilk yarı bir izin bildiriyor, bir şey istemiyor. Dört model
   de bütün koşularda bu iki isteğe fazladan bir tercih ekledi, ama tercihin yönü modelden modele ters
   ("sabah olsun" ya da "sabah olmasın"; gemma4:12b iki sette iki ayrı yönde). Etiket olduğu gibi
   bırakıldı (8 Aralık 2026): sonuçlar görüldükten sonra seçilecek bir yön, etiketi ölçülen modellere
   göre ayarlamak olurdu. Öteki seçeneklerin hiçbirinde modellerin sıralaması tersine dönmüyor; sayılara
   etkileri: [ETIKET_KONTROLU.md](ETIKET_KONTROLU.md#karar-y33-ve-ey18). Öz-kontrol gemma4:12b'de hiçbir
   isteği reddetmedi.
2. **Model boyutu tek başına belirleyici değil.** 2b her yerde en düşük; ama bölüm 2'de 4b 9b'yi geçti.
   Kimlik kırpma 9b'ye (ve 2b'ye) özgü; 4b ve gemma4:12b'de hiç görülmedi.
3. **Kötü yorumlamada zincirin güvencesi daralıyor.** 2b ile zincirin programları temel kurallara uyuyor
   ama çelişkiler kaçıyor: zincir çözülemez senaryolarda da program verdi, çelişki kümesi hiç doğru
   çıkmadı. Programların altın zorunlu koşullara uyumu ortalama 0,77–0,78 (öteki modellerde 0,90–1,00).
4. **Öz-kontrolün etkisi modele bağlı.** 9b'de küçük kazanç, 4b'de zarar, gemma4:12b ve 2b'de etki yok.
   4b'nin öz-kontrolü bölüm 1'de isteklerin %78'ini üç denemenin sonuna kadar reddetti; her redden sonra
   model istekte olmayan koşullar ekledi.
5. **Sadece LLM hiçbir modelde geçerli program vermedi** (141 programın hiçbiri). gemma4:12b bütün
   saatleri yerleştirdi ama program başına 5–6 temel kural ihlali yaptı (çoğu uygun olmayan derslik ve
   derslik çakışması); qwen modellerinin programları eksik.

### 5.5 Program kalitesi

Kaynak: [PROGRAM_KALITESI.md](PROGRAM_KALITESI.md). LLM'siz, altın koşullarla 29 çözülebilir vaka
(iki bölüm; senaryolar ve rastgele koşul kümeleri):

| | Kalite aşaması kapalı | Açık (15 sn sınır) |
|---|---|---|
| Kalite cezası (program başına) | 34–59 | 27 vakada 0, 2 vakada 1 |
| Tercih cezası | 0 | 0 |
| Süre (vaka başına) | 0,1 sn | ortalama 0,6–2,2 sn, en çok 5,5 sn |

Yan etki: sınıfların gün içindeki boşlukları azaldı ama 5 vakada bir sınıfın bir günü 7 saate çıktı
(kapalıyken en çok 6). Ceza ağırlıkları keyfî ve süre sınırı senaryo vakalarına bakılarak seçildi.

Şekil 4'te S7'nin koşullarıyla kurulan bir program var. Faz 3'te zincir bu senaryonun dört koşulunu
altı koşunun hepsinde (iki öz-kontrol ayarı × üç tekrar) altınla aynı çıkardı ve altısında da aynı
program çıktı. Faz 3 ölçümleri kalite aşaması kapalıyken yapıldı; o program dersleri güne dağıtıyordu:
Programlamaya Giriş üç ayrı günde birer saat, Matematik I'in dört saati üç güne bölünmüş (kalite cezası
44; 38'i tek saatlik parça). Şekil 4 aynı koşullarla kalite aşaması açıkken kuruldu: ceza 0, süre 0,4 sn.

| Saat | Pazartesi | Salı | Çarşamba | Perşembe | Cuma |
|---|---|---|---|---|---|
| 09:00 | BMT205 (D101) |  |  | FIZ101 (D101) |  |
| 10:00 | BMT205 (D101) |  | BMT103 (LAB1) | FIZ101 (D101) |  |
| 11:00 | BMT205 (D101) |  | BMT103 (LAB1) | FIZ101 (D101)<br>BMT307 (AMFI) |  |
| 12:00 | BMT105 (AMFI) |  | BMT301 (D101) | BMT307 (AMFI) | BMT201 (D101) |
| 13:00 | BMT105 (AMFI) |  | BMT301 (D101) | BMT307 (AMFI) | BMT201 (D101) |
| 14:00 | BMT101 (AMFI) | MAT201 (D101)<br>BMT303 (D102) | MAT101 (AMFI)<br>BMT301 (D101) | BMT207 (AMFI)<br>BMT305 (LAB1) | BMT201 (D101) |
| 15:00 | BMT101 (AMFI) | MAT201 (D101)<br>BMT303 (D102) | MAT101 (AMFI)<br>BMT301 (D101) | BMT207 (AMFI)<br>BMT305 (LAB1) | MAT101 (AMFI)<br>BMT203 (LAB1) |
| 16:00 | BMT101 (AMFI) | MAT201 (D101)<br>BMT303 (D102) |  | BMT207 (AMFI) | MAT101 (AMFI)<br>BMT203 (LAB1) |

Şekil 4. S7: "Veri Yapıları D-101'de, Matematik I Amfi'de, Veritabanı Sistemleri D-102'de olsun; Emre
Bey salı gelemiyor." Hücrede ders kodu ve derslik. 1. sınıf: BMT101 Programlamaya Giriş, BMT103
Programlama Laboratuvarı, BMT105 Bilgisayar Mühendisliğine Giriş, FIZ101 Fizik I, MAT101 Matematik I.
2. sınıf: BMT201 Veri Yapıları, BMT203 Veri Yapıları Laboratuvarı, BMT205 Sayısal Tasarım, BMT207
Olasılık ve İstatistik, MAT201 Diferansiyel Denklemler. 3. sınıf: BMT301 Algoritma Analizi, BMT303
Veritabanı Sistemleri, BMT305 Veritabanı Laboratuvarı, BMT307 Yapay Zekaya Giriş. Emre Bey'in dersleri
BMT103, BMT203 ve BMT305. Aynı sayfa: `python -m planlayici.demo --senaryo S7 --altin --ac`.

### 5.6 Anlamsal ölçüt

Kaynak: [ANLAMSAL_METRIK.md](ANLAMSAL_METRIK.md). Faz 3'te kanonik ve anlamsal tam eşleşme neredeyse
aynı: öz-kontrol kapalı 0.95 / 0.95, açık 0.94 / 0.95. Fark yalnızca Y34'ün bir koşusunda (bütün gün
`null` yerine 9–16 tek tek yazılmış). Faz 4'te de iki ölçüt yalnızca iki satırda ayrılıyor: 2b'de
Y20 (0.42 → 0.45) ve 4b öz-kontrol açıkken EY11'in bir koşusu (0.78 → 0.80). Kanonik doğru olup anlamca
yanlış çıkan örnek yok ve modellerin sıralaması değişmiyor: Faz 4'teki farklar gösterimden değil, anlam
hatalarından geliyor.

### 5.7 Belirsizlik (sonradan eklenen analiz)

Kaynak: [BELIRSIZLIK.md](BELIRSIZLIK.md). ± değerleri yalnızca tekrarlar arası oynamayı gösterir;
sıcaklık 0'da çoğu 0.00'dır. Asıl belirsizlik az sayıda istek ve senaryodan gelir. Kayıtlı sonuçlara
Wilson %95 aralığı (n = farklı istek ya da senaryo sayısı, koşu sayısı değil) ve birim bazında kesin
McNemar testi eklendi; yeni ölçüm yapılmadı. Öz-kontrol kapalı:

| Ölçüt (n) | qwen3.5:2b | qwen3.5:4b | qwen3.5:9b | gemma4:12b |
|---|---|---|---|---|
| Yorumlama tam eşleşme, B1 (40 istek) | 0.42 [0.29–0.58] | 0.90 [0.77–0.96] | 0.95 [0.83–0.99] | 0.97 [0.87–1.00] |
| Yorumlama tam eşleşme, B2 (20 istek) | 0.25 [0.11–0.47] | 0.90 [0.70–0.97] | 0.55 [0.34–0.74] | 0.95 [0.76–0.99] |
| Tam uyumlu program, zincir, B1 (4 senaryo) | 0.25 [0.05–0.70] | 1.00 [0.51–1.00] | 0.75 [0.30–0.95] | 1.00 [0.51–1.00] |
| Tam uyumlu program, sadece LLM, B1 (4 senaryo) | 0.00 [0.00–0.49] | 0.00 [0.00–0.49] | 0.00 [0.00–0.49] | 0.00 [0.00–0.49] |
| Doğru çelişki kümesi, zincir, B1 (4 senaryo) | 0.00 [0.00–0.49] | 1.00 [0.51–1.00] | 1.00 [0.51–1.00] | 1.00 [0.51–1.00] |

1. **Zincir ile sadece LLM'in farkı her kıyasta aynı yönde ama tek tek anlamlı değil.** Hiçbir modelde
   ve senaryoda sadece LLM zincirden iyi çıkmadı. Ancak 4 ve 3 senaryoyla ulaşılabilecek en küçük p
   0.125 ve 0.25; hiçbir kıyas %5 düzeyine inmiyor. İddia "bu senaryolarda zincir her seferinde daha
   iyiydi" diye okunmalı.
2. **Zincirin 205 programının geçerliliği bir tahmin değil, güvence:** CP-SAT temel kuralları kesin
   kısıt olarak uygular. Aralık verilmez; ölçülmesi gereken isteklerin doğru uygulanmasıdır.
3. **Yorumlamada** gemma4:12b ile qwen3.5:9b bölüm 1'de ayırt edilemiyor (p = 1.000); qwen3.5:2b üç
   modelden de kötü (p < 0.001). Bölüm 2'de qwen3.5:9b'nin düşüşü gemma4:12b'ye göre p = 0.008,
   qwen3.5:4b'ye göre p = 0.016: %5 düzeyinde anlamlı ama 14 testin Bonferroni eşiğini (0.0036)
   geçmiyor.

### 5.8 Uzlaşma önerileri

Kaynak: [UZLASMA_DENETIMI.md](UZLASMA_DENETIMI.md). Faz 3 ve 4'ten sonra, kendi ön kaydıyla yapılan
ayrı bir ölçüm. Uzlaştırıcının her önerisi yapısal olarak da yazılıyor ve çözücü onu deniyor (§3.3,
§3.4). Test seti ana deneyin 7 çözülemez senaryosu (S1–S4, ES1–ES3); yorumlama hatası karışmasın diye
altın koşullar kullanıldı. 4 model × 3 tekrar. İstem yalnızca bu ölçüm için yazılan 5 senaryoluk bir
geliştirme setinde ayarlandı; test seti bir kez koşuldu.

Tercihe çevirme ve kapatma çelişen kümenin bir üyesini fiilen kaldırır, tek çelişkide tanım gereği
çözer. İsteği kısmen koruyan tek eylem değiştirme olduğu için ana ölçüt **değiştirerek çözen koşu**:
en az bir değiştirme önerisinin çözdüğü koşuların oranı (Wilson %95, n = 7 senaryo).

| Ölçüt | qwen3.5:2b | qwen3.5:4b | qwen3.5:9b | gemma4:12b |
|---|---|---|---|---|
| Değiştirerek çözen koşu | 0.14 [0.03–0.51] | 0.67 [0.32–0.89] | 0.81 [0.44–0.96] | 0.71 [0.36–0.92] |
| Değiştirme önerisi: çözen / önerilen | 3/11 | 16/30 | 19/22 | 17/24 |
| Tercihe çevirme ve kapatma: çözen / önerilen | 28/28 | 32/32 | 38/38 | 33/33 |
| Geçerli yapı / öneri | 34/39 | 57/62 | 57/60 | 53/57 |
| Yedeğe düşen koşu (21 koşuda) | 5 | 0 | 1 | 0 |
| LLM süresi (sn / koşu) | 8.5 | 3.4 | 7.9 | 2.9 |

1. **Denetim, makul görünen ama çelişkiyi gidermeyen önerileri ayıklıyor.** Değiştirme önerilerinden
   3'ü (gemma4:12b), 9'u (qwen3.5:4b) ve 3'ü (qwen3.5:2b) geçerli bir koşuldu ama çözücü onunla da
   program kuramadı. Örnek: gemma4:12b S2'de üç tekrarda da 3. sınıfın okula gelebildiği günleri
   artırmayı önerdi; S2'deki çelişki bununla kalkmıyor. Faz 3'te qwen3.5:9b'nin metin önerilerinde
   okuyarak fark edilen hata da bu türdendi (§6). Bu öneriler artık ✗ ile gösteriliyor.
2. **Üç modelde koşuların üçte ikisinden fazlasında değiştirerek çözen bir öneri var; qwen3.5:2b'de
   0.14.** 7 senaryoyla aralıklar geniş, ilk üç model ayırt edilemiyor (keşif amaçlı kesin McNemar,
   en küçük p = 0.062, qwen3.5:2b ile qwen3.5:9b arasında).
3. **Geçersiz önerilerin çoğunda metin bir değişiklik anlatıyor ama yazılan koşul eskisinin aynısı**
   (17 geçersiz önerinin 12'si; sonradan yapılan gözlem). qwen3.5:2b'nin 21 cevabından 5'i uzunluk
   sınırında kesildi ve uzlaştırıcı kural tabanlı açıklamaya düştü.
4. Tercihe çevirme ve kapatma önerilerinin hepsi çözdü (131/131), önceden beklendiği gibi.

"Çözüyor" yalnızca program kurulduğunu söyler; önerinin kullanıcı için kabul edilebilir olup olmadığı
ve açıklama metninin doğruluğu ölçülmedi.

## 6. Tartışma ve sınırlılıklar

- **Küçük setler.** Faz 3'te tek bir senaryo oranı 0,25, Faz 4'ün ikinci senaryo setinde 0,33
  değiştiriyor. ± değerleri yalnızca tekrarlar arası oynamayı gösteriyor; senaryo seçiminden gelen
  belirsizlik çok daha büyük. Wilson aralıkları (§5.7) bunu sayıyla gösteriyor: 4 senaryoda 4/4 bile
  [0,51–1,00]. Zincirin üstünlüğü her kıyasta aynı yönde ama bu setlerle istatistiksel olarak
  kanıtlanamıyor; uzlaşma ölçümünde de (7 senaryo) modellerin sırası söylenemiyor.
- **Etiketler bağımsız değil.** Bölüm 1'in test setini ve senaryolarını ekip yazdı. Geliştirme setini,
  ikinci bölümün verisini ve setlerini ise istemleri ayarlayan araç (Claude Code) yazdı ve ekipten biri
  henüz gözden geçirmedi. Etiketler çözücüyle sınanıyor ama istek ile koşulun anlamca örtüşmesini ancak
  bir insan denetler. Kontrol formu: [ETIKET_KONTROLU.md](ETIKET_KONTROLU.md). **[EKİP]** Kontrol
  yapılınca bu maddeyi sonucuyla güncelleyin.
- **Paralel biçimler.** Senaryo seti 2 ilk senaryo setinin paralel biçimi; bölüm 2'deki fark çoğunlukla
  yeni veriden geliyor, yeni cümle kalıplarına genelleme kısmen ölçülüyor.
- **İstemler tek modelle ayarlandı** (qwen3.5:9b). Diğer modellerin sonuçları "bu istemlerle" diye
  okunmalı.
- **İstemler ilk bölüme bağımlı çıktı.** qwen3.5:9b ikinci bölümün kimliklerini kırptı (sonradan yapılan
  analiz). Geliştirme seti tek bölümden olduğu için bu zaaf istem ayarında görünmedi; yeni bir bölüm
  için ayrı bir geliştirme seti gerekir.
- **Zincirin güvencesi yalnızca anlaşılan koşullar için.** Atılan ya da yanlış çıkarılan koşul programda
  gözetilmez. Atılan koşul uyarı olarak bildirilir ama program yine kurulur; zayıf bir modelle (2b)
  çelişkiler de kaçar.
- **Kanonik eşleşme katı.** Aynı anlamın başka yazılışını hata sayıyor. Anlamsal ölçüt bunun için
  eklendi ama Faz 3'ten sonra tanımlandı (Faz 4 ölçümü sürerken sabitlendi, sonuçlara göre
  değiştirilmedi).
- **Kıyas yöntemi tek deneme.** Sadece LLM'e ihlaller geri beslenmedi; zincirin doğrulayıcısı ise 3
  denemeye kadar düzeltiyor. LLM'e CP-SAT kodu yazdırmak gibi daha güçlü kıyaslar denenmedi.
- **Uzlaştırıcının açıklamaları ölçülmedi.** Öneriler artık çözücüyle sınanıyor (§5.8), açıklama
  metni sınanmıyor. Okuyarak bakınca bazı açıklamalar yanlış: S1'de asıl hesap (2 gün × 4 saat = 8 <
  9 saat) kurulmuyor. Faz 3'te S2'nin ilk önerisi çelişkiyi çözmüyordu; bu tür öneri artık ✗ ile
  işaretleniyor. "Çözüyor" yalnızca program kurulduğunu söyler: önerinin kullanıcı için kabul
  edilebilir olup olmadığı (ör. günlük sınırı 8 saate çıkarmak da çözer) ölçülmedi. Açıklamalar
  raporda doğrulanmış gibi sunulmamalı.
- **Ölçek.** İki bölüm de küçük (40 ve 50 ders saati) ve kurgusal; gerçek bir fakültenin yüzlerce
  dersi denenmedi. Süreler tek bir makinede ölçüldü.
- **Koşul şeması sınırlı.** 7 tip; öğle arası, hocanın günlük yükü, seçmeli derslerin çakışmaması gibi
  istekler ifade edilemiyor. Şemaya uymayan istek ya yanlış koşula çevriliyor ya da hiç çevrilmiyor.

## 7. Sonuç ve gelecek çalışmalar

LLM'i yalnızca dili koşula çevirmek için kullanıp programı bir kısıt çözücüye bırakmak, bu ölçekte,
geçerli program üretmeyi yorumlama doğruluğuna indirgiyor: koşullar doğru çıkarsa program hem geçerli
hem isteklere uygun; çözüm yoksa çelişki kesin olarak bulunuyor. Aynı model programı kendisi yazınca
geçerli program veremedi. Bu üstünlük ikinci bir bölümde ve dört modelde de sürdü; ama isteklerin doğru
uygulanması, modele ve bölüme göre çok değişen yorumlama doğruluğuna bağlı kaldı (0,25–0,97). Bu
istemlerle en iyi sonucu gemma4:12b verdi; sıralama model boyutuyla açıklanamıyor (ikinci bölümde 4b,
9b'yi geçti). Aynı ilke uzlaşma önerilerinde de işe yaradı: LLM'in önerileri çözücüyle sınanınca
çelişkiyi gidermeyenler ayıklandı.

Gelecek çalışmalar:

- Gerçek bölüm verisi ve kullanıcılarla (bölüm sekreteri, hocalar) deneme
- Yeni koşul tipleri: öğle arası, hocanın günlük yükü, ders sırası, seçmeli ders grupları
- Uzlaştırıcının açıklamalarını ve çözen önerilerin kabul edilebilirliğini insan değerlendirmesiyle
  ölçmek. En küçük gevşetmeyi (ör. günlük sınır en az kaç saat artmalı) artık çözücü buluyor
  ([YENIDEN_PLANLAMA.md](YENIDEN_PLANLAMA.md)); sırada LLM'e yalnızca bulunanı anlatmayı bırakmak var
- Daha güçlü kıyaslar: geri beslemeli sadece LLM, LLM'in CP-SAT modeli yazması
- Ad → kimlik eşlemesini LLM'e bırakmamak (kodla eşlemek ya da doğrulayıcının geri bildiriminde en yakın
  kimliği önermek); Faz 4'teki kimlik kırpmasına karşı. Her model için ayrı istem ayarı ve düşünmenin
  etkisi de ölçülmedi.
- Yeniden planlamanın gerçek istek sıralarıyla denenmesi. Yeni bir istek gelince program artık baştan
  kurulmuyor, en az dersi oynatarak güncelleniyor; ama bu yalnızca rastgele çekilmiş koşullarla ve tek
  adımlık değişikliklerle ölçüldü ([YENIDEN_PLANLAMA.md](YENIDEN_PLANLAMA.md)): önceki programın yetmediği
  28 vakada ortalama 1, en çok 2 dersin saati değişti; baştan kurunca 14 dersin en az 12'si, 18 dersin en
  az 17'si.

## Ekler

### A. Tekrarlamak için

```bash
pytest                                                                     # 299 test
python -m planlayici.degerlendirme.rapor --etiket faz3 --tekrarli          # Faz 3 tabloları
python -m planlayici.degerlendirme.rapor --etiket faz3,faz4 --model-kiyasi # Faz 4 model kıyası
python -m planlayici.degerlendirme.rapor --etiket faz3,faz4 --guven        # güven aralıkları (§5.7)
python -m planlayici.degerlendirme.rapor --etiket uzlasma-v1 --uzlasma     # uzlaşma önerileri (§5.8)
python -m planlayici.degerlendirme.kalite --sinirlar 1,5,15 --rastgele 10  # program kalitesi
python -m planlayici.degerlendirme.yeniden_planlama                        # yeniden planlama (YENIDEN_PLANLAMA.md)
python -m planlayici.degerlendirme.anlamsal --etiket faz3,faz4             # anlamsal ölçüt
python -m planlayici.degerlendirme.hatalar --atlanan --etiket faz3,faz4    # atılan koşullar (Faz 4)
python -m planlayici.panel                                                 # etkileşimli panel (PANEL.md)
python -m planlayici.demo --senaryo S4 --altin --ac                        # demo sayfası
python -m planlayici.degerlendirme.yeniden_puanla --etiket faz3,faz4       # etiket düzelirse
```

Sonuç JSON'ları (`sonuclar/`) repoya girmiyor; ekibe zip olarak iletiliyor (`sonuclar_yedek_2026-12-08.zip`:
Faz 3, Faz 4 ve uzlaşma ölçümü). Zip repo kökünde açılınca yukarıdaki komutlar bu taslaktaki tabloları
verir. Uzlaşma ölçümünü yeniden koşmak (Ollama gerekir, model başına):

```bash
python -m planlayici.degerlendirme.uzlasma --set test --tekrar 3 --etiket uzlasma-v1 --model gemma4:12b
```

Kurulum tek komutla yapılır: Windows'ta `kurulum.cmd`, macOS / Linux'ta `./kurulum.sh`. Betik
Python 3.12–3.14'ü bulur, sanal ortamı ve `.env`'i kurar, denenmiş paket sürümlerini yükler
(`kisitlar.txt`), Ollama'yı ve bağlam penceresini denetler, testleri çalıştırır. `python -m planlayici.kontrol` kurulumu sonradan denetler. Testler, kurulum
denetimi ve kurulum betikleri her PR'da GitHub Actions'ta Windows, macOS ve Linux'ta, Python 3.12, 3.13
ve 3.14 ile çalışır ([KURULUM.md](KURULUM.md)).

Panelin Ollama'sız demo kipi (kayıttan oynatma, `--kayittan`) gemma4:12b'nin kaydedilmiş cevaplarını
kullanır ve yalnızca sunum içindir. Deney komutları kaydı okumaz; bu rapordaki sayıların hiçbiri
kayıttan üretilmedi.

Bütün komutlar: [EKIP_REHBERI.md](EKIP_REHBERI.md); panelin kullanımı: [PANEL.md](PANEL.md).

### B. Kaynakça

APA 7 biçiminde, 20 künye. 8 Aralık 2026'da (Müller vd. ile Phillips vd. 25 Aralık'ta) kontrol edildi:
yazarlar, yıl, yayın yeri ve sayfalar yayıncı sayfası, DOI, bildiri kitabı (PMLR, LIPIcs, ICLR, NeurIPS)
ya da arXiv kaydıyla karşılaştırıldı; sürüm tarihleri GitHub'daki sürüm sayfalarından alındı.

- AhmadiTeshnizi, A., Gao, W., & Udell, M. (2024). OptiMUS: Scalable optimization modeling with (MI)LP
  solvers and large language models. *Proceedings of Machine Learning Research, 235*, 577–596.
  https://proceedings.mlr.press/v235/ahmaditeshnizi24a.html
- Burke, E. K., & Petrovic, S. (2002). Recent research directions in automated timetabling. *European
  Journal of Operational Research, 140*(2), 266–280. https://doi.org/10.1016/S0377-2217(02)00069-3
- Chinneck, J. W., & Dravnieks, E. W. (1991). Locating minimal infeasible constraint sets in linear
  programs. *ORSA Journal on Computing, 3*(2), 157–168. https://doi.org/10.1287/ijoc.3.2.157
- Gemma Team. (2026). *Gemma 4 technical report* [Preprint]. arXiv. https://arxiv.org/abs/2607.02770
- Junker, U. (2004). QuickXplain: Preferred explanations and relaxations for over-constrained
  problems. In *Proceedings of the 19th National Conference on Artificial Intelligence (AAAI 2004)*
  (pp. 167–172). AAAI Press. https://dblp.uni-trier.de/rec/conf/aaai/Junker04.html
- Kambhampati, S., Valmeekam, K., Guan, L., Verma, M., Stechly, K., Bhambri, S., Saldyt, L., & Murthy,
  A. (2024). Position: LLMs can't plan, but can help planning in LLM-Modulo frameworks. *Proceedings of
  Machine Learning Research, 235*, 22895–22907. https://proceedings.mlr.press/v235/kambhampati24a.html
- McCollum, B., Schaerf, A., Paechter, B., McMullan, P., Lewis, R., Parkes, A. J., Di Gaspero, L.,
  Qu, R., & Burke, E. K. (2010). Setting the research agenda in automated timetabling: The second
  international timetabling competition. *INFORMS Journal on Computing, 22*(1), 120–130.
  https://doi.org/10.1287/ijoc.1090.0320
- Müller, T., Rudová, H., & Barták, R. (2005). Minimal perturbation problem in course timetabling. In E.
  Burke & M. Trick (Eds.), *Practice and Theory of Automated Timetabling V* (LNCS 3616, pp. 126–146).
  Springer. https://doi.org/10.1007/11593577_8
- Ollama. (2026). *Ollama* (Version 0.40.21) [Computer software]. https://ollama.com
- Perron, L., & Didier, F. (2026). *CP-SAT* (Version 9.15) [Computer software]. Google.
  https://developers.google.com/optimization/cp/cp_solver
- Perron, L., Didier, F., & Gay, S. (2023). The CP-SAT-LP solver (Invited talk). *Leibniz
  International Proceedings in Informatics, 280*, 3:1–3:2. https://doi.org/10.4230/LIPIcs.CP.2023.3
- Phillips, A. E., Walker, C. G., Ehrgott, M., & Ryan, D. M. (2017). Integer programming for minimal
  perturbation problems in university course timetabling. *Annals of Operations Research, 252*(2),
  283–304. https://doi.org/10.1007/s10479-015-2094-z
- Qwen Team. (2026, February). *Qwen3.5: Towards native multimodal agents*.
  https://qwen.ai/blog?id=qwen3.5
- Ramamonjison, R., Yu, T., Li, R., Li, H., Carenini, G., Ghaddar, B., He, S., Mostajabdaveh, M.,
  Banitalebi-Dehkordi, A., Zhou, Z., & Zhang, Y. (2022). NL4Opt competition: Formulating optimization
  problems based on their natural language descriptions. *Proceedings of Machine Learning Research,
  220*, 189–203. https://proceedings.mlr.press/v220/ramamonjison23a.html
- Schaerf, A. (1999). A survey of automated timetabling. *Artificial Intelligence Review, 13*(2),
  87–127. https://doi.org/10.1023/A:1006576209967
- Tsouros, D., Verhaeghe, H., Kadıoğlu, S., & Guns, T. (2023). *Holy Grail 2.0: From natural language
  to constraint models* [Preprint]. arXiv. https://arxiv.org/abs/2308.01589
- Valmeekam, K., Marquez, M., Olmo, A., Sreedharan, S., & Kambhampati, S. (2023). PlanBench: An
  extensible benchmark for evaluating large language models on planning and reasoning about change.
  *Advances in Neural Information Processing Systems, 36*. https://arxiv.org/abs/2206.10498
- Willard, B. T., & Louf, R. (2023). *Efficient guided generation for large language models*
  [Preprint]. arXiv. https://arxiv.org/abs/2307.09702
- Xiao, Z., Zhang, D., Wu, Y., Xu, L., Wang, Y. J., Han, X., Fu, X., Zhong, T., Zeng, J., Song, M., &
  Chen, G. (2024). Chain-of-Experts: When LLMs meet complex operations research problems. In *The
  Twelfth International Conference on Learning Representations (ICLR 2024)*.
  https://proceedings.iclr.cc/paper_files/paper/2024/hash/d45ee77826332c100a1e15f7765b99ff-Abstract-Conference.html
- Xie, J., Zhang, K., Chen, J., Zhu, T., Lou, R., Tian, Y., Xiao, Y., & Su, Y. (2024). TravelPlanner: A
  benchmark for real-world planning with language agents. *Proceedings of Machine Learning Research,
  235*, 54590–54613. https://proceedings.mlr.press/v235/xie24j.html

Notlar (kontrol edecek kişi için):

- Düzenli yayımlanan bildiri serileri (PMLR, LIPIcs, NeurIPS) APA 7'nin dergi kalıbıyla yazıldı.
  Konferanslar: OptiMUS, LLM-Modulo ve TravelPlanner ICML 2024; NL4Opt NeurIPS 2022 Competitions Track;
  CP-SAT-LP CP 2023'te davetli konuşma; PlanBench NeurIPS 2023 Datasets and Benchmarks Track; Holy
  Grail 2.0 PTHG 2023 çalıştayı (CP 2023).
- NL4Opt'un yılı PMLR sayfasındaki atıfa göre 2022 (sayfa adresinde "23" geçse de).
- CP-SAT, OR-Tools paketinin çözücüsü (https://developers.google.com/optimization/); atıf biçimi
  Google'ın önerisine göre (https://developers.google.com/optimization/support/cite). Sürüm tarihleri:
  OR-Tools 9.15 12 Ocak 2026, Ollama 0.40.21 4 Aralık 2026.
- Modeller Ollama kütüphanesinden indirildi: qwen3.5:2b, qwen3.5:4b ve qwen3.5:9b
  (https://ollama.com/library/qwen3.5; model kartı https://huggingface.co/Qwen/Qwen3.5-9B), gemma4:12b
  (https://ollama.com/library/gemma4; model kartı https://ai.google.dev/gemma/docs/core/model_card_4).
  Qwen3.5 ve Gemma 4 künyeleri model kartlarındaki atıf önerisinden.

### C. Yapay zekâ araçlarının kullanımı

**[EKİP]** Bu bölümü dersin yapay zekâ kullanım kuralına göre düzenleyin ve kendi kullandığınız araçları
ekleyin. Aşağıdaki liste repo geçmişinden (commit'ler ve PR'lar) çıkarıldı.

Projede yapay zekâ iki ayrı rolde kullanıldı:

1. **Yöntemin parçası olarak.** Yerel LLM'ler (Qwen3.5 ve Gemma 4, Ollama ile) Türkçe istekleri koşullara
   çeviriyor ve çelişkileri açıklıyor (Bölüm 3). Bütün ölçümlerde modeller ekibin bilgisayarında koştu.
2. **Geliştirme aracı olarak.** Anthropic'in kodlama aracı Claude Code (Claude Opus 5.5 ve 5.6 modelleri)
   projenin bir kısmını bir ekip üyesinin yönlendirmesiyle yazdı:
   - 6 Aralık'taki ilk sürümü ekip ekledi: alan modeli ve koşul şeması, CP-SAT çözücü ve çelişki
     tespiti, denetleyici ve ölçütler, LLM ajanları ve sadece LLM yöntemi, bölüm 1 verisi, test seti ve
     8 senaryo. **[EKİP]** Bu sürümün nasıl yazıldığını (araç kullanıldıysa hangisi) siz belirtin.
   - 6–25 Aralık arasında Claude Code şunları yazdı ve koştu: LLM istemcisinin ayarları ve deney
     altyapısı (çelişki ölçütü, hata türü analizi, tekrarlı ölçüm, rapor komutları), geliştirme seti ve
     istem ayarı (Faz 2), Faz 3 ve Faz 4'ün protokolleri, ölçümleri ve sonuç belgeleri, ikinci bölümün
     verisi ve setleri, program kalitesi aşaması, anlamsal ölçüt, demo, etkileşimli panel, yeniden
     puanlama komutu, etiket kontrol formu, uzlaşma önerilerinin çözücü denetimi ve ölçümü, güven
     aralıkları, kurulum betikleri ve denetimi, panelin kayıttan oynatma kipi ve demo kaydı, otomatik
     testler (CI), hazır programı en az değişiklikle güncelleme ve en küçük gevşetme, bu rapor, sunum
     taslağı ve sunum slaytları. Değişiklikler ekip üyesinin hesabıyla commit edildi ve PR'larla ekibin
     incelemesine sunuldu.
   - Kaynakçadaki künyeleri Claude Code web aramasıyla kontrol etti ve APA 7'ye çevirdi (Ek B).
   - İkinci bölümün etiketlerini istemleri ayarlayan araç yazdığı için etiketler bağımsız değil
     (Bölüm 6).
