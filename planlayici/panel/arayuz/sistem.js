"use strict";
/* Tema, kurulum denetimi, yerel modeller (Sistem sekmesi) ve ajanların istemleri (Nasıl çalışır sekmesi). */

// ==================================================================== tema

const TEMA_ANAHTARI = "planlayici-tema";
const SISTEM_KOYU = window.matchMedia("(prefers-color-scheme: dark)");
const TEMALAR = {
  sistem: { ad: "sistemle aynı", simge: "M4 5h16v11H4zM9 20h6M12 16v4" },
  acik: { ad: "açık", simge: "M12 7a5 5 0 1 0 0 10a5 5 0 0 0 0-10zM12 4V2M12 22v-2M4 12H2M22 12h-2M5.6 5.6L4.2 4.2M19.8 19.8l-1.4-1.4M5.6 18.4l-1.4 1.4M19.8 4.2l-1.4 1.4" },
  koyu: { ad: "koyu", simge: "M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" },
};
let temaSecimi = "sistem";

function simge(yol) {
  const ad = "http://www.w3.org/2000/svg";
  const s = document.createElementNS(ad, "svg");
  s.setAttribute("viewBox", "0 0 24 24");
  s.setAttribute("aria-hidden", "true");
  const p = document.createElementNS(ad, "path");
  p.setAttribute("d", yol);
  s.append(p);
  return s;
}

function temayiUygula() {
  const koyu = temaSecimi === "koyu" || (temaSecimi === "sistem" && SISTEM_KOYU.matches);
  document.documentElement.dataset.tema = koyu ? "koyu" : "acik";
  const d = $("#tema-dugme");
  doldur(d, simge(TEMALAR[temaSecimi].simge));
  d.title = `Tema: ${TEMALAR[temaSecimi].ad}`;
  d.setAttribute("aria-label", `Tema: ${TEMALAR[temaSecimi].ad}. Değiştir`);
}

function temayiKur() {
  try { temaSecimi = localStorage.getItem(TEMA_ANAHTARI) || "sistem"; } catch (_) { /* gizli kip */ }
  if (!TEMALAR[temaSecimi]) temaSecimi = "sistem";
  SISTEM_KOYU.addEventListener("change", temayiUygula);
  $("#tema-dugme").addEventListener("click", () => {
    // İlk tıklama görünümü gerçekten değiştirsin: sistem koyuysa önce açık, açıksa önce koyu
    const sira = SISTEM_KOYU.matches ? ["sistem", "acik", "koyu"] : ["sistem", "koyu", "acik"];
    temaSecimi = sira[(sira.indexOf(temaSecimi) + 1) % sira.length];
    try {
      if (temaSecimi === "sistem") localStorage.removeItem(TEMA_ANAHTARI);
      else localStorage.setItem(TEMA_ANAHTARI, temaSecimi);
    } catch (_) { /* gizli kip: seçim bu sayfada kalır */ }
    temayiUygula();
  });
  temayiUygula();
}

// ==================================================================== kurulum denetimi

let denetimYapildi = false;

function sistemOlaylari() {
  $("#denetle-dugme").addEventListener("click", denetle);
}

function sistemSekmesiAcildi() {
  modelleriGoster();
  if (!denetimYapildi) denetle();
}

const BULGU_SIMGESI = { tamam: "✓", bilgi: "i", uyari: "!", hata: "✕" };

async function denetle() {
  const d = $("#denetle-dugme");
  const ozet = $("#denetim-ozeti");
  denetimYapildi = true;
  d.disabled = true;
  doldur(ozet, el("p", { class: "calisiyor-notu", role: "status" }, "Denetleniyor…"));
  try {
    const k = await api("/api/kontrol");
    const [sinif, metin] = k.hata ? ["kotu", `${k.hata} hata${k.uyari ? `, ${k.uyari} uyarı` : ""} var`]
      : k.uyari ? ["uyari", `Çalışır; ${k.uyari} uyarı var`] : ["iyi", "Her şey tamam"];
    doldur(ozet, el("div", { class: `kutu ${sinif}`, role: "status" }, metin, el("span", { class: "ikincil-metin kucuk" }, ` (${sn(k.sure_sn)})`)));
    doldur($("#bulgular"), k.bulgular.map((b) => el("li", { class: b.durum },
      el("span", { class: "ikon", role: "img", "aria-label": b.durum }, BULGU_SIMGESI[b.durum] || ""),
      el("div", {}, el("b", {}, b.baslik),
        b.ayrinti ? el("div", { class: "ikincil-metin" }, b.ayrinti) : null,
        b.cozum ? el("div", { class: "cozum" }, b.cozum) : null))));
  } catch (e) {
    denetimYapildi = false;
    doldur(ozet, el("div", { class: "kutu kotu", role: "alert" }, e.message));
  } finally {
    d.disabled = false;
  }
}

// ==================================================================== yerel modeller

function modelleriGoster() {
  const kap = $("#modeller");
  const llm = D.llm;
  if (!llm || !llm.ulasilabilir) {
    doldur(kap, el("div", { class: "kutu uyari" }, (llm && llm.hata) || "LLM sunucusuna ulaşılamadı."),
      el("div", { class: "dugmeler satir" }, el("button", { type: "button", class: "dugme kucuk", onclick: llmYenile }, "Yeniden dene")));
    return;
  }
  if (kayittanMi()) {
    doldur(kap, el("p", {}, `Panel kayıttan oynatıyor: model çalışmıyor, ${llm.kayit.modeller.join(", ")} modelinin `
      + `kaydedilmiş ${llm.kayit.kayit_sayisi} cevabı kullanılıyor.`));
    return;
  }
  const yuklu = new Map((llm.yuklu || []).map((m) => [m.ad, m]));
  const gb = (D.durum && D.durum.model_gb) || {};
  const secili = $("#model").value;
  doldur(kap,
    el("div", { class: "tablo-kap" }, el("table", { class: "tablo model-tablosu" },
      el("thead", {}, el("tr", {}, el("th", {}, "Model"), el("th", { class: "sayi" }, "Bellek"), el("th", {}, "Şu an"), el("th", {}, el("span", { class: "gizli" }, "Eylem")))),
      el("tbody", {}, llm.modeller.map((ad) => {
        const m = yuklu.get(ad);
        return el("tr", {},
          el("td", {}, el("code", {}, ad), ad === secili ? [" ", el("span", { class: "rozet tercih" }, "seçili")] : null),
          el("td", { class: "sayi" }, gb[ad] ? `${sayi(gb[ad][1], 1)} GB` : "–"),
          el("td", {}, m ? el("span", { class: "saglandi" }, "✓ bellekte") : el("span", { class: "bekliyor" }, "bellekte değil"),
            m ? el("div", { class: "ikincil-metin kucuk" }, [m.gpu_yuzde != null ? `GPU %${m.gpu_yuzde}` : null, m.baglam ? `bağlam ${m.baglam}` : null].filter(Boolean).join(", ")) : null),
          el("td", {}, m
            ? el("button", { type: "button", class: "dugme kucuk hayalet", disabled: D.mesgul, onclick: async () => { await modelBosalt(ad); llmYenile(); } }, "Boşalt")
            : el("button", { type: "button", class: "dugme kucuk hayalet", disabled: D.mesgul, onclick: (e) => modeliIsit(e, ad) }, "Yükle")));
      })))),
    el("p", { class: "ikincil-metin kucuk" }, "Bellek: 8192 token bağlamla ekran kartında kapladığı yer (RTX 5070 Ti'de ölçüldü). "
      + "Karta sığmayan model işlemcide de çalışır ama çok yavaşlar. Aynı anda tek model yüklü kalsın."));
}

// ==================================================================== ajanların istemleri

const istemOnbellek = new Map();
let istemBolumNo = null;

async function istemleriGoster(no = istemBolumNo || D.bolumNo) {
  istemBolumNo = no;
  const secim = $("#istem-bolum-secimi");
  if (!secim.children.length) {
    doldur(secim, D.durum.bolumler.map((b) => el("button", {
      type: "button", role: "radio", title: b.ad, dataset: { ibolum: b.no }, onclick: () => istemleriGoster(b.no),
    }, bolumAdi(b))));
  }
  secimIsaretle(secim, "ibolum", no);
  const kap = $("#istemler");
  if (!istemOnbellek.has(no)) {
    try {
      istemOnbellek.set(no, await api(`/api/istemler/${no}`));
    } catch (e) {
      doldur(kap, el("div", { class: "kutu kotu" }, e.message));
      return;
    }
  }
  if (no !== istemBolumNo) return;
  const acik = new Set($$("details[open][data-ajan]", kap).map((x) => x.dataset.ajan));
  doldur(kap, istemOnbellek.get(no).map((i) => el("details", { class: "istem", dataset: { ajan: i.ajan }, open: acik.has(i.ajan) },
    el("summary", {}, el("i", { class: "renk", dataset: { ajan: i.ajan }, "aria-hidden": "true" }), el("b", {}, AJANLAR[i.ajan].ad),
      el("span", { class: "ikincil-metin kucuk" }, `${AJANLAR[i.ajan].is} · ${sayi(i.istem.length, 0)} karakter`)),
    el("pre", { tabindex: "0" }, i.istem),
    metinKutusu("Cevabın uyması gereken JSON şeması", JSON.stringify(i.sema, null, 2), false))));
}
