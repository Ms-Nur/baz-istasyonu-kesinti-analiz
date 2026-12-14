import { useState } from "react";
import { ILLER_ALT_BASLIK } from "./config";
import { Kule3B, NabizLogo, useTemaCss, BASLIK_FONT, FONT } from "./tema";

const GIRDI = { width: "100%", height: 48, boxSizing: "border-box", padding: "0 16px", borderRadius: 12,
  border: "1px solid rgba(125,211,252,.3)", background: "rgba(7,13,26,.7)", color: "#E2E8F0", fontSize: 15, fontFamily: FONT };
const ETIKET = { fontSize: 13, color: "#CBD5E1", marginBottom: 8, display: "block" };
const ANA_DUGME = { height: 50, border: "none", borderRadius: 12, background: "#38BDF8", color: "#04121F", fontWeight: 600,
  fontSize: 15, cursor: "pointer", boxShadow: "0 10px 30px rgba(56,189,248,.35)", fontFamily: FONT };
const LINK = { background: "none", border: "none", color: "#7DD3FC", fontSize: 13, cursor: "pointer", fontFamily: FONT, padding: 0 };

const API = "";

export default function Giris({ onGiris }) {
  const [kullaniciAdi, setKullaniciAdi] = useState("");
  const [sifre, setSifre] = useState("");
  const [hata, setHata] = useState("");
  const [yukleniyor, setYukleniyor] = useState(false);

  // Şifremi Unuttum
  const [unuttumEkrani, setUnuttumEkrani] = useState(false);
  const [unuttumMail, setUnuttumMail] = useState("");
  const [unuttumMesaj, setUnuttumMesaj] = useState("");
  const [unuttumHata, setUnuttumHata] = useState("");
  const [unuttumYukleniyor, setUnuttumYukleniyor] = useState(false);
  useTemaCss();

  const sifremiUnuttum = async () => {
    setUnuttumHata(""); setUnuttumMesaj("");
    if (!unuttumMail) { setUnuttumHata("Mail adresi gerekli"); return; }
    setUnuttumYukleniyor(true);
    try {
      const res = await fetch(`${API}/auth/sifre-unuttum`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mail: unuttumMail }),
      });
      const data = await res.json();
      if (data.basarili === false) setUnuttumHata(data.hata || "İşlem yapılamadı");
      else setUnuttumMesaj(data.mesaj || "Eğer bu mail sistemde kayıtlıysa, kullanıcı adınız ve yeni şifreniz gönderildi.");
    } catch (e) {
      setUnuttumHata("Sunucuya bağlanılamadı");
    }
    setUnuttumYukleniyor(false);
  };

  const girisYap = async () => {
    if (!kullaniciAdi || !sifre) {
      setHata("Kullanıcı adı ve şifre gerekli");
      return;
    }
    setYukleniyor(true);
    setHata("");
    try {
      const res = await fetch(`${API}/auth/giris`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kullanici_adi: kullaniciAdi, sifre }),
      });
      const data = await res.json();
      if (data.token) {
        localStorage.setItem("token", data.token);
        localStorage.setItem("kullanici", JSON.stringify({
          kullanici_adi: data.kullanici_adi,
          ad_soyad: data.ad_soyad,
          rol: data.rol,
        }));
        onGiris(data);
      } else {
        setHata(data.detail || "Giriş başarısız");
      }
    } catch (e) {
      setHata("Sunucuya bağlanılamadı");
    }
    setYukleniyor(false);
  };

  return (
    <div style={{ minHeight: "100vh", boxSizing: "border-box", background: "radial-gradient(ellipse at 30% 60%, #0F2140 0%, #070D1A 60%)",
      color: "#E2E8F0", fontFamily: FONT, display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "center",
      gap: 48, padding: "40px 32px", overflow: "hidden" }}>

      {/* Sol: dönen 3B baz istasyonu kulesi */}
      <section style={{ flex: "1 1 460px", maxWidth: 620, minWidth: 0, display: "flex", flexDirection: "column", alignItems: "center" }}>
        <div style={{ position: "relative", width: "100%", height: 440, display: "flex", justifyContent: "center", perspective: 1200 }}>
          <div style={{ position: "absolute", left: "50%", top: 400, width: 500, height: 500, marginLeft: -250, marginTop: -250, borderRadius: "50%",
            border: "1px solid rgba(56,189,248,.3)", transform: "rotateX(82deg)" }} />
          <div style={{ position: "absolute", left: "50%", top: 400, width: 260, height: 260, marginLeft: -130, marginTop: -130, borderRadius: "50%",
            background: "radial-gradient(circle, rgba(56,189,248,.4), rgba(56,189,248,0) 70%)", transform: "rotateX(82deg)" }} />
          <div style={{ marginTop: 20 }}><Kule3B yukseklik={380} sure={18} /></div>
        </div>
        <div style={{ fontSize: 13, color: "#94A3B8", marginTop: 4 }}>{ILLER_ALT_BASLIK}</div>
      </section>

      {/* Sağ: giriş kutusu */}
      <section style={{ flex: "0 1 420px", minWidth: 300, boxSizing: "border-box", padding: "40px 36px", borderRadius: 24,
        background: "rgba(15,33,64,.55)", border: "1px solid rgba(125,211,252,.25)",
        boxShadow: "0 30px 80px rgba(0,0,0,.55), 0 0 60px rgba(56,189,248,.08) inset", backdropFilter: "blur(14px)" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 28 }}>
          <NabizLogo boyut={48} />
          <div>
            <h1 style={{ margin: 0, fontFamily: BASLIK_FONT, fontSize: 26, letterSpacing: 3, fontWeight: 700 }}>ŞEBEKE NABZI</h1>
            <div style={{ fontSize: 13, color: "#94A3B8" }}>Baz istasyonu kesinti analiz merkezi</div>
          </div>
        </div>

        {!unuttumEkrani ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div>
            <label htmlFor="g-kadi" style={ETIKET}>Kullanıcı adı</label>
            <input id="g-kadi" type="text" value={kullaniciAdi} onChange={e => setKullaniciAdi(e.target.value)}
              onKeyDown={e => e.key === "Enter" && girisYap()} placeholder="kullanıcı adınız" style={GIRDI} />
          </div>
          <div>
            <label htmlFor="g-sifre" style={ETIKET}>Şifre</label>
            <input id="g-sifre" type="password" value={sifre} onChange={e => setSifre(e.target.value)}
              onKeyDown={e => e.key === "Enter" && girisYap()} placeholder="••••••••" style={GIRDI} />
          </div>
          {hata && <div style={{ background: "rgba(239,68,68,.15)", border: "1px solid rgba(239,68,68,.5)", color: "#FCA5A5", padding: "8px 12px", borderRadius: 8, fontSize: 13 }}>⚠️ {hata}</div>}
          <div style={{ display: "flex", justifyContent: "flex-end" }}>
            <button style={LINK} onClick={() => { setUnuttumEkrani(true); setUnuttumMesaj(""); setUnuttumHata(""); }}>Şifremi unuttum</button>
          </div>
          <button onClick={girisYap} disabled={yukleniyor} className="sn-dugme" style={{ ...ANA_DUGME, opacity: yukleniyor ? 0.7 : 1 }}>
            {yukleniyor ? "Giriş yapılıyor..." : "Giriş yap"}
          </button>
        </div>
        ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div style={{ fontSize: 13, color: "#94A3B8", lineHeight: 1.5 }}>
            Hesabınıza kayıtlı mail adresinizi girin; şifreniz sıfırlanıp kullanıcı adınız ve yeni şifreniz bu adrese gönderilecek.
          </div>
          <div>
            <label htmlFor="g-mail" style={ETIKET}>Mail adresi</label>
            <input id="g-mail" type="email" value={unuttumMail} onChange={e => setUnuttumMail(e.target.value)}
              onKeyDown={e => e.key === "Enter" && sifremiUnuttum()} placeholder="ornek@mail.com" style={GIRDI} />
          </div>
          {unuttumHata && <div style={{ background: "rgba(239,68,68,.15)", border: "1px solid rgba(239,68,68,.5)", color: "#FCA5A5", padding: "8px 12px", borderRadius: 8, fontSize: 13 }}>⚠️ {unuttumHata}</div>}
          {unuttumMesaj && <div style={{ background: "rgba(16,185,129,.15)", border: "1px solid rgba(16,185,129,.5)", color: "#6EE7B7", padding: "8px 12px", borderRadius: 8, fontSize: 13 }}>✓ {unuttumMesaj}</div>}
          <button onClick={sifremiUnuttum} disabled={unuttumYukleniyor} className="sn-dugme" style={{ ...ANA_DUGME, opacity: unuttumYukleniyor ? 0.7 : 1 }}>
            {unuttumYukleniyor ? "Gönderiliyor..." : "Yeni şifre gönder"}
          </button>
          <button style={{ ...LINK, color: "#94A3B8" }} onClick={() => setUnuttumEkrani(false)}>← Giriş ekranına dön</button>
        </div>
        )}

        <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 26, fontSize: 12, color: "#94A3B8" }}>
          <span style={{ width: 8, height: 8, borderRadius: "50%", background: "#34D399" }} />45 dk hareketsizlikte otomatik çıkış
        </div>
      </section>
    </div>
  );
}
