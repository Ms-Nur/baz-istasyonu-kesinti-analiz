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
2. **Revize Yükle:** `ornek_veri/revize/revize_2025.xlsx` (yıl 2025), sonra `revize_2026.xlsx` (yıl 2026)
3. **Admin → İl/Cluster Yenile** (revize satırlarına il bilgisini referanstan işler)
4. **Veri Yükle:** `ornek_veri/gunluk_data/data_2026-12-09/10/11.xlsx` + `cluster_kayip_2026-12-09_11.xlsx`
5. **AVB Yükle:** `ornek_veri/avb/*.xlsx` (2026 Ocak–Kasım)
6. **Admin → KPI Excel Yükle:** `ornek_veri/kpi_bolge_BOLGE-1.xlsx`

## Yapay veri üretimi

```bash
cd veri_uretici
CIKTI=cikti python yapay_veri_uret.py          # revize, günlük data, referans, cluster kayıp
python ek_veri_uret.py cikti cikti             # aylık AVB raporları + KPI exceli
cd ../frontend/src && python ../../veri_uretici/geojson_uret.py   # şematik harita
```
Üreteç; zayıf akülü (kısa backup) ve klima sorunlu senaryo sahaları, fırtına (anomali) günleri, gece yarısını aşan kesintiler ve elenmesi gereken gürültü alarmları içerir. Doğru cevap üretici tarafından bilindiği için algoritmaların doğruluğu ölçülebilir.

![Şematik harita](docs/sematik_harita.png)
