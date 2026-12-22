// Veri & İndirme: kaynak özet kartları, kapsama haritası ve hazır dosyalar (yalnız okuma/görünüm).
import { useEffect, useState } from "react";
import { Tiles, Tile, Kart, Seg, Btn, Chip, trTarih, gunFarki, RENK } from "./ui";

const authFetch = (url, options = {}) => {
  const token = localStorage.getItem("token");
  return fetch(url, { ...options, headers: { Authorization: `Bearer ${token}`, ...options.headers } });
};
const AY_AD = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];
const ayAdi = (ym) => (ym ? `${AY_AD[Number(ym.slice(5, 7)) - 1]} ${ym.slice(0, 4)}` : "");

export function useVeriKapsama(yenile, aktif = true) {
  const [donem, setDonem] = useState(null);
  const [veri, setVeri] = useState(null);
  useEffect(() => {
    let iptal = false;
    if (!aktif || !localStorage.getItem("token")) return undefined;
    authFetch(`/veri/kapsama${donem ? `?donem=${donem}` : ""}`).then((r) => r.json()).then((d) => { if (!iptal) setVeri(d); }).catch(() => {});
    return () => { iptal = true; };
  }, [donem, yenile, aktif]);
  return { veri, donem, setDonem };
}

export function VeriOzetKartlari({ veri }) {
  const [yilAcik, setYilAcik] = useState(false);
  if (!veri || veri.hata) return null;
  const rev = (veri.revize || []).slice(-1)[0];
  const ref = veri.son_veri;
  const geride = (t) => gunFarki(t, ref);
  const durum = (t) => { const g = geride(t); return g == null ? [null] : g <= 0 ? ["Güncel", "ok"] : [`${g} gün geride`, "warn"]; };
  const [g1, t1] = durum(veri.son_kesinti), [g3, t3] = durum(veri.avb_son), [g4, t4] = durum(veri.kpi_son);
  const sonrasi = rev && veri.son_kesinti && veri.son_kesinti > rev.bit;
  const yillar = Object.keys(veri.yil_adet || {}).sort();
  return (
    <>
    <Tiles style={{ marginBottom: yilAcik ? 10 : 18 }}>
      <Tile etiket="Kesinti verisi · son gün" deger={trTarih(veri.son_kesinti)}
        baglam={rev ? (sonrasi ? `${trTarih(rev.bit).slice(0, 5)}'e kadar revize, sonrası günlük data` : "Tamamı revize kapsamında") : `O gün ${veri.son_gunluk_kayit} kesinti kaydı`}
        chip={g1} chipTur={t1} />
      <Tile etiket="Revize kapsamı" deger={rev ? `${rev.bit.slice(8, 10)}.${rev.bit.slice(5, 7)}` : "—"} birim={rev ? rev.yil : ""}
        baglam={rev ? `Revize dosyasının son tarihi · ${rev.kayit.toLocaleString("tr-TR")} kayıt` : "Revize yüklenmemiş"}
        chip={yilAcik ? "Yılları gizle" : "Yıl detayı"} chipTur="info" onClick={() => setYilAcik(!yilAcik)} aktif={yilAcik} />
      <Tile etiket="AVB raporu" deger={trTarih(veri.avb_son)} baglam={veri.avb_son ? `${AY_AD[Number(veri.avb_son.slice(5, 7)) - 1]} ay içi kümülatif` : ""} chip={g3} chipTur={t3} />
      <Tile etiket="KPI dosyası" deger={trTarih(veri.kpi_son)}
        baglam={veri.kpi_son && veri.son_kesinti ? (gunFarki(veri.kpi_son, veri.son_kesinti) > 0 ? `Kesinti verisi ${gunFarki(veri.kpi_son, veri.son_kesinti)} gün ileride` : "Kesinti verisi ile aynı gün") : ""}
        chip={g4} chipTur={t4} />
    </Tiles>
    {yilAcik && (
      <Kart baslik="Yıl bazlı veri kapsamı" alt="Sistemdeki kesinti kaydı (revize + günlük) ve her yılın revize aralığı">
        <div style={{ overflowX: "auto" }}>
          <table style={{ width: "100%", minWidth: 620, borderCollapse: "collapse", fontSize: 13 }}>
            <thead><tr>
              {["Yıl", "Kesinti kaydı", "Revize aralığı", "Revize kaydı", "Revize dışı kayıt", "Revize yüklendi"].map((h, i) => (
                <th key={h} style={{ textAlign: i === 1 || i === 3 || i === 4 ? "right" : "left", padding: "9px 12px" }}>{h}</th>))}
            </tr></thead>
            <tbody>
              {yillar.map((y) => {
                const r = (veri.revize || []).find((x) => String(x.yil) === y);
                const top = veri.yil_adet[y];
                return (
                  <tr key={y}>
                    <td style={{ padding: "10px 12px", fontWeight: 700 }}>{y}</td>
                    <td style={{ padding: "10px 12px", textAlign: "right", fontWeight: 600 }}>{top.toLocaleString("tr-TR")}</td>
                    <td style={{ padding: "10px 12px" }}>{r ? `${trTarih(r.bas)} – ${trTarih(r.bit)}` : "—"}</td>
                    <td style={{ padding: "10px 12px", textAlign: "right" }}>{r ? r.kayit.toLocaleString("tr-TR") : "—"}</td>
                    <td style={{ padding: "10px 12px", textAlign: "right" }}>{r ? Math.max(0, top - r.kayit).toLocaleString("tr-TR") : "—"}</td>
                    <td style={{ padding: "10px 12px", color: "#556070" }}>{r?.yuklendi ? `${r.yuklendi.slice(8, 10)}.${r.yuklendi.slice(5, 7)}.${r.yuklendi.slice(0, 4)} ${r.yuklendi.slice(11, 16)}` : "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Kart>
    )}
    </>
  );
}

export function KapsamaHaritasi({ veri, donem, setDonem }) {
  if (!veri || veri.hata) return null;
  const aylar = veri.aylar || [];
  const secenek = [...aylar.slice(0, 2).map((a) => [a, AY_AD[Number(a.slice(5, 7)) - 1]]), ["son30", "Son 30 gün"]];
  const aktif = donem || veri.donem;
  const baslik = aktif === "son30" ? "Son 30 gün" : ayAdi(aktif);
  const n = veri.gunler.length;
  return (
    <Kart baslik={`Veri kapsama haritası · ${baslik}`} alt="Her kaynak hangi günleri kapsıyor, tek bakışta"
      sag={<>
        <Seg secenekler={secenek} deger={aktif} onChange={setDonem} />
        {aylar.length > 2 && (
          <select aria-label="Ay seç" value={aylar.includes(aktif) ? aktif : ""} onChange={(e) => e.target.value && setDonem(e.target.value)} style={{ height: 34, padding: "0 8px", fontSize: 13 }}>
            <option value="">Diğer ay…</option>
            {aylar.map((a) => <option key={a} value={a}>{ayAdi(a)}</option>)}
          </select>
        )}
      </>}>
      <div style={{ overflowX: "auto" }}>
        <table className="koru" style={{ width: "100%", minWidth: 760, borderCollapse: "separate", borderSpacing: 3, tableLayout: "fixed" }}>
          <thead>
            <tr>
              <th scope="col" style={{ width: 120, textAlign: "left", fontSize: 11, fontWeight: 600, color: RENK.ikincil, textTransform: "uppercase", letterSpacing: ".04em" }}>Kaynak</th>
              {veri.gunler.map((g, i) => (
                <th key={g} scope="col" style={{ fontSize: 10.5, fontWeight: 500, color: RENK.ikincil, textAlign: "center", padding: 0 }}>
                  {n <= 31 || i % 2 === 0 ? Number(g.slice(8, 10)) : ""}
                </th>
              ))}
              <th scope="col" style={{ width: 92, textAlign: "right", fontSize: 11, fontWeight: 600, color: RENK.ikincil, textTransform: "uppercase", letterSpacing: ".04em" }}>Son gün</th>
            </tr>
          </thead>
          <tbody>
            {veri.satirlar.map((s) => (
              <tr key={s.ad}>
                <th scope="row" style={{ textAlign: "left", fontSize: 13, fontWeight: 600, color: RENK.metin, whiteSpace: "nowrap" }}>{s.ad}</th>
                {s.gunler.map((v, i) => (
                  <td key={i} title={`${s.ad} · ${trTarih(veri.gunler[i])}: ${v ? "var" : "yok"}`}
                    style={{ height: 26, borderRadius: 4, background: v ? s.renk : "#EEF2F6", padding: 0 }} />
                ))}
                <td style={{ textAlign: "right", fontSize: 12.5, color: "#334155", fontVariantNumeric: "tabular-nums" }}>{s.son ? trTarih(s.son).slice(0, 5) : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p style={{ margin: "10px 0 0", fontSize: 12.5, color: RENK.ikincil }}>
        Boş hücre: o gün için kaynakta veri yok. Günlük data satırı, revize kapsamı dışında kalan (sonradan günlük dosyayla gelen) günleri gösterir;
        yeni revize bu günleri kapsayınca revize satırına geçer. Sistemde toplam {veri.toplam_kesinti?.toLocaleString("tr-TR")} kesinti kaydı var ({trTarih(veri.kesinti_bas)} – {trTarih(veri.kesinti_bit)}).
      </p>
    </Kart>
  );
}

const boyutYaz = (b) => (b == null ? "—" : b >= 1048576 ? `${(b / 1048576).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);

// Hazır dosyalar: her satır mevcut indirme fonksiyonunu çağırır (çıktılar değişmez).
export function HazirDosyalar({ veri, revize, satirlar }) {
  const th = { textAlign: "left" };
  const hz = veri?.hazir?.[String(revize.yil)];
  const rv = (veri?.revize || []).find((r) => String(r.yil) === String(revize.yil));
  return (
    <Kart baslik="Hazır dosyalar" alt="Excel çıktıları her yüklemeden sonra kendiliğinden yenilenir" style={{ flex: "1 1 560px" }}>
      <div style={{ overflowX: "auto" }}>
        <table style={{ width: "100%", minWidth: 560, borderCollapse: "collapse", fontSize: 13 }}>
          <thead>
            <tr><th style={{ ...th, width: "40%", padding: "9px 10px" }}>Dosya</th><th style={{ ...th, padding: "9px 10px" }}>Kapsam</th>
              <th style={{ ...th, padding: "9px 10px" }}>Güncellendi</th><th style={{ textAlign: "right", padding: "9px 10px" }}>Boyut</th><th style={{ padding: "9px 10px" }} /></tr>
          </thead>
          <tbody>
            <tr>
              <td style={{ padding: "10px", borderBottom: "1px solid #EEF2F6" }}>
                <div style={{ fontWeight: 600 }}>Revize {revize.yil} · Tüm Kesintiler + Özet</div>
                <div style={{ display: "flex", gap: 6, marginTop: 6, flexWrap: "wrap" }}>
                  <select aria-label="Revize yılı" value={revize.yil} onChange={(e) => revize.setYil(e.target.value)} style={{ height: 30, fontSize: 12.5, padding: "0 6px" }}>
                    {revize.yillar.map((y) => <option key={y} value={y}>{y}</option>)}
                  </select>
                  <input aria-label="Week filtresi" value={revize.week} onChange={(e) => revize.setWeek(e.target.value)} placeholder="Week filtresi: W21,W22"
                    style={{ height: 30, width: 170, fontSize: 12.5, padding: "0 8px" }} />
                </div>
              </td>
              <td style={{ padding: "10px", color: "#334155", borderBottom: "1px solid #EEF2F6" }}>{rv ? `${trTarih(rv.bas).slice(0, 5)} – ${trTarih(veri.kesinti_bit && String(revize.yil) === veri.kesinti_bit.slice(0, 4) ? veri.kesinti_bit : rv.bit)}` : "—"}</td>
              <td style={{ padding: "10px", color: "#334155", borderBottom: "1px solid #EEF2F6" }}>{hz ? `${hz.guncellendi.slice(8, 10)}.${hz.guncellendi.slice(5, 7)} ${hz.guncellendi.slice(11)}` : "—"}</td>
              <td style={{ padding: "10px", textAlign: "right", borderBottom: "1px solid #EEF2F6" }}>{boyutYaz(hz?.boyut)}</td>
              <td style={{ padding: "10px", textAlign: "right", borderBottom: "1px solid #EEF2F6" }}>
                <Btn ana onClick={revize.indir} disabled={revize.indiriliyor}>{revize.indiriliyor ? "Hazırlanıyor…" : "İndir"}</Btn>
              </td>
            </tr>
            {satirlar.map((s) => (
              <tr key={s.ad}>
                <td style={{ padding: "10px", fontWeight: 600, borderBottom: "1px solid #EEF2F6" }}>{s.ad}</td>
                <td style={{ padding: "10px", color: "#334155", borderBottom: "1px solid #EEF2F6" }}>{s.kapsam}</td>
                <td style={{ padding: "10px", color: "#334155", borderBottom: "1px solid #EEF2F6" }}>{s.guncel || "İndirirken üretilir"}</td>
                <td style={{ padding: "10px", textAlign: "right", borderBottom: "1px solid #EEF2F6" }}>—</td>
                <td style={{ padding: "10px", textAlign: "right", borderBottom: "1px solid #EEF2F6" }}>
                  <Btn onClick={s.indir} disabled={s.bekle}>{s.bekle ? "Hazırlanıyor…" : "İndir"}</Btn>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Kart>
  );
}

export { Chip };
