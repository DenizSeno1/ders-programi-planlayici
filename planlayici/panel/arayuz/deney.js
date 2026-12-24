"use strict";
/* Deney sonuçları: özet (raporun tabloları) ve ortalamaların arkasındaki tek tek örnekler, senaryolar.
   Sayılar sonuclar/ klasöründeki dosyalardan okunur; bu sekme yeni ölçüm yapmaz. */

const DENEY = {
  alt: "ozet",
  ozet: null,                 // /api/sonuclar
  dokumler: new Map(),        // set adı → /api/deney
  set: { ornekler: "yorumlama", senaryolar: "senaryo" },
  acik: new Set(),            // açık satırlar: "<set>/<id>"
  sira: 0,
};

const HATA_KISA = {
  yanlis_tip: "yanlış tip", yanlis_hedef: "yanlış hedef", gun_saat: "gün/saat yanlış", zorunlu_tercih: "zorunlu/tercih yanlış",
  deger: "sayı/derslik yanlış", eksik_kosul: "eksik koşul", fazla_kosul: "fazla koşul",
};

function deneyOlaylari() {
  sekmeGrubu($("#deney-sekmeleri"), (d) => { DENEY.alt = d.dataset.alt; deneyGoster(); });
  $("#etiket-secimi").addEventListener("change", () => { DENEY.ozet = null; DENEY.dokumler.clear(); deneyGoster(); });
  $("#sonuc-yenile").addEventListener("click", () => { DENEY.ozet = null; DENEY.dokumler.clear(); deneyGoster(); });
  $("#olcut-secimi").addEventListener("change", ozetiCiz);
  $("#set-secimi").addEventListener("change", (e) => { DENEY.set[DENEY.alt] = e.target.value; deneyGoster(); });
  $("#zorluk-secimi").addEventListener("change", dokumuCiz);
  $("#hatali-secimi").addEventListener("change", dokumuCiz);
}

function deneySekmesiAcildi() {
  if (!DENEY.ozet) deneyGoster();
}

async function deneyGoster() {
  const sira = ++DENEY.sira;
  const alt = DENEY.alt;
  for (const ad of ["ozet", "ornekler", "senaryolar"]) $(`#deney-${ad}`).hidden = ad !== alt;
  const kap = $(`#deney-${alt}`);
  kap.classList.add("yukleniyor");
  const etiket = $("#etiket-secimi").value || "faz3,faz4";
  try {
    if (!DENEY.ozet) DENEY.ozet = await api(`/api/sonuclar?etiket=${encodeURIComponent(etiket)}`);
    const set = DENEY.set[alt];
    if (DENEY.ozet.dosya_sayisi && set && !DENEY.dokumler.has(set)) {
      DENEY.dokumler.set(set, await api(`/api/deney?set=${set}&etiket=${encodeURIComponent(etiket)}`));
    }
  } catch (e) {
    if (sira === DENEY.sira) doldur(kap, el("div", { class: "kutu kotu" }, e.message));
    return;
  } finally {
    kap.classList.remove("yukleniyor");
  }
  if (sira !== DENEY.sira) return; // bu arada başka görünüm ya da etiket seçildi
  suzgecleriKur(etiket);
  if (!DENEY.ozet.dosya_sayisi) doldur(kap, sonucYokKarti());
  else if (alt === "ozet") ozetiCiz();
  else dokumuCiz();
}

function secenekleriKur(sec, secenekler, deger) {
  doldur(sec, secenekler.map(([v, a]) => el("option", { value: v, selected: v === deger }, a)));
}

function suzgecleriKur(etiket) {
  const d = DENEY.ozet;
  const var_ = Boolean(d.dosya_sayisi);
  const alt = DENEY.alt;
  const set = DENEY.set[alt];
  const dokum = set ? DENEY.dokumler.get(set) : null;
  const etiketler = [["faz3,faz4", "faz3 + faz4 (rapordaki ölçümler)"], ["faz3", "faz3 (ana deney)"], ["faz4", "faz4 (genelleme ve model kıyası)"]];
  for (const e of d.etiketler || []) if (!etiketler.some(([v]) => v === e)) etiketler.push([e, e]);
  secenekleriKur($("#etiket-secimi"), etiketler, etiket);
  $("#etiket-secimi").parentElement.hidden = set === "gelistirme";
  $("#olcut-alani").hidden = !var_ || alt !== "ozet";
  $("#set-alani").hidden = !var_ || !set;
  $("#zorluk-alani").hidden = !var_ || alt !== "ornekler";
  $("#hatali-alani").hidden = !var_ || !set;
  if (alt === "ozet" && var_) {
    const satirlar = (d.bolumler[0] && d.bolumler[0].satirlar) || [];
    secenekleriKur($("#olcut-secimi"), satirlar.map((s, i) => [String(i), s.baslik]), $("#olcut-secimi").value || "0");
  }
  if (dokum) {
    secenekleriKur($("#set-secimi"), dokum.setler.filter((s) => s.tur === dokum.tur).map((s) => [s.set, `${s.ad} (${s.kosu} koşu)`]), set);
  }
  if (!$("#zorluk-secimi").options.length) {
    secenekleriKur($("#zorluk-secimi"), [["", "Hepsi"], ["kolay", "Kolay"], ["orta", "Orta"], ["zor", "Zor"]], "");
  }
}

function sonucYokKarti() {
  return el("div", { class: "kart metin" },
    el("h2", {}, "Ölçüm sonucu yok"),
    el("p", {}, "Sonuç dosyaları repoya girmiyor. Bu sekme şu klasördeki JSON dosyalarını okur: ", el("code", {}, DENEY.ozet.klasor)),
    el("p", {}, "Ekipte paylaşılan sonuclar_yedek_2026-12-08.zip dosyasını açıp içindeki sonuclar klasörünün içeriğini bu klasöre kopyalayın, sonra Yenile'ye basın. Adımlar docs/EKIP_REHBERI.md, bölüm 4'te."),
    el("p", { class: "ikincil-metin" }, "Kendi ölçümlerinizi python -m planlayici.degerlendirme ile koşarsanız onlar da burada görünür."));
}

// ==================================================================== özet

function ozetiCiz() {
  const d = DENEY.ozet;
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
  const aciklama = el("p", { class: "ikincil-metin kucuk aciklama" },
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
      return el("td", { class: "sayi", title: h ? `${h.n} koşu` : null }, h ? virgul(h.metin) : "–");
    }))),
    true)));

  doldur($("#deney-ozet"), kpiler, aciklama, metreler, tablolar,
    el("p", { class: "ikincil-metin kucuk aciklama" },
      `${d.dosya_sayisi} sonuç dosyası okundu (${d.klasor}). Sayılar `,
      el("code", {}, `python -m planlayici.degerlendirme.rapor --etiket ${d.etiket || "…"} --model-kiyasi`),
      " ile aynı hesaptan gelir. İstemler qwen3.5:9b ve bölüm 1 ile ayarlandı; öteki modellerin sonuçlarını “bu istemlerle” diye okuyun."));
}

// ==================================================================== örnek örnek, senaryo senaryo

const YONTEM_ADI = { altin: "Altın koşullar", zincir: "Zincir", sadece_llm: "Sadece LLM" };

// Sütunların ait olduğu başlık: geliştirme setinde istem sürümü, ötekilerde model
function sutunGrubu(s) {
  if (s.etiket) return s.etiket.replace("-oz-kontrol-yok", "").replace("-dusunme-yok", "");
  if (s.yontem === "altin") return "LLM'siz";
  return s.model;
}
const sutunAlti = (s) => (s.yontem === "zincir" ? (s.oz_kontrol ? "öz-k. açık" : "öz-k. kapalı") : s.yontem === "altin" ? "altın" : "tek başına");
const sutunAdi = (s) => [s.etiket || s.model, s.yontem === "zincir" ? `öz-kontrol ${s.oz_kontrol ? "açık" : "kapalı"}` : YONTEM_ADI[s.yontem]].filter(Boolean).join(" · ");

function dokumuCiz() {
  const dokum = DENEY.dokumler.get(DENEY.set[DENEY.alt]);
  if (!dokum) return;
  const kap = $(`#deney-${DENEY.alt}`);
  if (!dokum.sutunlar.length) {
    doldur(kap, el("div", { class: "kutu" }, `Bu etiketle ${dokum.ad.toLocaleLowerCase("tr")} için koşu yok.`));
    return;
  }
  // Aynı başlığın sütunları yan yana; öz-kontrol önce kapalı, sonra açık
  const gruplar = [...new Set(dokum.sutunlar.map((s) => `${s.yontem}|${sutunGrubu(s)}`))];
  const sutunlar = [...dokum.sutunlar].sort((x, y) => gruplar.indexOf(`${x.yontem}|${sutunGrubu(x)}`) - gruplar.indexOf(`${y.yontem}|${sutunGrubu(y)}`)
    || Number(x.oz_kontrol) - Number(y.oz_kontrol));
  const yanlisVar = (s) => sutunlar.some((c) => {
    const h = s.hucreler[c.anahtar];
    return h && (h.dogru < h.kosu || (h.kume != null && h.kume < h.kosu));
  });
  const zorluk = DENEY.alt === "ornekler" ? $("#zorluk-secimi").value : "";
  const suzulen = dokum.satirlar.filter((s) => (!zorluk || s.zorluk === zorluk) && (!$("#hatali-secimi").checked || yanlisVar(s)));
  const bolumler = dokum.tur === "senaryo"
    ? [["Çözülebilir senaryolar", "doğru: bütün zorunlu koşulları sağlayan geçerli program", (s) => s.cozulebilir],
      ["Çelişkili senaryolar", "doğru: “çözüm yok” demek; altındaki sayı: çelişen koşulları da doğru bulduğu koşular", (s) => !s.cozulebilir]]
    : [[null, null, () => true]];

  const baslikHucresi = (g) => {
    const [yontem, ad] = g.split("|");
    const n = sutunlar.filter((s) => `${s.yontem}|${sutunGrubu(s)}` === g).length;
    return el("th", { colspan: n, class: "grup-basi" }, ad, dokum.tur === "senaryo" && yontem !== "altin" ? el("small", {}, YONTEM_ADI[yontem].toLocaleLowerCase("tr")) : null);
  };
  const ilkler = new Set(gruplar.map((g) => sutunlar.find((s) => `${s.yontem}|${sutunGrubu(s)}` === g).anahtar));

  doldur(kap, el("div", { class: "kart" },
    el("div", { class: "kart-ust" }, el("h2", { class: "kart-baslik" }, dokum.ad),
      el("span", { class: "ikincil-metin kucuk" }, `${suzulen.length} / ${dokum.satirlar.length} ${dokum.tur === "senaryo" ? "senaryo" : "örnek"} gösteriliyor`)),
    el("p", { class: "ikincil-metin kucuk aciklama" }, dokumAciklamasi(dokum)),
    el("div", { class: "tablo-kap" }, el("table", { class: `matris ${dokum.tur}` },
      el("thead", {},
        el("tr", {}, el("th", { rowspan: "2", class: "ilk" }, dokum.tur === "senaryo" ? "Senaryo" : "İstek"), gruplar.map(baslikHucresi)),
        el("tr", {}, sutunlar.map((s) => el("th", { class: ilkler.has(s.anahtar) ? "grup-basi alt" : "alt", title: `${sutunAdi(s)} · ${s.kosu} koşu` }, sutunAlti(s))))),
      bolumler.map(([baslik, aciklama, uyar]) => {
        const satirlar = suzulen.filter(uyar);
        if (!satirlar.length) return null;
        return el("tbody", {},
          baslik ? el("tr", { class: "ara-baslik" }, el("td", { colspan: sutunlar.length + 1 }, el("b", {}, baslik), " ", el("span", { class: "ikincil-metin kucuk" }, aciklama))) : null,
          satirlar.map((s) => dokumSatiri(dokum, s, sutunlar, ilkler)),
          el("tr", { class: "toplam" }, el("th", { scope: "row", class: "ilk" }, "Doğru oranı", suzulen.length < dokum.satirlar.length ? el("small", {}, " (gösterilenler)") : null),
            sutunlar.map((c) => {
              const h = satirlar.map((s) => s.hucreler[c.anahtar]).filter(Boolean);
              const kosu = topla(h, (x) => x.kosu);
              return el("td", { class: ilkler.has(c.anahtar) ? "grup-basi" : null }, kosu ? sayi(topla(h, (x) => x.dogru) / kosu, dokum.tur === "senaryo" ? 2 : 3) : "–");
            })));
      })))));
}

function dokumAciklamasi(dokum) {
  const ortak = dokum.tur === "senaryo"
    ? "Hücre: kaç koşuda doğru yaptı. Satıra tıklayınca istekler ve her koşunun sonucu açılır."
    : "Hücre: isteğin bütün koşullarını kaç koşuda elle etiketlenmiş olanlarla birebir aynı çıkardı. Satıra tıklayınca doğru cevap ve modelin yanlışları açılır.";
  return dokum.set === "gelistirme"
    ? `${ortak} İstemler bu sete bakılarak v0'dan v2'ye düzeltildi; buradaki oranlar sistemin başarısı değildir, başarı test setinde ölçüldü.`
    : `${ortak} Bu yanlışlara bakıp istemleri değiştirmeyin: test seti yalnızca ölçmek içindir, düzeltmeler geliştirme setiyle yapılır.`;
}

function dokumSatiri(dokum, s, sutunlar, ilkler) {
  const anahtar = `${dokum.set}/${s.id}`;
  const acik = DENEY.acik.has(anahtar);
  const ozet = dokum.tur === "senaryo" ? s.istekler.join(" / ") : s.istek;
  const satir = el("tr", { class: `dokum-satiri${acik ? " acik" : ""}` },
    el("th", { scope: "row", class: "ilk" }, el("button", {
      type: "button", "aria-expanded": String(acik), dataset: { satir: anahtar },
      onclick: () => {
        if (!DENEY.acik.delete(anahtar)) DENEY.acik.add(anahtar);
        dokumuCiz();
        $(`[data-satir="${anahtar}"]`).focus({ preventScroll: true });
      },
    }, el("span", { class: "ok", "aria-hidden": "true" }, acik ? "▾" : "▸"), el("b", {}, s.id), el("span", { class: "istek" }, ozet),
    s.zorluk ? el("small", {}, s.zorluk) : null)),
    sutunlar.map((c) => dokumHucresi(s, c, ilkler.has(c.anahtar))));
  return acik ? [satir, el("tr", { class: "dokum-ayrintisi" }, el("td", { colspan: sutunlar.length + 1 },
    dokum.tur === "senaryo" ? senaryoAyrintisi(dokum, s, sutunlar) : ornekAyrintisi(dokum, s, sutunlar)))] : satir;
}

function dokumHucresi(s, c, grupBasi) {
  const h = s.hucreler[c.anahtar];
  const sinif = grupBasi ? "grup-basi " : "";
  if (!h) return el("td", { class: sinif }, "–");
  const durum = h.dogru === h.kosu ? "tam" : h.dogru ? "kismi" : "sifir";
  const kume = h.kume != null ? `\nÇelişki kümesi ${h.kume} koşuda doğru` : "";
  return ipucuBagla(el("td", { class: `${sinif}hucre ${durum}` }, `${h.dogru}/${h.kosu}`,
    h.kume != null && s.cozulebilir === false ? el("small", {}, `küme ${h.kume}/${h.kosu}`) : null),
  `${s.id} · ${sutunAdi(c)}\n${h.kosu} koşudan ${h.dogru} tanesi doğru${kume}`);
}

function denemeDugmesi(dokum, istekler) {
  return el("button", { type: "button", class: "dugme kucuk", onclick: () => istekleriDene(dokum.bolum, istekler) }, "Planla sekmesinde dene");
}

// İstekleri forma koyar ve Planla sekmesini açar; çalıştırmayı kullanıcı başlatır
function istekleriDene(no, istekler) {
  if (D.mesgul) { bildir("Bir LLM işi sürüyor; bitince deneyebilirsiniz.", "kotu"); return; }
  baslangicaDon();
  formuDoldur({ bolum: no, istekler });
  location.hash = "planla";
  $("#planla-dugme").focus();
}

function ornekAyrintisi(dokum, s, sutunlar) {
  // Aynı yanlışı yapan sütunlar tek maddede toplanır
  const gruplar = new Map();
  for (const c of sutunlar) {
    for (const y of (s.hucreler[c.anahtar] || {}).yanlislar || []) {
      const anahtar = JSON.stringify([y.kosullar, y.eksik, y.hata]);
      if (!gruplar.has(anahtar)) gruplar.set(anahtar, { y, yapanlar: [] });
      gruplar.get(anahtar).yapanlar.push(`${sutunAdi(c)} (${y.kez} koşu)`);
    }
  }
  return el("div", { class: "ayrinti-izgara" },
    el("div", {},
      el("h4", {}, "İstek"), el("p", {}, `“${s.istek}”`),
      el("h4", {}, "Doğru cevap (elle etiketlenmiş)"), el("ul", {}, s.altin.map((m) => el("li", {}, m))),
      denemeDugmesi(dokum, [s.istek])),
    el("div", {},
      el("h4", {}, gruplar.size ? "Yanlış cevaplar" : "Yanlış cevap yok"),
      gruplar.size ? null : el("p", { class: "ikincil-metin" }, "Bütün koşularda etiketle birebir aynı."),
      [...gruplar.values()].map(({ y, yapanlar }) => el("div", { class: "yanlis" },
        el("div", { class: "yapanlar" }, yapanlar.join("; ")),
        y.hata ? el("div", { class: "saglanmadi" }, y.hata) : null,
        y.kosullar.length ? el("ul", { class: "isaretli" }, y.kosullar.map((k) => el("li", { class: k.eslesti ? "dogru" : "yanlis-kosul" }, k.metin)))
          : y.hata ? null : el("div", {}, "Koşul çıkarmadı."),
        el("div", { class: "rozetler" },
          y.hata_turleri.map((t) => el("span", { class: "rozet kotu", title: (dokum.hata_adlari || {})[t] }, HATA_KISA[t] || t)),
          y.anlamca_dogru ? el("span", { class: "rozet iyi", title: "Yazılışı farklı ama aynı programlara izin veriyor (raporun ikincil ölçütü)" }, "anlamca doğru") : null)))));
}

function senaryoAyrintisi(dokum, s, sutunlar) {
  const celisen = new Set(s.beklenen_celiski);
  const tamDogru = (h) => h.dogru === h.kosu && (h.kume == null || h.kume === h.kosu);
  const olanlar = sutunlar.filter((c) => s.hucreler[c.anahtar]);
  const dogrular = olanlar.filter((c) => tamDogru(s.hucreler[c.anahtar]));
  const yanlislar = olanlar.filter((c) => !tamDogru(s.hucreler[c.anahtar]));
  return el("div", { class: "ayrinti-izgara" },
    el("div", {},
      el("h4", {}, "İstekler"), el("ol", {}, s.istekler.map((i) => el("li", {}, i))),
      el("h4", {}, "Elle etiketlenmiş koşullar"),
      el("ul", {}, s.altin.map((m, i) => el("li", {}, m, celisen.has(i) ? [" ", el("span", { class: "rozet kotu" }, "çelişiyor")] : null))),
      denemeDugmesi(dokum, s.istekler)),
    el("div", {},
      dogrular.length ? [el("h4", {}, "Her koşuda doğru"), el("p", {}, dogrular.map(sutunAdi).join("; "))] : null,
      yanlislar.length ? el("h4", {}, "Yanlışı olanlar") : null,
      yanlislar.map((c) => el("div", { class: "yanlis" },
        el("div", { class: "yapanlar" }, sutunAdi(c)),
        el("ul", {}, s.hucreler[c.anahtar].kosular.map((k) => el("li", {}, kosuMetni(s, k),
          k.ihlaller.length ? el("details", {}, el("summary", {}, "İhlaller"),
            el("ul", { class: "ihlaller" }, k.ihlaller.map((m) => el("li", {}, m)),
              k.ihlal_sayisi > k.ihlaller.length ? el("li", { class: "ikincil-metin" }, `… ve ${k.ihlal_sayisi - k.ihlaller.length} ihlal daha`) : null)) : null)))))));
}

// Bir senaryo koşusunun sonucu tek cümlede
function kosuMetni(s, k) {
  const sure = k.sure_sn != null ? ` (${sn(k.sure_sn)})` : "";
  if (k.program_var) {
    const kosul = k.saglanan != null ? `, etiketli koşulların ${k.saglanan}/${k.kosul_sayisi} kadarı sağlanıyor` : "";
    const p = k.ihlal_sayisi ? `program verdi ama ${k.ihlal_sayisi} temel kural ihlali var${kosul}` : `geçerli program verdi${kosul}`;
    return `${p}${s.cozulebilir ? "" : "; oysa çözüm yok"}${sure}`;
  }
  if (k.cozum_yok_dedi) {
    if (s.cozulebilir) return `“çözüm yok” dedi, oysa var${sure}`;
    return k.kume_dogru === false ? `“çözüm yok” dedi ama çelişen koşulları yanlış gösterdi${sure}` : `“çözüm yok” dedi${sure}`;
  }
  return `program vermedi: ${k.hata || "bilinmeyen hata"}${sure}`;
}
