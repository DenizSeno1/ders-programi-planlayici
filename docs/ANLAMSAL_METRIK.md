# Anlamsal eşleşme (ikincil ölçüt)

Yorumlama doğruluğunun **ana ölçütü kanonik tam eşleşme** olarak kalıyor (`metrikler.py`): üretilen
koşullar altın koşullarla alan alan aynı mı? Bu ölçüt aynı anlamın farklı yazılışını hata sayar.
Faz 3'teki Y34 hatası böyleydi: perşembe için saatler 9–16 tek tek yazılmış, altın etikette `null`
(bütün gün). Anlamsal eşleşme bu durumları ayırmak için eklenen **ikincil** ölçüttür.

```bash
python -m planlayici.degerlendirme.anlamsal --etiket faz3,faz4      # kayıtlı sonuçlardan yeniden hesap
```

Yeni yorumlama koşularında `anlamsal_tam_eslesme` her örneğe, `anlamsal_tam_eslesme_orani` özete
yazılır. Rapor tabloları (`rapor.py`) alanı olmayan eski sonuç dosyalarında ölçütü örneklerden
yeniden hesaplar.

## Tanım

Her koşul, çözücünün yorumladığı gibi (`planlayici/cozucu/cpsat.py`) **atomlara** ayrılır. İki koşul
listesinin atom kümeleri aynıysa anlamca eşittirler.

| Koşul tipi | Atom |
|---|---|
| `zaman_yasak`, `zaman_zorunlu` | (yasak, ders, gün, saat, zorunlu): ders o dilime konamaz. Zorunlu küme, dışında kalan dilimlerin yasağıdır |
| `ders_derslik` | (derslik, ders, derslik, zorunlu) |
| `ders_blok` | (blok, ders, uzunluk, zorunlu) |
| `gunluk_max_saat` | (gunluk_max, dersler, en çok saat, zorunlu) |
| `bos_gun` | (bos_gun, dersler, zorunlu) |
| `ayni_gun_olmasin` | (ayrı gün, ders1, ders2, zorunlu): her ikili için |

- Hoca ve grup hedefleri derslerine açılır.
- Aynı atom hem zorunlu hem tercih olarak varsa tercih olanı düşer.
- Bölümde olmayan kimlik içeren koşul hiçbir şeyle eşleşmeyen bir atom verir.

Böylece şunlar eşit sayılır:
- `saatler: null` ile `[9, ..., 16]`;
- "yalnızca sabah" (`zaman_zorunlu` 9–12) ile "öğleden sonra olmasın" (`zaman_yasak` 13–16);
- hoca hedefi ile hocanın derslerine tek tek yazılmış koşullar;
- üç ders için tek `ayni_gun_olmasin` ile üç ikili.

Kanonik eşleşme anlamsal eşleşmeyi gerektirir, tersi gerekmez (testte sınanıyor).

## Sınırlar

- Zorunlu koşullarda atom kümeleri aynıysa çözücünün kabul ettiği programlar da aynıdır. Tercihlerde
  istenen şey aynıdır ama ceza yapısı değişebilir: bir tercih yerine üç ikili tercih, çözücüde üç ayrı
  ceza demek.
- Ağırlık (`agirlik`) karşılaştırılmaz; kanonik ölçütte de karşılaştırılmıyor.
- Atomlar koşulların kendi anlamına bakar, bölümün başka kısıtlarıyla etkileşimine bakmaz. Örneğin
  hocanın zaten hiç dersi olmayan bir saati yasaklamak programı değiştirmez ama atom farkı sayılır.
- Ölçüt Faz 3 sonuçlarından **sonra** tanımlandı (Y34'ten yola çıkarak). Tanım Faz 4 ölçümü
  sürerken commit'lendi ve Faz 4 sonuçlarına göre değiştirilmedi. Ana ölçüt değişmedi; anlamsal
  ölçüt hep onun yanında verilir.

## Faz 3'e uygulanması

`python -m planlayici.degerlendirme.anlamsal --etiket faz3` (yorumlama test seti, qwen3.5:9b, 3'er koşu):

| Öz-kontrol | Kanonik tam eşleşme | Anlamsal tam eşleşme | Yalnızca anlamca doğru |
|---|---|---|---|
| kapalı | 0.95 ± 0.00 | 0.95 ± 0.00 | – |
| açık | 0.94 ± 0.01 | 0.95 ± 0.00 | Y34 (3 koşunun 1'inde) |

Kanonik olarak doğru olup anlamca yanlış çıkan örnek yok. Faz 3'teki iki kalıcı hata (Y21, Y33)
anlamca da hata: Y21'de "3'ten sonra" 14–16 diye çıkarılıyor (altın 15–16); Y33'te fazladan bir
tercih koşulu üretiliyor. Yani Faz 3'te gösterim farkı yalnızca Y34'ün bir koşusundaydı; anlamsal ölçüt
sonuçları neredeyse değiştirmiyor.

## Faz 4'e uygulanması

`python -m planlayici.degerlendirme.anlamsal --etiket faz4` (iki bölüm, üç yeni model ve bölüm 2'de
qwen3.5:9b; 3'er koşu). Tanım Faz 4 ölçümü sürerken commit'lendi (`d8e3ca2`) ve sonuçlar geldikten
sonra değiştirilmedi. Kanonik ve anlamsal oranın farklı çıktığı satırlar yalnızca şunlar:

| Set | Model | Öz-kontrol | Kanonik tam eşleşme | Anlamsal tam eşleşme | Yalnızca anlamca doğru |
|---|---|---|---|---|---|
| yorumlama | qwen3.5:2b | kapalı ve açık | 0.42 ± 0.00 | 0.45 ± 0.00 | Y20 (3 koşunun 3'ünde) |
| yorumlama2 | qwen3.5:4b | açık | 0.78 ± 0.06 | 0.80 ± 0.05 | EY11 (3 koşunun 1'inde) |

- Y20 ("Fizik dersi mümkünse öğleden sonra olmasın"): 2b "sabah olsun" diye yazıyor (`zaman_zorunlu`
  9–12, tercih). Anlamca aynı; tercih olduğu için ceza yapısı farklı olabilir (yukarıda, Sınırlar).
- EY11 ("mümkünse sabah olmasın"): 4b üç koşuda üç farklı koşul yazdı. Yalnızca biri ("öğleden sonra
  olsun") anlamca doğru; öteki ikisi isteğin tersi.

Öteki bütün satırlarda iki oran aynı. Kanonik doğru olup anlamca yanlış çıkan örnek yine yok.
Modellerin sıralaması anlamsal ölçütle de değişmiyor: Faz 4'teki farklar gösterimden değil, anlam
hatalarından geliyor (ayrıntı: [GENELLEME.md](GENELLEME.md#sonuçlar)).
