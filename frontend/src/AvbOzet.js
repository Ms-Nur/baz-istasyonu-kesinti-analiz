// İstatistik & AVB: taslaktaki özet kartları ve günlük kazanılan puan ısı haritası (yalnız okuma).
import { useEffect, useMemo, useState } from "react";
import { Tiles, Tile, Kart, RENK } from "./ui";
import { BOLGE } from "./config";

const al = (url) => fetch(url, { headers: { Authorization: `Bearer ${localStorage.getItem("token")}` } }).then((r) => r.json());
const AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];
const s2 = (v) => (v == null ? "—" : v.toFixed(2).replace(".", ","));
const gT = (t) => (t ? `${t.slice(8, 10)}.${t.slice(5, 7)}` : "");

export function AvbOzetKartlar() {
  const [v, setV] = useState(null);
  useEffect(() => { al("/avb/ozet-kartlar").then(setV).catch(() => {}); }, []);
  if (!v || v.hata || v.bos) return null;
  const kars = (k) => {
    const o = v[`${k}_onceki`], a = v[`${k}_ay_son`];
    if (o?.puan != null) return [`Geçen ay ${gT(v.onceki_rapor)}: ${s2(o.puan)}`, "mut"];
    if (a?.puan != null) return [`${AY[Number(v.onceki_ay_son.slice(5, 7)) - 1]} sonu ${s2(a.puan)}`, "mut"];
    return [null];
  };
  const fark = (k, h) => {
    const n = v.g23?.[h], o = (v.g23_onceki || v.g23_ay_son)?.[h];
    if (n == null || o == null) return [null];
    const d = Math.round(n - o);
    return [`${d > 0 ? "+" : d < 0 ? "−" : "±"}${Math.abs(d)} puan`, d >= 0 ? "ok" : "warn"];
  };
  const [c1, t1] = kars("g23"), [c2, t2] = kars("lte"), [c3, t3] = fark("g23", "h1"), [c4, t4] = fark("g23", "h2");
  const rap = `${gT(v.rapor)}.${v.rapor.slice(0, 4)} raporu${v.gun_sayisi ? `, ${v.gun_sayisi} gün` : ""}`;
  return (
    <Tiles>
      <Tile etiket="Aylık final puan · 2G3G" deger={s2(v.g23?.puan)} baglam={rap} chip={c1} chipTur={t1} />
      <Tile etiket="Aylık final puan · LTE" deger={s2(v.lte?.puan)} baglam={rap} chip={c2} chipTur={t2} />
      <Tile etiket="Hedef 1 başarısı · 2G3G" deger={v.g23?.h1 != null ? `%${Math.round(v.g23.h1)}` : "—"}
        baglam={`Cluster × gün içinde H1 tutan pay · LTE %${v.lte?.h1 != null ? Math.round(v.lte.h1) : "—"}`} chip={c3} chipTur={t3} />
      <Tile etiket="Hedef 2 başarısı · 2G3G" deger={v.g23?.h2 != null ? `%${Math.round(v.g23.h2)}` : "—"}
        baglam={`H2 tutan pay · LTE %${v.lte?.h2 != null ? Math.round(v.lte.h2) : "—"}`} chip={c4} chipTur={t4} />
    </Tiles>
  );
}

export function AvbGunlukIsi({ network }) {
  const [veri, setVeri] = useState(null);
  useEffect(() => {
    let iptal = false;
    al(`/avb/gunluk-puan?network=${encodeURIComponent(network)}&bolge=${encodeURIComponent(BOLGE)}`).then((d) => { if (!iptal) setVeri(Array.isArray(d) ? d : []); }).catch(() => {});
    return () => { iptal = true; };
  }, [network]);
  const m = useMemo(() => {
    if (!veri || !veri.length) return null;
    const son = veri.reduce((a, r) => (r.tarih > a ? r.tarih : a), "");
    const ay = son.slice(0, 7);
    const satir = veri.filter((r) => String(r.tarih).startsWith(ay));
    const gunler = [...new Set(satir.map((r) => r.tarih))].sort();
    const cl = [...new Set(satir.map((r) => r.cluster))].sort();
    const h = {};
    satir.forEach((r) => { h[`${r.cluster}|${r.tarih}`] = r; });
    return { ay, gunler, cl, h };
  }, [veri]);
  if (!m) return null;
  const renk = (r) => {
    if (!r || r.traffic_avb == null) return ["#F8FAFC", "#94A3B8"];
    if (r.hedef_2 != null && r.traffic_avb >= r.hedef_2) return ["#E6F4F1", RENK.ok];
    if (r.hedef_1 != null && r.traffic_avb >= r.hedef_1) return ["#FEF3E2", "#92400E"];
    return ["#FDECEC", RENK.bad];
  };
  const ayAd = AY[Number(m.ay.slice(5, 7)) - 1];
  return (
    <Kart baslik={`Günlük kazanılan puan · ${network === "LTE" ? "LTE" : "2G3G"} · ${ayAd} ${Number(m.gunler[0].slice(8, 10))}–${Number(m.gunler[m.gunler.length - 1].slice(8, 10))}`}
      alt="Hücrede o gün kazanılan puan; renk günün availability değerinin hedeflere göre konumu">
      <div style={{ overflowX: "auto" }}>
        <table className="koru" style={{ width: "100%", minWidth: 640, borderCollapse: "separate", borderSpacing: 3, tableLayout: "fixed" }}>
          <thead>
            <tr>
              <th scope="col" style={{ width: 90, textAlign: "left", fontSize: 11, fontWeight: 600, color: RENK.ikincil, textTransform: "uppercase" }}>Cluster</th>
              {m.gunler.map((g) => <th key={g} scope="col" style={{ fontSize: 11, fontWeight: 500, color: RENK.ikincil }}>{Number(g.slice(8, 10))}</th>)}
            </tr>
          </thead>
          <tbody>
            {m.cl.map((c) => (
              <tr key={c}>
                <th scope="row" style={{ textAlign: "left", fontSize: 13, fontWeight: 600, color: RENK.metin, whiteSpace: "nowrap" }}>{c}</th>
                {m.gunler.map((g) => {
                  const r = m.h[`${c}|${g}`];
                  const [bg, fg] = renk(r);
                  return (
                    <td key={g} title={r ? `${c} · ${gT(g)} · AVB %${r.traffic_avb} · H1 ${r.hedef_1} · H2 ${r.hedef_2}` : ""}
                      style={{ background: bg, color: fg, textAlign: "center", fontSize: 12, fontWeight: 600, padding: "8px 2px", borderRadius: 4 }}>
                      {r?.gunluk_puan != null ? s2(r.gunluk_puan) : "—"}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div style={{ display: "flex", gap: 16, flexWrap: "wrap", fontSize: 12.5, color: RENK.ikincil, marginTop: 10 }}>
        <span><span style={{ color: RENK.ok }}>■</span> H2 tuttu</span>
        <span><span style={{ color: "#B45309" }}>■</span> sadece H1</span>
        <span><span style={{ color: RENK.bad }}>■</span> hedef altı</span>
      </div>
    </Kart>
  );
}
