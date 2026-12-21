// KPI Trafik Availability ekleri:
//  - KpiGunNot: son günlerin günlük availability'si; düşüş gününe tıklayınca 3G/4G data lost kırılımı,
//    güne kısa not ekle/sil; notlar grafikte ve PNG çıktısında görünür.
//  - KpiBullet: aylık medyanın hedefe göre durumu (bullet görünümü).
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
  const c = await window.html2canvas(el, { backgroundColor: "#ffffff", scale: 2 });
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
  const ref = useRef(null);
  const alanRef = useRef(null);
  const yetkili = rol === "yetkili" || rol === "admin";

  useEffect(() => { authFetch("/kpi/gunluk-son?gun=45").then(r => r.json()).then(setVeri).catch(() => setVeri({ seri: [] })); }, []);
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

  if (!veri) return <div style={{ color: "#94A3B8", fontSize: 12 }}>Günlük veri yükleniyor...</div>;
  if (!seri.length) return null;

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
          <h3 style={{ margin: 0, fontSize: 15, fontWeight: 600 }}>{tek === "2g3g" ? "2G3G" : "LTE"} günlük gerçekleşme · son {seri.length} gün</h3>
          <p style={{ margin: 0, fontSize: 12.5, color: "#556070" }}>Noktaya tıklayın: sağda o günün 3G / 4G data lost kırılımı açılır; kısa not ekleyip silebilirsiniz. Not kutularını sürükleyerek grafikte istediğiniz yere koyabilirsiniz; yer kaydedilir ve PNG’de de aynı görünür.</p>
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
                <text x={W - R} y={Y(refDeger) - 6} textAnchor="end" fontSize="11" fontWeight="600" fill="#0F766E">Referans {yuzde(refDeger)}</text></>}
              {seri.map((s, i) => (i % 4 === 0 || i === seri.length - 1 || s.tarih === sec) &&
                <text key={s.tarih} x={X(i)} y={H - 12} textAnchor="middle" fontSize="10.5" fill={s.tarih === sec ? "#0369A1" : dusuk(s[`kpi_${tek}`]) ? "#B91C1C" : "#556070"} fontWeight={s.tarih === sec || dusuk(s[`kpi_${tek}`]) ? 700 : 400}>{s.tarih.slice(8, 10)}.{s.tarih.slice(5, 7)}</text>)}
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
                const k = konum[s.tarih] || vars;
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
                        setKonum(o => ({ ...o, [s.tarih]: { dx: surukle.dx0 + (e.clientX - surukle.x0) / r.width * 100, dy: surukle.dy0 + (e.clientY - surukle.y0) / r.height * 100 } }));
                      }) : undefined}
                      onPointerUp={yetkili ? (() => {
                        if (!surukle) return;
                        const k2 = konum[s.tarih] || k;
                        authFetch("/kpi/not-konum", { method: "PUT", body: JSON.stringify({ tarih: s.tarih, teknoloji: tek, dx: k2.dx, dy: k2.dy }) }).catch(() => {});
                        setSurukle(null);
                      }) : undefined}
                      title={yetkili ? "Sürükleyerek yerini değiştirin" : undefined}
                      style={{ position: "absolute", left: `${px + k.dx}%`, top: `${py + k.dy}%`, transform: "translate(-50%, -100%)",
                        width: 170, background: "#0F172A", color: "#fff", borderRadius: 8, padding: "6px 8px", fontSize: 11, lineHeight: 1.35,
                        cursor: yetkili ? (surukle?.tarih === s.tarih ? "grabbing" : "grab") : "default", touchAction: "none", userSelect: "none",
                        boxShadow: "0 4px 12px rgba(15,23,42,.25)", zIndex: surukle?.tarih === s.tarih ? 5 : 2 }}>
                      <div style={{ fontWeight: 700, color: "#FDBA74" }}>{trTarih(s.tarih).slice(0, 5)} · {yuzde(s[`kpi_${tek}`])}</div>
                      {notMap[s.tarih].map(n => <div key={n.id}>• {n.not_metni}</div>)}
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

// Aylık median: yılları yan yana karşılaştırma (seçilen yıllar, her yıl kendi referansıyla)
const YIL_RENK = ["#94A3B8", "#2563EB", "#EA580C", "#0F766E", "#7C3AED"];
export function KpiAylikKarsilastirma({ veri, referansMap }) {
  const yillar = [...new Set((veri || []).map(v => v.yil).filter(y => /^\d{4}$/.test(String(y))))].map(Number).sort();
  const [secili, setSecili] = useState(null);
  const ref = useRef(null);
  const [mesgul, setMesgul] = useState(false);
  const sec = secili || yillar.slice(-3);
  if (!yillar.length) return null;
  const renk = y => YIL_RENK[yillar.indexOf(y) % YIL_RENK.length];
  const kisa = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
  const grafik = (metrik, refKey, etiket) => {
    const deg = y => AYLAR.map(ay => { const r = (veri || []).find(x => String(x.yil) === String(y) && x.ay === ay); return r && r[metrik] != null ? Number(r[metrik]) : null; });
    const tum = sec.flatMap(y => deg(y)).filter(v => v != null);
    const refs = sec.map(y => referansMap(refKey)?.[String(y)]).filter(v => v != null);
    if (!tum.length) return null;
    const lo = Math.min(...tum, ...refs) - 0.001, hi = Math.max(...tum, ...refs) + 0.001;
    const W = 600, H = 280, L = 62, R = 14, T = 14, B = 30;
    const X = i => L + i * (W - L - R) / 11, Y = v => T + (hi - v) / (hi - lo) * (H - T - B);
    const son = sec[sec.length - 1], once = sec[sec.length - 2];
    return (
      <div style={{ flex: "1 1 460px", minWidth: 0 }}>
        <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 4 }}>{etiket}</div>
        <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`${etiket} aylık median yıl karşılaştırması`} style={{ display: "block", fontFamily: "Inter, sans-serif" }}>
          {Array.from({ length: 5 }, (_, i) => lo + (hi - lo) * i / 4).map((t, i) => <g key={i}><line x1={L} x2={W - R} y1={Y(t)} y2={Y(t)} stroke="#EEF2F6" /><text x={L - 8} y={Y(t) + 4} textAnchor="end" fontSize="11" fill="#556070">{yuzde(t)}</text></g>)}
          {kisa.map((m, i) => <text key={m} x={X(i)} y={H - 10} textAnchor="middle" fontSize="11" fill="#556070">{m}</text>)}
          {sec.map(y => { const r = referansMap(refKey)?.[String(y)]; return r != null && <line key={"r" + y} x1={L} x2={W - R} y1={Y(r)} y2={Y(r)} stroke={renk(y)} strokeWidth="1.2" strokeDasharray="5 4" opacity=".8" />; })}
          {sec.map(y => {
            const d = deg(y);
            const pts = d.map((v, i) => v == null ? null : `${X(i)},${Y(v)}`).filter(Boolean).join(" ");
            return (<g key={y}><polyline points={pts} fill="none" stroke={renk(y)} strokeWidth={y === son ? 3 : 2} strokeLinejoin="round" />
              {d.map((v, i) => v != null && <circle key={i} cx={X(i)} cy={Y(v)} r={y === son ? 3.5 : 2.5} fill={renk(y)}><title>{`${AYLAR[i]} ${y}: ${yuzde(v)}`}</title></circle>)}</g>);
          })}
        </svg>
        {once && (() => {
          const a = deg(once), b = deg(son);
          return (
            <div style={{ display: "grid", gridTemplateColumns: "92px repeat(12, minmax(0,1fr))", gap: 2, fontSize: 11, alignItems: "center", marginTop: 4 }}>
              <span style={{ fontWeight: 600, color: "#556070" }}>{once}→{son}</span>
              {b.map((v, i) => {
                const f = v != null && a[i] != null ? v - a[i] : null;
                return <span key={i} style={{ textAlign: "center", fontWeight: 700, borderRadius: 3, padding: "3px 0",
                  background: f == null ? "#F8FAFC" : f >= 0 ? "#E6F4F1" : "#FDECEC", color: f == null ? "#94A3B8" : f >= 0 ? "#0F766E" : "#B91C1C" }}>
                  {f == null ? "—" : (f > 0 ? "+" : f < 0 ? "−" : "") + Math.abs(f).toFixed(3).replace(".", ",")}</span>;
              })}
            </div>);
        })()}
      </div>
    );
  };
  return (
    <section ref={ref} style={{ ...kart, marginBottom: 16 }}>
      <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "flex-start" }}>
        <div><h3 style={{ margin: 0, fontSize: 15, fontWeight: 600 }}>Aylık median · yıl karşılaştırması</h3>
          <p style={{ margin: 0, fontSize: 12.5, color: "#556070" }}>Seçilen yılların aylık medyanı aynı grafikte; kesik çizgiler her yılın kendi referansı. Alttaki satır son iki seçili yılın farkı (pp).</p></div>
        <div style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
          {yillar.map(y => {
            const on = sec.includes(y);
            return <button key={y} type="button" aria-pressed={on} onClick={() => setSecili(on ? sec.filter(x => x !== y) : [...sec, y].sort())}
              style={{ height: 30, padding: "0 12px", borderRadius: 999, border: `1.5px solid ${renk(y)}`, background: on ? renk(y) : "#fff", color: on ? "#fff" : "#334155", fontSize: 12.5, fontWeight: 700, cursor: "pointer" }}>{y}</button>;
          })}
          <button type="button" disabled={mesgul} onClick={async () => { setMesgul(true); try { await pngAl(ref.current, `KPI_aylik_median_${sec.join("_")}.png`); } finally { setMesgul(false); } }}
            style={{ height: 30, padding: "0 12px", borderRadius: 8, border: "1px solid #CBD5E1", background: "#fff", fontSize: 12, cursor: "pointer" }}>{mesgul ? "..." : "📷 PNG"}</button>
        </div>
      </div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 14, fontSize: 12, color: "#334155" }}>
        {sec.map(y => <span key={y} style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><span style={{ width: 16, height: 3, background: renk(y), borderRadius: 2 }} />{y}</span>)}
        <span style={{ color: "#556070" }}>┅ referans (yıl rengiyle)</span>
      </div>
      {sec.length === 0 ? <div style={{ fontSize: 12.5, color: "#94A3B8" }}>En az bir yıl seçin.</div> : (
        <div style={{ display: "flex", flexWrap: "wrap", gap: 24 }}>
          {grafik("kpi_2g3g_median", "2g3g", "2G3G")}
          {grafik("kpi_lte_median", "lte", "LTE")}
        </div>)}
    </section>
  );
}
