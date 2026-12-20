# Baz İstasyonu Kesinti Analiz Sistemi

Bilgisayar Mühendisliği Yüksek Lisans Bitirme Projesi.

İl bazlı baz istasyonu kesintilerini günlük ham alarm verisinden otomatik işleyen, kök sebep sınıflandırması yapan, enerji (akü/backup) ve sıcaklık (klima) kaynaklı riskli sahaları takip eden, şebeke KPI'larını (trafik availability, drop, ses/veri trafiği) teknoloji bazında analiz eden web tabanlı karar destek panosu.

> **Veri gizliliği:** Bu repodaki tüm veriler **yapay olarak üretilmiştir** (`veri_uretici/`). Saha kodları rastgele 5 karakterlik harf+rakam dizileridir, iller/ilçeler (İL-A…İL-D) ve harita şematiktir; gerçek bir kurum, bölge veya kişiyle ilişkisi yoktur. Gizli bilgiler (veritabanı adresi, JWT anahtarı, SMTP) kodda tutulmaz, ortam değişkenlerinden okunur.

## Mimari

| Katman | Teknoloji |
|---|---|
| Arayüz | React 19, Leaflet (harita) |
| API | Python 3.11, FastAPI, pandas, openpyxl, matplotlib |
| Veritabanı | PostgreSQL (Supabase) |
| Çalışma ortamı | Docker → Google Cloud Run (frontend + API tek servis) |
| Güvenlik | JWT + bcrypt, 3 rol: görüntüleyen / yetkili / admin |
| CI | GitHub Actions (Supabase keep-alive) |

## Klasör yapısı

```
backend/            FastAPI uygulaması
  config.py         Bölge/il/cluster tanımları + ortam değişkenleri (tek merkez)
  main.py           API uç noktaları
  excel_motor.py    ETL: data.xlsx okuma, mains eşleştirme, gün parçalama, sınıflandırma
  export_motor.py   Revize/Özet Format/AVB Excel rapor üretimi
  veritabani.py     PostgreSQL şeması ve toplu (bulk) yazma
  admin_olustur.py  İlk admin kullanıcısı (şifre ortam değişkeninden)
  analitik/         Akademik katkı modülleri: aku_ml, kpi_anomali, oncelik (AHP/TOPSIS)
  deneyler/         Performans ve gürültü/dayanıklılık deney scriptleri + sonuclar.json
  data/             Şablonlar: referans.xlsx, revize_2025/2026.xlsx (yapay)
frontend/           React arayüzü (src/config.js: bölge/il adları)
ornek_veri/         Sisteme yüklenecek yapay örnek dosyalar
veri_uretici/       Yapay veri ve şematik harita üreteçleri (seed sabit, tekrarlanabilir)
.github/workflows/  Supabase keep-alive görevi
```

## Algoritmalar (özet)

1. **Tekilleştirme:** Sadece "BUTUN SEKTORLER SERVIS DISI" alarmları, saha başına en uzun kayıt.
2. **Mains eşleştirme:** Sınıf 0 (kesinti mains aktifken başlamış, taşma minimize) / Sınıf 1 (mains bitişinden ≤15 dk sonra, gecikme minimize); <5 dk anlık alarmlar elenir.
3. **Backup süresi** = kesinti başlangıcı − mains başlangıcı → <1 sa / 1–2 sa / >2 sa kırılımı.
4. **Gün parçalama:** Gece yarısını aşan kesintiler gün bazında bölünür (5 dk tolerans).
5. **Kural tabanlı kök sebep:** problem kodu + gelir (≥5M) + SPOF → ENERJİ / ENERJİ Tİ / HW / SW / FİBER / ...
6. **Etki ağırlığı** = süre × gelir (sektör kesintisinde ÷8), yıllık paya göre 2W%.
7. **Akü risk modeli:** son 3 enerji kesintisinin ortalama backup'ı ≤60 dk Kritik, ≤120 dk Uyarı; aksiyon sonrası durum makinesi.
8. **Sıcaklık risk modeli**, **cluster tekrarlı saha (streak) tespiti**, **KPI medyan / kümülatif medyan / YoY**.

## Kurulum

### 1. Veritabanı (Supabase)
Yeni proje → **Connect → Connection string → URI → Session pooler** adresini alın (şifreyi yerleştirin). Tablolar uygulama ilk açıldığında otomatik oluşur.

### 2. Yerel çalıştırma
```bash
cd backend
pip install -r requirements.txt
export DATABASE_URL="postgresql://..."  SECRET_KEY="uzun-rastgele-metin"
ADMIN_SIFRE="GucluSifre123" python admin_olustur.py
uvicorn main:app --reload --port 8080
# ayrı terminalde
cd frontend && npm ci && npm start      # http://localhost:3000
```

### 3. Google Cloud Run (tek servis)
```bash
gcloud run deploy baz-analiz --source . --region europe-west1 --allow-unauthenticated \
  --min-instances 0 --set-env-vars "DATABASE_URL=...,SECRET_KEY=..."
```

## İlk veri yükleme sırası (Admin ile giriş yaptıktan sonra)

1. **Veri & İndirme → Referans Yükle:** `ornek_veri/referans.xlsx`
2. **Revize Yükle:** `ornek_veri/revize/revize_2024.xlsx` (yıl 2024) → `revize_2025.xlsx` (2025) → `revize_2026.xlsx` (2026); her biri bitince sıradakine geçin
3. **Admin → İl/Cluster Yenile** (revize satırlarına il bilgisini referanstan işler)
4. **Veri Yükle (sadece Cluster Kayıp):** `ornek_veri/cluster_kayip/cluster_kayip_gecmis_2026-11-09_2026-12-08.xlsx` (son 30 günün kayıp geçmişi)
5. **Veri Yükle:** `ornek_veri/gunluk_data/data_2026-12-09/10/11.xlsx` + `ornek_veri/cluster_kayip/cluster_kayip_2026-12-09/10/11.xlsx`
6. **AVB Yükle:** `ornek_veri/avb/AVB_RAPORU_2024/2025/2026.xlsx`
7. **Admin → KPI Excel Yükle:** `ornek_veri/kpi_bolge_BOLGE-1.xlsx`

## Veri modeli notları

- **3G/4G DATA LOST TRAFİK** MB cinsindendir: `saha günlük medyan trafiği × kesinti saati / 24 × saat profili` (sektör kesintisinde ×0,3).
- **CLUSTER ETKİ %** = sahanın o günkü kaybı / aynı gün aynı cluster'daki TÜM sahaların kaybı × 100 (cluster başına toplam %100). Her gün iş emri açılmamış küçük kayıplar da (arka plan) üretilir; bunlar "yansımayan sahalar" analizine düşer.
- **Trafik availability (AVB)** = 100 − cluster kaybı / cluster toplam trafiği × 100; hedef-1/2 = yıllık P25/P50.
- KPI exceli gerçek formattaki gibi karışık sayı biçimleri içerir (`99,973` metin ve noktası düşmüş `99973`); sistem bunları normalize eder.

## Akademik analiz modülleri ("🎓 Akademik Analiz" sekmesi)

| Modül | Yöntem | Değerlendirme |
|---|---|---|
| `analitik/aku_ml.py` | Sonraki enerji kesintisinde backup ≤ 60 dk tahmini; 17 özellik (son 3 ort. backup, backup eğimi, akü tipi/adedi, mevsim, kesinti sıklığı…), Lojistik Regresyon ve Random Forest | Zamana göre ayrım (eğitim < son yıl ≤ test); Precision/Recall/F1, ROC-AUC, PR-AUC; mevcut kural tabanlı yöntemle karşılaştırma |
| `analitik/kpi_anomali.py` | Kayan medyan (önceki 28 gün) + robust z (z ≤ −3); karşılaştırma: STL (periyot 7, trend 31, z ≤ −5) ve Isolation Forest | KPI'dan bağımsız "olay günleri" (kesinti kayıtlarında günlük data kaybının en yüksek %3'ü) ile P/R/F1; her anomali günü kesintilerle eşleştirilir |
| `analitik/oncelik.py` | AHP (Saaty 1–9, özvektör, CR) + TOPSIS; 7 kriter (gelir, SPOF, kesinti sayısı/süresi, ort. backup, 3G ve 4G data kaybı) | Mevcut "Σ süre × gelir" sırasıyla Spearman ρ ve ilk 10 örtüşmesi |
| `deneyler/gurultu_testi.py` | Geçmiş kayıtların %0–30'u bozulur (eksik mains, saat kayması, yanlış kök sebep, anlık alarm) | Kural / LR / RF test F1'i (5 tekrar ort. ± std) |
| `deneyler/gercek_yukleme_olcum.py` | Gerçek proje dosyaları (revize, AVB) sistemin kendi yazma fonksiyonlarıyla canlı Supabase'e iki modda yüklenir: tek tek (paket=1) ve paketli (paket=1000); geçici şemada, canlı veriye dokunmadan | Ölçülen süre (sn), ölçülen ağ gecikmesi (RTT), hızlanma; gerçek kayıtlardan 60/175/350 sahalık alt kümelerde algoritma süreleri |

Deneyleri yeniden üretmek (sonuçlar `backend/deneyler/sonuclar.json`'a ve veritabanındaki `deney_sonuclari` tablosuna yazılır, arayüz buradan okur):
```bash
cd backend
DATABASE_URL=... python -m deneyler.gurultu_testi
DATABASE_URL=... python -m deneyler.gercek_yukleme_olcum   # canlı Supabase'de ölç (Cloud Shell)
```

## Yapay veri üretimi

```bash
cd veri_uretici
CIKTI=cikti python yapay_veri_uret.py     # 2024-2026 revize, günlük data, cluster kayıp, AVB, KPI, referans
cd ../frontend/src && python ../../veri_uretici/geojson_uret.py   # şematik harita
```
Üreteç (seed sabit, tekrarlanabilir); akü sağlık/yaşlanma modeli (backup = kapasite × sağlık × mevsim × yük; sağlık yıllık %6–22 düşer, %25'te akü yenilenir), zayıf akülü (hızlı yaşlanan) ve klima sorunlu senaryo sahaları, fırtına (anomali) günleri, gece yarısını aşan kesintiler ve elenmesi gereken gürültü alarmları içerir. Doğru cevap üretici tarafından bilindiği için algoritmaların doğruluğu ölçülebilir.

![Şematik harita](docs/sematik_harita.png)
