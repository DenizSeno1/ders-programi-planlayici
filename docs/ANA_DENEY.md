# Ana deney (Faz 3): bizim sistem vs sadece LLM

Bu belge deneyin ayarlarını ve kurallarını **ölçümlerden önce** sabitler (önceden kayıt).
Sonuçlar ölçümden sonra en alta eklenir; yukarıdaki bölümler sonuçlara bakılarak değiştirilmez.

## Sorular

Aynı model ve aynı sıcaklıkla:

1. Zincir (LLM ajanları + CP-SAT), isteklere uyan geçerli programı sadece LLM'den daha sık
   üretiyor mu?
2. Çözülemez isteklerde zincir çelişen koşulları doğru buluyor mu? Sadece LLM program uydurmak
   yerine "çözüm yok" diyebiliyor mu?
3. Maliyet: senaryo başına süre ve LLM çağrısı.

## Sabit ayarlar

| Ayar | Değer | Neden |
|---|---|---|
| Model | qwen3.5:9b (Ollama 0.40.21) | Faz 1–2'de ölçülen tek model |
| Sıcaklık | 0 | Tekrarlanabilirlik |
| JSON modu | `sema` | Faz 2'de şemaya uymayan JSON çıkmadı |
| Düşünme | kapalı (`LLM_DUSUNME=none`) | Geliştirme setinde 39/40, örnek başına 1,2 sn. Açık ayar örnek başına ~50 sn ve geliştirme setinde hiç ölçülmedi |
| Bağlam | 8192 (`OLLAMA_CONTEXT_LENGTH`) | Faz 1'deki ayar |
| İstem | v2 (`istem_surumu` `ca80d8a1cf`, #3) | Faz 3'te istem değişmez |
| Çözücü süre sınırı | 30 sn | Varsayılan |
| Bölüm verisi | `veriler/ornek_bolum.json` | 14 ders, 40 ders saati |

## Yöntemler

| Yöntem | Ne yapar |
|---|---|
| Zincir, öz-kontrol kapalı (`--llm-kontrol-yok`) | Ajanlar koşulları çıkarır, doğrulayıcı yalnızca kuralla denetler, CP-SAT programı kurar; çözüm yoksa uzlaştırıcı çelişkiyi açıklar |
| Zincir, öz-kontrol açık | Aynısı; doğrulayıcı ayrıca LLM ile denetler. Öz-kontrolün varsayılanı ekipçe kararlaştırılmadığı için ikisi de koşulur |
| Sadece LLM | Programın tamamını tek çağrıda LLM yazar. İstemi bölüm verisini, derslik tür ve kapasitelerini, temel kuralları eksiksiz içerir; "çözüm yok" diyebilir. Tek deneme, geri besleme yok |
| Altın | Altın koşullar doğrudan çözücüye verilir: LLM'siz üst sınır, senaryo etiketlerinin sınaması |

## Setler ve tekrar

- **Senaryo seti** (`deneyler/senaryolar.json`): 8 senaryo, 4 çözülebilir, 4 çözülemez
  (beklenen çelişki kümesiyle).
- **Yorumlama test seti** (40 istek): Faz 2'de son istemle bir kez ölçüldü. Burada yalnızca
  tekrarlar arası oynamayı görmek için yeniden koşulur; istem değişmediği için ayar yapılmaz.
- Her yöntem × set **3 kez** koşulur (`--tekrar 3 --etiket faz3`). Sıcaklık 0 olduğu için
  tekrarlar yalnızca koşudan koşuya oynamayı ölçer; sonuçlar birebir aynı çıkarsa bu da bulgudur.

## Kurallar

1. Ölçümler başladıktan sonra istem, kod ve ayar değişmez. Senaryo sonuçlarına bakarak hiçbir
   şey ayarlanmaz.
2. Altyapı hatası çıkarsa (çökme, bağlantı kopması) düzeltilir, **bütün** ölçümler baştan
   koşulur ve hata raporlanır.
3. Bütün koşular raporlanır; hiçbir koşu atılmaz.
4. Ana ölçütler önceden belirlendi:
   - Çözülebilir senaryolarda **tam uyumlu çözüm oranı** (temel kurallar + bütün zorunlu altın koşullar)
   - Çözülemez senaryolarda **açıkça "çözüm yok" deme** ve **doğru çelişki kümesi** oranı
   - Senaryo başına **süre** ve **LLM çağrısı**
5. Her ölçüt ortalama ± örneklem standart sapması (n = 3) ve senaryo bazında "kaç tekrarda
   başarılı" olarak verilir.

## Komutlar

```bash
export LLM_DUSUNME=none        # PowerShell: $env:LLM_DUSUNME = "none"
python -m planlayici.degerlendirme --set senaryo   --yontem altin                       --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set senaryo   --yontem sadece_llm                  --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set senaryo   --yontem zincir --llm-kontrol-yok    --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set senaryo   --yontem zincir                      --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set yorumlama --yontem zincir --llm-kontrol-yok    --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set yorumlama --yontem zincir                      --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme.rapor --etiket faz3 --tekrarli --cikti faz3.md
```

## Önceden bilinen sınırlar

- 8 senaryo küçük bir set: çözülebilir ya da çözülemez grubunda bir senaryo oranın 0,25'i.
- Tek bölüm verisi, tek model. Genelleme Faz 4'te ikinci bölüm verisiyle ölçülecek.
- Sadece LLM tek denemede çalışır. İhlalleri geri besleyip yeniden deneyen daha güçlü bir kıyas
  denenmedi; zincirin doğrulayıcısı ise 3 denemeye kadar düzeltme yapabiliyor.
- Senaryoları ve altın etiketleri ekip yazdı. Etiketler `altin` yöntemiyle sınanıyor:
  çözülebilirde çözüm bulunmalı, çözülemezde bulunmamalı ve çelişki kümesi beklenenle aynı olmalı.
- Ölçümlerden önce iki yöntem, senaryo setinde olmayan uydurma isteklerle bir kez denendi
  (duman testi): ikisi de uçtan uca çalıştı. Sadece LLM'in programı eksik çıktı (40 saatin 24'ü).
  Bu deneme hiçbir ayarı değiştirmedi.

## Sonuçlar

Ölçümden sonra eklenecek.
