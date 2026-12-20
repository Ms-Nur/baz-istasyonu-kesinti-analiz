import pandas as pd
import os
import warnings

warnings.filterwarnings('ignore')

CLUSTER_KAYIP_DOSYA = 'Cluster Kayıp Analizi.xlsx'

# Şablon zamanla sheet adını değiştirmiş olabilir (ör. '3G' -> '2G3G', '4G' -> 'LTE').
# Birikmiş hedef dosyada hep kanonik '3G'/'4G' adları kullanılır; yüklenen YENİ dosyada
# bu adaylardan hangisi varsa o okunur.
SHEET_ADAYLARI = {'3G': ['3G', '2G3G'], '4G': ['4G', 'LTE']}


def _sheet_adi_bul(sheet_isimleri, adaylar):
    """adaylar listesindeki isimlerden sheet_isimleri içinde (boşluk/büyük-küçük harf
    duyarsız) eşleşen ilk gerçek sheet adını döner, yoksa None."""
    normalize_harita = {str(s).strip().lower(): s for s in sheet_isimleri}
    for aday in adaylar:
        gercek = normalize_harita.get(str(aday).strip().lower())
        if gercek is not None:
            return gercek
    return None


def _anahtar_serisi(siteid_serisi, tarih_date_serisi):
    """SITEID+TARIH anahtarını büyük/küçük harf ve baştaki/sondaki boşluktan bağımsız,
    VEKTÖRİZE (satır satır Python döngüsü olmadan) üretir."""
    return list(zip(siteid_serisi.astype(str).str.strip().str.upper(), tarih_date_serisi))


def cluster_kayip_cakisan_tarihleri_bul(yeni_dosya_yolu: str, hedef_dosya_yolu: str = CLUSTER_KAYIP_DOSYA) -> set:
    """Yüklenen dosyadaki (3G/4G) TARIH'lerden, birikmiş hedef dosyada ZATEN kayıtlı
    olanları (date objesi seti olarak) döner. Hiçbir şey YAZMAZ, sadece okur."""
    cakisan = set()
    if not os.path.exists(hedef_dosya_yolu):
        return cakisan
    try:
        mevcut_sheetler = pd.read_excel(hedef_dosya_yolu, sheet_name=None)
    except Exception as e:
        print(f"  Hedef dosya okunamadı (çakışma kontrolü atlandı): {e}")
        return cakisan

    yeni_sheet_isimleri = pd.ExcelFile(yeni_dosya_yolu).sheet_names
    for sheet in ['3G', '4G']:
        kaynak_sheet_adi = _sheet_adi_bul(yeni_sheet_isimleri, SHEET_ADAYLARI[sheet])
        if kaynak_sheet_adi is None:
            continue
        yeni_df = pd.read_excel(yeni_dosya_yolu, sheet_name=kaynak_sheet_adi)
        yeni_df.columns = [str(c).strip() for c in yeni_df.columns]
        if 'TARIH' not in yeni_df.columns:
            continue
        yeni_tarihler = set(pd.to_datetime(yeni_df['TARIH'], errors='coerce').dt.date.dropna())

        mevcut_df = mevcut_sheetler.get(sheet)
        if mevcut_df is None or mevcut_df.empty or 'TARIH' not in mevcut_df.columns:
            continue
        mevcut_tarihler = set(pd.to_datetime(mevcut_df['TARIH'], errors='coerce').dt.date.dropna())
        cakisan |= (yeni_tarihler & mevcut_tarihler)

    return cakisan


def cluster_kayip_guncelle(yeni_dosya_yolu: str, hedef_dosya_yolu: str = CLUSTER_KAYIP_DOSYA, zorla: bool = False):
    """
    Yeni Cluster Kayıp Analizi dosyasındaki 3G ve 4G verilerini mevcut birikmiş dosyaya
    UPSERT eder: yeni dosyada bulunan (SITEID, TARIH) çiftleri için birikmiş dosyadaki
    ESKİ satır(lar) SİLİNİP yenisiyle DEĞİŞTİRİLİR.

    zorla=False (VARSAYILAN): Yüklenen dosyadaki herhangi bir TARIH birikmiş dosyada
    ZATEN varsa, yükleme TAMAMEN REDDEDİLİR - hiçbir satır yazılmaz/değiştirilmez.
    Önceden burada sessiz UPSERT (eskiyi silip yenisini yazma) vardı; bu "aynı günün
    farklı yüklemeleri birbirine mi karıştı, yoksa gerçekten mi değişti" ayrımını
    görünmez kılıyordu - artık aynı tarih tekrar yüklenmek istendiğinde reddedilip
    açıkça uyarılıyor, önce o tarih silinmeli (bkz. /admin/cluster-kayip-tarih-sil).
    zorla=True: eski (UPSERT) davranış - çakışan tarih sessizce değiştirilir.

    PERFORMANS NOTU: İlk sürüm openpyxl ile hücre hücre (satır satır) karşılaştırma ve
    delete_rows kullanıyordu - birikmiş dosya aylar içinde onbinlerce satıra ulaşınca bu
    pratikte donmuş gibi görünecek kadar yavaşlıyordu (çok satır silinecekse delete_rows
    her çağrıda alttaki tüm satırları kaydırdığı için neredeyse O(n²)). Artık tamamen
    pandas (vektörize okuma/filtreleme) ile çalışır, tek seferde okuyup tek seferde yazar.

    Yüklenen dosyada sheet adları '2G3G'/'LTE' olabilir (SHEET_ADAYLARI ile eşlenir);
    birikmiş hedef dosyada her zaman kanonik '3G'/'4G' adları kullanılır.
    """
    if not os.path.exists(yeni_dosya_yolu):
        print(f"Hata: {yeni_dosya_yolu} bulunamadı")
        return {'basarili': False, 'hata': f'{yeni_dosya_yolu} bulunamadı',
                '3g_eklenen': 0, '4g_eklenen': 0, '3g_degistirilen': 0, '4g_degistirilen': 0}

    if not zorla:
        cakisan = cluster_kayip_cakisan_tarihleri_bul(yeni_dosya_yolu, hedef_dosya_yolu)
        if cakisan:
            tarih_str = ', '.join(sorted(t.strftime('%d.%m.%y') for t in cakisan))
            print(f"Yükleme reddedildi - zaten mevcut tarih(ler): {tarih_str}")
            return {
                'basarili': False,
                'hata': f"Yükleme başarısız. Yüklemeye çalıştığınız {tarih_str} dosyası mevcut.",
                'cakisan_tarihler': sorted(t.isoformat() for t in cakisan),
                '3g_eklenen': 0, '4g_eklenen': 0, '3g_degistirilen': 0, '4g_degistirilen': 0
            }

    sonuc = {'basarili': True}
    yeni_sheet_isimleri = pd.ExcelFile(yeni_dosya_yolu).sheet_names

    # Hedefteki TÜM sheetleri (3G/4G + varsa başka) TEK seferde oku - dosya büyükse bile
    # pandas'ın toplu okuyucusu openpyxl'in hücre hücre erişiminden çok daha hızlıdır.
    mevcut_sheetler = {}
    if os.path.exists(hedef_dosya_yolu):
        try:
            mevcut_sheetler = pd.read_excel(hedef_dosya_yolu, sheet_name=None)
        except Exception as e:
            print(f"  Hedef dosya okunamadı, boştan başlanıyor: {e}")
            mevcut_sheetler = {}

    yazilacak_sheetler = dict(mevcut_sheetler)  # 3G/4G dışındaki sheetler (varsa) korunur

    for sheet in ['3G', '4G']:
        print(f"\n{sheet} sheeti işleniyor...")

        # Yüklenen dosyada sheet adı değişmiş olabilir (ör. '3G'->'2G3G', '4G'->'LTE');
        # kaynak_sheet_adi yüklenen dosyadaki gerçek ad, 'sheet' ise hep kanonik ('3G'/'4G') ad.
        kaynak_sheet_adi = _sheet_adi_bul(yeni_sheet_isimleri, SHEET_ADAYLARI[sheet])
        if kaynak_sheet_adi is None:
            print(f"  Uyarı: yüklenen dosyada '{sheet}' için uygun sheet bulunamadı "
                  f"(aranan adaylar: {SHEET_ADAYLARI[sheet]}, dosyadaki sheetler: {yeni_sheet_isimleri}), atlandı.")
            sonuc[f'{sheet.lower()}_eklenen'] = 0
            sonuc[f'{sheet.lower()}_degistirilen'] = 0
            continue

        yeni_df = pd.read_excel(yeni_dosya_yolu, sheet_name=kaynak_sheet_adi)
        yeni_df.columns = [str(c).strip() for c in yeni_df.columns]
        yeni_df['TARIH'] = pd.to_datetime(yeni_df['TARIH'], errors='coerce')
        print(f"  Yeni dosyadan okunan ({kaynak_sheet_adi}): {len(yeni_df)} satır")

        yeni_df['_tarih_date'] = yeni_df['TARIH'].dt.date
        yeni_anahtarlar = set(_anahtar_serisi(yeni_df['SITEID'], yeni_df['_tarih_date']))
        eklenecek_df = yeni_df.drop(columns=['_tarih_date'])

        mevcut_df = mevcut_sheetler.get(sheet)
        degistirilen = 0
        if mevcut_df is not None and not mevcut_df.empty and 'SITEID' in mevcut_df.columns and 'TARIH' in mevcut_df.columns:
            mevcut_df = mevcut_df.copy()
            mevcut_df.columns = [str(c).strip() for c in mevcut_df.columns]
            mevcut_tarih_date = pd.to_datetime(mevcut_df['TARIH'], errors='coerce').dt.date
            mevcut_anahtarlar = _anahtar_serisi(mevcut_df['SITEID'], mevcut_tarih_date)
            silinecek_maske = pd.Series(mevcut_anahtarlar, index=mevcut_df.index).isin(yeni_anahtarlar)
            degistirilen = int(silinecek_maske.sum())
            kalan_df = mevcut_df[~silinecek_maske]
        else:
            kalan_df = pd.DataFrame(columns=eklenecek_df.columns)

        birlesik_df = pd.concat([kalan_df, eklenecek_df], ignore_index=True)
        yazilacak_sheetler[sheet] = birlesik_df

        print(f"  {len(eklenecek_df)} satır yazıldı ({degistirilen} eski satırın yerine) → {hedef_dosya_yolu}")
        sonuc[f'{sheet.lower()}_eklenen'] = max(len(eklenecek_df) - degistirilen, 0)
        sonuc[f'{sheet.lower()}_degistirilen'] = degistirilen

    # Tüm sheetler TEK seferde, tek dosya yazma işlemiyle kaydedilir (sheet başına ayrı
    # ayrı aç/kapat yerine) - I/O'yu minimumda tutar.
    with pd.ExcelWriter(hedef_dosya_yolu, engine='openpyxl') as writer:
        for sheet_adi, df in yazilacak_sheetler.items():
            df.to_excel(writer, sheet_name=sheet_adi, index=False)

    return sonuc


def cluster_kayip_tarih_sil(tarih, hedef_dosya_yolu: str = CLUSTER_KAYIP_DOSYA, bitis=None) -> dict:
    """Birikmiş dosyadan (3G/4G) sadece verilen TARIH'e ait satırları siler. Aynı günü
    düzeltilmiş haliyle tekrar yüklemek için önce bu çağrılmalı (zorla=False artık aynı
    tarihi reddediyor)."""
    tarih_date = pd.to_datetime(tarih).date()
    bitis_date = pd.to_datetime(bitis).date() if bitis else tarih_date  # aralık silme (dahil)
    if not os.path.exists(hedef_dosya_yolu):
        return {'basarili': True, 'silinen': 0, 'not': 'Hedef dosya yok, silinecek bir şey yok'}
    sheetler = pd.read_excel(hedef_dosya_yolu, sheet_name=None)
    silinen_toplam = 0
    for sheet, df in sheetler.items():
        if df is None or df.empty or 'TARIH' not in df.columns:
            continue
        df = df.copy()
        df.columns = [str(c).strip() for c in df.columns]
        tarih_s = pd.to_datetime(df['TARIH'], errors='coerce').dt.date
        maske = (tarih_s >= tarih_date) & (tarih_s <= bitis_date)
        silinen_toplam += int(maske.sum())
        sheetler[sheet] = df[~maske]
    with pd.ExcelWriter(hedef_dosya_yolu, engine='openpyxl') as writer:
        for sheet_adi, df in sheetler.items():
            df.to_excel(writer, sheet_name=sheet_adi, index=False)
    return {'basarili': True, 'silinen': silinen_toplam, 'tarih': str(tarih_date), 'bitis': str(bitis_date)}


def cluster_kayip_komple_temizle(hedef_dosya_yolu: str = CLUSTER_KAYIP_DOSYA) -> dict:
    """Birikmiş Cluster Kayıp Analizi dosyasını (3G/4G, TÜM tarihler) komple siler.
    Dosya bir sonraki yüklemede sıfırdan oluşur. Kirli/şüpheli birikimi tamamen
    sıfırlayıp baştan temiz yüklemeye başlamak için kullanılır."""
    if os.path.exists(hedef_dosya_yolu):
        os.remove(hedef_dosya_yolu)
        return {'basarili': True, 'silindi': True}
    return {'basarili': True, 'silindi': False, 'not': 'Dosya zaten yoktu'}


if __name__ == '__main__':
    # Test: mevcut dosyayı kendisiyle güncellemeye çalış (0 eklenmeli)
    print("=== Cluster Kayıp Analizi Güncelleme Testi ===")
    sonuc = cluster_kayip_guncelle('Cluster Kayıp Analizi.xlsx')
    print(f"\nSonuç: {sonuc}")

    # Mevcut toplam satır sayısını göster
    df3 = pd.read_excel('Cluster Kayıp Analizi.xlsx', sheet_name='3G', usecols=['TARIH'])
    df4 = pd.read_excel('Cluster Kayıp Analizi.xlsx', sheet_name='4G', usecols=['TARIH'])
    print(f"3G toplam satır: {len(df3)}")
    print(f"4G toplam satır: {len(df4)}")