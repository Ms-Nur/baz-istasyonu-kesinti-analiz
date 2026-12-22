// Admin › İşlem geçmişi ve bakım işlemlerinin son çalışma zamanı (/admin/islem-log).
import { useEffect, useState } from "react";
import { Kart, Chip, RENK } from "./ui";

let _istek = null;
export function useIslemLog(limit = 200, yenile = 0) {
  const [v, setV] = useState(null);
  useEffect(() => {
    let iptal = false;
    _istek = fetch(`/admin/islem-log?limit=${limit}`, { headers: { Authorization: `Bearer ${localStorage.getItem("token")}` } }).then((r) => r.json());
    _istek.then((d) => { if (!iptal) setV(d); }).catch(() => { if (!iptal) setV({ kayitlar: [], son_calisma: {} }); });
    return () => { iptal = true; };
  }, [limit, yenile]);
  return v;
}
const zt = (z) => (z ? `${z.slice(8, 10)}.${z.slice(5, 7)}.${z.slice(0, 4)} ${z.slice(11, 16)}` : "—");

export function SonCalisma({ log, yollar }) {
  const z = (yollar || []).map((y) => log?.son_calisma?.[y]).filter(Boolean).sort().pop();
  return <span style={{ fontSize: 12, color: RENK.ikincil }}>Son çalışma: <b style={{ color: "#334155" }}>{z ? zt(z) : "kayıt yok"}</b></span>;
}

export function IslemGecmisi({ log, limit = 8, baslik = "Son işlemler", tam = false }) {
  const [ara, setAra] = useState("");
  const kayit = (log?.kayitlar || []).filter((r) => !ara || `${r.kullanici} ${r.islem} ${r.ayrinti}`.toLowerCase().includes(ara.toLowerCase())).slice(0, tam ? 1000 : limit);
  const th = { padding: "9px 12px", textAlign: "left" };
  const td = { padding: "10px 12px", borderBottom: "1px solid #EEF2F6", verticalAlign: "top" };
  return (
    <Kart baslik={baslik} alt="Kim, neyi, ne zaman yaptı · yükleme, silme, bakım ve not işlemleri"
      sag={tam ? <input type="search" aria-label="İşlem ara" placeholder="Kullanıcı, işlem ara" value={ara} onChange={(e) => setAra(e.target.value)} style={{ height: 34, width: 220, padding: "0 10px", fontSize: 13 }} /> : null}>
      {!log ? <div style={{ fontSize: 13, color: "#94A3B8" }}>Yükleniyor…</div> : !kayit.length ? (
        <div style={{ fontSize: 13, color: "#94A3B8" }}>Henüz kayıt yok. Bu özellikten sonra yapılan işlemler burada listelenir.</div>
      ) : (
        <div style={{ overflowX: "auto", maxHeight: tam ? 640 : undefined, overflowY: tam ? "auto" : undefined }}>
          <table style={{ width: "100%", minWidth: 680, borderCollapse: "collapse", fontSize: 13 }}>
            <thead><tr><th style={{ ...th, width: "16%" }}>Zaman</th><th style={{ ...th, width: "13%" }}>Kullanıcı</th><th style={{ ...th, width: "30%" }}>İşlem</th><th style={{ ...th, width: "31%" }}>Ayrıntı</th><th style={{ ...th, width: "10%" }}>Sonuç</th></tr></thead>
            <tbody>
              {kayit.map((r, i) => (
                <tr key={i}>
                  <td style={{ ...td, whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums" }}>{zt(r.zaman)}</td>
                  <td style={td}>{r.kullanici}</td>
                  <td style={{ ...td, fontWeight: 600 }}>{r.islem}</td>
                  <td style={{ ...td, color: "#334155", wordBreak: "break-word" }}>{decodeURIComponent(r.ayrinti || "").replace(/&/g, " · ") || "—"}</td>
                  <td style={td}>{r.durum < 400 ? <Chip tur="ok">Başarılı</Chip> : <Chip tur="bad">Hata {r.durum}</Chip>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Kart>
  );
}
