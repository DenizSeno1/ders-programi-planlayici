# Sunum taslağı ve demo akışı

Slaytların içeriği ve konuşma notları. Sayılar [RAPOR_TASLAGI.md](RAPOR_TASLAGI.md)'deki tablolardan;
o belge değişirse burası da güncellenir. **[EKİP]**: sunum süresi, slayt şablonu, kimin hangi bölümü
anlatacağı.

## Slaytlar

| # | Başlık | İçerik | Not |
|---|---|---|---|
| 1 | Türkçe isteklerden ders programı | Başlık, ekip, ders | [EKİP] |
| 2 | Problem | 5 gün × 8 saat; dersler, hocalar, derslikler, sınıflar. Temel kurallar + Türkçe istekler: "Ahmet Hoca cuma günleri gelemiyor", "2. sınıfların dersleri mümkünse sabah olsun" | "mümkünse" tercih, "gelemiyor" zorunlu: dilin inceliği programa yansıyor |
| 3 | LLM tek başına yetmiyor | S7: aynı model programı kendisi yazınca 40 saat yerine 65 atama, 53 temel kural ihlali; Ayşe Hoca aynı anda iki derste | Merak uyandıran açılış; ayrıntısı 10. slaytta |
| 4 | Fikir: işbölümü | Mimari şeması (RAPOR_TASLAGI Şekil 1): LLM dili koşula çevirir, CP-SAT programı kurar, çözüm yoksa çelişki + açıklama | "LLM'in iyi olduğu iş ile çözücünün iyi olduğu iş" |
| 5 | Koşul şeması | 7 tip tablosu; zorunlu / tercih (ağırlık); bir istek ve JSON karşılığı | Şema LLM ile çözücü arasındaki tek sözleşme |
| 6 | Ajanlar | Ayrıştırıcı → doğrulayıcı (şema, referans, LLM öz-kontrolü; 3 deneme) → uzlaştırıcı | Framework yok, düz Python; yerel model (Ollama) |
| 7 | Çözücü ve çelişki | `x[ders, gün, saat, derslik]`; zorunlular kesin, tercihler ceza; silme yöntemiyle en küçük çelişki kümesi | Çelişkiyi LLM değil çözücü buluyor: kesin |
| 8 | Deney düzeni | İki kurgusal bölüm; geliştirme / test setleri (40 + 40), 8 + 6 senaryo; ölçütler; önceden kayıt, 3 tekrar | İstemler yalnızca geliştirme setinde ayarlandı |
| 9 | Yorumlama doğruluğu | Test setinde tam eşleşme 0.95 (38/40); istem v0 → v2: 36 → 38; kalan hatalar ("3'ten sonra" → 14–16) | Kanonik ölçüt katı; anlamsal ölçütle fark yalnızca 1 koşuda |
| 10 | Zincir ve sadece LLM | Faz 3 tablosu / grafiği: tam uyumlu program 0.75–1.00 ve 0.00; çözülemezde program uydurma 0.00 ve 0.50; süre | Sadece LLM'in 18 programının hiçbiri geçerli değil |
| 11 | Çelişki ve açıklama | S4: "Matematik I 4 saatlik tek blok" + "1. sınıf günde en çok 3 saat"; uzlaştırıcının açıklaması ve önerileri | Açıklamaların doğruluğu ölçülmedi; S1'de eksik açıklama örneği dürüstçe gösterilebilir |
| 12 | Genelleme | [FAZ 4] qwen3.5:9b, bölüm 1 ve bölüm 2 | Önceden yazılan beklentiler tuttu mu? |
| 13 | Model kıyası | [FAZ 4] 2b / 4b / 9b / gemma4:12b; doğruluk ve süre | "Bu istemlerle": istemler 9b ile ayarlandı |
| 14 | Canlı demo | Aşağıdaki akış | 5 dk |
| 15 | Sınırlılıklar | Küçük setler (bir senaryo = 0,25); etiketler bağımsız değil; kurgusal ve küçük veri; tek denemeli kıyas; açıklamalar ölçülmedi | Kısa ve açık söylemek güven verir |
| 16 | Sonuç ve gelecek | Geçerli program = doğru yorumlama; gerçek veri, yeni koşul tipleri, açıklamaların insan değerlendirmesi | |
| Yedek | Program kalitesi; öz-kontrolün bedeli; anlamsal ölçüt; tekrarlanabilirlik | Sorulara göre | |

Slayt 10 için grafik: RAPOR_TASLAGI Şekil 2 (Mermaid). Slayt şablonuna aktarırken sayıları tablodan
alın.

## Demo akışı (5 dk)

Hazırlık (sunumdan önce, aynı makinede):

```bash
ollama ps                                   # model yüklü mü? ilk çağrı modeli yükler, birkaç sn sürer
python -m planlayici.llm.dene               # bağlantı testi
export LLM_DUSUNME=none                     # PowerShell: $env:LLM_DUSUNME = "none"
# Yedek sayfalar: canlı çalışmazsa bunlar açılır
python -m planlayici.demo --senaryo S7 --kiyas --cikti sonuclar/yedek_s7.html
python -m planlayici.demo --senaryo S4 --cikti sonuclar/yedek_s4.html
python -m planlayici.demo --senaryo S4 --altin --cikti sonuclar/yedek_s4_llmsiz.html
```

| Adım | Komut | Gösterilecek | Tahmini süre (qwen3.5:9b; Faz 3 ölçümlerinden, demo ayrıca ölçülmedi) |
|---|---|---|---|
| 1. İstek → program | `python -m planlayici.demo "Ahmet Hoca cuma günleri gelemiyor" "2. sınıfların dersleri mümkünse sabah olsun" "Algoritma Analizi ikişer saat blok halinde işlensin" --ac` | Koşullar tablosu (zorunlu / tercih, ✓), sınıfların haftalık programı | ~5–15 sn |
| 2. Çelişki | `python -m planlayici.demo --senaryo S4 --ac` | "Çözüm yok", kırmızı satırlar (çelişen çift), uzlaştırıcının açıklaması | ~15 sn |
| 3. Kıyas | `python -m planlayici.demo --senaryo S7 --kiyas --ac` | Zincirin programı ✓; sadece LLM'in atama sayısı ve ihlal listesi | ~25–40 sn |

- Doğrulayıcının LLM öz-kontrolü demoda açık (varsayılan). Süre kısıtlıysa `--llm-kontrol-yok`
  (Faz 3'te senaryo başına 16 sn yerine 6 sn; S5'te bir yorumlama hatası kaçırıyordu).
- Program kalitesi aşaması demoda varsayılan olarak açık (+1–2 sn); `--kalite-yok` kapatır.
- LLM yoksa ya da yavaşsa: yedek sayfalar. `--altin` LLM'siz çalışır; uzlaştırıcının yerine kural
  tabanlı yedek açıklama görünür (sayfada belirtiliyor).
- Sayfalar `sonuclar/` altına yazılır ve repoya girmez.
- [EKİP] Demo, sunum yapılacak makinede en az bir kez provadan geçmeli; süreler o makineye göre değişir.
