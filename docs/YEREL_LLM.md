# Yerel LLM Bağlama (Ollama)

Proje, LLM'e **OpenAI uyumlu** bir uç nokta üzerinden bağlanır. Ollama bu uç noktayı
`http://localhost:11434/v1` adresinde sunar. Kod tarafında başka bir şey değişmez,
yalnızca `.env` ayarlanır.

## 1. Ollama kurulumu ve model

1. https://ollama.com adresinden Ollama'yı kurun.
2. Bir model indirin (model adı https://ollama.com/library üzerinden seçilir):

   ```bash
   ollama pull <model-adi>
   ollama list          # indirilen modeller ve tam adları
   ```

3. Sunucunun çalıştığını kontrol edin:

   ```bash
   curl http://localhost:11434/v1/models
   ```

**Model seçerken:** Bu projede LLM'den iki şey bekleniyor: **Türkçe anlama** ve
**düzgün JSON üretme**. Makinenin RAM/VRAM'ine sığan en büyük talimat (instruct) modelini
seçin. Birkaç modeli test seti üzerinde deneyip sonucu aşağıdaki tabloya yazın.

### Bağlam penceresi (önemli)

Ollama, 24 GB'tan az VRAM'de varsayılan olarak **4K token** bağlam kullanır. Ayrıştırıcının
sistem istemi tek başına ~2–2,5K token tutar; doğrulayıcının geri bildirim turları ve düşünen
modellerin düşünce metni eklenince 4K aşılabilir. Ollama bu durumda hata vermez, istemi
**sessizce kırpar** ve skorlar açıklanamayan biçimde düşer. Bağlamı en az 8K yapın:

```powershell
setx OLLAMA_CONTEXT_LENGTH 8192   # sonra Ollama'yı sistem tepsisinden kapatıp açın
```

Ya da Ollama uygulamasında **Settings → Context length**. OpenAI uyumlu uç noktada bağlam istek
başına ayarlanamaz. `python -m planlayici.llm.dene` istemin token sayısını gösterir; deney
komutu, uzunluk sınırında kesilen cevap olursa uyarır.

Ayarın tuttuğunu görmek için:

- `python -m planlayici.kontrol --model-yukle`: modeli belleğe yükler ve Ollama'nın bildirdiği bağlam
  uzunluğunu okur. 8192'den kısaysa hata verir.
- Panel bağlamı üst barda gösterir ve kısaysa uyarır.
- Kurulum betiği (`kurulum.cmd`) ayarı Windows'ta okur; kısaysa ayarlamayı sorar.

## 2. `.env` ayarı

```ini
LLM_SAGLAYICI=openai_uyumlu
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama        # Ollama yok sayar ama istemci boş kabul etmez
LLM_MODEL=<ollama list'teki tam ad>
LLM_SICAKLIK=0
LLM_JSON_MODU=sema        # sema | json_object | kapali (bkz. 3)
LLM_DUSUNME=              # düşünen modellerde: none | low | medium | high; boş = model varsayılanı
LLM_ZAMAN_ASIMI_SN=300    # tek çağrı için en uzun bekleme
```

LLM başka bir makinede çalışıyorsa `LLM_BASE_URL` içindeki `localhost` yerine o makinenin
adresini yazın. Ollama'yı ağa açmak ve güvenlik notu: [KURULUM.md](KURULUM.md), "Başka bilgisayardaki
Ollama'yı kullanmak".

Yalnızca panel için bir ayar daha var: `LLM_KAYIT`. `oynat` yazılırsa panel LLM'i hiç çağırmaz,
kayıttaki cevapları kullanır (Ollama'sız demo). `kaydet` yazılırsa canlı cevapları kayda da yazar.
Deney komutları bu ayarı okumaz. Ayrıntı: [KURULUM.md](KURULUM.md), "Kayıttan oynatma".

## 3. Yapılandırılmış (JSON) çıktı

Ollama'nın OpenAI uyumlu uç noktası `response_format` ile **JSON Schema** kabul eder ve
çıktıyı bu şemaya göre kısıtlar. İstemci, koşul şemasının (`planlayici/kosullar.py`) JSON
Schema'sını buraya verir. Böylece model geçersiz yapı üretemez. Anlam hatalarını yine
doğrulayıcı ajan yakalar.

**Alan sırası önemli.** Kısıtlı üretimde model alanları şemadaki sırayla yazar. Pydantic'in
sırasında `tip` bazı türlerde sonda kaldığı için `zaman_yasak`/`zaman_zorunlu` seçilemiyor,
"perşembe gelemiyor" gibi bir istek `gunluk_max_saat`'e dönüşüyordu. Ayrıştırıcı bu yüzden
şemayı gönderirken her türde `tip`'i başa alır (`ayristirici.llm_cikti_semasi`). Şemanın
kendisi değişmez.

`LLM_JSON_MODU` ile değiştirilebilir:

| Değer | Ne gönderilir | Ne zaman |
|-------|---------------|----------|
| `sema` (varsayılan) | `response_format: json_schema` | Çoğu model ve sunucu |
| `json_object` | `response_format: json_object` | Model/sunucu karmaşık şemada zorlanıyor ya da 400 hatası veriyor |
| `kapali` | hiçbiri; JSON serbest metinden ayıklanır | Yapılandırılmış çıktıyı desteklemeyen sunucu |

**Düşünen modeller** (ör. Qwen3.5, Gemma 4, gpt-oss) cevaptan önce uzun bir düşünce metni
üretebilir: daha yavaştır ve bağlamı doldurur. `LLM_DUSUNME=none` düşünmeyi kapatır (Ollama'da
`reasoning_effort`; gpt-oss tamamen kapatmaz, en düşük düzeye iner). Cevaba karışan
`<think>...</think>` bölümleri JSON ayıklanırken atılır. Düşünme açık/kapalı kıyası raporda
bir bulgu olabilir.

## 4. Bağlantı testi

```bash
python -m planlayici.llm.dene
```

Bu komut üç adım çalıştırır: kısa bir Türkçe soru, JSON şemalı küçük bir istek ve
ayrıştırıcı ajanın **gerçek istemiyle** test setinde olmayan örnek bir isteğin koşula
çevrilmesi. Her adımın süresini ve token sayısını, son adımda koşulun beklenenle aynı olup
olmadığını yazdırır. Mock moddaysanız bunu söyler. Bağlantı/model hatalarında ne yapılacağını
Türkçe olarak gösterir.

Öteki komutlar da (zincir, demo, deneyler) sunucuyu baştan dener: Ollama kapalıysa ya da model kurulu
değilse nedenini yazıp durur. Deney komutu böylece her örneği hatalı sayan bir sonuç dosyası yazmaz.

Kurulumun bütününü (Python, paketler, `.env`, Ollama, model, bağlam penceresi) tek komutla
denetlemek için: `python -m planlayici.kontrol --model-yukle`.

Sonra zinciri gerçek LLM ile deneyin:

```bash
python -m planlayici "Ahmet Hoca cuma günleri gelemiyor" "2. sınıfların dersleri mümkünse sabah olsun"
```

## 5. Nereden iyileştirilir?

- **İstemler:** `planlayici/ajanlar/istemler.py`. Tüm istemler ve az-örnekli (few-shot) örnekler
  burada. `deneyler/` altındaki setlerin cümlelerini istemlere **koymayın**; ölçüm şişer
  (`test_istemlerde_set_cumlesi_yok` bunu denetler). İstemi geliştirme setinin
  (`--set gelistirme`) hatalarına bakarak düzeltin, test setini en sonda bir kez ölçün.
- **Doğrulayıcı döngüsü:** `planlayici/ajanlar/yorumlayici.py` (`max_deneme`).
- **Şema sorunları:** Küçük modeller `$defs`/`anyOf` içeren karmaşık şemada zorlanabilir.
  O zaman `.env`'de `LLM_JSON_MODU=json_object` denenebilir; şema kontrolünü yine
  doğrulayıcı yapar.

## Denenen modeller

`python -m planlayici.degerlendirme.rapor` bu tablonun ayrıntılı hâlini (model, JSON modu,
düşünme, LLM kontrolü, F1, zorluk kırılımı, ilk denemede geçerli oranı, süre) sonuç
dosyalarından üretir.

| Model | Boyut | Yorumlama doğruluğu | JSON hatası | Not |
|-------|-------|---------------------|-------------|-----|
| qwen3.5:9b | 9B, 6,6 GB indirme | Test seti, istem v2, tam eşleşme: düşünme kapalı **38/40** (öz-kontrol kapalı) / **39/40** (açık); düşünme açık **37/40** (öz-kontrol açık). İstem v0'da sırasıyla 36 / 36 / 39 idi. Faz 3'te aynı ayarla 3 tekrar (düşünme kapalı): öz-kontrol kapalı 38, 38, 38; açık 37, 38, 38. Açık ayardaki tek koşuluk 39 tekrarlanmadı ([ANA_DENEY.md](ANA_DENEY.md#sonuçlar)). | Şemaya uymayan JSON yok (`sema`). Uzunluk sınırında kesilen cevap: düşünme açık 5/82 çağrı (bir örnekte üç denemede de JSON çıkmadı), kapalı + öz-kontrol 2/126. | RTX 5070 Ti 16 GB, bağlam 8192, sıcaklık 0, tek koşu. Örnek başına: düşünme kapalı 1,2 sn (öz-kontrolle 8 sn), açık ~50 sn. Düşünme kapalıyken LLM öz-kontrolü çoğunlukla yanlış alarm veriyor (Faz 2 PR'ı). Faz 4, ikinci bölüm (20 istek): öz-kontrol kapalı 11/20, açık 12–13/20; düşüşün çoğu kimliği başı kırpılmış yazmaktan (EH7 yerine H7) ([GENELLEME.md](GENELLEME.md#sonuçlar)). |
| qwen3.5:2b | 2B, 2,7 GB indirme | Faz 4, istem v2, düşünme kapalı, 3 tekrar: test seti 17/40, ikinci bölüm 5/20; öz-kontrol sonucu değiştirmiyor. | Uzunluk sınırında kesilen cevap: ilk bölümde 3 (sadece LLM), ikinci bölümde 0. | Zincirde çelişkileri kaçırıyor, çözülemez senaryolarda bile program veriyor. Bu istemlerle önerilmez. |
| qwen3.5:4b | 4B, 3,3 GB indirme | Faz 4: öz-kontrol kapalı test seti 36/40, ikinci bölüm 18/20; açıkken 0,82 ve 0,78'e düşüyor. | Kesilen cevap: 10 ve 4 (15'er koşu), hepsi öz-kontrollü koşularda. | Öz-kontrol isteklerin çoğunu reddedip fazladan koşul ekletiyor; kapalı kullanılmalı. İstek başına 0,8–0,9 sn (öz-kontrolle 5,6–7,6). |
| gemma4:12b | 12B, 8,0 GB indirme | Faz 4: test seti 39/40, ikinci bölüm 19/20; iki öz-kontrol ayarında ve üç tekrarda aynı. | Kesilen cevap yok. | Faz 4'ün en iyisi; tek hatası "konmasa da olur" izin cümlesi. İstek başına 0,7–0,8 sn (öz-kontrolle 1,4); öz-kontrol hiçbir isteği reddetmedi. |
