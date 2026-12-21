import { useState, useEffect } from "react";

const API = "";
const authFetch = (url, options = {}) => {
  const token = localStorage.getItem("token");
  const headers = { "Authorization": `Bearer ${token}` };
  if (!(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  return fetch(url, { ...options, headers: { ...headers, ...options.headers } });
};

const RISK_RENK = {
  "Kritik": { bg: "#FCEBEB", text: "#9B1C1C", border: "#FCA5A5" },
  "Tekrar Uyarı": { bg: "#FFF3CD", text: "#7B4000", border: "#FCD34D" },
  "Riskli": { bg: "#FEF9C3", text: "#7B4000", border: "#FDE68A" },
  "Uyarı": { bg: "#EFF6FF", text: "#1E40AF", border: "#BFDBFE" },
  "Takip Ediliyor": { bg: "#EAF3DE", text: "#2E6B0E", border: "#86EFAC" },
  "Manuel": { bg: "#FFF8F0", text: "#7B3F00", border: "#FCD34D" },
};

const RISK_ICON = {
  "Kritik": "🔴",
  "Tekrar Uyarı": "⚠️",
  "Riskli": "🟡",
  "Uyarı": "🔵",
  "Takip Ediliyor": "🟢",
  "Manuel": "📌",
};

const AKSIYON_TURLERI = ["Bakım Yapıldı", "Değişim Yapıldı"];

export default function SicaklikTakip({ rol }) {
  const [veriler, setVeriler] = useState([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [filtre, setFiltre] = useState("Tümü");
  const [aramaMetni, setAramaMetni] = useState("");
  const [clusterFiltre, setClusterFiltre] = useState("Tümü");
  const [acikNot, setAcikNot] = useState(null);
  const [notMetni, setNotMetni] = useState("");
  const [aksiyonTuru, setAksiyonTuru] = useState("Bakım Yapıldı");
  const [kaydediliyor, setKaydediliyor] = useState(false);
  const [manuelEkleAcik, setManuelEkleAcik] = useState(false);
  const [manuelSiteId, setManuelSiteId] = useState("");
  const [manuelAciklama, setManuelAciklama] = useState("");
  const [manuelMesaj, setManuelMesaj] = useState("");
  const [excelDosya, setExcelDosya] = useState(null);
  const [excelYukleniyor, setExcelYukleniyor] = useState(false);
  const [excelMesaj, setExcelMesaj] = useState("");
  const [yillar, setYillar] = useState([]);
  const [seciliYil, setSeciliYil] = useState(null);
  const [ortakKritikSahalar, setOrtakKritikSahalar] = useState([]);
  const [ortakKritikAcik, setOrtakKritikAcik] = useState(false);

  const excelYukle = async () => {
    if (!excelDosya) { setExcelMesaj("Dosya seçin"); return; }
    setExcelYukleniyor(true);
    const form = new FormData();
    form.append("sicaklik_dosya", excelDosya);
    const res = await authFetch(`${API}/sicaklik/excel-yukle`, { method: "POST", body: form });
    const data = await res.json();
    setExcelMesaj(data.basarili ? `Güncellendi: ${data.guncellenen ?? 0}` : `Hata: ${data.hata}`);
    setExcelYukleniyor(false);
    if (data.basarili) veriYukle();
  };

  useEffect(() => {
    authFetch(`${API}/karsilastirma/yillar`)
      .then(res => res.json())
      .then(data => {
        if (Array.isArray(data)) {
          setYillar(data);
          if (data.length > 0) setSeciliYil(data[data.length - 1]);
        }
      })
      .catch(e => console.error("Yıllar alınamadı:", e));
  }, []);

  useEffect(() => {
    if (seciliYil !== null) veriYukle();
  }, [seciliYil]);

  useEffect(() => {
    authFetch(`${API}/sicaklik/ortak-kritik-sahalar`)
      .then(res => res.json())
      .then(data => setOrtakKritikSahalar(Array.isArray(data) ? data : []))
      .catch(e => console.error("Ortak kritik sahalar alınamadı:", e));
  }, []);

  const veriYukle = async () => {
  setYukleniyor(true);
    try {
      const url = seciliYil !== null ? `${API}/sicaklik/analiz?yil=${seciliYil}` : `${API}/sicaklik/analiz`;
      const res = await authFetch(url);
      const data = await res.json();
      setVeriler(Array.isArray(data) ? data : []);
    } catch (e) {
      console.error("Akü verisi alınamadı:", e);
    }
    setYukleniyor(false);
  };

  const manuelEkle = async () => {
    if (!manuelSiteId) { setManuelMesaj("Saha kodu zorunlu"); return; }
    // Saha zaten listede mi kontrol et
    const mevcutMu = veriler.some(s => s.site_id === manuelSiteId && !s.manuel);
    if (mevcutMu) {
      setManuelMesaj("Bu saha zaten sistemde mevcut — normal listede not ekleyebilirsiniz");
      return;
    }
    try {
      const res = await authFetch(`${API}/manuel/ekle`, {
        method: "POST",
        body: JSON.stringify({ site_id: manuelSiteId, tip: "sicaklik", aciklama: manuelAciklama }),
      });
      const data = await res.json();
      if (data.basarili) {
        setManuelSiteId(""); setManuelAciklama(""); setManuelMesaj(""); setManuelEkleAcik(false);
        veriYukle();
      } else {
        setManuelMesaj(data.hata || "Hata oluştu");
      }
    } catch (e) { setManuelMesaj("Hata oluştu"); }
  };



  const notKaydet = async (site_id) => {
    setKaydediliyor(true);
    try {
      const res = await authFetch(`${API}/sicaklik/not-ekle`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          site_id,
          not_metni: notMetni,
          aksiyon_turu: aksiyonTuru,
          tarih: new Date().toISOString().slice(0, 10),
        }),
      });
      const data = await res.json();
      if (data.basarili) {
        setAcikNot(null);
        setNotMetni("");
        setAksiyonTuru("Bakım Yapıldı");
        veriYukle();
      }
    } catch (e) {
      console.error("Not kaydedilemedi:", e);
    }
    setKaydediliyor(false);
  };

  const filtreliVeriler = veriler.filter(s => {
    if (s.manuel) return false;
    const riskEslesti = filtre === "Tümü" || s.risk === filtre;
    const clusterEslesti = clusterFiltre === "Tümü" || s.cluster === clusterFiltre;
    // Noktalı virgülle ayrılmış birden fazla saha kodu/ilçe ile aynı anda arama yapılabilir
    // (örn: "VRES1;DY726;ERN4Q;PMG4V" -> bu 4 sahadan herhangi biriyle eşleşen satır gösterilir).
    const aramaTerimleri = aramaMetni.split(';').map(t => t.trim().toLowerCase()).filter(Boolean);
    const aramaEslesti = aramaTerimleri.length === 0 ||
      aramaTerimleri.some(t => s.site_id.toLowerCase().includes(t) || s.ilce?.toLowerCase().includes(t));
    return riskEslesti && clusterEslesti && aramaEslesti;
  });

  const ozet = {
  toplam: veriler.length,
  kritik: veriler.filter(s => s.risk === "Kritik").length,
  tekrarUyari: veriler.filter(s => s.risk === "Tekrar Uyarı").length,
  riskli: veriler.filter(s => s.risk === "Riskli").length,
  uyari: veriler.filter(s => s.risk === "Uyarı").length,
  takipEdiliyor: veriler.filter(s => s.risk === "Takip Ediliyor").length,
  };

  const clusterler = ["Tümü", ...new Set(veriler.map(s => s.cluster).filter(Boolean))];

  const formatTarih = (tarih) => {
    if (!tarih) return "";
    return tarih.substring(8, 10) + "." + tarih.substring(5, 7) + "." + tarih.substring(2, 4);
  };

  if (yukleniyor) return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: 200, color: "#94A3B8" }}>
      Yükleniyor...
    </div>
  );

  return (
    <div style={{ fontFamily: "Inter, system-ui, sans-serif", color: "#0F172A" }}>
      <div style={{ display: "flex", flexDirection: "column", gap: 4, marginBottom: 16 }}>
        <div style={{ fontFamily: "'Space Grotesk', Inter, sans-serif", fontWeight: 600, fontSize: 20, color: "#0F172A" }}>Sıcaklık / Klima Takip Sistemi</div>
        <div style={{ fontSize: 13, color: "#556070" }}>Yüksek sıcaklık nedeniyle kapanan sahalar, risk durumu ve klima aksiyonları.</div>
      </div>

      {/* Özet Kartlar */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))", gap: 10, marginBottom: 20 }}>
        {[
          { label: "Toplam Saha", value: ozet.toplam, renk: "#185FA5", bg: "#EBF3FF", onClick: null },
          { label: "🔴 Kritik (3+)", value: ozet.kritik, renk: "#9B1C1C", bg: "#FCEBEB", onClick: () => setFiltre("Kritik") },
          { label: "⚠️ Tekrar Uyarı", value: ozet.tekrarUyari, renk: "#7B4000", bg: "#FFF3CD", onClick: () => setFiltre("Tekrar Uyarı") },
          { label: "🟡 Riskli (2)", value: ozet.riskli, renk: "#7B4000", bg: "#FEF9C3", onClick: () => setFiltre("Riskli") },
          { label: "🔵 Uyarı (1)", value: ozet.uyari, renk: "#1E40AF", bg: "#EFF6FF", onClick: () => setFiltre("Uyarı") },
          { label: "🟢 Takip Ediliyor", value: ozet.takipEdiliyor, renk: "#2E6B0E", bg: "#EAF3DE", onClick: () => setFiltre("Takip Ediliyor") },
          { label: "📌 Manuel", value: veriler.filter(s => s.manuel && s.risk === "Manuel").length, renk: "#7B4000", bg: "#FFF8F0", onClick: null },
          { label: "🔁 Ortak Kritik (Tüm Yıllar)", value: ortakKritikSahalar.length, renk: "#6B21A8", bg: "#F3E8FF", onClick: () => setOrtakKritikAcik(true) },
        ].map((k, i) => (
          <div key={i} style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "12px 14px",
            cursor: k.onClick ? "pointer" : "default", display: "flex", flexDirection: "column", gap: 6 }}
            onClick={() => k.onClick && k.onClick()}>
            <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 11, fontWeight: 600, color: "#556070", textTransform: "uppercase", letterSpacing: ".04em" }}>
              <span style={{ width: 8, height: 8, borderRadius: "50%", background: k.renk, flexShrink: 0 }} />{k.label.replace(/^[^\wÇĞİÖŞÜçğıöşü(]+\s/u, "")}
            </div>
            <div style={{ fontFamily: "'Space Grotesk', Inter, sans-serif", fontSize: 26, fontWeight: 600, color: k.renk }}>{k.value}</div>
          </div>
        ))}
      </div>

      {/* Filtreler */}
      <div style={{ display: "flex", gap: 8, marginBottom: 16, flexWrap: "wrap", alignItems: "center" }}>
        <input
          type="text"
          placeholder="Saha kodu veya ilçe ara... (örn: VRES1;DY726;ERN4Q)"
          value={aramaMetni}
          onChange={e => setAramaMetni(e.target.value)}
          style={{ height: 36, padding: "0 12px", border: "1px solid #CBD5E1", borderRadius: 8, fontSize: 13, width: 280, boxSizing: "border-box" }}
        />
        {["Tümü", "Kritik", "Tekrar Uyarı", "Riskli", "Uyarı", "Takip Ediliyor"].map(d => (
          <button key={d} onClick={() => setFiltre(d)}
            style={{ height: 32, padding: "0 14px", borderRadius: 99, border: `1px solid ${filtre === d ? "#0369A1" : "#CBD5E1"}`,
              cursor: "pointer", fontSize: 12.5, fontWeight: 600,
              background: filtre === d ? "#0369A1" : "#fff",
              color: filtre === d ? "#fff" : "#334155" }}>
            {d}
          </button>
        ))}
        <select value={clusterFiltre} onChange={e => setClusterFiltre(e.target.value)}
          style={{ height: 34, padding: "0 10px", border: "1px solid #CBD5E1", borderRadius: 8, fontSize: 12.5, background: "#fff" }}>
          {clusterler.map(c => <option key={c} value={c}>{c}</option>)}
        </select>
        <select value={seciliYil ?? ""} onChange={e => setSeciliYil(Number(e.target.value))}
          style={{ height: 34, padding: "0 10px", border: "1px solid #CBD5E1", borderRadius: 8, fontSize: 12.5, background: "#fff" }}>
          {yillar.map(y => <option key={y} value={y}>{y}</option>)}
        </select>
        <span style={{ fontSize: 12, color: "#94A3B8" }}>{filtreliVeriler.length} saha</span>
        <button onClick={async () => {
          const url = seciliYil !== null ? `${API}/sicaklik/excel-indir?yil=${seciliYil}` : `${API}/sicaklik/excel-indir`;
          const res = await authFetch(url);
          const blob = await res.blob();
          const link = document.createElement("a");
          link.href = URL.createObjectURL(blob);
          link.download = "sicaklik_analiz.xlsx";
          link.click();
        }} style={{ height: 34, padding: "0 14px", background: "#0369A1", color: "#fff", border: "none",
          borderRadius: 8, cursor: "pointer", fontSize: 12.5, fontWeight: 600, marginLeft: "auto" }}>
            ⬇ Excel İndir
        </button>
      </div>

      {(rol === "yetkili" || rol === "admin") && (
        <div style={{ display: "flex", gap: 10, alignItems: "center", marginBottom: 16, flexWrap: "wrap", background: "#F8FAFC", border: "1px solid #E2E8F0", borderRadius: 10, padding: "10px 12px" }}>
          <input type="file" accept=".xlsx" onChange={e => setExcelDosya(e.target.files[0])} style={{ fontSize: 12 }} />
          <button onClick={excelYukle} disabled={excelYukleniyor}
            style={{ height: 32, padding: "0 14px", borderRadius: 8, border: "1px solid #0369A1", background: "#fff", color: "#0369A1", fontWeight: 600, fontSize: 12.5, cursor: "pointer" }}>
            {excelYukleniyor ? "Yükleniyor..." : "Excel Yükle"}
          </button>
          <span style={{ fontSize: 11, color: "#94A3B8" }}>
            (Toplu saha eklemek için; Exceli indirip Site ID ve Manuel Eklendi kısımlarını doldurun. Toplu düzenleme için Son Not; Aksiyon Türü; Aksiyon Tarihi kısmını doldurun)
          </span>
          {excelMesaj && <span style={{ fontSize: 12 }}>{excelMesaj}</span>}
        </div>
      )}

      {/* Manuel Eklenen Sahalar */}
      {(veriler.filter(s => s.manuel).length > 0 || (rol === "yetkili" || rol === "admin")) && (
        <div style={{ marginTop: 20 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
            <div style={{ fontWeight: 500, fontSize: 13, color: "#374151" }}>
              📌 Manuel Eklenen Sahalar ({veriler.filter(s => s.manuel).length})
            </div>
            {(rol === "yetkili" || rol === "admin") && (
              <button onClick={() => setManuelEkleAcik(!manuelEkleAcik)}
                style={{ padding: "6px 14px", background: "#D85A30", color: "#fff", border: "none",
                  borderRadius: 6, cursor: "pointer", fontSize: 12 }}>
                {manuelEkleAcik ? "İptal" : "+ Manuel Saha Ekle"}
              </button>
            )}
          </div>

          {manuelEkleAcik && (
            <div style={{ background: "#FFF5F5", border: "1px solid #FCA5A5", borderRadius: 8,
              padding: "16px", marginBottom: 12 }}>
              <div style={{ display: "flex", gap: 10, alignItems: "flex-end", flexWrap: "wrap" }}>
                <div>
                  <div style={{ fontSize: 12, color: "#374151", marginBottom: 4 }}>Saha Kodu</div>
                  <input value={manuelSiteId} onChange={e => setManuelSiteId(e.target.value.toUpperCase())}
                    placeholder="XXXXX"
                    style={{ padding: "7px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13, width: 120 }} />
                </div>
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 12, color: "#374151", marginBottom: 4 }}>Açıklama</div>
                  <input value={manuelAciklama} onChange={e => setManuelAciklama(e.target.value)}
                    placeholder="Sıcaklık/klima problemi açıklaması..."
                    style={{ padding: "7px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13, width: "100%", boxSizing: "border-box" }} />
                </div>
                <button onClick={manuelEkle}
                  style={{ padding: "7px 16px", background: "#185FA5", color: "#fff", border: "none",
                    borderRadius: 6, cursor: "pointer", fontSize: 13 }}>
                  Ekle
                </button>
              </div>
              {manuelMesaj && <div style={{ marginTop: 8, fontSize: 12, color: "#9B1C1C" }}>{manuelMesaj}</div>}
            </div>
          )}

          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {veriler.filter(s => s.manuel).map(saha => {
              const notAcik = acikNot === saha.site_id;
              return (
                <div key={saha.site_id} style={{ borderRadius: 8, background: "#FFF5F5",
                  border: "1px solid #FCA5A5", overflow: "hidden" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 12, padding: "10px 16px" }}>
                    <div style={{ fontSize: 14 }}>📌</div>
                    <div style={{ flex: 1 }}>
                      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <span style={{ fontWeight: 700, fontSize: 14 }}>{saha.site_id}</span>
                        <span style={{ fontSize: 11, padding: "1px 8px", borderRadius: 99,
                          background: "#FCEBEB", color: "#9B1C1C", border: "1px solid #FCA5A5" }}>
                          Manuel Eklendi
                        </span>
                        {saha.son_not?.aksiyon_alindi && (
                          <span style={{ fontSize: 11, padding: "1px 8px", borderRadius: 99,
                            background: "#EAF3DE", color: "#2E6B0E", border: "1px solid #86EFAC" }}>
                            ✓ {saha.son_not.aksiyon_turu} — {saha.son_not.tarih ? new Date(saha.son_not.tarih).toLocaleDateString("tr-TR") : ""}
                          </span>
                        )}
                      </div>
                      <div style={{ fontSize: 11, color: "#64748B", marginTop: 2 }}>
                        {saha.manuel_aciklama}
                        {saha.son_kesinti_tarih && (
                          <span style={{ marginLeft: 8, color: "#E24B4A", fontWeight: 500 }}>
                            · Son Kesinti: {saha.son_kesinti_tarih.substring(8,10)}.{saha.son_kesinti_tarih.substring(5,7)}.{saha.son_kesinti_tarih.substring(2,4)}
                          </span>
                        )}
                        {saha.ilce && (
                          <span style={{ marginLeft: 8 }}>· {saha.ilce} · {saha.cluster}</span>
                        )}
                        <span style={{ marginLeft: 8 }}>· SPOF: {saha.spof ?? '-'} · Gelir: {saha.gelir_bandi} · Saha Durumu: {saha.saha_durumu}</span>
                      </div>
                    </div>
                    {(rol === "yetkili" || rol === "admin") && (
                      <button onClick={() => {
                        if (notAcik) { setAcikNot(null); }
                        else {
                          setAcikNot(saha.site_id);
                          setNotMetni(saha.son_not?.not_metni || "");
                          setAksiyonTuru(saha.son_not?.aksiyon_turu || "Bakım Yapıldı");
                        }
                      }} style={{ padding: "6px 12px", borderRadius: 6, border: "1px solid #E2E8F0",
                        background: "#fff", cursor: "pointer", fontSize: 12, color: "#374151" }}>
                        {notAcik ? "Kapat" : "🔧 Aksiyon"}
                      </button>
                    )}
                    {(rol === "yetkili" || rol === "admin") && (
                      <button onClick={async () => {
                        if (window.confirm("Bu sahayı silmek istediğinize emin misiniz?")) {
                          await authFetch(`${API}/manuel/sil/${saha.manuel_id}`, { method: "DELETE" });
                          veriYukle();
                        }
                      }} style={{ background: "none", border: "none", cursor: "pointer",
                        fontSize: 14, color: "#E24B4A" }}>🗑️</button>
                    )}
                  </div>

                  {/* Son Not */}
                  {saha.son_not && !notAcik && (
                    <div style={{ padding: "8px 16px", background: "#F0FDF4", borderTop: "1px solid #E2E8F0",
                      fontSize: 12, color: "#166534", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <span>
                        📋 <span style={{ fontWeight: 500 }}>
                          {saha.son_not.tarih ? new Date(saha.son_not.tarih).toLocaleDateString("tr-TR") : ""}
                          {saha.son_not.aksiyon_alindi ? ` ✓ ${saha.son_not.aksiyon_turu}` : ""}:
                        </span> {saha.son_not.not_metni}
                      </span>
                      {(rol === "yetkili" || rol === "admin") && (
                        <button onClick={async () => {
                          if (window.confirm("Bu notu silmek istediğinize emin misiniz?")) {
                            await authFetch(`${API}/sicaklik/not-sil/${saha.son_not.id}`, { method: "DELETE" });
                            veriYukle();
                          }
                        }} style={{ background: "none", border: "none", cursor: "pointer",
                          fontSize: 14, color: "#E24B4A" }}>🗑️</button>
                      )}
                    </div>
                  )}

                  {/* Not Formu */}
                  {notAcik && (
                    <div style={{ padding: "12px 16px", borderTop: "1px solid #E2E8F0", background: "#FAFAFA" }}>
                      <textarea value={notMetni} onChange={e => setNotMetni(e.target.value)}
                        placeholder="Aksiyon notunu girin..."
                        style={{ width: "100%", minHeight: 70, padding: "8px 12px", border: "1px solid #E2E8F0",
                          borderRadius: 6, fontSize: 13, resize: "vertical", boxSizing: "border-box" }} />
                      <div style={{ display: "flex", gap: 10, marginTop: 8, alignItems: "center", flexWrap: "wrap" }}>
                        <span style={{ fontSize: 13, color: "#374151" }}>Aksiyon Türü:</span>
                        {AKSIYON_TURLERI.map(tur => (
                          <button key={tur} onClick={() => setAksiyonTuru(tur)}
                            style={{ padding: "5px 12px", borderRadius: 6, cursor: "pointer", fontSize: 12,
                              border: "1px solid #E2E8F0",
                              background: aksiyonTuru === tur ? "#185FA5" : "#fff",
                              color: aksiyonTuru === tur ? "#fff" : "#374151" }}>
                            {tur}
                          </button>
                        ))}
                        <button onClick={() => notKaydet(saha.site_id)} disabled={kaydediliyor || !notMetni}
                          style={{ padding: "7px 16px", background: "#185FA5", color: "#fff", border: "none",
                            borderRadius: 6, cursor: "pointer", fontSize: 13,
                            opacity: (kaydediliyor || !notMetni) ? 0.6 : 1 }}>
                          {kaydediliyor ? "Kaydediliyor..." : "Kaydet"}
                        </button>
                        <button onClick={() => setAcikNot(null)}
                          style={{ padding: "7px 16px", background: "#F1F5F9", color: "#374151", border: "none",
                            borderRadius: 6, cursor: "pointer", fontSize: 13 }}>
                          İptal
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}


      {/* Saha Listesi */}
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {filtreliVeriler.map(saha => {
          const riskStil = RISK_RENK[saha.risk] || RISK_RENK["Takipte"];
          const notAcik = acikNot === saha.site_id;

          return (
            <div key={saha.site_id} style={{
              border: "1px solid #E2E8F0",
              borderRadius: 10, background: "#fff", overflow: "hidden"
            }}>
              {/* Saha Başlığı */}
              <div style={{ display: "flex", alignItems: "center", gap: 12, padding: "12px 16px",
                background: "#fff" }}>
                <span aria-hidden="true" style={{ width: 10, height: 10, borderRadius: "50%", background: riskStil.text, flexShrink: 0 }} title={RISK_ICON[saha.risk]} />
                <div style={{ flex: 1 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                    <span style={{ fontWeight: 700, fontSize: 14, color: "#1E293B" }}>{saha.site_id}</span>
                    <span style={{ fontSize: 11, padding: "1px 8px", borderRadius: 99,
                      background: riskStil.bg, color: riskStil.text, border: `1px solid ${riskStil.border}`,
                      fontWeight: 600 }}>{saha.risk}</span>
                    <span style={{ fontSize: 11, color: "#64748B" }}>
                      {saha.kesinti_sayisi} kesinti · {saha.toplam_sure} sa toplam · Ort. {saha.ort_sure} sa
                    </span>
                    {saha.son_not && (
                      <span style={{ fontSize: 11, padding: "1px 8px", borderRadius: 99,
                        background: "#EAF3DE", color: "#2E6B0E", border: "1px solid #86EFAC" }}>
                        ✓ {saha.son_not.aksiyon_turu} — {formatTarih(saha.son_not.tarih)}
                      </span>
                    )}
                  </div>
                  <div style={{ fontSize: 11, color: "#64748B", marginTop: 2 }}>
                    {saha.ilce} · {saha.cluster}
                    {saha.aylik_dagilim && Object.keys(saha.aylik_dagilim).length > 0 && (
                      <span style={{ marginLeft: 8 }}>
                        ({Object.entries(saha.aylik_dagilim).map(([ay, adet]) => `${ay}:${adet}`).join(', ')})
                      </span>
                    )}
                  </div>
                </div>

                {/* Son 3 Kesinti */}
                <div style={{ display: "flex", gap: 6 }}>
                  {saha.son_kesintiler.map((k, i) => (
                    <div key={i} style={{
                      textAlign: "center", padding: "4px 8px", borderRadius: 6,
                      background: "#fff", border: "1px solid #E2E8F0"
                    }}>
                      <div style={{ fontSize: 9, color: "#94A3B8" }}>{formatTarih(k.tarih)}</div>
                      <div style={{ fontSize: 12, fontWeight: 600, color: "#D85A30" }}>
                        {k.kesinti_sure_saat ? `${Math.round(k.kesinti_sure_saat * 60)}dk` : "-"}
                      </div>
                    </div>
                  ))}
                </div>

                {/* Aksiyon Butonu */}
                {(rol === "yetkili" || rol === "admin") && (
                  <button onClick={() => {
                    if (notAcik) {
                      setAcikNot(null);
                    } else {
                      setAcikNot(saha.site_id);
                      setNotMetni(saha.son_not?.not_metni || "");
                      setAksiyonTuru(saha.son_not?.aksiyon_turu || "Bakım Yapıldı");
                    }
                  }} style={{ padding: "6px 12px", borderRadius: 6, border: "1px solid #E2E8F0",
                    background: "#fff", cursor: "pointer", fontSize: 12, color: "#374151", flexShrink: 0 }}>
                    {notAcik ? "Kapat" : "🔧 Aksiyon"}
                  </button>
                )}
              </div>

              {/* Not Girişi */}
              {notAcik && (
                <div style={{ padding: "12px 16px", borderTop: "1px solid #E2E8F0", background: "#FAFAFA" }}>
                  <textarea
                    value={notMetni}
                    onChange={e => setNotMetni(e.target.value)}
                    placeholder="Aksiyon notunu girin... (örn: Klima bakımı yapıldı, filtre temizlendi)"
                    style={{ width: "100%", minHeight: 70, padding: "8px 12px",
                      border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13,
                      resize: "vertical", boxSizing: "border-box" }}
                  />
                  <div style={{ display: "flex", gap: 10, marginTop: 8, alignItems: "center", flexWrap: "wrap" }}>
                    <span style={{ fontSize: 13, color: "#374151" }}>Aksiyon Türü:</span>
                    {AKSIYON_TURLERI.map(tur => (
                      <button key={tur} onClick={() => setAksiyonTuru(tur)}
                        style={{ padding: "5px 12px", borderRadius: 6, cursor: "pointer", fontSize: 12,
                          border: "1px solid #E2E8F0",
                          background: aksiyonTuru === tur ? "#185FA5" : "#fff",
                          color: aksiyonTuru === tur ? "#fff" : "#374151" }}>
                        {tur}
                      </button>
                    ))}
                    <button onClick={() => notKaydet(saha.site_id)}
                      disabled={kaydediliyor || !notMetni}
                      style={{ padding: "7px 16px", background: "#185FA5", color: "#fff",
                        border: "none", borderRadius: 6, cursor: "pointer", fontSize: 13,
                        opacity: (kaydediliyor || !notMetni) ? 0.6 : 1, marginLeft: "auto" }}>
                      {kaydediliyor ? "Kaydediliyor..." : "Kaydet"}
                    </button>
                    <button onClick={() => setAcikNot(null)}
                      style={{ padding: "7px 16px", background: "#F1F5F9", color: "#374151",
                        border: "none", borderRadius: 6, cursor: "pointer", fontSize: 13 }}>
                      İptal
                    </button>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {filtreliVeriler.length === 0 && (
        <div style={{ textAlign: "center", color: "#94A3B8", padding: "40px 0", fontSize: 14 }}>
          Filtre kriterlerine uygun saha bulunamadı
        </div>
      )}

      {/* Ortak Kritik Sahalar - yeni pencere gibi açılan modal */}
      {ortakKritikAcik && (
        <div style={{ position: "fixed", top: 0, left: 0, right: 0, bottom: 0,
          background: "rgba(0,0,0,0.5)", display: "flex", alignItems: "center", justifyContent: "center",
          zIndex: 1000 }} onClick={() => setOrtakKritikAcik(false)}>
          <div style={{ background: "#fff", borderRadius: 10, padding: 24, width: "90%", maxWidth: 820,
            maxHeight: "85vh", overflowY: "auto" }} onClick={e => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
              <div style={{ fontWeight: 700, fontSize: 16, color: "#1E293B" }}>
                🔁 Tüm Yıllarda Ortak Kritik Sahalar ({ortakKritikSahalar.length})
              </div>
              <button onClick={() => setOrtakKritikAcik(false)}
                style={{ background: "none", border: "none", fontSize: 20, cursor: "pointer", color: "#64748B" }}>✕</button>
            </div>
            <div style={{ fontSize: 11, color: "#64748B", marginBottom: 12 }}>
              Veritabanındaki TÜM yıllarda (2025, 2026, 2027...) risk seviyesi "Kritik" olarak tekrar eden sahalar.
            </div>
            {ortakKritikSahalar.length === 0 ? (
              <div style={{ color: "#94A3B8", textAlign: "center", padding: "30px 0" }}>Ortak kritik saha bulunamadı</div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {ortakKritikSahalar.map(s => (
                  <div key={s.site_id} style={{ border: "1px solid #FCA5A5", borderRadius: 8,
                    padding: "10px 14px", background: "#FCEBEB" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                      <span style={{ fontWeight: 700 }}>{s.site_id}</span>
                      <span style={{ fontSize: 11, color: "#64748B" }}>{s.il} · {s.ilce} · {s.cluster}</span>
                      <span style={{ fontSize: 11, padding: "1px 8px", borderRadius: 99, background: "#9B1C1C", color: "#fff" }}>
                        {s.kritik_yil_sayisi} yılda kritik
                      </span>
                    </div>
                    <div style={{ fontSize: 11, color: "#64748B", marginTop: 4 }}>
                      {Object.entries(s.yillik_detay || {}).map(([yil, d]) => (
                        <span key={yil} style={{ marginRight: 10 }}>
                          {yil}: {d.kesinti_sayisi} kesinti / {d.toplam_sure} sa
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

    </div>
  );
}