// Kontrol Merkezi: canlı şebeke haritası (3B il blokları), "Bugün" paneli ve son kesintiler şeridi.
// Veriler /merkez/ozet'ten gelir (mevcut hesapların özeti; yeni hesap yok).
import { useEffect, useState } from "react";
import { DURUM_RENK, BASLIK_FONT, FONT, tr } from "./tema";

// 700x480'lik zemin üzerinde il bloklarının yerleşimi (ilk 4 il için elle, fazlası ızgara)
const YERLESIM = [[30, 30, 300, 220], [360, 30, 300, 170], [370, 230, 230, 210], [60, 280, 270, 170]];
const yerlesim = (i, n) => {
  if (n <= 4) return YERLESIM[i];
  const sutun = Math.ceil(Math.sqrt(n)), w = 640 / sutun, h = 420 / Math.ceil(n / sutun);
  return [30 + (i % sutun) * w, 30 + Math.floor(i / sutun) * h, w - 20, h - 20];
};

export default function Merkez({ t, authFetch, onModul, onSaha }) {
  const [veri, setVeri] = useState(null);
  const [hata, setHata] = useState("");
  const [secIl, setSecIl] = useState(0);

  useEffect(() => {
    authFetch("/merkez/ozet").then((r) => r.json()).then((d) => {
      if (d.hata) setHata(d.hata); else setVeri(d);
    }).catch((e) => setHata(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (hata) return <div style={{ padding: 32, color: "#EF4444" }}>Özet alınamadı: {hata}</div>;
  if (!veri) return <div style={{ padding: 32, color: t.ikincil }}>Kontrol merkezi yükleniyor…</div>;

  const iller = veri.iller || [];
  const maxSaha = Math.max(1, ...iller.map((i) => i.saha));
  const il = iller[secIl] || {};
  const kart = { padding: "14px 16px", borderRadius: 14, border: `1px solid ${t.cizgi}`, background: t.kart };
  const serit = (veri.serit || []).concat(veri.serit || []);

  return (
    <div style={{ display: "flex", flexDirection: "column", minHeight: "calc(100vh - 71px)", fontFamily: FONT }}>
      <div style={{ flex: 1, display: "flex", flexWrap: "wrap", minHeight: 0 }}>
        <main style={{ flex: "999 1 560px", minWidth: 0, position: "relative", overflow: "hidden", background: t.haritaZemin }}>
          <div style={{ position: "absolute", left: 28, top: 22, zIndex: 2 }}>
            <div style={{ fontSize: 12, letterSpacing: 3, color: t.vurgu }}>CANLI ŞEBEKE HARİTASI</div>
            <div style={{ fontSize: 13, color: t.ikincil, marginTop: 4, maxWidth: 520 }}>
              Blok yüksekliği = saha sayısı · renk = son 30 günde saha başına kesinti (bölge ortalamasına göre) · bir ile tıklayın
            </div>
          </div>
          <div style={{ position: "absolute", right: 24, top: 22, display: "flex", gap: 14, fontSize: 12, color: t.ikincil, zIndex: 2 }}>
            {[["normal", "Normal"], ["dikkat", "Dikkat"], ["kritik", "Kritik"]].map(([k, ad]) => (
              <span key={k}><span style={{ display: "inline-block", width: 10, height: 10, borderRadius: 3, background: DURUM_RENK[k] }} /> {ad}</span>
            ))}
          </div>
          <div style={{ height: 640, perspective: 1600, display: "flex", alignItems: "center", justifyContent: "center" }}>
            <div style={{ position: "relative", width: 700, height: 480, transformStyle: "preserve-3d", transform: "rotateX(58deg) rotateZ(-32deg)",
              backgroundImage: `linear-gradient(${t.izgara} 1px, transparent 1px), linear-gradient(90deg, ${t.izgara} 1px, transparent 1px)`,
              backgroundSize: "40px 40px", border: `1px solid ${t.cizgi}`, borderRadius: 24 }}>
              {iller.map((x, i) => {
                const [px, py, pw, ph] = yerlesim(i, iller.length);
                const renk = DURUM_RENK[x.durum] || DURUM_RENK.normal;
                const ust = 20 + 70 * x.saha / maxSaha, sec = i === secIl;
                return (
                  <button key={x.il} className="sn-il" onClick={() => setSecIl(i)} aria-label={x.il}
                    style={{ position: "absolute", left: px, top: py, width: pw, height: ph, padding: 0, border: "none",
                      background: "transparent", cursor: "pointer", transformStyle: "preserve-3d" }}>
                    {[0, 1, 2, 3, 4].map((j) => (
                      <span key={j} style={{ position: "absolute", inset: 0, borderRadius: 18, border: `1.5px solid ${renk}`,
                        background: j === 4 ? renk + (sec ? "66" : "38") : "transparent", transform: `translateZ(${Math.round(ust * j / 4)}px)`,
                        boxShadow: j === 4 && sec ? `0 0 40px ${renk}` : "none" }} />
                    ))}
                    <span style={{ position: "absolute", left: "50%", top: "50%", transformOrigin: "0 0", whiteSpace: "nowrap",
                      transform: `translateZ(${ust}px) rotateZ(32deg) rotateX(-58deg) translate(-50%, -100%)`,
                      display: "flex", flexDirection: "column", alignItems: "center", gap: 4 }}>
                      <svg width="22" height="34" viewBox="0 0 22 34" aria-hidden="true">
                        <path d="M4 33L10 6M18 33L12 6M6 24h10M8 15h6M11 6V1" fill="none" stroke={t.yazi} strokeWidth="1.6" strokeLinecap="round" />
                        <circle className="sn-anim" cx="11" cy="2" r="2" fill={renk} style={{ animation: "snIsik 1.2s infinite" }} />
                      </svg>
                      <span style={{ fontFamily: BASLIK_FONT, fontSize: 16, fontWeight: 600, padding: "4px 10px", borderRadius: 8,
                        background: t.kart, color: t.yazi, border: `1px solid ${renk}` }}>{x.il} · {x.saha}</span>
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </main>

        <aside style={{ flex: "1 1 300px", maxWidth: 380, boxSizing: "border-box", padding: 20, background: t.panel,
          borderLeft: `1px solid ${t.cizgi}`, display: "flex", flexDirection: "column", gap: 14, color: t.yazi }}>
          <div style={{ fontSize: 12, letterSpacing: 3, color: t.vurgu }}>BUGÜN · {veri.son_tarih ? veri.son_tarih.split("-").reverse().join(".") : "-"}</div>
          <div style={{ ...kart, border: `1px solid ${DURUM_RENK[il.durum] || t.cizgi}` }}>
            <div style={{ fontSize: 12, color: t.ikincil }}>Seçili il</div>
            <div style={{ fontFamily: BASLIK_FONT, fontSize: 24, fontWeight: 600, margin: "4px 0" }}>{il.il || "-"}</div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 10, fontSize: 13 }}>
              <div><div style={{ color: t.ikincil }}>Saha</div><b style={{ fontSize: 18 }}>{tr(il.saha)}</b></div>
              <div><div style={{ color: t.ikincil }}>Son gün kesinti</div><b style={{ fontSize: 18 }}>{tr(il.son_gun)}</b></div>
              <div><div style={{ color: t.ikincil }}>Son 30 gün</div><b style={{ fontSize: 18 }}>{tr(il.son30)}</b></div>
              <div><div style={{ color: t.ikincil }}>{veri.yil} toplam</div><b style={{ fontSize: 18 }}>{tr(il.yil_kesinti)}</b></div>
            </div>
          </div>
          <button className="sn-dugme" onClick={() => onModul("aku")} style={{ ...kart, textAlign: "left", cursor: "pointer", color: t.yazi,
            border: "1px solid rgba(239,68,68,.5)", fontFamily: FONT }}>
            <div style={{ fontSize: 12, color: "#EF4444" }}>Kritik akü</div>
            <div style={{ fontSize: 14, marginTop: 4 }}><b style={{ fontSize: 20 }}>{tr(veri.kritik_aku)}</b> saha · Akü Takip'te kritik / tekrar uyarı</div>
          </button>
          <button className="sn-dugme" onClick={() => onModul("akademik")} style={{ ...kart, textAlign: "left", cursor: "pointer", color: t.yazi,
            border: "1px solid rgba(245,158,11,.55)", fontFamily: FONT }}>
            <div style={{ fontSize: 12, color: "#D97706" }}>Son anomali günü (2G3G)</div>
            <div style={{ fontSize: 14, marginTop: 4 }}>
              {veri.son_anomali
                ? <><b>{veri.son_anomali.tarih.split("-").reverse().join(".")}</b> · {tr(veri.son_anomali.deger, 3)} ({tr(veri.son_anomali.z, 1)})</>
                : "Anomali yok / KPI verisi yok"}
            </div>
          </button>
          <div style={kart}>
            <div style={{ fontSize: 12, color: t.ikincil, marginBottom: 8 }}>En öncelikli sahalar (AHP-TOPSIS, {veri.yil})</div>
            <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
              {(veri.oncelikli || []).map((o) => (
                <button key={o.site_id} onClick={() => onSaha(o.site_id)} className="sn-mod"
                  style={{ display: "flex", justifyContent: "space-between", padding: "6px 8px", border: "none", borderRadius: 8,
                    background: "transparent", color: t.yazi, cursor: "pointer", fontSize: 14, fontFamily: FONT }}>
                  <b>{o.site_id}</b><span style={{ color: t.ikincil }}>{o.sira}. · {o.il}</span>
                </button>
              ))}
            </div>
          </div>
        </aside>
      </div>

      <div style={{ height: 46, display: "flex", alignItems: "center", overflow: "hidden", borderTop: `1px solid ${t.cizgi}`,
        background: t.panel, fontSize: 13, color: t.yazi }}>
        <div style={{ flex: "0 0 auto", padding: "0 18px", height: "100%", display: "flex", alignItems: "center",
          background: "#38BDF8", color: "#04121F", fontWeight: 600, letterSpacing: 1, zIndex: 1 }}>SON KESİNTİLER</div>
        <div className="sn-anim" style={{ display: "flex", gap: 40, whiteSpace: "nowrap", paddingLeft: 24, animation: "snKay 40s linear infinite" }}>
          {serit.map((s, i) => (
            <button key={i} onClick={() => onSaha(s.site_id)} style={{ border: "none", background: "transparent", color: t.yazi,
              cursor: "pointer", fontSize: 13, fontFamily: FONT, padding: 0 }}>
              <b>{s.site_id}</b> <span style={{ color: t.ikincil }}>· {s.neden} · {s.sure} sa · {s.tarih.slice(8, 10)}.{s.tarih.slice(5, 7)}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
