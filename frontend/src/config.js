// Proje 2 - Frontend merkezi konfigürasyonu.
// Bölge / il / cluster adları ve uygulama başlığı TEK yerde tutulur (anonim veriler).
// Gerçek veriyle çalışan sürüme (Proje 1) geçişte sadece bu dosya değiştirilir.

export const UYGULAMA_KISA_ADI = "BAZ-ANALİZ";
export const UYGULAMA_BASLIK = "BAZ İSTASYONU KESİNTİ ANALİZ SİSTEMİ";
export const BOLGE = "BOLGE-1";

// İller (DB'deki "il" kolonu değerleri) ve her ilin cluster adı
export const ILLER = ["İL-A", "İL-B", "İL-C", "İL-D"];
export const IL_CLUSTER = {
  "İL-A": "İL-A Merkez",
  "İL-B": "İL-B Merkez",
  "İL-C": "İL-C Merkez",
  "İL-D": "İL-D Merkez",
};
export const ILLER_ALT_BASLIK = ILLER.join(" · ");

export const CLUSTER_RENK = {
  "İL-A Merkez": "#185FA5",
  "İL-B Merkez": "#1D9E75",
  "İL-C Merkez": "#D85A30",
  "İL-D Merkez": "#EF9F27",
};

// AVB (Cluster_Bazlı_Özet) cluster renkleri
export const AVB_CLUSTER_RENK = {
  "A_1": "#185FA5", "A_2": "#1D9E75", "İL-B": "#E24B4A", "İL-D": "#EF9F27", "İL-C": "#7B3F00",
};

// Şematik haritada il etiketlerinin konumları (bkz. ilGeoJSON.js)
export const IL_ETIKET_KONUM = [
  { ad: "İL-A", lat: 39.95, lng: 31.6 },
  { ad: "İL-B", lat: 39.94, lng: 32.81 },
  { ad: "İL-C", lat: 39.95, lng: 34.0 },
  { ad: "İL-D", lat: 39.95, lng: 35.2 },
]

// Frontend ve API aynı Cloud Run servisinden sunulur -> göreli adres yeterli.
// AVB aylık cluster puanı renk eşikleri (yapay puan kuralına göre: ayda en fazla ~30 x 0,15 = 4,5)
export const AVB_PUAN_IYI = 3.4;
export const AVB_PUAN_ORTA = 2.6;
export const API = "";
