// Haftalık rapor: tek A4 sayfa (KPI, 3G/4G dağılım, Özet Format (tümü), KPI düşüş günleri + notlar, en çok kesilen sahalar).
// "Yazdır / PDF" tarayıcının yazdır penceresini açar; hedef olarak "PDF olarak kaydet" seçilir.
import { pngTuval } from "./pngTuval";
import { useState, useEffect, useRef } from "react";

const authFetch = (url) => fetch(url, { headers: { Authorization: `Bearer ${localStorage.getItem("token")}` } });
const tr = (t) => (t ? t.split("-").reverse().join(".") : "");
const s2 = (v, d = 1) => (v == null ? "—" : Number(v).toLocaleString("tr-TR", { minimumFractionDigits: d, maximumFractionDigits: d }));
const SG = "'Space Grotesk', Inter, sans-serif";
const YAZDIR_CSS = `@media print { body * { visibility: hidden !important; } #haftalik-rapor, #haftalik-rapor * { visibility: visible !important; }
  #haftalik-rapor { position: absolute; left: 0; top: 0; box-shadow: none !important; margin: 0 !important; } @page { size: A4; margin: 0; } }`;

export default function HaftalikRapor({ onKapat }) {
  const [bitis, setBitis] = useState("");
  const [v, setV] = useState(null);
  const ref = useRef(null);
  useEffect(() => {
    setV(null);
    authFetch(`/rapor/haftalik${bitis ? `?bitis=${bitis}` : ""}`).then(r => r.json()).then(d => { setV(d); if (!bitis && d.secilen) setBitis(d.secilen); }).catch(e => setV({ hata: String(e) }));
  }, [bitis]); // eslint-disable-line react-hooks/exhaustive-deps

  const png = async () => {
    if (!window.html2canvas) {
      await new Promise((ok, h) => { const s = document.createElement("script"); s.src = "https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js"; s.onload = ok; s.onerror = h; document.body.appendChild(s); });
    }
    const c = await pngTuval(ref.current);
    const a = document.createElement("a"); a.href = c.toDataURL("image/png"); a.download = `Haftalik_rapor_${v?.bitis}.png`; a.click();
  };

  const fark = (a, b, tersIyi) => {
    if (a == null || b == null) return null;
    const iyi = tersIyi ? a <= b : a >= b;
    return { renk: iyi ? "#0F766E" : "#B45309" };
  };
  const kutu = (etiket, deger, alt, renk) => (
    <div style={{ border: "1px solid #E2E8F0", borderRadius: 8, padding: "9px 10px" }}>
      <div style={{ fontSize: 12, color: "#556070", fontWeight: 600 }}>{etiket}</div>
      <div style={{ fontFamily: SG, fontSize: 20, fontWeight: 600 }}>{deger}</div>
      <div style={{ fontSize: 12, color: renk || "#556070", fontWeight: 600 }}>{alt}</div>
    </div>
  );
  const TH = { background: "#185FA5", color: "#fff", fontSize: 12, fontWeight: 600, padding: "6px 8px", textAlign: "left" };

  return (
    <div style={{ position: "fixed", inset: 0, background: "rgba(15,23,42,.5)", zIndex: 1000, overflowY: "auto", padding: "24px 12px" }} onClick={onKapat}>
      <style>{YAZDIR_CSS}</style>
      <div onClick={e => e.stopPropagation()} style={{ width: 794, maxWidth: "100%", margin: "0 auto", display: "flex", flexDirection: "column", gap: 10 }}>
        <div style={{ display: "flex", gap: 8, alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", background: "#fff", borderRadius: 10, padding: "10px 12px" }}>
          <label style={{ fontSize: 13, fontWeight: 600, display: "flex", gap: 8, alignItems: "center" }}>Haftadan bir gün
            <input type="date" value={bitis} onChange={e => setBitis(e.target.value)} style={{ height: 34, border: "1px solid #CBD5E1", borderRadius: 8, padding: "0 8px" }} /></label>
          <div style={{ display: "flex", gap: 8 }}>
            <button type="button" onClick={png} style={{ height: 36, padding: "0 12px", borderRadius: 8, border: "1px solid #CBD5E1", background: "#fff", cursor: "pointer" }}>📷 PNG</button>
            <button type="button" onClick={() => window.print()} style={{ height: 36, padding: "0 14px", borderRadius: 8, border: 0, background: "#0369A1", color: "#fff", fontWeight: 600, cursor: "pointer" }}>Yazdır / PDF</button>
            <button type="button" onClick={onKapat} aria-label="Kapat" style={{ height: 36, width: 36, borderRadius: 8, border: "1px solid #CBD5E1", background: "#fff", cursor: "pointer" }}>✕</button>
          </div>
        </div>
        <div id="haftalik-rapor" ref={ref} className="koru" style={{ width: 794, minHeight: 1123, background: "#fff", padding: "40px 44px", boxSizing: "border-box", fontFamily: "Inter, system-ui, sans-serif", color: "#0F172A", display: "flex", flexDirection: "column", gap: 14, boxShadow: "0 10px 30px rgba(15,23,42,.25)" }}>
          {!v ? <div style={{ color: "#94A3B8" }}>Yükleniyor...</div> : (v.hata || !v.dagilim) ? <div style={{ color: "#9B1C1C" }}>{v.hata || v.detail || "Rapor alınamadı"}</div> : (
            <>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", borderBottom: "2px solid #0F172A", paddingBottom: 10 }}>
                <div><div style={{ fontSize: 12, fontWeight: 700, color: "#0369A1", letterSpacing: ".06em", textTransform: "uppercase" }}>Şebeke Nabzı · haftalık rapor</div>
                  <h1 style={{ margin: "2px 0 0", fontFamily: SG, fontSize: 24, fontWeight: 600 }}>{v.bolge} · Hafta {v.hafta} · {tr(v.baslangic).slice(0, 5)}–{tr(v.bitis)}{v.hafta_tam === false ? " (hafta sürüyor)" : ""}</h1></div>
                <div style={{ textAlign: "right", fontSize: 12, color: "#556070" }}>Oluşturulma<br />{new Date().toLocaleString("tr-TR", { dateStyle: "short", timeStyle: "short" })}</div>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0,1fr))", gap: 8 }}>
                {kutu("Kesinti", v.kesinti, `geçen hafta ${v.kesinti_onceki}`, fark(v.kesinti, v.kesinti_onceki, true)?.renk)}
                {kutu("Ort. süre", `${s2(v.ort_sure)} sa`, `geçen hafta ${s2(v.ort_sure_onceki)}`, fark(v.ort_sure, v.ort_sure_onceki, true)?.renk)}
                {kutu("2G3G availability", v.kpi_2g3g != null ? `%${s2(v.kpi_2g3g, 3)}` : "—", `hedef %${s2(v.kpi_ref, 3)}`, v.kpi_2g3g != null && v.kpi_ref != null && v.kpi_2g3g < v.kpi_ref ? "#B91C1C" : "#0F766E")}
                {kutu("AVB final · 2G3G", v.avb_final != null ? s2(v.avb_final, 2) : "—", "ay içi son rapor")}
              </div>
              {[["3G", v.dagilim], ["4G", v.dagilim4g]].filter(([, d]) => d && d.length).map(([t, d]) => (
                <div key={t} style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                  <h2 style={{ margin: "4px 0 0", fontSize: 14 }}>Dağılım ({t} data lost)</h2>
                  <div style={{ display: "grid", gridTemplateColumns: `repeat(${Math.max(1, d.length)}, minmax(0,1fr))`, gap: 6 }}>
                    {d.map(x => (
                      <div key={x.ust} style={{ background: "#E5E7EB", borderRadius: 6, padding: "5px 4px", textAlign: "center" }}>
                        <div style={{ fontSize: 11.5, fontWeight: 700 }}>{x.ust}</div><div style={{ fontSize: 13.5, fontWeight: 700 }}>%{s2(x.pay)}</div>
                        {x.alt && <div style={{ marginTop: 4, background: "#1D6B41", color: "#fff", borderRadius: 4, padding: "3px 2px", fontSize: 11.5, fontWeight: 600 }}>{x.alt} %{s2(x.alt_pay)}</div>}
                      </div>))}
                  </div>
                </div>))}
              <div style={{ display: "grid", gridTemplateColumns: "1.15fr 1fr", gap: 16, alignItems: "start" }}>
                <div><h2 style={{ margin: "0 0 6px", fontSize: 14 }}>Özet Format</h2>
                  <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
                    <thead><tr><th style={TH}>Problem kodu</th><th style={{ ...TH, textAlign: "right" }}>Adet</th><th style={{ ...TH, textAlign: "right" }}>Süre</th><th style={{ ...TH, textAlign: "right" }}>Ort. gelir</th><th style={{ ...TH, textAlign: "right" }}>Etki</th></tr></thead>
                    <tbody>{v.ozet.map((o, i) => (
                      <tr key={o.ad} style={{ background: i % 2 ? "#F8FAFC" : "#fff" }}>
                        <td style={{ padding: "5px 8px" }}>{o.ad}</td><td style={{ padding: "5px 8px", textAlign: "right" }}>{o.adet}</td>
                        <td style={{ padding: "5px 8px", textAlign: "right" }}>{s2(o.sure)}</td>
                        <td style={{ padding: "5px 8px", textAlign: "right", color: "#185FA5", fontWeight: 600 }}>{o.ort_gelir ? `₺${Math.round(o.ort_gelir).toLocaleString("tr-TR")}` : "-"}</td>
                        <td style={{ padding: "5px 8px", textAlign: "right", color: "#D85A30", fontWeight: 700 }}>%{s2(o.etki * 100)}</td></tr>))}
                      {v.ozet_toplam && (
                        <tr style={{ background: "#FEF3C7", fontWeight: 700, borderTop: "2px solid #F59E0B" }}>
                          <td style={{ padding: "5px 8px" }}>Toplam</td><td style={{ padding: "5px 8px", textAlign: "right" }}>{v.ozet_toplam.adet}</td>
                          <td style={{ padding: "5px 8px", textAlign: "right" }}>{s2(v.ozet_toplam.sure)}</td>
                          <td style={{ padding: "5px 8px", textAlign: "right" }}>{v.ozet_toplam.ort_gelir ? `₺${Math.round(v.ozet_toplam.ort_gelir).toLocaleString("tr-TR")}` : "-"}</td>
                          <td style={{ padding: "5px 8px", textAlign: "right" }}>%100</td></tr>)}</tbody>
                  </table></div>
                <div><h2 style={{ margin: "0 0 6px", fontSize: 14 }}>KPI düşüş günleri ve notlar</h2>
                  <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                    {v.dusuk_gunler.length === 0 && <div style={{ fontSize: 12.5, color: "#556070" }}>Bu hafta referansın belirgin altında gün yok.</div>}
                    {v.dusuk_gunler.map(d => (
                      <div key={d.tarih} style={{ borderLeft: "3px solid #B91C1C", background: "#FFF7F7", padding: "6px 9px", fontSize: 12, lineHeight: 1.4 }}>
                        <b>{tr(d.tarih).slice(0, 5)} · %{s2(d.deger, 3)}</b><br />{d.notlar.length ? d.notlar.join(" · ") : <span style={{ color: "#556070" }}>not girilmemiş</span>}</div>))}
                  </div></div>
              </div>
              <h2 style={{ margin: "4px 0 0", fontSize: 14 }}>Bu hafta en çok kesilen sahalar</h2>
              <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
                <thead><tr>{["Saha", "İl · ilçe", "Kesinti", "Süre (sa)", "Baskın sebep"].map((b, i) => <th key={b} style={{ textAlign: i > 1 && i < 4 ? "right" : "left", fontSize: 11, color: "#556070", textTransform: "uppercase", padding: "6px 8px", borderBottom: "1px solid #E2E8F0", background: "#F8FAFC" }}>{b}</th>)}</tr></thead>
                <tbody>{v.sahalar.map(s => (
                  <tr key={s.site_id}><td style={{ padding: "6px 8px", fontWeight: 700, borderBottom: "1px solid #EEF2F6" }}>{s.site_id}</td><td style={{ padding: "6px 8px", borderBottom: "1px solid #EEF2F6" }}>{s.il} · {s.ilce}</td>
                    <td style={{ padding: "6px 8px", textAlign: "right", borderBottom: "1px solid #EEF2F6" }}>{s.kesinti}</td><td style={{ padding: "6px 8px", textAlign: "right", borderBottom: "1px solid #EEF2F6" }}>{s2(s.sure)}</td>
                    <td style={{ padding: "6px 8px", borderBottom: "1px solid #EEF2F6" }}>{s.sebep}</td></tr>))}</tbody>
              </table>
              <div style={{ background: "#F0F7FC", borderRadius: 8, padding: "10px 12px", fontSize: 12.5, lineHeight: 1.5, color: "#0C4A6E" }}>
                <b>Öne çıkan:</b> Kesintilerin %{s2(v.yogun_pay)}’i {v.yogun_aralik} saatlerinde başladı. Kesinti sayısı geçen haftaya göre {v.kesinti >= v.kesinti_onceki ? `${v.kesinti - v.kesinti_onceki} arttı` : `${v.kesinti_onceki - v.kesinti} azaldı`}.
                {v.dusuk_gunler.length > 0 && ` ${v.dusuk_gunler.length} günde 2G3G availability referansın altında kaldı.`}
              </div>
              <div style={{ marginTop: "auto", display: "flex", justifyContent: "space-between", borderTop: "1px solid #E2E8F0", paddingTop: 8, fontSize: 12, color: "#556070" }}>
                <span>{v.bolge} · Hafta {v.hafta} · Kaynak: revize + günlük data + AVB + KPI</span><span style={{ fontWeight: 700, color: "#0369A1" }}>Şebeke Nabzı · 1 / 1</span>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
