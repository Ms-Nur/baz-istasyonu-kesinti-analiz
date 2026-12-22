// KPI Trafik Availability üst kartları (taslak düzeni; yalnız okuma).
import { useEffect, useState } from "react";
import { Tiles, Tile, Seg, yuzde } from "./ui";
import { BOLGE } from "./config";

export default function KpiOzetKartlar() {
  const [tek, setTek] = useState("2g3g");
  const [v, setV] = useState(null);
  useEffect(() => {
    let iptal = false;
    fetch(`/kpi/ozet-kartlar?bolge=${BOLGE}&teknoloji=${tek}`, { headers: { Authorization: `Bearer ${localStorage.getItem("token")}` } })
      .then((r) => r.json()).then((d) => { if (!iptal) setV(d); }).catch(() => {});
    return () => { iptal = true; };
  }, [tek]);
  const ust = (
    <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 12, flexWrap: "wrap" }}>
      <Seg secenekler={[["2g3g", "2G3G"], ["lte", "LTE"]]} deger={tek} onChange={setTek} kucuk />
      <span style={{ fontSize: 12.5, color: "#556070" }}>Özet kartları · {BOLGE}{v?.son ? ` · veri ${v.son.slice(8, 10)}.${v.son.slice(5, 7)}.${v.son.slice(0, 4)} tarihine kadar` : ""}</span>
    </div>
  );
  if (!v || v.hata || v.bos) return ust;
  const fark = v.referans != null ? v.medyan - v.referans : null;
  const hedefte = fark != null && fark >= -0.0005;
  const a = v.aylik || {};
  const ay = a[v.yil] || {};
  const onceki = Object.keys(a).map(Number).filter((y) => y < v.yil).sort((x, y) => y - x)
    .map((y) => `${y}: ${a[y].tutan ?? "—"} ay`).join(" · ");
  const pp = (x) => `${x > 0 ? "+" : x < 0 ? "−" : "±"}${Math.abs(x).toFixed(3).replace(".", ",")}`;
  return (
    <>
      {ust}
      <Tiles>
        <Tile etiket={`${v.yil} median availability`} deger={yuzde(v.medyan)}
          baglam={v.referans != null ? `Referans ${yuzde(v.referans)}${hedefte ? " ile aynı seviye" : ` · ${pp(fark)} pp`}` : "Referans girilmemiş"}
          chip={v.referans != null ? (hedefte ? "Hedefte" : "Hedef altı") : null} chipTur={hedefte ? "ok" : "warn"} />
        <Tile etiket="Referansı tutan ay" deger={ay.tutan ?? "—"} birim={ay.ay ? `/ ${ay.ay}` : ""}
          baglam={`Aylık medyan ≥ ${v.yil} KPI referansı (${yuzde(v.referans)}). AVB'deki H1/H2 değil.${onceki ? ` Önceki: ${onceki}` : ""}`} />
        <Tile etiket="Son 30 günde düşüş" deger={v.dusus_gun} birim="gün" baglam="Referansın 0,002 pp+ altı"
          chip={`Notlu: ${v.notlu_dusus}`} chipTur="info" />
        <Tile etiket="Yıllık değişim" deger={v.degisim == null ? "—" : pp(v.degisim)} birim="pp"
          baglam={`${v.yil - 1} → ${v.yil}, aynı dönem medyanı`}
          chip={v.degisim == null ? null : v.degisim > 0 ? "İyileşme" : v.degisim < 0 ? "Gerileme" : "Değişim yok"}
          chipTur={v.degisim > 0 ? "ok" : v.degisim < 0 ? "warn" : "mut"} />
      </Tiles>
    </>
  );
}
