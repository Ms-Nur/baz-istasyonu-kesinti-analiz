import os
import re
import psycopg2
import psycopg2.extras
import pandas as pd
from datetime import datetime
from excel_motor import guvenli_tarih_parse, hafta_no, ay_ismi

# Supabase/Postgres bağlantı adresi - Supabase projenizin Settings > Database >
# Connection string (URI) kısmındaki adres bu ortam değişkenine yazılmalı
# (Render'da Environment sekmesinden DATABASE_URL olarak tanımlanır).
DATABASE_URL = os.environ.get("DATABASE_URL", "")
# Toplu yazmada bir pakette gönderilen satır sayısı (her paket = 1 sunucu gidiş-dönüşü).
# Performans deneyinde 1 yapılarak eski "satır satır" yazma birebir aynı SQL ile ölçülür.
PAKET_BOYUTU = int(os.environ.get("PAKET_BOYUTU", "1000"))

_SORU_ISARETI = re.compile(r"\?")


class _UyumluImlec:
    """sqlite3 cursor API'sine uyumlu ince bir psycopg2 cursor sarmalayıcısı.
    Projedeki yüzlerce '?' placeholder'lı SQL sorgusu TEK SATIRI DEĞİŞTİRİLMEDEN
    çalışsın diye var - Postgres %s placeholder bekler, sqlite3 ise ?.
    """
    def __init__(self, gercek_imlec):
        self._c = gercek_imlec

    @staticmethod
    def _donustur(sorgu):
        # Sorgudaki gerçek '%' karakterleri (ör. LIKE '%ELEKTRIK%') psycopg2 tarafından
        # placeholder sanılmasın diye önce '%%' yapılır, sonra '?' -> '%s'. Bu kaçış
        # yapılmazsa parametreli sorgularda "list/tuple index out of range" hatası alınır
        # (Akü Takip ve Genel Saha Backup ekranları bu yüzden boş dönüyordu).
        return _SORU_ISARETI.sub("%s", sorgu.replace("%", "%%"))

    def execute(self, sorgu, parametreler=None):
        if parametreler is None:
            return self._c.execute(_SORU_ISARETI.sub("%s", sorgu))
        return self._c.execute(self._donustur(sorgu), parametreler)

    def executemany(self, sorgu, parametre_listesi):
        # execute_batch: satırları 1000'lik paketlerle gönderir. Uzak DB'de (Supabase)
        # satır başına ayrı gidiş-dönüş yapan executemany'ye göre çok daha hızlıdır.
        return psycopg2.extras.execute_batch(self._c, self._donustur(sorgu), list(parametre_listesi), page_size=PAKET_BOYUTU)

    def __getattr__(self, ad):
        return getattr(self._c, ad)

    def __iter__(self):
        return iter(self._c)


class _UyumluBaglanti:
    """sqlite3.Connection API'sine uyumlu ince bir psycopg2 connection sarmalayıcısı.
    autocommit=True ile açılır: sqlite3'ün varsayılan davranışına benzer şekilde, bir
    satırdaki hata (ör. UNIQUE ihlali) sadece o satırı etkiler - Postgres'te aksi halde
    transaction içinde bir hatadan sonra elle rollback yapılmadan hiçbir komut
    çalışmaz ve önceden başarıyla eklenmiş satırlar da geri alınırdı.
    """
    def __init__(self, gercek_baglanti):
        self._conn = gercek_baglanti
        self.row_factory = None  # sqlite3 uyumluluğu için - artık kullanılmıyor (RealDictCursor zaten dict döner)

    def cursor(self):
        return _UyumluImlec(self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor))

    def __getattr__(self, ad):
        return getattr(self._conn, ad)


def baglanti_olustur():
    """Veritabanı bağlantısı açar (Supabase Postgres)."""
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL ortam değişkeni tanımlı değil - Supabase bağlantı adresini ayarlayın")
    gercek = psycopg2.connect(DATABASE_URL)
    gercek.autocommit = True
    return _UyumluBaglanti(gercek)


def df_oku(sql: str, conn, params=None) -> pd.DataFrame:
    """pd.read_sql / pd.read_sql_query yerine kullanılır. pandas artık (2.x) ham
    DBAPI2 bağlantılarını (SQLAlchemy veya sqlite3.Connection dışında) desteklemediği
    için DataFrame cursor üzerinden elle kurulur. İmza pd.read_sql ile BİREBİR aynıdır
    (sql, conn, params=params) - çağıran koddaki tüm yerlerde sadece fonksiyon adı
    'pd.read_sql'/'pd.read_sql_query' -> 'df_oku' olarak değişir, argüman sırası aynı kalır.
    """
    cur = conn.cursor()
    cur.execute(sql, params or [])
    satirlar = cur.fetchall()
    if not satirlar:
        kolonlar = [d[0] for d in (cur.description or [])]
        return pd.DataFrame(columns=kolonlar)
    return pd.DataFrame([dict(r) for r in satirlar])


def _kolonlari_al(cursor, tablo: str) -> set:
    """PRAGMA table_info(tablo) yerine - Postgres information_schema.columns kullanır."""
    cursor.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name=? AND table_schema=current_schema()",
        (tablo,)
    )
    return {(r['column_name'] if isinstance(r, dict) else r[0]) for r in cursor.fetchall()}


def tablo_olustur():
    """
    Tüm tabloları oluşturur (yoksa). Her satır data.xlsx'ten gelen bir kesinti
    kaydını temsil eder. Daha önce ayrı tek seferlik scriptlerle (aku_tablo_olustur.py,
    manuel_saha_olustur.py, aksiyon_guncelle.py, aut_hazirla.py) oluşturulan
    aku_notlar / sicaklik_notlar / manuel_sahalar / kullanicilar tabloları da artık
    burada merkezi olarak oluşturuluyor - Render/Supabase gibi temiz bir ortamda tek
    bir uygulama başlangıcında (startup event) tüm şema hazır olur, ayrı script
    çalıştırmaya gerek kalmaz.
    """
    conn = baglanti_olustur()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS kesintiler (
            id SERIAL PRIMARY KEY,
            week TEXT,
            tarih TEXT,
            il TEXT,
            ilce TEXT,
            cluster TEXT,
            cluster_dagilimi TEXT,
            site_id TEXT,
            problem_turu TEXT,
            reason_yeni_format TEXT,
            mains_baslangic TEXT,
            kesinti_baslangic TEXT,
            kesinti_bitis TEXT,
            kesinti_sure TEXT,
            kesinti_sure_saat REAL,
            backup TEXT,
            mudahale_suresi TEXT,
            gelir REAL,
            agirlik REAL,
            spof REAL,
            sabit_jen TEXT,
            aciklama TEXT,
            aksiyon TEXT,
            data3g REAL,
            data4g REAL,
            etki3g REAL,
            etki4g REAL,
            toplam_data_lost_kayip REAL,
            teknoloji TEXT,
            ekipman TEXT,
            aku_bilgisi TEXT,
            etki_analiz_kodu TEXT,
            kok_sebep TEXT,
            backup_kirilim TEXT,
            ay TEXT,
            ust_kirilim TEXT,
            alt_kirilim TEXT,
            saha_durumu TEXT,
            toplam_mains_sure_saat TEXT,
            toplam_mains_sayi INTEGER,
            yukleme_tarihi TEXT,
            yil INTEGER,
            renk_mavi INTEGER DEFAULT 0,
            yillik_kesinti_sayisi INTEGER,
            yillik_kod_dagilimi TEXT,
            agirlik_2w_yuzde REAL,
            mains_baslangic_2 TEXT,
            mains_bitis TEXT,
            mains_ie_no TEXT,
            kesinti_2g3g_saat TEXT,
            UNIQUE(site_id, tarih)
        )
    """)
    # Mevcut kurulumlarda (tablo zaten varsa) sonradan eklenen kolonları tamamlar.
    mevcut_kolonlar = _kolonlari_al(cursor, 'kesintiler')
    for kolon, tip in [
        ('mains_baslangic_2', 'TEXT'),
        ('mains_bitis', 'TEXT'),
        ('mains_ie_no', 'TEXT'),
        ('kesinti_2g3g_saat', 'TEXT'),
        ('kirmizi_3g_kaynak', 'INTEGER DEFAULT 0'),
        ('kirmizi_4g_kaynak', 'INTEGER DEFAULT 0'),
    ]:
        if kolon not in mevcut_kolonlar:
            cursor.execute(f"ALTER TABLE kesintiler ADD COLUMN {kolon} {tip}")

    # AVB Ham Data tablosu
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS avb_ham (
            id SERIAL PRIMARY KEY,
            tarih TEXT,
            ay INTEGER,
            bolge TEXT,
            cluster TEXT,
            network TEXT,
            traffic_avb REAL,
            hedef_1 REAL,
            hedef_2 REAL,
            gunluk_kazanilan_puan REAL,
            yukleme_tarihi TEXT,
            UNIQUE(tarih, cluster, network)
        )
    """)

    # Bölge Bazlı Özet tablosu
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bolge_ozet (
            id SERIAL PRIMARY KEY,
            rapor_tarihi TEXT,
            bolge TEXT,
            network TEXT,
            toplam_cluster_sayisi INTEGER,
            aylik_final_puan REAL,
            hedef_1_basari TEXT,
            hedef_2_basari TEXT,
            yukleme_tarihi TEXT,
            UNIQUE(rapor_tarihi, bolge, network)
        )
    """)

    # Cluster Bazlı Özet tablosu
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cluster_ozet (
            id SERIAL PRIMARY KEY,
            rapor_tarihi TEXT,
            bolge TEXT,
            cluster TEXT,
            network TEXT,
            cluster_katsayisi INTEGER,
            toplam_gun INTEGER,
            cluster_gerceklesen_puan REAL,
            hedef_1_basari TEXT,
            hedef_2_basari TEXT,
            yukleme_tarihi TEXT,
            UNIQUE(rapor_tarihi, cluster, network)
        )
    """)

    # Cluster Analiz Raporu - manuel arıza tespiti notları
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cluster_ariza_notlar (
            id SERIAL PRIMARY KEY,
            site_id TEXT NOT NULL,
            cluster TEXT,
            not_metni TEXT,
            ekleyen TEXT,
            tarih TEXT,
            olusturma_tarihi TEXT
        )
    """)

    # Genel Saha Backup Durumları - inline düzenleme override tablosu
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS saha_durumu_override (
            site_id TEXT PRIMARY KEY,
            il TEXT,
            giris_durumu TEXT,
            jen_baglama_durumu TEXT,
            jen_baglanirmi TEXT,
            durum TEXT,
            backup TEXT,
            guncelleyen TEXT,
            guncelleme_tarihi TEXT
        )
    """)
    try:
        cursor.execute("ALTER TABLE saha_durumu_override ADD COLUMN backup TEXT")
    except Exception:
        pass  # kolon zaten varsa (mevcut kurulum) sessizce geç

    # "Sw kaynaklı tarafımıza iş emri yansımamıştır" sahaları
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS yansimayan_sahalar (
            id SERIAL PRIMARY KEY,
            tarih TEXT,
            cluster TEXT,
            network TEXT,
            site_id TEXT,
            etki_yuzde REAL,
            eklenme_tarihi TEXT,
            UNIQUE(tarih, cluster, network, site_id)
        )
    """)

    # KPI Trafik Availability - bölge KPI_Median analizi entegrasyonu.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS kpi_trafik (
            tarih TEXT NOT NULL,
            bolge TEXT NOT NULL,
            yil INTEGER,
            ay TEXT,
            kpi_2g3g REAL,
            kpi_lte REAL,
            data_volume_2g REAL,
            data_volume_3g REAL,
            data_volume_lte REAL,
            ses_trafik_2g REAL,
            ses_trafik_3g REAL,
            ses_trafik_45g REAL,
            drop_2g3g REAL,
            drop_erab REAL,
            yukleme_tarihi TEXT,
            PRIMARY KEY (tarih, bolge)
        )
    """)
    kpi_trafik_kolonlari = _kolonlari_al(cursor, 'kpi_trafik')
    for kolon in ('ses_trafik_2g', 'ses_trafik_3g', 'ses_trafik_45g', 'drop_2g3g', 'drop_erab'):
        if kolon not in kpi_trafik_kolonlari:
            cursor.execute(f"ALTER TABLE kpi_trafik ADD COLUMN {kolon} REAL")

    # KPI Referans/Hedef - bölge+metrik+YIL bazında tek satır. Eski (yıl ayrımı
    # olmayan) şemadan göç mantığı korunur.
    kpi_referans_kolonlari = _kolonlari_al(cursor, 'kpi_referans')
    if kpi_referans_kolonlari and 'yil' not in kpi_referans_kolonlari:
        cursor.execute("ALTER TABLE kpi_referans RENAME TO kpi_referans_eski")
        cursor.execute("""
            CREATE TABLE kpi_referans (
                bolge TEXT NOT NULL,
                metrik TEXT NOT NULL,
                yil INTEGER NOT NULL,
                referans_deger REAL,
                ytd_deger REAL,
                guncelleme_tarihi TEXT,
                PRIMARY KEY (bolge, metrik, yil)
            )
        """)
        cursor.execute("""
            INSERT INTO kpi_referans (bolge, metrik, yil, referans_deger, ytd_deger, guncelleme_tarihi)
            SELECT e.bolge, e.metrik, t.yil, e.referans_deger, e.ytd_deger, e.guncelleme_tarihi
            FROM kpi_referans_eski e
            JOIN (SELECT DISTINCT bolge, yil FROM kpi_trafik) t ON t.bolge = e.bolge
        """)
        cursor.execute("DROP TABLE kpi_referans_eski")
    else:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS kpi_referans (
                bolge TEXT NOT NULL,
                metrik TEXT NOT NULL,
                yil INTEGER NOT NULL,
                referans_deger REAL,
                ytd_deger REAL,
                guncelleme_tarihi TEXT,
                PRIMARY KEY (bolge, metrik, yil)
            )
        """)

    # Kullanıcılar / yetkilendirme
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS kullanicilar (
            id SERIAL PRIMARY KEY,
            kullanici_adi TEXT UNIQUE NOT NULL,
            sifre_hash TEXT NOT NULL,
            ad_soyad TEXT,
            mail TEXT,
            rol TEXT NOT NULL DEFAULT 'goruntuleyen',
            aktif INTEGER NOT NULL DEFAULT 1,
            sifre_sifirlama_token TEXT,
            token_son_tarih TEXT,
            olusturma_tarihi TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    kullanici_kolonlari = _kolonlari_al(cursor, 'kullanicilar')
    for kolon, tanim in [("mail", "TEXT"), ("sifre_sifirlama_token", "TEXT"), ("token_son_tarih", "TEXT")]:
        if kolon not in kullanici_kolonlari:
            cursor.execute(f"ALTER TABLE kullanicilar ADD COLUMN {kolon} {tanim}")

    # Önceden ayrı tek seferlik scriptlerle oluşturulan tablolar - artık merkezi.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS aku_notlar (
            id SERIAL PRIMARY KEY,
            site_id TEXT NOT NULL,
            not_metni TEXT,
            oneri TEXT,
            aksiyon_turu TEXT,
            aksiyon_alindi INTEGER DEFAULT 0,
            tarih TEXT,
            olusturma_tarihi TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sicaklik_notlar (
            id SERIAL PRIMARY KEY,
            site_id TEXT NOT NULL,
            not_metni TEXT,
            aksiyon_turu TEXT,
            aksiyon_alindi INTEGER DEFAULT 0,
            tarih TEXT,
            olusturma_tarihi TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS manuel_sahalar (
            id SERIAL PRIMARY KEY,
            site_id TEXT NOT NULL,
            tip TEXT NOT NULL CHECK(tip IN ('aku', 'sicaklik')),
            aciklama TEXT,
            ekleyen TEXT,
            olusturma_tarihi TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Referans Excel (referans.xlsx) dosyasının kendisi - Cloud Run gibi diski kalıcı
    # olmayan/çoklu-instance ortamlarda, /referans-yukle ile sisteme yüklenen dosya
    # SADECE yerel diske yazılırsa bir sonraki instance/redeploy'da kaybolur. Bu yüzden
    # dosyanın ham baytları da burada (DB'de) tek satır halinde saklanır; uygulama
    # açılışında (startup) buradan yerel diske tekrar yazılır.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS referans_dosya (
            id INTEGER PRIMARY KEY DEFAULT 1,
            veri BYTEA NOT NULL,
            guncelleme_tarihi TEXT
        )
    """)

    # Birikmiş "Cluster Kayıp Analizi.xlsx" dosyası - referans.xlsx ile AYNI sebepten
    # (Cloud Run gibi kalıcı olmayan/çoklu-instance disk) burada da DB'de yedekleniyor.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cluster_kayip_dosya (
            id INTEGER PRIMARY KEY DEFAULT 1,
            veri BYTEA NOT NULL,
            guncelleme_tarihi TEXT
        )
    """)

    # Revize yükleme iş takibi - /revize-yukle artık BackgroundTasks ile çalışıyor
    # (POST hemen is_id döner, asıl işlem arka planda devam eder). Durum bilgisi
    # bellekte (process-local dict) DEĞİL burada tutulur: Cloud Run birden fazla
    # instance çalıştırabilir - POST bir instance'a, sonraki GET /revize-yukle-durum
    # isteği BAŞKA bir instance'a gidebilir; bellekte tutulsaydı o instance bu is_id'yi
    # hiç tanımaz, "Bilinmeyen is_id" hatası verirdi. DB'de tutulduğu için hangi
    # instance'a giderse gitsin aynı sonucu görür.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS revize_yukle_is (
            is_id TEXT PRIMARY KEY,
            durum TEXT NOT NULL,
            sonuc TEXT,
            hata TEXT,
            olusturma_tarihi TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Saha yük dosyası (Akü Takip > Backup ihtiyaç analizi). Dosya belirli aralıklarla
    # yeniden yüklenir; dosyadaki sahalar güncellenir/eklenir, olmayanlar korunur.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS saha_yuk (
            site_id TEXT PRIMARY KEY,
            sehir TEXT,
            yuk_akim REAL,
            model TEXT,
            aku_kapasite REAL,
            guncelleme_tarihi TEXT
        )
    """)
    # Not kutusunun grafikteki yeri (kullanıcı sürükleyerek yerleştirir)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS kpi_not_konum (
            tarih TEXT NOT NULL,
            teknoloji TEXT NOT NULL,
            dx REAL DEFAULT 0,
            dy REAL DEFAULT 0,
            PRIMARY KEY (tarih, teknoloji)
        )
    """)
    # not kutusunun kullanıcı tarafından ayarlanan genişliği (px); yoksa varsayılan
    cursor.execute("ALTER TABLE kpi_not_konum ADD COLUMN IF NOT EXISTS genislik REAL")
    # Akademik Analiz › Deney sonuçları (gürültü testi otomatik güncellenir; performans ölçümü Cloud Shell'den)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS deney_sonuclari (anahtar TEXT PRIMARY KEY, veri TEXT, guncelleme TEXT)
    """)
    # Admin › İşlem geçmişi: kim, neyi, ne zaman yaptı (POST/PUT/DELETE istekleri)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS islem_log (
            id SERIAL PRIMARY KEY,
            zaman TEXT NOT NULL,
            kullanici TEXT,
            yontem TEXT,
            yol TEXT,
            islem TEXT,
            ayrinti TEXT,
            durum INTEGER
        )
    """)
    # Veri & İndirme kapsama haritası: her yüklemenin kapsadığı tarih aralığı (yalnız kayıt amaçlı)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS veri_yukleme_log (
            id SERIAL PRIMARY KEY,
            kaynak TEXT NOT NULL,
            yil INTEGER,
            bas TEXT,
            bit TEXT,
            kayit INTEGER,
            zaman TEXT
        )
    """)
    # KPI Trafik Availability: düşüş günlerine eklenen kısa notlar (grafik ve PNG'de görünür)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS kpi_gun_notlar (
            id SERIAL PRIMARY KEY,
            tarih TEXT NOT NULL,
            teknoloji TEXT NOT NULL,
            not_metni TEXT NOT NULL,
            ekleyen TEXT,
            olusturma_tarihi TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()
    print("Tablolar hazır: kesintiler, avb_ham, bolge_ozet, cluster_ozet, cluster_ariza_notlar, "
          "saha_durumu_override, yansimayan_sahalar, kpi_trafik, kpi_referans, kullanicilar, "
          "aku_notlar, sicaklik_notlar, manuel_sahalar, referans_dosya, cluster_kayip_dosya, revize_yukle_is, saha_yuk, kpi_gun_notlar")


if __name__ == '__main__':
    tablo_olustur()


def _sayi_veya_none(v):
    """Boş/None -> None (NULL), ama 0 / 0.0 GEÇERLİ bir değer olduğundan None'a
    çevrilmez. 'x or None' kalıbı 0 değerini de None yapıyordu (0 data lost /
    0 gelir boş görünüyordu) - bu yüzden explicit kontrol kullanılır."""
    if v is None or v == '':
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    return v


def veri_kaydet(sonuc_df: pd.DataFrame) -> dict:
    """
    excel_motor.sayfa1_oku() çıktısını veritabanına ekler.
    Veritabanında saha + gün başına tek satır tutulur. Kural: aynı saha aynı gün birden
    fazla kesinti varsa KESİNTİ SÜRESİ EN UZUN olan kalır (dosya içinde ve DB'deki
    mevcut kayda karşı); daha kısa olan atlanır.
    """
    conn = baglanti_olustur()
    cursor = conn.cursor()

    eklenen = 0
    atlanan = 0
    degistirilen = 0
    simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    # Dosya içinde aynı saha-gün için en uzun kesinti önce yazılsın (kısalar çakışıp atlanır)
    sonuc_df = sonuc_df.assign(_sure=pd.to_numeric(sonuc_df.get('kesinti_sure_saat'), errors='coerce').fillna(0)) \
        .sort_values('_sure', ascending=False, kind='stable').drop(columns=['_sure'])

    for _, satir in sonuc_df.iterrows():
      for _deneme in range(2):
        try:
            _t_parsed = guvenli_tarih_parse(satir.get('tarih', '')) if satir.get('tarih') else pd.NaT
            _yil_parsed = None if pd.isna(_t_parsed) else _t_parsed.year
            cursor.execute("""
                INSERT INTO kesintiler (
                    week, tarih, il, ilce, cluster, cluster_dagilimi, site_id,
                    problem_turu, reason_yeni_format, mains_baslangic,
                    kesinti_baslangic, kesinti_bitis, kesinti_sure, kesinti_sure_saat,
                    backup, mudahale_suresi, gelir, agirlik, spof, sabit_jen,
                    aciklama, aksiyon, data3g, data4g, etki3g, etki4g,
                    toplam_data_lost_kayip, teknoloji, ekipman, aku_bilgisi,
                    etki_analiz_kodu, kok_sebep, backup_kirilim, ay,
                    ust_kirilim, alt_kirilim, saha_durumu,
                    toplam_mains_sure_saat, toplam_mains_sayi,
                    mains_baslangic_2, mains_bitis, mains_ie_no, kesinti_2g3g_saat,
                    yukleme_tarihi, yil
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                satir.get('week', ''), str(satir.get('tarih', ''))[:10], satir.get('il', ''),
                satir.get('ilce', ''), satir.get('cluster', ''), satir.get('cluster_dagilimi', ''),
                satir.get('site_id', ''), satir.get('problem_turu', ''),
                satir.get('reason_yeni_format', ''), satir.get('mains_baslangic', ''),
                satir.get('kesinti_baslangic', ''), satir.get('kesinti_bitis', ''),
                satir.get('kesinti_sure', ''), satir.get('kesinti_sure_saat', None),
                satir.get('backup', ''), satir.get('mudahale_suresi', ''),
                satir.get('gelir', None) or None, satir.get('agirlik', None) or None,
                satir.get('spof', None) or None, satir.get('sabit_jen', ''),
                satir.get('aciklama', ''), '',
                _sayi_veya_none(satir.get('3g_data_lost', '')), _sayi_veya_none(satir.get('4g_data_lost', '')),
                _sayi_veya_none(satir.get('3g_cluster_etki', '')), _sayi_veya_none(satir.get('4g_cluster_etki', '')),
                _sayi_veya_none(satir.get('toplam_data_lost_kayip', '')),
                satir.get('teknoloji', ''), satir.get('ekipman', ''), satir.get('aku_bilgisi', ''),
                satir.get('etki_analiz_kodu', ''), satir.get('kok_sebep', ''),
                satir.get('backup_kirilim', ''), satir.get('ay', ''),
                satir.get('ust_kirilim', ''), satir.get('alt_kirilim', ''),
                satir.get('saha_durumu', ''), satir.get('toplam_mains_sure_saat', ''),
                satir.get('toplam_mains_sayi', None) or None,
                satir.get('mains_baslangic_2', ''), satir.get('mains_bitis', ''),
                satir.get('mains_ie_no', ''), satir.get('kesinti_2g3g_saat', ''),
                simdi, _yil_parsed
            ))
            eklenen += 1
            break
        except psycopg2.IntegrityError:
            # Aynı saha-gün DB'de var: yeni kesinti daha uzunsa eskisinin yerine geçer
            yeni = pd.to_numeric(satir.get('kesinti_sure_saat'), errors='coerce')
            cursor.execute("SELECT id, kesinti_sure_saat FROM kesintiler WHERE site_id=? AND tarih=?",
                           (satir.get('site_id', ''), str(satir.get('tarih', ''))[:10]))
            mevcut = cursor.fetchone()
            if _deneme == 0 and mevcut and pd.notna(yeni) and float(yeni) > float(mevcut['kesinti_sure_saat'] or 0):
                cursor.execute("DELETE FROM kesintiler WHERE id=?", (mevcut['id'],))
                degistirilen += 1
                eklenen -= 1  # döngüde tekrar eklenince sayaç düzelir (net: değiştirildi)
                continue
            atlanan += 1
            break

    conn.commit()
    conn.close()
    return {'eklenen': eklenen, 'atlanan': atlanan, 'degistirilen': degistirilen}


def data_lost_guncelle(data_lost_sozluk: dict) -> int:
    """
    Cluster Kayıp Analizi dosyasından okunan {(site_id, tarih): {...}} sözlüğünü DB'deki
    MEVCUT kesinti kayıtlarına retroaktif işler (data3g/data4g/etki3g/etki4g/
    toplam_data_lost_kayip). Cluster kayıp analiz dosyası, kesinti verisi (data.xlsx)
    yüklendikten SONRA yüklendiğinde kullanılır - data.xlsx'i tekrar yüklemeye (ve
    UNIQUE(site_id,tarih) kısıtı yüzünden önce tarihi silmeye) gerek kalmadan, o
    tarih+saha için zaten var olan satırları günceller.
    """
    conn = baglanti_olustur()
    c = conn.cursor()
    guncellenen = 0
    for (sid, tarih), kayit in data_lost_sozluk.items():
        data3g = kayit.get('3g_data_lost', '')
        etki3g = kayit.get('3g_etki', '')
        data4g = kayit.get('4g_data_lost', '')
        etki4g = kayit.get('4g_etki', '')
        if pd.isna(data3g):
            data3g = ''
        if pd.isna(etki3g):
            etki3g = ''
        if pd.isna(data4g):
            data4g = ''
        if pd.isna(etki4g):
            etki4g = ''
        if data3g == '' and data4g == '':
            toplam = ''
        else:
            try:
                toplam = round((float(data3g) if data3g != '' else 0) + (float(data4g) if data4g != '' else 0), 4)
            except (TypeError, ValueError):
                toplam = ''
        c.execute(
            "UPDATE kesintiler SET data3g=?, data4g=?, etki3g=?, etki4g=?, toplam_data_lost_kayip=? "
            "WHERE site_id=? AND tarih=?",
            (
                _sayi_veya_none(data3g), _sayi_veya_none(data4g),
                _sayi_veya_none(etki3g), _sayi_veya_none(etki4g),
                _sayi_veya_none(toplam), sid, str(tarih)
            )
        )
        guncellenen += c.rowcount
    conn.commit()
    conn.close()
    return guncellenen


def tum_veriyi_oku() -> pd.DataFrame:
    """Veritabanındaki tüm kesinti kayıtlarını DataFrame olarak döner."""
    conn = baglanti_olustur()
    df = df_oku("SELECT * FROM kesintiler", conn)
    conn.close()
    return df

def yillik_hesaplamalari_guncelle():
    """
    Performans: eskiden her satır için ayrı UPDATE (binlerce Supabase round-trip)
    yapılıyordu - artık tüm satırlar TEK bir UPDATE...FROM (VALUES...) ifadesiyle
    (psycopg2.extras.execute_values) güncelleniyor. Hesaplama mantığı (yıl bazında
    gruplama, site_id bazında sayım ve kod dağılımı) AYNI kalır - sadece DB'ye
    yazma şekli (satır satır döngü -> toplu) değişir. _UyumluImlec sarmalayıcısı
    yerine ham psycopg2 cursor'ı (conn._conn.cursor()) kullanılır çünkü
    execute_values satır verisini doğrudan SQL metnine gömer; '?'->'%s' regex'i
    burada kullanılan değerlerde (serbest metin değil, sayı/metin kolon değerleri)
    risk oluşturmaz ama tutarlılık için diğer iki bulk fonksiyonla aynı yöntem izlenir.

    PERFORMANS (2. tur): 'yillik_kod_dagilimi' eskiden HER SATIR için
    df_yil['site_id'].apply(kod_dagilimi) ile, o satırın site_id'sine göre df_yil'i
    BAŞTAN filtreleyip (df_yil[df_yil['site_id']==site_id]) value_counts
    hesaplıyordu. Aynı site_id'ye ait N satır varsa (ki "yıllık kesinti sayısı"
    kavramının var olma sebebi tam da budur) bu filtreleme+value_counts o site_id
    için N KERE tekrarlanıyordu - O(satır_sayısı^2). Tablodaki satır sayısı arttıkça
    bu adımın süresi kareyle büyüyordu (gözlemlenen: 35.8s -> 46.2s). Şimdi
    df_yil.groupby('site_id')['reason_yeni_format'] ile HER site_id için value_counts
    BİR KEZ hesaplanıp {site_id: dagilim_string} sözlüğüne yazılıyor, satırlara
    .map() ile dağıtılıyor. Gruplanan alt küme (ve dolayısıyla value_counts çıktısı)
    eski filtrelemeyle BİREBİR AYNI olduğundan sonuç değişmez, sadece O(n) olur.
    """
    df = tum_veriyi_oku()
    conn = baglanti_olustur()
    ham_cursor = conn._conn.cursor()

    guncellemeler = []
    for yil in sorted(int(y) for y in df['yil'].dropna().unique()):  # DB'deki tüm yıllar (2024, 2025, 2026...)
        df_yil = df[df['yil'] == yil].copy()
        if df_yil.empty:
            continue

        yillik_sayi = df_yil.groupby('site_id')['site_id'].transform('count')

        kod_dagilimi_sozluk = {}
        for site_id, grup in df_yil.groupby('site_id')['reason_yeni_format']:
            sayim = grup.value_counts()
            kod_dagilimi_sozluk[site_id] = ' | '.join([f"{k}:{v}" for k, v in sayim.items()])

        df_yil['yillik_kesinti_sayisi'] = yillik_sayi
        df_yil['yillik_kod_dagilimi'] = df_yil['site_id'].map(kod_dagilimi_sozluk)

        for idx, satir in df_yil.iterrows():
            guncellemeler.append((
                int(satir['id']),
                int(satir['yillik_kesinti_sayisi']),
                satir['yillik_kod_dagilimi']
            ))

    if guncellemeler:
        psycopg2.extras.execute_values(
            ham_cursor,
            """
            UPDATE kesintiler AS k
            SET yillik_kesinti_sayisi = v.sayi, yillik_kod_dagilimi = v.dagilim
            FROM (VALUES %s) AS v(id, sayi, dagilim)
            WHERE k.id = v.id
            """,
            guncellemeler,
            template="(%s::integer, %s::integer, %s::text)",
            page_size=PAKET_BOYUTU
        )

    conn.commit()
    conn.close()
    print(f"Yıllık hesaplamalar güncellendi: {len(df)} satır, {df['site_id'].nunique()} tekil saha")


def haftalik_kesinti_sayisi_hesapla(week_filtresi: list = None, yil: int = 2026) -> dict:
    df = tum_veriyi_oku()
    df = df[df['yil'] == yil]

    if week_filtresi:
        df_f = df[df['week'].isin(week_filtresi)]
        sayim = df_f.groupby('site_id').size()
        return sayim.to_dict()
    else:
        sayim = df.groupby(['site_id', 'week']).size()
        return {(sid, week): count for (sid, week), count in sayim.items()}

def agirlik_hesapla_guncelle():
    """Agirlik NaN olan satırları hesaplar."""
    conn = baglanti_olustur()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, kesinti_sure_saat, gelir, teknoloji
        FROM kesintiler
        WHERE agirlik IS NULL AND gelir IS NOT NULL AND kesinti_sure_saat IS NOT NULL
    """)
    rows = cursor.fetchall()
    print(f"Ağırlık hesaplanacak satır: {len(rows)}")
    for row in rows:
        id_, sure, gelir, teknoloji = row['id'], row['kesinti_sure_saat'], row['gelir'], row['teknoloji']
        try:
            g = float(gelir)
            s = float(sure)
            if teknoloji and str(teknoloji).upper() == 'SEKTÖR':
                agirlik = s * g / 8
            else:
                agirlik = s * g
            cursor.execute("UPDATE kesintiler SET agirlik = ? WHERE id = ?", (agirlik, id_))
        except:
            pass
    conn.commit()
    conn.close()
    print("Ağırlık güncellendi")


def agirlik_2w_yuzde_guncelle():
    """
    Ağırlık 2W% hesaplar: her satırın ağırlığı / KENDİ YILI içindeki toplam ağırlık
    (yillik_hesaplamalari_guncelle ile aynı per-yıl mantığı). Önceden payda (genel
    toplam) TÜM yıllar birlikte toplanıyordu; bu da farklı bir yılın verisi DB'ye
    eklendikçe aynı sahanın yüzdesinin yapay şekilde küçülmesine sebep oluyordu
    (ör. 2025 kaydı, 2026 verisiyle birlikte toplanan dev bir paydaya bölünüyordu).

    Performans: eskiden her satır için ayrı UPDATE yapılıyordu - artık tüm satırlar
    TEK bir UPDATE...FROM (VALUES...) ifadesiyle (execute_values) güncelleniyor.
    Hesaplama mantığı değişmedi, sadece DB'ye yazma şekli (loop -> bulk) değişti.
    """
    df = tum_veriyi_oku()
    agirlik_sayisal = pd.to_numeric(df['agirlik'], errors='coerce')
    yillik_toplamlar = agirlik_sayisal.groupby(df['yil']).sum().to_dict()

    conn = baglanti_olustur()
    ham_cursor = conn._conn.cursor()

    guncellemeler = []
    for idx, satir in df.iterrows():
        try:
            a = float(satir['agirlik']) if satir['agirlik'] is not None else 0
            genel_toplam = yillik_toplamlar.get(satir['yil'], 0)
            yuzde = (a / genel_toplam) if genel_toplam > 0 else 0
            guncellemeler.append((int(satir['id']), yuzde))
        except:
            pass

    if guncellemeler:
        psycopg2.extras.execute_values(
            ham_cursor,
            """
            UPDATE kesintiler AS k
            SET agirlik_2w_yuzde = v.yuzde
            FROM (VALUES %s) AS v(id, yuzde)
            WHERE k.id = v.id
            """,
            guncellemeler,
            template="(%s::integer, %s::double precision)",
            page_size=PAKET_BOYUTU
        )

    conn.commit()
    conn.close()
    print(f"Ağırlık 2W% güncellendi: {len(guncellemeler)} satır (yıl bazında), yıllık toplamlar: {yillik_toplamlar}")

def mains_3kolon_guncelle(df: pd.DataFrame) -> dict:
    """
    Geriye dönük doldurma: df'teki (site_id, tarih) eşleşen kesintiler satırlarının SADECE
    mains_baslangic_2 / mains_bitis / mains_ie_no kolonlarını UPDATE eder. Eşleşen (site_id,
    tarih) DB'de yoksa o satır atlanır — yeni kayıt eklenmez (bu fonksiyon INSERT yapmaz).
    """
    conn = baglanti_olustur()
    cursor = conn.cursor()
    guncellenen, atlanan = 0, 0
    for _, satir in df.iterrows():
        tarih_str = str(satir.get('tarih', ''))[:10]
        cursor.execute(
            """
            UPDATE kesintiler
            SET mains_baslangic_2 = ?, mains_bitis = ?, mains_ie_no = ?
            WHERE site_id = ? AND tarih = ?
            """,
            (
                satir.get('mains_baslangic_2'), satir.get('mains_bitis'), satir.get('mains_ie_no'),
                satir.get('site_id'), tarih_str
            )
        )
        if cursor.rowcount > 0:
            guncellenen += 1
        else:
            atlanan += 1
    conn.commit()
    conn.close()
    return {"guncellenen": guncellenen, "atlanan": atlanan}


def mains_tum_kolonlar_guncelle(df: pd.DataFrame) -> dict:
    """
    data.xlsx yeniden yüklenmeden, SADECE mains hesaplama mantığında yapılan bir kod
    düzeltmesinden sonra kullanılır: df'teki (site_id, tarih) eşleşen kesintiler
    satırlarının mains_baslangic (legacy N kolonu), mains_baslangic_2, mains_bitis,
    mains_ie_no, toplam_mains_sure_saat, toplam_mains_sayi kolonlarını UPDATE eder.
    Referans dosyasına bağlı alanlara (gelir/spof/il/ilçe/cluster/saha durumu/sabit
    jen/akü bilgisi) HİÇ dokunmaz. Eşleşen (site_id, tarih) DB'de yoksa o satır
    atlanır - yeni kayıt eklenmez (INSERT yapmaz).
    """
    conn = baglanti_olustur()
    cursor = conn.cursor()
    guncellenen, atlanan = 0, 0
    for _, satir in df.iterrows():
        tarih_str = str(satir.get('tarih', ''))[:10]
        cursor.execute(
            """
            UPDATE kesintiler
            SET mains_baslangic = ?, mains_baslangic_2 = ?, mains_bitis = ?, mains_ie_no = ?,
                toplam_mains_sure_saat = ?, toplam_mains_sayi = ?
            WHERE site_id = ? AND tarih = ?
            """,
            (
                satir.get('mains_baslangic'), satir.get('mains_baslangic_2'),
                satir.get('mains_bitis'), satir.get('mains_ie_no'),
                satir.get('toplam_mains_sure_saat'), _sayi_veya_none(satir.get('toplam_mains_sayi', '')),
                satir.get('site_id'), tarih_str
            )
        )
        if cursor.rowcount > 0:
            guncellenen += 1
        else:
            atlanan += 1
    conn.commit()
    conn.close()
    return {"guncellenen": guncellenen, "atlanan": atlanan}

def revize_disinda_kalanlari_sil(df: pd.DataFrame, yil: int, haftalar: list = None) -> int:
    """
    Yüklenen revize excelinde olmayan, ama DB'de o yıla ait kalmaya devam eden
    (site_id, tarih) kayıtlarını siler. Revize o yılın tek doğruluk kaynağıdır;
    revize_df_upsert sadece INSERT/UPDATE yapar, DB'de fazladan kalan satırları
    hiç silmez — bu yüzden indirilen dosyada yüklenenden fazla satır / artık
    revizede olmayan aylar görünmeye devam ediyordu.

    haftalar: verilirse (ör. ['W22','W23']) hem DB taraması hem silme kıyası SADECE
    bu haftalarla sınırlanır. Hafta filtreli (kısmi) bir revize dosyası yüklendiğinde
    (ör. toplantılarda sadece belirli haftalar üzerinde çalışılıp o haftalık dosya
    yüklendiğinde) dosyada bulunmayan DİĞER haftalar "revizede yok" sayılıp
    yanlışlıkla silinmesin diye eklendi. None (varsayılan, tam yıl dosyası
    yüklendiğinde) ise eski davranış: o yılın TÜM satırları kapsama girer.
    """
    conn = baglanti_olustur()
    cursor = conn.cursor()
    revizedeki = set()
    for _, satir in df.iterrows():
        sid = str(satir.get('site_id', '')).strip()
        # revize_df_upsert ile aynı normalize (guvenli_tarih_parse -> ISO YYYY-MM-DD)
        # kullanılmalı, yoksa burada üretilen set DB'deki normalize edilmiş tarihlerle
        # eşleşmez ve her satır "revizede yok" sanılıp yanlışlıkla silinir.
        try:
            t = guvenli_tarih_parse(satir.get('tarih', ''))
            tarih_str = t.strftime('%Y-%m-%d') if not pd.isna(t) else str(satir.get('tarih', ''))[:10]
        except:
            tarih_str = str(satir.get('tarih', ''))[:10]
        if sid and tarih_str and tarih_str not in ('', 'nan', 'None'):
            revizedeki.add((sid, tarih_str))

    if haftalar:
        yer_tutucular = ','.join('?' * len(haftalar))
        cursor.execute(
            f"SELECT id, site_id, tarih FROM kesintiler WHERE yil = ? AND week IN ({yer_tutucular})",
            [yil] + list(haftalar)
        )
    else:
        cursor.execute("SELECT id, site_id, tarih FROM kesintiler WHERE yil = ?", (yil,))
    # Silme kapsamı revize dosyasının TARİH ARALIĞIYLA da sınırlanır: revizenin son
    # tarihinden SONRA günlük data ile eklenmiş kayıtlar (ör. revize 08.12'de bitiyor,
    # 09-11.12 günlük yüklenmiş; aynı hafta W50) "revizede yok" sayılıp silinmez.
    # Revizenin ilk tarihinden önceki kayıtlar da korunur (kısmi dönem dosyası).
    tarihler = sorted(t for _, t in revizedeki)
    ilk_tarih, son_tarih = (tarihler[0], tarihler[-1]) if tarihler else (None, None)
    silinecek_idler = [
        r['id'] for r in cursor.fetchall()
        if (str(r['site_id']).strip(), str(r['tarih'])[:10]) not in revizedeki
        and ilk_tarih is not None and ilk_tarih <= str(r['tarih'])[:10] <= son_tarih
    ]
    if silinecek_idler:
        cursor.executemany("DELETE FROM kesintiler WHERE id = ?", [(i,) for i in silinecek_idler])
        conn.commit()
    conn.close()
    return len(silinecek_idler)


def revize_df_upsert(sonuc_df: pd.DataFrame, yil_varsayilan: int = 2026) -> dict:
    """
    Yüklenen revize excelinden okunan df'i kesintiler tablosuna TOPLU (bulk) yazar.
    UNIQUE(site_id, tarih) ile: varsa ON CONFLICT UPDATE, yoksa INSERT.
    Not: revize excelinde 'Yıl' kolonu yok — tarihten türetilir.

    Performans: eskiden her satır için ayrı SELECT (varlık kontrolü) + ayrı
    INSERT...ON CONFLICT (binlerce satır x ~2 Supabase round-trip) yapılıyordu -
    bu ~25 dakikalık yükleme süresinin ana sebebiydi. Artık:
      1) Varlık kontrolü TEK bir sorguda yapılır (eklenen/güncellenen sayısı için).
      2) Tüm satırlar TEK bir INSERT...VALUES...ON CONFLICT ifadesiyle
         (psycopg2.extras.execute_values) gönderilir.
    ÖNEMLİ: execute_values, her satırın değerlerini (cur.mogrify ile) DOĞRUDAN
    SQL metninin içine gömer. _UyumluImlec sarmalayıcısının execute() metodu ise
    sorgu metnindeki HER '?' karakterini (sqlite uyumluluğu için) kör bir regex'le
    '%s' yapıyor - bu normal parametreli sorgularda sorun değil (veri SQL metninin
    DIŞINDaki parametre listesinde kalır) ama execute_values'ta veri SQL metninin
    İÇİNE gömüldüğü için, aciklama/aksiyon gibi serbest metin kolonlarında geçen
    gerçek bir '?' karakteri (ör. "Sorun giderildi mi?") regex tarafından '%s'ye
    çevrilip bozulurdu. Bu yüzden bu fonksiyon _UyumluImlec'i (conn.cursor())
    DEĞİL, ham psycopg2 cursor'ını (conn._conn.cursor()) kullanır - '?' hiçbir
    zaman sorgu metnine karışmaz, zaten %s placeholder'lı yazılır.

    Dedup: Aynı (site_id, tarih) çifti revize excelinde birden fazla kez geçerse,
    TEK bir INSERT...VALUES...ON CONFLICT ifadesi Postgres'te "ON CONFLICT DO UPDATE
    command cannot affect row a second time" hatası verir (eski satır-satır döngüde
    bu sorun yoktu çünkü her satır ayrı bir komuttu). Bu yüzden bulk'tan önce
    (site_id, tarih) bazında dedup yapılır - excelde en altta/sonda görülen satır
    (en güncel kabul edilerek) kazanır.
    """
    conn = baglanti_olustur()
    ham_cursor = conn._conn.cursor()
    simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    kolonlar = [
        'week','tarih','cluster','cluster_dagilimi','ilce',
        'problem_turu','reason_yeni_format','mains_baslangic','kesinti_baslangic',
        'kesinti_bitis','kesinti_sure','kesinti_sure_saat','backup','mudahale_suresi',
        'gelir','agirlik','spof','sabit_jen','aciklama','aksiyon','data3g','data4g',
        'etki3g','etki4g','toplam_data_lost_kayip','teknoloji','ekipman','aku_bilgisi',
        'etki_analiz_kodu','kok_sebep','backup_kirilim','ay','ust_kirilim','alt_kirilim',
        'saha_durumu','toplam_mains_sure_saat','toplam_mains_sayi',
        'mains_baslangic_2','mains_bitis','mains_ie_no','kesinti_2g3g_saat',
        'kirmizi_3g_kaynak','kirmizi_4g_kaynak',
        'yil','site_id'
    ]
    # Bu kolonlar revize excelinde (özellikle elle eklenen/düzenlenen satırlarda) boş
    # gelebilir ama referans dosyalarından (data.xlsx mains kaydı, AKÜ BİLGİSİ/SAHA DURUMU
    # sheetleri, Cluster Kayıp Analizi) türetildiği için revize yüklemesinde yeniden
    # hesaplanamaz. Boş gelirse DB'deki mevcut (daha önce doğru hesaplanmış) değer korunur,
    # üzerine boş değerle yazılıp silinmez.
    # data3g/data4g/etki3g/etki4g de Cluster Kayıp Analizi (opsiyonel) dosyasından işlenip
    # tutulan değerler — revize excelinde (manuel satırlarda) boş gelirse mevcut DB
    # değeri (ve ona bağlı %10+ kırmızı/mavi boyama) silinmeden korunur.
    # saha_durumu burada YOK: SAHA DURUMU her revize yüklemesinde güncel referansa göre
    # baştan yazılmalı (revize_yukle_oku zaten bunu dolduruyor), bu yüzden boş gelse bile
    # eski DB değeri korunmamalı — referansta artık '-' ise DB de '-' olmalı.
    BOSSA_KORUNACAK_METIN = {'toplam_mains_sure_saat', 'aku_bilgisi'}
    BOSSA_KORUNACAK_SAYISAL = {'toplam_mains_sayi', 'toplam_data_lost_kayip', 'data3g', 'data4g', 'etki3g', 'etki4g'}
    # Postgres'te REAL/INTEGER kolonlara boş string ('') yazılamaz (sqlite3 bunu sessizce
    # kabul ediyordu, Postgres DatatypeMismatch/InvalidTextRepresentation hatası verir).
    # Excel'den boş gelen sayısal alanlar burada None'a çevrilir.
    NUMERIK_KOLONLAR = {
        'kesinti_sure_saat', 'gelir', 'agirlik', 'spof', 'data3g', 'data4g',
        'etki3g', 'etki4g', 'toplam_data_lost_kayip', 'toplam_mains_sayi',
        'kirmizi_3g_kaynak', 'kirmizi_4g_kaynak',
    }
    set_parcalari = []
    for k in kolonlar:
        if k in ('site_id', 'tarih'):
            continue
        if k in BOSSA_KORUNACAK_METIN:
            set_parcalari.append(
                f"{k} = CASE WHEN excluded.{k} IS NULL OR excluded.{k} = '' "
                f"THEN kesintiler.{k} ELSE excluded.{k} END"
            )
        elif k in BOSSA_KORUNACAK_SAYISAL:
            # Sayısal (REAL/INTEGER) kolonlarda literal '' ile karşılaştırma Postgres'te
            # tip hatası verir (sqlite'ta sorun değildi) - Python tarafı zaten boşu None'a
            # çevirdiği için burada sadece IS NULL kontrolü yeterli.
            set_parcalari.append(
                f"{k} = CASE WHEN excluded.{k} IS NULL "
                f"THEN kesintiler.{k} ELSE excluded.{k} END"
            )
        else:
            set_parcalari.append(f"{k}=excluded.{k}")
    set_ifadesi = ", ".join(set_parcalari)

    # Satırları hazırla ve (site_id, tarih) bazında dedup et. Kural: aynı saha aynı gün
    # birden fazla satır varsa KESİNTİ SÜRESİ EN UZUN olan kalır, diğerleri alınmaz
    # (veritabanında saha+gün başına tek satır tutulur).
    satir_sozlugu = {}
    sure_sozlugu = {}
    birlestirilen = 0
    for _, satir in sonuc_df.iterrows():
        # guvenli_tarih_parse: önce ISO (Excel native date) format dayfirst'süz denenir,
        # sadece belirsiz serbest metin ise (ör. '11/09/2026' = 11 Eylül) dayfirst=True'ya
        # düşülür. Ham dayfirst=True tüm ISO tarihleri bozup "hayalet" kayıtlara sebep
        # oluyordu (ör. '2026-01-12' -> '2026-12-01'). Tarih DB'ye normalize edilmiş
        # ISO (YYYY-MM-DD) olarak yazılır, böylece UNIQUE(site_id, tarih) tutarlı olur.
        try:
            tarih_dt = guvenli_tarih_parse(satir.get('tarih', ''))
            if pd.isna(tarih_dt):
                raise ValueError('gecersiz tarih')
            tarih_str = tarih_dt.strftime('%Y-%m-%d')
            yil = tarih_dt.year
        except:
            tarih_str = str(satir.get('tarih', ''))[:10]
            yil = yil_varsayilan
            tarih_dt = pd.NaT

        degerler = []
        for k in kolonlar:
            if k == 'tarih':
                v = tarih_str
            elif k == 'yil':
                v = yil
            elif k == 'week':
                # revize excelinde WEEK boş gelebilir (özellikle elle eklenen satırlarda);
                # tarihten ISO hafta no'su her zaman güvenilir biçimde türetilebildiği için
                # boşsa buradan hesaplanır, Haftalık Kesinti Saha Sayısı'nın boş kalmasını
                # önler (o değer week kolonuna göre ayrıca, sorgu anında hesaplanıyor).
                v = satir.get('week')
                if not v or str(v).strip() in ('', 'nan', 'None'):
                    v = hafta_no(tarih_dt) if not pd.isna(tarih_dt) else ''
            elif k == 'ay':
                # AY da revize excelinde (KOLON_ESLESME ile dogrudan 'AY' basligindan)
                # boş gelebilir; tarihten Türkçe ay ismi her zaman türetilebildiği için
                # boşsa buradan hesaplanır (week ile aynı mantık).
                v = satir.get('ay')
                if not v or str(v).strip() in ('', 'nan', 'None'):
                    v = ay_ismi(tarih_dt) if not pd.isna(tarih_dt) else ''
            else:
                v = satir.get(k)
                if isinstance(v, float) and pd.isna(v):
                    v = None
                elif isinstance(v, bool):
                    v = int(v)
                elif k in NUMERIK_KOLONLAR and isinstance(v, str) and v.strip() in ('', '-', 'nan', 'None'):
                    # Excel'de sayısal alanlarda boş yerine '-' gibi yer tutucular da
                    # kullanılıyor - bunlar Postgres'te REAL/INTEGER kolona yazılamaz.
                    v = None
            degerler.append(v)

        anahtar = (satir.get('site_id'), tarih_str)
        try:
            sure = float(satir.get('kesinti_sure_saat'))
            sure = sure if sure == sure else 0.0
        except (TypeError, ValueError):
            sure = 0.0
        if anahtar in satir_sozlugu:
            birlestirilen += 1
            if sure <= sure_sozlugu[anahtar]:
                continue
        satir_sozlugu[anahtar] = degerler + [simdi]
        sure_sozlugu[anahtar] = sure

    if not satir_sozlugu:
        conn.close()
        return {"eklenen": 0, "guncellenen": 0, "birlestirilen": 0}

    anahtarlar = list(satir_sozlugu.keys())
    degerler_listesi = list(satir_sozlugu.values())

    # Bulk INSERT öncesi hangi (site_id, tarih) çiftlerinin DB'de ZATEN var olduğunu
    # tespit et (eklenen/güncellenen sayısı için - eski kod bunu her satır için ayrı
    # SELECT ile yapıyordu). Binlerce anahtarı doğrudan "WHERE (site_id, tarih) IN
    # (...)" ile TEK sorguya gömmek Postgres'te "stack depth limit exceeded" hatası
    # veriyor (çok uzun IN listesi parser/executor'da derin özyinelemeye sebep
    # oluyor) - bu yüzden anahtarlar önce geçici bir tabloya (TEMP TABLE) toplu
    # yazılır, sonra kesintiler.(site_id,tarih) UNIQUE indeksi üzerinden EXISTS ile
    # karşılaştırılır.
    ham_cursor.execute("CREATE TEMP TABLE _revize_anahtar (site_id TEXT, tarih TEXT)")
    psycopg2.extras.execute_values(
        ham_cursor,
        "INSERT INTO _revize_anahtar (site_id, tarih) VALUES %s",
        anahtarlar,
        page_size=PAKET_BOYUTU
    )
    ham_cursor.execute("""
        SELECT a.site_id, a.tarih FROM _revize_anahtar a
        WHERE EXISTS (
            SELECT 1 FROM kesintiler k WHERE k.site_id = a.site_id AND k.tarih = a.tarih
        )
    """)
    mevcut_anahtarlar = {(r[0], r[1]) for r in ham_cursor.fetchall()}
    guncellenen = len(mevcut_anahtarlar)
    eklenen = len(anahtarlar) - guncellenen

    sorgu = f"""
        INSERT INTO kesintiler ({', '.join(kolonlar)}, yukleme_tarihi)
        VALUES %s
        ON CONFLICT(site_id, tarih) DO UPDATE SET {set_ifadesi}, yukleme_tarihi=excluded.yukleme_tarihi
    """
    psycopg2.extras.execute_values(ham_cursor, sorgu, degerler_listesi, page_size=PAKET_BOYUTU)

    conn.commit()
    conn.close()
    return {"eklenen": eklenen, "guncellenen": guncellenen, "birlestirilen": birlestirilen}


def aku_df_upsert(df: pd.DataFrame) -> dict:
    """AkuTakip excelinden gelen not/aksiyon güncellemelerini aku_notlar tablosuna yazar. Boş satırlar atlanır."""
    conn = baglanti_olustur()
    cursor = conn.cursor()
    simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    eklenen = 0
    for _, satir in df.iterrows():
        not_metni = satir.get('not_metni')
        aksiyon_turu = satir.get('aksiyon_turu')
        bos_not = pd.isna(not_metni) or str(not_metni).strip() == ''
        bos_aksiyon = pd.isna(aksiyon_turu) or str(aksiyon_turu).strip() == ''
        if bos_not and bos_aksiyon:
            continue
        cursor.execute("""
            INSERT INTO aku_notlar (site_id, not_metni, aksiyon_turu, aksiyon_alindi, tarih, olusturma_tarihi)
            VALUES (?,?,?,?,?,?)
        """, (
            satir.get('site_id'),
            '' if bos_not else not_metni,
            '' if bos_aksiyon else aksiyon_turu,
            0 if bos_aksiyon else 1,
            satir.get('tarih', simdi[:10]),
            simdi
        ))
        eklenen += 1
    conn.commit()
    conn.close()
    return {"guncellenen": eklenen}


def yansimayan_sahalar_kaydet(kayitlar: list) -> int:
    """
    kayitlar: [{'tarih','cluster','network','site_id','etki_yuzde'}, ...]
    export_motor._etki_detay_uret() tarafından her AVB üretiminde tespit edilen,
    Cluster Kayıp Analizi dosyasında etkisi olup "tüm kesintiler" tablosunda hiç
    kaydı/iş emri olmayan sahaları yansimayan_sahalar tablosunda üst üste (aynı
    tarih+cluster+network+site_id tekrar gelirse etki_yuzde güncellenir, satır
    çoğaltılmaz) biriktirir.
    """
    if not kayitlar:
        return 0
    conn = baglanti_olustur()
    cursor = conn.cursor()
    simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    for k in kayitlar:
        cursor.execute("""
            INSERT INTO yansimayan_sahalar (tarih, cluster, network, site_id, etki_yuzde, eklenme_tarihi)
            VALUES (?,?,?,?,?,?)
            ON CONFLICT(tarih, cluster, network, site_id) DO UPDATE SET
                etki_yuzde=excluded.etki_yuzde, eklenme_tarihi=excluded.eklenme_tarihi
        """, (k['tarih'], k['cluster'], k['network'], k['site_id'], k['etki_yuzde'], simdi))
    conn.commit()
    conn.close()
    return len(kayitlar)


def saha_durumu_override_sil(site_idler: list) -> int:
    """Genel Saha Backup Durumları'ndan Excel Yükle ile silinen sahaların override
    kaydını da saha_durumu_override tablosundan temizler."""
    if not site_idler:
        return 0
    conn = baglanti_olustur()
    cursor = conn.cursor()
    hedef = [str(s).strip().upper() for s in site_idler]
    cursor.executemany("DELETE FROM saha_durumu_override WHERE site_id=?", [(s,) for s in hedef])
    conn.commit()
    silinen = cursor.rowcount if cursor.rowcount and cursor.rowcount > 0 else len(hedef)
    conn.close()
    return silinen


def yansimayan_sahalar_oku() -> pd.DataFrame:
    """yansimayan_sahalar tablosundaki tüm birikmiş kayıtları (en yeni tarih önce) döner."""
    conn = baglanti_olustur()
    df = df_oku(
        "SELECT tarih, cluster, network, site_id, etki_yuzde, eklenme_tarihi "
        "FROM yansimayan_sahalar ORDER BY tarih DESC, cluster, network, site_id", conn
    )
    conn.close()
    return df


def yansimayan_sahalar_temizle_eslesenler(kayit_var: set) -> int:
    """
    kayit_var: {(SITE_ID_BUYUK_HARF, 'YYYY-MM-DD'), ...} - artık "tüm kesintiler"
    tablosunda kaydı/iş emri bulunan (site_id, tarih) çiftleri. Bu çiftlere ait
    yansimayan_sahalar satırları artık geçersiz (iş emri sonradan girildi)
    olduğundan silinir. export_motor.yansimayan_sahalar_tarat_ve_kaydet() her
    AVB üretiminde çağırır - böylece sonradan eklenen kesinti kayıtları eski
    "yansımayan" birikimini otomatik günceller.
    """
    if not kayit_var:
        return 0
    conn = baglanti_olustur()
    cursor = conn.cursor()
    cursor.execute("SELECT id, tarih, site_id FROM yansimayan_sahalar")
    silinecek = [
        r['id'] for r in cursor.fetchall()
        if (str(r['site_id']).strip().upper(), str(r['tarih'])[:10]) in kayit_var
    ]
    if silinecek:
        cursor.executemany("DELETE FROM yansimayan_sahalar WHERE id=?", [(i,) for i in silinecek])
        conn.commit()
    conn.close()
    return len(silinecek)


def sicaklik_df_upsert(df: pd.DataFrame) -> dict:
    """SicaklikTakip excelinden gelen not/aksiyon güncellemelerini sicaklik_notlar tablosuna yazar. Boş satırlar atlanır."""
    conn = baglanti_olustur()
    cursor = conn.cursor()
    simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    eklenen = 0
    for _, satir in df.iterrows():
        not_metni = satir.get('not_metni')
        aksiyon_turu = satir.get('aksiyon_turu')
        bos_not = pd.isna(not_metni) or str(not_metni).strip() == ''
        bos_aksiyon = pd.isna(aksiyon_turu) or str(aksiyon_turu).strip() == ''
        if bos_not and bos_aksiyon:
            continue
        cursor.execute("""
            INSERT INTO sicaklik_notlar (site_id, not_metni, aksiyon_turu, tarih, olusturma_tarihi, aksiyon_alindi)
            VALUES (?,?,?,?,?,?)
        """, (
            satir.get('site_id'),
            '' if bos_not else not_metni,
            '' if bos_aksiyon else aksiyon_turu,
            satir.get('tarih', simdi[:10]),
            simdi,
            0 if bos_aksiyon else 1
        ))
        eklenen += 1
    conn.commit()
    conn.close()
    return {"guncellenen": eklenen}


def referans_dosya_kaydet_db(dosya_yolu: str) -> None:
    """Yerel diskteki referans.xlsx'in ham baytlarını DB'ye (tek satır, id=1) yazar.
    Cloud Run gibi kalıcı olmayan/çoklu-instance disklerde /referans-yukle sadece
    yerel diske yazarsa, başka bir instance veya yeni bir deploy bu dosyayı hiç
    görmez - bu fonksiyon o yüzden /referans-yukle içinde ek olarak çağrılır."""
    with open(dosya_yolu, 'rb') as f:
        veri = f.read()
    conn = baglanti_olustur()
    c = conn.cursor()
    simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    c.execute("""
        INSERT INTO referans_dosya (id, veri, guncelleme_tarihi)
        VALUES (1, ?, ?)
        ON CONFLICT(id) DO UPDATE SET veri=excluded.veri, guncelleme_tarihi=excluded.guncelleme_tarihi
    """, (psycopg2.Binary(veri), simdi))
    conn.commit()
    conn.close()


def referans_dosya_yukle_db(dosya_yolu: str) -> bool:
    """DB'de kayıtlı referans.xlsx varsa yerel diske yazar. Uygulama başlangıcında
    (startup event) çağrılır, böylece taze bir Cloud Run instance'ı eski/varsayılan
    (git'teki) referans.xlsx ile değil, en son sistem üzerinden yüklenen haliyle açılır."""
    conn = baglanti_olustur()
    c = conn.cursor()
    c.execute("SELECT veri FROM referans_dosya WHERE id=1")
    satir = c.fetchone()
    conn.close()
    if not satir or not satir['veri']:
        return False
    os.makedirs(os.path.dirname(dosya_yolu), exist_ok=True)
    with open(dosya_yolu, 'wb') as f:
        f.write(bytes(satir['veri']))
    return True


def cluster_kayip_kaydet_db(dosya_yolu: str) -> None:
    """Birikmiş Cluster Kayıp Analizi.xlsx'in ham baytlarını DB'ye (tek satır, id=1)
    yazar - referans_dosya_kaydet_db ile aynı sebep/mantık (bkz. o fonksiyonun
    docstring'i). Dosya her güncellendiğinde (yükleme, tarih silme) çağrılmalı."""
    if not os.path.exists(dosya_yolu):
        return
    with open(dosya_yolu, 'rb') as f:
        veri = f.read()
    conn = baglanti_olustur()
    c = conn.cursor()
    simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    c.execute("""
        INSERT INTO cluster_kayip_dosya (id, veri, guncelleme_tarihi)
        VALUES (1, ?, ?)
        ON CONFLICT(id) DO UPDATE SET veri=excluded.veri, guncelleme_tarihi=excluded.guncelleme_tarihi
    """, (psycopg2.Binary(veri), simdi))
    conn.commit()
    conn.close()


def cluster_kayip_yukle_db(dosya_yolu: str) -> bool:
    """DB'de kayıtlı Cluster Kayıp Analizi.xlsx varsa yerel diske yazar. Uygulama
    başlangıcında (startup event) çağrılır - taze bir Cloud Run instance'ı boş/eksik
    dosyayla değil, en son birikmiş haliyle açılsın diye."""
    conn = baglanti_olustur()
    c = conn.cursor()
    c.execute("SELECT veri FROM cluster_kayip_dosya WHERE id=1")
    satir = c.fetchone()
    conn.close()
    if not satir or not satir['veri']:
        return False
    os.makedirs(os.path.dirname(dosya_yolu), exist_ok=True)
    with open(dosya_yolu, 'wb') as f:
        f.write(bytes(satir['veri']))
    return True


def cluster_kayip_db_temizle() -> None:
    """DB'deki Cluster Kayıp Analizi.xlsx yedeğini siler. cluster_kayip_komple_temizle
    (yerel dosyayı silen fonksiyon) ile BİRLİKTE çağrılmalı - yoksa yerel dosya silinse
    bile bir sonraki konteyner başlangıcında DB'deki eski (silinmeden önceki) hal geri
    yüklenir ve komple temizleme etkisiz kalır."""
    conn = baglanti_olustur()
    c = conn.cursor()
    c.execute("DELETE FROM cluster_kayip_dosya WHERE id=1")
    conn.commit()
    conn.close()