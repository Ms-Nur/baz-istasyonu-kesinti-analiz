// Akü Takip · ML risk tahmini (Random Forest; /analitik/aku-ml). Yalnız okuma, hesaplama backend'de.
import { useEffect, useMemo, useState } from "react";
import { Tiles, Tile, Kart, Seg, Chip, RENK } from "./ui";

let _onbellek = null; // sekme değişiminde yeniden istememek için
export function useAkuMl() {
  const [v, setV] = useState(_onbellek);
  useEffect(() => {
    if (_onbellek) return undefined;
    let iptal = false;
    fetch("/analitik/aku-ml", { headers: { Authorization: `Bearer ${localStorage.getItem("token")}` } })
      .then((r) => r.json()).then((d) => { if (!d.hata) _onbellek = d; if (!iptal) setV(d); })
      .catch(() => { if (!iptal) setV({ hata: "Sunucuya bağlanılamadı" }); });
    return () => { iptal = true; };
  }, []);
  const harita = useMemo(() => Object.fromEntries((v?.tum_risk || []).map((r) => [r.site_id, r.olasilik])), [v]);
  const nedenler = useMemo(() => Object.fromEntries((v?.tum_risk || []).map((r) => [r.site_id, r.nedenler || []])), [v]);
  return { veri: v, harita, nedenler };
}

export const YUKSEK = 0.7;
export const riskYaz = (p) => (p == null ? "—" : `%${Math.round(p * 100)}`);
export const riskRenk = (p) => (p == null ? "#94A3B8" : p >= YUKSEK ? RENK.bad : p >= 0.4 ? RENK.warn : RENK.ok);

export default function AkuMlRisk({ ml }) {
  const { veri } = ml;
  const [filtre, setFiltre] = useState("yuksek");
  const [ara, setAra] = useState("");
  if (!veri) return <Kart><div style={{ color: RENK.ikincil, fontSize: 13 }}>Model hesaplanıyor… (ilk açılışta 15–20 sn sürebilir, sonra önbellekten gelir)</div></Kart>;
  if (veri.hata) return <Kart><div style={{ color: RENK.bad, fontSize: 13 }}>ML tahmini alınamadı: {veri.hata}</div></Kart>;
  const tum = veri.tum_risk || [];
  const rf = veri.yontemler?.["Random Forest"] || {};
  const kural = Object.entries(veri.yontemler || {}).find(([k]) => k.startsWith("Kural"))?.[1] || {};
  const yuksek = tum.filter((r) => r.olasilik >= YUKSEK);
  const gizli = yuksek.filter((r) => !r.kural_kritik);
  const terimler = ara.split(";").map((t) => t.trim().toLowerCase()).filter(Boolean);
  const liste = tum
    .filter((r) => filtre === "tumu" || (filtre === "yuksek" ? r.olasilik >= YUKSEK : r.olasilik >= YUKSEK && !r.kural_kritik))
    .filter((r) => !terimler.length || terimler.some((t) => r.site_id.toLowerCase().includes(t) || String(r.cluster || "").toLowerCase().includes(t)));
  const yz = (x) => (x == null ? "—" : `%${Math.round(x * 100)}`);
  const th = { padding: "9px 12px", fontSize: 11, fontWeight: 600, textTransform: "uppercase", letterSpacing: ".04em", color: RENK.ikincil, background: "#F8FAFC", borderTop: `1px solid ${RENK.cizgi}`, borderBottom: `1px solid ${RENK.cizgi}`, whiteSpace: "nowrap", textAlign: "left" };
  const td = { padding: "10px 12px", borderBottom: "1px solid #EEF2F6", fontVariantNumeric: "tabular-nums" };
  return (
    <>
      <Tiles>
        <Tile etiket="ML yüksek risk" deger={yuksek.length} baglam={`Sonraki kesintide < ${veri.tanim?.kritik_dk ?? 60} dk olasılığı ≥ %70`} chip="RF modeli" chipTur="info" />
        <Tile etiket="Kuralın kaçırdığı" deger={gizli.length} baglam="ML yüksek risk, kurala göre kritik değil" chip={gizli.length ? "Erken uyarı" : null} chipTur="warn" />
        <Tile etiket="Model isabeti" deger={yz(rf.precision)} baglam={`Yüksek dediklerinin gerçekleşen payı · kural ${yz(kural.precision)}`} />
        <Tile etiket="Yakalama oranı" deger={yz(rf.recall)} baglam={`Gerçek kritik kesintilerin yakalanan payı · kural ${yz(kural.recall)}`} chip={rf.roc_auc != null ? `AUC ${String(rf.roc_auc).replace(".", ",")}` : null} chipTur="mut" />
      </Tiles>
      <Kart baslik="ML risk tahmini · saha listesi"
        alt={(() => {
          const t = veri.tanim || {}, [bas = "", son = ""] = t.veri_araligi || [];
          const egBit = t.test_baslangic ? new Date(new Date(t.test_baslangic).getTime() - 864e5).toISOString().slice(0, 10) : "";
          return `Bugün enerji kesilse backup'ın ${t.kritik_dk ?? 60} dk altında kalma olasılığı. Başarı ölçümü (ML test modeli): ${bas} – ${egBit} verisiyle eğitilip ${t.test_baslangic ?? ""} – ${son} döneminde test edildi. Saha risk yüzdeleri (ML canlı tahmin modeli): tüm veriyle (${bas} – ${son}) yeniden eğitilen modelle hesaplandı.`;
        })()}
        sag={<>
          <input type="search" aria-label="Saha ara" placeholder="Saha kodu veya cluster (;)" value={ara} onChange={(e) => setAra(e.target.value)} style={{ height: 34, width: 220, padding: "0 10px", fontSize: 13 }} />
          <Seg secenekler={[["yuksek", `Yüksek (${yuksek.length})`], ["gizli", `Kuralın kaçırdığı (${gizli.length})`], ["tumu", `Tümü (${tum.length})`]]} deger={filtre} onChange={setFiltre} kucuk />
        </>}>
        <div style={{ overflowX: "auto", maxHeight: 620, overflowY: "auto" }}>
          <table className="koru" style={{ width: "100%", minWidth: 1100, borderCollapse: "collapse", fontSize: 13 }}>
            <thead style={{ position: "sticky", top: 0 }}>
              <tr>
                <th style={th}>Saha</th><th style={th}>İl · cluster</th><th style={th}>Akü</th>
                <th style={{ ...th, width: "26%" }}>ML risk</th>
                <th style={{ ...th, textAlign: "right" }}>Son 3 ort. (dk)</th><th style={{ ...th, textAlign: "right" }}>Son backup (dk)</th>
                <th style={th}>Eğilim</th><th style={th}>Kural</th><th style={{ ...th, width: "24%" }}>Başlıca etkenler</th>
              </tr>
            </thead>
            <tbody>
              {liste.map((r) => (
                <tr key={r.site_id}>
                  <td style={{ ...td, fontWeight: 700 }}>{r.site_id}</td>
                  <td style={{ ...td, color: "#334155" }}>{r.il}<div style={{ fontSize: 11.5, color: RENK.ikincil }}>{r.cluster}</div></td>
                  <td style={{ ...td, color: "#334155" }}>{r.aku_bilgisi || "—"}</td>
                  <td style={td}>
                    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                      <span style={{ flex: 1, height: 8, background: "#EEF2F6", borderRadius: 4, overflow: "hidden" }}>
                        <span style={{ display: "block", height: "100%", width: `${Math.round(r.olasilik * 100)}%`, background: riskRenk(r.olasilik) }} />
                      </span>
                      <span style={{ width: 42, textAlign: "right", fontWeight: 700, color: riskRenk(r.olasilik) }}>{riskYaz(r.olasilik)}</span>
                    </div>
                  </td>
                  <td style={{ ...td, textAlign: "right", fontWeight: 600 }}>{r.son3_ort_backup ?? "—"}</td>
                  <td style={{ ...td, textAlign: "right" }}>{r.son_backup ?? "—"}</td>
                  <td style={{ ...td, color: r.backup_egim <= -0.1 ? RENK.bad : r.backup_egim >= 0.1 ? RENK.ok : "#475569", fontWeight: 600 }}
                    title={`Son 5 kesintide backup eğimi: ayda ${(r.backup_egim * 30).toFixed(0)} dk`}>{r.backup_egim <= -0.1 ? "↓ düşüyor" : r.backup_egim >= 0.1 ? "↑ artıyor" : "→ stabil"}</td>
                  <td style={td}>{r.kural_kritik ? <Chip tur="bad">Kritik</Chip> : <Chip tur="mut">Normal</Chip>}</td>
                  <td style={{ ...td, fontSize: 12, lineHeight: 1.45 }}>{(r.nedenler || []).map((n, i) => (
                    <div key={i} style={{ color: n.startsWith("+") ? RENK.bad : RENK.ok }}>{n}</div>))}</td>
                </tr>
              ))}
              {!liste.length && <tr><td colSpan={9} style={{ ...td, textAlign: "center", color: "#94A3B8", padding: 28 }}>Bu filtrede saha yok</td></tr>}
            </tbody>
          </table>
        </div>
        <p style={{ margin: "10px 0 0", fontSize: 12.5, color: RENK.ikincil, lineHeight: 1.5 }}>
          Kural: son 3 enerji kesintisinin ortalaması ≤ 60 dk ise kritik. ML (Random Forest) son 3 ortalama, son backup, son 5 kesintideki en düşük backup,
          geçmişte kısa backup oranı, akü bilgisi ve eğilim gibi özellikleri birlikte kullanır. Eğilim: backup süresinin zaman içindeki eğimi.
        </p>
      </Kart>
    </>
  );
}
