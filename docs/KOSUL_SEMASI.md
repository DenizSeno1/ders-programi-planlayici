# Koşul Şeması

Kaynak kod: [`planlayici/kosullar.py`](../planlayici/kosullar.py). Bu belge o dosyayı açıklar;
ikisi çelişirse **kod geçerlidir**.

LLM'in Türkçe isteği çevirdiği, çözücünün girdi olarak aldığı ve değerlendirmenin altın
koşullarla karşılaştırdığı yapı budur. Projedeki bileşenler arasındaki **tek sözleşme**
bu şemadır. Değişirse aynı PR'da istemler, çözücü, denetleyici ve test seti güncellenir.

## Zaman ızgarası

- Günler: `Pazartesi`, `Salı`, `Çarşamba`, `Perşembe`, `Cuma`
- Saatler: `9`–`16`. Her değer bir saatlik dilimin başlangıcıdır (`9` = 09:00–10:00,
  `16` = 16:00–17:00).

## Ortak alanlar

| Alan | Tip | Açıklama |
|------|-----|----------|
| `tip` | metin | Koşul tipi (aşağıda) |
| `zorunlu` | bool | `true`: kesin kural, sağlanmazsa çözüm yok. `false`: tercih |
| `agirlik` | 1–10 | Tercihin önemi (varsayılan 5); zorunlu koşulda yok sayılır |
| `kaynak_metin` | metin | Koşulun çıkarıldığı Türkçe ifade (uzlaşma mesajları için) |

Hedef alanları: `hedef_turu` ∈ `hoca` / `ders` / `grup`, `hedef_id` bölüm verisindeki id
(ör. `H1`, `BMT201`, `G2`). Hedef bir hoca ya da grupsa koşul **onun tüm derslerine** uygulanır.

## Koşul tipleri

| Tip | Anlamı | Alanlar |
|-----|--------|---------|
| `zaman_yasak` | Hedefin hiçbir dersi bu dilimlere konmaz | `hedef_turu`, `hedef_id`, `gunler`, `saatler` |
| `zaman_zorunlu` | Hedefin tüm dersleri yalnızca bu dilimlerde olur | `hedef_turu`, `hedef_id`, `gunler`, `saatler` |
| `ders_blok` | Dersin işlendiği her gün tam N saat art arda işlenir | `ders_id`, `blok_uzunlugu` |
| `ders_derslik` | Dersin tüm saatleri bu derslikte yapılır | `ders_id`, `derslik_id` |
| `gunluk_max_saat` | Hoca/grubun bir günde en fazla N saat dersi olur | `hedef_turu` (hoca/grup), `hedef_id`, `max_saat` |
| `bos_gun` | Hoca/grubun en az bir günü tamamen boş olur | `hedef_turu` (hoca/grup), `hedef_id` |
| `ayni_gun_olmasin` | Listelenen derslerden hiçbir ikisi aynı gün olmaz | `ders_idler` (en az 2) |

`gunler` / `saatler` için `null` "hepsi" demektir. İkisi birden `null` olamaz, boş liste de
verilemez.

## Kanonik yazım kuralları

Aynı anlam her zaman aynı JSON'la yazılır. Yorumlama doğruluğu (`kanonik()` karşılaştırması)
buna dayanır:

| Türkçe | Kanonik |
|--------|---------|
| "sabah" | `saatler: [9, 10, 11, 12]` |
| "öğleden sonra" | `saatler: [13, 14, 15, 16]` |
| "Cuma günü hiç dersi olmasın" (belirli gün boş) | `zaman_yasak`, `gunler: ["Cuma"]`, `saatler: null` |
| "Haftada bir günü boş olsun" (gün belirtilmeden) | `bos_gun` |
| "saat 11'den önce" | `saatler: [9, 10]` (11'den önce başlayan dilimler) |
| "saat 15'ten sonra" | `saatler: [15, 16]` (15 ve sonrasında başlayan dilimler) |
| "10:00 ile 14:00 arası" | `saatler: [10, 11, 12, 13]` |
| "olmasın / gelemiyor" ↔ "olsun / yalnızca … olabilir" | `zaman_yasak` ↔ `zaman_zorunlu`: istek hangi yönde söylüyorsa o |
| "Salı günleri yalnızca sabah gelebiliyor" | `zaman_yasak`, `gunler: ["Salı"]`, `saatler: [13, 14, 15, 16]` (`zaman_zorunlu` tüm dersleri salı sabahına toplardı) |
| "gelemiyor / kesinlikle / olmasın / zorunda" | `zorunlu: true` |
| "tercihen / mümkünse / olursa iyi olur" | `zorunlu: false` |
| Zorunlu/tercih ifadesi yoksa ("… olsun") | `zorunlu: true` |

Karşılaştırmada `kaynak_metin` ve `agirlik` dikkate alınmaz, listeler sıralanır.

## Örnek

İstek: *"Ahmet Hoca cuma günleri gelemiyor, 2. sınıfların dersleri de mümkünse sabah olsun."*

```json
{
  "kosullar": [
    {"tip": "zaman_yasak", "hedef_turu": "hoca", "hedef_id": "H1",
     "gunler": ["Cuma"], "saatler": null,
     "zorunlu": true, "agirlik": 5, "kaynak_metin": "Ahmet Hoca cuma günleri gelemiyor"},
    {"tip": "zaman_zorunlu", "hedef_turu": "grup", "hedef_id": "G2",
     "gunler": null, "saatler": [9, 10, 11, 12],
     "zorunlu": false, "agirlik": 5, "kaynak_metin": "2. sınıfların dersleri de mümkünse sabah olsun"}
  ]
}
```

## Yardımcı fonksiyonlar

| Fonksiyon | Ne yapar |
|-----------|----------|
| `llm_json_semasi()` | LLM yapılandırılmış çıktısı için JSON Schema (tüm alanlar zorunlu) |
| `kosullari_ayristir(veri)` | JSON metni/sözlük → doğrulanmış koşul listesi |
| `referans_hatalari(kosul, bolum)` | Bölümde olmayan id, bölünemeyen blok, uygunsuz derslik gibi hatalar |
| `kanonik(kosul)` | Anlamsal karşılaştırma anahtarı |

## Yeni koşul tipi eklemek

1. `kosullar.py`: yeni sınıf, `Kosul` birliğine ve `KOSUL_TIPLERI`'ne ekle. Gerekirse
   `referans_hatalari`'na da ekle.
2. `cozucu/`: kısıtını yaz.
3. `degerlendirme/denetleyici.py`: `kosul_saglaniyor_mu`'ya ekle.
4. `ajanlar/istemler.py`: tip açıklaması ve bir örnek ekle.
5. Test seti ve bu belge.
