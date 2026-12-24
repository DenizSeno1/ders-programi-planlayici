"use strict";
/* Başlangıç ekranı: tek tıkla denemeler ve son çalıştırmalar. Sayfa yenilenince (F5) gösterilen sonuç ve
   süren iş kaldığı yerden gelir. Kayıtlar yalnızca bu tarayıcıda tutulur. */

// `senaryo` ya da `ornek` (bölümün örnek istekleri) çalıştırılır. LLM kapalıysa senaryolar altın koşullarla açılır
// (`llmsiz`: o zamanki açıklama); örnek istekler ve kıyas LLM'siz olmaz, kartları kapanır.
const DEMOLAR = [
  {
    ad: "Türkçe istekten programa", ornek: 1,
    aciklama: "Serbest yazılmış üç cümle koşula çevrilir, çözücü programı kurar. Zorunlu ile “mümkünse” ayrılır.",
  },
  {
    ad: "Birlikte sağlanamayan istekler", senaryo: "S4",
    aciklama: "Çözücü çelişen çifti bulur, uzlaştırıcı ajan açıklar ve öneri yazar, çözücü her öneriyi dener.",
    llmsiz: "Çözücü çelişen çifti bulur; birini tercihe çevirince ya da kapatınca program kurulur.",
  },
  {
    ad: "Zincir ile sadece LLM yan yana", senaryo: "S7", kiyas: true,
    aciklama: "Aynı model aynı isteklerin programını bir de çözücüsüz yazar; kural ihlalleri sayılır.",
  },
  {
    ad: "Başka bölüm, aynı sistem", senaryo: "ES4",
    aciklama: "Elektrik-Elektronik Mühendisliği'nin dersleri ve hocalarıyla; istemlerde hiçbir şey değişmeden.",
    llmsiz: "Aynı çözücü, Elektrik-Elektronik Mühendisliği'nin dersleri ve hocalarıyla.",
  },
  {
    ad: "LLM'siz: yalnızca çözücü", senaryo: "S6", altin: true,
    aciklama: "Senaryonun elle etiketlenmiş koşulları doğrudan çözücüye verilir. Tercihler ve ağırlıkları burada görünür.",
  },
  {
    ad: "Koşullarla oynamak", elle: true,
    aciklama: "Boş programla başlayın; koşulları formdan ekleyip kapatın, program her değişiklikte yeniden kurulsun.",
  },
];

function baslangicOlaylari() {
  $("#gecmis-temizle").addEventListener("click", () => { gecmisYaz([]); gecmisiCiz(); });
}

function baslangicCiz() {
  demolariCiz();
  gecmisiCiz();
}

function baslangicaDon() {
  if (D.mesgul) { bildir("Bir LLM işi sürüyor; bitmesini bekleyin ya da durdurun.", "kotu"); return; }
  sonucuTemizle();
  try { sessionStorage.removeItem(SON_ANAHTARI); } catch (_) { /* gizli kip */ }
  baslangicCiz();
  gorunumuAyarla();
}

function demolariCiz() {
  const hazir = llmHazir();
  $("#baslangic-not").textContent = !hazir
    ? "LLM kapalı: senaryolar etiketli (altın) koşullarıyla, model olmadan çözülür. İsteklerin LLM'le okunmasını görmek için Ollama'yı açın ya da paneli baslat --kayittan ile başlatın."
    : kayittanMi()
      ? "Bir karta tıklayın; form dolar ve çalışır. LLM'in cevapları kayıttan gelir, çözücü şimdi bu bilgisayarda çalışır."
      : "Bir karta tıklayın; form dolar ve çalışır. Ya da soldan kendi isteklerinizi yazın.";
  doldur($("#demolar"), DEMOLAR.map((d) => {
    const s = d.senaryo && D.senaryolar.find((x) => x.id === d.senaryo);
    const istekler = s ? s.istekler : d.ornek ? ornekIstekler(d.ornek) : [];
    const llmIster = Boolean(d.ornek || d.kiyas);
    const llmsiz = d.elle || d.altin || (!hazir && !llmIster);
    return el("button", {
      type: "button", class: "demo", disabled: D.mesgul || (llmIster && !hazir),
      title: llmIster && !hazir ? "LLM açık olmalı" : null, onclick: () => demoCalistir(d),
    },
      el("span", { class: "demo-ust" },
        el("b", {}, d.ad),
        el("span", { class: `rozet ${llmsiz ? "notr" : "tercih"}` }, llmsiz ? "LLM'siz" : d.kiyas ? "LLM + kıyas" : "LLM")),
      el("span", { class: "demo-aciklama" }, (!hazir && d.llmsiz) || d.aciklama),
      istekler.length ? el("span", { class: "demo-istekler" }, istekler.map((i) => el("span", {}, i))) : null,
      s ? el("span", { class: "demo-alt" }, `${s.id} · ${s.cozulebilir ? "çözülebilir" : "çelişkili"} · ${bolumAdi(bolum(s.bolum))}`)
        : d.ornek ? el("span", { class: "demo-alt" }, `${istekler.length} istek · ${bolumAdi(bolum(d.ornek))}`)
          : el("span", { class: "demo-alt" }, bolumAdi(bolum())));
  }));
}

function demoCalistir(d) {
  if (D.mesgul) return;
  if (d.elle) { elleKur(); return; }
  const s = d.senaryo && D.senaryolar.find((x) => x.id === d.senaryo);
  const kiyas = $("#kiyas").checked;
  formuDoldur({ bolum: s ? s.bolum : d.ornek, istekler: s ? s.istekler : ornekIstekler(d.ornek), kiyas: Boolean(d.kiyas) });
  if (d.altin || !llmHazir()) altinCoz();
  else planla();
  $("#kiyas").checked = kiyas; // karta özgü kıyas ayarı sonraki çalıştırmalara kalmasın
  ayarKaydet();
}

// ==================================================================== son çalıştırmalar

const GECMIS_ANAHTARI = "planlayici-gecmis";
const SON_ANAHTARI = "planlayici-son";
const EN_COK_CALISMA = 15;
// Bir sonucu yeniden göstermeye yeten alanlar
const SAKLANAN = ["bolumNo", "kosullar", "gonderilen", "cozum", "uzlasma", "uzlasmaImzasi", "kiyas", "altin", "uyarilar",
  "istekBilgileri", "istekler", "kip", "duzenlendi", "kullanim", "izler"];

function gecmisOku() {
  try {
    // Panelin başka bir sürümünden kalmış, eksik kayıtlar atlanır
    return JSON.parse(localStorage.getItem(GECMIS_ANAHTARI) || "[]")
      .filter((x) => x && x.girdi && x.sonuc && x.sonuc.cozum && Array.isArray(x.sonuc.istekler) && bolum(x.sonuc.bolumNo));
  } catch (_) { return []; }
}

function gecmisYaz(liste) {
  // Tarayıcının yeri dolarsa en eskiler atılır
  for (let n = liste.length; n >= 0; n--) {
    try { localStorage.setItem(GECMIS_ANAHTARI, JSON.stringify(liste.slice(0, n))); return; } catch (_) { /* daha az dene */ }
  }
}

const sonucSozlugu = () => Object.fromEntries(SAKLANAN.map((a) => [a, D[a]]));

function gecmiseEkle(girdi) {
  gecmisYaz([{ zaman: Date.now(), girdi, sonuc: sonucSozlugu() }, ...gecmisOku()].slice(0, EN_COK_CALISMA));
}

function gecmisiCiz() {
  const liste = gecmisOku();
  $("#gecmis").hidden = !liste.length;
  const bugun = new Date().toDateString();
  doldur($("#gecmis-listesi"), liste.map((x) => {
    const t = new Date(x.zaman);
    const c = x.sonuc.cozum;
    const saat = `${iki(t.getHours())}:${iki(t.getMinutes())}`;
    const ihlal = x.sonuc.kiyas && x.sonuc.kiyas.atamalar ? x.sonuc.kiyas.temel_ihlaller.length : null;
    return el("li", {}, el("button", { type: "button", onclick: () => gecmistenAc(x) },
      el("span", { class: "gecmis-zaman" }, t.toDateString() === bugun ? saat : `${iki(t.getDate())}.${iki(t.getMonth() + 1)} ${saat}`),
      el("span", { class: `rozet ${c.durum === "cozuldu" ? "iyi" : "kotu"}` }, c.durum === "cozuldu" ? "program" : "çözüm yok"),
      el("span", { class: "gecmis-istek" }, x.sonuc.istekler.join(" / ")),
      el("span", { class: "gecmis-kip" }, `${bolumAdi(bolum(x.sonuc.bolumNo))} · ${x.sonuc.kip}${ihlal != null ? ` · kıyasta ${ihlal} ihlal` : ""}`)));
  }));
}

function gecmistenAc(x) {
  if (D.mesgul) return;
  sonucuTemizle();
  formuDoldur({ ...x.girdi, bolum: x.sonuc.bolumNo });
  sonucuYukle(x.sonuc);
}

function sonucuYukle(s) {
  // Kopyası alınır: sonuçta yapılan değişiklik listedeki kaydı değiştirmesin
  const kopya = JSON.parse(JSON.stringify(s));
  for (const a of SAKLANAN) if (kopya[a] !== undefined) D[a] = kopya[a];
  D.cozumGuncel = true;
  hepsiniGoster();
}

// ==================================================================== sayfa yenilenince

// Gösterilen sonuç (elle yapılan değişikliklerle) sekme kapanana kadar saklanır
function sonucuSakla() {
  try { sessionStorage.setItem(SON_ANAHTARI, JSON.stringify(sonucSozlugu())); } catch (_) { /* yer yok ya da gizli kip */ }
}

async function kaldiginYerdenDevam() {
  try {
    const son = JSON.parse(sessionStorage.getItem(SON_ANAHTARI) || "null");
    if (son && son.cozum) {
      if (son.bolumNo !== D.bolumNo) bolumAyarla(son.bolumNo);
      sonucuYukle(son);
    }
  } catch (_) { /* bozuk kayıt: başlangıç ekranı açılır */ }
  if (!D.durum.suren_is) return;
  try {
    const is = await api(`/api/is/${D.durum.suren_is}`);
    if (is.tur === "planla") { formuDoldur(is.girdi); sonucuTemizle(); }
    D.canli = is;
    await isIzle(is.id);
  } catch (e) { bildir(e.message, "kotu"); }
}
