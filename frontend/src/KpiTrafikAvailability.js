import { useState, useEffect, useCallback, useRef } from "react";
import KpiGunNot, { KpiBullet } from "./KpiGunNot";
import { BOLGE } from "./config";

const API = "";
const authFetch = (url, options = {}) => {
  const token = localStorage.getItem("token");
  return fetch(url, {
    ...options,
    headers: {
      ...options.headers,
      "Authorization": `Bearer ${token}`,
    }
  });
};

const RENKLER = {
  "HW": "#E24B4A",
  "DİĞER": "#888780",
  "ENERJİ Tİ": "#378ADD",
  "PLANLI CALISMA": "#7B3F00",
  "SW": "#D85A30",
  "ENERJİ": "#185FA5",
  "TRANSMİSYON": "#1D9E75",
  "SICAKLIK": "#EF9F27",
  "FİBER": "#9B59B6",
  "HIRSIZLIK": "#2C3E50",
};

const AY_SIRA = {
  'Ocak':1,'Şubat':2,'Mart':3,'Nisan':4,'Mayıs':5,'Haziran':6,
  'Temmuz':7,'Ağustos':8,'Eylül':9,'Ekim':10,'Kasım':11,'Aralık':12
};

const AY_KISALT = {
  1:"Oca",2:"Şub",3:"Mar",4:"Nis",5:"May",6:"Haz",
  7:"Tem",8:"Ağu",9:"Eyl",10:"Eki",11:"Kas",12:"Ara"
};

// Yıl çizgileri (Aylık Median / Yıl İçi Kümülatif) için palet.
const YIL_RENK_PALETI = ["#4A90D9", "#E24B4A", "#1D9E75", "#9B59B6", "#F97316"];
// Yıl Karşılaştırma (YoY) Δ çubukları — yıl çizgileriyle KARIŞMAMASI için ayrı,
// farklı bir ton ailesi (mavi/mor/turkuaz) kullanılır; renk burada yıl-geçişi
// (ör. "2025→2026") kimliğini kodlar, yukarıdaki palet ise tek bir yılı kodluyordu —
// aynı renk değerlerinin iki farklı şey anlatması kafa karışıklığının sebebiydi.
const YOY_RENK_PALETI = ["#0EA5E9", "#8B5CF6", "#DB2777", "#059669", "#F59E0B"];
const YIL_ISARET_SEKIL = ["diamond", "square", "triangle", "star", "circle"];
const YIL_ISARET_SEMBOL = ["◆", "■", "▲", "✳", "●"];
// Referans Hedef, yıllara göre farklı olabildiği için birden fazla kesikli çizgi
// gerekebilir (ör. 2023-2024 yüklemesiyle gelen eski hedef vs 2025-2026 güncel hedef) —
// değer gruplarına göre bu paletten sırayla renk atanır.
const REFERANS_RENK_PALETI = ["#E24B4A", "#B45309", "#7C3AED"];

const TABLO_BASLIK_STIL = {
  textAlign: "right", padding: "7px 8px", color: "#fff", fontWeight: 600,
  fontSize: 11, letterSpacing: "0.02em",
};

// Aylık Median / Veri Median tabloları: 2G3G (mavi) ve LTE (yeşil) farklı renk
// aileleri, her ailede yıl başına (örn. 2026/2025) farklı ton — başlıklar bu şekilde
// birbirinden ayrışsın.
const TON_2G3G = ["#0B3D68", "#14538A", "#1D6FAE", "#2E8BC9", "#5CA8DB"];
const TON_2G3G_MEDIAN = "#062A47";
const TON_LTE = ["#14532D", "#1D7A46", "#2E9E5B", "#4CB974", "#7BCB94"];
const TON_LTE_MEDIAN = "#0B3A1E";
function metrikBaslikStil(ton) {
  return { ...TABLO_BASLIK_STIL, textAlign: "center", background: ton };
}

// Yıl çizgilerinde ve "N Yıl Median" çizgisinde her seriye ayrı bir işaret
// (renk YETMİYOR, şekil de farklı olmalı) basan ortak SVG işaretçi.
function YilIsaretSVG({ sekil, cx, cy, boyut = 2.8, renk, vurgulu, onClick, cursor }) {
  const b = vurgulu ? boyut * 1.7 : boyut;
  const ortak = { fill: renk, stroke: vurgulu ? "#1E293B" : "none", strokeWidth: vurgulu ? 1.3 : 0,
    vectorEffect: "non-scaling-stroke", style: { cursor: cursor || "default" }, onClick };
  if (sekil === "square") return <rect x={cx - b} y={cy - b} width={b * 2} height={b * 2} {...ortak} />;
  if (sekil === "diamond") return <polygon points={`${cx},${cy - b * 1.3} ${cx + b * 1.3},${cy} ${cx},${cy + b * 1.3} ${cx - b * 1.3},${cy}`} {...ortak} />;
  if (sekil === "triangle") return <polygon points={`${cx},${cy - b * 1.3} ${cx + b * 1.2},${cy + b} ${cx - b * 1.2},${cy + b}`} {...ortak} />;
  if (sekil === "star") {
    const pts = [];
    for (let i = 0; i < 10; i++) {
      const r = i % 2 === 0 ? b * 1.5 : b * 0.6;
      const a = -Math.PI / 2 + i * Math.PI / 5;
      pts.push(`${cx + r * Math.cos(a)},${cy + r * Math.sin(a)}`);
    }
    return <polygon points={pts.join(" ")} {...ortak} />;
  }
  if (sekil === "x") {
    return (
      <g stroke={renk} strokeWidth={vurgulu ? 2.4 : 1.8} vectorEffect="non-scaling-stroke" style={{ cursor: cursor || "default" }} onClick={onClick}>
        <line x1={cx - b} y1={cy - b} x2={cx + b} y2={cy + b} />
        <line x1={cx - b} y1={cy + b} x2={cx + b} y2={cy - b} />
      </g>
    );
  }
  return <circle cx={cx} cy={cy} r={b} {...ortak} />;
}

// Belirli bir ay+yıl için tıklanan noktada o yılın revize kesinti kırılımını
// (reason_yeni_format dağılımı) pasta grafiği olarak gösterir.
// metrikId: "2g3g" ise yuzde_3g (3G DATA LOST TRAFİK oranı), "lte" ise yuzde_4g
// (4G DATA LOST TRAFİK oranı) kullanılır - bu oranlar backend'de (/kpi/kesinti-capraz)
// kesinti SAYISINA göre değil, o reason_yeni_format'ın 3G/4G data lost trafik
// toplamının genel toplama oranına göre zaten hesaplanmış gelir.
function KpiReasonPastaGrafik({ veri, ay, yil, metrikId, onKapat }) {
  const alan = metrikId === "lte" ? "yuzde_4g" : "yuzde_3g";
  const bos = !veri || veri.length === 0;
  let birikmis = 0;
  const dilimler = bos ? [] : veri.map(r => {
    const yuzde = r[alan] || 0;
    const bas = birikmis; birikmis += yuzde;
    return { ...r, yuzde, bas, bitis: birikmis, renk: RENKLER[r.reason_yeni_format] || "#888" };
  });
  const gradient = dilimler.map(d => `${d.renk} ${d.bas}% ${d.bitis}%`).join(", ");
  return (
    <div style={{ position: "absolute", top: 4, right: 4, zIndex: 7, background: "#fff", border: "1px solid #E2E8F0",
      borderRadius: 8, padding: "10px 12px", boxShadow: "0 6px 16px rgba(0,0,0,0.18)", minWidth: 190, maxWidth: 260 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10, marginBottom: 8 }}>
        <b style={{ fontSize: 11, color: "#1E293B" }}>{ay} {yil} — {metrikId === "lte" ? "4G" : "3G"} Data Lost Trafik Kırılımı</b>
        <span onClick={onKapat} style={{ cursor: "pointer", color: "#94A3B8", fontSize: 12 }}>✕</span>
      </div>
      {bos ? (
        <div style={{ fontSize: 11, color: "#94A3B8" }}>Bu ay için kesinti kaydı yok.</div>
      ) : (
        <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
          <div style={{ width: 60, height: 60, borderRadius: "50%", background: `conic-gradient(${gradient})`, flexShrink: 0 }} />
          <div style={{ display: "flex", flexDirection: "column", gap: 2, fontSize: 10, maxHeight: 110, overflowY: "auto" }}>
            {dilimler.map(d => (
              <div key={d.reason_yeni_format} style={{ display: "flex", alignItems: "center", gap: 4 }}>
                <span style={{ width: 7, height: 7, borderRadius: "50%", background: d.renk, flexShrink: 0 }} />
                <span style={{ color: "#475569" }}>{d.reason_yeni_format}: <b>%{d.yuzde.toFixed(0)}</b> ({d.kesinti_sayisi})</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// referansYillik'teki değerleri, chart'ta gösterilen yıllarla kesiştirip DEĞERE göre
// gruplar: {deger, yillar:[...]}[] — aynı değere sahip yıllar TEK bir kesikli çizgide
// birleşir (bölgenin tek referansı varsa tek çizgi kalır), farklı değerler ayrı
// çizgi+etiket olarak kalır (ör. eski 2023-2024 yüklemesinden kalma farklı bir hedef).
function referansGruplariOlustur(referansYillik, yillar) {
  if (!referansYillik) return [];
  const yillarStr = (yillar || []).map(String);
  const gruplar = {};
  Object.entries(referansYillik).forEach(([yil, deger]) => {
    if (deger == null || !yillarStr.includes(String(yil))) return;
    const key = Number(deger).toFixed(4);
    if (!gruplar[key]) gruplar[key] = { deger: Number(deger), yillar: [] };
    gruplar[key].yillar.push(yil);
  });
  return Object.values(gruplar).sort((a, b) => a.deger - b.deger);
}

function KpiAylikGrafik({ veri, metrik, referansYillik, onAyTikla, seciliAy, gizliYillar = [], onYilToggle, metrikId, pastaAcik, pastaVeri, onPastaKapat }) {
  const [hoverIdx, setHoverIdx] = useState(null);
  const refOnek = metrikId || metrik;
  const aylar = Object.keys(AY_SIRA).sort((a, b) => AY_SIRA[a] - AY_SIRA[b]);
  const yillar = [...new Set(veri.map(v => v.yil))].filter(y => y !== "Tüm Yıllar Median").sort((a, b) => a - b);
  const tumMedianGizli = gizliYillar.includes("Tüm Yıllar Median");
  const degerSozluk = {};
  veri.forEach(v => { degerSozluk[`${v.ay}|${v.yil}`] = v[metrik]; });

  // Referans Hedef, yıl seçimi gibi legend'den tek tek açılıp kapanabilir (gizliYillar
  // içinde "ref|<metrik>|<index>" anahtarıyla) - farklı dönemlerin (ör. 2023-2024 vs
  // 2025-2026) hedefleri böylece birbirinden AYRI, istenirse tek tek gösterilebilir.
  const referansGruplari = referansGruplariOlustur(referansYillik, yillar);
  const referansGizliMi = (i) => gizliYillar.includes(`ref|${refOnek}|${i}`);
  const referansGruplariGorunur = referansGruplari.filter((g, i) => !referansGizliMi(i));

  const gorunurYillar = yillar.filter(y => !gizliYillar.includes(y));
  const tumDegerler = veri.filter(v => gorunurYillar.includes(v.yil) || (v.yil === "Tüm Yıllar Median" && !tumMedianGizli))
    .map(v => v[metrik]).filter(v => v != null);
  referansGruplariGorunur.forEach(g => tumDegerler.push(g.deger));
  if (tumDegerler.length === 0) return <div style={{ fontSize: 12, color: "#94A3B8", padding: 20 }}>Veri yok</div>;
  const minV = Math.min(...tumDegerler), maxV = Math.max(...tumDegerler);
  const pad = (maxV - minV) * 0.15 || 0.05;
  const yMin = minV - pad, yMax = maxV + pad;
  const N = aylar.length, H = 150;
  const yOf = v => H - ((v - yMin) / (yMax - yMin)) * H;
  const yTicks = [0, 0.33, 0.66, 1].map(p => yMin + (yMax - yMin) * p);

  return (
    <div>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginBottom: 8, fontSize: 10 }}>
        {yillar.map((yil, i) => {
          const gizli = gizliYillar.includes(yil);
          return (
            <span key={yil} onClick={() => onYilToggle && onYilToggle(yil)}
              style={{ color: gizli ? "#CBD5E1" : YIL_RENK_PALETI[i % YIL_RENK_PALETI.length], fontWeight: 600,
                cursor: onYilToggle ? "pointer" : "default", textDecoration: gizli ? "line-through" : "none", userSelect: "none" }}>
              {YIL_ISARET_SEMBOL[i % YIL_ISARET_SEMBOL.length]} {yil}
            </span>
          );
        })}
        <span onClick={() => onYilToggle && onYilToggle("Tüm Yıllar Median")}
          style={{ color: tumMedianGizli ? "#E2E8F0" : "#1E293B", fontWeight: 600,
            cursor: onYilToggle ? "pointer" : "default", textDecoration: tumMedianGizli ? "line-through" : "none", userSelect: "none" }}>
          ✕ Tüm Yıllar Median
        </span>
        {referansGruplari.map((g, i) => {
          const gizli = referansGizliMi(i);
          return (
            <span key={i} onClick={() => onYilToggle && onYilToggle(`ref|${refOnek}|${i}`)}
              style={{ color: gizli ? "#E2E8F0" : REFERANS_RENK_PALETI[i % REFERANS_RENK_PALETI.length], fontWeight: 600,
                cursor: onYilToggle ? "pointer" : "default", textDecoration: gizli ? "line-through" : "none", userSelect: "none" }}>
              ┈ Referans Hedef ({g.yillar.join(', ')}): %{g.deger}
            </span>
          );
        })}
      </div>
      <div style={{ display: "flex" }}>
        <div style={{ width: 40, flexShrink: 0, height: H, display: "flex", flexDirection: "column", justifyContent: "space-between", alignItems: "flex-end", paddingRight: 4 }}>
          {[...yTicks].reverse().map((v, i) => <span key={i} style={{ fontSize: 9, color: "#94A3B8" }}>%{v.toFixed(2)}</span>)}
        </div>
        <div style={{ flex: 1, height: H, position: "relative" }}>
          <svg viewBox={`0 0 1000 ${H}`} preserveAspectRatio="none" style={{ width: "100%", height: "100%", display: "block", overflow: "visible" }}>
            {yTicks.map((v, i) => (
              <line key={i} x1={0} x2={1000} y1={yOf(v)} y2={yOf(v)} stroke="#EEF2F6" strokeWidth={1} vectorEffect="non-scaling-stroke" />
            ))}
            {referansGruplariGorunur.map((g, i) => (
              <line key={i} x1={0} x2={1000} y1={yOf(g.deger)} y2={yOf(g.deger)} stroke={REFERANS_RENK_PALETI[referansGruplari.indexOf(g) % REFERANS_RENK_PALETI.length]} strokeWidth={1.25}
                strokeDasharray="6,4" vectorEffect="non-scaling-stroke" />
            ))}
            <rect x={0} y={0} width={1000} height={H} fill="transparent"
              onMouseMove={e => {
                const kutu = e.currentTarget.ownerSVGElement.getBoundingClientRect();
                const oran = (e.clientX - kutu.left) / kutu.width;
                setHoverIdx(Math.min(Math.max(Math.floor(oran * N), 0), N - 1));
              }}
              onMouseLeave={() => setHoverIdx(null)} />
            {hoverIdx != null && (
              <line x1={(hoverIdx + 0.5) / N * 1000} x2={(hoverIdx + 0.5) / N * 1000} y1={0} y2={H}
                stroke="#CBD5E1" strokeWidth={1} strokeDasharray="3,3" vectorEffect="non-scaling-stroke" pointerEvents="none" />
            )}
            {!tumMedianGizli && (() => {
              const pts = aylar.map((ay, i) => {
                const v = degerSozluk[`${ay}|Tüm Yıllar Median`];
                return v == null ? null : [(i + 0.5) / N * 1000, yOf(v)];
              }).filter(Boolean);
              return (
                <g>
                  <polyline points={pts.map(p => p.join(",")).join(" ")} fill="none" stroke="#1E293B" strokeWidth={1.5} strokeDasharray="5,3" vectorEffect="non-scaling-stroke" />
                  {pts.map((p, i) => <YilIsaretSVG key={i} sekil="x" cx={p[0]} cy={p[1]} boyut={2.6} renk="#1E293B" />)}
                </g>
              );
            })()}
            {yillar.map((yil, yi) => {
              if (gizliYillar.includes(yil)) return null;
              const renk = YIL_RENK_PALETI[yi % YIL_RENK_PALETI.length];
              const sekil = YIL_ISARET_SEKIL[yi % YIL_ISARET_SEKIL.length];
              const pts = aylar.map((ay, i) => {
                const v = degerSozluk[`${ay}|${yil}`];
                return v == null ? null : `${(i + 0.5) / N * 1000},${yOf(v)}`;
              }).filter(Boolean).join(" ");
              return (
                <g key={yil}>
                  <polyline points={pts} fill="none" stroke={renk} strokeWidth={1.75} vectorEffect="non-scaling-stroke" />
                  {aylar.map((ay, i) => {
                    const v = degerSozluk[`${ay}|${yil}`];
                    if (v == null) return null;
                    const secili = seciliAy?.ay === ay && seciliAy?.yil === yil;
                    return (
                      <YilIsaretSVG key={ay} sekil={sekil} cx={(i + 0.5) / N * 1000} cy={yOf(v)} boyut={2.8}
                        renk={renk} vurgulu={secili} cursor={onAyTikla ? "pointer" : "default"}
                        onClick={onAyTikla ? () => onAyTikla(ay, yil) : undefined} />
                    );
                  })}
                </g>
              );
            })}
          </svg>
          {hoverIdx != null && (() => {
            const ay = aylar[hoverIdx];
            const satirlar = [];
            yillar.forEach((yil, yi) => {
              if (gizliYillar.includes(yil)) return;
              const v = degerSozluk[`${ay}|${yil}`];
              if (v != null) satirlar.push({ etiket: String(yil), renk: YIL_RENK_PALETI[yi % YIL_RENK_PALETI.length], deger: v });
            });
            if (!tumMedianGizli) {
              const vm = degerSozluk[`${ay}|Tüm Yıllar Median`];
              if (vm != null) satirlar.push({ etiket: `${yillar.length} Yıl Median`, renk: "#94A3B8", deger: vm });
            }
            if (satirlar.length === 0) return null;
            return (
              <div style={{
                position: "absolute", top: 2, pointerEvents: "none", zIndex: 5,
                left: `${Math.min(Math.max((hoverIdx + 0.5) / N * 100, 14), 86)}%`, transform: "translateX(-50%)",
                background: "#1E293B", color: "#F8FAFC", borderRadius: 6, padding: "6px 10px",
                fontSize: 10, boxShadow: "0 4px 10px rgba(0,0,0,0.3)", whiteSpace: "nowrap"
              }}>
                <div style={{ fontWeight: 700, marginBottom: 3, color: "#E2E8F0" }}>{ay}</div>
                {satirlar.map(s => (
                  <div key={s.etiket} style={{ display: "flex", alignItems: "center", gap: 5 }}>
                    <span style={{ width: 7, height: 7, borderRadius: "50%", background: s.renk, display: "inline-block", flexShrink: 0 }} />
                    <span>{s.etiket}: <b>%{Number(s.deger).toFixed(3)}</b></span>
                  </div>
                ))}
              </div>
            );
          })()}
          {pastaAcik && seciliAy && (
            <KpiReasonPastaGrafik veri={pastaVeri} ay={seciliAy.ay} yil={seciliAy.yil} onKapat={onPastaKapat} />
          )}
        </div>
      </div>
      <div style={{ display: "flex", marginLeft: 40 }}>
        {aylar.map(ay => (
          <div key={ay} style={{ flex: 1, textAlign: "center", fontSize: 9, color: "#94A3B8" }}>{ay.substring(0, 3)}</div>
        ))}
      </div>
    </div>
  );
}

// "Yıl İçi Median" — tüm yıllar aynı anda (legend'den aç/kapa), her yılın o güne kadarki
// kümülatif medyanı + yıllar arası günlük medyan + (varsa) Referans Hedef kesikli çizgisi.
function KpiGunlukCizgiCokYil({ veri, yillar, metrikOnek, referansYillik, gizliYillar = [], onYilToggle }) {
  const [hoverIdx, setHoverIdx] = useState(null);
  const tumMedianGizli = gizliYillar.includes("Günlük Median");
  if (!veri || veri.length === 0) return <div style={{ fontSize: 12, color: "#94A3B8", padding: 20 }}>Veri yok</div>;

  const gorunurYillar = yillar.filter(y => !gizliYillar.includes(y));
  const referansGruplari = referansGruplariOlustur(referansYillik, yillar);
  const referansGizliMi = (i) => gizliYillar.includes(`ref|${metrikOnek}|${i}`);
  const referansGruplariGorunur = referansGruplari.filter((g, i) => !referansGizliMi(i));
  const tumDegerler = [];
  veri.forEach(s => {
    gorunurYillar.forEach(y => { const v = s[`${metrikOnek}_kumulatif_${y}`]; if (v != null) tumDegerler.push(v); });
    if (!tumMedianGizli && s[`${metrikOnek}_gunluk_median`] != null) tumDegerler.push(s[`${metrikOnek}_gunluk_median`]);
  });
  referansGruplariGorunur.forEach(g => tumDegerler.push(g.deger));
  if (tumDegerler.length === 0) return <div style={{ fontSize: 12, color: "#94A3B8", padding: 20 }}>Veri yok</div>;
  const minV = Math.min(...tumDegerler), maxV = Math.max(...tumDegerler);
  const pad = (maxV - minV) * 0.15 || 0.05;
  const yMin = minV - pad, yMax = maxV + pad;
  const N = veri.length, H = 300;
  const yOf = v => H - ((v - yMin) / (yMax - yMin)) * H;
  const xOf = i => (i + 0.5) / N * 1000;
  const yTicks = [0, 0.33, 0.66, 1].map(p => yMin + (yMax - yMin) * p);

  const ayEtiketleri = [];
  let sonAy = null;
  veri.forEach((s, i) => { if (s.ay_sira !== sonAy) { ayEtiketleri.push({ i, ay: AY_KISALT[s.ay_sira] }); sonAy = s.ay_sira; } });

  return (
    <div>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginBottom: 8, fontSize: 10 }}>
        {yillar.map((yil, i) => {
          const gizli = gizliYillar.includes(yil);
          return (
            <span key={yil} onClick={() => onYilToggle && onYilToggle(yil)}
              style={{ color: gizli ? "#CBD5E1" : YIL_RENK_PALETI[i % YIL_RENK_PALETI.length], fontWeight: 600,
                cursor: onYilToggle ? "pointer" : "default", textDecoration: gizli ? "line-through" : "none", userSelect: "none" }}>
              {YIL_ISARET_SEMBOL[i % YIL_ISARET_SEMBOL.length]} {yil}
            </span>
          );
        })}
        <span onClick={() => onYilToggle && onYilToggle("Günlük Median")}
          style={{ color: tumMedianGizli ? "#E2E8F0" : "#1E293B", fontWeight: 600,
            cursor: onYilToggle ? "pointer" : "default", textDecoration: tumMedianGizli ? "line-through" : "none", userSelect: "none" }}>
          ✕ Günlük Median ({yillar.length} yıl)
        </span>
        {referansGruplari.map((g, i) => {
          const gizli = referansGizliMi(i);
          return (
            <span key={i} onClick={() => onYilToggle && onYilToggle(`ref|${metrikOnek}|${i}`)}
              style={{ color: gizli ? "#E2E8F0" : REFERANS_RENK_PALETI[i % REFERANS_RENK_PALETI.length], fontWeight: 600,
                cursor: onYilToggle ? "pointer" : "default", textDecoration: gizli ? "line-through" : "none", userSelect: "none" }}>
              ┈ Referans Hedef ({g.yillar.join(', ')}): %{g.deger}
            </span>
          );
        })}
      </div>
      <div style={{ display: "flex" }}>
        <div style={{ width: 40, flexShrink: 0, height: H, display: "flex", flexDirection: "column", justifyContent: "space-between", alignItems: "flex-end", paddingRight: 4 }}>
          {[...yTicks].reverse().map((v, i) => <span key={i} style={{ fontSize: 9, color: "#94A3B8" }}>%{v.toFixed(2)}</span>)}
        </div>
        <div style={{ flex: 1, height: H, position: "relative" }}>
          <svg viewBox={`0 0 1000 ${H}`} preserveAspectRatio="none" style={{ width: "100%", height: "100%", display: "block", overflow: "visible" }}>
            {yTicks.map((v, i) => (
              <line key={i} x1={0} x2={1000} y1={yOf(v)} y2={yOf(v)} stroke="#EEF2F6" strokeWidth={1} vectorEffect="non-scaling-stroke" />
            ))}
            {ayEtiketleri.map((a, i) => (
              <line key={i} x1={xOf(a.i)} x2={xOf(a.i)} y1={0} y2={H} stroke="#F1F5F9" strokeWidth={1} vectorEffect="non-scaling-stroke" />
            ))}
            {referansGruplariGorunur.map((g, i) => (
              <line key={i} x1={0} x2={1000} y1={yOf(g.deger)} y2={yOf(g.deger)} stroke={REFERANS_RENK_PALETI[referansGruplari.indexOf(g) % REFERANS_RENK_PALETI.length]} strokeWidth={1.25}
                strokeDasharray="6,4" vectorEffect="non-scaling-stroke" />
            ))}
            <rect x={0} y={0} width={1000} height={H} fill="transparent"
              onMouseMove={e => {
                const kutu = e.currentTarget.ownerSVGElement.getBoundingClientRect();
                const oran = (e.clientX - kutu.left) / kutu.width;
                setHoverIdx(Math.min(Math.max(Math.floor(oran * N), 0), N - 1));
              }}
              onMouseLeave={() => setHoverIdx(null)} />
            {hoverIdx != null && (
              <line x1={xOf(hoverIdx)} x2={xOf(hoverIdx)} y1={0} y2={H} stroke="#CBD5E1" strokeWidth={1} strokeDasharray="3,3" vectorEffect="non-scaling-stroke" pointerEvents="none" />
            )}
            {!tumMedianGizli && (() => {
              const pts = veri.map((s, i) => { const v = s[`${metrikOnek}_gunluk_median`]; return v == null ? null : `${xOf(i)},${yOf(v)}`; }).filter(Boolean).join(" ");
              return <polyline points={pts} fill="none" stroke="#1E293B" strokeWidth={1.5} strokeDasharray="5,3" vectorEffect="non-scaling-stroke" />;
            })()}
            {yillar.map((yil, yi) => {
              if (gizliYillar.includes(yil)) return null;
              const pts = veri.map((s, i) => { const v = s[`${metrikOnek}_kumulatif_${yil}`]; return v == null ? null : `${xOf(i)},${yOf(v)}`; }).filter(Boolean).join(" ");
              return <polyline key={yil} points={pts} fill="none" stroke={YIL_RENK_PALETI[yi % YIL_RENK_PALETI.length]} strokeWidth={1.75} vectorEffect="non-scaling-stroke" />;
            })}
          </svg>
          {hoverIdx != null && (() => {
            const s = veri[hoverIdx];
            const satirlar = [];
            yillar.forEach((yil, yi) => {
              if (gizliYillar.includes(yil)) return;
              const v = s[`${metrikOnek}_kumulatif_${yil}`];
              if (v != null) satirlar.push({ etiket: String(yil), renk: YIL_RENK_PALETI[yi % YIL_RENK_PALETI.length], deger: v });
            });
            if (!tumMedianGizli && s[`${metrikOnek}_gunluk_median`] != null) {
              satirlar.push({ etiket: "Günlük Median", renk: "#94A3B8", deger: s[`${metrikOnek}_gunluk_median`] });
            }
            if (satirlar.length === 0) return null;
            return (
              <div style={{
                position: "absolute", top: 2, pointerEvents: "none", zIndex: 5,
                left: `${Math.min(Math.max((hoverIdx + 0.5) / N * 100, 10), 90)}%`, transform: "translateX(-50%)",
                background: "#1E293B", color: "#F8FAFC", borderRadius: 6, padding: "6px 10px",
                fontSize: 10, boxShadow: "0 4px 10px rgba(0,0,0,0.3)", whiteSpace: "nowrap"
              }}>
                <div style={{ fontWeight: 700, marginBottom: 3, color: "#E2E8F0" }}>{AY_KISALT[s.ay_sira]} {s.gun}</div>
                {satirlar.map(r => (
                  <div key={r.etiket} style={{ display: "flex", alignItems: "center", gap: 5 }}>
                    <span style={{ width: 7, height: 7, borderRadius: "50%", background: r.renk, display: "inline-block", flexShrink: 0 }} />
                    <span>{r.etiket}: <b>%{Number(r.deger).toFixed(3)}</b></span>
                  </div>
                ))}
              </div>
            );
          })()}
        </div>
      </div>
      <div style={{ display: "flex", marginLeft: 40, position: "relative", height: 14 }}>
        {ayEtiketleri.map((a, i) => (
          <span key={i} style={{ position: "absolute", left: `${(a.i / N) * 100}%`, fontSize: 9, color: "#94A3B8" }}>{a.ay}</span>
        ))}
      </div>
    </div>
  );
}

// 2G3G/LTE Traffic Availability için ÇİZGİ GRAFİK + YoY Δ çubuklarını TEK svg içinde,
// aynı ay ekseni üzerinde birleştirir (bkz. kullanıcı geri bildirimi: "grafiğin ocağı ve
// sutunun ocağı eşit değil ... grafik ile sutun birleşmeli"). Önceki ayrı CSS flex+gap
// tabanlı çubuk kolonları, satırlar arası gap payı yüzünden üstteki çizginin ay
// merkezleriyle piksel bazında hizalanamıyordu - burada HER İKİ panel de aynı xOf(i)
// fonksiyonuyla (çizgi grafiğiyle birebir aynı 1000 birimlik viewBox) konumlandırılır.
// Başlık + YoY lejantı artık grafiğin EN ALTINA alındı (önceden ortadaydı).
function KpiAylikGrafikBirlesik({
  veri, metrik, referansYillik, onAyTikla, seciliAy, gizliYillar = [], onYilToggle, metrikId,
  pastaAcik, pastaVeri, onPastaKapat, deltaVeri, deltaMetrik, deltaEtiket, deltaYillar = [], deltaTersYonlu = false,
  deltaGoster = true,
}) {
  const [hoverIdx, setHoverIdx] = useState(null);
  const refOnek = metrikId || metrik;
  const aylar = Object.keys(AY_SIRA).sort((a, b) => AY_SIRA[a] - AY_SIRA[b]);
  const N = aylar.length;
  const yillar = [...new Set(veri.map(v => v.yil))].filter(y => y !== "Tüm Yıllar Median").sort((a, b) => a - b);
  const tumMedianGizli = gizliYillar.includes("Tüm Yıllar Median");
  const degerSozluk = {};
  veri.forEach(v => { degerSozluk[`${v.ay}|${v.yil}`] = v[metrik]; });

  const referansGruplari = referansGruplariOlustur(referansYillik, yillar);
  const referansGizliMi = (i) => gizliYillar.includes(`ref|${refOnek}|${i}`);
  const referansGruplariGorunur = referansGruplari.filter((g, i) => !referansGizliMi(i));

  const gorunurYillar = yillar.filter(y => !gizliYillar.includes(y));
  const tumDegerler = veri.filter(v => gorunurYillar.includes(v.yil) || (v.yil === "Tüm Yıllar Median" && !tumMedianGizli))
    .map(v => v[metrik]).filter(v => v != null);
  referansGruplariGorunur.forEach(g => tumDegerler.push(g.deger));
  if (tumDegerler.length === 0) return <div style={{ fontSize: 12, color: "#94A3B8", padding: 20 }}>Veri yok</div>;
  const minV = Math.min(...tumDegerler), maxV = Math.max(...tumDegerler);
  const pad = (maxV - minV) * 0.15 || 0.05;
  const yMin = minV - pad, yMax = maxV + pad;
  const H = 150;
  const yOf = v => H - ((v - yMin) / (yMax - yMin)) * H;
  const yTicks = [0, 0.33, 0.66, 1].map(p => yMin + (yMax - yMin) * p);
  const xOf = i => (i + 0.5) / N * 1000;

  const POZITIF = deltaTersYonlu ? "#E24B4A" : "#1D9E75";
  const NEGATIF = deltaTersYonlu ? "#1D9E75" : "#E24B4A";
  const gecisler = [];
  for (let i = 1; i < deltaYillar.length; i++) {
    const onceki = deltaYillar[i - 1], simdi = deltaYillar[i];
    if (gizliYillar.includes(onceki) || gizliYillar.includes(simdi)) continue;
    gecisler.push({ onceki, simdi, kimlikRenk: YOY_RENK_PALETI[(i - 1) % YOY_RENK_PALETI.length] });
  }
  const bulDelta = (ay, yil) => (deltaVeri || []).find(v => v.ay === ay && v.yil === yil)?.[deltaMetrik];
  const deltaSatirlar = aylar.map(ay => gecisler.map(g => bulDelta(ay, g.simdi)));
  const deltaTumDegerler = deltaSatirlar.flat().filter(v => v != null);
  const maxAbs = Math.max(1e-9, ...deltaTumDegerler.map(v => Math.abs(v)));
  const ARA = 18, D = 110;
  const dMid = H + ARA + D / 2, dBarMax = D / 2 - 8;
  // deltaGoster=false ise (ör. PNG dışa aktarımı sırasında geçici olarak) Δ çubukları
  // ve alt lejant HİÇ render edilmez - TOTAL_H de sadece çizgi grafiğin yüksekliği
  // (H) olur, böylece html2canvas boş alan değil gerçek grafik yüksekliğini yakalar.
  const TOTAL_H = deltaGoster ? H + ARA + D : H;
  const cubukGenislik = Math.max(6, Math.min(16, Math.floor((1000 / N) * 0.6 / Math.max(1, gecisler.length))));

  return (
    <div>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginBottom: 8, fontSize: 10 }}>
        {yillar.map((yil, i) => {
          const gizli = gizliYillar.includes(yil);
          return (
            <span key={yil} onClick={() => onYilToggle && onYilToggle(yil)}
              style={{ color: gizli ? "#CBD5E1" : YIL_RENK_PALETI[i % YIL_RENK_PALETI.length], fontWeight: 600,
                cursor: onYilToggle ? "pointer" : "default", textDecoration: gizli ? "line-through" : "none", userSelect: "none" }}>
              {YIL_ISARET_SEMBOL[i % YIL_ISARET_SEMBOL.length]} {yil}
            </span>
          );
        })}
        <span onClick={() => onYilToggle && onYilToggle("Tüm Yıllar Median")}
          style={{ color: tumMedianGizli ? "#E2E8F0" : "#1E293B", fontWeight: 600,
            cursor: onYilToggle ? "pointer" : "default", textDecoration: tumMedianGizli ? "line-through" : "none", userSelect: "none" }}>
          ✕ Tüm Yıllar Median
        </span>
        {referansGruplari.map((g, i) => {
          const gizli = referansGizliMi(i);
          return (
            <span key={i} onClick={() => onYilToggle && onYilToggle(`ref|${refOnek}|${i}`)}
              style={{ color: gizli ? "#E2E8F0" : REFERANS_RENK_PALETI[i % REFERANS_RENK_PALETI.length], fontWeight: 600,
                cursor: onYilToggle ? "pointer" : "default", textDecoration: gizli ? "line-through" : "none", userSelect: "none" }}>
              ┈ Referans Hedef ({g.yillar.join(', ')}): %{g.deger}
            </span>
          );
        })}
      </div>
      <div style={{ display: "flex" }}>
        <div style={{ width: 40, flexShrink: 0, height: TOTAL_H, position: "relative" }}>
          <div style={{ position: "absolute", top: 0, left: 0, right: 4, height: H, display: "flex", flexDirection: "column", justifyContent: "space-between", alignItems: "flex-end" }}>
            {[...yTicks].reverse().map((v, i) => <span key={i} style={{ fontSize: 9, color: "#94A3B8" }}>%{v.toFixed(2)}</span>)}
          </div>
        </div>
        <div style={{ flex: 1, height: TOTAL_H, position: "relative" }}>
          <svg viewBox={`0 0 1000 ${TOTAL_H}`} preserveAspectRatio="none" style={{ width: "100%", height: "100%", display: "block", overflow: "visible" }}>
            {yTicks.map((v, i) => (
              <line key={i} x1={0} x2={1000} y1={yOf(v)} y2={yOf(v)} stroke="#EEF2F6" strokeWidth={1} vectorEffect="non-scaling-stroke" />
            ))}
            {referansGruplariGorunur.map((g, i) => (
              <line key={i} x1={0} x2={1000} y1={yOf(g.deger)} y2={yOf(g.deger)} stroke={REFERANS_RENK_PALETI[referansGruplari.indexOf(g) % REFERANS_RENK_PALETI.length]} strokeWidth={1.25}
                strokeDasharray="6,4" vectorEffect="non-scaling-stroke" />
            ))}
            <rect x={0} y={0} width={1000} height={TOTAL_H} fill="transparent"
              onMouseMove={e => {
                const kutu = e.currentTarget.ownerSVGElement.getBoundingClientRect();
                const oran = (e.clientX - kutu.left) / kutu.width;
                setHoverIdx(Math.min(Math.max(Math.floor(oran * N), 0), N - 1));
              }}
              onMouseLeave={() => setHoverIdx(null)} />
            {hoverIdx != null && (
              <line x1={xOf(hoverIdx)} x2={xOf(hoverIdx)} y1={0} y2={TOTAL_H}
                stroke="#CBD5E1" strokeWidth={1} strokeDasharray="3,3" vectorEffect="non-scaling-stroke" pointerEvents="none" />
            )}
            {!tumMedianGizli && (() => {
              const pts = aylar.map((ay, i) => {
                const v = degerSozluk[`${ay}|Tüm Yıllar Median`];
                return v == null ? null : [xOf(i), yOf(v)];
              }).filter(Boolean);
              return (
                <g>
                  <polyline points={pts.map(p => p.join(",")).join(" ")} fill="none" stroke="#1E293B" strokeWidth={1.5} strokeDasharray="5,3" vectorEffect="non-scaling-stroke" />
                  {pts.map((p, i) => <YilIsaretSVG key={i} sekil="x" cx={p[0]} cy={p[1]} boyut={2.6} renk="#1E293B" />)}
                </g>
              );
            })()}
            {yillar.map((yil, yi) => {
              if (gizliYillar.includes(yil)) return null;
              const renk = YIL_RENK_PALETI[yi % YIL_RENK_PALETI.length];
              const sekil = YIL_ISARET_SEKIL[yi % YIL_ISARET_SEKIL.length];
              const pts = aylar.map((ay, i) => {
                const v = degerSozluk[`${ay}|${yil}`];
                return v == null ? null : `${xOf(i)},${yOf(v)}`;
              }).filter(Boolean).join(" ");
              return (
                <g key={yil}>
                  <polyline points={pts} fill="none" stroke={renk} strokeWidth={1.75} vectorEffect="non-scaling-stroke" />
                  {aylar.map((ay, i) => {
                    const v = degerSozluk[`${ay}|${yil}`];
                    if (v == null) return null;
                    const secili = seciliAy?.ay === ay && seciliAy?.yil === yil;
                    return (
                      <YilIsaretSVG key={ay} sekil={sekil} cx={xOf(i)} cy={yOf(v)} boyut={2.8}
                        renk={renk} vurgulu={secili} cursor={onAyTikla ? "pointer" : "default"}
                        onClick={onAyTikla ? () => onAyTikla(ay, yil) : undefined} />
                    );
                  })}
                </g>
              );
            })}
            {deltaGoster && (
              <>
                <line x1={0} x2={1000} y1={dMid} y2={dMid} stroke="#CBD5E1" strokeWidth={1} vectorEffect="non-scaling-stroke" />
                {aylar.map((ay, i) => {
                  const degerler = deltaSatirlar[i];
                  const toplamGenislik = cubukGenislik * gecisler.length + Math.max(0, gecisler.length - 1) * 2;
                  return degerler.map((v, gi) => {
                    if (v == null) return null;
                    const h = (Math.abs(v) / maxAbs) * dBarMax;
                    const renk = v >= 0 ? POZITIF : NEGATIF;
                    const xBase = xOf(i) - toplamGenislik / 2 + gi * (cubukGenislik + 2);
                    const y = v >= 0 ? dMid - h : dMid;
                    return (
                      <rect key={`${i}-${gi}`} x={xBase} y={y} width={cubukGenislik} height={Math.max(h, 0.6)} fill={renk} rx={1.5}>
                        <title>{`${ay} ${gecisler[gi].onceki}→${gecisler[gi].simdi}: ${v >= 0 ? "+" : ""}${v}`}</title>
                      </rect>
                    );
                  });
                })}
              </>
            )}
          </svg>
          {hoverIdx != null && (() => {
            const ay = aylar[hoverIdx];
            const satirlar = [];
            yillar.forEach((yil, yi) => {
              if (gizliYillar.includes(yil)) return;
              const v = degerSozluk[`${ay}|${yil}`];
              if (v != null) satirlar.push({ etiket: String(yil), renk: YIL_RENK_PALETI[yi % YIL_RENK_PALETI.length], deger: v });
            });
            if (!tumMedianGizli) {
              const vm = degerSozluk[`${ay}|Tüm Yıllar Median`];
              if (vm != null) satirlar.push({ etiket: `${yillar.length} Yıl Median`, renk: "#94A3B8", deger: vm });
            }
            const deltaSatir = (deltaSatirlar[hoverIdx] || []).map((v, gi) => v == null ? null : { etiket: `Δ ${gecisler[gi].onceki}→${gecisler[gi].simdi}`, renk: gecisler[gi].kimlikRenk, deger: v }).filter(Boolean);
            if (satirlar.length === 0 && deltaSatir.length === 0) return null;
            return (
              <div style={{
                position: "absolute", top: 2, pointerEvents: "none", zIndex: 5,
                left: `${Math.min(Math.max((hoverIdx + 0.5) / N * 100, 14), 86)}%`, transform: "translateX(-50%)",
                background: "#1E293B", color: "#F8FAFC", borderRadius: 6, padding: "6px 10px",
                fontSize: 10, boxShadow: "0 4px 10px rgba(0,0,0,0.3)", whiteSpace: "nowrap"
              }}>
                <div style={{ fontWeight: 700, marginBottom: 3, color: "#E2E8F0" }}>{ay}</div>
                {satirlar.map(s => (
                  <div key={s.etiket} style={{ display: "flex", alignItems: "center", gap: 5 }}>
                    <span style={{ width: 7, height: 7, borderRadius: "50%", background: s.renk, display: "inline-block", flexShrink: 0 }} />
                    <span>{s.etiket}: <b>%{Number(s.deger).toFixed(3)}</b></span>
                  </div>
                ))}
                {deltaSatir.map(s => (
                  <div key={s.etiket} style={{ display: "flex", alignItems: "center", gap: 5 }}>
                    <span style={{ width: 7, height: 7, borderRadius: "50%", background: s.renk, display: "inline-block", flexShrink: 0 }} />
                    <span>{s.etiket}: <b>{s.deger >= 0 ? "+" : ""}{s.deger}</b></span>
                  </div>
                ))}
              </div>
            );
          })()}
          {pastaAcik && seciliAy && (
            <KpiReasonPastaGrafik veri={pastaVeri} ay={seciliAy.ay} yil={seciliAy.yil} metrikId={seciliAy.metrikId} onKapat={onPastaKapat} />
          )}
        </div>
      </div>
      <div style={{ display: "flex", marginLeft: 40 }}>
        {aylar.map(ay => (
          <div key={ay} style={{ flex: 1, textAlign: "center", fontSize: 9, color: "#94A3B8" }}>{ay.substring(0, 3)}</div>
        ))}
      </div>
      {deltaGoster && (
        <div style={{ display: "flex", alignItems: "center", gap: 12, marginTop: 10, marginLeft: 40, fontSize: 10, flexWrap: "wrap" }}>
          <b style={{ color: "#334155", fontSize: 11 }}>{deltaEtiket || "Yıldan Yıla Değişim"} ({deltaTersYonlu ? "azalış iyi" : "artış iyi"})</b>
          {gecisler.map(g => (
            <span key={`${g.onceki}-${g.simdi}`} style={{ display: "inline-flex", alignItems: "center", gap: 3, color: "#475569" }}>
              <span style={{ width: 8, height: 3, background: g.kimlikRenk, display: "inline-block", borderRadius: 2 }} />
              {g.onceki}→{g.simdi}
            </span>
          ))}
          <span style={{ color: "#1D9E75" }}>■ {deltaTersYonlu ? "azalış (iyi)" : "artış (iyi)"}</span>
          <span style={{ color: "#E24B4A" }}>■ {deltaTersYonlu ? "artış (kötü)" : "azalış (kötü)"}</span>
        </div>
      )}
    </div>
  );
}

// Veri / Ses Trafiği Hacmi: seçilen İKİ yıl arasında ay bazlı gruplu çubuk karşılaştırma
// (eski: sabit sonYil / sonYil-1 — artık yıl çifti kullanıcı tarafından seçilebiliyor).
function KpiDeltaBarGrafik({ veri, metrik, etiket, renk, yeniYil, eskiYil, birim = "TB" }) {
  if (!yeniYil || !eskiYil) return <div style={{ fontSize: 11, color: "#94A3B8", padding: 8 }}>Karşılaştırmak için iki yıl seçin.</div>;
  const aylar = Object.keys(AY_SIRA).sort((a, b) => AY_SIRA[a] - AY_SIRA[b]);
  const bul = (ay, yil) => veri.find(v => v.ay === ay && v.yil === yil)?.[metrik];
  const satirlar = aylar.map(ay => ({ ay, yeni: bul(ay, yeniYil), eski: bul(ay, eskiYil) }));
  const tumDegerler = satirlar.flatMap(s => [s.yeni, s.eski]).filter(v => v != null);
  const maxV = Math.max(1e-9, ...tumDegerler);
  const H = 140, N = aylar.length;
  const eskiRenk = "#B9C2CE";

  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", gap: 14, marginBottom: 6, fontSize: 10, flexWrap: "wrap" }}>
        <b style={{ color: "#334155", fontSize: 11 }}>{etiket}</b>
        <span style={{ color: eskiRenk, fontWeight: 600 }}>■ {eskiYil}</span>
        <span style={{ color: renk, fontWeight: 600 }}>■ {yeniYil}</span>
        <span style={{ color: "#94A3B8" }}>({birim})</span>
      </div>
      {/* NOT: dış satır eskiden sabit height=H + alignItems:flex-end taşıyordu - her ay
          kolonunun GERÇEK yüksekliği (yüzde etiketi + H + ay adı) H'den fazla olduğundan
          flex-end ile dibe yapışan kolonlar YUKARI taşıp üstteki başlık/legend satırına
          bindiriyordu (bkz. kullanıcı geri bildirimi: yüzdeler başlıkla üst üste binmiş).
          Dış satıra sabit yükseklik VERİLMEZ - sadece iç çubuk kutusu (aşağıda) H'ye sabit. */}
      <div style={{ display: "flex", gap: 3 }}>
        {satirlar.map(s => {
          const hEski = s.eski != null ? (s.eski / maxV) * H : 0;
          const hYeni = s.yeni != null ? (s.yeni / maxV) * H : 0;
          const degisim = (s.yeni != null && s.eski) ? ((s.yeni - s.eski) / s.eski) * 100 : null;
          return (
            <div key={s.ay} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center" }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: degisim == null ? "#CBD5E1" : (degisim >= 0 ? "#1D9E75" : "#E24B4A"), marginBottom: 2, whiteSpace: "nowrap" }}>
                {degisim == null ? "" : `${degisim >= 0 ? "+" : ""}${degisim.toFixed(0)}%`}
              </div>
              <div style={{ display: "flex", alignItems: "flex-end", gap: 2, height: H }}>
                <div title={`${eskiYil}: ${s.eski ?? "-"}`} style={{ width: 10, height: hEski, background: eskiRenk, borderRadius: "2px 2px 0 0" }} />
                <div title={`${yeniYil}: ${s.yeni ?? "-"}`} style={{ width: 10, height: hYeni, background: renk, borderRadius: "2px 2px 0 0" }} />
              </div>
              <div style={{ fontSize: 9, color: "#94A3B8", marginTop: 3 }}>{AY_KISALT[AY_SIRA[s.ay]]}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// Yıldan yıla (YoY) Δ çubukları — TÜM ardışık yıl geçişleri aynı anda, ay bazlı.
// tersYonlu=true: artış KÖTÜ (ör. Drop oranı) -> artış kırmızı, azalış yeşil (ters çevrilmiş).
// tersYonlu=false (varsayılan): artış İYİ (ör. KPI Availability) -> artış yeşil, azalış kırmızı.
// Renk SADECE yön (iyi/kötü) anlamına gelir; hangi yıl geçişi olduğu karışmasın diye
// (eskiden aynı renk hem yılı hem yönü kodluyordu) her geçiş kendi ay-içi SIRA konumuyla
// ve üstteki lejanttaki ayrı bir "kimlik" rengiyle (YOY_RENK_PALETI) ayrışır.
function KpiCokYilDeltaBarGrafik({ veri, metrik, etiket, yillar, gizliYillar = [], tersYonlu = false, gecisFiltre = null, solBosluk = 0 }) {
  const POZITIF = tersYonlu ? "#E24B4A" : "#1D9E75";
  const NEGATIF = tersYonlu ? "#1D9E75" : "#E24B4A";
  const aylar = Object.keys(AY_SIRA).sort((a, b) => AY_SIRA[a] - AY_SIRA[b]);
  // gecisFiltre verilirse (ör. Drop Oranı'ndaki çoklu seçim) SADECE seçilen yıl geçişleri
  // gösterilir - çok sayıda ince çubuğun ay başına üst üste sıkışıp zor okunması yerine
  // (bkz. kullanıcı geri bildirimi: "drop oranı çubukları çok küçük/zor anlaşılıyor")
  // daha az sayıda, daha geniş çubuklu bir görünüm; seçim azaldıkça çubuklar genişler.
  let gecisler = [];
  for (let i = 1; i < yillar.length; i++) {
    const onceki = yillar[i - 1], simdi = yillar[i];
    // gecisFiltre varsa (Drop Oranı'ndaki kendi seçim kutusu) bu geçişler KENDİ
    // filtresiyle kontrol edilir - üstteki grafiklerin genel legend'inden (gizliYillar)
    // bir yıl gizlenmiş olması, burada filtrede AÇIKÇA seçili bir geçişi silmemeli
    // (bkz. kullanıcı geri bildirimi: "2023-24 yılını kapattığımda drop oranında da
    // kapanıyor, filtrede seçili olsa bile gelmiyor"). gecisFiltre yoksa (bu bileşenin
    // tek başına/legend'e bağlı kullanıldığı durum) eski davranış (gizliYillar) geçerli.
    if (!gecisFiltre && (gizliYillar.includes(onceki) || gizliYillar.includes(simdi))) continue;
    if (gecisFiltre && !gecisFiltre.some(f => f.onceki === onceki && f.simdi === simdi)) continue;
    gecisler.push({ onceki, simdi, kimlikRenk: YOY_RENK_PALETI[(i - 1) % YOY_RENK_PALETI.length] });
  }
  if (gecisler.length === 0) return <div style={{ fontSize: 11, color: "#94A3B8", padding: 8 }}>Görüntülenecek yıl geçişi yok (seçili yıl(lar) legend'de/filtrede gizli).</div>;

  const genis = !!gecisFiltre; // filtreli (seçimli) modda daha büyük/belirgin çubuklar
  const bul = (ay, yil) => veri.find(v => v.ay === ay && v.yil === yil)?.[metrik];
  const satirlar = aylar.map(ay => ({ ay, degerler: gecisler.map(g => bul(ay, g.simdi)) }));
  const tumDegerler = satirlar.flatMap(s => s.degerler).filter(v => v != null);
  const maxAbs = Math.max(1e-9, ...tumDegerler.map(v => Math.abs(v)));
  const H = genis ? 190 : 160;
  const cubukGenislik = genis ? Math.max(12, Math.floor(42 / gecisler.length)) : 9;

  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 6, fontSize: 10, flexWrap: "wrap", marginLeft: solBosluk }}>
        <b style={{ color: "#334155", fontSize: 11 }}>{etiket}</b>
        {gecisler.map(g => (
          <span key={`${g.onceki}-${g.simdi}`} style={{ display: "inline-flex", alignItems: "center", gap: 3, color: "#475569" }}>
            <span style={{ width: 8, height: 3, background: g.kimlikRenk, display: "inline-block", borderRadius: 2 }} />
            {g.onceki}→{g.simdi}
          </span>
        ))}
        <span style={{ color: "#1D9E75" }}>■ {tersYonlu ? "azalış (iyi)" : "artış (iyi)"}</span>
        <span style={{ color: "#E24B4A" }}>■ {tersYonlu ? "artış (kötü)" : "azalış (kötü)"}</span>
      </div>
      {/* NOT: dış satıra sabit height VERİLMEZ (bkz. KpiDeltaBarGrafik'teki aynı not) -
          her ay kolonunun doğal yüksekliği (çubuk kutusu H + ay adı) zaten sabit ve eşit,
          dış satırı da sabitlemek fazladan taşmaya/başlıkla üst üste binmeye yol açıyordu.
          solBosluk > 0 ise (üstteki aylık grafiğin y-ekseni genişliğiyle aynı) - ay
          sütunları üstteki çizgi grafiğin ay sütunlarıyla DİKEY olarak hizalanır. */}
      <div style={{ display: "flex", gap: genis ? 4 : 2, marginLeft: solBosluk }}>
        {satirlar.map(s => (
          <div key={s.ay} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center" }}>
            <div style={{ position: "relative", height: H, width: "100%", display: "flex", justifyContent: "center", alignItems: "center", gap: genis ? 2 : 1 }}>
              {s.degerler.map((v, i) => {
                if (v == null) return <div key={i} style={{ width: cubukGenislik }} />;
                const h = (Math.abs(v) / maxAbs) * (H / 2 - 6);
                const renk = v >= 0 ? POZITIF : NEGATIF;
                const etiket = `${v >= 0 ? "+" : ""}${Number(v).toFixed(2)}`;
                return (
                  <div key={i} title={`${gecisler[i].onceki}→${gecisler[i].simdi}: ${v >= 0 ? "+" : ""}${v}`}
                    style={{ width: cubukGenislik, display: "flex", flexDirection: "column", alignItems: "center" }}>
                    <div style={{ height: H / 2, position: "relative", display: "flex", alignItems: "flex-end", justifyContent: "center" }}>
                      {v >= 0 && (
                        <>
                          <span style={{ position: "absolute", bottom: h + 3, left: "50%", transform: "translateX(-50%)", fontSize: genis ? 9.5 : 8, fontWeight: 700, color: renk, whiteSpace: "nowrap" }}>{etiket}</span>
                          <div style={{ width: cubukGenislik - 1, height: h, background: renk, borderRadius: "3px 3px 0 0" }} />
                        </>
                      )}
                    </div>
                    <div style={{ width: "100%", height: 1, background: "#CBD5E1" }} />
                    <div style={{ height: H / 2, position: "relative", display: "flex", alignItems: "flex-start", justifyContent: "center" }}>
                      {v < 0 && (
                        <>
                          <div style={{ width: cubukGenislik - 1, height: h, background: renk, borderRadius: "0 0 3px 3px" }} />
                          <span style={{ position: "absolute", top: h + 3, left: "50%", transform: "translateX(-50%)", fontSize: genis ? 9.5 : 8, fontWeight: 700, color: renk, whiteSpace: "nowrap" }}>{etiket}</span>
                        </>
                      )}
                    </div>
                    <div style={{ width: 8, height: 2, background: gecisler[i].kimlikRenk, borderRadius: 1, marginTop: 1 }} />
                  </div>
                );
              })}
            </div>
            <div style={{ fontSize: 9, color: "#94A3B8", marginTop: 3 }}>{AY_KISALT[AY_SIRA[s.ay]]}</div>
          </div>
        ))}
      </div>
    </div>
  );
}

const fmtYuzde = v => (v == null ? "-" : `%${Number(v).toFixed(3)}`);

// Aylık Median'ın "Veri Tablosu" görünümü — yıl x ay matrisi, 2G3G/LTE başlıkları
// kendi ton aileleriyle (TON_2G3G / TON_LTE) boyanır (profesyonel/analiz edilebilir görünüm).
function AylikMedianTablosu({ veri, yillar }) {
  const aylar = Object.keys(AY_SIRA).sort((a, b) => AY_SIRA[a] - AY_SIRA[b]);
  const bul = (ay, yil, alan) => veri.find(v => v.ay === ay && v.yil === yil)?.[alan];
  return (
    <div style={{ overflowX: "auto", border: "1px solid #EEF2F6", borderRadius: 8 }}>
      <table style={{ borderCollapse: "collapse", width: "100%", fontSize: 11 }}>
        <thead>
          <tr>
            <th style={{ ...TABLO_BASLIK_STIL, background: "#334155", textAlign: "left" }}>Ay</th>
            {yillar.map((y, i) => (
              <th key={`2g3g-${y}`} style={metrikBaslikStil(y === "Tüm Yıllar Median" ? TON_2G3G_MEDIAN : TON_2G3G[i % TON_2G3G.length])}>2G3G {y}</th>
            ))}
            {yillar.map((y, i) => (
              <th key={`lte-${y}`} style={metrikBaslikStil(y === "Tüm Yıllar Median" ? TON_LTE_MEDIAN : TON_LTE[i % TON_LTE.length])}>LTE {y}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {aylar.map((ay, i) => (
            <tr key={ay} style={{ background: i % 2 ? "#F8FAFC" : "#fff" }}>
              <td style={{ padding: "6px 10px", fontWeight: 600, color: "#475569" }}>{ay}</td>
              {yillar.map(y => <td key={`2g3g-${ay}-${y}`} style={{ padding: "6px 10px", textAlign: "right", color: "#334155" }}>{fmtYuzde(bul(ay, y, "kpi_2g3g_median"))}</td>)}
              {yillar.map(y => <td key={`lte-${ay}-${y}`} style={{ padding: "6px 10px", textAlign: "right", color: "#334155" }}>{fmtYuzde(bul(ay, y, "kpi_lte_median"))}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const kpiPngBtnStil = (yukleniyor) => ({
  padding: "4px 9px", borderRadius: 5, border: "1px solid #185FA5", background: yukleniyor ? "#E2E8F0" : "#fff",
  color: yukleniyor ? "#64748B" : "#185FA5", fontWeight: 600, fontSize: 11, cursor: yukleniyor ? "default" : "pointer", flexShrink: 0,
});
const kpiBaslikStil = { fontSize: 14, fontWeight: 600, color: "#0F172A", margin: "0 0 8px" };
const kpiKutuStil = { position: "relative", border: "1px solid #E2E8F0", borderRadius: 12, padding: 16, background: "#fff" };
const kpiSekmeBtnStil = (aktif) => ({
  height: 36, padding: "0 16px", border: "none", background: "transparent", cursor: "pointer", fontSize: 13,
  fontWeight: 600, color: aktif ? "#0369A1" : "#556070",
  borderBottom: aktif ? "2px solid #0369A1" : "2px solid transparent",
});

export default function KpiTrafikAvailability({ rol }) {
  // BOLGE: config.js (tek bölge, sabit)
  const [kpiSekme, setKpiSekme] = useState("grafikler");
  const [kpiReferans, setKpiReferans] = useState(null);
  const [kpiAylikMedian, setKpiAylikMedian] = useState({ yillar: [], veri: [] });
  const [kpiGunlukTumYillar, setKpiGunlukTumYillar] = useState({ yillar: [], veri: [] });
  const [kpiYoyTablo, setKpiYoyTablo] = useState([]);
  const [kpiGizliYillar, setKpiGizliYillar] = useState([]);
  const [kpiIndiriliyor, setKpiIndiriliyor] = useState(false);
  const [kpiSeciliAy, setKpiSeciliAy] = useState(null);
  const [kpiKesintiCapraz, setKpiKesintiCapraz] = useState(null);
  const [kpiHacimYeniYil, setKpiHacimYeniYil] = useState(null);
  const [kpiHacimEskiYil, setKpiHacimEskiYil] = useState(null);
  const [kpiDropGecisSecim, setKpiDropGecisSecim] = useState(null); // null = henüz varsayılan atanmadı
  const [kpiRefForm, setKpiRefForm] = useState({ metrik: "2g3g", yilBaslangic: "", yilBitis: "", deger: "" });
  const [kpiRefKaydediliyor, setKpiRefKaydediliyor] = useState(false);
  const [kpiRefMesaj, setKpiRefMesaj] = useState("");
  const [kpiPngIndiriliyor, setKpiPngIndiriliyor] = useState(false);
  const [kpiGrafiklerPngIndiriliyor, setKpiGrafiklerPngIndiriliyor] = useState(false);
  const [kpiYoyGizleGecici, setKpiYoyGizleGecici] = useState(false);
  const kpiVeriRef = useRef(null);
  const kpiGrafiklerRef = useRef(null);

  // Kendi sekmesi olduğu için artık "genel" sekmesine girilmesini beklemeden,
  // sayfa açılır açılmaz (mount'ta) veriyi çeker.
  useEffect(() => {
    authFetch(`${API}/kpi/referans?bolge=${BOLGE}`).then(r => r.json()).then(setKpiReferans).catch(() => {});
    authFetch(`${API}/kpi/aylik-median?bolge=${BOLGE}`).then(r => r.json()).then(setKpiAylikMedian).catch(() => {});
    authFetch(`${API}/kpi/gunluk-tum-yillar?bolge=${BOLGE}`).then(r => r.json()).then(setKpiGunlukTumYillar).catch(() => {});
    authFetch(`${API}/kpi/yoy-tablo?bolge=${BOLGE}`).then(r => r.json()).then(setKpiYoyTablo).catch(() => {});
  }, []);

  useEffect(() => {
    if (kpiHacimYeniYil != null || !kpiAylikMedian?.yillar?.length) return;
    const sayisalYillar = kpiAylikMedian.yillar.filter(y => typeof y === "number").sort((a, b) => a - b);
    if (sayisalYillar.length >= 2) {
      setKpiHacimYeniYil(sayisalYillar[sayisalYillar.length - 1]);
      setKpiHacimEskiYil(sayisalYillar[sayisalYillar.length - 2]);
    } else if (sayisalYillar.length === 1) {
      setKpiHacimYeniYil(sayisalYillar[0]);
    }
  }, [kpiAylikMedian, kpiHacimYeniYil]);

  // Drop Oranı çoklu seçim varsayılanı: SON 3 yılın karşılaştırması, yani son 2 geçiş
  // (ör. 2023,2024,2025,2026 varsa varsayılan: 2024→2025 ve 2025→2026 seçili gelir).
  useEffect(() => {
    if (kpiDropGecisSecim != null || !kpiAylikMedian?.yillar?.length) return;
    const sayisalYillar = kpiAylikMedian.yillar.filter(y => typeof y === "number").sort((a, b) => a - b);
    const tumGecisler = sayisalYillar.slice(1).map((yil, i) => `${sayisalYillar[i]}-${yil}`);
    setKpiDropGecisSecim(tumGecisler.slice(-2));
  }, [kpiAylikMedian, kpiDropGecisSecim]);

  const referansMap = useCallback((metrikKey) => {
    const obj = kpiReferans?.metrikler?.[metrikKey];
    const sonuc = {};
    if (obj) Object.entries(obj).forEach(([yil, v]) => { if (v?.referans != null) sonuc[yil] = v.referans; });
    return sonuc;
  }, [kpiReferans]);

  const kpiYilGizleAc = (yil) => {
    setKpiGizliYillar(prev => prev.includes(yil) ? prev.filter(y => y !== yil) : [...prev, yil]);
  };

  // metrikId: "2g3g" veya "lte" - hangi grafikten tıklandığı, pastanın 3G mi 4G mi
  // Data Lost Trafik oranı göstereceğini belirler (bkz. KpiReasonPastaGrafik).
  const kpiAySecimYap = (ay, yil, metrikId) => {
    if (kpiSeciliAy && kpiSeciliAy.ay === ay && kpiSeciliAy.yil === yil && kpiSeciliAy.metrikId === metrikId) {
      setKpiSeciliAy(null); setKpiKesintiCapraz(null); return;
    }
    setKpiSeciliAy({ ay, yil, metrikId });
    setKpiKesintiCapraz(null);
    authFetch(`${API}/kpi/kesinti-capraz?bolge=${BOLGE}&yil=${yil}&ay=${encodeURIComponent(ay)}`)
      .then(r => r.json()).then(setKpiKesintiCapraz).catch(() => setKpiKesintiCapraz([]));
  };

  const kpiExcelIndir = async () => {
    setKpiIndiriliyor(true);
    try {
      // Grafikler ekranında legend'den gizlenen yıllar/medyan çizgileri (kpiGizliYillar)
      // excel'deki 4 görsele de aynen uygulansın diye backend'e filtre olarak gönderilir.
      const gizliYillarParam = kpiGizliYillar.filter(y => typeof y === "number").join(",");
      const aylikMedyanGizli = kpiGizliYillar.includes("Tüm Yıllar Median") ? 1 : 0;
      const gunlukMedyanGizli = kpiGizliYillar.includes("Günlük Median") ? 1 : 0;
      const r = await authFetch(`${API}/kpi/excel-indir?bolge=${BOLGE}&gizli_yillar=${gizliYillarParam}&aylik_medyan_gizli=${aylikMedyanGizli}&gunluk_medyan_gizli=${gunlukMedyanGizli}`);
      if (!r.ok) throw new Error("indirme başarısız");
      const blob = await r.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = `KPI_Trafik_Availability_${BOLGE}.xlsx`;
      document.body.appendChild(a); a.click(); a.remove();
      window.URL.revokeObjectURL(url);
    } catch (e) {
      alert("Excel indirilemedi: " + e.message);
    } finally {
      setKpiIndiriliyor(false);
    }
  };

  const kpiDropGecisToggle = (gecisStr) => {
    setKpiDropGecisSecim(prev => (prev || []).includes(gecisStr) ? (prev || []).filter(g => g !== gecisStr) : [...(prev || []), gecisStr]);
  };

  // Veri/Ses Trafiği Hacmi sekmesini TEK BAŞINA png olarak indirir (buton ve diğer
  // sekmeler hariç - sadece kpiVeriRef'e bağlı kutu yakalanır). html2canvas npm paketi
  // kurulu olmayabileceğinden CDN'den tek seferlik lazy-load edilir.
  const kpiVeriPngIndir = async () => {
    if (!kpiVeriRef.current) return;
    setKpiPngIndiriliyor(true);
    try {
      if (!window.html2canvas) {
        await new Promise((resolve, reject) => {
          const s = document.createElement("script");
          s.src = "https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js";
          s.onload = resolve;
          s.onerror = () => reject(new Error("html2canvas yüklenemedi"));
          document.body.appendChild(s);
        });
      }
      const canvas = await window.html2canvas(kpiVeriRef.current, { backgroundColor: "#ffffff", scale: 2 });
      const url = canvas.toDataURL("image/png");
      const a = document.createElement("a");
      a.href = url; a.download = `Veri_Ses_Trafik_Hacmi_${BOLGE}.png`;
      document.body.appendChild(a); a.click(); a.remove();
    } catch (e) {
      alert("PNG oluşturulamadı: " + e.message);
    } finally {
      setKpiPngIndiriliyor(false);
    }
  };

  // "Grafikler" sekmesindeki 4 grafiği (2G3G/LTE Traffic Availability + Yıl İçi
  // Median 2G3G/LTE) TEK png olarak indirir - kpiGrafiklerRef'e bağlı kutu, yani
  // SADECE bu 4 grafik; altındaki "Yıldan Yıla Değişim — Drop Oranı" kutusu bu ref'in
  // DIŞINDA olduğundan png'ye dahil olmaz. 2G3G/LTE Traffic Availability grafiklerinin
  // kendi içine gömülü Δ çubukları + alt lejant, SADECE bu çekim sırasında geçici olarak
  // kpiYoyGizleGecici ile gizlenir (KpiAylikGrafikBirlesik'e deltaGoster={false}
  // geçilir) - ekranda hep görünür kalır, sadece png'ye binmez. O an legend'den
  // gizlenen yıllar (kpiGizliYillar) ekranda zaten filtrelenmiş göründüğü için
  // png de aynı filtreyle iner.
  const kpiGrafiklerPngIndir = async () => {
    if (!kpiGrafiklerRef.current) return;
    setKpiGrafiklerPngIndiriliyor(true);
    try {
      setKpiYoyGizleGecici(true);
      await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
      if (!window.html2canvas) {
        await new Promise((resolve, reject) => {
          const s = document.createElement("script");
          s.src = "https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js";
          s.onload = resolve;
          s.onerror = () => reject(new Error("html2canvas yüklenemedi"));
          document.body.appendChild(s);
        });
      }
      const canvas = await window.html2canvas(kpiGrafiklerRef.current, { backgroundColor: "#ffffff", scale: 2 });
      const url = canvas.toDataURL("image/png");
      const a = document.createElement("a");
      a.href = url; a.download = `KPI_Grafikler_${BOLGE}.png`;
      document.body.appendChild(a); a.click(); a.remove();
    } catch (e) {
      alert("PNG oluşturulamadı: " + e.message);
    } finally {
      setKpiYoyGizleGecici(false);
      setKpiGrafiklerPngIndiriliyor(false);
    }
  };

  // Referans/Hedef'i excel'den bağımsız, manuel yıl aralığı için ayarlar - excel şablonu
  // tüm yılları tek "Referans" kolonuyla taşıdığından farklı dönemler (ör. 2023-2024 /
  // 2025-2026) için farklı hedef excel üzerinden hiç ayrışmıyordu (bkz. kullanıcı geri
  // bildirimi: "hep 99,975 geliyor, 99,930 nerede").
  const kpiReferansKaydet = async () => {
    const { metrik, yilBaslangic, yilBitis, deger } = kpiRefForm;
    if (!yilBaslangic || !yilBitis || deger === "") { setKpiRefMesaj("Yıl aralığı ve değeri girin."); return; }
    setKpiRefKaydediliyor(true);
    setKpiRefMesaj("");
    try {
      const form = new URLSearchParams();
      form.set("bolge", BOLGE); form.set("metrik", metrik);
      form.set("yil_baslangic", yilBaslangic); form.set("yil_bitis", yilBitis);
      form.set("referans_deger", deger);
      const r = await authFetch(`${API}/kpi/referans-ayarla`, { method: "POST", body: form });
      const sonuc = await r.json();
      if (sonuc.basarili) {
        setKpiRefMesaj(`Kaydedildi: ${metrik} ${yilBaslangic}-${yilBitis} = %${deger}`);
        authFetch(`${API}/kpi/referans?bolge=${BOLGE}`).then(r2 => r2.json()).then(setKpiReferans).catch(() => {});
      } else {
        setKpiRefMesaj(sonuc.hata || "Kaydedilemedi.");
      }
    } catch (e) {
      setKpiRefMesaj("Kaydedilemedi: " + e.message);
    } finally {
      setKpiRefKaydediliyor(false);
    }
  };

  const yillarSayisal = (kpiAylikMedian.yillar || []).filter(y => typeof y === "number").sort((a, b) => a - b);
  const tabloYillar = kpiAylikMedian.yillar?.length ? [...yillarSayisal, "Tüm Yıllar Median"] : [];

  // Drop Oranı - çoklu seçim: kullanıcı birden fazla yıl geçişini (ör. 2024→2025 VE
  // 2025→2026) aynı anda işaretleyip karşılaştırabilir; az sayıda ince çubuk yerine
  // seçilenler daha geniş/belirgin çizilir (bkz. KpiCokYilDeltaBarGrafik - gecisFiltre).
  const dropGecisSecenekleri = yillarSayisal.slice(1).map((yil, i) => ({ onceki: yillarSayisal[i], simdi: yil }));
  const dropGecisFiltre = (kpiDropGecisSecim && kpiDropGecisSecim.length)
    ? dropGecisSecenekleri.filter(g => kpiDropGecisSecim.includes(`${g.onceki}-${g.simdi}`))
    : dropGecisSecenekleri;

  return (
    <div style={{ padding: 16, fontFamily: "Inter, system-ui, sans-serif", color: "#0F172A" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", marginBottom: 14, flexWrap: "wrap", gap: 10 }}>
        <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
          <h2 style={{ margin: 0, fontFamily: "'Space Grotesk', Inter, sans-serif", fontSize: 20, fontWeight: 600, color: "#0F172A" }}>KPI Trafik Availability — {BOLGE}</h2>
          <div style={{ fontSize: 13, color: "#556070" }}>Günlük ve aylık availability, referans hedefe göre sapma, drop ve trafik hacmi.</div>
        </div>
        <button onClick={kpiExcelIndir} disabled={kpiIndiriliyor} style={{
          height: 36, padding: "0 14px", borderRadius: 8, border: "1px solid #0369A1", background: kpiIndiriliyor ? "#E2E8F0" : "#0369A1",
          color: kpiIndiriliyor ? "#64748B" : "#fff", fontWeight: 600, fontSize: 12.5, cursor: kpiIndiriliyor ? "default" : "pointer"
        }}>{kpiIndiriliyor ? "İndiriliyor..." : "⬇️ Excel İndir"}</button>
      </div>

      {rol === "yetkili" && (
        <div style={{ ...kpiKutuStil, marginBottom: 16, background: "#F8FAFC" }}>
          <div style={{ fontSize: 12, fontWeight: 700, color: "#334155", marginBottom: 8 }}>Referans Hedef Düzenle (excel'den bağımsız, manuel)</div>
          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap", fontSize: 12 }}>
            <select value={kpiRefForm.metrik} onChange={e => setKpiRefForm(f => ({ ...f, metrik: e.target.value }))}
              style={{ padding: "4px 8px", borderRadius: 5, border: "1px solid #CBD5E1" }}>
              <option value="2g3g">2G3G Availability</option>
              <option value="lte">LTE Availability</option>
              <option value="drop_2g3g">2G3G Drop</option>
              <option value="drop_erab">ERAB Drop</option>
            </select>
            <input type="number" placeholder="Başlangıç Yıl" value={kpiRefForm.yilBaslangic}
              onChange={e => setKpiRefForm(f => ({ ...f, yilBaslangic: e.target.value }))}
              style={{ width: 100, padding: "4px 8px", borderRadius: 5, border: "1px solid #CBD5E1" }} />
            <span style={{ color: "#94A3B8" }}>→</span>
            <input type="number" placeholder="Bitiş Yıl" value={kpiRefForm.yilBitis}
              onChange={e => setKpiRefForm(f => ({ ...f, yilBitis: e.target.value }))}
              style={{ width: 100, padding: "4px 8px", borderRadius: 5, border: "1px solid #CBD5E1" }} />
            <input type="number" step="0.001" placeholder="Referans (%)" value={kpiRefForm.deger}
              onChange={e => setKpiRefForm(f => ({ ...f, deger: e.target.value }))}
              style={{ width: 120, padding: "4px 8px", borderRadius: 5, border: "1px solid #CBD5E1" }} />
            <button onClick={kpiReferansKaydet} disabled={kpiRefKaydediliyor} style={{
              padding: "6px 14px", borderRadius: 6, border: "1px solid #185FA5", background: kpiRefKaydediliyor ? "#E2E8F0" : "#185FA5",
              color: kpiRefKaydediliyor ? "#64748B" : "#fff", fontWeight: 600, cursor: kpiRefKaydediliyor ? "default" : "pointer"
            }}>{kpiRefKaydediliyor ? "Kaydediliyor..." : "Kaydet"}</button>
            {kpiRefMesaj && <span style={{ color: "#475569" }}>{kpiRefMesaj}</span>}
          </div>
        </div>
      )}

      <div style={{ display: "flex", gap: 4, marginBottom: 18, borderBottom: "1px solid #E2E8F0" }}>
        <button style={kpiSekmeBtnStil(kpiSekme === "grafikler")} onClick={() => setKpiSekme("grafikler")}>📈 Grafikler</button>
        <button style={kpiSekmeBtnStil(kpiSekme === "aylik")} onClick={() => setKpiSekme("aylik")}>🗓️ Aylık Median</button>
        <button style={kpiSekmeBtnStil(kpiSekme === "veri")} onClick={() => setKpiSekme("veri")}>📋 Veri / Ses Trafiği Hacmi</button>
      </div>

      {kpiSekme === "grafikler" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 26 }}>
          <KpiGunNot rol={rol} />
          <div style={{ display: "flex", justifyContent: "flex-end" }}>
            <button onClick={kpiGrafiklerPngIndir} disabled={kpiGrafiklerPngIndiriliyor} style={kpiPngBtnStil(kpiGrafiklerPngIndiriliyor)}>
              {kpiGrafiklerPngIndiriliyor ? "Oluşturuluyor..." : "📷 4 Grafiği PNG İndir"}
            </button>
          </div>
          <div ref={kpiGrafiklerRef} style={{ display: "flex", flexDirection: "column", gap: 26, background: "#fff" }}>
            <div style={{ display: "flex", gap: 20, flexWrap: "wrap" }}>
              <div style={{ flex: "1 1 420px", minWidth: 0 }}>
                <h3 style={{ ...kpiBaslikStil, color: TON_2G3G_MEDIAN }}>2G3G Traffic Availability (%)</h3>
                <div style={kpiKutuStil}>
                  <KpiAylikGrafikBirlesik veri={kpiAylikMedian.veri} metrik="kpi_2g3g_median" referansYillik={referansMap("2g3g")} metrikId="2g3g"
                    onAyTikla={(ay, yil) => kpiAySecimYap(ay, yil, "2g3g")} seciliAy={kpiSeciliAy} gizliYillar={kpiGizliYillar} onYilToggle={kpiYilGizleAc}
                    pastaAcik={!!kpiSeciliAy && kpiSeciliAy.metrikId === "2g3g"} pastaVeri={kpiKesintiCapraz} onPastaKapat={() => { setKpiSeciliAy(null); setKpiKesintiCapraz(null); }}
                    deltaVeri={kpiYoyTablo} deltaMetrik="kpi_2g3g_delta" deltaEtiket="2G3G Availability Δ" deltaYillar={yillarSayisal} deltaTersYonlu={false}
                    deltaGoster={!kpiYoyGizleGecici} />
                </div>
              </div>
              <div style={{ flex: "1 1 420px", minWidth: 0 }}>
                <h3 style={{ ...kpiBaslikStil, color: TON_LTE_MEDIAN }}>LTE Traffic Availability (%)</h3>
                <div style={kpiKutuStil}>
                  <KpiAylikGrafikBirlesik veri={kpiAylikMedian.veri} metrik="kpi_lte_median" referansYillik={referansMap("lte")} metrikId="lte"
                    onAyTikla={(ay, yil) => kpiAySecimYap(ay, yil, "lte")} seciliAy={kpiSeciliAy} gizliYillar={kpiGizliYillar} onYilToggle={kpiYilGizleAc}
                    pastaAcik={!!kpiSeciliAy && kpiSeciliAy.metrikId === "lte"} pastaVeri={kpiKesintiCapraz} onPastaKapat={() => { setKpiSeciliAy(null); setKpiKesintiCapraz(null); }}
                    deltaVeri={kpiYoyTablo} deltaMetrik="kpi_lte_delta" deltaEtiket="LTE Availability Δ" deltaYillar={yillarSayisal} deltaTersYonlu={false}
                    deltaGoster={!kpiYoyGizleGecici} />
                </div>
              </div>
            </div>
            <div style={{ display: "flex", gap: 20, flexWrap: "wrap" }}>
              <div style={{ flex: "1 1 600px", minWidth: 0 }}>
                <h3 style={{ ...kpiBaslikStil, color: TON_2G3G_MEDIAN }}>Yıl İçi Median — 2G3G</h3>
                <div style={kpiKutuStil}>
                  <KpiGunlukCizgiCokYil veri={kpiGunlukTumYillar.veri} yillar={kpiGunlukTumYillar.yillar} metrikOnek="kpi_2g3g"
                    referansYillik={referansMap("2g3g")} gizliYillar={kpiGizliYillar} onYilToggle={kpiYilGizleAc} />
                </div>
              </div>
              <div style={{ flex: "1 1 600px", minWidth: 0 }}>
                <h3 style={{ ...kpiBaslikStil, color: TON_LTE_MEDIAN }}>Yıl İçi Median — LTE</h3>
                <div style={kpiKutuStil}>
                  <KpiGunlukCizgiCokYil veri={kpiGunlukTumYillar.veri} yillar={kpiGunlukTumYillar.yillar} metrikOnek="kpi_lte"
                    referansYillik={referansMap("lte")} gizliYillar={kpiGizliYillar} onYilToggle={kpiYilGizleAc} />
                </div>
              </div>
            </div>
          </div>
          <div>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 8, marginBottom: 8 }}>
              <h3 style={{ ...kpiBaslikStil, margin: 0 }}>Yıldan Yıla Değişim — Drop Oranı (artış kötü)</h3>
              {dropGecisSecenekleri.length > 1 && (
                <details style={{ position: "relative", fontSize: 12 }}>
                  <summary style={{
                    cursor: "pointer", padding: "6px 12px", border: "1px solid #CBD5E1", borderRadius: 6,
                    color: "#334155", fontWeight: 600, userSelect: "none"
                  }}>
                    Karşılaştırılacak geçişler ({(kpiDropGecisSecim || []).length} seçili)
                  </summary>
                  <div style={{
                    position: "absolute", right: 0, zIndex: 6, marginTop: 4, background: "#fff",
                    border: "1px solid #E2E8F0", borderRadius: 8, boxShadow: "0 6px 16px rgba(0,0,0,0.14)",
                    padding: 10, display: "flex", flexDirection: "column", gap: 6, minWidth: 130
                  }}>
                    {dropGecisSecenekleri.map(g => {
                      const key = `${g.onceki}-${g.simdi}`;
                      const secili = (kpiDropGecisSecim || []).includes(key);
                      return (
                        <label key={key} style={{ display: "flex", alignItems: "center", gap: 6, cursor: "pointer", userSelect: "none", color: secili ? "#185FA5" : "#334155", fontWeight: secili ? 700 : 500 }}>
                          <input type="checkbox" checked={secili} onChange={() => kpiDropGecisToggle(key)} />
                          {g.onceki}→{g.simdi}
                        </label>
                      );
                    })}
                  </div>
                </details>
              )}
            </div>
            <div style={{ ...kpiKutuStil, display: "flex", flexDirection: "column", gap: 22 }}>
              <KpiCokYilDeltaBarGrafik veri={kpiYoyTablo} metrik="drop_2g3g_delta" etiket="2G3G Drop Δ" yillar={yillarSayisal} gizliYillar={kpiGizliYillar} tersYonlu={true} gecisFiltre={dropGecisFiltre} />
              <KpiCokYilDeltaBarGrafik veri={kpiYoyTablo} metrik="drop_erab_delta" etiket="ERAB Drop Δ" yillar={yillarSayisal} gizliYillar={kpiGizliYillar} tersYonlu={true} gecisFiltre={dropGecisFiltre} />
            </div>
          </div>
        </div>
      )}

      {kpiSekme === "aylik" && (
        <div>
          <KpiBullet veri={kpiAylikMedian.veri} referansMap={referansMap} />
          <h3 style={kpiBaslikStil}>Aylık Median — 2G3G / LTE Traffic Availability</h3>
          <AylikMedianTablosu veri={kpiAylikMedian.veri} yillar={tabloYillar} />
        </div>
      )}

      {kpiSekme === "veri" && (
        <div>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 10, marginBottom: 18 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 12 }}>
              <span style={{ color: "#64748B", fontWeight: 600 }}>Karşılaştırılacak yıllar:</span>
              <select value={kpiHacimEskiYil ?? ""} onChange={e => setKpiHacimEskiYil(Number(e.target.value))}
                style={{ padding: "4px 8px", borderRadius: 5, border: "1px solid #CBD5E1", fontSize: 12 }}>
                {yillarSayisal.map(y => <option key={y} value={y}>{y}</option>)}
              </select>
              <span style={{ color: "#94A3B8" }}>→</span>
              <select value={kpiHacimYeniYil ?? ""} onChange={e => setKpiHacimYeniYil(Number(e.target.value))}
                style={{ padding: "4px 8px", borderRadius: 5, border: "1px solid #CBD5E1", fontSize: 12 }}>
                {yillarSayisal.map(y => <option key={y} value={y}>{y}</option>)}
              </select>
            </div>
            <button onClick={kpiVeriPngIndir} disabled={kpiPngIndiriliyor} style={{
              padding: "7px 14px", borderRadius: 6, border: "1px solid #185FA5", background: kpiPngIndiriliyor ? "#E2E8F0" : "#fff",
              color: kpiPngIndiriliyor ? "#64748B" : "#185FA5", fontWeight: 600, fontSize: 12, cursor: kpiPngIndiriliyor ? "default" : "pointer"
            }}>{kpiPngIndiriliyor ? "Oluşturuluyor..." : "📷 PNG İndir"}</button>
          </div>

          <div ref={kpiVeriRef} style={{ background: "#fff" }}>
            <h3 style={kpiBaslikStil}>Veri Trafiği Hacmi <span style={{ fontWeight: 500, fontSize: 11, color: "#94A3B8" }}>(kullanıcıların şebekede taşıdığı toplam veri miktarı — TB, aylık toplam)</span></h3>
            <div style={{ ...kpiKutuStil, display: "flex", flexDirection: "column", gap: 20, marginBottom: 22 }}>
              <KpiDeltaBarGrafik veri={kpiAylikMedian.veri} metrik="data_volume_2g_toplam" etiket="2G Data Volume" renk={TON_2G3G[1]} yeniYil={kpiHacimYeniYil} eskiYil={kpiHacimEskiYil} birim="TB" />
              <KpiDeltaBarGrafik veri={kpiAylikMedian.veri} metrik="data_volume_3g_toplam" etiket="3G Data Volume" renk={TON_2G3G[3]} yeniYil={kpiHacimYeniYil} eskiYil={kpiHacimEskiYil} birim="TB" />
              <KpiDeltaBarGrafik veri={kpiAylikMedian.veri} metrik="data_volume_lte_toplam" etiket="LTE Data Volume" renk={TON_LTE[2]} yeniYil={kpiHacimYeniYil} eskiYil={kpiHacimEskiYil} birim="TB" />
            </div>

            <h3 style={kpiBaslikStil}>Ses Trafiği Hacmi <span style={{ fontWeight: 500, fontSize: 11, color: "#94A3B8" }}>(Erlang — eşzamanlı aktif çağrı/kanal yoğunluğu, aylık toplam)</span></h3>
            <div style={{ ...kpiKutuStil, display: "flex", flexDirection: "column", gap: 20 }}>
              <KpiDeltaBarGrafik veri={kpiAylikMedian.veri} metrik="ses_trafik_2g_toplam" etiket="2G Ses Trafiği" renk={TON_2G3G[1]} yeniYil={kpiHacimYeniYil} eskiYil={kpiHacimEskiYil} birim="Erlang" />
              <KpiDeltaBarGrafik veri={kpiAylikMedian.veri} metrik="ses_trafik_3g_toplam" etiket="3G Ses Trafiği" renk={TON_2G3G[3]} yeniYil={kpiHacimYeniYil} eskiYil={kpiHacimEskiYil} birim="Erlang" />
              <KpiDeltaBarGrafik veri={kpiAylikMedian.veri} metrik="ses_trafik_45g_toplam" etiket="4.5G Ses Trafiği" renk={TON_LTE[2]} yeniYil={kpiHacimYeniYil} eskiYil={kpiHacimEskiYil} birim="Erlang" />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}