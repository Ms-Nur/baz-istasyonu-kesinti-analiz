import { useState, useEffect, useRef } from "react";
import AvbPuanKaybi from "./AvbPuanKaybi";
import KesintiBashboard from "./KesintiBashboard";
import KpiTrafikAvailability from "./KpiTrafikAvailability";
import AkuTakip from "./AkuTakip";
import SicaklikTakip from "./SicaklikTakip";
import AksiyonTakip from "./AksiyonTakip";
import AkademikAnaliz from "./AkademikAnaliz";
import Giris from "./Giris";
import SifreSifirla from "./SifreSifirla";
import AdminPanel from "./AdminPanel";
import Kabuk from "./Kabuk";
import Merkez from "./Merkez";
import { PALET, useTemaCss } from "./tema";
import { BOLGE, AVB_CLUSTER_RENK, AVB_PUAN_IYI, AVB_PUAN_ORTA } from "./config";
const API = "";
// Frontend ve API aynı Cloud Run servisinden sunulur (ara proxy yok) -> göreli adres.
const DIRECT_API = API;
const AY_ISIMLERI = ['Ocak','Şubat','Mart','Nisan','Mayıs','Haziran','Temmuz','Ağustos','Eylül','Ekim','Kasım','Aralık'];
const tarihEtiket = (t) => {
  const [gun, ay] = t.split('-').map(Number);
  return `${AY_ISIMLERI[ay - 1] || t}(${gun})`;
};
function App() {
  const [istatistik, setIstatistik] = useState(null);
  const [karsilastirma, setKarsilastirma] = useState(null);
  const [dataFiles, setDataFiles] = useState([]);
  const [clusterFiles, setClusterFiles] = useState([]);
  const [avbFiles, setAvbFiles] = useState([]);
  const [referansFile, setReferansFile] = useState(null);
  const [referansYukleniyor, setReferansYukleniyor] = useState(false);
  const [referansYuklemeDurum, setReferansYuklemeDurum] = useState(null);
  const [yuklemeDurum, setYuklemeDurum] = useState(null);
  const [yukleniyor, setYukleniyor] = useState(false);
  const [weekFiltresi, setWeekFiltresi] = useState("");
  const [indiriliyor, setIndiriliyor] = useState(false);
  const [yansimayanIndiriliyor, setYansimayanIndiriliyor] = useState(false);
  const [avbTrend, setAvbTrend] = useState(null);
  const [avbBolge, setAvbBolge] = useState(null);
  const [avbCeyrekVeri, setAvbCeyrekVeri] = useState(null);
  const [avbCeyrek, setAvbCeyrek] = useState("");
  const [avbYil, setAvbYil] = useState(""); // "" = en güncel yıl
  const [acikBolgeler, setAcikBolgeler] = useState([]);
  const [avbNetwork, setAvbNetwork] = useState("2G-3G");
  const [avbBolgePngIndiriliyor, setAvbBolgePngIndiriliyor] = useState(false);
  const avbBolgeRef = useRef(null);
  const avbBolgePngIndir = async () => {
    if (!avbBolgeRef.current) return;
    setAvbBolgePngIndiriliyor(true);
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
      const canvas = await window.html2canvas(avbBolgeRef.current, { backgroundColor: "#ffffff", scale: 2 });
      const url = canvas.toDataURL("image/png");
      const a = document.createElement("a");
      a.href = url; a.download = "Bolge_Karsilastirmasi.png";
      document.body.appendChild(a); a.click(); a.remove();
    } catch (e) {
      alert("PNG oluşturulamadı: " + e.message);
    } finally {
      setAvbBolgePngIndiriliyor(false);
    }
  };
  const [indirilecekYil, setIndirilecekYil] = useState(String(new Date().getFullYear()));
  const [aramaAcik, setAramaAcik] = useState(false);
  const [aramaSiteId, setAramaSiteId] = useState("");
  const [aramaWeekler, setAramaWeekler] = useState("");
  const [aramaVeriler, setAramaVeriler] = useState([]);
  const [aramaYukleniyor, setAramaYukleniyor] = useState(false);
  const [aramaYil, setAramaYil] = useState("");
  const [exportHazirlaniyor, setExportHazirlaniyor] = useState(false);
  const [duzenleId, setDuzenleId] = useState(null);
  const [duzenleVeri, setDuzenleVeri] = useState({});
  const [duzenleKaydediliyor, setDuzenleKaydediliyor] = useState(false);
  const duzenleFormRef = useRef(null);
  const [aktifEkran, setAktifEkran] = useState("merkez");
  // Arayüz teması ve animasyon tercihi (yalnız görünüm; tarayıcıda saklanır)
  const [tema, setTemaDurum] = useState(() => localStorage.getItem("tema") || "koyu");
  const setTema = (x) => { localStorage.setItem("tema", x); setTemaDurum(x); };
  const [animasyon, setAnimasyonDurum] = useState(() => localStorage.getItem("animasyon") !== "kapali");
  const setAnimasyon = (x) => { localStorage.setItem("animasyon", x ? "acik" : "kapali"); setAnimasyonDurum(x); };
  const [arananSaha, setArananSaha] = useState(null);
  // Saha kartındaki butonlardan bir modüle gidilirken o sahanın bilgisi modüle taşınır
  const [hedefSaha, setHedefSaha] = useState(null);
  // Yükleme bitince dosya seçim kutularını boşaltmak için (input'u yeniden oluşturur)
  const [veriInputKey, setVeriInputKey] = useState(0);
  const [avbInputKey, setAvbInputKey] = useState(0);
  const [referansInputKey, setReferansInputKey] = useState(0);
  const ekranDegistir = (id) => { setHedefSaha(null); setAktifEkran(id); };
  const sahayaGit = (ekran, d) => { setHedefSaha({ site_id: d.site_id, il: d.il, ilce: d.ilce, ekran, n: Date.now() }); setAktifEkran(ekran); };
  useTemaCss();
  const [sifreDegistirModal, setSifreDegistirModal] = useState(false);
  const [eskiSifre, setEskiSifre] = useState("");
  const [yeniSifre, setYeniSifre] = useState("");
  const [sifreMesaj, setSifreMesaj] = useState("");
  const [sifreHata, setSifreHata] = useState("");
  const [revizeYuklemeFile, setRevizeYuklemeFile] = useState(null);
  const [revizeYukleniyor, setRevizeYukleniyor] = useState(false);
  const [revizeYuklemeDurum, setRevizeYuklemeDurum] = useState(null);
  const [kesintiDetayAcik, setKesintiDetayAcik] = useState(false);
  const [sahaDetayAcik, setSahaDetayAcik] = useState(false);
  const [revizeYuklemeYil, setRevizeYuklemeYil] = useState("");
  const [secilenReasonlar, setSecilenReasonlar] = useState([]);
  const [reasonAylikMap, setReasonAylikMap] = useState({});
  const [reasonPngIndiriliyor, setReasonPngIndiriliyor] = useState(false);
  const reasonGridRef = useRef(null);
  const [avbBolgeTarih, setAvbBolgeTarih] = useState("");
  const [avbBolgeTarihler, setAvbBolgeTarihler] = useState([]);
  const [mevcutYillar, setMevcutYillar] = useState([]);
  const [karsilastirmaTum, setKarsilastirmaTum] = useState(null); // tüm yıllar (Veri & İndirme kartları)
  // DB'deki yıllar + içinde bulunulan yıl (yeni yıl revizesi yüklenince otomatik eklenir)
  const yilSecenekleri = [...new Set([...mevcutYillar.map(String), String(new Date().getFullYear())])]
    .sort((a, b) => b - a);
  // AVB Dashboard yıl filtresi: rapor tarihlerindeki (dd-mm-yyyy) yıllar
  const avbYillari = Array.isArray(avbTrend)
    ? [...new Set(avbTrend.map(r => String(r.rapor_tarihi).slice(-4)).filter(y => /^\d{4}$/.test(y)))].sort((a, b) => b - a)
    : [];
  const aktifAvbYil = avbYil || avbYillari[0] || String(new Date().getFullYear());
  // Veri & İndirme kartları: yüklenen revizelerin TÜM yılları (yeniden eskiye).
  // Ok işareti bir önceki yıla göre: ▲ kırmızı = arttı, ▼ yeşil = azaldı.
  const kartYillari = Object.keys(karsilastirmaTum || {}).filter(y => /^\d{4}$/.test(y)).sort((a, b) => b - a);
  const yilDetayKutusu = (alan, etiket) => (
    <div style={{ display: "flex", gap: 16, border: "1px dashed #185FA5", borderRadius: 8, padding: "12px 16px" }}>
      {kartYillari.map((y, i) => {
        const deger = karsilastirmaTum[y]?.[alan] || 0;
        const onceki = kartYillari[i + 1] ? (karsilastirmaTum[kartYillari[i + 1]]?.[alan] || 0) : null;
        return (
          <div key={y} style={{ textAlign: "center" }}>
            <div style={{ fontSize: 14, fontWeight: 600, color: "#64748B" }}>{y} {etiket}</div>
            <div style={{ fontSize: 18, fontWeight: 700 }}>
              {deger.toLocaleString("tr-TR")}{" "}
              {onceki !== null && (
                <span style={{ color: deger <= onceki ? "#2E6B0E" : "#9B1C1C" }}>{deger <= onceki ? "▼" : "▲"}</span>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
  const [secilenYillar, setSecilenYillar] = useState([]);
  const [yilListesiAcik, setYilListesiAcik] = useState(false);
  const AYLAR_SIRALI = ["Ocak","Şubat","Mart","Nisan","Mayıs","Haziran","Temmuz","Ağustos","Eylül","Ekim","Kasım","Aralık"];
  const YIL_RENK = ["#9BC2E6","#185FA5","#1D9E75","#E24B4A","#EF9F27","#7B3F00"];
  const [reasonHoverIdxMap, setReasonHoverIdxMap] = useState({});
  const [kullanici, setKullanici] = useState(() => {
    const k = localStorage.getItem("kullanici");
    return k ? JSON.parse(k) : null;
  });
  const authFetch = async (url, options = {}) => {
    const token = localStorage.getItem("token");
    const headers = { ...options.headers, "Authorization": `Bearer ${token}` };
    if (!(options.body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
    }
    return fetch(url, { ...options, headers });
  };

  const revizeYuklemeDurumBekle = async (isId, { aralikMs = 3000, maxDenemeSayisi = 800 } = {}) => {
    for (let i = 0; i < maxDenemeSayisi; i++) {
      await new Promise(r => setTimeout(r, aralikMs));
      const res = await authFetch(`${DIRECT_API}/revize-yukle-durum/${isId}`);
      const data = await res.json();
      if (data.basarili === false) return data;
      if (data.durum === "tamamlandi") return data.sonuc;
      if (data.durum === "hata") return { basarili: false, hata: data.hata };
    }
    return { basarili: false, hata: "Zaman aşımı: işlem durumu alınamadı" };
  };

  // kesinti/guncelle'nin arka planda tetiklediği hazır-excel export'unu pollar.
  // Böylece "dosya hazırlanıyor" göstergesi, export GERÇEKTEN bitince kapanır -
  // kullanıcı erken "İndir"e basıp eski dosyayı almış olmaz.
  const kesintiExportDurumBekle = async (isId, { aralikMs = 3000, maxDenemeSayisi = 150 } = {}) => {
    for (let i = 0; i < maxDenemeSayisi; i++) {
      await new Promise(r => setTimeout(r, aralikMs));
      try {
        const res = await authFetch(`${API}/kesinti/guncelle-durum/${isId}`);
        const data = await res.json();
        if (data.durum === "tamamlandi" || data.durum === "hata" || data.basarili === false) return data;
      } catch (e) { /* ağ hatası - bir sonraki denemede tekrar dene */ }
    }
    return { durum: "zaman_asimi" };
  };

  // Veriler girişten SONRA yüklenir (kullanici değişince tekrar çalışır); önceden
  // sayfa açılışında token yokken bir kez çalışıp boş kalıyordu.
  useEffect(() => {
    if (!kullanici) return;
    const istatistikGetir = async () => {
      try {
        const res = await authFetch(`${API}/istatistik`);
        const data = await res.json();
        setIstatistik(data);
      } catch (e) { console.error(e); }
    };

  const karsilastirmaGetir = async (yillar) => {
    try {
      const liste = (yillar && yillar.length) ? yillar : secilenYillar;
      const q = (liste && liste.length) ? `?yillar=${liste.join(',')}` : '';
      const res = await authFetch(`${API}/karsilastirma${q}`);
      const data = await res.json();
      setKarsilastirma(data);
    } catch (e) { console.error("Karşılaştırma alınamadı:", e); }
  };
  const avbGetir = async () => {
    try {
      const [trend, bolge, bolgeTarihler, ceyrek] = await Promise.all([
        authFetch(`${API}/avb/cluster-trend`).then(r => r.json()),
        authFetch(`${API}/avb/bolge-karsilastirma`).then(r => r.json()),
        authFetch(`${API}/avb/bolge-tarihleri`).then(r => r.json()),
        authFetch(`${API}/avb/cluster-ceyrek-ortalama`).then(r => r.json())
      ]);
      setAvbTrend(trend);
      setAvbBolge(bolge);
      setAvbBolgeTarihler(bolgeTarihler);
      setAvbCeyrekVeri(ceyrek);
    } catch (e) { console.error(e); }
  };
  istatistikGetir();
  karsilastirmaGetir();
  avbGetir();
  yillarGetir();
  // eslint-disable-next-line react-hooks/exhaustive-deps
 }, [kullanici]);
  const yillarGetir = async () => {
    try {
      const res = await authFetch(`${API}/karsilastirma/yillar`);
      const veri = await res.json();
      const yillar = Array.isArray(veri) ? veri : [];
      setMevcutYillar(yillar);
      if (Array.isArray(yillar) && yillar.length) {
        authFetch(`${API}/karsilastirma?yillar=${yillar.join(',')}`).then(r => r.json())
          .then(setKarsilastirmaTum).catch(() => {});
      }
      if (Array.isArray(yillar) && yillar.length) setIndirilecekYil(String(Math.max(...yillar)));
      const varsayilan = yillar.slice(-2);
      setSecilenYillar(varsayilan);
      karsilastirmaGetir(varsayilan);
    } catch (e) { console.error(e); }
  };
  const reasonAylikGetir = async (reason, yillar) => {
    try {
      const liste = (yillar && yillar.length) ? yillar : secilenYillar;
      const q = (liste && liste.length) ? `&yillar=${liste.join(',')}` : '';
      const res = await authFetch(`${API}/karsilastirma/reason-aylik?reason=${encodeURIComponent(reason)}${q}`);
      const data = await res.json();
      setReasonAylikMap(prev => ({ ...prev, [reason]: data }));
    } catch (e) { console.error(e); }
  };
  const reasonSecToggle = (reason) => {
    if (secilenReasonlar.includes(reason)) {
      setSecilenReasonlar(prev => prev.filter(r => r !== reason));
      setReasonAylikMap(prev => { const n = { ...prev }; delete n[reason]; return n; });
    } else {
      if (secilenReasonlar.length >= 4) { alert("En fazla 4 reason seçilebilir"); return; }
      setSecilenReasonlar(prev => [...prev, reason]);
      reasonAylikGetir(reason);
    }
  };
  const reasonPngIndir = async () => {
    const node = reasonGridRef.current;
    if (!node) return;
    setReasonPngIndiriliyor(true);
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
      const canvas = await window.html2canvas(node, { backgroundColor: "#ffffff", scale: 2 });
      const url = canvas.toDataURL("image/png");
      const a = document.createElement("a");
      a.href = url; a.download = "Reason_Karsilastirma.png";
      document.body.appendChild(a); a.click(); a.remove();
    } catch (e) {
      alert("PNG oluşturulamadı: " + e.message);
    } finally {
      setReasonPngIndiriliyor(false);
    }
  };
  const avbBolgeGetir = async (tarih) => {
    try {
      const url = tarih ? `${API}/avb/bolge-karsilastirma?tarih=${encodeURIComponent(tarih)}` : `${API}/avb/bolge-karsilastirma`;
      setAvbBolge(await authFetch(url).then(r => r.json()));
    } catch (e) { console.error(e); }
  };

  if (window.location.pathname === "/sifre-sifirla") {
    return <SifreSifirla />;
  }

  if (!kullanici) {
    return <Giris onGiris={(data) => setKullanici(data)} />;
  }

  const istatistikGetir = async () => {
    try {
      const res = await authFetch(`${API}/istatistik`);
      const data = await res.json();
      setIstatistik(data);
    } catch (e) { console.error("İstatistik alınamadı:", e); }
  };

  const karsilastirmaGetir = async (yillar) => {
    try {
      const liste = (yillar && yillar.length) ? yillar : secilenYillar;
      const q = (liste && liste.length) ? `?yillar=${liste.join(',')}` : '';
      const res = await authFetch(`${API}/karsilastirma${q}`);
      const data = await res.json();
      setKarsilastirma(data);
    } catch (e) { console.error("Karşılaştırma alınamadı:", e); }
  };

  const avbGetir = async () => {
    try {
      const [trend, bolge, ceyrek] = await Promise.all([
        authFetch(`${API}/avb/cluster-trend`).then(r => r.json()),
        authFetch(`${API}/avb/bolge-karsilastirma`).then(r => r.json()),
        authFetch(`${API}/avb/cluster-ceyrek-ortalama`).then(r => r.json())
      ]);
      setAvbTrend(trend);
      setAvbBolge(bolge);
      setAvbCeyrekVeri(ceyrek);
    } catch (e) { console.error("AVB alınamadı:", e); }
  };
  const revizeYukle = async () => {
    if (!revizeYuklemeFile) { alert("Lütfen revize excel dosyasını seçin"); return; }
    setRevizeYukleniyor(true); setRevizeYuklemeDurum(null);
    try {
      const form = new FormData();
      form.append("revize_dosya", revizeYuklemeFile);
      if (revizeYuklemeYil) form.append("yil", revizeYuklemeYil);
      const res = await authFetch(`${DIRECT_API}/revize-yukle`, { method: "POST", body: form });
      const baslatma = await res.json();
      if (!baslatma.basarili) {
        setRevizeYuklemeDurum(baslatma);
      } else {
        const sonuc = await revizeYuklemeDurumBekle(baslatma.is_id);
        setRevizeYuklemeDurum(sonuc);
        if (sonuc.basarili) { istatistikGetir(); yillarGetir(); }
      }
    } catch (e) {
      setRevizeYuklemeDurum({ basarili: false, hata: e.message });
    }
    setRevizeYukleniyor(false);
  };

  const veriYukle = async () => {
    // data.xlsx artık zorunlu değil - sadece Cluster Kayıp Analizi dosyası da tek
    // başına yüklenebilir (önceden yüklenmiş günlerin kayıp oranlarını retroaktif günceller).
    if (dataFiles.length === 0 && clusterFiles.length === 0) {
      alert("Lütfen en az bir data.xlsx veya Cluster Kayıp Analizi dosyası seçin");
      return;
    }
    setYukleniyor(true); setYuklemeDurum(null);
    try {
      const form = new FormData();
      dataFiles.forEach(f => form.append("data_dosyalar", f));
      clusterFiles.forEach(f => form.append("cluster_kayip_dosyalar", f));
      // Firebase Hosting (${API}) proxy'si ~60sn sonra bağlantıyı kesip kendi HTML
      // hata sayfasını dönüyordu ("Unexpected token '<'") - işlem (DB yazma + tüm
      // yılların hazır dosyalarını yeniden üretme) bundan uzun sürdüğünde. İşlemin
      // kendisi arka planda (Cloud Run'da) tamamlanıyordu, sadece cevap kullanıcıya
      // ulaşmıyordu - revizeYukle/revizeIndir ile aynı sebepten DIRECT_API kullanılır.
      const dosyalar = [...dataFiles, ...clusterFiles].map(f => f.name);
      const res = await authFetch(`${DIRECT_API}/veri-yukle`, { method: "POST", body: form });
      const data = await res.json();
      setYuklemeDurum({ ...data, dosyalar });
      if (data.basarili) { istatistikGetir(); karsilastirmaGetir(); }
    } catch (e) {
      setYuklemeDurum({ basarili: false, hata: e.message, dosyalar: [...dataFiles, ...clusterFiles].map(f => f.name) });
    }
    setDataFiles([]); setClusterFiles([]); setVeriInputKey(k => k + 1);
    setYukleniyor(false);
  };

  const avbYukle = async () => {
    if (avbFiles.length === 0) { alert("Lütfen AVB dosyası seçin"); return; }
    setYukleniyor(true); setYuklemeDurum(null);
    try {
      const form = new FormData();
      avbFiles.forEach(f => form.append("avb_dosyalar", f));
      // bkz. veriYukle - aynı Firebase 60sn timeout sebebiyle DIRECT_API.
      const dosyalar = avbFiles.map(f => f.name);
      const res = await authFetch(`${DIRECT_API}/avb-yukle`, { method: "POST", body: form });
      const data = await res.json();
      setYuklemeDurum({ ...data, dosyalar });
      if (data.basarili) avbGetir();
    } catch (e) {
      setYuklemeDurum({ basarili: false, hata: e.message, dosyalar: avbFiles.map(f => f.name) });
    }
    setAvbFiles([]); setAvbInputKey(k => k + 1);
    setYukleniyor(false);
  };

  const referansYukle = async () => {
    if (!referansFile) { alert("Lütfen referans excel dosyasını seçin"); return; }
    setReferansYukleniyor(true); setReferansYuklemeDurum(null);
    try {
      const form = new FormData();
      form.append("referans_dosya", referansFile);
      // bkz. veriYukle - aynı Firebase 60sn timeout sebebiyle DIRECT_API.
      const res = await authFetch(`${DIRECT_API}/referans-yukle`, { method: "POST", body: form });
      const data = await res.json();
      setReferansYuklemeDurum({ ...data, dosyalar: [referansFile.name] });
    } catch (e) {
      setReferansYuklemeDurum({ basarili: false, hata: e.message, dosyalar: [referansFile.name] });
    }
    setReferansFile(null); setReferansInputKey(k => k + 1);
    setReferansYukleniyor(false);
  };

  const referansIndir = async () => {
    try {
      const res = await authFetch(`${API}/referans-indir`);
      const data_ct = res.headers.get("content-type") || "";
      if (data_ct.includes("application/json")) {
        const data = await res.json();
        alert("İndirilemedi: " + (data.hata || "bilinmeyen hata"));
        return;
      }
      const blob = await res.blob();
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = "referans.xlsx";
      link.click();
    } catch (e) {
      alert("İndirme hatası: " + e.message);
    }
  };

  const revizeIndir = async () => {
    setIndiriliyor(true);
    try {
      const wp = weekFiltresi.split(/[;,]/).map(w => w.trim().toUpperCase()).filter(Boolean).join(",");
      const url = `${DIRECT_API}/revize-indir?yil=${indirilecekYil}${wp ? `&week_filtresi=${encodeURIComponent(wp)}` : ''}`;
      let res, ct, deneme = 0;
      const MAKS_DENEME = 4;
      while (true) {
        res = await authFetch(url);
        ct = res.headers.get("content-type") || "";
        if (ct.includes("spreadsheetml")) break;
        // Sunucu xlsx değil bir şey döndürdü. 429/503 (rate limit, Cloud Run
        // instance bekleme) GEÇİCİ olabilir - kullanıcıya hata göstermeden
        // birkaç saniye arayla birkaç kez arka planda tekrar dene.
        if ((res.status === 429 || res.status === 503) && deneme < MAKS_DENEME) {
          deneme++;
          await new Promise(r => setTimeout(r, 4000 * deneme));
          continue;
        }
        const raw = await res.text();
        let hata = raw || "bilinmeyen hata";
        try { hata = JSON.parse(raw).hata || hata; } catch (jsonErr) { /* JSON değil, ham metni kullan */ }
        alert("İndirilemedi: " + hata.slice(0, 300));
        return;
      }
      const blob = await res.blob();
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = "revize.xlsx";
      link.click();
    } catch (e) { alert("İndirme hatası: " + e.message); }
    setIndiriliyor(false);
  };

  const sifreDegistir = async () => {
    setSifreHata(""); setSifreMesaj("");
    if (!eskiSifre || !yeniSifre) { setSifreHata("Tüm alanlar zorunlu"); return; }
    try {
      const res = await authFetch(`${API}/auth/sifre-degistir`, {
        method: "POST",
        body: JSON.stringify({ eski_sifre: eskiSifre, yeni_sifre: yeniSifre }),
      });
      const data = await res.json();
      if (data.basarili) {
        setSifreMesaj("Şifre başarıyla değiştirildi");
        setEskiSifre(""); setYeniSifre("");
      } else {
        setSifreHata(data.detail || data.hata || "Hata oluştu");
      }
    } catch (e) {
      setSifreHata("Sunucuya bağlanılamadı");
    }
  };

  const saatKisalt = (deger) => {
    if (!deger) return "";
    const str = String(deger).trim();
    const parcalar = str.split(':');
    if (parcalar.length >= 2) return parcalar[0].padStart(2,'0') + ':' + parcalar[1].padStart(2,'0');
    return str;
  };

  const weekParametresi = () => aramaWeekler.split(/[;,]/).map(w => w.trim().toUpperCase()).filter(Boolean).join(",");

  const sayi2 = (deger) => {
  const n = Number(deger);
  if (deger === null || deger === undefined || deger === '' || isNaN(n)) return '';
  return n.toLocaleString('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
};

  const yuzde2 = (deger) => {
    const n = Number(deger);
    if (deger === null || deger === undefined || deger === '' || isNaN(n)) return '';
    return (n * 100).toLocaleString('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + '%';
  };

  const kesintiKaydet = async () => {
    setDuzenleKaydediliyor(true);
    try {
      const res = await authFetch(`${API}/kesinti/guncelle`, {
        method: "POST",
        body: JSON.stringify(duzenleVeri),
      });
      const data = await res.json();
      if (data.basarili) {
        setDuzenleId(null);
        setDuzenleVeri({});
        // Listeyi güncelle
        const params = new URLSearchParams();
        if (aramaSiteId) params.append('site_id', aramaSiteId);
        const wp = weekParametresi();
        if (wp) params.append('week', wp);
        if (aramaYil) params.append('yil', aramaYil);
        const res2 = await authFetch(`${API}/kesinti/ara?${params}`);
        const data2 = await res2.json();
        setAramaVeriler(Array.isArray(data2) ? data2 : []);
        // Hazır excel dosyası arka planda yeniden üretiliyor - bitene kadar
        // "İndir" ile eski dosya alınmasın diye durumu pollayıp kullanıcıya bildir.
        if (data.export_is_id) {
          setExportHazirlaniyor(true);
          kesintiExportDurumBekle(data.export_is_id).then(sonuc => {
            setExportHazirlaniyor(false);
            if (sonuc.durum === "hata") console.error("Hazır dosya güncellenemedi:", sonuc.hata);
          });
        }
      } else {
        alert("Kaydedilemedi: " + (data.hata || data.detail || "bilinmeyen hata"));
      }
    } catch(e) {
      console.error(e);
      alert("Kaydedilemedi: bağlantı hatası — " + e.message);
    }
    setDuzenleKaydediliyor(false);
  };

  const yansimayanSahalarIndir = async () => {
    setYansimayanIndiriliyor(true);
    try {
      const res = await authFetch(`${API}/yansimayan-sahalar-indir`);
      const blob = await res.blob();
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = "yansimayan_sahalar.xlsx";
      link.click();
    } catch (e) { alert("İndirme hatası: " + e.message); }
    setYansimayanIndiriliyor(false);
  };

  const kesintiSil = async (id) => {
    if (!window.confirm("Bu kesinti kaydını silmek istediğinize emin misiniz?")) return;
    try {
      const res = await authFetch(`${API}/kesinti/sil/${id}`, { method: "DELETE" });
      const data = await res.json();
      if (data.basarili) {
        setAramaVeriler(prev => prev.filter(k => k.id !== id));
        if (duzenleId === id) { setDuzenleId(null); setDuzenleVeri({}); }
        alert("Kayıt silindi.");
      } else {
        alert("Silinemedi: " + (data.hata || data.detail || "bilinmeyen hata"));
      }
    } catch(e) {
      console.error(e);
      alert("Silinemedi: bağlantı hatası — " + e.message);
    }
  };

  return (
    <Kabuk t={PALET[tema] || PALET.koyu} tema={tema} setTema={setTema} animasyon={animasyon} setAnimasyon={setAnimasyon}
      kullanici={kullanici} aktifEkran={aktifEkran} setAktifEkran={ekranDegistir} onSahayaGit={sahayaGit} authFetch={authFetch}
      arananSaha={arananSaha} setArananSaha={setArananSaha}
      onSifre={() => { setSifreDegistirModal(true); setSifreMesaj(""); setSifreHata(""); }}
      onCikis={() => { localStorage.removeItem("token"); localStorage.removeItem("kullanici"); setKullanici(null); }}>
    <div style={{ fontFamily: "Inter, system-ui, sans-serif" }}>
      {aktifEkran === "merkez" && (
        <Merkez t={PALET[tema] || PALET.koyu} authFetch={authFetch} onModul={ekranDegistir}
          onSaha={(id) => setArananSaha({ id, n: Date.now() })} />
      )}

      {/* VERİ & İNDİRME */}
      {aktifEkran === "veri" && (
        <div>
          {istatistik && karsilastirma && (
            <div style={{ marginBottom: 24 }}>
              <div style={{ display: "flex", gap: 16, marginBottom: 12 }}>
                <div onClick={() => setKesintiDetayAcik(!kesintiDetayAcik)}
                  style={{ flex: 1, background: "#fff", color: "#0F172A", border: "1px solid #E2E8F0", borderRadius: 12, padding: "14px 18px",
                    textAlign: "left", cursor: "pointer" }}>
                  <div style={{ fontSize: 11.5, fontWeight: 600, letterSpacing: "0.05em", color: "#556070" }}>TOPLAM KESİNTİ <span style={{ color: "#0369A1" }}>▾</span></div>
                  <div style={{ fontFamily: "'Space Grotesk', Inter, sans-serif", fontSize: 26, fontWeight: 600, marginTop: 4 }}>
                    {kartYillari.reduce((t, y) => t + (karsilastirmaTum?.[y]?.toplam_kesinti || 0), 0).toLocaleString("tr-TR")}
                  </div>
                </div>
                <div onClick={() => setSahaDetayAcik(!sahaDetayAcik)}
                  style={{ flex: 1, background: "#fff", color: "#0F172A", border: "1px solid #E2E8F0", borderRadius: 12, padding: "14px 18px",
                    textAlign: "left", cursor: "pointer" }}>
                  <div style={{ fontSize: 11.5, fontWeight: 600, letterSpacing: "0.05em", color: "#556070" }}>TEKİL SAHA <span style={{ color: "#0369A1" }}>▾</span></div>
                  <div style={{ fontFamily: "'Space Grotesk', Inter, sans-serif", fontSize: 26, fontWeight: 600, marginTop: 4 }}>{istatistik.tekil_saha?.toLocaleString("tr-TR")}</div>
                </div>
                <div style={{ flex: 1, background: "#fff", color: "#0F172A", border: "1px solid #E2E8F0", borderRadius: 12, padding: "14px 18px", textAlign: "left" }}>
                  <div style={{ fontSize: 11.5, fontWeight: 600, letterSpacing: "0.05em", color: "#556070" }}>BAŞLANGIÇ</div>
                  <div style={{ fontFamily: "'Space Grotesk', Inter, sans-serif", fontSize: 26, fontWeight: 600, marginTop: 4 }}>{istatistik.tarih_aralik?.baslangic?.substring(0,10)}</div>
                </div>
                <div style={{ flex: 1, background: "#fff", color: "#0F172A", border: "1px solid #E2E8F0", borderRadius: 12, padding: "14px 18px", textAlign: "left" }}>
                  <div style={{ fontSize: 11.5, fontWeight: 600, letterSpacing: "0.05em", color: "#556070" }}>BİTİŞ</div>
                  <div style={{ fontFamily: "'Space Grotesk', Inter, sans-serif", fontSize: 26, fontWeight: 600, marginTop: 4 }}>{istatistik.tarih_aralik?.bitis?.substring(0,10)}</div>
                </div>
              </div>

              <div style={{ display: "flex", gap: 16 }}>
                <div style={{ flex: 1, display: "flex", justifyContent: "center" }}>
                  {kesintiDetayAcik && kartYillari.length > 0 && yilDetayKutusu("toplam_kesinti", "Kesinti")}
                </div>
                <div style={{ flex: 1, display: "flex", justifyContent: "center" }}>
                  {sahaDetayAcik && kartYillari.length > 0 && yilDetayKutusu("tekil_saha", "Saha Sayısı")}
                </div>
                <div style={{ flex: 1 }} />
                <div style={{ flex: 1 }} />
              </div>
            </div>
          )}

          {/* Veri Yükleme */}
          {kullanici.rol === "admin" && (
            <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "20px", marginBottom: 24 }}>
              <div style={{ fontWeight: 600, fontSize: 15, marginBottom: 16, color: "#0F172A" }}>📤 Günlük Veri Yükleme</div>
              <div style={{ display: "flex", gap: 24, alignItems: "flex-end" }}>
                <div style={{ display: "flex", gap: 16, alignItems: "flex-end" }}>
                  <div>
                    <div style={{ fontSize: 12, color: "#64748B", marginBottom: 6 }}>data.xlsx (birden fazla seçilebilir)</div>
                    <input key={`data-${veriInputKey}`} type="file" accept=".xlsx" multiple onChange={e => setDataFiles(Array.from(e.target.files))} style={{ fontSize: 12 }} />
                  </div>
                  <div>
                    <div style={{ fontSize: 12, color: "#64748B", marginBottom: 6 }}>Cluster Kayıp Analizi (opsiyonel, birden fazla seçilebilir, tek başına da yüklenebilir)</div>
                    <input key={`cluster-${veriInputKey}`} type="file" accept=".xlsx" multiple onChange={e => setClusterFiles(Array.from(e.target.files))} style={{ fontSize: 12 }} />
                  </div>
                  <button onClick={veriYukle} disabled={yukleniyor}
                    style={{ background: "#185FA5", color: "#fff", border: "none", borderRadius: 6, padding: "10px 20px", fontSize: 13, cursor: "pointer", opacity: yukleniyor ? 0.7 : 1 }}>
                    {yukleniyor ? "Yükleniyor..." : "⬆ Yükle"}
                  </button>
                </div>
                <div style={{ width: 3, alignSelf: "stretch", background: "#E2E8F0" }} />
                <div>
                  <div style={{ fontSize: 12, color: "#64748B", marginBottom: 6 }}>AVB Raporu (opsiyonel)</div>
                  <input key={`avb-${avbInputKey}`} type="file" accept=".xlsx" multiple onChange={e => setAvbFiles(Array.from(e.target.files))} style={{ fontSize: 12 }} />
                  <button onClick={avbYukle} disabled={yukleniyor || avbFiles.length === 0}
                    style={{ marginTop: 6, background: "#1D9E75", color: "#fff", border: "none",
                    borderRadius: 6, padding: "6px 14px", fontSize: 12, cursor: "pointer",
                    opacity: (yukleniyor || avbFiles.length === 0) ? 0.5 : 1 }}>
                    AVB Yükle
                  </button>
                </div>
                <div style={{ width: 3, alignSelf: "stretch", background: "#E2E8F0" }} />
                <div>
                  <div style={{ fontSize: 12, color: "#64748B", marginBottom: 6 }}>Referans Excel (tüm sheetler)</div>
                  <input key={`referans-${referansInputKey}`} type="file" accept=".xlsx" onChange={e => setReferansFile(e.target.files[0])} style={{ fontSize: 12 }} />
                  <button onClick={referansYukle} disabled={referansYukleniyor || !referansFile}
                    style={{ marginTop: 6, background: "#EF9F27", color: "#fff", border: "none",
                    borderRadius: 6, padding: "6px 14px", fontSize: 12, cursor: "pointer",
                    opacity: (referansYukleniyor || !referansFile) ? 0.5 : 1 }}>
                    {referansYukleniyor ? "Yükleniyor..." : "Referans Yükle"}
                  </button>
                  <button onClick={referansIndir}
                    style={{ marginTop: 6, marginLeft: 6, background: "#fff", color: "#374151",
                    border: "1px solid #E2E8F0", borderRadius: 6, padding: "6px 14px", fontSize: 12, cursor: "pointer" }}>
                    ⬇ Referans İndir
                  </button>
                </div>
              </div>
              {yuklemeDurum && (
                <div style={{ marginTop: 12, padding: "10px 14px", borderRadius: 6, fontSize: 13,
                  background: yuklemeDurum.basarili ? "#EAF3DE" : "#FCEBEB",
                  color: yuklemeDurum.basarili ? "#2E6B0E" : "#9B1C1C" }}>
                  {yuklemeDurum.basarili
                    ? yuklemeDurum.avb
                      ? `✓ AVB Yüklendi — Ham Eklenen: ${yuklemeDurum.avb.ham_eklenen} · Atlanan: ${yuklemeDurum.avb.ham_atlanan} · Bölge: ${yuklemeDurum.avb.bolge_eklenen} · Cluster: ${yuklemeDurum.avb.cluster_eklenen}`
                      : `✓ Başarılı — İşlenen: ${yuklemeDurum.islenen_saha} · Eklenen: ${yuklemeDurum.eklenen} · Atlanan: ${yuklemeDurum.atlanan}`
                    : `✗ Hata: ${yuklemeDurum.hata}`}
                  {yuklemeDurum.dosyalar?.length > 0 && ` (${yuklemeDurum.dosyalar.join(", ")})`}
                </div>
              )}
              {referansYuklemeDurum && (
                <div style={{ marginTop: 8, padding: "10px 14px", borderRadius: 6, fontSize: 13,
                  background: referansYuklemeDurum.basarili ? "#EAF3DE" : "#FCEBEB",
                  color: referansYuklemeDurum.basarili ? "#2E6B0E" : "#9B1C1C" }}>
                  {referansYuklemeDurum.basarili ? "✓ Referans excel güncellendi" : `✗ Hata: ${referansYuklemeDurum.hata}`}
                  {referansYuklemeDurum.dosyalar?.length > 0 && ` (${referansYuklemeDurum.dosyalar.join(", ")})`}
                </div>
              )}
            </div>
          )}
          {/* Revize İndir */}
          <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "20px", display: "flex", gap: 24 }}>
            <div style={{ flex: 1 }}>
              <div style={{ fontWeight: 600, fontSize: 15, marginBottom: 16, color: "#0F172A" }}>⬇ Revize İndir</div>
              <div style={{ display: "flex", gap: 12, alignItems: "flex-end" }}>
                <div>
                  <div style={{ fontSize: 12, color: "#64748B", marginBottom: 6 }}>Week filtresi (opsiyonel, örn: W21,W22)</div>
                  <input type="text" value={weekFiltresi} onChange={e => setWeekFiltresi(e.target.value)}
                    placeholder="W21,W22" style={{ padding: "8px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13, width: 180 }} />
                </div>
                <div>
                  <div style={{ fontSize: 12, color: "#64748B", marginBottom: 6 }}>Yıl</div>
                  <select value={indirilecekYil} onChange={e => setIndirilecekYil(e.target.value)}
                    style={{ padding: "8px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13 }}>
                    {yilSecenekleri.map(y => <option key={y} value={y}>{y}</option>)}
                  </select>
                </div>
                <button onClick={revizeIndir} disabled={indiriliyor}
                  style={{ background: "#1D9E75", color: "#fff", border: "none", borderRadius: 6, padding: "10px 20px", fontSize: 13, cursor: "pointer", opacity: indiriliyor ? 0.7 : 1 }}>
                  {indiriliyor ? "Hazırlanıyor..." : "⬇ İndir"}
                </button>
              </div>
            </div>
            {/* Revize Yükle: sadece admin (görüntüleyen/yetkili görmez) */}
            {kullanici?.rol === "admin" && (<>
            <div style={{ width: 3, background: "#E2E8F0" }} />
          <div style={{ flex: 1 }}>
            <div style={{ fontWeight: 600, fontSize: 15, marginBottom: 16, color: "#0F172A" }}>⬆ Revize Yükle</div>
            <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <select value={revizeYuklemeYil} onChange={e => setRevizeYuklemeYil(e.target.value)}
                style={{ padding: "8px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13 }}>
                <option value="">Otomatik (dosyadaki Tarih)</option>
                {[...yilSecenekleri].sort((a, b) => b - a).map(y => <option key={y} value={y}>{y}</option>)}
              </select>
              <input type="file" accept=".xlsx" onChange={e => setRevizeYuklemeFile(e.target.files[0])} />
              <button onClick={revizeYukle} disabled={revizeYukleniyor}
                style={{ padding: "10px 20px", background: "#1D9E75", color: "#fff", border: "none", fontSize: 13, cursor: "pointer" }}>
                {revizeYukleniyor ? "Yükleniyor..." : "Revize Yükle"}
              </button>
            </div>
            {revizeYuklemeDurum && (
              <div style={{ marginTop: 8, fontSize: 12, color: revizeYuklemeDurum.basarili ? "#16A34A" : "#DC2626" }}>
                {revizeYuklemeDurum.basarili
                  ? `${revizeYuklemeDurum.yil ? revizeYuklemeDurum.yil + " — " : ""}Eklenen: ${revizeYuklemeDurum.eklenen}, Güncellenen: ${revizeYuklemeDurum.guncellenen}${revizeYuklemeDurum.birlestirilen ? `, Aynı saha-gün (en uzun kesinti kaldı): ${revizeYuklemeDurum.birlestirilen}` : ""}${revizeYuklemeDurum.silinen ? `, Revizede olmadığı için silinen: ${revizeYuklemeDurum.silinen}` : ""}`
                  : `Hata: ${revizeYuklemeDurum.hata}`}
              </div>
            )}
          </div>
            </>)}
        </div>

          {/* Yansımayan Sahalar İndir */}
          <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12,
            padding: "14px 20px", marginTop: 24, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div style={{ fontWeight: 600, fontSize: 15, color: "#0F172A" }}>📋 Sw Kaynaklı Tarafımıza Yansımayan Sahalar</div>
            <button onClick={yansimayanSahalarIndir} disabled={yansimayanIndiriliyor}
              style={{ padding: "6px 14px", background: "#1D9E75", color: "#fff", border: "none",
                borderRadius: 6, cursor: "pointer", fontSize: 12, opacity: yansimayanIndiriliyor ? 0.7 : 1 }}>
              {yansimayanIndiriliyor ? "Hazırlanıyor..." : "⬇ Excel İndir"}
            </button>
          </div>

          {/* Veri Düzenleme */}
          <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "20px", marginTop: 24 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
              <div style={{ fontWeight: 600, fontSize: 15, color: "#0F172A" }}>✏️ Kesinti Kaydı Düzenleme</div>
              <button onClick={() => setAramaAcik(!aramaAcik)}
                style={{ padding: "6px 14px", background: "#185FA5", color: "#fff", border: "none",
                  borderRadius: 6, cursor: "pointer", fontSize: 12 }}>
                {aramaAcik ? "Kapat" : "Ara"}
              </button>
            </div>
            {aramaAcik && (
              <div>
                <div style={{ display: "flex", gap: 10, marginBottom: 16, flexWrap: "wrap", alignItems: "flex-start" }}>
                  <div>
                    <div style={{ fontSize: 12, color: "#64748B", marginBottom: 4 }}>Site ID</div>
                    <input value={aramaSiteId} onChange={e => setAramaSiteId(e.target.value.toUpperCase())}
                      placeholder="XXXXX veya XXXXX;YYYYY"
                      style={{ padding: "7px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13, width: 160 }} />
                  </div>
                  <div>
                    <div style={{ fontSize: 12, color: "#64748B", marginBottom: 4 }}>Week (örn: W22;W23)</div>
                    <input type="text" value={aramaWeekler} onChange={e => setAramaWeekler(e.target.value)}
                      placeholder="W22;W23"
                      style={{ padding: "7px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13, width: 160 }} />
                  </div>
                  <div>
                    <div style={{ fontSize: 12, color: "#64748B", marginBottom: 4 }}>Yıl</div>
                    <select value={aramaYil} onChange={e => setAramaYil(e.target.value)}
                      style={{ padding: "7px 12px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 13 }}>
                      <option value="">Tümü</option>
                      {yilSecenekleri.map(y => <option key={y} value={y}>{y}</option>)}
                    </select>
                  </div>
                  <button onClick={async () => {
                    setAramaYukleniyor(true);
                    try {
                      const params = new URLSearchParams();
                      if (aramaSiteId) params.append('site_id', aramaSiteId);
                      const wp = weekParametresi();
                      if (wp) params.append('week', wp);
                      if (aramaYil) params.append('yil', aramaYil);
                      const res = await authFetch(`${API}/kesinti/ara?${params}`);
                      const data = await res.json();
                      console.log('Arama sonucu:', data);
                      setAramaVeriler(Array.isArray(data) ? data : []);
                    } catch(e) { console.error(e); }
                    setAramaYukleniyor(false);
                  }} style={{ padding: "7px 16px", background: "#185FA5", color: "#fff", border: "none",
                    borderRadius: 6, cursor: "pointer", fontSize: 13, marginTop: 20 }}>
                    {aramaYukleniyor ? "Aranıyor..." : "Ara"}
                  </button>
                  <button onClick={() => {
                    if (!aramaVeriler.length) { alert("Listelenecek veri yok, önce arama yapın"); return; }
                    const basliklar = ["Week","Tarih","Cluster Dağ.","İlçe","Hft.Kes.","Mains Süre","Mains Sayı","Site ID",
                      "Problem Türü","Reason","Mains Başl.","Kesinti Başl.","Kesinti Bitiş","Kesinti Süre",
                      "Kesinti Süre (Saat)","Backup","Müdahale","GELİR","AĞIRLIK","AĞIRLIK 2W%","SPOF",
                      "Açıklama/Aksiyon","Aksiyon","3G Data","4G Data","Teknoloji","Akü Bilgisi","Saha Durumu"];
                    const csvHucre = (v) => {
                      if (v === null || v === undefined) return '';
                      let s = String(v);
                      if (/[;"\n]/.test(s)) s = '"' + s.replace(/"/g, '""') + '"';
                      return s;
                    };
                    const satirlar = aramaVeriler.map(k => [
                      k.week, k.tarih?.substring(0,10), k.cluster_dagilimi, k.ilce, k.haftalik_kesinti_sayisi,
                      saatKisalt(k.toplam_mains_sure_saat), k.toplam_mains_sayi, k.site_id, k.problem_turu,
                      k.reason_yeni_format, saatKisalt(k.mains_baslangic), saatKisalt(k.kesinti_baslangic),
                      saatKisalt(k.kesinti_bitis), saatKisalt(k.kesinti_sure), sayi2(k.kesinti_sure_saat),
                      saatKisalt(k.backup), saatKisalt(k.mudahale_suresi), k.gelir, sayi2(k.agirlik),
                      yuzde2(k.agirlik_2w_yuzde), k.spof, k.aciklama, k.aksiyon, k.data3g, k.data4g,
                      k.teknoloji, k.aku_bilgisi, k.saha_durumu
                    ].map(csvHucre).join(';'));
                    const csv = [basliklar.join(';'), ...satirlar].join('\r\n');
                    const blob = new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8;" });
                    const link = document.createElement("a");
                    link.href = URL.createObjectURL(blob);
                    link.download = "kesinti_duzenle.csv";
                    link.click();
                  }} style={{ padding: "7px 16px", background: "#1D9E75", color: "#fff", border: "none",
                    borderRadius: 6, cursor: "pointer", fontSize: 13, marginTop: 20 }}>
                    ⬇ İndir
                  </button>
                </div>

                {/* Sonuçlar */}
                {aramaVeriler.length > 0 && (
                  <div style={{ overflowX: "auto" }}>
                    <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
                      <thead>
                        <tr>
                          {["Week", "Tarih", "Cluster Dağ.", "İlçe", "Hft.Kes.", "Mains Süre", "Mains Sayı", "Site ID",
                            "Problem Türü", "Reason", "Mains Başl.", "Kesinti Başl.", "Kesinti Bitiş", "Kesinti Süre",
                            "Kesinti Süre (Saat)", "Backup", "Müdahale", "GELİR", "AĞIRLIK", "AĞIRLIK 2W%", "SPOF",
                            "Açıklama/Aksiyon", "Aksiyon", "3G Data", "4G Data", "Teknoloji", "Akü Bilgisi", "Saha Durumu", "İşlem"].map(h => (
                            <th key={h} style={{ padding: "6px 8px", background: "#F1F5F9", textAlign: "left",
                              borderBottom: "1px solid #E2E8F0", whiteSpace: "nowrap" }}>{h}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {aramaVeriler.map(k => (
                          <tr key={k.id}>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.week}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.tarih?.substring(0,10)}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.cluster_dagilimi}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.ilce}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.haftalik_kesinti_sayisi}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{saatKisalt(k.toplam_mains_sure_saat)}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.toplam_mains_sayi}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.site_id}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.problem_turu}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.reason_yeni_format}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{saatKisalt(k.mains_baslangic)}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{saatKisalt(k.kesinti_baslangic)}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{saatKisalt(k.kesinti_bitis)}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{saatKisalt(k.kesinti_sure)}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{sayi2(k.kesinti_sure_saat)}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{saatKisalt(k.backup)}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{saatKisalt(k.mudahale_suresi)}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.gelir}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{sayi2(k.agirlik)}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{yuzde2(k.agirlik_2w_yuzde)}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.spof}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.aciklama}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.aksiyon}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.data3g}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.data4g}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.teknoloji}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.aku_bilgisi}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>{k.saha_durumu}</td>
                            <td style={{ padding: "6px 8px", borderBottom: "1px solid #F1F5F9" }}>
                              {kullanici?.rol === "admin" ? (<>
                              <button onClick={() => { setDuzenleId(k.id); setDuzenleVeri({...k});
                                setTimeout(() => duzenleFormRef.current?.scrollIntoView({ behavior: 'smooth' }), 100);
                              }} style={{ padding: "3px 8px", background: "#185FA5", color: "#fff", border: "none",
                                borderRadius: 4, cursor: "pointer", fontSize: 11, marginRight: 4 }}>Düzenle</button>
                              <button onClick={() => kesintiSil(k.id)}
                                style={{ padding: "3px 8px", background: "#E24B4A", color: "#fff", border: "none",
                                  borderRadius: 4, cursor: "pointer", fontSize: 11 }}>Sil</button>
                              </>) : <span style={{ color: "#94A3B8", fontSize: 11 }}>-</span>}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {/* Düzenleme Formu */}
                {duzenleId && (
                  <div ref={duzenleFormRef} style={{ marginTop: 16, background: "#EBF3FF", border: "1px solid #185FA5",
                    borderRadius: 8, padding: "16px" }}>
                    <div style={{ fontWeight: 500, fontSize: 13, marginBottom: 12, color: "#185FA5" }}>
                      {duzenleVeri.site_id} — {duzenleVeri.tarih?.substring(0,10)} düzenleniyor
                    </div>
                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 12 }}>
                      {[
                        { key: "week", label: "Week" },
                        { key: "tarih", label: "Tarih" },
                        { key: "cluster_dagilimi", label: "Cluster Dağılımı" },
                        { key: "ilce", label: "İlçe" },
                        { key: "haftalik_kesinti_sayisi", label: "Haftalık Kesinti Sayısı" },
                        { key: "toplam_mains_sure_saat", label: "Mains Süre" },
                        { key: "toplam_mains_sayi", label: "Mains Sayısı" },
                        { key: "site_id", label: "Site Adı" },
                        { key: "problem_turu", label: "Problem Türü" },
                        { key: "kok_sebep", label: "Bölge Kök Sebep" },
                        { key: "reason_yeni_format", label: "Reason" },
                        { key: "mains_baslangic", label: "Mains Başlangıç" },
                        { key: "kesinti_baslangic", label: "Kesinti Başlangıç" },
                        { key: "kesinti_bitis", label: "Kesinti Bitiş" },
                        { key: "kesinti_sure", label: "Kesinti Süre" },
                        { key: "backup", label: "Backup" },
                        { key: "mudahale_suresi", label: "Müdahale Süresi" },
                        { key: "gelir", label: "Gelir" },
                        { key: "agirlik_2w_yuzde", label: "Ağırlık 2W%" },
                        { key: "spof", label: "SPOF" },
                        { key: "aciklama", label: "Açıklama/Aksiyon" },
                        { key: "aksiyon", label: "Aksiyon" },
                        { key: "data3g", label: "3G Data" },
                        { key: "data4g", label: "4G Data" },
                        { key: "teknoloji", label: "Teknoloji" },
                        { key: "aku_bilgisi", label: "Akü Bilgisi" },
                        { key: "saha_durumu", label: "Saha Durumu" },
                      ].map(alan => (
                        <div key={alan.key}>
                          <div style={{ fontSize: 11, color: "#374151", marginBottom: 4 }}>{alan.label}</div>
                          <input value={duzenleVeri[alan.key] || ""}
                            onChange={e => setDuzenleVeri({...duzenleVeri, [alan.key]: e.target.value})}
                            style={{ width: "100%", padding: "6px 10px", border: "1px solid #E2E8F0",
                              borderRadius: 5, fontSize: 12, boxSizing: "border-box" }} />
                        </div>
                      ))}
                      <div style={{ gridColumn: "1 / -1" }}>
                        <div style={{ fontSize: 11, color: "#374151", marginBottom: 4 }}>Açıklama / Aksiyon</div>
                        <textarea value={duzenleVeri.aciklama || ""}
                          onChange={e => setDuzenleVeri({...duzenleVeri, aciklama: e.target.value})}
                          style={{ width: "100%", padding: "6px 10px", border: "1px solid #E2E8F0",
                            borderRadius: 5, fontSize: 12, boxSizing: "border-box", minHeight: 60 }} />
                      </div>
                      <div style={{ gridColumn: "1 / -1" }}>
                        <div style={{ fontSize: 11, color: "#374151", marginBottom: 4 }}>Aksiyon</div>
                        <textarea value={duzenleVeri.aksiyon || ""}
                          onChange={e => setDuzenleVeri({...duzenleVeri, aksiyon: e.target.value})}
                          style={{ width: "100%", padding: "6px 10px", border: "1px solid #E2E8F0",
                            borderRadius: 5, fontSize: 12, boxSizing: "border-box", minHeight: 60 }} />
                      </div>
                    </div>
                    <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
                      <button onClick={kesintiKaydet} disabled={duzenleKaydediliyor}
                        style={{ padding: "8px 20px", background: "#1D9E75", color: "#fff", border: "none",
                        borderRadius: 6, cursor: "pointer", fontSize: 13, fontWeight: 600, opacity: duzenleKaydediliyor ? 0.7 : 1 }}>
                        {duzenleKaydediliyor ? "Kaydediliyor..." : "Kaydet"}
                      </button>
                      <button onClick={() => { setDuzenleId(null); setDuzenleVeri({}); }}
                        style={{ padding: "8px 20px", background: "#F1F5F9", color: "#374151", border: "none",
                          borderRadius: 6, cursor: "pointer", fontSize: 13 }}>
                        İptal
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* İSTATİSTİK & AVB */}
      {aktifEkran === "istatistik" && (
        <div>
          {/* Reason Dağılımı */}
          {istatistik?.reason_dagilimi && (
            <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "16px 20px", marginBottom: 24 }}>
              <div style={{ fontWeight: 600, fontSize: 15, marginBottom: 12, color: "#0F172A" }}>Reason Dağılımı</div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                {Object.entries(istatistik.reason_dagilimi).map(([reason, adet]) => (
                  <div key={reason} onClick={() => reasonSecToggle(reason)}
                    style={{ background: secilenReasonlar.includes(reason) ? "#185FA5" : "#fff",
                      color: secilenReasonlar.includes(reason) ? "#fff" : "#000",
                      border: "1px solid #E2E8F0", borderRadius: 6, padding: "6px 12px", fontSize: 12, cursor: "pointer" }}>
                    <span style={{ fontWeight: 500 }}>{reason}</span>
                    <span style={{ color: secilenReasonlar.includes(reason) ? "#DCEBFF" : "#64748B", marginLeft: 6 }}>{adet.toLocaleString("tr-TR")}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Yıl Karşılaştırma */}
          {karsilastirma && (
            <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "20px", marginBottom: 24 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16, flexWrap: "wrap", gap: 8 }}>
                <div style={{ fontWeight: 600, fontSize: 15, color: "#0F172A" }}>📊 Yıllık Karşılaştırma</div>
                <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
                  <div style={{ position: "relative" }}>
                    <button onClick={() => setYilListesiAcik(!yilListesiAcik)}
                      style={{ padding: "6px 14px", background: "#fff", border: "1px solid #E2E8F0", borderRadius: 6,
                        cursor: "pointer", fontSize: 12, display: "flex", alignItems: "center", gap: 6 }}>
                      Yıllar: {secilenYillar.join(', ') || '—'} {yilListesiAcik ? '▲' : '▼'}
                    </button>
                    {yilListesiAcik && (
                      <div style={{ position: "absolute", top: "110%", left: 0, background: "#fff", border: "1px solid #E2E8F0",
                        borderRadius: 6, boxShadow: "0 4px 12px rgba(0,0,0,0.1)", zIndex: 10, minWidth: 120 }}>
                        {mevcutYillar.map(yil => (
                          <label key={yil} style={{ fontSize: 12, display: "flex", alignItems: "center", gap: 8,
                            padding: "8px 12px", cursor: "pointer", borderBottom: "1px solid #F1F5F9" }}>
                            <input type="checkbox" checked={secilenYillar.includes(yil)}
                              onChange={e => {
                                const yeni = e.target.checked ? [...secilenYillar, yil].sort((a,b)=>a-b) : secilenYillar.filter(y => y !== yil);
                                setSecilenYillar(yeni);
                                karsilastirmaGetir(yeni);
                                secilenReasonlar.forEach(r => reasonAylikGetir(r, yeni));
                              }} />
                            {yil}
                          </label>
                        ))}
                      </div>
                    )}
                  </div>
                  {secilenReasonlar.length > 0 && (
                    <button onClick={reasonPngIndir} disabled={reasonPngIndiriliyor}
                      style={{ padding: "4px 12px", background: "#fff", color: "#374151", border: "1px solid #E2E8F0",
                        borderRadius: 6, cursor: "pointer", fontSize: 12 }}>
                      {reasonPngIndiriliyor ? "Hazırlanıyor..." : "📷 PNG İndir"}
                    </button>
                  )}
                  {secilenReasonlar.length > 0 && (
                    <button onClick={() => { setSecilenReasonlar([]); setReasonAylikMap({}); }}
                      style={{ padding: "4px 12px", background: "#F1F5F9", color: "#374151", border: "none",
                        borderRadius: 6, cursor: "pointer", fontSize: 12 }}>
                      ✕ Normal Karşılaştırmaya Dön
                    </button>
                  )}
                </div>
              </div>
              {secilenReasonlar.length > 0 ? (
                <div ref={reasonGridRef} style={{ display: "grid", gridTemplateColumns: secilenReasonlar.length > 1 ? "1fr 1fr" : "1fr", gap: 16, background: "#fff", padding: secilenReasonlar.length > 1 ? 16 : 0 }}>
                  {secilenReasonlar.map((reason, idx) => {
                    const reasonAylik = reasonAylikMap[reason];
                    const hoverIdx = reasonHoverIdxMap[reason] ?? null;
                    const sonTekMi = secilenReasonlar.length > 1 && secilenReasonlar.length % 2 !== 0 && idx === secilenReasonlar.length - 1;
                    return (
                      <div key={reason}
                        style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 8, padding: "16px",
                          ...(sonTekMi ? { gridColumn: "1 / -1", justifySelf: "center", width: "50%" } : {}) }}>
                        <div style={{ fontSize: 14, fontWeight: 600, color: "#185FA5", marginBottom: 12 }}>
                          {reason} — Aylık Kırılım ({reasonAylik ? Object.keys(reasonAylik).sort().join(" vs ") : ""})
                        </div>
                        {!reasonAylik ? (
                          <div style={{ color: "#94A3B8", fontSize: 12 }}>Yükleniyor...</div>
                        ) : (
                          <>
                            <div style={{ display: "flex", gap: 16, marginBottom: 12 }}>
                              {Object.keys(reasonAylik).sort((a, b) => a - b).map((y, si) => (
                                <span key={y} style={{ fontSize: 11, display: "flex", alignItems: "center", gap: 4 }}>
                                  <span style={{ width: 10, height: 10, borderRadius: 2, display: "inline-block",
                                    background: ({ "2025": "#047a22", "2026": "#185FA5" })[y] || YIL_RENK[si % YIL_RENK.length] }}></span>
                                  {y}
                                </span>
                              ))}
                            </div>
                            {(() => {
                              const yillar = Object.keys(reasonAylik).sort((a,b)=>a-b);
                              const serilar = yillar.map(y => AYLAR_SIRALI.map(ay => reasonAylik[y]?.[ay] || 0));
                              const maxV = Math.max(...serilar.flat(), 1);
                              const REASON_YIL_RENK = { "2025": "#047a22", "2026": "#185FA5" };
                              const yilRenk = (y, si) => REASON_YIL_RENK[y] || YIL_RENK[si % YIL_RENK.length];
                              const W = 760, H = 220, PAD_L = 30, PAD_B = 24, PAD_T = 10, PAD_R = 10;
                              const plotW = W - PAD_L - PAD_R, plotH = H - PAD_T - PAD_B;
                              const xStep = plotW / (AYLAR_SIRALI.length - 1);
                              const yScale = v => PAD_T + plotH - (v / maxV) * plotH;
                              const xScale = i => PAD_L + i * xStep;
                              const noktaUret = arr => arr.map((v, i) => `${xScale(i)},${yScale(v)}`).join(" ");
                              return (
                                <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: "auto" }}>
                                  {[0, 0.25, 0.5, 0.75, 1].map(f => (
                                    <line key={f} x1={PAD_L} x2={W - PAD_R} y1={PAD_T + plotH * (1 - f)} y2={PAD_T + plotH * (1 - f)}
                                      stroke="#F1F5F9" strokeWidth="1" />
                                  ))}
                                  {serilar.map((s, si) => (
                                    <g key={yillar[si]}>
                                      <polyline points={noktaUret(s)} fill="none" stroke={yilRenk(yillar[si], si)} strokeWidth="2" />
                                      {s.map((v, i) => (
                                        <circle key={i} cx={xScale(i)} cy={yScale(v)} r={hoverIdx === i ? 5 : 3} fill={yilRenk(yillar[si], si)} />
                                      ))}
                                      {s.map((v, i) => (
                                        <text key={`val-${i}`} x={xScale(i)} y={yScale(v) - 7} fontSize="8" textAnchor="middle"
                                          fill={yilRenk(yillar[si], si)}>{v}</text>
                                      ))}
                                    </g>
                                  ))}
                                  {AYLAR_SIRALI.map((ay, i) => (
                                    <text key={ay} x={xScale(i)} y={H - 6} fontSize="9" textAnchor="middle" fill="#64748B">{ay.substring(0,3)}</text>
                                  ))}
                                  {AYLAR_SIRALI.map((ay, i) => (
                                    <rect key={`hit-${i}`} x={xScale(i) - xStep/2} y={PAD_T} width={xStep} height={plotH} fill="transparent"
                                      onMouseEnter={() => setReasonHoverIdxMap(prev => ({ ...prev, [reason]: i }))}
                                      onMouseLeave={() => setReasonHoverIdxMap(prev => ({ ...prev, [reason]: null }))} />
                                  ))}
                                  {hoverIdx !== null && (() => {
                                    const tx = Math.min(Math.max(xScale(hoverIdx), PAD_L + 55), W - PAD_R - 55);
                                    const ty = PAD_T + 4;
                                    return (
                                      <g>
                                        <line x1={xScale(hoverIdx)} x2={xScale(hoverIdx)} y1={PAD_T} y2={PAD_T + plotH} stroke="#CBD5E1" strokeWidth="1" strokeDasharray="3,3" />
                                        <rect x={tx-55} y={ty} width={110} height={16 + yillar.length*13} rx={5} fill="#1E293B" opacity={0.92} />
                                        <text x={tx} y={ty+13} fontSize="10" fill="#fff" textAnchor="middle">{AYLAR_SIRALI[hoverIdx]}</text>
                                        {yillar.map((y, si) => (
                                          <text key={y} x={tx} y={ty+13+(si+1)*13} fontSize="10" fill={yilRenk(y, si)} textAnchor="middle">
                                            {y}: {serilar[si][hoverIdx]}
                                          </text>
                                        ))}
                                      </g>
                                    );
                                  })()}
                                </svg>
                              );
                            })()}
                          </>
                        )}
                      </div>
                    );
                  })}
                </div>
              ) : karsilastirma.hata ? (
                <div style={{ color: "#9B1C1C", fontSize: 13 }}>Hata: {karsilastirma.hata}</div>
              ) : (
                <div style={{ display: "grid", gridTemplateColumns: `repeat(${Object.keys(karsilastirma).length || 1}, 1fr)`, gap: 16 }}>
                  {Object.keys(karsilastirma)
                    .filter(y => karsilastirma[y] && karsilastirma[y].toplam_kesinti !== undefined)
                    .sort((a, b) => a - b).map((yil, idx, arr) => {
                    const oncekiYil = idx > 0 ? arr[idx - 1] : null;
                    return (
                      <div key={yil} style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 8, padding: "16px" }}>
                        <div style={{ fontSize: 16, fontWeight: 600, color: "#185FA5", marginBottom: 12 }}>{yil}</div>
                        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginBottom: 12 }}>
                          {[
                            { label: "TOPLAM KESİNTİ", value: karsilastirma[yil].toplam_kesinti.toLocaleString("tr-TR") },
                            { label: "TEKİL SAHA", value: karsilastirma[yil].tekil_saha.toLocaleString("tr-TR") },
                            { label: "TOPLAM SÜRE (saat)", value: karsilastirma[yil].toplam_sure.toLocaleString("tr-TR") },
                          ].map((k, i) => (
                            <div key={i} style={{ background: "#F8FAFC", borderRadius: 6, padding: "10px 12px" }}>
                              <div style={{ fontSize: 11, color: "#64748B" }}>{k.label}</div>
                              <div style={{ fontSize: 16, fontWeight: 600 }}>{k.value}</div>
                            </div>
                          ))}
                        </div>
                        <div style={{ fontSize: 12, fontWeight: 500, color: "#374151", marginBottom: 8 }}>Reason Dağılımı</div>
                        {Object.entries(karsilastirma[yil].reason_dagilimi).map(([reason, adet]) => {
                          const onceki_adet = oncekiYil ? (karsilastirma[oncekiYil].reason_dagilimi[reason] || 0) : null;
                          const fark = onceki_adet !== null ? adet - onceki_adet : null;
                          return (
                            <div key={reason} style={{ display: "flex", justifyContent: "space-between", alignItems: "center",
                              padding: "4px 8px", borderRadius: 4, marginBottom: 3, background: "#F8FAFC" }}>
                              <span style={{ fontSize: 12, fontWeight: 500 }}>{reason}</span>
                              <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                                <span style={{ fontSize: 12 }}>{adet.toLocaleString("tr-TR")}</span>
                                {fark !== null && fark !== 0 && (
                                  <span style={{ fontSize: 11,
                                    color: fark > 0 ? "#9B1C1C" : "#2E6B0E",
                                    background: fark > 0 ? "#FCEBEB" : "#EAF3DE",
                                    padding: "1px 5px", borderRadius: 3 }}>
                                    {fark > 0 ? `+${fark}` : fark}
                                  </span>
                                )}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* AVB Dashboard */}
          {avbTrend && avbBolge && (
            <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "20px" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
                <div style={{ fontWeight: 600, fontSize: 15, color: "#0F172A" }}>📡 AVB Dashboard</div>
                <div style={{ display: "flex", gap: 8 }}>
                  <select value={aktifAvbYil} onChange={e => {
                      const y = e.target.value; setAvbYil(y); setAvbCeyrek("");
                      const son = avbBolgeTarihler.filter(t => String(t).slice(-4) === y)[0] || "";
                      setAvbBolgeTarih(son); avbBolgeGetir(son);
                    }}
                    style={{ padding: "4px 10px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 12 }}>
                    {avbYillari.map(y => <option key={y} value={y}>{y}</option>)}
                  </select>
                  {["2G-3G", "LTE"].map(n => (
                    <button key={n} onClick={() => setAvbNetwork(n)}
                      style={{ padding: "4px 12px", borderRadius: 6, border: "1px solid #E2E8F0", cursor: "pointer", fontSize: 12,
                        background: avbNetwork === n ? "#185FA5" : "#fff", color: avbNetwork === n ? "#fff" : "#374151" }}>
                      {n}
                    </button>
                  ))}
                </div>
              </div>

              <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 8, padding: "16px", marginBottom: 16 }}>
                <div style={{ fontSize: 14, fontWeight: 600, color: "#0F172A", marginBottom: 12 }}>
                  Cluster Aylık Puan Trendi ({avbNetwork} · {aktifAvbYil})
                </div>
                {!Array.isArray(avbTrend) ? (
                  <div style={{ color: "#9B1C1C", fontSize: 13 }}>Hata: {avbTrend?.hata || "veri alınamadı"}</div>
                ) : (() => {
                  const filtered = avbTrend.filter(r => r.network === avbNetwork && String(r.rapor_tarihi).slice(-4) === aktifAvbYil);
                  const clusters = [...new Set(filtered.map(r => r.cluster))].sort();
                  const tarihler = [...new Set(filtered.map(r => r.rapor_tarihi))].sort((a, b) => {
                    const parse = d => new Date(d.split('-').reverse().join('-'));
                    return parse(a) - parse(b);
                  });
                  const renkler = AVB_CLUSTER_RENK;
                  return (
                    <div>
                      <div style={{ display: "flex", gap: 12, marginBottom: 12, flexWrap: "wrap" }}>
                        {clusters.map(c => (
                          <span key={c} style={{ fontSize: 11, display: "flex", alignItems: "center", gap: 4 }}>
                            <span style={{ width: 10, height: 10, borderRadius: 2, background: renkler[c] || '#888', display: "inline-block" }}></span>
                            {c}
                          </span>
                        ))}
                      </div>
                      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
                        <thead>
                          <tr>
                            <th style={{ padding: "4px 8px", background: "#F8FAFC", textAlign: "left", borderBottom: "1px solid #E2E8F0" }}>Cluster</th>
                            {tarihler.map(t => (
                              <th key={t} style={{ padding: "4px 8px", background: "#F8FAFC", textAlign: "center", borderBottom: "1px solid #E2E8F0", fontSize: 11 }}>{tarihEtiket(t)}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {clusters.map(cluster => (
                            <tr key={cluster}>
                              <td style={{ padding: "6px 8px", fontWeight: 500, color: renkler[cluster] || '#333', borderBottom: "1px solid #F1F5F9" }}>{cluster}</td>
                              {tarihler.map(tarih => {
                                const kayit = filtered.find(r => r.cluster === cluster && r.rapor_tarihi === tarih);
                                const puan = kayit?.puan;
                                const renk = puan >= AVB_PUAN_IYI ? "#2E6B0E" : puan >= AVB_PUAN_ORTA ? "#7B4000" : "#9B1C1C";
                                const bg = puan >= AVB_PUAN_IYI ? "#EAF3DE" : puan >= AVB_PUAN_ORTA ? "#FAEEDA" : "#FCEBEB";
                                return (
                                  <td key={tarih} style={{ padding: "6px 8px", textAlign: "center", borderBottom: "1px solid #F1F5F9" }}>
                                    {puan != null ? (
                                      <span style={{ background: bg, color: renk, padding: "2px 8px", borderRadius: 4, fontWeight: 500 }}>
                                        {puan.toFixed(2)}
                                      </span>
                                    ) : '-'}
                                  </td>
                                );
                              })}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  );
                })()}
              </div>

              <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 4 }}>
                <button onClick={avbBolgePngIndir} disabled={avbBolgePngIndiriliyor}
                  style={{ padding: "4px 12px", borderRadius: 6, border: "1px solid #E2E8F0", cursor: "pointer", fontSize: 12, background: "#fff", color: "#374151" }}>
                  {avbBolgePngIndiriliyor ? "Hazırlanıyor..." : "📷 PNG İndir"}
                </button>
              </div>
              <div ref={avbBolgeRef} style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 8, padding: "16px", marginBottom: 16 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
                  <div style={{ fontSize: 14, fontWeight: 600, color: "#0F172A" }}>
                    Bölge Karşılaştırması — {tarihEtiket(avbBolgeTarih || avbBolge[0]?.rapor_tarihi || '')} · {avbNetwork}
                  </div>
                  <select value={avbBolgeTarih} onChange={e => { setAvbBolgeTarih(e.target.value); avbBolgeGetir(e.target.value); }}
                    style={{ padding: "4px 10px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 12 }}>
                    <option value="">Son Rapor</option>
                    {avbBolgeTarihler.filter(t => String(t).slice(-4) === aktifAvbYil).map(t => <option key={t} value={t}>{tarihEtiket(t)}</option>)}
                  </select>
                </div>
                {(() => {
                  const filtered = avbBolge.filter(r => r.network === avbNetwork);
                  const max_puan = Math.max(...filtered.map(r => r.aylik_final_puan));
                  return filtered.map(r => {
                    const yuzde = (r.aylik_final_puan / max_puan) * 100;
                    const aktifBolge = r.bolge === BOLGE;
                    return (
                      <div key={r.bolge} style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6,
                        background: aktifBolge ? "#EBF3FF" : "transparent", borderRadius: 4, padding: "2px 4px" }}>
                        <div style={{ width: 100, fontSize: 11, fontWeight: aktifBolge ? 600 : 400, color: aktifBolge ? "#185FA5" : "#374151", flexShrink: 0 }}>
                          {r.bolge}
                        </div>
                        <div style={{ flex: 1, height: 16, background: "#F1F5F9", borderRadius: 4, overflow: "hidden" }}>
                          <div style={{ width: `${yuzde}%`, height: "100%", borderRadius: 4,
                            background: aktifBolge ? "#185FA5" : "#9BC2E6", transition: "width 0.3s" }}></div>
                        </div>
                        <div style={{ width: 36, textAlign: "right", fontSize: 12, fontWeight: aktifBolge ? 600 : 400,
                          color: aktifBolge ? "#185FA5" : "#374151" }}>
                          {r.aylik_final_puan.toFixed(2)}
                        </div>
                      </div>
                    );
                  });
                })()}
              </div>
              <AvbPuanKaybi network={avbNetwork} />

              {Array.isArray(avbCeyrekVeri) && avbCeyrekVeri.length > 0 && (
                <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 8, padding: "16px" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
                    <div style={{ fontSize: 14, fontWeight: 600, color: "#0F172A" }}>
                      Çeyrek Bazlı Cluster Ortalama Puan ({avbNetwork})
                    </div>
                    <select value={avbCeyrek} onChange={e => setAvbCeyrek(e.target.value)}
                      style={{ padding: "4px 10px", border: "1px solid #E2E8F0", borderRadius: 6, fontSize: 12 }}>
                      <option value="">Son Çeyrek</option>
                      {[...new Set(avbCeyrekVeri.filter(r => String(r.yil) === aktifAvbYil).map(r => `${r.yil}-${r.ceyrek}`))].sort().reverse().map(cy => (
                        <option key={cy} value={cy}>{cy.split('-')[1]} {cy.split('-')[0]}</option>
                      ))}
                    </select>
                  </div>
                  {(() => {
                    const tumAnahtarlar = [...new Set(avbCeyrekVeri.filter(r => String(r.yil) === aktifAvbYil).map(r => `${r.yil}-${r.ceyrek}`))].sort();
                    const secilenAnahtar = avbCeyrek || tumAnahtarlar[tumAnahtarlar.length - 1];
                    const filtered = avbCeyrekVeri.filter(r => r.network === avbNetwork && `${r.yil}-${r.ceyrek}` === secilenAnahtar);
                    if (!filtered.length) return <div style={{ color: "#94A3B8", fontSize: 12 }}>Bu çeyrek için veri yok.</div>;

                    const gruplar = {};
                    filtered.forEach(r => {
                      if (!gruplar[r.bolge]) gruplar[r.bolge] = [];
                      gruplar[r.bolge].push(r);
                    });
                    const bolgeListesi = Object.keys(gruplar).map(b => {
                      const clusterlar = gruplar[b].sort((a, c) => a.ortalama_puan - c.ortalama_puan);
                      const ortalama = clusterlar.reduce((t, c) => t + c.ortalama_puan, 0) / clusterlar.length;
                      return { bolge: b, clusterlar, ortalama };
                    }).sort((a, b) => a.ortalama - b.ortalama);

                    const bolgeAc = (b) => setAcikBolgeler(prev => prev.includes(b) ? prev.filter(x => x !== b) : [...prev, b]);

                    return (
                      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                        {bolgeListesi.map(g => {
                          const acik = acikBolgeler.includes(g.bolge);
                          const renk = g.ortalama >= AVB_PUAN_IYI ? "#2E6B0E" : g.ortalama >= AVB_PUAN_ORTA ? "#7B4000" : "#9B1C1C";
                          const bg = g.ortalama >= AVB_PUAN_IYI ? "#EAF3DE" : g.ortalama >= AVB_PUAN_ORTA ? "#FAEEDA" : "#FCEBEB";
                          return (
                            <div key={g.bolge} style={{ border: "1px solid #E2E8F0", borderRadius: 6, overflow: "hidden" }}>
                              <div onClick={() => bolgeAc(g.bolge)}
                                style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "8px 12px", cursor: "pointer", background: "#F8FAFC" }}>
                                <div style={{ fontSize: 12, fontWeight: 500, color: "#374151" }}>
                                  {acik ? "▾" : "▸"} {g.bolge} <span style={{ color: "#94A3B8", fontWeight: 400 }}>({g.clusterlar.length} cluster)</span>
                                </div>
                                <span style={{ background: bg, color: renk, padding: "2px 8px", borderRadius: 4, fontWeight: 600, fontSize: 12 }}>
                                  {g.ortalama.toFixed(2)}
                                </span>
                              </div>
                              {acik && (
                                <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
                                  <tbody>
                                    {g.clusterlar.map(r => {
                                      const crenk = r.ortalama_puan >= AVB_PUAN_IYI ? "#2E6B0E" : r.ortalama_puan >= AVB_PUAN_ORTA ? "#7B4000" : "#9B1C1C";
                                      const cbg = r.ortalama_puan >= AVB_PUAN_IYI ? "#EAF3DE" : r.ortalama_puan >= AVB_PUAN_ORTA ? "#FAEEDA" : "#FCEBEB";
                                      return (
                                        <tr key={r.cluster}>
                                          <td style={{ padding: "5px 12px 5px 28px", borderTop: "1px solid #F1F5F9" }}>{r.cluster}</td>
                                          <td style={{ padding: "5px 12px", textAlign: "right", borderTop: "1px solid #F1F5F9" }}>
                                            <span style={{ background: cbg, color: crenk, padding: "2px 8px", borderRadius: 4, fontWeight: 500 }}>
                                              {r.ortalama_puan.toFixed(2)}
                                            </span>
                                          </td>
                                        </tr>
                                      );
                                    })}
                                  </tbody>
                                </table>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    );
                  })()}
                </div>
              )}
            </div>
          )}
        </div>
      )}
      {/* ANALİZ DASHBOARD */}
      {aktifEkran === "kpi" && <KpiTrafikAvailability rol={kullanici.rol} />}

      {aktifEkran === "dashboard" && <KesintiBashboard rol={kullanici.rol} hedefSaha={hedefSaha?.ekran === "dashboard" ? hedefSaha : null} />}
      {/* AKÜ TAKİP */}
      {aktifEkran === "aku" && <AkuTakip rol={kullanici.rol} hedefSaha={hedefSaha?.ekran === "aku" ? hedefSaha : null} />}
      {aktifEkran === "sicaklik" && <SicaklikTakip rol={kullanici.rol} />}
      {aktifEkran === "aksiyon" && <AksiyonTakip />}
      {aktifEkran === "akademik" && <AkademikAnaliz hedefSaha={hedefSaha?.ekran === "akademik" ? hedefSaha : null} />}
      {aktifEkran === "admin" && kullanici.rol === "admin" && (
        <AdminPanel onVeriDegisti={() => { istatistikGetir(); karsilastirmaGetir(); }} />
      )}
      {/* Şifre Değiştir Modal */}
      {sifreDegistirModal && (
        <div style={{ position: "fixed", top: 0, left: 0, right: 0, bottom: 0,
          background: "rgba(0,0,0,0.5)", display: "flex", alignItems: "center",
          justifyContent: "center", zIndex: 1000 }}>
          <div style={{ background: "#fff", borderRadius: 12, padding: "32px", width: 380,
            boxShadow: "0 8px 32px rgba(0,0,0,0.15)" }}>
            <div style={{ fontWeight: 600, fontSize: 16, marginBottom: 20, color: "#1E293B" }}>
              🔑 Şifre Değiştir
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div>
                <div style={{ fontSize: 12, color: "#374151", marginBottom: 6 }}>Mevcut Şifre</div>
                <input type="password" value={eskiSifre} onChange={e => setEskiSifre(e.target.value)}
                  placeholder="••••••••"
                  style={{ width: "100%", padding: "8px 12px", border: "1px solid #E2E8F0",
                    borderRadius: 6, fontSize: 13, boxSizing: "border-box" }} />
              </div>
              <div>
                <div style={{ fontSize: 12, color: "#374151", marginBottom: 6 }}>Yeni Şifre</div>
                <input type="password" value={yeniSifre} onChange={e => setYeniSifre(e.target.value)}
                  placeholder="••••••••"
                  style={{ width: "100%", padding: "8px 12px", border: "1px solid #E2E8F0",
                    borderRadius: 6, fontSize: 13, boxSizing: "border-box" }} />
              </div>
              {sifreHata && <div style={{ background: "#FCEBEB", color: "#9B1C1C", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>⚠️ {sifreHata}</div>}
              {sifreMesaj && <div style={{ background: "#EAF3DE", color: "#2E6B0E", padding: "8px 12px", borderRadius: 6, fontSize: 13 }}>✓ {sifreMesaj}</div>}
              <div style={{ display: "flex", gap: 8, marginTop: 4 }}>
                <button onClick={sifreDegistir}
                  style={{ flex: 1, background: "#185FA5", color: "#fff", border: "none",
                    borderRadius: 6, padding: "10px", fontSize: 13, fontWeight: 600, cursor: "pointer" }}>
                  Değiştir
                </button>
                <button onClick={() => { setSifreDegistirModal(false); setEskiSifre(""); setYeniSifre(""); setSifreHata(""); setSifreMesaj(""); }}
                  style={{ flex: 1, background: "#F1F5F9", color: "#374151", border: "none",
                    borderRadius: 6, padding: "10px", fontSize: 13, cursor: "pointer" }}>
                  İptal
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
    </Kabuk>
  );
}
export default App;