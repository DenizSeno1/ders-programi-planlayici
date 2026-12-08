# Kurulum: projeyi başka bir bilgisayarda çalıştırmak

Projeyi Windows, macOS ya da Linux'ta tek komutla kurmak, Ollama'sız bir bilgisayarda (ör. sunum
bilgisayarı) demoyu çalıştırmak ve kurulumu denetlemek için. Ekibin geri kalan işleri
[EKIP_REHBERI.md](EKIP_REHBERI.md)'de.

## Hızlı kurulum

Gereken: **git** ve **Python 3.12, 3.13 ya da 3.14**. Python 3.15 henüz desteklenmiyor: OR-Tools'un 3.15
için paketi yok. Kurulum betiği uygun sürümü kendisi bulur. Windows'ta hiç uygun sürüm yoksa winget ile
Python 3.14'ü kurmayı önerir ve sorar.

**Windows** (PowerShell). Repoyu kısa bir klasöre klonlayın: uzun yolda OR-Tools yüklenemiyor (*"DLL
load failed"*).

```powershell
New-Item -ItemType Directory -Force C:\projeler | Out-Null
cd C:\projeler
git clone https://github.com/DenizSeno1/ders-programi-planlayici.git
cd ders-programi-planlayici
.\kurulum.cmd
```

`kurulum.cmd`'ye Dosya Gezgini'nde çift tıklamak da olur. PowerShell'in betik kısıtı (*"running scripts
is disabled"*) bu yolla sorun çıkarmaz.

**macOS / Linux:**

```bash
git clone https://github.com/DenizSeno1/ders-programi-planlayici.git
cd ders-programi-planlayici
./kurulum.sh
```

PR'lar birleşene kadar her şey `ozellik/kurulum` dalında bir arada. Klonladıktan sonra, kurulumdan önce
`git switch ozellik/kurulum` yazın. PR'lar birleşince `main` yeter.

Kurulum bitince paneli açın:

| | Komut |
|---|---|
| Windows | `.\baslat.cmd` (ya da çift tıklayın) |
| macOS / Linux | `./baslat.sh` |

Tarayıcıda panel açılır ([PANEL.md](PANEL.md)). Kapatmak için komut penceresinde Ctrl+C.

## Kurulum betiği ne yapar

Betik yeniden çalıştırılabilir: var olan `.venv`'i, `.env`'i ve açılmış sonuçları korur. Yalnızca
eksik olanı tamamlar.

1. **Python:** 3.14, 3.13 ya da 3.12'yi bulur (Windows'ta `py` başlatıcısıyla, sonra PATH'te).
2. **Sanal ortam:** `.venv`'i kurar, `requirements.txt`'teki paketleri yükler. `.venv` uygun olmayan
   bir Python'la kurulmuşsa ya da bozuksa silip yeniden kurar.
3. **`.env`:** Yoksa `.env.example`'dan oluşturur: `LLM_SAGLAYICI=openai_uyumlu`,
   `LLM_MODEL=gemma4:12b`, `LLM_DUSUNME=none`. `--kayittan` ile `LLM_KAYIT=oynat` da yazılır. Var olan
   `.env`'e dokunmaz.
4. **Deney sonuçları:** `sonuclar_yedek_*.zip`'i repo klasöründe, üst klasörde, İndirilenler'de ve
   Masaüstü'nde arar. En yenisini sorarak `sonuclar/`'a açar. Zip, raporun tablolarını LLM'siz
   yeniden üretmek ve panelin Deney sonuçları sekmesi için gerekir; gerisi zip'siz çalışır.
5. **Ollama** (`--kayittan` değilse):
   - Kurulu mu, açık mı, model (gemma4:12b) var mı diye bakar.
   - Model yoksa indirmeyi sorar: yaklaşık 8 GB, `ollama pull`.
   - Windows'ta bağlam penceresinin ayarını (`OLLAMA_CONTEXT_LENGTH`) okur. 8192'den küçükse
     ayarlamayı sorar.
   - macOS ve Linux'ta sistem servisine dokunmaz; ne yapılacağını yazar.
6. **Testler:** `pytest`; birkaç dakika sürebilir.
7. **Denetim:** `python -m planlayici.kontrol`. Model kuruluysa belleğe yükleyip bağlam penceresini
   gerçekten ölçer. Hata varsa betiğin çıkış kodu 1'dir.

Python paketleri (2. adım) dışında hiçbir şey sormadan indirilmez, sistem ayarı da sormadan
değiştirilmez. `--sessiz` ile ya da konsol yokken (CI) hiç soru sorulmaz: Python ve model indirilmez,
ayar değiştirilmez; bulunan zip yine açılır.

### Seçenekler

İki betikte de aynı: `kurulum.cmd --kayittan`, `./kurulum.sh --kayittan --sessiz` gibi.

| Seçenek | Ne yapar |
|---|---|
| `--kayittan` | Ollama'sız bilgisayar: panel kayıttaki model cevaplarıyla çalışır (aşağıda) |
| `--model AD` | Canlı model (varsayılan `gemma4:12b`) |
| `--model-indir` | Model kurulu değilse sormadan indirir |
| `--sonuc-zip YOL` | Deney sonuçlarının zip'i (verilmezse aranır) |
| `--test-yok` | Testleri atlar |
| `--sessiz` | Hiçbir şey sormaz: Python ve model indirmez, sistem ayarına dokunmaz; paketleri kurar, bulduğu zip'i açar (CI için) |

## Hangi bilgisayarda ne çalışır

| Bilgisayar | Kurulum | Ne çalışır |
|---|---|---|
| Ekran kartı olan, Ollama kurulu | `kurulum.cmd` | Her şey: panelde canlı model, deneyler, demo sayfaları |
| Ollama yok ya da ekran kartı zayıf (ör. sunum bilgisayarı) | `kurulum.cmd --kayittan` | Panel demosu kayıttaki gemma4:12b cevaplarıyla; LLM'siz kipler; rapor tabloları (zip'le) |
| Hiçbiri | `kurulum.cmd --kayittan` | Yukarıdakinin aynısı. LLM'siz kipler (altın koşullar, elle koşul) zaten model istemez |

Ölçümler RTX 5070 Ti 16 GB'ta gemma4:12b ile yapıldı (model tamamen ekran kartında). Daha küçük
kartta model işlemciye taşar ve yavaşlar. `python -m planlayici.kontrol --model-yukle` bunu
*"GPU'da %…"* diye gösterir. Böyle bir bilgisayarda demo için kayıttan oynatma daha güvenli. Küçük
modeller daha az bellek ister ama sonuçları farklı: Faz 4'te qwen3.5:4b öz-kontrol kapalıyken iki
bölümde 0,90 yorumlama doğruluğu aldı, gemma4:12b 0,97 ve 0,95; öz-kontrol açıkken 4b düştü
([GENELLEME.md](GENELLEME.md)). Rapordaki demo süreleri gemma4:12b'nin.

## Kayıttan oynatma (Ollama'sız demo)

Panel, Ollama olmayan bir bilgisayarda da demonun bütün akışını gösterebilir. LLM'in cevapları
önceden gerçek modelle (gemma4:12b, düşünme kapalı) kaydedildi: `veriler/demo_kaydi.json`, 147 cevap.
Çözücü, doğrulama, çelişki tespiti ve önerilerin çözücüyle denenmesi her seferinde bu bilgisayarda
yeniden çalışır. Yalnızca LLM'e gidecek soru kayıttan cevaplanır.

```powershell
.\baslat.cmd --kayittan        # macOS / Linux: ./baslat.sh --kayittan
```

`kurulum.cmd --kayittan` ile kurulduysa `.env`'de `LLM_KAYIT=oynat` yazılıdır. O zaman `.\baslat.cmd`
yeter.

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
- Üç işletim sisteminde kurulum betiği, sıfırdan ve Ollama'sız (`--kayittan --sessiz`).

LLM gerekmez: testler mock istemci kullanır, demo akışları kayıttan oynar. Sonuç PR sayfasındaki
**Checks** bölümünde görünür.

## Sorun giderme

| Belirti | Neden ve çözüm |
|---|---|
| *"Python 3.12, 3.13 ya da 3.14 bulunamadı"* | Yalnızca 3.15 (ya da 3.11 ve öncesi) kurulu. Python 3.14'ü kurun: Windows'ta betik winget'le kurmayı önerir; elle https://www.python.org/downloads/. Kurarken *Add python.exe to PATH*'i işaretleyin |
| Paketler yüklenirken *"DLL load failed"*, *"path too long"* | Klasör yolu uzun. Repoyu `C:\projeler\ders-programi-planlayici` gibi kısa bir yola klonlayın. Betik 80 karakterden uzun yolda uyarır |
| Kurulum çok yavaş, OneDrive sürekli eşitliyor | Repo OneDrive'daki bir klasörde (Masaüstü, Belgeler sık sık öyledir). `C:\projeler`'e taşıyın |
| *"running scripts is disabled on this system"* | `kurulum.ps1` yerine `kurulum.cmd`'yi çalıştırın |
| Türkçe karakterler bozuk | Betikler UTF-8'e geçer. Elle çalıştırırken: `$env:PYTHONUTF8 = "1"`. Windows Terminal'i öneririz |
| Linux: *"ensurepip is not available"* | `sudo apt install python3-venv` (sürüme uygun paket, ör. `python3.12-venv`), sonra betiği yeniden çalıştırın |
| macOS / Linux: *"Permission denied"* | `chmod +x kurulum.sh baslat.sh` ya da `bash kurulum.sh` |
| Denetimde *"Bağlam penceresi kısa"*; panelde sarı *"bağlam penceresi kısa"* | Ollama 8192'den kısa bağlamla çalışıyor; uzun istemleri sessizce kırpar. Windows: `setx OLLAMA_CONTEXT_LENGTH 8192`. macOS: Ollama ayarlarında Context length. Sonra Ollama'yı kapatıp açın ve `python -m planlayici.kontrol --model-yukle` ile yeniden bakın |
| *"Yerel LLM sunucusuna ulaşılamadı"* | Ollama açık değil: Başlat menüsünden açın. Ollama'sız çalışmak için `.\baslat.cmd --kayittan` |
| Panelde *"Bu istek kayıtta yok"* | Kayıttan oynatmada yalnızca kaydedilmiş istekler çalışır. Senaryo ya da örnek isteklerden birini seçin, ya da canlı modelle açın: `--kayittan`'sız ve `.env`'de `LLM_KAYIT` boş |
| Panel açılmıyor, port dolu | Panel 8765–8774 arasında boş port arar. Hepsi doluysa `.\baslat.cmd --port 9000` |
| Testler geçmiyor | Doğru dalda mısınız (`git status`)? Betiği yeniden çalıştırın. Sürmezse çıktıyı ekiple paylaşın |

Diğer sorunlar: [EKIP_REHBERI.md](EKIP_REHBERI.md), Bölüm 9.
