import { pngTuval } from "./pngTuval";
import { useState, useEffect, useCallback, useRef } from "react";
import DashEk, { UstKategoriDumbbell } from "./DashEk";
import { Tiles, Tile } from "./ui";
import { IlKarsilastirma, IlceKarsilastirma } from "./DashIlce";
import HaftalikRapor from "./HaftalikRapor";
import "leaflet/dist/leaflet.css";
import IL_GEOJSON from "./ilGeoJSON";
import ILCE_GEOJSON from "./ilceGeoJSON";
import TURKIYE_ARKAPLAN_GEOJSON from "./turkiyeArkaplanGeoJSON";
import { MapContainer, GeoJSON, Marker, useMap, useMapEvents } from "react-leaflet";
import L from "leaflet";
import { ILLER, IL_CLUSTER, CLUSTER_RENK, IL_ETIKET_KONUM } from "./config";

const API = "";
const authFetch = (url, options = {}) => {
  const token = localStorage.getItem("token");
  return fetch(url, {
    ...options,
    headers: {
      ...options.headers,
      "Authorization": `Bearer ${token}`,
    }
  });
};

const RENKLER = {
  "HW": "#E24B4A",
  "DİĞER": "#888780",
  "ENERJİ Tİ": "#378ADD",
  "PLANLI CALISMA": "#7B3F00",
  "SW": "#D85A30",
  "ENERJİ": "#185FA5",
  "TRANSMİSYON": "#1D9E75",
  "SICAKLIK": "#EF9F27",
  "FİBER": "#9B59B6",
  "HIRSIZLIK": "#2C3E50",
};

const AY_SIRA = {
  'Ocak':1,'Şubat':2,'Mart':3,'Nisan':4,'Mayıs':5,'Haziran':6,
  'Temmuz':7,'Ağustos':8,'Eylül':9,'Ekim':10,'Kasım':11,'Aralık':12
};

// CLUSTER_RENK: config.js

// Cluster Analizi haritasında çoklu ilçe seçiminde (kod karşılaştırma çubukları),
// her ilçeye sırasıyla sabit bir renk atanır — böylece aynı satırdaki birden fazla
// çubuk, reason rengine bakılmaksızın ilçe bazında birbirinden ayırt edilebilir.
const ILCE_RENK_PALETI = ["#185FA5", "#D85A30", "#1D9E75", "#9B59B6", "#EF9F27", "#E24B4A", "#2C3E50", "#378ADD"];

// Üst Kategori (revize "Cluster Dağılımı" kolonu: Enerji, HW, Fiber Kesinti, Transmisyon RL,
// Diğer, Yüksek Sıcaklık, HW Diğer, Kiralama Problemi, Doğal Afet vb.) — kategori sırasına göre
// sabit renk ataması.
const KATEGORI_RENK_PALETI = ["#185FA5", "#E24B4A", "#9B59B6", "#1D9E75", "#D85A30", "#EF9F27", "#378ADD", "#2C3E50", "#7B3F00", "#888780"];

// Üst Kategori yıllık karşılaştırma grafiğinde (PNG'deki Enerji Data Kaybı / BRS 1 Elektrik
// Kesinti İş Emri grafikleri gibi) her yıla sırasıyla sabit bir renk atanır.
const YIL_RENK_PALETI = ["#4A90D9", "#E24B4A", "#1D9E75", "#9B59B6", "#F97316"];

// Seçili il(ler) değiştikçe haritayı o il(ler)in üzerine yakınlaştırır/uzaklaştırır.
// Zoom sınırı, gerçek ilçe poligonlarının (ILCE_GEOJSON) kapsadığı alandan — yoksa
// il poligonunun (IL_GEOJSON) gerçek coğrafi sınırından — hesaplanır.
function MapAutoFocus({ seciliIller }) {
  const map = useMap();
  useEffect(() => {
    // Pencere yüksekliği seciliIller'e göre değişiyor (İl Haritası ilçe görünümünde
    // genişliyor) — Leaflet boyut değişikliğini kendi algılamaz, invalidateSize
    // çağrılmazsa harita eski yükseklikte yanlış konumlanmış görünür.
    const zamanlayici = setTimeout(() => map.invalidateSize(), 210);
    if (seciliIller.length === 0) {
      // Genel görünümde harita çerçeveyi Türkiye'nin tüm şekline göre doldurur —
      // sabit merkez/zoom yerine ülkenin gerçek sınırlarına (arka plan + 4 il) fit edilir.
      const turkiyeFeaturelar = [...(TURKIYE_ARKAPLAN_GEOJSON.features || []), ...(IL_GEOJSON.features || [])];
      const turkiyeBounds = L.geoJSON({ type: "FeatureCollection", features: turkiyeFeaturelar }).getBounds();
      if (turkiyeBounds.isValid()) {
        map.flyToBounds(turkiyeBounds, { padding: [10, 10], duration: 0.6 });
      } else {
        map.flyTo([39.7, 28.5], 7, { duration: 0.6 });
      }
      return () => clearTimeout(zamanlayici);
    }
    const ilceFeaturelar = (ILCE_GEOJSON.features || []).filter(f => seciliIller.includes(f.properties.il));
    const ilFeaturelar = (IL_GEOJSON.features || []).filter(f => seciliIller.includes(f.properties.il));
    const seciliFeaturelar = ilceFeaturelar.length > 0 ? ilceFeaturelar : ilFeaturelar;
    if (seciliFeaturelar.length === 0) return () => clearTimeout(zamanlayici);
    const bounds = L.geoJSON({ type: "FeatureCollection", features: seciliFeaturelar }).getBounds();
    if (!bounds.isValid()) return () => clearTimeout(zamanlayici);
    map.flyToBounds(bounds, { padding: [30, 30], duration: 0.6, maxZoom: 11 });
    return () => clearTimeout(zamanlayici);
  }, [seciliIller, map]);
  return null;
}

// Maus ortasıyla (scroll) yakınlaştırınca güncel zoom seviyesini yukarı taşır —
// ilçe adı yazı boyutu buna göre büyütülür.
function ZoomDinleyici({ onZoom }) {
  useMapEvents({
    zoomend: (e) => onZoom(e.target.getZoom()),
  });
  return null;
}

const AY_KISALT = {
  1:"Oca",2:"Şub",3:"Mar",4:"Nis",5:"May",6:"Haz",
  7:"Tem",8:"Ağu",9:"Eyl",10:"Eki",11:"Kas",12:"Ara"
};

function MiniBar({ value, max, color }) {
  const pct = max > 0 ? (value / max) * 100 : 0;
  return (
    <div style={{ flex: 1, height: 8, background: "#F1F5F9", borderRadius: 4, overflow: "hidden" }}>
      <div style={{ width: `${pct}%`, height: "100%", background: color, borderRadius: 4, transition: "width 0.3s" }} />
    </div>
  );
}

function KpiKart({ label, value, sub, renk }) {
  return (
    <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "14px 16px" }}>
      <div style={{ fontSize: 11, color: "#64748B", textTransform: "uppercase", letterSpacing: "0.05em" }}>{label}</div>
      <div style={{ fontSize: 22, fontWeight: 600, marginTop: 4, color: renk || "#1E293B" }}>{value}</div>
      {sub && <div style={{ fontSize: 11, color: "#94A3B8", marginTop: 2 }}>{sub}</div>}
    </div>
  );
}

// Kod bazlı sabit renkler — girişsorunu2.PNG referansındaki Excel grafiğiyle aynı
// renk/legend sırası (TEPKİLİ, SITE ACCESS, SICAKLIK, HW-TN, HW, ENERJİ-HW, ENERJİ).
const GIRIS_SORUNU_KOD_RENK = {
  "TEPKİLİ": "#1F3864",
  "SITE ACCESS": "#70AD47",
  "GİRİŞ SORUNU-SICAKLIK": "#4472C4",
  "GİRİŞ SORUNU-HW-TN": "#FFC000",
  "GİRİŞ SORUNU-HW": "#A5A5A5",
  "GİRİŞ SORUNU-ENERJİ-HW": "#ED7D31",
  "GİRİŞ SORUNU-ENERJİ": "#5B9BD5",
};
const GIRIS_SORUNU_KOD_SIRA = Object.keys(GIRIS_SORUNU_KOD_RENK);

// Dağılım Analizi'nde ekipman detayı SADECE bu 4 alt kırılım için tıklanabilir.
const EKIPMAN_DETAY_ALT_KIRILIMLAR = ["HW RN Kesintileri", "HW Enerji Kesintileri", "HW TN Kesintileri", "Restart"];

// Cluster Kartları'nda "Kesinti Yaşanan Giriş Problemli Saha Sayısı" çizgi grafiği
// (revizedeki "Bölge Kök Sebep" kolonu, girişsorunu2.PNG referansıyla birebir aynı
// biçim): X ekseni ilçeler, her kod (TEPKİLİ, SITE ACCESS, GİRİŞ SORUNU-*) ayrı renkli
// bir çizgi, Y ekseni saha/site sayısı. Ay filtresi "Aylık Trend" ile aynı kural —
// seciliAylar'da bir/birden fazla ay seçiliyse aktifCl zaten o aylara filtreli gelir
// (cluster-ay-detay), değilse tüm yılın toplamı gösterilir; bu bileşen kendi başına ay filtresi uygulamaz.
function GirisSorunuCizgiGrafik({ veri }) {
  const ilceler = Object.keys(veri).sort((a, b) => a.localeCompare(b, 'tr'));
  const tumKodlar = [...new Set(Object.values(veri).flatMap(o => Object.keys(o)))];
  const kodlar = GIRIS_SORUNU_KOD_SIRA.filter(k => tumKodlar.includes(k))
    .concat(tumKodlar.filter(k => !GIRIS_SORUNU_KOD_SIRA.includes(k)));
  const maxDeger = Math.max(...ilceler.flatMap(ilce => kodlar.map(kod => veri[ilce][kod] || 0)), 1);
  // "Güzel" Y ekseni üst sınırı (Excel'deki gibi 50'nin katlarına yuvarlanır).
  const adim = maxDeger <= 10 ? 2 : maxDeger <= 50 ? 10 : Math.ceil(maxDeger / 5 / 50) * 50 || 50;
  const yMax = Math.ceil(maxDeger / adim) * adim;

  const N = ilceler.length;
  const H = 150; // sadece grafik satırının yüksekliği
  const yOf = v => H - (v / yMax) * H;
  const yTicks = [0, 0.25, 0.5, 0.75, 1].map(p => Math.round(yMax * p));

  // İlçe (sütun) ve kod (satır) genel toplamları — tablo sonuna eklenir.
  const ilceToplam = {};
  ilceler.forEach(ilce => { ilceToplam[ilce] = kodlar.reduce((s, k) => s + (veri[ilce][k] || 0), 0); });
  const kodToplam = {};
  kodlar.forEach(kod => { kodToplam[kod] = ilceler.reduce((s, ilce) => s + (veri[ilce][kod] || 0), 0); });
  const genelToplam = Object.values(kodToplam).reduce((a, b) => a + b, 0);

  // Grafik satırı ile tablo satırları AYNI flex yapısını (etiket sütunu + N eşit
  // sütun) paylaşır — bu yüzden kayma olamaz: ikisi de aynı genişlik hesabını kullanır.
  // Toplam sütunu bu N'li gruba dahil değil, sağa ayrı sabit genişlikte eklenir —
  // böylece grafik çizgileriyle ilçe sütunlarının hizası bozulmaz.
  const LABEL_W = 170;
  const MIN_COL = 42;
  const TOPLAM_W = 52;
  const FS = 11; // yazı puntosu büyütüldü
  const satir = { display: "flex" };
  const etiket = { width: LABEL_W, flexShrink: 0, position: "sticky", left: 0, background: "#fff", zIndex: 1, padding: "2px 6px", fontSize: FS, whiteSpace: "nowrap", boxSizing: "border-box" };
  const veriHucre = { flex: "1 1 0", minWidth: MIN_COL, textAlign: "center", padding: "2px 4px", fontSize: FS, whiteSpace: "nowrap", boxSizing: "border-box" };
  const toplamHucre = { width: TOPLAM_W, flexShrink: 0, textAlign: "center", padding: "2px 4px", fontSize: FS, whiteSpace: "nowrap", boxSizing: "border-box", fontWeight: 600 };

  return (
    <div style={{ overflowX: "auto" }}>
      <div style={{ minWidth: LABEL_W + N * MIN_COL + TOPLAM_W }}>
        {/* Grafik satırı */}
        <div style={satir}>
          {/* Y ekseni — flex space-between ile 0..max değerleri H yüksekliğine tam sığar, taşma/çakışma olmaz. */}
          <div style={{ ...etiket, display: "flex", flexDirection: "column", justifyContent: "space-between", alignItems: "flex-end", height: H }}>
            {[...yTicks].reverse().map(v => (
              <span key={v} style={{ color: "#94A3B8" }}>{v}</span>
            ))}
          </div>
          <div style={{ flex: 1, height: H, position: "relative" }}>
            <svg viewBox={`0 0 1000 ${H}`} preserveAspectRatio="none"
              style={{ width: "100%", height: "100%", display: "block", overflow: "visible" }}>
              {yTicks.map(v => (
                <line key={v} x1={0} x2={1000} y1={yOf(v)} y2={yOf(v)} stroke="#EEF2F6" strokeWidth={1} vectorEffect="non-scaling-stroke" />
              ))}
              {kodlar.map(kod => {
                const renk = GIRIS_SORUNU_KOD_RENK[kod] || "#888";
                const points = ilceler.map((ilce, i) => `${(i + 0.5) / N * 1000},${yOf(veri[ilce][kod] || 0)}`).join(' ');
                return (
                  <g key={kod}>
                    <polyline points={points} fill="none" stroke={renk} strokeWidth={1.75} vectorEffect="non-scaling-stroke" />
                    {ilceler.map((ilce, i) => (
                      <circle key={ilce} cx={(i + 0.5) / N * 1000} cy={yOf(veri[ilce][kod] || 0)} r={2.5} fill={renk} vectorEffect="non-scaling-stroke" />
                    ))}
                  </g>
                );
              })}
            </svg>
          </div>
          <div style={{ width: TOPLAM_W, flexShrink: 0 }} />
        </div>

        {/* Başlık satırı — ilçe isimleri + sağda "Toplam" */}
        <div style={{ ...satir, borderTop: "1px solid #E2E8F0" }}>
          <div style={etiket} />
          {ilceler.map(ilce => (
            <div key={ilce} style={{ ...veriHucre, fontWeight: 500, color: "#64748B" }}>{ilce}</div>
          ))}
          <div style={{ ...toplamHucre, color: "#64748B" }}>Toplam</div>
        </div>

        {/* Değer satırları — satır=kod, sütun=ilçe (girişsorunu2.PNG referansı), sağda kod toplamı */}
        {kodlar.map(kod => {
          const renk = GIRIS_SORUNU_KOD_RENK[kod] || "#888";
          return (
            <div key={kod} style={satir}>
              <div style={{ ...etiket, display: "flex", alignItems: "center", gap: 4 }}>
                <span style={{ width: 10, height: 2, background: renk, display: "inline-block", flexShrink: 0 }} />
                {kod}
              </div>
              {ilceler.map(ilce => {
                const deger = veri[ilce][kod] || 0;
                return (
                  <div key={ilce} style={{ ...veriHucre, color: "#334155" }}>
                    {deger > 0 ? deger : ""}
                  </div>
                );
              })}
              <div style={toplamHucre}>{kodToplam[kod]}</div>
            </div>
          );
        })}

        {/* Genel toplam satırı — ilçe bazlı sütun toplamları + sağ altta genel toplam */}
        <div style={{ ...satir, borderTop: "1px solid #CBD5E1" }}>
          <div style={{ ...etiket, fontWeight: 600 }}>Toplam</div>
          {ilceler.map(ilce => (
            <div key={ilce} style={{ ...veriHucre, fontWeight: 600, color: "#1E293B" }}>{ilceToplam[ilce]}</div>
          ))}
          <div style={{ ...toplamHucre, color: "#1E293B" }}>{genelToplam}</div>
        </div>
      </div>
    </div>
  );
}

function ReasonBar({ data, onSelect, secili }) {
  if (!data) return null;
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1]);
  const max = entries[0]?.[1] || 1;
  const toplam = entries.reduce((s, [, v]) => s + v, 0);
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      {entries.map(([reason, adet]) => (
        <div key={reason} onClick={onSelect ? () => onSelect(reason) : undefined}
          style={{ display: "flex", alignItems: "center", gap: 8, cursor: onSelect ? "pointer" : "default",
            background: secili === reason ? "#EBF3FF" : "transparent", borderRadius: 4, padding: "2px 4px" }}>
          <div style={{ width: 110, fontSize: 11, color: "#475569", flexShrink: 0, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{reason}</div>
          <MiniBar value={adet} max={max} color={RENKLER[reason] || "#888"} />
          <div style={{ width: 36, fontSize: 11, fontWeight: 500, textAlign: "right", color: "#1E293B" }}>{adet}</div>
          <div style={{ width: 36, fontSize: 10, color: "#94A3B8", textAlign: "right" }}>%{Math.round(adet / toplam * 100)}</div>
        </div>
      ))}
    </div>
  );
}

// Tablo hücresi içine, değere oranlı hafif bir dolgu çubuğu + kalın renkli yüzde yazısı basan hücre.
function YuzdeHucre({ value, max, renk = "#185FA5" }) {
  const pct = max > 0 ? Math.min(100, (value / max) * 100) : 0;
  return (
    <div style={{ position: "relative" }}>
      <div style={{ position: "absolute", top: 1, bottom: 1, right: 0, width: `${pct}%`,
        background: renk, opacity: 0.14, borderRadius: 3 }} />
      <div style={{ position: "relative", padding: "2px 4px", textAlign: "right", fontWeight: 700, color: renk }}>
        %{value.toLocaleString("tr-TR", { minimumFractionDigits: 2 })}
      </div>
    </div>
  );
}

const TABLO_BASLIK_STIL = {
  textAlign: "right", padding: "7px 8px", color: "#fff", fontWeight: 600,
  fontSize: 11, letterSpacing: "0.02em",
};


export default function KesintiBashboard({ rol, hedefSaha }) {
  const [ozet, setOzet] = useState(null);
  const [ilceler, setIlceler] = useState([]);
  const [clusterler, setClusterler] = useState([]);
  const [seciliIlce, setSeciliIlce] = useState(null);
  const [ilceDetay, setIlceDetay] = useState(null);
  const [aktifYil, setAktifYil] = useState(new Date().getFullYear());
  const [yilSecenekleri, setYilSecenekleri] = useState([new Date().getFullYear()]);
  const [aktifSekme, setAktifSekme] = useState("genel");
  const [yukleniyor, setYukleniyor] = useState(true);
  const [ilceFiltreIl, setIlceFiltreIl] = useState("TUMU");
  const [seciliAylar, setSeciliAylar] = useState([]); // Aylık Trend çoklu ay seçimi, boş = Tüm Yıl
  const [clusterAyDetay, setClusterAyDetay] = useState([]);
  const [seciliIl, setSeciliIl] = useState(null);
  const [ilOzet, setIlOzet] = useState(null);
  const [seciliAyIlce, setSeciliAyIlce] = useState(null);
  const [seciliAyIlceDetay, setSeciliAyIlceDetay] = useState(null);
  const [seciliSaha, setSeciliSaha] = useState(null);
  const [seciliReasonDash, setSeciliReasonDash] = useState(null);
  const [seciliIller, setSeciliIller] = useState([]);
  const [seciliAyGenel, setSeciliAyGenel] = useState(null);
  const [seciliMudahaleSaha, setSeciliMudahaleSaha] = useState(null);
  const [clusterYillar, setClusterYillar] = useState([new Date().getFullYear()]);
  const [clusterYilListesiAcik, setClusterYilListesiAcik] = useState(false);
  const [clusterYillikVeri, setClusterYillikVeri] = useState(null);
  const [raporAcik, setRaporAcik] = useState(false);
  const [ustGorunum, setUstGorunum] = useState("cubuk"); // "cubuk" | "dumbbell"
  const [ustKategoriCeyrek, setUstKategoriCeyrek] = useState([]); // boş = Tümü; çoklu seçim (örn [1,3] = Q1+Q3)
  const [ustKategoriCluster, setUstKategoriCluster] = useState("TUMU");
  const [ustKategoriOranVeri, setUstKategoriOranVeri] = useState(null);
  const [ustKategoriYillikVeri, setUstKategoriYillikVeri] = useState(null);
  const [clusterReasonModal, setClusterReasonModal] = useState(null);
  const [clusterAltKirilimModal, setClusterAltKirilimModal] = useState(null);
  const [ayDetay, setAyDetay] = useState(null);
  const [etkiCeyrek, setEtkiCeyrek] = useState("TUMU");
  const [etkiAnalizVeri, setEtkiAnalizVeri] = useState(null);
  const [ozetFormatVeri, setOzetFormatVeri] = useState(null);
  const [dagilimAnaliziVeri, setDagilimAnaliziVeri] = useState(null);
  const [dagilimTek, setDagilimTek] = useState("3g"); // Dağılım Analizi: 3G / 4G data lost
  const [ekipmanModal, setEkipmanModal] = useState(null); // { altKirilim, veri }
  const [ekipmanBuyuk, setEkipmanBuyuk] = useState(false); // panel modal olarak büyütüldüğünde true
  const [ilceReasonVeri, setIlceReasonVeri] = useState({});
  const [clusterRaporAcik, setClusterRaporAcik] = useState(false);
  const [clusterRaporVeri, setClusterRaporVeri] = useState([]);
  const [clusterRaporYukleniyor, setClusterRaporYukleniyor] = useState(false);
  const [arizaAcikSite, setArizaAcikSite] = useState(null);
  const [arizaMetni, setArizaMetni] = useState("");
  const [arizaKaydediliyor, setArizaKaydediliyor] = useState(false);
  const [arizaGecmisModal, setArizaGecmisModal] = useState(null);
  const [arizaDuzenleId, setArizaDuzenleId] = useState(null);
  const [seciliIlceler, setSeciliIlceler] = useState([]);
  const [ilceKodModal, setIlceKodModal] = useState(null);
  const [haritaZoom, setHaritaZoom] = useState(7); // İl Haritası güncel zoom seviyesi — ilçe adı yazı boyutunu belirlemek için
  const [pngIndiriliyor, setPngIndiriliyor] = useState(null); // PNG oluşturulan bölümün anahtarı
  const dagilimRef = useRef(null);
  const ekipmanBuyukRef = useRef(null);
  const etkiTabloRef = useRef(null);
  const ozetFormatRef = useRef(null);
  const ustKategoriRef = useRef(null);
  const clusterKartRefs = useRef({});

  const pngIndir = async (target, dosyaAdi, anahtar) => {
    const el = target && target.current !== undefined ? target.current : target;
    if (!el) return;
    setPngIndiriliyor(anahtar);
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
      const canvas = await pngTuval(el);
      const url = canvas.toDataURL("image/png");
      const a = document.createElement("a");
      a.href = url; a.download = dosyaAdi;
      document.body.appendChild(a); a.click(); a.remove();
    } catch (e) {
      alert("PNG oluşturulamadı: " + e.message);
    } finally {
      setPngIndiriliyor(null);
    }
  };

  const veriYukle = useCallback(async () => {
    setYukleniyor(true);
    setSeciliAylar([]);
    setClusterAyDetay([]);
    setSeciliIl(null);
    setIlOzet(null);
    setSeciliAyIlce(null);
    try {
      const [o, i, c] = await Promise.all([
        authFetch(`${API}/dashboard/ozet`).then(r => r.json()),
        authFetch(`${API}/dashboard/ilce?yil=${aktifYil}`).then(r => r.json()),
        authFetch(`${API}/dashboard/cluster-detay?yil=${aktifYil}`).then(r => r.json()),
      ]);
      setOzet(o);
      setIlceler(i);
      setClusterler(c);
    } catch (e) {
      console.error(e);
    }
    setYukleniyor(false);
  }, [aktifYil]);

  useEffect(() => {
    authFetch(`${API}/karsilastirma/yillar`).then(r => r.json()).then(y => {
      if (!Array.isArray(y) || !y.length) return;
      const liste = [...new Set([...y, new Date().getFullYear()])].sort((a, b) => b - a);
      setYilSecenekleri(liste);
      if (!y.includes(new Date().getFullYear())) { setAktifYil(Math.max(...y)); setClusterYillar([Math.max(...y)]); }
    }).catch(() => {});
  }, []);
  useEffect(() => {
    veriYukle();
  }, [veriYukle]);
  // Yıl değişince/ilk açılışta seçili il filtresinin (varsayılan Tümü) özeti
  // otomatik yüklenir; aksi halde "Tümü" seçili görünüp sağ panel boş kalıyordu.
  useEffect(() => {
    if (!yukleniyor && ilceFiltreIl) ilSecimYap(ilceFiltreIl);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [aktifYil, yukleniyor]);
  // Saha kartındaki "Analiz Dashboard" butonundan gelindiyse: sahanın ili seçilir,
  // ilçe detayı açılır ve saha listede varsa vurgulanır.
  const [hedefBilgi, setHedefBilgi] = useState(null);
  const ilIstekRef = useRef(0);
  useEffect(() => {
    if (!hedefSaha?.site_id || yukleniyor) return;
    const { site_id, il, ilce } = hedefSaha;
    setAktifSekme("genel");
    if (il) { setIlceFiltreIl(il); ilSecimYap(il); }
    if (ilce) {
      ilceDetayGetir(ilce, ilce).then(() => setSeciliSaha(site_id));
    }
    setHedefBilgi({ site_id, il, ilce });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hedefSaha, yukleniyor]);

  useEffect(() => {
    if (aktifSekme !== "cluster") return;
    (async () => {
      try {
        const sonuclar = await Promise.all(clusterYillar.map(y =>
          authFetch(`${API}/dashboard/cluster-detay?yil=${y}`).then(r => r.json())
        ));
        const birlesik = {};
        clusterYillar.forEach((y, i) => {
          (Array.isArray(sonuclar[i]) ? sonuclar[i] : []).forEach(cl => {
            if (!birlesik[cl.cluster]) birlesik[cl.cluster] = {};
            birlesik[cl.cluster][y] = cl.kesinti_sayisi;
          });
        });
        setClusterYillikVeri(birlesik);
      } catch (e) { console.error(e); }
    })();
  }, [clusterYillar, aktifSekme]);

  // Üst Kategori (revize "Cluster Dağılımı" kolonu) — yılların karşılaştırmalı kesinti
  // sayısı grafiği; seçili yıllar (clusterYillar), çeyrek (Q) ve cluster filtresine göre güncellenir.
  useEffect(() => {
    if (aktifSekme !== "cluster") return;
    (async () => {
      try {
        const clusterParam = ustKategoriCluster !== "TUMU" ? `&cluster=${encodeURIComponent(ustKategoriCluster)}` : "";
        const d = await authFetch(`${API}/dashboard/ust-kategori-yillik?yillar=${clusterYillar.join(',')}&ceyrek=${ustKategoriCeyrek.join(',') || 0}${clusterParam}`).then(r => r.json());
        setUstKategoriYillikVeri(d);
      } catch (e) { console.error(e); }
    })();
  }, [clusterYillar, ustKategoriCeyrek, ustKategoriCluster, aktifSekme]);

  // Üst Kategori — 3G DATA oran tablosu; aktif yıl, çeyrek (Q) ve cluster filtresine göre güncellenir.
  useEffect(() => {
    if (aktifSekme !== "cluster") return;
    (async () => {
      try {
        const clusterParam = ustKategoriCluster !== "TUMU" ? `&cluster=${encodeURIComponent(ustKategoriCluster)}` : "";
        const d = await authFetch(`${API}/dashboard/ust-kategori-3g-oran?yil=${aktifYil}&ceyrek=${ustKategoriCeyrek.join(',') || 0}${clusterParam}`).then(r => r.json());
        setUstKategoriOranVeri(d);
      } catch (e) { console.error(e); }
    })();
  }, [aktifYil, ustKategoriCeyrek, ustKategoriCluster, aktifSekme]);

  useEffect(() => {
    if (aktifSekme !== "genel") return;
    (async () => {
      try {
        const ceyrekParam = etkiCeyrek !== "TUMU" ? `&ceyrek=${etkiCeyrek}` : "";
        const [e, o] = await Promise.all([
          authFetch(`${API}/dashboard/etki-analiz?yil=${aktifYil}${ceyrekParam}`).then(r => r.json()),
          authFetch(`${API}/dashboard/ozet-format?yil=${aktifYil}${ceyrekParam}`).then(r => r.json()),
        ]);
        setEtkiAnalizVeri(e);
        setOzetFormatVeri(o);
      } catch (e) { console.error(e); }
    })();
  }, [aktifYil, etkiCeyrek, aktifSekme]);
  // Dağılım Analizi ayrı yüklenir: 3G/4G seçimi Etki Analizi ve Özet Format'ı yeniden çekmez
  useEffect(() => {
    if (aktifSekme !== "genel") return;
    const ceyrekParam = etkiCeyrek !== "TUMU" ? `&ceyrek=${etkiCeyrek}` : "";
    setDagilimAnaliziVeri(null);
    authFetch(`${API}/dashboard/dagilim-analizi?yil=${aktifYil}${ceyrekParam}&teknoloji=${dagilimTek}`).then(r => r.json())
      .then(setDagilimAnaliziVeri).catch(e => console.error(e));
  }, [aktifYil, etkiCeyrek, aktifSekme, dagilimTek]); // eslint-disable-line react-hooks/exhaustive-deps

  // Cluster Analizi haritasında seçili il(ler)in ilçe bazlı Reason Dağılımı
  useEffect(() => {
    if (aktifSekme !== "cluster" || seciliIller.length === 0) { setIlceReasonVeri({}); return; }
    (async () => {
      try {
        const ayParam = seciliAylar.length ? `&ay=${encodeURIComponent(seciliAylar.join(','))}` : "";
        const sonuclar = await Promise.all(seciliIller.map(il =>
          authFetch(`${API}/dashboard/il-ilce-reason?il=${il}&yil=${aktifYil}${ayParam}`).then(r => r.json())
        ));
        const birlesik = {};
        seciliIller.forEach((il, i) => { birlesik[il] = Array.isArray(sonuclar[i]) ? sonuclar[i] : []; });
        setIlceReasonVeri(birlesik);
      } catch (e) { console.error(e); }
    })();
  }, [seciliIller, aktifYil, seciliAylar, aktifSekme]);

  // İl seçimi değiştiğinde, artık haritada görünmeyen bir ile ait ilçe seçimleri de temizlenir.
  useEffect(() => {
    setSeciliIlceler([]);
  }, [seciliIller]);

const ekipmanDagilimiGetir = async (altKirilim) => {
  setEkipmanModal({ altKirilim, veri: null });
  try {
    const ceyrekParam = etkiCeyrek !== "TUMU" ? `&ceyrek=${etkiCeyrek}` : "";
    const d = await authFetch(`${API}/dashboard/ekipman-dagilimi?alt_kirilim=${encodeURIComponent(altKirilim)}&yil=${aktifYil}${ceyrekParam}`).then(r => r.json());
    setEkipmanModal({ altKirilim, veri: d });
  } catch (e) { console.error(e); setEkipmanModal({ altKirilim, veri: { satirlar: [], toplam_adet: 0 } }); }
};
const clusterReasonDetayGetir = async (cluster, reason) => {
  setClusterReasonModal({ cluster, reason, veri: null });
  try {
    const ayParam = seciliAylar.length ? `&ay=${encodeURIComponent(seciliAylar.join(','))}` : '';
    const d = await authFetch(`${API}/dashboard/cluster-reason-detay?cluster=${encodeURIComponent(cluster)}&reason=${encodeURIComponent(reason)}&yil=${aktifYil}${ayParam}`).then(r => r.json());
    setClusterReasonModal({ cluster, reason, veri: Array.isArray(d) ? d : [] });
  } catch (e) { console.error(e); setClusterReasonModal({ cluster, reason, veri: [] }); }
};
const clusterReasonIndir = async () => {
  if (!clusterReasonModal) return;
  try {
    const ayParam = seciliAylar.length ? `&ay=${encodeURIComponent(seciliAylar.join(','))}` : '';
    const url = `${API}/dashboard/cluster-reason-detay-indir?cluster=${encodeURIComponent(clusterReasonModal.cluster)}&reason=${encodeURIComponent(clusterReasonModal.reason)}&yil=${aktifYil}${ayParam}`;
    const res = await authFetch(url);
    const blob = await res.blob();
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `${clusterReasonModal.cluster}_${clusterReasonModal.reason}.xlsx`;
    link.click();
  } catch (e) { console.error(e); }
};
const clusterAltKirilimGetir = async (cluster) => {
  setClusterAltKirilimModal({ cluster, veri: null });
  try {
    const d = await authFetch(`${API}/dashboard/cluster-yillik-alt-kirilim?cluster=${encodeURIComponent(cluster)}&yillar=${clusterYillar.join(',')}`).then(r => r.json());
    setClusterAltKirilimModal({ cluster, veri: d });
  } catch (e) { console.error(e); setClusterAltKirilimModal({ cluster, veri: {} }); }
};

// Cluster Analizi haritasında birden fazla ilçe seçildiğinde (örn. A-Kuzey + A-Sahil),
// bu ilçelerdeki bir koda (reason) tıklanınca o kod + seçili ilçeler için en çok
// kesintisi olan ilk 5 sahayı açılır pencerede gösterir.
const ilceKodTopSahalarGetir = async (reason) => {
  setIlceKodModal({ reason, veri: null });
  try {
    const ayParam = seciliAylar.length ? `&ay=${encodeURIComponent(seciliAylar.join(','))}` : '';
    const d = await authFetch(`${API}/dashboard/ilce-reason-top-sahalar?ilceler=${encodeURIComponent(seciliIlceler.join(','))}&reason=${encodeURIComponent(reason)}&yil=${aktifYil}${ayParam}`).then(r => r.json());
    // Backend artık { ilce: [top3 saha] } şeklinde obje dönüyor (dizi değil).
    setIlceKodModal({ reason, veri: (d && typeof d === 'object' && !Array.isArray(d)) ? d : {} });
  } catch (e) { console.error(e); setIlceKodModal({ reason, veri: {} }); }
};

  const ilceDetayGetir = async (ilce, ilceOrijinal, ay = null) => {
    setSeciliIlce(ilce);
    setSeciliAyIlceDetay(ay);
    setSeciliSaha(null);
    setSeciliReasonDash(null);
    setSeciliMudahaleSaha(null);
    try {
      const ayParam = ay ? `&ay=${encodeURIComponent(ay)}` : "";
      const d = await authFetch(
        `${API}/dashboard/ilce-detay?ilce=${encodeURIComponent(ilceOrijinal)}&yil=${aktifYil}${ayParam}`
      ).then(r => r.json());
      setIlceDetay(d);
    } catch (e) { console.error(e); }
  };

  const clusterRaporuGetir = async () => {
    if (clusterRaporAcik) { setClusterRaporAcik(false); return; }
    setClusterRaporAcik(true);
    setClusterRaporYukleniyor(true);
    try {
      const d = await authFetch(`${API}/dashboard/cluster-tekrarli-sahalar`).then(r => r.json());
      setClusterRaporVeri(Array.isArray(d) ? d : []);
    } catch (e) { console.error(e); setClusterRaporVeri([]); }
    setClusterRaporYukleniyor(false);
  };

  const arizaKaydet = async (site_id, cluster) => {
    if (!arizaMetni.trim()) return;
    setArizaKaydediliyor(true);
    try {
      const url = arizaDuzenleId
        ? `${API}/cluster/ariza-guncelle/${arizaDuzenleId}`
        : `${API}/cluster/ariza-ekle`;
      const sonuc = await authFetch(url, {
        method: arizaDuzenleId ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ site_id, cluster, not_metni: arizaMetni }),
      }).then(r => r.json());
      if (!sonuc || sonuc.basarili !== true) {
        alert("Kaydedilemedi: " + (sonuc?.hata || sonuc?.detail || "yetkiniz olmayabilir"));
        setArizaKaydediliyor(false);
        return;
      }
      setClusterRaporVeri(prev => prev.map(r => r.site_id !== site_id ? r : {
        ...r,
        son_ariza_notu: arizaDuzenleId
          ? { ...r.son_ariza_notu, not_metni: arizaMetni }
          : { id: sonuc.id, not_metni: arizaMetni, ekleyen: sonuc.ekleyen, tarih: sonuc.tarih },
      }));
      setArizaMetni("");
      setArizaAcikSite(null);
      setArizaDuzenleId(null);
    } catch (e) { console.error(e); alert("Kaydedilemedi: bağlantı hatası"); }
    setArizaKaydediliyor(false);
  };

  const arizaGecmisGetir = async (site_id) => {
    setArizaGecmisModal({ site_id, veri: null });
    try {
      const d = await authFetch(`${API}/cluster/ariza-gecmis?site_id=${encodeURIComponent(site_id)}`).then(r => r.json());
      setArizaGecmisModal({ site_id, veri: Array.isArray(d) ? d : [] });
    } catch (e) { console.error(e); setArizaGecmisModal({ site_id, veri: [] }); }
  };

  const arizaSil = async (not_id, site_id) => {
    if (!window.confirm("Bu notu silmek istediğinize emin misiniz?")) return;
    try {
      const sonuc = await authFetch(`${API}/cluster/ariza-sil/${not_id}`, { method: "DELETE" }).then(r => r.json());
      if (!sonuc || sonuc.basarili !== true) {
        alert("Silinemedi: " + (sonuc?.hata || "yetkiniz olmayabilir"));
        return;
      }
      setClusterRaporVeri(prev => prev.map(r => r.site_id !== site_id ? r : { ...r, son_ariza_notu: sonuc.son_ariza_notu || null }));
      if (arizaGecmisModal && arizaGecmisModal.site_id === site_id) {
        arizaGecmisGetir(site_id);
      }
    } catch (e) { console.error(e); alert("Silinemedi: bağlantı hatası"); }
  };

  const aySecimYap = async (ay) => {
   // çoklu ay seçimi: tıklanan ay listede varsa çıkar, yoksa ekle
   const yeniAylar = seciliAylar.includes(ay) ? seciliAylar.filter(a => a !== ay) : [...seciliAylar, ay];
   setSeciliAylar(yeniAylar);
    try {
      const url = yeniAylar.length
        ? `${API}/dashboard/cluster-ay-detay?yil=${aktifYil}&ay=${encodeURIComponent(yeniAylar.join(','))}`
        : `${API}/dashboard/cluster-ay-detay?yil=${aktifYil}`;
      const d = await authFetch(url).then(r => r.json());
      setClusterAyDetay(Array.isArray(d) ? d : []);
    } catch (e) { console.error(e); }
 };

 const aySecimYapGenel = async (ayAdi, yil) => {
  if (seciliAyGenel === ayAdi) {
    setSeciliAyGenel(null);
    setAyDetay(null);
    return;
  }
  setSeciliAyGenel(ayAdi);
  try {
    const d = await authFetch(`${API}/dashboard/ay-detay?ay=${encodeURIComponent(ayAdi)}&yil=${yil}`).then(r => r.json());
    setAyDetay(d);
  } catch (e) { console.error(e); }
 };

 const ilSecimYap = async (il) => {
  const istekNo = ++ilIstekRef.current; // art arda çağrılarda yalnız son isteğin sonucu yazılır
  setSeciliIl(il);
  setSeciliIlce(null);
  setIlceDetay(null);
  setSeciliAyIlce(null);
  try {
    const url = il === "TUMU"
      ? `${API}/dashboard/il-ozet?yil=${aktifYil}`
      : `${API}/dashboard/il-ozet?yil=${aktifYil}&il=${il}`;
    const d = await authFetch(url).then(r => r.json());
    if (istekNo !== ilIstekRef.current) return;
    setIlOzet(d);
  } catch (e) { console.error(e); }
};

const aySecimYapIlce = async (ay) => {
  const yeniAy = seciliAyIlce === ay ? null : ay;
  setSeciliAyIlce(yeniAy);
  try {
    const il = seciliIl && seciliIl !== "TUMU" ? `&il=${seciliIl}` : "";
    const url = yeniAy
      ? `${API}/dashboard/il-ozet?yil=${aktifYil}${il}&ay=${encodeURIComponent(yeniAy)}`
      : `${API}/dashboard/il-ozet?yil=${aktifYil}${il}`;
    const d = await authFetch(url).then(r => r.json());
    setIlOzet(d);
  } catch (e) { console.error(e); }
};

  if (yukleniyor) return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: 200, color: "#94A3B8" }}>
      Yükleniyor...
    </div>
  );

  const yilOzet = ozet?.[String(aktifYil)];
  const karsiYil = ozet?.[String(aktifYil - 1)];  // bir önceki yıl

  // İl filtresi
  const iller = ["TUMU", ...ILLER];

  // IL_CLUSTER: config.js

  const filtreliIlceler = ilceFiltreIl === "TUMU"
  ? ilceler
  : ilceler.filter(i => i.il === ilceFiltreIl && i.cluster === IL_CLUSTER[ilceFiltreIl]);

  // (eski ilçe listesi çubuk ölçeği DashIlce içinde hesaplanıyor)

  // Seçili ilçelerin (çoklu seçim) kod/reason dağılım karşılaştırması: { reason: { ilce: adet } }
  const ilceKarsilastirmaVerisi = (() => {
    if (seciliIlceler.length < 2) return null;
    const sonuc = {};
    Object.values(ilceReasonVeri).flat().forEach(ic => {
      if (!seciliIlceler.includes(ic.ilce)) return;
      Object.entries(ic.reason_dagilimi || {}).forEach(([reason, adet]) => {
        if (!sonuc[reason]) sonuc[reason] = {};
        sonuc[reason][ic.ilce] = (sonuc[reason][ic.ilce] || 0) + adet;
      });
    });
    return sonuc;
  })();

  return (
    <div style={{ fontFamily: "Inter, system-ui, sans-serif", marginTop: 24 }}>

      {hedefBilgi && (
        <div style={{ display: "flex", alignItems: "center", gap: 10, background: "#EFF6FF", border: "1px solid #BFDBFE", color: "#1E3A8A",
          borderRadius: 8, padding: "8px 12px", fontSize: 12, marginBottom: 14 }}>
          <span>📍 <b>{hedefBilgi.site_id}</b> sahası için {hedefBilgi.il} ili ve <b>{hedefBilgi.ilce}</b> ilçesi gösteriliyor. Saha, ilçenin en çok kesinti yaşayan sahaları arasındaysa listede vurgulanır.</span>
          <button onClick={() => setHedefBilgi(null)} aria-label="Bilgiyi kapat" style={{ marginLeft: "auto", border: "none", background: "transparent", cursor: "pointer", fontSize: 16, color: "#1E3A8A" }}>×</button>
        </div>
      )}

      {/* Başlık + Yıl Seçimi */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
        <div />
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
        <button type="button" onClick={() => setRaporAcik(true)}
          style={{ padding: "5px 14px", borderRadius: 6, border: "1px solid #185FA5", background: "#fff", color: "#185FA5", fontSize: 13, fontWeight: 600, cursor: "pointer" }}>📄 Haftalık rapor</button>
        <select value={aktifYil} onChange={e => setAktifYil(Number(e.target.value))}
          style={{ padding: "5px 14px", borderRadius: 6, border: "1px solid #E2E8F0", cursor: "pointer",
            fontSize: 13, background: "#185FA5", color: "#fff", fontWeight: 600 }}>
          {yilSecenekleri.map(y => <option key={y} value={y}>{y}</option>)}
        </select>
        </div>
      </div>
      {raporAcik && <HaftalikRapor onKapat={() => setRaporAcik(false)} />}

      {/* Sekmeler */}
      <div role="group" style={{ display: "inline-flex", gap: 2, padding: 3, background: "#E8ECF2", borderRadius: 9, marginBottom: 20 }}>
        {[["genel","Genel Bakış"], ["ilce","İlçe Analizi"], ["cluster","Cluster Analizi"]].map(([id, label]) => (
          <button key={id} onClick={() => setAktifSekme(id)}
            style={{ height: 34, padding: "0 16px", border: 0, borderRadius: 7,
              background: aktifSekme === id ? "#fff" : "transparent", cursor: "pointer", fontSize: 13, fontWeight: 600,
              boxShadow: aktifSekme === id ? "0 1px 2px rgba(15,23,42,.12)" : "none",
              color: aktifSekme === id ? "#0F172A" : "#556070" }}>
            {label}
          </button>
        ))}
      </div>

      {/* GENEL BAKIŞ */}
      {aktifSekme === "genel" && yilOzet && (
        <div>
          {/* KPI Kartları */}
          {(() => {
            const yuz = (n, o) => (o ? Math.round(((n - o) / o) * 1000) / 10 : null);
            const ch = (d, tersIyi = true) => d == null ? [null] : [`${d > 0 ? "+" : d < 0 ? "−" : "±"}%${Math.abs(d).toLocaleString("tr-TR")}`, (tersIyi ? d <= 0 : d >= 0) ? "ok" : "warn"];
            const [c1, t1] = seciliAyGenel ? [null] : ch(yuz(yilOzet.toplam_kesinti, karsiYil?.toplam_kesinti));
            const [c2, t2] = ch(yuz(yilOzet.tekil_saha, karsiYil?.tekil_saha));
            const [c3, t3] = ch(yuz(yilOzet.toplam_sure, karsiYil?.toplam_sure));
            const dO = karsiYil?.ort_sure != null ? Math.round((yilOzet.ort_sure - karsiYil.ort_sure) * 100) / 100 : null;
            return (
              <Tiles>
                <Tile etiket="Kesinti" deger={(ayDetay || yilOzet).toplam_kesinti.toLocaleString("tr-TR")}
                  baglam={seciliAyGenel ? `${seciliAyGenel} · Tümü: ${yilOzet.toplam_kesinti.toLocaleString("tr-TR")}` : karsiYil ? `${aktifYil - 1}: ${karsiYil.toplam_kesinti.toLocaleString("tr-TR")}` : ""} chip={c1} chipTur={t1} />
                <Tile etiket="Tekil saha" deger={yilOzet.tekil_saha.toLocaleString("tr-TR")} baglam={karsiYil ? `${aktifYil - 1}: ${karsiYil.tekil_saha.toLocaleString("tr-TR")}` : "En az bir kez kesilen saha"} chip={c2} chipTur={t2} />
                <Tile etiket="Toplam süre" deger={yilOzet.toplam_sure.toLocaleString("tr-TR")} birim="saat" baglam={karsiYil ? `${aktifYil - 1}: ${karsiYil.toplam_sure.toLocaleString("tr-TR")} sa` : ""} chip={c3} chipTur={t3} />
                <Tile etiket="Ort. kesinti süresi" deger={String(yilOzet.ort_sure).replace(".", ",")} birim="saat" baglam={karsiYil ? `${aktifYil - 1}: ${String(karsiYil.ort_sure).replace(".", ",")} sa` : ""}
                  chip={dO == null ? null : `${dO > 0 ? "+" : dO < 0 ? "−" : "±"}${Math.abs(dO).toFixed(2).replace(".", ",")}`} chipTur={dO > 0 ? "warn" : "ok"} />
              </Tiles>
            );
          })()}

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginBottom: 16 }}>
            {/* Reason Dağılımı */}
            <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "16px 20px" }}>
              <div style={{ fontWeight: 500, fontSize: 13, marginBottom: 12, color: "#374151" }}>Reason Dağılımı</div>
              <ReasonBar data={(ayDetay || yilOzet).reason_dagilimi} />
            </div>

            {/* Aylık Trend */}
            <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "16px 20px" }}>
              <div style={{ fontWeight: 500, fontSize: 13, marginBottom: 4, color: "#374151" }}>
                Aylık Trend
                {seciliAyGenel && (
                  <span style={{ fontSize: 11, color: "#185FA5", marginLeft: 8 }}>
                    {seciliAyGenel} seçili — tıkla sıfırla
                  </span>
                )}
              </div>
              <div style={{ display: "flex", alignItems: "flex-end", gap: 4, height: 120, paddingTop: 8 }}>
                  {Object.entries(yilOzet.aylik_trend).map(([ay, adet]) => {
                   const max = Math.max(...Object.values(yilOzet.aylik_trend));
                   const secili = seciliAyGenel === ay;
                   return (
                    <div key={ay} onClick={() => aySecimYapGenel(ay, aktifYil)}
                      style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 4, cursor: "pointer" }}>
                      <div style={{ fontSize: 9, color: secili ? "#185FA5" : "#94A3B8", fontWeight: secili ? 700 : 400 }}>{adet}</div>
                      <div style={{
                        width: "100%", borderRadius: "2px 2px 0 0",
                        height: `${max > 0 ? (adet / max) * 88 : 0}px`,
                        background: secili ? "#185FA5" : "#B5D4F4",
                        minHeight: 2, transition: "all 0.2s",
                        outline: secili ? "2px solid #185FA5" : "none"
                      }} />
                      <div style={{ fontSize: 9, color: secili ? "#185FA5" : "#94A3B8", fontWeight: secili ? 700 : 400 }}>
                        {ay.substring(0, 3)}
                      </div>
                    </div>
                   );
                  })}
              </div>
            </div>
          </div>

          {/* Cluster Dağılımı */}
          <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "16px 20px" }}>
            <div style={{ fontWeight: 500, fontSize: 13, marginBottom: 12, color: "#374151" }}>Cluster Dağılımı</div>
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {Object.entries((ayDetay || yilOzet).cluster_dagilimi).sort((a, b) => b[1] - a[1]).map(([cluster, adet]) => {
                const max = Math.max(...Object.values(yilOzet.cluster_dagilimi));
                const karsiAdet = karsiYil?.cluster_dagilimi?.[cluster] || 0;
                const fark = adet - karsiAdet;
                return (
                  <div key={cluster} style={{ display: "flex", alignItems: "center", gap: 10 }}>
                    <div style={{ width: 140, fontSize: 12, fontWeight: 500, color: CLUSTER_RENK[cluster] || "#333" }}>{cluster}</div>
                    <MiniBar value={adet} max={max} color={CLUSTER_RENK[cluster] || "#888"} />
                    <div style={{ width: 50, fontSize: 12, fontWeight: 600, textAlign: "right" }}>{adet.toLocaleString("tr-TR")}</div>
                    {karsiYil && (
                      <div style={{ width: 50, fontSize: 11, textAlign: "right",
                        color: fark > 0 ? "#E24B4A" : "#1D9E75",
                        background: fark > 0 ? "#FCEBEB" : "#EAF3DE",
                        padding: "1px 6px", borderRadius: 4 }}>
                        {fark > 0 ? `+${fark}` : fark}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

        </div>
      )}

      {/* İLÇE ANALİZİ */}
      {aktifSekme === "ilce" && (
  <div>
    {/* Taslak: İl karşılaştırma + İlçe karşılaştırma; ilçeye tıklayınca aşağıda ilçe detayı */}
    <div style={{ display: "flex", gap: 18, flexWrap: "wrap", alignItems: "stretch", marginBottom: 18 }}>
      <IlKarsilastirma yil={aktifYil} seciliIl={ilceFiltreIl}
        onIlSec={(il) => { setIlceFiltreIl(il); ilSecimYap(il); }} />
      <IlceKarsilastirma yil={aktifYil} ilceler={filtreliIlceler} seciliIl={ilceFiltreIl} seciliIlce={seciliIlce}
        onIlceSec={(ilce) => {
          ilceDetayGetir(ilce.ilce, ilce.ilce.includes('(') ? ilce.ilce.split(' (')[0] : ilce.ilce);
          setTimeout(() => document.getElementById("ilce-detay-panel")?.scrollIntoView({ behavior: "smooth", block: "start" }), 300);
        }} />
    </div>

    {/* İl Özeti veya İlçe Detayı */}
    <div id="ilce-detay-panel" style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "18px 20px", scrollMarginTop: 90 }}>
      {!ilOzet && !ilceDetay ? (
        <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: 120, color: "#94A3B8", fontSize: 13 }}>
          İl özeti için soldan bir il, ilçe detayı için tablodan bir ilçe seçin
        </div>
      ) : ilceDetay ? (
        <div>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
            <div style={{ fontWeight: 600, fontSize: 15, color: "#185FA5" }}>{ilceDetay.ilce}</div>
            <button onClick={() => { setIlceDetay(null); setSeciliIlce(null); }}
              style={{ fontSize: 11, color: "#64748B", border: "1px solid #E2E8F0", borderRadius: 4, padding: "2px 8px", cursor: "pointer", background: "#fff" }}>
              ← İl Geneline Dön
            </button>
          </div>
          <div style={{ fontSize: 11, color: "#94A3B8", marginBottom: 12 }}>
            {aktifYil} · {ilceDetay.toplam_kesinti} kesinti · {ilceDetay.tekil_saha} saha · {ilceDetay.toplam_sure} sa
          </div>
          <div style={{ fontWeight: 500, fontSize: 12, marginBottom: 8, color: "#374151" }}>Reason Dağılımı</div>
          <ReasonBar data={ilceDetay.reason_dagilimi}
            onSelect={r => setSeciliReasonDash(seciliReasonDash === r ? null : r)} secili={seciliReasonDash} />
          {seciliReasonDash && ilceDetay.reason_top_sahalar?.[seciliReasonDash] && (
            <div style={{ marginTop: 8, marginBottom: 4, padding: "8px 10px", background: "#fff", border: "1px solid #E2E8F0", borderRadius: 6 }}>
              <div style={{ fontSize: 11, fontWeight: 500, color: "#374151", marginBottom: 6 }}>
                {seciliReasonDash} — En Çok Kesinti Yaşayan İlk 5 Saha
              </div>
              {ilceDetay.reason_top_sahalar[seciliReasonDash].map(s => (
                <div key={s.site_id} style={{ display: "flex", gap: 8, fontSize: 12, padding: "2px 0" }}>
                  <span style={{ flex: 1, fontWeight: 500 }}>{s.site_id}</span>
                  <span style={{ color: "#64748B" }}>{s.kesinti_sayisi} kesinti</span>
                  <span style={{ color: "#94A3B8" }}>{Math.round(s.toplam_sure)} sa</span>
                </div>
              ))}
            </div>
          )}
          <div style={{ fontWeight: 500, fontSize: 12, margin: "14px 0 6px", color: "#374151" }}>
            Aylık Trend
            {seciliAyIlceDetay && (
              <span style={{ color: "#185FA5", marginLeft: 6, fontSize: 11 }}>
                ({seciliAyIlceDetay} — tıkla sıfırla)
              </span>
            )}
          </div>
          <div style={{ display: "flex", alignItems: "flex-end", gap: 4, height: 80, paddingTop: 8 }}>
            {Object.entries(ilceDetay?.aylik_trend || {}).map(([ay, adet]) => {
              const max = Math.max(...Object.values(ilceDetay?.aylik_trend || {1:1}));
              const secili = seciliAyIlceDetay === ay;
              const ilceOrijinal = ilceDetay.ilce.includes('(') ? ilceDetay.ilce.split(' (')[0] : ilceDetay.ilce;
              return (
                <div key={ay} onClick={() => ilceDetayGetir(seciliIlce, ilceOrijinal, secili ? null : ay)}
                  style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 4, cursor: "pointer" }}>
                  <div style={{ fontSize: 9, color: secili ? "#185FA5" : "#94A3B8", fontWeight: secili ? 700 : 400 }}>{adet}</div>
                  <div style={{
                    width: "100%", borderRadius: "2px 2px 0 0",
                    height: `${max > 0 ? (adet / max) * 56 : 0}px`,
                    background: secili ? "#185FA5" : "#B5D4F4", minHeight: 2
                  }} />
                  <div style={{ fontSize: 9, color: secili ? "#185FA5" : "#94A3B8", fontWeight: secili ? 700 : 400 }}>
                    {ay.substring(0,3)}
                  </div>
                </div>
              );
            })}
          </div>
          <div style={{ fontWeight: 500, fontSize: 12, margin: "14px 0 6px", color: "#374151" }}>En Çok Kesinti Yaşayan Sahalar</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            {ilceDetay.saha_listesi?.slice(0, 8).map(s => (
              <div key={s.site_id}>
                <div onClick={() => setSeciliSaha(seciliSaha === s.site_id ? null : s.site_id)}
                  style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 12, padding: "4px 0", borderBottom: "1px solid #F1F5F9", cursor: "pointer" }}>
                  <span style={{ flex: 1, fontWeight: 500, color: seciliSaha === s.site_id ? "#185FA5" : "inherit" }}>{s.site_id}</span>
                  <span style={{ color: "#64748B" }}>{s.kesinti_sayisi} kesinti</span>
                  <span style={{ color: "#94A3B8" }}>{s.toplam_sure} sa</span>
                </div>
                {seciliSaha === s.site_id && (
                  <div style={{ padding: "8px 4px", background: "#F1F5F9", borderRadius: 6, marginBottom: 4 }}>
                    <div style={{ fontSize: 11, fontWeight: 500, color: "#64748B", marginBottom: 6 }}>Alt Kırılım</div>
                    <ReasonBar data={s.alt_kirilim_dagilimi} />
                  </div>
                )}
              </div>
            ))}
          </div>

          <div style={{ fontWeight: 500, fontSize: 12, margin: "14px 0 6px", color: "#374151" }}>Müdahale Süresi En Çok Olan Sahalar</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            {ilceDetay.mudahale_top_sahalar?.slice(0, 8).map(s => (
              <div key={s.site_id}>
                <div onClick={() => setSeciliMudahaleSaha(seciliMudahaleSaha === s.site_id ? null : s.site_id)}
                  style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 12, padding: "4px 0", borderBottom: "1px solid #F1F5F9", cursor: "pointer" }}>
                  <span style={{ flex: 1, fontWeight: 500, color: seciliMudahaleSaha === s.site_id ? "#185FA5" : "inherit" }}>{s.site_id}</span>
                  <span style={{ color: "#64748B" }}>{s.kesinti_sayisi} kesinti</span>
                  <span style={{ color: "#94A3B8" }}>{s.mudahale_saat} sa müdahale</span>
                </div>
                {seciliMudahaleSaha === s.site_id && (
                  <div style={{ padding: "8px 4px", background: "#F1F5F9", borderRadius: 6, marginBottom: 4 }}>
                    <div style={{ fontSize: 11, fontWeight: 500, color: "#64748B", marginBottom: 6 }}>Alt Kırılım</div>
                    <ReasonBar data={s.alt_kirilim_dagilimi} />
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      ) : ilOzet ? (
        <div>
          <div style={{ fontWeight: 600, fontSize: 15, color: "#185FA5", marginBottom: 4 }}>
            {ilOzet.il === "TUMU" ? "Tüm Bölge" : ilOzet.il}
            {seciliAyIlce && <span style={{ fontSize: 12, color: "#64748B", marginLeft: 8 }}>— {seciliAyIlce}</span>}
          </div>
          <div style={{ fontSize: 11, color: "#94A3B8", marginBottom: 12 }}>
            {ilOzet.toplam_kesinti} kesinti · {ilOzet.tekil_saha} saha · {ilOzet.toplam_sure} sa
          </div>
          <div style={{ fontWeight: 500, fontSize: 12, marginBottom: 8, color: "#374151" }}>Reason Dağılımı</div>
          <ReasonBar data={ilOzet.reason_dagilimi} />
          <div style={{ fontWeight: 500, fontSize: 12, margin: "14px 0 6px", color: "#374151" }}>
            Aylık Trend
            {seciliAyIlceDetay && (<span style={{ color: "#185FA5", marginLeft: 6, fontSize: 11 }}> ({seciliAyIlceDetay} — tıkla sıfırla) </span>
            )}
          </div>
          <div style={{ display: "flex", alignItems: "flex-end", gap: 4, height: 80, paddingTop: 8 }}>
            {Object.entries(ilOzet.aylik_trend || {}).map(([ay, adet]) => {
              const vals = Object.values(ilOzet.aylik_trend || {});
              const max = vals.length > 0 ? Math.max(...vals) : 1;
              const secili = seciliAyIlce === ay;

              return (
                <div key={ay} onClick={() => aySecimYapIlce(ay)}
                  style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 4, cursor: "pointer" }}>
                  <div style={{ fontSize: 9, color: secili ? "#185FA5" : "#94A3B8", fontWeight: secili ? 700 : 400 }}>{adet}</div>
                  <div style={{
                    width: "100%", borderRadius: "2px 2px 0 0",
                    height: `${max > 0 ? (adet / max) * 56 : 0}px`,
                    background: secili ? "#185FA5" : "#B5D4F4", minHeight: 2
                  }} />
                  <div style={{ fontSize: 9, color: secili ? "#185FA5" : "#94A3B8", fontWeight: secili ? 700 : 400 }}>
                    {ay.substring(0,3)}
                  </div>
                </div>
              );
            })}
          </div>
          <div style={{ fontWeight: 500, fontSize: 12, margin: "14px 0 6px", color: "#374151" }}>En Yoğun İlçeler</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            {Object.entries(ilOzet.ilce_dagilimi || {}).map(([ilce, adet]) => {
              const max = Math.max(...Object.values(ilOzet.ilce_dagilimi));
              return (
                <div key={ilce} style={{ display: "flex", alignItems: "center", gap: 8,
                  padding: "4px 6px", borderRadius: 4, cursor: "pointer",
                  background: seciliIlce === ilce ? "#EBF3FF" : "transparent" }}
                  onClick={() => ilceDetayGetir(ilce, ilce)}>
                  <div style={{ width: 80, fontSize: 11, color: "#475569" }}>{ilce}</div>
                  <MiniBar value={adet} max={max} color="#185FA5" />
                  <div style={{ fontSize: 11, fontWeight: 500, width: 32, textAlign: "right" }}>{adet}</div>
                </div>
              );
            })}
          </div>
        </div>
      ) : null}
    </div>
  </div>
)}

{/* CLUSTER ANALİZİ */}
{aktifSekme === "cluster" && (
  <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>

    {/* Üst Kategori Dağılımı — revizedeki "Cluster Dağılımı" kolonu kategorilerine göre:
        sol tabloda Q+yıl filtreli 3G DATA oran dağılımı, sağda yılların (2025-2026-2027...)
        Q filtreli kesinti sayısı karşılaştırma grafiği (A_1 Availability Analizi PNG'sindeki
        KATEGORİ/3G DATA tablosu + Enerji Data Kaybı/BRS 1 Elektrik Kesinti İş Emri grafiklerinin
        TEK grafikte birleştirilmiş hali). */}
    <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "16px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10, flexWrap: "wrap", gap: 8 }}>
        <div style={{ fontWeight: 600, fontSize: 14, color: "#0F172A" }}>Üst Kategori Dağılımı</div>
        <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <select value={ustKategoriCluster} onChange={e => setUstKategoriCluster(e.target.value)}
            style={{ padding: "4px 10px", borderRadius: 6, border: "1px solid #E2E8F0", cursor: "pointer", fontSize: 11, background: "#fff", color: "#374151" }}>
            <option value="TUMU">Tüm Clusterlar</option>
            {(ustKategoriOranVeri?.clusterlar || ustKategoriYillikVeri?.clusterlar || []).map(cl => <option key={cl} value={cl}>{cl}</option>)}
          </select>
          <div style={{ display: "flex", gap: 4 }}>
            <button onClick={() => setUstKategoriCeyrek([])}
              style={{ padding: "4px 12px", borderRadius: 99, border: "1px solid #E2E8F0", cursor: "pointer", fontSize: 11,
                background: ustKategoriCeyrek.length === 0 ? "#185FA5" : "#fff", color: ustKategoriCeyrek.length === 0 ? "#fff" : "#64748B" }}>
              Tümü
            </button>
            {/* Birden fazla Q aynı anda seçilebilir (örn Q1+Q3) - her buton kendi seçimini toggle eder. */}
            {[1, 2, 3, 4].map(v => (
              <button key={v} onClick={() => setUstKategoriCeyrek(prev => prev.includes(v) ? prev.filter(x => x !== v) : [...prev, v])}
                style={{ padding: "4px 12px", borderRadius: 99, border: "1px solid #E2E8F0", cursor: "pointer", fontSize: 11,
                  background: ustKategoriCeyrek.includes(v) ? "#185FA5" : "#fff", color: ustKategoriCeyrek.includes(v) ? "#fff" : "#64748B" }}>
                Q{v}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "260px minmax(0, 1fr)", gap: 20 }}>
        {/* Sol: Kategori — 3G DATA Oran Tablosu (seçili cluster + aktif yıl + Q filtreli) */}
        <div>
          <div style={{ fontSize: 11, color: "#94A3B8", marginBottom: 6 }}>
            {aktifYil} · {ustKategoriCluster === "TUMU" ? "Tüm Clusterlar" : ustKategoriCluster} · Kategori — 3G DATA Oranı
          </div>
          {!ustKategoriOranVeri ? (
            <div style={{ color: "#94A3B8", fontSize: 12 }}>Yükleniyor...</div>
          ) : ustKategoriOranVeri.hata ? (
            <div style={{ color: "#9B1C1C", fontSize: 12 }}>Hata: {ustKategoriOranVeri.hata}</div>
          ) : !ustKategoriOranVeri.satirlar || ustKategoriOranVeri.satirlar.length === 0 ? (
            <div style={{ color: "#94A3B8", fontSize: 12 }}>Veri bulunamadı</div>
          ) : (
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 11 }}>
              <thead>
                <tr style={{ background: "#185FA5" }}>
                  <th style={{ ...TABLO_BASLIK_STIL, textAlign: "left", borderRadius: "6px 0 0 0" }}>Kategori</th>
                  <th style={{ ...TABLO_BASLIK_STIL, borderRadius: "0 6px 0 0" }}>3G DATA</th>
                </tr>
              </thead>
              <tbody>
                {ustKategoriOranVeri.satirlar.map((s, i) => (
                  <tr key={s.kategori} style={{ background: i % 2 === 0 ? "#fff" : "#F1F5F9" }}>
                    <td style={{ padding: "4px 8px", color: "#374151" }}>{s.kategori}</td>
                    <td style={{ padding: "4px 8px", textAlign: "right", fontWeight: 700, color: "#185FA5" }}>%{s.yuzde_3g}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        {/* Sağ: Yılların Karşılaştırması — Üst Kategori Kesinti Sayısı (yıl + Q filtreli tek grafik) */}
        <div style={{ minWidth: 0 }}>
          <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 2 }}>
            <button onClick={() => pngIndir(ustKategoriRef, "Ust_Kategori_Yillik_Kesinti.png", "ustkategori")} disabled={pngIndiriliyor === "ustkategori"}
              style={{ padding: "3px 10px", background: "#fff", border: "1px solid #E2E8F0", borderRadius: 6, cursor: "pointer", fontSize: 11 }}>
              {pngIndiriliyor === "ustkategori" ? "..." : "📷 PNG"}
            </button>
          </div>
          <div ref={ustKategoriRef}>
          <div style={{ position: "relative", marginBottom: 6, minHeight: 24 }}>
            <div style={{ fontSize: 13, fontWeight: 700, color: "#334155", textAlign: "center" }}>Yıllara Göre Üst Kategori Kesinti Sayısı</div>
            <div role="group" style={{ position: "absolute", top: 0, left: 0, display: "flex", padding: 2, background: "#E8ECF2", borderRadius: 8, gap: 2 }}>
              {[["cubuk", "Çubuk"], ["dumbbell", "Dumbbell"]].map(([k, l]) => (
                <button key={k} type="button" onClick={() => setUstGorunum(k)}
                  style={{ padding: "4px 10px", border: 0, borderRadius: 6, fontSize: 11.5, fontWeight: 600, cursor: "pointer",
                    background: ustGorunum === k ? "#fff" : "transparent", color: ustGorunum === k ? "#0F172A" : "#64748B" }}>{l}</button>
              ))}
            </div>
            <div style={{ position: "absolute", top: 0, right: 0 }}>
              <button onClick={() => setClusterYilListesiAcik(!clusterYilListesiAcik)}
                style={{ padding: "5px 12px", background: "#fff", border: "1px solid #E2E8F0", borderRadius: 6, cursor: "pointer", fontSize: 12 }}>
                Yıllar: {clusterYillar.join(', ')} {clusterYilListesiAcik ? '▲' : '▼'}
              </button>
              {clusterYilListesiAcik && (
                <div style={{ position: "absolute", top: "110%", right: 0, background: "#fff", border: "1px solid #E2E8F0",
                  borderRadius: 6, boxShadow: "0 4px 12px rgba(0,0,0,0.1)", zIndex: 10, minWidth: 100 }}>
                  {(ustKategoriYillikVeri?.yillar?.length ? ustKategoriYillikVeri.yillar : [2026, 2025, 2024]).map(y => (
                    <label key={y} style={{ fontSize: 12, display: "flex", alignItems: "center", gap: 8, padding: "8px 12px", cursor: "pointer" }}>
                      <input type="checkbox" checked={clusterYillar.includes(y)}
                        onChange={e => {
                          const yeni = e.target.checked ? [...clusterYillar, y].sort((a,b)=>a-b) : clusterYillar.filter(x => x !== y);
                          setClusterYillar(yeni.length ? yeni : clusterYillar);
                        }} /> {y}
                    </label>
                  ))}
                </div>
              )}
            </div>
          </div>
          {!ustKategoriYillikVeri || !ustKategoriYillikVeri.kesinti_sayisi ? (
            <div style={{ color: "#94A3B8", fontSize: 12 }}>Yükleniyor...</div>
          ) : Object.keys(ustKategoriYillikVeri.kesinti_sayisi).length === 0 ? (
            <div style={{ color: "#94A3B8", fontSize: 12 }}>Veri bulunamadı</div>
          ) : (() => {
            // mod="kategori" (1-2 Q seçili): X ekseni üst kategoriler, her kategori altında
            // seçili Q'lar üst üste TOPLANMADAN ayrı alt-gruplar halinde (Q1, Q2...), her Q
            // grubunda yıl bazlı çubuklar.
            // mod="ceyrek" (3+ Q seçili / Tümü dahil): X ekseni seçili Q'lar, kategori ayrımı
            // olmadan toplam, her Q'da yıl bazlı çubuklar.
            if (ustGorunum === "dumbbell") return <UstKategoriDumbbell veri={ustKategoriYillikVeri} yillar={clusterYillar} renkler={YIL_RENK_PALETI} />;
            const mod = ustKategoriYillikVeri.mod || "kategori";
            const ceyrekler = ustKategoriYillikVeri.ceyrekler?.length ? ustKategoriYillikVeri.ceyrekler : [1, 2, 3, 4];

            // Çok yıl × çok Q seçilince çubuklar kart dışına taşmasın: genişlik ve aralıklar sığacak şekilde küçülür
            let bw = 24, kGap = 32, qGap = 14;
            const yilCubuklari = (yilVerisi) => (
              <div style={{ display: "flex", alignItems: "flex-end", gap: bw < 18 ? 2 : 3, height: 140 }}>
                {clusterYillar.map((y, idx) => {
                  const deger = yilVerisi[y] || 0;
                  const maxTum = mod === "ceyrek" ? maxTumCeyrek : maxTumKategori;
                  return (
                    <div key={y} style={{ display: "flex", flexDirection: "column", alignItems: "center", width: bw }}>
                      <div style={{ fontSize: bw < 16 ? 8 : 9, fontWeight: 700, color: "#374151", marginBottom: 2, whiteSpace: "nowrap" }}>{deger.toLocaleString("tr-TR")}</div>
                      <div style={{
                        width: "100%", borderRadius: "3px 3px 0 0",
                        height: `${maxTum > 0 ? (deger / maxTum) * 100 : 0}px`,
                        background: YIL_RENK_PALETI[idx % YIL_RENK_PALETI.length], minHeight: 2,
                      }} />
                    </div>
                  );
                })}
              </div>
            );

            if (mod === "ceyrek") {
              const girdiler = ceyrekler.map(q => [`Q${q}`, ustKategoriYillikVeri.kesinti_sayisi[`Q${q}`] || {}]);
              var maxTumCeyrek = Math.max(...girdiler.flatMap(([, yilVerisi]) => clusterYillar.map(y => yilVerisi[y] || 0)), 1);
              return (
                <div>
                  <div style={{ display: "flex", alignItems: "flex-end", justifyContent: "safe center", gap: 32, height: 185, paddingTop: 20, overflowX: "auto" }}>
                    {girdiler.map(([etiket, yilVerisi]) => (
                      <div key={etiket} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 6, flexShrink: 0 }}>
                        {yilCubuklari(yilVerisi)}
                        <div style={{ fontSize: 11, fontWeight: 600, color: "#374151", textAlign: "center",
                          borderTop: "1px solid #E2E8F0", paddingTop: 4, marginTop: 2 }}>{etiket}</div>
                      </div>
                    ))}
                  </div>
                  <div style={{ display: "flex", justifyContent: "center", gap: 16, marginTop: 10, borderTop: "1px solid #E2E8F0", paddingTop: 8 }}>
                    {clusterYillar.map((y, idx) => (
                      <span key={y} style={{ fontSize: 11, display: "flex", alignItems: "center", gap: 4 }}>
                        <span style={{ width: 10, height: 10, borderRadius: 2, background: YIL_RENK_PALETI[idx % YIL_RENK_PALETI.length], display: "inline-block" }} />
                        {y}
                      </span>
                    ))}
                  </div>
                </div>
              );
            }

            const kategoriler = Object.entries(ustKategoriYillikVeri.kesinti_sayisi)
              .sort((a, b) => {
                const t = qv => ceyrekler.reduce((s, q) => s + Object.values(qv[`Q${q}`] || {}).reduce((x, y) => x + y, 0), 0);
                return t(b[1]) - t(a[1]);
              });
            {
              const cubukSayisi = kategoriler.length * ceyrekler.length * clusterYillar.length;
              const bosluk = kategoriler.length * 18 + kategoriler.length * (ceyrekler.length - 1) * 6;
              bw = Math.max(10, Math.min(24, Math.floor((1000 - bosluk) / Math.max(1, cubukSayisi)) - 3));
              kGap = bw < 24 ? 18 : 32; qGap = bw < 24 ? 6 : 14;
            }
            var maxTumKategori = Math.max(
              ...kategoriler.flatMap(([, qVerisi]) => ceyrekler.flatMap(q => clusterYillar.map(y => (qVerisi[`Q${q}`] || {})[y] || 0))),
              1
            );
            return (
              <div>
                <div style={{ display: "flex", alignItems: "flex-end", justifyContent: "safe center", gap: kGap, height: 185, paddingTop: 20, overflowX: "auto" }}>
                  {kategoriler.map(([kategori, qVerisi]) => (
                    <div key={kategori} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 6, flexShrink: 0 }}>
                      <div style={{ display: "flex", alignItems: "flex-end", gap: qGap }}>
                        {ceyrekler.map(q => {
                          const yilVerisi = qVerisi[`Q${q}`] || {};
                          return (
                            <div key={q} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 3 }}>
                              {yilCubuklari(yilVerisi)}
                              <div style={{ fontSize: 9, fontWeight: 600, color: "#94A3B8" }}>Q{q}</div>
                            </div>
                          );
                        })}
                      </div>
                      <div style={{ fontSize: 10, fontWeight: 500, color: "#374151", textAlign: "center", maxWidth: 150, lineHeight: 1.2,
                        borderTop: "1px solid #E2E8F0", paddingTop: 4, marginTop: 2 }}>{kategori}</div>
                    </div>
                  ))}
                </div>
                <div style={{ display: "flex", justifyContent: "center", gap: 16, marginTop: 10, borderTop: "1px solid #E2E8F0", paddingTop: 8 }}>
                  {clusterYillar.map((y, idx) => (
                    <span key={y} style={{ fontSize: 11, display: "flex", alignItems: "center", gap: 4 }}>
                      <span style={{ width: 10, height: 10, borderRadius: 2, background: YIL_RENK_PALETI[idx % YIL_RENK_PALETI.length], display: "inline-block" }} />
                      {y}
                    </span>
                  ))}
                </div>
              </div>
            );
          })()}
          </div>
        </div>
      </div>
    </div>

    {/* Harita */}
    <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 12, padding: "16px", marginBottom: 4 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
        <div style={{ fontWeight: 600, fontSize: 14, color: "#0F172A" }}>
          İl Haritası — {seciliAylar.length ? seciliAylar.join(', ') : "Tüm Yıl"}
        </div>
        {seciliIller.length > 0 && (
          <button onClick={() => setSeciliIller([])}
            style={{ fontSize: 11, color: "#64748B", border: "1px solid #E2E8F0", borderRadius: 4, padding: "2px 8px", cursor: "pointer", background: "#fff" }}>
            Seçimi Temizle
          </button>
        )}
      </div>
      <MapContainer center={[39.95, 33.4]} zoom={7}
        style={{
          // Genel görünümde (seçim yokken) Türkiye'nin gerçek en/boy oranına (~2.4/1)
          // göre yükseklik otomatik ayarlanır — ince/uzun çerçeve yerine orantılı görünür.
          // İlçe görünümüne geçince (bir il seçilince) sabit, daha uzun bir yükseklik kullanılır.
          ...(seciliIller.length > 0 ? { height: 500 } : { aspectRatio: "4.2 / 1", minHeight: 250 }),
          width: "100%", borderRadius: 8, background: "#F1F5F9", transition: "height 0.2s",
        }}
        scrollWheelZoom={true} zoomControl={true}>

        <MapAutoFocus seciliIller={seciliIller} />
        <ZoomDinleyici onZoom={setHaritaZoom} />

        {/* Türkiye siluetini arka planda pasif/silik gösterir (sadece görsel, seçim
            yapılamaz) — maus ile uzaklaşınca ülkenin tüm şekli görünür, takip edilen
            4 il (İL-A…İL-D, şematik) bunun önünde renkli kalır. */}
        <GeoJSON
          data={TURKIYE_ARKAPLAN_GEOJSON}
          style={{ fillColor: "#E2E8F0", fillOpacity: 0.35, color: "#CBD5E1", weight: 0.75 }}
          interactive={false}
        />

        <GeoJSON
          key={seciliIller.join(",")}
          data={{
            type: "FeatureCollection",
            // Bir il seçiliyken diğer iller artık haritadan tamamen kaldırılmıyor —
            // Türkiye haritasındaki gerçek konumunda pasif/silik arka plan olarak
            // kalır, böylece seçili ilin etrafı boş görünmez.
            features: IL_GEOJSON.features || [],
          }}
          style={(feature) => {
            const il = feature.properties.il;
            const renk = CLUSTER_RENK[feature.properties.cluster] || "#185FA5";
            // Seçili ilin kendi sınırı, gerçek ilçe poligonları üzerinde sadece
            // dış çerçeve olarak kalır (ilçe renklendirmesi üstte, ayrı katmanda).
            if (seciliIller.includes(il)) {
              return { fillColor: renk, fillOpacity: 0.04, color: renk, weight: 2.5 };
            }
            if (seciliIller.length > 0) {
              // Seçili olmayan diğer iller — pasif/silik arka plan.
              return { fillColor: "#CBD5E1", fillOpacity: 0.12, color: "#E2E8F0", weight: 1 };
            }
            return { fillColor: renk, fillOpacity: 0.4, color: "#fff", weight: 1 };
          }}
          onEachFeature={(feature, layer) => {
            const il = feature.properties.il;
            const cl = clusterler.find(c => c.cluster === feature.properties.cluster);
            layer.bindTooltip(
              `<b>${feature.properties.ad}</b><br/>${cl ? cl.kesinti_sayisi.toLocaleString("tr-TR") + " kesinti" : ""}`,
              { permanent: false, direction: "top" }
            );
            layer.on("click", () => {
              setSeciliIller(prev => prev.includes(il) ? prev.filter(i => i !== il) : [...prev, il]);
            });
          }}
        />
        {/* İl isimleri — sadece hiç seçim yokken (genel Türkiye görünümünde)
            gösterilir; bir il seçilince ilçe haritasına geçilir ve il adı
            etiketleri ilçe adlarıyla karışmaması için tamamen kalkar. */}
        {seciliIller.length === 0 && IL_ETIKET_KONUM.map(il => (
          <Marker
           key={il.ad}
           position={[il.lat, il.lng]}
           icon={L.divIcon({
            className: "",
            html: `<div style="font-size:12px;font-weight:600;color:#1E293B;text-shadow:1px 1px 2px white,-1px -1px 2px white;white-space:nowrap">${il.ad}</div>`,
            iconAnchor: [20, 10],
           })}
          />
        ))}

        {/* Seçili olmayan diğer illerin ilçe sınırları — Türkiye haritasındaki
            gerçek konumunda pasif/silik arka plan olarak kalır (tıklanamaz,
            tooltip'siz), seçili ilin etrafındaki boşluğu doldurur. */}
        {seciliIller.length > 0 && [...new Set((IL_GEOJSON.features || []).map(f => f.properties.il))]
          .filter(il => !seciliIller.includes(il))
          .map(il => {
            const ilceFeaturelar = (ILCE_GEOJSON.features || []).filter(f => f.properties.il === il);
            if (ilceFeaturelar.length === 0) return null;
            return (
              <GeoJSON
                key={`arka-ilce-${il}`}
                data={{ type: "FeatureCollection", features: ilceFeaturelar }}
                style={{ fillColor: "#CBD5E1", fillOpacity: 0.12, color: "#E2E8F0", weight: 1 }}
                interactive={false}
              />
            );
          })}

        {/* Seçili il(ler)in ilçeleri — gerçek ilçe sınırları (ilceGeoJSON.js,
            geoBoundaries/OSM kaynaklı) üzerinde en çok görülen Reason'a göre
            renklendirilir; üzerine gelindiğinde (hover) o ilçenin Reason
            Dağılımı % kırılımı gösterilir. Tıklandığında ilçe çoklu seçime
            eklenir/çıkarılır (seçili ilçeler koyu kenarlıkla işaretlenir). */}
        {seciliIller.map(il => {
          const ilceVeri = ilceReasonVeri[il] || [];
          const ilceFeaturelar = (ILCE_GEOJSON.features || []).filter(f => f.properties.il === il);
          if (ilceFeaturelar.length === 0) return null;
          return (
            <GeoJSON
              key={`ilce-${il}-${ilceVeri.length}-${seciliIlceler.join(',')}`}
              data={{ type: "FeatureCollection", features: ilceFeaturelar }}
              style={(feature) => {
                const ic = ilceVeri.find(v => v.ilce === feature.properties.ilce);
                const renk = ic ? (RENKLER[ic.en_cok_reason] || "#888") : "#CBD5E1";
                const secili = seciliIlceler.includes(feature.properties.ilce);
                return { fillColor: renk, fillOpacity: ic ? 0.55 : 0.25, color: secili ? "#1E293B" : "#fff", weight: secili ? 3 : 1.5 };
              }}
              onEachFeature={(feature, layer) => {
                const ic = ilceVeri.find(v => v.ilce === feature.properties.ilce);
                if (!ic) {
                  layer.bindTooltip(`<b>${feature.properties.ilce}</b><br/>Kesinti yok`, { direction: "top" });
                } else {
                  const toplamYerel = Object.values(ic.reason_dagilimi).reduce((a, b) => a + b, 0) || 1;
                  const satirlar = Object.entries(ic.reason_dagilimi).sort((a, b) => b[1] - a[1]).slice(0, 6)
                    .map(([reason, adet]) => `<div style="display:flex;justify-content:space-between;gap:10px"><span>${reason}</span><span style="font-weight:600">%${Math.round(adet / toplamYerel * 100)}</span></div>`)
                    .join("");
                  layer.bindTooltip(
                    `<div style="font-size:11px;min-width:140px"><div style="font-weight:700;margin-bottom:4px">${ic.ilce} — ${ic.toplam_kesinti} kesinti</div>${satirlar}</div>`,
                    { direction: "top", sticky: true }
                  );
                }
                // Çoklu ilçe seçimi: tıklayınca seçili ilçeler listesine eklenir/çıkarılır.
                layer.on("click", () => {
                  const ilceAdi = feature.properties.ilce;
                  setSeciliIlceler(prev => prev.includes(ilceAdi) ? prev.filter(i => i !== ilceAdi) : [...prev, ilceAdi]);
                });
              }}
            />
          );
        })}

        {/* İlçe isimleri — her ilçe poligonunun sınır kutusu merkezine yazılır.
            Maus ortasıyla yakınlaştırınca (zoom arttıkça) yazı boyutu da büyür. */}
        {(() => {
          const ilceYaziBoyutu = Math.min(20, Math.max(9, 9 + (haritaZoom - 7) * 2.5));
          return seciliIller.flatMap(il => {
          const ilceFeaturelar = (ILCE_GEOJSON.features || []).filter(f => f.properties.il === il);
          return ilceFeaturelar.map(feature => {
            const merkez = L.geoJSON(feature).getBounds().getCenter();
            return (
              <Marker key={`${il}-ad-${feature.properties.ilce}`} position={[merkez.lat, merkez.lng]}
                icon={L.divIcon({
                  className: "",
                  html: `<div style="font-size:${ilceYaziBoyutu}px;font-weight:700;color:#1E293B;text-shadow:1px 1px 2px white,-1px -1px 2px white;white-space:nowrap;pointer-events:none">${feature.properties.ilce}</div>`,
                  iconAnchor: [20, 6],
                })}
              />
            );
          });
          });
        })()}

      </MapContainer>

      {/* Çoklu ilçe seçimi — kod (reason) dağılım karşılaştırması */}
      {seciliIlceler.length > 0 && (
        <div style={{ marginTop: 12, padding: "12px 14px", background: "#fff", border: "1px solid #E2E8F0", borderRadius: 8 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
            <div style={{ fontSize: 12, fontWeight: 500, color: "#374151", display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
              <span>Seçili İlçeler:</span>
              {seciliIlceler.map((i, idx) => (
                <span key={i} style={{ display: "flex", alignItems: "center", gap: 4 }}>
                  <span style={{ width: 10, height: 10, borderRadius: 2, background: ILCE_RENK_PALETI[idx % ILCE_RENK_PALETI.length], display: "inline-block" }} />
                  <span style={{ color: "#1E293B", fontWeight: 600 }}>{i}</span>
                </span>
              ))}
            </div>
            <button onClick={() => setSeciliIlceler([])}
              style={{ fontSize: 11, color: "#64748B", border: "1px solid #E2E8F0", borderRadius: 4, padding: "2px 8px", cursor: "pointer", background: "#fff" }}>
              İlçe Seçimini Temizle
            </button>
          </div>
          {seciliIlceler.length < 2 ? (
            <div style={{ fontSize: 11, color: "#94A3B8" }}>
              Kod dağılım karşılaştırması için haritadan en az 2 ilçe seçin (örn. A-Kuzey + A-Sahil).
            </div>
          ) : !ilceKarsilastirmaVerisi || Object.keys(ilceKarsilastirmaVerisi).length === 0 ? (
            <div style={{ fontSize: 11, color: "#94A3B8" }}>Seçili ilçelerde kesinti verisi bulunamadı.</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              <div style={{ fontSize: 11, color: "#64748B", marginBottom: 4 }}>
                Bir koda tıklayınca bu ilçelerdeki en çok kesintisi olan ilk 5 saha açılır pencerede gösterilir.
              </div>
              {Object.entries(ilceKarsilastirmaVerisi)
                .sort((a, b) => Object.values(b[1]).reduce((x, y) => x + y, 0) - Object.values(a[1]).reduce((x, y) => x + y, 0))
                .map(([reason, ilceAdetleri]) => {
                  const toplamV = seciliIlceler.reduce((s, ilce) => s + (ilceAdetleri[ilce] || 0), 0) || 1;
                  return (
                    <div key={reason} style={{ display: "flex", alignItems: "center", gap: 10 }}>
                      <div onClick={() => ilceKodTopSahalarGetir(reason)}
                        style={{ width: 150, fontSize: 11, fontWeight: 500, color: RENKLER[reason] || "#333",
                          cursor: "pointer", textDecoration: "underline dotted", flexShrink: 0 }}>
                        {reason}
                      </div>
                      {/* Tek çubuk — ilçelerin oranına göre renk segmentlerine bölünür
                          (örn. A-Sahil %76 doluysa çubuğun %76'sı turuncu, kalan %24'ü mavi). */}
                      <div style={{ flex: 1, display: "flex", height: 8, borderRadius: 4, overflow: "hidden", background: "#F1F5F9" }}>
                        {seciliIlceler.map((ilce, idx) => {
                          const adet = ilceAdetleri[ilce] || 0;
                          const yuzde = (adet / toplamV) * 100;
                          if (yuzde === 0) return null;
                          return (
                            <div key={ilce} title={`${ilce}: ${adet} (%${yuzde.toFixed(1)})`}
                              style={{ width: `${yuzde}%`, background: ILCE_RENK_PALETI[idx % ILCE_RENK_PALETI.length] }} />
                          );
                        })}
                      </div>
                      {seciliIlceler.map((ilce, idx) => (
                        <div key={ilce} style={{ width: 90, fontSize: 10, textAlign: "right", color: ILCE_RENK_PALETI[idx % ILCE_RENK_PALETI.length], fontWeight: 600 }}>
                          {ilce}: {(ilceAdetleri[ilce] || 0).toLocaleString("tr-TR")}
                        </div>
                      ))}
                    </div>
                  );
                })}
            </div>
          )}
        </div>
      )}
    </div>

    {/* Cluster Kartları - sadece seçim varsa göster */}
    {seciliIller.length === 0 ? (
      <div style={{ textAlign: "center", color: "#94A3B8", fontSize: 13, padding: "24px 0" }}>
          Haritadan bir veya birden fazla il seçin
      </div>
    ) : clusterler
      .filter(cl => seciliIller.some(il => {
        return IL_CLUSTER[il] === cl.cluster;
      }))
      .map(cl => {
        const aktifCl = seciliAylar.length
          ? clusterAyDetay.find(c => c.cluster === cl.cluster) || { ...cl, kesinti_sayisi: 0, reason_dagilimi: {}, ilce_dagilimi: {} }
          : cl;
        return (
          <div key={cl.cluster}>
            <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 4 }}>
              <button onClick={() => pngIndir(clusterKartRefs.current[cl.cluster], `${cl.cluster}_Il_Bilgisi.png`, `il-${cl.cluster}`)}
                disabled={pngIndiriliyor === `il-${cl.cluster}`}
                style={{ border: "1px solid #E2E8F0", background: "#fff", borderRadius: 6, padding: "3px 10px", cursor: "pointer", fontSize: 11 }}>
                {pngIndiriliyor === `il-${cl.cluster}` ? "..." : "📷 PNG"}
              </button>
            </div>
            <div ref={el => (clusterKartRefs.current[cl.cluster] = el)}
              style={{ background: "#F8FAFC", border: `1px solid ${CLUSTER_RENK[cl.cluster] || "#E2E8F0"}`, borderRadius: 8, padding: "16px 20px" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 12 }}>
              <div>
                <div style={{ fontSize: 15, fontWeight: 600, color: CLUSTER_RENK[cl.cluster] || "#1E293B" }}>{cl.cluster}</div>
                <div style={{ fontSize: 11, color: "#94A3B8", marginTop: 2 }}>
                  {seciliAylar.length ? `${seciliAylar.join(', ')} · ` : ''}{aktifCl.kesinti_sayisi.toLocaleString("tr-TR")} kesinti
                  {!seciliAylar.length && ` · ${cl.tekil_saha} saha · ${cl.toplam_sure.toLocaleString("tr-TR")} sa · Ort. ${cl.ort_sure} sa`}
                </div>
              </div>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 16 }}>
              <div>
                <div style={{ fontSize: 11, fontWeight: 500, color: "#64748B", marginBottom: 8 }}>Reason Dağılımı</div>
                <ReasonBar data={aktifCl.reason_dagilimi} onSelect={r => clusterReasonDetayGetir(cl.cluster, r)} />
              </div>
              <div>
                <div style={{ fontSize: 11, fontWeight: 500, color: "#64748B", marginBottom: 4 }}>
                  Aylık Trend
                  {seciliAylar.length > 0 && <span style={{ color: "#185FA5", marginLeft: 6 }}>({seciliAylar.join(', ')} seçili — tıkla kaldır)</span>}
                </div>
                <div style={{ display: "flex", alignItems: "flex-end", gap: 4, height: 90, paddingTop: 8 }}>
                  {Object.entries(cl.aylik_trend).sort((a, b) => Number(a[0]) - Number(b[0])).map(([ay_no, adet]) => {
                    const ayAdi = Object.keys(AY_SIRA).find(k => AY_SIRA[k] === Number(ay_no)) || ay_no;
                    const max = Math.max(...Object.values(cl.aylik_trend));
                    const secili = seciliAylar.includes(ayAdi);
                    return (
                      <div key={ay_no} onClick={() => aySecimYap(ayAdi)}
                        style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 4, cursor: "pointer" }}>
                        <div style={{ fontSize: 9, color: secili ? CLUSTER_RENK[cl.cluster] : "#94A3B8", fontWeight: secili ? 700 : 400 }}>{adet}</div>
                        <div style={{
                          width: "100%", borderRadius: "2px 2px 0 0",
                          height: `${max > 0 ? (adet / max) * 66 : 0}px`,
                          background: secili ? CLUSTER_RENK[cl.cluster] || "#185FA5" : "#B5D4F4",
                          minHeight: 2, transition: "all 0.2s",
                          outline: secili ? `2px solid ${CLUSTER_RENK[cl.cluster] || "#185FA5"}` : "none"
                        }} />
                        <div style={{ fontSize: 9, color: secili ? CLUSTER_RENK[cl.cluster] : "#94A3B8", fontWeight: secili ? 700 : 400 }}>
                          {AY_KISALT[Number(ay_no)] || ay_no}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
              <div>
                <div style={{ fontSize: 11, fontWeight: 500, color: "#64748B", marginBottom: 8 }}>
                  En Yoğun İlçeler {seciliAylar.length > 0 && `(${seciliAylar.join(', ')})`}
                </div>
                <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
                  {Object.entries(aktifCl.ilce_dagilimi).map(([ilce, adet]) => {
                    const maxIlce = Math.max(...Object.values(aktifCl.ilce_dagilimi));
                    return (
                      <div key={ilce} style={{ display: "flex", alignItems: "center", gap: 6 }}>
                        <div style={{ width: 80, fontSize: 11, color: "#475569" }}>{ilce}</div>
                        <MiniBar value={adet} max={maxIlce} color={CLUSTER_RENK[cl.cluster] || "#185FA5"} />
                        <div style={{ fontSize: 11, fontWeight: 500, width: 28, textAlign: "right" }}>{adet}</div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>

            {/* Giriş Sorunu / Site Access / Tepkili kodlarının (revizedeki "Bölge Kök
                Sebep" kolonu) ilçe bazlı Site ID sayısı çizgi grafiği. X ekseni kodlar,
                her ilçe ayrı çizgi. Ay ekseni yok — mevcut Aylık Trend'den bir/birden fazla ay
                seçiliyse (seciliAylar) aktifCl zaten o aylara filtreli geldiği için grafik de
                otomatik o ayların verisini gösterir; ay seçili değilse tüm yılın toplamı. */}
            {aktifCl.giris_sorunu_ilce_kod && Object.keys(aktifCl.giris_sorunu_ilce_kod).length > 0 && (
              <div style={{ marginTop: 16, paddingTop: 14, borderTop: "1px solid #E2E8F0" }}>
                <div style={{ fontSize: 11, fontWeight: 500, color: "#64748B", marginBottom: 8 }}>
                  Giriş Sorunu / Site Access / Tepkili — İlçe Bazlı Site ID Sayısı
                  {seciliAylar.length > 0 && <span style={{ color: "#185FA5", marginLeft: 6 }}>({seciliAylar.join(', ')})</span>}
                </div>
                <GirisSorunuCizgiGrafik veri={aktifCl.giris_sorunu_ilce_kod} />
              </div>
            )}
            </div>
          </div>
        );
      })}

    {/* Cluster Analiz Raporu — günlük Cluster Kayıp Analizi dosyasına göre üst üste
        data lost kaybı yaşatan (tekrarlı) sahalar; buton her açılışta güncel veriyi çeker.
        Not: Bu blok artık sekmenin en altında — haritadan il seçilip açılan il kırılım
        (Cluster Kartları) bölümünün ARASINDA değil, o bölümün TAMAMEN ALTINDA yer alır. */}
    <div style={{ marginTop: 4, marginBottom: 16 }}>
      <button onClick={clusterRaporuGetir}
        style={{ fontSize: 12, fontWeight: 600, color: "#fff", background: clusterRaporAcik ? "#475569" : "#185FA5",
          border: "none", borderRadius: 6, padding: "7px 14px", cursor: "pointer" }}>
        {clusterRaporAcik ? "Cluster Analiz Raporunu Gizle" : "Cluster Analiz Raporu"}
      </button>
      <div style={{ marginTop: 6, fontSize: 11.5, color: "#64748B", lineHeight: 1.5 }}>
        Son 30 gün içinde, Cluster Kayıp Analizi dosyasında <b>Cluster Etki %5 ve üzeri</b> etkisi
        olan sahalardan; en güncel etkilenen güne kadar <b>üst üste en az 2 gün</b> etki görmüş ve
        üzerinden <b>3 günden az temiz gün</b> geçmiş (yani hâlâ tekrarlı sayılan) sahalar listelenir.
        Her saha için üst üste etki aldığı günlerin revize (kesintiler) tablosundaki iş emri
        eşleşmesi ve son 30 gündeki toplam tekrar sayısı da gösterilir.
      </div>

      {clusterRaporAcik && (
        <div style={{ marginTop: 10, border: "1px solid #E2E8F0", borderRadius: 8, overflow: "hidden" }}>
          {clusterRaporYukleniyor ? (
            <div style={{ textAlign: "center", color: "#94A3B8", fontSize: 13, padding: "16px 0" }}>Yükleniyor...</div>
          ) : clusterRaporVeri.length === 0 ? (
            <div style={{ textAlign: "center", color: "#94A3B8", fontSize: 13, padding: "16px 0" }}>
              Tekrarlı (üst üste data lost kaybı yaşatan) saha bulunamadı.
            </div>
          ) : (
            <div style={{ overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
                <thead>
                  <tr style={{ background: "#185FA5" }}>
                    <th style={{ ...TABLO_BASLIK_STIL, textAlign: "left", borderRadius: "6px 0 0 0" }}>Site ID</th>
                    <th style={{ ...TABLO_BASLIK_STIL, textAlign: "left" }}>Cluster</th>
                    <th style={{ ...TABLO_BASLIK_STIL, textAlign: "center" }}>Üst Üste Gün</th>
                    <th style={{ ...TABLO_BASLIK_STIL, textAlign: "center" }}>İlk - Son Tarih</th>
                    <th style={{ ...TABLO_BASLIK_STIL, textAlign: "left" }}>NT / Cluster Etki% (Son Gün)</th>
                    <th style={{ ...TABLO_BASLIK_STIL, textAlign: "left" }}>Revize Eşleşmesi (Alt Kırılım)</th>
                    <th style={{ ...TABLO_BASLIK_STIL, textAlign: "center" }}>Son 30 Gün Tekrar</th>
                    <th style={{ ...TABLO_BASLIK_STIL, textAlign: "left", borderRadius: "0 6px 0 0" }}>Arıza Problemi</th>
                  </tr>
                </thead>
                <tbody>
                  {clusterRaporVeri.map((r, i) => (
                    <tr key={r.site_id} style={{ background: i % 2 === 0 ? "#fff" : "#F8FAFC" }}>
                      <td style={{ padding: "6px 8px", textAlign: "left", fontWeight: 600, color: "#1E293B" }}>{r.site_id}</td>
                      <td style={{ padding: "6px 8px", textAlign: "left", color: "#475569" }}>{r.cluster}</td>
                      <td style={{ padding: "6px 8px", textAlign: "center" }}>{r.ardisik_gun_sayisi}</td>
                      <td style={{ padding: "6px 8px", textAlign: "center", color: "#64748B" }}>{r.ilk_tarih} → {r.son_tarih}</td>
                      <td style={{ padding: "6px 8px", textAlign: "left" }}>
                        {r.nt_detay.map(n => (
                          <div key={n.nt}>{n.nt}: <b>%{Number(n.cluster_etki_yuzde).toLocaleString("tr-TR")}</b></div>
                        ))}
                      </td>
                      <td style={{ padding: "6px 8px", textAlign: "left" }}>
                        {Object.entries(r.alt_kirilim_dagilimi).map(([kod, v]) => (
                          <div key={kod}>{kod}: <b>{v.adet}</b> kez kesildi ({v.tarihler.join(', ')})</div>
                        ))}
                        {r.is_emri_acilmayan_tarihler.map(t => (
                          <div key={t} style={{ color: "#B45309" }}>({t}) iş emri açılmamıştır</div>
                        ))}
                      </td>
                      <td style={{ padding: "6px 8px", textAlign: "center", fontWeight: 700, color: "#185FA5" }}>{r.son_30_gun_tekrar}</td>
                      <td style={{ padding: "6px 8px", textAlign: "left", minWidth: 180 }}>
                        {arizaAcikSite === r.site_id ? (
                          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                            <textarea value={arizaMetni} onChange={e => setArizaMetni(e.target.value)}
                              placeholder="Arıza problemi detayını girin..."
                              style={{ width: "100%", minHeight: 50, fontSize: 11, padding: "4px 6px",
                                border: "1px solid #E2E8F0", borderRadius: 4, resize: "vertical", boxSizing: "border-box" }} />
                            <div style={{ display: "flex", gap: 4 }}>
                              <button onClick={() => arizaKaydet(r.site_id, r.cluster)} disabled={arizaKaydediliyor || !arizaMetni.trim()}
                                style={{ fontSize: 11, padding: "3px 10px", background: "#185FA5", color: "#fff", border: "none",
                                  borderRadius: 4, cursor: "pointer", opacity: (arizaKaydediliyor || !arizaMetni.trim()) ? 0.5 : 1 }}>
                                Kaydet
                              </button>
                              <button onClick={() => { setArizaAcikSite(null); setArizaMetni(""); setArizaDuzenleId(null); }}
                                style={{ fontSize: 11, padding: "3px 10px", background: "#F1F5F9", border: "1px solid #E2E8F0",
                                  borderRadius: 4, cursor: "pointer" }}>
                                Vazgeç
                              </button>
                            </div>
                          </div>
                        ) : (
                          <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
                            {r.son_ariza_notu ? (
                              <div style={{ fontSize: 11, color: "#374151" }}>
                                {r.son_ariza_notu.not_metni}
                                <div style={{ color: "#94A3B8", fontSize: 10, display: "flex", alignItems: "center", gap: 6 }}>
                                  <span>{r.son_ariza_notu.tarih} · {r.son_ariza_notu.ekleyen}</span>
                                  {rol === "admin" && (
                                    <button onClick={() => arizaSil(r.son_ariza_notu.id, r.site_id)}
                                      style={{ background: "none", border: "none", cursor: "pointer", color: "#E24B4A", fontSize: 11, padding: 0 }}>
                                      🗑️
                                    </button>
                                  )}
                                </div>
                              </div>
                            ) : (
                              <div style={{ fontSize: 11, color: "#94A3B8" }}>— Arıza problemi girilmedi</div>
                            )}
                            <div style={{ display: "flex", gap: 8 }}>
                              <button onClick={() => { setArizaAcikSite(r.site_id); setArizaMetni(""); setArizaDuzenleId(null); }}
                                style={{ fontSize: 10, color: "#185FA5", background: "none", border: "none", cursor: "pointer", padding: 0 }}>
                                {r.son_ariza_notu ? "Yeni Not Gir" : "Not Gir"}
                              </button>
                              {r.son_ariza_notu && (
                                <button onClick={() => { setArizaAcikSite(r.site_id); setArizaMetni(r.son_ariza_notu.not_metni); setArizaDuzenleId(r.son_ariza_notu.id); }}
                                  style={{ fontSize: 10, color: "#1D9E75", background: "none", border: "none", cursor: "pointer", padding: 0 }}>
                                  Düzenle
                                </button>
                              )}
                              <button onClick={() => arizaGecmisGetir(r.site_id)}
                                style={{ fontSize: 10, color: "#64748B", background: "none", border: "none", cursor: "pointer", padding: 0, textDecoration: "underline" }}>
                                Geçmiş
                              </button>
                            </div>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  </div>
)}

{/* DAĞILIM ANALİZİ — Üst Kırılım / Alt Kırılım, 3G DATA LOST TRAFİK bazlı; Etki Analizi
    & Özet Format ile AYNI filtre (aktifYil/etkiCeyrek) kullanılır — sadece Genel Bakış sekmesinde */}
{aktifSekme === "genel" && (
<div style={{ marginTop: 20 }}>
  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
    <div style={{ fontWeight: 600, fontSize: 15, color: "#1E293B" }}>Dağılım Analizi (Üst Kırılım / Alt Kırılım) <span style={{ fontWeight: 500, fontSize: 13, color: "#185FA5" }}>· {aktifYil} · {etkiCeyrek === "TUMU" ? "Tümü" : `Ç${etkiCeyrek}`}</span></div>
    <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
      <div role="group" aria-label="Data lost teknolojisi" style={{ display: "inline-flex", gap: 2, padding: 3, background: "#E8ECF2", borderRadius: 9 }}>
        {[["3g", "3G data lost"], ["4g", "4G data lost"]].map(([v, l]) => (
          <button key={v} type="button" onClick={() => setDagilimTek(v)} aria-pressed={dagilimTek === v}
            style={{ height: 28, padding: "0 12px", border: 0, borderRadius: 7, cursor: "pointer", fontSize: 12, fontWeight: 600,
              background: dagilimTek === v ? "#fff" : "transparent", color: dagilimTek === v ? "#0F172A" : "#556070", boxShadow: dagilimTek === v ? "0 1px 2px rgba(15,23,42,.12)" : "none" }}>{l}</button>
        ))}
      </div>
      <div style={{ display: "flex", gap: 4 }}>
        {[["TUMU", "Tümü"], ["1", "Ç1"], ["2", "Ç2"], ["3", "Ç3"], ["4", "Ç4"]].map(([v, l]) => (
          <button key={v} onClick={() => setEtkiCeyrek(v)}
            style={{ padding: "4px 12px", borderRadius: 99, border: "1px solid #E2E8F0", cursor: "pointer", fontSize: 11,
              background: etkiCeyrek === v ? "#185FA5" : "#fff", color: etkiCeyrek === v ? "#fff" : "#64748B" }}>
            {l}
          </button>
        ))}
      </div>
      <button onClick={() => pngIndir(dagilimRef, `Dagilim_Analizi_${dagilimTek.toUpperCase()}.png`, "dagilim")} disabled={pngIndiriliyor === "dagilim"}
        style={{ padding: "4px 12px", borderRadius: 6, border: "1px solid #E2E8F0", cursor: "pointer", fontSize: 11, background: "#fff", color: "#374151" }}>
        {pngIndiriliyor === "dagilim" ? "..." : "📷 PNG"}
      </button>
    </div>
  </div>
  <div style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 8, padding: 14, display: "flex", gap: 14 }}>
    <div ref={dagilimRef} className="koru" style={{ flex: 1, paddingTop: 4 }}>
    <div style={{ fontSize: 12, fontWeight: 600, color: "#185FA5", marginBottom: 6 }}>Dağılım Analizi · {aktifYil} · {etkiCeyrek === "TUMU" ? "Tümü" : `Ç${etkiCeyrek}`} · {dagilimTek === "4g" ? "4G" : "3G"} data lost bazlı</div>
    {!dagilimAnaliziVeri ? (
      <div style={{ color: "#94A3B8", fontSize: 12 }}>Yükleniyor...</div>
    ) : dagilimAnaliziVeri.hata ? (
      <div style={{ color: "#9B1C1C", fontSize: 12 }}>Hata: {dagilimAnaliziVeri.hata}</div>
    ) : (
      <div style={{ flex: 1, display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(118px, 1fr))", gap: 10, alignItems: "stretch" }}>
        {(dagilimAnaliziVeri.ust_kirilimlar || []).map(k => (
          <div key={k.kategori} style={{ background: "#D9D9D9", borderRadius: 6, padding: "10px 8px", display: "flex", flexDirection: "column" }}>
            <div style={{ fontWeight: 700, fontSize: 11, color: "#1E293B", textAlign: "center" }}>{k.kategori}</div>
            <div style={{ fontWeight: 700, fontSize: 13, color: "#1E293B", textAlign: "center", marginBottom: k.alt_kirilimlar.length ? 8 : 0 }}>
              %{k.yuzde.toLocaleString("tr-TR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}
            </div>
            {k.alt_kirilimlar.map(a => {
              const tiklanabilir = EKIPMAN_DETAY_ALT_KIRILIMLAR.includes(a.kategori);
              return (
                <div key={a.kategori} onClick={tiklanabilir ? () => ekipmanDagilimiGetir(a.kategori) : undefined}
                  style={{ background: ekipmanModal?.altKirilim === a.kategori ? "#133F27" : "#1D6B41", color: "#fff", borderRadius: 4, padding: "5px 6px", marginBottom: 5, textAlign: "center",
                    cursor: tiklanabilir ? "pointer" : "default",
                    outline: ekipmanModal?.altKirilim === a.kategori ? "2px solid #185FA5" : "none" }}>
                  <div style={{ fontSize: 9.5, fontWeight: 600, textDecoration: "underline" }}>{a.kategori}</div>
                  <div style={{ fontSize: 11, fontWeight: 700 }}>%{a.yuzde.toLocaleString("tr-TR", { minimumFractionDigits: 1, maximumFractionDigits: 2 })}</div>
                </div>
              );
            })}
          </div>
        ))}
      </div>
    )}
    </div>

    {/* Tablonun yanındaki boş alan — tıklanan alt kırılımın ekipman dağılımı ayrı pencere
        yerine burada gösterilir. */}
    <div style={{ width: 260, flexShrink: 0, borderLeft: "1px solid #E2E8F0", paddingLeft: 14, display: "flex", flexDirection: "column" }}>
      {!ekipmanModal ? (
        <div style={{ color: "#94A3B8", fontSize: 11, textAlign: "center", margin: "auto" }}>
          Ekipman dağılımını görmek için bir alt kırılım kutusuna tıklayın
        </div>
      ) : (
        <>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
            <div style={{ fontWeight: 600, fontSize: 12, color: "#185FA5" }}>{ekipmanModal.altKirilim}</div>
            <div style={{ display: "flex", gap: 4 }}>
              <button onClick={() => setEkipmanBuyuk(true)} title="Büyüt"
                style={{ border: "none", background: "#F1F5F9", borderRadius: 6, padding: "2px 8px", cursor: "pointer", fontSize: 11 }}>⤢</button>
              <button onClick={() => { setEkipmanModal(null); setEkipmanBuyuk(false); }}
                style={{ border: "none", background: "#F1F5F9", borderRadius: 6, padding: "2px 8px", cursor: "pointer", fontSize: 11 }}>✕</button>
            </div>
          </div>
          {!ekipmanModal.veri ? (
            <div style={{ color: "#94A3B8", fontSize: 11, textAlign: "center", padding: "16px 0" }}>Yükleniyor...</div>
          ) : ekipmanModal.veri.hata ? (
            <div style={{ color: "#9B1C1C", fontSize: 11, textAlign: "center", padding: "16px 0" }}>Hata: {ekipmanModal.veri.hata}</div>
          ) : (ekipmanModal.veri.satirlar || []).length === 0 ? (
            <div style={{ color: "#94A3B8", fontSize: 11, textAlign: "center", padding: "16px 0" }}>Ekipman verisi bulunamadı</div>
          ) : (() => {
            const maxYuzde = Math.max(...ekipmanModal.veri.satirlar.map(s => s.yuzde), 1);
            return (
              <div style={{ overflowY: "auto", maxHeight: 360 }}>
                <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 10 }}>
                  <thead>
                    <tr style={{ background: "#185FA5" }}>
                      <th style={{ ...TABLO_BASLIK_STIL, textAlign: "left", padding: "4px 6px", borderRadius: "6px 0 0 0" }}>Ekipman</th>
                      <th style={{ ...TABLO_BASLIK_STIL, padding: "4px 6px" }}>Adet</th>
                      <th style={{ ...TABLO_BASLIK_STIL, padding: "4px 6px", borderRadius: "0 6px 0 0" }}>%</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ekipmanModal.veri.satirlar.map((s, i) => (
                      <tr key={s.ekipman} style={{ background: i % 2 === 0 ? "#fff" : "#F8FAFC" }}>
                        <td style={{ padding: "3px 6px", borderBottom: "1px solid #F1F5F9", color: "#374151" }}>{s.ekipman}</td>
                        <td style={{ padding: "3px 6px", borderBottom: "1px solid #F1F5F9", textAlign: "right", color: "#374151" }}>{s.adet}</td>
                        <td style={{ padding: "3px 6px", borderBottom: "1px solid #F1F5F9", textAlign: "right", color: "#1D6B41", fontWeight: 600 }}>%{s.yuzde.toLocaleString("tr-TR")}</td>
                      </tr>
                    ))}
                    <tr style={{ background: "#FEF3C7", borderTop: "2px solid #F59E0B" }}>
                      <td style={{ padding: "5px 6px", fontWeight: 700, color: "#7B4000" }}>Toplam</td>
                      <td style={{ padding: "5px 6px", fontWeight: 700, textAlign: "right", color: "#7B4000" }}>{ekipmanModal.veri.toplam_adet}</td>
                      <td style={{ padding: "5px 6px", fontWeight: 700, textAlign: "right", color: "#7B4000" }}>%100</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            );
          })()}
        </>
      )}
    </div>
  </div>
</div>
)}
{ekipmanBuyuk && ekipmanModal && (
  <div onClick={() => setEkipmanBuyuk(false)}
    style={{ position: "fixed", top: 0, left: 0, right: 0, bottom: 0, background: "rgba(0,0,0,0.45)",
      display: "flex", alignItems: "center", justifyContent: "center", zIndex: 1000 }}>
    <div onClick={e => e.stopPropagation()}
      style={{ background: "#fff", borderRadius: 10, padding: "20px 24px", width: "min(480px, 92vw)",
        maxHeight: "80vh", overflowY: "auto", boxShadow: "0 8px 32px rgba(0,0,0,0.2)" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
        <div style={{ fontWeight: 600, fontSize: 15, color: "#185FA5" }}>{ekipmanModal.altKirilim} — Ekipman Dağılımı</div>
        <div style={{ display: "flex", gap: 8 }}>
          <button onClick={() => pngIndir(ekipmanBuyukRef, `Ekipman_Dagilimi_${ekipmanModal.altKirilim}.png`, "ekipman")} disabled={pngIndiriliyor === "ekipman"}
            style={{ border: "none", background: "#F1F5F9", borderRadius: 6, padding: "5px 12px", cursor: "pointer", fontSize: 12 }}>
            {pngIndiriliyor === "ekipman" ? "..." : "📷 PNG"}
          </button>
          <button onClick={() => setEkipmanBuyuk(false)}
            style={{ border: "none", background: "#F1F5F9", borderRadius: 6, padding: "5px 12px", cursor: "pointer", fontSize: 12 }}>
            ✕ Kapat
          </button>
        </div>
      </div>
      <div ref={ekipmanBuyukRef} style={{ background: "#fff" }}>
      {!ekipmanModal.veri ? (
        <div style={{ color: "#94A3B8", fontSize: 13, textAlign: "center", padding: "24px 0" }}>Yükleniyor...</div>
      ) : ekipmanModal.veri.hata ? (
        <div style={{ color: "#9B1C1C", fontSize: 13, textAlign: "center", padding: "24px 0" }}>Hata: {ekipmanModal.veri.hata}</div>
      ) : (ekipmanModal.veri.satirlar || []).length === 0 ? (
        <div style={{ color: "#94A3B8", fontSize: 13, textAlign: "center", padding: "24px 0" }}>Ekipman verisi bulunamadı</div>
      ) : (() => {
        const maxYuzde = Math.max(...ekipmanModal.veri.satirlar.map(s => s.yuzde), 1);
        return (
          <div>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
              <thead>
                <tr style={{ background: "#185FA5" }}>
                  <th style={{ ...TABLO_BASLIK_STIL, textAlign: "left", borderRadius: "6px 0 0 0" }}>Ekipman</th>
                  <th style={TABLO_BASLIK_STIL}>Adet</th>
                  <th style={{ ...TABLO_BASLIK_STIL, borderRadius: "0 6px 0 0" }}>%</th>
                </tr>
              </thead>
              <tbody>
                {ekipmanModal.veri.satirlar.map((s, i) => (
                  <tr key={s.ekipman} style={{ background: i % 2 === 0 ? "#fff" : "#F8FAFC" }}>
                    <td style={{ padding: "5px 8px", borderBottom: "1px solid #F1F5F9", color: "#374151" }}>{s.ekipman}</td>
                    <td style={{ padding: "5px 8px", borderBottom: "1px solid #F1F5F9", textAlign: "right", color: "#374151" }}>{s.adet}</td>
                    <td style={{ borderBottom: "1px solid #F1F5F9" }}><YuzdeHucre value={s.yuzde} max={maxYuzde} renk="#1D6B41" /></td>
                  </tr>
                ))}
                <tr style={{ background: "#FEF3C7", borderTop: "2px solid #F59E0B" }}>
                  <td style={{ padding: "7px 8px", fontWeight: 700, color: "#7B4000" }}>Toplam</td>
                  <td style={{ padding: "7px 8px", fontWeight: 700, textAlign: "right", color: "#7B4000" }}>{ekipmanModal.veri.toplam_adet}</td>
                  <td style={{ padding: "7px 8px", fontWeight: 700, textAlign: "right", color: "#7B4000" }}>%100</td>
                </tr>
              </tbody>
            </table>
          </div>
        );
      })()}
      </div>
    </div>
  </div>
)}

{aktifSekme === "genel" && (
  <DashEk yil={aktifYil} ceyrek={etkiCeyrek} png={pngIndir} mesgul={pngIndiriliyor} />
)}

{/* ETKİ ANALİZİ & ÖZET FORMAT — sadece Genel Bakış sekmesinde */}
{aktifSekme === "genel" && (
<div style={{ marginTop: 20 }}>
  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
    <div style={{ fontWeight: 600, fontSize: 15, color: "#1E293B" }}>Etki Analizi & Özet Format <span style={{ fontWeight: 500, fontSize: 13, color: "#185FA5" }}>· {aktifYil} · {etkiCeyrek === "TUMU" ? "Tümü" : `Ç${etkiCeyrek}`}</span></div>
    <div style={{ display: "flex", gap: 4 }}>
      {[["TUMU", "Tümü"], ["1", "Ç1"], ["2", "Ç2"], ["3", "Ç3"], ["4", "Ç4"]].map(([v, l]) => (
        <button key={v} onClick={() => setEtkiCeyrek(v)}
          style={{ padding: "4px 12px", borderRadius: 99, border: "1px solid #E2E8F0", cursor: "pointer", fontSize: 11,
            background: etkiCeyrek === v ? "#185FA5" : "#fff", color: etkiCeyrek === v ? "#fff" : "#64748B" }}>
          {l}
        </button>
      ))}
    </div>
  </div>
  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
    {/* Etki Analiz Tablosu: Alt Kırılım bazlı 3G/4G Data Lost % */}
    <div>
      <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 4 }}>
        <button onClick={() => pngIndir(etkiTabloRef, `Etki_Analizi_${etkiCeyrek === "TUMU" ? "Tumu" : "Q" + etkiCeyrek}.png`, "etkitablo")} disabled={pngIndiriliyor === "etkitablo"}
          style={{ padding: "3px 10px", borderRadius: 6, border: "1px solid #E2E8F0", cursor: "pointer", fontSize: 11, background: "#fff", color: "#374151" }}>
          {pngIndiriliyor === "etkitablo" ? "..." : "📷 PNG"}
        </button>
      </div>
      <div ref={etkiTabloRef} className="koru" style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 8, overflow: "hidden" }}>
      <div style={{ fontWeight: 600, fontSize: 13, padding: "12px 16px", color: "#1E293B", background: "#F8FAFC", borderBottom: "1px solid #E2E8F0" }}>
        Alt Kırılım — 3G / 4G Data Lost Trafik Dağılımı <span style={{ fontWeight: 500, color: "#64748B" }}>({aktifYil} · {etkiCeyrek === "TUMU" ? "Tümü" : `Ç${etkiCeyrek}`})</span>
      </div>
      <div style={{ padding: "12px 16px" }}>
      {!etkiAnalizVeri ? (
        <div style={{ color: "#94A3B8", fontSize: 12 }}>Yükleniyor...</div>
      ) : etkiAnalizVeri.hata ? (
        <div style={{ color: "#9B1C1C", fontSize: 12 }}>Hata: {etkiAnalizVeri.hata}</div>
      ) : (() => {
        const maxYuzde = Math.max(...(etkiAnalizVeri.satirlar || []).flatMap(s => [s.yuzde_3g, s.yuzde_4g]), 1);
        return (
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 11 }}>
              <thead>
                <tr style={{ background: "#185FA5" }}>
                  <th style={{ ...TABLO_BASLIK_STIL, textAlign: "left", borderRadius: "6px 0 0 0" }}>Alt Kırılım</th>
                  <th style={TABLO_BASLIK_STIL}>3G Data Lost</th>
                  <th style={{ ...TABLO_BASLIK_STIL, borderRadius: "0 6px 0 0" }}>4G Data Lost</th>
                </tr>
              </thead>
              <tbody>
                {etkiAnalizVeri.satirlar?.map((s, i) => (
                  <tr key={s.alt_kirilim} style={{ background: i % 2 === 0 ? "#fff" : "#F8FAFC" }}>
                    <td style={{ padding: "4px 8px", borderBottom: "1px solid #F1F5F9", color: "#374151" }}>{s.alt_kirilim}</td>
                    <td style={{ borderBottom: "1px solid #F1F5F9" }}><YuzdeHucre value={s.yuzde_3g} max={maxYuzde} renk="#185FA5" /></td>
                    <td style={{ borderBottom: "1px solid #F1F5F9" }}><YuzdeHucre value={s.yuzde_4g} max={maxYuzde} renk="#1D9E75" /></td>
                  </tr>
                ))}
                <tr style={{ background: "#FEF3C7", borderTop: "2px solid #F59E0B" }}>
                  <td style={{ padding: "7px 8px", fontWeight: 700, color: "#7B4000" }}>Genel Toplam</td>
                  <td style={{ padding: "7px 8px", fontWeight: 700, textAlign: "right", color: "#7B4000" }}>
                    %{(etkiAnalizVeri.toplam_3g_yuzde ?? 100).toLocaleString("tr-TR", { minimumFractionDigits: 2 })}
                  </td>
                  <td style={{ padding: "7px 8px", fontWeight: 700, textAlign: "right", color: "#7B4000" }}>
                    %{(etkiAnalizVeri.toplam_4g_yuzde ?? 100).toLocaleString("tr-TR", { minimumFractionDigits: 2 })}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        );
      })()}
      </div>
      </div>
    </div>

    {/* Özet Format Tablosu */}
    <div>
      <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 4 }}>
        <button onClick={() => pngIndir(ozetFormatRef, `Ozet_Format_${etkiCeyrek === "TUMU" ? "Tumu" : "Q" + etkiCeyrek}.png`, "ozetformat")} disabled={pngIndiriliyor === "ozetformat"}
          style={{ padding: "3px 10px", borderRadius: 6, border: "1px solid #E2E8F0", cursor: "pointer", fontSize: 11, background: "#fff", color: "#374151" }}>
          {pngIndiriliyor === "ozetformat" ? "..." : "📷 PNG"}
        </button>
      </div>
      <div ref={ozetFormatRef} className="koru" style={{ background: "#fff", border: "1px solid #E2E8F0", borderRadius: 8, overflow: "hidden" }}>
      <div style={{ fontWeight: 600, fontSize: 13, padding: "12px 16px", color: "#1E293B", background: "#F8FAFC", borderBottom: "1px solid #E2E8F0" }}>
        Özet Format <span style={{ fontWeight: 500, color: "#64748B" }}>({aktifYil} · {etkiCeyrek === "TUMU" ? "Tümü" : `Ç${etkiCeyrek}`})</span>
      </div>
      <div style={{ padding: "12px 16px" }}>
      {!ozetFormatVeri ? (
        <div style={{ color: "#94A3B8", fontSize: 12 }}>Yükleniyor...</div>
      ) : ozetFormatVeri.hata ? (
        <div style={{ color: "#9B1C1C", fontSize: 12 }}>Hata: {ozetFormatVeri.hata}</div>
      ) : (() => {
        const maxEtki = Math.max(...Object.entries(ozetFormatVeri).filter(([k]) => k !== "Toplam").map(([, d]) => d.etki * 100), 1);
        return (
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 11 }}>
              <thead>
                <tr style={{ background: "#185FA5" }}>
                  <th style={{ ...TABLO_BASLIK_STIL, textAlign: "left", borderRadius: "6px 0 0 0" }}>Problem Kodu</th>
                  <th style={TABLO_BASLIK_STIL}>Adet</th>
                  <th style={TABLO_BASLIK_STIL}>Süre</th>
                  <th style={TABLO_BASLIK_STIL}>Ort. Gelir</th>
                  <th style={{ ...TABLO_BASLIK_STIL, borderRadius: "0 6px 0 0" }}>Etki %</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(ozetFormatVeri).map(([satir, d], i) => {
                  const toplamSatir = satir === "Toplam";
                  return (
                    <tr key={satir} style={{
                      background: toplamSatir ? "#FEF3C7" : (i % 2 === 0 ? "#fff" : "#F8FAFC"),
                      borderTop: toplamSatir ? "2px solid #F59E0B" : undefined,
                    }}>
                      <td style={{ padding: toplamSatir ? "7px 8px" : "4px 8px", borderBottom: "1px solid #F1F5F9",
                        fontWeight: toplamSatir ? 700 : 400, color: toplamSatir ? "#7B4000" : "#374151" }}>{satir}</td>
                      <td style={{ padding: toplamSatir ? "7px 8px" : "4px 8px", borderBottom: "1px solid #F1F5F9", textAlign: "right",
                        fontWeight: toplamSatir ? 700 : 400, color: toplamSatir ? "#7B4000" : "#374151" }}>{d.adet.toLocaleString("tr-TR")}</td>
                      <td style={{ padding: toplamSatir ? "7px 8px" : "4px 8px", borderBottom: "1px solid #F1F5F9", textAlign: "right",
                        fontWeight: toplamSatir ? 700 : 400, color: toplamSatir ? "#7B4000" : "#374151" }}>{d.sure.toLocaleString("tr-TR")}</td>
                      <td style={{ padding: toplamSatir ? "7px 8px" : "4px 8px", borderBottom: "1px solid #F1F5F9", textAlign: "right",
                        fontWeight: toplamSatir ? 700 : 600, color: toplamSatir ? "#7B4000" : "#185FA5" }}>
                        {d.ort_gelir ? `₺${d.ort_gelir.toLocaleString("tr-TR")}` : '-'}
                      </td>
                      <td style={{ borderBottom: "1px solid #F1F5F9" }}>
                        {toplamSatir
                          ? <div style={{ padding: "3px 8px", textAlign: "right", fontWeight: 700, color: "#7B4000" }}>%{(d.etki * 100).toLocaleString("tr-TR", { maximumFractionDigits: 2 })}</div>
                          : <YuzdeHucre value={d.etki * 100} max={maxEtki} renk="#D85A30" />}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        );
      })()}
      </div>
      </div>
    </div>
  </div>
</div>
)}

{clusterReasonModal && (
  <div onClick={() => setClusterReasonModal(null)}
    style={{ position: "fixed", top: 0, left: 0, right: 0, bottom: 0, background: "rgba(0,0,0,0.45)",
      display: "flex", alignItems: "center", justifyContent: "center", zIndex: 1000 }}>
    <div onClick={e => e.stopPropagation()}
      style={{ background: "#fff", borderRadius: 10, padding: "20px 24px", width: "min(760px, 92vw)",
        maxHeight: "80vh", overflowY: "auto", boxShadow: "0 8px 32px rgba(0,0,0,0.2)" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
        <div style={{ fontWeight: 600, fontSize: 15, color: "#185FA5" }}>{clusterReasonModal.cluster} — {clusterReasonModal.reason}</div>
        <div style={{ display: "flex", gap: 8 }}>
          <button onClick={clusterReasonIndir}
            style={{ border: "none", background: "#1D9E75", color: "#fff", borderRadius: 6, padding: "5px 12px", cursor: "pointer", fontSize: 12 }}>
            ⬇ Excel'e İndir
          </button>
          <button onClick={() => setClusterReasonModal(null)}
            style={{ border: "none", background: "#F1F5F9", borderRadius: 6, padding: "5px 12px", cursor: "pointer", fontSize: 12 }}>
            ✕ Kapat
          </button>
        </div>
      </div>
      {!clusterReasonModal.veri ? (
        <div style={{ color: "#94A3B8", fontSize: 13, textAlign: "center", padding: "24px 0" }}>Yükleniyor...</div>
      ) : clusterReasonModal.veri.length === 0 ? (
        <div style={{ color: "#94A3B8", fontSize: 13, textAlign: "center", padding: "24px 0" }}>Kayıt bulunamadı</div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {clusterReasonModal.veri.map(s => (
            <div key={s.site_id} style={{ border: "1px solid #E2E8F0", borderRadius: 8, padding: "10px 14px" }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13, fontWeight: 600, color: "#1E293B" }}>
                <span>{s.site_id} <span style={{ fontWeight: 400, color: "#64748B", fontSize: 11 }}>({s.ilce})</span></span>
                <span style={{ color: "#185FA5" }}>{s.kesinti_sayisi} kesinti</span>
              </div>
              <div style={{ marginTop: 6, display: "flex", flexDirection: "column", gap: 4 }}>
                <div style={{ display: "grid", gridTemplateColumns: "1.4fr 0.8fr 1fr 0.8fr 0.8fr", gap: 6,
                  fontSize: 10, fontWeight: 600, color: "#94A3B8", padding: "0 8px" }}>
                  <span>Alt Kırılım</span>
                  <span>Kesinti</span>
                  <span>En Son Kesinti Tarihi</span>
                  <span>3G Data</span>
                  <span>4G Data</span>
                </div>
                {s.alt_kirilimlar.map(a => (
                  <div key={a.alt_kirilim} style={{ display: "grid", gridTemplateColumns: "1.4fr 0.8fr 1fr 0.8fr 0.8fr", gap: 6,
                    fontSize: 11, color: "#374151", background: "#F8FAFC", borderRadius: 4, padding: "4px 8px" }}>
                    <span>{a.alt_kirilim}</span>
                    <span>{a.adet} kesinti</span>
                    <span style={{ color: "#64748B" }}>{a.son_tarih}</span>
                    <span style={{ color: "#94A3B8" }}>3G: {a.data3g ?? '-'}</span>
                    <span style={{ color: "#94A3B8" }}>4G: {a.data4g ?? '-'}</span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  </div>
)}
{clusterAltKirilimModal && (
  <div onClick={() => setClusterAltKirilimModal(null)}
    style={{ position: "fixed", top: 0, left: 0, right: 0, bottom: 0, background: "rgba(0,0,0,0.45)",
      display: "flex", alignItems: "center", justifyContent: "center", zIndex: 1000 }}>
    <div onClick={e => e.stopPropagation()}
      style={{ background: "#fff", borderRadius: 10, padding: "20px 24px", width: "min(640px, 92vw)",
        maxHeight: "80vh", overflowY: "auto", boxShadow: "0 8px 32px rgba(0,0,0,0.2)" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
        <div style={{ fontWeight: 600, fontSize: 15, color: "#185FA5" }}>{clusterAltKirilimModal.cluster} — Yıllara Göre Alt Kırılım Dağılımı</div>
        <button onClick={() => setClusterAltKirilimModal(null)}
          style={{ border: "none", background: "#F1F5F9", borderRadius: 6, padding: "5px 12px", cursor: "pointer", fontSize: 12 }}>
          ✕ Kapat
        </button>
      </div>
      {!clusterAltKirilimModal.veri ? (
        <div style={{ color: "#94A3B8", fontSize: 13, textAlign: "center", padding: "24px 0" }}>Yükleniyor...</div>
      ) : (() => {
        const RENK_YIL = ["#4A90D9", "#F97316", "#1D9E75", "#9B59B6"];
        const yillar = Object.keys(clusterAltKirilimModal.veri).sort((a, b) => a - b);
        const kategoriToplam = {};
        yillar.forEach(y => {
          Object.entries(clusterAltKirilimModal.veri[y]).forEach(([k, v]) => {
            kategoriToplam[k] = (kategoriToplam[k] || 0) + v;
          });
        });
        const kategoriler = Object.keys(kategoriToplam).sort((a, b) => kategoriToplam[b] - kategoriToplam[a]);
        return (
          <div>
            <div style={{ fontSize: 14, fontWeight: 600, color: "#1E293B", textAlign: "center", marginBottom: 16 }}>
              {clusterAltKirilimModal.cluster} — Alt Kırılım Dağılımı
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              {kategoriler.map(k => {
                const toplam = kategoriToplam[k] || 1;
                return (
                  <div key={k} style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <div style={{ width: 130, fontSize: 11, color: "#374151", textAlign: "right", flexShrink: 0 }}>{k}</div>
                    <div style={{ flex: 1, display: "flex", height: 18, borderRadius: 3, overflow: "hidden", background: "#F1F5F9" }}>
                      {yillar.map((y, i) => {
                        const adet = clusterAltKirilimModal.veri[y][k] || 0;
                        const yuzde = (adet / toplam) * 100;
                        if (yuzde === 0) return null;
                        return (
                          <div key={y} title={`${y}: ${adet} (%${yuzde.toFixed(1)})`}
                            style={{ width: `${yuzde}%`, background: RENK_YIL[i % RENK_YIL.length] }} />
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>
            <div style={{ display: "flex", marginTop: 6 }}>
              <div style={{ width: 138, flexShrink: 0 }} />
              <div style={{ flex: 1, display: "flex", justifyContent: "space-between", fontSize: 10, color: "#94A3B8" }}>
                {[0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100].map(p => <span key={p}>{p}%</span>)}
              </div>
            </div>
            <div style={{ display: "flex", justifyContent: "center", gap: 16, marginTop: 12 }}>
              {yillar.map((y, i) => (
                <span key={y} style={{ fontSize: 12, display: "flex", alignItems: "center", gap: 4 }}>
                  <span style={{ width: 10, height: 10, borderRadius: 2, background: RENK_YIL[i % RENK_YIL.length], display: "inline-block" }}></span>
                  {y}
                </span>
              ))}
            </div>
          </div>
        );
      })()}
    </div>
  </div>
)}
{arizaGecmisModal && (
  <div onClick={() => setArizaGecmisModal(null)}
    style={{ position: "fixed", top: 0, left: 0, right: 0, bottom: 0, background: "rgba(0,0,0,0.45)",
      display: "flex", alignItems: "center", justifyContent: "center", zIndex: 1000 }}>
    <div onClick={e => e.stopPropagation()}
      style={{ background: "#fff", borderRadius: 10, padding: "20px 24px", width: "min(560px, 92vw)",
        maxHeight: "80vh", overflowY: "auto", boxShadow: "0 8px 32px rgba(0,0,0,0.2)" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
        <div style={{ fontWeight: 600, fontSize: 15, color: "#185FA5" }}>{arizaGecmisModal.site_id} — Arıza Tespiti Geçmişi</div>
        <button onClick={() => setArizaGecmisModal(null)}
          style={{ border: "none", background: "#F1F5F9", borderRadius: 6, padding: "5px 12px", cursor: "pointer", fontSize: 12 }}>
          ✕ Kapat
        </button>
      </div>
      {!arizaGecmisModal.veri ? (
        <div style={{ color: "#94A3B8", fontSize: 13, textAlign: "center", padding: "24px 0" }}>Yükleniyor...</div>
      ) : arizaGecmisModal.veri.length === 0 ? (
        <div style={{ color: "#94A3B8", fontSize: 13, textAlign: "center", padding: "24px 0" }}>Bu sahaya ait arıza tespiti notu bulunamadı</div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          {arizaGecmisModal.veri.map(n => (
            <div key={n.id} style={{ border: "1px solid #E2E8F0", borderRadius: 8, padding: "8px 12px" }}>
              <div style={{ fontSize: 11, color: "#94A3B8", marginBottom: 4, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span>{n.tarih} · {n.ekleyen} · {n.cluster}</span>
                {rol === "admin" && (
                  <button onClick={() => arizaSil(n.id, arizaGecmisModal.site_id)}
                    style={{ background: "none", border: "none", cursor: "pointer", color: "#E24B4A", fontSize: 11 }}>
                    🗑️
                  </button>
                )}
              </div>
              <div style={{ fontSize: 13, color: "#1E293B" }}>{n.not_metni}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  </div>
)}
{ilceKodModal && (
  <div onClick={() => setIlceKodModal(null)}
    style={{ position: "fixed", top: 0, left: 0, right: 0, bottom: 0, background: "rgba(0,0,0,0.45)",
      display: "flex", alignItems: "center", justifyContent: "center", zIndex: 1000 }}>
    <div onClick={e => e.stopPropagation()}
      style={{ background: "#fff", borderRadius: 10, padding: "20px 24px", width: "min(560px, 92vw)",
        maxHeight: "80vh", overflowY: "auto", boxShadow: "0 8px 32px rgba(0,0,0,0.2)" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
        <div style={{ fontWeight: 600, fontSize: 15, color: "#185FA5" }}>
          {ilceKodModal.reason} — En Çok Kesintisi Olan İlk 5 Saha
        </div>
        <button onClick={() => setIlceKodModal(null)}
          style={{ border: "none", background: "#F1F5F9", borderRadius: 6, padding: "5px 12px", cursor: "pointer", fontSize: 12 }}>
          ✕ Kapat
        </button>
      </div>
      <div style={{ fontSize: 11, color: "#94A3B8", marginBottom: 10 }}>
        Seçili ilçeler: {seciliIlceler.join(', ')}
      </div>
      {!ilceKodModal.veri ? (
        <div style={{ color: "#94A3B8", fontSize: 13, textAlign: "center", padding: "24px 0" }}>Yükleniyor...</div>
      ) : Object.keys(ilceKodModal.veri).length === 0 ? (
        <div style={{ color: "#94A3B8", fontSize: 13, textAlign: "center", padding: "24px 0" }}>Kayıt bulunamadı</div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {seciliIlceler.filter(ilce => ilceKodModal.veri[ilce]).map(ilce => (
            <div key={ilce}>
              <div style={{ fontSize: 12, fontWeight: 700, color: "#374151", marginBottom: 6, textTransform: "uppercase" }}>
                {ilce}
              </div>
              {ilceKodModal.veri[ilce].length === 0 ? (
                <div style={{ color: "#94A3B8", fontSize: 12, padding: "4px 0 10px" }}>Kayıt bulunamadı</div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {ilceKodModal.veri[ilce].map((s, i) => (
                    <div key={s.site_id} style={{ border: "1px solid #E2E8F0", borderRadius: 8, padding: "10px 14px" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                        <span style={{ fontWeight: 600, fontSize: 13, color: "#1E293B" }}>
                          #{i + 1} {s.site_id}
                        </span>
                        <span style={{ color: "#185FA5", fontWeight: 600, fontSize: 12 }}>{s.kesinti_sayisi} kesinti</span>
                      </div>
                      <div style={{ fontSize: 11, color: "#94A3B8", marginTop: 2 }}>Toplam Süre: {s.toplam_sure} sa</div>
                    </div>
                  ))}
                </div>
              )}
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