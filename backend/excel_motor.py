import pandas as pd
import re
import warnings

warnings.filterwarnings('ignore')


def _kolon_normalize(deger) -> str:
    """
    Kolon başlıklarını büyük/küçük harf ve ı/İ/I/i farkı gözetmeden karşılaştırmak için
    normalize eder (boşluk/alt çizgi/noktalama da yok sayılır).
    """
    s = str(deger).strip()
    s = s.replace('İ', 'i').replace('I', 'i').replace('ı', 'i')
    s = s.lower()
    return re.sub(r'[^a-z0-9çğöşü]', '', s)


# Referans sheetlerinde "Site ID" karşılığı olarak kabul edilen tüm başlık varyasyonları.
SITE_ID_ADAYLARI = ['Site ID', 'SITE ID', 'SITE_ID', 'SiteID', 'Saha Kodu', 'Saha Adı', 'Saha Adi', 'Saha']


def _kolon_esle(df: pd.DataFrame, esleme: dict) -> pd.DataFrame:
    """
    esleme: {'kanonik_ad': ['aday1', 'aday2', ...]}
    df'teki kolonlardan, normalize edilince adaylardan biriyle eşleşeni bulup kanonik ada
    yeniden adlandırır (büyük/küçük harf ve ı/İ/I/i duyarsız).
    """
    normalize_harita = {_kolon_normalize(c): c for c in df.columns}
    yeniden_adlandir = {}
    for kanonik, adaylar in esleme.items():
        for aday in adaylar:
            gercek_kolon = normalize_harita.get(_kolon_normalize(aday))
            if gercek_kolon is not None:
                yeniden_adlandir[gercek_kolon] = kanonik
                break
    return df.rename(columns=yeniden_adlandir)


def format_saat(toplam_saniye: float) -> str:
    """Saniyeyi SS:DD:SS formatında string'e çevirir."""
    toplam_saniye = int(round(toplam_saniye))
    saat = toplam_saniye // 3600
    dakika = (toplam_saniye % 3600) // 60
    saniye = toplam_saniye % 60
    return f"{saat:02d}:{dakika:02d}:{saniye:02d}"

def hafta_no(tarih) -> str:
    """Tarihten ISO hafta numarası üretir (örn. W22)."""
    if tarih is None:
        return ''
    try:
        return f"W{tarih.isocalendar()[1]:02d}"
    except:
        return ''

AYLAR_TR = {1:'Ocak',2:'Şubat',3:'Mart',4:'Nisan',5:'Mayıs',6:'Haziran',
            7:'Temmuz',8:'Ağustos',9:'Eylül',10:'Ekim',11:'Kasım',12:'Aralık'}


def ay_ismi(tarih) -> str:
    """Tarihten Türkçe ay ismi üretir."""
    if tarih is None:
        return ''
    try:
        return AYLAR_TR[tarih.month]
    except:
        return ''


def backup_kirilim(backup_saniye: float) -> str:
    """Backup süresine göre kategori döner."""
    saat = backup_saniye / 3600
    if saat < 1:
        return '<1 Saat Altı'
    elif saat <= 2:
        return '1-2 Saat Arası'
    else:
        return '>2 Saat Üzeri'


def guvenli_tarih_parse(deger):
    """
    'tarih' değerini güvenli biçimde pandas Timestamp'e çevirir.
    Excel'den native date olarak gelen hücre dtype=str zorlamasıyla zaten
    'YYYY-MM-DD HH:MM:SS' (ISO) string'ine döner. Bu formata dayfirst=True
    uygulamak pandas/dateutil tuhaflığı yüzünden gün/ay'ı YANLIŞ yer değiştirir
    (örn. '2026-01-08' -> '2026-08-01'). Önce ISO format dayfirst'süz denenir;
    gerçekten belirsiz serbest metin ise (örn. '11/09/2026' = 11 Eylül) ancak
    o zaman dayfirst=True'ya düşülür.
    """
    if deger is None:
        return pd.NaT
    s = str(deger).strip()
    if not s or s.lower() in ('nan', 'none', 'nat', ''):
        return pd.NaT
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d'):
        try:
            return pd.to_datetime(s, format=fmt)
        except (ValueError, TypeError):
            pass
    return pd.to_datetime(s, dayfirst=True, errors='coerce')


def etki_analiz_oku(revize_yolu: str) -> pd.DataFrame:
    """revize.xlsx'teki Etki Analiz Kodları sheetini okur."""
    return pd.read_excel(revize_yolu, sheet_name='Etki Analiz Kodları', header=0)

def gelir_sozluk_oku(referans_yolu: str) -> dict:
    """GELİR sheetinden Site ID -> Toplam Gelir sözlüğü üretir."""
    df = pd.read_excel(referans_yolu, sheet_name='GELİR', header=0, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    df = _kolon_esle(df, {'SITE_ID': SITE_ID_ADAYLARI, 'TOPLAM_GELİR': ['TOPLAM_GELİR', 'TOPLAM GELİR']})
    df['SITE_ID'] = df['SITE_ID'].str.strip()
    # Aynı Site ID birden fazla satırda farklı değerle varsa (ör. referans güncellenirken
    # eski satır silinmeyip yeni bir satır eklendiyse), dict() SADECE SON satırı alır -
    # hangisinin "güncel" olduğu satır sırasına bağlı kalır. Bu durumda sonuç beklenmedik
    # (eski) değer olabileceğinden log'a uyarı basılır (/veri-yukle, /referans-yukle
    # sonrası gelirin beklenen değeri almadığı şikayetlerinde teşhis için kullanılır).
    tekrar_eden = df[df.duplicated(subset='SITE_ID', keep=False)]
    if not tekrar_eden.empty:
        for sid, grup in tekrar_eden.groupby('SITE_ID'):
            degerler = grup['TOPLAM_GELİR'].tolist()
            if len(set(degerler)) > 1:
                print(f"gelir_sozluk_oku: UYARI - GELİR sheetinde '{sid}' için birden "
                      f"fazla (ve farklı değerli) satır var: {degerler} - kullanılan "
                      f"(son satır): {degerler[-1]}")
    return dict(zip(df['SITE_ID'], df['TOPLAM_GELİR']))


def spof_sozluk_oku(referans_yolu: str) -> dict:
    """SPOF sheetinden Site ID -> SPOF-1 sözlüğü üretir."""
    df = pd.read_excel(referans_yolu, sheet_name='SPOF', header=0, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    df = _kolon_esle(df, {'SITE ID': SITE_ID_ADAYLARI, 'SPOF-1': ['SPOF-1', 'SPOF1', 'SPOF 1']})
    return dict(zip(df['SITE ID'].str.strip(), df['SPOF-1']))


def saha_durumu_sozluk_oku(referans_yolu: str) -> dict:
    """SAHA DURUMU sheetinden Site ID -> Jen Bağlama Durumu sözlüğü üretir."""
    df = pd.read_excel(referans_yolu, sheet_name='SAHA DURUMU', header=0, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    df = _kolon_esle(df, {'Site ID': SITE_ID_ADAYLARI, 'JEN BAĞLAMA DURUMU': ['JEN BAĞLAMA DURUMU']})
    return dict(zip(df['Site ID'].str.strip(), df['JEN BAĞLAMA DURUMU']))


def saha_durumu_tam_oku(referans_yolu: str) -> pd.DataFrame:
    """SAHA DURUMU sheetini tüm kolonlarıyla okur (Genel Saha Backup Durumları ekranı için)."""
    df = pd.read_excel(referans_yolu, sheet_name='SAHA DURUMU', header=0, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    df = _kolon_esle(df, {
        'Site ID': SITE_ID_ADAYLARI,
        'İL': ['İL', 'IL'],
        'İLÇE': ['İLÇE', 'ILCE'],
        'SAHA TİPİ': ['SAHA TİPİ', 'SAHA TIPI'],
        'BACKUP': ['BACKUP'],
        'JEN BAĞLAMA DURUMU': ['JEN BAĞLAMA DURUMU'],
        'JEN BAĞLANIRMI?': ['JEN BAĞLANIRMI?', 'Jen Bağlanır mı?'],
    })

    if 'BACKUP' in df.columns:
        # BACKUP kolonu "1-2 saat" gibi düz metin değerler içeriyor - olduğu gibi
        # (strip edilmiş) string olarak alınır, saat/süre tipine çevrilmez.
        df['BACKUP'] = df['BACKUP'].apply(lambda v: '' if pd.isna(v) else str(v).strip())
    else:
        print(f"saha_durumu_tam_oku: 'BACKUP' kolonu eşleşmedi, gerçek kolonlar: {list(df.columns)}")

    return df


def saha_durumu_referansa_yaz(referans_yolu: str, guncellemeler: list):
    """
    guncellemeler: [{'site_id':..., 'il':..., 'jen_baglama_durumu':..., 'jen_baglanirmi':..., 'backup':...}, ...]
    SAHA DURUMU sheetinde Site ID eşleşen satırları openpyxl ile günceller, yoksa yeni satır ekler.
    """
    from openpyxl import load_workbook
    wb = load_workbook(referans_yolu)
    ws = wb['SAHA DURUMU']

    basliklar = {}
    for col_idx, hucre in enumerate(ws[1], start=1):
        if hucre.value is not None:
            basliklar[_kolon_normalize(hucre.value)] = col_idx

    def kolon(*adaylar):
        for aday in adaylar:
            idx = basliklar.get(_kolon_normalize(aday))
            if idx is not None:
                return idx
        return None

    col_site = kolon(*SITE_ID_ADAYLARI)
    col_il = kolon('İL', 'IL')
    col_jenbag = kolon('JEN BAĞLAMA DURUMU')
    col_jenbagmi = kolon('JEN BAĞLANIRMI?', 'Jen Bağlanır mı?')
    col_backup = kolon('BACKUP')

    if col_site is None:
        wb.close()
        raise ValueError("SAHA DURUMU sheetinde 'Site ID' kolonu bulunamadı")

    site_satir = {}
    for row_idx in range(2, ws.max_row + 1):
        deger = ws.cell(row=row_idx, column=col_site).value
        if deger is not None and str(deger).strip() != '':
            site_satir[str(deger).strip().upper()] = row_idx

    son_satir = ws.max_row

    for g in guncellemeler:
        sid = str(g.get('site_id', '')).strip()
        if not sid:
            continue
        anahtar = sid.upper()
        if anahtar in site_satir:
            row_idx = site_satir[anahtar]
        else:
            son_satir += 1
            row_idx = son_satir
            ws.cell(row=row_idx, column=col_site, value=sid)
            site_satir[anahtar] = row_idx

        if col_il and g.get('il') is not None:
            ws.cell(row=row_idx, column=col_il, value=g.get('il'))
        if col_jenbag and g.get('jen_baglama_durumu') is not None:
            ws.cell(row=row_idx, column=col_jenbag, value=g.get('jen_baglama_durumu'))
        if col_jenbagmi and g.get('jen_baglanirmi') is not None:
            ws.cell(row=row_idx, column=col_jenbagmi, value=g.get('jen_baglanirmi'))
        if col_backup and g.get('backup') is not None:
            ws.cell(row=row_idx, column=col_backup, value=g.get('backup'))

    wb.save(referans_yolu)
    wb.close()


def saha_durumu_referanstan_sil(referans_yolu: str, silinecek_site_idler: list) -> int:
    """
    Genel Saha Backup Durumları ekranında Excel İndir ile alınan (TAM liste) dosyadan
    bir saha satırı silinip tekrar Excel Yükle yapıldığında, yüklenen dosyada artık
    bulunmayan (silinmiş) sahaların SAHA DURUMU sheetindeki satırını da siler.
    Döner: silinen satır sayısı.
    """
    if not silinecek_site_idler:
        return 0
    from openpyxl import load_workbook
    wb = load_workbook(referans_yolu)
    ws = wb['SAHA DURUMU']

    basliklar = {}
    for col_idx, hucre in enumerate(ws[1], start=1):
        if hucre.value is not None:
            basliklar[_kolon_normalize(hucre.value)] = col_idx

    def kolon(*adaylar):
        for aday in adaylar:
            idx = basliklar.get(_kolon_normalize(aday))
            if idx is not None:
                return idx
        return None

    col_site = kolon(*SITE_ID_ADAYLARI)
    if col_site is None:
        wb.close()
        return 0

    hedef = {str(s).strip().upper() for s in silinecek_site_idler}
    silinecek_satirlar = []
    for row_idx in range(2, ws.max_row + 1):
        deger = ws.cell(row=row_idx, column=col_site).value
        if deger is not None and str(deger).strip().upper() in hedef:
            silinecek_satirlar.append(row_idx)

    # Büyük satır numarasından küçüğe doğru silinir - aksi halde silme sonrası
    # kayan satır indeksleri yanlış satırları silmeye sebep olur.
    for row_idx in sorted(silinecek_satirlar, reverse=True):
        ws.delete_rows(row_idx)

    wb.save(referans_yolu)
    wb.close()
    return len(silinecek_satirlar)


def sabit_jen_sozluk_oku(referans_yolu: str) -> dict:
    """SABİT JENERATÖR DURUMU sheetinden Site ID -> Var/- sözlüğü üretir."""
    df = pd.read_excel(referans_yolu, sheet_name='SABİT JENERATÖR DURUMU', header=0, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    df = _kolon_esle(df, {'SiteID': SITE_ID_ADAYLARI, 'VAR MI?': ['VAR MI?']})
    sozluk = {}
    for _, satir in df.iterrows():
        sid = str(satir['SiteID']).strip()
        var_mi = str(satir['VAR MI?']).strip().upper()
        sozluk[sid] = 'VAR' if var_mi == 'VAR' else '-'
    return sozluk


def aku_sozluk_oku(referans_yolu: str) -> dict:
    """
    AKÜ BİLGİSİ sheetinden Site ID -> 'Lityum:2 | Vla:24' formatlı string sözlüğü üretir.
    Sadece 'Lityum' ve 'Vla' tipleri sayılır, diğerleri (örn 'Akü değil') hariç tutulur.
    """
    df = pd.read_excel(referans_yolu, sheet_name='AKÜ BİLGİSİ', header=0, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    df = _kolon_esle(df, {'Saha Kodu': SITE_ID_ADAYLARI, 'TİP': ['TİP']})
    df = df[~df['TİP'].str.strip().isin(['Akü değil', 'AKÜ DEĞİL', 'akü değil', 'Akü Değil'])]
    sozluk = {}
    gruplu = df.groupby('Saha Kodu')['TİP'].value_counts()
    for (sid, tip), adet in gruplu.items():
        sid = str(sid).strip()
        sozluk.setdefault(sid, []).append(f"{tip}:{adet}")
    return {sid: ' | '.join(parcalar) for sid, parcalar in sozluk.items()}


def saha_bilgileri_sozluk_oku(referans_yolu: str) -> dict:
    """SAHA BİLGİLERİ sheetinden Site ID -> (il, ilce) sözlüğü üretir."""
    df = pd.read_excel(referans_yolu, sheet_name='SAHA BİLGİLERİ', header=0, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    df = _kolon_esle(df, {'SITE_ID': SITE_ID_ADAYLARI, 'CITY': ['CITY'], 'COUNTY': ['COUNTY']})
    sozluk = {}
    for _, satir in df.iterrows():
        sid = str(satir['SITE_ID']).strip()
        sozluk[sid] = (str(satir['CITY']).strip(), str(satir['COUNTY']).strip())
    return sozluk


def cluster_dagilim_sozluk_oku(referans_yolu: str) -> dict:
    """CLUSTER DAĞILIM sheetinden İlçe -> Cluster_Yeni sözlüğü üretir."""
    df = pd.read_excel(referans_yolu, sheet_name='CLUSTER DAĞILIM', header=0, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    df = _kolon_esle(df, {'ILCE': ['ILCE', 'İLÇE'], 'Cluster_Yeni': ['Cluster_Yeni']})
    return dict(zip(df['ILCE'].str.strip(), df['Cluster_Yeni']))

_TR_ASCII_UPPER = str.maketrans({
    'ı': 'i', 'İ': 'i', 'i': 'i', 'I': 'i',
    'ğ': 'g', 'Ğ': 'g', 'ü': 'u', 'Ü': 'u',
    'ş': 's', 'Ş': 's', 'ö': 'o', 'Ö': 'o', 'ç': 'c', 'Ç': 'c',
})

def _il_anahtar(s: str) -> str:
    """İl adını, büyük/küçük harf ve Türkçe karakter varyantından (İL-A / il-a /
    IL-A vb.) bağımsız, karşılaştırılabilir tek bir
    anahtara indirger. Düz .upper() Türkçe 'i' harfini yanlış çevirdiği için
    (İ yerine I) önce Türkçe harfler ASCII'ye çevrilip sonra upper() yapılır."""
    return str(s).strip().translate(_TR_ASCII_UPPER).upper()


def _baslik_normalize_gevsek(s) -> str:
    """
    Excel başlıklarını (sheet kolon adlarını) harf büyüklüğü VE ı/i, o/ö, ü/u, ş/s,
    ğ/g, ç/c gibi TÜM Türkçe karakter farkları gözetilmeden karşılaştırmak için
    normalize eder (boşluk/noktalama da yok sayılır). _kolon_normalize'dan farkı:
    o/ö, ü/u, ş/s, ğ/g, ç/c gibi diğer Türkçe karakterleri de ASCII benzerine
    indirger (_kolon_normalize sadece ı/İ/I/i'yi birleştirir, ö/ü/ş/ğ/ç'yi ayrı
    karakter olarak bırakır) - iki farklı revize şablonunda aynı başlık "Bölge Kök
    Sebep" / "BOLGE KOK SEBEP" gibi farklı yazılmışsa bile aynı kolon bulunabilsin
    diye kullanılır.
    """
    s = str(s or '').strip().translate(_TR_ASCII_UPPER).upper()
    return re.sub(r'[^A-Z0-9]', '', s)


from config import IL_KANONIK, COKLU_CLUSTER_IL, COKLU_CLUSTER_2  # bölge tanımları config.py'de

def il_normalize(il_ham) -> str:
    """IL-A / İL-A / il-a -> hep 'İL-A' gibi tek
    kanonik (düzgün Türkçe) forma indirger. Bilinmeyen il adı strip edilmiş
    haliyle olduğu gibi döner."""
    if not il_ham:
        return ''
    return IL_KANONIK.get(_il_anahtar(il_ham), str(il_ham).strip())


def cluster_hesapla(il_ham, ilce_gercek: str, cluster_dagilim_sozluk: dict = None):
    """
    (cluster, cluster_dagilimi) çiftini il/ilçeden hesaplar. sayfa1_oku() ve
    ilce_guncelle_referanstan() tarafından ORTAK kullanılır - iki ayrı yerde
    birbirinden sapan mantık olmasın diye (önceden ilce_guncelle_referanstan
    il/ilçeyi güncelliyor ama cluster/cluster_dagilimi'ye hiç dokunmuyordu, bu da
    referans sonradan düzeltildiğinde cluster'ın eski/yanlış halde donuk
    kalmasına yol açıyordu).
    """
    il_norm = il_normalize(il_ham)
    cluster = f"{il_norm} Merkez" if il_norm else ''

    if il_norm == COKLU_CLUSTER_IL:
        # Birden fazla cluster'a bölünen il: ilçe -> cluster referanstaki CLUSTER DAĞILIM'dan
        if cluster_dagilim_sozluk and ilce_gercek in cluster_dagilim_sozluk:
            cluster_dagilimi = cluster_dagilim_sozluk[ilce_gercek]
        else:
            cluster_dagilimi = COKLU_CLUSTER_2  # varsayilan
    else:
        # Diğer illerde cluster dağılımı = "<İL> Merkez"
        cluster_dagilimi = cluster

    return cluster, cluster_dagilimi


def data_lost_sozluk_oku(kayip_yolu: str) -> dict:
    """
    Cluster Kayıp Analizi dosyasından (Site ID, Tarih) ->
    {'3g_data_lost', '3g_etki', '4g_data_lost', '4g_etki'} sözlüğü üretir.
    """
    df3 = pd.read_excel(kayip_yolu, sheet_name='3G', header=0)
    df4 = pd.read_excel(kayip_yolu, sheet_name='4G', header=0)
    df3['TARIH'] = pd.to_datetime(df3['TARIH'], errors='coerce').dt.date
    df4['TARIH'] = pd.to_datetime(df4['TARIH'], errors='coerce').dt.date

    sozluk = {}
    for _, satir in df3.iterrows():
        anahtar = (str(satir['SITEID']).strip(), satir['TARIH'])
        sozluk.setdefault(anahtar, {})['3g_data_lost'] = satir['DATA_LOST_TRAFFIC']
        sozluk[anahtar]['3g_etki'] = satir['CLUSTER_ETKI_%']

    for _, satir in df4.iterrows():
        anahtar = (str(satir['SITEID']).strip(), satir['TARIH'])
        sozluk.setdefault(anahtar, {})['4g_data_lost'] = satir['DATA_LOST_TRAFFIC']
        sozluk[anahtar]['4g_etki'] = satir['CLUSTER_ETKI_%']

    return sozluk

def reason_yeni_format(problem_turu: str, etki_df: pd.DataFrame, gelir, spof, reason_sozluk: dict = None) -> str:
    """
    reason_sozluk: verilirse (bkz. _reason_sozluk_olustur), etki_df fallback dalında
    DataFrame filtrelemesi YERİNE bu sözlükten O(1) okunur - sonuç BİREBİR AYNIDIR
    (ilk eşleşen satır kazanır mantığı sözlük kurulurken korunur). reason_sozluk=None
    (varsayılan) ise davranış eskisiyle birebir aynıdır: etki_df üzerinde filtrelenir.
    """
    if not problem_turu:
        return ''

    prob = str(problem_turu).strip().upper()

    try:
        g = float(gelir) if gelir not in (None, '', 'nan') else 0
        s = float(spof) if spof not in (None, '', 'nan') else 0
    except:
        g, s = 0, 0

    # Enerji kontrolü
    # ENERJİ: "GEÇİŞ NOKTASI ELEKTRIK KESINTISI" problem türü İSE (gelir/spof şartı
    # aranmadan HER ZAMAN), YA DA gelir >= 5.000.000 TL, YA DA SPOF >= 1 - bu üç
    # şarttan biri dahi sağlanırsa ENERJİ. Hiçbiri sağlanmazsa (SPOF=0 ve gelir
    # <5.000.000 TL, ve problem türü GEÇİŞ NOKTASI değilse) ENERJİ Tİ.
    if 'ELEKTRIK KESINTISI' in prob:
        if 'GEÇİŞ NOKTASI ELEKTRIK KESINTISI' in prob or g >= 5000000 or s >= 1:
            return 'ENERJİ'
        return 'ENERJİ Tİ'

    # HW
    if prob.startswith('HW') or ' HW ' in prob or prob == 'HW':
        return 'HW'

    # SW
    if prob.startswith('SW') or prob == 'SW':
        return 'SW'

    # Fiber
    if 'FİBER' in prob or 'FIBER' in prob:
        return 'FİBER'

    # Transmisyon
    if 'TRANSMİSYON' in prob or 'TRANSMISYON' in prob:
        return 'TRANSMİSYON'

    # Planlı çalışma
    if 'PLANLI CALISMA' in prob or 'PLANLI ÇALIŞMA' in prob:
        return 'PLANLI CALISMA'

    # Sıcaklık
    if 'SICAKLIK' in prob:
        return 'SICAKLIK'

    # Hırsızlık
    if 'HIRSIZLIK' in prob:
        return 'HIRSIZLIK'

    # Diğer
    if any(x in prob for x in ['HASAR', 'YANGIN', 'DOĞAL AFET', 'DOGAL AFET', 'SITE ACCESS']):
        return 'DİĞER'

    # Etki analiz kodları sheetinden dene
    if reason_sozluk is not None:
        reason_ham = reason_sozluk.get(problem_turu)
        if reason_ham is not None:
            reason = str(reason_ham).strip()
            if 'ENERJ' in reason.upper():
                return 'ENERJİ' if (g >= 5000000 or s >= 1) else 'ENERJİ Tİ'
            return reason
    elif etki_df is not None and not etki_df.empty:
        eslesen = etki_df[etki_df.iloc[:, 0] == problem_turu]
        if not eslesen.empty:
            reason = str(eslesen.iloc[0, 1]).strip()
            if 'ENERJ' in reason.upper():
                return 'ENERJİ' if (g >= 5000000 or s >= 1) else 'ENERJİ Tİ'
            return reason

    return 'DİĞER'


def etki_analiz_kodu_bul(bolge_kok_sebep: str, etki_df: pd.DataFrame, etki_sozluk: dict = None):
    """
    Bölge Kök Sebep'e göre Etki Analiz Kodları sheetinden düşeyara.
    Üst Kırılım (H:J) ve Alt Kırılım (H:I) için de kullanılır.
    Dönen: (etki_kodu, ust_kirilim, alt_kirilim)

    "Bölge Kök Sebep" kolonunun KENDİSİ artık sabit bir pozisyon (eskiden G / index
    6) varsayılmadan, BAŞLIK ADINA göre bulunur - harf büyüklüğü ve ı/i, o/ö, ü/u,
    ş/s, ğ/g, ç/c gibi Türkçe karakter farkları gözetilmez (_baslik_normalize_gevsek).
    Eskiden pozisyon sabit G kolonu varsayıldığı için, bir revize dosyasının Etki
    Analiz Kodları sheetinde bu kolon farklı bir yerdeyse (ör. başına/arasına
    fazladan kolon eklenmişse) eşleşme hiç bulunamıyor, etki_analiz_kodu/ust_kirilim/
    alt_kirilim HER satırda boş dönüyordu. Etki Kodu / Alt Kırılım / Üst Kırılım
    değer kolonları ise, bulunan "Bölge Kök Sebep" kolonunun HEMEN SAĞINDAKİ 3 kolon
    olarak (eskisiyle birebir aynı göreceli H:I:J mantığıyla) okunmaya devam eder.

    etki_sozluk: verilirse (bkz. _etki_sozluk_olustur), DataFrame filtrelemesi YERİNE
    bu sözlükten O(1) okunur - sonuç BİREBİR AYNIDIR (ilk eşleşen satır kazanır mantığı
    sözlük kurulurken korunur). etki_sozluk=None (varsayılan) ise davranış eskisiyle
    birebir aynıdır: etki_df üzerinde kolon tespiti + filtreleme yapılır.
    """
    if not bolge_kok_sebep:
        return '', '', ''

    if etki_sozluk is not None:
        return etki_sozluk.get(bolge_kok_sebep, ('', '', ''))

    if etki_df is None or etki_df.empty:
        return '', '', ''

    hedef_baslik = _baslik_normalize_gevsek('Bölge Kök Sebep')
    col_idx = None
    for i, baslik in enumerate(etki_df.columns):
        if _baslik_normalize_gevsek(baslik) == hedef_baslik:
            col_idx = i
            break

    if col_idx is None or etki_df.shape[1] < col_idx + 4:
        return '', '', ''

    eslesen = etki_df[etki_df.iloc[:, col_idx] == bolge_kok_sebep]
    if eslesen.empty:
        return '', '', ''
    etki_kodu = str(eslesen.iloc[0, col_idx + 1]).strip()
    alt_kirilim_raw = eslesen.iloc[0, col_idx + 2]
    alt_kirilim = '' if pd.isna(alt_kirilim_raw) else str(alt_kirilim_raw).strip()
    ust_kirilim = str(eslesen.iloc[0, col_idx + 3]).strip()
    return etki_kodu, ust_kirilim, alt_kirilim


def _reason_sozluk_olustur(etki_df: pd.DataFrame) -> dict:
    """
    reason_yeni_format'ın etki_df fallback dalı için {problem_turu: reason_ham} sözlüğü
    üretir. revize_yukle_oku içinde HER SATIR için tekrar tekrar DataFrame filtrelemek
    yerine (df.apply ile n_satir kez) BİR KEZ kurulur. etki_df her revize_yukle_oku
    çağrısında YÜKLENEN DOSYADAN YENİDEN okunur (bkz. _revize_yukle_arka_plan ->
    etki_analiz_oku) - yani her yeni revize yüklemesinde, kullanıcı Etki Analiz
    Kodları sheetinde reason eşleşmesini DEĞİŞTİRMİŞ olsa bile, bu sözlük o güncel
    etki_df'ten baştan kurulur; eski/önbelleklenmiş bir değer KALMAZ.
    'first match wins' - etki_df[etki_df.iloc[:,0]==problem_turu].iloc[0,1] ile
    BİREBİR AYNI sonucu verir (ilk eşleşen satır kazanır, pandas'ın orijinal satır
    sırası korunarak - sonraki eşleşmeler setdefault mantığıyla atlanır).
    """
    sozluk = {}
    if etki_df is None or etki_df.empty:
        return sozluk
    for _, satir in etki_df.iterrows():
        key = satir.iloc[0]
        if key not in sozluk:
            sozluk[key] = satir.iloc[1]
    return sozluk


def _etki_sozluk_olustur(etki_df: pd.DataFrame) -> dict:
    """
    etki_analiz_kodu_bul için {bolge_kok_sebep: (etki_kodu, ust_kirilim, alt_kirilim)}
    sözlüğü üretir - aynı gerekçeyle (bkz. _reason_sozluk_olustur docstring) BİR KEZ
    kurulur ve her revize_yukle_oku çağrısında dosyadan yeniden okunan güncel etki_df'e
    göre baştan inşa edilir (değişen eşleşmeler her seferinde yansır). 'first match
    wins' semantiği (etki_df[etki_df.iloc[:,col_idx]==bolge_kok_sebep].iloc[0]) BİREBİR
    korunur.
    """
    sozluk = {}
    if etki_df is None or etki_df.empty:
        return sozluk
    hedef_baslik = _baslik_normalize_gevsek('Bölge Kök Sebep')
    col_idx = None
    for i, baslik in enumerate(etki_df.columns):
        if _baslik_normalize_gevsek(baslik) == hedef_baslik:
            col_idx = i
            break
    if col_idx is None or etki_df.shape[1] < col_idx + 4:
        return sozluk
    for _, satir in etki_df.iterrows():
        key = satir.iloc[col_idx]
        if key in sozluk:
            continue
        etki_kodu = str(satir.iloc[col_idx + 1]).strip()
        alt_kirilim_raw = satir.iloc[col_idx + 2]
        alt_kirilim = '' if pd.isna(alt_kirilim_raw) else str(alt_kirilim_raw).strip()
        ust_kirilim = str(satir.iloc[col_idx + 3]).strip()
        sozluk[key] = (etki_kodu, ust_kirilim, alt_kirilim)
    return sozluk


def ust_alt_kirilim_bul(etki_kodu: str, etki_df: pd.DataFrame):
    """
    Etki Analiz Kodu'na göre Etki Analiz Kodları sheetindeki 'Üst Kategori Etki Analiz'
    kolonuyla eşleştirip, eşleşen satırdaki 'Alt Dal Kırılım' -> Alt Kırılım,
    'Üst Kırılım' -> Üst Kırılım değerlerini (başlık adına göre, pozisyona değil) döner.
    Dönen: (ust_kirilim, alt_kirilim). Eşleşme/kolon bulunamazsa ('', '') döner.
    """
    if not etki_kodu or etki_df is None or etki_df.empty:
        return '', ''
    kolonlar = {_kolon_normalize(c): c for c in etki_df.columns}
    col_ust_kategori = kolonlar.get(_kolon_normalize('Üst Kategori Etki Analiz'))
    col_alt_dal = kolonlar.get(_kolon_normalize('Alt Dal Kırılım'))
    col_ust_kirilim = kolonlar.get(_kolon_normalize('Üst Kırılım'))
    if not col_ust_kategori:
        return '', ''
    eslesen = etki_df[etki_df[col_ust_kategori].astype(str).str.strip() == str(etki_kodu).strip()]
    if eslesen.empty:
        return '', ''
    alt_kirilim = str(eslesen.iloc[0][col_alt_dal]).strip() if col_alt_dal else ''
    ust_kirilim = str(eslesen.iloc[0][col_ust_kirilim]).strip() if col_ust_kirilim else ''
    if alt_kirilim.lower() in ('nan', 'none'):
        alt_kirilim = ''
    if ust_kirilim.lower() in ('nan', 'none'):
        ust_kirilim = ''
    return ust_kirilim, alt_kirilim


def _sure_str_saniye(s) -> float:
    """'HH:MM:SS' formatlı süre string'ini saniyeye çevirir."""
    try:
        parcalar = str(s).split(':')
        return int(parcalar[0]) * 3600 + int(parcalar[1]) * 60 + float(parcalar[2])
    except:
        return 0.0


def _tr_upper(s) -> str:
    """
    Python'ın str.upper() metodu Türkçe küçük 'i' harfini doğru 'İ'ye çevirmez
    (ör. 'Enerji'.upper() -> 'ENERJI', 'İ' değil ASCII 'I') — bu yüzden
    'ENERJİ' in metin.upper() gibi karşılaştırmalar sessizce hiç eşleşmiyordu.
    Burada önce 'i'/'ı' manuel büyütülüp sonra upper() çağrılır.
    """
    return str(s or '').replace('i', 'İ').replace('ı', 'I').upper()


def _bos_mu(v) -> bool:
    """Değer boş/NaN/'nan' sayılır mı kontrol eder (revize excelinden boş gelen hücreler için)."""
    if v is None:
        return True
    try:
        if isinstance(v, float) and pd.isna(v):
            return True
    except:
        pass
    return str(v).strip().lower() in ('', 'nan', 'none', 'nat')


def _saat_str_to_saniye(s):
    """'HH:MM' veya 'HH:MM:SS' formatlı saat string'ini gün içi saniyeye çevirir, çözemezse None döner."""
    if _bos_mu(s) or str(s).strip() == '-':
        return None
    try:
        parcalar = str(s).strip().split(':')
        if len(parcalar) == 2:
            saat, dakika = parcalar
            saniye = 0
        else:
            saat, dakika, saniye = parcalar[0], parcalar[1], parcalar[2]
        return int(saat) * 3600 + int(dakika) * 60 + float(saniye)
    except:
        return None


def kesinti_suresi_hesapla(kesinti_baslangic, kesinti_bitis):
    """
    Kesinti Başlangıç/Bitiş (HH:MM[:SS]) saatlerinden kesinti süresini saniye olarak
    hesaplar. Bitiş, başlangıçtan küçükse (gece yarısını geçen kesinti) 24 saat eklenir.
    Çözemezse None döner.
    """
    bas_sn = _saat_str_to_saniye(kesinti_baslangic)
    bit_sn = _saat_str_to_saniye(kesinti_bitis)
    if bas_sn is None or bit_sn is None:
        return None
    fark = bit_sn - bas_sn
    if fark < 0:
        fark += 24 * 3600
    return fark


def kesinti_turetilmis_hesapla(satir: dict, etki_df: pd.DataFrame, revize_yili: int = None,
                                reason_sozluk: dict = None, etki_sozluk: dict = None) -> dict:
    """
    Tek bir kesinti kaydı için türetilmiş alanları (Reason, Etki Analiz Kodu,
    Üst/Alt Kırılım, Backup Kırılım, Kesinti Süre(Saat), Toplam Data Lost Kayıp,
    Ağırlık) satırdaki ham değerlerden (problem_turu, kok_sebep, gelir, spof, backup,
    kesinti_baslangic, kesinti_bitis, data3g, data4g, teknoloji) yeniden hesaplar.
    Revize excelinde bu türetilmiş kolonlar boş gelirse (ör. elle eklenen/düzenlenen
    satırlarda) burada yeniden hesaplanır; dolu gelirse (mevcut satırdaki değer)
    olduğu gibi korunur.

    reason_sozluk / etki_sozluk: verilirse (bkz. _reason_sozluk_olustur /
    _etki_sozluk_olustur) sırasıyla reason_yeni_format / etki_analiz_kodu_bul'a
    olduğu gibi aktarılır - DataFrame filtrelemesi yerine O(1) sözlük okuması
    kullanılır, sonuç birebir aynıdır. İkisi de None (varsayılan) ise davranış
    eskisiyle birebir aynıdır (etki_df üzerinde filtrelenir).
    """
    prob = str(satir.get('problem_turu', '') or '').strip()
    gelir = satir.get('gelir', '') or ''
    spof = satir.get('spof', '') or ''
    kok_sebep = str(satir.get('kok_sebep', '') or '').strip()

    # 2025 revizesinde Kesinti Bitiş hiç yok, bu yüzden Kesinti Süre/KESİNTİ SÜRE SAAT
    # bu yıl için hiç yeniden hesaplanmaz, yüklenen exceldeki değer olduğu gibi kullanılır.
    # ÖNEMLİ: 2025/2026 ayrımı YÜKLENEN REVİZE DOSYASININ (revize_yili, /revize-yukle
    # formundaki 'yil') kendisine göre yapılır -- satırın kendi tarihine göre DEĞİL.
    # 2025 revizesinde Mart 2026 gibi yıl sınırını aşan tarihli satırlar da olabiliyor,
    # ama hepsi aynı 2025 revize dosyasının kuralına tabi olmalı.
    _yil_2025 = (revize_yili == 2025)

    reason = reason_yeni_format(prob, etki_df, gelir, spof, reason_sozluk=reason_sozluk)

    # Etki Analiz Kodu / Üst Kırılım / Alt Kırılım: TÜM YILLAR (2025 dahil, artık 2026
    # ile aynı yöntem) Bölge Kök Sebep'e göre Etki Analiz Kodları sheetinden (başlık
    # adına göre bulunan kolon + ondan sonraki 3 kolon) tek seferde bulunur. Önceden
    # 2025'te bunun yerine Etki Analiz Kodu'nun 'Üst Kategori Etki Analiz' kolonuyla
    # eşleştirilmesi (ust_alt_kirilim_bul) kullanılıyordu; kullanıcı isteğiyle 2025 de
    # 2026 ile aynı eşleşmeye geçirildi.
    etki_kodu, ust_kirilim, alt_kirilim = etki_analiz_kodu_bul(kok_sebep, etki_df, etki_sozluk=etki_sozluk)

    # Backup Kırılım: Backup süresine göre hesaplanır (<1 Saat Altı / 1-2 Saat Arası /
    # >2 Saat Üzeri).
    bkp_kirilim = ''
    if _yil_2025:
        # SADECE 2025: reason_yeni_format (etki_df eşleşmesi 2025'te güvenilir değil)
        # yerine doğrudan Üst Kırılım'da ENERJİ geçip geçmediğine bakılır.
        # NOT: Python'ın str.upper()'ı Türkçe küçük 'i'yi 'İ' değil ASCII 'I'ya
        # çevirir (ör. 'Enerji'.upper() -> 'ENERJI'), bu yüzden eşleşmemişti.
        # _tr_upper ile önce 'i'/'ı' manuel büyütülüp sonra upper() çağrılır.
        if 'ENERJİ' in _tr_upper(ust_kirilim):
            bkp_kirilim = backup_kirilim(_sure_str_saniye(satir.get('backup', '')))
    else:
        if reason in ('ENERJİ', 'ENERJİ Tİ'):
            bkp_kirilim = backup_kirilim(_sure_str_saniye(satir.get('backup', '')))

    if _yil_2025:
        # SADECE 2025: Alt Kırılım hala boşsa (eşleşmemiş satır) Bölge Kök Sebep'te
        # SMALLCELL ENERJİ geçiyorsa sabit 'Smallcell Elektrik Kesintisi' yazılır;
        # aksi halde Backup Kırılım ile eşleştirilir.
        # NOT: alt_kirilim burada bazen pandas'ın NaN float değeri olabiliyor
        # (satir.get('alt_kirilim') None/NaN ise 'nan or ""' NaN'ı olduğu gibi
        # bırakıyor). Düz 'in (\'\', \'nan\', ...)' karşılaştırması float NaN'ı
        # yakalamadığı için bu satırlar fallback'e hiç girmiyordu -- _bos_mu kullanılır.
        if _bos_mu(alt_kirilim) or str(alt_kirilim).strip() in ('0', '0.0'):
            if 'SMALLCELL ENERJİ' in _tr_upper(kok_sebep):
                alt_kirilim = 'Smallcell Elektrik Kesintisi'
            elif bkp_kirilim:
                alt_kirilim = bkp_kirilim
    else:
        # 2026 ve diğer yıllar: eski mevcut şart (dokunulmadı).
        if alt_kirilim in ('', '0', 'nan', '0.0') and bkp_kirilim:
            alt_kirilim = bkp_kirilim

    # Kesinti Süre ( Saat) [format] + KESİNTİ SÜRE SAAT [ondalık] — boşsa Kesinti
    # Başlangıç/Bitiş'ten hesaplanır.
    kesinti_sure = satir.get('kesinti_sure', '')
    kesinti_sure_saat = satir.get('kesinti_sure_saat', None)

    if not _yil_2025:
        # Kesinti Süre ( Saat) zaten dolu geldiyse (Excel'de var olan değer) ama ondalık
        # KESİNTİ SÜRE SAAT boşsa -- ör. Kesinti Bitiş olmadığı için aşağıdaki
        # başlangıç/bitiş hesaplaması hep boş kalıyordu -- var olan Kesinti Süre
        # string'i doğrudan saniyeye çevrilip kullanılır, Bitiş'e ihtiyaç kalmaz.
        if not _bos_mu(kesinti_sure) and _bos_mu(kesinti_sure_saat):
            sn_var = _saat_str_to_saniye(kesinti_sure)
            if sn_var is not None:
                kesinti_sure_saat = round(sn_var / 3600, 4)

        if _bos_mu(kesinti_sure) or _bos_mu(kesinti_sure_saat):
            sn = kesinti_suresi_hesapla(satir.get('kesinti_baslangic', ''), satir.get('kesinti_bitis', ''))
            if sn is not None:
                if _bos_mu(kesinti_sure):
                    kesinti_sure = format_saat(sn)
                if _bos_mu(kesinti_sure_saat):
                    kesinti_sure_saat = round(sn / 3600, 4)

    # Toplam Data Lost Kayıp — boşsa 3G + 4G Data Lost Trafik'ten hesaplanır.
    toplam_data_lost_kayip = satir.get('toplam_data_lost_kayip', '')
    if _bos_mu(toplam_data_lost_kayip):
        try:
            d3 = float(satir.get('data3g')) if not _bos_mu(satir.get('data3g')) else 0
            d4 = float(satir.get('data4g')) if not _bos_mu(satir.get('data4g')) else 0
            if not _bos_mu(satir.get('data3g')) or not _bos_mu(satir.get('data4g')):
                toplam_data_lost_kayip = round(d3 + d4, 4)
        except:
            pass

    agirlik = ''
    try:
        g = float(gelir) if gelir not in ('', None) else 0
        kesinti_saat = float(kesinti_sure_saat) if not _bos_mu(kesinti_sure_saat) else 0
        teknoloji_str = str(satir.get('teknoloji', '') or '').strip().upper()
        if g > 0:
            agirlik = round((kesinti_saat * g / 8) if teknoloji_str == 'SEKTÖR' else (kesinti_saat * g), 2)
    except:
        pass

    return {
        'kesinti_sure': kesinti_sure,
        'kesinti_sure_saat': kesinti_sure_saat,
        'toplam_data_lost_kayip': toplam_data_lost_kayip,
        'reason_yeni_format': reason,
        'etki_analiz_kodu': etki_kodu,
        'ust_kirilim': ust_kirilim,
        'alt_kirilim': alt_kirilim,
        'backup_kirilim': bkp_kirilim,
        'agirlik': agirlik,
    }

def _excel_sheet_guvenli_oku(dosya_yolu: str, sheet_adi: str) -> pd.DataFrame:
    """
    pd.read_excel (openpyxl, pandas'ın varsayılan kullandığı read_only modunda) bazı
    dosyalarda sheetin <dimension> meta verisi gerçek veri aralığından küçük/yanlış
    kaydedilmişse, o aralıktan SONRAKİ satırları (içlerinde dolu hücreler olsa bile)
    SESSİZCE atlıyor. Bu, bir satır komple boş geldiğinde ondan sonraki sahaların
    (hem kesinti hem mains kayıtlarının, ör. VRES1 gibi) hiç okunmamasına yol açan
    kök sebepti. Bu fonksiyon openpyxl'i read_only=False (normal) modda açıp TÜM
    satırları gerçekten tarayarak okur, dimension meta verisine güvenmez.
    pd.read_excel(..., dtype=str) ile aynı davranışı taklit eder: tüm hücreler
    string'e çevrilir, gerçekten boş olanlar NaN kalır.
    """
    from openpyxl import load_workbook
    wb = load_workbook(dosya_yolu, read_only=False, data_only=True)
    if sheet_adi not in wb.sheetnames:
        wb.close()
        return pd.DataFrame()
    ws = wb[sheet_adi]
    satirlar = list(ws.iter_rows(values_only=True))
    wb.close()
    if len(satirlar) < 1:
        return pd.DataFrame()
    basliklar = [str(h).strip() if h is not None else f'Unnamed_{i}' for i, h in enumerate(satirlar[0])]
    df = pd.DataFrame(satirlar[1:], columns=basliklar)
    df = df.astype(str)
    df = df.replace({'None': pd.NA, 'nan': pd.NA, 'NaT': pd.NA})
    return df


def _gun_parcalarina_ayir(bas, bit):
    """
    Kesinti gece yarısını geçip birden fazla takvim gününe yayılıyorsa (ör. İE Açılma
    11.10.2026 16:19, Son Clear 12.10.2026 03:15 - saha hem 11'ini hem 12'sini
    etkilemiş), TEK satır yerine HER GÜN için ayrı bir parça döner; her parçanın
    başlangıç/bitiş saati o günün sınırlarına (00:00:00 / 23:59:59) kırpılır - ilk
    günün gerçek başlangıcı ve son günün gerçek bitişi korunur. Aynı gün içindeyse
    (çoğunluk durum) tek parça (orijinal bas/bit) döner.

    TOLERANS: kesinti gece yarısını SADECE <=5 dakikalık bir farkla geçiyorsa (ör.
    23:11 -> 00:00 veya 00:05) bu GÜN DEVRİ SAYILMAZ - son gün için ayrı bir satır
    oluşturulmaz, önceki günün satırı 23:59'a kırpılmadan GERÇEK bitiş saatiyle (ör.
    00:00) tek parça olarak biter. 5 dakikayı aşan fark varsa normal gün devri kuralı
    işler. Bu tolerans sadece kesintinin gerçek SON gününe uygulanır; 3+ gün süren
    kesintilerde araya giren tam günler bundan etkilenmez.
    Dönen: [(tarih, parca_bas, parca_bit), ...]
    """
    import datetime as _dt
    if pd.isna(bas) or pd.isna(bit) or bas.date() == bit.date():
        tarih = bas.date() if pd.notna(bas) else (bit.date() if pd.notna(bit) else None)
        return [(tarih, bas, bit)]

    TOLERANS_GUN_DEVRI = pd.Timedelta(minutes=5)
    son_gun_baslangici = pd.Timestamp.combine(bit.date(), _dt.time(0, 0, 0))
    son_gun_tolere = (bit - son_gun_baslangici) <= TOLERANS_GUN_DEVRI
    etkin_bit_tarih = (bit.date() - _dt.timedelta(days=1)) if son_gun_tolere else bit.date()

    parcalar = []
    gun = bas.date()
    while gun <= etkin_bit_tarih:
        gun_baslangic = pd.Timestamp.combine(gun, _dt.time(0, 0, 0))
        gun_bitis = pd.Timestamp.combine(gun, _dt.time(23, 59, 59))
        parca_bas = bas if gun == bas.date() else gun_baslangic
        parca_bit = bit if gun == etkin_bit_tarih else gun_bitis
        parcalar.append((gun, parca_bas, parca_bit))
        gun += _dt.timedelta(days=1)
    return parcalar


def sayfa1_oku(data_yolu: str, etki_df: pd.DataFrame = None, gelir_sozluk: dict = None,
                spof_sozluk: dict = None, saha_durumu_sozluk: dict = None,
                sabit_jen_sozluk: dict = None, aku_sozluk: dict = None,
                saha_bilgileri_sozluk: dict = None, cluster_dagilim_sozluk: dict = None,
                data_lost_sozluk: dict = None) -> pd.DataFrame:
    """
    Sayfa1'i okur, BUTUN SEKTORLER filtreler, mains eşleştirmesi yapar,
    il bazlı toplam mains süresi/sayısı hesaplar.
    """
    with pd.ExcelFile(data_yolu) as xls:
        sheet_adlari = xls.sheet_names
        sayfa1_adi = next((s for s in sheet_adlari if s.strip().lower() == 'sayfa1'), 'Sayfa1')
    # pd.read_excel yerine _excel_sheet_guvenli_oku kullanılır - bkz. fonksiyon docstring'i
    # (dimension meta verisi yanlışsa boş satır sonrası sahaların sessizce kaybolması).
    df = _excel_sheet_guvenli_oku(data_yolu, sayfa1_adi)
    df.columns = [str(c).strip() for c in df.columns]

    # Kolon adlarını normalize et (büyük/küçük harf + farklı isimler)
    kolon_eslestir = {
        'süre': 'SÜRE', 'sure': 'SÜRE',
        'kod': 'KOD', 'Kod': 'KOD',
        'cell': 'CELL', 'Cell': 'CELL',
        'ekipmen': 'EKİPMAN', 'Ekipman': 'EKİPMAN',
    }
    df.columns = [kolon_eslestir.get(c, c) for c in df.columns]

    for kolon in ['İE Açılma Tarihi', 'Son Clear Zamanı']:
        ham = df[kolon].copy()
        # guvenli_tarih_parse: önce ISO/'%d.%m.%Y' gibi net formatlar denenir, sadece
        # belirsiz serbest metin kalırsa dayfirst=True'ya düşülür. Eski haliyle önce
        # dayfirst=True (errors='coerce') denenip NaT olmayanlar hiç fallback'e
        # uğramadığından ISO native-date hücreleri sessizce bozuluyordu.
        df[kolon] = ham.apply(guvenli_tarih_parse)
        nat_mask = df[kolon].isna()
        if nat_mask.any():
            df.loc[nat_mask, kolon] = pd.to_datetime(
                ham[nat_mask], errors='coerce', format='%d.%m.%Y %H:%M:%S'
            )

    def sure_saniye(s):
        try:
            parcalar = str(s).split(':')
            return int(parcalar[0]) * 3600 + int(parcalar[1]) * 60 + float(parcalar[2])
        except:
            return 0.0

    df['_sure_sn'] = df['SÜRE'].apply(sure_saniye)

    # Mains kayıtları: ELEKTRIK KESINTISI / SES_MAINS_KONTROL + boş Etkilenen Sektör.
    # Normalde bu kayıtlar Sayfa1 içinde (BUTUN SEKTORLER SERVIS DISI satırlarıyla aynı
    # sheette) bulunur. Ancak Sayfa1'de bir satır komple boş geldiğinde o satırdan sonrası
    # okunamayabiliyor ve mains satırları (genelde dosyanın alt kısmında, boş Etkilenen
    # Sektör'lü) kayboluyordu. Bu yüzden: Sayfa1'de hiç boş Etkilenen Sektör'lü satır
    # YOKSA (muhtemelen kesilmiş demektir), aynı data.xlsx içindeki 'Data' sheetine
    # düşülüp mains kayıtları oradan okunur; Sayfa1'de varsa (kesilmemiş) eskisi gibi
    # Sayfa1'den okunur (aynı işlem, aynı eşleştirme mantığı).
    MAINS_PROBLEM_KODLARI = ('ELEKTRIK KESINTISI', 'SES_MAINS_KONTROL')

    def _mains_ham_cikar(kaynak_df):
        return kaynak_df[
            kaynak_df['Problem Kodu'].str.strip().isin(MAINS_PROBLEM_KODLARI) &
            (kaynak_df['Etkilenen Sektör'].isna() | (kaynak_df['Etkilenen Sektör'].str.strip() == ''))
        ]

    sayfa1_bos_etkilenen_var = (
        df['Etkilenen Sektör'].isna() | (df['Etkilenen Sektör'].str.strip() == '')
    ).any()

    if sayfa1_bos_etkilenen_var:
        mains_ham = _mains_ham_cikar(df)
    else:
        mains_ham = pd.DataFrame()
        try:
            with pd.ExcelFile(data_yolu) as xls2:
                data_sheet_adi = next((s for s in xls2.sheet_names if s.strip().lower() == 'data'), None)
                if data_sheet_adi:
                    data_df = _excel_sheet_guvenli_oku(data_yolu, data_sheet_adi)
                    data_df.columns = [str(c).strip() for c in data_df.columns]
                    for kolon in ['İE Açılma Tarihi', 'Son Clear Zamanı']:
                        if kolon in data_df.columns:
                            ham = data_df[kolon].copy()
                            data_df[kolon] = ham.apply(guvenli_tarih_parse)
                            nat_mask = data_df[kolon].isna()
                            if nat_mask.any():
                                data_df.loc[nat_mask, kolon] = pd.to_datetime(
                                    ham[nat_mask], errors='coerce', format='%d.%m.%Y %H:%M:%S'
                                )
                    data_df['_sure_sn'] = data_df['SÜRE'].apply(sure_saniye) if 'SÜRE' in data_df.columns else 0.0
                    mains_ham = _mains_ham_cikar(data_df)
                    print(f"sayfa1_oku: Sayfa1'de boş Etkilenen Sektör bulunamadı, mains 'Data' sheetinden okundu ({len(mains_ham)} satır).")
                else:
                    print("sayfa1_oku: Sayfa1'de boş Etkilenen Sektör yok ve 'Data' sheeti bulunamadı, mains boş kalacak.")
        except Exception as e:
            print(f"sayfa1_oku: 'Data' sheeti okunamadı: {e}")

    mains_sozluk = {}
    for _, satir in mains_ham.iterrows():
        sid = str(satir['Site ID']).strip()
        bas = satir['İE Açılma Tarihi']
        bit = satir['Son Clear Zamanı']
        kno = str(satir.get('Kayıt Numarası', '')).strip()
        if pd.notna(bas) and pd.notna(bit):
            mains_sozluk.setdefault(sid, []).append((bas, bit, kno))

    # Çok kısa (anlık/glitch) kayıtlar için ortak eşik - hem mains eşleştirmede (aşağıda)
    # hem de 2G/3G kesinti saati tespitinde (hemen altta) kullanılır.
    MIN_MAINS_SURE_DK = 5

    # 2G/3G teknoloji bazlı ilk kesilme saatleri (site_id + tarih bazlı, en erken İE Açılma Tarihi).
    # "2G-3G KESİNTİ SAATİ" kolonu SADECE sahada o tarihte 5G teknolojisi de kesildiyse doldurulur
    # (enerji kaynaklı kesintide 5G kesilmediyse bu kolona hiç yazılmaz) — bu yüzden ayrıca
    # hangi (site_id, tarih) için 5G kesintisi görüldüğü de (sebeke_5g_var) ayrı tutuluyor.
    # 5G görüldüyse: aynı sahada aynı tarihte 2G ve 3G ayrı ayrı kesildiyse, ikisinden önce
    # kesilenin saati alınır (ör. 2G 13:33, 3G 13:40 ise 13:33 yazılır).
    sebeke_sozluk = {}
    sebeke_5g_var = set()
    if 'Şebeke Tipi' in df.columns:
        df_sebeke_tum = df.dropna(subset=['İE Açılma Tarihi']).copy()
        df_sebeke_tipi = df_sebeke_tum['Şebeke Tipi'].astype(str).str.strip().str.upper()

        for _, s5_satir in df_sebeke_tum[df_sebeke_tipi == '5G'].iterrows():
            s5_sid = str(s5_satir['Site ID']).strip()
            s5_tarih = s5_satir['İE Açılma Tarihi']
            if pd.notna(s5_tarih):
                sebeke_5g_var.add((s5_sid, s5_tarih.date()))

        for _, s_satir in df_sebeke_tum[df_sebeke_tipi.isin(['2G', '3G'])].iterrows():
            s_sid = str(s_satir['Site ID']).strip()
            s_tarih = s_satir['İE Açılma Tarihi']
            if pd.isna(s_tarih):
                continue
            # Anlık (glitch) 2G/3G kaydı MIN_MAINS_SURE_DK (5dk) altındaysa dikkate
            # alınmaz - ör. DY726: 2G 18:53-18:55 (2dk) anlık kesilip düzelmiş, asıl
            # (diğer teknolojilerle birlikte, mains'in de düştüğü) kesinti 19:49'da
            # başlamış. Bu filtre olmadan anlık uç, erken olduğu için "2G-3G KESİNTİ
            # SAATİ" kolonuna yanlışlıkla 18:53 olarak yazılıyordu.
            s_bit = s_satir.get('Son Clear Zamanı')
            if pd.notna(s_bit) and (s_bit - s_tarih).total_seconds() < MIN_MAINS_SURE_DK * 60:
                continue
            anahtar = (s_sid, s_tarih.date())
            mevcut = sebeke_sozluk.get(anahtar)
            if mevcut is None or s_tarih < mevcut:
                sebeke_sozluk[anahtar] = s_tarih

    # İL + TARİH bazlı toplam mains süresi (tekrarlı dahil, tekilleştirme yok - değişmedi)
    # ve toplam mains sayısı (saha bazında TEKİLLEŞTİRİLMİŞ: aynı sahada birden fazla mains
    # kaydı olsa da 1 saha olarak sayılır). Önceden sadece İL bazlıydı - bu durumda bir
    # data.xlsx içinde birden fazla tarihe ait mains satırı varsa (ör. 13.10 ve 14.10),
    # toplam HER İKİ tarihe de aynı (toplam) değer olarak yazılıyordu. Artık mains
    # kaydının kendi tarihine (İE Açılma Tarihi) göre ayrı tutuluyor.
    il_mains_sure = {}
    il_mains_sahalari = {}
    for _, satir in mains_ham.iterrows():
        il = str(satir.get('İl', '')).strip()
        sid_m = str(satir.get('Site ID', '')).strip()
        sure_sn = satir['_sure_sn']
        m_tarih = satir.get('İE Açılma Tarihi')
        if pd.isna(m_tarih):
            continue
        anahtar_mt = (il, m_tarih.date())
        il_mains_sure[anahtar_mt] = il_mains_sure.get(anahtar_mt, 0) + sure_sn
        il_mains_sahalari.setdefault(anahtar_mt, set()).add(sid_m)
    il_mains_sayi = {k: len(sahalar) for k, sahalar in il_mains_sahalari.items()}

    # BUTUN SEKTORLER tekilleştirme
    butun_sektorler = (
        df[df['Etkilenen Sektör'].str.strip() == 'BUTUN SEKTORLER SERVIS DISI']
        .sort_values('_sure_sn', ascending=False)
        .drop_duplicates(subset='Site ID', keep='first')
        .reset_index(drop=True)
    )

    TOLERANS_DK = 15
    # Tier C (hiçbir eşleşme yoksa, sadece yeni 3 kolon için "en yakın" fallback) için:
    # bu süreden kısa (anlık/glitch) mains kayıtları fallback olarak dahi kullanılmaz -
    # ör. 2 dakikalık bir mains ucu, kesintiden saatlerce uzaksa anlamsız bir eşleşmedir.
    # (MIN_MAINS_SURE_DK yukarıda, 2G/3G kesinti saati tespitinde de kullanıldığı için
    # sebeke_sozluk bloğundan önce tanımlandı.)

    sonuc_satirlari = []
    for _, satir in butun_sektorler.iterrows():
        sid = str(satir['Site ID']).strip()
        prob = str(satir['Problem Kodu']).strip()
        k_bas = satir['İE Açılma Tarihi']
        k_bit = satir['Son Clear Zamanı']
        il = str(satir.get('İl', '')).strip()

        mains_bas = None
        mains_bit = None
        mains_kayit_no = ''
        # mains_bas_2/mains_bit_2/mains_kayit_no_2: Mains Başlangıç 2 / Mains Bitiş / Mains
        # İE No (sonradan eklenen 3 kolon) için kullanılır. Legacy 'mains_baslangic' (N
        # kolonu) SADECE temiz/toleranslı eşleşmeyi kullanır (davranışı değişmedi); bu 3
        # yeni kolon ise sahanın o güne ait mains kaydı kesinti saatine uymasa dahi
        # (örn. mains kesintiden SONRA başlamışsa) yine de en yakın mains kaydını yazar —
        # sadece sahanın o gün HİÇ mains kaydı yoksa boş kalır.
        mains_bas_2 = None
        mains_bit_2 = None
        mains_kayit_no_2 = ''

        if prob == 'ELEKTRIK KESINTISI.':
            # Eşleşme, KESİNTİ BAŞLANGICININ mains penceresiyle ilişkisine göre iki sınıfa
            # ayrılır (eskiden kesinti BİTİŞİNİN mains penceresine uyması aranıyordu - bu,
            # kesinti süresi mains'ten çok uzun sürdüğünde (backup ile ayakta kalıp sonra
            # düşen sahalar) gerçekte sebep olan mainsi "uymuyor" diye reddediyordu):
            #   Sınıf 0 ("kapsayan"): mb <= k_bas <= mbt - kesinti, mains hala "aktif"ken
            #     (mains bitmeden) başlamış. Adaylar arasında kesinti BİTİŞİNİN mains
            #     bitişini ne kadar AŞTIĞI (taşma) en az olan tercih edilir (taşma=0 ise
            #     eskiden "temiz" denen tam kapsama ile aynı sonucu verir).
            #   Sınıf 1 ("gecikmeli"): mb <= k_bas ve mains bitişi ile kesinti başlangıcı
            #     arasında <= TOLERANS_DK (15dk) fark var (mains kesilmiş, kesinti kısa bir
            #     gecikmeyle başlamış - ör. batarya/jeneratör devreye girip birkaç dakika
            #     sonra düşmüş). Adaylar arasında en az gecikmeli olan tercih edilir.
            # Sınıf 0 bulunursa Sınıf 1'e hiç bakılmaz (0 her zaman daha güçlü eşleşme).
            # Her iki sınıf de hem legacy mains_baslangic(N) HEM yeni 3 kolon için AYNI
            # şekilde kullanılır (ikisi arasında artık fark yok - biri eşleşirse ikisi de
            # doldurulur).
            if sid in mains_sozluk and pd.notna(k_bas):
                tolerans = pd.Timedelta(minutes=TOLERANS_DK)
                # Çok kısa (anlık/glitch) mains kayıtları Sınıf 0/1 eşleşmesinde de
                # KULLANILMAZ — eskiden bu filtre sadece Tier C fallback'te vardı, bu yüzden
                # ör. DY726 gibi anlık bir mains ucu, süresi hiç kontrol edilmeden sadece
                # başlangıç zamanı denk geldiği için Sınıf 0/1 olarak eşleşebiliyordu.
                adaylar_anlamli = [
                    m for m in mains_sozluk[sid]
                    if (m[1] - m[0]).total_seconds() >= MIN_MAINS_SURE_DK * 60
                ]
                en_iyi_sinif = None
                en_iyi_anahtar = None
                en_iyi_aday = None
                for mb, mbt, mkno in adaylar_anlamli:
                    if mb > k_bas:
                        continue  # mains kesintiden SONRA başlamış, nedensel olarak ilgisiz
                    if k_bas <= mbt:
                        sinif = 0
                        tasma = (k_bit - mbt).total_seconds() if (pd.notna(k_bit) and k_bit > mbt) else 0.0
                        anahtar = tasma
                    else:
                        gecikme = (k_bas - mbt).total_seconds()
                        if gecikme > tolerans.total_seconds():
                            continue
                        sinif = 1
                        anahtar = gecikme
                    if (en_iyi_sinif is None or sinif < en_iyi_sinif or
                            (sinif == en_iyi_sinif and anahtar < en_iyi_anahtar)):
                        en_iyi_sinif, en_iyi_anahtar = sinif, anahtar
                        en_iyi_aday = (mb, mbt, mkno)

                if en_iyi_aday is not None:
                    mains_bas, mains_bit, mains_kayit_no = en_iyi_aday
                    mains_bas_2, mains_bit_2, mains_kayit_no_2 = en_iyi_aday
                else:
                    # Hiçbir mains kaydı kesinti ile (Sınıf 0/1 anlamında) uyumlu değil -
                    # yeni 3 kolon için sahanın o gün ANLAMLI SÜRELİ (>= MIN_MAINS_SURE_DK)
                    # mains kayıtları arasından en yakın başlangıçlı olan yine de yazılır.
                    # Legacy kolon bu durumda boş (None) kalır.
                    if adaylar_anlamli:
                        en_yakin = min(adaylar_anlamli, key=lambda m: abs((m[0] - k_bas).total_seconds()))
                        mains_bas_2, mains_bit_2, mains_kayit_no_2 = en_yakin

        elif prob == 'ELEKTRIK KESINTISI':
            mains_bas, mains_bit = k_bas, k_bit
            mains_kayit_no = str(satir.get('Kayıt Numarası', '')).strip()
            mains_bas_2, mains_bit_2, mains_kayit_no_2 = mains_bas, mains_bit, mains_kayit_no

        # 2G-3G KESİNTİ SAATİ: sadece enerji kaynaklı (ELEKTRIK KESINTISI/.) kesintilerde VE
        # o saha+tarihte 5G teknolojisi de kesildiyse doldurulur (5G kesilmediyse bu kolon boş
        # kalır — ilk kesilen teknoloji 5G de olsa, kolona yazılan saat her zaman 2G/3G'nin
        # ikisinden önce kesilenine ait olur). Orijinal (bölünmemiş) olay saatine göre
        # hesaplanır, her gün parçası için aynıdır.
        kesinti_2g3g_saat = ''
        if (prob == 'ELEKTRIK KESINTISI.' or prob == 'ELEKTRIK KESINTISI') and pd.notna(k_bas):
            anahtar_5g = (sid, k_bas.date())
            if anahtar_5g in sebeke_5g_var:
                ilk_2g3g = sebeke_sozluk.get(anahtar_5g)
                if ilk_2g3g is not None and pd.notna(ilk_2g3g):
                    kesinti_2g3g_saat = ilk_2g3g.strftime('%H:%M')

        # Kesinti gece yarısını geçip birden fazla takvim gününe yayılıyorsa (ör. VRES1:
        # İE Açılma 11.10.26 16:19, Son Clear 12.10.26 03:15), bu saha HER İKİ günü de
        # etkilemiş sayılır - bu yüzden tek satır yerine HER GÜN için ayrı bir satır
        # üretilir, saatler o günün sınırına (00:00/23:59) kırpılır. Aynı gün içindeyse
        # (çoğunluk durum) döngü tek kez, orijinal bas/bit ile çalışır.
        gun_parcalari = _gun_parcalarina_ayir(k_bas, k_bit)
        for tarih_split, parca_bas, parca_bit in gun_parcalari:

            # İl + bu GÜN PARÇASININ tarihine göre toplam mains süresi/sayısı (il bazlı
            # ama tarihe göre AYRI - aksi halde birden fazla tarih aynı dosyada yüklendiğinde
            # tüm tarihlere aynı toplam yazılıyordu).
            anahtar_mt = (il, tarih_split)
            toplam_mains_sn = il_mains_sure.get(anahtar_mt, 0)

            # Kesinti süresi (saat:dakika:saniye + ondalık saat) - bu GÜN PARÇASININ süresi
            if pd.notna(parca_bas) and pd.notna(parca_bit):
                kesinti_sure_td = parca_bit - parca_bas
                kesinti_sure_sn = kesinti_sure_td.total_seconds()
            else:
                kesinti_sure_sn = 0.0

            # Backup (kesinti başlangıç - mains başlangıç), sadece enerji kesintilerinde
            # anlamlı - orijinal olay başlangıcına göre hesaplanır, her gün parçası için aynı.
            backup_sn = 0.0
            if mains_bas is not None and pd.notna(mains_bas) and pd.notna(k_bas):
                backup_sn = abs((k_bas - mains_bas).total_seconds())

            # Müdahale süresi = backup + (bu gün parçasının) kesinti süresi
            mudahale_sn = backup_sn + kesinti_sure_sn

            # WEEK / Ay - bu gün parçasının kendi tarihine göre
            week = hafta_no(parca_bas) if pd.notna(parca_bas) else ''
            ay = ay_ismi(parca_bas) if pd.notna(parca_bas) else ''

            # Gelir / SPOF (şimdilik sözlük yoksa boş)
            gelir = gelir_sozluk.get(sid, '') if gelir_sozluk else ''
            spof = spof_sozluk.get(sid, '') if spof_sozluk else ''

            # Saha Durumu, Sabit Jen, Akü Bilgisi
            saha_durumu = saha_durumu_sozluk.get(sid, '') if saha_durumu_sozluk else ''
            sabit_jen = sabit_jen_sozluk.get(sid, '-') if sabit_jen_sozluk else '-'
            aku_bilgisi = aku_sozluk.get(sid, '') if aku_sozluk else ''

            # İl / İlçe (SAHA BİLGİLERİ sheetinden, data.xlsx'teki İl/İlçe yedek olarak kullanılır)
            if saha_bilgileri_sozluk and sid in saha_bilgileri_sozluk:
                il_gercek, ilce_gercek = saha_bilgileri_sozluk[sid]
            else:
                il_gercek = il
                ilce_gercek = str(satir.get('İlçe', '')).strip()

            # Cluster / Cluster Dağılımı - il/ilçe yazım varyantından (IL-A,
            # İL-A, il-a...) bağımsız tek kanonik formda (ortak fonksiyon,
            # ilce_guncelle_referanstan() ile aynı mantık).
            cluster, cluster_dagilimi = cluster_hesapla(il_gercek, ilce_gercek, cluster_dagilim_sozluk)

            # Ağırlık = Kesinti Süre Saat * Gelir (Teknoloji "sektör" ise /8) - bu gün
            # parçasının süresine göre (gün başına orantılı ağırlık)
            agirlik = ''
            try:
                g = float(gelir) if gelir not in ('', None) else 0
                kesinti_saat = kesinti_sure_sn / 3600
                teknoloji_str = str(satir.get('CELL', '')).strip().upper()
                if g > 0:
                    agirlik = (kesinti_saat * g / 8) if teknoloji_str == 'SEKTÖR' else (kesinti_saat * g)
            except:
                pass

            # 3G/4G Data Lost ve Cluster Etki% (tarih + site id eşleşmesi) - Cluster Kayıp
            # Analizi dosyasında kayıp oranı GÜN bazlı tutulduğundan, bu GÜN PARÇASININ
            # kendi tarihine (tarih_split) göre aranır - orijinal olay tarihine göre değil.
            data3g = data4g = etki3g = etki4g = ''
            if data_lost_sozluk is not None and tarih_split is not None:
                anahtar = (sid, tarih_split)
                kayit = data_lost_sozluk.get(anahtar, {})
                data3g = kayit.get('3g_data_lost', '')
                etki3g = kayit.get('3g_etki', '')
                data4g = kayit.get('4g_data_lost', '')
                etki4g = kayit.get('4g_etki', '')
                # Kayıp dosyasında satır var ama hücre boşsa (NaN) pandas NaN döner -
                # bu durumda '' (eksik veri) kabul edilir; 0 ise (gerçek sıfır kayıp)
                # olduğu gibi bırakılır, boşa çevrilmez.
                if pd.isna(data3g):
                    data3g = ''
                if pd.isna(etki3g):
                    etki3g = ''
                if pd.isna(data4g):
                    data4g = ''
                if pd.isna(etki4g):
                    etki4g = ''

            # Toplam Data Lost Kayıp = 3G + 4G (0 değerleri de toplama dahil - sadece
            # veri hiç yoksa (data3g VE data4g ikisi de '') toplam boş kalır)
            try:
                if data3g == '' and data4g == '':
                    toplam_data_lost = ''
                else:
                    toplam_data_lost = (float(data3g) if data3g != '' else 0) + (float(data4g) if data4g != '' else 0)
            except:
                toplam_data_lost = ''

            # Reason Yeni Format
            reason = reason_yeni_format(prob, etki_df, gelir, spof)

            # Etki Analiz Kodu, Üst Kırılım, Alt Kırılım (Bölge Kök Sebep'e göre)
            kok_sebep = str(satir.get('KOD', '')).strip()
            etki_kodu, ust_kirilim, alt_kirilim = etki_analiz_kodu_bul(kok_sebep, etki_df)

            # Backup Kırılım (sadece enerji kaynaklı kesintilerde)
            bkp_kirilim = ''
            if reason in ('ENERJİ', 'ENERJİ Tİ'):
                bkp_kirilim = backup_kirilim(backup_sn)

            # Alt Kırılım boş/"0" ise Backup Kırılım değeriyle eşitle
            if alt_kirilim in ('', '0', 'nan', '0.0') and bkp_kirilim:
                alt_kirilim = bkp_kirilim

            sonuc_satirlari.append({
                'site_id': sid,
                'il': il,
                'tarih': tarih_split,
                'problem_turu': prob,
                # Mains Başlangıç (N kolonu, eski/orijinal): mains bulunamazsa eskisi gibi
                # BU GÜN PARÇASININ kendi kesinti başlangıcına eşitlenir.
                'mains_baslangic': (mains_bas if (mains_bas is not None and pd.notna(mains_bas)) else parca_bas).strftime('%H:%M') if pd.notna(parca_bas) else '-',
                # Mains Başlangıç 2 / Mains Bitiş / Mains İE No (sonradan eklenen kolonlar):
                # sahanın o güne ait mains kaydı varsa kesinti saatine uymasa dahi yazılır,
                # hiç mains kaydı yoksa boş kalır.
                'mains_baslangic_2': mains_bas_2.strftime('%H:%M') if mains_bas_2 is not None and pd.notna(mains_bas_2) else '-',
                'mains_bitis': mains_bit_2.strftime('%H:%M') if mains_bit_2 is not None and pd.notna(mains_bit_2) else '-',
                'mains_ie_no': mains_kayit_no_2 if mains_kayit_no_2 else '-',
                'kesinti_2g3g_saat': kesinti_2g3g_saat,
                'kesinti_baslangic': parca_bas.strftime('%H:%M') if pd.notna(parca_bas) else '',
                'kesinti_bitis': parca_bit.strftime('%H:%M') if pd.notna(parca_bit) else '',
                'ilce': ilce_gercek,
                'ekipman': str(satir.get('EKİPMAN', '')).strip(),
                'kok_sebep': str(satir.get('KOD', '')).strip(),
                'teknoloji': str(satir.get('CELL', '')).strip(),
                'aciklama': str(satir.get('Bço Notu', '')).strip(),
                'toplam_mains_sure_saat': format_saat(toplam_mains_sn),
                'toplam_mains_sayi': il_mains_sayi.get(anahtar_mt, 0),
                'week': week,
                'kesinti_sure': format_saat(kesinti_sure_sn),
                'kesinti_sure_saat': round(kesinti_sure_sn / 3600, 4),
                'backup': format_saat(backup_sn) if prob == 'ELEKTRIK KESINTISI.' or prob == 'ELEKTRIK KESINTISI' else '',
                'mudahale_suresi': format_saat(mudahale_sn),
                'ay': ay,
                'reason_yeni_format': reason,
                'gelir': gelir,
                'spof': spof,
                'etki_analiz_kodu': etki_kodu,
                'ust_kirilim': ust_kirilim,
                'alt_kirilim': alt_kirilim,
                'backup_kirilim': bkp_kirilim,
                'saha_durumu': saha_durumu,
                'sabit_jen': sabit_jen,
                'aku_bilgisi': aku_bilgisi,
                'cluster': cluster,
                'cluster_dagilimi': cluster_dagilimi,
                'agirlik': round(agirlik, 2) if agirlik != '' else '',
                '3g_data_lost': data3g,
                '4g_data_lost': data4g,
                '3g_cluster_etki': etki3g,
                '4g_cluster_etki': etki4g,
                'toplam_data_lost_kayip': round(toplam_data_lost, 4) if toplam_data_lost != '' else '',
            })

    sonuc_df = pd.DataFrame(sonuc_satirlari)

    # Ağırlık 2W% = Ağırlık / Genel Toplam Ağırlık
    agirlik_sayisal = pd.to_numeric(sonuc_df['agirlik'], errors='coerce')
    genel_toplam_agirlik = agirlik_sayisal.sum()
    if genel_toplam_agirlik > 0:
        sonuc_df['agirlik_2w_yuzde'] = agirlik_sayisal / genel_toplam_agirlik
    else:
        sonuc_df['agirlik_2w_yuzde'] = ''

    # Yıllık Kesinti Saha Sayısı (mevcut veri seti içinde, site id tekrar sayısı)
    sonuc_df['yillik_kesinti_sayisi'] = sonuc_df.groupby('site_id')['site_id'].transform('count')

    # Haftalık Kesinti Saha Sayısı (mevcut veri seti içinde, aynı WEEK + site id tekrar sayısı)
    sonuc_df['haftalik_kesinti_sayisi'] = sonuc_df.groupby(['week', 'site_id'])['site_id'].transform('count')

    # Yıllık Kesinti Kod Dağılımı (site id bazında reason_yeni_format dağılımı)
    def kod_dagilimi_uret(site_id):
        alt_kume = sonuc_df[sonuc_df['site_id'] == site_id]
        sayim = alt_kume['reason_yeni_format'].value_counts()
        return ' | '.join([f"{kod}:{adet}" for kod, adet in sayim.items()])

    sonuc_df['yillik_kod_dagilimi'] = sonuc_df['site_id'].apply(kod_dagilimi_uret)

    print(f"Toplam satır: {len(df)}")
    print(f"BUTUN SEKTORLER tekil saha: {len(butun_sektorler)}")
    print(f"Mains kayıtlı tekil saha: {len(mains_sozluk)}")
    print(f"İl bazlı mains süre/sayı: {il_mains_sayi}")
    return sonuc_df

def mains_3kolon_backfill_oku(data_yolu: str) -> pd.DataFrame:
    """
    Geçmiş (2026) data.xlsx dosyalarından SADECE mains_baslangic_2 / mains_bitis / mains_ie_no
    kolonlarını geriye dönük doldurmak için kullanılır. sayfa1_oku'yu sözlüksüz (varsayılan)
    çağırır — bu 3 alan gelir/spof/referans sözlüklerine bağlı değildir, sadece data.xlsx'teki
    mains eşleştirme mantığına (ELEKTRIK KESINTISI + Kayıt Numarası) dayanır. 2g-3g kesinti
    saati burada DOLDURULMAZ (geçmiş dosyalarda henüz bu veriyle test edilmedi).
    """
    df = sayfa1_oku(data_yolu)
    return df[['site_id', 'tarih', 'mains_baslangic_2', 'mains_bitis', 'mains_ie_no']]


def mains_tum_kolonlar_backfill_oku(data_yolu: str) -> pd.DataFrame:
    """
    data.xlsx yeniden yüklenmeden, SADECE mains eşleştirme mantığında bir kod değişikliği
    yapıldıktan sonra mevcut kayıtları güncellemek için kullanılır. mains_baslangic (legacy
    N kolonu), mains_baslangic_2, mains_bitis, mains_ie_no VE Toplam Mains Süresi/Sayısı
    alanlarını döner - bunların hiçbiri referans.xlsx'e (gelir/spof/il/ilçe/cluster/saha
    durumu/sabit jen/akü bilgisi) bağlı değildir, sadece data.xlsx'teki mains verisine
    dayanır; sayfa1_oku sözlüksüz (varsayılan) çağrılır. 2g-3g kesinti saati burada
    DOLDURULMAZ (mains hesaplaması değil, ayrı bir alan).
    """
    df = sayfa1_oku(data_yolu)
    return df[[
        'site_id', 'tarih', 'mains_baslangic', 'mains_baslangic_2', 'mains_bitis',
        'mains_ie_no', 'toplam_mains_sure_saat', 'toplam_mains_sayi'
    ]]

def _font_kirmizi_mi(font) -> bool:
    """Bir openpyxl Font nesnesinin kırmızı (FF0000) olup olmadığını kontrol eder."""
    try:
        if font is None or font.color is None:
            return False
        rgb = font.color.rgb
        return isinstance(rgb, str) and rgb.strip().upper().endswith('FF0000')
    except:
        return False


def revize_kirmizi_ve_sure_oku(revize_yolu: str, n_satir: int, wb=None):
    """
    revize_kirmizi_boya_oku + revize_kesinti_suresi_oku BİRLEŞİK hali. İkisi de yüklenen
    revize dosyasının (Tüm Kesintiler sheeti, büyük/çok sheetli olabiliyor) kendi
    load_workbook(data_only=True) çağrısını yapıyordu - yani AYNI dosya tam olarak 2 KEZ
    baştan sona parse ediliyordu. Burada TEK workbook açılıp aynı ws üzerinden hem
    kırmızı yazı (3G/4G DATA LOST TRAFİK font rengi) hem de Kesinti Süre ( Saat) okunur.
    Dönen değerler ve hesaplama mantığı (format, number_format kontrolü, debug print'ler
    dahil) eski iki fonksiyonla BİREBİR AYNIDIR - sadece dosya 1 kez açılır.

    wb: zaten açılmış bir openpyxl Workbook verilirse (ör. _revize_yukle_arka_plan aynı
    yüklenen dosyayı avb_sheet_kopyala_coklu ile de kullanıyorsa) o nesne üzerinde
    çalışılır ve BURADA KAPATILMAZ - aynı (büyük, çok sheetli) dosyanın ikinci kez
    baştan sona açılması önlenir. wb=None (varsayılan) ise davranış eskisiyle birebir
    aynıdır: kendi load_workbook'unu açar ve işi bitince kapatır.
    Dönen: (kirmizi_3g, kirmizi_4g, kesinti_sure_ham) — her biri uzunluk n_satir.
    """
    from openpyxl import load_workbook
    import datetime as _dt
    kendi_wb = wb is None
    try:
        if kendi_wb:
            wb = load_workbook(revize_yolu, data_only=True)
        if 'Tüm Kesintiler' not in wb.sheetnames:
            return [False] * n_satir, [False] * n_satir, [None] * n_satir
        ws = wb['Tüm Kesintiler']
        basliklar = {}
        for col_idx, hucre in enumerate(ws[1], start=1):
            if hucre.value is not None:
                basliklar[_kolon_normalize(hucre.value)] = col_idx
        col_3g = basliklar.get(_kolon_normalize('3G DATA LOST TRAFİK'))
        col_4g = basliklar.get(_kolon_normalize('4G DATA LOST TRAFİK'))
        col_sure = basliklar.get(_kolon_normalize('Kesinti Süre ( Saat)'))
        if not col_sure:
            print(f"revize_kirmizi_ve_sure_oku: 'Kesinti Süre ( Saat)' kolonu bulunamadı. "
                  f"Tüm Kesintiler başlıkları: {[h.value for h in ws[1] if h.value is not None]}")

        kirmizi_3g, kirmizi_4g, sonuc_sure = [], [], []
        for i in range(n_satir):
            row_idx = i + 2
            k3 = _font_kirmizi_mi(ws.cell(row=row_idx, column=col_3g).font) if col_3g else False
            k4 = _font_kirmizi_mi(ws.cell(row=row_idx, column=col_4g).font) if col_4g else False
            kirmizi_3g.append(k3)
            kirmizi_4g.append(k4)

            sn = None
            if col_sure:
                hucre = ws.cell(row=row_idx, column=col_sure)
                v = hucre.value
                fmt = str(hucre.number_format or '').lower()
                # Excel'in saat/süre number_format kodları her zaman 'h' ve ':' içerir
                # (ör. '[h]:mm', 'hh:mm:ss'); düz sayı formatlarında (General, 0.00, ...)
                # ikisi birden bulunmaz.
                _gun_kesri_mi = 'h' in fmt and ':' in fmt
                if v is None or (isinstance(v, str) and v.strip() in ('', '-', 'nan', 'None')):
                    sn = None
                elif isinstance(v, str):
                    sn = _saat_str_to_saniye(v) if ':' in v else None
                    if sn is None:
                        try:
                            sayi = float(v.replace(',', '.'))
                            sn = sayi * 86400 if _gun_kesri_mi else sayi * 3600
                        except:
                            sn = None
                elif isinstance(v, _dt.timedelta):
                    sn = v.total_seconds()
                elif isinstance(v, _dt.time):
                    sn = v.hour * 3600 + v.minute * 60 + v.second
                elif isinstance(v, (int, float)):
                    sn = float(v) * 86400 if _gun_kesri_mi else float(v) * 3600
                if i < 5:
                    print(f"revize_kirmizi_ve_sure_oku: satir {i}: ham_deger={v!r} "
                          f"({type(v).__name__}, format={fmt!r}) -> sn={sn}")
            sonuc_sure.append(format_saat(sn) if sn is not None else None)
        if kendi_wb:
            wb.close()
        return kirmizi_3g, kirmizi_4g, sonuc_sure
    except Exception as e:
        print(f"revize_kirmizi_ve_sure_oku: hata: {e}")
        return [False] * n_satir, [False] * n_satir, [None] * n_satir


def revize_yukle_oku(revize_yolu: str, etki_df: pd.DataFrame = None,
                      aku_sozluk: dict = None, saha_durumu_sozluk: dict = None,
                      yil: int = None, wb=None) -> pd.DataFrame:
    """
    Yüklenen revize excelini 'Tüm Kesintiler' sheetinden okur, DB kolon adlarına çevirir.
    Kolon eşleşmesi büyük/küçük harf ve ı/İ/I/i farkı gözetmeden (normalize edilerek)
    yapılır — başlıkta ufak bir yazım/boşluk farkı olsa bile (ör. 'Week' vs 'WEEK')
    kolon artık sessizce boş geçilmez; eşleşmeyenler konsola basılır.
    etki_df verilirse, türetilmiş alanlar (Reason, Etki Analiz Kodu, Üst/Alt Kırılım,
    Backup Kırılım, Ağırlık) satır bazında yeniden hesaplanıp güncellenir.

    yil: /revize-yukle formundan gelen revize dosyasının yılı (ör. 2025). 2025'e özel
    kurallar (Kesinti Süre/Etki Analiz Kodu hesaplanmadan direkt alınması vb.) satırın
    KENDİ tarihine değil bu parametreye göre uygulanır -- 2025 revizesinde yıl sınırını
    aşan (ör. Mart 2026) tarihli satırlar da olabiliyor, hepsi aynı dosyanın kuralına tabi.

    SAHA DURUMU ve AKÜ BİLGİSİ kolonları revize şablonuna sonradan eklendi; geçmiş
    satırlarda excelde bu veri hiç yok. SAHA DURUMU'nun "her zaman güncel referansı
    yansıtması" gerektiğinden saha_durumu_sozluk verilirse HER satırda güncel referans
    değeriyle baştan yazılır (excelde/DB'de ne olursa olsun). AKÜ BİLGİSİ ise gelir/spof
    gibi "data.xlsx yüklendiği andaki referansın anlık görüntüsü" olması gerektiğinden
    aku_sozluk verilirse SADECE o satırda akü bilgisi boşsa doldurulur — zaten dolu
    (daha önce bir anda snapshot'lanmış) değerler ezilmez.

    wb: zaten açılmış bir openpyxl Workbook verilirse revize_kirmizi_ve_sure_oku'ya
    olduğu gibi aktarılır (bkz. o fonksiyonun docstring'i) - aynı yüklenen dosyanın
    tekrar baştan sona açılması önlenir. wb=None (varsayılan) davranış eskisiyle
    birebir aynıdır.

    PERFORMANS: etki_df'ten türetilen alanlar (reason_yeni_format'ın fallback dalı ve
    etki_analiz_kodu_bul) eskiden df.apply içinde HER SATIR için ayrı ayrı DataFrame
    filtreleniyordu (n_satir kez aynı etki_df'i baştan taranıyordu). Şimdi etki_df'ten
    BİR KEZ {anahtar: değer} sözlükleri kurulup (_reason_sozluk_olustur,
    _etki_sozluk_olustur) her satırda O(1) sözlük okuması yapılıyor - sonuç birebir
    aynı ('first match wins' semantiği korunur), tek fark hız. etki_df HER revize
    yüklemesinde dosyadan yeniden okunduğundan (etki_analiz_oku), bu sözlükler de her
    çağrıda o GÜNCEL etki_df'ten baştan kurulur - kullanıcı Etki Analiz Kodları
    sheetinde bir reason eşleşmesini değiştirmişse, bir sonraki yüklemede bu değişiklik
    otomatik yansır, eski/önbelleklenmiş bir değer kalmaz.
    """
    from export_motor import KOLON_ESLESME
    df = pd.read_excel(revize_yolu, sheet_name='Tüm Kesintiler', dtype=str)
    df.columns = [str(c).strip() for c in df.columns]

    esleme = {db_kolon: [excel_basligi] for db_kolon, excel_basligi in KOLON_ESLESME.items()}
    df = _kolon_esle(df, esleme)

    eksik = [db_kolon for db_kolon in KOLON_ESLESME if db_kolon not in df.columns]
    if eksik:
        print(f"revize_yukle_oku: eşleşmeyen DB kolonları: {eksik}")
        print(f"  excel'deki başlıklar: {list(df.columns)}")

    if 'site_id' in df.columns:
        _sid = df['site_id'].astype(str).str.strip()
        if saha_durumu_sozluk is not None:
            df['saha_durumu'] = _sid.map(saha_durumu_sozluk).fillna('-')
        if aku_sozluk is not None:
            if 'aku_bilgisi' not in df.columns:
                df['aku_bilgisi'] = ''
            _bos = df['aku_bilgisi'].isna() | df['aku_bilgisi'].astype(str).str.strip().isin(['', 'nan', 'None'])
            if _bos.any():
                df.loc[_bos, 'aku_bilgisi'] = _sid[_bos].map(aku_sozluk).fillna('-')

    if etki_df is not None and not df.empty:
        # Bkz. fonksiyon docstring'i (PERFORMANS notu) - bu iki sözlük etki_df'ten BİR
        # KEZ kurulur, df.apply içindeki HER satır çağrısında yeniden kurulmaz.
        _reason_sozluk = _reason_sozluk_olustur(etki_df)
        _etki_sozluk = _etki_sozluk_olustur(etki_df)
        turetilmis = df.apply(
            lambda satir: kesinti_turetilmis_hesapla(
                satir.to_dict(), etki_df, revize_yili=yil,
                reason_sozluk=_reason_sozluk, etki_sozluk=_etki_sozluk
            ),
            axis=1, result_type='expand')
        for kolon in turetilmis.columns:
            df[kolon] = turetilmis[kolon]

    # SADECE 2025 REVİZE DOSYASI (yil==2025, satırın kendi tarihi değil): Kesinti
    # Süre ( Saat) pandas dtype=str okumasıyla bozulmuş/boş kalmış olabilir (bkz.
    # revize_kirmizi_ve_sure_oku docstring) — hücre openpyxl ile doğrudan okunup
    # düzeltilir. 2026 ve diğer yıl dosyalarındaki mevcut davranışa dokunulmaz.
    # NOT: kesinti süresi VE kırmızı-yazı (3G/4G DATA LOST TRAFİK) okuması eskiden
    # 2 AYRI load_workbook(revize_yolu) çağrısıyla (revize_kesinti_suresi_oku +
    # revize_kirmizi_boya_oku) yapılıyordu - aynı (büyük, çok sheetli) yüklenen
    # dosya 2 kez baştan sona parse ediliyordu. Artık TEK çağrıda birlikte okunur,
    # sonuç/davranış birebir aynı.
    kirmizi_3g, kirmizi_4g, kesinti_sure_ham = revize_kirmizi_ve_sure_oku(revize_yolu, len(df), wb=wb)
    if 'kesinti_sure' not in df.columns:
        df['kesinti_sure'] = None
    if 'kesinti_sure_saat' not in df.columns:
        df['kesinti_sure_saat'] = None
    # 2025 revizesinde etki_df bloğu yukarıda 'kesinti_sure_saat' kolonunu, tüm satırları
    # kaynak Excel'den (dtype=str okumasıyla) gelen string/None değerlerle DEĞİŞTİRMİŞ
    # olabiliyor (_yil_2025 dalında kesinti_sure_saat hesaplanmıyor, satirdaki ham değer
    # aynen dönüyor). Pandas bu durumda kolonu (tüm değerler string/NaN olduğundan) katı
    # bir string dtype'a çeviriyor; birkaç satır sonra aşağıdaki döngüde float YAZILMAYA
    # çalışılınca "Invalid value ... for dtype 'str'" hatası patlıyor. object dtype'a
    # geri çevrilerek hem string hem float değer yazılabilmesi sağlanır.
    df['kesinti_sure'] = df['kesinti_sure'].astype(object)
    df['kesinti_sure_saat'] = df['kesinti_sure_saat'].astype(object)
    _doldurulan = 0
    if yil == 2025:
        # 2025 revizesinde Kesinti Bitiş hiç yok, bu yüzden Kesinti Süre ( Saat)
        # HESAPLANAMAZ - yüklenen excelin Q kolonundaki değer DOĞRUDAN kullanılır.
        # Önceden sadece pandas'ın (dtype=str) BOŞ bıraktığı hücrelerde devreye
        # giriyordu (_bos_mu kontrolü); ama pandas bazı sayısal/gün-kesri hücrelerini
        # boş değil, anlamsız bir string'e çeviriyordu (ör. '3.0208333333') - bu
        # durumda _bos_mu False dönüp openpyxl'den doğru okunan değer hiç
        # yazılmıyordu. Artık openpyxl'den okunan değer (deger is not None) HER
        # ZAMAN kullanılır, pandas'ın okuduğu değere bakılmaz.
        for i, deger in enumerate(kesinti_sure_ham):
            if deger is None:
                continue
            idx = df.index[i]
            df.at[idx, 'kesinti_sure'] = deger
            sn = _saat_str_to_saniye(deger)
            if sn is not None:
                df.at[idx, 'kesinti_sure_saat'] = round(sn / 3600, 4)
            _doldurulan += 1
    print(f"revize_yukle_oku: Kesinti Süre {_doldurulan}/{len(df)} satırda (sadece 2025 revize dosyasında, yil={yil}) openpyxl ile dolduruldu.")

    # Geçmiş veride etki3g/etki4g hesaplanamadığından (Cluster Kayıp Analizi o tarih için
    # yüklenmemiş), kullanıcının excelde zaten kırmızıya boyadığı 3G/4G DATA LOST TRAFİK
    # hücreleri okunup korunur (export sırasında %10 kuralına ek olarak kullanılır).
    df['kirmizi_3g_kaynak'] = kirmizi_3g
    df['kirmizi_4g_kaynak'] = kirmizi_4g

    return df

def aku_excel_oku(dosya_yolu: str) -> pd.DataFrame:
    df = pd.read_excel(dosya_yolu)
    df = df.rename(columns={
        'Site ID': 'site_id',
        'Son Not': 'not_metni',
        'Aksiyon Türü': 'aksiyon_turu',
        'Aksiyon Tarihi': 'tarih',
    })
    return df

def sicaklik_excel_oku(dosya_yolu: str) -> pd.DataFrame:
    df = pd.read_excel(dosya_yolu)
    df = df.rename(columns={
        'Site ID': 'site_id',
        'Son Not': 'not_metni',
        'Aksiyon Türü': 'aksiyon_turu',
        'Aksiyon Tarihi': 'tarih',
    })
    return df

if __name__ == '__main__':
    etki_df = etki_analiz_oku('revize.xlsx')
    gelir_s = gelir_sozluk_oku('referans.xlsx')
    spof_s = spof_sozluk_oku('referans.xlsx')
    saha_durumu_s = saha_durumu_sozluk_oku('referans.xlsx')
    sabit_jen_s = sabit_jen_sozluk_oku('referans.xlsx')
    aku_s = aku_sozluk_oku('referans.xlsx')
    saha_bilgileri_s = saha_bilgileri_sozluk_oku('referans.xlsx')
    cluster_dagilim_s = cluster_dagilim_sozluk_oku('referans.xlsx')
    data_lost_s = data_lost_sozluk_oku('Cluster Kayıp Analizi.xlsx')

    sonuc = sayfa1_oku(
        'data.xlsx', etki_df=etki_df, gelir_sozluk=gelir_s, spof_sozluk=spof_s,
        saha_durumu_sozluk=saha_durumu_s, sabit_jen_sozluk=sabit_jen_s,
        aku_sozluk=aku_s, saha_bilgileri_sozluk=saha_bilgileri_s,
        cluster_dagilim_sozluk=cluster_dagilim_s, data_lost_sozluk=data_lost_s
    )

    print()
    print("=== ERN4Q data lost kontrolü ===")
    print(sonuc[sonuc['site_id'] == 'ERN4Q'][
        ['site_id', '3g_data_lost', '3g_cluster_etki', '4g_data_lost',
         '4g_cluster_etki', 'toplam_data_lost_kayip']
    ].to_string())
    print()
    print("=== Toplu hesaplama kontrolü ===")
    print(sonuc[['site_id', 'week', 'agirlik', 'agirlik_2w_yuzde',
                  'yillik_kesinti_sayisi', 'haftalik_kesinti_sayisi', 'yillik_kod_dagilimi']].head(10).to_string())