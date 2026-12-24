import { Tiles, Tile, Kart, SutunGrafik } from "./ui";
import AkuMlRisk, { useAkuMl, YUKSEK, riskYaz, riskRenk } from "./AkuMlRisk";
import { useState, useEffect, useMemo, Fragment } from "react";
import BackupIhtiyac from "./BackupIhtiyac";

const API = "";
const authFetch = (url, options = {}) => {
  const token = localStorage.getItem("token");
  const headers = { "Authorization": `Bearer ${token}` };
  if (!(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  return fetch(url, { ...options, headers: { ...headers, ...options.headers } });

};

const DURUM_RENK = {
  "Kritik": { bg: "#FCEBEB", text: "#9B1C1C", border: "#FCA5A5" },
  "Tekrar Uyarı": { bg: "#FFF3CD", text: "#7B4000", border: "#FCD34D" },
  "Uyarı": { bg: "#FEF9C3", text: "#7B4000", border: "#FDE68A" },
  "Takip Ediliyor": { bg: "#EFF6FF", text: "#1E40AF", border: "#BFDBFE" },
  "Manuel": { bg: "#FFF8F0", text: "#7B3F00", border: "#FCD34D" },
};

const DURUM_ICON = {
  "Kritik": "🔴",
  "Tekrar Uyarı": "⚠️",
  "Uyarı": "🟡",
  "Takip Ediliyor": "🔵",
  "Manuel": "📌",
};

const AKSIYON_TURLERI_AKU = ["Değişim yapıldı", "Alarm kontrolleri yapıldı", "İlave yapıldı"];

function GenelSahaBackupDurumlari({ rol, onVeriDegisti, hedefSaha }) {
  const [veriler, setVeriler] = useState([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [veriHatasi, setVeriHatasi] = useState(null);
  const [aramaMetni, setAramaMetni] = useState(hedefSaha?.site_id || "");
  useEffect(() => { if (hedefSaha?.site_id) setAramaMetni(hedefSaha.site_id); }, [hedefSaha]);
  const [topluMod, setTopluMod] = useState(false);
  const [topluVeriler, setTopluVeriler] = useState({});
  const [topluKaydediliyor, setTopluKaydediliyor] = useState(false);
  const [excelDosya, setExcelDosya] = useState(null);
  const [excelYukleniyor, setExcelYukleniyor] = useState(false);
  const [excelMesaj, setExcelMesaj] = useState("");

  useEffect(() => {
    veriYukle();
  }, []);

  const veriYukle = async () => {
    setYukleniyor(true);
    setVeriHatasi(null);
    try {
      const res = await authFetch(`${API}/aku/genel-backup-durumlari`, { cache: "no-store" });
      const data = await res.json();
      if (Array.isArray(data)) {
        setVeriler(data);
      } else {
        setVeriler([]);
        setVeriHatasi(data?.hata || "Bilinmeyen hata (sunucu liste dönmedi)");
      }
    } catch (e) {
      setVeriler([]);
      setVeriHatasi(e.message);
      console.error("Genel saha backup verisi alınamadı:", e);
    }
    setYukleniyor(false);
  };

  const topluDuzenlemeBaslat = () => {
    const baslangic = {};
    veriler.forEach(s => {
      baslangic[s.site_id] = {
        il: s.il || "", jen_baglama_durumu: s.jen_baglama_durumu || "",
        jen_baglanirmi: s.jen_baglanirmi || "", backup: s.backup || "",
      };
    });
    setTopluVeriler(baslangic);
    setTopluMod(true);
  };

  const topluIptal = () => {
    setTopluMod(false);
    setTopluVeriler({});
  };

  const topluAlanDegistir = (site_id, alan, deger) => {
    setTopluVeriler(prev => ({ ...prev, [site_id]: { ...prev[site_id], [alan]: deger } }));
  };

  const topluKaydet = async () => {
    const degisenler = [];
    veriler.forEach(s => {
      const yeni = topluVeriler[s.site_id];
      if (!yeni) return;
      const eski = {
        il: s.il || "", jen_baglama_durumu: s.jen_baglama_durumu || "",
        jen_baglanirmi: s.jen_baglanirmi || "", backup: s.backup || "",
      };
      if (yeni.il !== eski.il || yeni.jen_baglama_durumu !== eski.jen_baglama_durumu ||
          yeni.jen_baglanirmi !== eski.jen_baglanirmi || yeni.backup !== eski.backup) {
        degisenler.push({ site_id: s.site_id, ...yeni });
      }
    });
    if (degisenler.length === 0) { topluIptal(); return; }
    setTopluKaydediliyor(true);
    try {
      const res = await authFetch(`${API}/aku/genel-backup-durumu-toplu-guncelle`, {
        method: "POST",
        body: JSON.stringify({ guncellemeler: degisenler }),
      });
      const data = await res.json();
      if (data.basarili) {
        topluIptal();
        veriYukle();
        onVeriDegisti && onVeriDegisti();
      } else {
        alert("Kaydedilemedi: " + (data.hata || "bilinmeyen hata"));
      }
    } catch (e) {
      alert("Kaydedilemedi: " + e.message);
    }
    setTopluKaydediliyor(false);
  };

  const excelIndir = async () => {
    const res = await authFetch(`${API}/aku/genel-backup-excel-indir`);
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("application/json")) {
      const data = await res.json();
      alert("İndirilemedi: " + (data.hata || "bilinmeyen hata"));
      return;
    }
    const blob = await res.blob();
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "genel_saha_backup_durumlari.xlsx";
    link.click();
  };

  const excelYukle = async () => {
    if (!excelDosya) { setExcelMesaj("Dosya seçin"); return; }
    setExcelYukleniyor(true);
    const form = new FormData();
    form.append("dosya", excelDosya);
    const res = await authFetch(`${API}/aku/genel-backup-excel-yukle`, { method: "POST", body: form });
    const data = await res.json();
    setExcelMesaj(data.basarili
      ? `Güncellendi: ${data.guncellenen ?? 0}${data.silinen ? ` · Silinen: ${data.silinen}` : ''}`
      : `Hata: ${data.hata}`);
    setExcelYukleniyor(false);
    if (data.basarili) { veriYukle(); onVeriDegisti && onVeriDegisti(); }
  };

  // Noktalı virgülle ayrılmış birden fazla saha kodu ile aynı anda arama yapılabilir
  // (örn: "VRES1;DY726;ERN4Q;PMG4V").
  const aramaTerimleri = aramaMetni.split(';').map(t => t.trim().toLowerCase()).filter(Boolean);
  const filtreli = veriler.filter(s =>
    aramaTerimleri.length === 0 || aramaTerimleri.some(t => s.site_id.toLowerCase().includes(t))
  );

  const saatFormatla = (deger) => {
    if (deger === null || deger === undefined || isNaN(deger)) return '-';
    const toplamDakika = Math.round(Number(deger) * 60);
    const saat = Math.floor(toplamDakika / 60);
    const dakika = toplamDakika % 60;
    return `${String(saat).padStart(2, '0')}:${String(dakika).padStart(2, '0')}`;
  };

  const kolon = { padding: "6px 10px", fontSize: 12, borderBottom: "1px solid #F1F5F9" };
  const inputStil = { width: "100%", padding: "4px 6px", border: "1px solid #E2E8F0", borderRadius: 4, fontSize: 12, boxSizing: "border-box" };

  if (yukleniyor) return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: 200, color: "#94A3B8" }}>
      Yükleniyor...
    </div>
  );

  return (
    <div>
      <div style={{ display: "flex", gap: 8, marginBottom: 16, flexWrap: "wrap", alignItems: "center" }}>
        <input
          type="text"
          placeholder="Saha kodu ara... (örn: VRES1;DY726;ERN4Q)"
          value={aramaMetni}
          onChange={e => setAramaMetni(e.target.value)}
          style={{ padding: "7px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13, width: 260 }}
        />
        <span style={{ fontSize: 12, color: "#94A3B8" }}>{filtreli.length} saha</span>
        <button onClick={excelIndir} style={{ padding: "6px 14px", background: "#1D9E75", color: "#fff", border: "none",
          borderRadius: 6, cursor: "pointer", fontSize: 12, marginLeft: "auto" }}>
          ⬇ Excel İndir
        </button>
      </div>

      {veriHatasi && (
        <div style={{ marginBottom: 16, padding: "10px 14px", borderRadius: 6, fontSize: 13,
          background: "#FCEBEB", color: "#9B1C1C" }}>
          ✗ Liste yüklenemedi: {veriHatasi}
        </div>
      )}

      {(rol === "yetkili" || rol === "admin") && (
        <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 16, flexWrap: "wrap" }}>
          {!topluMod ? (
            <button onClick={topluDuzenlemeBaslat}
              style={{ padding: "6px 14px", background: "#185FA5", color: "#fff", border: "none",
                borderRadius: 6, cursor: "pointer", fontSize: 12 }}>
              ✏️ Toplu Düzenle
            </button>
          ) : (
            <>
              <button onClick={topluKaydet} disabled={topluKaydediliyor}
                style={{ padding: "6px 14px", background: "#1D9E75", color: "#fff", border: "none",
                  borderRadius: 6, cursor: "pointer", fontSize: 12, opacity: topluKaydediliyor ? 0.7 : 1 }}>
                {topluKaydediliyor ? "Kaydediliyor..." : "💾 Tümünü Kaydet"}
              </button>
              <button onClick={topluIptal} disabled={topluKaydediliyor}
                style={{ padding: "6px 14px", background: "#F1F5F9", color: "#374151", border: "none",
                  borderRadius: 6, cursor: "pointer", fontSize: 12 }}>
                İptal
              </button>
              <span style={{ fontSize: 12, color: "#94A3B8" }}>Satırlardaki alanları düzenleyip Tümünü Kaydet'e basın</span>
            </>
          )}
          <div style={{ width: "100%", display: "flex", gap: 8, alignItems: "center", marginTop: 4, flexWrap: "wrap" }}>
            <input type="file" accept=".xlsx" onChange={e => setExcelDosya(e.target.files[0])} />
            <button onClick={excelYukle} disabled={excelYukleniyor}>
              {excelYukleniyor ? "Yükleniyor..." : "Excel Yükle"}
            </button>
            <span style={{ fontSize: 11, color: "#94A3B8" }}>
              (Yüklenen dosya TAM liste sayılır; Site ID ile eşleştirilir — İl, Jen Bağlama Durumu,
              Jen Bağlanır mı?, Backup kolonları güncellenir, dosyada olmayan sahalar sistemden silinir)
            </span>
            {excelMesaj && <span style={{ fontSize: 12 }}>{excelMesaj}</span>}
          </div>
        </div>
      )}

      <div style={{ overflowX: "auto", border: "1px solid #E2E8F0", borderRadius: 8 }}>
        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
          <thead>
            <tr>
              {["Site ID", "İl", "İlçe", "Saha Tipi", "Jen Bağlama Durumu", "Jen Bağlanır mı?", "Backup", "Ort. Backup (sa) (Son 6 ay, son 3)"].map(b => (
                <th key={b} style={{ padding: "8px 10px", background: "#F1F5F9", textAlign: "left",
                  borderBottom: "1px solid #E2E8F0", whiteSpace: "nowrap" }}>{b}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filtreli.map(saha => {
              const veri = topluMod ? (topluVeriler[saha.site_id] || {}) : null;
              return (
                <tr key={saha.site_id}>
                  <td style={{ ...kolon, fontWeight: 600 }}>{saha.site_id}</td>
                  {topluMod ? (
                    <>
                      <td style={kolon}><input style={inputStil} value={veri.il || ""}
                        onChange={e => topluAlanDegistir(saha.site_id, 'il', e.target.value)} /></td>
                      <td style={kolon}>{saha.ilce}</td>
                      <td style={kolon}>{saha.saha_tipi}</td>
                      <td style={kolon}><input style={inputStil} value={veri.jen_baglama_durumu || ""}
                        onChange={e => topluAlanDegistir(saha.site_id, 'jen_baglama_durumu', e.target.value)} /></td>
                      <td style={kolon}><input style={inputStil} value={veri.jen_baglanirmi || ""}
                        onChange={e => topluAlanDegistir(saha.site_id, 'jen_baglanirmi', e.target.value)} /></td>
                      <td style={kolon}><input style={inputStil} value={veri.backup || ""}
                        onChange={e => topluAlanDegistir(saha.site_id, 'backup', e.target.value)} /></td>
                      <td style={kolon}>{saatFormatla(saha.backup_suresi_saat)}</td>
                    </>
                  ) : (
                    <>
                      <td style={kolon}>{saha.il}</td>
                      <td style={kolon}>{saha.ilce}</td>
                      <td style={kolon}>{saha.saha_tipi}</td>
                      <td style={kolon}>{saha.jen_baglama_durumu}</td>
                      <td style={kolon}>{saha.jen_baglanirmi}</td>
                      <td style={kolon}>{saha.backup}</td>
                      <td style={kolon}>{saatFormatla(saha.backup_suresi_saat)}</td>
                    </>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {filtreli.length === 0 && (
        <div style={{ textAlign: "center", color: "#94A3B8", padding: "40px 0", fontSize: 14 }}>
          Saha bulunamadı
        </div>
      )}
    </div>
  );
}

// Excel pivot tablosundaki gibi küçük bir "▾" filtre ikonu + açılır çoklu seçim kutusu.
// secili: null = "tümü seçili", Set = sadece içindeki key'ler dahil.
function FiltreDropdown({ secenekler, secili, setSecili, acik, setAcik, filtreAdi }) {
  const tumSecili = secili === null;
  const toggle = (key) => {
    setSecili(prev => {
      const mevcut = prev === null ? new Set(secenekler.map(([k]) => k)) : new Set(prev);
      if (mevcut.has(key)) mevcut.delete(key); else mevcut.add(key);
      return mevcut;
    });
  };
  return (
    <span style={{ position: "relative", display: "inline-block", marginLeft: 4 }}>
      <button onClick={() => setAcik(acik ? null : filtreAdi)}
        style={{ border: "none", background: "transparent", cursor: "pointer", fontSize: 11,
          color: !tumSecili ? "#185FA5" : "#64748B", fontWeight: !tumSecili ? 700 : 400, padding: 0 }}>
        ▾
      </button>
      {acik && (
        <div style={{ position: "absolute", top: "100%", left: 0, zIndex: 30, background: "#fff",
          border: "1px solid #E2E8F0", borderRadius: 6, boxShadow: "0 4px 14px rgba(0,0,0,0.15)",
          padding: 8, minWidth: 190, maxHeight: 260, overflowY: "auto", fontWeight: 400 }}
          onClick={e => e.stopPropagation()}>
          <div style={{ display: "flex", gap: 10, marginBottom: 6, fontSize: 11 }}>
            <button onClick={() => setSecili(null)}
              style={{ border: "none", background: "none", color: "#185FA5", cursor: "pointer", fontSize: 11, padding: 0 }}>
              Tümünü Seç
            </button>
            <button onClick={() => setSecili(new Set())}
              style={{ border: "none", background: "none", color: "#185FA5", cursor: "pointer", fontSize: 11, padding: 0 }}>
              Temizle
            </button>
          </div>
          {secenekler.map(([key, label]) => (
            <label key={key} style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12,
              padding: "2px 0", cursor: "pointer", color: "#374151" }}>
              <input type="checkbox" checked={tumSecili || secili.has(key)} onChange={() => toggle(key)} />
              {label}
            </label>
          ))}
          <div style={{ textAlign: "right", marginTop: 6 }}>
            <button onClick={() => setAcik(null)}
              style={{ padding: "3px 10px", background: "#185FA5", color: "#fff", border: "none",
                borderRadius: 4, cursor: "pointer", fontSize: 11 }}>
              Tamam
            </button>
          </div>
        </div>
      )}
    </span>
  );
}

// 🔋 Akü Takip Sistemi başlığının altında, sadece "Genel Saha Backup Durumları"
// sekmesi aktifken görünen, o veriden (İl / Jen Bağlanır mı? / Backup / Saha Tipi)
// üretilen özet pivot tablosu. "yenilemeId" değiştiğinde (toplu kayıt veya Excel
// yükleme yapıldığında) veriyi tazeler.
function SahaDurumuOzetTablosu({ yenilemeId }) {
  const [veriler, setVeriler] = useState([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [sahaTipiSecili, setSahaTipiSecili] = useState(null);
  const [ilSecili, setIlSecili] = useState(null);
  const [jenSecili, setJenSecili] = useState(null);
  const [backupSecili, setBackupSecili] = useState(null);
  const [acikFiltre, setAcikFiltre] = useState(null);

  useEffect(() => {
    let iptal = false;
    (async () => {
      setYukleniyor(true);
      try {
        const res = await authFetch(`${API}/aku/genel-backup-durumlari`, { cache: "no-store" });
        const data = await res.json();
        if (!iptal) setVeriler(Array.isArray(data) ? data : []);
      } catch (e) {
        console.error("Saha durumu özeti alınamadı:", e);
      }
      if (!iptal) setYukleniyor(false);
    })();
    return () => { iptal = true; };
  }, [yenilemeId]);

  // Büyük/küçük harf ve ı/İ/I/i farkını yok sayan karşılaştırma için Türkçe-duyarlı normalize.
  const normalizeTxt = (s) => (s ? String(s).trim().toLocaleLowerCase('tr-TR') : '');

  const seceneklerUret = (alan) => {
    const m = new Map();
    veriler.forEach(s => {
      const raw = (s[alan] || '').toString().trim();
      const key = raw ? normalizeTxt(raw) : '(boş)';
      if (!m.has(key)) m.set(key, raw || '(Boş)');
    });
    return [...m.entries()].sort((a, b) => a[1].localeCompare(b[1], 'tr'));
  };

  const sahaTipiSecenekleri = useMemo(() => seceneklerUret('saha_tipi'), [veriler]);
  const ilSecenekleri = useMemo(() => seceneklerUret('il'), [veriler]);
  const jenSecenekleri = useMemo(() => seceneklerUret('jen_baglanirmi'), [veriler]);

  const BACKUP_KOVALAR = [
    { key: '0saat', label: '0 Saat' },
    { key: '0-1saat', label: '0-1 saat' },
    { key: '1-2saat', label: '1-2 Saat' },
    { key: '2-3saat', label: '2-3 saat' },
    { key: '3-4saat', label: '3-4 saat' },
    { key: '4-5saat', label: '4-5 saat' },
    { key: 'ttsharing', label: 'TT Sharing' },
    { key: 'vdfsharing', label: 'VDF Sharing' },
  ];
  const backupKovaBul = (deger) => {
    const n = normalizeTxt(deger);
    if (!n) return { key: 'bos', label: '(Boş)' };
    const sade = n.replace(/\s+/g, '');
    const bulunan = BACKUP_KOVALAR.find(k => k.key === sade);
    if (bulunan) return bulunan;
    const temizSade = n.replace(/[^a-z0-9ığüşöç]/g, '');
    const bulunan2 = BACKUP_KOVALAR.find(k => k.key === temizSade);
    if (bulunan2) return bulunan2;
    if (n.includes('tt') && n.includes('shar')) return { key: 'ttsharing', label: 'TT Sharing' };
    if (n.includes('vdf') && n.includes('shar')) return { key: 'vdfsharing', label: 'VDF Sharing' };
    return { key: 'diger', label: 'Diğer' };
  };

  const backupSecenekleri = useMemo(() => {
    const gorulen = new Set();
    veriler.forEach(s => gorulen.add(backupKovaBul(s.backup).key));
    const sirali = [];
    BACKUP_KOVALAR.forEach(k => { if (gorulen.has(k.key)) sirali.push([k.key, k.label]); });
    if (gorulen.has('diger')) sirali.push(['diger', 'Diğer']);
    if (gorulen.has('bos')) sirali.push(['bos', '(Boş)']);
    return sirali;
  }, [veriler]);

  const pivot = useMemo(() => {
    const dahil = (secimSet, key) => secimSet === null || secimSet.has(key);
    const kovaSirasi = backupSecenekleri.filter(([key]) => dahil(backupSecili, key));
    const satirMap = new Map();

    veriler.forEach(s => {
      const tipRaw = (s.saha_tipi || '').trim();
      const tipKey = tipRaw ? normalizeTxt(tipRaw) : '(boş)';
      if (!dahil(sahaTipiSecili, tipKey)) return;

      const ilRaw = (s.il || '').trim();
      const ilKey = ilRaw ? normalizeTxt(ilRaw) : '(boş)';
      if (!dahil(ilSecili, ilKey)) return;

      const jenRaw = (s.jen_baglanirmi || '').trim();
      const jenKey = jenRaw ? normalizeTxt(jenRaw) : '(boş)';
      if (!dahil(jenSecili, jenKey)) return;

      const kova = backupKovaBul(s.backup);
      if (!dahil(backupSecili, kova.key)) return;

      if (!satirMap.has(ilKey)) satirMap.set(ilKey, { label: ilRaw || '(Boş)', jenMap: new Map() });
      const ilGrup = satirMap.get(ilKey);
      if (!ilGrup.jenMap.has(jenKey)) ilGrup.jenMap.set(jenKey, { label: jenRaw || '(Boş)', sayilar: {} });
      const jenGrup = ilGrup.jenMap.get(jenKey);
      jenGrup.sayilar[kova.key] = (jenGrup.sayilar[kova.key] || 0) + 1;
    });

    const ilSirali = [...satirMap.entries()].sort((a, b) => a[1].label.localeCompare(b[1].label, 'tr'));
    const genelToplamKova = {};
    let genelToplam = 0;

    const satirlar = ilSirali.map(([, ilGrup]) => {
      const jenSirali = [...ilGrup.jenMap.entries()].sort((a, b) => a[1].label.localeCompare(b[1].label, 'tr'));
      const ilToplamKova = {};
      let ilToplam = 0;
      const jenSatirlari = jenSirali.map(([, jenGrup]) => {
        let satirToplam = 0;
        kovaSirasi.forEach(([key]) => {
          const v = jenGrup.sayilar[key] || 0;
          ilToplamKova[key] = (ilToplamKova[key] || 0) + v;
          genelToplamKova[key] = (genelToplamKova[key] || 0) + v;
          satirToplam += v;
        });
        ilToplam += satirToplam;
        genelToplam += satirToplam;
        return { jenLabel: jenGrup.label, sayilar: jenGrup.sayilar, toplam: satirToplam };
      });
      return { ilLabel: ilGrup.label, jenSatirlari, ilToplamKova, ilToplam };
    });

    return { kovaSirasi, satirlar, genelToplamKova, genelToplam };
  }, [veriler, ilSecili, jenSecili, sahaTipiSecili, backupSecili, backupSecenekleri]);

  const hucre = { padding: "5px 10px", fontSize: 12, textAlign: "center", borderBottom: "1px solid #F1F5F9", borderRight: "1px solid #F1F5F9", whiteSpace: "nowrap" };
  const basHucre = { ...hucre, textAlign: "left", fontWeight: 500 };

  if (yukleniyor) return (
    <div style={{ padding: "16px 0", color: "#94A3B8", fontSize: 13 }}>Özet tablo yükleniyor...</div>
  );

  return (
    <div style={{ marginBottom: 24, border: "1px solid #E2E8F0", borderRadius: 8, padding: 16, background: "#fff" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 12, fontSize: 13, fontWeight: 600, color: "#1E293B" }}>
        📊 Saha Durumu Özeti
        <span style={{ fontWeight: 400, fontSize: 11, color: "#94A3B8" }}>(Backup süresine göre saha dağılımı)</span>
      </div>

      <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 10, fontSize: 12, flexWrap: "wrap" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
          <span style={{ color: "#64748B" }}>Saha Tipi:</span>
          <span style={{ fontWeight: 500 }}>
            {sahaTipiSecili === null ? "(Tümü)" : `(${sahaTipiSecili.size} öğe)`}
          </span>
          <FiltreDropdown filtreAdi="sahaTipi" secenekler={sahaTipiSecenekleri} secili={sahaTipiSecili}
            setSecili={setSahaTipiSecili} acik={acikFiltre === "sahaTipi"} setAcik={(v) => setAcikFiltre(v ? "sahaTipi" : null)} />
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
          <span style={{ color: "#64748B" }}>Backup:</span>
          <span style={{ fontWeight: 500 }}>
            {backupSecili === null ? "(Tümü)" : `(${backupSecili.size} öğe)`}
          </span>
          <FiltreDropdown filtreAdi="backupUst" secenekler={backupSecenekleri} secili={backupSecili}
            setSecili={setBackupSecili} acik={acikFiltre === "backupUst"} setAcik={(v) => setAcikFiltre(v ? "backupUst" : null)} />
        </div>
      </div>

      <div style={{ display: "flex", gap: 24, flexWrap: "wrap", alignItems: "flex-start" }}>
      <div style={{ overflowX: "auto", flex: "0 1 auto", minWidth: 0 }}>
        <table style={{ borderCollapse: "collapse", fontSize: 12, minWidth: 600 }}>
          <thead>
            <tr>
              <th style={{ ...basHucre, background: "#DCE6F1" }}>
                İl
                <FiltreDropdown filtreAdi="il" secenekler={ilSecenekleri} secili={ilSecili}
                  setSecili={setIlSecili} acik={acikFiltre === "il"} setAcik={(v) => setAcikFiltre(v ? "il" : null)} />
              </th>
              <th style={{ ...basHucre, background: "#DCE6F1" }}>
                Jen Bağlanır mı?
                <FiltreDropdown filtreAdi="jen" secenekler={jenSecenekleri} secili={jenSecili}
                  setSecili={setJenSecili} acik={acikFiltre === "jen"} setAcik={(v) => setAcikFiltre(v ? "jen" : null)} />
              </th>
              {pivot.kovaSirasi.map(([key, label]) => (
                <th key={key} style={{ ...hucre, background: "#DCE6F1", fontWeight: 600 }}>
                  {label}
                </th>
              ))}
              <th style={{ ...hucre, background: "#DCE6F1", fontWeight: 600 }}>Genel Toplam</th>
            </tr>
          </thead>
          <tbody>
            {pivot.satirlar.map((ilSatir, iIl) => (
              <Fragment key={iIl}>
                {ilSatir.jenSatirlari.map((jenSatir, iJen) => (
                  <tr key={iJen}>
                    {iJen === 0 && (
                      <td rowSpan={ilSatir.jenSatirlari.length} style={{ ...basHucre, textAlign: "center", verticalAlign: "middle", background: "#F8FAFC" }}>
                        {ilSatir.ilLabel}
                      </td>
                    )}
                    <td style={basHucre}>{jenSatir.jenLabel}</td>
                    {pivot.kovaSirasi.map(([key]) => (
                      <td key={key} style={hucre}>{jenSatir.sayilar[key] || ''}</td>
                    ))}
                    <td style={{ ...hucre, fontWeight: 600 }}>{jenSatir.toplam}</td>
                  </tr>
                ))}
                <tr style={{ background: "#F1F5F9", fontWeight: 600 }}>
                  <td colSpan={2} style={basHucre}>Toplam {ilSatir.ilLabel}</td>
                  {pivot.kovaSirasi.map(([key]) => (
                    <td key={key} style={hucre}>{ilSatir.ilToplamKova[key] || ''}</td>
                  ))}
                  <td style={hucre}>{ilSatir.ilToplam}</td>
                </tr>
              </Fragment>
            ))}
            {pivot.satirlar.length === 0 && (
              <tr><td colSpan={2 + pivot.kovaSirasi.length + 1} style={{ ...hucre, textAlign: "center", color: "#94A3B8" }}>Veri yok</td></tr>
            )}
            <tr style={{ background: "#DCE6F1", fontWeight: 700 }}>
              <td colSpan={2} style={basHucre}>Genel Toplam</td>
              {pivot.kovaSirasi.map(([key]) => (
                <td key={key} style={hucre}>{pivot.genelToplamKova[key] || ''}</td>
              ))}
              <td style={hucre}>{pivot.genelToplam}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <JenPasta satirlar={pivot.satirlar} />
      </div>
    </div>
  );
}

const liste_ml = (veriler, harita) => veriler.filter((v) => !v.manuel && (harita[v.site_id] ?? 0) >= YUKSEK).length;

export default function AkuTakip({ rol, hedefSaha }) {
  const ml = useAkuMl();
  const [egilimAcik, setEgilimAcik] = useState(null);
  const [aktifSekme, setAktifSekme] = useState("akutakip");
  const [veriler, setVeriler] = useState([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [filtre, setFiltre] = useState("Tümü");
  const [aramaMetni, setAramaMetni] = useState("");
  const [clusterFiltre, setClusterFiltre] = useState("Tümü");
  const [acikNot, setAcikNot] = useState(null); // hangi sahanın notu açık
  const [notMetni, setNotMetni] = useState("");
  const [aksiyonAlindi, setAksiyonAlindi] = useState(false);
  const [manuelEkleAcik, setManuelEkleAcik] = useState(false);
  const [manuelSiteId, setManuelSiteId] = useState("");
  const [manuelAciklama, setManuelAciklama] = useState("");
  const [manuelMesaj, setManuelMesaj] = useState("");
  const [kaydediliyor, setKaydediliyor] = useState(false);
  const [excelDosya, setExcelDosya] = useState(null);
  const [excelYukleniyor, setExcelYukleniyor] = useState(false);
  const [excelMesaj, setExcelMesaj] = useState("");
  const [backupYenilemeId, setBackupYenilemeId] = useState(0);
  const [yillar, setYillar] = useState([]);
  const [seciliYil, setSeciliYil] = useState(null);
  const [akuHata, setAkuHata] = useState("");
  const [hedefNot, setHedefNot] = useState("");

  // Saha kartındaki "Akü Takip" butonundan gelindiyse: sahayı ara; Akü Takip listesinde
  // yoksa (backup'ı yeterli olduğu için) "Genel Saha Backup Durumları"nda göster.
  useEffect(() => {
    if (!hedefSaha?.site_id || yukleniyor) return;
    const id = hedefSaha.site_id;
    setAramaMetni(id);
    const var_mi = veriler.some(v => String(v.site_id).toUpperCase() === id.toUpperCase());
    if (var_mi) { setAktifSekme("akutakip"); setHedefNot(""); }
    else {
      setAktifSekme("genelbackup");
      setHedefNot(`${id} Akü Takip listesinde yok (son 3 enerji kesintisinin backup ortalaması 1 saatin üstünde ya da yeterli enerji kesintisi yok). Sahanın backup bilgisi aşağıda, Genel Saha Backup Durumları'nda gösteriliyor.`);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hedefSaha, yukleniyor]);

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

  const excelYukle = async () => {
    if (!excelDosya) { setExcelMesaj("Dosya seçin"); return; }
    setExcelYukleniyor(true);
    const form = new FormData();
    form.append("aku_dosya", excelDosya);
    const res = await authFetch(`${API}/aku/excel-yukle`, { method: "POST", body: form });
    const data = await res.json();
    setExcelMesaj(data.basarili ? `Güncellendi: ${data.guncellenen ?? 0}` : `Hata: ${data.hata}`);
    setExcelYukleniyor(false);
    if (data.basarili) veriYukle();
  };

  const veriYukle = async () => {
  setYukleniyor(true);
    try {
      const url = seciliYil !== null ? `${API}/aku/analiz?yil=${seciliYil}` : `${API}/aku/analiz`;
      const res = await authFetch(url);
      const metin = await res.text();
      let data;
      try { data = JSON.parse(metin); } catch { data = { hata: `Sunucu yanıtı okunamadı (HTTP ${res.status}): ${metin.slice(0, 120)}` }; }
      setVeriler(Array.isArray(data) ? data : []);
      setAkuHata(Array.isArray(data) ? "" : (data?.hata || "Bilinmeyen hata"));
    } catch (e) {
      console.error("Akü verisi alınamadı:", e);
      setAkuHata(String(e));
    }
    setYukleniyor(false);
  };

  const verileriSessizYenile = async () => {
    try {
      const url = seciliYil !== null ? `${API}/aku/analiz?yil=${seciliYil}` : `${API}/aku/analiz`;
      const res = await authFetch(url);
      const data = await res.json();
      setVeriler(Array.isArray(data) ? data : []);
    } catch (e) {
      console.error("Akü verisi alınamadı:", e);
    }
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
        body: JSON.stringify({ site_id: manuelSiteId, tip: "aku", aciklama: manuelAciklama }),
      });
      const data = await res.json();
      if (data.basarili) {
        setManuelSiteId(""); setManuelAciklama(""); setManuelMesaj(""); setManuelEkleAcik(false);
        verileriSessizYenile();
      } else {
        setManuelMesaj(data.hata || "Hata oluştu");
      }
    } catch (e) { setManuelMesaj("Hata oluştu"); }
  };



  const notKaydet = async (site_id) => {
    setKaydediliyor(true);
    try {
      const res = await authFetch(`${API}/aku/not-ekle`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          site_id,
          not_metni: notMetni,
          aksiyon_turu: aksiyonAlindi || "",
          aksiyon_alindi: aksiyonAlindi ? 1 : 0,
          tarih: new Date().toISOString().slice(0, 10),
        }),
      });
      const data = await res.json();
      if (data.basarili) {
        setAcikNot(null);
        setNotMetni("");
        setAksiyonAlindi(false);
        setKaydediliyor(false);
        verileriSessizYenile(); // Yenile (tam sayfa yenileme/"Yükleniyor" ekranı olmadan)
        return;
      }
    } catch (e) {
      console.error("Not kaydedilemedi:", e);
    }
    setKaydediliyor(false);
  };

  // Noktalı virgülle ayrılmış birden fazla saha kodu/ilçe ile aynı anda arama yapılabilir
  // (örn: "VRES1;DY726;ERN4Q;PMG4V" -> bu 4 sahadan herhangi biriyle eşleşen satır gösterilir).
  const aramaTerimleri = aramaMetni.split(';').map(t => t.trim().toLowerCase()).filter(Boolean);
  const filtreliVeriler = veriler.filter(s => {
    if (s.manuel) return false; // manuel sahalar ayrı listede gösteriliyor
    const durumEslesti = filtre === "Tümü" || s.durum === filtre;
    const clusterEslesti = clusterFiltre === "Tümü" || s.cluster === clusterFiltre;
    const aramaEslesti = aramaTerimleri.length === 0 ||
      aramaTerimleri.some(t => s.site_id.toLowerCase().includes(t) || s.ilce?.toLowerCase().includes(t));
    return durumEslesti && clusterEslesti && aramaEslesti;
  });

  const ozet = {
  mlYuksek: liste_ml(veriler, ml.harita),
  toplam: veriler.length,
  kritik: veriler.filter(s => s.durum === "Kritik").length,
  tekrarUyari: veriler.filter(s => s.durum === "Tekrar Uyarı").length,
  uyari: veriler.filter(s => s.durum === "Uyarı").length,
  takipEdiliyor: veriler.filter(s => s.durum === "Takip Ediliyor").length,
  };

  const clusterler = ["Tümü", ...new Set(veriler.map(s => s.cluster).filter(Boolean))];

  if (yukleniyor) return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: 200, color: "#94A3B8" }}>
      Yükleniyor...
    </div>
  );

  return (
    <div style={{ fontFamily: "Inter, system-ui, sans-serif", color: "#0F172A" }}>
      {akuHata && (
        <div style={{ background: "#FEF2F2", border: "1px solid #FCA5A5", color: "#991B1B", borderRadius: 6, padding: "8px 12px", fontSize: 12, marginBottom: 12 }}>
          Akü analizi alınamadı: {akuHata}
        </div>
      )}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16, flexWrap: "wrap", gap: 10 }}>
        <div role="group" style={{ display: "flex", gap: 2, padding: 3, background: "#E8ECF2", borderRadius: 9, flexWrap: "wrap" }}>
          {[["akutakip", "Akü Takip"], ["genelbackup", "Genel Saha Backup Durumları"], ["ihtiyac", "Backup İhtiyaç Analizi"], ["ml", "ML risk tahmini"]].map(([key, label]) => (
            <button key={key} onClick={() => setAktifSekme(key)}
              style={{ height: 32, padding: "0 14px", borderRadius: 7, border: 0, cursor: "pointer", fontSize: 12.5, fontWeight: 600,
                boxShadow: aktifSekme === key ? "0 1px 2px rgba(15,23,42,.12)" : "none",
                background: aktifSekme === key ? "#fff" : "transparent", color: aktifSekme === key ? "#0F172A" : "#556070" }}>
              {label}
            </button>
          ))}
        </div>
      </div>

      {hedefNot && aktifSekme === "genelbackup" && (
        <div style={{ background: "#EFF6FF", border: "1px solid #BFDBFE", color: "#1E3A8A", borderRadius: 8, padding: "8px 12px", fontSize: 12, marginBottom: 12 }}>ℹ️ {hedefNot}</div>
      )}
      {aktifSekme === "ml" ? (
        <AkuMlRisk ml={ml} />
      ) : aktifSekme === "ihtiyac" ? (
        <BackupIhtiyac rol={rol} />
      ) : aktifSekme === "genelbackup" ? (
        <>
          <SahaDurumuOzetTablosu yenilemeId={backupYenilemeId} />
          <GenelSahaBackupDurumlari rol={rol} hedefSaha={hedefSaha} onVeriDegisti={() => setBackupYenilemeId(v => v + 1)} />
        </>
      ) : (
      <>

      {/* Özet Kartlar (taslak) */}
      {(() => {
        const liste = veriler.filter((v) => !v.manuel);
        const bekleyen = liste.filter((v) => (v.durum === "Kritik" || v.durum === "Tekrar Uyarı") && !v.son_not).length;
        const kritikOrt = liste.filter((v) => v.durum === "Kritik" && v.ort_backup_dk != null).map((v) => v.ort_backup_dk).sort((a, b) => a - b);
        const med = kritikOrt.length ? kritikOrt[Math.floor(kritikOrt.length / 2)] : null;
        const kova = [["0–30", 0, 30], ["30–60", 30, 60], ["60–90", 60, 90], ["90–120", 90, 120], ["120+", 120, 1e9]];
        const hist = kova.map(([e, a, b]) => ({ etiket: e, deger: liste.filter((v) => v.ort_backup_dk != null && v.ort_backup_dk >= a && v.ort_backup_dk < b).length, renk: b <= 60 ? "#B91C1C" : "#0369A1" }));
        return (<>
          <Tiles>
            <Tile etiket="Takipteki saha" deger={liste.length} baglam={`Uyarı ${ozet.uyari} · Takip ediliyor ${ozet.takipEdiliyor}`} chip={`Kritik ${ozet.kritik}`} chipTur="bad" onClick={() => setFiltre("Kritik")} aktif={filtre === "Kritik"} />
            <Tile etiket="Aksiyon bekleyen" deger={bekleyen} baglam="Not girilmemiş kritik / tekrar uyarı sahası" chip="Öncelik" chipTur="bad" />
            <Tile etiket="Tekrar uyarı" deger={ozet.tekrarUyari} baglam="Aksiyon sonrası backup yine 1 saatin altında" chip="İzle" chipTur="warn" onClick={() => setFiltre("Tekrar Uyarı")} aktif={filtre === "Tekrar Uyarı"} />
            <Tile etiket="ML yüksek risk" deger={ml.veri && !ml.veri.hata ? ozet.mlYuksek : "…"} baglam="Listede, sonraki kesintide < 60 dk olasılığı ≥ %70" chip="Sekmeyi aç" chipTur="info" onClick={() => setAktifSekme("ml")} />
            <Tile etiket="Kritik sahalarda backup" deger={med != null ? Math.round(med) : "—"} birim="dk" baglam="Son 3 kesinti ortalamasının medyanı" />
          </Tiles>
          <Kart baslik="Son 3 ortalama backup dağılımı" alt="Saha sayısı · dakika aralığına göre"
            sag={<span style={{ fontSize: 12.5, color: "#556070" }}><span style={{ color: "#B91C1C" }}>■</span> ≤ 60 dk <span style={{ color: "#0369A1", marginLeft: 10 }}>■</span> Diğer</span>}>
            <SutunGrafik veri={hist} yukseklik={150} />
          </Kart>
        </>);
      })()}

      {/* Filtreler */}
      <div style={{ display: "flex", gap: 8, marginBottom: 16, flexWrap: "wrap", alignItems: "center" }}>
        <input
          type="text"
          placeholder="Saha kodu veya ilçe ara... (örn: VRES1;DY726;ERN4Q)"
          value={aramaMetni}
          onChange={e => setAramaMetni(e.target.value)}
          style={{ height: 36, padding: "0 12px", border: "1px solid #CBD5E1", borderRadius: 8, fontSize: 13, width: 300, boxSizing: "border-box" }}
        />
      </div>

      {/* Kriter Notu */}
      <div style={{ fontSize: 12, color: "#334155", background: "#F0F7FC", border: "1px solid #CFE3F2",
        borderRadius: 10, padding: "10px 14px", marginBottom: 16, lineHeight: 1.5 }}>
        ℹ️ <b>Kriter:</b> Elektrik kaynaklı son 6 ayın son 3 kesintinin backup süresi ortalamasına göre; ortalama ≤1 saat ise <b>Kritik</b>,
        1-2 saat arası ise <b>Uyarı</b> olarak işaretlenir. Aksiyon alınan sahada, aksiyon sonrası yeni bir kesintide backup
        yine 1 saatin altına düşerse saha <b>Tekrar Uyarı</b>'ya döner; yeni kesinti olmazsa <b>Takip Ediliyor</b> görünür.
      </div>

      <div style={{ display: "flex", gap: 8, marginBottom: 16, flexWrap: "wrap", alignItems: "center" }}>
        {["Tümü", "Kritik", "Tekrar Uyarı", "Uyarı", "Takip Ediliyor"].map(d => (
          <button key={d} onClick={() => setFiltre(d)}
            style={{ height: 32, padding: "0 14px", borderRadius: 99, border: `1px solid ${filtre === d ? "#0369A1" : "#CBD5E1"}`, cursor: "pointer", fontSize: 12.5, fontWeight: 600,
              background: filtre === d ? "#0369A1" : "#fff", color: filtre === d ? "#fff" : "#334155" }}>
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
            const url = seciliYil !== null ? `${API}/aku/excel-indir?yil=${seciliYil}` : `${API}/aku/excel-indir`;
            const res = await authFetch(url);
            const blob = await res.blob();
            const link = document.createElement("a");
            link.href = URL.createObjectURL(blob);
            link.download = "aku_analiz.xlsx";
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
          <span style={{ fontSize: 11.5, color: "#556070" }}>
            (Toplu saha eklemek için; Exceli indirip Site ID ve Manuel Eklendi kısımlarını doldurun.
            Toplu düzenleme için Son Not; Aksiyon Türü; Aksiyon Tarihi kısmını doldurun)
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
                style={{ padding: "6px 14px", background: "#7B3F00", color: "#fff", border: "none",
                  borderRadius: 6, cursor: "pointer", fontSize: 12 }}>
                {manuelEkleAcik ? "İptal" : "+ Manuel Saha Ekle"}
              </button>
            )}
          </div>

          {/* Ekleme Formu */}
          {manuelEkleAcik && (
            <div style={{ background: "#FFF8F0", border: "1px solid #FCD34D", borderRadius: 8,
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
                    placeholder="Akü problemi açıklaması..."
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

          {/* Manuel Saha Listesi */}
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {veriler.filter(s => s.manuel).map(saha => {
              const notAcik = acikNot === saha.site_id;
              return (
                <div key={saha.site_id} style={{ borderRadius: 8, background: "#FFF8F0",
                  border: "1px solid #FCD34D", overflow: "hidden" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 12, padding: "10px 16px" }}>
                    <div style={{ fontSize: 14 }}>📌</div>
                    <div style={{ flex: 1 }}>
                      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <span style={{ fontWeight: 700, fontSize: 14 }}>{saha.site_id}</span>
                        <span style={{ fontSize: 11, padding: "1px 8px", borderRadius: 99,
                          background: "#FFF3CD", color: "#7B4000", border: "1px solid #FCD34D" }}>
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
                          <span style={{ marginLeft: 8 }}>· {saha.ilce} · {saha.cluster} · {saha.aku_bilgisi}</span>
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
                          setAksiyonAlindi(saha.son_not?.aksiyon_alindi || false);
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
                            await authFetch(`${API}/aku/not-sil/${saha.son_not.id}`, { method: "DELETE" });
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
                        {AKSIYON_TURLERI_AKU.map(tur => (
                          <button key={tur} onClick={() => setAksiyonAlindi(tur)}
                            style={{ padding: "5px 12px", borderRadius: 6, cursor: "pointer", fontSize: 12,
                              border: "1px solid #E2E8F0",
                              background: aksiyonAlindi === tur ? "#185FA5" : "#fff",
                              color: aksiyonAlindi === tur ? "#fff" : "#374151" }}>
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

      {/* Saha Listesi (taslak: tablo) */}
      <div className="koru" style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, overflow: "hidden", boxShadow: "0 1px 2px rgba(15,23,42,.04)" }}>
        <div style={{ padding: "16px 20px 10px", display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "baseline" }}>
          <div>
            <div style={{ fontSize: 16, fontWeight: 600 }}>Sahalar · {filtre}</div>
            <div style={{ fontSize: 12.5, color: "#556070", marginTop: 3 }}>Mini çubuklar son 3 enerji kesintisinin backup süresi (eski → yeni); kırmızı = yetersiz. Satır sırası değişmedi.</div>
          </div>
          <span style={{ fontSize: 12.5, color: "#556070" }}>{filtreliVeriler.length} saha</span>
        </div>
        <div style={{ overflowX: "auto" }}>
        <table style={{ width: "100%", minWidth: 1240, borderCollapse: "collapse", fontSize: 13 }}>
          <thead>
            <tr>
              {["Saha", "İlçe · cluster", "Akü", "Son 3 backup", "Ort. (dk)", "Eğilim", "ML risk", "SPOF", "Gelir", "Saha durumu", "Durum", "Son not", ""].map((h, i) => (
                <th key={i} scope="col" style={{ textAlign: i === 4 || i === 6 || i === 7 ? "right" : "left", padding: "9px 12px", fontSize: 11, fontWeight: 600, textTransform: "uppercase",
                  letterSpacing: ".04em", color: "#556070", background: "#F8FAFC", borderTop: "1px solid #E2E8F0", borderBottom: "1px solid #E2E8F0", whiteSpace: "nowrap" }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
        {filtreliVeriler.map(saha => {
          const durumStil = DURUM_RENK[saha.durum] || DURUM_RENK["Normal"];
          const notAcik = acikNot === saha.site_id;
          const td = { padding: "10px 12px", borderBottom: notAcik ? "none" : "1px solid #EEF2F6", verticalAlign: "middle" };
          const kesintiler = [...(saha.son_kesintiler || [])].reverse();
          return (
            <Fragment key={saha.site_id}>
            <tr style={{ background: notAcik ? "#F8FAFC" : "#fff" }}>
              <td style={{ ...td, fontWeight: 700, whiteSpace: "nowrap" }}>{saha.site_id}</td>
              <td style={{ ...td, color: "#334155" }}>{saha.ilce}<div style={{ fontSize: 11.5, color: "#556070" }}>{saha.cluster}</div></td>
              <td style={{ ...td, color: "#334155", whiteSpace: "nowrap" }}>{saha.aku_bilgisi}</td>
              <td style={{ ...td, whiteSpace: "nowrap" }}>
                <span style={{ display: "inline-flex", gap: 4, alignItems: "flex-end", height: 22, verticalAlign: "middle" }}>
                  {kesintiler.map((k, i) => (
                    <span key={i} title={`${k.tarih ? k.tarih.substring(8,10) + "." + k.tarih.substring(5,7) + "." + k.tarih.substring(0,4) : ""} · ${k.sifir ? "0:00" : k.backup?.substring(0, 5)}`}
                      style={{ width: 8, height: Math.max(4, Math.min(22, (k.backup_dakika || 0) / 8)), background: k.yetersiz ? "#B91C1C" : "#0F766E", borderRadius: 2 }} />
                  ))}
                </span>
                <span style={{ fontSize: 11.5, color: "#556070", marginLeft: 8 }}>
                  {kesintiler.map((k, i) => (
                    <span key={i} title={k.tarih || ""} style={{ color: k.yetersiz ? "#B91C1C" : "#0F766E", fontWeight: 600 }}>{i > 0 ? " · " : ""}{k.sifir ? "0:00" : k.backup?.substring(0, 5)}</span>
                  ))}
                </span>
              </td>
              <td style={{ ...td, textAlign: "right", fontWeight: 700, fontVariantNumeric: "tabular-nums", color: saha.ort_backup_dk != null && saha.ort_backup_dk <= 60 ? "#B91C1C" : "#0F172A" }}>{saha.ort_backup_dk ?? "—"}</td>
              <td style={{ ...td, position: "relative" }}>
                <EgilimHucre saha={saha} acik={egilimAcik === saha.site_id} onToggle={() => setEgilimAcik(egilimAcik === saha.site_id ? null : saha.site_id)} />
              </td>
              <td style={{ ...td, textAlign: "right", fontWeight: 700, color: riskRenk(ml.harita[saha.site_id]), cursor: "help" }}
                title={ml.veri ? `Sonraki enerji kesintisinde backup < 60 dk olasılığı (Random Forest)\n${(ml.nedenler[saha.site_id] || []).join("\n") || "Belirgin bir etken yok"}` : "Model hesaplanıyor"}>
                {ml.veri ? riskYaz(ml.harita[saha.site_id]) : "…"}</td>
              <td style={{ ...td, textAlign: "right" }}>{saha.spof ?? "-"}</td>
              <td style={{ ...td, whiteSpace: "nowrap" }}>{saha.gelir_bandi}</td>
              <td style={{ ...td, color: "#334155" }}>{saha.saha_durumu}</td>
              <td style={td}>
                <span style={{ display: "inline-flex", alignItems: "center", height: 22, padding: "0 8px", borderRadius: 999, background: durumStil.bg, color: durumStil.text, fontSize: 11.5, fontWeight: 600, whiteSpace: "nowrap" }}>{saha.durum}</span>
                {saha.son_not?.aksiyon_alindi && (
                  <div style={{ fontSize: 11, color: "#0F766E", fontWeight: 600, marginTop: 4, whiteSpace: "nowrap" }}>✓ {saha.son_not.aksiyon_turu || "Aksiyon Alındı"}{saha.son_not.tarih ? ` · ${new Date(saha.son_not.tarih).toLocaleDateString("tr-TR")}` : ""}</div>
                )}
              </td>
              <td style={{ ...td, color: "#334155", maxWidth: 240 }}>
                {saha.son_not ? (
                  <span style={{ display: "flex", gap: 6, alignItems: "flex-start" }}>
                    <span style={{ flex: 1 }}><span style={{ color: "#556070" }}>{saha.son_not.tarih ? new Date(saha.son_not.tarih).toLocaleDateString("tr-TR") : ""}:</span> {saha.son_not.not_metni}</span>
                    {(rol === "yetkili" || rol === "admin") && (
                      <button aria-label="Notu sil" onClick={async () => {
                        if (window.confirm("Bu notu silmek istediğinize emin misiniz?")) {
                          await authFetch(`${API}/aku/not-sil/${saha.son_not.id}`, { method: "DELETE" });
                          veriYukle();
                        }
                      }} style={{ background: "none", border: "none", cursor: "pointer", fontSize: 13, color: "#B91C1C", padding: 0 }}>🗑️</button>
                    )}
                  </span>
                ) : <span style={{ color: "#94A3B8" }}>—</span>}
              </td>
              <td style={{ ...td, textAlign: "right" }}>
                {(rol === "yetkili" || rol === "admin") && (
                  <button onClick={() => {
                    if (notAcik) {
                      setAcikNot(null);
                    } else {
                      setAcikNot(saha.site_id);
                      setNotMetni(saha.son_not?.not_metni || "");
                      setAksiyonAlindi(saha.son_not?.aksiyon_alindi || false);
                    }
                  }} style={{ height: 30, padding: "0 12px", borderRadius: 8, border: "1px solid #CBD5E1",
                    background: "#fff", cursor: "pointer", fontSize: 12.5, fontWeight: 600, color: "#0369A1", whiteSpace: "nowrap" }}>
                    {notAcik ? "Kapat" : "Not gir"}
                  </button>
                )}
              </td>
            </tr>
            {notAcik && (
              <tr><td colSpan={13} style={{ padding: 0, borderBottom: "1px solid #EEF2F6" }}>
                <div style={{ padding: "12px 16px", borderTop: "1px solid #E2E8F0", background: "#FAFAFA" }}>
                  <textarea
                    value={notMetni}
                    onChange={e => setNotMetni(e.target.value)}
                    placeholder="Aksiyon notunu girin... (örn: Akü değişimi yapıldı, 2 lityum yenilendi)"
                    style={{ width: "100%", minHeight: 70, padding: "8px 12px", border: "1px solid #E2E8F0",
                      borderRadius: 6, fontSize: 13, resize: "vertical", boxSizing: "border-box" }}
                  />
                  <div style={{ display: "flex", gap: 10, marginTop: 8, alignItems: "center", flexWrap: "wrap" }}>
                    <span style={{ fontSize: 13, color: "#374151" }}>Aksiyon Türü:</span>
                    {AKSIYON_TURLERI_AKU.map(tur => (
                        <button key={tur} onClick={() => setAksiyonAlindi(tur)}
                          style={{ padding: "5px 12px", borderRadius: 6, cursor: "pointer", fontSize: 12,
                            border: "1px solid #E2E8F0",
                            background: aksiyonAlindi === tur ? "#185FA5" : "#fff",
                            color: aksiyonAlindi === tur ? "#fff" : "#374151" }}>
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
              </td></tr>
            )}
            </Fragment>
          );
        })}
          </tbody>
        </table>
        </div>
      </div>

      {filtreliVeriler.length === 0 && (
        <div style={{ textAlign: "center", color: "#94A3B8", padding: "40px 0", fontSize: 14 }}>
          Filtre kriterlerine uygun saha bulunamadı
        </div>
      )}
      </>
      )}
    </div>
  );
}
// Jen bağlanabilir mi? (EVET / HAYIR) oranı — Saha Durumu Özeti tablosundaki aynı filtrelerle (il / jen / saha tipi / backup)
const JEN_RENK = { EVET: "#0F766E", HAYIR: "#B91C1C" };
function JenPasta({ satirlar }) {
  const top = {};
  const ilBazli = [];
  (satirlar || []).forEach(il => {
    const ilSay = {};
    il.jenSatirlari.forEach(j => {
      const k = String(j.jenLabel || "(Boş)").toLocaleUpperCase("tr");
      top[k] = (top[k] || 0) + j.toplam;
      ilSay[k] = (ilSay[k] || 0) + j.toplam;
    });
    ilBazli.push({ il: il.ilLabel, say: ilSay, toplam: il.ilToplam });
  });
  const dilimler = Object.entries(top).filter(([, v]) => v > 0).sort((a, b) => (a[0] === "EVET" ? -1 : b[0] === "EVET" ? 1 : b[1] - a[1]));
  const toplam = dilimler.reduce((a, [, v]) => a + v, 0);
  if (!toplam) return null;
  const R = 70, r = 44, C = 90;
  let aci = -Math.PI / 2;
  const yay = (a0, a1) => {
    const b = a1 - a0 > Math.PI ? 1 : 0;
    const p = (rad, a) => `${C + rad * Math.cos(a)},${C + rad * Math.sin(a)}`;
    return `M${p(R, a0)} A${R},${R} 0 ${b} 1 ${p(R, a1)} L${p(r, a1)} A${r},${r} 0 ${b} 0 ${p(r, a0)} Z`;
  };
  const renk = (k, i) => JEN_RENK[k] || ["#94A3B8", "#64748B", "#CBD5E1"][i % 3];
  const yz = (v, t) => (t ? `%${Math.round((v / t) * 100)}` : "—");
  const evet = top.EVET || 0;
  const dilimYollari = dilimler.map(([k, v], i) => { const a0 = aci; aci += (v / toplam) * Math.PI * 2; return { k, v, i, d: yay(a0, aci) }; });
  return (
    <div style={{ flex: "1 1 300px", minWidth: 280, display: "flex", flexDirection: "column", gap: 14 }}>
      <div style={{ fontSize: 13, fontWeight: 600, color: "#1E293B" }}>Jen bağlanabilir mi? <span style={{ fontWeight: 400, fontSize: 11.5, color: "#556070" }}>· tablodaki filtrelerle</span></div>
      <div style={{ display: "flex", gap: 18, alignItems: "center", flexWrap: "wrap" }}>
        <svg viewBox="0 0 180 180" width="180" height="180" role="img" aria-label={`Jen bağlanabilir oranı: EVET ${yz(evet, toplam)}`}>
          {dilimler.length === 1
            ? <circle cx={C} cy={C} r={(R + r) / 2} fill="none" stroke={renk(dilimler[0][0], 0)} strokeWidth={R - r} />
            : dilimYollari.map(({ k, v, i, d }) => <path key={k} d={d} fill={renk(k, i)} stroke="#fff" strokeWidth="2"><title>{`${k}: ${v} saha (${yz(v, toplam)})`}</title></path>)}
          <text x={C} y={C - 4} textAnchor="middle" fontSize="22" fontWeight="700" fill="#0F172A">{yz(evet, toplam)}</text>
          <text x={C} y={C + 15} textAnchor="middle" fontSize="11" fill="#556070">jen bağlanabilir</text>
        </svg>
        <div style={{ display: "flex", flexDirection: "column", gap: 8, fontSize: 13 }}>
          {dilimler.map(([k, v], i) => (
            <div key={k} style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <span style={{ width: 12, height: 12, borderRadius: 3, background: renk(k, i) }} />
              <span style={{ fontWeight: 600, minWidth: 56 }}>{k}</span>
              <span style={{ fontVariantNumeric: "tabular-nums" }}>{v} saha</span>
              <span style={{ color: "#556070", fontWeight: 600 }}>{yz(v, toplam)}</span>
            </div>))}
          <div style={{ fontSize: 12, color: "#556070", borderTop: "1px solid #EEF2F6", paddingTop: 6 }}>Toplam {toplam} saha</div>
        </div>
      </div>
      {ilBazli.length > 1 && (
        <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
          <div style={{ fontSize: 11, fontWeight: 600, color: "#556070", textTransform: "uppercase", letterSpacing: ".04em" }}>İl bazında</div>
          {ilBazli.map(x => {
            const e = x.say.EVET || 0, h = x.say.HAYIR || 0, d = x.toplam - e - h;
            return (
              <div key={x.il} style={{ display: "grid", gridTemplateColumns: "48px 1fr auto", gap: 10, alignItems: "center", fontSize: 12 }} title={`${x.il}: EVET ${e} · HAYIR ${h}${d ? ` · diğer ${d}` : ""}`}>
                <span style={{ fontWeight: 600 }}>{x.il}</span>
                <span style={{ display: "flex", height: 10, borderRadius: 5, overflow: "hidden", background: "#EEF2F6" }}>
                  <span style={{ width: `${(e / (x.toplam || 1)) * 100}%`, background: JEN_RENK.EVET }} />
                  <span style={{ width: `${(h / (x.toplam || 1)) * 100}%`, background: JEN_RENK.HAYIR }} />
                </span>
                <span style={{ textAlign: "right", color: "#334155", fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap" }}>{yz(e, x.toplam)} evet · {x.toplam} saha</span>
              </div>);
          })}
        </div>
      )}
    </div>
  );
}

// Eğilim: son 12 ayın enerji kesintisi backup dizisi (eskiden yeniye); tıklayınca dizi açılır
const EGILIM_STIL = { "düşüyor": ["#FDECEC", "#B91C1C", "↓"], "artıyor": ["#E6F4F1", "#0F766E", "↑"], "stabil": ["#EEF2F6", "#475569", "→"], "az veri": ["#F8FAFC", "#94A3B8", "·"] };
function EgilimHucre({ saha, acik, onToggle }) {
  const e = saha.egilim || "az veri";
  const [bg, fg, ok] = EGILIM_STIL[e] || EGILIM_STIL["az veri"];
  const dk = (m) => (m == null ? "—" : `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`);
  const dizi = saha.backup_dizi || [];
  return (
    <>
      <button type="button" onClick={onToggle} aria-expanded={acik} title={dizi.map(x => dk(x.dk)).join(" → ")}
        style={{ display: "inline-flex", alignItems: "center", gap: 4, height: 24, padding: "0 9px", borderRadius: 999, border: 0, background: bg, color: fg, fontSize: 11.5, fontWeight: 700, cursor: "pointer", whiteSpace: "nowrap" }}>
        {ok} {e}
      </button>
      {acik && (
        <div role="dialog" style={{ position: "absolute", zIndex: 20, top: "100%", left: 0, marginTop: 4, background: "#0F172A", color: "#fff", borderRadius: 8, padding: "10px 12px", boxShadow: "0 8px 24px rgba(15,23,42,.3)", minWidth: 260 }}>
          <div style={{ fontSize: 11, color: "#94A3B8", marginBottom: 6 }}>Son 12 ay · enerji kesintisi backup (eskiden yeniye)</div>
          <div style={{ fontSize: 14, fontWeight: 700, fontVariantNumeric: "tabular-nums", lineHeight: 1.5 }}>
            {dizi.map((x, i) => (
              <span key={i} title={x.tarih} style={{ color: x.dk != null && x.dk < 60 ? "#FCA5A5" : "#fff" }}>{i > 0 ? <span style={{ color: "#64748B" }}> → </span> : ""}{dk(x.dk)}</span>))}
          </div>
          <div style={{ fontSize: 11, color: "#94A3B8", marginTop: 6 }}>{dizi.length ? `${dizi[0].tarih.slice(8, 10)}.${dizi[0].tarih.slice(5, 7)}.${dizi[0].tarih.slice(0, 4)} – ${dizi[dizi.length - 1].tarih.slice(8, 10)}.${dizi[dizi.length - 1].tarih.slice(5, 7)}.${dizi[dizi.length - 1].tarih.slice(0, 4)}` : ""} · son 3 ortalaması öncekilere göre %20+ değişirse düşüyor / artıyor</div>
        </div>
      )}
    </>
  );
}
