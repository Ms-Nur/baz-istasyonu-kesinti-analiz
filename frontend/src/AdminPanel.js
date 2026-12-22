import { useState, useEffect } from "react";

import { BOLGE } from "./config";
import { useIslemLog, IslemGecmisi, SonCalisma } from "./AdminIslem";

const API = "";
// Frontend ve API aynı Cloud Run servisinden sunulur; ara proxy (ve onun 60 sn
// zaman aşımı) olmadığından ağır admin işlemleri de aynı (göreli) adrese gider.
const DIRECT_API = API;

const authFetch = (url, options = {}) => {
  const token = localStorage.getItem("token");
  const headers = { "Authorization": `Bearer ${token}` };
  if (!(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  return fetch(url, { ...options, headers: { ...headers, ...options.headers } });
};

const ROL_ETIKET = {
  goruntuleyen: "Görüntüleyen",
  yetkili: "Yetkili",
  admin: "Admin",
};

const ROL_RENK = {
  goruntuleyen: { bg: "#EFF6FF", text: "#1E40AF" },
  yetkili: { bg: "#EAF3DE", text: "#2E6B0E" },
  admin: { bg: "#FCEBEB", text: "#9B1C1C" },
};

// Tarih / tarih aralığı seçimi: Başlangıç + (isteğe bağlı) Bitiş. Bitiş boşsa tek gün.
const _trTarih = (t) => (t ? t.split("-").reverse().join(".") : "");
function aralikMetni(bas, bit) {
  if (!bit || bit === bas) return _trTarih(bas);
  const [a, b] = bit < bas ? [bit, bas] : [bas, bit];
  const gun = Math.round((new Date(b) - new Date(a)) / 86400000) + 1;
  return `${_trTarih(a)} – ${_trTarih(b)} (${gun} gün)`;
}
function TarihAraligi({ bas, bit, setBas, setBit }) {
  const st = { padding: "8px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13, boxSizing: "border-box", width: "100%" };
  return (
    <div>
      <div style={{ display: "flex", gap: 8, alignItems: "flex-end" }}>
        <label style={{ flex: 1, fontSize: 11, color: "#64748B" }}>Başlangıç
          <input type="date" value={bas} onChange={e => { setBas(e.target.value); if (bit && e.target.value > bit) setBit(""); }} style={st} />
        </label>
        <label style={{ flex: 1, fontSize: 11, color: "#64748B" }}>Bitiş (isteğe bağlı)
          <input type="date" value={bit} min={bas || undefined} onChange={e => setBit(e.target.value)} style={st} />
        </label>
      </div>
      {bas && <div style={{ fontSize: 12, color: "#185FA5", marginTop: 6 }}>Seçilen: {aralikMetni(bas, bit)}</div>}
    </div>
  );
}

export default function AdminPanel({ onVeriDegisti } = {}) {
  const [kullanicilar, setKullanicilar] = useState([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [aktifSekme, setAktifSekme] = useState("liste");

  // Yeni kullanıcı form
  const [yeniKadi, setYeniKadi] = useState("");
  const [yeniAdSoyad, setYeniAdSoyad] = useState("");
  const [yeniMail, setYeniMail] = useState("");
  const [yeniRol, setYeniRol] = useState("goruntuleyen");
  const [ekleHata, setEkleHata] = useState("");
  const [ekleMesaj, setEkleMesaj] = useState("");

  // Şifre sıfırlama
  const [sifirKadi, setSifirKadi] = useState("");
  const [sifirMesaj, setSifirMesaj] = useState("");
  const [sifirHata, setSifirHata] = useState("");

  // Hazır dosya yenile
  const [hazirYenileniyor, setHazirYenileniyor] = useState(false);
  const [hazirMesaj, setHazirMesaj] = useState("");
  const [hazirHata, setHazirHata] = useState("");

  // İl/Cluster yenile (referans.xlsx baz alınarak il/ilçe/cluster/cluster dağılımını
  // yeniden hesaplar - yeni upload beklemeden, referansta sonradan düzeltilen sahaları
  // düzeltmek için)
  const [ilClusterYenileniyor, setIlClusterYenileniyor] = useState(false);
  const [ilClusterMesaj, setIlClusterMesaj] = useState("");
  const [ilClusterHata, setIlClusterHata] = useState("");

  // Mains 3 kolon geriye dönük doldurma (mains_baslangic_2, mains_bitis, mains_ie_no)
  const [mainsDosyalar, setMainsDosyalar] = useState([]);
  const [mainsYukleniyor, setMainsYukleniyor] = useState(false);
  const [mainsMesaj, setMainsMesaj] = useState("");
  const [mainsHata, setMainsHata] = useState("");

  // Mains Yenile: mains eşleştirme kodunda düzeltme yapıldığında, aynı data.xlsx
  // dosyaları tekrar seçilip SADECE mains alanları (legacy dahil) + Toplam Mains
  // Süresi/Sayısı güncellenir - referans dosyasına bağlı alanlara dokunulmaz,
  // tarih silmeye gerek kalmaz.
  const [mainsYenileDosyalar, setMainsYenileDosyalar] = useState([]);
  const [mainsYenileYukleniyor, setMainsYenileYukleniyor] = useState(false);
  const [mainsYenileMesaj, setMainsYenileMesaj] = useState("");
  const [mainsYenileHata, setMainsYenileHata] = useState("");

  // Mains Yenile - Arşivden: daha önce yüklenen data.xlsx dosyaları sunucuda
  // tarih bazlı arşivlendiği için (yüklenen_data klasörü), dosya seçmeden sadece
  // tarih işaretleyerek mains alanlarını güncelleme.
  const [arsivTarihleri, setArsivTarihleri] = useState([]);
  const [arsivSecili, setArsivSecili] = useState([]);
  const [arsivYukleniyor, setArsivYukleniyor] = useState(false);
  const [arsivMesaj, setArsivMesaj] = useState("");
  const [arsivHata, setArsivHata] = useState("");

  // Tarihe göre kesinti sil (hatalı/eksik yüklenen bir günü düzeltilmiş dosyayla
  // tekrar yüklemeden önce o tarihe ait eski kayıtları temizlemek için)
  const [silTarih, setSilTarih] = useState("");
  const [silBitis, setSilBitis] = useState("");
  const [silYukleniyor, setSilYukleniyor] = useState(false);
  const [silMesaj, setSilMesaj] = useState("");
  const [silHata, setSilHata] = useState("");

  const [ckSilTarih, setCkSilTarih] = useState("");
  const [ckSilBitis, setCkSilBitis] = useState("");
  const [ckSilYukleniyor, setCkSilYukleniyor] = useState(false);
  const [ckSilMesaj, setCkSilMesaj] = useState("");
  const [ckSilHata, setCkSilHata] = useState("");

  const [ckTemizleYukleniyor, setCkTemizleYukleniyor] = useState(false);
  const [ckTemizleMesaj, setCkTemizleMesaj] = useState("");
  // işlem sonrası mesajlar değişince günlük yeniden okunur
  const islemLog = useIslemLog(500, `${aktifSekme}-${hazirMesaj}-${ilClusterMesaj}-${arsivMesaj}-${silMesaj}-${mainsMesaj}-${mainsYenileMesaj}-${ckSilMesaj}-${ckTemizleMesaj}-${ekleMesaj}-${sifirMesaj}`);
  const [ckTemizleHata, setCkTemizleHata] = useState("");

  // KPI Trafik Availability (bölge) excel yükleme
  const [kpiDosya, setKpiDosya] = useState(null);
  const [kpiBolge, setKpiBolge] = useState(BOLGE);
  const [kpiYukleniyor, setKpiYukleniyor] = useState(false);
  const [kpiMesaj, setKpiMesaj] = useState("");
  const [kpiHata, setKpiHata] = useState("");

  useEffect(() => {
    veriYukle();
    arsivTarihleriGetir();
  }, []);

  const arsivTarihleriGetir = async () => {
    try {
      const res = await authFetch(`${API}/veri/yuklenen-tarihler`);
      const data = await res.json();
      setArsivTarihleri(Array.isArray(data.tarihler) ? data.tarihler : []);
    } catch (e) {
      console.error(e);
    }
  };

  const arsivTarihToggle = (t) => {
    setArsivSecili(prev => prev.includes(t) ? prev.filter(x => x !== t) : [...prev, t]);
  };

  const mainsYenileArsivden = async () => {
    setArsivHata(""); setArsivMesaj("");
    if (!arsivSecili || arsivSecili.length === 0) {
      setArsivHata("En az bir tarih seçin");
      return;
    }
    setArsivYukleniyor(true);
    try {
      const res = await authFetch(`${API}/veri/mains-yenile-tarih`, {
        method: "POST",
        body: JSON.stringify({ tarihler: arsivSecili }),
      });
      const data = await res.json();
      if (data.basarili) {
        const hataBilgi = (data.hatalar && data.hatalar.length) ? ` — Hatalar: ${data.hatalar.join(" | ")}` : "";
        const atlananBilgi = (data.atlanan_tarihler && data.atlanan_tarihler.length)
          ? ` — Arşivde yok: ${data.atlanan_tarihler.join(", ")}` : "";
        setArsivMesaj(`Güncellenen: ${data.guncellenen}, Atlanan: ${data.atlanan}${atlananBilgi}${hataBilgi}`);
        setArsivSecili([]);
        if (onVeriDegisti) onVeriDegisti();
      } else {
        setArsivHata(data.hata || "Hata oluştu");
      }
    } catch (e) {
      setArsivHata("Sunucuya bağlanılamadı: " + e.message);
    }
    setArsivYukleniyor(false);
  };

  const veriYukle = async () => {
    setYukleniyor(true);
    try {
      const res = await authFetch(`${API}/admin/kullanicilar`);
      const data = await res.json();
      setKullanicilar(Array.isArray(data) ? data : []);
    } catch (e) {
      console.error(e);
    }
    setYukleniyor(false);
  };

  const kullaniciEkle = async () => {
    setEkleHata(""); setEkleMesaj("");
    if (!yeniKadi || !yeniMail) {
      setEkleHata("Kullanıcı adı ve mail adresi zorunlu");
      return;
    }
    try {
      const res = await authFetch(`${API}/admin/kullanici-ekle`, {
        method: "POST",
        body: JSON.stringify({ kullanici_adi: yeniKadi, ad_soyad: yeniAdSoyad, mail: yeniMail, rol: yeniRol }),
      });
      const data = await res.json();
      if (data.basarili) {
        setEkleMesaj(data.mesaj || "Kullanıcı eklendi, giriş bilgileri maile gönderildi");
        setYeniKadi(""); setYeniAdSoyad(""); setYeniMail(""); setYeniRol("goruntuleyen");
        veriYukle();
      } else {
        setEkleHata(data.hata || "Hata oluştu");
      }
    } catch (e) {
      setEkleHata("Sunucuya bağlanılamadı");
    }
  };

  const sifreSifirla = async () => {
    setSifirHata(""); setSifirMesaj("");
    if (!sifirKadi) {
      setSifirHata("Kullanıcı seçin");
      return;
    }
    try {
      const res = await authFetch(`${API}/admin/sifre-sifirla`, {
        method: "POST",
        body: JSON.stringify({ kullanici_adi: sifirKadi }),
      });
      const data = await res.json();
      if (data.basarili) {
        setSifirMesaj(data.mesaj || "Yeni şifre kullanıcının mailine gönderildi");
        setSifirKadi("");
      } else {
        setSifirHata(data.hata || "Hata oluştu");
      }
    } catch (e) {
      setSifirHata("Sunucuya bağlanılamadı");
    }
  };

  // Giriş yapan admin kendi rolünü/durumunu değiştiremez (kendini kilitlememesi için)
  const benimKadi = (() => { try { return JSON.parse(localStorage.getItem("kullanici") || "{}").kullanici_adi; } catch { return null; } })();

  const rolDegistir = async (kullanici_adi, rol) => {
    if (!window.confirm(`${kullanici_adi} kullanıcısının rolü "${ROL_ETIKET[rol]}" olarak değiştirilsin mi?`)) return;
    try {
      const res = await authFetch(`${API}/admin/kullanici-rol-guncelle`, {
        method: "POST",
        body: JSON.stringify({ kullanici_adi, rol }),
      });
      const data = await res.json();
      if (data.basarili === false) alert(data.hata || "Rol değiştirilemedi");
      veriYukle();
    } catch (e) {
      console.error(e);
    }
  };

  const durumDegistir = async (kullanici_adi, aktif) => {
    try {
      await authFetch(`${API}/admin/kullanici-durum`, {
        method: "POST",
        body: JSON.stringify({ kullanici_adi, aktif: aktif ? 1 : 0 }),
      });
      veriYukle();
    } catch (e) {
      console.error(e);
    }
  };

  const hazirDosyayiYenile = async () => {
    setHazirHata(""); setHazirMesaj("");
    setHazirYenileniyor(true);
    try {
      const res = await authFetch(`${DIRECT_API}/admin/hazir-yenile`, { method: "POST" });
      const data = await res.json();
      if (data.basarili) {
        setHazirMesaj("Hazır dosyalar (tüm yıllar) yeniden oluşturuldu");
      } else {
        setHazirHata(data.hata || "Hata oluştu");
      }
    } catch (e) {
      setHazirHata("Sunucuya bağlanılamadı");
    }
    setHazirYenileniyor(false);
  };

  const ilClusterYenile = async () => {
    setIlClusterHata(""); setIlClusterMesaj("");
    setIlClusterYenileniyor(true);
    try {
      const res = await authFetch(`${DIRECT_API}/admin/il-cluster-yenile`, { method: "POST" });
      const data = await res.json();
      if (data.basarili) {
        setIlClusterMesaj(`${data.guncellenen} satır güncellendi, hazır dosyalar yeniden oluşturuldu`);
      } else {
        setIlClusterHata(data.hata || "Hata oluştu");
      }
    } catch (e) {
      setIlClusterHata("Sunucuya bağlanılamadı");
    }
    setIlClusterYenileniyor(false);
  };

  const mainsGeriyeDoldur = async () => {
    setMainsHata(""); setMainsMesaj("");
    if (!mainsDosyalar || mainsDosyalar.length === 0) {
      setMainsHata("En az bir data.xlsx dosyası seçin");
      return;
    }
    setMainsYukleniyor(true);
    try {
      const form = new FormData();
      for (const dosya of mainsDosyalar) {
        form.append("data_dosyalari", dosya);
      }
      const res = await authFetch(`${API}/veri/mains-3kolon-geriye-doldur`, {
        method: "POST",
        body: form,
      });
      const data = await res.json();
      if (data.basarili) {
        const hataBilgi = (data.hatalar && data.hatalar.length) ? ` — Hatalar: ${data.hatalar.join(" | ")}` : "";
        setMainsMesaj(`Güncellenen: ${data.guncellenen}, Atlanan: ${data.atlanan}${hataBilgi}`);
        setMainsDosyalar([]);
      } else {
        setMainsHata(data.hata || "Hata oluştu");
      }
    } catch (e) {
      setMainsHata("Sunucuya bağlanılamadı: " + e.message);
    }
    setMainsYukleniyor(false);
  };

  const mainsYenile = async () => {
    setMainsYenileHata(""); setMainsYenileMesaj("");
    if (!mainsYenileDosyalar || mainsYenileDosyalar.length === 0) {
      setMainsYenileHata("En az bir data.xlsx dosyası seçin");
      return;
    }
    setMainsYenileYukleniyor(true);
    try {
      const form = new FormData();
      for (const dosya of mainsYenileDosyalar) {
        form.append("data_dosyalari", dosya);
      }
      const res = await authFetch(`${API}/veri/mains-yenile`, {
        method: "POST",
        body: form,
      });
      const data = await res.json();
      if (data.basarili) {
        const hataBilgi = (data.hatalar && data.hatalar.length) ? ` — Hatalar: ${data.hatalar.join(" | ")}` : "";
        setMainsYenileMesaj(`Güncellenen: ${data.guncellenen}, Atlanan: ${data.atlanan}${hataBilgi}`);
        setMainsYenileDosyalar([]);
        if (onVeriDegisti) onVeriDegisti();
      } else {
        setMainsYenileHata(data.hata || "Hata oluştu");
      }
    } catch (e) {
      setMainsYenileHata("Sunucuya bağlanılamadı: " + e.message);
    }
    setMainsYenileYukleniyor(false);
  };

  const tarihSil = async () => {
    setSilHata(""); setSilMesaj("");
    if (!silTarih) {
      setSilHata("Tarih seçin");
      return;
    }
    const silAralik = aralikMetni(silTarih, silBitis);
    if (!window.confirm(`${silAralik} tarihine ait TÜM kesinti kayıtları silinecek. Onaylıyor musunuz?`)) {
      return;
    }
    setSilYukleniyor(true);
    try {
      const res = await authFetch(`${API}/admin/tarih-sil?tarih=${silTarih}${silBitis ? `&bitis=${silBitis}` : ""}`, { method: "DELETE" });
      const data = await res.json();
      if (data.basarili) {
        setSilMesaj(`${silAralik}: ${data.silinen} kayıt silindi. Şimdi düzeltilmiş data.xlsx'i tekrar yükleyebilirsiniz.`);
        setSilTarih(""); setSilBitis("");
        // Veri & İndirme / İstatistik sayfaları ilk açılışta tek seferlik veri çekiyor;
        // silme burada yapıldığı için o sayfalar kendiliğinden yenilenmiyor (sayfa
        // yenilemeden eski sayılar görünmeye devam ediyordu) - App'e haber verilir.
        if (onVeriDegisti) onVeriDegisti();
      } else {
        setSilHata(data.hata || "Hata oluştu");
      }
    } catch (e) {
      setSilHata("Sunucuya bağlanılamadı: " + e.message);
    }
    setSilYukleniyor(false);
  };

  const clusterKayipTarihSil = async () => {
    setCkSilHata(""); setCkSilMesaj("");
    if (!ckSilTarih) {
      setCkSilHata("Tarih seçin");
      return;
    }
    const ckAralik = aralikMetni(ckSilTarih, ckSilBitis);
    if (!window.confirm(`${ckAralik} tarihine ait Cluster Kayıp Analizi (3G/4G) satırları silinecek. Onaylıyor musunuz?`)) {
      return;
    }
    setCkSilYukleniyor(true);
    try {
      const res = await authFetch(`${API}/admin/cluster-kayip-tarih-sil?tarih=${ckSilTarih}${ckSilBitis ? `&bitis=${ckSilBitis}` : ""}`, { method: "DELETE" });
      const data = await res.json();
      if (data.basarili) {
        setCkSilMesaj(`${ckAralik}: ${data.silinen} satır silindi. Şimdi düzeltilmiş Cluster Kayıp Analizi dosyasını tekrar yükleyebilirsiniz.`);
        setCkSilTarih(""); setCkSilBitis("");
      } else {
        setCkSilHata(data.hata || "Hata oluştu");
      }
    } catch (e) {
      setCkSilHata("Sunucuya bağlanılamadı: " + e.message);
    }
    setCkSilYukleniyor(false);
  };

  const clusterKayipKompleTemizle = async () => {
    setCkTemizleHata(""); setCkTemizleMesaj("");
    if (!window.confirm("Birikmiş Cluster Kayıp Analizi dosyası (TÜM tarihler, 3G+4G) komple silinecek. Bu işlem geri alınamaz. Onaylıyor musunuz?")) {
      return;
    }
    setCkTemizleYukleniyor(true);
    try {
      const res = await authFetch(`${API}/admin/cluster-kayip-komple-temizle`, { method: "DELETE" });
      const data = await res.json();
      if (data.basarili) {
        setCkTemizleMesaj(data.silindi ? "Dosya tamamen silindi. Geçmiş tarihleri sırayla tekrar yükleyebilirsiniz." : "Dosya zaten yoktu.");
      } else {
        setCkTemizleHata(data.hata || "Hata oluştu");
      }
    } catch (e) {
      setCkTemizleHata("Sunucuya bağlanılamadı: " + e.message);
    }
    setCkTemizleYukleniyor(false);
  };

  const kpiExcelYukle = async () => {
    setKpiHata(""); setKpiMesaj("");
    if (!kpiDosya) {
      setKpiHata("Excel dosyası seçin");
      return;
    }
    setKpiYukleniyor(true);
    try {
      const form = new FormData();
      form.append("kpi_dosya", kpiDosya);
      form.append("bolge", kpiBolge);
      const res = await authFetch(`${API}/kpi/excel-yukle`, {
        method: "POST",
        body: form,
      });
      const data = await res.json();
      if (data.basarili) {
        setKpiMesaj(`İşlenen gün: ${data.islenen_gun}. Referans — 2G3G: ${data.referans?.["2g3g"]?.referans ?? "-"} (YTD ${data.referans?.["2g3g"]?.ytd ?? "-"}), LTE: ${data.referans?.lte?.referans ?? "-"} (YTD ${data.referans?.lte?.ytd ?? "-"})`);
        setKpiDosya(null);
      } else {
        setKpiHata(data.hata || "Hata oluştu");
      }
    } catch (e) {
      setKpiHata("Sunucuya bağlanılamadı: " + e.message);
    }
    setKpiYukleniyor(false);
  };

  if (yukleniyor) return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: 200, color: "#94A3B8" }}>
      Yükleniyor...
    </div>
  );

  return (
    <div style={{ fontFamily: "Inter, system-ui, sans-serif" }}>

      {/* Sekmeler */}
      <div role="group" style={{ display: "inline-flex", gap: 2, padding: 3, background: "#E8ECF2", borderRadius: 9, marginBottom: 20, flexWrap: "wrap" }}>
        {[["liste", "Kullanıcılar"], ["ekle", "Kullanıcı ekle"], ["sifre", "Şifre sıfırla"], ["veri", "Veri yönetimi"], ["bakim", "Bakım"], ["gecmis", "İşlem geçmişi"]].map(([id, label]) => (
          <button key={id} onClick={() => setAktifSekme(id)}
            style={{ height: 34, padding: "0 16px", border: 0, borderRadius: 7,
              background: aktifSekme === id ? "#fff" : "transparent", cursor: "pointer", fontSize: 13, fontWeight: 600,
              boxShadow: aktifSekme === id ? "0 1px 2px rgba(15,23,42,.12)" : "none",
              color: aktifSekme === id ? "#0F172A" : "#556070" }}>
            {label}
          </button>
        ))}
      </div>

      {/* Kullanıcı Listesi */}
      {aktifSekme === "liste" && (
        <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "16px" }}>
          <div style={{ fontWeight: 600, fontSize: 14, color: "#0F172A", marginBottom: 12 }}>
            Kayıtlı Kullanıcılar ({kullanicilar.length})
          </div>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
            <thead>
              <tr>
                {["Kullanıcı Adı", "Ad Soyad", "Mail", "Rol", "Durum", "Kayıt Tarihi", "İşlem"].map(h => (
                  <th key={h} style={{ padding: "8px 12px", background: "#F1F5F9",
                    textAlign: "left", borderBottom: "1px solid #E2E8F0", fontSize: 12 }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {kullanicilar.map(k => (
                <tr key={k.id}>
                  <td style={{ padding: "10px 12px", borderBottom: "1px solid #F1F5F9", fontWeight: 600 }}>
                    {k.kullanici_adi}
                  </td>
                  <td style={{ padding: "10px 12px", borderBottom: "1px solid #F1F5F9" }}>{k.ad_soyad}</td>
                  <td style={{ padding: "10px 12px", borderBottom: "1px solid #F1F5F9", fontSize: 12, color: "#64748B" }}>{k.mail || "-"}</td>
                  <td style={{ padding: "10px 12px", borderBottom: "1px solid #F1F5F9" }}>
                    {k.kullanici_adi === benimKadi ? (
                      <span style={{ padding: "2px 8px", borderRadius: 99, fontSize: 11,
                        background: ROL_RENK[k.rol]?.bg, color: ROL_RENK[k.rol]?.text, fontWeight: 600 }}>
                        {ROL_ETIKET[k.rol] || k.rol} (siz)
                      </span>
                    ) : (
                      <select value={k.rol} onChange={e => rolDegistir(k.kullanici_adi, e.target.value)}
                        style={{ padding: "3px 6px", borderRadius: 6, fontSize: 11, fontWeight: 600, cursor: "pointer",
                          border: "1px solid #E2E8F0", background: ROL_RENK[k.rol]?.bg, color: ROL_RENK[k.rol]?.text }}>
                        <option value="goruntuleyen">Görüntüleyen</option>
                        <option value="yetkili">Yetkili</option>
                        <option value="admin">Admin (yedek admin, tam yetki)</option>
                      </select>
                    )}
                  </td>
                  <td style={{ padding: "10px 12px", borderBottom: "1px solid #F1F5F9" }}>
                    <span style={{ padding: "2px 8px", borderRadius: 99, fontSize: 11,
                      background: k.aktif ? "#EAF3DE" : "#FCEBEB",
                      color: k.aktif ? "#2E6B0E" : "#9B1C1C", fontWeight: 600 }}>
                      {k.aktif ? "Aktif" : "Pasif"}
                    </span>
                  </td>
                  <td style={{ padding: "10px 12px", borderBottom: "1px solid #F1F5F9", fontSize: 11, color: "#94A3B8" }}>
                    {k.tarih?.substring(0, 10)}
                  </td>
                  <td style={{ padding: "10px 12px", borderBottom: "1px solid #F1F5F9" }}>
                    {k.kullanici_adi !== benimKadi && <button onClick={() => durumDegistir(k.kullanici_adi, !k.aktif)}
                      style={{ padding: "4px 10px", borderRadius: 4, border: "1px solid #E2E8F0",
                        background: k.aktif ? "#FCEBEB" : "#EAF3DE",
                        color: k.aktif ? "#9B1C1C" : "#2E6B0E",
                        cursor: "pointer", fontSize: 11 }}>
                      {k.aktif ? "Pasif Yap" : "Aktif Yap"}
                    </button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Kullanıcı Ekle */}
      {aktifSekme === "ekle" && (
        <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "24px", maxWidth: 480 }}>
          <div style={{ fontWeight: 600, fontSize: 14, color: "#0F172A", marginBottom: 16 }}>Yeni Kullanıcı Ekle</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            <div>
              <div style={{ fontSize: 12, color: "#374151", marginBottom: 6 }}>Kullanıcı Adı</div>
              <input value={yeniKadi} onChange={e => setYeniKadi(e.target.value)}
                placeholder="ornek_kullanici"
                style={{ width: "100%", padding: "8px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13, boxSizing: "border-box" }} />
            </div>
            <div>
              <div style={{ fontSize: 12, color: "#374151", marginBottom: 6 }}>Ad Soyad (isteğe bağlı)</div>
              <input value={yeniAdSoyad} onChange={e => setYeniAdSoyad(e.target.value)}
                placeholder="Ad Soyad"
                style={{ width: "100%", padding: "8px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13, boxSizing: "border-box" }} />
            </div>
            <div>
              <div style={{ fontSize: 12, color: "#374151", marginBottom: 6 }}>Mail Adresi</div>
              <input type="email" value={yeniMail} onChange={e => setYeniMail(e.target.value)}
                placeholder="ornek@mail.com"
                style={{ width: "100%", padding: "8px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13, boxSizing: "border-box" }} />
            </div>
            <div>
              <div style={{ fontSize: 12, color: "#374151", marginBottom: 6 }}>Rol</div>
              <select value={yeniRol} onChange={e => setYeniRol(e.target.value)}
                style={{ width: "100%", padding: "8px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13 }}>
                <option value="goruntuleyen">Görüntüleyen</option>
                <option value="yetkili">Yetkili</option>
                <option value="admin">Admin</option>
              </select>
            </div>
            {ekleHata && <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>⚠️ {ekleHata}</div>}
            {ekleMesaj && <div style={{ background: "#EAF3DE", color: "#2E6B0E", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>✓ {ekleMesaj}</div>}
            <button onClick={kullaniciEkle}
              style={{ background: "#185FA5", color: "#fff", border: "none", borderRadius: 6,
                padding: "10px", fontSize: 13, fontWeight: 600, cursor: "pointer" }}>
              Kullanıcı Ekle ve Şifreyi Mail Gönder
            </button>
            <div style={{ fontSize: 11, color: "#64748B" }}>
              Şifre sistem tarafından 5-12 karakter rastgele oluşturulur ve kullanıcı adıyla birlikte bu adrese gönderilir.
            </div>
          </div>
        </div>
      )}

      {/* Şifre Sıfırla */}
      {aktifSekme === "sifre" && (
        <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "24px", maxWidth: 480 }}>
          <div style={{ fontWeight: 600, fontSize: 14, color: "#0F172A", marginBottom: 16 }}>Kullanıcı Şifresi Sıfırla</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            <div>
              <div style={{ fontSize: 12, color: "#374151", marginBottom: 6 }}>Kullanıcı Adı</div>
              <select value={sifirKadi} onChange={e => setSifirKadi(e.target.value)}
                style={{ width: "100%", padding: "8px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13 }}>
                <option value="">-- Kullanıcı Seç --</option>
                {kullanicilar.map(k => (
                  <option key={k.id} value={k.kullanici_adi}>{k.ad_soyad} ({k.kullanici_adi})</option>
                ))}
              </select>
            </div>
            <div style={{ fontSize: 11, color: "#64748B" }}>
              Yeni şifre 5-12 karakter rastgele oluşturulup kullanıcının kayıtlı mail adresine gönderilir.
            </div>
            {sifirHata && <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>⚠️ {sifirHata}</div>}
            {sifirMesaj && <div style={{ background: "#EAF3DE", color: "#2E6B0E", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>✓ {sifirMesaj}</div>}
            <button onClick={sifreSifirla}
              style={{ background: "#E24B4A", color: "#fff", border: "none", borderRadius: 6,
                padding: "10px", fontSize: 13, fontWeight: 600, cursor: "pointer" }}>
              Şifreyi Sıfırla ve Mail Gönder
            </button>
          </div>
        </div>
      )}

      {/* Sistem */}
      {aktifSekme === "veri" && (
        <div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(420px, 1fr))", gap: 18, marginBottom: 18, alignItems: "start" }}>
          <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "18px 20px", boxShadow: "0 1px 2px rgba(15,23,42,.04)", display: "flex", flexDirection: "column", minWidth: 0 }}>
            <div style={{ fontWeight: 600, fontSize: 14, color: "#0F172A", marginBottom: 6 }}>
              Tarihe Göre Kesinti Sil
            </div>
            <div style={{ fontSize: 12, color: "#64748B", marginBottom: 16 }}>
              Hatalı/eksik yüklenmiş bir günün kayıtlarını siler. Düzeltilmiş data.xlsx'i tekrar
              yüklemeden önce kullanılır — aynı tarih tekrar yüklendiğinde mevcut kayıtlar
              güncellenmez, sadece atlanır; bu yüzden önce o tarihe ait eski kayıtların
              silinmesi gerekir.
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {silHata && <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>⚠️ {silHata}</div>}
              {silMesaj && <div style={{ background: "#EAF3DE", color: "#2E6B0E", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>✓ {silMesaj}</div>}
              <TarihAraligi bas={silTarih} bit={silBitis} setBas={setSilTarih} setBit={setSilBitis} />
              <button onClick={tarihSil} disabled={silYukleniyor}
                style={{ background: "#E24B4A", color: "#fff", border: "none", borderRadius: 6,
                  padding: "10px", fontSize: 13, fontWeight: 600, cursor: "pointer",
                  opacity: silYukleniyor ? 0.6 : 1 }}>
                {silYukleniyor ? "Siliniyor..." : (silBitis && silBitis !== silTarih ? "Bu Tarih Aralığındaki Kayıtları Sil" : "Bu Tarihe Ait Kayıtları Sil")}
              </button>
            </div>
          </div>
          <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "18px 20px", boxShadow: "0 1px 2px rgba(15,23,42,.04)", display: "flex", flexDirection: "column", minWidth: 0 }}>
            <div style={{ fontWeight: 600, fontSize: 14, color: "#0F172A", marginBottom: 6 }}>
              Cluster Kayıp Analizi - Tarih Sil
            </div>
            <div style={{ fontSize: 12, color: "#64748B", marginBottom: 16 }}>
              Birikmiş Cluster Kayıp Analizi dosyasından (3G/4G) sadece bu tarihe ait satırları
              siler. Aynı tarih artık üzerine sessizce yazılmadığı için, o günü düzeltilmiş
              dosyayla tekrar yüklemeden önce burada silinmesi gerekir.
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {ckSilHata && <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>⚠️ {ckSilHata}</div>}
              {ckSilMesaj && <div style={{ background: "#EAF3DE", color: "#2E6B0E", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>✓ {ckSilMesaj}</div>}
              <TarihAraligi bas={ckSilTarih} bit={ckSilBitis} setBas={setCkSilTarih} setBit={setCkSilBitis} />
              <button onClick={clusterKayipTarihSil} disabled={ckSilYukleniyor}
                style={{ background: "#E24B4A", color: "#fff", border: "none", borderRadius: 6,
                  padding: "10px", fontSize: 13, fontWeight: 600, cursor: "pointer",
                  opacity: ckSilYukleniyor ? 0.6 : 1 }}>
                {ckSilYukleniyor ? "Siliniyor..." : (ckSilBitis && ckSilBitis !== ckSilTarih ? "Bu Tarih Aralığının Cluster Kayıp Verisini Sil" : "Bu Tarihin Cluster Kayıp Verisini Sil")}
              </button>
            </div>
          </div>
          <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "18px 20px", boxShadow: "0 1px 2px rgba(15,23,42,.04)", display: "flex", flexDirection: "column", minWidth: 0 }}>
            <div style={{ fontWeight: 600, fontSize: 14, color: "#0F172A", marginBottom: 6 }}>
              KPI Trafik Availability ({BOLGE}) Excel Yükle
            </div>
            <div style={{ fontSize: 12, color: "#64748B", marginBottom: 16 }}>
              "KPI-GENEL 2G3G/LTE TRAFFIC AVAILABILITY" + "2G/3G/LTE DATA VOLUME TB" kolonlarını
              içeren ham bölge excelini yükler (ör. ornek_veri/kpi_bolge.xlsx). Dosyada 2 yıl (ör.
              2024+2025+2026) aynı anda bulunduğundan tek yükleme ikisini de işler. Aynı tarih tekrar
              yüklenirse mevcut değerler korunur (NULL ile ezilmez), sadece gelen alanlar güncellenir.
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {kpiHata && <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>⚠️ {kpiHata}</div>}
              {kpiMesaj && <div style={{ background: "#EAF3DE", color: "#2E6B0E", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>✓ {kpiMesaj}</div>}
              <div>
                <div style={{ fontSize: 12, color: "#374151", marginBottom: 6 }}>Bölge</div>
                <select value={kpiBolge} onChange={e => setKpiBolge(e.target.value)}
                  style={{ width: "100%", padding: "8px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13 }}>
                  <option value={BOLGE}>{BOLGE}</option>
                </select>
              </div>
              <input type="file" accept=".xlsx"
                onChange={e => setKpiDosya(e.target.files?.[0] || null)} />
              {kpiDosya && (
                <div style={{ fontSize: 12, color: "#64748B" }}>{kpiDosya.name}</div>
              )}
              <button onClick={kpiExcelYukle} disabled={kpiYukleniyor}
                style={{ background: "#185FA5", color: "#fff", border: "none", borderRadius: 6,
                  padding: "10px", fontSize: 13, fontWeight: 600, cursor: "pointer",
                  opacity: kpiYukleniyor ? 0.6 : 1 }}>
                {kpiYukleniyor ? "Yükleniyor..." : "KPI Excel Yükle"}
              </button>
            </div>
          </div>
        </div>
        <div style={{ marginBottom: 18 }}>
          <div style={{ fontSize: 13, fontWeight: 700, color: "#991B1B", margin: "4px 0 8px" }}>Tehlikeli bölge · geri alınamaz</div>
          <div style={{ background: "#FFF8F8", border: "1.5px solid #F3B4B4", borderRadius: 12, padding: "18px 20px", display: "flex", flexDirection: "column", minWidth: 0 }}>
            <div style={{ fontWeight: 600, fontSize: 14, color: "#0F172A", marginBottom: 6 }}>
              Cluster Kayıp Analizi - Komple Temizle
            </div>
            <div style={{ fontSize: 12, color: "#64748B", marginBottom: 16 }}>
              Birikmiş Cluster Kayıp Analizi dosyasını (TÜM tarihler, 3G+4G) komple siler.
              Kirli/şüpheli birikimi sıfırlayıp baştan temiz yükleme yapmak için kullanılır.
              Geri alınamaz.
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {ckTemizleHata && <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>⚠️ {ckTemizleHata}</div>}
              {ckTemizleMesaj && <div style={{ background: "#EAF3DE", color: "#2E6B0E", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>✓ {ckTemizleMesaj}</div>}
              <button onClick={clusterKayipKompleTemizle} disabled={ckTemizleYukleniyor}
                style={{ background: "#E24B4A", color: "#fff", border: "none", borderRadius: 6,
                  padding: "10px", fontSize: 13, fontWeight: 600, cursor: "pointer",
                  opacity: ckTemizleYukleniyor ? 0.6 : 1 }}>
                {ckTemizleYukleniyor ? "Temizleniyor..." : "Cluster Kayıp Dosyasını Komple Temizle"}
              </button>
            </div>
          </div>
        </div>
        <IslemGecmisi log={islemLog} />
        </div>
      )}
      {aktifSekme === "bakim" && (
        <div>
        <div style={{ fontSize: 13, color: "#556070", marginBottom: 12 }}>Bu işlemler veriyi silmez, yeniden hesaplar.</div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(420px, 1fr))", gap: 18, marginBottom: 18, alignItems: "start" }}>
          <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "18px 20px", boxShadow: "0 1px 2px rgba(15,23,42,.04)", display: "flex", flexDirection: "column", minWidth: 0 }}>
            <div style={{ fontWeight: 600, fontSize: 14, color: "#0F172A", marginBottom: 6 }}>Hazır Dosyaları Yenile</div>
            <div style={{ fontSize: 12, color: "#64748B", marginBottom: 16 }}>
              Filtresiz "Tüm Kesintiler" indirmesinde kullanılan tüm yılların hazır Excel dosyalarını
              veritabanından yeniden üretir. Export/format mantığında bir düzeltme yapıldığında
              (ör. bir kolon hesaplaması) yeni veri yüklemesi beklemeden burada tek tıkla uygulanır.
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 12, marginBottom: 28 }}>
              {hazirHata && <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>⚠️ {hazirHata}</div>}
              {hazirMesaj && <div style={{ background: "#EAF3DE", color: "#2E6B0E", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>✓ {hazirMesaj}</div>}
              <button onClick={hazirDosyayiYenile} disabled={hazirYenileniyor}
                style={{ background: "#185FA5", color: "#fff", border: "none", borderRadius: 6,
                  padding: "10px", fontSize: 13, fontWeight: 600, cursor: "pointer",
                  opacity: hazirYenileniyor ? 0.6 : 1 }}>
                {hazirYenileniyor ? "Yenileniyor..." : "Hazır Dosyaları Yenile"}
              </button>
            </div>
            <div style={{ marginTop: "auto", paddingTop: 8 }}><SonCalisma log={islemLog} yollar={["/admin/hazir-yenile"]} /></div>
          </div>
          <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "18px 20px", boxShadow: "0 1px 2px rgba(15,23,42,.04)", display: "flex", flexDirection: "column", minWidth: 0 }}>
            <div style={{ fontWeight: 600, fontSize: 14, color: "#0F172A", marginBottom: 6 }}>İl / Cluster Yenile</div>
            <div style={{ fontSize: 12, color: "#64748B", marginBottom: 16 }}>
              DB'deki TÜM kayıtların İl/İlçe/Cluster/Cluster Dağılımı alanlarını referans.xlsx
              (SAHA BİLGİLERİ + CLUSTER DAĞILIM) baz alınarak yeniden hesaplar. Bir saha, data.xlsx
              yüklendiği anda referansta yanlış/eksik olduğu için cluster'ı kalıcı yanlış kalmışsa
              (ör. referansı sonradan düzelttiyseniz), yeni veri yüklemeye gerek kalmadan burada
              tek tıkla düzeltilir.
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 12, marginBottom: 28 }}>
              {ilClusterHata && <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>⚠️ {ilClusterHata}</div>}
              {ilClusterMesaj && <div style={{ background: "#EAF3DE", color: "#2E6B0E", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>✓ {ilClusterMesaj}</div>}
              <button onClick={ilClusterYenile} disabled={ilClusterYenileniyor}
                style={{ background: "#185FA5", color: "#fff", border: "none", borderRadius: 6,
                  padding: "10px", fontSize: 13, fontWeight: 600, cursor: "pointer",
                  opacity: ilClusterYenileniyor ? 0.6 : 1 }}>
                {ilClusterYenileniyor ? "Yenileniyor..." : "İl / Cluster Yenile"}
              </button>
            </div>
            <div style={{ marginTop: "auto", paddingTop: 8 }}><SonCalisma log={islemLog} yollar={["/admin/il-cluster-yenile"]} /></div>
          </div>
          <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "18px 20px", boxShadow: "0 1px 2px rgba(15,23,42,.04)", display: "flex", flexDirection: "column", minWidth: 0 }}>
            <div style={{ fontWeight: 600, fontSize: 14, color: "#0F172A", marginBottom: 6 }}>
              Mains Yenile (Arşivden - dosya seçmeden)
            </div>
            <div style={{ fontSize: 12, color: "#64748B", marginBottom: 16 }}>
              Daha önce yüklenen data.xlsx dosyaları tarih bazlı arşivlenir. Aşağıdan
              tarih işaretleyip dosya seçmeden mains alanlarını güncelleyebilirsiniz.
              Arşivde olmayan (bu özellikten önce yüklenmiş) tarihler listede görünmez —
              onlar için aşağıdaki dosya yükleme yöntemini bir kez kullanmanız yeterli,
              o yükleme de otomatik arşivlenir.
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 12, marginBottom: 28 }}>
              {arsivHata && <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>⚠️ {arsivHata}</div>}
              {arsivMesaj && <div style={{ background: "#EAF3DE", color: "#2E6B0E", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>✓ {arsivMesaj}</div>}
              {arsivTarihleri.length === 0 ? (
                <div style={{ fontSize: 12, color: "#94A3B8" }}>Arşivde tarih yok</div>
              ) : (
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                  {arsivTarihleri.map(t => (
                    <label key={t} style={{ display: "flex", alignItems: "center", gap: 4,
                      fontSize: 12, background: arsivSecili.includes(t) ? "#EFF6FF" : "#F8FAFC",
                      border: "1px solid #E2E8F0", borderRadius: 6, padding: "4px 8px", cursor: "pointer" }}>
                      <input type="checkbox" checked={arsivSecili.includes(t)}
                        onChange={() => arsivTarihToggle(t)} />
                      {t}
                    </label>
                  ))}
                </div>
              )}
              <button onClick={mainsYenileArsivden} disabled={arsivYukleniyor || arsivSecili.length === 0}
                style={{ background: "#185FA5", color: "#fff", border: "none", borderRadius: 6,
                  padding: "10px", fontSize: 13, fontWeight: 600, cursor: "pointer",
                  opacity: (arsivYukleniyor || arsivSecili.length === 0) ? 0.6 : 1 }}>
                {arsivYukleniyor ? "İşleniyor..." : `Seçili Tarihleri Güncelle (${arsivSecili.length})`}
              </button>
            </div>
            <div style={{ marginTop: "auto", paddingTop: 8 }}><SonCalisma log={islemLog} yollar={["/veri/mains-yenile-tarih"]} /></div>
          </div>
          <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "18px 20px", boxShadow: "0 1px 2px rgba(15,23,42,.04)", display: "flex", flexDirection: "column", minWidth: 0 }}>
            <div style={{ fontWeight: 600, fontSize: 14, color: "#0F172A", marginBottom: 6 }}>
              Mains Yenile (Dosya Yükleyerek)
            </div>
            <div style={{ fontSize: 12, color: "#64748B", marginBottom: 16 }}>
              Arşivde olmayan tarihler için data.xlsx dosyalarını seçip yükleyin. Tarihi
              silip yeniden yüklemenize GEREK KALMAZ — sadece Mains Başlangıç, Mains
              Başlangıç 2/Bitiş/İE No ve Toplam Mains Süresi/Sayısı alanları güncellenir;
              gelir/spof/il/ilçe/cluster/saha durumu gibi referans dosyasına bağlı alanlara
              dokunulmaz. Bu yükleme otomatik arşivlenir, bir sonraki seferde dosya
              seçmeden yukarıdan yapılabilir. Sonunda hazır dosyalar (AVB sheeti dahil) da
              otomatik yenilenir.
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 12, marginBottom: 28 }}>
              {mainsYenileHata && <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>⚠️ {mainsYenileHata}</div>}
              {mainsYenileMesaj && <div style={{ background: "#EAF3DE", color: "#2E6B0E", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>✓ {mainsYenileMesaj}</div>}
              <input type="file" accept=".xlsx" multiple
                onChange={e => setMainsYenileDosyalar(Array.from(e.target.files))} />
              {mainsYenileDosyalar.length > 0 && (
                <div style={{ fontSize: 12, color: "#64748B" }}>{mainsYenileDosyalar.length} dosya seçildi</div>
              )}
              <button onClick={async () => { await mainsYenile(); arsivTarihleriGetir(); }} disabled={mainsYenileYukleniyor}
                style={{ background: "#185FA5", color: "#fff", border: "none", borderRadius: 6,
                  padding: "10px", fontSize: 13, fontWeight: 600, cursor: "pointer",
                  opacity: mainsYenileYukleniyor ? 0.6 : 1 }}>
                {mainsYenileYukleniyor ? "İşleniyor..." : "Mains Yenile"}
              </button>
            </div>
            <div style={{ marginTop: "auto", paddingTop: 8 }}><SonCalisma log={islemLog} yollar={["/veri/mains-yenile"]} /></div>
          </div>
          <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "18px 20px", boxShadow: "0 1px 2px rgba(15,23,42,.04)", display: "flex", flexDirection: "column", minWidth: 0 }}>
            <div style={{ fontWeight: 600, fontSize: 14, color: "#0F172A", marginBottom: 6 }}>
              Mains Kolonlarını Geriye Dönük Doldur
            </div>
            <div style={{ fontSize: 12, color: "#64748B", marginBottom: 16 }}>
              Geçmiş (2026) günlük data.xlsx dosyalarını seçip yükle — sadece MAİNS BAŞLANGI,
              MAİNS BİTİŞ, MAİNS İE NO kolonlarını, o dosyalardaki tarihlerle eşleşen mevcut
              kayıtlar için günceller. Birden fazla dosya aynı anda seçilebilir. 2G-3G KESİNTİ
              SAATİ bu işlemle doldurulmaz.
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {mainsHata && <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>⚠️ {mainsHata}</div>}
              {mainsMesaj && <div style={{ background: "#EAF3DE", color: "#2E6B0E", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>✓ {mainsMesaj}</div>}
              <input type="file" accept=".xlsx" multiple
                onChange={e => setMainsDosyalar(Array.from(e.target.files))} />
              {mainsDosyalar.length > 0 && (
                <div style={{ fontSize: 12, color: "#64748B" }}>{mainsDosyalar.length} dosya seçildi</div>
              )}
              <button onClick={mainsGeriyeDoldur} disabled={mainsYukleniyor}
                style={{ background: "#185FA5", color: "#fff", border: "none", borderRadius: 6,
                  padding: "10px", fontSize: 13, fontWeight: 600, cursor: "pointer",
                  opacity: mainsYukleniyor ? 0.6 : 1 }}>
                {mainsYukleniyor ? "İşleniyor..." : "Seçilen Dosyaları İşle"}
              </button>
            </div>
            <div style={{ marginTop: "auto", paddingTop: 8 }}><SonCalisma log={islemLog} yollar={["/veri/mains-3kolon-geriye-doldur"]} /></div>
          </div>
        </div>
        <IslemGecmisi log={islemLog} />
        </div>
      )}
      {aktifSekme === "gecmis" && <IslemGecmisi log={islemLog} baslik="İşlem geçmişi" tam />}
    </div>
  );
}
