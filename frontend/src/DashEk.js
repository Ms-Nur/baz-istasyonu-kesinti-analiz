// Analiz Dashboard > Genel Bakış: ek analizler
// Saat × gün (başlangıç / devam eden), MTTR-MTBF, kesinti süresi kutu grafiği, Pareto + en çok kesilen sahalar.
// Ayrıca Cluster Analizi'ndeki "Yıllara göre üst kategori" için dumbbell görünümü (UstKategoriDumbbell).
import { useState, useEffect, useRef } from "react";

const authFetch = (url) => fetch(url, { headers: { Authorization: `Bearer ${localStorage.getItem("token")}` } });
let donemEtiketi = "";
const sayi = (v, d = 0) => (v == null ? "—" : Number(v).toLocaleString("tr-TR", { minimumFractionDigits: d, maximumFractionDigits: d }));

// Kök sebep renkleri: bütün ekranlarda sabit
export const KOK_RENK = { "Enerji": "#0369A1", "HW": "#2563EB", "HW Diğer": "#7C3AED", "Transmisyon": "#0F766E", "Sıcaklık": "#EA580C", "Fiber": "#64748B", "Diğer": "#94A3B8" };

const kart = { background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: 18, display: "flex", flexDirection: "column", gap: 12, minWidth: 0 };
const baslikS = { margin: 0, fontSize: 15, fontWeight: 600, color: "#0F172A" };
const altS = { margin: 0, fontSize: 12.5, color: "#556070", lineHeight: 1.5 };
const th = { textAlign: "left", fontSize: 11, fontWeight: 600, color: "#556070", textTransform: "uppercase", letterSpacing: ".04em", padding: "9px 10px", background: "#F8FAFC", borderBottom: "1px solid #E2E8F0", whiteSpace: "nowrap" };
const td = { padding: "8px 10px", borderBottom: "1px solid #EEF2F6", fontSize: 12.5, color: "#0F172A" };
const nr = { textAlign: "right", fontVariantNumeric: "tabular-nums" };

function Seg({ secenekler, deger, onSec }) {
  return (
    <div role="group" style={{ display: "flex", padding: 3, background: "#E8ECF2", borderRadius: 9, gap: 2 }}>
      {secenekler.map(([k, l]) => (
        <button key={k} type="button" onClick={() => onSec(k)}
          style={{ height: 30, padding: "0 12px", border: 0, borderRadius: 7, fontSize: 12.5, fontWeight: 600, cursor: "pointer",
            background: deger === k ? "#fff" : "transparent", color: deger === k ? "#0F172A" : "#556070", boxShadow: deger === k ? "0 1px 2px rgba(15,23,42,.12)" : "none" }}>{l}</button>
      ))}
    </div>
  );
}

function PngBtn({ onClick, mesgul }) {
  return <button type="button" onClick={onClick} disabled={mesgul}
    style={{ height: 32, padding: "0 12px", borderRadius: 8, border: "1px solid #CBD5E1", background: "#fff", fontSize: 12, cursor: "pointer" }}>{mesgul ? "..." : "📷 PNG"}</button>;
}

// PNG çıktısında filtre, dönem ve tarih görünsün diye her kartın altına eklenen damga
export function Damga({ metin }) {
  const bugun = new Date().toLocaleString("tr-TR", { dateStyle: "short", timeStyle: "short" });
  return (
    <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8, borderTop: "1px dashed #CBD5E1", paddingTop: 6, fontSize: 11, color: "#556070" }}>
      <span>{metin} · indirildi {bugun}</span><span style={{ fontWeight: 700, color: "#0369A1" }}>Şebeke Nabzı</span>
    </div>
  );
}

function Kart({ baslik, alt, sag, children, refEl }) {
  return (
    <section ref={refEl} style={kart}>
      <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "flex-start" }}>
        <div><h3 style={baslikS}>{baslik}</h3>{alt && <p style={altS}>{alt}</p>}</div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>{sag}</div>
      </div>
      {children}
    </section>
  );
}

function useVeri(url) {
  const [v, setV] = useState(null);
  useEffect(() => {
    let iptal = false;
    setV(null);
    authFetch(url).then(r => r.json()).then(d => { if (!iptal) setV(d); }).catch(e => { if (!iptal) setV({ hata: String(e) }); });
    return () => { iptal = true; };
  }, [url]);
  return v;
}

const Yukleniyor = ({ v }) => !v ? <div style={{ color: "#94A3B8", fontSize: 12 }}>Yükleniyor...</div> : v.hata ? <div style={{ color: "#9B1C1C", fontSize: 12 }}>Hata: {v.hata}</div> : null;

function SaatGun({ q, png, mesgul }) {
  const [mod, setMod] = useState("baslangic");
  const [kapsam, setKapsam] = useState("enerji");
  const v = useVeri(`/dashboard/saat-gun?${q}&mod=${mod}&kapsam=${kapsam}`);
  const ref = useRef(null);
  const mx = v?.matris ? Math.max(1, ...v.matris.flat()) : 1;
  const ton = (x) => { const r = x / mx; return r > .8 ? ["#0B4A75", "#fff"] : r > .6 ? ["#1F6FA6", "#fff"] : r > .4 ? ["#6FA9D2", "#0F172A"] : r > .2 ? ["#B9D6EC", "#0F172A"] : ["#E6F0F8", "#0F172A"]; };
  return (
    <Kart refEl={ref} baslik="Kesinti yoğunluğu · saat × gün"
      alt={mod === "baslangic" ? "Başlangıç: her kesinti yalnızca başladığı 3 saatlik dilime sayılır." : "Devam eden: kesinti sürdüğü her dilime sayılır (07:00–17:00 → 06–09, 09–12, 12–15, 15–18). Hücre = o dilimde kesik olan saha sayısı."}
      sag={<><Seg secenekler={[["baslangic", "Başlangıç"], ["devam", "Devam eden"]]} deger={mod} onSec={setMod} />
        <Seg secenekler={[["enerji", "Enerji"], ["tumu", "Tümü"]]} deger={kapsam} onSec={setKapsam} />
        <PngBtn onClick={() => png(ref, `Saat_gun_${mod}.png`, "saatgun")} mesgul={mesgul === "saatgun"} /></>}>
      <Yukleniyor v={v} />
      {v?.matris && (
        <>
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "separate", borderSpacing: 2, minWidth: 520 }}>
              <thead><tr><th style={{ ...th, background: "transparent", border: 0 }}>Gün</th>
                {v.dilimler.map(d => <th key={d} style={{ ...th, background: "transparent", border: 0, textAlign: "center" }}>{d}</th>)}</tr></thead>
              <tbody>{v.gunler.map((g, i) => (
                <tr key={g}><th scope="row" style={{ ...td, fontWeight: 600, border: 0 }}>{g}</th>
                  {v.matris[i].map((x, j) => { const [bg, fg] = ton(x); return <td key={j} style={{ background: bg, color: fg, textAlign: "center", fontSize: 12, fontWeight: 600, padding: "8px 4px", borderRadius: 4 }}>{x}</td>; })}</tr>
              ))}</tbody>
            </table>
          </div>
          <p style={{ ...altS, color: "#334155" }}>
            <b>Okuma:</b> {mod === "baslangic" ? "Başlangıçların" : "Kesik saha-dilimlerinin"} %{sayi(v.yogun_pay, 1)}’i {v.yogun_aralik} arasında.
            Hafta sonu akşamları (15–24) hafta içine göre {v.haftasonu_aksam_fark >= 0 ? "%" + sayi(v.haftasonu_aksam_fark, 0) + " daha fazla" : "%" + sayi(-v.haftasonu_aksam_fark, 0) + " daha az"}.
          </p>
          <Damga metin={`${donemEtiketi} · ${mod === "baslangic" ? "başlangıç" : "devam eden"} · ${kapsam === "enerji" ? "enerji" : "tüm kesintiler"}`} />
        </>
      )}
    </Kart>
  );
}

function MttrMtbf({ q, png, mesgul }) {
  const [grup, setGrup] = useState("kok");
  const v = useVeri(`/dashboard/mttr-mtbf?${q}&grup=${grup}`);
  const ref = useRef(null);
  return (
    <Kart refEl={ref} baslik={`MTTR / MTBF · ${grup === "kok" ? "kök sebep" : "cluster"}`} alt="MTTR: ortalama kesinti (onarım) süresi = kesinti başlangıcından sahanın geri gelmesine kadar geçen süre (revizedeki kesinti süresi); müdahale süresi değildir. MTBF: aynı sahada iki kesinti arası ortalama gün (en az 2 kesintisi olan sahalar)."
      sag={<><Seg secenekler={[["kok", "Kök sebep"], ["cluster", "Cluster"]]} deger={grup} onSec={setGrup} /><PngBtn onClick={() => png(ref, `MTTR_MTBF_${grup}.png`, "mttr")} mesgul={mesgul === "mttr"} /></>}>
      <Yukleniyor v={v} />
      {v?.satirlar && (
        <div style={{ overflowX: "auto" }}>
          <table style={{ width: "100%", borderCollapse: "separate", borderSpacing: 0 }}>
            <thead><tr><th style={th}>{grup === "kok" ? "Kök sebep" : "Cluster"}</th><th style={{ ...th, ...nr }}>Kesinti</th><th style={{ ...th, ...nr }}>MTTR (sa)</th><th style={{ ...th, ...nr }}>Medyan (sa)</th><th style={{ ...th, ...nr }}>MTBF (gün)</th>{grup === "kok" && <th style={th}>En kötü cluster</th>}</tr></thead>
            <tbody>{v.satirlar.map(s => (
              <tr key={s.ad}>
                <td style={{ ...td, fontWeight: 600 }}><span style={{ display: "inline-flex", alignItems: "center", gap: 8, whiteSpace: "nowrap" }}>{grup === "kok" && <span style={{ width: 10, height: 10, borderRadius: 2, background: KOK_RENK[s.ad] || "#94A3B8" }} />}{s.ad}</span>
                  {grup === "kok" && s.ad === "Diğer" && v.diger_kapsam?.length > 0 && <div style={{ fontWeight: 400, fontSize: 11.5, color: "#556070", marginLeft: 18, marginTop: 2 }}>{v.diger_kapsam.join(", ")}</div>}</td>
                <td style={{ ...td, ...nr }}>{sayi(s.adet)}</td>
                <td style={{ ...td, ...nr, fontWeight: 700 }}>{sayi(s.mttr, 2)}</td>
                <td style={{ ...td, ...nr }}>{sayi(s.medyan, 2)}</td>
                <td style={{ ...td, ...nr }}>{sayi(s.mtbf, 1)}</td>
                {grup === "kok" && <td style={td}>{s.en_kotu_cluster}</td>}
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </Kart>
  );
}

function Kutu({ q, png, mesgul }) {
  const v = useVeri(`/dashboard/kutu?${q}`);
  const ref = useRef(null);
  const [ipucu, setIpucu] = useState(false);
  const satirlar = v?.satirlar || [];
  const mx = Math.max(1, ...satirlar.map(s => Math.max(s.max, ...(s.aykiri.length ? [s.aykiri[0]] : [0]))));
  const ust = Math.ceil(mx / 2) * 2;
  const W = 1200, H = 44 + satirlar.length * 46, L = 190, R = 24;
  const X = x => L + x / ust * (W - L - R);
  const ticks = Array.from({ length: 5 }, (_, i) => Math.round(ust / 4 * i * 10) / 10);
  return (
    <Kart refEl={ref} baslik="Kesinti süresi dağılımı · kök sebep" alt="Ortalama yerine dağılım: birkaç uzun kesinti ortalamayı şişirmez. Kutunun üstüne gelince değerleri görünür."
      sag={<>
        <span style={{ position: "relative", display: "inline-flex" }} onMouseEnter={() => setIpucu(true)} onMouseLeave={() => setIpucu(false)}>
          <button type="button" aria-label="Grafik nasıl okunur" onFocus={() => setIpucu(true)} onBlur={() => setIpucu(false)}
            style={{ width: 32, height: 32, borderRadius: "50%", border: "1px solid #CBD5E1", background: "#fff", color: "#0369A1", fontWeight: 700, cursor: "help" }}>i</button>
          {ipucu && (
            <span role="tooltip" style={{ position: "absolute", right: 0, top: 38, width: 330, background: "#0F172A", color: "#fff", borderRadius: 10, padding: "12px 14px", fontSize: 12.5, lineHeight: 1.5, zIndex: 20, boxShadow: "0 8px 24px rgba(15,23,42,.25)" }}>
              <b>Nasıl okunur?</b><br />▭ <b>Kutu:</b> kesintilerin ortadaki %50’si (sol kenar %25, sağ kenar %75).<br />┃ <b>Kalın çizgi:</b> medyan; kesintilerin yarısı bundan kısa.<br />— <b>İnce çizgi:</b> aykırılar hariç en kısa ve en uzun kesinti.<br />○ <b>Halka:</b> aykırı uzun kesinti; ortalamayı şişiren olaylar.
            </span>
          )}
        </span>
        <PngBtn onClick={() => png(ref, "Kesinti_suresi_dagilimi.png", "kutu")} mesgul={mesgul === "kutu"} /></>}>
      <Yukleniyor v={v} />
      {satirlar.length > 0 && (
        <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Kök sebebe göre kesinti süresi dağılımı" style={{ display: "block", fontFamily: "Inter, sans-serif" }}>
          {ticks.map(t => <g key={t}><line x1={X(t)} x2={X(t)} y1={12} y2={H - 26} stroke="#EEF2F6" /><text x={X(t)} y={H - 8} textAnchor="middle" fontSize="11" fill="#556070">{sayi(t, t % 1 ? 1 : 0)} sa</text></g>)}
          {satirlar.map((s, i) => {
            const y = 34 + i * 46, c = KOK_RENK[s.ad] || "#94A3B8";
            return (
              <g key={s.ad}>
                <title>{`${s.ad}: medyan ${sayi(s.medyan, 1)} sa · ortadaki %50 ${sayi(s.q1, 1)}–${sayi(s.q3, 1)} sa · en kısa ${sayi(s.min, 1)}, en uzun ${sayi(s.max, 1)} sa (aykırılar hariç) · ${s.aykiri_sayi} aykırı · ${s.adet} kesinti`}</title>
                <text x={L - 12} y={y + (s.ad === "Diğer" && v.diger_kapsam?.length ? 0 : 4)} textAnchor="end" fontSize="12.5" fontWeight="600" fill="#334155">{s.ad}</text>
                {s.ad === "Diğer" && v.diger_kapsam?.length > 0 && <text x={L - 12} y={y + 15} textAnchor="end" fontSize="10" fill="#556070">({v.diger_kapsam.join(", ").slice(0, 30)})</text>}
                <line x1={X(s.min)} x2={X(s.max)} y1={y} y2={y} stroke={c} strokeWidth="1.5" />
                <rect x={X(s.q1)} y={y - 10} width={Math.max(2, X(s.q3) - X(s.q1))} height="20" rx="3" fill={c} fillOpacity=".22" stroke={c} strokeWidth="1.5" />
                <line x1={X(s.medyan)} x2={X(s.medyan)} y1={y - 10} y2={y + 10} stroke={c} strokeWidth="3" />
                <text x={X(s.medyan)} y={y - 14} textAnchor="middle" fontSize="11" fontWeight="700" fill={c}>{sayi(s.medyan, 1)}</text>
                {s.aykiri.map((o, j) => <circle key={j} cx={X(o)} cy={y} r="3.5" fill="#fff" stroke={c} strokeWidth="1.5" />)}
              </g>
            );
          })}
        </svg>
      )}
      {v?.diger_kapsam?.length > 0 && <p style={{ ...altS, color: "#334155" }}><b>Diğer</b> grubu: {v.diger_kapsam.join(", ")} üst kırılımlarını kapsar.</p>}
      {satirlar.length > 0 && <Damga metin={donemEtiketi} />}
    </Kart>
  );
}

function Pareto({ q, png, mesgul, onSahaSec }) {
  const v = useVeri(`/dashboard/pareto?${q}`);
  const ref = useRef(null);
  const [liste, setListe] = useState(false);
  const [goster, setGoster] = useState(30);
  const s = v?.sahalar || [];
  const dag = v?.dagilim || [];
  const top = dag.reduce((a, b) => a + b, 0) || 1;
  let c = 0;
  const bir = dag.map(x => (c += x) / top * 100);
  const W = 1200, H = 260, L = 44, R = 48, T = 16, B = 30;
  const mx = Math.max(1, ...dag);
  const nn = dag.length || 1;
  const bw = (W - L - R) / nn;
  const Y = x => T + (1 - x / mx) * (H - T - B);
  const P = p => T + (1 - p / 100) * (H - T - B);
  const k = v?.kesim || 0;
  const ince = nn > 150;   // çok saha varsa çubuk yerine alan çizilir
  return (
    <Kart refEl={ref} baslik="Pareto · sahalara göre kesinti yoğunluğu" alt={`Kesintilerin %50’si ilk ${k} sahadan geliyor (${sayi(v?.saha_sayisi)} sahadan; %${sayi(k / nn * 100, 0)}). Bakım önceliği buradan başlar.`}
      sag={<><button type="button" onClick={() => setListe(x => !x)} style={{ height: 32, padding: "0 12px", borderRadius: 8, border: "1px solid #0369A1", background: "#fff", color: "#0369A1", fontWeight: 600, fontSize: 12.5, cursor: "pointer" }}>{liste ? "Listeyi gizle" : `Bu ${k} sahayı listele`}</button>
        <button type="button" onClick={async () => {
          const r = await authFetch(`/dashboard/pareto-excel?${q}`);
          const b = await r.blob(); const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = `Pareto_sahalar_${donemEtiketi.replace(/ · /g, "_")}.xlsx`; a.click();
        }} style={{ height: 32, padding: "0 12px", borderRadius: 8, border: "1px solid #CBD5E1", background: "#fff", fontSize: 12, cursor: "pointer" }}>⬇ Excel</button>
        <PngBtn onClick={() => png(ref, "Pareto.png", "pareto")} mesgul={mesgul === "pareto"} /></>}>
      <Yukleniyor v={v} />
      {dag.length > 0 && (
        <>
          <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Pareto grafiği" style={{ display: "block", fontFamily: "Inter, sans-serif" }}>
            {[0, .25, .5, .75, 1].map(f => <g key={f}><line x1={L} x2={W - R} y1={Y(mx * f)} y2={Y(mx * f)} stroke="#EEF2F6" /><text x={L - 8} y={Y(mx * f) + 4} textAnchor="end" fontSize="11" fill="#556070">{Math.round(mx * f)}</text></g>)}
            {[0, 50, 80, 100].map(p => <text key={p} x={W - R + 8} y={P(p) + 4} fontSize="11" fill="#B45309">%{p}</text>)}
            {ince ? (
              <>
                <polygon points={`${L},${Y(0)} ${dag.slice(0, k).map((x, i) => `${L + i * bw},${Y(x)} ${L + (i + 1) * bw},${Y(x)}`).join(" ")} ${L + k * bw},${Y(0)}`} fill="#0369A1" />
                <polygon points={`${L + k * bw},${Y(0)} ${dag.slice(k).map((x, i) => `${L + (k + i) * bw},${Y(x)} ${L + (k + i + 1) * bw},${Y(x)}`).join(" ")} ${W - R},${Y(0)}`} fill="#9CC3DD" />
              </>
            ) : dag.map((x, i) => (
              <rect key={i} x={L + i * bw + Math.min(1.5, bw * .15)} y={Y(x)} width={Math.max(.8, bw - Math.min(3, bw * .3))} height={Y(0) - Y(x)} fill={i < k ? "#0369A1" : "#9CC3DD"}>
                <title>{`${i + 1}. saha · ${x} kesinti · birikimli %${sayi(bir[i], 1)}`}</title></rect>
            ))}
            <polyline points={bir.map((p, i) => `${L + i * bw + bw / 2},${P(p)}`).join(" ")} fill="none" stroke="#B45309" strokeWidth="2" />
            <line x1={L + k * bw} x2={L + k * bw} y1={T} y2={H - B} stroke="#B45309" strokeDasharray="4 3" />
            <text x={L + k * bw + 6} y={T + 12} fontSize="11.5" fontWeight="700" fill="#B45309">İlk {k} saha = kesintilerin %50’si</text>
            <text x={(L + W - R) / 2} y={H - 8} textAnchor="middle" fontSize="11" fill="#556070">Sahalar (en çok kesilenden aza, {sayi(nn)} saha)</text>
          </svg>
          <p style={{ ...altS, color: "#334155" }}><b>Birikimli çizgi (turuncu, sağ eksen):</b> soldan o sahaya kadar olan sahaların toplam kesintideki payı. Eğri ne kadar dik yükselirse sorun o kadar az sahada toplanmış demektir.</p>
          {liste && (
            <>
              <div style={{ overflowX: "auto" }}>
                <table style={{ width: "100%", borderCollapse: "separate", borderSpacing: 0, minWidth: 820 }}>
                  <thead><tr><th style={{ ...th, ...nr }}>Sıra</th><th style={th}>Saha</th><th style={th}>İl · ilçe</th><th style={{ ...th, ...nr }}>Kesinti</th><th style={{ ...th, ...nr }}>Süre (sa)</th><th style={th}>Baskın sebep</th><th style={{ ...th, ...nr }}>Birikimli pay</th><th style={{ ...th, ...nr }}>Kesinti aralığı (ort. gün)</th></tr></thead>
                  <tbody>{s.slice(0, goster).map(x => (
                    <tr key={x.site_id}>
                      <td style={{ ...td, ...nr }}>{x.sira}</td>
                      <td style={td}><button type="button" onClick={() => onSahaSec && onSahaSec(x.site_id)} style={{ border: 0, background: "none", padding: 0, color: "#0369A1", fontWeight: 700, cursor: onSahaSec ? "pointer" : "default", fontSize: 12.5 }}>{x.site_id}</button></td>
                      <td style={{ ...td, color: "#334155" }}>{x.il} · {x.ilce}</td>
                      <td style={{ ...td, ...nr, fontWeight: 700 }}>{x.kesinti}</td>
                      <td style={{ ...td, ...nr }}>{sayi(x.sure, 1)}</td>
                      <td style={td}>{x.baskin}</td>
                      <td style={{ ...td, ...nr }}>%{sayi(x.birikimli, 1)}</td>
                      <td style={{ ...td, ...nr }}>{x.aralik_gun != null ? `${sayi(x.aralik_gun, 1)} gün` : "—"}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: 12.5, color: "#556070" }}>
                <span>{Math.min(goster, s.length)} / {s.length} saha</span>
                {goster < s.length && <button type="button" onClick={() => setGoster(g => g + 30)} style={{ height: 32, padding: "0 12px", borderRadius: 8, border: "1px solid #CBD5E1", background: "#fff", cursor: "pointer", fontSize: 12.5 }}>30 saha daha göster</button>}
              </div>
            </>
          )}
          <Damga metin={donemEtiketi} />
        </>
      )}
    </Kart>
  );
}

export default function DashEk({ yil, ceyrek, png, mesgul, onSahaSec }) {
  const q = `yil=${yil}&ceyrek=${ceyrek === "TUMU" ? 0 : ceyrek}`;
  donemEtiketi = `${yil} · ${ceyrek === "TUMU" ? "Tümü" : "Ç" + ceyrek}`;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16, marginTop: 20, fontFamily: "Inter, system-ui, sans-serif" }}>
      <div style={{ fontWeight: 600, fontSize: 15, color: "#1E293B" }}>🔎 Ek analizler <span style={{ fontWeight: 400, fontSize: 12, color: "#64748B" }}>({yil} · {ceyrek === "TUMU" ? "Tümü" : `Ç${ceyrek}`})</span></div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 16, alignItems: "flex-start" }}>
        <div style={{ flex: "62 1 600px", minWidth: 0 }}><SaatGun q={q} png={png} mesgul={mesgul} /></div>
        <div style={{ flex: "56 1 520px", minWidth: 0 }}><MttrMtbf q={q} png={png} mesgul={mesgul} /></div>
      </div>
      <Kutu q={q} png={png} mesgul={mesgul} />
      <Pareto q={q} png={png} mesgul={mesgul} onSahaSec={onSahaSec} />
    </div>
  );
}

// Cluster Analizi > Yıllara göre üst kategori: dumbbell görünümü (aynı veri, aynı Q seçimi)
export function UstKategoriDumbbell({ veri, yillar, renkler }) {
  if (!veri?.kesinti_sayisi) return null;
  const mod = veri.mod || "kategori";
  const ceyrekler = veri.ceyrekler?.length ? veri.ceyrekler : [1, 2, 3, 4];
  let satirlar = [];
  if (mod === "ceyrek") {
    satirlar = ceyrekler.map(q => ({ grup: `Q${q}`, alt: "", d: veri.kesinti_sayisi[`Q${q}`] || {} }));
  } else {
    Object.entries(veri.kesinti_sayisi).forEach(([kat, qv]) => ceyrekler.forEach((q, i) => satirlar.push({ grup: i === 0 ? kat : "", alt: `Q${q}`, d: qv[`Q${q}`] || {} })));
  }
  const W = 1100, rh = 26, L = 200, R = 120;
  const H = 40 + satirlar.length * rh + 26;
  const mx = Math.max(1, ...satirlar.flatMap(s => yillar.map(y => s.d[y] || 0)));
  const X = v => L + v / mx * (W - L - R);
  const ilk = yillar[yillar.length - 2], son = yillar[yillar.length - 1];
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Yıllara göre üst kategori, dumbbell" style={{ display: "block", fontFamily: "Inter, sans-serif" }}>
      {[0, .25, .5, .75, 1].map(f => <g key={f}><line x1={X(mx * f)} x2={X(mx * f)} y1={30} y2={H - 22} stroke="#EEF2F6" /><text x={X(mx * f)} y={H - 6} textAnchor="middle" fontSize="11" fill="#556070">{Math.round(mx * f)}</text></g>)}
      {ilk && <text x={W - R + 10} y={16} fontSize="11" fontWeight="600" fill="#556070">{ilk} → {son}</text>}
      {yillar.map((yy, j) => <g key={"lj" + yy}><circle cx={8 + j * 70} cy={11} r="5.5" fill={renkler[j % renkler.length]} /><text x={18 + j * 70} y={15} fontSize="12" fontWeight="600" fill="#334155">{yy}</text></g>)}
      {satirlar.map((s, i) => {
        const y = 42 + i * rh;
        const vals = yillar.map(yy => s.d[yy] || 0);
        const d = ilk ? (s.d[son] || 0) - (s.d[ilk] || 0) : 0;
        const pc = ilk && s.d[ilk] ? d / s.d[ilk] * 100 : 0;
        return (
          <g key={i}>
            {s.grup && i > 0 && <line x1={0} x2={W} y1={y - rh / 2} y2={y - rh / 2} stroke="#E2E8F0" />}
            {s.grup && <text x={8} y={y + 4} fontSize="12.5" fontWeight="700" fill="#0F172A">{s.grup.length > 24 ? s.grup.slice(0, 23) + "…" : s.grup}</text>}
            {s.alt && <text x={L - 12} y={y + 4} textAnchor="end" fontSize="11" fontWeight="600" fill="#556070">{s.alt}</text>}
            <line x1={X(Math.min(...vals))} x2={X(Math.max(...vals))} y1={y} y2={y} stroke="#CBD5E1" strokeWidth="4" strokeLinecap="round" />
            {yillar.map((yy, j) => <circle key={yy} cx={X(s.d[yy] || 0)} cy={y} r={j === yillar.length - 1 ? 7 : 5.5} fill={renkler[j % renkler.length]} stroke="#fff" strokeWidth="1.5"><title>{`${yy}: ${s.d[yy] || 0}`}</title></circle>)}
            {ilk && <text x={W - R + 10} y={y + 4} fontSize="11.5" fontWeight="700" fill={d > 0 ? "#B45309" : "#0F766E"}>{d > 0 ? "+" : d < 0 ? "−" : ""}{Math.abs(d)} ({d > 0 ? "+" : d < 0 ? "−" : ""}%{sayi(Math.abs(pc), 0)})</text>}
          </g>
        );
      })}
    </svg>
  );
}
