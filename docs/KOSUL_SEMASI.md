# Koşul Şeması

> **TASLAK:** Bu belge 2. adımda (alan modeli + şema) kesinleşecek. Şimdilik planlanan
> koşul tiplerini gösterir. Kesinleşince kaynak `planlayici/kosullar.py` olacak, bu belge
> onu açıklayacak.

LLM'in Türkçe isteği çevirdiği ve çözücünün girdi olarak aldığı yapı budur. Projedeki
bileşenler arasındaki **tek sözleşme** bu şemadır.

## Ortak alanlar (her koşulda)

| Alan | Açıklama |
|------|----------|
| `tip` | Koşul tipi (aşağıdaki listeden) |
| `zorunlu` | `true` → sağlanmazsa çözüm yok sayılır; `false` → tercih |
| `agirlik` | Tercihse önemi (ör. 1–10); zorunluysa yok sayılır |
| `kaynak_metin` | Koşulun çıkarıldığı Türkçe ifade (izlenebilirlik ve uzlaşma mesajı için) |

## Planlanan koşul tipleri

| Tip | Örnek Türkçe istek | Parametreler (taslak) |
|-----|--------------------|-----------------------|
| `hoca_musait_degil` | "Ahmet Hoca cuma günleri gelemiyor" | hoca, gün(ler), saat aralığı (ops.) |
| `hoca_tercih_zaman` | "Ayşe Hoca sabah derslerini tercih ediyor" | hoca, gün(ler), saat aralığı |
| `ders_zaman_yasak` | "Fizik öğleden sonra olmasın" | ders, gün(ler), saat aralığı |
| `ders_zaman_zorunlu` | "Lab dersi perşembe olsun" | ders, gün(ler), saat aralığı |
| `ders_blok` | "Algoritma 2 saat art arda işlensin" | ders, blok uzunluğu |
| `ders_derslik` | "Veri tabanı lab salonunda yapılsın" | ders, derslik |
| `gunluk_max_ders` | "1. sınıfların günde en fazla 3 dersi olsun" | grup veya hoca, sayı |
| `bos_gun` | "2. sınıfların bir günü tamamen boş olsun" | grup veya hoca, gün (ops.) |
| `dersler_ayni_gun_olmasin` | "Matematik ile fizik aynı gün olmasın" | ders listesi |

Gün ve saat değerleri sabit sözlükten seçilir (ör. `Pazartesi` … `Cuma`, saat `9`–`16`
dilim başlangıçları). Böylece LLM serbest metin üretmez.
