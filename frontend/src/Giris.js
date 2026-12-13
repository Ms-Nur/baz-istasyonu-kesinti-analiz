import { useState } from "react";
import { UYGULAMA_KISA_ADI, ILLER_ALT_BASLIK } from "./config";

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
    <div style={{ minHeight: "100vh", background: "#F1F5F9", display: "flex", alignItems: "center", justifyContent: "center" }}>
      <div style={{ background: "#fff", borderRadius: 12, padding: "40px 48px", width: 380, boxShadow: "0 4px 24px rgba(0,0,0,0.08)" }}>

        {/* Logo/Başlık */}
        <div style={{ textAlign: "center", marginBottom: 32 }}>
          <div style={{ background: "#185FA5", color: "#fff", borderRadius: 10, padding: "14px 20px", marginBottom: 16 }}>
            <div style={{ fontSize: 18, fontWeight: 700 }}>{UYGULAMA_KISA_ADI}</div>
            <div style={{ fontSize: 12, opacity: 0.85 }}>Kesinti Analiz Sistemi</div>
          </div>
          <div style={{ fontSize: 14, color: "#64748B" }}>Devam etmek için giriş yapın</div>
        </div>

        {/* Form */}
        {!unuttumEkrani ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div>
            <div style={{ fontSize: 12, color: "#374151", marginBottom: 6, fontWeight: 500 }}>Kullanıcı Adı</div>
            <input
              type="text"
              value={kullaniciAdi}
              onChange={e => setKullaniciAdi(e.target.value)}
              onKeyDown={e => e.key === "Enter" && girisYap()}
              placeholder="kullanici_adi"
              style={{ width: "100%", padding: "10px 12px", border: "1px solid #E2E8F0",
                borderRadius: 6, fontSize: 14, boxSizing: "border-box",
                outline: "none" }}
            />
          </div>
          <div>
            <div style={{ fontSize: 12, color: "#374151", marginBottom: 6, fontWeight: 500 }}>Şifre</div>
            <input
              type="password"
              value={sifre}
              onChange={e => setSifre(e.target.value)}
              onKeyDown={e => e.key === "Enter" && girisYap()}
              placeholder="••••••••"
              style={{ width: "100%", padding: "10px 12px", border: "1px solid #E2E8F0",
                borderRadius: 6, fontSize: 14, boxSizing: "border-box" }}
            />
          </div>

          {hata && (
            <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px",
              borderRadius: 6, fontSize: 13 }}>
              ⚠️ {hata}
            </div>
          )}

          <button onClick={girisYap} disabled={yukleniyor}
            style={{ background: "#185FA5", color: "#fff", border: "none", borderRadius: 6,
              padding: "11px", fontSize: 14, fontWeight: 600, cursor: "pointer",
              opacity: yukleniyor ? 0.7 : 1, marginTop: 4 }}>
            {yukleniyor ? "Giriş yapılıyor..." : "Giriş Yap"}
          </button>

          <div onClick={() => { setUnuttumEkrani(true); setUnuttumMesaj(""); setUnuttumHata(""); }}
            style={{ textAlign: "center", fontSize: 12, color: "#185FA5", cursor: "pointer", textDecoration: "underline" }}>
            Şifremi Unuttum
          </div>
        </div>
        ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div style={{ fontSize: 13, color: "#64748B" }}>
            Hesabınıza kayıtlı mail adresinizi girin; şifreniz sıfırlanıp kullanıcı adınız ve yeni şifreniz bu adrese gönderilecek.
          </div>
          <div>
            <div style={{ fontSize: 12, color: "#374151", marginBottom: 6, fontWeight: 500 }}>Mail Adresi</div>
            <input
              type="email"
              value={unuttumMail}
              onChange={e => setUnuttumMail(e.target.value)}
              onKeyDown={e => e.key === "Enter" && sifremiUnuttum()}
              placeholder="ornek@mail.com"
              style={{ width: "100%", padding: "10px 12px", border: "1px solid #E2E8F0",
                borderRadius: 6, fontSize: 14, boxSizing: "border-box" }}
            />
          </div>

          {unuttumHata && (
            <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>
              ⚠️ {unuttumHata}
            </div>
          )}
          {unuttumMesaj && (
            <div style={{ background: "#EAF3DE", color: "#2E6B0E", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>
              ✓ {unuttumMesaj}
            </div>
          )}

          <button onClick={sifremiUnuttum} disabled={unuttumYukleniyor}
            style={{ background: "#185FA5", color: "#fff", border: "none", borderRadius: 6,
              padding: "11px", fontSize: 14, fontWeight: 600, cursor: "pointer",
              opacity: unuttumYukleniyor ? 0.7 : 1, marginTop: 4 }}>
            {unuttumYukleniyor ? "Gönderiliyor..." : "Yeni Şifre Gönder"}
          </button>

          <div onClick={() => setUnuttumEkrani(false)}
            style={{ textAlign: "center", fontSize: 12, color: "#64748B", cursor: "pointer", textDecoration: "underline" }}>
            ← Giriş ekranına dön
          </div>
        </div>
        )}

        <div style={{ textAlign: "center", marginTop: 20, fontSize: 12, color: "#94A3B8" }}>
          {ILLER_ALT_BASLIK}
        </div>
      </div>
    </div>
  );
}