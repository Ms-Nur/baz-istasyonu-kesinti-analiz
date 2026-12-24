// Akü Takip > Backup ihtiyaç analizi
// Saha yük dosyası (Saha ID, Şehir, Yük Akımı, Model Adı, Akü Kapasitesi) + enerji kesintileri:
// gitmesi gereken (teorik), gerçekleşen ve ihtiyaç duyulan backup; öneri (akü değişimi / kapasite artırımı / jeneratör).
import { useState, useEffect, useCallback, useMemo } from "react";

const authFetch = (url, options = {}) => {
  const token = localStorage.getItem("token");
  const headers = { Authorization: `Bearer ${token}` };
  if (!(options.body instanceof FormData)) headers["Content-Type"] = "application/json";
  return fetch(url, { ...options, headers: { ...headers, ...options.headers } });
};

const ONERI = {
  "Jeneratör": { fg: "#7F1D1D", bg: "#FDECEC" },
  "Akü değişimi": { fg: "#B91C1C", bg: "#FDECEC" },
  "Kapasite artırımı": { fg: "#B45309", bg: "#FEF3E2" },
  "Uyarı": { fg: "#92400E", bg: "#FEF9C3" },
  "İzle": { fg: "#1D4ED8", bg: "#E8EFFD" },
  "Yeterli": { fg: "#0F766E", bg: "#E6F4F1" },
};
const sayi = (v, d = 0) => (v == null ? "—" : Number(v).toLocaleString("tr-TR", { minimumFractionDigits: d, maximumFractionDigits: d }));

const kart = { background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: 18, display: "flex", flexDirection: "column", gap: 12, minWidth: 0 };
const baslik = { margin: 0, fontSize: 15, fontWeight: 600, color: "#0F172A" };
const alt = { margin: 0, fontSize: 12.5, color: "#556070", lineHeight: 1.5 };
const th = { textAlign: "left", fontSize: 11, fontWeight: 600, color: "#556070", textTransform: "uppercase", letterSpacing: ".04em", padding: "9px 10px", background: "#F8FAFC", borderBottom: "1px solid #E2E8F0", whiteSpace: "nowrap" };
const td = { padding: "8px 10px", borderBottom: "1px solid #EEF2F6", fontSize: 12.5, color: "#0F172A", verticalAlign: "top" };
const n = { textAlign: "right", fontVariantNumeric: "tabular-nums" };

function Etiket({ ad }) {
  const r = ONERI[ad] || ONERI["İzle"];
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 6, height: 22, padding: "0 9px", borderRadius: 999, background: r.bg, color: r.fg, fontSize: 12, fontWeight: 600, whiteSpace: "nowrap" }}>
      <span style={{ width: 6, height: 6, borderRadius: "50%", background: r.fg }} />{ad}
    </span>
  );
}

function Kutucuk({ etiket, deger, birim, alt: a, renk }) {
  return (
    <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "14px 16px", display: "flex", flexDirection: "column", gap: 6 }}>
      <span style={{ fontSize: 11.5, fontWeight: 600, color: "#556070", textTransform: "uppercase", letterSpacing: ".05em" }}>{etiket}</span>
      <span style={{ fontFamily: "'Space Grotesk', Inter, sans-serif", fontSize: 28, fontWeight: 600, color: renk || "#0F172A" }}>{deger}
        {birim && <span style={{ fontSize: 14, color: "#556070", marginLeft: 4 }}>{birim}</span>}</span>
      <span style={{ fontSize: 12, color: "#556070" }}>{a}</span>
    </div>
  );
}

function Matris({ m }) {
  if (!m) return null;
  const mx = Math.max(1, ...m.degerler.flat());
  const ton = (v) => {
    if (!v) return ["#F8FAFC", "#64748B"];
    const q = v / mx;
    return q > 0.75 ? ["#7F1D1D", "#fff"] : q > 0.5 ? ["#B91C1C", "#fff"] : q > 0.25 ? ["#F08A80", "#0F172A"] : ["#FBD5D0", "#0F172A"];
  };
  return (
    <div style={{ overflowX: "auto" }}>
      <table style={{ width: "100%", borderCollapse: "separate", borderSpacing: 2, minWidth: 520 }}>
        <thead><tr>
          <th style={{ ...th, background: "transparent", border: 0 }}>Açık (dk) ↓ · Backup (dk) →</th>
          {m.backup.map(b => <th key={b} style={{ ...th, background: "transparent", border: 0, textAlign: "center" }}>{b}</th>)}
        </tr></thead>
        <tbody>
          {m.acik.map((a, i) => (
            <tr key={a}>
              <th scope="row" style={{ ...td, fontWeight: 600, border: 0 }}>{a}</th>
              {m.degerler[i].map((v, j) => {
                const [bg, fg] = ton(v);
                return <td key={j} style={{ background: bg, color: fg, textAlign: "center", fontSize: 12.5, fontWeight: 600, padding: "9px 4px", borderRadius: 4 }}>{v}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Egri({ egri }) {
  if (!egri?.length) return null;
  const W = 620, H = 260, L = 48, R = 14, T = 12, B = 30;
  const X = i => L + i * (W - L - R) / (egri.length - 1);
  const Y = v => T + (1 - v / 100) * (H - T - B);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Ek backup ile önlenebilir kesinti oranı" style={{ display: "block", fontFamily: "Inter, sans-serif" }}>
      {[0, 25, 50, 75, 100].map(t => (
        <g key={t}><line x1={L} x2={W - R} y1={Y(t)} y2={Y(t)} stroke="#EEF2F6" /><text x={L - 8} y={Y(t) + 4} textAnchor="end" fontSize="11" fill="#556070">%{t}</text></g>
      ))}
      {egri.map((e, i) => <text key={i} x={X(i)} y={H - 10} textAnchor="middle" fontSize="11" fill="#556070">+{e.ek_dk}</text>)}
      <polyline points={egri.map((e, i) => `${X(i)},${Y(e.pay)}`).join(" ")} fill="none" stroke="#0369A1" strokeWidth="3" strokeLinejoin="round" />
      {egri.map((e, i) => <circle key={i} cx={X(i)} cy={Y(e.pay)} r="3.5" fill="#0369A1"><title>+{e.ek_dk} dk: %{sayi(e.pay, 1)}</title></circle>)}
    </svg>
  );
}

// Yöntem doğrulaması: geçmiş bir tarihte "o güne kadarki veriyle" ihtiyaç hesaplanır, sonraki 6 ayın gerçek olaylarıyla
// karşılaştırılır. Önceki yöntem (medyan + 30 dk) ile yeni yöntem (son 12 ay ağırlıklı P85/P90) yan yana.
function GeriTest() {
  const [v, setV] = useState(null);
  useEffect(() => { authFetch("/aku/ihtiyac-geri-test").then(r => r.json()).then(setV).catch(() => setV({ hata: "Sunucuya bağlanılamadı" })); }, []);
  if (!v) return <section style={kart}><h2 style={baslik}>Yöntem doğrulaması (geri test)</h2><p style={alt}>Hesaplanıyor…</p></section>;
  if (v.hata) return <section style={kart}><h2 style={baslik}>Yöntem doğrulaması (geri test)</h2><p style={{ ...alt, color: "#B91C1C" }}>{v.hata}</p></section>;
  const p = v.parametre || {};
  const tr = (t) => (t ? `${t.slice(8, 10)}.${t.slice(5, 7)}.${t.slice(0, 4)}` : "—");
  const yz = (x) => (x == null ? "—" : `%${String(x).replace(".", ",")}`);
  const sat = [
    ["Kapsama (aynı sahalar)", yz(v.ortak_kapsama?.eski), yz(v.ortak_kapsama?.yeni), `Sonraki 6 ayın olaylarında şebeke dönüşü ≤ tahmin edilen ihtiyaç oranı (${sayi(v.ortak_olay)} olay). Yeni yöntemin hedefi %${p.hedef_normal}–${p.hedef_kritik}.`],
    ["Kapsama (her yöntemin kendi sahaları)", yz(v.eski?.kapsama), yz(v.yeni?.kapsama), `Eski: ${sayi(v.eski?.olay)} olay · Yeni: ${sayi(v.yeni?.olay)} olay (yeni yöntem az veri / eski sahaları hesaba katmaz)`],
    ["Karar isabeti", yz(v.eski?.isabet), yz(v.yeni?.isabet), "“Kapasite yetersiz” denen sahaların sonraki 6 ayda gerçekten teorik dayanımı aşan kesinti yaşama oranı"],
    ["Yakalama", yz(v.eski?.yakalama), yz(v.yeni?.yakalama), "Sonraki 6 ayda teorik dayanımı aşan kesinti yaşayan sahaların önceden “yetersiz” denme oranı"],
    ["F1", v.eski?.f1 != null ? String(v.eski.f1).replace(".", ",") : "—", v.yeni?.f1 != null ? String(v.yeni.f1).replace(".", ",") : "—", "İsabet ve yakalamanın dengesi (1 en iyi)"],
    ["Medyan ihtiyaç", `${sayi(v.eski?.ort_ihtiyac)} dk`, `${sayi(v.yeni?.ort_ihtiyac)} dk`, "Tahminin büyüklüğü; kapsamayı artırmanın bedeli"],
  ];
  return (
    <section style={kart}>
      <div><h2 style={baslik}>Yöntem doğrulaması (geri test)</h2>
        <p style={alt}>Geçmişte {(p.kesimler_ay || []).join(", ")} ay önceki tarihlerde, o güne kadarki veriyle ihtiyaç hesaplandı; sonraki {p.test_ay} ayın gerçek olaylarıyla karşılaştırıldı. Gerçek olaylarda gün devreden kesinti tek olay sayıldı.</p></div>
      <div style={{ overflowX: "auto" }}>
        <table style={{ width: "100%", borderCollapse: "separate", borderSpacing: 0, minWidth: 760 }}>
          <thead><tr>
            <th style={th}>Ölçüt</th><th style={{ ...th, textAlign: "right" }}>Önceki yöntem<br /><span style={{ textTransform: "none", fontWeight: 400 }}>medyan + 30 dk · tüm geçmiş</span></th>
            <th style={{ ...th, textAlign: "right" }}>Yeni yöntem<br /><span style={{ textTransform: "none", fontWeight: 400 }}>son {p.pencere_ay} ay ağırlıklı P{p.hedef_normal}/P{p.hedef_kritik}</span></th><th style={th}>Ne demek</th>
          </tr></thead>
          <tbody>{sat.map(([a, e, y, d]) => (
            <tr key={a}><td style={{ ...td, fontWeight: 600 }}>{a}</td><td style={{ ...td, ...n }}>{e}</td><td style={{ ...td, ...n, fontWeight: 700, color: "#0369A1" }}>{y}</td><td style={{ ...td, color: "#334155" }}>{d}</td></tr>))}
          </tbody>
        </table>
      </div>
      <div style={{ overflowX: "auto" }}>
        <table style={{ width: "100%", borderCollapse: "separate", borderSpacing: 0, minWidth: 620 }}>
          <thead><tr>{["Kesim tarihi", "Test dönemi", "Önceki: saha · olay · kapsama", "Yeni: saha · olay · kapsama"].map(b => <th key={b} style={th}>{b}</th>)}</tr></thead>
          <tbody>{(v.donemler || []).map(d => (
            <tr key={d.kesim}><td style={td}>{tr(d.kesim)}</td><td style={td}>{tr(d.kesim)} – {tr(d.test_bitis)}</td>
              <td style={td}>{sayi(d.eski?.saha)} · {sayi(d.eski?.olay)} · {yz(d.eski?.kapsama)}</td>
              <td style={td}>{sayi(d.yeni?.saha)} · {sayi(d.yeni?.olay)} · {yz(d.yeni?.kapsama)}</td></tr>))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default function BackupIhtiyac({ rol }) {
  const [durum, setDurum] = useState(null);
  const [veri, setVeri] = useState(null);
  const [yukleniyor, setYukleniyor] = useState(false);
  const [il, setIl] = useState("");
  const [filtre, setFiltre] = useState("Tümü");
  const [ara, setAra] = useState("");
  const [goster, setGoster] = useState(50);
  const [dosya, setDosya] = useState(null);
  const [inputKey, setInputKey] = useState(0);
  const [mesaj, setMesaj] = useState("");
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const yetkili = rol === "yetkili" || rol === "admin";

  const getir = useCallback(async () => {
    setYukleniyor(true);
    try {
      const d = await (await authFetch("/aku/yuk-durum")).json();
      setDurum(d);
      const r = await (await authFetch(`/aku/backup-ihtiyac${il ? `?il=${encodeURIComponent(il)}` : ""}`)).json();
      setVeri(r);
    } catch (e) { setVeri({ hata: String(e) }); }
    setYukleniyor(false);
  }, [il]);
  useEffect(() => { getir(); }, [getir]);

  const yukle = async () => {
    if (!dosya) return;
    setGonderiliyor(true); setMesaj("");
    const fd = new FormData(); fd.append("yuk_dosya", dosya);
    try {
      const r = await (await authFetch("/aku/yuk-yukle", { method: "POST", body: fd })).json();
      setMesaj(r.basarili ? `✓ Başarılı — İşlenen: ${r.islenen} · Eklenen: ${r.eklenen} · Güncellenen: ${r.guncellenen} (${r.dosya})` : `✗ ${r.hata}`);
      if (r.basarili) { setDosya(null); setInputKey(k => k + 1); getir(); }
    } catch (e) { setMesaj(`✗ ${e}`); }
    setGonderiliyor(false);
  };

  const iller = useMemo(() => ["İL-A", "İL-B", "İL-C", "İL-D"], []);
  const satirlar = useMemo(() => (veri?.satirlar || []).filter(s =>
    (filtre === "Tümü" || s.oneri === filtre) && (!ara || s.site_id.includes(ara.trim().toUpperCase()))), [veri, filtre, ara]);
  const p = veri?.parametre || { kullanilabilir: 0.8, saglik_esik: 0.6, pay_dk: 30, modul_ah: 100, jen_ah: 400 };
  const sy = veri?.sayac || {};

  const excelIndir = () => {
    const bas = ["Saha", "İl", "Model", "Yük (A)", "Kapasite (Ah)", "Teorik (dk)", "Gerçekleşen (dk)", "Sağlık %", "İhtiyaç (dk)", "İhtiyaç dayanağı", "Kritik (SPOF/yüksek gelir)", "Backup eğilimi", "Son olayda dönüş (dk)", "Gereken ek süre (dk)", "Eksik Ah", "Öneri", "Detay"];
    const csv = [bas, ...satirlar.map(s => [s.site_id, s.il, s.model, s.yuk_akim, s.aku_kapasite, s.teorik, s.gercek, s.saglik, s.ihtiyac, s.dayanak, s.kritik ? "Evet" : "Hayır", s.egilim || "", s.son_donus, s.ek_sure, s.eksik_ah, s.oneri, s.detay])]
      .map(r => r.map(x => `"${String(x ?? "").replace(/"/g, '""')}"`).join(";")).join("\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\ufeff" + csv], { type: "text/csv;charset=utf-8" }));
    a.download = `Backup_ihtiyac_${il || "tum"}.csv`; a.click();
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16, fontFamily: "Inter, system-ui, sans-serif" }}>
      {/* Yük dosyası */}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center", justifyContent: "space-between", background: "#F0F7FC", border: "1px solid #CFE3F2", borderRadius: 12, padding: "12px 14px" }}>
        <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
          <span style={{ fontSize: 13, fontWeight: 700, color: "#0C4A6E" }}>Saha yük dosyası</span>
          <span style={{ fontSize: 12.5, color: "#334155" }}>
            {durum?.saha ? `${sayi(durum.saha)} saha · son güncelleme ${String(durum.son_guncelleme || "").slice(0, 16)}` : "Henüz yüklenmedi"}
            {" · "}Kolonlar: Saha ID, Şehir, Yük Akımı (A), Model Adı, Akü Kapasitesi (Ah)
          </span>
          {mesaj && <span style={{ fontSize: 12.5, fontWeight: 600, color: mesaj.startsWith("✓") ? "#0F766E" : "#B91C1C" }}>{mesaj}</span>}
        </div>
        {yetkili && (
          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
            <input key={inputKey} type="file" accept=".xlsx,.xls" aria-label="Yük dosyası seç" onChange={e => setDosya(e.target.files?.[0] || null)} style={{ fontSize: 12 }} />
            <button type="button" onClick={yukle} disabled={!dosya || gonderiliyor}
              style={{ height: 38, padding: "0 16px", borderRadius: 8, border: 0, background: dosya ? "#0369A1" : "#94A3B8", color: "#fff", fontWeight: 600, fontSize: 13, cursor: dosya ? "pointer" : "default" }}>
              {gonderiliyor ? "Yükleniyor..." : "Yük dosyası yükle"}
            </button>
          </div>
        )}
      </div>

      {yukleniyor && !veri ? <div style={{ color: "#94A3B8", fontSize: 13 }}>Yükleniyor...</div>
        : veri?.hata ? <div style={{ ...kart, color: "#7B4000", background: "#FFFBEB", borderColor: "#FCD34D" }}>{veri.hata}</div>
        : veri && (
        <>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 12 }}>
            <Kutucuk etiket="Akü değişimi" deger={sayi(sy["Akü değişimi"])} birim="saha" alt={`Sağlık %${Math.round(p.saglik_esik * 100)} altı`} renk="#B91C1C" />
            <Kutucuk etiket="Kapasite artırımı" deger={sayi(sy["Kapasite artırımı"])} birim="saha" alt="Teorik backup ihtiyacın altında" renk="#B45309" />
            <Kutucuk etiket="Jeneratör" deger={sayi(sy["Jeneratör"])} birim="saha" alt={`Eksik > ${p.jen_ah} Ah`} renk="#7F1D1D" />
            <Kutucuk etiket="Uyarı (az olay)" deger={sayi(sy["Uyarı"])} birim="saha" alt={`Son ${p.pencere_ay || 12} ayda ≤${p.az_olay || 2} olay, son 1 ayda kesinti var`} renk="#92400E" />
            <Kutucuk etiket="İzle" deger={sayi(sy["İzle"])} birim="saha" alt="Kapasite yeterli, gerçekleşen ihtiyacın altında" renk="#1D4ED8" />
            <Kutucuk etiket="Yeterli" deger={sayi(sy["Yeterli"])} birim="saha" alt="Gerçekleşen backup ihtiyacı karşılıyor" renk="#0F766E" />
            <Kutucuk etiket="Medyan akü sağlığı" deger={veri.medyan_saglik != null ? `%${veri.medyan_saglik}` : "—"} alt="Gerçekleşen ÷ teorik" />
          </div>

          <section style={kart}>
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "flex-start" }}>
              <div><h2 style={baslik}>Backup ihtiyaç analizi</h2>
                <p style={alt}>Yük dosyası + enerji kesintileri (geçiş noktası ve smallcell hariç). Sadece enerji kesintisi yaşamış ve yük bilgisi olan sahalar.</p></div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                <select aria-label="İl" value={il} onChange={e => setIl(e.target.value)} style={{ height: 36, borderRadius: 8, border: "1px solid #CBD5E1", padding: "0 10px", fontSize: 13 }}>
                  <option value="">Tüm iller</option>{iller.map(x => <option key={x} value={x}>{x}</option>)}
                </select>
                <input aria-label="Saha ara" placeholder="Saha ara" value={ara} onChange={e => setAra(e.target.value)} style={{ height: 36, width: 130, borderRadius: 8, border: "1px solid #CBD5E1", padding: "0 10px", fontSize: 13 }} />
                <button type="button" onClick={excelIndir} style={{ height: 36, padding: "0 12px", borderRadius: 8, border: "1px solid #CBD5E1", background: "#fff", fontSize: 12.5, fontWeight: 500, cursor: "pointer" }}>Excel (CSV) indir</button>
              </div>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))", gap: 10, fontSize: 12.5, lineHeight: 1.5 }}>
              {[["Gitmesi gereken (teorik)", `Akü kapasitesi (Ah) × ${String(p.kullanilabilir).replace(".", ",")} ÷ yük akımı (A) × 60. Ah ÷ A = saat; × 60 dakikaya çevirir. ${String(p.kullanilabilir).replace(".", ",")}: akü tamamen boşaltılamaz (düşük gerilim kesmesi, sıcaklık, yaşlanma), kullanılabilir kapasite ~%${Math.round(p.kullanilabilir * 100)}.`],
                ["Gerçekleşen (akünün gerçek dayanımı)", "Son 12 aydaki, akünün bittiği son 3 olayın backup ortalaması; önceki olaylara göre %20’den fazla düşüşse “düşüş eğilimi” yazar"],
                ["İhtiyaç", `Olay = backup + sahanın kesik kaldığı süre; gün devreden kesinti (23:59 → ertesi gün 00:00) tek olay. Son ${p.pencere_ay || 12} ayın olaylarında ağırlıklı yüzdelik: SPOF veya gelir > ${sayi((p.yuksek_gelir || 5000000) / 1e6)} M sahada P${p.hedef_kritik || 95}, diğerlerinde P${p.hedef_normal || 90} (olayların bu kadarı karşılansın). Ağırlık: son 6 ay ×2, sahanın son kesintisinden geriye 3 ay ×3, diğer ×1. Son 12 ayda ≤${p.az_olay || 2} olay: son 1 ayda kesinti varsa ortalama alınır ve “Uyarı” olur, yoksa hesaba girmez.`],
                ["Akü sağlığı", `Gerçekleşen ÷ teorik. %${Math.round(p.saglik_esik * 100)} altı → önce akü değişimi`]].map(([a, b]) => (
                <div key={a} style={{ background: "#F8FAFC", border: "1px solid #E2E8F0", borderRadius: 10, padding: 10 }}><b style={{ color: "#0369A1" }}>{a}</b><br />{b}</div>
              ))}
            </div>
            <p style={{ ...alt, color: "#334155" }}>
              <b>Öneri kuralı:</b> az olaylı saha → <b>uyarı</b> (kritik öncelik verilmez) · sağlık &lt; %{Math.round(p.saglik_esik * 100)} → <b>akü değişimi</b> · teorik &lt; ihtiyaç → <b>kapasite artırımı</b> (eksik Ah = ek süre ÷ 60 × A ÷ {String(p.kullanilabilir).replace(".", ",")}, {p.modul_ah} Ah modüle yuvarlanır) · eksik &gt; {p.jen_ah} Ah → <b>jeneratör</b> · teorik yeterli ama gerçekleşen düşük → <b>izle</b>.
            </p>
            <div role="group" style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {["Tümü", "Akü değişimi", "Kapasite artırımı", "Jeneratör", "Uyarı", "İzle", "Yeterli"].map(f => (
                <button key={f} type="button" onClick={() => { setFiltre(f); setGoster(50); }}
                  style={{ height: 32, padding: "0 12px", borderRadius: 999, border: `1px solid ${filtre === f ? "#0369A1" : "#CBD5E1"}`, background: filtre === f ? "#0369A1" : "#fff", color: filtre === f ? "#fff" : "#334155", fontSize: 12.5, fontWeight: 600, cursor: "pointer" }}>
                  {f}{f !== "Tümü" && sy[f] != null ? ` (${sy[f]})` : ""}
                </button>
              ))}
            </div>
            <div style={{ overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "separate", borderSpacing: 0, minWidth: 1100 }}>
                <thead><tr>
                  {[["Saha"], ["İl"], ["Model"], ["Yük (A)", 1], ["Kapasite (Ah)", 1], ["Teorik (dk)", 1], ["Gerçekleşen (dk)", 1], ["Sağlık", 1], ["İhtiyaç (dk)", 1], ["Gereken ek süre", 1], ["Öneri"]].map(([b, r]) => (
                    <th key={b} scope="col" style={{ ...th, ...(r ? { textAlign: "right" } : {}) }}>{b}</th>))}
                </tr></thead>
                <tbody>
                  {satirlar.length === 0 && (
                    <tr><td colSpan={11} style={{ ...td, color: "#556070", padding: "16px 10px" }}>
                      Bu kategoride saha yok.{(filtre === "Yeterli" || filtre === "Jeneratör") && " Analiz yalnızca enerji kesintisi yaşamış sahaları kapsadığı için (bu sahalarda akü zaten bir kez yetmemiş) “Yeterli” az çıkar; jeneratör ise eksik kapasite " + p.jen_ah + " Ah’i geçince önerilir."}
                    </td></tr>)}
                  {satirlar.slice(0, goster).map(s => (
                    <tr key={s.site_id}>
                      <td style={{ ...td, fontWeight: 700 }}>{s.site_id}</td>
                      <td style={td}>{s.il}</td>
                      <td style={{ ...td, color: "#334155" }}>{s.model}</td>
                      <td style={{ ...td, ...n }}>{sayi(s.yuk_akim, 1)}</td>
                      <td style={{ ...td, ...n }}>{sayi(s.aku_kapasite)}</td>
                      <td style={{ ...td, ...n }}>{sayi(s.teorik)}</td>
                      <td style={{ ...td, ...n, fontWeight: 700 }}>{sayi(s.gercek)}</td>
                      <td style={{ ...td, ...n, fontWeight: 700, color: s.saglik < 60 ? "#B91C1C" : s.saglik < 80 ? "#B45309" : "#0F766E" }}>%{s.saglik}</td>
                      <td style={{ ...td, ...n }} title={`${s.dayanak || ""} · son olayda dönüş ${s.son_donus ?? "—"} dk${s.gun_devri ? ` · ${s.gun_devri} gün devreden olay tek sayıldı` : ""}${s.egilim ? ` · backup eğilimi: ${s.egilim}` : ""}`}>
                        {sayi(s.ihtiyac)}
                        <div style={{ fontSize: 10.5, color: "#556070", fontWeight: 400, whiteSpace: "nowrap" }}>
                          {s.oneri === "Uyarı" ? `ort. · ${s.olay_pencere} olay` : `P${s.hedef} · ${s.olay_pencere} olay`}{s.kritik ? " · kritik" : ""}
                        </div>
                      </td>
                      <td style={{ ...td, ...n, fontWeight: 700 }}>{s.ek_sure ? `+${sayi(s.ek_sure)} dk` : "—"}</td>
                      <td style={td}><div style={{ display: "flex", flexDirection: "column", gap: 4, alignItems: "flex-start" }}><Etiket ad={s.oneri} /><span style={{ fontSize: 12, color: "#334155" }}>{s.detay}</span></div></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: 12.5, color: "#556070" }}>
              <span>{sayi(Math.min(goster, satirlar.length))} / {sayi(satirlar.length)} saha{veri.dislanan ? ` · ${sayi(veri.dislanan)} saha son ${p.pencere_ay || 12} ayda ≤${p.az_olay || 2} olay ve son 1 ayda kesinti olmadığı için hesaba katılmadı` : ""}{veri.birlesen ? ` · ${sayi(veri.birlesen)} gün devri satırı önceki günle tek olay sayıldı` : ""}</span>
              {goster < satirlar.length && <button type="button" onClick={() => setGoster(g => g + 50)} style={{ height: 34, padding: "0 12px", borderRadius: 8, border: "1px solid #CBD5E1", background: "#fff", cursor: "pointer", fontSize: 12.5 }}>50 saha daha göster</button>}
            </div>
          </section>

          <div style={{ display: "flex", flexWrap: "wrap", gap: 16, alignItems: "flex-start" }}>
            <section style={{ ...kart, flex: "64 1 620px" }}>
              <div><h2 style={baslik}>Akü yetmeyen olaylar · backup × açık</h2>
                <p style={alt}>Hücre: o backup aralığında akü bitip, şebeke gelene kadar o kadar dakika kesik kalınan olay sayısı (toplam {sayi(veri.matris?.olay)} olay). Açık = şebeke dönüşü − backup.</p></div>
              <Matris m={veri.matris} />
            </section>
            <section style={{ ...kart, flex: "56 1 520px" }}>
              <div><h2 style={baslik}>Ek backup → önlenebilir kesinti</h2>
                <p style={alt}>Akü X dakika daha dayansaydı, yaşanan kesintilerin yüzde kaçı hiç olmazdı (yatay: eklenen dk).</p></div>
              <Egri egri={veri.egri} />
              <p style={alt}>Ör. 4 × 100 Ah lityum modül, 40 A yükte yaklaşık +8 saat sağlar (0,8 kullanılabilir kapasiteyle).</p>
            </section>
          </div>
          <GeriTest />
        </>
      )}
    </div>
  );
}
