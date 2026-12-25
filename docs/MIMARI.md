# Mimari

## Problem

Bir üniversite bölümünün **haftalık ders programı** hazırlanır:

- **Zaman:** 5 gün × 8 saatlik dilim (Pazartesi–Cuma, 09:00–17:00)
- **Varlıklar:** dersler (haftalık saat, hoca, öğrenci grubu), hocalar, derslikler (kapasite, tür),
  öğrenci grupları (ör. 1. sınıf, 2. sınıf)
- **Temel kurallar** (her zaman geçerli, kullanıcı söylemese de):
  - Bir hoca aynı anda tek derste olur
  - Bir derslikte aynı anda tek ders olur
  - Bir öğrenci grubunun aynı anda tek dersi olur
  - Derslik kapasitesi ve türü (lab/sınıf) derse uygun olur
  - Her ders haftalık saatini tam alır
- **Kullanıcı koşulları:** Türkçe istekten çıkarılır. Ya **zorunlu** olur (sağlanmazsa çözüm yok)
  ya da **tercih** olur (ağırlıklı; mümkün olduğunca sağlanır).

## Bileşenler ve veri akışı

```
                ┌──────────────────────────────────────────────────────────────┐
 Türkçe istek ─►│ 1. Ayrıştırıcı ajan (LLM)                                    │
                │    girdi : istek metni + alan verisi (hoca/ders/derslik adları)│
                │    çıktı : koşul listesi (JSON, şemaya uygun)                 │
                └──────────────────────────────┬───────────────────────────────┘
                                               ▼
                ┌──────────────────────────────────────────────────────────────┐
                │ 2. Doğrulayıcı ajan                                          │
                │    a) Şema kontrolü (pydantic): alanlar/tipler doğru mu?      │
                │    b) Referans kontrolü: adı geçen hoca/ders/derslik var mı?  │
                │    c) LLM öz-kontrolü: koşul, isteğin anlamını karşılıyor mu? │
                │    hata → ayrıştırıcıya geri bildirimle tekrar (en fazla N kez)│
                └──────────────────────────────┬───────────────────────────────┘
                                               ▼
                ┌──────────────────────────────────────────────────────────────┐
                │ 3. Çözücü (OR-Tools CP-SAT), LLM YOK, deterministik          │
                │    temel kurallar + zorunlu koşullar → kısıt                  │
                │    tercihler → amaç fonksiyonunda ağırlıklı ceza              │
                └───────────────┬──────────────────────────────┬───────────────┘
                     çözüm var  ▼                              ▼  çözüm yok
                         ders programı        ┌──────────────────────────────────────┐
                                              │ 4. Çelişki tespiti (çözücü tarafında)  │
                                              │    birlikte sağlanamayan zorunlu       │
                                              │    koşul kümesi bulunur                │
                                              ├──────────────────────────────────────┤
                                              │ 5. Uzlaştırıcı ajan (LLM)             │
                                              │    çelişen koşullar → Türkçe açıklama  │
                                              │    + uzlaşma önerileri (hangisi        │
                                              │    gevşetilirse çözüm çıkar)           │
                                              ├──────────────────────────────────────┤
                                              │ 6. Öneri denetimi (çözücü)             │
                                              │    her öneri koşullara uygulanıp       │
                                              │    denenir: program kuruluyor mu?      │
                                              ├──────────────────────────────────────┤
                                              │ 7. En küçük gevşetme (çözücü)          │
                                              │    LLM'siz: çelişen her koşul en az    │
                                              │    ne kadar gevşemeli?                 │
                                              └──────────────────────────────────────┘
```

**Kıyas yöntemi (sadece LLM):** Alan verisi ve Türkçe istekler doğrudan LLM'e verilir. LLM
programı JSON olarak kendisi yazar, araya ajan zinciri ya da çözücü girmez. Kıyasın adil olması
için LLM'e "çözüm yok" deme imkânı da verilir (`cozum_var=false` + açıklama). Yoksa çelişkili
senaryolarda program uydurmaya zorlanırdı.

**Denetleyici:** Bir programın temel kurallara ve koşullara uyup uymadığını sayar. Çözücüden
**bağımsızdır**. İki yöntemin çıktısı da aynı denetleyiciyle ölçülür. Böylece çözücü kendi
kendini notlamaz.

## Değerlendirme

| Metrik | Nasıl ölçülür |
|--------|---------------|
| Yorumlama doğruluğu | Test setindeki her Türkçe istek için üretilen koşul ↔ beklenen (altın) koşul eşleşmesi. Tam eşleşme ve alan bazında kısmi eşleşme |
| Koşul uyumu | Denetleyici: ihlal edilen temel kural sayısı ve sağlanan koşul oranı |
| Çözüm bulma oranı | Çözülebilir senaryolarda geçerli program üretilen senaryoların oranı |
| Çelişki tespiti | Çözülemez senaryolarda doğru çelişki kümesinin bulunma oranı. Yöntemin bildirdiği çelişen koşullar `kanonik()` ile altın koşullara eşlenir ve `beklenen_celiski` ile karşılaştırılır |

Test seti `deneyler/` altında tutulur: Türkçe istek ile beklenen koşul JSON'ı eşleşmeleri,
çözülebilir ve kasıtlı çelişkili senaryolar.

## Tasarım kararları

- **Saf Python, framework yok.** Ajanlar sıradan sınıflar/fonksiyonlar. Zincir açıkça
  `boru_hatti.py` içinde yazılır. Böylece yerel LLM ile uyum sorunu çıkmaz ve okunması kolay olur.
- **LLM tek arayüzün arkasında.** Ajanlar yalnızca `LLMIstemci` arayüzünü bilir. `mock`
  istemcisi testlerde ve LLM kurulmadan geliştirmede kullanılır. `openai_uyumlu` istemcisi
  Ollama'ya ya da başka bir sunucuya bağlanır. Seçim `.env` üzerinden yapılır.
- **Koşul şeması sözleşmedir.** LLM çıktısı ile çözücü girdisi aynı pydantic modelidir. Şema
  değişirse ajan istemleri, çözücü ve test seti birlikte güncellenir (bkz. KOSUL_SEMASI.md).
- **Yapılandırılmış çıktı.** Mümkünse LLM'den JSON Schema ile kısıtlı çıktı istenir (Ollama
  `response_format` destekler). Desteklemeyen modelde serbest metinden JSON ayıklanır ve
  doğrulayıcı yakalar.
- **Çözücü deterministik.** Aynı bilgisayarda aynı koşullar aynı programı verir. Başka bir işletim
  sisteminde tercih cezası aynı, kendisi farklı bir program çıkabilir (CI'da görüldü). Bunun dışında
  rastgelelik yalnızca LLM tarafındadır, o da deneylerde sıcaklık 0 ile sınırlanır.
- **Program kalitesi isteğe bağlı ikinci aşama.** `--kalite` ile çözücü, çözümü bulduktan sonra
  aynı dersi aynı derslikte ve toplu saatlerde işlemeye çalışır. Kalite hiçbir tercihin önüne
  geçmez; süre deterministik zamanla sınırlı olduğu için sonuç yine tekrarlanabilir
  (bkz. [PROGRAM_KALITESI.md](PROGRAM_KALITESI.md)).
- **Koşullar değişince program baştan kurulmaz.** `coz(..., onceki=program)` eldeki programdan en az
  uzaklaşan programı arar: önce saati değişen ders sayısı, sonra yalnızca dersliği değişen ders sayısı
  enazlanır, eşitlikte saatler ve derslikler de korunur; tercih cezası kötüleşemez. Panel her değişiklikte bunu kullanır; deneyler `onceki`
  vermediği için sonuçları aynı kalır. Hazır programa istek eklenirken LLM yalnızca yeni isteği okur
  (bkz. [YENIDEN_PLANLAMA.md](YENIDEN_PLANLAMA.md)).
- **En küçük gevşetmeyi çözücü bulur.** Çelişen her koşul için, öbürleri aynen kalırken programı
  kurduran en küçük gevşetme bir en iyileme problemi olarak çözülür (`planlayici/cozucu/gevsetme.py`,
  metni `planlayici/cozucu_onerileri.py`). Uzlaştırıcı ajanın önerilerinin yerine geçmez, yanında
  gösterilir.
- **Kayıttan oynatma yalnızca panelde.** `planlayici/llm/kayit.py` panelin LLM istemcisini sarar.
  - `kaydet` kipinde canlı cevapları bir JSON dosyasına yazar. Anahtar, isteğin (model, mesajlar,
    şema) özetidir (sha256).
  - `oynat` kipinde aynı soruyu kayıttan cevaplar; kayıtta yoksa hata verir, cevap uydurmaz.

  Çözücü deterministik olduğu için kayıttan oynayan panel, kod değişmedikçe kaydın yapıldığı
  koşudaki koşulları, çelişkiyi ve öneri denetimini gösterir; program başka bir işletim sisteminde
  farklı olabilir. Deney komutları
  `istemci_olustur()`'u kullanır ve kaydı hiç okumaz: ölçümler her zaman canlı modelle yapılır
  (bkz. [KURULUM.md](KURULUM.md)).
- **Panel zinciri izler, değiştirmez.** `planlayici/panel/izleme.py` LLM istemcisini sarar: her
  çağrının hangi ajandan geldiğini (istenen JSON şemasından anlar), istemini, ham cevabını ve süresini
  not eder; soruya ve cevaba dokunmaz. Durdurma da buradan geçer: süren çağrı biter, sıradaki yapılmaz
  (bkz. [PANEL.md](PANEL.md)).
- **Kurulum işletim sisteminden bağımsız.** Betikler (`kurulum.cmd` / `.ps1`, `kurulum.sh`) yalnızca
  uygun Python'u bulup sanal ortamı kurar. Geri kalan adımlar (`.env`, sonuç zip'i, Ollama, testler)
  `planlayici/kurulum.py`'de. Denetim `planlayici/kontrol.py`'de: Python, paketler, çözücü, `.env`,
  Ollama (bağlam penceresi ve ekran kartı payı dahil), demo kaydı, sonuçlar. Her bulgu bir çözüm
  önerisiyle gelir. CI aynı betikleri Windows, macOS ve Linux'ta sıfırdan çalıştırır.
