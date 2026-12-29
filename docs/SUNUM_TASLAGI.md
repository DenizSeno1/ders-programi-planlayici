# Sunum taslağı ve demo akışı

Slaytların içeriği ve konuşma notları. Sayılar [RAPOR_TASLAGI.md](RAPOR_TASLAGI.md)'deki tablolardan;
o belge değişirse burası da güncellenir. Hedef süre ~20 dakika: 16 slayt, içinde 5 dakikalık demo;
yedek slaytlar sonda. **[EKİP]**: slayt şablonu, kimin hangi bölümü anlatacağı.

Bu tablodan bir slayt destesi hazırlandı (claude.ai'de; bağlantıyı Samet paylaşır): 16 slayt, bir
kapanış slaytı ("Sorular?") ve 6 yedek slayt. Her slaytın konuşma notu var. Sayılar aşağıdaki
tablolardan; deste değişirse bu tabloyla birlikte güncelleyin. Dersin şablonu isteniyorsa içerik
oradan aktarılabilir.

## Slaytlar

| # | Başlık | İçerik | Not |
|---|---|---|---|
| 1 | Türkçe isteklerden ders programı | Başlık; Yapay Zekaya Giriş; Göktuğ Gezer, Furkan İşeri, Samet Karaca, Deniz Şenol; 2026-2027 Güz | Danışman [EKİP] |
| 2 | Problem | 5 gün × 8 saat; dersler, hocalar, derslikler, sınıflar. Temel kurallar + Türkçe istekler: "Ahmet Hoca cuma günleri gelemiyor", "2. sınıfların dersleri mümkünse sabah olsun" | "mümkünse" tercih, "gelemiyor" zorunlu: dilin inceliği programa yansıyor |
| 3 | LLM tek başına yetmiyor | S7: aynı model programı kendisi yazınca 40 saat yerine 65 atama, 53 temel kural ihlali; Ayşe Hoca aynı anda iki derste | Merak uyandıran açılış; ayrıntısı 10. slaytta. Sayılar Faz 3 ölçümünden; canlı demoda farklı çıkabilir (aşağıda) |
| 4 | Fikir: işbölümü | Mimari şeması (RAPOR_TASLAGI Şekil 1): LLM dili koşula çevirir, CP-SAT programı kurar, çözüm yoksa çelişki + açıklama | "LLM'in iyi olduğu iş ile çözücünün iyi olduğu iş" |
| 5 | Koşul şeması | 7 tip tablosu; zorunlu / tercih (ağırlık); bir istek ve JSON karşılığı | Şema LLM ile çözücü arasındaki tek sözleşme |
| 6 | Ajanlar | Ayrıştırıcı → doğrulayıcı (şema, referans, LLM öz-kontrolü; 3 deneme) → uzlaştırıcı | Framework yok, düz Python; yerel model (Ollama) |
| 7 | Çözücü ve çelişki | `x[ders, gün, saat, derslik]`; zorunlular kesin, tercihler ceza; hazır program varsa tercihler bozulmadan en az dersin saati değişir; silme yöntemiyle en küçük çelişki kümesi | Çelişkiyi LLM değil çözücü buluyor: kesin. Onu gideren en küçük değişikliği de. Aynı girdiye aynı program yalnızca aynı bilgisayarda |
| 8 | Deney düzeni | İki kurgusal bölüm; geliştirme / test setleri (40 + 40), 8 + 6 senaryo; ölçütler; önceden kayıt, 3 tekrar | İstemler yalnızca geliştirme setinde ayarlandı |
| 9 | Yorumlama doğruluğu | Test setinde tam eşleşme 0.95 (38/40); istem v0 → v2: 36 → 38; kalan hatalar ("3'ten sonra" → 14–16) | Kanonik ölçüt katı; anlamsal ölçütle fark yalnızca 1 koşuda |
| 10 | Zincir ve sadece LLM | Faz 3 tablosu / grafiği: tam uyumlu program 0.75–1.00 ve 0.00; çözülemezde program uydurma 0.00 ve 0.50; süre | Sadece LLM'in 18 programının hiçbiri geçerli değil |
| 11 | Çelişki ve açıklama | S4: "Matematik I 4 saatlik tek blok" + "1. sınıf günde en çok 3 saat"; çözücünün bulduğu en küçük gevşetmeler (günlük sınır 3 yerine 4 saat; 2 saatlik bloklar); uzlaştırıcının açıklaması ve çözücüyle sınanmış önerileri (✓ / ✗). Uzlaşma ölçümü (7 çözülemez senaryo): koşulu değiştirerek çözen bir öneri gemma4:12b koşuların 0,71'inde, qwen3.5:9b 0,81'inde; çözmeyen 15 değiştirme önerisi ✗ ile ayıklandı. Çözücü gevşetmeyi aynı senaryolarda çelişen 15 koşulun 15'i, geliştirme senaryolarında 13'ün 10'u için buldu | Öneriler ölçüldü, açıklama metni ölçülmedi; S1'de eksik açıklama örneği dürüstçe gösterilebilir. 7 senaryoyla aralıklar geniş (gemma4:12b 0,36–0,92). Gevşetme LLM ölçümünden sonra eklendi ve tanımı gereği çözer; LLM'le yarış diye sunulmamalı ([YENIDEN_PLANLAMA.md](YENIDEN_PLANLAMA.md)) |
| 12 | Genelleme | qwen3.5:9b ikinci bölümde: yorumlama 0,95 → 0,55; düşüşün çoğu kimlik kırpma (EH7 yerine H7; geri bildirime rağmen üç denemede de). Senaryolarda tam uyum 1,00 kaldı: atılan koşullar ya ilgisizdi ya şans eseri sağlandı | Önceden yazılan 4 beklentiden 2'si tuttu, 2'si kısmen. Kimlik analizi ölçümden sonra yapıldı; öyle söylenmeli |
| 13 | Model kıyası | Yorumlama (bölüm 1 / 2): 2b 0,42 / 0,25; 4b 0,90 / 0,90; 9b 0,95 / 0,55; gemma4:12b 0,97 / 0,95. Zincirin 205 programı geçerli, sadece LLM'in 141 programının hiçbiri değil. 2b ile zincir çelişkileri kaçırıyor | "Bu istemlerle": istemler 9b ile ayarlandı. Boyut tek başına açıklamıyor; öz-kontrolün etkisi modele bağlı |
| 14 | Canlı demo | Aşağıdaki akış | 5 dk |
| 15 | Sınırlılıklar | Küçük setler (bir senaryo = 0,25–0,33; 4 senaryoda 4/4 bile %95 aralıkla 0,51–1,00); etiketler bağımsız değil; kurgusal ve küçük veri, gerçek istek sıraları denenmedi; istemler ilk bölüme bağımlı (kimlik kırpma); tek denemeli kıyas; açıklama metni ölçülmedi (öneriler ölçüldü) | Kısa ve açık söylemek güven verir. Zincirin üstünlüğü her kıyasta aynı yönde ama tek tek anlamlı değil |
| 16 | Sonuç ve gelecek | Geçerli program = doğru yorumlama; LLM önerir, çözücü doğrular (uzlaşma önerileri de); yeni istek gelince program en az dersi değiştirerek güncellenir. Gelecek: gerçek veri ve kullanıcılar, yeni koşul tipleri, kimlik eşlemesini kodla yapmak, açıklamaların ve önerilerin kabul edilebilirliğinin insan değerlendirmesi, program güncellemeyi gerçek istek sıralarıyla denemek | |
| Yedek | Program kalitesi; hazır programı güncellemek (bir örnek ve 80 vakalık ölçüm); öz-kontrolün bedeli; anlamsal ölçüt; atılan koşul analizi; belirsizlik (Wilson aralıkları, McNemar); tekrarlanabilirlik | Sorulara göre | |

Slayt 10 için grafik: RAPOR_TASLAGI Şekil 2 (Mermaid). Slayt şablonuna aktarırken sayıları tablodan
alın.

## Demo akışı (5 dk)

### Panelle (önerilen)

`python -m planlayici.panel` ([PANEL.md](PANEL.md)). Tek pencerede istek yazılır, ajanların adımları
canlı görünür, koşullar canlı değiştirilebilir. 1, 2, 3 ve 4. adımlar başlangıç ekranındaki kartlardan
tek tıkla başlar.

| Adım | Panelde | Gösterilecek | Süre (gemma4:12b) |
|---|---|---|---|
| 0. Hazırlık | Model gemma4:12b, LLM göstergesinden **Modeli ısıt** | Üst barda "LLM hazır" | ilk yükleme ~7 sn |
| 1. İstek → program | "Türkçe istekten programa" kartı | Canlı akış şeridi; koşullar tablosu (zorunlu / tercih, ✓); bir koşulun üstüne gelince panoda ilgili dersler; **Ajan kaydı**'nda bir istem ve ham cevabı | 4–8 sn |
| 2. Yeni istek | "Program hazır, yeni istek geldi" kartı; sonra **Baştan kur** ve **Öncekini koru** | Üç istekle kurulan programa dördüncüsü eklenir; 14 dersin birkaçı yer değiştirir, kutu hangilerinin nereye geçtiğini yazar. Baştan kurunca neredeyse hepsi değişir | 8–10 sn |
| 3. Çelişki | "Birlikte sağlanamayan istekler" kartı (S4); sonra "Günlük sınır 3 yerine 4 saat olsun" gevşetmesinde **Uygula** | "Çözüm yok", çelişen çift, çözücünün bulduğu en küçük gevşetmeler, uzlaştırıcının açıklaması; öneriler ✓ / ✗ rozetli; Uygula'ya basınca koşul değişir ve program çıkar | 9 sn; Uygula ~1 sn (öbür gevşetme, 2 saatlik bloklar, ~10 sn) |
| 4. Kıyas | "Zincir ile sadece LLM yan yana" kartı (S7), sonra **Kıyas** görünümü | Zincirin programı geçerli; sadece LLM'in ihlalleri, çakışan saatler kırmızı | 14 sn |
| 5. Sonuçlar | **Deney sonuçları** sekmesi | 205/205 ve 0/141; modellerin yan yana sonuçları | anında |

Süreler 8 Aralık 2026'da masaüstü bilgisayarda (RTX 5070 Ti) panelin API'siyle ölçüldü (PANEL.md, "Ölçülen süreler"); 2. adımınki
25 Aralık'taki denemeden hesaplandı. Vakit darsa 2. adım atlanabilir.
Model bellekte değilse ilk istek modeli yükler; sunumdan hemen önce **Modeli ısıt**. LLM çalışmazsa aynı
akış **Altın koşullarla çöz** ile modelsiz yürür.

**Sunum bilgisayarında Ollama yoksa** ya da model yavaşsa: `kurulum.cmd --kayittan` ile kurup
`baslat.cmd` ile açın. Proje zaten kuruluysa `baslat.cmd --kayittan` yeter.

- LLM'li adımlar (1–4) gemma4:12b'nin kaydedilmiş cevaplarıyla yürür. Kayıtta S1–S8, ES1–ES6
  ve örnek istekler var ([KURULUM.md](KURULUM.md)).
- 0. adım gerekmez. 5. adım için sonuç zip'i açılmış olmalı; kurulum betiği
  İndirilenler'de bulursa açar.
- Çözücü, çelişki tespiti ve önerilerin denenmesi o bilgisayarda canlı çalışır. LLM adımları kayıttaki
  hızda oynar; beklemeden göstermek için Ayarlar'dan **Kayıttaki hızda oynat**'ı kapatın.
- Üst barda "Kayıttan oynatma · LLM çağrılmıyor" yazar. **İzleyiciye söyleyin:** cevaplar önceden
  aynı modelle kaydedildi; tablodaki süreler canlı ölçüldü.

### Komut satırıyla (yedek)

Hazırlık (sunumdan önce, aynı makinede):

```bash
export LLM_MODEL=gemma4:12b LLM_DUSUNME=none   # PowerShell: $env:LLM_MODEL = "gemma4:12b"; $env:LLM_DUSUNME = "none"
ollama ps                                      # yalnızca demonun modeli yüklü olmalı
ollama stop qwen3.5:9b                         # başka model yüklüyse boşaltın
python -m planlayici.llm.dene                  # bağlantı testi; ilk çağrı modeli yükler (~30 sn)
# Yedek sayfalar: canlı çalışmazsa bunlar açılır
python -m planlayici.demo --senaryo S7 --kiyas --cikti sonuclar/yedek_s7.html
python -m planlayici.demo --senaryo S4 --cikti sonuclar/yedek_s4.html
python -m planlayici.demo --senaryo S4 --altin --cikti sonuclar/yedek_s4_llmsiz.html
```

| Adım | Komut | Gösterilecek | Ölçülen süre: gemma4:12b / qwen3.5:9b |
|---|---|---|---|
| 1. İstek → program | `python -m planlayici.demo "Ahmet Hoca cuma günleri gelemiyor" "2. sınıfların dersleri mümkünse sabah olsun" "Algoritma Analizi ikişer saat blok halinde işlensin" --ac` | Koşullar tablosu (zorunlu / tercih, ✓), sınıfların haftalık programı | 8 sn / 12–15 sn |
| 2. Çelişki | `python -m planlayici.demo --senaryo S4 --ac` | "Çözüm yok", kırmızı satırlar (çelişen çift), uzlaştırıcının açıklaması ve çözücünün denediği öneriler (✓ / ✗) | 10 sn / 29–76 sn |
| 3. Kıyas | `python -m planlayici.demo --senaryo S7 --kiyas --ac` | Zincirin programı ✓; sadece LLM'in atama sayısı ve ihlal listesi | 18 sn / 50 sn |

Süreler 7 Aralık 2026'da bu makinede (RTX 5070 Ti 16 GB) ölçüldü: model ısınmış ve tek başına
yüklüyken, öz-kontrol ve kalite aşaması açık. Üç adımda da iki model aynı koşulları çıkardı; S4'te
ikisi de çelişen çifti (#0, #1) buldu. S4'ün gemma4:12b süresi öneri denetimi eklendikten sonra
(8 Aralık) yeniden ölçüldü: 10,4 sn, değişmedi; qwen3.5:9b'ninki yeniden ölçülmedi.

- **[EKİP] Demo modeli: gemma4:12b öneriliyor.** Faz 4'te en doğru model; demoda adımlar 1,5–7 kat kısa
  sürdü ve sayfada gereksiz uyarı çıkmadı. qwen3.5:9b'de öz-kontrol iki doğru koşula "tam
  doğrulanamadı" uyarısı bıraktı (Algoritma Analizi'nin bloğu, Matematik I'in Amfi'si). Uyarı sayfada
  sarı kutu olarak görünüyor; izleyiciye açıklamak gerekir. 9b'nin süresi de öz-kontrolün tekrar
  denemeleri yüzünden koşudan koşuya değişiyor (S4: 29 ve 76 sn).
- **Tek model yüklü olsun.** Ölçerken qwen3.5:9b de yüklüyken gemma4:12b'nin adımları 24 / 37 / 53 sn
  sürdü (tek başınayken 8 / 10 / 18).
- **Kıyas adımında sadece LLM'in sayıları modele ve koşuya göre değişiyor.** S7'de gemma4:12b 40 atama
  ve 3 temel kural ihlali, qwen3.5:9b 127 atama ve 136 ihlal verdi; Faz 3 ölçümünde (qwen3.5:9b) 65
  atama ve 53 ihlaldi. Slayt 3'teki sayılar Faz 3'ün; canlı sayfa farklı gösterebilir. gemma4:12b'nin
  programı neredeyse tam olduğu için fark daha az çarpıcı, ama program yine geçersiz.
- `--llm-kontrol-yok` süreyi kısaltır ama 9b'de yorumlama hatası kaçabilir: S4 9 sn sürdü ama "Elif
  Hoca perşembe günleri gelemiyor" yalnızca sabah saatleri diye çıktı (Faz 3'teki S5 hatasının
  benzeri). gemma4:12b'de öz-kontrol Faz 4'te sonucu değiştirmedi.
- Program kalitesi aşaması demoda varsayılan olarak açık (+1–2 sn); `--kalite-yok` kapatır.
- LLM yoksa ya da yavaşsa: yedek sayfalar. `--altin` LLM'siz çalışır; uzlaştırıcının yerine kural
  tabanlı yedek açıklama görünür (sayfada belirtiliyor).
- Sayfalar `sonuclar/` altına yazılır ve repoya girmez.
- [EKİP] Demo, sunum yapılacak makinede en az bir kez provadan geçmeli; süreler o makineye göre değişir.
