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

export function AvbGunlukIsi({ network, donem }) {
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
    const ar = donemAraligi(donem);
    const satir = ar ? veri.filter((r) => r.tarih >= ar[0] && r.tarih <= ar[1]) : veri.filter((r) => String(r.tarih).startsWith(ay));
    if (!satir.length) return { bos: true };
    const gunler = [...new Set(satir.map((r) => r.tarih))].sort();
    const cl = [...new Set(satir.map((r) => r.cluster))].sort();
    const h = {};
    satir.forEach((r) => { h[`${r.cluster}|${r.tarih}`] = r; });
    return { ay, gunler, cl, h };
  }, [veri, donem]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!m) return null;
  if (m.bos) return <Kart baslik={`Günlük kazanılan puan · ${network === "LTE" ? "LTE" : "2G3G"} · ${donemAdi(donem)}`}><div style={{ fontSize: 13, color: "#94A3B8" }}>Bu dönemde AVB verisi yok.</div></Kart>;
  const genis = m.gunler.length > 31;
  const renk = (r) => {
    if (!r || r.traffic_avb == null) return ["#F8FAFC", "#94A3B8"];
    if (r.hedef_2 != null && r.traffic_avb >= r.hedef_2) return ["#E6F4F1", RENK.ok];
    if (r.hedef_1 != null && r.traffic_avb >= r.hedef_1) return ["#FEF3E2", "#92400E"];
    return ["#FDECEC", RENK.bad];
  };
  const g0 = m.gunler[0], g1 = m.gunler[m.gunler.length - 1];
  return (
    <Kart baslik={`Günlük kazanılan puan · ${network === "LTE" ? "LTE" : "2G3G"} · ${donem ? donemAdi(donem) : AY[Number(m.ay.slice(5, 7)) - 1] + " " + m.ay.slice(0, 4)} (${gT(g0)}–${gT(g1)})`}
      alt={genis ? "Çeyrek görünümü: her hücre bir gün; puan için hücrenin üzerine gelin. Renk günün availability değerinin hedeflere göre konumu" : "Hücrede o gün kazanılan puan; renk günün availability değerinin hedeflere göre konumu"}>
      <div style={{ overflowX: "auto" }}>
        <table className="koru" style={{ width: "100%", minWidth: genis ? m.gunler.length * 22 + 100 : 640, borderCollapse: "separate", borderSpacing: genis ? 2 : 3, tableLayout: "fixed" }}>
          <thead>
            <tr>
              <th scope="col" style={{ width: 90, textAlign: "left", fontSize: 11, fontWeight: 600, color: RENK.ikincil, textTransform: "uppercase" }}>Cluster</th>
              {m.gunler.map((g) => <th key={g} scope="col" style={{ fontSize: genis ? 9.5 : 11, fontWeight: 500, color: RENK.ikincil }}>{genis ? (g.slice(8, 10) === "01" ? AY[Number(g.slice(5, 7)) - 1].slice(0, 3) : Number(g.slice(8, 10)) % 5 === 0 ? Number(g.slice(8, 10)) : "") : Number(g.slice(8, 10))}</th>)}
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
                      style={{ background: genis ? fg : bg, opacity: genis && r ? 0.85 : 1, color: fg, textAlign: "center", fontSize: 12, fontWeight: 600, padding: genis ? "10px 0" : "8px 2px", borderRadius: genis ? 2 : 4 }}>
                      {genis ? "" : r?.gunluk_puan != null ? s2(r.gunluk_puan) : "—"}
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

export function AvbClusterOzet({ network, donem }) {
  const [v, setV] = useState(null);
  const [sira, setSira] = useState(["cluster", 1]);
  useEffect(() => {
    let iptal = false;
    al(`/avb/cluster-ozet?network=${encodeURIComponent(network)}${donemSorgu(donem)}`).then((d) => { if (!iptal) setV(d); }).catch(() => {});
    return () => { iptal = true; };
  }, [network, donem]);
  if (!v || v.hata) return null;
  if (v.bos) return <Kart baslik={`Cluster bazlı özet · ${donemAdi(donem)}`}><div style={{ fontSize: 13, color: "#94A3B8" }}>Bu dönem için AVB raporu yok.</div></Kart>;
  const cey = v.ceyrek != null;
  const [k, y] = sira;
  const satir = [...v.satirlar].sort((a, b) => (a[k] == null ? 1 : b[k] == null ? -1 : (a[k] > b[k] ? 1 : a[k] < b[k] ? -1 : 0) * y));
  const kol = [["cluster", "Cluster", 0], ["katsayi", "Katsayı", 1], ["gun", "Gün", 1], ["h1_gun", "H1 gün", 1], ["h2_gun", "H2 gün", 1], ["puan", "Puan", 1], ["agirlikli", "Ağırlıklı", 1], ["h1_basari", "H1 başarısı", 0]];
  const th = { padding: "9px 12px", fontSize: 11, fontWeight: 600, textTransform: "uppercase", letterSpacing: ".04em", color: RENK.ikincil, background: "#F8FAFC", borderTop: `1px solid ${RENK.cizgi}`, borderBottom: `1px solid ${RENK.cizgi}`, cursor: "pointer", whiteSpace: "nowrap" };
  const td = { padding: "10px 12px", borderBottom: "1px solid #EEF2F6", fontVariantNumeric: "tabular-nums" };
  const ft = { ...td, borderTop: `1px solid ${RENK.cizgi}`, borderBottom: "none", fontWeight: 700 };
  return (
    <Kart baslik={`Cluster bazlı özet · ${network === "LTE" ? "LTE" : "2G3G"} · ${cey ? `${v.yil} Q${v.ceyrek} (${v.ay_sayisi} ay)` : `${gT(v.rapor)}.${v.rapor.slice(0, 4)} raporu`}`}
      alt={cey ? "Çeyrek: her ayın son raporundaki cluster puanları toplanır, katsayı çeyreğin son raporundan; H1/H2 başarısı = hedef tutan gün ÷ gün. Başlığa tıklayınca sıralanır."
        : "Sütun başlığına tıklayınca sıralanır. Ağırlıklı = puan × katsayı; aylık final = ağırlıklı toplam ÷ katsayı toplamı."}>
      <div style={{ overflowX: "auto" }}>
        <table className="koru" style={{ width: "100%", minWidth: 820, borderCollapse: "collapse", fontSize: 13 }}>
          <thead>
            <tr>{kol.map(([a, ad, sag]) => (
              <th key={a} scope="col" onClick={() => setSira([a, k === a ? -y : 1])} aria-sort={k === a ? (y > 0 ? "ascending" : "descending") : "none"}
                style={{ ...th, textAlign: sag ? "right" : "left", width: a === "h1_basari" ? "28%" : undefined }}>{ad}{k === a ? (y > 0 ? " ▲" : " ▼") : ""}</th>
            ))}</tr>
          </thead>
          <tbody>
            {satir.map((r) => {
              const pc = r.h1_basari ?? 0;
              const bc = pc >= 65 ? RENK.ok : pc >= 50 ? RENK.warn : RENK.bad;
              return (
                <tr key={r.cluster}>
                  <td style={{ ...td, fontWeight: 600 }}>{r.cluster}</td>
                  <td style={{ ...td, textAlign: "right" }}>{r.katsayi ?? "—"}</td>
                  <td style={{ ...td, textAlign: "right" }}>{r.gun ?? "—"}</td>
                  <td style={{ ...td, textAlign: "right" }}>{r.h1_gun ?? "—"}</td>
                  <td style={{ ...td, textAlign: "right" }}>{r.h2_gun ?? "—"}</td>
                  <td style={{ ...td, textAlign: "right" }}>{s2(r.puan)}</td>
                  <td style={{ ...td, textAlign: "right", fontWeight: 700 }}>{s2(r.agirlikli)}</td>
                  <td style={td}>
                    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                      <span style={{ flex: 1, height: 8, background: "#EEF2F6", borderRadius: 4, overflow: "hidden" }}>
                        <span style={{ display: "block", height: "100%", width: `${Math.min(100, pc)}%`, background: bc }} />
                      </span>
                      <span style={{ width: 44, textAlign: "right", fontWeight: 600 }}>{r.h1_basari != null ? `%${Math.round(r.h1_basari)}` : "—"}</span>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
          <tfoot>
            <tr>
              <td style={ft}>Bölge</td>
              <td style={{ ...ft, textAlign: "right" }}>{v.toplam_katsayi}</td>
              <td style={ft} colSpan={4} />
              <td style={{ ...ft, textAlign: "right" }}>{s2(v.toplam_agirlikli)}</td>
              <td style={ft}>{cey ? "Çeyrek toplamı" : "Aylık final"} = {s2(v.toplam_agirlikli)} / {v.toplam_katsayi} = {v.toplam_katsayi ? s2(v.toplam_agirlikli / v.toplam_katsayi) : "—"}
                {v.aylik_final != null && <span style={{ fontWeight: 500, color: RENK.ikincil }}> ({cey ? "ayların final toplamı" : "raporda"} {s2(v.aylik_final)})</span>}</td>
            </tr>
          </tfoot>
        </table>
      </div>
    </Kart>
  );
}

// Puan kaybı / günlük puan / cluster özet için ortak dönem seçimi. null = en son rapor ayı.
export function donemSorgu(d) {
  if (!d || !d.yil) return "";
  return d.tip === "ceyrek" ? `&yil=${d.yil}&ceyrek=${d.q}` : `&yil=${d.yil}&ay=${d.ay}`;
}
export function donemAraligi(d) {
  if (!d || !d.yil) return null;
  const p2 = (n) => String(n).padStart(2, "0");
  const a1 = d.tip === "ceyrek" ? d.q * 3 - 2 : d.ay, a2 = d.tip === "ceyrek" ? d.q * 3 : d.ay;
  return [`${d.yil}-${p2(a1)}-01`, `${d.yil}-${p2(a2)}-${new Date(d.yil, a2, 0).getDate()}`];
}
export function donemAdi(d) {
  if (!d || !d.yil) return "son rapor ayı";
  return d.tip === "ceyrek" ? `${d.yil} Q${d.q}` : `${AY[d.ay - 1]} ${d.yil}`;
}
export function AvbDonemSecici({ deger, onChange, yillar }) {
  const bugun = new Date();
  const y0 = Number(yillar?.[0]) || bugun.getFullYear();
  const d = deger || { tip: "son", yil: null };
  const st = { height: 32, padding: "0 8px", borderRadius: 8, border: "1px solid #CBD5E1", fontSize: 12.5 };
  const tipSec = (tip) => {
    if (tip === "son") return onChange(null);
    const ay = d.ay || bugun.getMonth() + 1;
    onChange({ tip, yil: d.yil || y0, ay, q: d.q || Math.ceil(ay / 3) });
  };
  return (
    <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap", background: "#fff", border: `1px solid ${RENK.cizgi}`, borderRadius: 12, padding: "12px 16px", marginBottom: 14 }}>
      <span style={{ fontSize: 13, fontWeight: 600 }}>Dönem</span>
      <span style={{ fontSize: 12.5, color: RENK.ikincil }}>Puan kaybı, günlük puan ve cluster özeti bu döneme göre</span>
      <span style={{ flex: 1 }} />
      <div role="group" style={{ display: "inline-flex", gap: 2, padding: 3, background: "#E8ECF2", borderRadius: 9 }}>
        {[["son", "Son rapor"], ["ay", "Ay"], ["ceyrek", "Çeyrek"]].map(([k, l]) => {
          const ak = (d.tip || "son") === k;
          return <button key={k} type="button" onClick={() => tipSec(k)} style={{ height: 28, padding: "0 12px", border: 0, borderRadius: 7, cursor: "pointer", fontSize: 12.5, fontWeight: 600, background: ak ? "#fff" : "transparent", color: ak ? RENK.metin : RENK.ikincil }}>{l}</button>;
        })}
      </div>
      {d.yil && (
        <select aria-label="Yıl" value={d.yil} onChange={(e) => onChange({ ...d, yil: Number(e.target.value) })} style={st}>
          {(yillar || [d.yil]).map((y) => <option key={y} value={y}>{y}</option>)}
        </select>)}
      {d.tip === "ay" && (
        <select aria-label="Ay" value={d.ay} onChange={(e) => onChange({ ...d, ay: Number(e.target.value) })} style={st}>
          {AY.map((a, i) => <option key={a} value={i + 1}>{a}</option>)}
        </select>)}
      {d.tip === "ceyrek" && (
        <select aria-label="Çeyrek" value={d.q} onChange={(e) => onChange({ ...d, q: Number(e.target.value) })} style={st}>
          {[1, 2, 3, 4].map((q) => <option key={q} value={q}>Q{q}</option>)}
        </select>)}
    </div>
  );
}
