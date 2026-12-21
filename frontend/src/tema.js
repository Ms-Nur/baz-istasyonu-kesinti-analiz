// Şebeke Nabzı arayüz teması: renk paletleri, ortak animasyon CSS'i ve küçük görsel bileşenler.
// Sadece görünüm katmanıdır; hiçbir hesaplama / veri mantığı içermez.
import { useEffect } from "react";

export const PALET = {
  koyu: {
    ad: "koyu", zemin: "#070D1A", panel: "#0A1424", kart: "#0F1C33", yazi: "#E2E8F0", ikincil: "#94A3B8",
    cizgi: "rgba(125,211,252,.18)", izgara: "rgba(125,211,252,.08)", vurgu: "#38BDF8", vurguYazi: "#04121F",
    haritaZemin: "radial-gradient(ellipse at 50% 45%, #10274A 0%, #070D1A 65%)",
    icerik: "#EEF2F7", // modül sayfalarının zemini (modüller açık renkli tasarlandığı için)
  },
  acik: {
    ad: "acik", zemin: "#E5E9F0", panel: "#EEF1F5", kart: "#FFFFFF", yazi: "#0F172A", ikincil: "#475569",
    cizgi: "#CBD5E1", izgara: "rgba(15,23,42,.08)", vurgu: "#0EA5E9", vurguYazi: "#FFFFFF",
    haritaZemin: "radial-gradient(ellipse at 50% 45%, #F8FAFC 0%, #DCE2EA 70%)",
    icerik: "#F8FAFC",
  },
};

export const DURUM_RENK = { normal: "#10B981", dikkat: "#F59E0B", kritik: "#EF4444" };
export const FONT = "Inter, 'Segoe UI', system-ui, sans-serif";
export const BASLIK_FONT = "'Space Grotesk', Inter, 'Segoe UI', sans-serif";

// Modül listesi: [id, ad, ikon path (24x24 stroke), en düşük rol]
export const MODULLER = [
  ["merkez", "Kontrol Merkezi", "M3 11l9-7 9 7M5 10v10h14V10M10 20v-5h4v5", "goruntuleyen"],
  ["veri", "Veri & İndirme", "M12 3v12M7 8l5-5 5 5M4 17v3h16v-3", "goruntuleyen"],
  ["kpi", "KPI Trafik Availability", "M4 20v-4M9 20v-8M14 20V8M19 20V4", "goruntuleyen"],
  ["istatistik", "İstatistik & AVB", "M4 4v16h16M8 16v-5M12 16V8M16 16v-3", "goruntuleyen"],
  ["dashboard", "Analiz Dashboard", "M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15M15 6v15", "goruntuleyen"],
  ["aku", "Akü Takip", "M3 8h15v8H3zM21 11v2M6 11v2M9 11v2", "goruntuleyen"],
  ["sicaklik", "Sıcaklık Takip", "M10 14V5a2 2 0 0 1 4 0v9a4 4 0 1 1-4 0zM12 9v7", "goruntuleyen"],
  ["aksiyon", "Aksiyon Takip", "M9 6h11M9 12h11M9 18h11M4 6l1 1 2-2M4 12l1 1 2-2M4 18l1 1 2-2", "goruntuleyen"],
  ["akademik", "Akademik Analiz", "M2 9l10-5 10 5-10 5zM6 11v5c3 2 9 2 12 0v-5", "goruntuleyen"],
  ["admin", "Admin", "M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M14 4v4M8 10v4M16 16v4", "admin"],
];
// Modül başlığının altında görünen kısa açıklama (tasarım taslağı)
export const MODUL_ACIKLAMA = {
  veri: "Dosyaları yükleyin, sistemdeki verinin hangi güne kadar geldiğini görün ve hazır raporları indirin.",
  kpi: "Günlük ve aylık trafik availability, referans hedefe göre sapma, drop ve veri/ses trafik hacmi.",
  istatistik: "Reason dağılımı, yıllık karşılaştırma ve cluster bazında AVB puanları.",
  dashboard: "Kesintilerin il, ilçe, kök sebep ve kırılım dağılımı; ek analizler ve haftalık rapor.",
  aku: "Enerji kesintilerinde akünün dayandığı süre, kritik sahalar ve backup ihtiyacı.",
  sicaklik: "Yüksek sıcaklık nedeniyle kapanan sahalar, risk durumu ve klima aksiyonları.",
  aksiyon: "Akü ve sıcaklık ekranlarında girilen aksiyonların aylık dağılımı ve detayı.",
  akademik: "Akü ML tahmini, KPI anomali tespiti ve AHP-TOPSIS saha önceliklendirmesi.",
  admin: "Kullanıcılar, veri düzeltme ve bakım işlemleri.",
};
const ROL_SIRA = { goruntuleyen: 1, yetkili: 2, admin: 3 };
export const rolModulleri = (rol) => MODULLER.filter((m) => (ROL_SIRA[rol] || 1) >= ROL_SIRA[m[3]]);

// Animasyon CSS'i. Önlemler: sekme arka plandayken durur (.sn-durdur), "hareketi azalt"
// ayarında ve kullanıcı kapattığında (.sn-kapali) hiç çalışmaz.
const CSS = `
@keyframes snKuleDon{from{transform:rotateY(0deg)}to{transform:rotateY(360deg)}}
@keyframes snSinyal{0%{transform:translate(-50%,-50%) scale(.3);opacity:.9}100%{transform:translate(-50%,-50%) scale(5);opacity:0}}
@keyframes snIsik{0%,100%{opacity:1}50%{opacity:.25}}
@keyframes snNabiz{0%{stroke-dashoffset:220}100%{stroke-dashoffset:0}}
@keyframes snKay{from{transform:translateX(0)}to{transform:translateX(-50%)}}
@keyframes snAc{from{opacity:0;transform:translateY(-6px)}to{opacity:1;transform:none}}
.sn-durdur .sn-anim{animation-play-state:paused!important}
.sn-kapali .sn-anim{animation:none!important}
@media (prefers-reduced-motion: reduce){.sn-anim{animation:none!important}}
.sn-ray{width:64px;transition:width .22s,box-shadow .22s}
.sn-ray:hover,.sn-ray:focus-within{width:236px;box-shadow:12px 0 40px rgba(2,8,23,.35)}
.sn-ray .sn-etiket{opacity:0;transition:opacity .15s}
.sn-ray:hover .sn-etiket,.sn-ray:focus-within .sn-etiket{opacity:1}
.sn-mod:hover{background:rgba(56,189,248,.16)!important}
.sn-il{transition:transform .5s}
.sn-cip:hover{border-color:#38BDF8!important}
.sn-dugme:hover{filter:brightness(1.1)}
/* ---- Modül sayfaları: tasarım taslağındaki görsel dil (yalnız görünüm; .koru içindekilere dokunulmaz) ---- */
.sn-modul{font-family:Inter,system-ui,sans-serif;color:#0F172A}
.sn-modul div[style*="border: 1px solid rgb(226, 232, 240)"][style*="border-radius: 8px"]:not(.koru *){border-radius:12px!important}
.sn-modul div[style*="background: rgb(248, 250, 252)"][style*="border: 1px solid rgb(226, 232, 240)"]:not(.koru *){background:#fff!important}
.sn-modul div[style*="border: 1px solid rgb(226, 232, 240)"][style*="border-radius"]:not(.koru *):not(.koru){box-shadow:0 1px 2px rgba(15,23,42,.04)}
.sn-modul table:not(.koru) th:not(.koru *){font-size:11px!important;font-weight:600!important;text-transform:uppercase;letter-spacing:.04em;color:#556070!important;background:#F8FAFC!important;border-bottom:1px solid #E2E8F0!important}
.sn-modul table:not(.koru) td:not(.koru *){border-bottom-color:#EEF2F6}
.sn-modul table:not(.koru) tbody tr:not(.koru *):hover td{background-color:#F8FAFC}
.sn-modul select,.sn-modul input[type=text],.sn-modul input[type=search],.sn-modul input[type=number],.sn-modul input[type=date],.sn-modul input:not([type]),.sn-modul textarea{border-radius:8px!important;border-color:#CBD5E1!important;font-family:inherit}
.sn-modul select,.sn-modul input[type=text],.sn-modul input[type=search],.sn-modul input[type=number],.sn-modul input[type=date],.sn-modul input:not([type]){min-height:34px;box-sizing:border-box}
.sn-modul button{font-family:inherit}
.sn-modul button[style*="background: rgb(24, 95, 165)"]:not(.koru *){background:#0369A1!important;border-color:#0369A1!important}
.sn-modul button[style*="border-radius: 6px"]:not(.koru *){border-radius:8px!important}
.sn-modul input[type=file]{font-size:12px}
.sn-modul input[type=file]::file-selector-button{height:30px;padding:0 12px;margin-right:8px;border:1px solid #CBD5E1;border-radius:8px;background:#fff;color:#0F172A;font:600 12px Inter,sans-serif;cursor:pointer}
`;

export function useTemaCss() {
  useEffect(() => {
    if (document.getElementById("sn-tema-css")) return;
    const el = document.createElement("style");
    el.id = "sn-tema-css";
    el.textContent = CSS;
    document.head.appendChild(el);
  }, []);
  // Sekme arka plana geçince animasyonları duraklat (CPU/GPU tasarrufu)
  useEffect(() => {
    const f = () => document.body.classList.toggle("sn-durdur", document.hidden);
    document.addEventListener("visibilitychange", f);
    return () => document.removeEventListener("visibilitychange", f);
  }, []);
}

export function NabizLogo({ boyut = 34 }) {
  return (
    <svg width={boyut} height={boyut} viewBox="0 0 40 40" aria-hidden="true">
      <path className="sn-anim" d="M4 21h8l3-8 5 15 4-11 3 4h9" fill="none" stroke="#38BDF8" strokeWidth="2.4"
        strokeLinecap="round" strokeLinejoin="round" strokeDasharray="220" style={{ animation: "snNabiz 2.4s linear infinite" }} />
    </svg>
  );
}

const KAFES = "M62 330L133 290M138 330L67 290M67 290L129 250M133 290L71 250M71 250L125 210M129 250L75 210M75 210L120 170M125 210L80 170M80 170L116 130M120 170L84 130M84 130L111 90M116 130L89 90";
const YATAY = "M67 290H133M71 250H129M75 210H125M80 170H120M84 130H116M89 90H111";

// Kendi ekseninde dönen 3B baz istasyonu kulesi (iki kesişen SVG düzlemi) + sinyal halkaları
export function Kule3B({ yukseklik = 380, renk = "#7DD3FC", sure = 20 }) {
  const g = 200 * yukseklik / 360;
  const duzlem = (ikinci) => (
    <svg width={g} height={yukseklik} viewBox="0 0 200 360" aria-hidden="true"
      style={{ position: "absolute", inset: 0, transform: ikinci ? "rotateY(90deg)" : "none" }}>
      <g fill="none" stroke={renk} strokeWidth="2" strokeLinecap="round" strokeOpacity={ikinci ? 0.55 : 1}>
        <path d="M60 350L92 60M140 350L108 60" strokeWidth="3" />
        <path d={ikinci ? KAFES : KAFES + YATAY} strokeOpacity=".7" />
        {!ikinci && <path d="M100 52V2" />}
      </g>
      {!ikinci && <rect x="78" y="52" width="44" height="8" rx="2" fill="#1E3A5F" stroke={renk} />}
      <rect x="68" y="16" width="11" height="38" rx="2" fill="#0EA5E9" fillOpacity=".35" stroke={renk} />
      {!ikinci && <rect x="94.5" y="12" width="11" height="42" rx="2" fill="#0EA5E9" fillOpacity=".35" stroke={renk} />}
      <rect x="121" y="16" width="11" height="38" rx="2" fill="#0EA5E9" fillOpacity=".35" stroke={renk} />
      {!ikinci && <circle className="sn-anim" cx="100" cy="4" r="4" fill="#F59E0B" style={{ animation: "snIsik 1.4s ease-in-out infinite" }} />}
    </svg>
  );
  const halka = (gecikme) => (
    <div className="sn-anim" style={{ position: "absolute", left: "50%", top: yukseklik * 0.09, width: 64, height: 64, borderRadius: "50%",
      border: "2px solid rgba(56,189,248,.7)", animation: `snSinyal 3s ease-out ${gecikme}s infinite`, transform: "translate(-50%,-50%) scale(.3)", opacity: 0 }} />
  );
  return (
    <div style={{ position: "relative", width: g, height: yukseklik, perspective: 1200 }}>
      <div className="sn-anim" style={{ position: "absolute", inset: 0, transformStyle: "preserve-3d", animation: `snKuleDon ${sure}s linear infinite` }}>
        {duzlem(false)}{duzlem(true)}
      </div>
      {halka(0)}{halka(1)}{halka(2)}
    </div>
  );
}

export function Ikon({ d, boyut = 22, renk = "#0EA5E9", kalinlik = 1.8 }) {
  return (
    <svg width={boyut} height={boyut} viewBox="0 0 24 24" aria-hidden="true" style={{ flex: `0 0 ${boyut}px` }}>
      <path d={d} fill="none" stroke={renk} strokeWidth={kalinlik} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export const tr = (v, ondalik = 0) =>
  v === null || v === undefined || Number.isNaN(v) ? "-" : Number(v).toLocaleString("tr-TR", { minimumFractionDigits: ondalik, maximumFractionDigits: ondalik });
