import { Tiles, Tile } from "./ui";
import { useState, useEffect, useRef } from "react";
const API = "";
const authFetch = (url, options = {}) => {
  const token = localStorage.getItem("token");
  const headers = { "Authorization": `Bearer ${token}` };
  if (!(options.body instanceof FormData) && options.body) {
    headers["Content-Type"] = "application/json";
  }
  return fetch(url, { ...options, headers: { ...headers, ...options.headers } });
};
const AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
// Aksiyon türü listeleri sabit kodlanmadı: grafik ve özet kartlar, listede görünen
// kayıtlardaki gerçek aksiyon_turu değerlerinden türetilir (liste ile grafik hep aynı oranda gider).
const PALET_AKU = ["#185FA5", "#1D9E75", "#7B3F00", "#0EA5E9", "#65A30D", "#9333EA"];
const PALET_SICAKLIK = ["#EF9F27", "#E24B4A", "#D85A30", "#B45309", "#DC2626", "#9333EA"];
export default function AksiyonTakip() {
  const [veriler, setVeriler] = useState(null);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [aktifYil, setAktifYil] = useState(String(new Date().getFullYear()));
  const [yilSecenekleri, setYilSecenekleri] = useState([String(new Date().getFullYear())]);
  const [seciliAku, setSeciliAku] = useState(new Set());
  const [seciliSicaklik, setSeciliSicaklik] = useState(new Set());
  const [aylikDagilimPngIndiriliyor, setAylikDagilimPngIndiriliyor] = useState(false);
  const aylikDagilimRef = useRef(null);
  const aylikDagilimPngIndir = async () => {
    if (!aylikDagilimRef.current) return;
    setAylikDagilimPngIndiriliyor(true);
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
      const canvas = await window.html2canvas(aylikDagilimRef.current, { backgroundColor: "#ffffff", scale: 2 });
      const url = canvas.toDataURL("image/png");
      const a = document.createElement("a");
      a.href = url; a.download = "Aylik_Aksiyon_Dagilimi.png";
      document.body.appendChild(a); a.click(); a.remove();
    } catch (e) {
      alert("PNG oluşturulamadı: " + e.message);
    } finally {
      setAylikDagilimPngIndiriliyor(false);
    }
  };

  useEffect(() => {
    authFetch(`${API}/karsilastirma/yillar`).then(r => r.json()).then(y => {
      if (!Array.isArray(y) || !y.length) return;
      setYilSecenekleri([...new Set([...y.map(String), String(new Date().getFullYear())])].sort((a, b) => b - a));
      if (!y.includes(new Date().getFullYear())) setAktifYil(String(Math.max(...y)));
    }).catch(() => {});
  }, []);
  useEffect(() => {
    veriYukle();
  }, []);

  const veriYukle = async () => {
    setYukleniyor(true);
    try {
      const res = await authFetch(`${API}/aksiyon/aylik-ozet`);
      const data = await res.json();
      setVeriler(data);
    } catch (e) {
      console.error("Aksiyon verisi alınamadı:", e);
    }
    setYukleniyor(false);
  };

  const akuNotSil = async (id) => {
    if (!window.confirm("Bu aksiyon kaydını silmek istediğinize emin misiniz?")) return;
    await authFetch(`${API}/aku/not-sil/${id}`, { method: "DELETE" });
    veriYukle();
  };

  const sicaklikNotSil = async (id) => {
    if (!window.confirm("Bu aksiyon kaydını silmek istediğinize emin misiniz?")) return;
    await authFetch(`${API}/sicaklik/not-sil/${id}`, { method: "DELETE" });
    veriYukle();
  };

  const akuSahaSil = async (site_id, adet) => {
    if (!window.confirm(`${site_id} sahasına ait ${adet} aksiyon kaydının tümünü silmek istediğinize emin misiniz?`)) return;
    await authFetch(`${API}/aku/not-sil-saha/${site_id}`, { method: "DELETE" });
    veriYukle();
  };

  const sicaklikSahaSil = async (site_id, adet) => {
    if (!window.confirm(`${site_id} sahasına ait ${adet} aksiyon kaydının tümünü silmek istediğinize emin misiniz?`)) return;
    await authFetch(`${API}/sicaklik/not-sil-saha/${site_id}`, { method: "DELETE" });
    veriYukle();
  };

  const sahaGrupla = (liste) => {
    const gruplar = {};
    (liste || []).forEach(k => {
      if (!gruplar[k.site_id]) gruplar[k.site_id] = [];
      gruplar[k.site_id].push(k);
    });
    return Object.entries(gruplar).sort((a, b) => b[1].length - a[1].length);
  };

  const akuSecimToggle = (id) => {
    setSeciliAku(prev => {
      const s = new Set(prev);
      s.has(id) ? s.delete(id) : s.add(id);
      return s;
    });
  };

  const sicaklikSecimToggle = (id) => {
    setSeciliSicaklik(prev => {
      const s = new Set(prev);
      s.has(id) ? s.delete(id) : s.add(id);
      return s;
    });
  };

  const akuTumunuSecToggle = (idler, hepsiSecili) => {
    setSeciliAku(hepsiSecili ? new Set() : new Set(idler));
  };

  const sicaklikTumunuSecToggle = (idler, hepsiSecili) => {
    setSeciliSicaklik(hepsiSecili ? new Set() : new Set(idler));
  };

  const akuSeciliSil = async () => {
    if (seciliAku.size === 0) return;
    if (!window.confirm(`Seçili ${seciliAku.size} aksiyon kaydını silmek istediğinize emin misiniz?`)) return;
    await authFetch(`${API}/aku/not-sil-coklu`, {
      method: "POST",
      body: JSON.stringify({ ids: Array.from(seciliAku) }),
    });
    setSeciliAku(new Set());
    veriYukle();
  };

  const sicaklikSeciliSil = async () => {
    if (seciliSicaklik.size === 0) return;
    if (!window.confirm(`Seçili ${seciliSicaklik.size} aksiyon kaydını silmek istediğinize emin misiniz?`)) return;
    await authFetch(`${API}/sicaklik/not-sil-coklu`, {
      method: "POST",
      body: JSON.stringify({ ids: Array.from(seciliSicaklik) }),
    });
    setSeciliSicaklik(new Set());
    veriYukle();
  };

  if (yukleniyor) return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: 200, color: "#94A3B8" }}>
      Yükleniyor...
    </div>
  );

  // Kategoriler veriden türetilir: aku/sicaklik listesinde geçen her aksiyon_turu bir kategori olur.
  const akuTurleri = Array.from(new Set((veriler?.aku || []).map(k => k.aksiyon_turu).filter(Boolean)))
    .sort((a, b) => a.localeCompare(b, 'tr'));
  const sicaklikTurleri = Array.from(new Set((veriler?.sicaklik || []).map(k => k.aksiyon_turu).filter(Boolean)))
    .sort((a, b) => a.localeCompare(b, 'tr'));

  const kategoriler = [
    ...akuTurleri.map((turu, i) => ({ anahtar: `aku:${turu}`, tip: 'aku', turu, label: `Akü: ${turu}`, renk: PALET_AKU[i % PALET_AKU.length] })),
    ...sicaklikTurleri.map((turu, i) => ({ anahtar: `sicaklik:${turu}`, tip: 'sicaklik', turu, label: `Klima: ${turu}`, renk: PALET_SICAKLIK[i % PALET_SICAKLIK.length] })),
  ];
  const RENK = Object.fromEntries(kategoriler.map(k => [k.anahtar, k.renk]));
  const ETIKET = Object.fromEntries(kategoriler.map(k => [k.anahtar, k.label]));

  const aylikVeri = {};
  for (let i = 1; i <= 12; i++) {
    const ay = `${aktifYil}-${String(i).padStart(2, '0')}`;
    aylikVeri[ay] = Object.fromEntries(kategoriler.map(k => [k.anahtar, 0]));
  }

  (veriler?.aku || []).forEach(kayit => {
    const ay = kayit.ay;
    if (!ay || !ay.startsWith(aktifYil) || !aylikVeri[ay]) return;
    const anahtar = `aku:${kayit.aksiyon_turu}`;
    if (anahtar in aylikVeri[ay]) aylikVeri[ay][anahtar] += kayit.adet;
  });

  (veriler?.sicaklik || []).forEach(kayit => {
    const ay = kayit.ay;
    if (!ay || !ay.startsWith(aktifYil) || !aylikVeri[ay]) return;
    const anahtar = `sicaklik:${kayit.aksiyon_turu}`;
    if (anahtar in aylikVeri[ay]) aylikVeri[ay][anahtar] += kayit.adet;
  });

  const aylar = Object.keys(aylikVeri).sort();
  const maxDeger = Math.max(...aylar.map(ay => Object.values(aylikVeri[ay]).reduce((a, b) => a + b, 0)), 1);

  const toplamlar = Object.fromEntries(kategoriler.map(k => {
    const kaynak = k.tip === 'aku' ? (veriler?.aku || []) : (veriler?.sicaklik || []);
    return [k.anahtar, kaynak.filter(x => x.aksiyon_turu === k.turu).reduce((s, x) => s + x.adet, 0)];
  }));

  return (
    <div style={{ fontFamily: "Inter, system-ui, sans-serif", color: "#0F172A" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", marginBottom: 20, flexWrap: "wrap", gap: 12 }}>
        <div style={{ fontWeight: 600, fontSize: 15 }}>Aylık aksiyon özeti</div>
        <div role="group" style={{ display: "flex", gap: 2, padding: 3, background: "#E8ECF2", borderRadius: 9 }}>
          {yilSecenekleri.map(y => (
            <button key={y} onClick={() => setAktifYil(y)}
              style={{ height: 32, padding: "0 14px", borderRadius: 7, border: 0,
                cursor: "pointer", fontSize: 13, fontWeight: 600,
                background: aktifYil === y ? "#fff" : "transparent",
                boxShadow: aktifYil === y ? "0 1px 2px rgba(15,23,42,.12)" : "none",
                color: aktifYil === y ? "#0F172A" : "#556070" }}>
              {y}
            </button>
          ))}
        </div>
      </div>

      {/* Özet Kartlar (taslak) */}
      {(() => {
        const ayT = (ay) => Object.values(aylikVeri[ay] || {}).reduce((a, b) => a + b, 0);
        const yilT = aylar.reduce((t, ay) => t + ayT(ay), 0);
        const dolu = aylar.filter((ay) => ayT(ay) > 0);
        const sonAy = dolu[dolu.length - 1];
        const oncekiAy = sonAy ? aylar[aylar.indexOf(sonAy) - 1] : null;
        const fark = sonAy && oncekiAy ? ayT(sonAy) - ayT(oncekiAy) : null;
        const akuT = kategoriler.filter((k) => k.tip === "aku").reduce((t, k) => t + aylar.reduce((x, ay) => x + aylikVeri[ay][k.anahtar], 0), 0);
        const sicT = yilT - akuT;
        const enSik = [...kategoriler].map((k) => [k, aylar.reduce((x, ay) => x + aylikVeri[ay][k.anahtar], 0)]).sort((a, b) => b[1] - a[1])[0];
        const AYAD = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];
        return (
          <Tiles>
            <Tile etiket={`${aktifYil} toplam aksiyon`} deger={yilT} baglam={`${dolu.length} ayda aksiyon girildi`} />
            <Tile etiket={sonAy ? `${AYAD[Number(sonAy.slice(5, 7)) - 1]} aksiyonu` : "Son ay"} deger={sonAy ? ayT(sonAy) : 0}
              baglam={oncekiAy ? `Önceki ay ${ayT(oncekiAy)}` : "Son aksiyon girilen ay"}
              chip={fark == null ? null : `${fark > 0 ? "+" : fark < 0 ? "−" : "±"}${Math.abs(fark)}`} chipTur={fark > 0 ? "ok" : "mut"} />
            <Tile etiket="Akü / klima" deger={`${akuT} / ${sicT}`} baglam="Akü aksiyonu / klima aksiyonu" />
            <Tile etiket="En sık aksiyon" deger={enSik && enSik[1] > 0 ? enSik[1] : "—"} baglam={enSik && enSik[1] > 0 ? enSik[0].label : "Henüz aksiyon yok"} />
          </Tiles>
        );
      })()}

      {/* Grafik + Ay Bazlı Detay — ikisi birlikte tek PNG olarak indirilebilir */}
      <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 4 }}>
        <button onClick={aylikDagilimPngIndir} disabled={aylikDagilimPngIndiriliyor}
          style={{ padding: "4px 12px", borderRadius: 6, border: "1px solid #E2E8F0", cursor: "pointer", fontSize: 11, background: "#fff", color: "#374151" }}>
          {aylikDagilimPngIndiriliyor ? "Hazırlanıyor..." : "📷 PNG İndir"}
        </button>
      </div>
      <div ref={aylikDagilimRef} style={{ background: "#fff" }}>
      <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "20px" }}>
        <div style={{ fontWeight: 600, fontSize: 15, color: "#0F172A", marginBottom: 16 }}>
          Aylık Aksiyon Dağılımı — {aktifYil}
        </div>
        <div style={{ display: "flex", gap: 16, marginBottom: 16, flexWrap: "wrap" }}>
          {Object.entries(ETIKET).map(([key, label]) => (
            <div key={key} style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12 }}>
              <div style={{ width: 12, height: 12, borderRadius: 2, background: RENK[key] }} />
              {label} <b style={{ marginLeft: 2 }}>{toplamlar[key]}</b>
            </div>
          ))}
        </div>
        <div style={{ display: "flex", alignItems: "flex-end", gap: 8, height: 200, paddingTop: 8 }}>
          {aylar.map((ay) => {
            const veri = aylikVeri[ay];
            const toplam = Object.values(veri).reduce((a, b) => a + b, 0);
            const ayNo = parseInt(ay.split('-')[1]) - 1;
            return (
              <div key={ay} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 4 }}>
                {toplam > 0 && <div style={{ fontSize: 10, color: "#374151", fontWeight: 600 }}>{toplam}</div>}
                <div style={{ width: "100%", display: "flex", flexDirection: "column-reverse",
                  height: `${maxDeger > 0 ? (toplam / maxDeger) * 160 : 0}px`,
                  minHeight: toplam > 0 ? 4 : 0, borderRadius: "3px 3px 0 0", overflow: "hidden" }}>
                  {Object.entries(veri).map(([key, adet]) => (
                    adet > 0 ? (
                      <div key={key} style={{ width: "100%",
                        height: `${(adet / Math.max(toplam, 1)) * 100}%`,
                        background: RENK[key], minHeight: 2 }}
                        title={`${ETIKET[key]}: ${adet}`} />
                    ) : null
                  ))}
                </div>
                <div style={{ fontSize: 10, color: "#94A3B8" }}>{AYLAR[ayNo]}</div>
              </div>
            );
          })}
        </div>
        {Object.values(toplamlar).every(v => v === 0) && (
          <div style={{ textAlign: "center", color: "#94A3B8", padding: "40px 0", fontSize: 14 }}>
            Henüz aksiyon kaydı bulunmuyor. Akü Takip veya Sıcaklık Takip ekranından not ekleyin.
          </div>
        )}
      </div>

      {/* Ay Bazlı Detay Tablo */}
      {Object.values(toplamlar).some(v => v > 0) && (
        <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12,
          padding: "16px 20px", marginTop: 16 }}>
          <div style={{ fontWeight: 600, fontSize: 15, color: "#0F172A", marginBottom: 12 }}>Ay Bazlı Detay</div>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
            <thead>
              <tr>
                <th style={{ padding: "6px 10px", background: "#F1F5F9", textAlign: "left", borderBottom: "1px solid #E2E8F0" }}>Ay</th>
                {Object.entries(ETIKET).map(([key, label]) => (
                  <th key={key} style={{ padding: "6px 10px", background: "#F1F5F9",
                    textAlign: "center", borderBottom: "1px solid #E2E8F0", color: RENK[key] }}>
                    {label}
                  </th>
                ))}
                <th style={{ padding: "6px 10px", background: "#F1F5F9", textAlign: "center", borderBottom: "1px solid #E2E8F0" }}>Toplam</th>
              </tr>
            </thead>
            <tbody>
              {aylar.map((ay) => {
                const veri = aylikVeri[ay];
                const toplam = Object.values(veri).reduce((a, b) => a + b, 0);
                if (toplam === 0) return null;
                const ayNo = parseInt(ay.split('-')[1]) - 1;
                return (
                  <tr key={ay}>
                    <td style={{ padding: "6px 10px", borderBottom: "1px solid #F1F5F9", fontWeight: 500 }}>
                      {AYLAR[ayNo]} {aktifYil}
                    </td>
                    {Object.entries(veri).map(([key, adet]) => (
                      <td key={key} style={{ padding: "6px 10px", textAlign: "center", borderBottom: "1px solid #F1F5F9" }}>
                        {adet > 0 ? (
                          <span style={{ background: RENK[key] + "22", color: RENK[key],
                            padding: "1px 8px", borderRadius: 4, fontWeight: 600 }}>
                            {adet}
                          </span>
                        ) : "-"}
                      </td>
                    ))}
                    <td style={{ padding: "6px 10px", textAlign: "center", borderBottom: "1px solid #F1F5F9", fontWeight: 600 }}>{toplam}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      </div>

      {/* Saha Detay Listesi */}
      {(veriler?.aku_detay?.length > 0 || veriler?.sicaklik_detay?.length > 0) && (
        <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12,
          padding: "16px 20px", marginTop: 16 }}>
          <div style={{ fontWeight: 600, fontSize: 15, color: "#0F172A", marginBottom: 12 }}>Aksiyon Detayları</div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>

            {/* Akü Aksiyonları */}
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
                <div style={{ fontSize: 12, fontWeight: 600, color: "#185FA5" }}>🔋 Akü Aksiyonları</div>
                {(veriler?.aku_detay || []).length > 0 && (
                  <label style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 11, color: "#64748B", cursor: "pointer" }}>
                    <input type="checkbox"
                      checked={seciliAku.size > 0 && seciliAku.size === (veriler?.aku_detay || []).length}
                      onChange={() => akuTumunuSecToggle((veriler?.aku_detay || []).map(k => k.id),
                        seciliAku.size === (veriler?.aku_detay || []).length)} />
                    Tümünü Seç
                  </label>
                )}
                {seciliAku.size > 0 && (
                  <button onClick={akuSeciliSil}
                    style={{ marginLeft: "auto", background: "#E24B4A", color: "#fff", border: "none",
                      borderRadius: 4, cursor: "pointer", fontSize: 11, padding: "4px 10px" }}>
                    🗑️ Seçilenleri Sil ({seciliAku.size})
                  </button>
                )}
              </div>
              {sahaGrupla(veriler?.aku_detay).length === 0 ? (
                <div style={{ fontSize: 12, color: "#94A3B8" }}>Kayıt yok</div>
              ) : sahaGrupla(veriler?.aku_detay).map(([site_id, kayitlar]) => (
                <div key={site_id} style={{ marginBottom: 8, paddingBottom: 4, borderBottom: "1px solid #E2E8F0" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 2 }}>
                    <span style={{ fontWeight: 600, fontSize: 12 }}>{site_id}</span>
                    {kayitlar.length > 1 && (
                      <>
                        <span style={{ fontSize: 10, color: "#94A3B8" }}>({kayitlar.length} aksiyon)</span>
                        <button onClick={() => akuSahaSil(site_id, kayitlar.length)}
                          style={{ marginLeft: "auto", background: "#FCEBEB", color: "#9B1C1C", border: "1px solid #FCA5A5",
                            borderRadius: 4, cursor: "pointer", fontSize: 10, padding: "2px 8px" }}>
                          🗑️ Tümünü Sil
                        </button>
                      </>
                    )}
                  </div>
                  {kayitlar.map((k, i) => (
                    <div key={i} style={{ display: "flex", gap: 8, alignItems: "flex-start",
                      padding: "4px 0", fontSize: 12 }}>
                      <input type="checkbox" checked={seciliAku.has(k.id)} onChange={() => akuSecimToggle(k.id)}
                        style={{ marginTop: 2, flexShrink: 0 }} />
                      <span style={{ padding: "1px 6px", borderRadius: 4, fontSize: 11, flexShrink: 0,
                        background: k.aksiyon_turu === "Değişim Yapıldı" ? "#EAF3DE" : "#EBF3FF",
                        color: k.aksiyon_turu === "Değişim Yapıldı" ? "#2E6B0E" : "#185FA5" }}>
                        {k.aksiyon_turu}
                      </span>
                      <span style={{ color: "#64748B", flexShrink: 0 }}>
                        {k.tarih ? new Date(k.tarih).toLocaleDateString("tr-TR") : ""}
                      </span>
                      <span style={{ color: "#94A3B8", fontSize: 11, flex: 1 }}>{k.not_metni}</span>
                      <button onClick={() => akuNotSil(k.id)}
                        style={{ background: "none", border: "none", cursor: "pointer",
                          fontSize: 13, color: "#E24B4A", flexShrink: 0, padding: 0 }}>🗑️</button>
                    </div>
                  ))}
                </div>
              ))}
            </div>

            {/* Sıcaklık Aksiyonları */}
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
                <div style={{ fontSize: 12, fontWeight: 600, color: "#EF9F27" }}>🌡️ Sıcaklık Aksiyonları</div>
                {(veriler?.sicaklik_detay || []).length > 0 && (
                  <label style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 11, color: "#64748B", cursor: "pointer" }}>
                    <input type="checkbox"
                      checked={seciliSicaklik.size > 0 && seciliSicaklik.size === (veriler?.sicaklik_detay || []).length}
                      onChange={() => sicaklikTumunuSecToggle((veriler?.sicaklik_detay || []).map(k => k.id),
                        seciliSicaklik.size === (veriler?.sicaklik_detay || []).length)} />
                    Tümünü Seç
                  </label>
                )}
                {seciliSicaklik.size > 0 && (
                  <button onClick={sicaklikSeciliSil}
                    style={{ marginLeft: "auto", background: "#E24B4A", color: "#fff", border: "none",
                      borderRadius: 4, cursor: "pointer", fontSize: 11, padding: "4px 10px" }}>
                    🗑️ Seçilenleri Sil ({seciliSicaklik.size})
                  </button>
                )}
              </div>
              {sahaGrupla(veriler?.sicaklik_detay).length === 0 ? (
                <div style={{ fontSize: 12, color: "#94A3B8" }}>Kayıt yok</div>
              ) : sahaGrupla(veriler?.sicaklik_detay).map(([site_id, kayitlar]) => (
                <div key={site_id} style={{ marginBottom: 8, paddingBottom: 4, borderBottom: "1px solid #E2E8F0" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 2 }}>
                    <span style={{ fontWeight: 600, fontSize: 12 }}>{site_id}</span>
                    {kayitlar.length > 1 && (
                      <>
                        <span style={{ fontSize: 10, color: "#94A3B8" }}>({kayitlar.length} aksiyon)</span>
                        <button onClick={() => sicaklikSahaSil(site_id, kayitlar.length)}
                          style={{ marginLeft: "auto", background: "#FCEBEB", color: "#9B1C1C", border: "1px solid #FCA5A5",
                            borderRadius: 4, cursor: "pointer", fontSize: 10, padding: "2px 8px" }}>
                          🗑️ Tümünü Sil
                        </button>
                      </>
                    )}
                  </div>
                  {kayitlar.map((k, i) => (
                    <div key={i} style={{ display: "flex", gap: 8, alignItems: "flex-start",
                      padding: "4px 0", fontSize: 12 }}>
                      <input type="checkbox" checked={seciliSicaklik.has(k.id)} onChange={() => sicaklikSecimToggle(k.id)}
                        style={{ marginTop: 2, flexShrink: 0 }} />
                      <span style={{ padding: "1px 6px", borderRadius: 4, fontSize: 11, flexShrink: 0,
                        background: k.aksiyon_turu === "Değişim Yapıldı" ? "#EAF3DE" : "#FFF3CD",
                        color: k.aksiyon_turu === "Değişim Yapıldı" ? "#2E6B0E" : "#7B4000" }}>
                        {k.aksiyon_turu}
                      </span>
                      <span style={{ color: "#64748B", flexShrink: 0 }}>
                        {k.tarih ? new Date(k.tarih).toLocaleDateString("tr-TR") : ""}
                      </span>
                      <span style={{ color: "#94A3B8", fontSize: 11, flex: 1 }}>{k.not_metni}</span>
                      <button onClick={() => sicaklikNotSil(k.id)}
                        style={{ background: "none", border: "none", cursor: "pointer",
                          fontSize: 13, color: "#E24B4A", flexShrink: 0, padding: 0 }}>🗑️</button>
                    </div>
                  ))}
                </div>
              ))}
            </div>

          </div>
        </div>
      )}

    </div>
  );
}