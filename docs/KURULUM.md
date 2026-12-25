# Kurulum: projeyi başka bir bilgisayarda çalıştırmak

Projeyi Windows, macOS ya da Linux'ta tek komutla kurmak, Ollama'sız bir bilgisayarda (ör. sunum
bilgisayarı) demoyu çalıştırmak ve kurulumu denetlemek için. Ekibin geri kalan işleri
[EKIP_REHBERI.md](EKIP_REHBERI.md)'de.

| Durum | Yol |
|---|---|
| Kendi bilgisayarım, git var | Hızlı kurulum |
| git yok ya da istemiyorum | git'siz: zip ile |
| Kurmadan, yalnızca tarayıcıdan bakmak istiyorum | Aynı ağdaki başka bilgisayardan açmak |
| Betikler engelli (okul, iş yeri) | Elle kurulum |
| İnternet yok | İnternetsiz bilgisayar |

## Hızlı kurulum

Gereken: **git** ve **Python 3.12, 3.13 ya da 3.14** (Windows'ta 64 bit x64). Python 3.15 henüz
desteklenmiyor: OR-Tools'un 3.15 için paketi yok. Kurulum betiği uygun sürümü kendisi bulur. Windows'ta
hiç uygun sürüm yoksa winget ile Python 3.14'ü kurmayı önerir ve sorar.

**Windows** (PowerShell). Repoyu kısa bir klasöre klonlayın: uzun yolda OR-Tools yüklenemiyor (*"DLL
load failed"*).

```powershell
New-Item -ItemType Directory -Force C:\projeler | Out-Null
cd C:\projeler
git clone https://github.com/DenizSeno1/ders-programi-planlayici.git
cd ders-programi-planlayici
git switch ozellik/yeniden-planlama
.\kurulum.cmd
```

`kurulum.cmd`'ye Dosya Gezgini'nde çift tıklamak da olur. PowerShell'in betik kısıtı (*"running scripts
is disabled"*) bu yolla sorun çıkarmaz.

**macOS / Linux:**

```bash
git clone https://github.com/DenizSeno1/ders-programi-planlayici.git
cd ders-programi-planlayici
git switch ozellik/yeniden-planlama
./kurulum.sh
```

`git switch` satırı PR'lar birleşene kadar gerekli; birleşince atlayın.

Kurulum bitince paneli açın:

| | Komut |
|---|---|
| Windows | `.\baslat.cmd` (ya da çift tıklayın) |
| macOS / Linux | `./baslat.sh` |

Tarayıcıda panel açılır; başlangıç ekranındaki kartlardan birine tıklamak yeter ([PANEL.md](PANEL.md)).
Kapatmak için komut penceresinde Ctrl+C.

### git'siz: zip ile (Windows)

1. Zip'i indirin:
   https://github.com/DenizSeno1/ders-programi-planlayici/archive/refs/heads/ozellik/yeniden-planlama.zip
   (PR'lar birleşince `ozellik/yeniden-planlama.zip` yerine `main.zip`).
2. Zip'e sağ tıklayın, **Özellikler**, **Engellemeyi Kaldır**. Atlarsanız Windows, betikleri açarken
   *"kişisel bilgisayarınızı korudu"* diyebilir; o zaman **Ek bilgi**, **Yine de çalıştır**.
3. `C:\projeler`'e çıkarın. Zip'in içinden çalıştırmayın.
4. `kurulum.cmd`'ye, bitince `baslat.cmd`'ye çift tıklayın.

Koda katkı verecekseniz git ile kurun.

### Güncellemek

```powershell
git pull
.\kurulum.cmd        # macOS / Linux: ./kurulum.sh
```

`.venv`, `.env` ve `sonuclar/` korunur; paketler o sürümün denenmiş sürümlerine getirilir. Zip'le
kurduysanız yeni zip'i ayrı bir klasöre çıkarıp yeniden kurun; `.env`'i ve `sonuclar/`'ı eskisinden
kopyalayabilirsiniz (`.venv`'i kopyalamayın).

## Kurulum betiği ne yapar

Betik yeniden çalıştırılabilir: var olan `.venv`'i ve açılmış sonuçları korur, `.env`'de yalnızca
seçenekle istediğiniz ayarı değiştirir. Eksik olanı tamamlar.

1. **Python:** 3.14, 3.13 ya da 3.12'yi bulur (Windows'ta `py` başlatıcısıyla, sonra PATH'te).
2. **Sanal ortam:** `.venv`'i kurar, `requirements.txt`'teki paketleri yükler. Sürümler
   `kisitlar.txt`'te sabit: her bilgisayara denenmiş sürümler kurulur. `.venv` uygun olmayan bir
   Python'la kurulmuşsa ya da başka bilgisayardan kopyalanmışsa silip yeniden kurar. Windows'ta
   OR-Tools'un istediği Visual C++ kitaplığı yoksa winget ile kurmayı sorar.
3. **`.env`:** Yoksa `.env.example`'dan oluşturur: `LLM_SAGLAYICI=openai_uyumlu`,
   `LLM_MODEL=gemma4:12b`, `LLM_DUSUNME=none`. Varsa yalnızca `--kayittan`, `--canli` ve `--model`
   ile istediğiniz ayarı değiştirir, neyi değiştirdiğini yazar.
4. **Deney sonuçları:** `sonuclar_yedek_*.zip`'i repo klasöründe, üst klasörde, İndirilenler'de ve
   Masaüstü'nde arar. En yenisini sorarak `sonuclar/`'a açar. Zip, raporun tablolarını LLM'siz
   yeniden üretmek ve panelin Deney sonuçları sekmesi için gerekir; gerisi zip'siz çalışır.
5. **Ollama** (`--kayittan` değilse):
   - Ollama yoksa panelin kayıttaki cevaplarla açılmasını önerir (Enter: evet).
   - Kuruluysa açık mı, model (gemma4:12b) var mı diye bakar.
   - Model yoksa indirmeyi sorar: yaklaşık 8 GB, `ollama pull`. Disk ya da ekran kartı yetmeyecekse
     indirmeden önce söyler.
   - Windows'ta bağlam penceresinin ayarını (`OLLAMA_CONTEXT_LENGTH`) okur. 8192'den küçükse
     ayarlamayı sorar.
   - macOS ve Linux'ta sistem servisine dokunmaz; ne yapılacağını yazar.
6. **Testler:** `pytest`; birkaç dakika sürebilir.
7. **Denetim:** `python -m planlayici.kontrol`. Model kuruluysa belleğe yükleyip bağlam penceresini
   gerçekten ölçer. Hata varsa betiğin çıkış kodu sıfırdan farklıdır.

Python paketleri (2. adım) dışında hiçbir şey sormadan indirilmez, sistem ayarı da sormadan
değiştirilmez. `--sessiz` ile ya da konsol yokken (CI) hiç soru sorulmaz: Python ve model indirilmez,
ayar değiştirilmez; bulunan zip yine açılır.

### Seçenekler

İki betikte de aynı: `kurulum.cmd --kayittan`, `./kurulum.sh --kayittan --sessiz` gibi.

| Seçenek | Ne yapar |
|---|---|
| `--kayittan` | Ollama'sız bilgisayar: panel kayıttaki model cevaplarıyla çalışır (aşağıda) |
| `--canli` | Canlı modele döner: `.env`'deki kayıttan oynatma ayarını kaldırır |
| `--model AD` | Canlı model (varsayılan `gemma4:12b`); var olan `.env`'e de yazılır |
| `--model-indir` | Model kurulu değilse sormadan indirir |
| `--sonuc-zip YOL` | Deney sonuçlarının zip'i (verilmezse aranır) |
| `--test-yok` | Testleri atlar |
| `--sessiz` | Hiçbir şey sormaz: Python ve model indirmez, sistem ayarına dokunmaz; paketleri kurar, bulduğu zip'i açar (CI için) |

## Hangi bilgisayarda ne çalışır

| Bilgisayar | Kurulum | Ne çalışır |
|---|---|---|
| Ekran kartı modele yeten (gemma4:12b ~9 GB ister), Ollama kurulu | `kurulum.cmd` | Her şey: panelde canlı model, deneyler, demo sayfaları |
| Ollama yok ya da ekran kartı zayıf (ör. sunum bilgisayarı) | `kurulum.cmd --kayittan` | Panel demosu kayıttaki gemma4:12b cevaplarıyla; LLM'siz kipler (altın koşullar, elle koşul); rapor tabloları (zip'le) |

Modellerin istediği yer (8192 bağlamla, RTX 5070 Ti 16 GB'ta ölçüldü):

| Model | İndirme | Ekran kartı belleği |
|---|---|---|
| gemma4:12b | 8,0 GB | 8,8 GB |
| qwen3.5:9b | 6,6 GB | 6,5 GB |
| qwen3.5:4b | 3,3 GB | 4,0 GB |
| qwen3.5:2b | 2,7 GB | 3,2 GB |

Kart yetmezse model işlemciye taşar ve yavaşlar; `python -m planlayici.kontrol --model-yukle` bunu
*"GPU'da %…"* diye gösterir. **Ekran kartı hiç yoksa** model yalnız işlemciyle de çalışır (gemma4:12b
yaklaşık 7 GB boş bellek ister). Ölçüm: paneldeki üç örnek istekten program, komut satırından
(`python -m planlayici "istek 1" "istek 2" "istek 3"`), gemma4:12b, öz-kontrol açık.

| | Model yüklenirken (ilk) | Sonraki |
|---|---|---|
| RTX 5070 Ti | 12–14 sn | 7–8 sn |
| Yalnız işlemci (Ryzen 7 9800X3D, masaüstü) | 103 sn | 81 sn |

Dizüstü işlemcide ölçmedik; daha uzun sürmesini bekleyin. Böyle bir bilgisayarda demo için kayıttan
oynatma daha rahat. Küçük modeller daha az bellek ister ama sonuçları farklı: Faz 4'te qwen3.5:4b
öz-kontrol kapalıyken iki bölümde 0,90 yorumlama doğruluğu aldı, gemma4:12b 0,97 ve 0,95; öz-kontrol
açıkken 4b düştü ([GENELLEME.md](GENELLEME.md)). Rapordaki demo süreleri gemma4:12b'nin.

## Kayıttan oynatma (Ollama'sız demo)

Panel, Ollama olmayan bir bilgisayarda da demonun bütün akışını gösterebilir. LLM'in cevapları
önceden gerçek modelle (gemma4:12b, düşünme kapalı) kaydedildi: `veriler/demo_kaydi.json`, 147 cevap.
Çözücü, doğrulama, çelişki tespiti ve önerilerin çözücüyle denenmesi her seferinde bu bilgisayarda
yeniden çalışır. Yalnızca LLM'e gidecek soru kayıttan cevaplanır.

```powershell
.\baslat.cmd --kayittan        # macOS / Linux: ./baslat.sh --kayittan
```

`kurulum.cmd --kayittan` ile kurulduysa `.env`'de `LLM_KAYIT=oynat` yazılıdır. O zaman `.\baslat.cmd`
yeter. Canlı modele dönmek için: `.\kurulum.cmd --canli`.

**Kayıtta ne var:**

- **Senaryolar:** S1–S8 ve ES1–ES6, istekleri olduğu gibi. Öz-kontrol ve kıyas (sadece LLM) açık ya
  da kapalı.
- **Örnek istekler:** paneldeki üç örnek isteğin her alt kümesi, her sırayla. Öz-kontrol ve kıyas açık
  ya da kapalı.
- **Çelişkili senaryolar:** altın koşullarla **LLM'e açıklat**.

Bir senaryonun isteği silinir ya da değiştirilirse bazı sorular kayıtta olmayabilir. O zaman o adım
*"Bu istek kayıtta yok"* der (aşağıda).

Kayıttaki cevaplarla panelin gösterdiği bazı sonuçlar:

| Akış | Panelde |
|---|---|
| S4, LLM ile planla | 3 koşul; çözüm yok, çelişen çift #0 ve #1. Uzlaştırıcının 3 önerisinden 2'si çözücüyle programı kuruyor. Sadece LLM "çözüm yok" diyor |
| S7, kıyas açık | 4 koşulun 4'ü sağlanıyor. Sadece LLM 40 atama yapıyor, 3 temel kural ihlali var |
| Örnek üç istek | 3 koşulun 3'ü sağlanıyor. Sadece LLM'de 2 temel kural ihlali var |

**Bilinmesi gerekenler:**

- Üst barda **"Kayıttan oynatma · LLM çağrılmıyor"** yazar; sonuç bandında "LLM (kayıttan)" görünür.
  İzleyiciye bunu söyleyin: cevaplar bu bilgisayarda üretilmiyor.
- Adımlar anında biter. Canlı modelle süreler (4–14 sn) [PANEL.md](PANEL.md)'de.
- Kayıtta olmayan bir istek yazılırsa panel açıkça hata verir (*"Bu istek kayıtta yok"*); uydurma
  cevap üretilmez.
- Kayıt yalnızca paneldedir. Deney komutları (`python -m planlayici.degerlendirme ...`) kaydı hiç
  okumaz; raporun sayıları her zaman canlı modelle ölçüldü.

**Kayıt eskirse.** İstemler (`planlayici/ajanlar/istemler.py`), bölüm verisi ya da senaryolar değişirse
kaydın bir kısmı kullanılamaz:

- Testler bunu yakalar: `test_repodaki_demo_kaydi_eksiksiz_oynar`.
- İstemler değişince panelin üst barında da uyarı çıkar.
- Canlı modelin olduğu bilgisayarda yeniden kaydedip commit'leyin. Kaydın tamamı bu makinede
  gemma4:12b ile yaklaşık 6 dakika sürdü.

```powershell
python -m planlayici.llm.kayit --kaydet --sifirdan   # canlı modelle bütün demo akışları (51 akış)
python -m planlayici.llm.kayit --denetle             # hepsi kayıttan oynuyor mu (LLM'siz, ~15 sn)
python -m planlayici.llm.kayit                       # kaydın özeti
```

**Kendi demonuz.** Paneli `--kaydet` ile açarsanız canlı modelin her cevabı kayda da yazılır. Böylece
kendi istekleriniz de sunum bilgisayarında kayıttan oynar. Güncellenen `veriler/demo_kaydi.json`'u
sunum bilgisayarına taşıyın.

```powershell
.\baslat.cmd --kaydet          # Ollama'lı bilgisayarda: canlı cevaplar kayda da yazılır
```

## Aynı ağdaki başka bilgisayardan açmak

Ötekiler hiçbir şey kurmadan, yalnızca tarayıcıyla panele bakabilir. Panelin kurulu olduğu bilgisayarda:

```powershell
.\baslat.cmd --host 0.0.0.0        # macOS / Linux: ./baslat.sh --host 0.0.0.0
```

Panel, öteki bilgisayarlara verilecek adresi yazar (*"Aynı ağdaki başka bilgisayardan: http://…"*).
Windows ilk seferinde güvenlik duvarı izni sorar; özel ağ için izin verin. Hesap, panelin çalıştığı
bilgisayarda yapılır; canlı model de kayıttan oynatma da çalışır.

**Panelde parola yoktur:** adresi bilen herkes açabilir. Bunu yalnızca güvendiğiniz ağda yapın (ev, kendi
telefonunuzun erişim noktası). Okul ağlarında cihazlar çoğu zaman birbirini göremez.

## Başka bilgisayardaki Ollama'yı kullanmak

Ekran kartlı bir bilgisayar aynı ağdaysa panel onun Ollama'sına bağlanabilir. Önce ekran kartlı
bilgisayarda Ollama'yı ağa açın: `OLLAMA_HOST=0.0.0.0` ortam değişkenini tanımlayın (Windows:
`setx OLLAMA_HOST 0.0.0.0`) ve Ollama'yı yeniden başlatın. Panelin çalışacağı bilgisayarın `.env`'ine
şunu yazın:

```ini
LLM_BASE_URL=http://192.168.1.20:11434/v1
```

Adresi ekran kartlı bilgisayarın IP'siyle değiştirin. **Ollama'nın parolası yoktur:** ağdaki herkes
modeli kullanabilir. Bunu yalnızca güvendiğiniz ağda (ev, kendi telefonunuzun erişim noktası) yapın;
okul ya da kafe ağında yapmayın. İşiniz bitince `OLLAMA_HOST`'u kaldırın.

## Elle kurulum

`kurulum.cmd`, PowerShell betikleri engelli bir bilgisayarda (okul, iş yeri) çalışamaz ve bunu söyler.
Aynı işi üç komut yapar. Repo klasöründe:

```powershell
py -3.14 -m venv .venv                                         # py yoksa: python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m planlayici.kurulum --kayittan    # canlı model için --kayittan yazmayın
```

Sonra `.\baslat.cmd`. O da engelliyse `.\.venv\Scripts\python.exe -m planlayici.panel`.

macOS / Linux'ta `python3 -m venv .venv` ile başlayın; ötekilerde `.\.venv\Scripts\python.exe` yerine
`.venv/bin/python` yazın. `planlayici.kurulum` betiğin 3–7. adımlarıdır ve aynı seçenekleri alır.

## İnternetsiz bilgisayar

Kurulum yalnızca Python paketleri için internet ister. Paketleri, işletim sistemi ve Python sürümü aynı
olan bir bilgisayarda bir klasöre indirin (yolda boşluk olmasın):

```powershell
.\.venv\Scripts\python.exe -m pip download -r requirements.txt -d C:\paketler
```

Repo klasörünü ve `C:\paketler`'i USB bellekle taşıyın. İnternetsiz bilgisayarda (Python kurulu olmalı):

```powershell
$env:PIP_NO_INDEX = "1"
$env:PIP_FIND_LINKS = "C:\paketler"
.\kurulum.cmd --kayittan
```

Kopyalanan klasördeki `.venv` öteki bilgisayarın Python'unu arar; betik bunu fark edip yeniden kurar.
Panel ve kayıttan oynatma internet istemez.

## Denetim

```powershell
python -m planlayici.kontrol                 # Python, paketler, çözücü, .env, Ollama, kayıt, sonuçlar
python -m planlayici.kontrol --model-yukle   # model bellekte değilse yükleyip bağlam penceresini ölçer
python -m planlayici.kontrol --llmsiz        # Ollama denetimini atlar
```

Her satır TAMAM, UYARI, HATA ya da BİLGİ'dir. Sorun varsa altında ne yapılacağı yazar. Hata varsa
çıkış kodu 1'dir.

Komutlar sanal ortamın Python'uyla çalışır. Ortamı etkinleştirmediyseniz `python` yerine
`.\.venv\Scripts\python.exe` yazın (macOS / Linux: `.venv/bin/python`).

## Otomatik testler (CI)

Her PR'da ve main'e her gönderimde GitHub Actions şunları çalıştırır
(`.github/workflows/testler.yml`):

- Windows, macOS ve Linux'ta, Python 3.12, 3.13 ve 3.14 ile: testler, kurulum denetimi ve demo
  kaydının bütün akışları.
- Üç işletim sisteminde (ve ARM işlemcili Windows'ta) "başka bir bilgisayar" denemesi,
  `.github/kurulum_dene.py`. Repo git'siz, adında boşluk, Türkçe harf ve `&` olan bir klasöre kopyalanır;
  sonra gerçek betiklerle kurulur, panel açılıp örnek istekler planlatılır, `.env` seçenekleri denenir,
  `.venv` kopyalanmış gibi bozulup internetsiz onarılır ve elle kurulum adımları çalıştırılır.
  Kendi bilgisayarınızda: `python .github/kurulum_dene.py`.

LLM gerekmez: testler mock istemci kullanır, demo akışları kayıttan oynar. Sonuç PR sayfasındaki
**Checks** bölümünde görünür.

## Sorun giderme

| Belirti | Neden ve çözüm |
|---|---|
| *"Python 3.12, 3.13 ya da 3.14 bulunamadı"* | Yalnızca 3.15 (ya da 3.11 ve öncesi) kurulu. Python 3.14'ü kurun: Windows'ta betik winget'le kurmayı önerir; elle https://www.python.org/downloads/. Kurarken *Add python.exe to PATH*'i işaretleyin |
| Paketler yüklenirken *"DLL load failed"*, *"path too long"* | Klasör yolu uzun. Repoyu `C:\projeler\ders-programi-planlayici` gibi kısa bir yola klonlayın. Betik 80 karakterden uzun yolda uyarır |
| Kurulum çok yavaş, OneDrive sürekli eşitliyor | Repo OneDrive'daki bir klasörde (Masaüstü, Belgeler sık sık öyledir). `C:\projeler`'e taşıyın |
| *"running scripts is disabled on this system"* | `kurulum.ps1` yerine `kurulum.cmd`'yi çalıştırın |
| *"Kurulum betigi calisamadi"* | Bilgisayarın yöneticisi PowerShell betiklerini engellemiş: yukarıda, "Elle kurulum" |
| *"kurulum.ps1 bulunamadi"* | Zip'i çıkarmadan içinden çalıştırdınız. Sağ tıklayıp **Tümünü ayıkla** deyin |
| *"Bu bilgisayarda kurulum yapilmamis ya da yarida kalmis"* | Klasör başka bilgisayardan kopyalandıysa `.venv` oradaki Python'u arar. `kurulum.cmd` yeniden kurar |
| *"Visual C++ kitaplığı yok (MSVCP140.dll)"* | Yeni kurulmuş Windows'ta olabilir. Betik winget ile kurmayı sorar; elle https://aka.ms/vc14/vc_redist.x64.exe |
| *"Bulunan ama uymayan: Python … (win-arm64)"* ya da *(win32)* | OR-Tools'un Windows paketi yalnızca x64. ARM işlemcili bilgisayarda da python.org'dan "Windows installer (64-bit)" sürümünü kurun |
| Paketler inmiyor, ağda vekil sunucu (proxy) var | Kurulumdan önce `$env:HTTPS_PROXY = "http://adres:port"`. Panel bu bilgisayardaki ve yerel ağdaki Ollama'ya vekil sunucusuz bağlanır |
| Türkçe karakterler bozuk | Betikler UTF-8'e geçer. Elle çalıştırırken: `$env:PYTHONUTF8 = "1"`. Windows Terminal'i öneririz |
| Linux: *"ensurepip is not available"* | `sudo apt install python3-venv` (sürüme uygun paket, ör. `python3.12-venv`), sonra betiği yeniden çalıştırın |
| macOS: yapıştırılan komuttan sonra `quote>` ya da *"parse error"* | macOS'un kabuğu (zsh) komut satırında `#` açıklamalarını tanımaz. Ctrl+C'ye basın, `#`'ten sonrasını kopyalamayın ya da önce `setopt interactivecomments` yazın |
| macOS / Linux: *"Permission denied"* | `chmod +x kurulum.sh baslat.sh` ya da `bash kurulum.sh` |
| Denetimde *"Bağlam penceresi kısa"*; panelde sarı *"bağlam penceresi kısa"* | Ollama 8192'den kısa bağlamla çalışıyor; uzun istemleri sessizce kırpar. Windows: `setx OLLAMA_CONTEXT_LENGTH 8192`. macOS: Ollama ayarlarında Context length. Sonra Ollama'yı kapatıp açın ve `python -m planlayici.kontrol --model-yukle` ile yeniden bakın |
| *"Yerel LLM sunucusuna ulaşılamadı"*, *"LLM sunucusuna bağlanılamadı"* | Ollama açık değil: Başlat menüsünden açın. Ollama'sız çalışmak için `.\baslat.cmd --kayittan` |
| `ollama pull`: *"requires a newer version of Ollama"* | Ollama eski: https://ollama.com/download. gemma4:12b en az 0.30.9 ister |
| Panelde *"Bu istek kayıtta yok"* | Kayıttan oynatmada yalnızca kaydedilmiş istekler çalışır. Senaryo ya da örnek isteklerden birini seçin, ya da canlı modele dönün: `.\kurulum.cmd --canli` |
| Panel açılmıyor, port dolu | Panel 8765–8774 arasında boş port arar. Hepsi doluysa `.\baslat.cmd --port 9000` |
| Testler geçmiyor | Doğru dalda mısınız (`git status`)? Betiği yeniden çalıştırın. Sürerse çıktıyı ekiple paylaşın |

Diğer sorunlar: [EKIP_REHBERI.md](EKIP_REHBERI.md), Bölüm 9.
