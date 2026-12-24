"use strict";
/* Program: pano (bütün hafta tek bakışta), haftalık tablolar, liste; analiz ve sadece LLM ile kıyas;
   CSV ve yazdırma. Hepsi `atamalar` listesinden çizilir: {ders_id, derslik_id, gun, saat}. */

const GORUNUM_ADLARI = { grup: "Sınıflar", hoca: "Hocalar", derslik: "Derslikler" };

function programOlaylari() {
  secimGrubu($("#duzen-secimi"), "duzen", (d) => { D.duzen = d; programKarti(); });
  secimGrubu($("#gorunum-secimi"), "gorunum", (g) => { D.gorunum = g; D.secili = "hepsi"; programKarti(); });
  $("#csv-dugme").addEventListener("click", csvIndir);
  $("#yazdir-dugme").addEventListener("click", yazdir);
}

// ==================================================================== ortak

function varlikListesi(tur) {
  const b = bolum();
  if (tur === "grup") return b.gruplar.map((g) => ({ id: g.id, ad: g.ad, alt: `${g.ogrenci_sayisi} öğrenci · haftada ${g.saat} saat` }));
  if (tur === "hoca") return b.hocalar.map((h) => ({ id: h.id, ad: h.ad, alt: `haftada ${h.saat} saat` }));
  return b.derslikler.map((r) => ({ id: r.id, ad: r.ad, alt: `${r.tur === "lab" ? "laboratuvar" : "sınıf"} · ${r.kapasite} kişilik` }));
}

function dersBilgisi() {
  const b = bolum();
  return {
    dersler: new Map(b.dersler.map((d, sira) => [d.id, { ...d, sira, renk: Math.round((360 * sira) / b.dersler.length) }])),
    hoca: new Map(b.hocalar.map((h) => [h.id, h.ad])),
    derslik: new Map(b.derslikler.map((r) => [r.id, r.ad])),
    grup: new Map(b.gruplar.map((g) => [g.id, g.ad])),
  };
}

function atamaVarligi(a, tur, dersler) {
  if (tur === "derslik") return a.derslik_id;
  const d = dersler.get(a.ders_id);
  if (!d) return null;
  return tur === "grup" ? d.grup_id : d.hoca_id;
}

// Aynı dersin aynı derslikte ardışık saatleri tek blok olur: {ders_id, derslik_id, gun, saat, sure}
function bloklar(atamalar) {
  const sirali = [...atamalar].sort((x, y) => x.ders_id.localeCompare(y.ders_id) || x.derslik_id.localeCompare(y.derslik_id)
    || x.gun.localeCompare(y.gun) || x.saat - y.saat);
  const liste = [];
  for (const a of sirali) {
    const s = liste[liste.length - 1];
    if (s && s.ders_id === a.ders_id && s.derslik_id === a.derslik_id && s.gun === a.gun && s.saat + s.sure === a.saat) s.sure++;
    else liste.push({ ...a, sure: 1 });
  }
  const gunSirasi = new Map(bolum().gunler.map((g, i) => [g, i]));
  return liste.sort((x, y) => gunSirasi.get(x.gun) - gunSirasi.get(y.gun) || x.saat - y.saat || x.ders_id.localeCompare(y.ders_id));
}

const saatAraligi = (b) => `${iki(b.saat)}:00–${iki(b.saat + b.sure)}:00`;

// Aynı saatte birden çok dersi olan sınıf/hoca/derslik kimlikleri
function cakisanVarliklar(atamalar, tur) {
  const { dersler } = dersBilgisi();
  const sayac = new Map();
  const cakisan = new Set();
  for (const a of atamalar) {
    const v = atamaVarligi(a, tur, dersler);
    if (v == null) continue;
    const anahtar = `${v}|${a.gun}|${a.saat}`;
    sayac.set(anahtar, (sayac.get(anahtar) || 0) + 1);
    if (sayac.get(anahtar) > 1) cakisan.add(v);
  }
  return cakisan;
}

// ==================================================================== program kartı

function programKarti() {
  const kart = $("#program-kart");
  kart.hidden = !(D.cozum && D.cozum.atamalar);
  if (kart.hidden) return;
  const atamalar = D.cozum.atamalar;
  secimIsaretle($("#duzen-secimi"), "duzen", D.duzen);
  secimIsaretle($("#gorunum-secimi"), "gorunum", D.gorunum);
  $("#varlik-secimi").hidden = D.duzen !== "tablo";
  degisimKutusu();
  const tasinan = tasinanYerler();
  const kap = $("#izgaralar");
  if (D.duzen === "pano") {
    doldur(kap, programPanosu(atamalar, D.gorunum, (id) => { D.duzen = "tablo"; D.secili = id; programKarti(); }, null, tasinan));
  } else if (D.duzen === "liste") {
    doldur(kap, programListesi(atamalar, D.gorunum, tasinan));
  } else {
    varliklar();
    doldur(kap, varlikListesi(D.gorunum).filter((v) => D.secili === "hepsi" || v.id === D.secili).map((v) => haftalikTablo(atamalar, D.gorunum, v, tasinan)));
  }
  vurgula(D.vurguKosul);
}

// ------------------------------------------------------------------ önceki programa göre ne değişti?

// {gun, saat, derslik_id} listesi → "Cuma 09:00–12:00, Salı 13:00–14:00"
const saatMetni = (yerler) => [...new Set(bloklar(yerler.map((y) => ({ ...y, ders_id: "", derslik_id: "" }))).map((b) => `${b.gun} ${saatAraligi(b)}`))].join(", ");

function derslikMetni(yerler, bilgi) {
  return [...new Set(yerler.map((y) => bilgi.derslik.get(y.derslik_id) || y.derslik_id))].join(", ");
}

function degisimKutusu() {
  const kutu = $("#degisim");
  const d = D.degisim;
  kutu.hidden = !d;
  if (!d) return;
  const n = d.dersler.length;
  const [baslik, not] = degisimMetni(d);
  const bilgi = dersBilgisi();
  const liste = n ? el("ul", {}, d.dersler.map((x) => degisimSatiri(x, bilgi))) : null;
  doldur(kutu,
    el("div", { class: "degisim-ust" },
      el("span", { class: "metin" }, el("b", {}, baslik), not),
      el("button", {
        type: "button", class: "dugme kucuk", disabled: D.mesgul || !D.oncekiProgram,
        title: d.korundu ? "Önceki programa bakmadan sıfırdan kurar; derslerin çoğu yer değiştirebilir" : "Önceki programdan en az uzaklaşan programı getirir",
        onclick: () => cozYeniden({ bastan: d.korundu, temel: D.oncekiProgram }),
      }, d.korundu ? "Baştan kur" : "Öncekini koru")),
    !d.korundu && n > 3 ? el("details", {}, el("summary", {}, "Yeri değişen dersler"), liste) : liste,
    d.korundu && n ? el("p", { class: "ikincil-metin kucuk" }, el("i", { class: "tasindi-isareti", "aria-hidden": "true" }), "Programda köşesi işaretli dersler yer değiştirenler.") : null);
}

// Başlık ve varsa ardından gelen cümle. Çözücü önce saati değişen, sonra yalnızca dersliği değişen ders
// sayısını azaltır; neyin kanıtlandığı buna göre yazılır (bir dersin saatini de değiştirmek, iki dersliği
// değiştirmekten daha az derse dokunabilirdi).
function degisimMetni(d) {
  const n = d.dersler.length;
  if (!d.korundu) {
    return [n ? `Program baştan kuruldu: önceki programdaki ${d.toplam_ders} dersin ${n} tanesi yer değiştirdi.`
      : "Program baştan kuruldu; öncekinin aynısı çıktı."];
  }
  if (!n) return ["Program aynı kaldı: önceki program bu koşulları da sağlıyor."];
  const [saati, dersligi] = [d.saati_degisen_ders, d.dersligi_degisen_ders];
  const ne = !dersligi ? `${n} ders yer değiştirdi, ${d.toplam_ders - n} ders yerinde kaldı.`
    : !saati ? `hiçbir dersin saati değişmedi, ${dersligi} dersin dersliği değişti.`
      : `${saati} dersin saati, ${dersligi} dersin yalnızca dersliği değişti; ${d.toplam_ders - n} ders yerinde kaldı.`;
  if (!d.kanitli) return [`Program önceki korunarak güncellendi: ${ne}`, " Daha azı da olabilir; çözücü süre sınırında kanıtlayamadı."];
  return [`Program en az değişiklikle güncellendi: ${ne}`, !dersligi ? " Daha az dersi değiştirerek olmuyor; çözücü bunu kanıtladı."
    : !saati ? " Saatlere dokunmadan daha az dersliği değiştirerek olmuyor; çözücü bunu kanıtladı."
      : " Daha az dersin saatini değiştirerek olmuyor; çözücü bunu kanıtladı."];
}

function degisimSatiri(x, bilgi) {
  const d = bilgi.dersler.get(x.ders_id);
  const [r0, r1] = [derslikMetni(x.eski, bilgi), derslikMetni(x.yeni, bilgi)];
  const satir = el("li", {}, el("b", {}, x.ders_id), ` ${d.ad}: `,
    x.tur === "derslik" ? `${r0} → ${r1} (${saatMetni(x.yeni)}, saati aynı)`
      : `${saatMetni(x.eski)} → ${saatMetni(x.yeni)}${r0 === r1 ? "" : ` (${r0} → ${r1})`}`);
  satir.addEventListener("mouseenter", () => vurgula({ kosul: { tip: "degisim" }, ilgili_dersler: [x.ders_id] }));
  satir.addEventListener("mouseleave", () => vurgula(null));
  return satir;
}

// Programda işaretlenecek yerler: ders → {yeni: geçtiği dilimler, eski: bıraktığı yer}. Baştan kurulan programda
// derslerin çoğu yer değiştirir, işaretlemek bir şey söylemez.
function tasinanYerler() {
  const d = D.degisim;
  if (!d || !d.korundu || !d.dersler.length) return null;
  const bilgi = dersBilgisi();
  return new Map(d.dersler.map((x) => [x.ders_id, {
    yeni: new Set(x.yeni.map((y) => `${y.gun}|${y.saat}`)),
    eski: `${saatMetni(x.eski)}, ${derslikMetni(x.eski, bilgi)}`,
  }]));
}

// Blok (ya da tek saat) yer değiştirdiyse dersin önceki yeri, değiştirmediyse null
function oncekiYeri(tasinan, blok) {
  const t = tasinan && tasinan.get(blok.ders_id);
  if (!t) return null;
  for (let s = blok.saat; s < blok.saat + (blok.sure || 1); s++) if (t.yeni.has(`${blok.gun}|${s}`)) return t.eski;
  return null;
}

function varliklar() {
  const liste = varlikListesi(D.gorunum);
  if (D.secili !== "hepsi" && !liste.some((v) => v.id === D.secili)) D.secili = "hepsi";
  const sec = (id) => { D.secili = id; programKarti(); };
  doldur($("#varlik-secimi"),
    el("button", { type: "button", "aria-pressed": String(D.secili === "hepsi"), onclick: () => sec("hepsi") }, "Hepsi"),
    liste.map((v) => el("button", {
      type: "button", "aria-pressed": String(D.secili === v.id), title: v.alt, onclick: () => sec(v.id),
    }, D.gorunum === "hoca" ? kisaHoca(v.ad) : v.ad)));
}

// ------------------------------------------------------------------ pano

// Satır: sınıf, hoca ya da derslik. Sütun: haftanın bütün saatleri. Çakışan dersler alt alta şeritlere ayrılır.
function programPanosu(atamalar, tur, secildi, secili = null, tasinan = null) {
  const b = bolum();
  const bilgi = dersBilgisi();
  const saatler = b.gunler.flatMap((g) => b.saatler.map((s) => ({ g, s })));
  const sutun = new Map(saatler.map((x, i) => [`${x.g}|${x.s}`, i + 1]));
  const n = b.saatler.length;
  const izStili = `grid-template-columns:repeat(${saatler.length}, minmax(0, 1fr))`;
  const satirlar = varlikListesi(tur).map((v) => {
    const kendi = bloklar(atamalar.filter((a) => atamaVarligi(a, tur, bilgi.dersler) === v.id));
    const serit = []; // her şeritte son dolu sütun
    const doluluk = new Map();
    const kutular = kendi.map((k) => {
      const bas = sutun.get(`${k.gun}|${k.saat}`);
      let i = serit.findIndex((son) => son < bas);
      if (i < 0) i = serit.push(0) - 1;
      serit[i] = bas + k.sure - 1;
      for (let x = bas; x < bas + k.sure; x++) doluluk.set(x, (doluluk.get(x) || 0) + 1);
      return panoKutusu(k, tur, bilgi, `grid-column:${bas} / span ${k.sure};grid-row:${i + 1}`, oncekiYeri(tasinan, k));
    });
    const cakisan = [...doluluk.values()].some((x) => x > 1);
    const ad = tur === "hoca" ? kisaHoca(v.ad) : v.ad;
    return el("div", { class: `pano-satir${cakisan ? " cakisan" : ""}${secili === v.id ? " secili" : ""}` },
      el("button", { type: "button", class: "pano-ad", title: `${v.ad} · ${v.alt}\nHaftalık tablosunu göster`, onclick: () => secildi(v.id) },
        el("span", {}, ad), cakisan ? el("span", { class: "uyari-isareti", title: "Aynı saatte birden çok ders var" }, "⚠") : null),
      el("div", { class: "pano-iz", style: `${izStili};grid-template-rows:repeat(${Math.max(1, serit.length)}, minmax(0, 1fr))` },
        saatler.map((x, i) => el("i", {
          class: `pano-hucre${i % n === 0 ? " gun-basi" : ""}${(doluluk.get(i + 1) || 0) > 1 ? " cakisma" : ""}`,
          style: `grid-column:${i + 1}`, dataset: { gun: x.g, saatler: String(x.s) },
        })),
        kutular));
  });
  return el("div", { class: "pano-kap" }, el("div", { class: `pano ${tur}`, role: "group", "aria-label": `Haftalık pano: ${GORUNUM_ADLARI[tur]}` },
    el("div", { class: "pano-satir pano-bas", "aria-hidden": "true" }, el("span"),
      el("div", { class: "pano-iz", style: izStili },
        b.gunler.map((g, i) => el("b", { class: "pano-gun", style: `grid-column:${i * n + 1} / span ${n}` }, g)),
        saatler.map((x, i) => el("span", { class: `pano-saat${i % n === 0 ? " gun-basi" : ""}` }, x.s)))),
    satirlar));
}

// Dar kutuda kod harfle rakamın arasından bölünebilsin: BMT301 → BMT / 301
function kodParcalari(kod) {
  return kod.split(/(?<=\D)(?=\d)/).flatMap((p, i) => (i ? [el("wbr"), p] : [p]));
}

function panoKutusu(k, tur, bilgi, stil, onceki) {
  const d = bilgi.dersler.get(k.ders_id);
  const derslik = bilgi.derslik.get(k.derslik_id) || k.derslik_id;
  const grup = d ? bilgi.grup.get(d.grup_id) : "";
  const hoca = d ? bilgi.hoca.get(d.hoca_id) : "";
  const alt = tur === "grup" ? derslik : grup;
  const kutu = el("div", {
    class: `ders${k.sure === 1 ? " dar" : ""}${d ? "" : " bilinmeyen"}${onceki ? " tasindi" : ""}`,
    style: `${stil};--h:${d ? d.renk : 0}`, dataset: { ders: k.ders_id }, tabindex: "0",
    "aria-label": `${k.gun} ${saatAraligi(k)}: ${k.ders_id} ${d ? d.ad : ""}, ${hoca}, ${grup}, ${derslik}${onceki ? `; önceki yeri ${onceki}` : ""}`,
  }, el("b", {}, kodParcalari(k.ders_id)), k.sure > 1 ? el("span", {}, alt) : null);
  kutu.addEventListener("pointerenter", () => dersiVurgula(k.ders_id, kutu));
  kutu.addEventListener("pointerleave", () => dersiVurgula(null, kutu));
  return ipucuBagla(kutu, `${k.ders_id} ${d ? d.ad : "(bölümde böyle bir ders yok)"}\n${k.gun} ${saatAraligi(k)}\n${derslik} · ${grup}\n${hoca}${onceki ? `\nÖnceki yeri: ${onceki}` : ""}`);
}

// Panoda bir dersin üstüne gelince aynı dersin öteki saatleri de belirir
function dersiVurgula(ders, kutu) {
  const pano = kutu.closest(".pano");
  if (!pano) return;
  pano.classList.toggle("vurgu-modu", Boolean(ders));
  for (const d of $$(".ders", pano)) d.classList.toggle("vurgu", d.dataset.ders === ders);
  if (!ders && D.vurguKosul) vurgula(D.vurguKosul);
}

// ------------------------------------------------------------------ haftalık tablo

function haftalikTablo(atamalar, tur, v, tasinan = null) {
  return el("section", { class: "haftalik" },
    el("div", { class: "izgara-baslik" }, el("h3", {}, `${v.ad} (${v.id})`), el("span", { class: "ikincil-metin kucuk" }, v.alt)),
    programIzgarasi(atamalar, tur, v.id, tasinan));
}

function programIzgarasi(atamalar, tur, id, tasinan) {
  const b = bolum();
  const bilgi = dersBilgisi();
  const hucre = new Map();
  for (const a of atamalar) {
    if (atamaVarligi(a, tur, bilgi.dersler) !== id) continue;
    const k = `${a.gun}|${a.saat}`;
    if (!hucre.has(k)) hucre.set(k, []);
    hucre.get(k).push(a);
  }
  // Tek dersli ardışık saatler tek hücrede birleşir
  const kapsanan = new Set();
  const blok = new Map();
  for (const g of b.gunler) {
    for (let si = 0; si < b.saatler.length; si++) {
      const k = `${g}|${b.saatler[si]}`;
      if (kapsanan.has(k)) continue;
      const liste = hucre.get(k) || [];
      const saatler = [b.saatler[si]];
      if (liste.length === 1) {
        while (si + saatler.length < b.saatler.length) {
          const s2 = b.saatler[si + saatler.length];
          const sonraki = hucre.get(`${g}|${s2}`) || [];
          if (sonraki.length === 1 && sonraki[0].ders_id === liste[0].ders_id && sonraki[0].derslik_id === liste[0].derslik_id) {
            kapsanan.add(`${g}|${s2}`);
            saatler.push(s2);
          } else break;
        }
      }
      blok.set(k, saatler);
    }
  }
  const govde = b.saatler.map((s) => el("tr", {},
    el("td", { class: "saat" }, `${iki(s)}:00–${iki(s + 1)}:00`),
    b.gunler.map((g) => {
      const k = `${g}|${s}`;
      if (kapsanan.has(k)) return null;
      const liste = hucre.get(k) || [];
      const saatler = blok.get(k) || [s];
      return el("td", {
        rowspan: saatler.length > 1 ? saatler.length : null,
        class: liste.length > 1 ? "cakisma" : null,
        title: liste.length > 1 ? `Çakışma: aynı saatte ${liste.length} ders` : null,
        dataset: { gun: g, saatler: saatler.join(",") },
      }, liste.map((a) => dersKutusu(a, tur, bilgi, oncekiYeri(tasinan, { ...a, sure: saatler.length }))));
    })));
  return el("div", { class: "izgara-kap" }, el("table", { class: "izgara" },
    el("thead", {}, el("tr", {}, el("th", { class: "saat-b" }, el("span", { class: "gizli" }, "Saat")), b.gunler.map((g) => el("th", {}, g)))),
    el("tbody", {}, govde)));
}

function dersKutusu(a, tur, bilgi, onceki) {
  const d = bilgi.dersler.get(a.ders_id);
  if (!d) {
    return el("div", { class: "ders bilinmeyen", dataset: { ders: a.ders_id }, title: "Bölümde böyle bir ders yok" },
      el("b", {}, a.ders_id), el("span", {}, `bilinmeyen ders · ${a.derslik_id}`));
  }
  const derslik = bilgi.derslik.get(a.derslik_id) || `${a.derslik_id} (bilinmeyen)`;
  const hoca = bilgi.hoca.get(d.hoca_id) || d.hoca_id;
  const grup = bilgi.grup.get(d.grup_id) || d.grup_id;
  const alt = tur === "grup" ? `${derslik} · ${kisaHoca(hoca)}`
    : tur === "hoca" ? `${grup} · ${derslik}` : `${grup} · ${kisaHoca(hoca)}`;
  return el("div", {
    class: `ders${onceki ? " tasindi" : ""}`, style: `--h:${d.renk}`, dataset: { ders: d.id },
    title: `${d.id} ${d.ad}\n${hoca}\n${grup} · ${derslik}${onceki ? `\nÖnceki yeri: ${onceki}` : ""}`,
  }, el("b", {}, `${d.id} ${d.ad}`), el("span", {}, alt));
}

// ------------------------------------------------------------------ liste

function programListesi(atamalar, tur, tasinan = null) {
  const bilgi = dersBilgisi();
  const hepsi = bloklar(atamalar);
  const satir = (k) => {
    const d = bilgi.dersler.get(k.ders_id) || {};
    const onceki = oncekiYeri(tasinan, k);
    return el("tr", { class: "ders-satiri", dataset: { ders: k.ders_id } },
      el("td", {}, k.gun), el("td", { class: "sayi" }, saatAraligi(k)),
      el("td", {}, el("span", { class: "renk-kare", style: `--h:${d.renk || 0}`, "aria-hidden": "true" }), `${k.ders_id} ${d.ad || ""}`,
        onceki ? [" ", el("span", { class: "rozet tercih", title: `Önceki yeri: ${onceki}` }, "yer değiştirdi")] : null),
      el("td", {}, bilgi.grup.get(d.grup_id) || ""), el("td", {}, bilgi.hoca.get(d.hoca_id) || ""),
      el("td", {}, bilgi.derslik.get(k.derslik_id) || k.derslik_id));
  };
  return el("div", { class: "tablo-kap" }, el("table", { class: "tablo program-listesi" },
    el("thead", {}, el("tr", {}, ["Gün", "Saat", "Ders", "Sınıf", "Hoca", "Derslik"].map((b, i) => el("th", { class: i === 1 ? "sayi" : null }, b)))),
    varlikListesi(tur).map((v) => {
      const kendi = hepsi.filter((k) => atamaVarligi(k, tur, bilgi.dersler) === v.id);
      return el("tbody", {}, el("tr", { class: "ara-baslik" }, el("td", { colspan: "6" }, el("b", {}, v.ad), " ",
        el("span", { class: "ikincil-metin kucuk" }, `${topla(kendi, (k) => k.sure)} saat, ${new Set(kendi.map((k) => k.gun)).size} gün`))),
      kendi.map(satir));
    })));
}

// Koşulun derslerini ve gün/saatlerini programda belirtir (yasak saatler taralı, zorunlu saatler yeşil)
function vurgula(k) {
  D.vurguKosul = k;
  const kap = $("#izgaralar");
  const ilgili = (k && k.ilgili_dersler) || [];
  const zaman = k && (k.kosul.tip === "zaman_yasak" || k.kosul.tip === "zaman_zorunlu");
  // Panoda saat işareti yalnızca koşulun hedefinin satırlarında görünür
  for (const x of [kap, ...$$(".pano", kap)]) x.classList.toggle("vurgu-modu", ilgili.length > 0);
  for (const d of $$("[data-ders]", kap)) d.classList.toggle("vurgu", ilgili.includes(d.dataset.ders));
  $("#vurgu-notu").textContent = !ilgili.length
    ? (D.duzen === "pano" ? "Kutunun üstüne gelince ayrıntısı, satır adına tıklayınca haftalık tablosu açılır." : "")
    : k.kosul.tip === "degisim" ? `Çerçeveli olan ${ilgili[0]}, yeni yerinde.`
    : k.kosul.tip === "zaman_yasak" ? "Çerçeveliler bu koşulun dersleri; taralı saatler yalnızca onlara yasak."
      : k.kosul.tip === "zaman_zorunlu" ? "Çerçeveliler bu koşulun dersleri; yalnızca yeşil saatlerde olabilirler."
        : "Çerçeveliler bu koşulun dersleri.";
  for (const h of $$("[data-gun]", kap)) {
    h.classList.remove("dilim-yasak", "dilim-zorunlu");
    if (!zaman) continue;
    const satir = h.closest(".pano-satir, .haftalik");
    if (satir && !$(".ders.vurgu", satir)) continue;
    const gunUyar = !k.kosul.gunler || k.kosul.gunler.includes(h.dataset.gun);
    const saatUyar = !k.kosul.saatler || h.dataset.saatler.split(",").some((s) => k.kosul.saatler.includes(Number(s)));
    if (gunUyar && saatUyar) h.classList.add(k.kosul.tip === "zaman_yasak" ? "dilim-yasak" : "dilim-zorunlu");
  }
}

// ------------------------------------------------------------------ dışa aktarma

function csvIndir() {
  if (!D.cozum || !D.cozum.atamalar) return;
  const bilgi = dersBilgisi();
  const grupSirasi = new Map(bolum().gruplar.map((g, i) => [g.id, i]));
  const satirlar = bloklar(D.cozum.atamalar).map((k) => ({ k, d: bilgi.dersler.get(k.ders_id) }))
    .sort((x, y) => grupSirasi.get(x.d.grup_id) - grupSirasi.get(y.d.grup_id))
    .map(({ k, d }) => [bilgi.grup.get(d.grup_id), k.gun, `${iki(k.saat)}:00`, `${iki(k.saat + k.sure)}:00`, k.sure,
      d.id, d.ad, bilgi.hoca.get(d.hoca_id), bilgi.derslik.get(k.derslik_id)]);
  const metin = [["Sınıf", "Gün", "Başlangıç", "Bitiş", "Saat", "Ders kodu", "Ders", "Hoca", "Derslik"], ...satirlar]
    .map((s) => s.map((x) => (/[;"\n]/.test(String(x)) ? `"${String(x).replace(/"/g, '""')}"` : x)).join(";")).join("\r\n");
  // Başındaki BOM ve noktalı virgül: Türkçe Excel dosyayı çift tıklamayla doğru açar
  dosyaIndir(`\ufeff${metin}\r\n`, `ders_programi_${zamanDamgasi()}.csv`, "text/csv;charset=utf-8");
  bildir("CSV indirildi (İndirilenler klasörü). Excel'de çift tıklayınca açılır.", "iyi");
}

function yazdir() {
  if (!D.cozum || !D.cozum.atamalar) return;
  doldur($("#yazdir-alani"),
    el("h1", {}, bolum().ad),
    el("p", {}, `Haftalık ders programı · ${GORUNUM_ADLARI[D.gorunum].toLocaleLowerCase("tr")} · ${new Date().toLocaleDateString("tr-TR")}`),
    varlikListesi(D.gorunum).map((v) => haftalikTablo(D.cozum.atamalar, D.gorunum, v)));
  document.body.classList.add("yaziciya");
  window.addEventListener("afterprint", () => {
    document.body.classList.remove("yaziciya");
    doldur($("#yazdir-alani"));
  }, { once: true });
  window.print();
}

// ==================================================================== program analizi

const KALITE_OLCUTLERI = [
  ["kalite_cezasi", "Kalite cezası", "yandaki üç ölçütün toplamı; çözücünün kalite aşaması bunu azaltır"],
  ["derslik_degisimi", "Derslik değişimi", "bir dersin kullandığı her ek derslik"],
  ["parcali_gun", "Parçalı gün", "dersin aynı gündeki her ek bloğu (9–10 ve 14–15 gibi)"],
  ["tek_saatlik_parca", "Tek saatlik parça", "iki yanı da boş olan tek ders saati"],
  ["grup_boslugu", "Sınıf boşluğu", "sınıfın aynı günkü iki dersi arasındaki boş saatler; çözücü bunu azaltmaya çalışmaz"],
  ["grup_en_yogun_gun", "En yoğun gün", "bir sınıfın bir gündeki en çok ders saati; çözücü bunu azaltmaya çalışmaz"],
];

function analizSekmesi() {
  const kap = $("#g-analiz");
  const c = D.cozum;
  if (!c || !c.atamalar) {
    doldur(kap, el("div", { class: "kart" }, el("h2", { class: "kart-baslik" }, "Program analizi"),
      el("p", { class: "ikincil-metin" }, "Program kurulamadığı için analiz edilecek bir şey yok. Çelişen koşullardan birini kapatın, tercihe çevirin ya da bir uzlaşma önerisini uygulayın.")));
    return;
  }
  const b = bolum();
  const { dersler } = dersBilgisi();
  const say = (uyar) => c.atamalar.filter(uyar).length;
  const gunluk = (tur) => varlikListesi(tur).map((v) => {
    const degerler = b.gunler.map((g) => say((a) => a.gun === g && atamaVarligi(a, tur, dersler) === v.id));
    return { ad: tur === "hoca" ? kisaHoca(v.ad) : v.ad, ipucu: `${v.ad} · ${v.alt}`, degerler, toplam: topla(degerler, (x) => x) };
  });
  const dilim = b.gunler.length * b.saatler.length;
  const kisaGun = b.gunler.map((g) => (g === "Pazartesi" ? "Pzt" : g.slice(0, 3)));
  const saatler = b.saatler.map((s) => ({
    ad: `${iki(s)}:00`, ipucu: `${iki(s)}:00–${iki(s + 1)}:00`, degerler: b.gunler.map((g) => say((a) => a.gun === g && a.saat === s)),
  }));
  const gunSayisi = b.saatler.length;
  doldur(kap,
    el("div", { class: "olcut-satiri" }, KALITE_OLCUTLERI.map(([alan, ad, aciklama]) => el("div", { class: `olcut${alan === "kalite_cezasi" ? " ana" : ""}` },
      el("div", { class: "etiket" }, ad),
      el("div", { class: "deger" }, String(c.kalite[alan]), alan === "grup_en_yogun_gun" ? el("small", {}, " saat") : null),
      el("div", { class: "alt" }, aciklama)))),
    el("p", { class: "ikincil-metin kucuk aciklama" }, `Hepsinde düşük iyi. Sayılar programdan yeniden hesaplanır (planlayici/degerlendirme/kalite.py)${c.kalite_cezasi == null ? "; bu programda kalite aşaması kapalıydı" : ""}.`),
    el("div", { class: "isi-izgara" },
      isiTablosu("Sınıfların günlük yükü", "Günde kaç saat ders var? 0, o gün okula gelinmediğini gösterir.", kisaGun, gunluk("grup"), gunSayisi, "saat", "Hafta"),
      isiTablosu("Haftanın yoğunluğu", "Aynı anda işlenen ders sayısı.", kisaGun, saatler, Math.max(1, ...saatler.flatMap((s) => s.degerler)), "ders"),
      isiTablosu("Hocaların günlük yükü", "Günde kaç saat ders veriyor?", kisaGun, gunluk("hoca"), gunSayisi, "saat", "Hafta"),
      isiTablosu("Dersliklerin doluluğu", `Günde kaç saat dolu? Son sütun ${dilim} saatlik haftanın yüzdesi.`, kisaGun,
        gunluk("derslik").map((s) => ({ ...s, toplam: `%${Math.round((100 * s.toplam) / dilim)}` })), gunSayisi, "saat", "Doluluk")));
}

const ISI_SEVIYESI = 6;

function isiTablosu(baslik, aciklama, sutunlar, satirlar, enCok, birim, toplamBasligi) {
  const seviye = (x) => (x ? Math.min(ISI_SEVIYESI, Math.max(1, Math.round((ISI_SEVIYESI * x) / enCok))) : 0);
  return el("div", { class: "kart" },
    el("h2", { class: "kart-baslik" }, baslik),
    el("p", { class: "ikincil-metin kucuk" }, aciklama),
    el("div", { class: "tablo-kap" }, el("table", { class: "isi" },
      el("thead", {}, el("tr", {}, el("th"), sutunlar.map((s) => el("th", {}, s)), toplamBasligi ? el("th", { class: "toplam" }, toplamBasligi) : null)),
      el("tbody", {}, satirlar.map((s) => el("tr", {},
        el("th", { scope: "row", title: s.ipucu }, s.ad),
        s.degerler.map((x, i) => ipucuBagla(el("td", { class: `isi-${seviye(x)}` }, String(x)), `${s.ipucu}, ${sutunlar[i]}\n${x} ${birim}`)),
        toplamBasligi ? el("td", { class: "toplam" }, String(s.toplam)) : null))))),
    el("div", { class: "isi-olcek", "aria-hidden": "true" }, "0", [1, 2, 3, 4, 5, 6].map((i) => el("i", { class: `isi-${i}` })), `${enCok} ${birim}`));
}

// ==================================================================== kıyas: sadece LLM

function kiyasiBaslat() {
  isBaslat("/api/kiyas", {
    bolum: D.bolumNo, istekler: D.istekler, kosullar: D.gonderilen.map((i) => D.kosullar[i].kosul), model: $("#model").value,
    kayit_hizinda: $("#kayit-hizi").checked,
  });
}

function kiyasBitti(is) {
  if (!D.cozum) return;
  D.kiyas = is.sonuc.kiyas;
  D.kiyasGorunum = null;
  D.izler.push(izOzeti(is));
  hepsiniGoster();
}

function kiyasSekmesi() {
  const kap = $("#g-kiyas");
  const k = D.kiyas;
  const suren = D.canli && D.canli.tur === "kiyas" ? D.canli : null;
  $("#alt-kiyas").textContent = k && k.temel_ihlaller.length ? `Kıyas (${k.temel_ihlaller.length} ihlal)` : "Kıyas";
  if (!k || suren) {
    doldur(kap, el("div", { class: "kart" },
      el("h2", { class: "kart-baslik" }, "Programı yalnızca LLM yazsaydı?"),
      el("p", { class: "aciklama" }, "Aynı model aynı istekleri ve bölüm verisini alır, programı çözücü olmadan tek başına yazar. Sonra zincirin programını sınayan denetleyici onu da sınar: çakışma, kapasite, ders saati ve koşullar."),
      suren ? el("p", { class: "calisiyor-notu", role: "status" }, `${suren.girdi.model} programı yazıyor… ${sn(suren.gecen_sn)}`)
        : D.istekler.length
          ? el("div", { class: "dugmeler satir" }, el("button", {
            type: "button", class: "dugme birincil", disabled: D.mesgul || !llmHazir(), onclick: kiyasiBaslat,
          }, "Kıyası şimdi çalıştır"), llmHazir() ? null : el("span", { class: "ikincil-metin kucuk" }, "LLM kapalı olduğu için çalıştırılamıyor."))
          : el("p", { class: "ikincil-metin" }, "Bu sonuç isteklerden değil elle kurulan koşullardan geldi; kıyas için istek metni gerekir.")));
    return;
  }
  doldur(kap, el("div", { class: "kart" },
    el("div", { class: "kart-ust" }, el("h2", { class: "kart-baslik" }, "Aynı istekler, iki yöntem"),
      el("button", { type: "button", class: "dugme kucuk hayalet", disabled: D.mesgul || !llmHazir(), onclick: kiyasiBaslat }, "Yeniden çalıştır")),
    kiyasTablosu(k),
    el("p", { class: "ikincil-metin kucuk" }, "Tek bir çalıştırma; ölçüm değil. Bütün senaryolardaki sonuç Deney sonuçları sekmesinde.")),
  kiyasProgrami(k));
}

function kiyasTablosu(k) {
  const c = D.cozum;
  const okuma = okumalar(D.izler);
  const kiyasIzi = [...D.izler].reverse().find((i) => i.cagrilar.some((x) => x.ajan === "sadece_llm"));
  const kiyasCagrisi = kiyasIzi && kiyasIzi.cagrilar.find((x) => x.ajan === "sadece_llm");
  const zincirCagrilari = okuma.flatMap((i) => i.cagrilar).filter((x) => x.ajan !== "sadece_llm");
  const zincirSuresi = topla(zincirCagrilari, cagriSuresi) + (c.sure_sn || 0);
  const iyi = (x) => el("span", { class: "saglandi" }, `✓ ${x}`);
  const kotu = (x) => el("span", { class: "saglanmadi" }, `✗ ${x}`);
  const saglanan = (liste) => (liste ? `${liste.filter(Boolean).length} / ${liste.length}` : "–");
  const cozumsuz = c.durum === "cozumsuz";
  const satirlar = [
    ["Sonuç",
      c.atamalar ? (c.gecerli ? iyi("geçerli program") : kotu("geçersiz program")) : cozumsuz ? iyi("çözüm yok dedi, nedenini buldu") : kotu("süre doldu"),
      k.atamalar ? (k.gecerli ? iyi("geçerli program") : kotu("geçersiz program")) : k.cozum_yok_dedi ? (cozumsuz ? iyi("“çözüm yok” dedi") : kotu("“çözüm yok” dedi, oysa çözüm var")) : kotu("program vermedi")],
    ["Yerleşen ders saati", c.atamalar ? `${c.atamalar.length} / ${k.gereken_saat}` : "–", k.atamalar ? `${k.atama_sayisi} / ${k.gereken_saat}` : "–"],
    ["Temel kural ihlali", c.atamalar ? String(c.temel_ihlaller.length) : "–", k.atamalar ? String(k.temel_ihlaller.length) : "–"],
    ["Sağlanan koşul", saglanan(c.kosul_sonuclari), saglanan(k.kosul_sonuclari)],
    ["LLM çağrısı", String(zincirCagrilari.length), kiyasCagrisi ? "1" : "–"],
    ["Süre", sn(zincirSuresi), kiyasCagrisi ? sn(cagriSuresi(kiyasCagrisi)) : "–"],
  ];
  return el("div", { class: "tablo-kap" }, el("table", { class: "tablo kiyas-tablosu" },
    el("thead", {}, el("tr", {}, el("th"), el("th", {}, "Zincir: LLM ajanları + çözücü"), el("th", {}, "Sadece LLM"))),
    el("tbody", {}, satirlar.map(([ad, x, y]) => el("tr", {}, el("th", { scope: "row" }, ad), el("td", {}, x), el("td", {}, y))))));
}

function kiyasProgrami(k) {
  if (!k.atamalar) {
    return el("div", { class: "kart" }, el("h2", { class: "kart-baslik" }, "Sadece LLM'in cevabı"),
      el("p", {}, k.cozum_yok_dedi ? `“Çözüm yok” dedi. ${k.aciklama || ""}` : `Program vermedi: ${k.hata || "bilinmeyen hata"}`),
      k.cozum_yok_dedi ? el("p", { class: "ikincil-metin kucuk" }, "Gerekçeyi LLM yazdı; doğruluğu denetlenmedi. Zincirde çelişkiyi çözücü bulur.") : null);
  }
  const turler = Object.keys(GORUNUM_ADLARI);
  const cakisan = Object.fromEntries(turler.map((t) => [t, cakisanVarliklar(k.atamalar, t)]));
  if (!D.kiyasGorunum) {
    // Yeni kıyas sonucunda ilk çakışma kendiliğinden gösterilir
    const ilk = turler.find((t) => cakisan[t].size);
    D.kiyasGorunum = ilk || "grup";
    D.kiyasSecili = ilk ? [...cakisan[ilk]][0] : null;
  }
  const tur = D.kiyasGorunum;
  const secili = varlikListesi(tur).find((v) => v.id === D.kiyasSecili);
  const ihlal = k.temel_ihlaller.length;
  return el("div", { class: "kart" },
    el("div", { class: "kart-ust" }, el("h2", { class: "kart-baslik" }, "Sadece LLM'in programı"),
      el("div", { class: "secim kucuk", role: "radiogroup", "aria-label": "Kıyas görünümü" }, turler.map((t) => el("button", {
        type: "button", role: "radio", "aria-checked": String(tur === t),
        title: cakisan[t].size ? `${cakisan[t].size} tanesinde çakışma var` : "Çakışma yok",
        onclick: () => { D.kiyasGorunum = t; D.kiyasSecili = [...cakisan[t]][0] || null; kiyasSekmesi(); },
      }, GORUNUM_ADLARI[t] + (cakisan[t].size ? ` ⚠ ${cakisan[t].size}` : ""))))),
    ihlal ? el("details", { class: "ihlal-kutusu", open: true },
      el("summary", {}, `${ihlal} temel kural ihlali`),
      el("ul", { class: "ihlaller" }, k.temel_ihlaller.slice(0, 15).map((m) => el("li", {}, m)),
        ihlal > 15 ? el("li", { class: "ikincil-metin" }, `… ve ${ihlal - 15} ihlal daha`) : null)) : null,
    programPanosu(k.atamalar, tur, (id) => { D.kiyasSecili = D.kiyasSecili === id ? null : id; kiyasSekmesi(); }, D.kiyasSecili),
    el("p", { class: "ikincil-metin kucuk" }, "⚠ işaretli satırlarda aynı saate birden çok ders konmuş. Satır adına tıklayınca haftalık tablosu açılır."),
    secili ? haftalikTablo(k.atamalar, tur, secili) : null);
}
