// Uygulama kabuğu: üst çubuk (logo, saha arama kartı, tema, animasyon, kullanıcı) ve sol modül rayı.
// Modüllerin içeriği değişmeden children olarak gösterilir.
import { useEffect, useRef, useState } from "react";
import { NabizLogo, Ikon, rolModulleri, BASLIK_FONT, FONT, DURUM_RENK, tr, MODUL_ACIKLAMA } from "./tema";

const SON_ANAHTAR = "sonBakilanSahalar";
const sonBakilanlar = () => { try { return JSON.parse(localStorage.getItem(SON_ANAHTAR)) || []; } catch { return []; } };

export default function Kabuk({ t, tema, setTema, animasyon, setAnimasyon, kullanici, aktifEkran, setAktifEkran, onSahayaGit,
  authFetch, arananSaha, setArananSaha, onSifre, onCikis, children }) {
  const [ara, setAra] = useState("");
  const [kartVeri, setKartVeri] = useState(null);
  const [yukleniyor, setYukleniyor] = useState(false);
  const [son, setSon] = useState(sonBakilanlar);
  const [menu, setMenu] = useState(false);
  const kutu = useRef(null);
  const moduller = rolModulleri(kullanici.rol);

  const getir = async (id) => {
    const sid = (id || "").trim().toUpperCase();
    if (!sid) return;
    setAra(sid); setYukleniyor(true);
    try {
      const d = await (await authFetch(`/saha-ozet/${encodeURIComponent(sid)}`)).json();
      setKartVeri(d);
      if (d && !d.bulunamadi && !d.hata) {
        const yeni = [d.site_id, ...sonBakilanlar().filter((x) => x !== d.site_id)].slice(0, 3);
        localStorage.setItem(SON_ANAHTAR, JSON.stringify(yeni)); setSon(yeni);
      }
    } catch (e) { setKartVeri({ hata: e.message }); }
    setYukleniyor(false);
  };

  // Ana ekrandan (harita, öncelik listesi, şerit) gelen saha açma istekleri
  useEffect(() => {
    if (arananSaha) { getir(arananSaha.id); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [arananSaha]);

  useEffect(() => {
    const disari = (e) => { if (kutu.current && !kutu.current.contains(e.target)) { setKartVeri(null); setMenu(false); } };
    document.addEventListener("mousedown", disari);
    return () => document.removeEventListener("mousedown", disari);
  }, []);

  const kapat = () => { setKartVeri(null); setAra(""); setArananSaha(null); };
  const git = (id) => { const x = kartVeri; kapat(); if (x && onSahayaGit) onSahayaGit(id, x); else setAktifEkran(id); };
  const d = kartVeri;
  const b = d && d.ort_backup_dk;
  const akuDurum = d && (d.aku_durum || (b == null ? "Bilinmiyor" : b <= 60 ? "Kritik (ort. ≤ 60 dk)" : b <= 120 ? "Uyarı (ort. 60–120 dk)" : "Yeterli"));
  const akuRenk = !d ? "" : /Kritik|Tekrar/.test(akuDurum) ? DURUM_RENK.kritik : /Uyarı/.test(akuDurum) ? DURUM_RENK.dikkat : DURUM_RENK.normal;
  const oncRenk = d && d.topsis_sira ? (d.topsis_sira <= 25 ? "#F87171" : d.topsis_sira <= 100 ? "#FBBF24" : "#6EE7B7") : "#CBD5E1";
  const hucre = { padding: 12, borderRadius: 12, border: `1px solid ${t.cizgi}` };
  const kucuk = { fontSize: 12, color: t.ikincil };
  const buyuk = { fontSize: 18, fontWeight: 600, marginTop: 2 };
  const dugme = { padding: "9px 14px", borderRadius: 8, border: `1px solid ${t.cizgi}`, background: "transparent", color: t.yazi,
    fontSize: 13, cursor: "pointer", fontFamily: FONT };

  return (
    <div className={animasyon ? "" : "sn-kapali"} style={{ minHeight: "100vh", background: t.zemin, color: t.yazi, fontFamily: FONT,
      display: "flex", flexDirection: "column", transition: "background .3s, color .3s" }}>
      <header ref={kutu} style={{ display: "flex", alignItems: "center", gap: 18, flexWrap: "wrap", padding: "14px 24px",
        borderBottom: `1px solid ${t.cizgi}`, background: t.panel, position: "sticky", top: 0, zIndex: 50 }}>
        <button onClick={() => setAktifEkran("merkez")} aria-label="Kontrol merkezi" style={{ display: "flex", alignItems: "center", gap: 10,
          border: "none", background: "transparent", color: t.yazi, cursor: "pointer", padding: 0 }}>
          <NabizLogo />
          <span style={{ fontFamily: BASLIK_FONT, fontWeight: 700, fontSize: 18, letterSpacing: 2 }}>ŞEBEKE NABZI</span>
        </button>

        <div style={{ flex: "1 1 300px", maxWidth: 520, position: "relative" }}>
          <label htmlFor="saha-ara" style={{ position: "absolute", left: -9999 }}>Saha ara</label>
          <input id="saha-ara" type="search" value={ara} onChange={(e) => setAra(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && getir(ara)}
            placeholder="Saha ara: kesinti, akü, KPI etkisi ve öncelik tek kartta (Enter)"
            style={{ width: "100%", height: 42, boxSizing: "border-box", padding: "0 16px", borderRadius: 10, border: `1px solid ${t.cizgi}`,
              background: t.kart, color: t.yazi, fontSize: 14, fontFamily: FONT }} />
          {yukleniyor && <div style={{ position: "absolute", right: 12, top: 12, fontSize: 12, color: t.ikincil }}>aranıyor…</div>}
          {d && (d.bulunamadi || d.hata) && (
            <div style={{ position: "absolute", left: 0, right: 0, top: 48, padding: "14px 16px", borderRadius: 12, border: `1px solid ${t.cizgi}`,
              background: t.kart, fontSize: 13, color: t.ikincil, boxShadow: "0 16px 40px rgba(2,8,23,.25)" }}>
              {d.hata ? `Hata: ${d.hata}` : `"${d.site_id}" için kesinti kaydı bulunamadı.`}
            </div>
          )}
          {d && !d.bulunamadi && !d.hata && (
            <div className="sn-anim" style={{ position: "absolute", left: 0, top: 48, width: 540, maxWidth: "92vw", boxSizing: "border-box", padding: 18,
              borderRadius: 16, border: "1px solid rgba(56,189,248,.6)", background: t.kart, color: t.yazi,
              boxShadow: "0 24px 60px rgba(2,8,23,.35)", animation: "snAc .3s ease-out" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                <div>
                  <div style={{ fontFamily: BASLIK_FONT, fontSize: 22, fontWeight: 700 }}>{d.site_id}</div>
                  <div style={kucuk}>{d.il} · {d.ilce} · son kesinti {d.son_kesinti.split("-").reverse().join(".")}</div>
                </div>
                {d.topsis_sira && <span style={{ marginLeft: "auto", padding: "6px 12px", borderRadius: 999, fontSize: 12, fontWeight: 600,
                  background: oncRenk, color: "#04121F" }}>Öncelik {d.topsis_sira} / {d.oncelik_saha_sayisi}</span>}
                <button onClick={kapat} aria-label="Kartı kapat" style={{ ...dugme, marginLeft: d.topsis_sira ? 0 : "auto", padding: "4px 10px", fontSize: 18 }}>×</button>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 10, marginTop: 14 }}>
                <div style={hucre}><div style={kucuk}>Kesinti ({d.yil})</div><div style={buyuk}>{d.kesinti_sayisi} adet · {tr(d.kesinti_saat, 1)} sa</div>
                  <div style={{ ...kucuk, marginTop: 2 }}>{d.baskin_sebep} · tüm yıllar {d.tum_yillar_kesinti}</div></div>
                <div style={{ ...hucre, borderColor: akuRenk }}><div style={kucuk}>Akü (son 3 enerji kesintisi ort. backup)</div>
                  <div style={buyuk}>{b == null ? "-" : `${String(Math.floor(Math.round(b) / 60)).padStart(2, "0")}:${String(Math.round(b) % 60).padStart(2, "0")} · ${tr(b, 1)} dk`}</div>
                  <div style={{ fontSize: 12, color: akuRenk, marginTop: 2 }}>● {akuDurum}</div></div>
                <div style={hucre}><div style={kucuk}>KPI etkisi (data kaybı)</div><div style={buyuk}>{tr(d.data_kayip_mb)} MB</div>
                  <div style={{ ...kucuk, marginTop: 2 }}>3G + 4G toplam, {d.yil}</div></div>
                <div style={hucre}><div style={kucuk}>Öncelik sırası</div>
                  <div style={buyuk}>{d.topsis_sira ? `TOPSIS ${d.topsis_sira}. · bugünkü ${d.mevcut_sira}.` : "-"}</div>
                  <div style={{ ...kucuk, marginTop: 2 }}>{d.oncelik_saha_sayisi} saha içinde</div></div>
              </div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 14 }}>
                <button className="sn-dugme" onClick={() => git("aku")} title="Akü Takip'te bu saha aranır" style={{ ...dugme, border: "none", background: "#38BDF8", color: "#04121F", fontWeight: 600 }}>Akü Takip →</button>
                <button className="sn-dugme" onClick={() => git("dashboard")} title="Sahanın ili ve ilçesi açılır" style={dugme}>Analiz Dashboard →</button>
                <button className="sn-dugme" onClick={() => git("akademik")} title="Bu sahanın öncelik puanının hesabı açılır" style={dugme}>Öncelik hesabı →</button>
              </div>
            </div>
          )}
        </div>

        {son.length > 0 && (
          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap", fontSize: 12 }}>
            <span style={{ color: t.ikincil }}>Son bakılanlar:</span>
            {son.map((id) => (
              <button key={id} className="sn-cip" onClick={() => getir(id)} style={{ padding: "6px 10px", borderRadius: 999, border: `1px solid ${t.cizgi}`,
                background: "transparent", color: t.yazi, cursor: "pointer", fontFamily: FONT, fontSize: 12 }}>{id}</button>
            ))}
          </div>
        )}

        <div style={{ marginLeft: "auto", display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap", position: "relative" }}>
          <button onClick={() => setTema(tema === "koyu" ? "acik" : "koyu")} style={{ ...dugme, display: "flex", alignItems: "center", gap: 8, background: t.kart }}>
            <Ikon d={tema === "koyu" ? "M12 3v2M12 19v2M5 5l1.5 1.5M17.5 17.5L19 19M3 12h2M19 12h2M5 19l1.5-1.5M17.5 6.5L19 5M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z" : "M20 14A8 8 0 1 1 10 4a6 6 0 0 0 10 10z"}
              boyut={16} renk="currentColor" kalinlik={2} />
            {tema === "koyu" ? "Açık tema" : "Koyu tema"}
          </button>
          <button onClick={() => setMenu(!menu)} style={{ ...dugme, display: "flex", alignItems: "center", gap: 8, borderRadius: 999, background: t.kart }}>
            <span style={{ width: 8, height: 8, borderRadius: "50%", background: "#34D399" }} />{kullanici.ad_soyad || kullanici.kullanici_adi} · {kullanici.rol}
          </button>
          {menu && (
            <div style={{ position: "absolute", right: 0, top: 46, minWidth: 220, padding: 8, borderRadius: 12, border: `1px solid ${t.cizgi}`,
              background: t.kart, boxShadow: "0 16px 40px rgba(2,8,23,.3)", display: "flex", flexDirection: "column", gap: 2, zIndex: 60 }}>
              {[["Şifre değiştir", () => { setMenu(false); onSifre(); }],
                [animasyon ? "Animasyonları kapat" : "Animasyonları aç", () => setAnimasyon(!animasyon)],
                ["Çıkış", onCikis]].map(([ad, f]) => (
                <button key={ad} className="sn-mod" onClick={f} style={{ textAlign: "left", padding: "10px 12px", border: "none", borderRadius: 8,
                  background: "transparent", color: ad === "Çıkış" ? "#EF4444" : t.yazi, cursor: "pointer", fontSize: 13, fontFamily: FONT }}>{ad}</button>
              ))}
            </div>
          )}
        </div>
      </header>

      <div style={{ flex: 1, display: "flex", minHeight: 0, background: `linear-gradient(to right, ${t.panel} 64px, transparent 64px)` }}>
        <div style={{ flex: "0 0 64px", position: "sticky", top: 71, alignSelf: "flex-start", height: "calc(100vh - 71px)", zIndex: 40 }}>
        <nav className="sn-ray" aria-label="Modüller" style={{ position: "absolute", left: 0, top: 0, bottom: 0, overflow: "hidden", background: t.panel,
          borderRight: `1px solid ${t.cizgi}`, padding: "12px 8px", display: "flex", flexDirection: "column", gap: 4, boxSizing: "border-box" }}>
          {moduller.map(([id, ad, ikon]) => (
            <button key={id} className="sn-mod" onClick={() => setAktifEkran(id)} aria-label={ad} title={ad}
              style={{ display: "flex", alignItems: "center", gap: 14, minHeight: 46, padding: "0 12px", border: "none", borderRadius: 10,
                background: aktifEkran === id ? "rgba(56,189,248,.2)" : "transparent", color: t.yazi, cursor: "pointer",
                whiteSpace: "nowrap", fontSize: 14, fontFamily: FONT, textAlign: "left",
                boxShadow: aktifEkran === id ? "inset 3px 0 0 #38BDF8" : "none" }}>
              <Ikon d={ikon} renk={aktifEkran === id ? "#38BDF8" : t.vurgu} /><span className="sn-etiket">{ad}</span>
            </button>
          ))}
        </nav>
        </div>
        <div style={{ flex: 1, minWidth: 0 }}>
          {aktifEkran === "merkez" ? children : (
            <div style={{ padding: tema === "koyu" ? 20 : 0 }}>
              <div className="sn-modul" style={{ background: tema === "koyu" ? t.icerik : "#F3F5F8", color: "#0F172A", borderRadius: tema === "koyu" ? 16 : 0,
                padding: "28px 32px 48px", minHeight: tema === "koyu" ? "calc(100vh - 111px)" : "calc(100vh - 71px)", boxSizing: "border-box",
                boxShadow: tema === "koyu" ? "0 20px 60px rgba(0,0,0,.4)" : "none" }}>
                <div style={{ maxWidth: 1440, margin: "0 auto" }}>
                  <div style={{ display: "flex", flexDirection: "column", gap: 6, marginBottom: 22 }}>
                    <div style={{ fontSize: 12, color: "#556070", fontWeight: 500 }}>Şebeke Nabzı <span aria-hidden="true">›</span> {(moduller.find((m) => m[0] === aktifEkran) || [])[1]}</div>
                    <h1 style={{ margin: 0, fontFamily: BASLIK_FONT, fontSize: 28, fontWeight: 600, letterSpacing: "-.01em", color: "#0F172A" }}>{(moduller.find((m) => m[0] === aktifEkran) || [])[1]}</h1>
                    {MODUL_ACIKLAMA[aktifEkran] && <p style={{ margin: 0, fontSize: 14, color: "#556070", maxWidth: 760, lineHeight: 1.5 }}>{MODUL_ACIKLAMA[aktifEkran]}</p>}
                  </div>
                  {children}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
