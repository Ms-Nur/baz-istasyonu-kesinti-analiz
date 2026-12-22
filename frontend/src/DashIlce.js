// Analiz Dashboard › İlçe Analizi: taslaktaki İl karşılaştırma + İlçe karşılaştırma (yalnız görünüm).
// Satıra tıklayınca mevcut ilçe detayı (ilceDetayGetir) açılır; hesaplamalar değişmez.
import { useEffect, useState } from "react";
import { Kart, Seg, Chip, RENK } from "./ui";

const al = (u) => fetch(u, { headers: { Authorization: `Bearer ${localStorage.getItem("token")}` } }).then((r) => r.json());
const sayi = (v, d = 0) => (v == null ? "—" : Number(v).toLocaleString("tr-TR", { minimumFractionDigits: d, maximumFractionDigits: d }));
const REASON_TUR = (r) => {
  const s = String(r || "").toUpperCase();
  if (s.includes("ENERJ")) return "info";
  if (s.includes("SICAK")) return "warn";
  if (s.includes("TRANS") || s.includes("FİBER") || s.includes("FIBER")) return "ok";
  return "mut";
};
const tarihK = (t) => (t ? `${t.slice(8, 10)}.${t.slice(5, 7)}` : "");

export function IlKarsilastirma({ yil, seciliIl, onIlSec }) {
  const [v, setV] = useState(null);
  useEffect(() => { setV(null); al(`/dashboard/il-karsilastirma?yil=${yil}`).then(setV).catch(() => setV({ iller: [] })); }, [yil]);
  const iller = v?.iller || [];
  const max = Math.max(1, ...iller.map((r) => Math.max(r.bu, r.onceki)));
  return (
    <Kart baslik="İl karşılaştırma" style={{ flex: "1 1 340px", marginBottom: 0 }}
      alt={v?.son ? `${yil} (01.01–${tarihK(v.son)}) ile ${yil - 1} aynı dönem · il seçince ilçe tablosu filtrelenir` : "Yükleniyor…"}
      sag={seciliIl && seciliIl !== "TUMU" ? <button type="button" onClick={() => onIlSec("TUMU")} style={{ height: 28, padding: "0 10px", borderRadius: 8, border: "1px solid #CBD5E1", background: "#fff", cursor: "pointer", fontSize: 12, fontWeight: 600 }}>Tümü</button> : null}>
      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
        {iller.map((r) => {
          const ak = seciliIl === r.il;
          const d = r.degisim;
          return (
            <button key={r.il} type="button" onClick={() => onIlSec(ak ? "TUMU" : r.il)} aria-pressed={ak}
              style={{ display: "grid", gridTemplateColumns: "58px 1fr 74px", gap: 10, alignItems: "center", padding: "8px 8px", borderRadius: 8, cursor: "pointer",
                border: `1px solid ${ak ? RENK.vurgu : "transparent"}`, background: ak ? "#F0F7FC" : "transparent", textAlign: "left", fontFamily: "inherit" }}>
              <span style={{ fontWeight: 700, fontSize: 13 }}>{r.il}</span>
              <span style={{ display: "flex", flexDirection: "column", gap: 3 }}>
                <span title={`${yil}: ${r.bu}`} style={{ height: 10, width: `${(r.bu / max) * 100}%`, background: "#EA580C", borderRadius: 3 }} />
                <span title={`${yil - 1} aynı dönem: ${r.onceki}`} style={{ height: 10, width: `${(r.onceki / max) * 100}%`, background: "#2563EB", borderRadius: 3 }} />
              </span>
              <span style={{ textAlign: "right", fontVariantNumeric: "tabular-nums", fontSize: 13 }}>
                <b>{sayi(r.bu)}</b><br />
                <span style={{ fontSize: 12, fontWeight: 600, color: d == null ? "#94A3B8" : d > 0 ? RENK.warn : RENK.ok }}>
                  {d == null ? "—" : `${d > 0 ? "+" : d < 0 ? "−" : "±"}%${sayi(Math.abs(d), 0)}`}
                </span>
              </span>
            </button>
          );
        })}
        {!iller.length && v && <div style={{ fontSize: 13, color: "#94A3B8" }}>Veri yok</div>}
      </div>
      <div style={{ display: "flex", gap: 14, fontSize: 12, color: RENK.ikincil, marginTop: 10 }}>
        <span><span style={{ color: "#EA580C" }}>■</span> {yil}</span>
        <span><span style={{ color: "#2563EB" }}>■</span> {yil - 1} aynı dönem</span>
      </div>
    </Kart>
  );
}

export function IlceKarsilastirma({ yil, ilceler, seciliIl, seciliIlce, onIlceSec }) {
  const [sira, setSira] = useState("kesinti_sayisi");
  const liste = (ilceler || []).filter((r) => !seciliIl || seciliIl === "TUMU" || r.il === seciliIl)
    .slice().sort((a, b) => (b[sira] || 0) - (a[sira] || 0));
  const max = Math.max(1, ...liste.map((r) => r[sira] || 0));
  const th = { padding: "9px 12px", fontSize: 11, fontWeight: 600, textTransform: "uppercase", letterSpacing: ".04em", color: RENK.ikincil, background: "#F8FAFC", borderTop: `1px solid ${RENK.cizgi}`, borderBottom: `1px solid ${RENK.cizgi}`, whiteSpace: "nowrap", textAlign: "left", position: "sticky", top: 0, zIndex: 1 };
  const n = { textAlign: "right" };
  const bar = (k) => sira === k;
  return (
    <Kart baslik="İlçe karşılaştırma" style={{ flex: "2 1 640px", marginBottom: 0 }}
      alt={`${yil} · ${seciliIl && seciliIl !== "TUMU" ? seciliIl + " · " : ""}${liste.length} ilçe · satıra tıklayınca ilçe detayı açılır`}
      sag={<Seg secenekler={[["kesinti_sayisi", "Kesinti"], ["toplam_sure", "Süre"], ["tekil_saha", "Tekil saha"]]} deger={sira} onChange={setSira} kucuk />}>
      <div style={{ overflow: "auto", maxHeight: 460 }}>
        <table className="koru" style={{ width: "100%", minWidth: 720, borderCollapse: "collapse", fontSize: 13 }}>
          <thead><tr>
            <th style={{ ...th, width: "17%" }}>İlçe</th><th style={{ ...th, width: "8%" }}>İl</th><th style={{ ...th, width: "12%" }}>Cluster</th>
            <th style={{ ...th, ...n, width: "11%" }}>Kesinti</th><th style={{ ...th, ...n, width: "10%" }}>Tekil saha</th>
            <th style={{ ...th, ...n, width: "12%" }}>Top. süre (sa)</th><th style={{ ...th, ...n, width: "9%" }}>Ort. süre</th><th style={{ ...th, width: "21%" }}>En çok reason</th>
          </tr></thead>
          <tbody>
            {liste.map((r) => {
              const ak = seciliIlce === r.ilce;
              const td = { padding: "9px 12px", borderBottom: "1px solid #EEF2F6", fontVariantNumeric: "tabular-nums", background: ak ? "#F0F7FC" : undefined };
              const cubuk = (k) => bar(k) && <span style={{ display: "block", height: 4, marginTop: 4, marginLeft: "auto", width: `${((r[k] || 0) / max) * 100}%`, background: RENK.vurgu, borderRadius: 2 }} />;
              return (
                <tr key={`${r.ilce}-${r.il}`} onClick={() => onIlceSec(r)} style={{ cursor: "pointer" }} tabIndex={0}
                  onKeyDown={(e) => { if (e.key === "Enter") onIlceSec(r); }} aria-selected={ak}>
                  <td style={{ ...td, fontWeight: 600, color: ak ? RENK.vurgu : RENK.metin }}>{r.ilce}</td>
                  <td style={td}>{r.il}</td>
                  <td style={{ ...td, color: "#334155" }}>{r.cluster}</td>
                  <td style={{ ...td, ...n, fontWeight: 700 }}>{sayi(r.kesinti_sayisi)}{cubuk("kesinti_sayisi")}</td>
                  <td style={{ ...td, ...n }}>{sayi(r.tekil_saha)}{cubuk("tekil_saha")}</td>
                  <td style={{ ...td, ...n }}>{sayi(r.toplam_sure, 1)}{cubuk("toplam_sure")}</td>
                  <td style={{ ...td, ...n }}>{sayi(r.ort_sure, 2)}</td>
                  <td style={td}><Chip tur={REASON_TUR(r.en_cok_reason)}>{r.en_cok_reason}</Chip></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Kart>
  );
}
