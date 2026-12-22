// İstatistik & AVB > AVB puan kaybının kaynağı (şelale grafiği)
// Cluster'ın ay içinde alabileceği en yüksek puandan, her düşük günün kaybını o günün kesintisine bağlar.
import { useState, useEffect, useRef } from "react";
import { donemSorgu } from "./AvbOzet";

const authFetch = (url) => fetch(url, { headers: { Authorization: `Bearer ${localStorage.getItem("token")}` } });
const p2 = (v) => (v == null ? "—" : Number(v).toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
const RENK = { "Enerji": "#0369A1", "HW": "#2563EB", "HW Diğer": "#7C3AED", "Transmisyon": "#0F766E", "Sıcaklık": "#EA580C", "Fiber": "#64748B", "İş emri yok": "#B45309", "Diğer": "#94A3B8" };
const AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];

export default function AvbPuanKaybi({ network = "2G-3G", donem = null }) {
  const [cluster, setCluster] = useState("");
  const [net, setNet] = useState(network);
  const [v, setV] = useState(null);
  const [acik, setAcik] = useState(null);
  const ref = useRef(null);
  useEffect(() => { setNet(network); }, [network]);
  useEffect(() => {
    setV(null);
    authFetch(`/avb/puan-kaybi?network=${encodeURIComponent(net)}${cluster ? `&cluster=${encodeURIComponent(cluster)}` : ""}${donemSorgu(donem)}`)
      .then(r => r.json()).then(setV).catch(e => setV({ hata: String(e) }));
  }, [cluster, net, donem]); // eslint-disable-line react-hooks/exhaustive-deps

  const png = async () => {
    if (!window.html2canvas) {
      await new Promise((ok, h) => { const s = document.createElement("script"); s.src = "https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js"; s.onload = ok; s.onerror = h; document.body.appendChild(s); });
    }
    const c = await window.html2canvas(ref.current, { backgroundColor: "#fff", scale: 2 });
    const a = document.createElement("a"); a.href = c.toDataURL("image/png"); a.download = `AVB_puan_kaybi_${v?.cluster}_${net}.png`; a.click();
  };

  const satirlar = v && !v.hata ? [{ etiket: `Potansiyel (${v.gun} gün × ${p2(v.tam_puan)})`, deger: v.potansiyel, tip: "top" },
    ...v.kayiplar.map(k => ({ ...k, deger: -k.kayip, tip: "kayip" })), { etiket: "Gerçekleşen puan", deger: v.gerceklesen, tip: "son" }] : [];
  const W = 1200, rh = 34, L = 440, R = 80;
  const H = satirlar.length * rh + 40;
  const mx = Math.max(0.01, v?.potansiyel || 1);
  const X = x => L + x / mx * (W - L - R);
  let acc = 0;

  return (
    <section ref={ref} style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 8, padding: 16, marginBottom: 16, display: "flex", flexDirection: "column", gap: 10 }}>
      <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "flex-start" }}>
        <div>
          <div style={{ fontSize: 14, fontWeight: 600, color: "#1E293B" }}>AVB puan kaybının kaynağı · {v?.cluster || cluster} · {net}{v?.ceyrek ? ` · ${v.yil} Q${v.ceyrek}` : v?.ay ? ` · ${AYLAR[v.ay - 1]} ${v.yil}` : ""}</div>
          <div style={{ fontSize: 12, color: "#64748B" }}>Her düşük puanlı gün, cluster kayıp dosyasına göre o gün clusterda en çok {net === "LTE" ? "4G" : "3G"} data kaybettiren sahaya bağlanır; revize/günlük datada kesinti kaydı yoksa “iş emri yansımamış” yazar. Satıra tıklayınca sahalar ve clustera etki oranları açılır.</div>
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <select aria-label="Cluster" value={v?.cluster || cluster} onChange={e => setCluster(e.target.value)} style={{ padding: "4px 10px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 12 }}>
            {(v?.clusterlar || []).map(c => <option key={c} value={c}>{c}</option>)}
          </select>
          {["2G-3G", "LTE"].map(n => (
            <button key={n} type="button" onClick={() => setNet(n)} style={{ padding: "4px 12px", borderRadius: 6, border: "1px solid #E2E8F0", fontSize: 12, cursor: "pointer", background: net === n ? "#185FA5" : "#fff", color: net === n ? "#fff" : "#374151" }}>{n}</button>))}
          <button type="button" onClick={png} style={{ padding: "4px 12px", borderRadius: 6, border: "1px solid #E2E8F0", fontSize: 12, cursor: "pointer", background: "#fff" }}>📷 PNG</button>
        </div>
      </div>
      {!v ? <div style={{ color: "#94A3B8", fontSize: 12 }}>Yükleniyor...</div> : v.hata ? <div style={{ color: "#9B1C1C", fontSize: 12 }}>{v.hata}</div> : (
        <>
          <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Puan kaybı şelale grafiği" style={{ display: "block", fontFamily: "Inter, sans-serif" }}>
            {[0, .25, .5, .75, 1].map(f => <g key={f}><line x1={X(mx * f)} x2={X(mx * f)} y1={6} y2={H - 26} stroke="#EEF2F6" /><text x={X(mx * f)} y={H - 8} textAnchor="middle" fontSize="11" fill="#556070">{p2(mx * f)}</text></g>)}
            {satirlar.map((s, i) => {
              const y = 8 + i * rh;
              let a, b, c;
              if (s.tip === "top") { a = 0; b = s.deger; c = "#0F766E"; acc = s.deger; }
              else if (s.tip === "son") { a = 0; b = s.deger; c = "#0F172A"; }
              else { a = acc + s.deger; b = acc; c = RENK[s.grup] || "#94A3B8"; acc += s.deger; }
              const tik = s.tip === "kayip" && s.sahalar?.length;
              return (
                <g key={i} style={{ cursor: tik ? "pointer" : "default" }} onClick={() => tik && setAcik(acik === i ? null : i)}>
                  <text x={L - 12} y={y + rh / 2 + 1} textAnchor="end" fontSize="12.5" fontWeight={s.tip === "kayip" ? 500 : 700} fill="#334155">{s.etiket}</text>
                  <rect x={X(a)} y={y + 5} width={Math.max(2, X(b) - X(a))} height={rh - 12} rx="3" fill={c} />
                  <text x={X(b) + 8} y={y + rh / 2 + 1} fontSize="12" fontWeight="700" fill={s.tip === "kayip" ? "#B91C1C" : "#0F172A"}>{s.tip === "kayip" ? "−" + p2(-s.deger) : p2(s.deger)}</text>
                </g>);
            })}
          </svg>
          {acik != null && satirlar[acik]?.sahalar?.length > 0 && (
            <div style={{ fontSize: 12.5, background: "#F8FAFC", border: "1px solid #E2E8F0", borderRadius: 8, padding: "8px 12px", display: "flex", flexDirection: "column", gap: 6 }}>
              <div><b>{satirlar[acik].tarih.split("-").reverse().join(".")}</b> · data kaybı olan {satirlar[acik].kayip_saha ?? satirlar[acik].sahalar.length} saha
                {satirlar[acik].yansimayan > 0 && <> · <b style={{ color: "#B45309" }}>{satirlar[acik].yansimayan} sahada iş emri yansımamış</b></>}
                <span style={{ color: "#556070" }}> · clustera etki = sahanın o gün cluster’da kaybedilen {net === "LTE" ? "4G" : "3G"} trafikteki payı (cluster kayıp dosyası)</span></div>
              <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
                {(satirlar[acik].etkiler || satirlar[acik].sahalar.map(x => ({ site_id: x, is_emri: true }))).map(e => (
                  <div key={e.site_id} style={{ display: "grid", gridTemplateColumns: "70px 1fr 64px 190px", gap: 10, alignItems: "center" }}>
                    <b>{e.site_id}</b>
                    <span style={{ height: 8, background: "#E2E8F0", borderRadius: 4, overflow: "hidden" }}><span style={{ display: "block", height: "100%", width: `${Math.min(100, e.etki || 0)}%`, background: e.is_emri === false ? "#B45309" : "#B91C1C" }} /></span>
                    <span style={{ textAlign: "right", fontWeight: 700, color: e.is_emri === false ? "#B45309" : "#B91C1C" }}>{e.etki != null ? `%${String(e.etki).replace(".", ",")}` : "—"}</span>
                    {e.is_emri === false
                      ? <span style={{ justifySelf: "start", fontSize: 11.5, fontWeight: 700, color: "#B45309", background: "#FEF3E2", borderRadius: 999, padding: "2px 8px" }}>İş emri yansımamış</span>
                      : <span style={{ color: "#556070" }}>{e.sebep || ""}{e.sure != null ? ` · ${String(e.sure).replace(".", ",")} sa` : ""}</span>}
                  </div>))}
              </div>
            </div>)}
          <div style={{ display: "flex", flexWrap: "wrap", gap: 12, fontSize: 12, color: "#334155" }}>
            {Object.entries(RENK).map(([k, c]) => <span key={k} style={{ display: "inline-flex", alignItems: "center", gap: 5 }}><span style={{ width: 10, height: 10, borderRadius: 2, background: c }} />{k}</span>)}
          </div>
          {v.ne_olurdu?.gunler?.length > 0 && (
            <div style={{ background: "#F0F7FC", borderRadius: 8, padding: "10px 12px", fontSize: 13, color: "#0C4A6E" }}>
              <b>Ne olurdu?</b> {v.ne_olurdu.gunler.map(t => t.slice(8, 10) + "." + t.slice(5, 7)).join(" ve ")} günlerindeki kayıp olmasaydı {v.cluster} puanı {p2(v.gerceklesen)} yerine <b>{p2(v.ne_olurdu.cluster_puan)}</b>
              {v.ne_olurdu.bolge_final != null && <>, bölge final puanı {p2(v.bolge_final)} yerine <b>{p2(v.ne_olurdu.bolge_final)}</b> (katsayı {v.ne_olurdu.katsayi})</>} olurdu.
            </div>)}
        </>
      )}
    </section>
  );
}
