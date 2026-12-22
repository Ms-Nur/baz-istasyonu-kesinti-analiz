// KPI Trafik Availability ekleri:
//  - KpiGunNot: son günlerin günlük availability'si; düşüş gününe tıklayınca 3G/4G data lost kırılımı,
//    güne kısa not ekle/sil; notlar grafikte ve PNG çıktısında görünür.
//  - KpiBullet: aylık medyanın hedefe göre durumu (bullet görünümü).
import { pngTuval } from "./pngTuval";
import { useState, useEffect, useRef, useCallback } from "react";

const authFetch = (url, options = {}) => {
  const headers = { Authorization: `Bearer ${localStorage.getItem("token")}` };
  if (options.body && !(options.body instanceof FormData)) headers["Content-Type"] = "application/json";
  return fetch(url, { ...options, headers: { ...headers, ...options.headers } });
};
const yuzde = (v, d = 3) => (v == null ? "—" : "%" + Number(v).toLocaleString("tr-TR", { minimumFractionDigits: d, maximumFractionDigits: d }));
const trTarih = (t) => (t ? t.split("-").reverse().join(".") : "");
const KOK = { "ENERJİ": "#0369A1", "ENERJİ Tİ": "#0EA5E9", "HW": "#2563EB", "SW": "#7C3AED", "SICAKLIK": "#EA580C", "TRANSMİSYON": "#0F766E", "FİBER": "#64748B" };
const AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];

async function pngAl(el, ad) {
  if (!el) return;
  if (!window.html2canvas) {
    await new Promise((ok, hata) => {
      const s = document.createElement("script");
      s.src = "https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js";
      s.onload = ok; s.onerror = () => hata(new Error("html2canvas yüklenemedi"));
      document.body.appendChild(s);
    });
  }
  const c = await pngTuval(el);
  const a = document.createElement("a"); a.href = c.toDataURL("image/png"); a.download = ad; a.click();
}

const kart = { background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: 18, display: "flex", flexDirection: "column", gap: 12, minWidth: 0 };

export default function KpiGunNot({ rol }) {
  const [tek, setTek] = useState("2g3g");
  const [veri, setVeri] = useState(null);
  const [notlar, setNotlar] = useState([]);
  const [sec, setSec] = useState(null);
  const [detay, setDetay] = useState(null);
  const [sekme, setSekme] = useState("k3");
  const [taslak, setTaslak] = useState("");
  const [goster, setGoster] = useState(true);
  const [pngMesgul, setPngMesgul] = useState(false);
  const [konum, setKonum] = useState({});        // { tarih: {dx, dy} } — not kutusunun noktaya göre yeri (%)
  const [surukle, setSurukle] = useState(null);  // { tarih, x0, y0, dx0, dy0 }
  const [boyut, setBoyut] = useState(null);      // { tarih, x0, w0 } — kutu genişliği köşeden çekilerek değişir
  const VARS_GEN = 170, MIN_GEN = 90, MAX_GEN = 360;
  const konumKaydet = (tarih, k) => authFetch("/kpi/not-konum", { method: "PUT", body: JSON.stringify({ tarih, teknoloji: tek, dx: k.dx, dy: k.dy, genislik: k.w ?? null }) }).catch(() => {});
  const ref = useRef(null);
  const alanRef = useRef(null);
  const [alanBoy, setAlanBoy] = useState({ w: 900, h: 330 });
  useEffect(() => {
    const el = alanRef.current;
    if (!el || typeof ResizeObserver === "undefined") return undefined;
    const ro = new ResizeObserver(([e]) => {
      const w = Math.round(e.contentRect.width || 900), h = Math.round(e.contentRect.height || 330);
      setAlanBoy((o) => (o.w === w && o.h === h ? o : { w, h }));
    });
    ro.observe(el);
    return () => ro.disconnect();
  });
  const yetkili = rol === "yetkili" || rol === "admin";

  // Dönem: son 45 gün / ay / çeyrek (yıl seçimli). Notlar DB'de kalır; yalnız seçili dönemdekiler grafikte görünür.
  const [donem, setDonem] = useState({ tip: "son45", yil: null, ay: null, q: null });
  const donemAralik = () => {
    if (donem.tip === "son45" || !donem.yil) return null;
    const p2 = (n) => String(n).padStart(2, "0");
    if (donem.tip === "ay") { const son = new Date(donem.yil, donem.ay, 0).getDate(); return [`${donem.yil}-${p2(donem.ay)}-01`, `${donem.yil}-${p2(donem.ay)}-${son}`]; }
    const a1 = (donem.q - 1) * 3 + 1, a3 = a1 + 2, son = new Date(donem.yil, a3, 0).getDate();
    return [`${donem.yil}-${p2(a1)}-01`, `${donem.yil}-${p2(a3)}-${son}`];
  };
  const aralik = donemAralik();
  useEffect(() => {
    setVeri(null); setSec(null);
    authFetch(aralik ? `/kpi/gunluk-son?bas=${aralik[0]}&bit=${aralik[1]}` : "/kpi/gunluk-son?gun=45")
      .then(r => r.json()).then(setVeri).catch(() => setVeri({ seri: [] }));
  }, [donem.tip, donem.yil, donem.ay, donem.q]); // eslint-disable-line react-hooks/exhaustive-deps
  const [sonBilgi, setSonBilgi] = useState(null); // varsayılan yıl/ay için veri olan son gün ve yıllar
  useEffect(() => { if (veri?.son_tarih && !sonBilgi) setSonBilgi({ t: veri.son_tarih, yillar: veri.yillar || [] }); }, [veri, sonBilgi]);
  const donemSec = (tip) => {
    const t = sonBilgi?.t || new Date().toISOString().slice(0, 10);
    const y = donem.yil || Number(t.slice(0, 4)), ay = donem.ay || Number(t.slice(5, 7));
    setDonem({ tip, yil: y, ay, q: donem.q || Math.ceil(ay / 3) });
  };
  const donemEtiket = donem.tip === "son45" ? `son ${(veri?.seri || []).length} gün`
    : donem.tip === "ay" ? `${AYLAR[donem.ay - 1]} ${donem.yil}` : `${donem.yil} Q${donem.q}`;
  const secStil = { height: 32, padding: "0 8px", borderRadius: 8, border: "1px solid #CBD5E1", fontSize: 12.5 };
  const donemSecici = (
    <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
      <div role="group" style={{ display: "flex", padding: 3, background: "#E8ECF2", borderRadius: 9, gap: 2 }}>
        {[["son45", "Son 45 gün"], ["ay", "Ay"], ["ceyrek", "Çeyrek"]].map(([k, l]) => (
          <button key={k} type="button" onClick={() => (k === "son45" ? setDonem({ tip: "son45", yil: null, ay: null, q: null }) : donemSec(k))}
            style={{ height: 30, padding: "0 12px", border: 0, borderRadius: 7, fontSize: 12.5, fontWeight: 600, cursor: "pointer", background: donem.tip === k ? "#fff" : "transparent", color: donem.tip === k ? "#0F172A" : "#556070" }}>{l}</button>))}
      </div>
      {donem.tip !== "son45" && (
        <select aria-label="Yıl" value={donem.yil || ""} onChange={(e) => setDonem({ ...donem, yil: Number(e.target.value) })} style={secStil}>
          {(sonBilgi?.yillar || [donem.yil]).map((y) => <option key={y} value={y}>{y}</option>)}
        </select>)}
      {donem.tip === "ay" && (
        <select aria-label="Ay" value={donem.ay || ""} onChange={(e) => setDonem({ ...donem, ay: Number(e.target.value) })} style={secStil}>
          {AYLAR.map((a, i) => <option key={a} value={i + 1}>{a}</option>)}
        </select>)}
      {donem.tip === "ceyrek" && (
        <select aria-label="Çeyrek" value={donem.q || ""} onChange={(e) => setDonem({ ...donem, q: Number(e.target.value) })} style={secStil}>
          {[1, 2, 3, 4].map((q) => <option key={q} value={q}>Q{q}</option>)}
        </select>)}
    </div>
  );
  const seri = (veri?.seri || []).filter(s => s[`kpi_${tek}`] != null);
  const notlariGetir = useCallback(() => {
    if (!seri.length) return;
    authFetch(`/kpi/gun-notlar?teknoloji=${tek}&baslangic=${seri[0].tarih}&bitis=${seri[seri.length - 1].tarih}`)
      .then(r => r.json()).then(d => {
        setNotlar(d.notlar || []);
        const k = {};
        Object.entries(d.konum || {}).forEach(([a, v]) => { const [t, tk] = a.split("|"); if (tk === tek) k[t] = v; });
        setKonum(k);
      }).catch(() => {});
  }, [tek, veri]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { notlariGetir(); }, [notlariGetir]);

  const sonYil = seri.length ? String(seri[seri.length - 1].yil) : null;
  const refDeger = veri?.referans?.[tek]?.[sonYil];
  const degerler = seri.map(s => s[`kpi_${tek}`]);
  const dusuk = (v) => refDeger != null && v < refDeger - 0.002;

  // ilk açılışta en kötü günü seç
  useEffect(() => {
    if (!seri.length || sec) return;
    let en = seri[0];
    seri.forEach(s => { if (s[`kpi_${tek}`] < en[`kpi_${tek}`]) en = s; });
    setSec(en.tarih);
  }, [seri.length, tek]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!sec) return;
    setDetay(null);
    authFetch(`/kpi/gun-detay?tarih=${sec}`).then(r => r.json()).then(setDetay).catch(() => {});
  }, [sec]);

  const ekle = async () => {
    const t = taslak.trim();
    if (!t || !sec) return;
    const r = await (await authFetch("/kpi/gun-not", { method: "POST", body: JSON.stringify({ tarih: sec, teknoloji: tek, not_metni: t }) })).json();
    if (r.basarili) { setTaslak(""); notlariGetir(); } else alert(r.hata);
  };
  const sil = async (id) => { await authFetch(`/kpi/gun-not/${id}`, { method: "DELETE" }); notlariGetir(); };

  if (!veri) return <section style={kart}>{donemSecici}<div style={{ color: "#94A3B8", fontSize: 12 }}>Günlük veri yükleniyor...</div></section>;
  if (!seri.length) return <section style={kart}>{donemSecici}<div style={{ color: "#94A3B8", fontSize: 13 }}>Bu dönemde günlük KPI verisi yok.</div></section>;

  const W = 900, H = 330, L = 66, R = 16, T = 78, B = 34;
  const lo = Math.min(...degerler, refDeger ?? 100) - 0.002, hi = Math.max(...degerler, refDeger ?? 0) + 0.002;
  const X = i => L + i * (W - L - R) / Math.max(1, seri.length - 1);
  const Y = v => T + (hi - v) / (hi - lo) * (H - T - B);
  const ticks = Array.from({ length: 5 }, (_, i) => lo + (hi - lo) * i / 4);
  const notMap = {};
  notlar.forEach(n => { (notMap[n.tarih] = notMap[n.tarih] || []).push(n); });
  const secS = seri.find(s => s.tarih === sec);
  const secNot = notMap[sec] || [];
  const kir = detay?.[sekme] || [];

  return (
    <section style={kart}>
      <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "flex-start" }}>
        <div>
          <h3 style={{ margin: 0, fontSize: 15, fontWeight: 600 }}>{tek === "2g3g" ? "2G3G" : "LTE"} günlük gerçekleşme · {donemEtiket}</h3>
          <p style={{ margin: 0, fontSize: 12.5, color: "#556070" }}>Noktaya tıklayın: sağda o günün 3G / 4G data lost kırılımı açılır; kısa not ekleyip silebilirsiniz. Not kutularını sürükleyerek grafikte istediğiniz yere koyabilirsiniz; sağ alt köşedeki tutamaçtan çekerek kutuyu küçültüp büyütebilirsiniz (çift tık: varsayılan boyut); yer ve boyut kaydedilir, PNG’de de aynı görünür. Notlar siz silene kadar saklanır; dönem değişince o dönemin notları görünür.</p>
          <div style={{ marginTop: 10 }}>{donemSecici}</div>
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <div role="group" style={{ display: "flex", padding: 3, background: "#E8ECF2", borderRadius: 9, gap: 2 }}>
            {[["2g3g", "2G3G"], ["lte", "LTE"]].map(([k, l]) => (
              <button key={k} type="button" onClick={() => { setTek(k); setSec(null); }}
                style={{ height: 30, padding: "0 12px", border: 0, borderRadius: 7, fontSize: 12.5, fontWeight: 600, cursor: "pointer", background: tek === k ? "#fff" : "transparent", color: tek === k ? "#0F172A" : "#556070" }}>{l}</button>))}
          </div>
          <button type="button" disabled={pngMesgul} onClick={async () => { setPngMesgul(true); try { await pngAl(ref.current, `KPI_gunluk_${tek}_notlu.png`); } finally { setPngMesgul(false); } }}
            style={{ height: 34, padding: "0 14px", borderRadius: 8, border: 0, background: "#0369A1", color: "#fff", fontWeight: 600, fontSize: 12.5, cursor: "pointer" }}>{pngMesgul ? "Hazırlanıyor..." : "📷 PNG (notlarla)"}</button>
        </div>
      </div>

      <div style={{ display: "flex", flexWrap: "wrap", gap: 16, alignItems: "flex-start" }}>
        <div ref={ref} style={{ flex: "80 1 620px", minWidth: 0, background: "#fff", padding: 4 }}>
          <div ref={alanRef} style={{ position: "relative" }}>
            <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Günlük availability" style={{ display: "block", fontFamily: "Inter, sans-serif" }}>
              {ticks.map((t, i) => <g key={i}><line x1={L} x2={W - R} y1={Y(t)} y2={Y(t)} stroke="#EEF2F6" /><text x={L - 8} y={Y(t) + 4} textAnchor="end" fontSize="11" fill="#556070">{yuzde(t)}</text></g>)}
              {refDeger != null && <>
                <rect x={L} y={Y(hi)} width={W - L - R} height={Math.max(0, Y(refDeger) - Y(hi))} fill="#0F766E" opacity=".07" />
                <line x1={L} x2={W - R} y1={Y(refDeger)} y2={Y(refDeger)} stroke="#0F766E" strokeWidth="1.5" strokeDasharray="5 4" />
                <text x={L + 6} y={Y(refDeger) - 6} textAnchor="start" fontSize="11" fontWeight="600" fill="#0F766E" stroke="#fff" strokeWidth="4" paintOrder="stroke" strokeLinejoin="round">Referans {yuzde(refDeger)}</text></>}
              {seri.map((s, i) => {
                const adim = Math.max(1, Math.ceil(seri.length / 12));
                const si = seri.findIndex(x => x.tarih === sec);
                const yakin = si >= 0 && i !== si && Math.abs(i - si) < Math.max(2, Math.ceil(adim * 0.7));
                const sonYakin = i !== seri.length - 1 && seri.length - 1 - i < Math.max(2, Math.ceil(adim * 0.7));
                return (s.tarih === sec || i === seri.length - 1 || (i % adim === 0 && !yakin && !sonYakin)) ? s : null;
              }).map((s, i) => s &&
                <text key={s.tarih} x={X(i)} y={H - 12} textAnchor={i === 0 ? "start" : i === seri.length - 1 ? "end" : "middle"} fontSize="10.5" fill={s.tarih === sec ? "#0369A1" : dusuk(s[`kpi_${tek}`]) ? "#B91C1C" : "#556070"} fontWeight={s.tarih === sec || dusuk(s[`kpi_${tek}`]) ? 700 : 400}>{s.tarih.slice(8, 10)}.{s.tarih.slice(5, 7)}</text>)}
              <polyline points={seri.map((s, i) => `${X(i)},${Y(s[`kpi_${tek}`])}`).join(" ")} fill="none" stroke="#EA580C" strokeWidth="2.5" strokeLinejoin="round" />
              {seri.map((s, i) => {
                const v = s[`kpi_${tek}`], notlu = !!notMap[s.tarih], secili = s.tarih === sec, d = dusuk(v);
                return (
                  <circle key={s.tarih} cx={X(i)} cy={Y(v)} r={secili ? 8 : d || notlu ? 6 : 3.5} fill={notlu ? "#0F172A" : d ? "#B91C1C" : "#EA580C"}
                    stroke={secili ? "#0369A1" : "#fff"} strokeWidth={secili ? 3 : 1.5} style={{ cursor: "pointer" }} onClick={() => setSec(s.tarih)}>
                    <title>{`${trTarih(s.tarih)} · ${yuzde(v)}`}</title>
                  </circle>);
              })}
            </svg>
            {goster && (() => {
              // Not kutuları: varsayılan olarak sırayla farklı yüksekliklere dizilir (üst üste binmesin);
              // yetkili kullanıcı kutuyu sürükleyip istediği yere koyar, yer kaydedilir ve PNG'de de aynı görünür.
              let sira = 0;
              const kutular = seri.map((s, i) => {
                if (!notMap[s.tarih]) return null;
                const px = X(i) / W * 100, py = Y(s[`kpi_${tek}`]) / H * 100;
                const vars = { dx: (sira % 2 ? 6 : -6), dy: -(16 + (sira % 3) * 13) };
                sira += 1;
                const k0 = { ...vars, ...(konum[s.tarih] || {}) };
                const gen = Math.max(MIN_GEN, Math.min(MAX_GEN, k0.w || VARS_GEN));
                // Kutu grafik alanının dışına taşmasın (ekranda ve PNG'de): yatayda yarım kutu, dikeyde kutu yüksekliği kadar sınırla
                const yarim = (gen / 2 + 3) / alanBoy.w * 100, boy = (gen < 130 ? 72 : 62) / alanBoy.h * 100;
                const kx = Math.min(100 - yarim, Math.max(yarim, px + k0.dx)), ky = Math.min(100, Math.max(boy, py + k0.dy));
                const k = { dx: kx - px, dy: ky - py, w: k0.w, gen };
                return { s, px, py, k };
              }).filter(Boolean);
              return (
                <>
                  <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", pointerEvents: "none" }}>
                    {kutular.map(({ s, px, py, k }) => <line key={s.tarih} x1={px} y1={py} x2={px + k.dx} y2={py + k.dy} stroke="#0F172A" strokeWidth="1.2" vectorEffect="non-scaling-stroke" strokeDasharray="3 2" />)}
                  </svg>
                  {kutular.map(({ s, px, py, k }) => (
                    <div key={s.tarih}
                      onPointerDown={yetkili ? (e => { e.preventDefault(); e.currentTarget.setPointerCapture(e.pointerId); setSurukle({ tarih: s.tarih, x0: e.clientX, y0: e.clientY, dx0: k.dx, dy0: k.dy }); }) : undefined}
                      onPointerMove={yetkili ? (e => {
                        if (!surukle || surukle.tarih !== s.tarih || !alanRef.current) return;
                        const r = alanRef.current.getBoundingClientRect();
                        setKonum(o => ({ ...o, [s.tarih]: { ...(o[s.tarih] || {}), dx: surukle.dx0 + (e.clientX - surukle.x0) / r.width * 100, dy: surukle.dy0 + (e.clientY - surukle.y0) / r.height * 100 } }));
                      }) : undefined}
                      onPointerUp={yetkili ? (() => {
                        if (!surukle) return;
                        konumKaydet(s.tarih, { ...k, ...(konum[s.tarih] || {}) });
                        setSurukle(null);
                      }) : undefined}
                      title={yetkili ? "Sürükleyerek yerini değiştirin" : undefined}
                      style={{ position: "absolute", left: `${px + k.dx}%`, top: `${py + k.dy}%`, transform: "translate(-50%, -100%)",
                        width: k.gen, boxSizing: "border-box", background: "#0F172A", color: "#fff", borderRadius: 8, padding: k.gen < 130 ? "5px 14px 5px 7px" : "6px 16px 6px 8px",
                        fontSize: k.gen < 130 ? 10 : k.gen > 240 ? 12 : 11, lineHeight: 1.35, overflowWrap: "anywhere",
                        cursor: yetkili ? (surukle?.tarih === s.tarih ? "grabbing" : "grab") : "default", touchAction: "none", userSelect: "none",
                        boxShadow: "0 4px 12px rgba(15,23,42,.25)", zIndex: surukle?.tarih === s.tarih ? 5 : 2 }}>
                      <div style={{ fontWeight: 700, color: "#FDBA74" }}>{trTarih(s.tarih).slice(0, 5)} · {yuzde(s[`kpi_${tek}`])}</div>
                      {notMap[s.tarih].map(n => <div key={n.id}>• {n.not_metni}</div>)}
                      {yetkili && (
                        <span role="separator" aria-label="Not kutusunu boyutlandır" title="Çekerek genişliği değiştirin · çift tıkla: varsayılan boyut"
                          data-html2canvas-ignore="true"
                          onPointerDown={e => { e.preventDefault(); e.stopPropagation(); e.currentTarget.setPointerCapture(e.pointerId); setBoyut({ tarih: s.tarih, x0: e.clientX, w0: k.gen }); }}
                          onPointerMove={e => {
                            if (!boyut || boyut.tarih !== s.tarih) return;
                            e.stopPropagation();
                            // kutu ortalı durduğu için kenar farkının iki katı kadar genişler
                            const w = Math.round(Math.max(MIN_GEN, Math.min(MAX_GEN, boyut.w0 + (e.clientX - boyut.x0) * 2)));
                            setKonum(o => ({ ...o, [s.tarih]: { ...k, ...(o[s.tarih] || {}), w } }));
                          }}
                          onPointerUp={e => { if (!boyut) return; e.stopPropagation(); konumKaydet(s.tarih, { ...k, ...(konum[s.tarih] || {}) }); setBoyut(null); }}
                          onDoubleClick={e => { e.stopPropagation(); const k2 = { ...k, ...(konum[s.tarih] || {}), w: VARS_GEN }; setKonum(o => ({ ...o, [s.tarih]: k2 })); konumKaydet(s.tarih, k2); }}
                          style={{ position: "absolute", right: 2, bottom: 2, width: 12, height: 12, cursor: "ew-resize", touchAction: "none",
                            background: "linear-gradient(135deg, transparent 50%, #94A3B8 50%, #94A3B8 60%, transparent 60%, transparent 72%, #94A3B8 72%, #94A3B8 82%, transparent 82%)" }} />
                      )}
                    </div>
                  ))}
                </>
              );
            })()}
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 14, fontSize: 12, color: "#334155", marginTop: 6 }}>
            <span>━ <span style={{ color: "#EA580C" }}>günlük</span></span><span style={{ color: "#0F766E" }}>┅ referans</span>
            <span><span style={{ color: "#B91C1C" }}>●</span> referansın 0,002 pp+ altı</span><span>● notlu gün</span>
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", borderTop: "1px dashed #CBD5E1", paddingTop: 6, marginTop: 6, fontSize: 11, color: "#556070" }}>
            <span>{tek === "2g3g" ? "2G3G" : "LTE"} · {trTarih(seri[0].tarih)}–{trTarih(seri[seri.length - 1].tarih)} · notlar {goster ? "dahil" : "hariç"} · {new Date().toLocaleString("tr-TR", { dateStyle: "short", timeStyle: "short" })}</span>
            <span style={{ fontWeight: 700, color: "#0369A1" }}>Şebeke Nabzı</span>
          </div>
        </div>

        <div style={{ flex: "36 1 320px", minWidth: 0, display: "flex", flexDirection: "column", gap: 10 }}>
          <div>
            <div style={{ fontSize: 11.5, fontWeight: 600, color: "#556070", textTransform: "uppercase", letterSpacing: ".05em" }}>Seçili gün</div>
            <div style={{ fontFamily: "'Space Grotesk', Inter, sans-serif", fontSize: 22, fontWeight: 600 }}>{trTarih(sec)}</div>
            {secS && <div style={{ fontSize: 13, fontWeight: 600, color: dusuk(secS[`kpi_${tek}`]) ? "#B91C1C" : "#0F766E" }}>{yuzde(secS[`kpi_${tek}`])} · {dusuk(secS[`kpi_${tek}`]) ? "referansın altında" : "hedefe yakın"}{detay ? ` · ${detay.kesinti} kesinti` : ""}</div>}
          </div>
          <div role="group" style={{ display: "flex", padding: 3, background: "#E8ECF2", borderRadius: 9, gap: 2 }}>
            {[["k3", "3G data lost kırılımı"], ["k4", "4G data lost kırılımı"]].map(([k, l]) => (
              <button key={k} type="button" onClick={() => setSekme(k)} style={{ flex: 1, height: 30, border: 0, borderRadius: 7, fontSize: 12, fontWeight: 600, cursor: "pointer", background: sekme === k ? "#fff" : "transparent", color: sekme === k ? "#0F172A" : "#556070" }}>{l}</button>))}
          </div>
          {!detay ? <div style={{ color: "#94A3B8", fontSize: 12 }}>Yükleniyor...</div> : kir.length === 0 ? <div style={{ color: "#94A3B8", fontSize: 12 }}>Bu gün için kesinti kaydı yok.</div> : (
            <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
              {kir.slice(0, 7).map(k => (
                <div key={k.ad} style={{ display: "grid", gridTemplateColumns: "100px 1fr 86px", gap: 8, alignItems: "center", fontSize: 12.5 }}>
                  <span style={{ fontWeight: 500, color: "#334155" }}>{k.ad}</span>
                  <span style={{ height: 9, background: "#EEF2F6", borderRadius: 5, overflow: "hidden" }}><span style={{ display: "block", height: "100%", width: `${k.pay}%`, background: KOK[k.ad] || "#94A3B8" }} /></span>
                  <span style={{ textAlign: "right", fontWeight: 600 }}>%{k.pay.toLocaleString("tr-TR")} <span style={{ color: "#556070", fontWeight: 400 }}>{k.saha} saha</span></span>
                </div>))}
              {detay.sahalar?.length > 0 && <div style={{ fontSize: 12.5, color: "#334155" }}>En çok etkileyen: <b>{detay.sahalar.slice(0, 3).map(s => s.site_id).join(", ")}</b></div>}
            </div>
          )}
          <div style={{ borderTop: "1px solid #EEF2F6", paddingTop: 10, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ fontSize: 13, fontWeight: 600 }}>Bu günün notları</div>
            {secNot.length === 0 && <div style={{ fontSize: 12.5, color: "#556070" }}>Henüz not yok.</div>}
            {secNot.map(n => (
              <div key={n.id} style={{ display: "flex", gap: 8, alignItems: "flex-start", background: "#F8FAFC", border: "1px solid #E2E8F0", borderRadius: 8, padding: "7px 10px" }}>
                <span style={{ flex: 1, fontSize: 13, lineHeight: 1.4 }}>{n.not_metni}<span style={{ display: "block", fontSize: 11, color: "#556070" }}>{n.ekleyen || ""}</span></span>
                {yetkili && <button type="button" aria-label="Notu sil" onClick={() => sil(n.id)} style={{ width: 28, height: 28, border: 0, background: "transparent", color: "#B91C1C", fontWeight: 700, fontSize: 16, cursor: "pointer" }}>×</button>}
              </div>))}
            {yetkili && (
              <div style={{ display: "flex", gap: 8 }}>
                <input aria-label="Kısa not" maxLength={120} placeholder="Kısa not (ör. bölgesel enerji kesintisi)" value={taslak} onChange={e => setTaslak(e.target.value)}
                  onKeyDown={e => { if (e.key === "Enter") ekle(); }} style={{ flex: 1, minWidth: 0, height: 36, padding: "0 10px", border: "1px solid #CBD5E1", borderRadius: 8, fontSize: 13 }} />
                <button type="button" onClick={ekle} style={{ height: 36, padding: "0 12px", borderRadius: 8, border: 0, background: "#0369A1", color: "#fff", fontWeight: 600, fontSize: 12.5, cursor: "pointer" }}>Not ekle</button>
              </div>)}
            <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 12.5, color: "#334155" }}>
              <input type="checkbox" checked={goster} onChange={() => setGoster(g => !g)} />Notları grafikte ve PNG çıktısında göster</label>
          </div>
        </div>
      </div>
    </section>
  );
}

// Aylık medyanın hedefe göre durumu: çubuk = gerçekleşen, siyah çizgi = hedef, zemin bantları iyi / dikkat / kötü
export function KpiBullet({ veri, referansMap }) {
  const yillar = [...new Set((veri || []).map(v => v.yil).filter(y => typeof y === "number" || /^\d{4}$/.test(String(y))))].map(Number).sort();
  const [yil, setYil] = useState(null);
  const y = yil || yillar[yillar.length - 1];
  if (!y) return null;
  const blok = (metrik, refKey, etiket) => {
    const ref = referansMap(refKey)?.[String(y)];
    const satir = AYLAR.map(ay => ({ ay, v: (veri.find(x => String(x.yil) === String(y) && x.ay === ay) || {})[metrik] })).filter(s => s.v != null);
    if (!satir.length || ref == null) return <div style={{ fontSize: 12, color: "#94A3B8" }}>{etiket}: veri veya referans yok</div>;
    const lo = Math.min(ref - 0.008, ...satir.map(s => s.v)) - 0.001, hi = Math.max(ref + 0.004, ...satir.map(s => s.v)) + 0.001;
    const P = v => (v - lo) / (hi - lo) * 100;
    return (
      <div style={{ flex: "1 1 420px", minWidth: 0, display: "flex", flexDirection: "column", gap: 7 }}>
        <div style={{ fontSize: 13, fontWeight: 700 }}>{etiket} <span style={{ fontWeight: 400, color: "#556070" }}>· hedef {yuzde(ref)}</span></div>
        {satir.map(s => {
          const c = s.v >= ref ? "#0F766E" : s.v >= ref - 0.002 ? "#B45309" : "#B91C1C";
          return (
            <div key={s.ay} style={{ display: "grid", gridTemplateColumns: "60px 1fr 76px", gap: 10, alignItems: "center", fontSize: 12.5 }}>
              <span style={{ fontWeight: 600, color: "#334155" }}>{s.ay}</span>
              <span style={{ position: "relative", height: 20, borderRadius: 4, overflow: "hidden", background: `linear-gradient(90deg,#F6D7D3 0 ${P(ref - 0.002)}%,#FBE9D2 ${P(ref - 0.002)}% ${P(ref)}%,#DDEFEA ${P(ref)}% 100%)` }}>
                <span style={{ position: "absolute", left: 0, top: 6, height: 8, width: `${P(s.v)}%`, background: c, borderRadius: "0 3px 3px 0" }} />
                <span style={{ position: "absolute", left: `${P(ref)}%`, top: 2, bottom: 2, width: 3, background: "#0F172A" }} />
              </span>
              <span style={{ textAlign: "right", fontWeight: 700, color: c, fontVariantNumeric: "tabular-nums" }}>{yuzde(s.v)}</span>
            </div>);
        })}
      </div>
    );
  };
  return (
    <section style={{ ...kart, marginBottom: 16 }}>
      <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10 }}>
        <div><h3 style={{ margin: 0, fontSize: 15, fontWeight: 600 }}>Hedefe göre aylık durum · {y}</h3>
          <p style={{ margin: 0, fontSize: 12.5, color: "#556070" }}>Çubuk gerçekleşen aylık medyan, siyah çizgi hedef; zemin: yeşil hedefte, açık turuncu 0,002 pp’ye kadar altında, kırmızı daha fazla altında.</p></div>
        <select aria-label="Yıl" value={y} onChange={e => setYil(Number(e.target.value))} style={{ height: 34, borderRadius: 8, border: "1px solid #CBD5E1", padding: "0 10px" }}>
          {yillar.map(x => <option key={x} value={x}>{x}</option>)}</select>
      </div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 28 }}>
        {blok("kpi_2g3g_median", "2g3g", "2G3G")}
        {blok("kpi_lte_median", "lte", "LTE")}
      </div>
    </section>
  );
}

