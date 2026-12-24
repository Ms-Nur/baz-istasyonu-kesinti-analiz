import { useState, useEffect, useCallback } from "react";

// Akademik analiz sekmesi: ML akü tahmini, KPI anomali, AHP/TOPSIS, deney sonuçları.
// Her bölüm önce SADE DİLLE bir özet ("Ne gösteriyor?") ve renkli değerlendirme
// rozetleri verir; teknik tablolar altta, "Bu değerler ne anlama geliyor?" açıklamasıyla.
const API = "";
const authFetch = (url) => fetch(url, { headers: { Authorization: `Bearer ${localStorage.getItem("token")}` } });

const KUTU = { background: "#fff", border: "1px solid #E2E8F0", borderRadius: 8, padding: 16, marginBottom: 16 };
const BASLIK = { fontSize: 14, fontWeight: 600, color: "#1E293B", marginBottom: 6 };
const ACIKLAMA = { fontSize: 12, color: "#64748B", marginBottom: 12, lineHeight: 1.5 };
const TH = { padding: "6px 8px", background: "#F8FAFC", borderBottom: "1px solid #E2E8F0", textAlign: "left", fontSize: 11, color: "#475569", whiteSpace: "nowrap" };
const TD = { padding: "6px 8px", borderBottom: "1px solid #F1F5F9", fontSize: 12 };
const RENK = { kural: "#94A3B8", lr: "#378ADD", rf: "#1D9E75", stl: "#185FA5", if: "#EF9F27", kirmizi: "#E24B4A" };

const sayi = (v, d = 3) => (v === null || v === undefined || Number.isNaN(v) ? "-" : Number(v).toLocaleString("tr-TR", { maximumFractionDigits: d }));
// skorlar her zaman 2 hane (0,50 / 0,47 gibi; yuvarlama yüzünden "0,5 Orta / 0,5 Zayıf" karışıklığı olmasın)
const f2 = (v) => (v === null || v === undefined || Number.isNaN(v) ? "-" : Number(v).toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
const yuzde1 = (v) => (v == null || Number.isNaN(v) ? "-" : Number(v * 100).toLocaleString("tr-TR", { minimumFractionDigits: 1, maximumFractionDigits: 1 }));
const yuzde = (v, d = 0) => (v === null || v === undefined || Number.isNaN(v) ? "-" : `%${sayi(v * 100, d)}`);

// ---------------------------------------------------------------- değerlendirme yardımcıları
const SEVIYE = {
  iyi: { renk: "#166534", zemin: "#DCFCE7", simge: "✅" },
  orta: { renk: "#92400E", zemin: "#FEF3C7", simge: "⚠️" },
  zayif: { renk: "#991B1B", zemin: "#FEE2E2", simge: "❌" },
  bilgi: { renk: "#1E40AF", zemin: "#DBEAFE", simge: "ℹ️" },
};
// 0-1 arası başarı skorları (F1, precision, recall): 0,70+ iyi, 0,50-0,70 orta, altı zayıf
const skorSeviye = (v) => (v == null ? null : v >= 0.7 ? ["iyi", "İyi"] : v >= 0.5 ? ["orta", "Orta"] : ["zayif", "Zayıf"]);
// ROC-AUC: 0,5 = yazı-tura, 1 = kusursuz ayırt etme
const aucSeviye = (v) => (v == null ? null : v >= 0.9 ? ["iyi", "Çok iyi"] : v >= 0.8 ? ["iyi", "İyi"] : v >= 0.7 ? ["orta", "Orta"] : ["zayif", "Zayıf"]);

function Rozet({ seviye, metin }) {
  if (!seviye) return null;
  const s = SEVIYE[seviye];
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 4, padding: "1px 8px", borderRadius: 99, fontSize: 11,
      fontWeight: 600, color: s.renk, background: s.zemin, whiteSpace: "nowrap" }}>{s.simge} {metin}</span>
  );
}
function SkorHucre({ v, seviyeFn = skorSeviye, d = 2 }) {
  const sv = seviyeFn(v);
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
      <b>{d === 2 ? f2(v) : sayi(v, d)}</b>{sv && <Rozet seviye={sv[0]} metin={sv[1]} />}
    </span>
  );
}

// "Özetle" kutusu: sade dilde sonuç cümleleri [{seviye, metin}]
function Ozet({ baslik = "Özetle ne gösteriyor?", maddeler }) {
  return (
    <div style={{ background: "#F8FAFC", border: "1px solid #CBD5E1", borderLeft: "4px solid #185FA5", borderRadius: 8, padding: "12px 16px", marginBottom: 16 }}>
      <div style={{ fontSize: 13, fontWeight: 700, color: "#0F172A", marginBottom: 8 }}>📌 {baslik}</div>
      {maddeler.filter(Boolean).map((m, i) => (
        <div key={i} style={{ display: "flex", gap: 8, fontSize: 13, color: "#1E293B", lineHeight: 1.55, marginBottom: 6 }}>
          <span>{SEVIYE[m.seviye || "bilgi"].simge}</span><span>{m.metin}</span>
        </div>
      ))}
    </div>
  );
}

// Açılır "Bu değerler ne anlama geliyor?" sözlüğü
function Sozluk({ ogeler, baslik = "Bu değerler ne anlama geliyor?" }) {
  return (
    <details style={{ background: "#FFFBEB", border: "1px solid #FDE68A", borderRadius: 8, padding: "8px 14px", marginBottom: 16 }}>
      <summary style={{ cursor: "pointer", fontSize: 12, fontWeight: 600, color: "#92400E" }}>❓ {baslik}</summary>
      <div style={{ marginTop: 8 }}>
        {ogeler.map(([ad, aciklama]) => (
          <div key={ad} style={{ fontSize: 12, color: "#374151", lineHeight: 1.55, marginBottom: 6 }}>
            <b>{ad}:</b> {aciklama}
          </div>
        ))}
      </div>
    </details>
  );
}

const ML_SOZLUK = [
  ["Precision (isabet)", "Sistem \"bu saha kritik\" dediğinde ne sıklıkla haklı çıkıyor? 0,80 = alarm verdiği 10 sahanın 8'i gerçekten kritik çıktı. Düşükse gereksiz saha ziyareti (boşa alarm) çoktur."],
  ["Recall (yakalama)", "Gerçekte kritik olan sahaların ne kadarını önceden yakalayabildi? 0,50 = gerçek kritiklerin yarısını gördü, yarısını kaçırdı. Düşükse sürpriz kesintiler çoktur."],
  ["F1 skoru", "İsabet ve yakalamanın dengeli ortalaması; 0 ile 1 arasındadır ve tek sayıda \"genel başarıyı\" verir. Yorum: 0,70 ve üstü iyi ✅, 0,50–0,70 orta ⚠️, 0,50 altı zayıf ❌."],
  ["ROC-AUC", "Modelin riskli ve risksiz sahaları ne kadar iyi AYIRT ettiği (eşikten bağımsız). 0,5 = yazı-tura kadar, 1,0 = kusursuz. 0,90 üstü çok iyi kabul edilir."],
  ["PR-AUC", "Kritik vakalar az olduğunda kullanılan ayırt etme ölçüsü; 0–1 arası, yüksek olması iyidir. Rastgele tahminde değeri kritik vaka oranına (bu veride ~0,31) eşittir; bunun ne kadar üstündeyse o kadar iyi."],
  ["TP / FP / FN", "TP: doğru yakalanan kritik saha · FP: boşa alarm (kritik dedi ama değildi) · FN: kaçırılan kritik saha."],
  ["Eşik", "Modelin \"kritik\" demesi için gereken minimum olasılık. Eğitim verisinin bir kısmında en iyi sonucu veren değer seçildi."],
];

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
          <span style={{ width: daire ? 9 : 14, height: daire ? 9 : 3, borderRadius: daire ? 99 : 2, boxSizing: "border-box",
            background: daire === "dolu" || !daire ? renk : "transparent", border: daire === true ? `2px solid ${renk}` : "none" }} />{ad}
        </span>
      ))}
    </div>
  );
}

// Yöntem karşılaştırma tablosu; skor kolonları renkli rozetli, en iyi F1 satırı vurgulu
function MetrikTablosu({ yontemler, kolonlar }) {
  const enIyiF1 = Math.max(...Object.values(yontemler).map((m) => m.f1 || 0));
  const rozetli = { precision: skorSeviye, recall: skorSeviye, f1: skorSeviye, roc_auc: aucSeviye, pr_auc: skorSeviye };
  return (
    <table style={{ width: "100%", borderCollapse: "collapse" }}>
      <thead><tr><th style={TH}>Yöntem</th>{kolonlar.map(([k, ad]) => <th key={k} style={TH}>{ad}</th>)}</tr></thead>
      <tbody>
        {Object.entries(yontemler).map(([ad, m]) => (
          <tr key={ad} style={{ background: m.f1 === enIyiF1 ? "#F0FDF4" : "transparent" }}>
            <td style={{ ...TD, fontWeight: 600 }}>{m.f1 === enIyiF1 ? "🏆 " : ""}{ad}</td>
            {kolonlar.map(([k]) => (
              <td key={k} style={TD}>{rozetli[k] && m[k] != null ? <SkorHucre v={m[k]} seviyeFn={rozetli[k]} d={2} /> : sayi(m[k])}</td>
            ))}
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
  const y = veri.yontemler;
  const kural = Object.entries(y).find(([ad]) => ad.startsWith("Kural"))?.[1] || {};
  const ml = Object.entries(y).filter(([ad]) => !ad.startsWith("Kural")).sort((a, b) => (b[1].f1 || 0) - (a[1].f1 || 0));
  const [enIyiAd, enIyi] = ml[0] || ["", {}];
  const fark = kural.f1 ? (enIyi.f1 - kural.f1) / kural.f1 : 0;
  const onem = (veri.ozellik_onemi || []).slice(0, 10);
  const maxOnem = Math.max(...onem.map((o) => o.onem), 0.0001);
  const yuksekRisk = (veri.guncel_risk || []).filter((r) => r.olasilik >= 0.5);
  const kuralinKacirdigi = yuksekRisk.filter((r) => !r.kural_kritik);
  return (
    <>
      <Ozet maddeler={[
        { seviye: "bilgi", metin: <>Soru: <b>Bir sahada elektrik kesildiğinde akü 1 saatten ({t.kritik_dk} dk) önce biter mi?</b> Sistem bunu sahanın geçmiş kesintilerine bakarak önceden tahmin etmeye çalışıyor. Test için {t.test_baslangic} sonrası {veri.test_ornek} gerçek elektrik kesintisi kullanıldı; bunların {veri.test_pozitif} tanesinde (%{sayi((veri.test_pozitif_orani || 0) * 100, 0)}) akü gerçekten 1 saat dayanmadı.</> },
        { seviye: fark > 0.02 ? "iyi" : fark < -0.02 ? "zayif" : "orta",
          metin: fark > 0.02
            ? <>Makine öğrenmesi (<b>{enIyiAd}</b>) bugünkü kuraldan <b>%{sayi(fark * 100, 0)} daha başarılı</b> (F1: kural {f2(kural.f1)} → model {f2(enIyi.f1)}).</>
            : <>Model ile bugünkü kural benzer başarıda (F1: kural {f2(kural.f1)}, model {f2(enIyi.f1)}).</> },
        enIyi.precision != null && { seviye: skorSeviye(enIyi.precision)?.[0],
          metin: <>Model bir sahaya "kritik" dediğinde <b>{yuzde(enIyi.precision)}</b> oranında haklı çıkıyor (10 alarmdan ~{Math.round(enIyi.precision * 10)} tanesi doğru). Gerçek kritik sahaların <b>{yuzde(enIyi.recall)}</b> kadarını önceden yakalıyor{enIyi.recall < 0.6 ? "; geri kalanı hâlâ kaçıyor, bu yüzden kural ile birlikte kullanılmalı" : ""}.</> },
        enIyi.roc_auc != null && { seviye: aucSeviye(enIyi.roc_auc)?.[0],
          metin: <>Riskli ve sağlam aküyü ayırt etme gücü (ROC-AUC) <b>{f2(enIyi.roc_auc)}</b>: {enIyi.roc_auc >= 0.9 ? "çok iyi" : enIyi.roc_auc >= 0.8 ? "iyi" : "orta"} düzeyde (0,5 = rastgele tahmin, 1 = kusursuz).</> },
        onem[0] && { seviye: "bilgi", metin: <>Tahminde en belirleyici bilgi: <b>{onem[0].aciklama.toLowerCase()}</b>{onem[1] ? <>, ardından <b>{onem[1].aciklama.toLowerCase()}</b></> : ""}.</> },
        kuralinKacirdigi.length > 0 && { seviye: "orta",
          metin: <>Bugün itibarıyla <b>{kuralinKacirdigi.length} saha</b> modele göre riskli ama mevcut kural "kritik" demiyor: {kuralinKacirdigi.map((r) => r.site_id).join(", ")}. Bunlar öncelikli kontrol edilebilir.</> },
      ]} />
      <Sozluk ogeler={ML_SOZLUK} />
      <div style={KUTU}>
        <div style={BASLIK}>Yöntem karşılaştırması (test dönemi)</div>
        <div style={ACIKLAMA}>
          Yeşil satır en yüksek F1'e sahip yöntem. Rozetler: ✅ iyi (0,70+), ⚠️ orta (0,50–0,70), ❌ zayıf (0,50 altı); ROC-AUC için ✅ 0,80+.
          Eğitim (modelin öğrendiği geçmiş): {t.veri_araligi[0]} – {new Date(new Date(t.test_baslangic).getTime() - 864e5).toISOString().slice(0, 10)} ({veri.egitim_ornek} kesinti, {veri.egitim_pozitif} kritik). Test (modelin hiç görmediği dönem): {t.test_baslangic} – {t.veri_araligi[1]} ({veri.test_ornek} kesinti, {veri.test_pozitif} kritik). Bu tablodaki başarı ölçümü (ML test modeli) yalnız eğitim dönemiyle kurulur. Akü Takip'teki saha risk yüzdeleri (ML canlı tahmin modeli) ise ölçümden sonra tüm veriyle ({t.veri_araligi[0]} – {t.veri_araligi[1]}) yeniden eğitilen ayrı bir modelle hesaplanır; test sonucu bu modelden alınmaz, sızıntı yoktur.
        </div>
        <MetrikTablosu yontemler={y} kolonlar={[["f1", "F1 (genel başarı)"], ["precision", "İsabet"], ["recall", "Yakalama"], ["roc_auc", "ROC-AUC"], ["pr_auc", "PR-AUC"], ["tp", "Doğru alarm"], ["fp", "Boşa alarm"], ["fn", "Kaçırılan"]]} />
      </div>
      <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
        <div style={{ ...KUTU, flex: "1 1 340px" }}>
          <div style={BASLIK}>Model neye bakarak karar veriyor?</div>
          <div style={ACIKLAMA}>Çubuk ne kadar uzunsa, o bilgi tahminde o kadar etkili (Random Forest özellik önemi).</div>
          {onem.map((o) => (
            <div key={o.ozellik} style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 5 }}>
              <div style={{ width: 210, fontSize: 11, color: "#374151" }}>{o.aciklama}</div>
              <div style={{ flex: 1, height: 10, background: "#F1F5F9", borderRadius: 3 }}>
                <div style={{ width: `${(o.onem / maxOnem) * 100}%`, height: "100%", background: RENK.rf, borderRadius: 3 }} />
              </div>
              <div style={{ width: 40, fontSize: 11, textAlign: "right" }}>%{sayi(o.onem * 100, 0)}</div>
            </div>
          ))}
        </div>
        <div style={{ ...KUTU, flex: "1 1 460px" }}>
          <div style={BASLIK}>Bugün elektrik kesilse aküsü 1 saatten önce bitebilecek sahalar</div>
          <div style={ACIKLAMA}>
            Olasılık: 🔴 %50 ve üstü yüksek risk, 🟠 %30–50 izlenmeli. "Kural" sütunu Akü Takip ekranındaki mevcut kuralın kararıdır.
            Eğilim ↓ ise sahanın backup süresi zamanla kısalıyor (akü yaşlanıyor).
          </div>
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead><tr>{["Saha", "İl", "Akü", "Risk olasılığı", "Mevcut kural", "Son 3 ort. (dk)", "Son backup (dk)", "Eğilim"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
            <tbody>
              {veri.guncel_risk.map((r) => (
                <tr key={r.site_id}>
                  <td style={{ ...TD, fontWeight: 600 }}>{r.site_id}</td><td style={TD}>{r.il}</td><td style={TD}>{r.aku_bilgisi}</td>
                  <td style={TD}>
                    <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                      <span>{r.olasilik >= 0.5 ? "🔴" : r.olasilik >= 0.3 ? "🟠" : "🟢"}</span>
                      <div style={{ width: 60, height: 8, background: "#F1F5F9", borderRadius: 3 }}>
                        <div style={{ width: `${r.olasilik * 100}%`, height: "100%", background: r.olasilik >= 0.5 ? RENK.kirmizi : "#EF9F27", borderRadius: 3 }} />
                      </div>%{sayi(r.olasilik * 100, 0)}
                    </div>
                  </td>
                  <td style={{ ...TD, color: r.kural_kritik ? RENK.kirmizi : "#94A3B8" }}>{r.kural_kritik ? "Kritik" : "Normal"}</td>
                  <td style={TD}>{sayi(r.son3_ort_backup, 0)}</td><td style={TD}>{sayi(r.son_backup, 0)}</td>
                  <td style={{ ...TD, color: r.backup_egim <= -0.005 ? RENK.kirmizi : r.backup_egim >= 0.005 ? "#166534" : "#475569" }}>
                    {r.backup_egim <= -0.005 ? "↓ kısalıyor" : r.backup_egim >= 0.005 ? "↑ uzuyor" : "→ sabit"}
                  </td>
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
  const ana = veri.basari["Kayan medyan + robust z"] || {};
  const cok = veri.basari["Çok değişkenli (2G3G + LTE)"] || {};
  const enIyi = Object.entries(veri.basari).sort((x, y) => (y[1].f1 || 0) - (x[1].f1 || 0))[0] || ["-", {}];
  const yilCok = gunler.filter((g) => g.cok_degiskenli);
  const yilAnomali = gunler.filter((g) => g.kayan_medyan);
  const yilOlayli = yilAnomali.filter((g) => g.olay_gunu).length;
  const sebepSay = {};
  yilAnomali.forEach((g) => (g.baskin_sebep || "").split(", ").forEach((x) => { const ad = x.replace(/ \(\d+\)$/, ""); if (ad && ad !== "-") sebepSay[ad] = (sebepSay[ad] || 0) + 1; }));
  const enSik = Object.entries(sebepSay).sort((a, b) => b[1] - a[1]).slice(0, 2).map(([a]) => a);
  return (
    <>
      {secim}
      <Ozet maddeler={[
        { seviye: "bilgi", metin: <>Soru: <b>Şebekenin "normal" çalışmadığı (trafiğin beklenenden çok düştüğü) günleri sistem kendisi bulabilir mi ve sebebini gösterebilir mi?</b> Grafikte kırmızı halkalar sistemin "bugün olağandışı bir düşüş var" dediği günlerdir.</> },
        { seviye: skorSeviye(ana.recall)?.[0], metin: <><b>Tek KPI'ya bakan yöntem (kayan medyan):</b> gerçek büyük kayıp yaşanan {ana.olay_gunu} günün <b>{ana.dogru} tanesini ({yuzde(ana.recall)})</b> yakaladı; alarm verdiği her 10 günün yaklaşık <b>{Math.round((ana.precision || 0) * 10)} tanesi</b> gerçekten büyük kayıp günü. Temkinli: az ama güvenilir alarm.</> },
        cok.olay_gunu != null && { seviye: skorSeviye(cok.recall)?.[0], metin: <><b>İki teknolojiye birlikte bakan yöntem (2G3G + LTE):</b> aynı {cok.olay_gunu} günün <b>{cok.dogru} tanesini ({yuzde(cok.recall)})</b> yakaladı; alarm verdiği her 10 günün yaklaşık <b>{Math.round((cok.precision || 0) * 10)} tanesi</b> büyük kayıp günü. Daha çok olay yakalıyor, karşılığında daha çok alarm veriyor (kalan alarmlar da KPI'yı düşüren daha küçük kesintilerdir).</> },
        { seviye: skorSeviye(enIyi[1].f1)?.[0], metin: <>En yüksek genel başarı (F1): <b>{enIyi[0]}</b> ile <b>{f2(enIyi[1].f1)}</b> — {(skorSeviye(enIyi[1].f1) || [, ""])[1].toLowerCase()}. Tek KPI'ya bakan kayan medyanın F1'i {f2(ana.f1)}.</> },
        { seviye: "bilgi", metin: <>{yil} yılında kayan medyan <b>{yilAnomali.length}</b>{cok.olay_gunu != null ? <>, çok değişkenli yöntem <b>{yilCok.length}</b></> : ""} anomali günü buldu{yilAnomali.length ? <>; kayan medyanın {yilOlayli} tanesi büyük kayıp günü. En sık sebep: <b>{enSik.join(", ") || "-"}</b></> : ""}. Her günün sebebi ve hangi yöntemin bulduğu alttaki tabloda.</> },
      ]} />
      <Sozluk ogeler={[
        ["Anomali günü", "KPI değeri son 28 günün normal seviyesinin belirgin şekilde altına düştüğü gün (grafikte kırmızı halka, kayan medyan yöntemine göre)."],
        ["Olay günü", "Kesinti kayıtlarına göre o gün kaybedilen data trafiğinin yılın en yüksek %3'lük diliminde olması. Sistemin doğru alarm verip vermediğini bununla kontrol ediyoruz (gri nokta)."],
        ["z değeri", "Düşüşün ne kadar olağandışı olduğu. 0 = normal gün; −3'ün altı = belirgin anomali; −10 gibi değerler çok sert düşüş demek. Ne kadar negatifse o kadar ciddi."],
        ["İsabet / Yakalama / F1", "İsabet: alarm verilen günlerin ne kadarı gerçek olay. Yakalama: gerçek olayların ne kadarı bulundu. F1: ikisinin dengesi (0,70+ iyi)."],
        ["Kayan medyan, STL, Isolation Forest", "Üç farklı anomali bulma yöntemi. Kayan medyan sadece geçmiş günlere bakar (her gün canlı kullanılabilir); STL mevsimselliği ayırır; Isolation Forest bir makine öğrenmesi yöntemidir."],
        ["Çok değişkenli (2G3G + LTE)", "İki teknolojinin düşüş puanları birlikte değerlendirilir. Büyük bir kesinti çoğu zaman 2G3G ve LTE'yi birden hafifçe düşürür; tek başına eşiği geçmeyen bu günler birlikte bakınca yakalanır (yakalama artar, isabet biraz düşer)."],
        ["Eşik −3", "Günlük düşüş, normal günlük oynamanın 3 katından büyükse o gün anomali sayılır (istatistikteki 3 sigma kuralı)."],
      ]} />
      <div style={KUTU}>
        <div style={BASLIK}>{veri.metrik_adi} – {yil} günlük değerler</div>
        <div style={ACIKLAMA}>Çizgi günlük KPI değeri. kırmızı halka = sistemin bulduğu anomali günü, gri dolu nokta = gerçek büyük kayıp günü (doğrulama için). Gri noktanın etrafında kırmızı halka varsa doğru tespit; halkasız gri nokta kaçırılan gün; içi boş kırmızı halka yanlış alarm.</div>
        <Lejant ogeler={[[veri.metrik_adi, RENK.stl], ["Anomali günü (sistemin bulduğu)", RENK.kirmizi, true], ["Büyük kayıp günü (gerçek)", "#64748B", "dolu"]]} />
        <CizgiGrafik
          seriler={[{ ad: "seri", renk: RENK.stl, kalin: 1.2, noktalar: seri.map((s) => ({ x: gunNo(s.tarih), y: s.deger })) },
            { ad: "olay", renk: "#64748B", cizgisiz: true, nokta: true, noktalar: seri.filter((s) => s.olay_gunu).map((s) => ({ x: gunNo(s.tarih), y: s.deger })) }]}
          isaretler={seri.filter((s) => s.anomali).map((s) => ({ x: gunNo(s.tarih), y: s.deger }))}
          xBicim={(v) => aylar[Math.min(11, Math.floor(v / 30.5))]} yBicim={(v) => sayi(v, 3)} />
      </div>
      <div style={KUTU}>
        <div style={BASLIK}>Yöntem karşılaştırması (2024–2026 tüm dönem)</div>
        <div style={ACIKLAMA}>
          Kayan medyan: önceki {p.rm_pencere} gün, z ≤ −{p.rm_z}. STL: haftalık periyot {p.stl_periyot}, trend {p.stl_trend} gün, z ≤ −{p.stl_z}. Isolation Forest: kontaminasyon %{p.if_kontaminasyon * 100}.{p.cok_degiskenli ? ` Çok değişkenli: 2G3G ve LTE kayan medyan z skorları birleştirilir, (z₁ + z₂) / √2 ≤ −${p.rm_z}.` : ""}
        </div>
        <MetrikTablosu yontemler={veri.basari} kolonlar={[["f1", "F1 (genel başarı)"], ["precision", "İsabet"], ["recall", "Yakalama"], ["tespit", "Alarm verilen gün"], ["olay_gunu", "Gerçek olay günü"], ["dogru", "Doğru tespit"]]} />
        <div style={{ ...ACIKLAMA, marginTop: 8, marginBottom: 0 }}>Kayan medyanın kaçırdığı olay günleri: {veri.kacirilan_olay_gunleri.join(", ") || "yok"}.</div>
      </div>
      <div style={KUTU}>
        <div style={BASLIK}>{yil} anomali günleri ve olası sebepleri</div>
        <div style={ACIKLAMA}>Her satır bir anomali günü; o gün kaç kesinti olduğu, baskın kesinti sebebi ve en çok trafik kaybettiren sahalar.</div>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead><tr>{["Tarih", "KPI değeri", "Düşüş şiddeti", "Kayan med.", "STL", "IF", "2G3G+LTE", "Büyük kayıp günü", "Kesinti", "Baskın sebep", "En çok kayıp yaşatan sahalar"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
          <tbody>
            {gunler.map((g) => (
              <tr key={g.tarih}>
                <td style={TD}>{g.tarih}</td><td style={TD}>{sayi(g.deger)}</td>
                <td style={TD}>{g.z == null ? "-" : g.z <= -10 ? <Rozet seviye="zayif" metin={`Çok sert (${sayi(g.z, 1)})`} /> : g.z <= -3 ? <Rozet seviye="orta" metin={`Belirgin (${sayi(g.z, 1)})`} /> : <span style={{ color: "#64748B" }}>Hafif ({sayi(g.z, 1)})</span>}</td>
                <td style={TD}>{g.kayan_medyan ? "✓" : ""}</td><td style={TD}>{g.stl ? "✓" : ""}</td><td style={TD}>{g.isolation_forest ? "✓" : ""}</td><td style={TD}>{g.cok_degiskenli ? "✓" : ""}</td>
                <td style={TD}>{g.olay_gunu ? <Rozet seviye="iyi" metin="Doğrulandı" /> : <span style={{ color: "#94A3B8" }}>Küçük olay</span>}</td>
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

// Tek sahanın öncelik puanının nasıl hesaplandığı (kriter kriter)
const dkMetin = (dk) => (dk == null ? "-" : `${sayi(dk, 1)} dk (${Math.floor(Math.round(dk) / 60)} sa ${Math.round(dk) % 60} dk)`);
const degerMetin = (kr, v) => (kr.kriter === "gelir" ? `${sayi(v, 0)} ₺` : kr.kriter === "ort_backup_dk" ? dkMetin(v)
  : (kr.kriter === "data3g_mb" || kr.kriter === "data4g_mb") ? `${sayi(v, 0)} MB` : kr.kriter === "kesinti_saat" ? `${sayi(v, 1)} sa` : sayi(v, 1));

function SahaOncelikDetay({ hedef, agirlik, kullaniciAgirlik }) {
  const [ara, setAra] = useState(hedef || "");
  const [d, setD] = useState(null);
  const [yukleniyor, setYukleniyor] = useState(false);
  const getir = useCallback((id) => {
    const sid = (id || "").trim().toUpperCase();
    if (!sid) return;
    setAra(sid); setYukleniyor(true);
    const q = kullaniciAgirlik && agirlik ? `&agirliklar=${agirlik.join(",")}` : "";
    authFetch(`${API}/analitik/saha-oncelik/detay?site_id=${encodeURIComponent(sid)}${q}`).then((r) => r.json())
      .then((x) => { setD(x); setYukleniyor(false); }).catch(() => { setD({ hata: "Sunucuya bağlanılamadı" }); setYukleniyor(false); });
  }, [agirlik, kullaniciAgirlik]);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { if (hedef) getir(hedef); }, [hedef]);
  const sirali = d && d.kriterler ? [...d.kriterler].sort((a, b) => b.aciliyet_yuzdelik * b.agirlik - a.aciliyet_yuzdelik * a.agirlik) : [];
  return (
    <div style={{ ...KUTU, border: "1px solid #7DD3FC", background: "#F8FCFF" }}>
      <div style={BASLIK}>🔎 Saha bazında öncelik: puan nasıl hesaplandı?</div>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 10 }}>
        <input value={ara} onChange={(e) => setAra(e.target.value)} onKeyDown={(e) => e.key === "Enter" && getir(ara)}
          placeholder="Saha ID yazın (ör. F5XTM)" aria-label="Öncelik detayı için saha ara"
          style={{ flex: "0 1 260px", padding: "7px 10px", border: "1px solid #CBD5E1", borderRadius: 6, fontSize: 13 }} />
        <button onClick={() => getir(ara)} style={{ padding: "7px 16px", background: "#185FA5", color: "#fff", border: "none", borderRadius: 6, fontSize: 12, cursor: "pointer" }}>Göster</button>
        {yukleniyor && <span style={{ fontSize: 12, color: "#64748B", alignSelf: "center" }}>hesaplanıyor…</span>}
      </div>
      {d && d.hata && <div style={{ fontSize: 12, color: "#991B1B" }}>Hata: {d.hata}</div>}
      {d && d.bulunamadi && <div style={{ fontSize: 12, color: "#64748B" }}>"{d.site_id}" için bu yıl kesinti kaydı yok, bu yüzden sıralamada yer almıyor.</div>}
      {d && d.kriterler && (
        <>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center", marginBottom: 10 }}>
            <span style={{ fontSize: 18, fontWeight: 700 }}>{d.site_id}</span>
            <span style={{ fontSize: 12, color: "#64748B" }}>{d.il} · {d.yil}</span>
            <Rozet seviye={d.topsis_sira <= 25 ? "zayif" : d.topsis_sira <= 100 ? "orta" : "iyi"} metin={`Öncelik ${d.topsis_sira} / ${d.saha_sayisi}`} />
            <span style={{ fontSize: 12, color: "#475569" }}>TOPSIS puanı <b>{f2(d.topsis)}</b> · bugünkü yöntemde <b>{d.mevcut_sira}.</b> sırada</span>
          </div>
          <div style={{ ...ACIKLAMA, background: "#fff", border: "1px solid #E2E8F0", borderRadius: 6, padding: "8px 10px" }}>
            <b>Formül:</b> Puan = d− / (d+ + d−) = {sayi(d.d_neg, 4)} / ({sayi(d.d_pos, 4)} + {sayi(d.d_neg, 4)}) = <b>{f2(d.topsis)}</b>.
            {" "}<b>d+</b>: sahanın "en acil saha" profiline uzaklığı (küçükse saha acil). <b>d−</b>: "en az acil saha" profiline uzaklığı (büyükse saha acil).
            Puan 1'e yaklaştıkça saha daha acil.
          </div>
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead><tr>{["Kriter", "Ağırlık", "Sahanın değeri", "Bölge medyanı", "Aciliyet (sahaların % kaçından daha acil)", "Puana etkisi"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
            <tbody>
              {d.kriterler.map((kr) => {
                const etki = kr.aciliyet_yuzdelik * kr.agirlik;
                return (
                  <tr key={kr.kriter}>
                    <td style={TD}>{kr.ad} <span style={{ color: kr.yon === "fayda" ? "#166534" : "#991B1B", fontSize: 11 }}>{kr.yon === "fayda" ? "↑" : "↓"}</span></td>
                    <td style={TD}>%{yuzde1(kr.agirlik)}</td>
                    <td style={{ ...TD, fontWeight: 600 }}>{degerMetin(kr, kr.deger)}</td>
                    <td style={{ ...TD, color: "#64748B" }}>{degerMetin(kr, kr.medyan)}</td>
                    <td style={TD}>
                      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <div style={{ flex: "0 0 120px", height: 8, background: "#E2E8F0", borderRadius: 4, overflow: "hidden" }}>
                          <div style={{ width: `${kr.aciliyet_yuzdelik}%`, height: "100%", background: kr.aciliyet_yuzdelik >= 70 ? RENK.kirmizi : kr.aciliyet_yuzdelik >= 40 ? "#EF9F27" : "#1D9E75" }} />
                        </div>
                        %{sayi(kr.aciliyet_yuzdelik, 0)}
                      </div>
                    </td>
                    <td style={TD}>{etki >= 15 ? <Rozet seviye="zayif" metin="Öne çekiyor" /> : etki >= 6 ? <Rozet seviye="orta" metin="Orta" /> : <Rozet seviye="iyi" metin="Geride tutuyor" />}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <div style={{ ...ACIKLAMA, marginTop: 10, marginBottom: 0 }}>
            <b>Yorum:</b> Bu sahayı en çok öne çeken kriterler <b>{sirali.slice(0, 2).map((k) => k.ad).join(" ve ")}</b>;
            en çok geride tutanlar <b>{sirali.slice(-2).map((k) => k.ad).join(" ve ")}</b>.
            {" "}Ortalama backup, Akü Takip'teki kuralla aynı şekilde sahanın <b>son 3 enerji kesintisinin</b> ortalamasıdır; böylece akü değişimi gibi iyileşmeler puana hemen yansır.
            {" "}Kriter ağırlıkları tüm sahalar için aynıdır (AHP ile belirlenir); sahaya göre değişen yalnız kriter değerleridir.
          </div>
        </>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- 3) AHP / TOPSIS
function Oncelik({ hedefSaha }) {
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
  const rho = k.spearman_rho;
  const enAgir = [...veri.kriterler].sort((a, b) => b.agirlik - a.agirlik);
  const yukselen = veri.siralama.filter((r) => r.mevcut_sira - r.topsis_sira >= 10).slice(0, 4);
  return (
    <>
      <Ozet maddeler={[
        { seviye: "bilgi", metin: <>Soru: <b>Bakım ekibi önce hangi sahaya gitmeli?</b> Bugünkü sistem sadece "kesinti süresi × gelir"e bakıyor. Bu yöntem (AHP + TOPSIS) aynı anda <b>{veri.kriterler.length} kriteri</b> birlikte değerlendirip sahalara 0–1 arası bir öncelik puanı veriyor (1'e yakın = en acil).</> },
        { seviye: veri.ahp.tutarli ? "iyi" : "zayif", metin: <>Kriter ağırlıkları {veri.ahp.tutarli ? <><b>tutarlı</b> (tutarlılık oranı {sayi(veri.ahp.cr, 3)}; 0,10'un altı kabul edilir)</> : <><b>tutarsız</b> (oran {sayi(veri.ahp.cr, 3)} ≥ 0,10) — karşılaştırmalar gözden geçirilmeli</>}. En ağır kriterler: <b>{enAgir.slice(0, 3).map((x) => `${x.ad} (%${yuzde1(x.agirlik)})`).join(", ")}</b>.</> },
        { seviye: "bilgi", metin: <>İki yöntemin sıralaması <b>{rho >= 0.8 ? "büyük ölçüde aynı" : rho >= 0.6 ? "benzer ama belirgin farklarla" : "oldukça farklı"}</b> (benzerlik {f2(rho)}; 1 = birebir aynı). İlk 10 sahanın <b>{k.ilk10_ortak} tanesi</b> ortak.</> },
        yukselen.length > 0 && { seviye: "orta", metin: <>Bugünkü yöntemin geride bıraktığı ama çok kriterli değerlendirmede öne çıkan sahalar: <b>{yukselen.map((r) => `${r.site_id} (${r.mevcut_sira}. → ${r.topsis_sira}.)`).join(", ")}</b>. Bunlar düşük gelirli olsa da sık kesilen, trafik kaybı yüksek veya aküsü zayıf sahalar.</> },
      ]} />
      <Sozluk ogeler={[
        ["TOPSIS puanı", "0 ile 1 arası öncelik puanı. 1'e ne kadar yakınsa saha \"en kötü durumdaki ideal sahaya\" o kadar yakın, yani o kadar acil."],
        ["AHP", "Kriterlerin birbirine göre önemini ikili karşılaştırmayla (ör. \"gelir, SPOF'tan 2 kat; kesinti sayısından 3 kat önemli\") belirleyip ağırlığa çeviren yöntem. Varsayılan ağırlıklar alan uzmanının 15 ikili karşılaştırmasından hesaplanmıştır."],
        ["Tutarlılık oranı (CR)", "İkili karşılaştırmaların kendi içinde mantıklı olup olmadığı. 0,10'un altı ✅ tutarlı."],
        ["Fayda / Maliyet", "Fayda: değer arttıkça öncelik artar (ör. gelir). Maliyet: değer AZALDIKÇA öncelik artar (ör. ortalama backup kısaysa saha daha riskli)."],
        ["Spearman benzerliği", "İki sıralamanın ne kadar benzediği; 1 = aynı sıra, 0 = ilişkisiz."],
        ["Mevcut sıra (kırmızı)", "Sahanın bugünkü yöntemdeki sırası. Kırmızı ise iki yöntem arasında 10 sıradan fazla fark var."],
      ]} />
      <SahaOncelikDetay hedef={hedefSaha} agirlik={agirlik} kullaniciAgirlik={veri.agirlik_kaynagi === "kullanici"} />
      <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
        <div style={{ ...KUTU, flex: "1 1 380px" }}>
          <div style={BASLIK}>Kriter ağırlıkları</div>
          <div style={ACIKLAMA}>
            {veri.ahp.tutarli ? <Rozet seviye="iyi" metin={`Tutarlı (CR ${sayi(veri.ahp.cr, 3)})`} /> : <Rozet seviye="zayif" metin={`Tutarsız (CR ${sayi(veri.ahp.cr, 3)})`} />}
            {" "}Ağırlıkları (%) değiştirip "Ağırlıklarla sırala"ya basarak farklı senaryoları deneyebilirsiniz.
            Bu değişiklik <b>geçicidir</b>: sadece bu ekranda denenir, kaydedilmez; sayfa yenilenince varsayılan ağırlıklara döner.
            {agirlik && Math.abs(agirlik.reduce((a, b) => a + b, 0) * 100 - 100) > 0.15 && <> <b style={{ color: "#B45309" }}>Toplam %{yuzde1(agirlik.reduce((a, b) => a + b, 0))}</b> (sistem oranları %100'e ölçekler).</>}
          </div>
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead><tr>{["Kriter", "Etki yönü", "AHP ağırlığı", "Kullanılan"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
            <tbody>
              {veri.kriterler.map((kr, i) => (
                <tr key={kr.kriter}>
                  <td style={TD}>{kr.ad}</td>
                  <td style={{ ...TD, color: kr.yon === "fayda" ? "#166534" : "#991B1B" }}>{kr.yon === "fayda" ? "↑ arttıkça acil" : "↓ azaldıkça acil"}</td>
                  <td style={TD}>%{yuzde1(kr.ahp_agirlik)}</td>
                  <td style={TD}>
                    <span style={{ whiteSpace: "nowrap" }}>% <input type="number" step="0.1" min="0" max="100" value={agirlik ? Math.round(agirlik[i] * 1000) / 10 : ""} aria-label={`${kr.ad} ağırlığı (%)`}
                      style={{ width: 66, padding: "2px 6px", border: "1px solid #E2E8F0", borderRadius: 4, fontSize: 12 }}
                      onChange={(e) => setAgirlik((a) => a.map((v, j) => (j === i ? Number(e.target.value) / 100 : v)))} /></span>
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
          <div style={BASLIK}>Bugünkü yöntemle karşılaştırma ({veri.yil})</div>
          <div style={{ fontSize: 13, lineHeight: 2 }}>
            Sıralama benzerliği: <Rozet seviye="bilgi" metin={f2(rho)} /> {rho >= 0.8 ? "büyük ölçüde aynı" : rho >= 0.6 ? "benzer, belirgin farklarla" : "farklı"}<br />
            İlk 10'da ortak saha: <b>{k.ilk10_ortak} / 10</b>{k.ortak_ilk10?.length ? <> ({k.ortak_ilk10.join(", ")})</> : null}<br />
            Sadece yeni yöntemin ilk 10'unda: {k.sadece_topsis_ilk10.join(", ") || "-"}<br />
            Sadece bugünkü yöntemin ilk 10'unda: {k.sadece_mevcut_ilk10.join(", ") || "-"}
          </div>
          {k.ilk10_topsis && k.ilk10_mevcut && (
            <>
              <div style={{ ...ACIKLAMA, marginTop: 10 }}>
                <b>Ortak saha nasıl bulunuyor?</b> Her iki yöntem tüm sahaları kendi kuralına göre sıralar ve en acil 10 sahayı seçer.
                İki listede de geçen sahalar <span style={{ background: "#DCFCE7", padding: "0 4px", borderRadius: 4 }}>yeşil</span> ile işaretlidir (ortak saha).
                Parantez içindeki sayı, sahanın diğer yöntemdeki sırasıdır.
              </div>
              <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
                {[["Bugünkü yöntem", "Σ ağırlık = kesinti saati × gelir", k.ilk10_mevcut, "Yeni yöntemde"],
                  ["Yeni yöntem (AHP + TOPSIS)", `${veri.kriterler.length} kriter birlikte`, k.ilk10_topsis, "Bugünkü yöntemde"]].map(([ad, alt, liste, diger]) => (
                  <div key={ad} style={{ flex: "1 1 200px" }}>
                    <div style={{ fontSize: 13, fontWeight: 600 }}>{ad}</div>
                    <div style={{ fontSize: 11, color: "#64748B", marginBottom: 4 }}>{alt}</div>
                    <table style={{ width: "100%", borderCollapse: "collapse" }}>
                      <thead><tr>{["Sıra", "Saha", diger].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
                      <tbody>
                        {liste.map((r) => (
                          <tr key={r.site_id} style={{ background: r.ortak ? "#DCFCE7" : "transparent" }}>
                            <td style={TD}>{r.sira}</td>
                            <td style={{ ...TD, fontWeight: r.ortak ? 700 : 400 }}>{r.site_id}{r.ortak ? " ✓" : ""}</td>
                            <td style={{ ...TD, color: "#64748B" }}>({r.diger_sira}.)</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
      <div style={KUTU}>
        <div style={BASLIK}>Bakım öncelik sıralaması (ilk 25 / {veri.saha_sayisi} saha)</div>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead><tr>{["Yeni sıra", "Bugünkü sıra", "Saha", "İl", "Öncelik puanı", "Gelir", "SPOF", "Kesinti", "Süre (sa)", "Ort. backup (dk)", "3G kayıp (MB)", "4G kayıp (MB)"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
          <tbody>
            {veri.siralama.map((r) => {
              const fark = r.mevcut_sira - r.topsis_sira;
              return (
                <tr key={r.site_id}>
                  <td style={{ ...TD, fontWeight: 600 }}>{r.topsis_sira}</td>
                  <td style={{ ...TD, color: Math.abs(fark) >= 10 ? RENK.kirmizi : "#475569" }}>{r.mevcut_sira} {fark >= 10 ? "⬆" : fark <= -10 ? "⬇" : ""}</td>
                  <td style={{ ...TD, fontWeight: 600 }}>{r.site_id}</td><td style={TD}>{r.il}</td>
                  <td style={TD}>
                    <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                      <div style={{ width: 60, height: 8, background: "#F1F5F9", borderRadius: 3 }}>
                        <div style={{ width: `${r.topsis * 100}%`, height: "100%", background: RENK.stl, borderRadius: 3 }} />
                      </div>{sayi(r.topsis, 2)}
                    </div>
                  </td>
                  <td style={TD}>{sayi(r.gelir, 0)}</td><td style={TD}>{r.spof}</td><td style={TD}>{r.kesinti_sayisi}</td>
                  <td style={TD}>{sayi(r.kesinti_saat, 1)}</td><td style={TD}>{sayi(r.ort_backup_dk, 0)}</td><td style={TD}>{sayi(r.data3g_mb, 0)}</td><td style={TD}>{sayi(r.data4g_mb, 0)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}

// ---------------------------------------------------------------- 4) Deneyler
function Deneyler() {
  const [veri, setVeri] = useState(null);
  const [yenile, setYenile] = useState(0);
  useEffect(() => { authFetch(`${API}/analitik/deneyler`).then((r) => r.json()).then(setVeri).catch(() => setVeri({ hata: "Sunucuya bağlanılamadı" })); }, [yenile]);
  // gürültü testi arka planda çalışıyorsa 15 sn'de bir durumu yokla; bitince sonuçlar kendiliğinden yenilenir
  const calisiyor = !!veri?.durum?.gurultu?.calisiyor;
  useEffect(() => {
    if (!calisiyor) return undefined;
    const t = setTimeout(() => setYenile((x) => x + 1), 15000);
    return () => clearTimeout(t);
  }, [calisiyor, veri]);
  const admin = (() => { try { return JSON.parse(localStorage.getItem("kullanici") || "{}").rol === "admin"; } catch (e) { return false; } })();
  if (!veri) return <Yukleniyor />;
  if (veri.hata && !veri.durum) return <Hata veri={veri} />;
  const dg = veri.durum?.gurultu;
  const durumBandi = dg && (
    <div style={{ ...KUTU, display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap",
      background: dg.calisiyor ? "#EFF6FF" : dg.guncel ? "#F0FDF4" : "#FFFBEB", borderColor: dg.calisiyor ? "#BFDBFE" : dg.guncel ? "#BBF7D0" : "#FDE68A" }}>
      <div style={{ fontSize: 13, lineHeight: 1.5 }}>
        {dg.calisiyor
          ? <><b>Gürültü testi güncel veriyle yeniden çalışıyor</b> · %{Math.round((dg.ilerleme || 0) * 100)} · başladı {dg.basladi}. Bitince sonuçlar burada kendiliğinden yenilenir (birkaç dakika sürer).</>
          : dg.guncel
            ? <><b>Gürültü testi güncel</b> · son çalışma {veri.gurultu?.olusturma || "—"} · kesinti verisi değişince kendiliğinden yeniden çalışır.</>
            : <><b>Kesinti verisi değişti</b>, gürültü testi sırada.{dg.hata ? ` Son deneme hata verdi: ${dg.hata}` : ""}</>}
        <div style={{ color: "#64748B", fontSize: 12 }}>Performans ölçümü (yükleme süreleri) makineye ve ağa bağlı olduğu için veriyle değişmez; Cloud Shell'den elle çalıştırılır.</div>
      </div>
      {admin && !dg.calisiyor && (
        <button type="button" onClick={async () => { await authFetch(`${API}/analitik/deneyler/yenile`, { method: "POST" }); setYenile((x) => x + 1); }}
          style={{ height: 34, padding: "0 14px", borderRadius: 8, border: "1px solid #CBD5E1", background: "#fff", fontWeight: 600, fontSize: 12.5, cursor: "pointer" }}>Şimdi yeniden çalıştır</button>
      )}
    </div>
  );
  const g = veri.gurultu, p = veri.performans_gercek;
  const gs = g?.sonuclar || [];
  const ilk = gs[0] || {}, son = gs[gs.length - 1] || {};
  const kayip = (a, b) => (a ? (a - b) / a : 0);
  const rfKayip = kayip(ilk.rf_f1, son.rf_f1), lrKayip = kayip(ilk.lr_f1, son.lr_f1), kuralKayip = kayip(ilk.kural_f1, son.kural_f1);
  const sure = (sn) => (sn == null ? "-" : sn >= 120 ? `${sayi(sn / 60, 1)} dakika` : `${sayi(sn, sn < 1 ? 2 : 1)} saniye`);
  const algIlk = p?.algoritmalar?.[0], algSon = p?.algoritmalar?.[p.algoritmalar.length - 1];
  return (
    <>
      {durumBandi}
      {g && (
        <>
          <Ozet baslik="Gürültü testi: veri hatalı olursa sistem ne kadar dayanır?" maddeler={[
            { seviye: "bilgi", metin: <>Gerçek hayatta kayıtlarda hata olur (mains alarmı gelmez, saat kayar, kesinti yanlış sebeple girilir, sahte anlık alarm düşer). Bu test geçmiş kayıtların <b>%0'dan %30'a kadarını bilerek bozup</b> akü tahmininin başarısının nasıl değiştiğini ölçüyor.</> },
            { seviye: rfKayip <= 0.15 ? "iyi" : rfKayip <= 0.3 ? "orta" : "zayif", metin: <>Random Forest: hatasız veride F1 <b>{f2(ilk.rf_f1)}</b>, kayıtların %30'u hatalıyken <b>{f2(son.rf_f1)}</b> → başarısında yalnızca <b>%{sayi(rfKayip * 100, 0)}</b> düşüş var. {rfKayip <= 0.15 ? "Kirli veriye karşı dayanıklı." : ""}</> },
            { seviye: lrKayip <= 0.15 ? "iyi" : lrKayip <= 0.3 ? "orta" : "zayif", metin: <>Lojistik Regresyon daha hassas: F1 {f2(ilk.lr_f1)} → {f2(son.lr_f1)} (%{sayi(lrKayip * 100, 0)} kayıp).</> },
            { seviye: "bilgi", metin: <>Mevcut kural tabanlı yöntem hemen hemen sabit kalıyor ({f2(ilk.kural_f1)} → {f2(son.kural_f1)}, %{sayi(Math.abs(kuralKayip) * 100, 0)} {kuralKayip >= 0 ? "kayıp" : "artış"}); basit kurallar gürültüden az etkilenir ama başarısı Random Forest'ın altında kalır.</> },
            (() => {
              const geride = gs.filter((x) => x.rf_f1 < x.kural_f1);
              const ustun = gs.length - geride.length;
              return { seviye: geride.length === 0 ? "iyi" : geride.length <= 2 ? "orta" : "zayif",
                metin: geride.length === 0
                  ? <>Sonuç: test edilen tüm hata oranlarında Random Forest bugünkü kuraldan <b>daha başarılı</b>.</>
                  : <>Sonuç: {gs.length} hata oranının <b>{ustun} tanesinde</b> Random Forest kuraldan daha başarılı; {geride.map((x) => `%${Math.round(x.hata_orani * 100)}`).join(", ")} hata oranında kural az farkla öne geçiyor. Veri çok kirlendikçe iki yöntem birbirine yaklaşıyor.</> };
            })(),
          ]} />
          <div style={KUTU}>
            <div style={BASLIK}>Hatalı kayıt oranına göre başarı (F1)</div>
            <div style={ACIKLAMA}>Çizgi ne kadar yatay kalırsa yöntem o kadar dayanıklı. Yukarıda olmak daha başarılı demek. Her nokta {g.tekrar} tekrarın ortalaması.</div>
            <Lejant ogeler={[["Kural tabanlı (bugünkü)", RENK.kural], ["Lojistik Regresyon", RENK.lr], ["Random Forest", RENK.rf]]} />
            <CizgiGrafik xEtiket="Hatalı kayıt oranı (%)" yEtiket="F1 (genel başarı)" xTikler={gs.map((s) => s.hata_orani * 100)}
              xBicim={(v) => `%${Math.round(v)}`} yBicim={(v) => sayi(v, 2)}
              seriler={[["kural", RENK.kural], ["lr", RENK.lr], ["rf", RENK.rf]].map(([k, renk]) => ({
                ad: k, renk, nokta: true, kalin: 2, noktalar: gs.map((s) => ({ x: s.hata_orani * 100, y: s[`${k}_f1`] })) }))} />
            <table style={{ width: "100%", borderCollapse: "collapse", marginTop: 8 }}>
              <thead><tr>{["Hatalı kayıt", "Kural F1", "Lojistik Regresyon F1", "Random Forest F1"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
              <tbody>
                {gs.map((s) => (
                  <tr key={s.hata_orani}>
                    <td style={TD}>%{sayi(s.hata_orani * 100, 0)}</td>
                    <td style={TD}><SkorHucre v={s.kural_f1} /> <span style={{ color: "#94A3B8" }}>± {f2(s.kural_std)}</span></td>
                    <td style={TD}><SkorHucre v={s.lr_f1} /> <span style={{ color: "#94A3B8" }}>± {f2(s.lr_std)}</span></td>
                    <td style={TD}><SkorHucre v={s.rf_f1} /> <span style={{ color: "#94A3B8" }}>± {f2(s.rf_std)}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div style={{ ...ACIKLAMA, marginTop: 8, marginBottom: 0 }}>"±" değeri tekrarlar arasındaki oynamadır; küçükse sonuç kararlıdır.</div>
          </div>
        </>
      )}
      {veri.ml_pencere && (
        <div style={KUTU}>
          <div style={BASLIK}>Akü modeli: geçmiş penceresi karşılaştırması</div>
          <div style={ACIKLAMA}>{veri.ml_pencere.aciklama}</div>
          <table style={{ width: "100%", borderCollapse: "collapse", marginTop: 8 }}>
            <thead><tr>{["Test başlangıcı", "Tanım", "RF F1", "RF isabet", "RF yakalama", "RF AUC", "Kural F1"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
            <tbody>
              {veri.ml_pencere.sonuclar.map((r, i) => (
                <tr key={i} style={{ background: r.secilen ? "#F0F7FC" : undefined }}>
                  <td style={TD}>{r.test}</td><td style={{ ...TD, fontWeight: r.secilen ? 700 : 400 }}>{r.tanim}{r.secilen ? " ✓" : ""}</td>
                  <td style={TD}><SkorHucre v={r.rf_f1} /></td><td style={TD}>{f2(r.rf_isabet)}</td><td style={TD}>{f2(r.rf_yakalama)}</td>
                  <td style={TD}>{f2(r.rf_auc)}</td><td style={TD}>{f2(r.kural_f1)}</td>
                </tr>))}
            </tbody>
          </table>
          <div style={{ ...ACIKLAMA, marginTop: 8, marginBottom: 0 }}>{veri.ml_pencere.sonuc}</div>
        </div>
      )}
      {!p && (
        <div style={{ ...KUTU, background: "#FFFBEB", borderColor: "#FDE68A" }}>
          <div style={BASLIK}>⏳ Performans ölçümü henüz canlı veritabanında yapılmadı</div>
          <div style={ACIKLAMA}>
            Yükleme süreleri gerçek proje dosyalarıyla ve canlı Supabase veritabanı üzerinde ölçülür (varsayım yok). Cloud Shell'de bir kez çalıştırın;
            sonuç bu sekmede otomatik görünür. Ölçüm geçici bir şemada yapılır, canlı verilere dokunmaz.
          </div>
          <pre style={{ background: "#1E293B", color: "#E2E8F0", padding: 10, borderRadius: 6, fontSize: 11, overflowX: "auto" }}>
{`cd ~/baz-istasyonu-kesinti-analiz/backend
pip3 install -q -r requirements.txt
DATABASE_URL='<Supabase bağlantı adresi>' python3 -m deneyler.gercek_yukleme_olcum`}
          </pre>
        </div>
      )}
      {p && (
        <>
          <Ozet baslik="Performans: sistem gerçek dosyalarla ne kadar hızlı?" maddeler={[
            { seviye: "bilgi", metin: <>Ölçüm <b>{p.ortam?.istemci}</b> üzerinden <b>{p.ortam?.veritabani}</b> veritabanına yapıldı. Sunucuya bir gidiş-dönüş (ölçülen) <b>{sayi(p.ortam?.rtt_ms, 1)} ms</b>. Dosyalar sistemin kendi örnek dosyaları, yazma işlemi sistemin kendi fonksiyonları; iki yöntem aynı SQL'i kullanıyor, tek fark satırların sunucuya paket hâlinde mi tek tek mi gittiği.</> },
            ...(p.yukleme || []).map((r) => ({ seviye: (r.hizlanma || 0) >= 2 ? "iyi" : "orta",
              metin: <><b>{r.test}</b> ({sayi(r.satir, 0)} satır): tek tek yazma <b>{sure(r.tek_tek_sn)}</b>, paketli yazma <b>{sure(r.paketli_sn)}</b> → <b>{sayi(r.hizlanma, 1)} kat hızlı</b>.{r.tek_tek_sn >= 300 ? " Tek tek yöntem Cloud Run'ın 5 dakikalık istek sınırını aşar; paketli yöntem sayesinde yükleme bu sınıra takılmıyor." : ""}</> })),
            algIlk && algSon && { seviye: "iyi", metin: <>Saha sayısı {algIlk.saha}'tan {algSon.saha}'e çıktığında akü modelinin hazırlık süresi {sayi(algIlk.aku_ml_veri_seti_sn, 1)} sn → {sayi(algSon.aku_ml_veri_seti_sn, 1)} sn; süre saha sayısıyla <b>yaklaşık doğrusal</b> artıyor. TOPSIS her durumda saniyenin çok altında.</> },
          ]} />
          <div style={KUTU}>
            <div style={BASLIK}>Gerçek dosya yükleme süreleri (ölçüm)</div>
            <div style={ACIKLAMA}>{p.aciklama} Ölçüm: {p.olusturma}. RTT min–maks: {sayi(p.ortam?.rtt_min_ms, 1)}–{sayi(p.ortam?.rtt_maks_ms, 1)} ms.</div>
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead><tr>{["Dosya", "Satır", "Excel okuma", "Tek tek yazma", "Paketli yazma", "Hızlanma"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
              <tbody>
                {(p.yukleme || []).map((r) => (
                  <tr key={r.test}>
                    <td style={{ ...TD, fontWeight: 600 }}>{r.test}</td><td style={TD}>{sayi(r.satir, 0)}</td>
                    <td style={TD}>{r.excel_okuma_sn == null ? "-" : sure(r.excel_okuma_sn)}</td>
                    <td style={{ ...TD, color: RENK.kirmizi }}>{sure(r.tek_tek_sn)}</td>
                    <td style={{ ...TD, color: "#166534", fontWeight: 600 }}>{sure(r.paketli_sn)}</td>
                    <td style={TD}><Rozet seviye={(r.hizlanma || 0) >= 2 ? "iyi" : "orta"} metin={`${sayi(r.hizlanma, 1)} kat`} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div style={KUTU}>
            <div style={BASLIK}>Analizlerin saha sayısı arttıkça süresi (gerçek kayıtlardan alt kümeler)</div>
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead><tr>{["Saha", "Kesinti satırı", "Akü modeli örnek", "Akü modeli hazırlık", "Akü modeli eğitim+test", "TOPSIS"].map((h) => <th key={h} style={TH}>{h}</th>)}</tr></thead>
              <tbody>
                {(p.algoritmalar || []).map((r) => (
                  <tr key={r.saha}>
                    <td style={TD}>{r.saha}</td><td style={TD}>{sayi(r.kesinti_satiri, 0)}</td><td style={TD}>{sayi(r.aku_ml_ornek, 0)}</td>
                    <td style={TD}>{sayi(r.aku_ml_veri_seti_sn, 1)} sn</td><td style={TD}>{sayi(r.aku_ml_egitim_test_sn, 1)} sn</td><td style={TD}>{sayi(r.topsis_sn, 3)} sn</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {p.kpi_anomali_sn != null && <div style={{ ...ACIKLAMA, marginTop: 8, marginBottom: 0 }}>KPI anomali tespiti ({p.kpi_gun_sayisi} gün): {sayi(p.kpi_anomali_sn, 2)} sn.</div>}
          </div>
        </>
      )}
    </>
  );
}

const SEKMELER = [["ml", "🔋 Akü Arıza Tahmini (ML)"], ["anomali", "📉 KPI Anomali Tespiti"], ["topsis", "🎯 Saha Önceliklendirme (AHP/TOPSIS)"], ["deney", "🧪 Deney Sonuçları"]];

export default function AkademikAnaliz({ hedefSaha }) {
  const [sekme, setSekme] = useState(hedefSaha ? "topsis" : "ml");
  // Saha kartındaki "Öncelik analizi" butonundan gelindiyse öncelik sekmesi açılır
  useEffect(() => { if (hedefSaha) setSekme("topsis"); }, [hedefSaha]);
  return (
    <div style={{ fontFamily: "Segoe UI, sans-serif" }}>
      <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 12 }}>
        {SEKMELER.map(([id, ad]) => (
          <button key={id} onClick={() => setSekme(id)} style={{ padding: "7px 14px", borderRadius: 6, fontSize: 12, cursor: "pointer",
            border: "1px solid #E2E8F0", background: sekme === id ? "#185FA5" : "#fff", color: sekme === id ? "#fff" : "#374151", fontWeight: sekme === id ? 600 : 400 }}>{ad}</button>
        ))}
      </div>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center", fontSize: 11, color: "#64748B", marginBottom: 16 }}>
        Renk rehberi:
        <Rozet seviye="iyi" metin="İyi / olumlu" /><Rozet seviye="orta" metin="Orta / dikkat" /><Rozet seviye="zayif" metin="Zayıf / olumsuz" /><Rozet seviye="bilgi" metin="Bilgi" />
        <span>· Başarı skorları 0–1 arasıdır; 1'e yaklaştıkça iyidir.</span>
      </div>
      {sekme === "ml" && <AkuML />}
      {sekme === "anomali" && <KpiAnomali />}
      {sekme === "topsis" && <Oncelik hedefSaha={hedefSaha?.site_id} />}
      {sekme === "deney" && <Deneyler />}
    </div>
  );
}
