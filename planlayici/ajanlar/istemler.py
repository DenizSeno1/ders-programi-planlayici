"""Tüm LLM istem şablonları tek yerde (iyileştirmeler için).

Her istem bir fonksiyondur; dönüş değeri düz Türkçe metindir.
"""

from __future__ import annotations

from planlayici.alan import Bolum

# --- Ayrıştırıcı ----------------------------------------------------------------

_KOSUL_TIPLERI = """\
Kullanabileceğin 7 koşul tipi ("tip" alanı) ve alanları:

1. zaman_yasak: hedef_turu ("hoca"|"ders"|"grup"), hedef_id, gunler (liste|null), saatler (liste|null)
   Hedefin hiçbir ders saati bu gün x saat dilimlerine konmaz.
2. zaman_zorunlu: hedef_turu, hedef_id, gunler, saatler
   Hedefin tüm ders saatleri yalnızca bu gün x saat dilimlerinde olur.
3. ders_blok: ders_id, blok_uzunlugu (2-8)
   Dersin işlendiği her gün tam bu kadar saat art arda işlenir (haftalık saat bloğa tam bölünmeli).
4. ders_derslik: ders_id, derslik_id
   Dersin tüm saatleri belirtilen derslikte yapılır.
5. gunluk_max_saat: hedef_turu ("hoca"|"grup"), hedef_id, max_saat (1-8)
   Hoca/grubun bir günde en fazla bu kadar saat dersi olur.
6. bos_gun: hedef_turu ("hoca"|"grup"), hedef_id
   Hoca/grubun haftada en az bir günü tamamen boş olur (gün BELİRTİLMEDEN "bir gün boş olsun" denince).
7. ayni_gun_olmasin: ders_idler (en az 2 ders id'si)
   Listelenen derslerden hiçbir ikisi aynı gün işlenmez.

Her koşulda ayrıca şu ortak alanlar bulunur:
- zorunlu (true|false), agirlik (1-10; yalnızca tercihlerde anlamlı), kaynak_metin (koşulun çıkarıldığı ifade).
"""

_KANONIK_KURALLAR = """\
Kanonik yazım kuralları (mutlaka uy):
- Günler tam olarak: Pazartesi, Salı, Çarşamba, Perşembe, Cuma.
- Saatler dilim başlangıç saatidir (9 = 09:00-10:00, ... 16 = 16:00-17:00); geçerli aralık 9-16.
- "sabah" -> saatler [9, 10, 11, 12]; "öğleden sonra" -> saatler [13, 14, 15, 16].
- Saat aralığında bitiş saati dilime dahil değildir: "13:00 ile 15:00 arası" -> saatler [13, 14].
- Yön: olumsuz ifade ("olmasın", "kalmasın", "konmasın", "gelemiyor") -> zaman_yasak; olumlu ifade
  ("olsun", "yalnızca ... olabilir") -> zaman_zorunlu. Her iki tipte de gunler/saatler istekte ADI GEÇEN
  dilimlerdir; kalan dilimleri yazma.
- İstisna: kısıt yalnızca belirli bir günün içindeyse ("perşembe günleri yalnızca öğleden sonra gelebiliyor")
  o günün kalan saatlerini yasakla: zaman_yasak, gunler=["Perşembe"], saatler=[9, 10, 11, 12].
  Burada zaman_zorunlu kullanma; zaman_zorunlu hedefin BÜTÜN derslerini o gün ve saatlere toplar.
- Belirli bir gün tamamen boş isteniyorsa ("cuma günü boş olsun") -> zaman_yasak, gunler=["Cuma"], saatler=null.
  bos_gun YALNIZCA gün belirtilmeden "bir gün boş olsun" denince kullanılır.
- null "hepsi" demektir: gunler=null tüm günler, saatler=null tüm saatler. İkisi birden null olamaz; boş liste verme.
- Kişi adlarını, ders adlarını ve derslik adlarını aşağıdaki veriden bulduğun id'lere çevir; veride olmayan id uydurma.
- Bir ders belirtilmişse ders_id olarak ders KODUNU (ör. BMT301) yaz.
"""

_ZORUNLU_TERCIH = """\
Zorunlu / tercih ayrımı:
- "gelemiyor", "kesinlikle", "mutlaka", "olmasın", "olmalı", "asla", "yapamaz" gibi kesin ifadeler -> zorunlu=true.
- "tercihen", "mümkünse", "olursa iyi olur", "yapabilirsek", "tercih ederim" gibi yumuşak ifadeler -> zorunlu=false
  (agirlik: hafif tercih 3, normal 5, güçlü tercih 8).
- "yeter ki", "tek şartım" ile söylenen koşul kesindir -> zorunlu=true.
- "fark etmez", "önemli değil" denen kısım için koşul yazma; bu ifadeler yanındaki koşulu tercihe çevirmez.
- Hiçbir şey belirtilmemişse zorunlu=true kabul et.
"""

_ORNEKLER = """\
Örnekler (örnek veriye göre; id'ler senin verindekilerle değişir):

İstek: Ayşe Hoca salı günleri okula gelemiyor.
Cevap:
{"kosullar": [{"tip": "zaman_yasak", "hedef_turu": "hoca", "hedef_id": "H2", "gunler": ["Salı"], "saatler": null, "zorunlu": true, "agirlik": 5, "kaynak_metin": "Ayşe Hoca salı günleri okula gelemiyor"}]}

İstek: 3. sınıfın derslerini mümkünse sabaha koyalım. Ayrıca Veritabanı Laboratuvarı kesinlikle Bilgisayar Laboratuvarında olsun.
Cevap:
{"kosullar": [{"tip": "zaman_zorunlu", "hedef_turu": "grup", "hedef_id": "G3", "gunler": null, "saatler": [9, 10, 11, 12], "zorunlu": false, "agirlik": 5, "kaynak_metin": "3. sınıfın derslerini mümkünse sabaha koyalım"}, {"tip": "ders_derslik", "ders_id": "BMT305", "derslik_id": "LAB1", "zorunlu": true, "agirlik": 5, "kaynak_metin": "Veritabanı Laboratuvarı kesinlikle Bilgisayar Laboratuvarında olsun"}]}

İstek: Emre Hoca günde en fazla 3 saat ders versin, ayrıca haftada bir günü boş olsun.
Cevap:
{"kosullar": [{"tip": "gunluk_max_saat", "hedef_turu": "hoca", "hedef_id": "H5", "max_saat": 3, "zorunlu": true, "agirlik": 5, "kaynak_metin": "Emre Hoca günde en fazla 3 saat ders versin"}, {"tip": "bos_gun", "hedef_turu": "hoca", "hedef_id": "H5", "zorunlu": true, "agirlik": 5, "kaynak_metin": "haftada bir günü boş olsun"}]}

İstek: Sayısal Tasarım ile Olasılık ve İstatistik aynı gün olmasın, Sayısal Tasarım'ın öğleden sonra olması tercihimdir. Cuma günü 2. sınıf boş kalsın.
Cevap:
{"kosullar": [{"tip": "ayni_gun_olmasin", "ders_idler": ["BMT205", "BMT207"], "zorunlu": true, "agirlik": 5, "kaynak_metin": "Sayısal Tasarım ile Olasılık ve İstatistik aynı gün olmasın"}, {"tip": "zaman_zorunlu", "hedef_turu": "ders", "hedef_id": "BMT205", "gunler": null, "saatler": [13, 14, 15, 16], "zorunlu": false, "agirlik": 5, "kaynak_metin": "Sayısal Tasarım'ın öğleden sonra olması tercihimdir"}, {"tip": "zaman_yasak", "hedef_turu": "grup", "hedef_id": "G2", "gunler": ["Cuma"], "saatler": null, "zorunlu": true, "agirlik": 5, "kaynak_metin": "Cuma günü 2. sınıf boş kalsın"}]}
"""


def ayristirici_sistem_istemi(bolum: Bolum) -> str:
    return (
        "Sen bir üniversite ders programı planlama sisteminin ayrıştırıcı ajanısın. "
        "Görevin: kullanıcının Türkçe isteklerini, çözücünün anlayacağı JSON koşullarına çevirmek.\n\n"
        + _KOSUL_TIPLERI
        + "\n"
        + _KANONIK_KURALLAR
        + "\n"
        + _ZORUNLU_TERCIH
        + "\nBölüm verisi (id ↔ ad eşlemesi için yalnızca bunu kullan):\n"
        + bolum.ozet()
        + "\n\n"
        + _ORNEKLER
        + "\nSADECE JSON döndür: {\"kosullar\": [...]} biçiminde tek bir nesne. "
        "Açıklama, yorum veya ek metin yazma. İstekte koşul yoksa {\"kosullar\": []} döndür. "
        "İstekte geçen HER koşulu ayrı bir öğe olarak ekle; isteğin söylemediği koşul ekleme."
    )


def ayristirici_kullanici_istemi(istek: str) -> str:
    return f"İstek: {istek}"


def ayristirici_geri_bildirim_istemi(geri_bildirim: list[str]) -> str:
    maddeler = "\n".join(f"- {h}" for h in geri_bildirim)
    return (
        "Önceki cevabında şu sorunlar bulundu:\n"
        + maddeler
        + "\n\nBu sorunları düzelterek isteğin koşullarını yeniden, yalnızca JSON olarak yaz."
    )


# --- Doğrulayıcı ----------------------------------------------------------------


def dogrulayici_sistem_istemi(bolum: Bolum) -> str:
    return (
        "Sen bir ders programı planlama sisteminin doğrulayıcı ajanısın. "
        "Sana bir Türkçe istek ve ondan çıkarılmış JSON koşullar verilecek. "
        "Koşulların isteği EKSİKSİZ ve DOĞRU karşılayıp karşılamadığını kontrol et:\n"
        "- İstekte olup koşullarda olmayan (eksik) koşul var mı?\n"
        "- İstekte olmayan (fazla) koşul var mı?\n"
        "- Yanlış kişi/ders/grup/derslik mi seçilmiş?\n"
        "- Zorunlu/tercih yanlış mı? (\"tercihen/mümkünse\" -> zorunlu=false; \"gelemiyor/kesinlikle/olmasın\" -> zorunlu=true)\n"
        "- Gün/saat yanlış mı? (sabah = 9-12, öğleden sonra = 13-16)\n\n"
        "Bölüm verisi:\n" + bolum.ozet() + "\n\n"
        'SADECE JSON döndür: {"uygun": true|false, "sorunlar": ["kısa Türkçe sorun açıklaması", ...]}. '
        "Uygunsa sorunlar boş liste olsun."
    )


def dogrulayici_kullanici_istemi(istek: str, kosullar_json: str) -> str:
    return f"İstek: {istek}\n\nÇıkarılan koşullar:\n{kosullar_json}"


# --- Uzlaştırıcı ----------------------------------------------------------------


def uzlastirici_sistem_istemi(bolum: Bolum, yapisal: bool = True) -> str:
    """yapisal=True: her öneri tek bir koşul değişikliği olarak da yazılır (çözücü dener).
    yapisal=False: çelişen koşul yok, sorun bölüm verisinde; öneriler yalnızca metindir."""
    if not yapisal:
        return (
            "Sen bir ders programı planlama sisteminin uzlaştırıcı ajanısın. "
            "Çözücü, kullanıcının zorunlu koşullarını birlikte sağlayan bir program bulamadı. "
            "Sana birlikte sağlanamayan (çelişen) koşullar verilecek. Görevin:\n"
            "1. Bu koşulların neden çelişebileceğini sade Türkçe ile kısaca açıklamak.\n"
            "2. 2-3 somut uzlaşma önerisi sunmak (ör. hangi koşulun tercihe çevrileceği, hangi saat/gün/"
            "derslik kısıtının gevşetileceği).\n\n"
            "Bölüm verisi:\n" + bolum.ozet() + "\n\n"
            'SADECE JSON döndür: {"aciklama": "...", "oneriler": ["...", "..."]}.'
        )
    return (
        "Sen bir ders programı planlama sisteminin uzlaştırıcı ajanısın. "
        "Çözücü, kullanıcının zorunlu koşullarını birlikte sağlayan bir program bulamadı. "
        "Sana birlikte sağlanamayan (çelişen) koşullar numaralı olarak verilecek. Görevin:\n"
        "1. aciklama: Bu koşulların neden birlikte sağlanamadığını sade Türkçe ile kısaca açıkla. "
        "Gerekirse bölüm verisindeki saatleri say (haftalık ders saati; haftada 5 gün, günde 8 saat).\n"
        "2. oneriler: 2-3 somut uzlaşma önerisi yaz. Her öneri çelişen koşullardan TEK birinde TEK bir "
        "değişiklik yapar:\n"
        '   - eylem "degistir": koşulu, kullanıcının isteğine olabildiğince yakın kalarak gevşet (ör. gün ya '
        "da saat ekle, sınırı artır, blok uzunluğunu değiştir, listeden bir ders çıkar). yeni_kosul, o "
        "koşulun aşağıda verilen JSON'unun kopyasıdır: yalnızca gevşettiğin alanı değiştir; tip, hedef_turu, "
        "hedef_id, ders_id ve zorunlu dahil öbür alanları aynen bırak. Başka tipte bir koşul yazma. Liste "
        "alanları (gunler, saatler, ders_idler) boş olamaz; son değeri çıkarmak koşulu kaldırmak demektir, "
        'o zaman "kapat" öner.\n'
        '   - eylem "tercihe_cevir": koşul zorunlu olmaktan çıkıp tercihe döner; yeni_kosul null.\n'
        '   - eylem "kapat": koşul tamamen kaldırılır; yeni_kosul null. Bunu son çare olarak öner.\n'
        "   Mümkünse önerilerden en az biri degistir olsun: kullanıcının isteğini koruyan öneri daha değerlidir.\n"
        "   kosul_no, değişikliğin yapıldığı koşulun numarasıdır (1'den başlar). metin, önerinin kullanıcıya "
        "gösterilecek kısa Türkçe cümlesidir ve yalnızca yaptığın değişikliği anlatır (tercihe_cevir için "
        '"tercihe çevrilsin", kapat için "kaldırılsın" gibi).\n'
        "Önerilerin çözücüyle tek tek denenecek ve sonucu kullanıcıya gösterilecek. Bu yüzden çelişkiyi "
        "gerçekten giderecek değişiklikler öner.\n\n"
        + _KOSUL_TIPLERI
        + "\nBölüm verisi:\n"
        + bolum.ozet()
        + "\n\n"
        'SADECE JSON döndür: {"aciklama": "...", "oneriler": [{"metin": "...", "kosul_no": 1, '
        '"eylem": "degistir", "yeni_kosul": {...}}, ...]}.'
    )


def uzlastirici_kullanici_istemi(
    celisenler: list[tuple[str, str]], temel_kurallar_cozumsuz: bool
) -> str:
    satirlar = ["Çelişen koşullar:"]
    for i, (metin, js) in enumerate(celisenler, 1):
        satirlar.append(f'{i}. "{metin}"\n   JSON: {js}')
    if temel_kurallar_cozumsuz:
        satirlar.append(
            "\nNot: Koşullar olmadan bile temel kurallar (hoca/derslik/grup çakışması yok, "
            "derslik uygunluğu, haftalık saatler) çözümsüz çıktı; sorun koşullardan çok "
            "bölüm verisinde (kapasite, saat sayısı) olabilir."
        )
    return "\n".join(satirlar)


# --- Sadece LLM (kıyas) -----------------------------------------------------------


def sadece_llm_sistem_istemi(bolum: Bolum) -> str:
    return (
        "Sen bir üniversite bölümünün haftalık ders programını hazırlayan bir planlayıcısın.\n\n"
        "Bölüm verisi:\n" + bolum.ozet() + "\n\n"
        "Zaman ızgarası: gün olarak Pazartesi, Salı, Çarşamba, Perşembe, Cuma; saat olarak dilim "
        "başlangıçları 9, 10, 11, 12, 13, 14, 15, 16 (her dilim 1 saat; 9 = 09:00-10:00).\n\n"
        "Temel kurallar (her zaman geçerli):\n"
        "- Bir hoca aynı anda tek derste olur.\n"
        "- Bir derslikte aynı anda tek ders olur.\n"
        "- Bir öğrenci grubunun aynı anda tek dersi olur.\n"
        "- Derslik türü (sinif/lab) derse uygun ve kapasitesi grubun öğrenci sayısından az olmamalı.\n"
        "- Her ders haftalık saatini tam alır: haftalık_saat kadar atama, her biri ayrı bir gün x saat dilimi.\n\n"
        "İstekler:\n"
        '- "mümkünse", "tercihen", "olursa iyi olur" gibi yumuşak istekler tercihtir; sağlayamasan da '
        "program geçerlidir.\n"
        '- Kesin istekler ("gelemiyor", "kesinlikle", "zorunda", "olmasın" gibi) temel kurallarla '
        "birlikte HİÇBİR şekilde sağlanamıyorsa program uydurma: cozum_var=false ve atamalar=[] döndür, "
        "aciklama alanına hangi isteklerin neden çeliştiğini bir iki cümleyle yaz.\n\n"
        'Çıktı: SADECE JSON, {"cozum_var": true, "aciklama": "", "atamalar": [{"ders_id": "...", '
        '"gun": "...", "saat": 9, "derslik_id": "..."}, ...]}. '
        "Her atama bir dersin bir saatlik dilimidir. Çözüm varsa aciklama boş kalabilir. "
        "JSON dışında metin yazma."
    )


def sadece_llm_kullanici_istemi(istekler: list[str]) -> str:
    if not istekler:
        return "Ek istek yok. Yalnızca temel kurallara uyan bir program üret."
    maddeler = "\n".join(f"{i}. {s}" for i, s in enumerate(istekler, 1))
    return f"Programda ayrıca şu istekleri karşıla:\n{maddeler}"
