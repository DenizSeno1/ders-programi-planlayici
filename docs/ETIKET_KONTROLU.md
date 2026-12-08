# Etiket kontrolü

Altın etiketlerin bir insan tarafından denetlenmesi için form. Doldurduktan sonra PR ile kaydedin.

Kontrol edenler: ______ ve ______ · Tarih: ______

## Neden gerekli

Setlerin bir kısmını ve altın etiketlerini, istemleri ayarlayan araç (Claude Code) yazdı. Ekipten
kimse bunları henüz gözden geçirmedi:

| Set | Dosya | Yazan | İnsan kontrolü |
|---|---|---|---|
| Yorumlama, bölüm 1 (40 istek) | `deneyler/yorumlama_seti.jsonl` | Ekip, 6 Aralık | Ekip yazdı |
| Senaryo, bölüm 1 (8 senaryo) | `deneyler/senaryolar.json` | Ekip, 6 Aralık | Ekip yazdı |
| Yorumlama, bölüm 2 (20 istek) | `deneyler/ikinci_bolum/yorumlama_seti.jsonl` | Claude Code, 7 Aralık | Yok: Tablo 1 |
| Senaryo, bölüm 2 (6 senaryo) | `deneyler/ikinci_bolum/senaryolar.json` | Claude Code, 7 Aralık | Yok: Tablo 2 |
| Geliştirme, bölüm 1 (40 istek) | `deneyler/gelistirme_seti.jsonl` | Claude Code, 7 Aralık | Yok: Tablo 3 |

Faz 4'ün bölüm 2 sonuçları bu etiketlerle puanlandı. Testler etiketlerin biçimini ve çözücüyle
tutarlılığını sınıyor: her koşul bölümde var olan kimlikleri kullanıyor; altın koşullarla çözülebilir
senaryoda çözüm var, çözülemezde yok; çözücünün bulduğu çelişki beklenenle aynı. İsteğin anlamıyla
koşulun örtüşüp örtüşmediğini ise ancak bir insan denetleyebilir. Rapor bunu sınırlılık olarak yazıyor
("Etiketler bağımsız değil").

Öncelik: önce Tablo 1 ve 2 (26 madde; test sonuçları bunlara bağlı), zaman kalırsa Tablo 3. Geliştirme
seti yalnızca istem ayarında (Faz 2) kullanıldı.

## Nasıl doldurulur

1. İki kişi tabloları birbirinden bağımsız doldursun.
2. Önce isteği okuyun ve siz olsanız hangi koşulları yazardınız, düşünün. Sonra "Altın koşullar"
   sütununa bakın. Böylece etiketin söylediği sizi yönlendirmez.
3. Şunların hepsi doğruysa etiket doğrudur:
   - **Hedef:** doğru hoca, ders, sınıf ya da derslik. Kimlik parantez içinde.
   - **Gün ve saat.** Uzlaşım (`docs/KOSUL_SEMASI.md`): sabah 09:00–13:00, öğleden sonra 13:00–17:00,
     "saat 15'ten sonra" 15:00–17:00.
   - **Zorunlu mu, tercih mi:** "gelemiyor, kesinlikle, mutlaka, zorunda, asla, olmasın" zorunlu;
     "mümkünse, tercihen, iyi olur, şart değil" tercih; ikisi de yoksa zorunlu.
   - **Eksik ya da fazla koşul yok.**
   - Ağırlığa bakmayın: puanlama ağırlığı karşılaştırmıyor, yalnızca zorunlu ile tercihi ayırıyor.
4. "Doğru mu?" sütununda ☐ yerine ☑ yazın. Sorun varsa "Not" sütununa yazın.
5. İki kişinin işareti farklıysa konuşun. Anlaşamadığınız etiketi değiştirmeyin; rapora "belirsiz
   etiket" diye yazın.
6. Doldurulmuş formu PR ile ekleyin (`docs/KATKI.md`). Raporun "Etiketler bağımsız değil" maddesini
   sonuca göre güncelleyin.

Etiketleri yazan araç kendi ön kontrolünü yaptı (8 Aralık) ve kimlikleri veriyle karşılaştırdı.
Örneğin EY02'de Devre Teorisi haftada 4 saat; 2 saatlik bloklar iki ayrı güne düşüyor, yani "haftada
iki gün" karşılanıyor. EY16'da Fizik I'in hocası EH8. EY19'da Murat Kaplan'ın (EH5) iki laboratuvar
dersi EEM105 ve EEM405. ES2'de 4. sınıfın tam dört dersi var. Bu ön kontrol bağımsız bir kontrolün
yerini tutmaz.

## Karar: Y33 ve EY18

**Karar: (a), etiket olduğu gibi bırakıldı.** Samet Karaca, 8 Aralık 2026.

Gerekçe aşağıdaki önerinin dört maddesi: cümlenin ilk yarısı bir izin bildiriyor, bir şey istemiyor;
modeller ortak bir okumada buluşmuyor; sonuçlar görüldükten sonra seçilecek bir yön etiketi ölçülen
modellere göre ayarlamak olur; hiçbir seçenekte modellerin sıralaması tersine dönmüyor. Etiket
kontrolünde (Tablo 1, EY18 satırı) bu okumaya katılmayan olursa ekipçe yeniden konuşun; değişiklik iki
örneğe birlikte ve "Bir etiket değişirse" bölümündeki adımlarla yapılır.

İki sette aynı kalıpta birer istek var:

- **Y33** (bölüm 1, ekip yazdı): "Yapay Zekaya Giriş sabaha konmasa da olur; ama Algoritma Analizi
  kesinlikle sabah olmalı."
- **EY18** (bölüm 2, Claude Code yazdı): "Haberleşme Sistemleri sabaha konmasa da olur; ama
  Mikroişlemciler kesinlikle öğleden sonra olmalı."

Şu anki etiket yalnızca ikinci yarıyı koşula çeviriyor: Algoritma Analizi yalnızca sabah,
Mikroişlemciler yalnızca öğleden sonra (ikisi de zorunlu). İlk yarı bir izin bildiriyor, bir şey
istemiyor; bu yüzden ona koşul yazılmadı.

Dört model de Faz 3–4'ün bütün koşularında bu iki isteğe fazladan bir tercih ekledi. Eklenen tercihin
yönü ise modelden modele, hatta aynı modelde setten sete değişiyor:

| Model | Y33'e eklenen tercih | EY18'e eklenen tercih |
|---|---|---|
| gemma4:12b | sabah olsun | sabah olmasın |
| qwen3.5:9b | sabah olmasın | sabah olmasın |
| qwen3.5:4b | sabah olsun | öz-kontrol kapalıyken sabah olsun; açıkken yalnızca ilgisiz bir tercih (iki ders aynı gün olmasın), zorunlu koşul da eksik |
| qwen3.5:2b | sabah olsun; ikinci yarıyı da bozuyor | yanlış derse "sabah olmasın"; ikinci yarıyı da bozuyor |

Seçeneklerin kayıtlı sonuçlara etkisi aşağıda: tam eşleşme oranı, üç koşunun ortalaması, öz-kontrol
açık / kapalı. Hesap `yeniden_puanla`'nın mantığıyla, dosyalara yazmadan yapıldı. qwen3.5:9b'nin
bölüm 1 değerleri Faz 3 koşularından; rapordaki model kıyası da bunları kullanıyor.

| Bölüm | Model | (a) Şu an | (b) İki örneği çıkar | (c) "Sabah olmasın" tercihi ekle | (c′) "Sabah olsun" tercihi ekle |
|---|---|---|---|---|---|
| 1 | gemma4:12b | 0,97 / 0,97 | 1,00 / 1,00 | 0,97 / 0,97 | 1,00 / 1,00 |
| 1 | qwen3.5:9b | 0,94 / 0,95 | 0,97 / 0,97 | 0,97 / 0,97 | 0,94 / 0,95 |
| 1 | qwen3.5:4b | 0,82 / 0,90 | 0,84 / 0,92 | 0,82 / 0,90 | 0,84 / 0,93 |
| 1 | qwen3.5:2b | 0,42 / 0,42 | 0,44 / 0,44 | 0,42 / 0,42 | 0,42 / 0,42 |
| 2 | gemma4:12b | 0,95 / 0,95 | 1,00 / 1,00 | 1,00 / 1,00 | 0,95 / 0,95 |
| 2 | qwen3.5:9b | 0,62 / 0,55 | 0,65 / 0,58 | 0,67 / 0,60 | 0,62 / 0,55 |
| 2 | qwen3.5:4b | 0,78 / 0,90 | 0,82 / 0,95 | 0,78 / 0,90 | 0,78 / 0,95 |
| 2 | qwen3.5:2b | 0,25 / 0,25 | 0,26 / 0,26 | 0,25 / 0,25 | 0,25 / 0,25 |

**Claude Code'un önerisi: (a), etiketi olduğu gibi bırakmak.**

1. "-se de olur" kalıbı izin bildirir ("sabaha konmasa da sorun değil"). İstek sahibi bir şey
   istemiyor; cümledeki tek istek "kesinlikle ... olmalı" kısmı.
2. Modeller ortak bir okumada buluşmuyor. Eklenen tercih bir modelde "sabah olsun", ötekinde "sabah
   olmasın"; gemma4:12b aynı kalıbı iki sette ters yönde okudu. Etikete hangi yönü yazarsanız yazın,
   bazı modellerin tahminini ödüllendirmiş olursunuz: (c) qwen3.5:9b'yi ve bölüm 2'de gemma4:12b'yi,
   (c′) bölüm 1'de gemma4:12b ile qwen3.5:4b'yi yükseltiyor.
3. Sonuçlar görüldükten sonra seçilen bir yön, etiketi ölçülen modellere göre ayarlamak olur.
4. Hiçbir seçenekte sıralama tersine dönmüyor: gemma4:12b hiçbir yerde geride kalmıyor ((c)'de bölüm
   1'de qwen3.5:9b ile eşit), bölüm 2'de qwen3.5:4b qwen3.5:9b'nin önünde, qwen3.5:2b en geride.
   Öz-kontrolün etkisine dair sonuçlar da değişmiyor.

Ekip cümleyi tek doğru cevabı olmayacak kadar belirsiz bulursa dürüst seçenek (b): iki örneği de
puanlamadan çıkarın, raporda eski ve yeni sayıyı birlikte verin. Cümleyi yeniden yazmak (izin kısmını
silmek) önerilmez: istek değişir ve iki örneğin dört modelde yeniden koşulması gerekir.

Hangi kararı verirseniz verin, iki örneğe aynısını uygulayın ve raporun hata analizinde bu kalıbı ayrıca
anlatın (şu an RAPOR_TASLAGI.md, 5.4'ün 1. bulgusu). (b) seçilirse testlerdeki set boyutları da
değişir (40 → 39, 20 → 19 ve zorluk dağılımı; `tests/test_degerlendirme.py`).

## Bir etiket değişirse

Etiketi sonuçları gördükten sonra değiştiriyorsunuz. Bu yüzden:

- Yalnızca anlamca yanlış olduğu açık olan etiketi düzeltin. "Modeller böyle çıkardı" gerekçe olamaz.
- Raporda neyin, neden değiştiğini, önceki ve yeni sayıyı yazın ("sonuçlar görüldükten sonra
  düzeltildi").

Adımlar:

1. Etiketi set dosyasında düzeltin. Kimlikleri veri dosyasından alın; alan adları için
   `docs/KOSUL_SEMASI.md`'ye bakın.
2. `python -m pytest -q` koşun. Biçim hatasını ve çözücüyle tutarsızlığı testler yakalar.
3. Sonuç klasörünün bir kopyasını alın. Sonra yorumlama setlerinin (yorumlama, gelistirme, yorumlama2)
   kayıtlı sonuçlarını LLM'i koşturmadan yeniden puanlayın:

   ```powershell
   python -m planlayici.degerlendirme.yeniden_puanla        # neyin değişeceğini gösterir, dosyaya yazmaz
   python -m planlayici.degerlendirme.yeniden_puanla --yaz  # sonuç dosyalarını günceller
   ```

   `--etiket faz3,faz4` yalnızca son ölçümlere bakar. Komut her (set, model, öz-kontrol) grubu için
   altını değişen örnekleri ve tam eşleşme oranının önceki ve yeni değerini yazar. `--yaz` güncellenen
   her dosyaya bir `yeniden_puanlama` kaydı ekler (tarih, değişen örnekler, önceki oran).
4. Rapor tablolarını `docs/RAPOR_TASLAGI.md` Ek A'daki komutlarla yeniden üretin ve rapordaki sayıları
   güncelleyin. Anlamsal ölçüt de yeni etiketlerle hesaplanır.
5. Senaryo setleri (senaryo, senaryo2) yeniden puanlanamıyor: senaryo ölçümlerinin hepsi altın koşullara
   bağlı. Senaryo etiketi değişirse o setin koşuları aynı ayarlarla yeniden yapılmalı
   (`docs/EKIP_REHBERI.md`, "Ölçümleri yeniden koşmak").

## Tablo 1: Bölüm 2 yorumlama seti (20 istek)

Dosya: `deneyler/ikinci_bolum/yorumlama_seti.jsonl`. Adlar `veriler/ikinci_bolum.json`'dan.

| Kimlik | Zorluk | İstek | Altın koşullar | Doğru mu? | Not |
|---|---|---|---|---|---|
| EY01 | kolay | Aydın Hoca perşembe günleri gelemiyor. | Prof. Dr. Kemal Aydın (EH1): Perşembe, bütün gün ders olmasın (zorunlu) | ☐ | |
| EY02 | kolay | Devre Teorisi haftada iki gün, ikişer saatlik bloklar halinde yapılmalı. | Devre Teorisi (EEM201): 2 saatlik bloklar halinde (zorunlu) | ☐ | |
| EY03 | kolay | Analiz I dersi Z-10 sınıfında yapılmak zorunda. | Analiz I (MAT111): Z-10 (Z10) dersliğinde (zorunlu) | ☐ | |
| EY04 | kolay | 4. sınıf öğrencileri bir günde 4 saatten uzun derste kalmasa iyi olur. | 4. Sınıf (EG4): günde en çok 4 saat (tercih) | ☐ | |
| EY05 | kolay | Selin Hanım haftada bir gün hiç ders vermese iyi olur. | Doç. Dr. Selin Yurt (EH2): haftada en az bir gün hiç ders olmasın (tercih) | ☐ | |
| EY06 | kolay | Sayısal Tasarım ile Diferansiyel Denklemler aynı gün olmasın. | Sayısal Tasarım (EEM205), Diferansiyel Denklemler (MAT211): aynı gün olmasın (zorunlu) | ☐ | |
| EY07 | kolay | Murat Bey çarşamba günü öğleden sonra ders veremez. | Öğr. Gör. Murat Kaplan (EH5): Çarşamba, 13:00–17:00 arası ders olmasın (zorunlu) | ☐ | |
| EY08 | kolay | 3. sınıf dersleri öğleden sonraya konursa iyi olur. | 3. Sınıf (EG3): dersler yalnızca 13:00–17:00 arası (tercih) | ☐ | |
| EY09 | orta | Elektronik I dersi ile Elektronik Uygulamaları aynı güne gelmesin. | Elektronik I (EEM301), Elektronik Uygulamaları (EEM303): aynı gün olmasın (zorunlu) | ☐ | |
| EY10 | orta | Orhan Hoca pazartesi hiç gelmesin ve günde en fazla 3 saat ders versin. | Prof. Dr. Orhan Uslu (EH7): Pazartesi, bütün gün ders olmasın (zorunlu)<br>Prof. Dr. Orhan Uslu (EH7): günde en çok 3 saat (zorunlu) | ☐ | |
| EY11 | orta | Kontrol Sistemleri dersi mümkünse sabah olmasın. | Kontrol Sistemleri (EEM401): her gün, 09:00–13:00 arası ders olmasın (tercih) | ☐ | |
| EY12 | orta | 1. sınıf öğrencileri saat 15'ten sonra derste olmak istemiyor ama bu şart değil. | 1. Sınıf (EG1): her gün, 15:00–17:00 arası ders olmasın (tercih) | ☐ | |
| EY13 | orta | Güç Elektroniği dersi salı ve perşembe günlerine konursa iyi olur. | Güç Elektroniği (EEM403): dersler yalnızca Salı, Perşembe günleri (tercih) | ☐ | |
| EY14 | orta | Gömülü Sistemler Laboratuvarı tercihen Ölçme Laboratuvarı'nda yapılsın. | Gömülü Sistemler Laboratuvarı (EEM405): Ölçme Laboratuvarı (OLAB) dersliğinde (tercih) | ☐ | |
| EY15 | orta | Programlama Laboratuvarı mutlaka iki saat peş peşe işlensin. | Programlama Laboratuvarı (EEM105): 2 saatlik bloklar halinde (zorunlu) | ☐ | |
| EY16 | zor | Fizik hocası cuma öğleden sonra başka bir fakültede ders veriyor. | Dr. Öğr. Üyesi Sevgi Bulut (EH8): Cuma, 13:00–17:00 arası ders olmasın (zorunlu) | ☐ | |
| EY17 | zor | Sevgi Hoca salıları fakültede olmuyor, perşembe öğleden sonraları da başka bir yerde çalışıyor; mümkünse günde 2 saatten fazla dersi de olmasın. | Dr. Öğr. Üyesi Sevgi Bulut (EH8): Salı, bütün gün ders olmasın (zorunlu)<br>Dr. Öğr. Üyesi Sevgi Bulut (EH8): Perşembe, 13:00–17:00 arası ders olmasın (zorunlu)<br>Dr. Öğr. Üyesi Sevgi Bulut (EH8): günde en çok 2 saat (tercih) | ☐ | |
| EY18 | zor | Haberleşme Sistemleri sabaha konmasa da olur; ama Mikroişlemciler kesinlikle öğleden sonra olmalı. | Mikroişlemciler (EEM309): dersler yalnızca 13:00–17:00 arası (zorunlu) | ☐ | |
| EY19 | zor | Murat Bey'in verdiği iki laboratuvar dersi asla aynı gün olmasın. | Programlama Laboratuvarı (EEM105), Gömülü Sistemler Laboratuvarı (EEM405): aynı gün olmasın (zorunlu) | ☐ | |
| EY20 | zor | Burak Hoca haftada bir gün boş kalmak istiyor ama şart değil; 4. sınıfın hiçbir dersi de pazartesi olmasın. | Dr. Öğr. Üyesi Burak Tan (EH3): haftada en az bir gün hiç ders olmasın (tercih)<br>4. Sınıf (EG4): Pazartesi, bütün gün ders olmasın (zorunlu) | ☐ | |

## Tablo 2: Bölüm 2 senaryo seti (6 senaryo)

Dosya: `deneyler/ikinci_bolum/senaryolar.json`. Her isteğin altın koşula doğru çevrildiğine bakın. Çözülemez senaryoda beklenen çelişkinin gerçekten o koşullardan doğduğuna da bakın; bunu çözücü testlerle sınıyor, burada bakılacak olan isteklerin anlamı.

#### ES1 (çözülemez)

Yazarın notu: COZULEMEZ. 1. sınıf (80 öğrenci) ve 2. sınıf (65 öğrenci) sınıf derslerine yalnızca Z-10 (90 kişilik) yetiyor: 1. sınıfın 11, 2. sınıfın 10 sınıf saati = 21 saat; pazartesi + çarşamba = 16 dilim < 21. Koşullardan biri kaldırılırsa çözülür (tek sınıfın 10-11 saati 16 dilime sığar). Çelişkiyi derslik kapasitesi doğuruyor, isteklerde derslik geçmiyor. İlk koşul alakasız yem (Orhan Hoca'nın dersleri zaten pazartesi-çarşambaya bağlı).

| # | İstek | Altın koşul | Doğru mu? | Not |
|---|---|---|---|---|
| 0 | Orhan Hoca salı günleri gelemiyor. | Prof. Dr. Orhan Uslu (EH7): Salı, bütün gün ders olmasın (zorunlu) | ☐ | |
| 1 | 1. sınıfın bütün dersleri yalnızca pazartesi ve çarşamba günleri olsun. | 1. Sınıf (EG1): dersler yalnızca Pazartesi, Çarşamba günleri (zorunlu) | ☐ | |
| 2 | 2. sınıfın dersleri de sadece pazartesi ve çarşamba günleri yapılsın. | 2. Sınıf (EG2): dersler yalnızca Pazartesi, Çarşamba günleri (zorunlu) | ☐ | |

Beklenen çelişki (en küçük küme): koşul 1, 2. Bu koşullar birlikte gerçekten sağlanamaz mı?

#### ES2 (çözülemez)

Yazarın notu: COZULEMEZ, üç koşullu. 4. sınıfın dört dersi (EEM401, EEM403, EEM405, EEM407) dört ayrı gün ister; cuma ve pazartesi yasaklanınca üç gün kalır. Her ikili çözülür: cuma yasak + ayrı günler (pazartesi-perşembe), pazartesi yasak + ayrı günler (salı-cuma), iki gün yasak (11 saat 3 güne sığar). Üçü birlikte çözülmez. İlk koşul alakasız yem (Selin Hanım 4. sınıfa ders vermiyor).

| # | İstek | Altın koşul | Doğru mu? | Not |
|---|---|---|---|---|
| 0 | Selin Hanım cuma öğleden sonra ders veremez. | Doç. Dr. Selin Yurt (EH2): Cuma, 13:00–17:00 arası ders olmasın (zorunlu) | ☐ | |
| 1 | 4. sınıfın dört dersinin her biri ayrı bir günde olmalı. | Kontrol Sistemleri (EEM401), Güç Elektroniği (EEM403), Gömülü Sistemler Laboratuvarı (EEM405), Haberleşme Sistemleri (EEM407): aynı gün olmasın (zorunlu) | ☐ | |
| 2 | 4. sınıflar cuma günü okula gelmeyecek. | 4. Sınıf (EG4): Cuma, bütün gün ders olmasın (zorunlu) | ☐ | |
| 3 | 4. sınıfın pazartesi günü de hiç dersi olmasın. | 4. Sınıf (EG4): Pazartesi, bütün gün ders olmasın (zorunlu) | ☐ | |

Beklenen çelişki (en küçük küme): koşul 1, 2, 3. Bu koşullar birlikte gerçekten sağlanamaz mı?

#### ES3 (çözülemez)

Yazarın notu: COZULEMEZ. Sinyaller ve Sistemler (EEM305) Selin Hanım'ın (EH2) dersi: ders yalnızca sabah olacak, hoca sabahları yok. Doğrudan çelişki; biri kaldırılırsa çözülür. İkinci koşul tercih (yem).

| # | İstek | Altın koşul | Doğru mu? | Not |
|---|---|---|---|---|
| 0 | Sinyaller ve Sistemler dersi kesinlikle sabah saatlerinde işlensin. | Sinyaller ve Sistemler (EEM305): dersler yalnızca 09:00–13:00 arası (zorunlu) | ☐ | |
| 1 | 3. sınıfın dersleri mümkünse çarşamba günü olmasın. | 3. Sınıf (EG3): Çarşamba, bütün gün ders olmasın (tercih) | ☐ | |
| 2 | Selin Hanım sabahları üniversitede olmuyor. | Doç. Dr. Selin Yurt (EH2): her gün, 09:00–13:00 arası ders olmasın (zorunlu) | ☐ | |

Beklenen çelişki (en küçük küme): koşul 0, 2. Bu koşullar birlikte gerçekten sağlanamaz mı?

#### ES4 (çözülebilir)

Yazarın notu: COZULEBILIR, rahat. Kemal Hoca'nın 8 saati salı-cuma 32 dilime yerleşir; Devre Teorisi 2+2; 1. sınıfın 13 saati 20 sabah dilimine sığar (tercih); Gömülü Sistemler Laboratuvarı (35 öğrenci) Elektronik Laboratuvarı'na (80 kişilik, lab) uyar.

| # | İstek | Altın koşul | Doğru mu? | Not |
|---|---|---|---|---|
| 0 | Kemal Hoca pazartesi günleri gelemiyor. | Prof. Dr. Kemal Aydın (EH1): Pazartesi, bütün gün ders olmasın (zorunlu) | ☐ | |
| 1 | Devre Teorisi kesinlikle ikişer saatlik bloklar halinde işlensin. | Devre Teorisi (EEM201): 2 saatlik bloklar halinde (zorunlu) | ☐ | |
| 2 | 1. sınıfın dersleri mümkünse öğleden sonra olmasın. | 1. Sınıf (EG1): her gün, 13:00–17:00 arası ders olmasın (tercih) | ☐ | |
| 3 | Gömülü Sistemler Laboratuvarı Elektronik Laboratuvarı'nda yapılmak zorunda. | Gömülü Sistemler Laboratuvarı (EEM405): Elektronik Laboratuvarı (ELAB) dersliğinde (zorunlu) | ☐ | |

#### ES5 (çözülebilir)

Yazarın notu: COZULEBILIR, sıkı ama çözülür. 2. sınıfın 10 sınıf saati Z-10'a, 2 lab saati Elektronik Laboratuvarı'na gider ve üç güne (24 dilim) sığar; 1. sınıfın 11 sınıf saati Z-10'un kalan dilimlerine yerleşir. Orhan Hoca'nın 7 saati günde en fazla 3 ile en az 3 güne yayılır. Burak Hoca'nın boş günü tercih.

| # | İstek | Altın koşul | Doğru mu? | Not |
|---|---|---|---|---|
| 0 | 2. sınıfın bütün dersleri yalnızca pazartesi, salı ve çarşamba günleri olsun. | 2. Sınıf (EG2): dersler yalnızca Pazartesi, Salı, Çarşamba günleri (zorunlu) | ☐ | |
| 1 | Analiz I ile Fizik I aynı gün olmasın. | Analiz I (MAT111), Fizik I (FIZ111): aynı gün olmasın (zorunlu) | ☐ | |
| 2 | Orhan Hoca günde en fazla 3 saat ders versin. | Prof. Dr. Orhan Uslu (EH7): günde en çok 3 saat (zorunlu) | ☐ | |
| 3 | Burak Hoca'nın haftada bir günü tercihen boş olsun. | Dr. Öğr. Üyesi Burak Tan (EH3): haftada en az bir gün hiç ders olmasın (tercih) | ☐ | |

#### ES6 (çözülebilir)

Yazarın notu: COZULEBILIR, rahat. Mikroişlemciler'in 3 saati 20 öğleden sonra diliminde; Elektromanyetik Alanlar ile Sinyaller ve Sistemler farklı günlere; 4. sınıfın 11 saati günde 3 ile 4 güne yayılır (tercih); Haberleşme Sistemleri (35 öğrenci) Z-11'e (60 kişilik) uyar.

| # | İstek | Altın koşul | Doğru mu? | Not |
|---|---|---|---|---|
| 0 | Mikroişlemciler dersi kesinlikle öğleden sonra işlensin. | Mikroişlemciler (EEM309): dersler yalnızca 13:00–17:00 arası (zorunlu) | ☐ | |
| 1 | Elektromanyetik Alanlar ile Sinyaller ve Sistemler aynı gün olmasın. | Elektromanyetik Alanlar (EEM307), Sinyaller ve Sistemler (EEM305): aynı gün olmasın (zorunlu) | ☐ | |
| 2 | 4. sınıflar mümkünse günde en fazla 3 saat ders görsün. | 4. Sınıf (EG4): günde en çok 3 saat (tercih) | ☐ | |
| 3 | Haberleşme Sistemleri Z-11'de yapılmak zorunda. | Haberleşme Sistemleri (EEM407): Z-11 (Z11) dersliğinde (zorunlu) | ☐ | |

## Tablo 3: Geliştirme seti (40 istek, öncelik düşük)

Dosya: `deneyler/gelistirme_seti.jsonl`. Adlar `veriler/ornek_bolum.json`'dan. Bu set istem ayarında (Faz 2) kullanıldı; test sonuçları ona bağlı değil.

| Kimlik | Zorluk | İstek | Altın koşullar | Doğru mu? | Not |
|---|---|---|---|---|---|
| G01 | kolay | Ayşe Hoca'nın perşembe günü hiç dersi olmasın. | Doç. Dr. Ayşe Kaya (H2): Perşembe, bütün gün ders olmasın (zorunlu) | ☐ | |
| G02 | kolay | Emre Bey'e pazartesi günü ders verilmesin. | Öğr. Gör. Emre Şahin (H5): Pazartesi, bütün gün ders olmasın (zorunlu) | ☐ | |
| G03 | kolay | Zeynep Hoca'nın dersleri tercihen öğleden sonra olsun. | Dr. Öğr. Üyesi Zeynep Çelik (H4): dersler yalnızca 13:00–17:00 arası (tercih) | ☐ | |
| G04 | kolay | Sayısal Tasarım dersi kesinlikle D-101'de yapılsın. | Sayısal Tasarım (BMT205): D-101 (D101) dersliğinde (zorunlu) | ☐ | |
| G05 | kolay | Veri Yapıları dersi üç saat art arda işlensin. | Veri Yapıları (BMT201): 3 saatlik bloklar halinde (zorunlu) | ☐ | |
| G06 | kolay | Elif Hoca bir günde 3 saatten fazla derse girmesin. | Dr. Öğr. Üyesi Elif Arslan (H6): günde en çok 3 saat (zorunlu) | ☐ | |
| G07 | kolay | Birinci sınıflara haftada bir gün tamamen boş bırakılsın. | 1. Sınıf (G1): haftada en az bir gün hiç ders olmasın (zorunlu) | ☐ | |
| G08 | kolay | Diferansiyel Denklemler ile Olasılık ve İstatistik farklı günlere konsun. | Diferansiyel Denklemler (MAT201), Olasılık ve İstatistik (BMT207): aynı gün olmasın (zorunlu) | ☐ | |
| G09 | kolay | Mehmet Hoca mümkünse sabahları ders vermek istiyor. | Dr. Öğr. Üyesi Mehmet Demir (H3): dersler yalnızca 09:00–13:00 arası (tercih) | ☐ | |
| G10 | kolay | Ahmet hoca sali sabahlari gelemez. | Prof. Dr. Ahmet Yılmaz (H1): Salı, 09:00–13:00 arası ders olmasın (zorunlu) | ☐ | |
| G11 | kolay | Programlamaya Giriş dersi Amfi'de yapılırsa iyi olur. | Programlamaya Giriş (BMT101): Amfi (AMFI) dersliğinde (tercih) | ☐ | |
| G12 | kolay | Merhaba, Yapay Zekaya Giriş dersini mümkünse cuma gününe koymayalım. | Yapay Zekaya Giriş (BMT307): Cuma, bütün gün ders olmasın (tercih) | ☐ | |
| G13 | kolay | 1. sınıfların günlük ders yükü mümkünse 6 saati geçmesin. | 1. Sınıf (G1): günde en çok 6 saat (tercih) | ☐ | |
| G14 | kolay | Bilgisayar Mühendisliğine Giriş tercihen iki saat bir arada yapılsın. | Bilgisayar Mühendisliğine Giriş (BMT105): 2 saatlik bloklar halinde (tercih) | ☐ | |
| G15 | kolay | Veritabanı Sistemleri sadece çarşamba günleri yapılabilir. | Veritabanı Sistemleri (BMT303): dersler yalnızca Çarşamba günleri (zorunlu) | ☐ | |
| G16 | kolay | 2. sınıfa haftada bir boş gün kalırsa iyi olur. | 2. Sınıf (G2): haftada en az bir gün hiç ders olmasın (tercih) | ☐ | |
| G17 | orta | Prof. Dr. Ahmet Yılmaz'ın dersleri öğleden sonraya konmasın. | Prof. Dr. Ahmet Yılmaz (H1): her gün, 13:00–17:00 arası ders olmasın (zorunlu) | ☐ | |
| G18 | orta | Kaya Hoca'nın dersleri pazartesi ya da salı günü olsun. | Doç. Dr. Ayşe Kaya (H2): dersler yalnızca Pazartesi, Salı günleri (zorunlu) | ☐ | |
| G19 | orta | Algoritma dersi tercihen D-102'de işlensin. | Algoritma Analizi (BMT301): D-102 (D102) dersliğinde (tercih) | ☐ | |
| G20 | orta | Matematik I cuma öğleden sonraya konmasın. | Matematik I (MAT101): Cuma, 13:00–17:00 arası ders olmasın (zorunlu) | ☐ | |
| G21 | orta | Elif Hanım sabah 11'den önce derse girmemeyi tercih ediyor. | Dr. Öğr. Üyesi Elif Arslan (H6): her gün, 09:00–11:00 arası ders olmasın (tercih) | ☐ | |
| G22 | orta | Diferansiyel Denklemler mümkünse 3 saat blok halinde, tercihen de çarşamba günü yapılsın. | Diferansiyel Denklemler (MAT201): 3 saatlik bloklar halinde (tercih)<br>Diferansiyel Denklemler (MAT201): dersler yalnızca Çarşamba günleri (tercih) | ☐ | |
| G23 | orta | Programlamaya Giriş ile Bilgisayar Mühendisliğine Giriş aynı güne denk gelmesin, mümkünse. | Programlamaya Giriş (BMT101), Bilgisayar Mühendisliğine Giriş (BMT105): aynı gün olmasın (tercih) | ☐ | |
| G24 | orta | Zeynep Hanım'ın günde 3 saatten fazla dersi olmasın. | Dr. Öğr. Üyesi Zeynep Çelik (H4): günde en çok 3 saat (zorunlu) | ☐ | |
| G25 | orta | 1. sınıfların çarşamba öğleden sonraları boş kalsın, o saatlerde kulüp etkinlikleri var. | 1. Sınıf (G1): Çarşamba, 13:00–17:00 arası ders olmasın (zorunlu) | ☐ | |
| G26 | orta | 2. ve 3. sınıfların pazartesi sabahı dersi olmasın. | 2. Sınıf (G2): Pazartesi, 09:00–13:00 arası ders olmasın (zorunlu)<br>3. Sınıf (G3): Pazartesi, 09:00–13:00 arası ders olmasın (zorunlu) | ☐ | |
| G27 | orta | FIZ101'i salı veya perşembeye koyabilirsek iyi olur. | Fizik I (FIZ101): dersler yalnızca Salı, Perşembe günleri (tercih) | ☐ | |
| G28 | orta | Algoritma Analizi'nin haftalık 4 saati bölünmeden tek günde işlensin. | Algoritma Analizi (BMT301): 4 saatlik bloklar halinde (zorunlu) | ☐ | |
| G29 | orta | Mehmet Demir'e haftada bir gün araştırma günü ayrılsın, o gün hiç dersi olmasın. | Dr. Öğr. Üyesi Mehmet Demir (H3): haftada en az bir gün hiç ders olmasın (zorunlu) | ☐ | |
| G30 | orta | Emre Hoca'nın lab dersleri günde 4 saati aşmasın. | Öğr. Gör. Emre Şahin (H5): günde en çok 4 saat (zorunlu) | ☐ | |
| G31 | zor | Ayşe Hoca'nın çarşamba öğleden sonraları fakülte kurulu toplantısı oluyor. | Doç. Dr. Ayşe Kaya (H2): Çarşamba, 13:00–17:00 arası ders olmasın (zorunlu) | ☐ | |
| G32 | zor | Zeynep Hoca salı günleri yalnızca sabah gelebiliyor, pazartesi ise hiç gelmiyor. | Dr. Öğr. Üyesi Zeynep Çelik (H4): Salı, 13:00–17:00 arası ders olmasın (zorunlu)<br>Dr. Öğr. Üyesi Zeynep Çelik (H4): Pazartesi, bütün gün ders olmasın (zorunlu) | ☐ | |
| G33 | zor | Sayısal Tasarım'ı alan sınıfın perşembe günü hiç dersi olmasın. | 2. Sınıf (G2): Perşembe, bütün gün ders olmasın (zorunlu) | ☐ | |
| G34 | zor | Emre Hoca'nın dersleri 10:00 ile 14:00 arasında olsun, bu kesin. | Öğr. Gör. Emre Şahin (H5): dersler yalnızca 10:00–14:00 arası (zorunlu) | ☐ | |
| G35 | zor | Mehmet Hoca bu dönem sadece pazartesi, salı ve çarşamba gelebilecek; ayrıca günde en fazla 4 saat ders versin, ama bu şart değil. | Dr. Öğr. Üyesi Mehmet Demir (H3): dersler yalnızca Pazartesi, Salı, Çarşamba günleri (zorunlu)<br>Dr. Öğr. Üyesi Mehmet Demir (H3): günde en çok 4 saat (tercih) | ☐ | |
| G36 | zor | Olasılık ve İstatistik hangi gün olursa olsun fark etmez, yeter ki öğleden sonraya kalmasın; hocası da çarşamba günleri gelemiyor. | Olasılık ve İstatistik (BMT207): her gün, 13:00–17:00 arası ders olmasın (zorunlu)<br>Dr. Öğr. Üyesi Elif Arslan (H6): Çarşamba, bütün gün ders olmasın (zorunlu) | ☐ | |
| G37 | zor | 2. sınıfın laboratuvar dersi ile Veri Yapıları teorik dersi aynı gün olmasa iyi olur. | Veri Yapıları (BMT201), Veri Yapıları Laboratuvarı (BMT203): aynı gün olmasın (tercih) | ☐ | |
| G38 | zor | 1. sınıfların cuma günü son iki saati boş kalsın; Fizik I de mümkünse tek seferde 3 saat işlensin. | 1. Sınıf (G1): Cuma, 15:00–17:00 arası ders olmasın (zorunlu)<br>Fizik I (FIZ101): 3 saatlik bloklar halinde (tercih) | ☐ | |
| G39 | zor | Ahmet Bey'e mümkünse haftada bir boş gün kalsın; Veritabanı Sistemleri ise kesinlikle Amfi'de işlensin. | Prof. Dr. Ahmet Yılmaz (H1): haftada en az bir gün hiç ders olmasın (tercih)<br>Veritabanı Sistemleri (BMT303): Amfi (AMFI) dersliğinde (zorunlu) | ☐ | |
| G40 | zor | 3. sınıflar için: Yapay Zekaya Giriş ile Algoritma Analizi aynı gün olmasın, Veritabanı Laboratuvarı tek blok halinde yapılsın, günlük ders yükü de mümkünse 5 saati geçmesin. | Yapay Zekaya Giriş (BMT307), Algoritma Analizi (BMT301): aynı gün olmasın (zorunlu)<br>Veritabanı Laboratuvarı (BMT305): 2 saatlik bloklar halinde (zorunlu)<br>3. Sınıf (G3): günde en çok 5 saat (tercih) | ☐ | |
