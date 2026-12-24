# Ekip rehberi

Kurulum, çalıştırma, deneme ve teslime kadar kalan işler (25 Aralık 2026). Projeyi kendi
bilgisayarınızda kurmak, komutları denemek, sonuçları yeniden üretmek ve kalan işleri bitirmek için
gerekenler burada. Ayrıntılı belgelere bağlantı veriliyor; önce bu belgeyi okuyun.

## 1. Durum

**Bitenler** (kodda ve açık PR'larda):

- Zincir gerçek yerel LLM'lerle çalışıyor: ayrıştırıcı → doğrulayıcı → CP-SAT çözücü → çözüm yoksa
  uzlaştırıcı.
- İstemler geliştirme setinde ayarlandı (Faz 2), sonra donduruldu.
- Ana deney (Faz 3): zincir, sadece LLM ve altın; qwen3.5:9b, 3 tekrar. [ANA_DENEY.md](ANA_DENEY.md)
- Genelleme ve model kıyası (Faz 4): ikinci bölüm, dört model (qwen3.5 2b/4b/9b, gemma4:12b).
  [GENELLEME.md](GENELLEME.md)
- Ekler: program kalitesi aşaması, anlamsal ölçüt, HTML demo, yeniden puanlama komutu.
- Etkileşimli panel: tarayıcıda istek yazıp programı görmek, her ajana ne sorulup ne cevap geldiğini
  izlemek, koşullarla oynamak, deney sonuçlarına örnek örnek bakmak (`python -m planlayici.panel`).
  [PANEL.md](PANEL.md)
- Rapor ve sunum taslağı; kaynakça doğrulandı ve APA 7'ye çevrildi; ders adı ve ekip yazıldı;
  Y33/EY18 kararı verildi. [RAPOR_TASLAGI.md](RAPOR_TASLAGI.md),
  [SUNUM_TASLAGI.md](SUNUM_TASLAGI.md)
- Uzlaşma önerileri çözücüyle sınanıyor: panelde ✓ / ✗ ve **Uygula**; dört modelde ölçüldü.
  [UZLASMA_DENETIMI.md](UZLASMA_DENETIMI.md)
- Program hazırken gelen yeni istek programı baştan kurdurmuyor: LLM yalnızca yeni isteği okuyor, çözücü
  en az dersi oynatarak güncelliyor. Çelişkide her koşulun en küçük gevşetmesini çözücü buluyor.
  [YENIDEN_PLANLAMA.md](YENIDEN_PLANLAMA.md)
- Raporun sayılarına güven aralıkları ve kıyas testleri eklendi (sonradan yapılan analiz).
  [BELIRSIZLIK.md](BELIRSIZLIK.md)
- Tek komutla kurulum (Windows, macOS, Linux), kurulum denetimi, Ollama'sız demo için kayıttan
  oynatma ve GitHub'da otomatik testler (CI). [KURULUM.md](KURULUM.md)
- 299 test var; hepsi geçiyor. Bir işletim sistemine özgü olanlar öbürlerinde atlanıyor (Windows'ta 2,
  macOS ve Linux'ta 1).

**Kalanlar.** Kod tarafında bekleyen iş yok; kalanlar insan işi:

| # | İş | Kim (öneri) | Ayrıntı |
|---|---|---|---|
| 1 | Kurulum; testleri ve paneli çalıştırmak | Herkes | Bölüm 2 |
| 2 | Açık PR'ları sırayla incelemek ve birleştirmek (#4'ten başlayarak) | Deniz | Bölüm 5 |
| 3 | Araçla yazılan setlerin etiket kontrolü (Y33/EY18 kararı verildi: etiket olduğu gibi kaldı) | Furkan ve Deniz | [ETIKET_KONTROLU.md](ETIKET_KONTROLU.md) |
| 4 | Kaynakçanın bağlantılarını açıp kontrol etmek (APA 7'ye çevrildi; ders başka biçim isterse çevirmek) | Göktuğ | Bölüm 7 |
| 5 | Raporu kendi cümlelerinizle yazmak, [EKİP] yerlerini doldurmak | Göktuğ: 1–3. bölümler; Furkan: 4–5; herkes: 6–7 ve ekler | Bölüm 7 |
| 6 | Slaytları gözden geçirmek (deste hazır) ve demo provası | Furkan: slaytlar; Samet: demo | Bölüm 8 |
| 7 | Teslim tarihini yol haritasına yazmak; kalan kilometre taşlarını işaretlemek | Deniz | `docs/YOL_HARITASI.md` (PR #11 ile güncellendi) |

Dağılım YOL_HARITASI.md'deki öneriye göre; ekipçe netleştirin. Dört model Samet'in bilgisayarında kurulu
ve süreler orada ölçüldü; LLM'li ölçüm ve demo için en kolayı o makine.

## 2. Kurulum

Komutlar Windows (PowerShell) için. macOS / Linux'ta `.\kurulum.cmd` yerine `./kurulum.sh`,
`.\baslat.cmd` yerine `./baslat.sh`, `.\.venv\Scripts\python.exe` yerine `.venv/bin/python`.
Ayrıntılar, seçenekler ve kurulum sorunları: [KURULUM.md](KURULUM.md).

### 2.1 Gerekenler

| | Sürüm | Not |
|---|---|---|
| Git | güncel | `git --version` |
| Python | 3.12, 3.13 ya da 3.14 | 3.15 desteklenmiyor: OR-Tools'un paketi yok. Ölçümler 3.14.10 ile yapıldı. Kurulum betiği uygun sürümü bulur; Windows'ta yoksa winget'le kurmayı önerir |
| Ollama | 0.40 ya da üstü | Yalnızca canlı LLM için. Ölçümler 0.40.21 ile yapıldı. Ollama'sız bilgisayarda panel demosu kayıttan oynar (2.2) |
| Disk | ~1 GB; modellerle 9–21 GB | gemma4:12b 8,0 GB, qwen3.5:9b 6,6 GB, qwen3.5:4b 3,3 GB, qwen3.5:2b 2,7 GB |
| Ekran kartı | isteğe bağlı | gemma4:12b ekran kartında 8,8 GB ister. Daha küçük kartta ya da yalnız işlemciyle de çalışır ama yavaşlar: RTX 5070 Ti'de 7–8 sn süren üç istek, güçlü bir masaüstü işlemcide 81 sn sürdü ([KURULUM.md](KURULUM.md)) |

Repoyu kısa bir klasöre indirin (ör. `C:\projeler`). Yol çok uzunsa ortools kurulurken *"DLL load
failed ... Dosya adı veya uzantısı çok uzun"* hatası çıkar.

### 2.2 Repo ve kurulum betiği

PowerShell'de:

```powershell
New-Item -ItemType Directory -Force C:\projeler | Out-Null
cd C:\projeler
git clone https://github.com/DenizSeno1/ders-programi-planlayici.git
cd ders-programi-planlayici
git switch ozellik/yeniden-planlama
.\kurulum.cmd
```

Betiğin yaptıkları:

- Python 3.12–3.14'ü bulur, `.venv`'i kurar ve paketleri yükler.
- `.env` yoksa oluşturur: gemma4:12b, düşünme kapalı. Ollama yoksa panelin kayıttaki cevaplarla
  açılmasını önerir.
- Sonuç zip'ini (Bölüm 4) İndirilenler'de ya da Masaüstü'nde bulursa açmayı sorar.
- Ollama'yı, modeli ve bağlam penceresini denetler.
- Testleri ve kurulum denetimini çalıştırır.

İndirmeden ya da sistem ayarını değiştirmeden önce sorar. Sonunda paneli açın: `.\baslat.cmd`.

- Testlerde `297 passed, 2 skipped` yazmalı. Atlanan testler yalnızca macOS / Linux'ta anlamlı olanlar.
- `ozellik/yeniden-planlama`, PR'lar birleşene kadar her şeyin (panelin son hâli, doğrulanmış öneriler
  ve kurulum dahil) bir arada olduğu dal.
  - Önceden kurduysanız: `git fetch`, `git switch ozellik/yeniden-planlama`, `git pull`, sonra
    `.\kurulum.cmd`.
    Var olan `.venv`'i ve `.env`'i korur, paketleri denenmiş sürümlere getirir.
  - PR'lar birleşince: `git switch main` ve `git pull`.
- **Ollama'sız bilgisayarda** (ör. sunum bilgisayarı): `.\kurulum.cmd --kayittan`. Panel, demonun
  akışlarını gerçek modelin (gemma4:12b) kaydedilmiş cevaplarıyla gösterir. Canlı modele dönmek için:
  `.\kurulum.cmd --canli`. Ayrıntı: [KURULUM.md](KURULUM.md), "Kayıttan oynatma".
- git'siz (zip ile), elle ya da internetsiz kurulum ve paneli aynı ağdaki başka bilgisayardan açmak:
  [KURULUM.md](KURULUM.md).
- Aşağıdaki `python ...` komutları sanal ortamın Python'uyla çalışır. Ortamı etkinleştirin
  (`.\.venv\Scripts\Activate.ps1`) ya da `python` yerine `.\.venv\Scripts\python.exe` yazın.
  `Activate.ps1` *"running scripts is disabled on this system"* hatası verirse ikincisi.
- Türkçe karakterler bozuk görünürse ya da `UnicodeEncodeError` çıkarsa oturumda bir kez
  `$env:PYTHONUTF8 = "1"` yazın. Betikler bunu kendileri yapar.
- Kurulumu sonradan denetlemek için: `python -m planlayici.kontrol`.

### 2.3 LLM'siz deneme

En kolayı panel:

```powershell
.\baslat.cmd
```

Tarayıcıda panel açılır. Başlangıç ekranında **LLM'siz: yalnızca çözücü** kartına tıklayın ya da soldan
bir senaryo seçip (ör. S7) **Altın koşullarla çöz**'e basın: program 1–2 saniyede gelir. Koşulları
kapatıp açın, zorunluyu tercihe çevirin; program her değişiklikte en az ders oynatılarak güncellenir.
S1–S4 çelişkili senaryolar: her çelişen koşulun altında çözücünün bulduğu en küçük gevşetme çıkar.
Ayrıntı: [PANEL.md](PANEL.md). Kapatmak için komut penceresinde Ctrl+C.

Bu komutlar model istemez; Ollama kapalıyken ve internetsiz de çalışır:

| Komut | Ne görürsünüz |
|---|---|
| `python -m planlayici --kosullar veriler/ornek_kosullar.json --kalite` | Dört örnek koşul, `Durum: cozuldu` ve üç sınıfın haftalık tablosu (`MAT101@AMFI`: ders@derslik) |
| `python -m planlayici.demo --senaryo S7 --altin --ac` | Tarayıcıda S7'nin programı (raporun Şekil 4'ü); koşulların hepsi sağlanmış |
| `python -m planlayici.demo --senaryo S1 --altin --ac` | "Çözüm yok", çelişen koşullar ve kural tabanlı açıklama (LLM'siz kipte uzlaştırıcının yedeği) |
| `python -m planlayici.demo --senaryo ES4 --altin --ac` | İkinci bölümden (Elektrik-Elektronik) bir program |
| `python -m planlayici.degerlendirme --set senaryo --yontem altin --etiket deneme` | Altın koşullarla 8 senaryo: çözülebilirlerde tam uyum, çözülemezlerde doğru çelişki kümesi. Sonuç `sonuclar/` altına JSON olarak yazılır |

### 2.4 Yerel LLM (Ollama)

Ayrıntı: [YEREL_LLM.md](YEREL_LLM.md). Kısaca:

1. Ollama'yı kurun: https://ollama.com/download ya da `winget install --id Ollama.Ollama -e`. Kurulunca
   sistem tepsisinde çalışır.
2. Bağlam penceresini 8192 yapın, sonra Ollama'yı sistem tepsisinden kapatıp yeniden açın. Bu adım
   atlanırsa Ollama uzun istemi hata vermeden kırpar ve sonuçlar açıklanamayan biçimde düşer.
   Kurulum betiği ayarı okur; 8192'den küçükse ayarlamayı sorar.

   ```powershell
   setx OLLAMA_CONTEXT_LENGTH 8192
   ```

3. Modeli indirin. Demo ve günlük kullanım için gemma4:12b (Faz 4'ün en doğrusu). İstemler qwen3.5:9b
   ile ayarlandı. Ölçümleri tekrarlayacak olan dört modeli de indirmeli (Bölüm 6). Kurulum betiği
   gemma4:12b yoksa indirmeyi sorar.

   ```powershell
   ollama pull gemma4:12b
   ollama pull qwen3.5:9b
   ollama list
   ```

4. Kurulum betiği `.env`'i bu ayarlarla oluşturur. `.env`'i önceden elle oluşturduysanız şu üç
   satırı değiştirin; diğerleri `.env.example`'daki gibi kalsın (adres `http://localhost:11434/v1`,
   sıcaklık 0, `LLM_JSON_MODU=sema`). Ölçümler bu ayarlarla yapıldı.

   ```ini
   LLM_SAGLAYICI=openai_uyumlu
   LLM_MODEL=gemma4:12b
   LLM_DUSUNME=none
   ```

5. Bağlantıyı deneyin: `python -m planlayici.llm.dene`. gemma4:12b ile beklenen çıktı (süreler kısaltıldı):

   ```text
   1) Serbest cevap (...): Ankara.
   2) Şemalı cevap (...): {"sehir": "Ankara", "nufus_milyon": 5.8}
   3) Ayrıştırıcı (...): 'Mehmet Hoca perşembe günleri gelemiyor.' -> [{'zorunlu': True, 'hedef_turu': 'hoca', 'hedef_id': 'H3', 'gunler': ['Perşembe'], 'saatler': None, 'tip': 'zaman_yasak'}]
      Beklenen koşulla: AYNI
   ```

   İlk çağrı modeli belleğe yükler; yarım dakikayı bulabilir.

6. Hepsini birden denetleyin: `python -m planlayici.kontrol --model-yukle`. Modeli belleğe yükleyip
   bağlam penceresini ve modelin ne kadarının ekran kartında olduğunu ölçer.

**Model değiştirmek:** Ortam değişkeni `.env`'i ezer. `$env:LLM_MODEL = "qwen3.5:9b"` yazarsanız o
PowerShell penceresinde bu model kullanılır; pencere kapanınca `.env`'deki değere dönülür. Kalıcı bir
`LLM_MODEL` ortam değişkeni tanımlanmışsa `.env`'deki değer hiç okunmaz.

### 2.5 LLM'li deneme

Panelde (`.\baslat.cmd` ya da `python -m planlayici.panel`) başlangıç kartlarından birine tıklayın ya da
istekleri yazıp **LLM ile planla**'ya basın. Ajanların adımları canlı görünür; **Ajan kaydı**'nda bir
çağrıya tıklayınca modele giden istem ve ham cevap açılır. gemma4:12b ile bir senaryo 4–8 sn sürdü;
ilk istekten önce sağ üstteki LLM göstergesinden **Modeli ısıt**'a basın ([PANEL.md](PANEL.md)). Komut
satırından:

| Komut | Ne görürsünüz |
|---|---|
| `python -m planlayici "Ahmet Hoca cuma günleri gelemiyor" "2. sınıflar mümkünse sabah olsun" --kalite` | Çıkarılan iki koşul ve program |
| `python -m planlayici.demo "Ahmet Hoca cuma günleri gelemiyor" "2. sınıfların dersleri mümkünse sabah olsun" --ac` | Aynısı HTML sayfada |
| `python -m planlayici.demo --senaryo S4 --ac` | Çelişkili istekler: "Çözüm yok", çelişen çift ve LLM'in açıklaması |
| `python -m planlayici.demo --senaryo S7 --kiyas --ac` | Zincirin programı ve yanında sadece LLM'in programı, ihlal listesiyle |
| `python -m planlayici.degerlendirme --set yorumlama2 --yontem zincir --sinir 5 --etiket deneme` | İkinci bölüm setinin ilk 5 isteğinde yorumlama doğruluğu |

Komutların tam listesi README'de. Demo sayfaları gemma4:12b ile Samet'in bilgisayarında 8–18 sn sürdü
(SUNUM_TASLAGI.md).

## 3. Kısa sözlük

- **Zincir:** bizim yöntem. LLM istekleri koşula çevirir, programı çözücü kurar.
- **Sadece LLM:** kıyas yöntemi. Programı doğrudan LLM yazar.
- **Altın:** setteki doğru koşullar. `--yontem altin` LLM'siz, altın koşullarla çözer (üst sınır).
- **Öz-kontrol:** doğrulayıcının koşulu LLM'e yeniden sorması. `--llm-kontrol-yok` kapatır.
- **Tam eşleşme:** bir isteğin bütün koşulları altınla aynı (ağırlık ve kaynak metin sayılmaz).
- **Anlamsal ölçüt:** aynı anlamın başka yazılışını da doğru sayan ikincil ölçüt.
- **Kalite aşaması:** çözücünün programı toplu saatlerde ve aynı derslikte tutmaya çalıştığı isteğe
  bağlı ikinci aşama (`--kalite`; demoda varsayılan açık).
- **Önceki programı koruma:** koşullar değişince programı sıfırdan kurmak yerine en az dersi oynatarak
  güncellemek (`--onceki`; panelde kendiliğinden).
- **En küçük gevşetme:** çelişen bir koşulun, öbürleri aynen kalırken programı kurduran en küçük
  değişikliği. Çözücü bulur, LLM kullanmaz.
- **"Etiket" iki anlamda geçiyor.** *Altın etiket:* setteki doğru cevap (ETIKET_KONTROLU.md). *Koşu
  etiketi:* `--etiket faz3` gibi sonuç dosyasına yazılan ad; tablolar bu adla süzülür.
- **Fazlar:** Faz 2 istem ayarı, Faz 3 ana deney, Faz 4 genelleme ve model kıyası, Faz 5 rapor
  (YOL_HARITASI.md).

## 4. Sonuçları yeniden üretmek (zip ile)

Sonuç dosyaları repoya girmiyor. Samet `sonuclar_yedek_2026-12-08.zip` dosyasını paylaşacak (0,7 MB):
163 sonuç JSON'u (`sonuclar/`; Faz 3, Faz 4 ve uzlaşma ölçümü), gerçek modelle üretilmiş 15 demo
sayfası (`demo_sayfalari/`) ve `BENIOKU.txt`. 7 Aralık'taki zip'in yerine geçer. Kurulum betiği zip'i
İndirilenler'de, Masaüstü'nde ya da repo klasöründe bulursa açmayı sorar (yalnızca `sonuclar/`'ı açar).
Elle açmak için, zip'i İndirilenler'e kaydettiyseniz repo kökünde:

```powershell
Expand-Archive -Path "$HOME\Downloads\sonuclar_yedek_2026-12-08.zip" -DestinationPath C:\projeler\sonuc_yedegi
New-Item -ItemType Directory -Force sonuclar | Out-Null
Copy-Item C:\projeler\sonuc_yedegi\sonuclar\* -Destination sonuclar\
```

Raporun tabloları LLM'siz, saniyeler içinde yeniden çıkar:

| Komut | Raporda |
|---|---|
| `python -m planlayici.degerlendirme.rapor --etiket faz3 --tekrarli` | 5.2: Faz 3 tablosu |
| `python -m planlayici.degerlendirme.rapor --etiket faz4 --tekrarli --bolum 2 --model qwen3.5:9b` | 5.3: ikinci bölüm |
| `python -m planlayici.degerlendirme.hatalar --atlanan --etiket faz3,faz4` | 5.3: atılan koşullar |
| `python -m planlayici.degerlendirme.rapor --etiket faz3,faz4 --model-kiyasi` | 5.4: model kıyası |
| `python -m planlayici.degerlendirme.kalite --sinirlar 1,5,15 --rastgele 10` | 5.5: program kalitesi (zip gerekmez; birkaç dakika sürebilir) |
| `python -m planlayici.degerlendirme.yeniden_planlama` | Raporda tablo yok; [YENIDEN_PLANLAMA.md](YENIDEN_PLANLAMA.md)'deki tablo (zip gerekmez; ~1 dk) |
| `python -m planlayici.degerlendirme.anlamsal --etiket faz3,faz4` | 5.6: anlamsal ölçüt |
| `python -m planlayici.degerlendirme.rapor --etiket faz3,faz4 --guven` | 5.7: güven aralıkları ve kıyas testleri |
| `python -m planlayici.degerlendirme.rapor --etiket uzlasma-v1 --uzlasma` | 5.8: uzlaşma önerileri |

`--cikti tablo.md` eklerseniz tablo dosyaya da yazılır. `demo_sayfalari/` içindeki sayfalar tarayıcıda
açılır; canlı demo çalışmazsa yedek olarak kullanılabilir (Bölüm 8).

## 5. PR'ları birleştirme

Açık PR'lar bir yığın: her biri bir öncekinin üstüne kurulu.

| PR | Dal → hedef | İçerik |
|---|---|---|
| #4 | `ozellik/ana-deney` → `main` | Faz 3: ana deney |
| #5 | `ozellik/genelleme` → #4 | Faz 4: ikinci bölüm ve model kıyası |
| #6 | `ozellik/program-kalitesi` → #5 | Program kalitesi aşaması |
| #7 | `ozellik/anlamsal-metrik` → #6 | Anlamsal ölçüt |
| #8 | `ozellik/demo` → #7 | HTML demo |
| #9 | `ozellik/rapor-taslagi` → #8 | Rapor ve sunum taslağı |
| #10 | `ozellik/teslim-hazirligi` → #9 | Kaynakça, yeniden puanlama, etiket formu, bu rehber |
| #12 | `ozellik/panel` → #10 | Etkileşimli panel ([PANEL.md](PANEL.md)) |
| #13 | `ozellik/dogrulanmis-oneriler` → #12 | Uzlaşma önerilerinin çözücüyle denetimi ve ölçümü, güven aralıkları ([UZLASMA_DENETIMI.md](UZLASMA_DENETIMI.md), [BELIRSIZLIK.md](BELIRSIZLIK.md)) |
| #14 | `ozellik/kurulum` → #13 | Tek komutla kurulum, kurulum denetimi, Ollama'sız demo için kayıttan oynatma, CI ([KURULUM.md](KURULUM.md)) |
| #15 | `ozellik/arayuz` → #14 | Panelin ayrıntılı arayüzü: canlı akış, ajan kaydı, haftalık pano, program analizi, örnek örnek deney sonuçları ([PANEL.md](PANEL.md)) |
| #16 | `ozellik/yeniden-planlama` → #15 | Hazır programı en az değişiklikle güncellemek, programa sonradan istek eklemek, çelişkide en küçük gevşetme ([YENIDEN_PLANLAMA.md](YENIDEN_PLANLAMA.md)) |
| #11 | `dokuman/durum-guncelleme` → `main` | Yol haritasının durumu ve kilometre taşları; README'deki eski "buradan başla" satırı. Yığından ayrı; bağlantıları #10'daki belgelere gittiği için **en son** birleştirin |

Sırayla, birer birer:

1. PR'ı açın ve **Files changed** sekmesinde değişikliklere bakın. Sorunuz varsa PR'a yorum yazın.
2. **Merge pull request** düğmesinin yanındaki oktan **Create a merge commit**'i seçip birleştirin.
   *Squash* ya da *Rebase* seçmeyin: sonraki PR'lar bu commit'lerin üstüne kurulu, commit'ler
   değişirse sonraki PR'larda çakışma çıkar. main'deki önceki PR'lar da merge commit ile birleştirildi.
3. **Delete branch** düğmesine basın. GitHub sıradaki PR'ın hedefini kendiliğinden `main` yapar;
   sıradaki PR'ın sayfasında hedefin `main` olduğunu görün.
4. Sıradaki PR'a geçin.

Bitince kendi bilgisayarınızda:

```powershell
git switch main
git pull
python -m pytest -q
```

`297 passed, 2 skipped` görmelisiniz. Yığının tamamı (#4–#16; #11 dahil) main'le birleştirilerek
önceden denendi: çakışma çıkmadı ve testler geçti.

#14 otomatik testleri (CI) ekliyor. O PR'da ve birleşince main'e her gönderimde GitHub Actions
testleri Windows, macOS ve Linux'ta çalıştırır; sonuç PR sayfasındaki **Checks** bölümünde görünür.

## 6. Ölçümleri yeniden koşmak

Raporun sayıları zip'teki sonuçlardan geliyor; gerekmedikçe yeniden koşmayın. Gerekir: bir senaryo
etiketi düzeltildiyse ya da bir ölçümü kendiniz görmek istiyorsanız. Yorumlama etiketi düzeltildiyse
yeniden koşmak gerekmez: `yeniden_puanla` yeter ([ETIKET_KONTROLU.md](ETIKET_KONTROLU.md)).

Kurallar:

- İstemlere (`planlayici/ajanlar/istemler.py`) dokunmayın. `ortam.istem_surumu` bu dosyanın özeti.
  Faz 3–4 sonuçlarında `ca80d8a1cf`. #13'te yalnızca uzlaştırıcının istemi değişti (yapısal
  öneriler); ayrıştırıcı ve doğrulayıcınınki aynı kaldı. Bu daldan koşulan her ölçümde `ad8c28f51d`
  görünür. Faz 3–4'ün yorumlama, program ve çelişki kümesi ölçütlerini değiştiren bir şey yok
  (ayrıştırıcı, doğrulayıcı ve çözücünün varsayılan yolu aynı); ama çözülemez senaryolarda
  uzlaştırıcının cevabı uzadığı ve öneriler çözücüyle denendiği için süre biraz artar. Başka bir değer
  görürseniz istemler değişmiştir ve sonuç raporla kıyaslanamaz.
- Ayarlar: `LLM_DUSUNME=none`, sıcaklık 0, bağlam 8192, `LLM_JSON_MODU=sema`.
- Tercihen Samet'in bilgisayarında koşun: dört model orada kurulu ve süreler orada ölçüldü.
- Sıcaklık 0'da bile tekrarlar arasında küçük oynama olur (Faz 3'te ±0,01; qwen3.5:4b öz-kontrol
  açıkken ±0,05–0,06). Sayılar rapordakinden biraz farklı çıkabilir.
- Tablolar koşu etiketine göre süzülür. Aynı etiketle yeniden koşarsanız yeni dosyalar eskilerle
  karışır ve ortalamalar değişir. Önce eski dosyaları taşıyın (silmeyin):

  ```powershell
  New-Item -ItemType Directory -Force sonuclar_eski | Out-Null
  Move-Item sonuclar\*_faz3_*.json sonuclar_eski\     # Faz 3'ü yeniden koşacaksanız
  Move-Item sonuclar\senaryo2_*_faz4_*.json sonuclar_eski\     # yalnız bölüm 2 senaryolarını koşacaksanız
  ```

**Faz 3** (yalnızca qwen3.5:9b; Samet'in bilgisayarında ~45 dk):

```powershell
$env:LLM_MODEL = "qwen3.5:9b"; $env:LLM_DUSUNME = "none"
python -m planlayici.degerlendirme --set senaryo   --yontem altin                    --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set senaryo   --yontem sadece_llm               --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set senaryo   --yontem zincir --llm-kontrol-yok --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set senaryo   --yontem zincir                   --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set yorumlama --yontem zincir --llm-kontrol-yok --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme --set yorumlama --yontem zincir                   --tekrar 3 --etiket faz3
python -m planlayici.degerlendirme.rapor --etiket faz3 --tekrarli
```

**Faz 4, ikinci bölüm** (dört model; model başına 15–45 dk):

```powershell
$env:LLM_DUSUNME = "none"
python -m planlayici.degerlendirme --set senaryo2 --yontem altin --tekrar 3 --etiket faz4
foreach ($m in "qwen3.5:2b", "qwen3.5:4b", "qwen3.5:9b", "gemma4:12b") {
    $env:LLM_MODEL = $m
    python -m planlayici.degerlendirme --set senaryo2   --yontem sadece_llm               --tekrar 3 --etiket faz4
    python -m planlayici.degerlendirme --set senaryo2   --yontem zincir --llm-kontrol-yok --tekrar 3 --etiket faz4
    python -m planlayici.degerlendirme --set senaryo2   --yontem zincir                   --tekrar 3 --etiket faz4
    python -m planlayici.degerlendirme --set yorumlama2 --yontem zincir --llm-kontrol-yok --tekrar 3 --etiket faz4
    python -m planlayici.degerlendirme --set yorumlama2 --yontem zincir                   --tekrar 3 --etiket faz4
    ollama stop $m
}
```

**Faz 4, birinci bölüm** (qwen3.5:9b'ninki Faz 3'ten gelir; diğer üç model):

```powershell
foreach ($m in "qwen3.5:2b", "qwen3.5:4b", "gemma4:12b") {
    $env:LLM_MODEL = $m
    python -m planlayici.degerlendirme --set senaryo   --yontem sadece_llm               --tekrar 3 --etiket faz4
    python -m planlayici.degerlendirme --set senaryo   --yontem zincir --llm-kontrol-yok --tekrar 3 --etiket faz4
    python -m planlayici.degerlendirme --set senaryo   --yontem zincir                   --tekrar 3 --etiket faz4
    python -m planlayici.degerlendirme --set yorumlama --yontem zincir --llm-kontrol-yok --tekrar 3 --etiket faz4
    python -m planlayici.degerlendirme --set yorumlama --yontem zincir                   --tekrar 3 --etiket faz4
    ollama stop $m
}
```

Sonra tabloları Bölüm 4'teki komutlarla yeniden üretin. Yalnızca bir seti koşuyorsanız döngüden o setin
satırlarını bırakın.

**Uzlaşma önerileri** (dört model; model başına 1–4 dk). Test seti bir kez koşuldu; aynı etiketle
yeniden koşmadan önce `sonuclar\uzlasma_test_*` dosyalarını taşıyın:

```powershell
$env:LLM_DUSUNME = "none"
foreach ($m in "qwen3.5:2b", "qwen3.5:4b", "qwen3.5:9b", "gemma4:12b") {
    python -m planlayici.degerlendirme.uzlasma --set test --tekrar 3 --etiket uzlasma-v1 --model $m
    ollama stop $m
}
python -m planlayici.degerlendirme.rapor --etiket uzlasma-v1 --uzlasma
```

**Deney etiketleri (git tag).** `deney-v1` Faz 3'ün protokol commit'ini (2f0e60b), `deney-v1-faz4`
Faz 4'ünkini (f9329de) gösterir. Ölçümler bu commit'lerde, değişiklik olmayan bir çalışma ağacında
yapıldı; sonuç dosyalarındaki `ortam.git_commit` ve `ortam.git_degisiklik_var` alanları bunu kaydeder.
Ayrıştırıcı ve doğrulayıcının istemleri o günden beri değişmedi (uzlaştırıcınınki #13'te değişti,
yukarıda); yorumlama ve program ölçümlerini yeniden koşmak için main yeter.

## 7. Rapor

Taslak: [RAPOR_TASLAGI.md](RAPOR_TASLAGI.md). Sayılar belgelerdeki tablolardan alındı; her bölümde
kaynak belge yazılı.

1. **[EKİP] yerlerini doldurun.** Listelemek için:
   `Select-String -Path docs\RAPOR_TASLAGI.md, docs\SUNUM_TASLAGI.md -Pattern "EKİP"`. Raporda 8,
   sunumda 4 satır çıkar: dönem ve danışman; raporun biçimi; kaynakça kontrolü; etiket kontrolünün
   sonucu; Ek C'deki yapay zekâ beyanı ve ilk sürümün nasıl yazıldığı; slayt şablonu ve konuşmacılar;
   demo modeli ve provası. Ders adı ve ekip üyeleri yazıldı.
2. **Metni kendi cümlelerinizle yazın.** Taslağı bir yapay zekâ aracı derledi (Ek C). Bölümleri
   paylaşın (Bölüm 1'deki tablo). Sayıları değiştirmeyin; bir sayı yanlışsa önce kaynak belgedeki
   tabloyu düzeltin.
3. **Kaynakça.** Ek B'deki 20 künye APA 7 biçiminde. Bağlantılarını açıp bilgileri karşılaştırın;
   ders başka bir biçim (IEEE vb.) istiyorsa çevirin. Künyeleri bir yapay zekâ aracı web aramasıyla
   kontrol etti ve biçimi o çevirdi; bir insanın da bakması gerekiyor. Ek B'nin sonundaki notlar neyin
   nereden alındığını söylüyor.
4. **Şekiller.**
   - Şekil 1–3 Mermaid ile yazıldı; GitHub'da dosyayı açınca çizilmiş görünür. Word'e almak için
     GitHub'daki görüntünün ekran görüntüsünü alın ya da kodu https://mermaid.live'a yapıştırıp PNG/SVG
     indirin.
   - Şekil 4 bir tablo: S7'nin programı.
   - Raporun 5.2'de önerdiği demo ekran görüntüleri: `python -m planlayici.demo --senaryo S4 --altin --ac`
     (LLM'siz) ve canlı modelle `python -m planlayici.demo --senaryo S7 --kiyas --ac`. Windows'ta ekran
     görüntüsü için Win+Shift+S.
5. **Etiket kontrolü bitince** raporun "Etiketler bağımsız değil" maddesini, bir etiket değiştiyse
   sayıları da güncelleyin (ETIKET_KONTROLU.md'deki adımlar).
6. **Teslimden önce** sayıları Bölüm 4'teki komutların çıktısıyla bir kez daha karşılaştırın;
   `EKİP` araması boş dönsün.

## 8. Sunum ve demo provası

Slaytlar, konuşma notları, demo akışı ve ölçülen süreler: [SUNUM_TASLAGI.md](SUNUM_TASLAGI.md).
Slayt destesi hazır (22 slayt, konuşma notlarıyla); bağlantıyı Samet paylaşır.
Demo panelle yapılır ([PANEL.md](PANEL.md), "Demo akışı"); `python -m planlayici.demo` sayfaları yedek.

Prova listesi (sunumun yapılacağı bilgisayarda):

- [ ] `python -m planlayici.kontrol --model-yukle`: hata çıkmamalı; bağlam penceresi 8192, model
      %100 ekran kartında.
- [ ] `.\baslat.cmd`; model gemma4:12b, sağ üstteki LLM göstergesinden **Modeli ısıt**. Göstergede
      "LLM hazır · gemma4:12b" yazmalı. Sarıysa birden çok model yüklü (**Diğer modelleri boşalt**)
      ya da bağlam penceresi kısa (Bölüm 2.4). **Sistem** sekmesindeki denetimde hata olmamalı.
- [ ] Ollama açık; `ollama ps`'te yalnızca demo modeli yüklü. Başka model varsa `ollama stop <ad>`.
      İki model birden yüklüyken demo adımları 3–4 kat yavaşladı.
- [ ] `$env:LLM_MODEL = "gemma4:12b"; $env:LLM_DUSUNME = "none"`
- [ ] `python -m planlayici.llm.dene`: modeli ısıtır, üç cevap gelmeli.
- [ ] Yedek sayfalar hazır: zip'teki `demo_sayfalari\` klasöründe demonun üç adımı gemma4:12b ile
      (`demo_gemma_serbest.html`, `demo_gemma_s4.html`, `demo_gemma_s7.html`) ya da SUNUM_TASLAGI'ndaki
      komutlarla üretilecek yenileri. `demo_gemma_s4.html` 8 Aralık'ta yeni kodla üretildi: önerilerin
      yanında çözücünün sonucu var. LLM'siz yedek: `python -m planlayici.demo --senaryo S4 --altin --ac`.
- [ ] Üç demo adımını sırayla çalıştırıp süreleri ölçün (Samet'in bilgisayarında gemma4:12b ile
      8 / 10 / 18 sn).
- [ ] Panelde "Birlikte sağlanamayan istekler" kartı (S4): öneriler ✓ / ✗ rozetli çıkmalı; ✓ birinde
      **Uygula** programı kurmalı (Samet'in bilgisayarında 8,7 sn, Uygula 0,7 sn). Provadaki sonuçlar
      başlangıç ekranındaki **son çalıştırmalar**'da kalır; sunumda bir şey ters giderse oradan açın.
- [ ] Sunum bilgisayarında Ollama yoksa ya da yavaşsa yedek: `.\baslat.cmd --kayittan` (hiçbir ayarı
      değiştirmez; bilgisayar kurulu değilse önce `.\kurulum.cmd --kayittan`). Demonun bütün akışı
      kayıttaki gemma4:12b cevaplarıyla çalışır; üst barda "Kayıttan oynatma · LLM çağrılmıyor" yazar. İzleyiciye cevapların bu bilgisayarda üretilmediğini
      söyleyin. Kayıtta olmayan bir istek yazılırsa panel bunu açıkça söyler
      ([KURULUM.md](KURULUM.md), "Kayıttan oynatma").
- [ ] Tarayıcı yakınlaştırması arka sıradan okunacak kadar büyük olsun (Ctrl ve artı); projeksiyonda
      açık tema daha okunaklı (sağ üstteki tema düğmesi).
- [ ] Sorulara hazırlık: SUNUM_TASLAGI'ndaki yedek slayt ve raporun 6. bölümü (sınırlılıklar).

Demo internet istemez; model ve kod bilgisayarda.

## 9. Sorun giderme

Kurulum sorunlarının ayrıntısı [KURULUM.md](KURULUM.md)'de. Önce `python -m planlayici.kontrol`'ü
çalıştırın: sorunu ve çözümünü çoğu zaman o söyler.

| Belirti | Neden ve çözüm |
|---|---|
| Kurulum betiği uygun Python bulamıyor | Yalnızca 3.15 ya da 3.11 ve öncesi kurulu. Betik winget'le 3.14'ü kurmayı önerir; ya da https://www.python.org/downloads/ |
| ortools kurulurken "DLL load failed ... çok uzun" | Klasör yolu uzun. Repoyu `C:\projeler` gibi kısa bir yola taşıyın |
| `Activate.ps1` çalışmıyor | Etkinleştirmeden çalıştırın: `.\.venv\Scripts\python.exe -m ...` |
| Türkçe karakter bozuk, `UnicodeEncodeError` | `$env:PYTHONUTF8 = "1"` |
| `python -m planlayici.llm.dene` bağlanamıyor | Ollama açık mı? `ollama list` çalışmalı. `.env`'de `LLM_SAGLAYICI=openai_uyumlu` ve `LLM_BASE_URL=http://localhost:11434/v1` olmalı |
| Model bulunamadı | `ollama list`'teki adı `LLM_MODEL`'e aynen yazın |
| Skorlar beklenmedik derecede düşük, cevaplar kesik; panelde "bağlam penceresi kısa" | Bağlam 4K'da kalmış: `setx OLLAMA_CONTEXT_LENGTH 8192`, sonra Ollama'yı yeniden başlatın. `python -m planlayici.kontrol --model-yukle` ile ölçün |
| Panelde "Bu istek kayıtta yok" | Kayıttan oynatma açık (`--kayittan` ya da `.env`'de `LLM_KAYIT=oynat`). Senaryolardan ya da örnek isteklerden birini seçin, ya da canlı modele dönün: `.\kurulum.cmd --canli` |
| Çok yavaş | `LLM_DUSUNME=none` mı? `ollama ps`'te birden çok model ya da işlemci payı var mı? Daha küçük model ya da `--llm-kontrol-yok` |
| `.env`'deki model kullanılmıyor | Aynı adda ortam değişkeni `.env`'i ezer: `Get-ChildItem Env:LLM_*` ile bakın, `Remove-Item Env:LLM_MODEL` ile bu pencereden kaldırın |
| Tablolar rapordakinden farklı | `sonuclar/`'da aynı koşu etiketli başka dosyalar var mı? Yalnızca zip'teki dosyalarla deneyin |
| Testler geçmiyor | Doğru dalda mısınız (`git status`)? `.\kurulum.cmd`'yi yeniden çalıştırın |
| Öneride "Karar verilemedi" ya da "Geçersiz öneri" | Karar verilemedi: çözücü 10 sn'de bitiremedi; değişikliği koşullar tablosunda elle deneyin. Geçersiz: LLM'in yazdığı değişiklik okunamadı ya da bölüm verisine uymuyor; nedeni altında yazar |
| Demo sayfasında sarı uyarı kutusu | Doğrulayıcı bir koşulu tam doğrulayamadı ya da koşul atıldı; program o uyarıyla kuruldu (GENELLEME.md, atılan koşullar) |

## 10. Belgeler

| Belge | İçerik |
|---|---|
| [README.md](../README.md) | Tanıtım, kurulum, bütün komutlar |
| [KURULUM.md](KURULUM.md) | Başka bilgisayarda kurulum (git, zip, elle, internetsiz), kayıttan oynatma (Ollama'sız demo), denetim, CI |
| [MIMARI.md](MIMARI.md) | Bileşenler ve veri akışı |
| [KOSUL_SEMASI.md](KOSUL_SEMASI.md) | 7 koşul tipi, JSON biçimi, yazım uzlaşımları |
| [YEREL_LLM.md](YEREL_LLM.md) | Ollama, `.env`, denenen modeller |
| [ANA_DENEY.md](ANA_DENEY.md) | Faz 3: protokol ve sonuçlar |
| [GENELLEME.md](GENELLEME.md) | Faz 4: protokol, sonuçlar ve hata analizi |
| [PROGRAM_KALITESI.md](PROGRAM_KALITESI.md) | Kalite aşaması |
| [ANLAMSAL_METRIK.md](ANLAMSAL_METRIK.md) | Anlamsal ölçüt |
| [ETIKET_KONTROLU.md](ETIKET_KONTROLU.md) | Etiket kontrol formu ve Y33/EY18 kararı |
| [RAPOR_TASLAGI.md](RAPOR_TASLAGI.md), [SUNUM_TASLAGI.md](SUNUM_TASLAGI.md) | Rapor ve sunum taslakları |
| [PANEL.md](PANEL.md) | Etkileşimli panel: kullanım, demo akışı, süreler |
| [UZLASMA_DENETIMI.md](UZLASMA_DENETIMI.md) | Uzlaşma önerilerinin çözücüyle denetimi: ön kayıt ve sonuçlar |
| [BELIRSIZLIK.md](BELIRSIZLIK.md) | Güven aralıkları ve kıyas testleri (sonradan yapılan analiz) |
| [KATKI.md](KATKI.md) | Dal, commit ve PR düzeni |
| [YAPILACAKLAR.md](YAPILACAKLAR.md) | Faz 1–3'ün iş listesi (tamamlandı) |
| `YOL_HARITASI.md` (main'de) | Fazlar, takvim, görev dağılımı |
