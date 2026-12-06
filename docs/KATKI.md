# Katkı Düzeni

## Branch

- `main` her zaman çalışır durumda olur ve doğrudan push edilmez.
- Her iş kendi branch'inde yapılır:
  - `ozellik/<konu>`: yeni bileşen (ör. `ozellik/cozucu`, `ozellik/ollama-istemci`)
  - `duzeltme/<konu>`: hata düzeltmesi
  - `deney/<konu>`: deney/ölçüm çalışması
- İş bitince GitHub'da **Pull Request** açılır. Diğer üyelerden biri bakar ve `main`'e
  birleştirilir.

```bash
git switch main
git pull
git switch -c ozellik/konu-adi
# ... çalış, commit et ...
git push -u origin ozellik/konu-adi
# GitHub'da PR aç
```

## Commit mesajları

Türkçe, kısa, ne yapıldığını söyleyen mesajlar yazılır:

```
Çözücüye derslik kapasite kısıtı eklendi
Ayrıştırıcı istemine örnekler eklendi
```

## Kurallar

- `.env`, model dosyaları ve `sonuclar/` repoya **girmez** (`.gitignore` hallediyor).
  API anahtarı veya kişisel yol commit'lenmez.
- Yeni paket gerekiyorsa `requirements.txt`'ye eklenir ve PR açıklamasında nedeni yazılır.
- PR açmadan önce `pytest` geçmelidir.
- **Koşul şeması** (`planlayici/kosullar.py`) değişirse aynı PR'da şunlar da güncellenir:
  `docs/KOSUL_SEMASI.md`, ajan istemleri, çözücü ve test seti.
- Kod yorumları ve açıklamalar Türkçe yazılır.
