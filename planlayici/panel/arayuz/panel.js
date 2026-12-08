"use strict";
/* Ders Programı Planlayıcı · Panel arayüzü.
   Ek kütüphane yok. Veri /api/* uç noktalarından gelir (planlayici/panel/sunucu.py).
   Dinamik metinler yalnızca textContent ile yazılır. */

// ==================================================================== yardımcılar

const $ = (s, k = document) => k.querySelector(s);
const $$ = (s, k = document) => Array.from(k.querySelectorAll(s));

function el(etiket, oz = {}, ...cocuklar) {
  const e = document.createElement(etiket);
  for (const [ad, deger] of Object.entries(oz || {})) {
    if (deger === undefined || deger === null || deger === false) continue;
    if (ad === "class") e.className = deger;
    else if (ad === "text") e.textContent = deger;
    else if (ad === "dataset") Object.assign(e.dataset, deger);
    else if (ad.startsWith("on") && typeof deger === "function") e.addEventListener(ad.slice(2), deger);
    else if (deger === true) e.setAttribute(ad, "");
    else e.setAttribute(ad, String(deger));
  }
  for (const c of cocuklar.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    e.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return e;
}

function doldur(kap, ...cocuklar) {
  kap.replaceChildren(...cocuklar.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
}

function sayi(x, basamak = 2) {
  if (x === null || x === undefined || Number.isNaN(x)) return "–";
  return Number(x).toLocaleString("tr-TR", { minimumFractionDigits: basamak, maximumFractionDigits: basamak });
}
const virgul = (s) => String(s).replace(/\./g, ",");
const sn = (x) => (x === null || x === undefined ? "" : `${sayi(x, 1)} sn`);
const iki = (n) => String(n).padStart(2, "0");
const bekle = (ms) => new Promise((r) => setTimeout(r, ms));
const kisaHoca = (ad) => ad.replace(/^((Prof|Doç|Dr|Öğr|Arş|Gör)\.\s*|Üyesi\s+)+/u, "");

async function api(yol, govde) {
  const ayar = govde === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(govde),
  };
  let yanit;
  try {
    yanit = await fetch(yol, ayar);
  } catch (_) {
    throw new Error("Panel sunucusuna ulaşılamadı. Paneli başlatan komut penceresi kapandı mı?");
  }
  const tur = yanit.headers.get("Content-Type") || "";
  if (!yanit.ok) {
    let mesaj = `HTTP ${yanit.status}`;
    if (tur.includes("json")) {
      try { mesaj = (await yanit.json()).hata || mesaj; } catch (_) { /* gövde okunamadı */ }
    }
    const hata = new Error(mesaj);
    hata.durum = yanit.status;
    throw hata;
  }
  return tur.includes("json") ? yanit.json() : yanit;
}

function bildir(mesaj, tur = "bilgi", sure = 4500) {
  const b = el("div", { class: `bildirim ${tur}`, role: tur === "kotu" ? "alert" : "status" }, mesaj);
  $("#bildirimler").append(b);
  setTimeout(() => b.remove(), sure);
}

// ==================================================================== durum

const D = {
  durum: null,
  llm: null,
  bolumler: {},
  senaryolar: [],
  bolumNo: 1,
  veriBolumNo: null,
  kosullar: [],        // {kosul, aciklama, ilgili_dersler, etkin, kaynak: llm|altin|elle, istek_no}
  gonderilen: [],      // son çözüme giden koşulların D.kosullar içindeki sıraları
  cozum: null,
  cozumGuncel: false,
  cozSayaci: 0,
  cozHatasi: null,
  uzlasma: null,
  uzlasmaImzasi: null,
  kiyas: null,
  uyarilar: [],
  istekBilgileri: [],
  istekler: [],
  kip: "",
  duzenlendi: false,  // sonuç geldikten sonra koşullar elle değişti mi
  kullanim: null,
  gorunum: "grup",
  secili: "hepsi",
  kiyasGorunum: null,
  kiyasSecili: null,
  vurguKosul: null,
  mesgul: false,
  form: null,
  sonuc: null,
  sonuclarYuklendi: false,
  ayar: {},
};

const AYAR_ANAHTARI = "planlayici-panel";

function ayarlariYukle() {
  try { D.ayar = JSON.parse(localStorage.getItem(AYAR_ANAHTARI) || "{}"); } catch (_) { D.ayar = {}; }
  if (D.ayar.bolumNo === 1 || D.ayar.bolumNo === 2) D.bolumNo = D.ayar.bolumNo;
  for (const [id, anahtar] of [["#oz-kontrol", "ozKontrol"], ["#kalite", "kalite"], ["#kiyas", "kiyas"]]) {
    if (typeof D.ayar[anahtar] === "boolean") $(id).checked = D.ayar[anahtar];
  }
}

function ayarKaydet() {
  D.ayar.bolumNo = D.bolumNo;
  D.ayar[`istekler${D.bolumNo}`] = $("#istekler").value;
  if ($("#model").value) D.ayar.model = $("#model").value;
  D.ayar.ozKontrol = $("#oz-kontrol").checked;
  D.ayar.kalite = $("#kalite").checked;
  D.ayar.kiyas = $("#kiyas").checked;
  try { localStorage.setItem(AYAR_ANAHTARI, JSON.stringify(D.ayar)); } catch (_) { /* gizli kip */ }
}

const bolum = (no = D.bolumNo) => D.bolumler[no];
const senaryo = () => D.senaryolar.find((s) => s.id === $("#senaryo").value) || null;
const imza = () => JSON.stringify(D.gonderilen.map((i) => D.kosullar[i].kosul));
const etkinSiralar = () => D.kosullar.map((k, i) => (k.etkin ? i : -1)).filter((i) => i >= 0);

// ==================================================================== başlangıç

async function basla() {
  ayarlariYukle();
  try {
    const [durum, senaryolar, b1, b2] = await Promise.all([
      api("/api/durum"), api("/api/senaryolar"), api("/api/bolum/1"), api("/api/bolum/2"),
    ]);
    D.durum = durum;
    D.senaryolar = senaryolar;
    D.bolumler = { 1: b1, 2: b2 };
  } catch (e) {
    $("#bos-durum").prepend(el("div", { class: "kutu kotu" }, `Panel verisi yüklenemedi: ${e.message}`));
    return;
  }
  bolumSecimleriniKur();
  olaylariBagla();
  bolumDegisti(D.bolumNo, false);
  llmGoster(D.durum.llm);
  sekmeleriKur();
}

document.addEventListener("DOMContentLoaded", basla);

function sekmeleriKur() {
  const dugmeler = $$(".sekmeler [role=tab]");
  const sec = (d, odak = false) => {
    for (const x of dugmeler) {
      const secili = x === d;
      x.setAttribute("aria-selected", String(secili));
      x.tabIndex = secili ? 0 : -1;
      $("#" + x.getAttribute("aria-controls")).hidden = !secili;
    }
    if (odak) d.focus();
    const ad = d.dataset.sekme;
    if (ad === "sonuclar" && !D.sonuclarYuklendi) sonuclariYukle();
    if (ad === "veri") veriGoster();
    history.replaceState(null, "", "#" + ad);
  };
  dugmeler.forEach((d, i) => {
    d.addEventListener("click", () => sec(d));
    d.addEventListener("keydown", (e) => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      const j = (i + (e.key === "ArrowRight" ? 1 : -1) + dugmeler.length) % dugmeler.length;
      sec(dugmeler[j], true);
    });
  });
  const ilk = dugmeler.find((d) => "#" + d.dataset.sekme === location.hash);
  if (ilk) sec(ilk);
}

function olaylariBagla() {
  $("#senaryo").addEventListener("change", senaryoSecildi);
  $("#istekler").addEventListener("input", ayarKaydet);
  $("#istekler").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); planla(); }
  });
  $("#model").addEventListener("change", () => { ayarKaydet(); llmGoster(D.llm); });
  $("#oz-kontrol").addEventListener("change", ayarKaydet);
  $("#kiyas").addEventListener("change", ayarKaydet);
  $("#kalite").addEventListener("change", () => { ayarKaydet(); if (D.cozum && !D.mesgul) cozYeniden(); });
  $("#planla-dugme").addEventListener("click", planla);
  $("#altin-dugme").addEventListener("click", altinCoz);
  $("#elle-dugme").addEventListener("click", elleKur);
  $("#kosul-ekle-dugme").addEventListener("click", () => (D.form && !$("#kosul-formu").hidden ? formuKapat() : formuAc()));
  $("#json-dugme").addEventListener("click", jsonGoster);
  $("#sayfa-dugme").addEventListener("click", sayfaIndir);
  $("#uzlas-dugme").addEventListener("click", uzlastir);
  $("#isit-dugme").addEventListener("click", modeliIsit);
  $("#bosalt-dugme").addEventListener("click", digerleriniBosalt);
  $("#llm-yenile").addEventListener("click", llmYenile);
  for (const d of $$("#gorunum-secimi [data-gorunum]")) {
    d.addEventListener("click", () => {
      D.gorunum = d.dataset.gorunum;
      D.secili = "hepsi";
      for (const x of $$("#gorunum-secimi [data-gorunum]")) x.setAttribute("aria-checked", String(x === d));
      varliklar();
      izgaralar();
    });
  }
  $("#etiket-secimi").addEventListener("change", sonuclariYukle);
  $("#olcut-secimi").addEventListener("change", sonuclariCiz);
  $("#sonuc-yenile").addEventListener("click", sonuclariYukle);
}

// ==================================================================== bölüm ve senaryo

function bolumAdi(b) {
  return b.kisa_ad.replace(" Mühendisliği", "");
}

function bolumSecimleriniKur() {
  doldur($("#bolum-secimi"), ...D.durum.bolumler.map((b) => el("button", {
    type: "button", role: "radio", "aria-checked": String(b.no === D.bolumNo), title: b.ad,
    dataset: { bolum: b.no }, onclick: () => bolumDegisti(b.no, true),
  }, bolumAdi(b))));
  doldur($("#veri-bolum-secimi"), ...D.durum.bolumler.map((b) => el("button", {
    type: "button", role: "radio", "aria-checked": "false", title: b.ad,
    dataset: { veriBolum: b.no }, onclick: () => { D.veriBolumNo = b.no; veriGoster(); },
  }, bolumAdi(b))));
}

function bolumDegisti(no, kullanici) {
  if (D.mesgul) { bildir("Bir LLM işi sürüyor; bitince bölüm değiştirebilirsiniz.", "kotu"); return; }
  if (kullanici && no === D.bolumNo) return;
  if (kullanici) ayarKaydet();
  D.bolumNo = no;
  for (const b of $$("#bolum-secimi [data-bolum]")) b.setAttribute("aria-checked", String(Number(b.dataset.bolum) === no));
  $("#istekler").value = D.ayar[`istekler${no}`] ?? "";
  senaryoListesi();
  orneklerGoster();
  sonucuTemizle();
  ayarKaydet();
}

function senaryoListesi() {
  doldur($("#senaryo"), 
    el("option", { value: "" }, "Senaryo seçin (isteğe bağlı)"),
    ...D.senaryolar.filter((s) => s.bolum === D.bolumNo).map((s) => el("option", { value: s.id },
      `${s.id} · ${s.cozulebilir ? "çözülebilir" : "çözülemez"} · ${s.istekler.length} istek`)),
  );
  senaryoBilgisi();
}

function senaryoSecildi() {
  const s = senaryo();
  if (s) {
    $("#istekler").value = s.istekler.join("\n");
    ayarKaydet();
  }
  senaryoBilgisi();
}

function senaryoBilgisi() {
  const s = senaryo();
  const kutu = $("#senaryo-bilgi");
  const altin = $("#altin-dugme");
  altin.disabled = !s || D.mesgul;
  altin.title = s ? `${s.id} senaryosunun etiketli (altın) koşullarıyla, LLM'siz çöz` : "Önce bir senaryo seçin";
  if (!s) { kutu.hidden = true; return; }
  const not = s.aciklama.replace(/^(COZULEMEZ|COZULEBILIR)[^.]*\.\s*/i, "");
  doldur(kutu, 
    el("div", {},
      s.cozulebilir ? el("span", { class: "rozet iyi" }, "Çözülebilir") : el("span", { class: "rozet kotu" }, "Çözülemez"),
      ` ${s.istekler.length} istek · ${s.beklenen_kosullar.length} altın koşul`),
    el("details", {}, el("summary", {}, "Senaryo notu: beklenen sonuç"), el("p", { class: "kucuk" }, not)),
  );
  kutu.hidden = false;
}

function orneklerGoster() {
  const gorulen = new Set();
  const liste = [];
  const ekle = (i) => {
    const anahtar = i.toLocaleLowerCase("tr").replace(/[.!?\s]+$/u, "");
    if (!gorulen.has(anahtar) && liste.length < 6) { gorulen.add(anahtar); liste.push(i); }
  };
  // Örnek istekler sunucudan gelir (islemler.ORNEK_ISTEKLER; kayıttan oynatma da bunları kaydeder)
  (((D.durum && D.durum.ornek_istekler) || {})[D.bolumNo] || []).forEach(ekle);
  for (const s of D.senaryolar) if (s.bolum === D.bolumNo && s.cozulebilir) s.istekler.forEach(ekle);
  doldur($("#ornekler"), ...liste.map((i) => el("button", {
    type: "button", title: `İsteklere ekle: ${i}`, onclick: () => istekEkle(i),
  }, "+ " + i)));
}

function istekEkle(metin) {
  const t = $("#istekler");
  t.value = (t.value.trim() ? t.value.trimEnd() + "\n" : "") + metin;
  ayarKaydet();
  t.focus();
}

// ==================================================================== yerel LLM

function bellekAyrintisi(m) {
  const p = [];
  if (m.gpu_yuzde != null) p.push(`GPU %${m.gpu_yuzde}`);
  if (m.baglam) p.push(`bağlam ${m.baglam}`);
  return p.length ? ` (${p.join(", ")})` : "";
}

function llmGoster(llm) {
  D.llm = llm;
  const cip = $("#llm-cip");
  const metin = $("#llm-cip-metin");
  const sec = $("#model");
  const kayit = (llm && llm.kayit) || null;
  cip.classList.remove("hazir", "uyari", "kapali", "kayit");
  if (!llm || !llm.ulasilabilir) {
    cip.classList.add("kapali");
    metin.textContent = "LLM kapalı · LLM'siz kipler çalışır";
    doldur(sec, el("option", { value: "" }, "LLM sunucusu kapalı"));
    sec.disabled = true;
    doldur($("#llm-ayrinti"),
      el("div", { class: "kutu uyari" }, (llm && llm.hata) || "LLM sunucusuna ulaşılamadı."),
      el("p", { class: "ikincil-metin kucuk" },
        "Ollama'yı başlatıp Yenile'ye basın. Altın koşullar ve elle kurulan koşullar model olmadan çalışır. "
        + "Ollama'sız bilgisayarda paneli kayıttan oynatmayla açın: baslat --kayittan (docs/KURULUM.md)."),
    );
    $("#isit-dugme").disabled = true;
    $("#bosalt-dugme").hidden = true;
    planlaDugmesi();
    return;
  }
  const onceki = sec.value || D.ayar.model;
  sec.disabled = D.mesgul;
  doldur(sec, ...llm.modeller.map((m) => el("option", { value: m },
    m + (m === "gemma4:12b" ? " (önerilen)" : ""))));
  sec.value = llm.modeller.includes(onceki) ? onceki : (llm.onerilen_model || llm.modeller[0] || "");
  const secili = sec.value;

  if (kayit && kayit.kip === "oynat") {
    cip.classList.add("kayit");
    metin.textContent = "Kayıttan oynatma · LLM çağrılmıyor";
    doldur($("#llm-ayrinti"),
      el("div", {}, "Kayıt: ", el("code", {}, kayit.dosya), ` · ${kayit.kayit_sayisi} cevap · ${kayit.modeller.join(", ")}`),
      kayit.guncelleme ? el("div", {}, `Kaydedildi: ${kayit.guncelleme.replace("T", " ")}`) : null,
      kayit.guncel ? null : el("div", { class: "kutu uyari" },
        "Kayıt istemlerin eski bir sürümüyle yapılmış; bazı akışlar kayıtta olmayabilir. Canlı modelle yeniden kaydedin: python -m planlayici.llm.kayit --kaydet"),
      el("p", { class: "ikincil-metin kucuk" },
        "Model cevapları daha önce canlı modelle kaydedildi; çözücü, doğrulama ve öneri denetimi şimdi bu bilgisayarda çalışıyor. "
        + "Kayıtta S1–S8, ES1–ES6 senaryoları ve örnek istekler var (öz-kontrol ve kıyas açık ya da kapalı). "
        + "Kayıtta olmayan yeni bir istek hata verir; canlı model için paneli --kayittan olmadan açın."),
    );
    $("#isit-dugme").disabled = true;
    $("#bosalt-dugme").hidden = true;
    planlaDugmesi();
    return;
  }

  const yuklu = llm.yuklu || [];
  const baskalari = yuklu.filter((m) => m.ad !== secili);
  const esik = llm.onerilen_baglam || 8192;
  const kisa = yuklu.filter((m) => m.baglam && m.baglam < esik);
  if (kisa.length) {
    cip.classList.add("uyari");
    metin.textContent = `LLM açık · bağlam penceresi kısa (${kisa[0].baglam})`;
  } else if (yuklu.length > 1) {
    cip.classList.add("uyari");
    metin.textContent = `LLM açık · bellekte ${yuklu.length} model (yavaşlatır)`;
  } else if (yuklu.some((m) => m.ad === secili)) {
    cip.classList.add("hazir");
    metin.textContent = `LLM hazır · ${secili}`;
  } else {
    metin.textContent = `LLM açık · ${secili || "model"} bellekte değil`;
  }
  if (kayit && kayit.kip === "kaydet") metin.textContent += " · kaydediliyor";
  doldur($("#llm-ayrinti"),
    el("div", {}, "Sunucu: ", el("code", {}, llm.base_url)),
    el("div", {}, `Düşünme: ${llm.dusunme} · ${llm.modeller.length} model kurulu`),
    el("div", {}, "Bellekte: ", yuklu.length ? yuklu.map((m) => m.ad + bellekAyrintisi(m)).join(", ") : "model yok"),
    kisa.length ? el("div", { class: "kutu uyari" },
      `Bağlam penceresi ${esik} tokenden kısa (${kisa.map((m) => `${m.ad}: ${m.baglam}`).join(", ")}). `
      + `Uzun istemler sessizce kırpılır ve yorumlar bozulur. OLLAMA_CONTEXT_LENGTH=${esik} yapıp Ollama'yı yeniden başlatın (docs/KURULUM.md).`) : null,
    yuklu.length > 1 ? el("div", { class: "kutu uyari" }, "Birden çok model bellekte: demo adımları 3–4 kat yavaşlar. Seçili model dışındakileri boşaltın.") : null,
    kayit && kayit.kip === "kaydet" ? el("div", { class: "kutu" },
      `Kayıt açık: canlı cevaplar ${kayit.dosya} dosyasına da yazılıyor (şu an ${kayit.kayit_sayisi} cevap).`) : null,
    !yuklu.some((m) => m.ad === secili) && secili ? el("p", { class: "ikincil-metin kucuk" }, "İlk istek modeli belleğe yükler (yarım dakikayı bulabilir). Sunumdan önce “Modeli ısıt”a basın.") : null,
  );
  $("#isit-dugme").disabled = D.mesgul || !secili;
  $("#bosalt-dugme").hidden = baskalari.length === 0;
  planlaDugmesi();
}

function planlaDugmesi() {
  const hazir = D.llm && D.llm.ulasilabilir && $("#model").value;
  $("#planla-dugme").disabled = !hazir || D.mesgul;
  $("#planla-not").textContent = hazir ? "" : "LLM sunucusu kapalı: senaryonun altın koşullarıyla ya da elle kurulan koşullarla deneyebilirsiniz.";
}

async function llmYenile() {
  try { llmGoster(await api("/api/llm")); } catch (e) { bildir(e.message, "kotu"); }
}

function modeliIsit() {
  const model = $("#model").value;
  isBaslat("/api/llm/isit", { model }, `${model} belleğe yükleniyor`, (sonuc) => {
    bildir(`${sonuc.model} hazır.`, "iyi");
    llmYenile();
  });
}

async function digerleriniBosalt() {
  const secili = $("#model").value;
  const baskalari = ((D.llm && D.llm.yuklu) || []).filter((m) => m.ad !== secili);
  for (const m of baskalari) {
    try {
      await api("/api/llm/bosalt", { model: m.ad });
      bildir(`${m.ad} bellekten çıkarıldı.`, "iyi");
    } catch (e) { bildir(e.message, "kotu"); }
  }
  llmYenile();
}

// ==================================================================== arka plan işleri

function mesgulYap(mesgul) {
  D.mesgul = mesgul;
  for (const id of ["#elle-dugme", "#senaryo", "#kosul-ekle-dugme", "#uzlas-dugme", "#sayfa-dugme"]) $(id).disabled = mesgul;
  for (const b of $$("#bolum-secimi button")) b.disabled = mesgul;
  senaryoBilgisi();
  llmGoster(D.llm);
  if (D.cozum) kosulTablosu();
}

// Tek sütunlu düzende (dar ekran) sonuç sol sütunun altında kalır; oraya kaydırılır
function sonucaKaydir() {
  if (window.matchMedia("(max-width: 1000px)").matches) {
    $("#sonuc-alani").scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

async function isBaslat(yol, govde, baslik, bitince) {
  if (D.mesgul) { bildir("Bir LLM işi zaten sürüyor.", "kotu"); return; }
  mesgulYap(true);
  $("#ilerleme-kart").hidden = false;
  $("#bos-durum").hidden = true;
  sonucaKaydir();
  $("#ilerleme-baslik").textContent = baslik;
  doldur($("#adimlar"));
  $("#is-hata").hidden = true;
  let isId;
  try {
    isId = (await api(yol, govde)).is;
  } catch (e) {
    mesgulYap(false);
    isHatasi(baslik, e.message);
    return;
  }
  for (;;) {
    await bekle(600);
    let is;
    try {
      is = await api(`/api/is/${isId}`);
    } catch (e) {
      mesgulYap(false);
      isHatasi(baslik, e.message);
      return;
    }
    adimlariGoster(is);
    if (is.durum === "bitti") {
      $("#ilerleme-baslik").textContent = `${baslik}: bitti (${sn(is.gecen_sn)})`;
      mesgulYap(false);
      try { bitince(is.sonuc); } catch (e) { console.error(e); bildir(`Sonuç gösterilemedi: ${e.message}`, "kotu"); }
      return;
    }
    if (is.durum === "hata") {
      mesgulYap(false);
      isHatasi(baslik, is.hata);
      return;
    }
  }
}

function isHatasi(baslik, mesaj) {
  $("#ilerleme-baslik").textContent = `${baslik}: hata`;
  const h = $("#is-hata");
  h.textContent = mesaj;
  h.hidden = false;
  bildir(mesaj, "kotu", 8000);
}

function adimlariGoster(is) {
  const ikonlar = { bitti: "✓", uyari: "!", hata: "✕", calisiyor: "" };
  doldur($("#adimlar"), ...is.adimlar.map((a) => {
    const sure = a.sure_sn != null ? sn(a.sure_sn) : (a.gecen_sn != null ? `${sn(a.gecen_sn)}…` : "");
    return el("li", { class: `${a.durum}${a.alt ? " alt" : ""}` },
      el("span", { class: "ikon", "aria-hidden": "true" }, ikonlar[a.durum] ?? ""),
      el("span", {}, el("span", { class: "ad" }, a.ad), a.ayrinti ? el("span", { class: "ayrinti" }, a.ayrinti) : null),
      el("span", { class: "sure" }, sure));
  }));
}

// ==================================================================== planlama kipleri

function planla() {
  if ($("#planla-dugme").disabled) {
    if (!D.mesgul) bildir("LLM sunucusu kapalı ya da model seçilmedi.", "kotu");
    return;
  }
  const istekler = $("#istekler").value.split("\n").map((s) => s.trim()).filter(Boolean);
  if (!istekler.length) { bildir("Önce en az bir istek yazın.", "kotu"); $("#istekler").focus(); return; }
  const model = $("#model").value;
  const ozKontrol = $("#oz-kontrol").checked;
  const kalite = $("#kalite").checked;
  const kiyas = $("#kiyas").checked;
  formuKapat();
  isBaslat("/api/planla", { bolum: D.bolumNo, istekler, model, llm_kontrol: ozKontrol, kalite, kiyas },
    `LLM ile planlama · ${model}`, (s) => {
      D.kosullar = s.kosullar.map((k) => ({ ...k, etkin: true, kaynak: "llm" }));
      D.istekler = s.istekler;
      D.uyarilar = s.uyarilar || [];
      D.istekBilgileri = s.istek_bilgileri || [];
      const kayittan = !!(s.llm && s.llm.kayit === "oynat");
      D.kip = `LLM${kayittan ? " (kayıttan)" : ""}: ${model} · öz-kontrol ${ozKontrol ? "açık" : "kapalı"}`;
      D.duzenlendi = false;
      D.kiyas = s.kiyas;
      D.kiyasGorunum = null;
      D.kiyasSecili = null;
      D.kullanim = { ...(s.kullanim || {}), sure: s.sure_sn, kayittan };
      cozumuAl(s.cozum, D.kosullar.map((_, i) => i));
      D.uzlasma = s.uzlasma;
      D.uzlasmaImzasi = imza();
      hepsiniGoster();
      llmYenile();
    });
}

async function altinCoz() {
  const s = senaryo();
  if (!s || D.mesgul) return;
  formuKapat();
  $("#ilerleme-kart").hidden = true;
  D.kosullar = s.beklenen_kosullar.map((k) => ({ kosul: k, aciklama: "", ilgili_dersler: [], etkin: true, kaynak: "altin" }));
  D.istekler = s.istekler;
  D.uyarilar = [];
  D.istekBilgileri = [];
  D.kiyas = null;
  D.kullanim = null;
  D.uzlasma = null;
  D.kip = `LLM'siz: ${s.id} senaryosunun altın koşulları`;
  D.duzenlendi = false;
  await cozYeniden();
  sonucaKaydir();
}

async function elleKur() {
  if (D.mesgul) return;
  $("#ilerleme-kart").hidden = true;
  D.kosullar = [];
  D.istekler = [];
  D.uyarilar = [];
  D.istekBilgileri = [];
  D.kiyas = null;
  D.kullanim = null;
  D.uzlasma = null;
  D.kip = "LLM'siz: elle kurulan koşullar";
  D.duzenlendi = false;
  await cozYeniden();
  formuAc();
}

function kipMetni() {
  return D.kip + (D.duzenlendi && !D.kip.includes("elle kurulan") ? " · koşullar elle değiştirildi" : "");
}

function cozumuAl(cozum, gonderilen) {
  D.cozum = cozum;
  D.gonderilen = gonderilen;
  D.cozumGuncel = true;
}

let cozZamanlayici = null;

// Koşul değişince sonuç hemen "eski" diye işaretlenir; art arda tıklamalar bitince (300 ms) yeniden çözülür.
function degisti() {
  D.duzenlendi = true;
  D.cozSayaci++; // yoldaki eski yanıtlar yok sayılır
  D.cozumGuncel = false;
  D.cozHatasi = null;
  if (D.cozum) {
    durumBandi();
    kosulTablosu();
    for (const b of $$("#celiski-eylemler button, #uzlasma button, #uzlas-dugme")) b.disabled = true;
  }
  if (!$("#json-gorunum").hidden) jsonGuncelle();
  clearTimeout(cozZamanlayici);
  cozZamanlayici = setTimeout(cozYeniden, 300);
}

async function cozYeniden() {
  clearTimeout(cozZamanlayici);
  const sira = ++D.cozSayaci;
  const gonderilen = etkinSiralar();
  D.cozumGuncel = false;
  D.cozHatasi = null;
  if (D.cozum) { durumBandi(); kosulTablosu(); }
  let sonuc;
  try {
    sonuc = await api("/api/coz", {
      bolum: D.bolumNo,
      kosullar: gonderilen.map((i) => D.kosullar[i].kosul),
      kalite: $("#kalite").checked,
    });
  } catch (e) {
    if (sira !== D.cozSayaci) return;
    D.cozHatasi = e.message;
    bildir(e.message, "kotu", 7000);
    if (D.cozum) durumBandi();
    return;
  }
  if (sira !== D.cozSayaci) return; // bu arada yeni bir değişiklik oldu
  sonuc.kosullar.forEach((k, j) => Object.assign(D.kosullar[gonderilen[j]], {
    kosul: k.kosul, aciklama: k.aciklama, ilgili_dersler: k.ilgili_dersler,
  }));
  cozumuAl(sonuc.cozum, gonderilen);
  const llmAciklamasiGecerli = D.uzlasma && D.uzlasma.kaynak === "llm" && D.uzlasmaImzasi === imza();
  if (!llmAciklamasiGecerli) D.uzlasma = sonuc.uzlasma;
  hepsiniGoster();
}

function kosulAcKapa(i) { D.kosullar[i].etkin = !D.kosullar[i].etkin; degisti(); }
function turDegistir(i) { const k = D.kosullar[i].kosul; k.zorunlu = !k.zorunlu; degisti(); }
function kosulSil(i) { D.kosullar.splice(i, 1); vurgula(null); degisti(); }

function sonucuTemizle() {
  D.kosullar = [];
  D.gonderilen = [];
  D.cozum = null;
  D.cozumGuncel = false;
  D.cozSayaci++;
  D.uzlasma = null;
  D.kiyas = null;
  D.uyarilar = [];
  D.istekBilgileri = [];
  D.kullanim = null;
  D.vurguKosul = null;
  formuKapat();
  $("#sonuc").hidden = true;
  $("#ilerleme-kart").hidden = true;
  $("#bos-durum").hidden = false;
  $("#json-gorunum").hidden = true;
}

// ==================================================================== sonuç görünümü

function hepsiniGoster() {
  if (!D.cozum) return;
  $("#bos-durum").hidden = true;
  $("#sonuc").hidden = false;
  durumBandi();
  uyarilariGoster();
  kosulTablosu();
  yorumAyrintisi();
  celiskiKarti();
  programKarti();
  kiyasKarti();
  if (!$("#json-gorunum").hidden) jsonGuncelle();
}

function olcu(ad, deger, baslik) {
  return el("span", { class: "olcu", title: baslik }, `${ad}: `, el("b", {}, deger));
}

function durumBandi() {
  const b = $("#durum-bandi");
  const c = D.cozum;
  if (!c) { doldur(b); return; }
  const parcalar = [];
  if (!D.cozumGuncel) {
    parcalar.push(D.cozHatasi
      ? el("span", { class: "cozuluyor hata", role: "alert" }, `Yeniden çözülemedi: ${D.cozHatasi}`)
      : el("span", { class: "cozuluyor", role: "status", title: "Kalite aşaması açıkken birkaç saniye sürebilir" }, "Yeniden çözülüyor…"));
  }
  if (c.durum === "cozuldu") {
    const etkin = D.gonderilen.map((i) => D.kosullar[i]).filter(Boolean);
    const tercih = etkin.filter((k) => !k.kosul.zorunlu).length;
    const saglanmayan = (c.saglanmayan_tercihler || []).length;
    parcalar.push(el("span", { class: "baslik" }, el("span", { class: "simge", "aria-hidden": "true" }, "✓"), "Program bulundu"));
    parcalar.push(olcu("Çözücü", sn(c.sure_sn)));
    parcalar.push(olcu("Temel kurallar", c.gecerli ? "uyuyor" : "İHLAL VAR", "Çakışma, kapasite ve ders saati kuralları"));
    parcalar.push(olcu("Tercihler", tercih ? `${tercih - saglanmayan}/${tercih} sağlandı` : "yok"));
    if (c.kalite) {
      parcalar.push(olcu("Kalite cezası", String(c.kalite.kalite_cezasi),
        `Derslik değişimi ${c.kalite.derslik_degisimi}, parçalı gün ${c.kalite.parcali_gun}, tek saatlik parça ${c.kalite.tek_saatlik_parca}. Düşük iyi.`));
    }
  } else {
    parcalar.push(el("span", { class: "baslik" }, el("span", { class: "simge", "aria-hidden": "true" }, "✕"),
      c.durum === "cozumsuz" ? "Çözüm yok" : "Süre sınırında çözüm bulunamadı"));
    parcalar.push(olcu("Çözücü", sn(c.sure_sn)));
    if (c.durum === "cozumsuz") {
      parcalar.push(olcu("Çelişen koşullar", c.temel_kurallar_cozumsuz
        ? "koşullar olmadan da çözüm yok"
        : c.celisen_kosullar.map((j) => `#${D.gonderilen[j]}`).join(", ")));
    }
  }
  parcalar.push(olcu("Kip", kipMetni()));
  if (D.kullanim && D.kullanim.cagri_sayisi != null) {
    parcalar.push(D.kullanim.kayittan
      ? olcu("LLM", `${D.kullanim.cagri_sayisi} cevap kayıttan · toplam ${sn(D.kullanim.sure)}`,
        "Kayıttan oynatma: model çağrılmadı, kaydedilmiş cevaplar kullanıldı")
      : olcu("LLM", `${D.kullanim.cagri_sayisi} çağrı · toplam ${sn(D.kullanim.sure)}`,
        `${D.kullanim.prompt_token ?? "?"} istem + ${D.kullanim.cevap_token ?? "?"} cevap token`));
  }
  b.className = `durum-bandi ${c.durum === "cozuldu" ? "iyi" : "kotu"}${D.cozumGuncel ? "" : " bayat"}`;
  doldur(b, ...parcalar);
}

function uyarilariGoster() {
  doldur($("#uyarilar"), ...D.uyarilar.map((u) => el("div", { class: "kutu uyari" }, u)));
}

function kosulTablosu() {
  const t = $("#kosul-tablosu");
  const aktif = D.kosullar.filter((k) => k.etkin).length;
  $("#kosul-sayisi").textContent = D.kosullar.length
    ? `${D.kosullar.length} koşul${aktif !== D.kosullar.length ? `, ${aktif} etkin` : ""}`
    : "";
  if (!D.kosullar.length) {
    doldur(t, el("tbody", {}, el("tr", {}, el("td", { class: "ikincil-metin" },
      "Koşul yok: program yalnızca temel kurallarla kuruldu. “+ Koşul ekle” ile koşul ekleyin."))));
    return;
  }
  const sonucSirasi = new Map(D.gonderilen.map((i, j) => [i, j]));
  const celisen = new Set(D.cozumGuncel && D.cozum ? D.cozum.celisen_kosullar.map((j) => D.gonderilen[j]) : []);
  const satirlar = D.kosullar.map((k, i) => {
    const j = sonucSirasi.get(i);
    let durum;
    if (!k.etkin) durum = el("span", { class: "bekliyor" }, "kapalı");
    else if (!D.cozumGuncel || j === undefined) durum = el("span", { class: "bekliyor" }, "…");
    else if (D.cozum.kosul_sonuclari) {
      durum = D.cozum.kosul_sonuclari[j]
        ? el("span", { class: "saglandi" }, "✓ sağlandı")
        : el("span", { class: "saglanmadi" }, "✗ sağlanmadı");
    } else durum = celisen.has(i) ? el("span", { class: "saglanmadi" }, "çelişiyor") : el("span", { class: "bekliyor" }, "–");
    const kaynak = (k.kaynak === "llm" ? (k.istek_no != null ? `istek ${k.istek_no + 1}` : "LLM")
      : k.kaynak === "altin" ? "altın etiket" : "elle") + (k.uzlasmayla ? " · uzlaşmayla değişti" : "");
    const tur = k.kosul.zorunlu ? "zorunlu" : `tercih · ${k.kosul.agirlik}`;
    const tr = el("tr", { class: `${k.etkin ? "" : "kapali"} ${celisen.has(i) ? "celisen" : ""}`.trim() || null },
      el("td", {}, el("input", {
        type: "checkbox", checked: k.etkin, disabled: D.mesgul,
        "aria-label": `#${i} koşulunu ${k.etkin ? "kapat" : "aç"}`, onchange: () => kosulAcKapa(i),
      })),
      el("td", { class: "no" }, `#${i}`),
      el("td", {}, el("button", {
        type: "button", class: `tur-dugme ${k.kosul.zorunlu ? "zorunlu" : "tercih"}`, disabled: D.mesgul,
        title: k.kosul.zorunlu ? "Tercihe çevir" : "Zorunluya çevir", onclick: () => turDegistir(i),
      }, tur)),
      el("td", {}, k.aciklama || k.kosul.tip,
        k.kaynak === "llm" && k.kosul.kaynak_metin ? el("div", { class: "kaynak" }, `“${k.kosul.kaynak_metin}”`) : null),
      el("td", { class: "kaynak" }, kaynak),
      el("td", {}, durum),
      el("td", {}, el("button", {
        type: "button", class: "sil-dugme", title: "Koşulu sil", "aria-label": `#${i} koşulunu sil`,
        disabled: D.mesgul, onclick: () => kosulSil(i),
      }, "×")),
    );
    tr.addEventListener("mouseenter", () => vurgula(k));
    tr.addEventListener("mouseleave", () => vurgula(null));
    return tr;
  });
  doldur(t, 
    el("thead", {}, el("tr", {},
      el("th", {}, el("span", { class: "gizli" }, "Etkin")), el("th", {}, "#"), el("th", {}, "Tür"),
      el("th", {}, "Koşul"), el("th", {}, "Kaynak"), el("th", {}, "Programda"), el("th", {}, el("span", { class: "gizli" }, "Sil")))),
    el("tbody", {}, satirlar),
  );
}

function yorumAyrintisi() {
  const kutu = $("#yorum-ayrinti");
  kutu.hidden = !D.istekBilgileri.length;
  if (kutu.hidden) return;
  doldur($("#yorum-tablosu"), 
    el("thead", {}, el("tr", {}, ["İstek", "Koşul", "Deneme", "LLM çağrısı", "Süre", "Doğrulama"].map((b, i) =>
      el("th", { class: i && i < 5 ? "sayi" : null }, b)))),
    el("tbody", {}, D.istekBilgileri.map((b) => el("tr", {},
      el("td", {}, b.istek),
      el("td", { class: "sayi" }, b.kosul_sayisi),
      el("td", { class: "sayi" }, b.deneme),
      el("td", { class: "sayi" }, b.llm_cagrisi),
      el("td", { class: "sayi" }, sn(b.sure_sn)),
      el("td", {}, b.gecerli ? el("span", { class: "rozet iyi" }, "geçti")
        : el("span", { class: "rozet uyari", title: b.hatalar.join("\n") }, "tam doğrulanamadı")),
    ))),
  );
}

function celiskiKarti() {
  const kart = $("#celiski-kart");
  const c = D.cozum;
  kart.hidden = !(c && c.durum === "cozumsuz");
  if (kart.hidden) return;
  const eylemler = [];
  if (c.temel_kurallar_cozumsuz) {
    $("#celiski-metin").textContent = "Koşulların hepsi kapatılsa bile çözüm yok: bölüm verisi (kapasite, ders saatleri) programa sığmıyor.";
  } else {
    $("#celiski-metin").textContent = "Bu zorunlu koşullar birlikte sağlanamıyor. Küme en küçüktür: herhangi birini kapatır ya da tercihe çevirirseniz kalanlar birlikte sağlanabilir. Bunu çözücü bulduğu için kesindir.";
    for (const j of c.celisen_kosullar) {
      const i = D.gonderilen[j];
      const k = D.kosullar[i];
      if (!k) continue;
      eylemler.push(el("div", { class: "celiski-satiri" },
        el("span", { class: "metin" }, el("b", {}, `#${i} `), k.aciklama || k.kosul.tip),
        el("button", { type: "button", class: "dugme kucuk", disabled: D.mesgul, onclick: () => turDegistir(i) }, "Tercihe çevir"),
        el("button", { type: "button", class: "dugme kucuk", disabled: D.mesgul, onclick: () => kosulAcKapa(i) }, "Kapat")));
    }
  }
  doldur($("#celiski-eylemler"), ...eylemler);
  const u = D.uzlasma;
  const degisiklikler = u && u.degisiklikler && u.degisiklikler.length ? u.degisiklikler : null;
  const cozen = degisiklikler ? degisiklikler.filter((d) => d.durum === "cozuyor").length : 0;
  doldur($("#uzlasma"), ...(u ? [
    el("div", { class: "kaynak-notu" }, u.kaynak === "llm"
      ? (degisiklikler
        ? "Uzlaştırıcı ajanın (LLM) açıklaması ve önerileri. Çözücü her öneriyi denedi; ✓ olanlarla program gerçekten kuruluyor. Açıklama metninin doğruluğu ölçülmedi."
        : "Uzlaştırıcı ajanın (LLM) açıklaması ve önerileri. Açıklamaların doğruluğu ölçülmedi.")
      : "Kural tabanlı açıklama (LLM'siz yedek). Daha anlaşılır bir açıklama için “LLM'e açıklat”."),
    el("p", {}, u.aciklama),
    degisiklikler
      ? [el("p", { class: "denetim-ozeti" }, `${degisiklikler.length} öneriden ${cozen} tanesi çelişkiyi çözüyor (çözücü denedi).`),
        el("ul", { class: "oneri-listesi" }, degisiklikler.map(oneriSatiri))]
      : u.oneriler && u.oneriler.length ? el("ul", {}, u.oneriler.map((o) => el("li", {}, o))) : null,
  ] : []).flat());
  const llmVar = D.llm && D.llm.ulasilabilir && $("#model").value;
  $("#uzlas-dugme").hidden = !llmVar || c.temel_kurallar_cozumsuz || (u && u.kaynak === "llm");
  $("#uzlas-dugme").disabled = D.mesgul;
}

// Uzlaştırıcının bir önerisi ve çözücünün denemesinin sonucu (planlayici/oneri_denetimi.py)
const ONERI_ROZETI = {
  cozuyor: ["iyi", "✓ Çözüyor"],
  cozmuyor: ["kotu", "✗ Çözmüyor"],
  belirsiz: ["uyari", "? Karar verilemedi"],
  gecersiz: ["uyari", "Geçersiz öneri"],
  denetlenemez: ["notr", "Denenemedi"],
  denenmedi: ["notr", "Denenmedi"],
};

function oneriSatiri(d) {
  const [sinif, yazi] = ONERI_ROZETI[d.durum] || ONERI_ROZETI.denenmedi;
  const i = d.kosul != null ? D.gonderilen[d.kosul] : undefined;
  const hedef = i !== undefined ? `#${i}` : "";
  const ayrinti = [];
  if (d.eylem === "degistir" && d.yeni_kosul) ayrinti.push(`${hedef} şöyle olur: ${d.yeni_kosul.aciklama}`);
  else if (d.eylem === "kapat" && hedef) ayrinti.push(`${hedef} kapatılır.`);
  else if (d.eylem === "tercihe_cevir" && hedef) ayrinti.push(`${hedef} tercihe çevrilir.`);
  if (d.neden && (d.durum !== "cozuyor" || d.eylem === "tercihe_cevir")) ayrinti.push(d.neden);
  const guncel = D.cozumGuncel && D.uzlasma && D.uzlasmaImzasi === imza();
  return el("li", { class: `oneri ${d.durum}` },
    el("span", { class: `rozet ${sinif}` }, yazi),
    el("span", { class: "metin" }, d.metin),
    d.durum === "cozuyor" && i !== undefined && D.kosullar[i] && guncel
      ? el("button", { type: "button", class: "dugme kucuk birincil", disabled: D.mesgul, onclick: () => oneriyiUygula(d) }, "Uygula")
      : null,
    ayrinti.length ? el("div", { class: "ayrinti" }, ayrinti.join(" ")) : null);
}

function oneriyiUygula(d) {
  const i = D.gonderilen[d.kosul];
  const k = D.kosullar[i];
  if (!k) return;
  if (d.eylem === "kapat") k.etkin = false;
  else if (d.eylem === "tercihe_cevir") k.kosul.zorunlu = false;
  else if (d.eylem === "degistir" && d.yeni_kosul) {
    Object.assign(k, { kosul: d.yeni_kosul.kosul, aciklama: d.yeni_kosul.aciklama, ilgili_dersler: d.yeni_kosul.ilgili_dersler });
  } else return;
  k.uzlasmayla = true;
  bildir(`Öneri uygulandı: ${d.metin}`, "iyi");
  degisti();
}

function uzlastir() {
  const kosullar = D.gonderilen.map((i) => D.kosullar[i].kosul);
  const imz = imza();
  isBaslat("/api/uzlas", { bolum: D.bolumNo, kosullar, model: $("#model").value }, "Çelişkinin LLM açıklaması", (s) => {
    if (!s.uzlasma) { bildir(s.not || "Açıklanacak çelişki yok.", "bilgi"); return; }
    D.uzlasma = s.uzlasma;
    D.uzlasmaImzasi = imz;
    celiskiKarti();
  });
}

// ==================================================================== program ızgarası

function varlikListesi(tur) {
  const b = bolum();
  if (tur === "grup") return b.gruplar.map((g) => ({ id: g.id, ad: g.ad, alt: `${g.ogrenci_sayisi} öğrenci · haftada ${g.saat} saat` }));
  if (tur === "hoca") return b.hocalar.map((h) => ({ id: h.id, ad: h.ad, alt: `haftada ${h.saat} saat` }));
  return b.derslikler.map((r) => ({ id: r.id, ad: r.ad, alt: `${r.tur === "lab" ? "laboratuvar" : "sınıf"} · ${r.kapasite} kişilik` }));
}

function programKarti() {
  const kart = $("#program-kart");
  kart.hidden = !(D.cozum && D.cozum.atamalar);
  if (kart.hidden) return;
  varliklar();
  izgaralar();
}

function varliklar() {
  const liste = varlikListesi(D.gorunum);
  if (D.secili !== "hepsi" && !liste.some((v) => v.id === D.secili)) D.secili = "hepsi";
  const sec = (id) => { D.secili = id; varliklar(); izgaralar(); };
  doldur($("#varlik-secimi"), 
    el("button", { type: "button", "aria-pressed": String(D.secili === "hepsi"), onclick: () => sec("hepsi") }, "Hepsi"),
    ...liste.map((v) => el("button", {
      type: "button", "aria-pressed": String(D.secili === v.id), title: v.alt, onclick: () => sec(v.id),
    }, D.gorunum === "hoca" ? kisaHoca(v.ad) : v.ad)),
  );
}

function izgaralar() {
  const liste = varlikListesi(D.gorunum).filter((v) => D.secili === "hepsi" || v.id === D.secili);
  doldur($("#izgaralar"), ...liste.map((v) => el("section", {},
    el("div", { class: "izgara-baslik" }, el("h3", {}, `${v.ad} (${v.id})`), el("span", { class: "ikincil-metin kucuk" }, v.alt)),
    programIzgarasi(D.cozum.atamalar, D.gorunum, v.id))));
  vurgula(D.vurguKosul);
}

function programIzgarasi(atamalar, tur, id) {
  const b = bolum();
  const dersler = new Map(b.dersler.map((d, sira) => [d.id, { ...d, sira }]));
  const ad = {
    hoca: new Map(b.hocalar.map((h) => [h.id, h.ad])),
    derslik: new Map(b.derslikler.map((r) => [r.id, r.ad])),
    grup: new Map(b.gruplar.map((g) => [g.id, g.ad])),
  };
  const secilen = atamalar.filter((a) => atamaVarligi(a, tur, dersler) === id);
  const hucre = new Map();
  for (const a of secilen) {
    const k = `${a.gun}|${a.saat}`;
    if (!hucre.has(k)) hucre.set(k, []);
    hucre.get(k).push(a);
  }
  // Aynı dersin aynı derslikteki ardışık saatleri tek blokta birleşir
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
      }, liste.map((a) => dersKutusu(a, tur, dersler, ad)));
    })));
  return el("div", { class: "izgara-kap" }, el("table", { class: "izgara" },
    el("thead", {}, el("tr", {}, el("th", { class: "saat-b" }, el("span", { class: "gizli" }, "Saat")), b.gunler.map((g) => el("th", {}, g)))),
    el("tbody", {}, govde)));
}

function dersKutusu(a, tur, dersler, ad) {
  const d = dersler.get(a.ders_id);
  if (!d) {
    return el("div", { class: "ders bilinmeyen", dataset: { ders: a.ders_id }, title: "Bölümde böyle bir ders yok" },
      el("b", {}, a.ders_id), el("span", {}, `bilinmeyen ders · ${a.derslik_id}`));
  }
  const renk = Math.round((360 * d.sira) / dersler.size);
  const derslik = ad.derslik.get(a.derslik_id) || `${a.derslik_id} (bilinmeyen)`;
  const hoca = ad.hoca.get(d.hoca_id) || d.hoca_id;
  const grup = ad.grup.get(d.grup_id) || d.grup_id;
  const alt = tur === "grup" ? `${derslik} · ${kisaHoca(hoca)}`
    : tur === "hoca" ? `${grup} · ${derslik}` : `${grup} · ${kisaHoca(hoca)}`;
  return el("div", {
    class: "ders", style: `--h:${renk}`, dataset: { ders: d.id },
    title: `${d.id} ${d.ad}\n${hoca}\n${grup} · ${derslik}`,
  }, el("b", {}, `${d.id} ${d.ad}`), el("span", {}, alt));
}

function vurgula(k) {
  D.vurguKosul = k;
  const kap = $("#izgaralar");
  const zaman = k && (k.kosul.tip === "zaman_yasak" || k.kosul.tip === "zaman_zorunlu");
  kap.classList.toggle("vurgu-modu", Boolean(k && k.ilgili_dersler && k.ilgili_dersler.length));
  for (const d of $$(".ders", kap)) d.classList.toggle("vurgu", Boolean(k && k.ilgili_dersler.includes(d.dataset.ders)));
  for (const td of $$("td[data-gun]", kap)) {
    td.classList.remove("dilim-yasak", "dilim-zorunlu");
    if (!zaman) continue;
    const gunUyar = !k.kosul.gunler || k.kosul.gunler.includes(td.dataset.gun);
    const saatUyar = !k.kosul.saatler || td.dataset.saatler.split(",").some((s) => k.kosul.saatler.includes(Number(s)));
    if (gunUyar && saatUyar) td.classList.add(k.kosul.tip === "zaman_yasak" ? "dilim-yasak" : "dilim-zorunlu");
  }
}

// ==================================================================== kıyas (sadece LLM)

function kiyasKarti() {
  const kart = $("#kiyas-kart");
  const k = D.kiyas;
  kart.hidden = !k;
  if (!k) return;
  if (!k.atamalar) {
    doldur($("#kiyas-ozet"), el("div", { class: "kutu uyari" }, k.cozum_yok_dedi
      ? `Sadece LLM “çözüm yok” dedi. ${k.aciklama || ""}`
      : `Sadece LLM program vermedi: ${k.hata || "bilinmeyen hata"}`));
    doldur($("#kiyas-ihlaller"));
    doldur($("#kiyas-gorunum"));
    doldur($("#kiyas-varlik"));
    doldur($("#kiyas-izgara"));
    return;
  }
  const ihlal = k.temel_ihlaller.length;
  doldur($("#kiyas-ozet"), 
    el("div", { class: `kutu ${k.gecerli ? "iyi" : "kotu"}` },
      el("b", {}, k.gecerli ? "Geçerli program. " : "Geçersiz program. "),
      `${k.atama_sayisi} atama (${k.gereken_saat} ders saati gerekiyordu) · ${ihlal} temel kural ihlali.`),
    el("p", { class: "ikincil-metin kucuk" },
      "Aynı model programı çözücüsüz, tek başına yazdı. Kırmızı hücre: aynı saate konmuş birden çok ders; ⚠ işaretli sınıf, hoca ya da derslikte çakışma var. Zincirin programı yukarıda; onu çözücü kurdu."),
  );
  doldur($("#kiyas-ihlaller"), ...k.temel_ihlaller.slice(0, 15).map((m) => el("li", {}, m)),
    ihlal > 15 ? el("li", { class: "ikincil-metin" }, `… ve ${ihlal - 15} ihlal daha`) : null);
  const turler = Object.keys(GORUNUM_ADLARI);
  const cakisan = Object.fromEntries(turler.map((t) => [t, cakisanVarliklar(k.atamalar, t)]));
  if (!D.kiyasGorunum) {
    // Yeni kıyas sonucunda ilk çakışma kendiliğinden gösterilir
    const ilk = turler.find((t) => cakisan[t].size);
    D.kiyasGorunum = ilk || "grup";
    D.kiyasSecili = ilk ? [...cakisan[ilk]][0] : null;
  }
  const tur = D.kiyasGorunum;
  const liste = varlikListesi(tur);
  if (!liste.some((v) => v.id === D.kiyasSecili)) D.kiyasSecili = liste[0].id;
  doldur($("#kiyas-gorunum"), turler.map((t) => el("button", {
    type: "button", role: "radio", "aria-checked": String(tur === t),
    title: cakisan[t].size ? `${cakisan[t].size} tanesinde çakışma var` : "Çakışma yok",
    onclick: () => { D.kiyasGorunum = t; D.kiyasSecili = [...cakisan[t]][0] || null; kiyasKarti(); },
  }, GORUNUM_ADLARI[t] + (cakisan[t].size ? ` ⚠ ${cakisan[t].size}` : ""))));
  doldur($("#kiyas-varlik"), liste.map((v) => {
    const cakisiyor = cakisan[tur].has(v.id);
    return el("button", {
      type: "button", "aria-pressed": String(D.kiyasSecili === v.id), class: cakisiyor ? "cakisan" : null,
      title: cakisiyor ? "Bu programda çakışma var" : v.alt,
      onclick: () => { D.kiyasSecili = v.id; kiyasKarti(); },
    }, (tur === "hoca" ? kisaHoca(v.ad) : v.ad) + (cakisiyor ? " ⚠" : ""));
  }));
  doldur($("#kiyas-izgara"), programIzgarasi(k.atamalar, tur, D.kiyasSecili));
}

const GORUNUM_ADLARI = { grup: "Sınıflar", hoca: "Hocalar", derslik: "Derslikler" };

// Aynı saatte birden çok dersi olan sınıf/hoca/derslik kimlikleri
function cakisanVarliklar(atamalar, tur) {
  const dersler = new Map(bolum().dersler.map((d) => [d.id, d]));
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

function atamaVarligi(a, tur, dersler) {
  if (tur === "derslik") return a.derslik_id;
  const d = dersler.get(a.ders_id);
  if (!d) return null;
  return tur === "grup" ? d.grup_id : d.hoca_id;
}

// ==================================================================== koşul formu

const TIPLER = [
  ["zaman_yasak", "Zaman yasağı: şu gün/saatlerde ders olmasın"],
  ["zaman_zorunlu", "Zaman zorunluluğu: dersler yalnızca şu gün/saatlerde"],
  ["ders_blok", "Blok ders: ders … saatlik bloklar halinde"],
  ["ders_derslik", "Derslik: dersin bütün saatleri şu derslikte"],
  ["gunluk_max_saat", "Günde en çok: hoca/sınıf günde en çok … saat"],
  ["bos_gun", "Boş gün: haftada en az bir gün hiç ders olmasın"],
  ["ayni_gun_olmasin", "Aynı gün olmasın: şu derslerden ikisi aynı gün olmasın"],
];

function yeniForm() {
  return {
    tip: "zaman_yasak", hedef_turu: "hoca", hedef_id: "", gunler: [], saatler: [],
    ders_id: "", blok_uzunlugu: 2, derslik_id: "", max_saat: 4, ders_idler: [], zorunlu: true, agirlik: 5,
  };
}

function formuAc() {
  if (!D.form) D.form = yeniForm();
  $("#kosul-formu").hidden = false;
  formuCiz();
  const ilk = $("#kosul-formu select");
  if (ilk) ilk.focus();
}

function formuKapat() {
  $("#kosul-formu").hidden = true;
}

function secimAlani(etiket, secenekler, deger, degisince) {
  const id = `f-${Math.random().toString(36).slice(2, 9)}`;
  return el("div", { class: "alan" },
    el("label", { class: "alan-ad", for: id }, etiket),
    el("select", { id, onchange: (e) => degisince(e.target.value) },
      secenekler.map(([v, a, kapali]) => el("option", { value: v, selected: String(v) === String(deger), disabled: kapali }, a))));
}

function ciplerAlani(etiket, ogeler, secili, degisince, kisayollar = []) {
  const kutu = el("div", { class: "cipler", role: "group", "aria-label": etiket });
  const ciz = () => {
    doldur(kutu, 
      ogeler.map(([v, a]) => el("button", {
        type: "button", "aria-pressed": String(secili.includes(v)),
        onclick: () => {
          const i = secili.indexOf(v);
          if (i >= 0) secili.splice(i, 1); else secili.push(v);
          ciz();
          degisince();
        },
      }, a)),
      kisayollar.length ? el("span", { class: "ayrac", "aria-hidden": "true" }) : null,
      kisayollar.map(([a, degerler]) => el("button", {
        type: "button", class: "kisayol",
        onclick: () => { secili.splice(0, secili.length, ...degerler); ciz(); degisince(); },
      }, a)),
    );
  };
  ciz();
  return el("div", { class: "alan genis" }, el("span", { class: "alan-ad" }, etiket), kutu);
}

function formuCiz() {
  const f = D.form;
  const b = bolum();
  const alanlar = [secimAlani("Koşul tipi", TIPLER, f.tip, (v) => { f.tip = v; formuCiz(); })];
  const hedefli = ["zaman_yasak", "zaman_zorunlu", "gunluk_max_saat", "bos_gun"].includes(f.tip);
  if (hedefli) {
    const turler = f.tip.startsWith("zaman") ? [["hoca", "Hoca"], ["grup", "Sınıf"], ["ders", "Ders"]] : [["hoca", "Hoca"], ["grup", "Sınıf"]];
    if (!turler.some(([v]) => v === f.hedef_turu)) f.hedef_turu = "hoca";
    alanlar.push(secimAlani("Hedef türü", turler, f.hedef_turu, (v) => { f.hedef_turu = v; f.hedef_id = ""; formuCiz(); }));
    const secenekler = f.hedef_turu === "hoca" ? b.hocalar.map((h) => [h.id, `${h.ad} (${h.id})`])
      : f.hedef_turu === "grup" ? b.gruplar.map((g) => [g.id, `${g.ad} (${g.id})`])
        : b.dersler.map((d) => [d.id, `${d.id} ${d.ad}`]);
    if (!secenekler.some(([v]) => v === f.hedef_id)) f.hedef_id = secenekler[0][0];
    alanlar.push(secimAlani("Hedef", secenekler, f.hedef_id, (v) => { f.hedef_id = v; onizle(); }));
  }
  if (f.tip.startsWith("zaman")) {
    alanlar.push(ciplerAlani("Günler (hiçbiri seçilmezse her gün)", b.gunler.map((g) => [g, g]), f.gunler, onizle));
    alanlar.push(ciplerAlani("Saatler (hiçbiri seçilmezse bütün gün)", b.saatler.map((s) => [s, `${iki(s)}:00`]), f.saatler, onizle,
      [["Sabah", [9, 10, 11, 12]], ["Öğleden sonra", [13, 14, 15, 16]], ["Temizle", []]]));
  }
  if (f.tip === "ders_blok" || f.tip === "ders_derslik") {
    if (!b.dersler.some((d) => d.id === f.ders_id)) f.ders_id = b.dersler[0].id;
    alanlar.push(secimAlani("Ders", b.dersler.map((d) => [d.id, `${d.id} ${d.ad} (${d.haftalik_saat} saat)`]), f.ders_id,
      (v) => { f.ders_id = v; formuCiz(); }));
    const ders = b.dersler.find((d) => d.id === f.ders_id);
    if (f.tip === "ders_blok") {
      alanlar.push(secimAlani("Blok uzunluğu", [2, 3, 4, 5, 6, 7, 8].map((n) => [n, `${n} saat${ders.haftalik_saat % n ? " (haftalık saate bölünmüyor)" : ""}`, ders.haftalik_saat % n !== 0]),
        f.blok_uzunlugu, (v) => { f.blok_uzunlugu = Number(v); onizle(); }));
    } else {
      const uygun = new Set(ders.uygun_derslikler);
      if (!uygun.has(f.derslik_id)) f.derslik_id = ders.uygun_derslikler[0] || b.derslikler[0].id;
      alanlar.push(secimAlani("Derslik", b.derslikler.map((r) => [r.id, `${r.ad} (${r.kapasite} kişi, ${r.tur})${uygun.has(r.id) ? "" : " · uygun değil"}`, !uygun.has(r.id)]),
        f.derslik_id, (v) => { f.derslik_id = v; onizle(); }));
    }
  }
  if (f.tip === "gunluk_max_saat") {
    alanlar.push(secimAlani("Günde en çok", [1, 2, 3, 4, 5, 6, 7, 8].map((n) => [n, `${n} saat`]), f.max_saat,
      (v) => { f.max_saat = Number(v); onizle(); }));
  }
  if (f.tip === "ayni_gun_olmasin") {
    const liste = el("div", { class: "ders-listesi" }, b.dersler.map((d) => el("label", { class: "onay" },
      el("input", {
        type: "checkbox", checked: f.ders_idler.includes(d.id),
        onchange: (e) => {
          f.ders_idler = e.target.checked ? [...f.ders_idler, d.id] : f.ders_idler.filter((x) => x !== d.id);
          onizle();
        },
      }), el("span", {}, `${d.id} ${d.ad}`))));
    alanlar.push(el("div", { class: "alan genis" }, el("span", { class: "alan-ad" }, "Dersler (en az iki)"), liste));
  }
  alanlar.push(secimAlani("Tür", [["zorunlu", "Zorunlu (sağlanmazsa program yok)"], ["tercih", "Tercih (mümkünse)"]],
    f.zorunlu ? "zorunlu" : "tercih", (v) => { f.zorunlu = v === "zorunlu"; formuCiz(); }));
  if (!f.zorunlu) {
    alanlar.push(secimAlani("Ağırlık", [1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => [n, `${n}${n === 5 ? " (varsayılan)" : ""}`]),
      f.agirlik, (v) => { f.agirlik = Number(v); onizle(); }));
  }
  doldur($("#kosul-formu"), 
    el("h3", { style: "margin-top:0" }, "Koşul ekle"),
    el("div", { class: "form-izgara" }, alanlar),
    el("div", { class: "onizleme", id: "onizleme", "aria-live": "polite" }),
    el("div", { class: "dugmeler satir" },
      el("button", { type: "button", class: "dugme birincil kucuk", onclick: formEkle }, "Ekle ve yeniden çöz"),
      el("button", { type: "button", class: "dugme hayalet kucuk", onclick: formuKapat }, "Kapat")),
  );
  onizle();
}

function formKosulu() {
  const f = D.form;
  const k = { tip: f.tip, zorunlu: f.zorunlu, agirlik: f.agirlik, kaynak_metin: "" };
  if (f.tip.startsWith("zaman")) {
    Object.assign(k, {
      hedef_turu: f.hedef_turu, hedef_id: f.hedef_id,
      gunler: f.gunler.length ? bolum().gunler.filter((g) => f.gunler.includes(g)) : null,
      saatler: f.saatler.length ? [...f.saatler].sort((a, b) => a - b) : null,
    });
  } else if (f.tip === "gunluk_max_saat") Object.assign(k, { hedef_turu: f.hedef_turu, hedef_id: f.hedef_id, max_saat: f.max_saat });
  else if (f.tip === "bos_gun") Object.assign(k, { hedef_turu: f.hedef_turu, hedef_id: f.hedef_id });
  else if (f.tip === "ders_blok") Object.assign(k, { ders_id: f.ders_id, blok_uzunlugu: f.blok_uzunlugu });
  else if (f.tip === "ders_derslik") Object.assign(k, { ders_id: f.ders_id, derslik_id: f.derslik_id });
  else if (f.tip === "ayni_gun_olmasin") Object.assign(k, { ders_idler: f.ders_idler });
  return k;
}

function formEksigi(k) {
  if (k.tip.startsWith("zaman") && !k.gunler && !k.saatler) return "Gün ya da saat seçin.";
  if (k.tip === "ayni_gun_olmasin" && k.ders_idler.length < 2) return "En az iki ders seçin.";
  return null;
}

let onizlemeZamanlayici = null;
function onizle() {
  clearTimeout(onizlemeZamanlayici);
  onizlemeZamanlayici = setTimeout(async () => {
    const kutu = $("#onizleme");
    if (!kutu) return;
    const k = formKosulu();
    const eksik = formEksigi(k);
    if (eksik) { doldur(kutu, el("span", { class: "rozet uyari" }, "eksik"), " ", eksik); return; }
    try {
      const sonuc = await api("/api/kosul", { bolum: D.bolumNo, kosul: k });
      doldur(kutu, el("span", { class: "rozet iyi" }, "önizleme"), " ", sonuc.aciklama,
        ` · ${k.zorunlu ? "zorunlu" : `tercih, ağırlık ${k.agirlik}`}`);
    } catch (e) {
      doldur(kutu, el("span", { class: "rozet kotu" }, "geçersiz"), " ", e.message);
    }
  }, 150);
}

async function formEkle() {
  const k = formKosulu();
  const eksik = formEksigi(k);
  if (eksik) { bildir(eksik, "kotu"); return; }
  try {
    const sonuc = await api("/api/kosul", { bolum: D.bolumNo, kosul: k });
    D.kosullar.push({ ...sonuc, etkin: true, kaynak: "elle" });
    D.duzenlendi = true;
    bildir(`Eklendi: ${sonuc.aciklama}`, "iyi");
    cozYeniden();
  } catch (e) { bildir(e.message, "kotu", 7000); }
}

// ==================================================================== JSON ve sayfa

function jsonGuncelle() {
  $("#json-gorunum").textContent = JSON.stringify(etkinSiralar().map((i) => D.kosullar[i].kosul), null, 2);
}

async function jsonGoster() {
  const pre = $("#json-gorunum");
  pre.hidden = !pre.hidden;
  if (pre.hidden) return;
  jsonGuncelle();
  try {
    await navigator.clipboard.writeText(pre.textContent);
    bildir("Etkin koşulların JSON'u panoya kopyalandı (python -m planlayici --kosullar dosya.json ile kullanılabilir).", "iyi", 6000);
  } catch (_) { /* pano izni yoksa yalnızca gösterilir */ }
}

async function sayfaIndir() {
  if (!D.cozum) return;
  try {
    const yanit = await api("/api/sayfa", {
      bolum: D.bolumNo,
      istekler: D.istekler,
      kosullar: etkinSiralar().map((i) => D.kosullar[i].kosul),
      kalite: $("#kalite").checked,
      kip: kipMetni(),
      uyarilar: D.uyarilar,
      // LLM açıklaması yalnızca şu anki koşullar için yazıldıysa gider; yoksa sayfa kural tabanlısını kullanır
      uzlasma: D.cozumGuncel && D.uzlasma && D.uzlasma.kaynak === "llm" && D.uzlasmaImzasi === imza() ? D.uzlasma : null,
      kiyas: D.kiyas,
    });
    const url = URL.createObjectURL(await yanit.blob());
    const simdi = new Date();
    const damga = `${simdi.getFullYear()}${iki(simdi.getMonth() + 1)}${iki(simdi.getDate())}_${iki(simdi.getHours())}${iki(simdi.getMinutes())}`;
    const a = el("a", { href: url, download: `ders_programi_${damga}.html` });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
    bildir("Sayfa indirildi (İndirilenler klasörü). İnternetsiz açılır; sunumda yedek olarak kullanılabilir.", "iyi", 6000);
  } catch (e) { bildir(e.message, "kotu"); }
}

// ==================================================================== bölüm verisi sekmesi

function tabloKarti(baslik, aciklama, basliklar, satirlar, genis = false) {
  return el("div", { class: `kart${genis ? " genis" : ""}` },
    el("h2", { class: "kart-baslik" }, baslik),
    aciklama ? el("p", { class: "ikincil-metin kucuk" }, aciklama) : null,
    el("div", { class: "tablo-kap" }, el("table", { class: "tablo" },
      el("thead", {}, el("tr", {}, basliklar.map(([b, sayiMi]) => el("th", { class: sayiMi ? "sayi" : null }, b)))),
      el("tbody", {}, satirlar))));
}

function veriGoster() {
  const no = D.veriBolumNo || D.bolumNo;
  const b = bolum(no);
  if (!b) return;
  for (const x of $$("#veri-bolum-secimi [data-veri-bolum]")) x.setAttribute("aria-checked", String(Number(x.dataset.veriBolum) === no));
  $("#veri-baslik").textContent = b.ad;
  const dilim = b.gunler.length * b.saatler.length;
  $("#veri-ozet").textContent = `${b.dersler.length} ders, toplam ${b.toplam_saat} ders saati · ${b.hocalar.length} hoca · ${b.derslikler.length} derslik · ${b.gruplar.length} sınıf. Hafta ${b.gunler.length} gün × ${b.saatler.length} saat = ${dilim} dilim. İsteklerde hocaları adıyla, dersleri adıyla ya da koduyla yazabilirsiniz.`;
  const hoca = new Map(b.hocalar.map((h) => [h.id, h.ad]));
  const grup = new Map(b.gruplar.map((g) => [g.id, g.ad]));
  const derslik = new Map(b.derslikler.map((r) => [r.id, r.ad]));
  const ders = new Map(b.dersler.map((d) => [d.id, d.ad]));
  doldur($("#veri-icerik"), 
    tabloKarti("Dersler", "Renk, Planla sekmesindeki programda dersin rengidir.",
      [["Kod"], ["Ad"], ["Hoca"], ["Sınıf"], ["Saat", true], ["Tür"], ["Uygun derslikler"]],
      b.dersler.map((d, i) => el("tr", {},
        el("td", {}, el("span", { class: "renk-kare", style: `--h:${Math.round((360 * i) / b.dersler.length)}`, "aria-hidden": "true" }), d.id),
        el("td", {}, d.ad), el("td", {}, hoca.get(d.hoca_id) || d.hoca_id), el("td", {}, grup.get(d.grup_id) || d.grup_id),
        el("td", { class: "sayi" }, d.haftalik_saat), el("td", {}, d.derslik_turu === "lab" ? "laboratuvar" : "sınıf"),
        el("td", {}, d.uygun_derslikler.map((r) => derslik.get(r) || r).join(", ")))), true),
    tabloKarti("Hocalar", "Haftalık yük: hocanın derslerinin toplam saati.",
      [["Kimlik"], ["Ad"], ["Haftalık saat", true], ["Dersleri"]],
      b.hocalar.map((h) => el("tr", {}, el("td", {}, h.id), el("td", {}, h.ad), el("td", { class: "sayi" }, h.saat),
        el("td", {}, h.dersler.map((x) => `${x} ${ders.get(x) || ""}`.trim()).join(", "))))),
    tabloKarti("Sınıflar", `Doluluk: sınıfın ders saatinin ${dilim} dilime oranı.`,
      [["Kimlik"], ["Ad"], ["Öğrenci", true], ["Haftalık saat", true], ["Doluluk"]],
      b.gruplar.map((g) => el("tr", {}, el("td", {}, g.id), el("td", {}, g.ad), el("td", { class: "sayi" }, g.ogrenci_sayisi),
        el("td", { class: "sayi" }, g.saat),
        el("td", {}, el("div", { class: "doluluk" },
          el("div", { class: "cubuk", role: "img", "aria-label": `%${Math.round((100 * g.saat) / dilim)}` }, el("i", { style: `width:${(100 * g.saat) / dilim}%` })),
          el("span", { class: "ikincil-metin kucuk" }, `%${Math.round((100 * g.saat) / dilim)}`)))))),
    tabloKarti("Derslikler", "Bir ders yalnızca türü uyan ve sınıfı sığan dersliğe konabilir.",
      [["Kimlik"], ["Ad"], ["Tür"], ["Kapasite", true]],
      b.derslikler.map((r) => el("tr", {}, el("td", {}, r.id), el("td", {}, r.ad),
        el("td", {}, r.tur === "lab" ? "laboratuvar" : "sınıf"), el("td", { class: "sayi" }, r.kapasite)))),
  );
}

// ==================================================================== deney sonuçları sekmesi

async function sonuclariYukle() {
  D.sonuclarYuklendi = true;
  const sec = $("#etiket-secimi");
  const etiket = sec.value || "faz3,faz4";
  const kap = $("#sonuc-icerik");
  kap.style.opacity = "0.55";
  try {
    D.sonuc = await api(`/api/sonuclar?etiket=${encodeURIComponent(etiket)}`);
  } catch (e) {
    doldur(kap, el("div", { class: "kutu kotu" }, e.message));
    return;
  } finally {
    kap.style.opacity = "";
  }
  const d = D.sonuc;
  if (!sec.options.length || sec.dataset.dosya !== String(d.dosya_sayisi)) {
    sec.dataset.dosya = String(d.dosya_sayisi);
    const secenekler = [["faz3,faz4", "faz3 + faz4 (rapordaki ölçümler)"], ["faz3", "faz3 (ana deney)"], ["faz4", "faz4 (genelleme ve model kıyası)"]];
    for (const e of d.etiketler) if (!secenekler.some(([v]) => v === e)) secenekler.push([e, e]);
    doldur(sec, ...secenekler.map(([v, a]) => el("option", { value: v, selected: v === etiket }, a)));
  }
  if (!d.dosya_sayisi) {
    doldur(kap, el("div", { class: "kart metin" },
      el("h2", {}, "Ölçüm sonucu yok"),
      el("p", {}, "Sonuç dosyaları repoya girmiyor. Bu sekme şu klasördeki JSON dosyalarını okur: ", el("code", {}, d.klasor)),
      el("p", {}, "Ekipte paylaşılan sonuclar_yedek_2026-12-07.zip dosyasını açıp içindeki sonuclar klasörünün içeriğini bu klasöre kopyalayın, sonra Yenile'ye basın. Adımlar docs/EKIP_REHBERI.md, bölüm 4'te."),
      el("p", { class: "ikincil-metin" }, "Kendi ölçümlerinizi python -m planlayici.degerlendirme ile koşarsanız onlar da burada görünür.")));
    doldur($("#olcut-secimi"));
    return;
  }
  const olcut = $("#olcut-secimi");
  const satirlar = (d.bolumler[0] && d.bolumler[0].satirlar) || [];
  const onceki = olcut.value;
  doldur(olcut, ...satirlar.map((s, i) => el("option", { value: String(i) }, s.baslik)));
  if (onceki && Number(onceki) < satirlar.length) olcut.value = onceki;
  sonuclariCiz();
}

function sonuclariCiz() {
  const d = D.sonuc;
  if (!d || !d.dosya_sayisi) return;
  const p = d.programlar;
  const kpi = (baslik, s, iyiMi, alt) => el("div", { class: "kpi" },
    el("div", { class: "etiket" },
      el("span", { class: `durum-ikon ${iyiMi ? "iyi" : "kotu"}`, "aria-hidden": "true" }, iyiMi ? "✓" : "✕"), baslik),
    el("div", { class: "deger" }, String(s.gecerli), el("small", {}, ` / ${s.program} program geçerli`)),
    el("div", { class: "alt" }, alt));
  const kpiler = el("div", { class: "kpi-satiri" },
    kpi("Zincir (bizim yöntem)", p.zincir, p.zincir.gecerli === p.zincir.program, `${p.zincir.kosu} koşu · ${p.zincir.senaryo} senaryo denemesi`),
    kpi("Sadece LLM", p.sadece_llm, p.sadece_llm.program > 0 && p.sadece_llm.gecerli === p.sadece_llm.program, `${p.sadece_llm.kosu} koşu · ${p.sadece_llm.senaryo} senaryo denemesi`),
    kpi("Altın koşullar (LLM'siz üst sınır)", p.altin, p.altin.gecerli === p.altin.program, `${p.altin.kosu} koşu · ${p.altin.senaryo} senaryo denemesi`));
  const aciklama = el("p", { class: "ikincil-metin kucuk" },
    "Program veren senaryo denemelerinde temel kurallara (çakışma, kapasite, ders saati) uyan program sayısı. Çözülemez senaryolarda doğru davranış program vermemektir; bu yüzden toplamlar senaryo sayısından az.");

  const sira = Number($("#olcut-secimi").value || 0);
  const satirBasligi = (d.bolumler[0] && d.bolumler[0].satirlar[sira] && d.bolumler[0].satirlar[sira].baslik) || "";
  const sureMi = /Süre/.test(satirBasligi);
  let enBuyuk = 1;
  if (sureMi) {
    enBuyuk = Math.max(0.1, ...d.bolumler.flatMap((b) => Object.values(b.satirlar[sira].hucreler).map((h) => h.ort || 0)));
  }
  const metreler = el("div", { class: "metre-izgara" }, d.bolumler.map((b) => {
    const satir = b.satirlar[sira];
    return el("div", { class: "kart" },
      el("h2", { class: "kart-baslik" }, `Bölüm ${b.no}: ${b.ad}`),
      el("p", { class: "ikincil-metin kucuk" }, satir ? satir.baslik : ""),
      el("div", { class: "metre-listesi" }, b.modeller.map((m) => {
        const h = satir && satir.hucreler[m];
        const ort = h ? h.ort : null;
        const deger = ort == null ? "–" : virgul(h.ort_metin) + (sureMi ? " sn" : "");
        const ayrinti = h && h.n ? `${m} · ${b.ad}\n${virgul(h.metin)}${sureMi ? " sn" : ""} · ${h.n} koşu` : `${m}: bu ölçüt için koşu yok`;
        const genislik = ort == null ? 0 : Math.max(0, Math.min(100, (100 * ort) / enBuyuk));
        const metre = el("div", { class: "metre", tabindex: "0", role: "img", "aria-label": ayrinti.replace("\n", ": ") },
          el("i", { style: `width:${genislik}%` }));
        ipucuBagla(metre, ayrinti);
        return [el("span", { class: "ad" }, m), metre, el("span", { class: "deger" }, deger)];
      })));
  }));

  const tablolar = el("div", { class: "sonuc-tablolari" }, d.bolumler.map((b) => tabloKarti(
    `Bölüm ${b.no}: bütün ölçütler`,
    "Her hücre o modelin koşularının ortalaması ± sapması. Sapma yalnızca tekrarlar arasındaki oynamayı gösterir; setler küçük olduğu için tek bir senaryo oranı 0,25–0,33 oynatır.",
    [["Ölçüt"], ...b.modeller.map((m) => [m, true])],
    b.satirlar.map((s) => el("tr", {}, el("td", {}, s.baslik), b.modeller.map((m) => {
      const h = s.hucreler[m];
      const yazi = h ? virgul(h.metin) : "–";
      return el("td", { class: "sayi", title: h ? `${h.n} koşu` : null }, yazi);
    }))),
    true)));

  doldur($("#sonuc-icerik"), kpiler, aciklama, metreler, tablolar,
    el("p", { class: "ikincil-metin kucuk" },
      `${d.dosya_sayisi} sonuç dosyası okundu (${d.klasor}). Sayılar `,
      el("code", {}, `python -m planlayici.degerlendirme.rapor --etiket ${d.etiket || "…"} --model-kiyasi`),
      " ile aynı hesaptan gelir. İstemler qwen3.5:9b ve bölüm 1 ile ayarlandı; öteki modellerin sonuçlarını “bu istemlerle” diye okuyun."));
}

let ipucuKutusu = null;
function ipucuBagla(hedef, metin) {
  const goster = (x, y) => {
    if (!ipucuKutusu) { ipucuKutusu = el("div", { class: "ipucu", role: "tooltip" }); document.body.append(ipucuKutusu); }
    const [ilk, ...kalan] = metin.split("\n");
    doldur(ipucuKutusu, el("div", {}, ilk), kalan.length ? el("b", {}, kalan.join(" ")) : null);
    ipucuKutusu.hidden = false;
    const w = ipucuKutusu.offsetWidth;
    ipucuKutusu.style.left = `${Math.min(window.innerWidth - w - 8, x + 12)}px`;
    ipucuKutusu.style.top = `${y + 14}px`;
  };
  const gizle = () => { if (ipucuKutusu) ipucuKutusu.hidden = true; };
  hedef.addEventListener("pointermove", (e) => goster(e.clientX, e.clientY));
  hedef.addEventListener("pointerleave", gizle);
  hedef.addEventListener("focus", () => { const r = hedef.getBoundingClientRect(); goster(r.left, r.bottom - 10); });
  hedef.addEventListener("blur", gizle);
}
