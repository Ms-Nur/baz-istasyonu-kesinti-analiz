import { useState, useEffect, useCallback } from "react";

// Akademik analiz sekmesi: ML akü tahmini, KPI anomali, AHP/TOPSIS, deney sonuçları
const API = "";
const authFetch = (url) => fetch(url, { headers: { Authorization: `Bearer ${localStorage.getItem("token")}` } });

const KUTU = { background: "#fff", border: "1px solid #E2E8F0", borderRadius: 8, padding: 16, marginBottom: 16 };
const BASLIK = { fontSize: 14, fontWeight: 600, color: "#1E293B", marginBottom: 6 };
const ACIKLAMA = { fontSize: 12, color: "#64748B", marginBottom: 12, lineHeight: 1.5 };
const TH = { padding: "6px 8px", background: "#F8FAFC", borderBottom: "1px solid #E2E8F0", textAlign: "left", fontSize: 11, color: "#475569", whiteSpace: "nowrap" };
const TD = { padding: "6px 8px", borderBottom: "1px solid #F1F5F9", fontSize: 12 };
const RENK = { kural: "#94A3B8", lr: "#378ADD", rf: "#1D9E75", stl: "#185FA5", if: "#EF9F27", kirmizi: "#E24B4A" };

const sayi = (v, d = 3) => (v === null || v === undefined || Number.isNaN(v) ? "-" : Number(v).toLocaleString("tr-TR", { maximumFractionDigits: d }));

function Yukleniyor({ metin = "Hesaplanıyor..." }) {
  return <div style={{ color: "#64748B", fontSize: 13, padding: 20 }}>⏳ {metin}</div>;
}
function Hata({ veri }) {
  return <div style={{ color: "#9B1C1C", background: "#FCEBEB", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>⚠️ {veri?.hata || "Veri alınamadı"}</div>;
}

// Basit SVG çizgi grafik: seriler [{ad, renk, noktalar:[{x, y}]}], isaretler [{x, y}]
function CizgiGrafik({ seriler, isaretler = [], yukseklik = 220, xEtiket, yEtiket, xBicim = (v) => v, yBicim = (v) => v, xTikler }) {
  const W = 760, H = yukseklik, P = { l: 56, r: 16, t: 12, b: 34 };
  const tum = seriler.flatMap((s) => s.noktalar);
  if (!tum.length) return null;
  const xs = tum.map((n) => n.x), ys = tum.map((n) => n.y).concat(isaretler.map((n) => n.y));
  const xmin = Math.min(...xs), xmax = Math.max(...xs);
  let ymin = Math.min(...ys), ymax = Math.max(...ys);
  if (ymin === ymax) { ymin -= 1; ymax += 1; }
  const pad = (ymax - ymin) * 0.08; ymin -= pad; ymax += pad;
  const sx = (x) => P.l + ((x - xmin) / (xmax - xmin || 1)) * (W - P.l - P.r);
  const sy = (y) => H - P.b - ((y - ymin) / (ymax - ymin)) * (H - P.t - P.b);
  const yTik = [0, 0.25, 0.5, 0.75, 1].map((k) => ymin + k * (ymax - ymin));
  const xTik = xTikler || [0, 0.25, 0.5, 0.75, 1].map((k) => xmin + k * (xmax - xmin));
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", maxWidth: W }}>
      {yTik.map((v, i) => (
        <g key={i}>
          <line x1={P.l} x2={W - P.r} y1={sy(v)} y2={sy(v)} stroke="#F1F5F9" />
          <text x={P.l - 6} y={sy(v) + 4} fontSize="10" textAnchor="end" fill="#94A3B8">{yBicim(v)}</text>
        </g>
      ))}
      {xTik.map((v, i) => (
        <text key={i} x={sx(v)} y={H - P.b + 16} fontSize="10" textAnchor="middle" fill="#94A3B8">{xBicim(v)}</text>
      ))}
      {seriler.map((s) => (
        <g key={s.ad}>
          {!s.cizgisiz && <polyline fill="none" stroke={s.renk} strokeWidth={s.kalin || 1.5}
            points={s.noktalar.map((n) => `${sx(n.x)},${sy(n.y)}`).join(" ")} />}
          {s.nokta && s.noktalar.map((n, i) => <circle key={i} cx={sx(n.x)} cy={sy(n.y)} r="3.5" fill={s.renk} />)}
        </g>
      ))}
      {isaretler.map((n, i) => <circle key={i} cx={sx(n.x)} cy={sy(n.y)} r="4" fill="none" stroke={RENK.kirmizi} strokeWidth="2" />)}
      {xEtiket && <text x={(W + P.l) / 2} y={H - 4} fontSize="10" textAnchor="middle" fill="#64748B">{xEtiket}</text>}
      {yEtiket && <text x={12} y={H / 2} fontSize="10" textAnchor="middle" fill="#64748B" transform={`rotate(-90 12 ${H / 2})`}>{yEtiket}</text>}
    </svg>
  );
}

function Lejant({ ogeler }) {
  return (
    <div style={{ display: "flex", gap: 14, flexWrap: "wrap", fontSize: 11, color: "#475569", marginBottom: 6 }}>
      {ogeler.map(([ad, renk, daire]) => (
        <span key={ad} style={{ display: "flex", alignItems: "center", gap: 5 }}>
          <span style={{ width: daire ? 9 : 14, height: daire ? 9 : 3, borderRadius: daire ? 99 : 2,
            background: daire ? "transparent" : renk, border: daire ? `2px solid ${renk}` : "none" }} />{ad}
        </span>
      ))}
    </div>
  );
}

function MetrikTablosu({ yontemler, kolonlar }) {
  const enIyiF1 = Math.max(...Object.values(yontemler).map((m) => m.f1 || 0));
  return (
    <table style={{ width: "100%", borderCollapse: "collapse" }}>
      <thead><tr><th style={TH}>Yöntem</th>{kolonlar.map(([k, ad]) => <th key={k} style={{ ...TH, textAlign: "right" }}>{ad}</th>)}</tr></thead>
      <tbody>
        {Object.entries(yontemler).map(([ad, m]) => (
          <tr key={ad} style={{ background: m.f1 === enIyiF1 ? "#F0FDF4" : "transparent" }}>
            <td style={{ ...TD, fontWeight: 500 }}>{ad}</td>
            {kolonlar.map(([k]) => <td key={k} style={{ ...TD, textAlign: "right", fontWeight: k === "f1" ? 600 : 400 }}>{sayi(m[k])}</td>)}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

// ---------------------------------------------------------------- 1) Akü ML
function AkuML() {
  const [veri, setVeri] = useState(null);
  useEffect(() => { authFetch(`${API}/analitik/aku-ml`).then((r) => r.json()).then(setVeri).catch(() => setVeri({ hata: "Sunucuya bağlanılamadı" })); }, []);
  if (!veri) return <Yukleniyor metin="Model eğitiliyor (ilk açılışta 5-20 sn sürebilir)..." />;
  if (veri.hata) return <Hata veri={veri} />;
  const t = veri.tanim;
  const onem = (veri.ozellik_onemi || []).slice(0, 10);
  const maxOnem = Math.max(...onem.map((o) => o.onem), 0.0001);
  return (
    <>
      <div style={KUTU}>
        <div style={BASLIK}>Kural tabanlı yöntem ile makine öğrenmesi karşılaştırması</div>
        <div style={ACIKLAMA}>
          Soru: Bir sahada <b>bir sonraki enerji kesintisinde</b> backup süresi <b>≤ {t.kritik_dk} dk</b> olacak mı (akü yetecek mi)?
          Backup'ı bilinen her enerji kesintisi bir örnektir; özellikler yalnız o kesintiden önceki kayıtlardan hesaplanır.
          Eğitim: {t.veri_araligi[0]} – {t.test_baslangic} ({veri.egitim_ornek} kesinti, {veri.egitim_pozitif} kritik) ·
          Test: {t.test_baslangic} sonrası ({veri.test_ornek} kesinti, {veri.test_pozitif} kritik, oran %{sayi((veri.test_pozitif_orani || 0) * 100, 1)}).
          ML karar eşiği eğitim döneminin son %25'inde F1'i en yüksek yapan değerdir (test verisine bakılmaz).
        </div>
        <MetrikTablosu yontemler={veri.yontemler} kolonlar={[["precision", "Precision"], ["recall", "Recall"], ["f1", "F1"], ["roc_auc", "ROC-AUC"], ["pr_auc", "PR-AUC"], ["tp", "TP"], ["fp", "FP"], ["fn", "FN"], ["esik", "Eşik"]]} />
      </div>
      <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
        <div style={{ ...KUTU, flex: "1 1 340px" }}>
          <div style={BASLIK}>Random Forest – özellik önemi (ilk 10)</div>
          {onem.map((o) => (
            <div key={o.ozellik} style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 5 }}>
              <div style={{ width: 210, fontSize: 11, color: "#374151" }}>{o.aciklama}</div>
              <div style={{ flex: 1, height: 10, background: "#F1F5F9", borderRadius: 3 }}>
                <div style={{ width: `${(o.onem / maxOnem) * 100}%`, height: "100%", background: RENK.rf, borderRadius: 3 }} />
              </div>
              <div style={{ width: 40, fontSize: 11, textAlign: "right" }}>{sayi(o.onem)}</div>
            </div>
          ))}
        </div>
        <div style={{ ...KUTU, flex: "1 1 420px" }}>
          <div style={BASLIK}>Güncel risk – bugün enerji kesilirse (Random Forest)</div>
          <div style={ACIKLAMA}>Backup'ın 60 dk veya altında kalma olasılığı en yüksek 20 saha. "Kural" sütunu Akü Takip ekranındaki mevcut kuralın sonucudur; eğim negatifse backup zamanla düşüyor demektir.</div>
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead><tr>{["Saha", "İl", "Akü", "Olasılık", "Kural", "Son 3 ort. (dk)", "Son backup (dk)", "Eğim (dk/gün)"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
            <tbody>
              {veri.guncel_risk.map((r) => (
                <tr key={r.site_id}>
                  <td style={{ ...TD, fontWeight: 600 }}>{r.site_id}</td><td style={TD}>{r.il}</td><td style={TD}>{r.aku_bilgisi}</td>
                  <td style={TD}>
                    <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                      <div style={{ width: 60, height: 8, background: "#F1F5F9", borderRadius: 3 }}>
                        <div style={{ width: `${r.olasilik * 100}%`, height: "100%", background: r.olasilik >= 0.5 ? RENK.kirmizi : "#EF9F27", borderRadius: 3 }} />
                      </div>%{sayi(r.olasilik * 100, 0)}
                    </div>
                  </td>
                  <td style={{ ...TD, color: r.kural_kritik ? RENK.kirmizi : "#94A3B8" }}>{r.kural_kritik ? "Kritik" : "-"}</td>
                  <td style={TD}>{sayi(r.son3_ort_backup, 1)}</td><td style={TD}>{sayi(r.son_backup, 0)}</td>
                  <td style={{ ...TD, color: r.backup_egim <= -0.005 ? RENK.kirmizi : "#475569" }}>{Math.abs(r.backup_egim) < 0.005 ? "0" : sayi(r.backup_egim, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}

// ---------------------------------------------------------------- 2) KPI anomali
function KpiAnomali() {
  const [metrik, setMetrik] = useState("kpi_2g3g");
  const [yil, setYil] = useState("");
  const [veri, setVeri] = useState(null);
  useEffect(() => {
    setVeri(null);
    authFetch(`${API}/analitik/kpi-anomali?metrik=${metrik}`).then((r) => r.json()).then((d) => {
      setVeri(d);
      if (!yil && d.seri?.length) setYil(d.seri[d.seri.length - 1].tarih.slice(0, 4));
    }).catch(() => setVeri({ hata: "Sunucuya bağlanılamadı" }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [metrik]);
  const secim = (
    <div style={{ display: "flex", gap: 8, marginBottom: 12 }}>
      {[["kpi_2g3g", "2G3G"], ["kpi_lte", "LTE"]].map(([k, ad]) => (
        <button key={k} onClick={() => setMetrik(k)} style={{ padding: "4px 12px", borderRadius: 6, border: "1px solid #E2E8F0", fontSize: 12, cursor: "pointer",
          background: metrik === k ? "#185FA5" : "#fff", color: metrik === k ? "#fff" : "#374151" }}>{ad}</button>
      ))}
      {veri?.seri && (
        <select value={yil} onChange={(e) => setYil(e.target.value)} style={{ padding: "4px 10px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 12 }}>
          {[...new Set(veri.seri.map((s) => s.tarih.slice(0, 4)))].sort().reverse().map((y) => <option key={y} value={y}>{y}</option>)}
        </select>
      )}
    </div>
  );
  if (!veri) return <>{secim}<Yukleniyor /></>;
  if (veri.hata) return <>{secim}<Hata veri={veri} /></>;
  const seri = veri.seri.filter((s) => s.tarih.startsWith(yil));
  const gunNo = (t) => (new Date(t) - new Date(`${yil}-01-01`)) / 864e5;
  const aylar = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
  const gunler = veri.anomali_gunleri.filter((g) => g.tarih.startsWith(yil));
  const p = veri.parametre;
  return (
    <>
      {secim}
      <div style={KUTU}>
        <div style={BASLIK}>{veri.metrik_adi} – {yil} günlük seri ve anomali günleri</div>
        <div style={ACIKLAMA}>
          Ana yöntem: her günün değeri önceki {p.rm_pencere} günün medyanıyla karşılaştırılır; farkın robust z-skoru ≤ −{p.rm_z} olan günler
          kırmızı halkayla işaretlidir (yalnız geçmiş veri kullanılır). Gri noktalar "olay günü"dür: kesinti kayıtlarındaki günlük{" "}
          {p.kayip_kolon === "data3g" ? "3G" : "4G"} data kaybının en yüksek %{Math.round((1 - p.olay_yuzdelik) * 100)}'lik dilimi (KPI'dan bağımsız doğrulama).
        </div>
        <Lejant ogeler={[[veri.metrik_adi, RENK.stl], ["Anomali günü (kayan medyan)", RENK.kirmizi, true], ["Olay günü (yüksek data kaybı)", "#64748B", true]]} />
        <CizgiGrafik
          seriler={[{ ad: "seri", renk: RENK.stl, kalin: 1.2, noktalar: seri.map((s) => ({ x: gunNo(s.tarih), y: s.deger })) },
            { ad: "olay", renk: "#64748B", cizgisiz: true, nokta: true, noktalar: seri.filter((s) => s.olay_gunu).map((s) => ({ x: gunNo(s.tarih), y: s.deger })) }]}
          isaretler={seri.filter((s) => s.anomali).map((s) => ({ x: gunNo(s.tarih), y: s.deger }))}
          xBicim={(v) => aylar[Math.min(11, Math.floor(v / 30.5))]} yBicim={(v) => sayi(v, 3)} />
      </div>
      <div style={KUTU}>
        <div style={BASLIK}>Yöntem başarısı (tüm dönem, olay günlerine göre)</div>
        <div style={ACIKLAMA}>STL: haftalık periyot {p.stl_periyot}, trend penceresi {p.stl_trend} gün, z ≤ −{p.stl_z}. Isolation Forest: kontaminasyon %{p.if_kontaminasyon * 100}.</div>
        <MetrikTablosu yontemler={veri.basari} kolonlar={[["precision", "Precision"], ["recall", "Recall"], ["f1", "F1"], ["tespit", "Tespit edilen gün"], ["olay_gunu", "Olay günü"], ["dogru", "Doğru"]]} />
        <div style={{ ...ACIKLAMA, marginTop: 8, marginBottom: 0 }}>
          Kayan medyan yönteminin kaçırdığı olay günleri: {veri.kacirilan_olay_gunleri.join(", ") || "yok"}. Olay günü olmayan anomaliler,
          kaydı düşük kayıp gösteren ama KPI'yı etkileyen kesintilere (ör. ölçüm/raporlama farkları) işaret eder.
        </div>
      </div>
      <div style={KUTU}>
        <div style={BASLIK}>{yil} anomali günleri ve kesinti eşleştirmesi</div>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead><tr>{["Tarih", "Değer", "z (kayan med.)", "Kayan med.", "STL", "IF", "Olay günü", "Kesinti", "Baskın sebep", "En çok kayıp yaşatan sahalar"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
          <tbody>
            {gunler.map((g) => (
              <tr key={g.tarih}>
                <td style={TD}>{g.tarih}</td><td style={TD}>{sayi(g.deger)}</td><td style={TD}>{sayi(g.z, 1)}</td>
                <td style={TD}>{g.kayan_medyan ? "✓" : ""}</td><td style={TD}>{g.stl ? "✓" : ""}</td><td style={TD}>{g.isolation_forest ? "✓" : ""}</td>
                <td style={{ ...TD, color: g.olay_gunu ? RENK.kirmizi : "#94A3B8" }}>{g.olay_gunu ? "Evet" : "-"}</td>
                <td style={TD}>{g.kesinti_sayisi}</td><td style={TD}>{g.baskin_sebep}</td><td style={TD}>{g.en_cok_kayip_sahalar}</td>
              </tr>
            ))}
            {!gunler.length && <tr><td style={TD} colSpan={10}>Bu yıl anomali günü yok.</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  );
}

// ---------------------------------------------------------------- 3) AHP / TOPSIS
function Oncelik() {
  const [veri, setVeri] = useState(null);
  const [agirlik, setAgirlik] = useState(null);
  const getir = useCallback((w) => {
    setVeri(null);
    const q = w ? `?agirliklar=${w.join(",")}` : "";
    authFetch(`${API}/analitik/saha-oncelik${q}`).then((r) => r.json()).then((d) => {
      setVeri(d);
      if (!w && d.kriterler) setAgirlik(d.kriterler.map((k) => k.agirlik));
    }).catch(() => setVeri({ hata: "Sunucuya bağlanılamadı" }));
  }, []);
  useEffect(() => { getir(null); }, [getir]);
  if (!veri) return <Yukleniyor />;
  if (veri.hata) return <Hata veri={veri} />;
  const k = veri.karsilastirma;
  return (
    <>
      <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
        <div style={{ ...KUTU, flex: "1 1 380px" }}>
          <div style={BASLIK}>Kriter ağırlıkları ({veri.agirlik_kaynagi === "AHP" ? "AHP" : "kullanıcı tanımlı"})</div>
          <div style={ACIKLAMA}>
            AHP ikili karşılaştırma matrisi: λmax = {sayi(veri.ahp.lambda_max)}, CI = {sayi(veri.ahp.ci, 4)}, CR = {sayi(veri.ahp.cr, 4)}
            {veri.ahp.tutarli ? " (CR < 0,10: tutarlı)" : " (CR ≥ 0,10: tutarsız)"}. Ağırlıkları değiştirip yeniden sıralayabilirsiniz.
          </div>
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead><tr>{["Kriter", "Yön", "AHP ağırlığı", "Kullanılan"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
            <tbody>
              {veri.kriterler.map((kr, i) => (
                <tr key={kr.kriter}>
                  <td style={TD}>{kr.ad}</td><td style={{ ...TD, color: kr.yon === "fayda" ? "#2E6B0E" : "#9B1C1C" }}>{kr.yon}</td>
                  <td style={TD}>{sayi(kr.ahp_agirlik, 3)}</td>
                  <td style={TD}>
                    <input type="number" step="0.01" min="0" value={agirlik?.[i] ?? ""} style={{ width: 70, padding: "2px 6px", border: "1px solid #E2E8F0", borderRadius: 4, fontSize: 12 }}
                      onChange={(e) => setAgirlik((a) => a.map((v, j) => (j === i ? Number(e.target.value) : v)))} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div style={{ display: "flex", gap: 8, marginTop: 10 }}>
            <button onClick={() => getir(agirlik)} style={{ padding: "6px 14px", background: "#185FA5", color: "#fff", border: "none", borderRadius: 6, fontSize: 12, cursor: "pointer" }}>Ağırlıklarla sırala</button>
            <button onClick={() => getir(null)} style={{ padding: "6px 14px", background: "#fff", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 12, cursor: "pointer" }}>AHP'ye dön</button>
          </div>
        </div>
        <div style={{ ...KUTU, flex: "1 1 300px" }}>
          <div style={BASLIK}>Mevcut yöntemle karşılaştırma ({veri.yil})</div>
          <div style={ACIKLAMA}>Mevcut sistem: Σ AĞIRLIK (kesinti saati × gelir). TOPSIS: 6 kriter birlikte.</div>
          <div style={{ fontSize: 13, lineHeight: 1.9 }}>
            Spearman sıra korelasyonu: <b>{sayi(k.spearman_rho)}</b><br />
            İlk 10'da ortak saha: <b>{k.ilk10_ortak} / 10</b><br />
            Yalnız TOPSIS ilk 10: {k.sadece_topsis_ilk10.join(", ") || "-"}<br />
            Yalnız mevcut ilk 10: {k.sadece_mevcut_ilk10.join(", ") || "-"}
          </div>
        </div>
      </div>
      <div style={KUTU}>
        <div style={BASLIK}>TOPSIS bakım öncelik sıralaması (ilk 25 / {veri.saha_sayisi} saha)</div>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead><tr>{["TOPSIS sıra", "Mevcut sıra", "Saha", "İl", "Skor", "Gelir", "SPOF", "Kesinti", "Süre (sa)", "Ort. backup (dk)", "Data kaybı (MB)"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
          <tbody>
            {veri.siralama.map((r) => (
              <tr key={r.site_id}>
                <td style={{ ...TD, fontWeight: 600 }}>{r.topsis_sira}</td>
                <td style={{ ...TD, color: Math.abs(r.mevcut_sira - r.topsis_sira) >= 10 ? RENK.kirmizi : "#475569" }}>{r.mevcut_sira}</td>
                <td style={{ ...TD, fontWeight: 600 }}>{r.site_id}</td><td style={TD}>{r.il}</td>
                <td style={TD}>
                  <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <div style={{ width: 60, height: 8, background: "#F1F5F9", borderRadius: 3 }}>
                      <div style={{ width: `${r.topsis * 100}%`, height: "100%", background: RENK.stl, borderRadius: 3 }} />
                    </div>{sayi(r.topsis, 3)}
                  </div>
                </td>
                <td style={TD}>{sayi(r.gelir, 0)}</td><td style={TD}>{r.spof}</td><td style={TD}>{r.kesinti_sayisi}</td>
                <td style={TD}>{sayi(r.kesinti_saat, 1)}</td><td style={TD}>{sayi(r.ort_backup_dk, 0)}</td><td style={TD}>{sayi(r.data_kayip_mb, 0)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

// ---------------------------------------------------------------- 4) Deneyler
function Deneyler() {
  const [veri, setVeri] = useState(null);
  useEffect(() => { authFetch(`${API}/analitik/deneyler`).then((r) => r.json()).then(setVeri).catch(() => setVeri({ hata: "Sunucuya bağlanılamadı" })); }, []);
  if (!veri) return <Yukleniyor />;
  if (veri.hata) return <Hata veri={veri} />;
  const g = veri.gurultu, p = veri.performans;
  return (
    <>
      {g && (
        <div style={KUTU}>
          <div style={BASLIK}>Gürültü ve dayanıklılık testi</div>
          <div style={ACIKLAMA}>{g.aciklama} Her oran için {g.tekrar} tekrar ortalaması. Test dönemi: {g.test_baslangic} sonrası. ({g.olusturma})</div>
          <Lejant ogeler={[["Kural tabanlı", RENK.kural], ["Lojistik Regresyon", RENK.lr], ["Random Forest", RENK.rf]]} />
          <CizgiGrafik xEtiket="Hatalı kayıt oranı (%)" yEtiket="Test F1" xTikler={g.sonuclar.map((s) => s.hata_orani * 100)}
            xBicim={(v) => `%${Math.round(v)}`} yBicim={(v) => sayi(v, 2)}
            seriler={[["kural", RENK.kural], ["lr", RENK.lr], ["rf", RENK.rf]].map(([k, renk]) => ({
              ad: k, renk, nokta: true, kalin: 2, noktalar: g.sonuclar.map((s) => ({ x: s.hata_orani * 100, y: s[`${k}_f1`] })) }))} />
          <table style={{ width: "100%", borderCollapse: "collapse", marginTop: 8 }}>
            <thead><tr>{["Hata oranı", "Kural F1", "LR F1", "RF F1"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
            <tbody>
              {g.sonuclar.map((s) => (
                <tr key={s.hata_orani}>
                  <td style={TD}>%{sayi(s.hata_orani * 100, 0)}</td>
                  <td style={TD}>{sayi(s.kural_f1)} ± {sayi(s.kural_std)}</td>
                  <td style={TD}>{sayi(s.lr_f1)} ± {sayi(s.lr_std)}</td>
                  <td style={TD}>{sayi(s.rf_f1)} ± {sayi(s.rf_std)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {p && (
        <>
          <div style={KUTU}>
            <div style={BASLIK}>Performans – veritabanına yazma (satır satır / paketli)</div>
            <div style={ACIKLAMA}>{p.aciklama} ({p.olusturma})</div>
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead><tr>{["Satır", "Satır satır yerel (sn)", "Paketli yerel (sn)", `Satır satır uzak (sn, RTT ${p.rtt_ms} ms)`, "Paketli uzak (sn)", "Gidiş-dönüş", "Hızlanma (uzak)"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
              <tbody>
                {p.yazma.map((r) => (
                  <tr key={r.satir}>
                    <td style={TD}>{sayi(r.satir, 0)}</td><td style={TD}>{sayi(r.tek_tek_yerel_sn)}</td><td style={TD}>{sayi(r.paketli_yerel_sn)}</td>
                    <td style={TD}>{sayi(r.tek_tek_uzak_sn, 1)}</td><td style={TD}>{sayi(r.paketli_uzak_sn, 2)}</td>
                    <td style={TD}>{sayi(r.gidis_donus_tek_tek, 0)} → {sayi(r.gidis_donus_paketli, 0)}</td>
                    <td style={{ ...TD, fontWeight: 600, color: "#2E6B0E" }}>{sayi(r.hizlanma_uzak, 0)}×</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div style={KUTU}>
            <div style={BASLIK}>Performans – analiz algoritmalarının ölçeklenmesi</div>
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead><tr>{["Saha", "Kesinti satırı", "ML örnek", "ML veri seti (sn)", "ML eğitim+test (sn)", "TOPSIS (sn)"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
              <tbody>
                {p.algoritmalar.map((r) => (
                  <tr key={r.saha}>
                    <td style={TD}>{r.saha}</td><td style={TD}>{sayi(r.kesinti_satiri, 0)}</td><td style={TD}>{sayi(r.aku_ml_ornek, 0)}</td>
                    <td style={TD}>{sayi(r.aku_ml_veri_seti_sn, 2)}</td><td style={TD}>{sayi(r.aku_ml_egitim_test_sn, 2)}</td><td style={TD}>{sayi(r.topsis_sn, 3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div style={{ ...ACIKLAMA, marginTop: 8, marginBottom: 0 }}>KPI anomali tespiti ({p.kpi_gun_sayisi} gün): {sayi(p.kpi_anomali_sn)} sn.</div>
          </div>
        </>
      )}
    </>
  );
}

const SEKMELER = [["ml", "🔋 Akü Arıza Tahmini (ML)"], ["anomali", "📉 KPI Anomali Tespiti"], ["topsis", "🎯 Saha Önceliklendirme (AHP/TOPSIS)"], ["deney", "🧪 Deney Sonuçları"]];

export default function AkademikAnaliz() {
  const [sekme, setSekme] = useState("ml");
  return (
    <div style={{ fontFamily: "Segoe UI, sans-serif" }}>
      <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 16 }}>
        {SEKMELER.map(([id, ad]) => (
          <button key={id} onClick={() => setSekme(id)} style={{ padding: "7px 14px", borderRadius: 6, fontSize: 12, cursor: "pointer",
            border: "1px solid #E2E8F0", background: sekme === id ? "#185FA5" : "#fff", color: sekme === id ? "#fff" : "#374151", fontWeight: sekme === id ? 600 : 400 }}>{ad}</button>
        ))}
      </div>
      {sekme === "ml" && <AkuML />}
      {sekme === "anomali" && <KpiAnomali />}
      {sekme === "topsis" && <Oncelik />}
      {sekme === "deney" && <Deneyler />}
    </div>
  );
}
