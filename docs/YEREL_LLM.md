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

## 2. `.env` ayarı

```ini
LLM_SAGLAYICI=openai_uyumlu
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama        # Ollama yok sayar ama istemci boş kabul etmez
LLM_MODEL=<ollama list'teki tam ad>
LLM_SICAKLIK=0
```

LLM başka bir makinede çalışıyorsa `LLM_BASE_URL` içindeki `localhost` yerine o makinenin
adresini yazın.

## 3. Yapılandırılmış (JSON) çıktı

Ollama'nın OpenAI uyumlu uç noktası `response_format` ile **JSON Schema** kabul eder ve
çıktıyı bu şemaya göre kısıtlar. İstemci, koşul şemasının (`planlayici/kosullar.py`) JSON
Schema'sını buraya verecek. Böylece model geçersiz yapı üretemez. Anlam hatalarını yine
doğrulayıcı ajan yakalar.

## 4. Bağlantı testi

> 4. adımda (ajan iskeleti + LLM arayüzü) bağlantıyı tek komutla test eden bir betik
> eklenecek. Komut buraya yazılacak.

## Denenen modeller

| Model | Boyut | Yorumlama doğruluğu | JSON hatası | Not |
|-------|-------|---------------------|-------------|-----|
|       |       |                     |             |     |
