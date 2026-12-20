import pandas as pd
import re
import os
import shutil
import warnings
from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font
from veritabani import tum_veriyi_oku, haftalik_kesinti_sayisi_hesapla, yansimayan_sahalar_kaydet, yansimayan_sahalar_temizle_eslesenler
from excel_motor import guvenli_tarih_parse, _kolon_normalize
from openpyxl.styles import PatternFill, Font, Border, Side, Alignment


warnings.filterwarnings('ignore')
from datetime import datetime, time as dt_time

def saat_objesine_cevir(deger):
    """
    'HH:MM' veya 'HH:MM:SS' formatındaki string'i Python time objesine çevirir.
    24 saati geçen değerler (örn '64:06:00') için saat kısmını 24'e göre mod alır
    ama gösterimde toplam süreyi korumak için openpyxl'in özel saat formatını kullanır.
    'X days, HH:MM:SS' / 'X days HH:MM:SS' formatındaki değerler (örn. Toplam Mains
    Süresi gibi [hh]:mm:ss biçimli bir kolonun revize yüklemesinde datetime.timedelta
    olarak okunup DB'ye öyle yazılmasından kaynaklanır) önce gün kısmı saate çevrilip
    birleştirilir — böylece '2 days, 21:34:00' yerine toplam '69:34:00' saat olarak
    hesaplanır. Çevrilemezse orijinal string'i döner.
    """
    if deger is None or str(deger).strip() in ('', 'nan', '-', 'None'):
        return None
    s = str(deger).strip()
    gun_eslesme = re.match(r'(-?\d+)\s*days?,?\s*(\d+):(\d+):(\d+(?:\.\d+)?)', s)
    if gun_eslesme:
        gun, h, m, sec = gun_eslesme.groups()
        toplam_saat = int(gun) * 24 + int(h)
        s = f"{toplam_saat}:{m}:{int(float(sec))}"
    try:
        parcalar = s.split(':')
        if len(parcalar) == 2:
            h, m = int(parcalar[0]), int(parcalar[1])
            sec = 0
        elif len(parcalar) == 3:
            h, m, sec = int(parcalar[0]), int(parcalar[1]), int(float(parcalar[2]))
        else:
            return s
        # 24 saati geçen süreler (Toplam Mains Süresi, bazı Kesinti Süreleri gibi)
        # Excel'de gün kesri olarak saklanır, [hh]:mm:ss formatı ile gösterilir
        toplam_saniye = h * 3600 + m * 60 + sec
        return toplam_saniye / 86400  # gün kesri olarak Excel zaman değeri
    except:
        return s

INCE_CIZGI = Side(style='thin')
TABLO_BORDER = Border(
    left=INCE_CIZGI, right=INCE_CIZGI,
    top=INCE_CIZGI, bottom=INCE_CIZGI
)

# Veritabanı kolon adı -> revize.xlsx Tüm Kesintiler başlık adı eşleşmesi
KOLON_ESLESME = {
    'week': 'WEEK',
    'tarih': 'Tarih',
    'cluster': 'Cluster',
    'cluster_dagilimi': 'Cluster Dağılımı',
    'ilce': 'İlçe',
    'haftalik_kesinti_sayisi': 'Haftalık Kesinti Saha Sayısı',
    'yillik_kesinti_sayisi': 'Yıllık Kesinti Saha Sayısı',
    'yillik_kod_dagilimi': 'Yıllık Kesinti Kod Dağılımı ',
    'toplam_mains_sure_saat': 'Toplam Mains Süresi',
    'toplam_mains_sayi': 'Toplam Mains Sayısı',
    'site_id': 'Site ID',
    'problem_turu': 'Problem Türü',
    'reason_yeni_format': 'REASON YENİ FORMAT',
    'mains_baslangic': 'Mains başlangıç',
    'kesinti_baslangic': 'Kesinti Başlangıç',
    'kesinti_bitis': 'Kesinti Bitiş',
    'kesinti_sure': 'Kesinti Süre \n( Saat)',
    'backup': 'Backup',
    'mudahale_suresi': 'Müdahale Süresi',
    'kesinti_sure_saat': 'KESİNTİ SÜRE SAAT',
    'gelir': 'GELİR',
    'agirlik': 'AĞIRLIK',
    'agirlik_2w_yuzde': 'AĞIRLIK 2W %',
    'spof': 'SPOF',
    'sabit_jen': 'Sabit Jeneratör Durumu',
    'aciklama': 'Açıklama / Aksiyon',
    'aksiyon': 'Aksiyon',
    'data3g': '3G DATA LOST TRAFİK',
    'data4g': '4G DATA LOST TRAFİK',
    'etki3g': '3G CLUSTER ETKİ %',
    'etki4g': '4G CLUSTER ETKİ %',
    'toplam_data_lost_kayip': 'TOPLAM DATA LOST KAYIP',
    'teknoloji': 'Teknoloji',
    'ekipman': 'Ekipman',
    'aku_bilgisi': 'AKÜ BİLGİSİ',
    'etki_analiz_kodu': 'Etki Analiz Kodu',
    'kok_sebep': 'Bölge Kök Sebep',
    'backup_kirilim': 'Backup Kırılım',
    'ay': 'AY',
    'ust_kirilim': 'Üst Kırılım',
    'alt_kirilim': 'Alt Kırılım',
    'saha_durumu': 'SAHA DURUMU',
    'kesinti_2g3g_saat': '2G-3G KESİNTİ SAATİ',
    'mains_baslangic_2': 'MAİNS BAŞLANGI',
    'mains_bitis': 'MAİNS BİTİŞ',
    'mains_ie_no': 'MAİNS İE NO',
}
SAAT_KOLONLARI_KISA = {
    'mains_baslangic', 'mains_baslangic_2', 'mains_bitis', 'kesinti_baslangic', 'kesinti_bitis',
    'kesinti_sure', 'backup', 'mudahale_suresi', 'kesinti_2g3g_saat'
}
SAAT_KOLONLARI_UZUN = {
    'toplam_mains_sure_saat'
}
# Renk sabitleri
KIRMIZI_YAZI = Font(color='FFFF0000')
MAVI_DOLGU = PatternFill('solid', start_color='FF9BC2E6')
SAAT_KOLONLARI = SAAT_KOLONLARI_KISA | SAAT_KOLONLARI_UZUN

# Reason Yeni Format → Özet Format satır adı eşleşmesi
REASON_OZET_ESLESME = {
    'ENERJİ Tİ': 'Enerji - Takdiri İlahi',
    'ENERJİ': 'Enerji',
    'FİBER': 'Fiber',
    'TRANSMİSYON': 'Transmisyon',
    'HW': 'HW',
    'SW': 'SW',
    'PLANLI CALISMA': 'Operasyonel Hata',
    'DİĞER': 'Diğer (Yıldırım, Yangın, Sel , Mal sahibi müd.)',
    'SICAKLIK': 'Sıcaklık',
    'HIRSIZLIK': 'Hırsızlık',
}

OZET_SATIRLAR = [
    'Enerji - Takdiri İlahi', 'Enerji', 'Fiber', 'Transmisyon',
    'HW', 'SW', 'Operasyonel Hata',
    'Diğer (Yıldırım, Yangın, Sel , Mal sahibi müd.)',
    'Sıcaklık', 'Hırsızlık', 'Toplam'
]

def _sheet_kopyala_iceri(wb_kaynak, wb_hedef, sheet_adi: str = 'AVB', birebir: bool = False):
    """
    avb_sheet_kopyala'nın TEK SHEET kopyalama mantığı - zaten AÇIK olan wb_kaynak/wb_hedef
    workbook nesneleri üzerinde çalışır, kendi load_workbook/save'ini YAPMAZ. Böylece
    avb_sheet_kopyala_coklu(), aynı kaynak (yüklenen revize dosyası) ve hedef (şablon)
    workbook'unu BİR KEZ açıp birden fazla sheet (ör. 'AVB' + 'Etki Analiz Kodları')
    için bu fonksiyonu çağırıp sonunda TEK SEFER save edebilir - eskiden her sheet için
    ayrı ayrı avb_sheet_kopyala() çağrılıyordu, bu da aynı (genelde büyük, çok sheetli)
    kaynak/hedef dosyasını 2 kez baştan sona açıp 2 kez kaydediyordu.
    """
    from copy import copy

    if sheet_adi not in wb_kaynak.sheetnames:
        print(f"Kaynak dosyada {sheet_adi} sheeti yok")
        return

    ws_kaynak = wb_kaynak[sheet_adi]

    # Hedef sheeti sil, yenisini oluştur
    if sheet_adi in wb_hedef.sheetnames:
        idx = wb_hedef.sheetnames.index(sheet_adi)
        del wb_hedef[sheet_adi]
        ws_hedef = wb_hedef.create_sheet(sheet_adi, idx)
    else:
        ws_hedef = wb_hedef.create_sheet(sheet_adi)

    # Sütun genişliklerini kopyala
    for col, dim in ws_kaynak.column_dimensions.items():
        ws_hedef.column_dimensions[col].width = dim.width
        if birebir:
            ws_hedef.column_dimensions[col].hidden = dim.hidden
            ws_hedef.column_dimensions[col].outlineLevel = dim.outlineLevel

    # Satır yüksekliklerini kopyala
    for row, dim in ws_kaynak.row_dimensions.items():
        ws_hedef.row_dimensions[row].height = dim.height
        if birebir:
            ws_hedef.row_dimensions[row].hidden = dim.hidden
            ws_hedef.row_dimensions[row].outlineLevel = dim.outlineLevel

    # Hücreleri kopyala (değer + stil)
    # Performans: aynı stil (font/fill/border/alignment) onlarca/yüzlerce hücrede tekrar
    # ediyor olabilir - openpyxl bir workbook'u açarken aynı stile sahip hücreler genelde
    # AYNI Font/Fill/Border/Alignment Python nesnesini paylaşır. Her hücre için copy() ile
    # YENİ bir nesne üretmek yerine, kaynaktaki stil nesnesi (id() ile) daha önce
    # kopyalandıysa o kopya tekrar kullanılır. Sonuç BİREBİR AYNI kalır (her hedef hücre
    # yine kendi kopya stil nesnesine sahip olur, kaynakla paylaşılmaz) - sadece gereksiz
    # tekrar copy() çağrıları ve openpyxl'in save() sırasında yapması gereken stil
    # karşılaştırma/serileştirme işi azalır.
    _font_cache, _fill_cache, _border_cache, _align_cache = {}, {}, {}, {}

    def _onbellekli_kopya(cache, nesne):
        if nesne is None:
            return None
        anahtar = id(nesne)
        kopya = cache.get(anahtar)
        if kopya is None:
            kopya = copy(nesne)
            cache[anahtar] = kopya
        return kopya

    for row in ws_kaynak.iter_rows():
        for cell in row:
            yeni_hucre = ws_hedef.cell(row=cell.row, column=cell.column, value=cell.value)
            if cell.has_style:
                yeni_hucre.font = _onbellekli_kopya(_font_cache, cell.font)
                yeni_hucre.fill = _onbellekli_kopya(_fill_cache, cell.fill)
                yeni_hucre.border = _onbellekli_kopya(_border_cache, cell.border)
                yeni_hucre.alignment = _onbellekli_kopya(_align_cache, cell.alignment)
                yeni_hucre.number_format = cell.number_format

    if birebir:
        # Birleştirilmiş hücreler (merged cells) ve dondurulmuş bölmeler eskiden hiç
        # kopyalanmıyordu; bu da sayfanın gerçek dosyadan farklı/bozuk görünmesine
        # sebep oluyordu. Yüklenen dosya AYNEN yansıtılsın diye burada kopyalanır.
        for merge_range in ws_kaynak.merged_cells.ranges:
            try:
                ws_hedef.merge_cells(str(merge_range))
            except Exception as e:
                print(f"{sheet_adi}: birleşik hücre kopyalanamadı ({merge_range}): {e}")
        ws_hedef.freeze_panes = ws_kaynak.freeze_panes
        ws_hedef.sheet_view.showGridLines = ws_kaynak.sheet_view.showGridLines
        ws_hedef.sheet_view.zoomScale = ws_kaynak.sheet_view.zoomScale

    # Gömülü resimleri de kopyala (ör. Etki Analiz Kodları sheetindeki görsel) — eskiden
    # sadece hücre değeri+stili kopyalanıyordu, ws._images hiç taşınmıyordu.
    try:
        from openpyxl.drawing.image import Image as XLImage
        import io
        for img in getattr(ws_kaynak, '_images', []):
            try:
                yeni_img = XLImage(io.BytesIO(img._data()))
                yeni_img.anchor = copy(img.anchor)
                ws_hedef.add_image(yeni_img)
            except Exception as e:
                print(f"{sheet_adi}: bir resim kopyalanamadı: {e}")
    except Exception as e:
        print(f"{sheet_adi}: resim kopyalama atlandı: {e}")

    print(f"{sheet_adi} sheeti kopyalandı (birebir={birebir})")


def avb_sheet_kopyala_coklu(kaynak_yolu: str, hedef_yolu: str, sheet_listesi: list, wb_kaynak=None):
    """
    avb_sheet_kopyala()'nın BİRDEN FAZLA sheet için TEK load/save versiyonu.
    sheet_listesi: [(sheet_adi, birebir), ...]
    Eskiden _revize_yukle_arka_plan 'AVB' ve 'Etki Analiz Kodları' sheetlerini kopyalamak
    için avb_sheet_kopyala()'yı 2 KERE çağırıyordu - bu da aynı (büyük, çok sheetli)
    yüklenen revize dosyasını (kaynak_yolu) 2 kez, aynı şablonu (hedef_yolu) da 2 kez
    açıp kaydediyordu. Burada kaynak/hedef TEK SEFER açılır, her sheet için
    _sheet_kopyala_iceri çağrılır, sonunda TEK SEFER kaydedilir.

    wb_kaynak: zaten açılmış bir openpyxl Workbook verilirse (ör. aynı yüklenen revize
    dosyası _revize_yukle_arka_plan tarafından revize_yukle_oku ile de kullanılıyorsa)
    o nesne kullanılır ve burada KENDİ load_workbook'u YAPILMAZ/kapatılmaz - aynı (büyük,
    çok sheetli) dosyanın üçüncü kez baştan sona açılması önlenir. wb_kaynak=None
    (varsayılan) ise davranış eskisiyle birebir aynıdır: kaynak_yolu kendi açılır ve
    işlem bitince kapatılır.
    """
    kendi_kaynak = wb_kaynak is None
    if kendi_kaynak:
        wb_kaynak = load_workbook(kaynak_yolu)
    wb_hedef = load_workbook(hedef_yolu)
    for sheet_adi, birebir in sheet_listesi:
        _sheet_kopyala_iceri(wb_kaynak, wb_hedef, sheet_adi, birebir)
    if kendi_kaynak:
        wb_kaynak.close()
    wb_hedef.save(hedef_yolu)
    wb_hedef.close()


def avb_sheet_kopyala(kaynak_yolu: str, hedef_yolu: str, sheet_adi: str = 'AVB', birebir: bool = False):
    """
    Kaynak dosyadaki belirtilen sheeti (varsayılan AVB) hedef dosyaya birebir kopyalar.
    birebir=True (SADECE 2025 revizesi için kullanılır): hücre değer/stilinin yanında
    birleştirilmiş hücreler (merged cells), satır/sütun gizli-gösterme durumu ve dondurulmuş
    bölmeler (freeze panes) de kopyalanır -- bunlar eskiden kopyalanmadığı için 2025 AVB
    sheeti farklı/bozuk bir formatla (birleşik hücreler ayrışmış halde) geliyordu.
    NOT: tek sheet kopyalarken (ör. avb_sablon_ileri_al) davranış eskisiyle BİREBİR aynı -
    sadece gövde artık avb_sheet_kopyala_coklu() üzerinden (tek elemanlı liste ile) çalışıyor.
    """
    avb_sheet_kopyala_coklu(kaynak_yolu, hedef_yolu, [(sheet_adi, birebir)])


def avb_sablon_ileri_al(hazir_yolu: str, sablon_yolu: str, kesim_tarihi, yil: int = None):
    """
    AVB sheetindeki 'hibrit strateji' sınırını (BOLUM 1: şablondan birebir / BOLUM 2:
    DB + Cluster Kayıp Analizi dosyasından otomatik hesap) verilen kesim_tarihi'ne kadar
    İLERİ TAŞIR: hazir_yolu'ndaki (GÜNCEL, az önce yeniden üretilmiş) AVB sheetinin
    kesim_tarihi'ne kadarki (dahil) satırları -- 0 puan açıklamaları DAHİL -- kalıcı
    olarak sablon_yolu'na (revize_{yil}.xlsx) yazılır.

    Bundan sonraki her export/"Hazır Dosyaları Yenile", bu tarihe kadarki veriyi şablondan
    aynen kopyalar (BOLUM 1); DB + otomatik hesaplama (BOLUM 2, Cluster Kayıp Analizi
    birikimine bağlı olduğu için kırılgan) sadece kesim_tarihi'nden SONRASI için çalışır.
    Böylece geçmişe dönük Cluster Kayıp Analizi sorunları (eksik/kirli birikim vb.)
    artık önceden "dondurulmuş" bu veriyi bozamaz.

    'Tüm Kesintiler' ve 'Özet Format' sheetleri için bu fonksiyona GEREK YOK -- onlar
    zaten her export'ta DB'den baştan sona yeniden üretiliyor (hibrit şablon/DB ayrımı
    yok), dolayısıyla bu "dondurma" sorunuyla hiç karşılaşmıyorlar.
    """
    kesim_dt = pd.to_datetime(kesim_tarihi)
    if pd.isna(kesim_dt):
        raise ValueError(f"Geçersiz kesim_tarihi: {kesim_tarihi!r}")

    gecici_yol = sablon_yolu + f'.ileri_al_gecici_{int(datetime.now().timestamp())}.xlsx'
    shutil.copy2(hazir_yolu, gecici_yol)
    try:
        wb = load_workbook(gecici_yol)
        if 'AVB' not in wb.sheetnames:
            print("avb_sablon_ileri_al: hazir dosyada AVB sheeti yok, iptal.")
            return {'basarili': False, 'hata': 'AVB sheeti bulunamadı'}
        ws = wb['AVB']
        # Tarih kolonu B (2G-3G bloğu, kolon 2); aynı satırdaki I (LTE, kolon 9) kolonu
        # zaten aynı tarihi taşıyor (avb_export_et ikisini birlikte yazıyor) - tek kolona
        # bakmak yeterli.
        silinecek_satirlar = []
        for row in ws.iter_rows(min_row=6, max_row=ws.max_row):
            tarih_hucre = row[1]
            if tarih_hucre.value is None:
                continue
            try:
                t = guvenli_tarih_parse(tarih_hucre.value)
            except Exception:
                t = None
            if t is None or pd.isna(t) or t > kesim_dt:
                silinecek_satirlar.append(tarih_hucre.row)
        for r in sorted(silinecek_satirlar, reverse=True):
            ws.delete_rows(r, 1)
        wb.save(gecici_yol)
        wb.close()
        print(f"avb_sablon_ileri_al: {kesim_tarihi} sonrası satırlar kırpıldı "
              f"({len(silinecek_satirlar)} satır silindi), şablona yazılıyor...")

        avb_sheet_kopyala(gecici_yol, sablon_yolu, 'AVB', birebir=(yil < CANLI_YIL))
        return {'basarili': True, 'kesim_tarihi': str(kesim_dt.date())}
    finally:
        try:
            os.remove(gecici_yol)
        except OSError:
            pass


def tum_kesintiler_export_et(sablon_yolu: str, cikti_yolu: str, week_filtresi: list = None, yil: int = None,
                              site_id: str = None, wb=None, kaydet: bool = True):
    """
    wb / kaydet: _revize_yukle_arka_plan gibi aynı 'hazir' dosyasını ozet_format_export_et
    / avb_export_et ile ARD ARDA işleyen çağrılarda, her fonksiyon ayrı ayrı
    load_workbook+save yapmasın diye eklendi. wb verilirse (çağıran taraf zaten
    shutil.copy2 + load_workbook yapmış olmalı) o workbook üzerinde çalışılır ve
    save/close BURADA YAPILMAZ (kaydet=False) - çağıran taraf hepsini işledikten sonra
    TEK SEFER save/close eder. wb=None (varsayılan) ise davranış eskisiyle BİREBİR
    aynıdır: kendi shutil.copy2 yapar, kendi açar, kendi kaydedip kapatır.
    """
    yil = yil if yil is not None else datetime.now().year
    df = tum_veriyi_oku()
    df = df[df['yil'] == yil]
    if site_id:
        # site_id ';' veya ',' ile ayrılmış birden fazla saha içeren bir liste/tuple/set
        # (ör. mainpy.txt /revize-indir artık çoklu saha desteği için liste gönderiyor)
        # VEYA eski tek saha string'i olabilir - geriye dönük uyumluluk korunur.
        if isinstance(site_id, (list, tuple, set)):
            site_id_set = {str(s).strip().upper() for s in site_id if str(s).strip()}
            if site_id_set:
                df = df[df['site_id'].isin(site_id_set)]
        else:
            df = df[df['site_id'] == site_id.strip().upper()]
    if week_filtresi:
        df = df[df['week'].isin(week_filtresi)]
    print(f"Veritabanından okunan satır: {len(df)}")

    haftalik_sozluk = haftalik_kesinti_sayisi_hesapla(week_filtresi, yil=yil)
    if week_filtresi:
        df['haftalik_kesinti_sayisi'] = df['site_id'].map(haftalik_sozluk).fillna(0).astype(int)
    else:
        # Not: eskiden df.apply(..., axis=1) (satır bazlı, yavaş) kullanılıyordu -
        # sonuç tamamen aynı kalacak şekilde (site_id, week) çiftinden sözlük okuma
        # vektörleştirildi (zip + list comprehension, apply'ın row-by-row Python
        # çağrı overhead'i olmadan).
        df['haftalik_kesinti_sayisi'] = [
            haftalik_sozluk.get((sid, wk), 0) for sid, wk in zip(df['site_id'], df['week'])
        ]

    kendi_wb = wb is None
    if kendi_wb:
        shutil.copy2(sablon_yolu, cikti_yolu)
        wb = load_workbook(cikti_yolu)
    ws = wb['Tüm Kesintiler']

    basliklar = [c.value for c in ws[1]]
    # Kolon eşleşmesi artık NORMALİZE edilmiş başlık metni üzerinden yapılır (büyük/küçük
    # harf, ı/İ/I/i ve baştaki/sondaki boşluk farkı gözetmeden) - önceden ws[1]'deki ham
    # metinle KOLON_ESLESME'deki metin BİREBİR aynı olmak zorundaydı. 2025 şablonunda
    # 'Cluster Dağılımı' başlığı (ör. fazladan boşluk/farklı harf) tam eşleşmediği için
    # kolon_index'te hiç bulunamıyor, 'eksik başlık' sanılıp şablonun en sağına YENİ ve
    # BOŞ bir kolon olarak ekleniyor; veri oraya yazılıyor ama kullanıcı orijinal (soldaki)
    # kolona baktığı için "Cluster Dağılımı boş geliyor" görünüyordu.
    kolon_index = {_kolon_normalize(h): i + 1 for i, h in enumerate(basliklar) if h}

    # 'Kesinti Süre \n( Saat)' (Q) ve 'KESİNTİ SÜRE SAAT' (T) başlıkları normalize edilince
    # (boşluk/parantez/newline atıldığı için) AYNI metne ("kesintisüresaat") düşüyor. Bu
    # yüzden kolon_index yukarıdaki tek satırlık sözlükte bu iki ayrı kolon için TEK bir
    # index tutabiliyordu (basliklar soldan sağa işlendiği için sağdaki, yani T, kazanıyordu)
    # - sonuçta kesinti_sure HİÇ Q'ya yazılmıyordu (Q boş kalıyordu), kesinti_sure_saat de
    # aynı T hücresini EZİYORDU. Burada ikisi, ham (normalize edilmemiş) başlık metninde
    # parantez "(" olup olmamasına göre ayrıştırılıp ayrı anahtarlarla kolon_index'e eklenir.
    _kesinti_sure_norm = _kolon_normalize(KOLON_ESLESME['kesinti_sure'])
    _kesinti_sure_adaylari = [
        (i + 1, h) for i, h in enumerate(basliklar)
        if h and _kolon_normalize(h) == _kesinti_sure_norm
    ]
    if len(_kesinti_sure_adaylari) >= 2:
        _q_col = next((idx for idx, h in _kesinti_sure_adaylari if '(' in str(h)), None)
        _t_col = next((idx for idx, h in _kesinti_sure_adaylari if '(' not in str(h)), None)
        if _q_col:
            kolon_index['__kesinti_sure_q__'] = _q_col
        if _t_col:
            kolon_index['__kesinti_sure_saat_t__'] = _t_col
        print(f"Kesinti Süre / KESİNTİ SÜRE SAAT çakışması ayrıştırıldı: Q={_q_col}, T={_t_col}")

    # Son kolon "Sıra": tarihin ait olduğu ayın sayısal karşılığı (Ocak=1 ... Aralık=12)
    sira_col_idx = next((kolon_index[_kolon_normalize(h)] for h in basliklar if h and str(h).strip().lower() in ('sıra', 'sira')), None)
    print(f"SIRA kolon index: {sira_col_idx} (basliklar: {basliklar})")
    for _yeni_baslik in ('2G-3G KESİNTİ SAATİ', 'MAİNS BAŞLANGI', 'MAİNS BİTİŞ', 'MAİNS İE NO', 'Cluster Dağılımı'):
        print(f"  '{_yeni_baslik}' kolonu şablonda bulundu mu: {_kolon_normalize(_yeni_baslik) in kolon_index}")

    # Şablon (data/revize/revize_*.xlsx) dosyasının 'Tüm Kesintiler' başlık satırı,
    # DB şemasına sonradan eklenen kolonları (ör. MAİNS BAŞLANGI/BİTİŞ, MAİNS İE NO,
    # 2G-3G KESİNTİ SAATİ) hiç içermeyebilir — bu durumda aşağıdaki ana döngü
    # "excel_basligi not in kolon_index" koşuluyla o kolonu sessizce atlıyor, veri
    # DB'de dolu olsa bile export'ta hiç görünmüyordu. Eksik başlıklar artık son
    # kolonun sağına otomatik eklenir (kalıcı olarak şablona işlenmez, sadece bu
    # çıktıya) — kullanıcı bu dosyayı indirip tekrar revize olarak yüklediğinde
    # kolonlar artık mevcut olacağından bir sonraki yüklemede de korunur.
    eksik_basliklar = [h for h in KOLON_ESLESME.values() if _kolon_normalize(h) not in kolon_index]
    if eksik_basliklar:
        from openpyxl.styles import Alignment
        from copy import copy
        # Yeni eklenen başlıklar, mevcut başlık satırının stilini (font/dolgu rengi) alır
        # ve ortalanmış olarak hizalanır — diğer başlıklarla aynı tonda görünür.
        _ornek_baslik_hucre = ws.cell(row=1, column=1)
        sonraki_kolon = (max(kolon_index.values()) if kolon_index else 0) + 1
        for h in eksik_basliklar:
            yeni_hucre = ws.cell(row=1, column=sonraki_kolon, value=h)
            if _ornek_baslik_hucre.has_style:
                yeni_hucre.font = copy(_ornek_baslik_hucre.font)
                yeni_hucre.fill = copy(_ornek_baslik_hucre.fill)
                yeni_hucre.border = copy(_ornek_baslik_hucre.border)
            yeni_hucre.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            kolon_index[_kolon_normalize(h)] = sonraki_kolon
            sonraki_kolon += 1
        print(f"Sablonda eksik basliklar bulundu, sona eklendi: {eksik_basliklar}")

    # Gerçekte KULLANILAN kolon sayısı (başlıklar + varsa sona eklenenler) - temizleme
    # döngüsü aşağıda artık ws.max_column (şablonda eskiden kalma/stray formatlı fazladan
    # kolonları da içerebilir) yerine BUNA sınırlanıyor; performans için.
    toplam_kolon_sayisi = (max(kolon_index.values()) if kolon_index else len(basliklar))

    # db_kolon -> hedef kolon index EŞLEMESİ döngü ÖNCESİ bir kez hesaplanır. Eskiden
    # bu hesap (özellikle _kolon_normalize(excel_basligi) çağrısı) ana satır döngüsünün
    # İÇİNDE, HER satır için KOLON_ESLESME'nin ~35 elemanı üzerinde TEKRAR yapılıyordu -
    # halbuki kolon_index tüm satırlar için sabit, bu normalize sonucu hiç değişmiyor.
    # 10k+ satırlık bir export'ta bu döngü-değişmez (loop invariant) hesabı döngü dışına
    # taşımak, sonucu/davranışı DEĞİŞTİRMEDEN (aynı col_idx / aynı 'kolon bulunamadı -
    # atla' kararı) satır başına ~35 gereksiz string normalize çağrısını ortadan kaldırır.
    _db_kolon_col_idx = {}
    for db_kolon, excel_basligi in KOLON_ESLESME.items():
        if db_kolon == 'kesinti_sure' and '__kesinti_sure_q__' in kolon_index:
            _db_kolon_col_idx[db_kolon] = kolon_index['__kesinti_sure_q__']
        elif db_kolon == 'kesinti_sure_saat' and '__kesinti_sure_saat_t__' in kolon_index:
            _db_kolon_col_idx[db_kolon] = kolon_index['__kesinti_sure_saat_t__']
        else:
            excel_basligi_norm = _kolon_normalize(excel_basligi)
            if excel_basligi_norm in kolon_index:
                _db_kolon_col_idx[db_kolon] = kolon_index[excel_basligi_norm]

    # Şablondaki tüm veri satırlarını temizle.
    # Not: fill/font SADECE bu fonksiyonun gerçekten boyadığı kolonlarda (site_id -> mavi dolgu,
    # data3g/data4g/etki3g/etki4g -> kırmızı yazı) resetlenir; diğer ~25 kolonda stil nesnesi
    # hiç dokunulmaz. openpyxl'de her hücreye fill/font atamak (stil interning) value=None
    # atamaktan çok daha pahalıdır — 10k+ satırlık exportta bu tek değişiklik süreyi ciddi kısaltır.
    # Kolon aralığı da gerçek kullanılan kolon sayısına (toplam_kolon_sayisi) sınırlanır -
    # ws.max_column şablonda bu aralığın dışında eskiden kalma/stray stilli hücreler
    # taşıyorsa (ör. bir zamanlar fazladan bir kolona format uygulanıp silinmişse) onları
    # her satırda gereksiz yere dolaşmaktan kaçınılır.
    _bos_fill = PatternFill(fill_type=None)
    _bos_font = Font()
    _fill_kolonlari = {kolon_index[_kolon_normalize(KOLON_ESLESME['site_id'])]} if _kolon_normalize(KOLON_ESLESME['site_id']) in kolon_index else set()
    _font_kolonlari = {
        kolon_index[_kolon_normalize(KOLON_ESLESME[k])] for k in ('data3g', 'data4g', 'etki3g', 'etki4g', 'toplam_data_lost_kayip')
        if _kolon_normalize(KOLON_ESLESME[k]) in kolon_index
    }
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=1, max_col=toplam_kolon_sayisi):
        for cell in row:
            cell.value = None
            if cell.column in _fill_kolonlari:
                cell.fill = _bos_fill
            if cell.column in _font_kolonlari:
                cell.font = _bos_font

    df_sirali = df.sort_values('tarih').reset_index(drop=True)


    MAYIS_TS = pd.Timestamp('2026-05-01')

    # _etki_kirmizi_mi: önceden ana satır döngüsünün İÇİNDE, HER satırda yeniden
    # tanımlanan iç içe (nested) bir fonksiyondu - davranışı satırdan bağımsız
    # olduğundan (sadece kendi argümanına bakar) döngü dışına taşındı; sonuç aynı.
    def _etki_kirmizi_mi(deger):
        try:
            return float(deger) >= 10
        except:
            return False

    for satir_no, (_, satir) in enumerate(df_sirali.iterrows(), start=2):
        # PERFORMANS: 'tarih' kolonu için guvenli_tarih_parse eskiden bu satırda (a)
        # mayis_sonrasi kontrolünde, (b) aşağıdaki KOLON_ESLESME döngüsünde 'tarih'
        # kolonu yazılırken, (c) en sonda Sıra/ay kolonu yazılırken olmak üzere AYNI
        # ham 'tarih' değeri için 3 KERE ayrı ayrı çağrılıyordu. guvenli_tarih_parse
        # deterministiktir (aynı girdi -> aynı çıktı) ve birkaç pd.to_datetime
        # denemesi + try/except içerdiği için ucuz değildir - burada BİR KEZ
        # hesaplanıp satır boyunca (tarih_dt) paylaşılır, sonuç/davranış değişmez.
        tarih_dt = pd.NaT
        try:
            tarih_dt = guvenli_tarih_parse(satir.get('tarih', ''))
            mayis_sonrasi = yil == 2026 and not pd.isna(tarih_dt) and tarih_dt >= MAYIS_TS
        except:
            mayis_sonrasi = False

        sid = str(satir.get('site_id', '')).strip()
        tarih_str = str(satir.get('tarih', ''))[:10]

        # 3G/4G DATA LOST TRAFİK kırmızı yazı iki yoldan biriyle belirlenir:
        # 1) Hesaplanan kural: etki3g/etki4g %10 ve üzeri (Cluster Kayıp Analizi verisi
        #    var olan, mayis_sonrasi döneme ait güncel satırlar).
        # 2) Korunan kaynak boyası: geçmiş (eski) tarihli satırlarda Cluster Kayıp Analizi
        #    hiç yüklenmediği için etki3g/etki4g boş kalıyor, %10 kuralı hesaplanamıyor —
        #    bu durumda kullanıcının yüklediği revize excelinde o hücre zaten kırmızıysa
        #    (revize_yukle_oku'nun okuduğu kirmizi_3g_kaynak/kirmizi_4g_kaynak) tarih
        #    şartı aranmadan aynen korunur.
        kirmizi_3g = bool(satir.get('kirmizi_3g_kaynak')) or (mayis_sonrasi and _etki_kirmizi_mi(satir.get('etki3g')))
        kirmizi_4g = bool(satir.get('kirmizi_4g_kaynak')) or (mayis_sonrasi and _etki_kirmizi_mi(satir.get('etki4g')))
        # Site ID mavi dolgu: 3G veya 4G DATA LOST TRAFİK kırmızıya boyandıysa (hesaplanan
        # veya kaynaktan korunan) Site ID hücresi de mavi dolgu alır. Eskiden kullanılmayan
        # (hiçbir yerde set edilmeyen) DB kolonu renk_mavi'ye bakılıyordu; o kolon hep 0
        # kaldığı için Site ID hiç mavi boyanmıyordu.
        site_mavi = kirmizi_3g or kirmizi_4g

        for db_kolon, excel_basligi in KOLON_ESLESME.items():
            # 'kesinti_sure' / 'kesinti_sure_saat' çakışması dahil, hedef kolon index'i
            # (_db_kolon_col_idx) döngü ÖNCESİNDE bir kez hesaplandı - bkz. yukarıdaki not.
            col_idx = _db_kolon_col_idx.get(db_kolon)
            if col_idx is None:
                continue
            deger = satir.get(db_kolon, None)
            try:
                if pd.isna(deger):
                    deger = ''
            except:
                pass

            if db_kolon == 'tarih' and deger not in (None, ''):
                # Aynı ham 'tarih' değeri için zaten yukarıda hesaplanan tarih_dt
                # yeniden kullanılır (bkz. satır başındaki PERFORMANS notu) - tekrar
                # guvenli_tarih_parse çağrılmaz, sonuç birebir aynı kalır.
                deger = tarih_dt.date()
            elif db_kolon in SAAT_KOLONLARI and deger not in (None, ''):
                deger = saat_objesine_cevir(deger)
                # 2G-3G KESİNTİ SAATİ: Excel'den native/boş saat hücresi (gerçek içerik
                # olmayıp sadece [HH]:MM formatlı, değeri 0 olan hücre) "00:00:00" string'i
                # olarak okunup buraya kadar geliyor ve saat_objesine_cevir bunu 0.0 (gün
                # kesri) döndürüyor — değeri hiç olmayan satırlarda yine de "00:00" yazılmış
                # gibi görünmesine sebep oluyordu. Bu kolonda gerçek değer yoksa boş kalsın.
                if db_kolon == 'kesinti_2g3g_saat' and deger in (0, 0.0):
                    deger = ''

            if db_kolon == 'kesinti_bitis' and str(deger).strip() in ('', 'nan', 'None'):
                deger = '-'

            if db_kolon == 'mains_baslangic':
                reason = str(satir.get('reason_yeni_format', '')).strip()
                if reason not in ('ENERJİ', 'ENERJİ Tİ'):
                    deger = '-'

            hucre = ws.cell(row=satir_no, column=col_idx, value=deger)

            if db_kolon == 'tarih':
                hucre.number_format = 'DD.MM.YYYY'
            elif db_kolon == 'gelir' and deger not in (None, ''):
                hucre.number_format = '₺#,##0'
            elif db_kolon in SAAT_KOLONLARI_KISA and isinstance(deger, float):
                hucre.number_format = '[HH]:MM'
            elif db_kolon in SAAT_KOLONLARI_UZUN and isinstance(deger, float):
                hucre.number_format = '[HH]:MM:SS'
            elif db_kolon == 'agirlik_2w_yuzde' and deger not in (None, ''):
                hucre.number_format = '0.00%'

            if db_kolon == 'site_id' and site_mavi:
                hucre.fill = MAVI_DOLGU
            elif db_kolon in ('data3g', 'etki3g') and kirmizi_3g:
                hucre.font = KIRMIZI_YAZI
            elif db_kolon in ('data4g', 'etki4g') and kirmizi_4g:
                hucre.font = KIRMIZI_YAZI

        # Sıra kolonu: KOLON_ESLESME döngüsünden SONRA yazılır, böylece
        # şablonda/eşlemede "SIRA" için ayrıca bir kolon eşlemesi varsa bile
        # (ör. yanlışlıkla boş değerle) üzerine yazılıp ezilmez.
        if sira_col_idx:
            try:
                # Aynı ham 'tarih' değeri için zaten yukarıda hesaplanan tarih_dt
                # yeniden kullanılır - bkz. satır başındaki PERFORMANS notu.
                ws.cell(row=satir_no, column=sira_col_idx, value=tarih_dt.month)
            except:
                pass

    if kaydet:
        wb.save(cikti_yolu)
    if kendi_wb:
        wb.close()
    print(f"Tüm Kesintiler sheeti dolduruldu: {len(df_sirali)} satır")
    print(f"Çıktı: {cikti_yolu}")


def ozet_format_hesapla(df: pd.DataFrame) -> dict:
    """
    Tüm kesintiler DataFrame'inden Özet Format hesaplamalarını yapar.
    Dönen: {satir_adi: {adet, sure, ort_gelir, etki_yuzde}}
    """
    # Ters eşleşme: özet adı -> reason kodu
    ozet_to_reason = {v: k for k, v in REASON_OZET_ESLESME.items()}

    toplam_3g = pd.to_numeric(df['data3g'], errors='coerce').sum()
    sonuc = {}

    for satir_adi in OZET_SATIRLAR:
        if satir_adi == 'Toplam':
            adet = len(df)
            sure = pd.to_numeric(df['kesinti_sure_saat'], errors='coerce').sum()
            # Toplam satırının Ort Gelir'i, tekil kesinti kayıtlarının ağırlıklı
            # ortalaması DEĞİL — diğer problem kodu satırlarının Ort Gelir
            # değerlerinin basit (eşit ağırlıklı) ortalamasıdır (revize şablonundaki
            # =AVERAGE(D2:D11) formülüyle birebir aynı mantık).
            diger_ort_gelirler = [v['ort_gelir'] for k, v in sonuc.items() if v.get('ort_gelir')]
            ort_gelir = (sum(diger_ort_gelirler) / len(diger_ort_gelirler)) if diger_ort_gelirler else 0
            etki = 1.0 if toplam_3g > 0 else 0
        else:
            reason = ozet_to_reason.get(satir_adi, '')
            alt = df[df['reason_yeni_format'] == reason]
            adet = len(alt)
            sure = pd.to_numeric(alt['kesinti_sure_saat'], errors='coerce').sum()
            gelir_sayisal = pd.to_numeric(alt['gelir'], errors='coerce')
            ort_gelir = gelir_sayisal.mean() if adet > 0 else 0
            data3g_toplam = pd.to_numeric(alt['data3g'], errors='coerce').sum()
            etki = (data3g_toplam / toplam_3g) if toplam_3g > 0 else 0

        sonuc[satir_adi] = {
            'adet': int(adet),
            'sure': round(float(sure), 2),
            'ort_gelir': round(float(ort_gelir), 2) if ort_gelir and not pd.isna(ort_gelir) else 0,
            'etki': round(float(etki), 6)
        }

    return sonuc


def ozet_format_export_et(cikti_yolu: str, week_filtresi: list = None, yil: int = None, wb=None, kaydet: bool = True):
    """
    Veritabanından okuyup Özet Format sheetini doldurur.
    Hem yıllık hem seçimli hafta tablosunu yazar.
    wb / kaydet: tum_kesintiler_export_et'teki ile aynı amaç - bkz. oradaki docstring.
    """
    yil = yil if yil is not None else datetime.now().year
    df = tum_veriyi_oku()
    df = df[df['yil'] == yil]
    kendi_wb = wb is None
    if kendi_wb:
        wb = load_workbook(cikti_yolu)
    ws = wb['Özet Format']

    # Yıllık hesaplama
    yillik = ozet_format_hesapla(df)

    # Satır haritası (A kolonundaki değere göre)
    satir_map = {}
    satir_renk = {}  # satir_adi -> fill objesi
    for row in ws.iter_rows(min_row=1, max_row=ws.max_row):
        for cell in row:
            if cell.column == 1 and cell.value:
                satir_adi = str(cell.value).strip()
                satir_map[satir_adi] = cell.row
                if cell.fill and cell.fill.fill_type == 'solid':
                    satir_renk[satir_adi] = cell.fill.copy()

    # Yıllık tabloyu yaz (mevcut A-E kolonları)
    for satir_adi, degerler in yillik.items():
        if satir_adi not in satir_map:
            continue
        satir_no = satir_map[satir_adi]

        ws.cell(row=satir_no, column=2, value=degerler['adet'])
        ws.cell(row=satir_no, column=3, value=degerler['sure'])
        ws.cell(row=satir_no, column=4,
                value=degerler['ort_gelir'] if degerler['ort_gelir'] else '-')
        hucre_etki = ws.cell(row=satir_no, column=5, value=degerler['etki'])
        hucre_etki.number_format = '0.00%'

    # Seçimli hafta tablosu (eğer week_filtresi varsa)
    if week_filtresi:
        df_hafta = df[df['week'].isin(week_filtresi)]
        haftalik = ozet_format_hesapla(df_hafta)

        # Haftalık tablo başlığını bul veya oluştur (I kolonundan itibaren)
        bos_satir = ws.max_row + 2
        ws.cell(row=bos_satir, column=1,
                value=f"Seçimli Hafta Özeti ({', '.join(week_filtresi)})")

        baslik_renk = satir_renk.get('Ana Problem Kodları') or ws.cell(row=1, column=1).fill
        baslik_satirlari = ['Ana Problem Kodları', 'Toplam Kesinti Adet',
                           'Toplam Kesinti Süre', 'Ort Gelir', 'Kesinti Etki (%)']

        for col, baslik in enumerate(baslik_satirlari, start=1):
            hucre = ws.cell(row=bos_satir + 1, column=col, value=baslik)
            if ws.cell(row=1, column=col).fill.fill_type == 'solid':
                hucre.fill = ws.cell(row=1, column=col).fill.copy()

        for i, (satir_adi, degerler) in enumerate(haftalik.items(), start=bos_satir + 2):
            renk = satir_renk.get(satir_adi)
            for col in range(1, 6):
                hucre = ws.cell(row=i, column=col)
                if renk:
                    hucre.fill = renk

            ws.cell(row=i, column=1, value=satir_adi)
            ws.cell(row=i, column=2, value=degerler['adet'])
            ws.cell(row=i, column=3, value=degerler['sure'])
            ws.cell(row=i, column=4,
                    value=degerler['ort_gelir'] if degerler['ort_gelir'] else '-')
            hucre_etki_h = ws.cell(row=i, column=5, value=degerler['etki'])
            hucre_etki_h.number_format = '0.00%'

    if kaydet:
        wb.save(cikti_yolu)
    if kendi_wb:
        wb.close()
    print(f"Özet Format sheeti dolduruldu")

# ── AVB ───────────────────────────────────────────────────────────────────────

AVB_0_FILL   = PatternFill('solid', start_color='FFFFC7CE')
AVB_014_FILL = PatternFill('solid', start_color='FFEBF1DE')
AVB_020_FILL = PatternFill('solid', start_color='FF70AD47')
AVB_0_FONT   = Font(color='FF9C0006', bold=True)
AVB_014_FONT = Font(color='FF375623')
AVB_020_FONT = Font(color='FFFFFFFF', bold=True)
AVB_KIRMIZI_FILL = PatternFill('solid', fgColor='FFFF0000')   # 0 puan
AVB_ACIK_FILL    = PatternFill('solid', fgColor='FFE2EFDA')   # kısmi puan: sadece HEDEF_1 (acik yesil)
AVB_KOYU_FILL    = PatternFill('solid', fgColor='FFA9D08E')   # tam puan: HEDEF_2 (koyu yesil)

def avb_puan_renk(hucre, puan):
    """Puana göre hücre rengi ve yazı rengini ayarlar."""
    try:
        p = float(puan)
    except:
        return
    if p == 0:
        hucre.fill = AVB_0_FILL
        hucre.font = AVB_0_FONT
    elif abs(p - AVB_PUAN_H1) < 0.001:
        hucre.fill = AVB_014_FILL
        hucre.font = AVB_014_FONT
    elif abs(p - AVB_PUAN_H2) < 0.001:
        hucre.fill = AVB_020_FILL
        hucre.font = AVB_020_FONT


from config import AVB_PUAN_H1, AVB_PUAN_H2
from config import AVB_CLUSTER_ESLESME as CLUSTER_ESLESME, AVB_CLUSTER_SIRASI as CLUSTER_SIRASI, AVB_CANLI_YIL as CANLI_YIL

# Günlük yüklenen (biriken) Cluster Kayıp Analizi dosyası - CLUSTER_ETKI_% buradan okunur.
# mainpy.txt'teki CLUSTER_KAYIP sabitiyle aynı yolu gösterir.
CLUSTER_KAYIP_YOLU = 'data/cluster_kayip/Cluster Kayıp Analizi.xlsx'


def _cluster_kayip_sheetleri_oku(kayip_yolu: str) -> dict:
    """
    Cluster Kayıp Analizi dosyasının 3G (-> '2G-3G') ve 4G (-> 'LTE') sheetlerini
    okur. Bu dosyada CLUSTER kolonu doğrudan config.AVB_CLUSTER_SIRASI
    değerlerini taşıyor - _etki_detay_uret() bu kolonu kullanarak
    cluster+tarih bazlı saha listesini doğrudan buradan alır (kesintiler
    tablosundaki cluster_dagilimi üzerinden dolaylı eşleştirmeye gerek kalmadan).
    Dönen: {'2G-3G': df3, 'LTE': df4}
    """
    sonuc = {}
    for sheet, network in (('3G', '2G-3G'), ('4G', 'LTE')):
        try:
            df = pd.read_excel(kayip_yolu, sheet_name=sheet)
            df.columns = [str(c).strip() for c in df.columns]
            df['TARIH'] = pd.to_datetime(df['TARIH'], errors='coerce').dt.date
            if 'CLUSTER' in df.columns:
                df['CLUSTER'] = df['CLUSTER'].astype(str).str.strip()
            else:
                df['CLUSTER'] = ''
            # SITEID büyük/küçük harf veya baştaki/sondaki boşluk farkıyla aynı sahayı
            # birden fazla satırda (NT/hücre bazlı kırılım) taşıyabiliyor - normalize
            # edilmeden _etki_detay_uret() içindeki drop_duplicates(subset='SITEID')
            # bu farklı yazımları AYRI saha sanıp ikisini de toplama katıyordu (ör.
            # 'HW: %121' gibi %100'ü aşan toplamların asıl kaynağı buydu).
            if 'SITEID' in df.columns:
                df['SITEID'] = df['SITEID'].astype(str).str.strip().str.upper()
            sonuc[network] = df
        except Exception as e:
            print(f"_cluster_kayip_sheetleri_oku: {sheet} okunamadı: {e}")
            sonuc[network] = pd.DataFrame()
    return sonuc


def yansimayan_sahalar_tarat_ve_kaydet(kesinti_df: pd.DataFrame, kayip_sheetleri: dict,
                                        esik_yuzde: float = 1.5) -> int:
    """
    _etki_detay_uret() sadece 0 puan alan cluster+gün için çalışır, bu yüzden
    "Sw kaynaklı tarafımıza iş emri yansımamıştır" sahaları SADECE 0 puanlı
    cluster+günlerden yakalanıyordu. Bu fonksiyon, puanı ne olursa olsun
    Cluster Kayıp Analizi dosyasındaki TÜM cluster+tarih+site_id kayıtlarını
    tarar; >= esik_yuzde etkisi olup "tüm kesintiler" tablosunda (site_id+tarih
    eşleşmesiyle) hiç kaydı olmayan sahaları yansimayan_sahalar tablosunda
    üst üste (upsert) biriktirir.
    """
    TEKNOLOJI_ETIKET = {'2G-3G': '3G', 'LTE': '4G'}

    kayit_var = set()
    if kesinti_df is not None and not kesinti_df.empty:
        kdf = kesinti_df.copy()
        kdf['_tarih_str'] = kdf['tarih'].astype(str).str[:10]
        kdf['_sid'] = kdf['site_id'].astype(str).str.strip().str.upper()
        kayit_var = set(zip(kdf['_sid'], kdf['_tarih_str']))

    # Önceden "yansımayan" biriken ama artık tüm kesintiler tablosunda kaydı/iş
    # emri oluşmuş (sonradan eklenmiş) sahaları birikimden siler - böylece eksik
    # girilen tarihler sonradan tamamlandığında yansimayan_sahalar otomatik düzelir.
    try:
        yansimayan_sahalar_temizle_eslesenler(kayit_var)
    except Exception as e:
        print(f"yansimayan_sahalar_temizle_eslesenler hatasi: {e}")

    kayitlar = []
    for network, df_kayip in (kayip_sheetleri or {}).items():
        if df_kayip is None or df_kayip.empty:
            continue
        teknoloji = TEKNOLOJI_ETIKET.get(network, network)
        gdf = df_kayip.dropna(subset=['TARIH'])
        if gdf.empty or 'CLUSTER_ETKI_%' not in gdf.columns:
            continue
        # Aynı saha birden fazla satırda (NT/hücre kırılımı) görünebiliyor -
        # cluster+tarih+site başına sadece en yüksek CLUSTER_ETKI_% alınır.
        gdf = gdf.sort_values('CLUSTER_ETKI_%', ascending=False).drop_duplicates(
            subset=['CLUSTER', 'TARIH', 'SITEID'], keep='first'
        )
        for _, satir in gdf.iterrows():
            sid = str(satir.get('SITEID', '')).strip()
            cluster_adi = str(satir.get('CLUSTER', '')).strip()
            if not sid or not cluster_adi:
                continue
            tarih_date = satir.get('TARIH')
            if pd.isna(tarih_date):
                continue
            tarih_str = str(tarih_date)[:10]
            etki = satir.get('CLUSTER_ETKI_%')
            try:
                etki_val = float(etki) if etki not in (None, '', 'nan') else 0.0
            except (TypeError, ValueError):
                etki_val = 0.0
            if pd.isna(etki_val) or etki_val < esik_yuzde:
                continue
            if (sid.upper(), tarih_str) in kayit_var:
                continue
            kayitlar.append({
                'tarih': tarih_str,
                'cluster': cluster_adi,
                'network': teknoloji,
                'site_id': sid,
                'etki_yuzde': round(etki_val, 1),
            })

    if kayitlar:
        try:
            yansimayan_sahalar_kaydet(kayitlar)
        except Exception as e:
            print(f"yansimayan_sahalar_tarat_ve_kaydet kayit hatasi: {e}")
    return len(kayitlar)


def _etki_detay_uret(tarih: str, cluster_sheet: str, networks: list,
                      kesinti_df: pd.DataFrame, kayip_sheetleri: dict,
                      max_saha_listele: int = 6, esik_yuzde: float = 1.5) -> str:
    """
    0 puan alan cluster+tarih için (puan kaybı detayı MANUEL girilmemişse) otomatik
    açıklama üretir. `networks`, o gün 0 puan alıp otomatik açıklamaya ihtiyaç duyan
    teknolojilerin listesidir: ['2G-3G'], ['LTE'] veya ['2G-3G', 'LTE'].

    Günlük yüklenen (biriken) Cluster Kayıp Analizi dosyasının 3G/4G sheetindeki
    CLUSTER kolonundan (config.AVB_CLUSTER_SIRASI) o gün o cluster'daki
    sahalar ve CLUSTER_ETKI_% değerleri doğrudan alınır; her sahanın REASON YENİ
    FORMAT kodu (site+tarih eşleşmesiyle) kesintiler tablosundan bulunup etki%
    kod + teknoloji bazında toplanır. ENERJİ Tİ, ENERJİ ile BİRLEŞTİRİLİR (ayrı
    gösterilmez). Veri olan HER teknoloji ayrı belirtilir:
      'ENERJİ kaynaklı 3G %36 (AAAAA;RRRRR); 4G %54 (AAAAA;TTTTT;EEEEE) | HW kaynaklı 3G %4,0 (YM7IS)'

    Ayrıca: Cluster Kayıp Analizi dosyasında o cluster+tarihte >= %esik_yuzde (varsayılan
    1,5) etkisi olup "tüm kesintiler" tablosunda (reason_sozluk) HİÇ kaydı/iş emri
    bulunmayan sahalar da ayrı bir grup olarak eklenir:
      'Sw kaynaklı 3G %11,4 tarafımıza iş emri yansımamıştır (A6RLO;QOX3G;1EAQ5;2XDN0)'

    Bir kod+teknoloji kombinasyonunu etkileyen saha sayısı <= max_saha_listele
    (varsayılan 6) ise sahalar parantez içinde (; ile ayrılmış) yazılır, fazlaysa
    sadece kod/teknoloji ve toplam %.
    """
    # Cluster sheet adi (AVB sheetindeki ad) ->
    # Cluster Kayıp Analizi dosyasındaki CLUSTER kolonu değeri. Düz .upper() ile ters
    # çevirmek Türkçe 'i' harfini yanlış çevirdiği (İL-D <-> IL-D uyuşmazlığı)
    # için açık bir eşleme kullanılır.
    CLUSTER_SHEET_TO_KAYIP = dict(CLUSTER_ESLESME)  # Proje 2'de AVB ve kayıp dosyası aynı adları kullanır
    cluster_adi = CLUSTER_SHEET_TO_KAYIP.get(cluster_sheet, cluster_sheet)
    # network kodu ('2G-3G'/'LTE') -> AVB'de görünen teknoloji etiketi ('3G'/'4G')
    TEKNOLOJI_ETIKET = {'2G-3G': '3G', 'LTE': '4G'}

    tarih_str = str(tarih)[:10]
    tarih_dt = pd.to_datetime(tarih_str, errors='coerce')
    tarih_date = tarih_dt.date() if pd.notna(tarih_dt) else None
    if tarih_date is None or not networks:
        return ''

    reason_sozluk = {}
    if kesinti_df is not None and not kesinti_df.empty:
        kdf = kesinti_df[kesinti_df['tarih'].astype(str).str[:10] == tarih_str]
        # site_id karşılaştırması SITEID ile aynı normalize (strip+upper) ile yapılır -
        # aksi halde kayıp dosyasındaki büyük harfli SITEID, DB'deki farklı yazımla
        # eşleşmeyip 'Sw kaynaklı' (iş emri yansımamış) grubuna yanlışlıkla düşebilirdi.
        reason_sozluk = dict(zip(kdf['site_id'].astype(str).str.strip().str.upper(), kdf['reason_yeni_format']))

    # kod -> {'3G': {'toplam':%, 'sahalar':[...]}, '4G': {...}}
    kod_veri = {}
    # "tüm kesintiler"de hiç kaydı olmayan (iş emri yansımamış) sahalar
    yansimayan_veri = {}
    yansimayan_sahalar_tum = []

    for network in networks:
        df_kayip = kayip_sheetleri.get(network)
        if df_kayip is None or df_kayip.empty:
            continue
        gun_df = df_kayip[(df_kayip['CLUSTER'] == cluster_adi) & (df_kayip['TARIH'] == tarih_date)]
        if gun_df.empty:
            continue
        # Aynı saha, kayıp analiz dosyasında birden fazla satırda (ör. NT/hücre bazlı
        # kırılım) görünüyorsa, site başına SADECE EN YÜKSEK CLUSTER_ETKI_% değeri
        # alınır - aksi halde toplam bir kod için %100'ü aşabiliyordu (ör. 'HW: %121').
        gun_df = gun_df.sort_values('CLUSTER_ETKI_%', ascending=False).drop_duplicates(
            subset='SITEID', keep='first'
        )
        teknoloji = TEKNOLOJI_ETIKET.get(network, network)

        for _, satir in gun_df.iterrows():
            sid = str(satir.get('SITEID', '')).strip()
            if not sid:
                continue
            etki = satir.get('CLUSTER_ETKI_%')
            try:
                etki_val = float(etki) if etki not in (None, '', 'nan') else 0.0
            except (TypeError, ValueError):
                etki_val = 0.0
            # float(etki) gerçek bir pandas/numpy NaN (boş Excel hücresi) için de
            # BAŞARIYLA 'nan' döner - üstteki 'nan' kontrolü sadece STRING 'nan'
            # değerini yakalıyordu. nan <= 0 karşılaştırması HER ZAMAN False
            # döndüğü için aşağıdaki continue hiç tetiklenmiyor, nan toplamlara
            # karışıp "... 4G %nan (...)" gibi görünüyordu.
            if pd.isna(etki_val) or etki_val <= 0:
                continue
            # Cluster Kayıp Analizi dosyasındaki CLUSTER_ETKI_% kolonu baştan sona
            # zaten YÜZDE birimi (ör. 15.3 = %15,3), fraksiyon (0-1) DEĞİL -
            # kontrol2.py ham dökümünde *100 yapılmadan toplam zaten ~%100 çıkmıştı.
            # Önceki "abs(etki_val) <= 1 ise fraksiyondur" tahmini, %1'in altındaki
            # GERÇEK küçük yüzdeleri (ör. %0,8) yanlışlıkla 100 ile çarpıp %80 gibi
            # absürt değerlere şişiriyordu - %121,4/%207,4 bugının asıl sebebi buydu.
            etki_yuzde = etki_val

            reason = str(reason_sozluk.get(sid, '') or '').strip()
            if reason == 'ENERJİ Tİ':
                reason = 'ENERJİ'  # ENERJİ Tİ ayrı gösterilmez, ENERJİ ile birleştirilir

            if reason:
                kod_veri.setdefault(reason, {}).setdefault(teknoloji, {'toplam': 0.0, 'sahalar': []})
                kod_veri[reason][teknoloji]['toplam'] += etki_yuzde
                kod_veri[reason][teknoloji]['sahalar'].append(sid)
            elif etki_yuzde >= esik_yuzde:
                # Kayıp analizinde var, "tüm kesintiler" tablosunda hiç kaydı yok.
                yansimayan_veri.setdefault(teknoloji, {'toplam': 0.0, 'sahalar': []})
                yansimayan_veri[teknoloji]['toplam'] += etki_yuzde
                yansimayan_veri[teknoloji]['sahalar'].append(sid)
                if sid not in yansimayan_sahalar_tum:
                    yansimayan_sahalar_tum.append(sid)

    if not kod_veri and not yansimayan_veri:
        return ''

    # TEŞHİS LOGU: %121,4 gibi anormal (>%100) toplamların hangi sahalardan geldiğini
    # görmek için - her kod+teknoloji grubundaki TEK TEK saha/etki% dökümü basılır.
    # Aynı SITEID bu listede 2 kez görünüyorsa, drop_duplicates sonrası bile kayıp
    # analizi dosyasında o saha için hâlâ ayrışmamış (ör. gizli karakter/farklı yazım)
    # bir ikinci satır var demektir.
    for _reason, _tek_sozluk in kod_veri.items():
        for _tek, _veri in _tek_sozluk.items():
            print(f"[etki_detay DEBUG] {tarih_str} {cluster_adi} {_tek} {_reason}: "
                  f"toplam=%{round(_veri['toplam'], 1)} sahalar={_veri['sahalar']}")

    def parca_metni(teknoloji, veri):
        yuzde_str = str(round(veri['toplam'], 1)).replace('.', ',')
        sahalar = veri['sahalar']
        if len(sahalar) <= max_saha_listele:
            return f"{teknoloji} %{yuzde_str} ({';'.join(sahalar)})"
        return f"{teknoloji} %{yuzde_str}"

    # "Sw kaynaklı ... tarafımıza iş emri yansımamıştır" grubu HARİÇ, diğer reason
    # kodlarında (ENERJİ/HW/SW/TRANSMİSYON vb.) bir teknolojinin toplam kayıp % si bu
    # eşiğin altındaysa detaya hiç yazılmaz (ör. "ENERJİ kaynaklı 3G %4,0" veya
    # "TRANSMİSYON kaynaklı 3G %0,2" gibi düşük/önemsiz toplamların detayına gerek yok).
    ESIK_DUSUK_YUZDE = 10

    gruplar = []  # (genel_toplam, metin) - toplama göre azalan sıralama için
    # Yazılan (eşiği geçen) TÜM parçaların teknoloji bazlı genel toplamı - sondaki
    # "Toplam 3G %X; 4G %Y" satırı için.
    toplam_tek = {'3G': 0.0, '4G': 0.0}

    for reason, veri_sozluk in kod_veri.items():
        teknoloji_parcalari = []
        for tek in ('3G', '4G'):
            if tek not in veri_sozluk or veri_sozluk[tek]['toplam'] < ESIK_DUSUK_YUZDE:
                continue
            teknoloji_parcalari.append(parca_metni(tek, veri_sozluk[tek]))
            toplam_tek[tek] += veri_sozluk[tek]['toplam']
        if not teknoloji_parcalari:
            continue  # bu reason'da hiçbir teknoloji %10 eşiğini geçemedi, hiç yazılmaz
        metin = f"{reason} kaynaklı " + "; ".join(teknoloji_parcalari)
        gruplar.append((sum(veri_sozluk[tek]['toplam'] for tek in ('3G', '4G')
                            if tek in veri_sozluk and veri_sozluk[tek]['toplam'] >= ESIK_DUSUK_YUZDE), metin))

    if yansimayan_veri:
        teknoloji_parcalari = [
            (lambda v: f"{tek} %{str(round(v['toplam'], 1)).replace('.', ',')}")(yansimayan_veri[tek])
            for tek in ('3G', '4G') if tek in yansimayan_veri
        ]
        for tek in ('3G', '4G'):
            if tek in yansimayan_veri:
                toplam_tek[tek] += yansimayan_veri[tek]['toplam']
        metin = "Sw kaynaklı " + "; ".join(teknoloji_parcalari) + " tarafımıza iş emri yansımamıştır"
        if len(yansimayan_sahalar_tum) <= max_saha_listele:
            metin += f" ({';'.join(yansimayan_sahalar_tum)})"
        gruplar.append((sum(v['toplam'] for v in yansimayan_veri.values()), metin))

    if not gruplar:
        return ''

    gruplar.sort(key=lambda g: -g[0])
    sonuc_parcalari = [metin for _, metin in gruplar]

    # Sondaki "Toplam 3G %X; 4G %Y" satırı: o gün o cluster için yazılan (eşiği geçen)
    # tüm parçaların teknoloji bazlı toplam kayıp %'si.
    toplam_parcalari = [
        f"{tek} %{str(round(toplam_tek[tek], 1)).replace('.', ',')}"
        for tek in ('3G', '4G') if toplam_tek[tek] > 0
    ]
    if toplam_parcalari:
        sonuc_parcalari.append("Toplam " + "; ".join(toplam_parcalari))

    return ' | '.join(sonuc_parcalari)


def _avb_satir_boya(ws, satir_no: int, puan_2g, puan_lte):
    """B:G (kol 2-7) ve I:N (kol 9-14) kolonlarini puana gore boyar."""
    def fill_sec(puan):
        try:
            p = float(puan)
        except:
            return None
        if p == 0:
            return AVB_KIRMIZI_FILL
        elif abs(p - AVB_PUAN_H1) < 0.001:
            return AVB_ACIK_FILL
        elif abs(p - AVB_PUAN_H2) < 0.001:
            return AVB_KOYU_FILL
        return None

    fill_2g = fill_sec(puan_2g)
    fill_lte = fill_sec(puan_lte)

    if fill_2g:
        for col in range(2, 8):  # B:G
            ws.cell(row=satir_no, column=col).fill = fill_2g

    if fill_lte:
        for col in range(9, 15):  # I:N
            ws.cell(row=satir_no, column=col).fill = fill_lte

def _avb_iconset_ekle(ws, baslangic_satir: int, bitis_satir: int):
    from openpyxl.formatting.rule import Rule, IconSet, FormatObject

    def iconset_kural():
        cfvo1 = FormatObject(type='percent', val=0)
        cfvo2 = FormatObject(type='percent', val=25)
        cfvo3 = FormatObject(type='percent', val=50)
        cfvo4 = FormatObject(type='percent', val=75)
        icons = IconSet(iconSet='4Arrows', cfvo=[cfvo1, cfvo2, cfvo3, cfvo4])
        return Rule(type='iconSet', iconSet=icons)

    ws.conditional_formatting.add(
        f'A{baslangic_satir}:A{bitis_satir}', iconset_kural()
    )
    ws.conditional_formatting.add(
        f'O{baslangic_satir}:O{bitis_satir}', iconset_kural()
    )

def avb_export_et(cikti_yolu: str, avb_kaynak_yolu: str = None, wb=None, kaydet: bool = True):
    """
    AVB sheeti hibrit strateji:
    - 1 Ocak - 14 Haziran: revize sablonundan bire bir kopyalanir
    - 15 Haziran ve sonrasi: DB'den okunur, B:G ve I:N kolonlarina
      statik boyama uygulanir (kosullu bicimlendirme yok)
    wb / kaydet: tum_kesintiler_export_et'teki ile aynı amaç (_revize_yukle_arka_plan'da
    aynı 'hazir' dosyasının tum_kesintiler/ozet_format ile BİRLİKTE tek seferde
    açılıp kaydedilmesi için) - bkz. oradaki docstring.
    """
    from veritabani import baglanti_olustur
    from copy import copy
    import pandas as pd

    SABLON_YOLU = 'data/revize/revize_2026.xlsx'
    KESIM_TARIH = '2026-06-15'

    wb_sablon = load_workbook(SABLON_YOLU, data_only=True)
    ws_sablon = wb_sablon['AVB']

    kendi_wb = wb is None
    if kendi_wb:
        wb = load_workbook(cikti_yolu)
    ws = wb['AVB']

    # 6. satirdan itibaren temizle
    bos_fill = PatternFill(fill_type=None)
    bos_font = Font()
    for row in ws.iter_rows(min_row=6, max_row=ws.max_row):
        for cell in row:
            cell.value = None
            cell.fill = bos_fill
            cell.font = bos_font

    # ── BOLUM 1: Sablondan bire bir kopyala (1 Ocak - 14 Haziran) ──────────
    sablon_son_satir = 5
    kopyalanan = 0
    son_kopyalanan_tarih = None

    for row in ws_sablon.iter_rows(min_row=6, max_row=ws_sablon.max_row):
        tarih_val = row[1].value
        if tarih_val is None:
            continue
        # NOT: Önceden burada "tarih KESIM_TARIH'i (15 Haziran) geçiyorsa satırı atla"
        # şeklinde sabit bir üst sınır vardı - bu, şablonun (revize_2026.xlsx) KESIM_TARIH
        # sonrasına doğru İLERİ TAŞINMASINI (bkz. avb_sablon_ileri_al) engellediği için
        # kaldırıldı. Şablonda hangi tarihe kadar satır varsa (son_kopyalanan_tarih)
        # BOLUM 2 zaten ondan sonrasını hesaplıyor; sınır artık KESIM_TARIH sabiti değil,
        # şablonun fiili son tarihi.
        hedef_satir = sablon_son_satir + 1
        sablon_son_satir += 1
        for cell in row:
            yeni = ws.cell(row=hedef_satir, column=cell.column, value=cell.value)
            if cell.has_style:
                yeni.font = copy(cell.font)
                yeni.fill = copy(cell.fill)
                yeni.border = copy(cell.border)
                yeni.alignment = copy(cell.alignment)
                yeni.number_format = cell.number_format
        kopyalanan += 1
        # Puana göre boyama: şablondaki statik stili aynen kopyalamak yerine, A/O
        # kolonundaki (Günlük Kazanılan Puan) değere göre HER SEFERİNDE yeniden
        # hesaplanır (0->kırmızı, sadece HEDEF_1 puanı->açık yeşil, HEDEF_2 puanı->koyu yeşil). Böylece
        # BOLUM 1 (1 Ocak - ...) da BOLUM 2 ile aynı kurala göre boyanır; kaynak
        # dosyada bu boyama hiç olmasa veya farklı olsa bile sonuç tutarlı olur.
        puan_2g_b1 = row[0].value if len(row) > 0 else None
        puan_lte_b1 = row[14].value if len(row) > 14 else None
        _avb_satir_boya(ws, hedef_satir, puan_2g_b1, puan_lte_b1)
        try:
            t = guvenli_tarih_parse(tarih_val)
            if not pd.isna(t) and (son_kopyalanan_tarih is None or t > son_kopyalanan_tarih):
                son_kopyalanan_tarih = t
        except:
            pass

    wb_sablon.close()
    print(f"Sablondan kopyalanan: {kopyalanan} satir, son tarih: {son_kopyalanan_tarih}")

    # ── BOLUM 2: DB'den, şablonda ZATEN kopyalanmış son tarihten SONRASINI ekle ──
    # Eskiden sabit KESIM_TARIH (2026-06-15) kullanılıyordu; bu, şablonda (BOLUM 1'de)
    # zaten var olan 15 Haziran - güncel tarih aralığının avb_ham'dan TEKRAR okunup
    # altına "devam" olarak eklenmesine (gördüğün çift/hayalet satırların sebebi) yol
    # açıyordu. Artık eşik, şablonda fiilen kopyalanan en son tarih.
    esik_tarih = son_kopyalanan_tarih.strftime('%Y-%m-%d') if son_kopyalanan_tarih is not None else KESIM_TARIH
    satir_no = sablon_son_satir + 1
    try:
        conn = baglanti_olustur()
        # NOT: avb_ham tablosunda 'averaj' ve 'etki_detay' kolonları YOK (bkz.
        # veritabani.py tablo_olustur) - eskiden bunlar SELECT'e dahildi ve her
        # çağrıda "column averaj does not exist" hatasıyla BOLUM 2 sessizce (geniş
        # try/except ile) çöküyordu; AVB sheeti bu yüzden hiçbir zaman şablon sonrası
        # tarihe uzatılamıyordu. averaj burada DB'den değil Python'da hesaplanır:
        # averaj = traffic_avb - hedef_1 (kullanıcı onaylı formül, 2G-3G ve LTE için aynı).
        df = pd.read_sql(f"""
            SELECT tarih, cluster, network, traffic_avb,
                   hedef_1, hedef_2, gunluk_kazanilan_puan
            FROM avb_ham
            WHERE tarih > '{esik_tarih}'
            ORDER BY tarih, cluster, network
        """, conn)
        conn.close()
        print(f"DB'den okunan ({esik_tarih} sonrası): {len(df)} satir")

        if len(df) == 0:
            print(f"DB'de {esik_tarih} sonrasi veri yok.")
            if kopyalanan > 0:
                _avb_iconset_ekle(ws, 6, sablon_son_satir)
            if kaydet:
                wb.save(cikti_yolu)
            if kendi_wb:
                wb.close()
            return

        df['averaj'] = pd.to_numeric(df['traffic_avb'], errors='coerce') - pd.to_numeric(df['hedef_1'], errors='coerce')

        df['cluster_sheet'] = df['cluster'].map(CLUSTER_ESLESME)
        df = df.dropna(subset=['cluster_sheet'])

        tarihler = sorted(df['tarih'].unique())
        if not tarihler:
            # Şablon sonrası tarihlerde yalnız başka bölgelerin satırları var -> eklenecek gün yok
            print("Eklenecek gun yok (bolge clusterlarina ait yeni AVB satiri bulunmadi).")
            if kopyalanan > 0:
                _avb_iconset_ekle(ws, 6, sablon_son_satir)
            if kaydet:
                wb.save(cikti_yolu)
            if kendi_wb:
                wb.close()
            return
        print(f"Eklenecek gun sayisi: {len(tarihler)} ({tarihler[0]} -> {tarihler[-1]})")

        # 0 puan + boş puan kaybı detayı olan hücreler için otomatik açıklama üretmeye
        # yarayan veriler: kesintiler tablosu (reason_yeni_format) ve günlük yüklenen
        # (biriken) Cluster Kayıp Analizi dosyası (CLUSTER + CLUSTER_ETKI_%).
        try:
            etki_kesinti_df = tum_veriyi_oku()
        except Exception as e:
            print(f"_etki_detay_uret için kesinti verisi okunamadı: {e}")
            etki_kesinti_df = pd.DataFrame()
        try:
            etki_kayip_sheetleri = _cluster_kayip_sheetleri_oku(CLUSTER_KAYIP_YOLU)
        except Exception as e:
            print(f"_etki_detay_uret için Cluster Kayıp Analizi okunamadı: {e}")
            etki_kayip_sheetleri = {}

        try:
            yansimayan_sahalar_tarat_ve_kaydet(etki_kesinti_df, etki_kayip_sheetleri)
        except Exception as e:
            print(f"yansimayan_sahalar_tarat_ve_kaydet hatasi: {e}")

        satir_no = sablon_son_satir + 1

        for tarih in tarihler:
            gun_df = df[df['tarih'] == tarih]

            for cluster_sheet in CLUSTER_SIRASI:
                r_2g = gun_df[
                    (gun_df['cluster_sheet'] == cluster_sheet) &
                    (gun_df['network'] == '2G-3G')
                ]
                r_lte = gun_df[
                    (gun_df['cluster_sheet'] == cluster_sheet) &
                    (gun_df['network'] == 'LTE')
                ]

                try:
                    tarih_dt = pd.to_datetime(tarih).to_pydatetime()
                except:
                    tarih_dt = tarih

                puan_2g = None
                puan_lte = None

                # LTE puanı, H kolonundaki açıklamanın 3G+4G birleşik mi yoksa tek
                # teknoloji mi üretileceğine karar vermek için 2G-3G bloğundan ÖNCE
                # okunuyor (yazımı hâlâ kol 9-15 bloğunda, aşağıda).
                if not r_lte.empty:
                    row_lte_erken = r_lte.iloc[0]
                    puan_lte = row_lte_erken['gunluk_kazanilan_puan']

                # 2G-3G (kol 1-8)
                if not r_2g.empty:
                    row_2g = r_2g.iloc[0]
                    puan_2g = row_2g['gunluk_kazanilan_puan']
                    ws.cell(row=satir_no, column=1, value=float(puan_2g) if puan_2g is not None else 0)
                    tarih_hucre_2g = ws.cell(row=satir_no, column=2, value=tarih_dt)
                    tarih_hucre_2g.number_format = 'DD.MM.YYYY'
                    ws.cell(row=satir_no, column=3, value=cluster_sheet)
                    ws.cell(row=satir_no, column=4, value=row_2g['traffic_avb'])
                    ws.cell(row=satir_no, column=5, value=row_2g['hedef_1'])
                    ws.cell(row=satir_no, column=6, value=row_2g['hedef_2'])
                    ws.cell(row=satir_no, column=7, value=row_2g['averaj'])
                    # Puan kaybı detayı HER ZAMAN koddan (kod dağılımı + CLUSTER_ETKI_%
                    # toplamından) otomatik üretilir — avb_ham.etki_detay kolonundaki eski
                    # (legacy, hiçbir UI tarafından artık yazılmayan) değer ARTIK
                    # KULLANILMIYOR. O kolondaki veri, bu otomatik üretim mantığı eklenmeden
                    # önceki bir sürümden kalma "sticky" (hiç güncellenmeyen) değerlerdi ve
                    # her export'ta eskiyi döndürüp düzeltmeleri hiç yansıtmıyordu (ör.
                    # ör. %121,4 asla değişmiyordu). Hem 2G-3G hem LTE aynı
                    # anda 0 puansa, H hücresinde ikisi BİRLEŞİK (teknoloji etiketli) üretilir.
                    etki_metin = None
                    if puan_2g is not None and float(puan_2g) == 0:
                        networks_auto = ['2G-3G']
                        if puan_lte is not None and float(puan_lte) == 0:
                            networks_auto.append('LTE')
                        try:
                            etki_metin = _etki_detay_uret(
                                tarih, cluster_sheet, networks_auto, etki_kesinti_df, etki_kayip_sheetleri
                            ) or None
                        except Exception as e:
                            print(f"_etki_detay_uret hatası ({tarih}, {cluster_sheet}): {e}")
                    etki_hucre = ws.cell(row=satir_no, column=8, value=etki_metin)
                    etki_hucre.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
                else:
                    tarih_hucre_2g = ws.cell(row=satir_no, column=2, value=tarih_dt)
                    tarih_hucre_2g.number_format = 'DD.MM.YYYY'
                    ws.cell(row=satir_no, column=3, value=cluster_sheet)

                # LTE (kol 9-15)
                if not r_lte.empty:
                    row_lte = r_lte.iloc[0]
                    puan_lte = row_lte['gunluk_kazanilan_puan']
                    tarih_hucre_lte = ws.cell(row=satir_no, column=9, value=tarih_dt)
                    tarih_hucre_lte.number_format = 'DD.MM.YYYY'
                    ws.cell(row=satir_no, column=10, value=cluster_sheet)
                    ws.cell(row=satir_no, column=11, value=row_lte['traffic_avb'])
                    ws.cell(row=satir_no, column=12, value=row_lte['hedef_1'])
                    ws.cell(row=satir_no, column=13, value=row_lte['hedef_2'])
                    ws.cell(row=satir_no, column=14, value=row_lte['averaj'])
                    ws.cell(row=satir_no, column=15,
                            value=float(puan_lte) if puan_lte is not None else 0)

                # Statik boyama uygula
                _avb_satir_boya(ws, satir_no, puan_2g, puan_lte)

                satir_no += 1

        print(f"DB'den eklenen: {satir_no - sablon_son_satir - 1} satir")

    except Exception as e:
        import traceback
        print(f"DB okuma hatasi: {e}")
        traceback.print_exc()
    # A ve O kolonuna ok işareti (iconSet) TÜM dolu satır aralığına uygulanır
    # (BOLUM 1 + BOLUM 2 birlikte) — eskiden sadece BOLUM 2 (DB'den eklenen) aralığına
    # uygulanıyordu, BOLUM 1'de (sablondan kopyalanan kısım) hiç ok işareti olmuyordu.
    if satir_no > 6:
        _avb_iconset_ekle(ws, 6, satir_no - 1)

    if kaydet:
        wb.save(cikti_yolu)
    if kendi_wb:
        wb.close()
    print(f"AVB sheeti tamamlandi: {cikti_yolu}")

if __name__ == '__main__':
    tum_kesintiler_export_et('data/revize/revize_2026.xlsx', 'data/revize/revize_cikti_TEST.xlsx')
    ozet_format_export_et('data/revize/revize_cikti_TEST.xlsx')
    avb_export_et('data/revize/revize_cikti_TEST.xlsx')