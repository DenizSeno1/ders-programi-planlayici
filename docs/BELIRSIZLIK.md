# Belirsizlik: güven aralıkları ve kıyas testleri

> Sonradan eklenen analiz (2026-12-08). Ölçümler değişmedi, yeni koşu yapılmadı: kayıtlı Faz 3 ve
> Faz 4 sonuçlarına belirsizlik eklendi. Testler raporun mevcut iddialarına göre seçildi (yorumlama,
> tam uyumlu program, çelişki kümesi, model kıyası); başka bir test denenip atılmadı.

## Neden

Raporlardaki "ortalama ± sapma" yalnızca tekrarlar arası oynamayı gösterir. Sıcaklık 0'da tekrarlar
neredeyse aynı çıktığı için sapma çoğu satırda 0.00'dır ve sonuçlar olduğundan kesin görünür. Asıl
belirsizlik hangi isteklerin ve senaryoların seçildiğinden gelir: 4 senaryoluk bir sette tek senaryo
oranı 0.25 değiştirir.

## Yöntem

- **Birim** istek (yorumlama) ya da senaryodur. **Oran** bütün koşuların ortalamasıdır (tekrarlı
  tablodaki değerin aynısı). **Aralık** Wilson %95 aralığıdır ve **n = farklı birim sayısıyla**
  kurulur. Tekrarları bağımsız saymak (n = 3 × birim) aralığı yapay olarak daraltırdı.
- **Neden Wilson:** küçük n'de ve 0 ya da 1'e yakın oranlarda normal yaklaşımı (p ± 1.96·se) 0-1
  dışına taşar ya da sıfır genişlik verir (4/4 için [1, 1]). Wilson 4/4 için [0.51, 1.00] verir.
- **Kıyas:** aynı birimlerde iki yöntem ya da iki model, birim bazında çoğunluk sonucuyla (3 tekrarın
  en az 2'si) kesin McNemar (binom) testi. Yalnızca birinin başardığı birimler sayılır. Tabloda
  çoklu kıyas düzeltmesi uygulanmaz; Bonferroni eşiği altına not edilir.
- Hesap: `planlayici/degerlendirme/istatistik.py` (yalnızca standart kütüphane), tablolar:
  `planlayici/degerlendirme/belirsizlik.py`.

```bash
python -m planlayici.degerlendirme.rapor --guven --etiket faz3,faz4   # iki bölüm, aşağıdaki tablolar
python -m planlayici.degerlendirme.rapor --uzlasma --etiket uzlasma-v1 # uzlaşma önerileri
```

## Bulgular

1. **Zincir ile sadece LLM, tam uyumlu program.** Sadece LLM hiçbir modelde ve bölümde tam uyumlu
   program vermedi (bölüm 1'de 0.00 [0.00–0.49], bölüm 2'de 0.00 [0.00–0.56]). Zincir (öz-kontrol
   kapalı) bölüm 1'de gemma4:12b ve qwen3.5:4b'de 1.00 [0.51–1.00], bölüm 2'de üç modelde 1.00
   [0.44–1.00]. Yön her kıyasta aynı: hiçbir senaryoda sadece LLM zincirden iyi değil (tablolarda "Yalnız B" hep 0). Ama 4
   ve 3 senaryoyla tek tek kıyasların hiçbiri %5 düzeyinde anlamlı değil; ulaşılabilecek en küçük p
   0.125 ve 0.25. Raporda iddia "bu senaryolarda zincir her seferinde daha iyiydi" diye kurulmalı,
   "istatistiksel olarak anlamlı" diye değil.
2. **Geçerlilik bir tahmin değil, güvence.** Zincirin 205 programının hepsinin temel kurallara uyması
   bir ölçüm sonucu değil: CP-SAT temel kuralları kesin kısıt olarak uygular, program ancak hepsi
   sağlanınca döner. Bu yüzden ona aralık verilmez. Ölçülmesi gereken, isteklerin doğru
   uygulanmasıdır (yorumlama, tam uyumlu program).
3. **Yorumlama, bölüm 1 (n = 40).** gemma4:12b 0.97 [0.87–1.00] ile qwen3.5:9b 0.95 [0.83–0.99]
   ayırt edilemiyor (p = 1.000); qwen3.5:4b 0.90 [0.77–0.96] de ikisinden anlamlı biçimde ayrılmıyor.
   qwen3.5:2b 0.42 [0.29–0.58] üç modelden de kötü (p < 0.001, Bonferroni eşiğinin de altında).
4. **Yorumlama, bölüm 2 (n = 20).** qwen3.5:9b'nin düşüşü (0.55 [0.34–0.74]) gemma4:12b'ye göre
   p = 0.008, qwen3.5:4b'ye göre p = 0.016: %5 düzeyinde anlamlı, ama 14 testin Bonferroni eşiğini
   (0.0036) geçmiyor. "Muhtemel ama kesinleşmemiş fark" diye yazılmalı. Mekanizması (kimlik kırpma)
   ayrıca gösterildi (RAPOR_TASLAGI §5.4).
5. **Çelişki kümesi.** Bölüm 1'de gemma4:12b, qwen3.5:4b ve qwen3.5:9b öz-kontrol kapalıyken 4/4
   (1.00 [0.51–1.00]); qwen3.5:2b 0/4.
6. **Uzlaşma önerileri** ayrı ölçüldü: [UZLASMA_DENETIMI.md](UZLASMA_DENETIMI.md) (n = 7 senaryo).

## Sınırlılıklar

- Senaryolar ve istekler rastgele örneklem değil; ekip ve istemleri ayarlayan araç yazdı. Aralık
  "aynı türden bir senaryo daha yazılsa" belirsizliğini yaklaşık gösterir; seçim yanlılığını kapsamaz.
- Wilson aralığı birimleri bağımsız ve eşit ağırlıklı sayar. Senaryo seti 2, ilk setin paralel biçimi.
- Çoğunluk sonucu, tekrarları birbirini tutmayan birimlerde bilgi kaybeder (birkaç birimde oluyor).

## Tablolar

Bölüm 1: Faz 3 (qwen3.5:9b) ve Faz 4 (diğer modeller). Bölüm 2: Faz 4. Hücre: oran [Wilson %95].

### Bölüm 1

| Ölçüt (n) | gemma4:12b | qwen3.5:2b | qwen3.5:4b | qwen3.5:9b |
|---|---|---|---|---|
| Yorumlama tam eşleşme, öz-kontrol kapalı (n = 40 istek) | 0.97 [0.87–1.00] | 0.42 [0.29–0.58] | 0.90 [0.77–0.96] | 0.95 [0.83–0.99] |
| Yorumlama tam eşleşme, öz-kontrol açık (n = 40 istek) | 0.97 [0.87–1.00] | 0.42 [0.29–0.58] | 0.82 [0.67–0.91] | 0.94 [0.82–0.98] |
| Tam uyumlu program, zincir öz-kontrol kapalı (n = 4 senaryo) | 1.00 [0.51–1.00] | 0.25 [0.05–0.70] | 1.00 [0.51–1.00] | 0.75 [0.30–0.95] |
| Tam uyumlu program, zincir öz-kontrol açık (n = 4 senaryo) | 1.00 [0.51–1.00] | 0.25 [0.05–0.70] | 0.83 [0.36–0.98] | 1.00 [0.51–1.00] |
| Tam uyumlu program, sadece LLM (n = 4 senaryo) | 0.00 [0.00–0.49] | 0.00 [0.00–0.49] | 0.00 [0.00–0.49] | 0.00 [0.00–0.49] |
| Doğru çelişki kümesi, zincir öz-kontrol kapalı (n = 4 senaryo) | 1.00 [0.51–1.00] | 0.00 [0.00–0.49] | 1.00 [0.51–1.00] | 1.00 [0.51–1.00] |
| Doğru çelişki kümesi, zincir öz-kontrol açık (n = 4 senaryo) | 1.00 [0.51–1.00] | 0.00 [0.00–0.49] | 0.75 [0.30–0.95] | 1.00 [0.51–1.00] |
| Çözülemezde "çözüm yok" deme, sadece LLM (n = 4 senaryo) | 0.75 [0.30–0.95] | 0.00 [0.00–0.49] | 0.00 [0.00–0.49] | 0.50 [0.15–0.85] |

| Kıyas | Ölçüt | n | Yalnız A | Yalnız B | p (iki yönlü) |
|---|---|---|---|---|---|
| gemma4:12b: A zincir (öz-kontrol kapalı), B sadece LLM | Tam uyumlu program | 4 | 4 | 0 | 0.125 |
| gemma4:12b: A zincir (öz-kontrol kapalı), B sadece LLM | Çözülemezde "çözüm yok" deme | 4 | 1 | 0 | 1.000 |
| qwen3.5:2b: A zincir (öz-kontrol kapalı), B sadece LLM | Tam uyumlu program | 4 | 1 | 0 | 1.000 |
| qwen3.5:2b: A zincir (öz-kontrol kapalı), B sadece LLM | Çözülemezde "çözüm yok" deme | 4 | 1 | 0 | 1.000 |
| qwen3.5:4b: A zincir (öz-kontrol kapalı), B sadece LLM | Tam uyumlu program | 4 | 4 | 0 | 0.125 |
| qwen3.5:4b: A zincir (öz-kontrol kapalı), B sadece LLM | Çözülemezde "çözüm yok" deme | 4 | 4 | 0 | 0.125 |
| qwen3.5:9b: A zincir (öz-kontrol kapalı), B sadece LLM | Tam uyumlu program | 4 | 3 | 0 | 0.250 |
| qwen3.5:9b: A zincir (öz-kontrol kapalı), B sadece LLM | Çözülemezde "çözüm yok" deme | 4 | 2 | 0 | 0.500 |
| A gemma4:12b, B qwen3.5:2b (zincir, öz-kontrol kapalı) | Yorumlama tam eşleşme | 40 | 22 | 0 | <0.001 |
| A gemma4:12b, B qwen3.5:4b (zincir, öz-kontrol kapalı) | Yorumlama tam eşleşme | 40 | 3 | 0 | 0.250 |
| A gemma4:12b, B qwen3.5:9b (zincir, öz-kontrol kapalı) | Yorumlama tam eşleşme | 40 | 1 | 0 | 1.000 |
| A qwen3.5:2b, B qwen3.5:4b (zincir, öz-kontrol kapalı) | Yorumlama tam eşleşme | 40 | 0 | 19 | <0.001 |
| A qwen3.5:2b, B qwen3.5:9b (zincir, öz-kontrol kapalı) | Yorumlama tam eşleşme | 40 | 0 | 21 | <0.001 |
| A qwen3.5:4b, B qwen3.5:9b (zincir, öz-kontrol kapalı) | Yorumlama tam eşleşme | 40 | 0 | 2 | 0.500 |

14 test; birim bazında çoğunluk sonucu (tekrarların yarısından fazlası). Çoklu kıyas düzeltmesi uygulanmadı; Bonferroni eşiği 0.05/14 = 0.0036. n senaryoda ulaşılabilecek en küçük p 2/2^n'dir (4 senaryoda 0.125): büyük p burada 'fark yok' kanıtı değil, ölçümün gücünün düşük olduğunun göstergesidir.

### Bölüm 2

| Ölçüt (n) | gemma4:12b | qwen3.5:2b | qwen3.5:4b | qwen3.5:9b |
|---|---|---|---|---|
| Yorumlama tam eşleşme, öz-kontrol kapalı (n = 20 istek) | 0.95 [0.76–0.99] | 0.25 [0.11–0.47] | 0.90 [0.70–0.97] | 0.55 [0.34–0.74] |
| Yorumlama tam eşleşme, öz-kontrol açık (n = 20 istek) | 0.95 [0.76–0.99] | 0.25 [0.11–0.47] | 0.78 [0.57–0.91] | 0.62 [0.40–0.79] |
| Tam uyumlu program, zincir öz-kontrol kapalı (n = 3 senaryo) | 1.00 [0.44–1.00] | 0.67 [0.21–0.94] | 1.00 [0.44–1.00] | 1.00 [0.44–1.00] |
| Tam uyumlu program, zincir öz-kontrol açık (n = 3 senaryo) | 1.00 [0.44–1.00] | 0.67 [0.21–0.94] | 1.00 [0.44–1.00] | 1.00 [0.44–1.00] |
| Tam uyumlu program, sadece LLM (n = 3 senaryo) | 0.00 [0.00–0.56] | 0.00 [0.00–0.56] | 0.00 [0.00–0.56] | 0.00 [0.00–0.56] |
| Doğru çelişki kümesi, zincir öz-kontrol kapalı (n = 3 senaryo) | 1.00 [0.44–1.00] | 0.00 [0.00–0.56] | 1.00 [0.44–1.00] | 0.67 [0.21–0.94] |
| Doğru çelişki kümesi, zincir öz-kontrol açık (n = 3 senaryo) | 1.00 [0.44–1.00] | 0.00 [0.00–0.56] | 0.56 [0.15–0.90] | 0.67 [0.21–0.94] |
| Çözülemezde "çözüm yok" deme, sadece LLM (n = 3 senaryo) | 0.33 [0.06–0.79] | 0.00 [0.00–0.56] | 0.00 [0.00–0.56] | 0.33 [0.06–0.79] |

| Kıyas | Ölçüt | n | Yalnız A | Yalnız B | p (iki yönlü) |
|---|---|---|---|---|---|
| gemma4:12b: A zincir (öz-kontrol kapalı), B sadece LLM | Tam uyumlu program | 3 | 3 | 0 | 0.250 |
| gemma4:12b: A zincir (öz-kontrol kapalı), B sadece LLM | Çözülemezde "çözüm yok" deme | 3 | 2 | 0 | 0.500 |
| qwen3.5:2b: A zincir (öz-kontrol kapalı), B sadece LLM | Tam uyumlu program | 3 | 2 | 0 | 0.500 |
| qwen3.5:2b: A zincir (öz-kontrol kapalı), B sadece LLM | Çözülemezde "çözüm yok" deme | 3 | 0 | 0 | 1.000 |
| qwen3.5:4b: A zincir (öz-kontrol kapalı), B sadece LLM | Tam uyumlu program | 3 | 3 | 0 | 0.250 |
| qwen3.5:4b: A zincir (öz-kontrol kapalı), B sadece LLM | Çözülemezde "çözüm yok" deme | 3 | 3 | 0 | 0.250 |
| qwen3.5:9b: A zincir (öz-kontrol kapalı), B sadece LLM | Tam uyumlu program | 3 | 3 | 0 | 0.250 |
| qwen3.5:9b: A zincir (öz-kontrol kapalı), B sadece LLM | Çözülemezde "çözüm yok" deme | 3 | 2 | 0 | 0.500 |
| A gemma4:12b, B qwen3.5:2b (zincir, öz-kontrol kapalı) | Yorumlama tam eşleşme | 20 | 14 | 0 | <0.001 |
| A gemma4:12b, B qwen3.5:4b (zincir, öz-kontrol kapalı) | Yorumlama tam eşleşme | 20 | 1 | 0 | 1.000 |
| A gemma4:12b, B qwen3.5:9b (zincir, öz-kontrol kapalı) | Yorumlama tam eşleşme | 20 | 8 | 0 | 0.008 |
| A qwen3.5:2b, B qwen3.5:4b (zincir, öz-kontrol kapalı) | Yorumlama tam eşleşme | 20 | 0 | 13 | <0.001 |
| A qwen3.5:2b, B qwen3.5:9b (zincir, öz-kontrol kapalı) | Yorumlama tam eşleşme | 20 | 2 | 8 | 0.109 |
| A qwen3.5:4b, B qwen3.5:9b (zincir, öz-kontrol kapalı) | Yorumlama tam eşleşme | 20 | 7 | 0 | 0.016 |

14 test; birim bazında çoğunluk sonucu (tekrarların yarısından fazlası). Çoklu kıyas düzeltmesi uygulanmadı; Bonferroni eşiği 0.05/14 = 0.0036. n senaryoda ulaşılabilecek en küçük p 2/2^n'dir (3 senaryoda 0.250): büyük p burada 'fark yok' kanıtı değil, ölçümün gücünün düşük olduğunun göstergesidir.
