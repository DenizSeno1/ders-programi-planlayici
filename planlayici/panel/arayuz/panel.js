"use strict";
/* Ders Programı Planlayıcı · Panel arayüzü.
   Ek kütüphane yok. Veri /api/* uç noktalarından gelir (planlayici/panel/sunucu.py).
   Betikler index.html'deki sırayla yüklenir ve üst düzey adları paylaşır:
     panel.js      yardımcılar, durum (D), form, LLM, işler, koşullar, çelişki
     akis.js       akış şeridi ve ajan kaydı
     program.js    program (pano, haftalık tablo, liste), analiz, kıyas, dışa aktarma
     baslangic.js  başlangıç ekranı, son çalıştırmalar, yenilenen sayfada kaldığı yerden devam
     deney.js      deney sonuçları sekmesi
     sistem.js     tema, kurulum denetimi, modeller, ajanların istemleri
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
const topla = (liste, f) => liste.reduce((t, x) => t + (f(x) || 0), 0);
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

function dosyaIndir(icerik, ad, tur) {
  const url = URL.createObjectURL(icerik instanceof Blob ? icerik : new Blob([icerik], { type: tur }));
  const a = el("a", { href: url, download: ad });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

function zamanDamgasi(t = new Date()) {
  return `${t.getFullYear()}${iki(t.getMonth() + 1)}${iki(t.getDate())}_${iki(t.getHours())}${iki(t.getMinutes())}`;
}

// role=tablist: tıklama ve ok tuşları. Dönen işlev bir sekmeyi seçer.
function sekmeGrubu(kap, secildi) {
  const dugmeler = $$("[role=tab]", kap);
  const sec = (d, odak = false) => {
    for (const x of dugmeler) {
      x.setAttribute("aria-selected", String(x === d));
      x.tabIndex = x === d ? 0 : -1;
    }
    if (odak) d.focus();
    secildi(d);
  };
  for (const d of dugmeler) {
    d.addEventListener("click", () => sec(d));
    d.addEventListener("keydown", (e) => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      const acik = dugmeler.filter((x) => !x.hidden);
      const j = (acik.indexOf(d) + (e.key === "ArrowRight" ? 1 : -1) + acik.length) % acik.length;
      sec(acik[j], true);
    });
  }
  return sec;
}

// role=radiogroup: data-<anahtar> değerli düğmelerden biri seçilir
function secimIsaretle(kap, anahtar, deger) {
  for (const d of $$(`[data-${anahtar}]`, kap)) d.setAttribute("aria-checked", String(d.dataset[anahtar] === String(deger)));
}
function secimGrubu(kap, anahtar, secildi) {
  for (const d of $$(`[data-${anahtar}]`, kap)) {
    d.addEventListener("click", () => {
      secimIsaretle(kap, anahtar, d.dataset[anahtar]);
      secildi(d.dataset[anahtar]);
    });
  }
}

let ipucuKutusu = null;
// Fareyle ya da odakla açılan ipucu. İlk satır açıklama, sonraki satırlar değer (kalın).
function ipucuBagla(hedef, metin) {
  const goster = (x, y) => {
    if (!ipucuKutusu) { ipucuKutusu = el("div", { class: "ipucu", role: "tooltip" }); document.body.append(ipucuKutusu); }
    const [ilk, ...kalan] = (typeof metin === "function" ? metin() : metin).split("\n");
    doldur(ipucuKutusu, el("div", {}, ilk), kalan.map((s) => el("b", {}, s)));
    ipucuKutusu.hidden = false;
    const { offsetWidth: w, offsetHeight: h } = ipucuKutusu;
    ipucuKutusu.style.left = `${Math.max(8, Math.min(window.innerWidth - w - 8, x + 12))}px`;
    ipucuKutusu.style.top = `${y + 14 + h > window.innerHeight ? y - h - 10 : y + 14}px`;
  };
  const gizle = () => { if (ipucuKutusu) ipucuKutusu.hidden = true; };
  hedef.addEventListener("pointermove", (e) => goster(e.clientX, e.clientY));
  hedef.addEventListener("pointerleave", gizle);
  hedef.addEventListener("focus", () => {
    if (!hedef.matches(":focus-visible")) return;
    const r = hedef.getBoundingClientRect();
    goster(r.left, r.bottom - 10);
  });
  hedef.addEventListener("blur", gizle);
  return hedef;
}

// ==================================================================== durum

const D = {
  durum: null,
  llm: null,
  bolumler: {},
  senaryolar: [],
  bolumNo: 1,
  veriBolumNo: null,
  // --- gösterilen sonuç (baslangic.js SAKLANAN alanlarıyla geri yükler)
  kosullar: [],        // {kosul, aciklama, ilgili_dersler, etkin, kaynak: llm|altin|elle, istek_no, etikette}
  gonderilen: [],      // son çözüme giden koşulların D.kosullar içindeki sıraları
  cozum: null,
  uzlasma: null,
  uzlasmaImzasi: null,
  kiyas: null,
  altin: null,         // istekler bir senaryonunkiyse: altın etiketle karşılaştırma
  uyarilar: [],
  istekBilgileri: [],
  istekler: [],
  kip: "",
  duzenlendi: false,   // sonuç geldikten sonra koşullar elle değişti mi
  eklenen: 0,          // programa sonradan eklenen istek sayısı
  sonProgram: null,    // son kurulan programın atamaları; sonraki çözüm bunu korur (araya çelişki girse de)
  oncekiProgram: null, // gösterilen sonuç hangi programın üstüne kuruldu
  degisim: null,       // ona göre neler yer değiştirdi (planlayici/degerlendirme/degisim.py)
  kullanim: null,
  izler: [],           // bu sonucu üreten işlerin adımları ve LLM çağrıları (akis.js)
  // --- görünüm
  gevsetme: null,      // {imza, oneriler, hata}: çelişen koşulların en küçük gevşetmeleri
  cozumGuncel: false,
  cozSayaci: 0,
  cozHatasi: null,
  cozuluyor: false,    // gösterilecek sonuç yokken LLM'siz çözüm sürüyor
  uzunCozum: false,    // yeniden çözüm 3 saniyeyi geçti: bant nedenini yazar
  altSekme: "sonuc",
  duzen: "pano",
  gorunum: "grup",
  secili: "hepsi",
  kiyasGorunum: null,
  kiyasSecili: null,
  vurguKosul: null,
  form: null,
  // --- işler
  mesgul: false,
  canli: null,         // süren işin sunucudan gelen son hâli
  yarimIs: null,       // hata veren ya da durdurulan planlama
  ayar: {},
};

const AYAR_ANAHTARI = "planlayici-panel";
const ONAYLAR = [["#oz-kontrol", "ozKontrol"], ["#kalite", "kalite"], ["#kiyas", "kiyas"], ["#kayit-hizi", "kayitHizi"]];

function ayarlariYukle() {
  try { D.ayar = JSON.parse(localStorage.getItem(AYAR_ANAHTARI) || "{}"); } catch (_) { D.ayar = {}; }
  if (D.ayar.bolumNo === 1 || D.ayar.bolumNo === 2) D.bolumNo = D.ayar.bolumNo;
  for (const [id, anahtar] of ONAYLAR) if (typeof D.ayar[anahtar] === "boolean") $(id).checked = D.ayar[anahtar];
}

function ayarKaydet() {
  D.ayar.bolumNo = D.bolumNo;
  D.ayar[`istekler${D.bolumNo}`] = $("#istekler").value;
  if ($("#model").value) D.ayar.model = $("#model").value;
  for (const [id, anahtar] of ONAYLAR) D.ayar[anahtar] = $(id).checked;
  try { localStorage.setItem(AYAR_ANAHTARI, JSON.stringify(D.ayar)); } catch (_) { /* gizli kip */ }
  ayarOzeti();
}

const bolum = (no = D.bolumNo) => D.bolumler[no];
const senaryo = () => D.senaryolar.find((s) => s.id === $("#senaryo").value) || null;
const imza = () => JSON.stringify(D.gonderilen.map((i) => D.kosullar[i].kosul));
const etkinSiralar = () => D.kosullar.map((k, i) => (k.etkin ? i : -1)).filter((i) => i >= 0);
const llmHazir = () => Boolean(D.llm && D.llm.ulasilabilir && $("#model").value);
const kayittanMi = () => Boolean(D.llm && D.llm.kayit && D.llm.kayit.kip === "oynat");

// ==================================================================== açılış

async function basla() {
  ayarlariYukle();
  temayiKur();
  try {
    const [durum, senaryolar, b1, b2] = await Promise.all([
      api("/api/durum"), api("/api/senaryolar"), api("/api/bolum/1"), api("/api/bolum/2"),
    ]);
    D.durum = durum;
    D.senaryolar = senaryolar;
    D.bolumler = { 1: b1, 2: b2 };
  } catch (e) {
    $("#baslangic").prepend(el("div", { class: "kutu kotu" }, `Panel verisi yüklenemedi: ${e.message}`));
    return;
  }
  bolumSecimleriniKur();
  olaylariBagla();
  bolumAyarla(D.bolumNo);
  llmGoster(D.durum.llm);
  sekmeleriKur();
  baslangicCiz();
  gorunumuAyarla();
  await kaldiginYerdenDevam();
}

document.addEventListener("DOMContentLoaded", basla);

function sekmeleriKur() {
  const kap = $(".sekmeler");
  const sec = sekmeGrubu(kap, (d) => {
    for (const x of $$("[role=tab]", kap)) $("#" + x.getAttribute("aria-controls")).hidden = x !== d;
    const ad = d.dataset.sekme;
    if (ad === "sonuclar") deneySekmesiAcildi();
    if (ad === "veri") veriGoster();
    if (ad === "nasil") istemleriGoster();
    if (ad === "sistem") sistemSekmesiAcildi();
    history.replaceState(null, "", "#" + ad);
    window.scrollTo(0, 0);
  });
  const adresten = () => $$("[role=tab]", kap).find((d) => "#" + d.dataset.sekme === location.hash);
  if (adresten()) sec(adresten());
  window.addEventListener("hashchange", () => { if (adresten()) sec(adresten()); });
}

function olaylariBagla() {
  $("#senaryo").addEventListener("change", senaryoSecildi);
  $("#istekler").addEventListener("input", () => { ayarKaydet(); senaryoyuEsle(); });
  $("#istekler").addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || !(e.ctrlKey || e.metaKey)) return;
    e.preventDefault();
    if ($("#ekle-dugme").hidden) planla(); else istekleriProgramaEkle();
  });
  $("#model").addEventListener("change", () => { ayarKaydet(); llmGoster(D.llm); });
  for (const id of ["#oz-kontrol", "#kiyas", "#kayit-hizi"]) $(id).addEventListener("change", ayarKaydet);
  // Eldeki program korunsaydı kalite aşamasının düzelteceği bir şey kalmazdı: baştan kurulur
  $("#kalite").addEventListener("change", () => { ayarKaydet(); if (D.cozum && !D.mesgul) cozYeniden({ bastan: true }); });
  $("#planla-dugme").addEventListener("click", planla);
  $("#ekle-dugme").addEventListener("click", istekleriProgramaEkle);
  $("#durdur-dugme").addEventListener("click", durdur);
  $("#altin-dugme").addEventListener("click", altinCoz);
  $("#elle-dugme").addEventListener("click", elleKur);
  $("#geri-dugme").addEventListener("click", baslangicaDon);
  $("#kosul-ekle-dugme").addEventListener("click", () => (D.form && !$("#kosul-formu").hidden ? formuKapat() : formuAc()));
  $("#json-dugme").addEventListener("click", jsonGoster);
  $("#sayfa-dugme").addEventListener("click", sayfaIndir);
  $("#uzlas-dugme").addEventListener("click", uzlastir);
  $("#isit-dugme").addEventListener("click", modeliIsit);
  $("#bosalt-dugme").addEventListener("click", digerleriniBosalt);
  $("#llm-yenile").addEventListener("click", llmYenile);
  llmKartiniKur();
  D.altSec = sekmeGrubu($("#sonuc-sekmeleri"), (d) => { D.altSekme = d.dataset.alt; gorunumuAyarla(); });
  programOlaylari();
  baslangicOlaylari();
  deneyOlaylari();
  sistemOlaylari();
}

function altSekmeAc(ad) {
  D.altSec($(`#alt-${ad}`));
}

// Hangi parça görünür: başlangıç ekranı, süren (ya da yarım kalan) planlama, sonuç
function gorunumuAyarla() {
  const planlaniyor = Boolean(D.canli && D.canli.tur === "planla");
  const sonucVar = Boolean(D.cozum) && !planlaniyor;
  const yarim = Boolean(D.yarimIs) && !sonucVar && !planlaniyor;
  const cozuluyor = !sonucVar && !planlaniyor && (D.cozuluyor || Boolean(D.cozHatasi));
  $("#baslangic").hidden = planlaniyor || sonucVar || yarim || cozuluyor;
  $("#serit-kart").hidden = !(planlaniyor || sonucVar || yarim || cozuluyor);
  $("#geri-dugme").hidden = planlaniyor;
  $("#sonuc").hidden = !sonucVar;
  $("#sonuc-sekmeleri").hidden = !sonucVar;
  $("#g-sonuc").hidden = !(sonucVar && D.altSekme === "sonuc");
  $("#g-analiz").hidden = !(sonucVar && D.altSekme === "analiz");
  $("#g-kiyas").hidden = !(sonucVar && D.altSekme === "kiyas");
  $("#g-ajan").hidden = !(sonucVar ? D.altSekme === "ajan" : planlaniyor || yarim);
}

// ==================================================================== bölüm, senaryo, istekler

const bolumAdi = (b) => b.kisa_ad.replace(" Mühendisliği", "");

function bolumSecimleriniKur() {
  doldur($("#bolum-secimi"), D.durum.bolumler.map((b) => el("button", {
    type: "button", role: "radio", "aria-checked": "false", title: b.ad, dataset: { bolum: b.no },
    onclick: () => bolumDegisti(b.no),
  }, bolumAdi(b))));
  doldur($("#veri-bolum-secimi"), D.durum.bolumler.map((b) => el("button", {
    type: "button", role: "radio", "aria-checked": "false", title: b.ad, dataset: { vbolum: b.no },
    onclick: () => { D.veriBolumNo = b.no; veriGoster(); },
  }, bolumAdi(b))));
}

function bolumDegisti(no) {
  if (D.mesgul) { bildir("Bir LLM işi sürüyor; bitince bölüm değiştirebilirsiniz.", "kotu"); return; }
  if (no === D.bolumNo) return;
  ayarKaydet();
  bolumAyarla(no);
  sonucuTemizle();
  gorunumuAyarla();
}

// Formu bölüme göre kurar; gösterilen sonuca dokunmaz
function bolumAyarla(no) {
  D.bolumNo = no;
  secimIsaretle($("#bolum-secimi"), "bolum", no);
  $("#istekler").value = D.ayar[`istekler${no}`] ?? "";
  doldur($("#senaryo"),
    el("option", { value: "" }, "Senaryo seçin"),
    [[true, "Çözülebilir"], [false, "Çelişkili (çözümü yok)"]].map(([cozulur, ad]) => el("optgroup", { label: ad },
      D.senaryolar.filter((s) => s.bolum === no && s.cozulebilir === cozulur).map((s) => el("option", { value: s.id },
        `${s.id} · ${s.istekler.length} istek · ${s.istekler[0]}`)))));
  orneklerGoster();
  senaryoyuEsle();
  ayarKaydet();
}

const istekListesi = () => $("#istekler").value.split("\n").map((s) => s.trim()).filter(Boolean);

function senaryoSecildi() {
  const s = senaryo();
  if (s) {
    $("#istekler").value = s.istekler.join("\n");
    ayarKaydet();
  }
  senaryoBilgisi();
}

// İstekler elle değişince seçili senaryo da güncel kalır (altın koşullar yalnızca o istekler içindir)
function senaryoyuEsle() {
  const metin = istekListesi().join("\n");
  const s = D.senaryolar.find((x) => x.bolum === D.bolumNo && x.istekler.join("\n") === metin);
  $("#senaryo").value = s ? s.id : "";
  senaryoBilgisi();
  ekleDugmesi();
}

function senaryoBilgisi() {
  const s = senaryo();
  const kutu = $("#senaryo-bilgi");
  const altin = $("#altin-dugme");
  altin.disabled = !s || D.mesgul;
  altin.title = s ? `${s.id} senaryosunun elle etiketlenmiş (altın) koşullarıyla, LLM'siz çöz` : "Önce bir senaryo seçin";
  kutu.hidden = !s;
  if (!s) return;
  const not = s.aciklama.replace(/^(COZULEMEZ|COZULEBILIR)[^.]*\.\s*/i, "");
  doldur(kutu,
    el("div", {},
      s.cozulebilir ? el("span", { class: "rozet iyi" }, "Çözülebilir") : el("span", { class: "rozet kotu" }, "Çelişkili"),
      ` ${s.istekler.length} istek · ${s.beklenen_kosullar.length} altın koşul`),
    not ? el("details", {}, el("summary", {}, "Beklenen sonuç"), el("p", { class: "kucuk" }, not)) : null,
  );
}

function orneklerGoster() {
  const gorulen = new Set();
  const liste = [];
  const ekle = (i) => {
    const anahtar = i.toLocaleLowerCase("tr").replace(/[.!?\s]+$/u, "");
    if (!gorulen.has(anahtar) && liste.length < 8) { gorulen.add(anahtar); liste.push(i); }
  };
  // Örnek istekler sunucudan gelir (islemler.ORNEK_ISTEKLER; kayıttan oynatma da bunları kaydeder)
  ornekIstekler(D.bolumNo).forEach(ekle);
  for (const s of D.senaryolar) if (s.bolum === D.bolumNo && s.cozulebilir) s.istekler.forEach(ekle);
  doldur($("#ornekler"), liste.map((i) => el("button", {
    type: "button", title: `İsteklere ekle: ${i}`, onclick: () => istekEkle(i),
  }, "+ " + i)));
}

const ornekIstekler = (no) => ((D.durum && D.durum.ornek_istekler) || {})[no] || [];

function istekEkle(metin, odak = true) {
  const t = $("#istekler");
  t.value = (t.value.trim() ? t.value.trimEnd() + "\n" : "") + metin;
  ayarKaydet();
  senaryoyuEsle();
  if (odak) t.focus();
}

function ayarOzeti() {
  const p = [$("#model").value || "model yok", `öz-kontrol ${$("#oz-kontrol").checked ? "açık" : "kapalı"}`];
  if (!$("#kalite").checked) p.push("kalite kapalı");
  if ($("#kiyas").checked) p.push("kıyas açık");
  $("#ayar-ozeti").textContent = p.join(" · ");
}

// İşi başlatan istekten formu geri kurar (süren işe ya da eski bir çalıştırmaya dönünce)
function formuDoldur(g) {
  if (g.bolum !== D.bolumNo) bolumAyarla(g.bolum);
  $("#istekler").value = (g.istekler || []).join("\n");
  if (g.model && D.llm && D.llm.modeller.includes(g.model)) $("#model").value = g.model;
  for (const [id, alan] of [["#oz-kontrol", "llm_kontrol"], ["#kalite", "kalite"], ["#kiyas", "kiyas"]]) {
    if (typeof g[alan] === "boolean") $(id).checked = g[alan];
  }
  senaryoyuEsle();
  ayarKaydet();
}

// ==================================================================== yerel LLM

function llmKartiniKur() {
  const cip = $("#llm-cip");
  const kart = $("#llm-kart");
  const ac = (acik) => { kart.hidden = !acik; cip.setAttribute("aria-expanded", String(acik)); };
  cip.addEventListener("click", () => { ac(kart.hidden); if (!kart.hidden && !D.mesgul) llmYenile(); });
  document.addEventListener("click", (e) => { if (!kart.hidden && !kart.contains(e.target) && !cip.contains(e.target)) ac(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !kart.hidden) { ac(false); cip.focus(); } });
}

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
  $("#kayit-hizi-alani").hidden = !(kayit && kayit.kip === "oynat");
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
    llmDegisti();
    return;
  }
  const onceki = sec.value || D.ayar.model;
  sec.disabled = D.mesgul;
  doldur(sec, llm.modeller.map((m) => el("option", { value: m }, m + (m === "gemma4:12b" ? " (önerilen)" : ""))));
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
    llmDegisti();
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
    el("div", {}, `Düşünme: ${llm.dusunme === "none" ? "kapalı" : llm.dusunme} · ${llm.modeller.length} model kurulu`),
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
  llmDegisti();
}

// LLM'in durumuna bağlı her şey: düğmeler, not, ayar özeti, başlangıç kartları, model tablosu
function llmDegisti() {
  const hazir = llmHazir();
  $("#llm-cip").title = `${$("#llm-cip-metin").textContent}. Ayrıntı için tıklayın.`; // dar ekranda yazı kısalıyor
  $("#planla-dugme").disabled = !hazir || D.mesgul;
  const not = $("#planla-not");
  not.hidden = hazir;
  not.textContent = hazir ? "" : "LLM kapalı: bir senaryoyu altın koşullarıyla çözebilir ya da koşulları elle kurabilirsiniz.";
  ayarOzeti();
  ekleDugmesi();
  demolariCiz();
  modelleriGoster();
}

async function llmYenile() {
  try { llmGoster(await api("/api/llm")); } catch (e) { bildir(e.message, "kotu"); }
}

function modeliIsit(e, model = $("#model").value) {
  isBaslat("/api/llm/isit", { model });
}

function isitBitti(is) {
  bildir(`${is.sonuc.model} hazır.`, "iyi");
  llmYenile();
}

async function modelBosalt(ad) {
  try {
    await api("/api/llm/bosalt", { model: ad });
    bildir(`${ad} bellekten çıkarıldı.`, "iyi");
  } catch (e) { bildir(e.message, "kotu"); }
}

async function digerleriniBosalt() {
  const secili = $("#model").value;
  for (const m of ((D.llm && D.llm.yuklu) || []).filter((x) => x.ad !== secili)) await modelBosalt(m.ad);
  llmYenile();
}

// ==================================================================== arka plan işleri

// İş bitince çalışan işlev işin türünden bulunur, girdisi sunucudan gelir: sayfa yenilense de iş kaldığı
// yerden izlenir (baslangic.js, kaldiginYerdenDevam)
const IS_TURLERI = {
  planla: { ad: "Planlama", bitti: (is) => planlaBitti(is) },
  ekle: { ad: "İstek ekleme", bitti: (is) => ekleBitti(is) },
  uzlas: { ad: "Çelişkinin açıklanması", bitti: (is) => uzlasBitti(is) },
  kiyas: { ad: "Kıyas", bitti: (is) => kiyasBitti(is) },
  isit: { ad: "Model yükleme", bitti: (is) => isitBitti(is) },
};

function mesgulYap(mesgul) {
  D.mesgul = mesgul;
  $("#planla-dugme").hidden = mesgul;
  const d = $("#durdur-dugme");
  d.hidden = !mesgul;
  d.disabled = false;
  d.textContent = "Durdur";
  for (const id of ["#elle-dugme", "#senaryo", "#kosul-ekle-dugme", "#uzlas-dugme", "#sayfa-dugme", "#istekler"]) $(id).disabled = mesgul;
  for (const b of $$("#bolum-secimi button")) b.disabled = mesgul;
  senaryoBilgisi();
  llmGoster(D.llm);
  if (D.cozum) { kosulTablosu(); degisimKutusu(); }
  if (D.cozumGuncel) celiskiKarti();
}

// Sonucun başı görünmüyorsa oraya kaydırır: tek sütunda sonuç formun altındadır, geniş ekranda sayfa önceki
// sonucun aşağısında kalmış olabilir
function sonucaKaydir() {
  const alan = $("#sonuc-alani");
  if (window.matchMedia("(max-width: 1000px)").matches || alan.getBoundingClientRect().top < 0) {
    const azHareket = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    alan.scrollIntoView({ behavior: azHareket ? "auto" : "smooth", block: "start" });
  }
}

async function isBaslat(yol, govde) {
  if (D.mesgul) { bildir("Bir LLM işi zaten sürüyor.", "kotu"); return; }
  const tur = yol.split("/").pop();
  D.canli = { tur, girdi: govde, durum: "calisiyor", adimlar: [], cagrilar: [], gecen_sn: 0 };
  mesgulYap(true);
  isGoster();
  if (tur === "planla" || tur === "ekle") sonucaKaydir(); // öbür işler sonucun içinden başlar, yer değişmesin
  let isId;
  try {
    isId = (await api(yol, govde)).is;
  } catch (e) {
    await isKapandi({ ...D.canli, durum: "hata", hata: e.message });
    return;
  }
  await isIzle(isId);
}

async function isIzle(isId) {
  if (!D.mesgul) mesgulYap(true);
  for (;;) {
    let is;
    try {
      is = await api(`/api/is/${isId}`);
    } catch (e) {
      await isKapandi({ ...(D.canli || { tur: "planla", adimlar: [], cagrilar: [] }), durum: "hata", hata: e.message });
      return;
    }
    if (is.durum !== "calisiyor") { await isKapandi(is); return; }
    D.canli = is;
    isGoster();
    await bekle(400);
  }
}

function isGoster() {
  const is = D.canli;
  $("#is-hata").hidden = true;
  if (is.tur === "isit") {
    $("#llm-cip-metin").textContent = `Model yükleniyor… ${sn(is.gecen_sn)}`;
    return;
  }
  gorunumuAyarla();
  seridiCiz();
  ajanKaydi();
  if (is.tur === "kiyas") kiyasSekmesi();
  if (is.tur === "uzlas") $("#uzlas-dugme").textContent = `Uzlaştırıcı çalışıyor… ${sn(is.gecen_sn)}`;
}

async function isKapandi(is) {
  D.canli = null;
  $("#uzlas-dugme").textContent = "LLM'e açıklat";
  mesgulYap(false);
  const tanim = IS_TURLERI[is.tur] || { ad: "İş" };
  if (is.durum === "bitti") {
    try { await tanim.bitti(is); } catch (e) { console.error(e); bildir(`Sonuç gösterilemedi: ${e.message}`, "kotu"); }
    return;
  }
  const durduruldu = is.durum === "durduruldu";
  const mesaj = durduruldu ? `${tanim.ad} durduruldu.` : is.hata || "Bilinmeyen hata";
  if (is.tur === "planla") {
    D.yarimIs = izOzeti(is);
    isHatasi(mesaj, !durduruldu);
  }
  gorunumuAyarla();
  seridiCiz();
  ajanKaydi();
  kiyasSekmesi();
  bildir(mesaj, durduruldu ? "bilgi" : "kotu", durduruldu ? 4500 : 8000);
}

function isHatasi(mesaj, hataMi) {
  const h = $("#is-hata");
  h.textContent = mesaj;
  h.className = `kutu ${hataMi ? "kotu" : "uyari"}`;
  h.hidden = false;
}

async function durdur() {
  if (!D.canli || !D.canli.id) return;
  const d = $("#durdur-dugme");
  d.disabled = true;
  d.textContent = "Süren cevap bitince duracak…";
  try { await api(`/api/is/${D.canli.id}/durdur`, {}); } catch (e) { bildir(e.message, "kotu"); }
}

// ==================================================================== planlama kipleri

function planla() {
  if (D.mesgul) return;
  if (!llmHazir()) { bildir("LLM sunucusu kapalı ya da model seçilmedi.", "kotu"); return; }
  const istekler = istekListesi();
  if (!istekler.length) { bildir("Önce en az bir istek yazın.", "kotu"); $("#istekler").focus(); return; }
  sonucuTemizle();
  return isBaslat("/api/planla", {
    bolum: D.bolumNo, istekler, model: $("#model").value,
    llm_kontrol: $("#oz-kontrol").checked, kalite: $("#kalite").checked, kiyas: $("#kiyas").checked,
    kayit_hizinda: $("#kayit-hizi").checked,
  });
}

function planlaBitti(is) {
  const s = is.sonuc;
  const g = is.girdi;
  const kayittan = Boolean(s.llm && s.llm.kayit === "oynat");
  sonucuTemizle();
  D.kosullar = s.kosullar.map((k, i) => ({
    ...k, etkin: true, kaynak: "llm", etikette: s.altin ? s.altin.eslesen[i] : null,
  }));
  D.istekler = s.istekler;
  D.altin = s.altin;
  D.uyarilar = s.uyarilar || [];
  D.istekBilgileri = s.istek_bilgileri || [];
  D.kip = `LLM${kayittan ? " (kayıttan)" : ""}: ${g.model} · öz-kontrol ${g.llm_kontrol ? "açık" : "kapalı"}`;
  D.kiyas = s.kiyas;
  D.kullanim = { ...(s.kullanim || {}), sure: s.sure_sn, kayittan };
  D.izler = [izOzeti(is, kayittan)];
  cozumuAl(s.cozum, D.kosullar.map((_, i) => i));
  D.uzlasma = s.uzlasma;
  D.uzlasmaImzasi = imza();
  hepsiniGoster();
  gecmiseEkle(g);
  llmYenile();
}

// ------------------------------------------------------------------ kurulmuş programa istek eklemek

// Sonuç ekrandayken istek kutusuna eklenmiş satırlar. Eski isteklerden biri silinmiş ya da değişmişse bu bir
// ekleme değildir (onun koşulları hâlâ tabloda): boş döner.
function yeniIstekler() {
  if (!D.cozum) return [];
  const kalan = istekListesi();
  for (const istek of D.istekler) {
    const i = kalan.indexOf(istek);
    if (i < 0) return [];
    kalan.splice(i, 1);
  }
  return kalan;
}

function ekleDugmesi() {
  const n = yeniIstekler().length;
  const d = $("#ekle-dugme");
  d.hidden = !n || D.mesgul || !llmHazir();
  d.textContent = n > 1 ? `Yeni ${n} isteği programa ekle` : "Yeni isteği programa ekle";
  $("#ekle-not").hidden = d.hidden;
  const p = $("#planla-dugme");
  p.classList.toggle("birincil", d.hidden);
  p.title = d.hidden ? "Ctrl+Enter" : "Bütün istekler yeniden okunur, program sıfırdan kurulur";
  p.textContent = d.hidden ? "LLM ile planla" : "LLM ile baştan planla";
}

// LLM yalnızca yeni istekleri okur; çıkan koşullar eldekilere eklenir, program korunarak yeniden çözülür
function istekleriProgramaEkle() {
  const istekler = yeniIstekler();
  if (D.mesgul || !istekler.length || !llmHazir()) return;
  return isBaslat("/api/ekle", {
    bolum: D.bolumNo, istekler, model: $("#model").value, llm_kontrol: $("#oz-kontrol").checked,
    kayit_hizinda: $("#kayit-hizi").checked,
  });
}

async function ekleBitti(is) {
  const s = is.sonuc;
  const g = is.girdi;
  const yeni = yeniIstekler();
  if (g.bolum !== D.bolumNo || !g.istekler.every((x) => yeni.includes(x))) {
    // İş başka sekmede başlamış, sayfa o sürerken açılmış: bu sonuca eklenmez
    gorunumuAyarla();
    seridiCiz();
    ajanKaydi();
    return;
  }
  const kayittan = Boolean(s.llm && s.llm.kayit === "oynat");
  const onceki = D.istekler.length;
  for (const k of D.kosullar) k.etikette = null; // istekler artık senaryonunkiler değil
  D.altin = null;
  D.kiyas = null;
  D.kosullar.push(...s.kosullar.map((k) => ({
    ...k, istek_no: k.istek_no == null ? null : onceki + k.istek_no, etkin: true, kaynak: "llm", etikette: null,
  })));
  D.istekler = [...D.istekler, ...s.istekler];
  D.eklenen += s.istekler.length;
  D.uyarilar = [...D.uyarilar, ...(s.uyarilar || [])];
  D.istekBilgileri = [...D.istekBilgileri, ...(s.istek_bilgileri || [])];
  const k = D.kullanim || {};
  D.kullanim = {
    ...k, kayittan: k.kayittan || kayittan, sure: (k.sure || 0) + s.sure_sn,
    cagri_sayisi: (k.cagri_sayisi || 0) + ((s.kullanim && s.kullanim.cagri_sayisi) || 0),
  };
  D.izler.push(izOzeti(is, kayittan));
  if (!s.kosullar.length) bildir("LLM yeni istekten koşul çıkarmadı; program aynı kaldı.", "kotu", 7000);
  ekleDugmesi();
  await cozYeniden();
  if (D.cozumGuncel) gecmiseEkle({ bolum: g.bolum, istekler: D.istekler, model: g.model, llm_kontrol: g.llm_kontrol });
}

async function altinCoz() {
  const s = senaryo();
  if (!s || D.mesgul) return;
  sonucuTemizle();
  D.kosullar = s.beklenen_kosullar.map((k) => ({ kosul: k, aciklama: "", ilgili_dersler: [], etkin: true, kaynak: "altin" }));
  D.istekler = s.istekler;
  D.kip = `LLM'siz: ${s.id} senaryosunun altın koşulları`;
  await cozYeniden();
  sonucaKaydir();
  if (D.cozum) gecmiseEkle({ bolum: D.bolumNo, istekler: s.istekler });
}

async function elleKur() {
  if (D.mesgul) return;
  sonucuTemizle();
  D.kip = "LLM'siz: elle kurulan koşullar";
  await cozYeniden();
  sonucaKaydir();
  if (D.cozum) formuAc();
}

function kipMetni() {
  return D.kip + (D.eklenen ? ` · sonradan ${D.eklenen} istek eklendi` : "")
    + (D.duzenlendi && !D.kip.includes("elle kurulan") ? " · koşullar elle değiştirildi" : "");
}

function cozumuAl(cozum, gonderilen, degisim = null) {
  D.cozum = cozum;
  D.gonderilen = gonderilen;
  D.degisim = degisim;
  D.cozumGuncel = true;
  if (cozum.atamalar) D.sonProgram = cozum.atamalar;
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
    seridiCiz();
    for (const b of $$("#celiski-eylemler button, #uzlasma button, #uzlas-dugme")) b.disabled = true;
  }
  if (!$("#json-gorunum").hidden) jsonGuncelle();
  clearTimeout(cozZamanlayici);
  cozZamanlayici = setTimeout(cozYeniden, 300);
}

// Eldeki program en az değişiklikle güncellenir; `bastan` ise sıfırdan kurulur. `temel` verilirse eldeki
// yerine o program esas alınır (aynı koşullarda "koru" ile "baştan kur" arasında gidip gelmek için).
async function cozYeniden({ bastan = false, temel = null } = {}) {
  clearTimeout(cozZamanlayici);
  const sira = ++D.cozSayaci;
  const gonderilen = etkinSiralar();
  const onceki = temel || D.sonProgram;
  D.cozumGuncel = false;
  D.cozHatasi = null;
  D.uzunCozum = false;
  if (D.cozum) { durumBandi(); kosulTablosu(); } else { D.cozuluyor = true; gorunumuAyarla(); }
  seridiCiz();
  // Kalite cezası 0'a inemiyorsa çözücü, daha iyisi olmadığını kanıtlamak için süre sınırına kadar arar
  const uzunsa = setTimeout(() => {
    if (sira !== D.cozSayaci || D.cozumGuncel || !D.cozum) return;
    D.uzunCozum = $("#kalite").checked;
    durumBandi();
  }, 3000);
  let sonuc;
  try {
    sonuc = await api("/api/coz", {
      bolum: D.bolumNo,
      kosullar: gonderilen.map((i) => D.kosullar[i].kosul),
      kalite: $("#kalite").checked,
      onceki,
      koru: !bastan,
    });
    clearTimeout(uzunsa);
  } catch (e) {
    clearTimeout(uzunsa);
    if (sira !== D.cozSayaci) return;
    D.cozuluyor = false;
    D.cozHatasi = e.message;
    bildir(e.message, "kotu", 7000);
    if (D.cozum) durumBandi(); else isHatasi(e.message, true);
    seridiCiz();
    return;
  }
  if (sira !== D.cozSayaci) return; // bu arada yeni bir değişiklik oldu
  D.cozuluyor = false;
  sonuc.kosullar.forEach((k, j) => Object.assign(D.kosullar[gonderilen[j]], {
    kosul: k.kosul, aciklama: k.aciklama, ilgili_dersler: k.ilgili_dersler,
  }));
  cozumuAl(sonuc.cozum, gonderilen, sonuc.degisim);
  D.oncekiProgram = onceki;
  const llmAciklamasiGecerli = D.uzlasma && D.uzlasma.kaynak === "llm" && D.uzlasmaImzasi === imza();
  if (!llmAciklamasiGecerli) D.uzlasma = sonuc.uzlasma;
  hepsiniGoster();
}

function kosulAcKapa(i) { D.kosullar[i].etkin = !D.kosullar[i].etkin; degisti(); }
function turDegistir(i) { const k = D.kosullar[i].kosul; k.zorunlu = !k.zorunlu; degisti(); }
function kosulSil(i) { D.kosullar.splice(i, 1); vurgula(null); degisti(); }

function sonucuTemizle() {
  clearTimeout(cozZamanlayici);
  Object.assign(D, {
    kosullar: [], gonderilen: [], cozum: null, cozumGuncel: false, cozHatasi: null, cozuluyor: false, uzlasma: null, uzlasmaImzasi: null,
    kiyas: null, kiyasGorunum: null, kiyasSecili: null, altin: null, uyarilar: [], istekBilgileri: [], istekler: [],
    kip: "", duzenlendi: false, kullanim: null, izler: [], yarimIs: null, vurguKosul: null, altSekme: "sonuc", secili: "hepsi",
    eklenen: 0, sonProgram: null, oncekiProgram: null, degisim: null, gevsetme: null,
  });
  D.cozSayaci++;
  formuKapat();
  $("#is-hata").hidden = true;
  $("#json-gorunum").hidden = true;
  ekleDugmesi();
  altSekmeAc("sonuc");
}

// ==================================================================== sonuç görünümü

function hepsiniGoster() {
  if (!D.cozum) return;
  gorunumuAyarla();
  seridiCiz();
  durumBandi();
  uyarilariGoster();
  kosulTablosu();
  altinNotu();
  celiskiKarti();
  programKarti();
  analizSekmesi();
  ajanKaydi();
  kiyasSekmesi();
  ekleDugmesi();
  if (!$("#json-gorunum").hidden) jsonGuncelle();
  sonucuSakla();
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
      : el("span", { class: "cozuluyor", role: "status" }, D.uzunCozum
        ? "Yeniden çözülüyor… Kalite aşaması daha iyi bir program arıyor; 20 saniyeyi bulabilir."
        : "Yeniden çözülüyor…"));
  }
  if (c.durum === "cozuldu") {
    const sonuc = c.kosul_sonuclari || []; // denetleyicinin saydığı; tablodaki sütunla aynı
    const etkin = D.gonderilen.map((i, j) => ({ kosul: D.kosullar[i] && D.kosullar[i].kosul, saglandi: sonuc[j] })).filter((x) => x.kosul);
    const say = (zorunlu) => {
      const grup = etkin.filter((x) => x.kosul.zorunlu === zorunlu);
      return grup.length ? `${grup.filter((x) => x.saglandi).length}/${grup.length} sağlandı` : "yok";
    };
    parcalar.push(el("span", { class: "baslik" }, el("span", { class: "simge", "aria-hidden": "true" }, "✓"), "Program bulundu"));
    parcalar.push(olcu("Temel kurallar", c.gecerli ? "uyuyor" : "İHLAL VAR", "Çakışma, kapasite ve ders saati kuralları; çözücüden bağımsız denetleyici sayar"));
    parcalar.push(olcu("Zorunlu koşullar", say(true)));
    parcalar.push(olcu("Tercihler", say(false)));
    if (c.kalite) {
      parcalar.push(olcu("Kalite cezası", String(c.kalite.kalite_cezasi),
        `Derslik değişimi ${c.kalite.derslik_degisimi}, parçalı gün ${c.kalite.parcali_gun}, tek saatlik parça ${c.kalite.tek_saatlik_parca}. Düşük iyi.`));
    }
    if (D.degisim) {
      parcalar.push(olcu("Yeri değişen", `${D.degisim.dersler.length}/${D.degisim.toplam_ders} ders`,
        `Bir önceki programa göre; toplam ${D.degisim.tasinan_saat} ders saati taşındı.`));
    }
  } else {
    parcalar.push(el("span", { class: "baslik" }, el("span", { class: "simge", "aria-hidden": "true" }, "✕"),
      c.durum === "cozumsuz" ? "Çözüm yok" : "Süre sınırında çözüm bulunamadı"));
    if (c.durum === "cozumsuz") {
      parcalar.push(olcu("Çelişen koşullar", c.temel_kurallar_cozumsuz
        ? "koşullar olmadan da çözüm yok"
        : c.celisen_kosullar.map((j) => `#${D.gonderilen[j]}`).join(", ")));
    }
  }
  if (D.altin && !D.duzenlendi) {
    const dogru = D.kosullar.filter((k) => k.etikette).length;
    parcalar.push(olcu("Altın etiketle", D.altin.tam_eslesme ? "birebir aynı" : `${dogru}/${D.altin.altin_sayisi} koşul aynı`,
      `İstekler ${D.altin.senaryo} senaryosununkiyle aynı; LLM'in çıkardığı koşullar elle etiketlenmiş olanlarla karşılaştırıldı.`));
  }
  b.className = `durum-bandi ${c.durum === "cozuldu" ? "iyi" : "kotu"}${D.cozumGuncel ? "" : " bayat"}`;
  doldur(b, parcalar);
}

function uyarilariGoster() {
  doldur($("#uyarilar"), D.uyarilar.map((u) => el("div", { class: "kutu uyari" }, u)));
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
      : k.kaynak === "altin" ? "altın etiket" : "elle") + (k.uzlasmayla ? " · uzlaşmayla değişti" : "") + (k.gevsetildi ? " · gevşetildi" : "");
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
        k.etikette === false && !D.duzenlendi
          ? el("span", { class: "rozet uyari", title: "Bu koşul senaryonun altın etiketindekilerle birebir aynı değil" }, "etiketten farklı") : null,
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

// LLM'in çıkarmadığı altın koşullar: program geçerli olsa da o istek uygulanmamıştır
function altinNotu() {
  const eksik = D.altin && !D.duzenlendi ? D.altin.eksik : [];
  doldur($("#altin-notu"), eksik.length ? el("div", { class: "kutu uyari" },
    el("b", {}, `${D.altin.senaryo} senaryosunun etiketinde olup LLM'in böyle çıkarmadığı koşullar:`),
    el("ul", {}, eksik.map((m) => el("li", {}, m)))) : null);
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
        el("button", { type: "button", class: "dugme kucuk", disabled: D.mesgul, onclick: () => kosulAcKapa(i) }, "Kapat"),
        gevsetmeSatiri(j)));
    }
    gevsetmeleriAl();
    if (gevsetmeler().some((o) => o.durum === "cozuyor")) {
      eylemler.push(el("p", { class: "ikincil-metin kucuk aciklama" },
        "Gevşetmeleri LLM değil çözücü buldu: birini uygulamak bu çelişkiyi giderir, öbür koşullar aynen kalır. Hangisinin kabul edilebilir olduğuna siz karar verirsiniz."));
    }
  }
  doldur($("#celiski-eylemler"), eylemler);
  const u = D.uzlasma;
  const degisiklikler = u && u.degisiklikler && u.degisiklikler.length ? u.degisiklikler : null;
  const cozen = degisiklikler ? degisiklikler.filter((d) => d.durum === "cozuyor").length : 0;
  doldur($("#uzlasma"), u ? [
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
  ] : null);
  $("#uzlas-dugme").hidden = !llmHazir() || c.temel_kurallar_cozumsuz || Boolean(u && u.kaynak === "llm");
  $("#uzlas-dugme").disabled = D.mesgul;
}

// ------------------------------------------------------------------ en küçük gevşetme (planlayici/cozucu_onerileri.py)

const gevsetmeGuncel = () => Boolean(D.gevsetme && D.gevsetme.imza === imza());
const gevsetmeler = () => (gevsetmeGuncel() && D.gevsetme.oneriler) || [];

// Çözücü arar (LLM'siz, saniyenin altında); çelişki beklemeden gösterilir, satırlar cevap gelince dolar
async function gevsetmeleriAl() {
  if (gevsetmeGuncel()) return;
  const bu = { imza: imza(), oneriler: null, hata: null };
  D.gevsetme = bu;
  try {
    bu.oneriler = (await api("/api/gevset", {
      bolum: D.bolumNo, kosullar: D.gonderilen.map((i) => D.kosullar[i].kosul), celisen: D.cozum.celisen_kosullar,
    })).oneriler;
  } catch (e) { bu.hata = e.message; }
  if (D.gevsetme === bu && D.cozumGuncel) celiskiKarti(); // bu arada koşullar değişmediyse
}

function gevsetmeSatiri(j) {
  if (gevsetmeGuncel() && D.gevsetme.hata) return el("div", { class: "gevsetme" }, `En küçük gevşetme bulunamadı: ${D.gevsetme.hata}`);
  const o = gevsetmeler().find((x) => x.kosul === j);
  if (!o) return el("div", { class: "gevsetme", role: "status" }, "En küçük gevşetme aranıyor…");
  if (!o.yeni_kosul) return el("div", { class: "gevsetme" }, o.metin);
  return el("div", { class: "gevsetme" },
    el("span", { class: "metin" }, el("b", {}, o.kanitli ? "En küçük gevşetme: " : "Yeten bir gevşetme: "), `${o.metin}.`,
      o.durum === "kismi" ? " Bu çelişkiyi giderir; ama koşullarda başka bir çelişki daha var." : null),
    el("button", {
      type: "button", class: "dugme kucuk birincil", disabled: D.mesgul, title: `Koşul şöyle olur: ${o.yeni_kosul.aciklama}`,
      onclick: () => gevset(o),
    }, "Uygula"));
}

function gevset(o) {
  const k = D.kosullar[D.gonderilen[o.kosul]];
  if (!k) return;
  Object.assign(k, o.yeni_kosul, { gevsetildi: true });
  bildir(`Koşul gevşetildi: ${o.metin}`, "iyi");
  degisti();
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
  isBaslat("/api/uzlas", {
    bolum: D.bolumNo, kosullar: D.gonderilen.map((i) => D.kosullar[i].kosul), model: $("#model").value,
    kayit_hizinda: $("#kayit-hizi").checked,
  });
}

function uzlasBitti(is) {
  if (!D.cozum) return;
  if (!is.sonuc.uzlasma) { bildir(is.sonuc.not || "Açıklanacak çelişki yok.", "bilgi"); return; }
  D.uzlasma = is.sonuc.uzlasma;
  D.uzlasmaImzasi = JSON.stringify(is.girdi.kosullar);
  D.izler.push(izOzeti(is, kayittanMi()));
  hepsiniGoster();
}

// ==================================================================== koşul formu

const TIPLER = [
  ["zaman_yasak", "Şu gün/saatlerde ders olmasın"],
  ["zaman_zorunlu", "Ders yalnızca şu gün/saatlerde olsun"],
  ["ders_blok", "Ders … saatlik bloklar halinde olsun"],
  ["ders_derslik", "Ders hep şu derslikte olsun"],
  ["gunluk_max_saat", "Günde en çok … saat ders olsun"],
  ["bos_gun", "Haftada en az bir gün boş kalsın"],
  ["ayni_gun_olmasin", "Şu dersler aynı gün olmasın"],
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
    el("h3", {}, "Koşul ekle"),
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

// ==================================================================== JSON ve tek sayfalık HTML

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
      atamalar: D.cozum.atamalar, // ekrandaki programın aynısı yazılsın
      kalite: $("#kalite").checked,
      kip: kipMetni(),
      uyarilar: D.uyarilar,
      // LLM açıklaması yalnızca şu anki koşullar için yazıldıysa gider; yoksa sayfa kural tabanlısını kullanır
      uzlasma: D.cozumGuncel && D.uzlasma && D.uzlasma.kaynak === "llm" && D.uzlasmaImzasi === imza() ? D.uzlasma : null,
      kiyas: D.kiyas,
    });
    dosyaIndir(await yanit.blob(), `ders_programi_${zamanDamgasi()}.html`);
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
  secimIsaretle($("#veri-bolum-secimi"), "vbolum", no);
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
