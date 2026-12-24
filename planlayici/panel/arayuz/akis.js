"use strict";
/* Akış şeridi (zincirin adımları) ve ajan kaydı (her LLM çağrısı: ne soruldu, ne cevap geldi, ne sürdü).
   Kaynak: işin `adimlar` ve `cagrilar` alanları (planlayici/panel/izleme.py yazar). */

const AJANLAR = {
  ayristirici: { ad: "Ayrıştırıcı", is: "Türkçe isteği JSON koşullara çevirir" },
  dogrulayici: { ad: "Doğrulayıcı", is: "çıkan koşul isteği karşılıyor mu, LLM'e yeniden sorar (öz-kontrol)" },
  uzlastirici: { ad: "Uzlaştırıcı", is: "çelişkiyi açıklar, uzlaşma önerir" },
  sadece_llm: { ad: "Sadece LLM", is: "programı çözücüsüz, tek başına yazar (kıyas)" },
  cozucu: { ad: "Çözücü", is: "OR-Tools CP-SAT; LLM değil" },
  diger: { ad: "LLM", is: "" },
};

// İşin saklanan hâli: adımlar ve çağrıların özeti. Tam istem ve cevaplar sunucudan istenir.
function izOzeti(is, kayittan = kayittanMi()) {
  return {
    id: is.id, tur: is.tur, durum: is.durum, gecen_sn: is.gecen_sn, kayittan,
    adimlar: is.adimlar, cagrilar: is.cagrilar,
    girdi: { bolum: is.girdi.bolum, istekler: is.girdi.istekler, llm_kontrol: is.girdi.llm_kontrol, kiyas: is.girdi.kiyas },
  };
}

// Kayıttan oynatmada cevap anında gelir; gösterilen süre kaydedilirken geçen süredir
const cagriSuresi = (c) => c.kayit_sure_sn ?? c.sure_sn ?? c.gecen_sn ?? 0;

// ==================================================================== akış şeridi

function gosterilenIzler() {
  if (D.canli && D.canli.tur === "planla") return [D.canli];
  if (D.yarimIs && !D.cozum) return [D.yarimIs];
  return [...D.izler, ...(D.canli && D.canli.tur !== "isit" ? [D.canli] : [])];
}

// İstekleri LLM'e okutan işler: planlama ve sonradan istek ekleme
const okumalar = (izler) => izler.filter((i) => i.tur === "planla" || i.tur === "ekle");

function seritDugumleri() {
  // İstek eklenirken yalnızca o iş; bitince bütün okumaların toplamı gösterilir
  const izler = D.canli && D.canli.tur === "ekle" ? [D.canli] : gosterilenIzler();
  const planlama = okumalar(izler).pop();
  const suruyor = Boolean(planlama && planlama.durum === "calisiyor");
  const kesildi = Boolean(planlama) && !suruyor && planlama.durum !== "bitti";
  // Sırası gelmemiş adım; iş yarım kaldıysa artık çalışmayacak
  const [bekler, bekleme] = kesildi || D.cozHatasi ? ["atlandi", "çalışmadı"] : ["bekliyor", "bekliyor"];
  const adimlar = izler.flatMap((i) => i.adimlar);
  const cagrilar = izler.flatMap((i) => i.cagrilar);
  const adim = (tur) => adimlar.filter((a) => a.tur === tur).pop();
  const ajan = (ad) => {
    const c = cagrilar.filter((x) => x.ajan === ad);
    return { adet: c.length, sure: topla(c, cagriSuresi), aktif: c.some((x) => x.durum === "calisiyor") };
  };
  const c = suruyor ? null : D.cozum;
  const d = [];

  // İstekler, ayrıştırıcı, doğrulayıcı
  if (planlama) {
    const g = planlama.girdi;
    const n = topla(okumalar(izler), (i) => i.girdi.istekler.length);
    const biten = planlama.adimlar.filter((a) => a.tur === "istek" && ["bitti", "uyari"].includes(a.durum)).length;
    const yorum = adim("yorumlama");
    const yorumBitti = Boolean(yorum && ["bitti", "uyari"].includes(yorum.durum));
    const a = ajan("ayristirici");
    const v = ajan("dogrulayici");
    const ortak = (x) => (x.aktif ? "calisiyor" : yorumBitti ? "bitti" : kesildi ? planlama.durum : "suruyor");
    d.push({ ad: "İstekler", durum: "bitti", alt: `${n}${suruyor && planlama.tur === "ekle" ? " yeni" : ""} istek`, git: "ajan" });
    d.push({
      ad: "Ayrıştırıcı", ajan: "ayristirici", durum: ortak(a), git: "ajan", sure: a.sure,
      alt: yorumBitti ? `${a.adet} çağrı` : kesildi ? `${n} istekten ${biten} tanesi bitti` : `${Math.min(biten + 1, n)}/${n}. istek`,
    });
    const duzeltme = cagrilar.filter((x) => x.ajan === "dogrulayici" && x.dikkat).length;
    d.push(g.llm_kontrol === false
      ? { ad: "Doğrulayıcı", ajan: "dogrulayici", durum: yorumBitti ? "bitti" : kesildi ? planlama.durum : "suruyor", alt: "yalnızca kural denetimi", git: "ajan" }
      : {
        ad: "Doğrulayıcı", ajan: "dogrulayici", durum: ortak(v), git: "ajan", sure: v.sure,
        alt: duzeltme ? `${v.adet} çağrı, ${duzeltme} düzeltme istedi` : `${v.adet} çağrı`,
      });
  } else {
    d.push({ ad: "İstekler", durum: "atlandi", alt: D.kosullar.some((k) => k.kaynak === "altin") ? "etiketli koşullar" : "elle kurulan koşullar" });
    d.push({ ad: "Ayrıştırıcı", ajan: "ayristirici", durum: "atlandi", alt: "LLM'siz" });
    d.push({ ad: "Doğrulayıcı", ajan: "dogrulayici", durum: "atlandi", alt: "LLM'siz" });
  }

  // Çözücü, uzlaştırıcı, program
  const coz = adim("cozucu");
  if (c) {
    const yok = c.durum !== "cozuldu";
    d.push({
      ad: "Çözücü", ajan: "cozucu", durum: !D.cozumGuncel ? (D.cozHatasi ? "hata" : "calisiyor") : yok ? "uyari" : "bitti", git: "sonuc",
      sure: D.cozumGuncel ? c.sure_sn : null, alt: !D.cozumGuncel ? (D.cozHatasi ? "çalışmadı" : "yeniden çözüyor") : !yok ? "program buldu" : c.durum === "cozumsuz"
        ? (c.temel_kurallar_cozumsuz ? "çözüm yok" : `çelişki: ${c.celisen_kosullar.map((j) => `#${D.gonderilen[j]}`).join(", ")}`)
        : "süre doldu",
    });
  } else {
    const llmsiz = D.cozuluyor ? ["calisiyor", "program kuruyor"] : D.cozHatasi ? ["hata", "çalışmadı"] : [bekler, bekleme];
    d.push({
      ad: "Çözücü", ajan: "cozucu", durum: coz ? coz.durum : llmsiz[0], alt: coz ? coz.ayrinti : llmsiz[1],
      sure: coz && (coz.sure_sn ?? coz.gecen_sn),
    });
  }
  const uzlas = adim("uzlastirici");
  const u = ajan("uzlastirici");
  if (uzlas && uzlas.durum === "calisiyor") {
    d.push({ ad: "Uzlaştırıcı", ajan: "uzlastirici", durum: "calisiyor", alt: "öneri yazıyor", sure: u.sure });
  } else if (!c) {
    d.push({ ad: "Uzlaştırıcı", ajan: "uzlastirici", durum: uzlas ? uzlas.durum : bekler, alt: uzlas ? uzlas.ayrinti : bekler === "bekliyor" ? "çelişki olursa" : bekleme, sure: u.sure });
  } else if (c.durum !== "cozumsuz") {
    d.push({ ad: "Uzlaştırıcı", ajan: "uzlastirici", durum: "atlandi", alt: uzlas ? "çelişki giderildi" : "çelişki yok" });
  } else {
    const o = D.uzlasma;
    const oneriler = (o && o.degisiklikler) || [];
    d.push(o && o.kaynak === "llm"
      ? { ad: "Uzlaştırıcı", ajan: "uzlastirici", durum: "bitti", git: "sonuc", sure: u.sure || null, alt: `${oneriler.length} öneri, ${oneriler.filter((x) => x.durum === "cozuyor").length} tanesi çözüyor` }
      : { ad: "Uzlaştırıcı", ajan: "uzlastirici", durum: "atlandi", alt: "çalışmadı (LLM'siz açıklama)", git: "sonuc" });
  }
  d.push(c && c.atamalar
    ? { ad: "Program", durum: c.gecerli ? "bitti" : "hata", git: "sonuc", alt: `${c.atamalar.length} ders saati, ${c.gecerli ? "ihlal yok" : `${c.temel_ihlaller.length} ihlal`}` }
    : { ad: "Program", durum: c ? "uyari" : bekler, alt: c ? "kurulamadı" : bekleme, git: c ? "sonuc" : null });

  // Kıyas: istendiyse ya da yapıldıysa
  const kiyas = adim("kiyas");
  const s = ajan("sadece_llm");
  if (D.kiyas && !suruyor) {
    d.push({
      ad: "Sadece LLM", ajan: "sadece_llm", ayri: true, durum: D.kiyas.gecerli ? "bitti" : "uyari", git: "kiyas", sure: s.sure || null,
      alt: D.kiyas.atamalar ? (D.kiyas.gecerli ? "geçerli program" : `${D.kiyas.temel_ihlaller.length} kural ihlali`) : D.kiyas.cozum_yok_dedi ? "“çözüm yok” dedi" : "program vermedi",
    });
  } else if (!D.eklenen && (kiyas || (planlama && planlama.girdi.kiyas))) {
    d.push({
      ad: "Sadece LLM", ajan: "sadece_llm", ayri: true, durum: kiyas ? kiyas.durum : bekler, sure: s.sure,
      alt: !kiyas ? bekleme : kiyas.durum === "calisiyor" ? "programı tek başına yazıyor" : "yarım kaldı",
    });
  }
  return d;
}

// Hangi kiple, hangi modelle, kaç çağrıyla
function nasilMetni() {
  const k = D.kullanim;
  if (!k || k.cagri_sayisi == null) return kipMetni();
  return `${kipMetni()} · ${k.kayittan ? `${k.cagri_sayisi} cevap` : `${k.cagri_sayisi} LLM çağrısı, toplam ${sn(k.sure)}`}`;
}

const SERIT_IKONU = { bitti: "✓", uyari: "!", hata: "✕", atlandi: "–", durduruldu: "■" };

function seridiCiz() {
  const canli = D.canli;
  const suruyor = Boolean(canli && okumalar([canli]).length);
  const izler = gosterilenIzler();
  const kayittan = suruyor ? kayittanMi() : izler.some((i) => i.kayittan);
  $("#serit-baslik").textContent = suruyor && canli.tur === "ekle" ? "Yeni istek okunuyor"
    : suruyor || D.cozuluyor ? "Çalışıyor" : D.cozum ? "Bu sonuç nasıl oluştu?" : "Yarım kaldı";
  $("#serit-not").textContent = suruyor ? `${sn(canli.gecen_sn)}${kayittan ? " · kayıttan" : ""}` : D.cozum ? nasilMetni() : "";
  $("#serit-not").title = !suruyor && kayittan ? "Model çağrılmadı: kaydedilmiş cevaplar kullanıldı. LLM adımlarının süresi kayıt yapılırken ölçüldü." : "";
  doldur($("#serit"), seritDugumleri().map((n) => {
    const icerik = [
      el("span", { class: "serit-ad" },
        el("span", { class: "ikon", "aria-hidden": "true" }, SERIT_IKONU[n.durum] ?? ""), n.ad),
      el("span", { class: "serit-alt" }, n.alt || ""),
      el("span", { class: "serit-sure" }, n.sure ? sn(n.sure) : ""),
    ];
    const sinif = `serit-dugum ${n.durum}`;
    const oz = { class: sinif, title: n.ajan ? `${AJANLAR[n.ajan].ad}: ${AJANLAR[n.ajan].is}` : null, dataset: { ajan: n.ajan || "" } };
    return el("li", { class: n.ayri ? "ayri" : null },
      n.git && D.cozum && !suruyor
        ? el("button", { type: "button", ...oz, onclick: () => altSekmeAc(n.git) }, icerik)
        : el("div", oz, icerik));
  }));
}

// ==================================================================== ajan kaydı

const acikCagrilar = new Set();      // "<iş>/<çağrı>" anahtarları
const cagriAyrintilari = new Map();  // aynı anahtarla sunucudan gelen tam kayıt
let ajanKaydiImzasi = "";

function ajanKaydi() {
  const kap = $("#g-ajan");
  const izler = gosterilenIzler();
  const adet = topla(izler, (i) => i.cagrilar.length);
  $("#alt-ajan").textContent = adet ? `Ajan kaydı (${adet})` : "Ajan kaydı";
  const yeni = JSON.stringify([izler, [...acikCagrilar], [...cagriAyrintilari.keys()]]);
  if (yeni === ajanKaydiImzasi) return; // değişmediyse yeniden çizme: açık bölümler ve odak korunur
  ajanKaydiImzasi = yeni;
  const odak = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.cagri : null;
  if (!izler.length) {
    doldur(kap, el("div", { class: "kart" },
      el("h2", { class: "kart-baslik" }, "Ajan kaydı"),
      el("p", { class: "ikincil-metin" }, "Bu sonuçta LLM çalışmadı: koşullar hazır verildi, programı çözücü kurdu. İstekleri "
        + "“LLM ile planla” ile çalıştırınca burada her LLM çağrısı görünür: hangi ajan ne sordu, model ne cevap verdi, ne kadar sürdü.")));
    return;
  }
  // Sonradan eklenen istekler öncekilerin ardından numaralanır (koşul tablosundaki "istek 4" gibi)
  doldur(kap, izler.map((iz, i) => izKarti(iz, topla(okumalar(izler.slice(0, i)), (x) => x.girdi.istekler.length))));
  if (odak) { const d = $(`[data-cagri="${odak}"]`, kap); if (d) d.focus({ preventScroll: true }); }
}

// Çağrılar ve çözücü adımları zaman sırasıyla. Kayıttan oynatmada cevap anında geldiği için zaman
// ekseni kaydın sürelerinden kurulur: her satır bir öncekinin bittiği yerde başlar.
function izSatirlari(iz) {
  const satirlar = [];
  const cagrilar = [...iz.cagrilar];
  const al = (f) => { const x = cagrilar.filter(f); for (const c of x) cagrilar.splice(cagrilar.indexOf(c), 1); return x; };
  for (const a of iz.adimlar) {
    if (a.tur === "istek") {
      const no = satirlar.filter((s) => s.tur === "istek").length;
      satirlar.push({ tur: "istek", no, adim: a, istek: iz.girdi.istekler[no] });
      for (const c of al((x) => x.istek_no === no)) satirlar.push({ tur: "cagri", ajan: c.ajan, cagri: c, bas: c.bas_sn, sure: cagriSuresi(c), durum: c.durum });
    } else if (a.tur === "cozucu" || a.tur === "denetim") {
      satirlar.push({ tur: "adim", ajan: "cozucu", ad: a.ad, bas: a.bas_sn, sure: a.sure_sn ?? a.gecen_sn ?? 0, durum: a.durum, ozet: a.ayrinti });
    } else if (a.tur === "uzlastirici" || a.tur === "kiyas") {
      const ajan = a.tur === "kiyas" ? "sadece_llm" : "uzlastirici";
      for (const c of al((x) => x.ajan === ajan)) satirlar.push({ tur: "cagri", ajan, cagri: c, bas: c.bas_sn, sure: cagriSuresi(c), durum: c.durum });
    }
  }
  if (iz.cagrilar.some((c) => c.kayit_sure_sn != null)) {
    let t = 0;
    for (const s of satirlar) if (s.tur !== "istek") { s.bas = t; t += s.sure; }
  }
  return satirlar;
}

function eksenAdimlari(son) {
  const adim = [0.5, 1, 2, 5, 10, 20, 30, 60, 120, 300].find((a) => son / a <= 6) || 600;
  const liste = [];
  for (let t = 0; t <= son + 1e-6; t += adim) liste.push(t);
  return liste;
}

function izKarti(iz, ilkNo) {
  const satirlar = izSatirlari(iz);
  const son = Math.max(1, ...satirlar.filter((s) => s.tur !== "istek").map((s) => s.bas + s.sure));
  const eksen = eksenAdimlari(son);
  const kullanilan = Object.keys(AJANLAR).filter((a) => satirlar.some((s) => s.ajan === a));
  const llmSuresi = topla(iz.cagrilar, cagriSuresi);
  const cozucuSuresi = topla(satirlar.filter((s) => s.ajan === "cozucu"), (s) => s.sure);
  const istem = topla(iz.cagrilar, (c) => c.prompt_token);
  const cevap = topla(iz.cagrilar, (c) => c.cevap_token);
  const kayittan = iz.kayittan ?? kayittanMi();
  const ozet = [
    `${iz.cagrilar.length} LLM çağrısı`,
    `LLM ${sn(llmSuresi)}`,
    cozucuSuresi ? `çözücü ${sn(cozucuSuresi)}` : null,
    istem ? `${sayi(istem, 0)} istem + ${sayi(cevap, 0)} cevap token` : null,
  ].filter(Boolean).join(" · ");
  const yuzde = (t) => `${(100 * t) / son}%`;
  return el("div", { class: "kart" },
    el("div", { class: "kart-ust" },
      el("h2", { class: "kart-baslik" }, iz.tur === "planla" ? "Ajan kaydı" : iz.tur === "ekle" ? "Sonradan eklenen istek" : IS_TURLERI[iz.tur].ad),
      el("span", { class: "ikincil-metin kucuk" }, ozet)),
    el("p", { class: "ikincil-metin kucuk aciklama" },
      "Her satır bir adım; çubuk ne zaman başlayıp ne kadar sürdüğünü gösterir. Bir LLM çağrısına tıklayınca modele gönderilen istem ve ham cevabı açılır."
      + (kayittan ? " Cevaplar kayıttan geldi; süreler kaydedilirken ölçülenlerdir." : "")),
    el("div", { class: "gosterge" }, kullanilan.map((a) => el("span", { title: AJANLAR[a].is },
      el("i", { class: "renk", dataset: { ajan: a }, "aria-hidden": "true" }), AJANLAR[a].ad))),
    el("div", { class: "cizelge" },
      el("div", { class: "cz-satir cz-eksen", "aria-hidden": "true" },
        el("span"), el("div", { class: "cz-iz" }, eksen.map((t) => el("span", { class: "cz-etiket", style: `left:${yuzde(t)}` }, `${sayi(t, t % 1 ? 1 : 0)} sn`))),
        el("span"), el("span"), el("span")),
      satirlar.map((s) => (s.tur === "istek" ? istekBasligi(s, ilkNo) : cizelgeSatiri(iz, s, eksen, yuzde)))));
}

function istekBasligi(s, ilkNo) {
  const a = s.adim;
  const bilgi = a.durum === "calisiyor" ? el("span", { class: "rozet notr" }, "sürüyor")
    : a.durum === "bitti" ? el("span", { class: "rozet iyi" }, "✓ doğrulandı")
      : a.durum === "uyari" ? el("span", { class: "rozet uyari", title: (a.hatalar || []).join("\n") }, "tam doğrulanamadı")
        : el("span", { class: "rozet kotu" }, a.durum === "durduruldu" ? "durduruldu" : "hata");
  return el("div", { class: "cz-istek" },
    el("div", {}, el("b", {}, `İstek ${ilkNo + s.no + 1} `), el("span", {}, `“${s.istek || ""}” `), bilgi),
    a.kosullar ? el("ul", {}, a.kosullar.length ? a.kosullar.map((k) => el("li", {}, "→ ", k.aciklama, " ",
      el("span", { class: `rozet ${k.zorunlu ? "notr" : "tercih"}` }, k.zorunlu ? "zorunlu" : `tercih · ${k.agirlik}`)))
      : el("li", { class: "ikincil-metin" }, "→ koşul çıkmadı")) : null,
    a.durum === "uyari" && (a.hatalar || []).length ? el("div", { class: "ikincil-metin kucuk" }, `Doğrulayıcının son itirazı: ${a.hatalar.join("; ")}`) : null);
}

function cizelgeSatiri(iz, s, eksen, yuzde) {
  const c = s.cagri;
  const ad = c ? AJANLAR[s.ajan].ad + (c.deneme > 1 ? ` (${c.deneme}. deneme)` : "") : s.ad;
  const ozet = c ? (s.durum === "calisiyor" ? "cevap bekleniyor…" : c.ozet) : s.ozet;
  const ipucu = `${ad}\n${sn(s.sure)}${c && c.prompt_token ? ` · ${sayi(c.prompt_token, 0)} + ${sayi(c.cevap_token, 0)} token` : ""}`;
  const icerik = [
    el("span", { class: "cz-ad" }, el("i", { class: "renk", dataset: { ajan: s.ajan }, "aria-hidden": "true" }), ad),
    el("span", { class: "cz-iz" },
      eksen.map((t) => el("i", { class: "cz-cizgi", style: `left:${yuzde(t)}` })),
      el("i", { class: `cz-cubuk ${s.durum}`, dataset: { ajan: s.ajan }, style: `left:${yuzde(s.bas)};width:max(3px, ${yuzde(s.sure)})` })),
    el("span", { class: "cz-sure" }, sn(s.sure)),
    el("span", { class: `cz-ozet${c && c.dikkat ? " dikkat" : ""}`, title: ozet }, ozet),
  ];
  if (!c || !iz.id) return ipucuBagla(el("div", { class: "cz-satir" }, icerik, el("span")), ipucu);
  const anahtar = `${iz.id}/${c.no}`;
  const acik = acikCagrilar.has(anahtar);
  const bitti = s.durum !== "calisiyor";
  return el("div", { class: `cz-kutu${acik ? " acik" : ""}` },
    ipucuBagla(el("button", {
      type: "button", class: "cz-satir cz-cagri", "aria-expanded": String(acik), disabled: !bitti, dataset: { cagri: anahtar },
      onclick: () => cagriAcKapa(anahtar),
    }, icerik, el("span", { class: "cz-ok", "aria-hidden": "true" }, bitti ? (acik ? "▾" : "▸") : "")), ipucu),
    acik ? cagriAyrintisi(cagriAyrintilari.get(anahtar)) : null);
}

async function cagriAcKapa(anahtar) {
  if (acikCagrilar.delete(anahtar)) { ajanKaydi(); return; }
  if (!cagriAyrintilari.has(anahtar)) {
    const [is, no] = anahtar.split("/");
    try {
      cagriAyrintilari.set(anahtar, await api(`/api/is/${is}/cagri/${no}`));
    } catch (e) {
      cagriAyrintilari.set(anahtar, {
        yok: e.durum === 404
          ? "Bu çalıştırmanın istem ve cevapları artık sunucuda değil (panel yeniden başlatılmış ya da çok sayıda iş çalıştırılmış). Yeniden çalıştırınca görünür."
          : e.message,
      });
    }
  }
  acikCagrilar.add(anahtar);
  ajanKaydi();
}

const guzelJson = (metin) => {
  try { return JSON.stringify(JSON.parse(metin), null, 2); } catch (_) { return metin; }
};

function metinKutusu(baslik, metin, acik = true) {
  return el("details", { class: "metin-kutusu", open: acik },
    el("summary", {}, baslik), el("pre", { tabindex: "0" }, metin));
}

function cagriAyrintisi(c) {
  if (!c || c.yok) return el("div", { class: "cagri-ayrinti" }, el("div", { class: "kutu uyari" }, (c && c.yok) || "Ayrıntı yok"));
  const sistem = c.mesajlar.filter((m) => m.role === "system");
  const digerleri = c.mesajlar.filter((m) => m.role !== "system");
  return el("div", { class: "cagri-ayrinti" },
    el("div", { class: "cagri-sutunlari" },
      el("div", {}, digerleri.map((m, i) => metinKutusu(
        m.role === "assistant" ? "Modelin önceki cevabı" : i ? "Doğrulayıcının geri bildirimi" : "Modele sorulan",
        m.role === "assistant" ? guzelJson(m.content) : m.content))),
      el("div", {}, c.cevap != null ? metinKutusu("Modelin cevabı", guzelJson(c.cevap)) : el("div", { class: "kutu kotu" }, c.ozet || "Cevap gelmedi"))),
    sistem.map((m) => metinKutusu(`Sistem istemi (${sayi(m.content.length, 0)} karakter)`, m.content, false)),
    c.sema ? metinKutusu("Cevabın uyması gereken JSON şeması", JSON.stringify(c.sema, null, 2), false) : null);
}
