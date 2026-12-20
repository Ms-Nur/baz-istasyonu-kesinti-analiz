import { useState } from "react";
import { UYGULAMA_KISA_ADI } from "./config";

const API = "";

// Mail ile gelen "/sifre-sifirla?token=..." bağlantısı açıldığında App.js tarafından
// (router olmadığı için window.location.pathname kontrolüyle) gösterilir.
export default function SifreSifirla() {
  const token = new URLSearchParams(window.location.search).get("token") || "";
  const [yeniSifre, setYeniSifre] = useState("");
  const [yeniSifreTekrar, setYeniSifreTekrar] = useState("");
  const [hata, setHata] = useState("");
  const [tamamlandi, setTamamlandi] = useState(false);
  const [yukleniyor, setYukleniyor] = useState(false);

  const gonder = async () => {
    setHata("");
    if (!token) { setHata("Bağlantı geçersiz - token bulunamadı"); return; }
    if (yeniSifre.length < 6) { setHata("Şifre en az 6 karakter olmalı"); return; }
    if (yeniSifre !== yeniSifreTekrar) { setHata("Şifreler eşleşmiyor"); return; }
    setYukleniyor(true);
    try {
      const res = await fetch(`${API}/auth/sifre-sifirla-onayla`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token, yeni_sifre: yeniSifre }),
      });
      const data = await res.json();
      if (data.basarili) {
        setTamamlandi(true);
      } else {
        setHata(data.hata || "Şifre sıfırlanamadı");
      }
    } catch (e) {
      setHata("Sunucuya bağlanılamadı");
    }
    setYukleniyor(false);
  };

  return (
    <div style={{ minHeight: "100vh", background: "#F1F5F9", display: "flex", alignItems: "center", justifyContent: "center" }}>
      <div style={{ background: "#fff", borderRadius: 12, padding: "40px 48px", width: 380, boxShadow: "0 4px 24px rgba(0,0,0,0.08)" }}>
        <div style={{ textAlign: "center", marginBottom: 32 }}>
          <div style={{ background: "#185FA5", color: "#fff", borderRadius: 10, padding: "14px 20px", marginBottom: 16 }}>
            <div style={{ fontSize: 18, fontWeight: 700 }}>{UYGULAMA_KISA_ADI}</div>
            <div style={{ fontSize: 12, opacity: 0.85 }}>Şifre Sıfırlama</div>
          </div>
        </div>

        {tamamlandi ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            <div style={{ background: "#EAF3DE", color: "#2E6B0E", padding: "10px 12px", borderRadius: 6, fontSize: 13 }}>
              ✓ Şifreniz başarıyla güncellendi. Artık yeni şifrenizle giriş yapabilirsiniz.
            </div>
            <button onClick={() => { window.location.href = "/"; }}
              style={{ background: "#185FA5", color: "#fff", border: "none", borderRadius: 6,
                padding: "11px", fontSize: 14, fontWeight: 600, cursor: "pointer" }}>
              Giriş Ekranına Dön
            </button>
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            <div>
              <div style={{ fontSize: 12, color: "#374151", marginBottom: 6, fontWeight: 500 }}>Yeni Şifre</div>
              <input type="password" value={yeniSifre} onChange={e => setYeniSifre(e.target.value)}
                placeholder="••••••••"
                style={{ width: "100%", padding: "10px 12px", border: "1px solid #E2E8F0",
                  borderRadius: 6, fontSize: 14, boxSizing: "border-box" }} />
            </div>
            <div>
              <div style={{ fontSize: 12, color: "#374151", marginBottom: 6, fontWeight: 500 }}>Yeni Şifre (Tekrar)</div>
              <input type="password" value={yeniSifreTekrar} onChange={e => setYeniSifreTekrar(e.target.value)}
                onKeyDown={e => e.key === "Enter" && gonder()}
                placeholder="••••••••"
                style={{ width: "100%", padding: "10px 12px", border: "1px solid #E2E8F0",
                  borderRadius: 6, fontSize: 14, boxSizing: "border-box" }} />
            </div>

            {hata && (
              <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>
                ⚠️ {hata}
              </div>
            )}

            <button onClick={gonder} disabled={yukleniyor}
              style={{ background: "#185FA5", color: "#fff", border: "none", borderRadius: 6,
                padding: "11px", fontSize: 14, fontWeight: 600, cursor: "pointer",
                opacity: yukleniyor ? 0.7 : 1 }}>
              {yukleniyor ? "Kaydediliyor..." : "Şifreyi Güncelle"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}