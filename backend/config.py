"""
Proje 2 - Merkezi konfigürasyon.

Bölge / il / cluster tanımları ve ortam değişkenleri TEK yerde tutulur. Kodun geri
kalanı bu sabitleri kullanır; böylece sistem başka bir bölgeye ya da gerçek veriye
(Proje 1) sadece bu dosya + ortam değişkenleri değiştirilerek uyarlanabilir.
Bu repodaki tüm coğrafi adlar anonimdir (İL-A ... İL-D).
"""
import os
import secrets

# ---------------------------------------------------------------- uygulama
UYGULAMA_ADI = os.environ.get("UYGULAMA_ADI", "Baz İstasyonu Kesinti Analiz Sistemi")
UYGULAMA_KISA_ADI = os.environ.get("UYGULAMA_KISA_ADI", "BAZ-ANALIZ")

# JWT anahtarı: üretimde MUTLAKA ortam değişkeninden verilmelidir. Verilmezse her
# açılışta rastgele üretilir (geliştirme ortamı; yeniden başlatmada oturumlar düşer).
SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_urlsafe(48)
if not os.environ.get("SECRET_KEY"):
    print("[config] UYARI: SECRET_KEY tanımlı değil, geçici rastgele anahtar kullanılıyor.")

# CORS: virgülle ayrılmış izinli kökler (frontend aynı Cloud Run servisinden
# sunulduğunda gerekmez; yerel geliştirme için localhost:3000 varsayılan).
CORS_ORIGINS = [o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]

# ---------------------------------------------------------------- bölge / il / cluster
BOLGE = os.environ.get("BOLGE", "BOLGE-1")

# İl kanonik adları: anahtar = Türkçe karakterden arındırılmış BÜYÜK harf (bkz.
# excel_motor._il_anahtar), değer = sistemde kullanılan görünen ad.
IL_KANONIK = {
    "IL-A": "İL-A",
    "IL-B": "İL-B",
    "IL-C": "İL-C",
    "IL-D": "İL-D",
}
ILLER = list(IL_KANONIK.values())

# Birden fazla cluster'a bölünen il ve o ilin ilçe -> cluster dağılımı.
# (Diğer illerde cluster dağılımı = "<İL> Merkez".)
COKLU_CLUSTER_IL = "İL-A"
COKLU_CLUSTER_ILCELERI_1 = ("A-Merkez", "A-Kuzey")   # -> A_1
COKLU_CLUSTER_1 = "A_1"
COKLU_CLUSTER_2 = "A_2"                              # varsayılan

# Bölgenin illeri ve cluster'ları (KPI / kesinti çapraz analizi için)
BOLGE_IL_ESLESME = {BOLGE: ILLER}
BOLGE_CLUSTER_ESLESME = {BOLGE: [f"{il} Merkez" for il in ILLER]}

# AVB raporu (Ham_Data / Cluster Kayıp Analizi) cluster adı -> revize AVB sheet adı
AVB_CLUSTER_SIRASI = ["A_1", "A_2", "İL-B", "İL-C", "İL-D"]
AVB_CLUSTER_ESLESME = {c: c for c in AVB_CLUSTER_SIRASI}

# AVB sheeti: bu yıldan ÖNCEKİ yılların AVB verisi revize şablonunda "dondurulmuş" olarak
# durur (birebir kopyalanır, DB'den uzatılmaz); bu yıl ve sonrası DB'deki avb_ham ile uzatılır.
AVB_CANLI_YIL = int(os.environ.get("AVB_CANLI_YIL", "2026"))
# Günlük AVB puanı (yapay kural; gerçek şirket değerleri kullanılmaz):
# HEDEF_2 tutarsa AVB_PUAN_H2, yalnız HEDEF_1 tutarsa AVB_PUAN_H1, hiçbiri tutmazsa 0.
AVB_PUAN_H1 = float(os.environ.get("AVB_PUAN_H1", "0.10"))
AVB_PUAN_H2 = float(os.environ.get("AVB_PUAN_H2", "0.15"))
