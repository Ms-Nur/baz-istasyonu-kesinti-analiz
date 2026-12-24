"""Proje 2 - Yapay veri üreteci v5 (350 saha, yıllık ~2000-2600 revize satırı; v4 akü sağlık/yaşlanma modeli) (2024-2026, data lost MB + cluster etki %, gerçek kayıp/AVB/KPI formatları).
Gerçek dosya formatlarını (data.xlsx: Data+Sayfa1, revize.xlsx: 7 sheet) birebir taklit eder.
Türetilmiş kolonlar Proje 1 (excel_motor.sayfa1_oku / export_motor) mantığıyla hesaplanır.
Tüm saha/il/ilçe/kurum isimleri anonim ve rastgeledir. seed=2026 -> tekrarlanabilir."""
import random, string, datetime as dt, os, math, sys
from collections import defaultdict, Counter
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

random.seed(2026)
OUT = os.environ.get('CIKTI', 'cikti')
D, T, TD = dt.date, dt.datetime, dt.timedelta

# ------------------------------------------------------------------ coğrafya
ILLER = {
    'İL-A': ['A-Merkez', 'A-Kuzey', 'A-Güney', 'A-Sahil', 'A-Ova'],
    'İL-B': ['B-Merkez', 'B-Liman', 'B-Yayla'],
    'İL-C': ['C-Merkez', 'C-Vadi', 'C-Dağ'],
    'İL-D': ['D-Merkez', 'D-Göl'],
}
BOLGE = 'BOLGE-1'
A_CLUSTER = {'A-Merkez': 'A_1', 'A-Kuzey': 'A_1', 'A-Güney': 'A_2', 'A-Sahil': 'A_2', 'A-Ova': 'A_2'}


def cluster_of(il, ilce):
    c = f'{il} Merkez'
    return c, (A_CLUSTER.get(ilce, 'A_2') if il == 'İL-A' else c)


def avb_cluster(il, ilce):
    return A_CLUSTER.get(ilce, 'A_2') if il == 'İL-A' else il


AVB_CLUSTERLAR = ['A_1', 'A_2', 'İL-B', 'İL-C', 'İL-D']


def site_id_uret(mevcut):
    while True:
        s = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
        if any(c.isdigit() for c in s) and sum(c.isalpha() for c in s) >= 2 and s not in mevcut:
            return s


# v5: 350 saha (İL-A 140, İL-B 82, İL-C 75, İL-D 53)
SAHA_SAYISI = {'İL-A': 140, 'İL-B': 82, 'İL-C': 75, 'İL-D': 53}
SAHALAR, _ids = [], set()
for il, ilceler in ILLER.items():
    for _ in range(SAHA_SAYISI[il]):
        sid = site_id_uret(_ids); _ids.add(sid)
        ilce = random.choice(ilceler)
        cl, cld = cluster_of(il, ilce)
        gelir = random.choice([random.randint(250_000, 1_000_000), random.randint(1_000_000, 5_000_000),
                               random.randint(1_000_000, 5_000_000), random.randint(5_000_000, 20_000_000)])
        aku_tip = random.choices(['Lityum', 'Vla', None], weights=[45, 40, 15])[0]
        aku_adet = (random.randint(1, 3) if aku_tip == 'Lityum' else random.choice([12, 24])) if aku_tip else 0
        SAHALAR.append(dict(
            sid=sid, il=il, ilce=ilce, cluster=cl, cluster_d=cld, avb=avb_cluster(il, ilce),
            site_no=random.randint(10000, 99999), gelir=gelir,
            spof=random.choices([0, 1, 2, 3, 5], weights=[55, 20, 12, 8, 5])[0],
            sabit_jen=random.choices(['VAR', '-'], weights=[12, 88])[0],
            aku_tip=aku_tip, aku_adet=aku_adet,
            aku_str=f'{aku_tip}:{aku_adet}' if aku_tip else '-',
            saha_durumu=random.choice(['Jen bağlanabilir', 'Bina üstü', 'Mesai Saatlerinde Bağlanabilir',
                                       'Fabrika içi', 'İşletme', 'Jen bağlanamıyor', 'Paylaşımlı']),
            saha_tipi=random.choice(['Macro', 'Macro', 'Macro', 'Indoor System', 'Smallcell']),
            backup_ref=random.choice(['<1 saat', '1-2 saat', '2-4 saat', '4+ saat']),
        ))
SID = {s['sid']: s for s in SAHALAR}
_tr = random.Random(99)
for s in SAHALAR:  # günlük medyan trafik (MB) - gerçek kayıp dosyasındaki ölçeklerle uyumlu
    kat = {'Smallcell': 0.25, 'Indoor System': 0.6}.get(s['saha_tipi'], 1.0)
    s['tr3'] = round(_tr.uniform(1500, 22000) * kat, 1)        # 3G (2G-3G) veri MB/gün
    s['tr4'] = round(_tr.uniform(80000, 750000) * kat, 1)      # LTE veri MB/gün
    s['ses'] = round(_tr.uniform(8, 400) * kat, 2)             # ses trafiği Erl/gün
    s['hucre'] = _tr.choice([3, 6, 9, 12, 15, 18])
ZAYIF_AKU = random.sample([s for s in SAHALAR if s['aku_tip']], 30)
SICAK = random.sample([s for s in SAHALAR if s not in ZAYIF_AKU], 25)
for s in ZAYIF_AKU:
    s['backup_ref'] = '<1 saat'
# Referans BACKUP kategorileri, Akü Takip "Saha Durumu Özeti" kovalarıyla aynı yazımda
# (0 Saat, 0-1 saat, 1-2 Saat, 2-3 saat, 3-4 saat, 4-5 saat). Ayrı RNG -> diğer veriler değişmez.
_bk = random.Random(77)
_BACKUP_KOVA = {'<1 saat': lambda: _bk.choices(['0 Saat', '0-1 saat'], weights=[1, 3])[0],
                '1-2 saat': lambda: '1-2 Saat',
                '2-4 saat': lambda: _bk.choice(['2-3 saat', '3-4 saat']),
                '4+ saat': lambda: '4-5 saat'}
for s in SAHALAR:
    s['backup_ref'] = _BACKUP_KOVA[s['backup_ref']]()

# ------------------------------------------------------------------ v4: akü sağlık (yaşlanma) modeli
# Her sahanın aküsü için: başlangıç kapasitesi C0 (tam sağlıkta backup, dk), başlangıç
# sağlığı h0 ve yıllık kapasite kaybı r. Sağlık zamanla doğrusal düşer; %25'e inince
# 1-3 ay içinde akü yenilenir (sağlık 1,0'a döner). Kışın soğuk (x0,85) ve yazın sıcak
# (x0,90) kapasiteyi düşürür. Zayıf akü senaryosundaki sahalar 3-4 kat hızlı yaşlanır.
# backup = C0 x sağlık x mevsim x yük(0,85-1,15) + N(0, 6 dk)   -> ML için öğrenilebilir sinyal
_bm = random.Random(31)
AKU_REF = D(2024, 1, 1)
for s in SAHALAR:
    if not s['aku_tip']:
        s['C0'] = _bm.uniform(0, 8)
    elif s['aku_tip'] == 'Lityum':
        s['C0'] = _bm.uniform(100, 150) * s['aku_adet'] ** 0.7
    else:
        s['C0'] = _bm.uniform(90, 150) if s['aku_adet'] <= 12 else _bm.uniform(160, 260)
    zayif = s in ZAYIF_AKU
    s['h0'] = _bm.uniform(0.55, 0.8) if zayif else _bm.uniform(0.7, 1.0)
    s['r'] = _bm.uniform(0.45, 0.7) if zayif else _bm.uniform(0.06, 0.22)
    s['gecikme'] = _bm.uniform(0.08, 0.25)  # yenileme gecikmesi (yıl)
_ak = random.Random(57)


def aku_saglik(s, gun):
    y = (gun - AKU_REF).days / 365.0
    h0, bas = s['h0'], 0.0
    while True:
        h = h0 - s['r'] * (y - bas)
        if h >= 0.25:
            return h
        yenileme = bas + (h0 - 0.25) / s['r'] + s['gecikme']
        if y < yenileme:
            return max(h, 0.05)
        h0, bas = 1.0, yenileme


def aku_backup_dk(s, gun):
    mevsim = 0.85 if gun.month in (12, 1, 2) else (0.90 if gun.month in (6, 7, 8) else 1.0)
    v = s['C0'] * aku_saglik(s, gun) * mevsim * _ak.uniform(0.85, 1.15) + _ak.gauss(0, 6)
    return int(min(600, max(0, round(v))))


# ------------------------------------------------------------------ taksonomi (Etki Analiz Kodları)
# BÖLGE KÖK SEBEP -> (Etki Analiz Kodu, Alt Dal Kırılım, Üst kırılım)
ETKI = {
    'ENERJİ': ('#1#', None, 'Enerji'), 'GİRİŞ SORUNU-ENERJİ': ('#1#', None, 'Enerji'),
    'SHARING-ENERJİ': (' #13#', 'Diğer Operatör', 'Diğer'), 'TEPKİLİ': ('#1#', None, 'Enerji'),
    'SMALLCELL ENERJİ': ('#1#', 'Smallcell Elektrik Kesintisi', 'Enerji'),
    'SITE ACCESS': ('#6#', 'Kiralama Problemi', 'Kiralama Problemi'),
    'BİLİNMİYOR': ('#13#', 'Anlık/Bilinmiyor', 'Diğer'), 'SW': ('#11#', 'Restart', 'HW Diğer'),
    'DOĞAL AFET': ('#12#', 'Doğal Afet', 'Doğal Afet'), 'HASAR': ('#12#', 'Doğal Afet', 'Doğal Afet'),
    'FİBER': ('#10#', 'Fiber Kesinti', 'Fiber Kesinti'), 'HW-ENERJİ': ('#16#', 'HW Enerji Kesintileri', 'HW'),
    'GİRİŞ SORUNU-ENERJİ-HW': ('#16#', 'HW Enerji Kesintileri', 'HW'), 'HW': ('#16#', 'HW RN Kesintileri', 'HW'),
    'GİRİŞ SORUNU-HW': ('#16#', 'HW RN Kesintileri', 'HW'), 'SHARING-HW': (' #13#', 'Diğer Operatör', 'Diğer'),
    'HW-TN': ('#16#', 'HW TN Kesintileri', 'HW'), 'GİRİŞ SORUNU-HW-TN': ('#16#', 'HW TN Kesintileri', 'HW'),
    'SHARING-TN': (' #13#', 'Diğer Operatör', 'Diğer'), 'PLANLI CALISMA': (' #13#', 'Planlı Çalışma', 'Diğer'),
    'SICAKLIK': ('#14#', 'Yüksek Sıcaklık', 'Yüksek Sıcaklık'),
    'GİRİŞ SORUNU-SICAKLIK': ('#14#', 'Yüksek Sıcaklık', 'Yüksek Sıcaklık'),
    'GÖRÜŞ KAYBI': ('#23#', 'Görüş Kaybı', 'Transmisyon RL'), 'TR': ('#23#', 'Görüş Kaybı', 'Transmisyon RL'),
    'HIRSIZLIK': ('#24#', 'Hırsızlık', 'Hırsızlık'), 'SHARING-SICAKLIK': (' #13#', 'Diğer Operatör', 'Diğer'),
    'YANGIN-HW': ('#16#', 'HW RN Kesintileri', 'HW'), 'YANGIN-HW-ENERJİ': ('#16#', 'HW Enerji Kesintileri', 'HW'),
    'SHARING-ENERJİ-HW': (' #13#', 'Diğer Operatör', 'Diğer'), 'LİSANS': (' #13#', 'Lisans Çalışması', 'Diğer'),
    '5G PLANLI': (' #13#', '5G Planlı Çalışma', 'Diğer'), 'OPERASYONEL HATA': (' #13#', 'Operasyonel Hata', 'Diğer'),
    'TR GEÇİŞ': ('#23#', 'TR Geçiş Noktası', 'Transmisyon RL'), 'LİSANS ARIZA': ('#11#', 'Lisans Arıza', 'HW Diğer'),
    'UPGRADE': (' #13#', 'Upgrade', 'Diğer'), 'SWAP': (' #13#', 'Swap', 'Diğer'),
    'PARAMETRE': (' #13#', 'Parametre', 'Diğer'), 'YANGIN-ENERJİ': ('#1#', None, 'Enerji'),
    'SHARING-PLANLI': (' #13#', 'Diğer Operatör', 'Diğer'),
    'SHARING-YANGIN-ENERJİ': (' #13#', 'Diğer Operatör', 'Diğer'),
}
ETKI_SOL = [  # Etki Analiz Kodları A:E (kod sözlüğü)
    ('#1#', '<1 Saat Altı Backup Kaynaklı', 'Enerji Başlıkları', '#1#', 'ENERJİ'),
    ('#16#', 'HW RN  Kesintileri', 'Rru-Sfp ve Patch kablo arızaları gibi Kabinetsel Ekipman Arıza Başlıkları', '#16#', 'HW'),
    ('#14#', 'Yüksek Sıcaklık', 'Yüksek Sıcaklık Kesinti Başlıkları', '#14#', 'SICAKLIK'),
    ('#25#', 'HW TN  Kesintileri', 'MMU-Radyo-Tr Ekipmanları ve Patchcoard Arızaları gibi', '#16#', 'HW'),
    ('#2#', 'HW Enerji Kesintileri', 'PSU - Rectifier - Sigorta - Jeneratör Arıza gibi (Enerjisel Arıza) Problem Türleri', '#16#', 'HW'),
    ('#11#', 'HW Diğer ', 'Operasyonel Hata, Planlı Çalışma Başlıkları ', '#11#', 'HW DİĞER (sw,lisans arıza)'),
    (' #13#', 'Diğer', 'Kısa Süreli(Bilinmiyor), Soft Müdahale, Lisans Arızaları', ' #13#', 'DİĞER (Bilinmiyor,planlı ç.)'),
    ('#6#', 'Kiralama Problemi ', 'Kiralama Problemi, Haklı Fesih Kaynaklı Başlıklar', '#6#', 'SITE ACCESS'),
    ('#10#', 'Fiber Kesinti', 'Fiber Kesinti Başlıkları', '#10#', 'FİBER'),
    ('#1#', '2 Saat Üzeri Backup Kaynaklı', 'Enerji Başlıkları', '#1#', 'ENERJİ'),
    ('#1#', '1-2 Saat Arası Backup Kaynaklı', 'Enerji Başlıkları', '#1#', 'ENERJİ'),
    ('#22#', 'Smallcell Elektrik Kesintisi', 'Smallcell Kesintileri', '#1#', 'ENERJİ'),
    ('#23#', 'Görüş Kaybı ', 'Görüş Kaybı, Seviye Problemi Kaynaklı Kesinti Başlıkları', '#23#', 'TRANSMİSYON(geçiş noktası)'),
    ('#24#', 'Hırsızlık', 'Hırsızlık Kaynaklı Kesinti Başlıkları', '#24#', 'HIRSIZLIK'),
    ('#12#', 'Doğal Afet', 'Sel- Yıldırım Kaynaklı Kesinti Başlıkları', '#12#', 'DOĞAL AFET (Fırtına,sel,yıldırım kaynaklı hasar)'),
]

# (problem_kodu, [kök sebepler], [ekipman], ağırlık, arıza sınıfı)
TIPLER = [
    # Not: HW kaynaklı enerji arızaları (HW-ENERJİ) yalnız 'HW ENERJİ' problem türündedir -> REASON = HW.
    # Liste uzunluğu korunur (rastgele dizi, diğer veriler değişmesin diye): HW-ENERJİ yerine ENERJİ.
    ('ELEKTRIK KESINTISI.', ['ENERJİ', 'ENERJİ', 'ENERJİ', 'GİRİŞ SORUNU-ENERJİ', 'SHARING-ENERJİ', 'TEPKİLİ', 'ENERJİ'], ['-'], 34, 'ENERJI'),
    # Geçiş noktası kesintisi: kök sebep TR GEÇİŞ -> Üst kırılım Transmisyon RL, Alt kırılım TR Geçiş Noktası
    ('GEÇİŞ NOKTASI ELEKTRIK KESINTISI', ['TR GEÇİŞ'], ['-'], 2, 'ENERJI'),
    ('HW RRU', ['HW', 'GİRİŞ SORUNU-HW', 'SW', 'OPERASYONEL HATA'], ['RRU'], 10, 'LTE VENDOR-A'),
    ('HW BASEBAND', ['HW', 'GİRİŞ SORUNU-HW', 'SW'], ['BASEBAND'], 4, 'LTE VENDOR-A'),
    ('HW SFP', ['HW', 'OPERASYONEL HATA'], ['SFP', 'RRU-SFP'], 3, 'LTE VENDOR-A'),
    ('HW DUG', ['HW'], ['DUG'], 1, 'NODEB VENDOR-A'),
    ('TRANSMİSYON', ['GÖRÜŞ KAYBI', 'GÖRÜŞ KAYBI', 'HW-TN', 'TR', 'TR GEÇİŞ'], ['-', 'MMU', 'RADYO', 'TN'], 10, 'TRANSMISYON'),
    ('SICAKLIK', ['SICAKLIK', 'GİRİŞ SORUNU-SICAKLIK'], ['-'], 6, 'BTS EXTERNAL'),
    ('PLANLI CALISMA', ['PLANLI CALISMA', '5G PLANLI', 'UPGRADE'], ['-'], 4, 'PLANLI CALISMA'),
    ('FİBER KESİNTİ', ['FİBER'], ['-'], 5, 'TRANSMISYON'),
    ('SW Error', ['SW', 'LİSANS ARIZA', 'BİLİNMİYOR'], ['-'], 4, 'LTE VENDOR-A'),
    ('HW ENERJİ', ['HW-ENERJİ', 'HW-ENERJİ', 'GİRİŞ SORUNU-ENERJİ-HW'], ['RECTIFIER'], 5, 'ENERJI'),
    ('HIRSIZLIK', ['HIRSIZLIK'], ['-'], 1, 'BTS EXTERNAL'),
    ('DOĞAL AFET', ['DOĞAL AFET', 'HASAR'], ['-'], 1, 'BTS EXTERNAL'),
]
TIP = {t[0]: t for t in TIPLER}
# JENERATÖR burada yok: jeneratör bağlanan kesinti ENERJİ kırılımıdır, HW enerji arızası değil.
_HW_ENERJI_EKIP = ['RECTIFIER', 'PSU', 'SİGORTA', 'LVD', 'PDU', 'AKÜ GRUBU', 'LVD-SİGORTA', 'RECTIFIER-PSU']
EKIPMAN_KOK = {  # kök sebep -> olası arızalı ekipman
    'HW-ENERJİ': _HW_ENERJI_EKIP, 'GİRİŞ SORUNU-ENERJİ-HW': _HW_ENERJI_EKIP, 'YANGIN-HW-ENERJİ': _HW_ENERJI_EKIP,
    'HW-TN': ['MMU', 'RADYO', 'TN', 'RADYO KONNEKTÖR', 'MMU-RADYO'], 'GİRİŞ SORUNU-HW-TN': ['MMU', 'RADYO', 'TN'],
    'SW': ['RRU', 'BASEBAND', 'DUW', 'DUG'],
}
NOTLAR = {
    'ELEKTRIK': ['ŞEBEKE ENERJİSİ KESİK, AKÜ GRUBU TÜKENDİ.', 'DAĞITIM ŞİRKETİ ARIZASI, ENERJİ GELİNCE SAHA DÜZELDİ.',
                 'BÖLGESEL ELEKTRİK KESİNTİSİ YAŞANMIŞTIR.', 'MOBİL JENERATÖR BAĞLANDI.'],
    'HW': ['ARIZALI KART DEĞİŞTİRİLMİŞTİR.', 'RRU RESTART EDİLMİŞTİR.', 'SFP DEĞİŞİMİ YAPILMIŞTIR.'],
    'TRANSMİSYON': ['LİNK HİZALAMASI YAPILDI.', 'GÖRÜŞ KAYBI GİDERİLDİ.', 'TN KARTI DEĞİŞTİRİLDİ.'],
    'SICAKLIK': ['KLİMA ARIZALI, YÜKSEK SICAKLIK.', 'KLİMA GAZ DOLUMU YAPILDI.', 'KLİMA ARIZASI GİDERİLDİ, SAHA SOĞUTULDU.'],
    'PLANLI': ['PLANLI ÇALIŞMA YAPILMIŞTIR.'], 'FİBER': ['KAZI KAYNAKLI FİBER KESİĞİ, EK YAPILDI.'],
    'SW': ['YAZILIM HATASI, SOFT RESET ATILDI.', 'KISA SÜRELİ KESİNTİ YAŞANMIŞTIR.'],
    'HIRSIZLIK': ['KABLO HIRSIZLIĞI, KOLLUĞA BİLDİRİLDİ.'], 'DOĞAL': ['YILDIRIM DÜŞMESİ SONRASI HASAR.'],
}
_kno = [10130000000]


def kayit_no():
    _kno[0] += random.randint(3, 900)
    return str(_kno[0])


def not_sec(prob):
    for k, v in NOTLAR.items():
        if k in prob.upper():
            return random.choice(v)
    return 'ARIZA GİDERİLMİŞTİR.'


# ------------------------------------------------------------------ olay üretimi
# Problem türü -> arızalı ekipman (açıklama ve ekipman kolonu problem türüyle uyumlu olmalı)
PROB_EKIP = {'HW RRU': 'RRU', 'HW BASEBAND': 'BASEBAND', 'HW DUG': 'DUG'}


def tutarli_yap(e):
    """Kök sebep / ekipman / açıklama tutarlılığı (rastgele çekiliş YAPMAZ, diğer veriler değişmez).
    Kural: değişim varsa HW (RN, TN ya da enerji) kök sebebi; restart varsa SW; ekipman = problem türündeki ekipman."""
    prob, kok = e['prob'], e['kok']
    if prob in PROB_EKIP:
        e['ekip'] = PROB_EKIP[prob]
    ek = e['ekip']
    sec = int(e['tek'][0]['kno']) % 2          # deterministik çeşitlilik
    if prob.startswith('HW') and prob != 'HW ENERJİ':
        if kok in ('HW', 'GİRİŞ SORUNU-HW'):
            e['notu'] = 'SFP DEĞİŞİMİ YAPILMIŞTIR.' if 'SFP' in ek else f'ARIZALI {ek} DEĞİŞTİRİLMİŞTİR.'
            if kok == 'GİRİŞ SORUNU-HW':
                e['notu'] = 'SAHA GİRİŞİ GECİKMİŞTİR, ' + e['notu']
        elif kok == 'SW':
            e['notu'] = f'{ek} RESTART EDİLMİŞTİR.'
        elif kok == 'OPERASYONEL HATA':
            e['notu'] = 'SAHA ÇALIŞMASI SIRASINDA HATALI MÜDAHALE, DÜZELTİLMİŞTİR.'
    elif prob == 'SW Error':
        e['notu'] = {'SW': f'{ek} RESTART EDİLMİŞTİR.' if sec else 'YAZILIM HATASI, SOFT RESET ATILDI.',
                     'LİSANS ARIZA': 'LİSANS ARIZASI GİDERİLMİŞTİR.',
                     'BİLİNMİYOR': 'KISA SÜRELİ KESİNTİ YAŞANMIŞTIR.'}.get(kok, e['notu'])
    elif prob == 'HW ENERJİ':
        e['notu'] = f'ARIZALI {ek} DEĞİŞTİRİLMİŞTİR.'
    elif prob == 'TRANSMİSYON':
        e['notu'] = {'HW-TN': f'ARIZALI {ek if ek != "-" else "TN"} EKİPMANI DEĞİŞTİRİLMİŞTİR.',
                     'GÖRÜŞ KAYBI': 'LİNK HİZALAMASI YAPILDI.' if sec else 'GÖRÜŞ KAYBI GİDERİLDİ.',
                     'TR': 'TRANSMİSYON YÖNLENDİRMESİ DÜZELTİLDİ.',
                     'TR GEÇİŞ': 'GEÇİŞ NOKTASI SAHADA ENERJİ KESİNTİSİ, ENERJİ GELİNCE DÜZELDİ.'}.get(kok, e['notu'])
        if kok != 'HW-TN':
            e['ekip'] = '-'


def olay_uret(saha, gun, prob=None, backup_dk=None, sure_dk=None, bas_saat=None):
    if prob is None:
        w = [t[3] * (2 if t[0] == 'SICAKLIK' and gun.month in (6, 7, 8) else 1)
             * (2 if t[0].startswith('ELEKTRIK') and gun.month in (1, 2, 12) else 1) for t in TIPLER]
        prob = random.choices(TIPLER, weights=w)[0][0]
    _, koklar, ekipler, _, sinif = TIP[prob]
    ki = random.randrange(len(koklar))  # random.choice ile aynı rastgele tüketim
    kok = koklar[ki]
    eski_hw_enerji = prob == 'ELEKTRIK KESINTISI.' and ki == len(koklar) - 1  # eskiden 'HW-ENERJİ' olan yuva
    if saha['saha_tipi'] == 'Smallcell' and prob.startswith('ELEKTRIK') and random.random() < 0.4:
        kok = 'SMALLCELL ENERJİ'
    if bas_saat is None:
        bas_saat = dt.time(random.randint(0, 22), random.randint(0, 59))
    bas = T.combine(gun, bas_saat)
    if sure_dk is None:
        sure_dk = random.choice([random.randint(5, 60), random.randint(30, 240), random.randint(60, 480)])
    bit = bas + TD(minutes=sure_dk)
    tek = ['2G', '3G', '4G'] + (['5G'] if random.random() < 0.4 else [])
    tek_kayit = []
    for i, t in enumerate(tek):
        b = bas + TD(minutes=random.randint(0, 5) if i else 0)
        tek_kayit.append(dict(kno=kayit_no(), tek=t, bas=b, bit=bit - TD(minutes=random.randint(0, 3))))
    ekip = random.choice(ekipler)
    # Ekipman, kök sebebe göre anlamlı olsun (Dağılım Analizi'nde alt kırılım -> ekipman detayı boş kalmasın)
    if kok in EKIPMAN_KOK:
        ekip = random.choice(EKIPMAN_KOK[kok])
    elif eski_hw_enerji and kok != 'SMALLCELL ENERJİ':
        random.choice(_HW_ENERJI_EKIP)  # eski sürümdeki ekipman çekilişi korunur -> diğer tüm veriler aynı kalır
    e = dict(saha=saha, prob=prob, kok=kok, sinif=sinif, ekip=ekip,
             cell=random.choices(['ALL', 'SEKTÖR', '4G', '2G'], weights=[70, 20, 7, 3])[0],
             bas=bas, bit=bit, tek=tek_kayit, notu=not_sec(prob), mains=None)
    if 'JENERATÖR' in e['notu'] and kok in ('ENERJİ', 'GİRİŞ SORUNU-ENERJİ', 'SHARING-ENERJİ', 'TEPKİLİ'):
        e['ekip'] = 'JENERATÖR'  # mobil jeneratör bağlandı -> ekipman jeneratör, kırılım ENERJİ
    tutarli_yap(e)
    if prob.endswith('ELEKTRIK KESINTISI.') or prob.startswith('GEÇİŞ'):
        if backup_dk is None:
            backup_dk = random.choice([random.randint(0, 55), random.randint(60, 120), random.randint(120, 300)])
        # v4: backup süresi akü sağlık modelinden gelir (yukarıdaki rastgele çekiliş yalnız
        # ana rastgele dizinin -> diğer tüm verilerin aynı kalması için korunur)
        backup_dk = aku_backup_dk(saha, gun)
        m_bas = bas - TD(minutes=backup_dk)
        e['mains'] = dict(kno=kayit_no(), bas=m_bas, bit=bit - TD(minutes=random.randint(0, 15)),
                          prob=random.choice(['ELEKTRIK KESINTISI', 'ELEKTRIK KESINTISI', 'SES_MAINS_KONTROL']))
    # data lost (GB) ve cluster etki %
    saat = sure_dk / 60
    e['data3g'] = round(random.uniform(0.5, 8) * saat * (0.4 if e['cell'] == 'SEKTÖR' else 1), 1)
    e['data4g'] = round(random.uniform(5, 60) * saat * (0.4 if e['cell'] == 'SEKTÖR' else 1), 1)
    e['etki3g'] = round(min(60, random.uniform(0.3, 6) * saat), 2)
    e['etki4g'] = round(min(60, random.uniform(0.3, 6) * saat), 2)
    return e


def mains_only(saha, gun):
    """Kesintiye dönüşmeyen (akü/jen ile ayakta kalan) mains alarmı."""
    b = T.combine(gun, dt.time(random.randint(0, 22), random.randint(0, 59)))
    return dict(saha=saha, kno=kayit_no(), bas=b, bit=b + TD(minutes=random.randint(10, 240)),
                prob=random.choice(['ELEKTRIK KESINTISI', 'SES_MAINS_KONTROL']))


def yil_olaylari(yil, bas_gun, son_gun, hedef_olay):
    gunler = [bas_gun + TD(days=i) for i in range((son_gun - bas_gun).days + 1)]
    olaylar, kul = [], set()

    def ekle(s, g, **kw):
        if (s['sid'], g) in kul:
            return
        kul.add((s['sid'], g)); olaylar.append(olay_uret(s, g, **kw))

    for s in ZAYIF_AKU:   # son 5 ayda 3-4 kısa backup'lı enerji kesintisi
        for g in random.sample(gunler[-150:], random.randint(3, 4)):
            ekle(s, g, prob='ELEKTRIK KESINTISI.', backup_dk=random.randint(0, 55))
    yaz = [g for g in gunler if g.month in (6, 7, 8, 9)]
    for s in SICAK:       # yazın 2-4 sıcaklık kesintisi
        for g in random.sample(yaz, random.randint(2, 4)):
            ekle(s, g, prob='SICAKLIK')
    for _ in range(12):   # gece yarısını aşan kesinti (gün parçalama testi)
        ekle(random.choice(SAHALAR), random.choice(gunler[:-1]), prob='ELEKTRIK KESINTISI.',
             bas_saat=dt.time(21, random.randint(0, 59)), sure_dk=random.randint(200, 420))
    # fırtına günleri: aynı gün çok sayıda enerji kesintisi (AVB düşüşü, anomali)
    for g in random.sample([x for x in gunler if x.month in (1, 2, 11, 12)], 3):
        for s in random.sample(SAHALAR, random.randint(25, 40)):
            ekle(s, g, prob=random.choice(['ELEKTRIK KESINTISI.'] * 4 + ['DOĞAL AFET']))
    while len(olaylar) < hedef_olay:
        ekle(random.choice(SAHALAR), random.choice(gunler))
    return olaylar


# ------------------------------------------------------------------ Proje 1 türetme mantığı
def reason(prob, gelir, spof):
    p = prob.upper()
    if 'ELEKTRIK KESINTISI' in p:
        return 'ENERJİ' if ('GEÇİŞ NOKTASI' in p or gelir >= 5_000_000 or spof >= 1) else 'ENERJİ Tİ'
    if p.startswith('HW'): return 'HW'
    if p.startswith('SW'): return 'SW'
    if 'FİBER' in p or 'FIBER' in p: return 'FİBER'
    if 'TRANSMİSYON' in p or 'TRANSMISYON' in p: return 'TRANSMİSYON'
    if 'PLANLI CALISMA' in p: return 'PLANLI CALISMA'
    if 'SICAKLIK' in p: return 'SICAKLIK'
    if 'HIRSIZLIK' in p: return 'HIRSIZLIK'
    return 'DİĞER'


def backup_kirilim(sn):
    h = sn / 3600
    return '<1 Saat Altı' if h < 1 else ('1-2 Saat Arası' if h <= 2 else '>2 Saat Üzeri')


AYLAR = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık']


def gun_parcala(bas, bit):
    if bas.date() == bit.date() or (bit - T.combine(bit.date(), dt.time())) <= TD(minutes=5):
        return [(bas.date(), bas, bit)]
    out, g = [], bas.date()
    while g <= bit.date():
        out.append((g, bas if g == bas.date() else T.combine(g, dt.time()),
                    bit if g == bit.date() else T.combine(g, dt.time(23, 59, 59))))
        g += TD(days=1)
    return out


def hhmm(x):
    return x.strftime('%H:%M') if x else ''


def revize_satirlari(olaylar, mains_ek, bas_gun=None, son_gun=None):
    """Olaylardan 'Tüm Kesintiler' satırlarını (Proje 1 kolonlarıyla) üretir."""
    il_mains = defaultdict(lambda: [0.0, set()])
    for e in olaylar:
        if e['mains']:
            m = e['mains']; k = (e['saha']['il'], m['bas'].date())
            il_mains[k][0] += (m['bit'] - m['bas']).total_seconds(); il_mains[k][1].add(e['saha']['sid'])
    for m in mains_ek:
        k = (m['saha']['il'], m['bas'].date())
        il_mains[k][0] += (m['bit'] - m['bas']).total_seconds(); il_mains[k][1].add(m['saha']['sid'])

    rows = []
    for e in olaylar:
        s = e['saha']
        r_ = reason(e['prob'], s['gelir'], s['spof'])
        etki_kodu, alt, ust = ETKI.get(e['kok'], ('', None, ''))
        backup_sn = (e['bas'] - e['mains']['bas']).total_seconds() if e['mains'] else 0
        bkp_k = backup_kirilim(backup_sn) if r_ in ('ENERJİ', 'ENERJİ Tİ') else None
        if not alt and bkp_k:
            alt = bkp_k
        g3 = ''
        if e['mains'] and any(t['tek'] == '5G' for t in e['tek']):
            g3 = min(t['bas'] for t in e['tek'] if t['tek'] in ('2G', '3G')).strftime('%H:%M')
        for gun, pb, pbit in gun_parcala(e['bas'], e['bit']):
            if (bas_gun and gun < bas_gun) or (son_gun and gun > son_gun):
                continue  # revize döneminin son gününü (ör. 31.12 / 08.12) aşan kesinti 23:59:59'da kesilir
            sure = (pbit - pb).total_seconds()
            mt = il_mains.get((s['il'], gun), [0, set()])
            rows.append(dict(
                week=f"W{gun.isocalendar()[1]:02d}", tarih=gun, cluster=s['cluster'], cluster_d=s['cluster_d'],
                ilce=s['ilce'], mains_sure=TD(seconds=mt[0]), mains_sayi=len(mt[1]), sid=s['sid'], prob=e['prob'],
                reason=r_, mains_bas=(e['mains']['bas'] if e['mains'] else None), k_bas=pb, k_bit=pbit,
                sure_sn=sure, backup_sn=backup_sn if e['mains'] else None,
                mudahale=(backup_sn if e['mains'] else 0) + sure, gelir=s['gelir'],
                agirlik=round(sure / 3600 * s['gelir'] / (8 if e['cell'] == 'SEKTÖR' else 1), 2),
                spof=s['spof'], sabit_jen=s['sabit_jen'], aciklama=e['notu'], aksiyon=None,
                data3g=KAYIP.get((gun, s['sid'], '3G'), 0.0), data4g=KAYIP.get((gun, s['sid'], '4G'), 0.0),
                etki3g=ETKI_YUZDE.get((gun, s['sid'], '3G'), 0.0), etki4g=ETKI_YUZDE.get((gun, s['sid'], '4G'), 0.0),
                teknoloji=e['cell'], ekipman=e['ekip'], aku=s['aku_str'], etki_kodu=etki_kodu, kok=e['kok'],
                bkp_k=bkp_k, ay=AYLAR[gun.month - 1], ust=ust, alt=alt, saha_durumu=s['saha_durumu'],
                g3=g3, m2=e['mains'], il=s['il']))
    # aynı saha aynı gün tek satır: kesintisi en uzun olan kalır
    enuzun = {}
    for r in rows:
        k = (r['sid'], r['tarih'])
        if k not in enuzun or r['sure_sn'] > enuzun[k]['sure_sn']:
            enuzun[k] = r
    rows = list(enuzun.values())
    # yıllık / haftalık sayılar ve kod dağılımı
    yil_say = Counter(r['sid'] for r in rows)
    hafta_say = Counter((r['sid'], r['week']) for r in rows)
    kod = defaultdict(Counter)
    for r in rows:
        kod[r['sid']][r['reason']] += 1
    top_ag = sum(r['agirlik'] for r in rows)
    for r in rows:
        r['yillik'] = yil_say[r['sid']]
        r['haftalik'] = hafta_say[(r['sid'], r['week'])]
        r['kod_dag'] = ' | '.join(f'{k}:{v}' for k, v in kod[r['sid']].most_common())
        r['ag2w'] = r['agirlik'] / top_ag if top_ag else 0
    rows.sort(key=lambda r: (r['tarih'], r['k_bas']))
    return rows, top_ag


# ------------------------------------------------------------------ yazıcılar
BASLIK_FILL = PatternFill('solid', fgColor='1F4E79')
BASLIK_FONT = Font(bold=True, color='FFFFFF')


def baslik_bas(ws, n=None):
    for c in ws[1][:n]:
        c.font = BASLIK_FONT; c.fill = BASLIK_FILL
        c.alignment = Alignment(wrap_text=True, vertical='center')


TK_BASLIK = ['WEEK', 'Tarih', 'Cluster', 'Cluster Dağılımı', 'İlçe', 'Haftalık Kesinti Saha Sayısı',
             'Yıllık Kesinti Saha Sayısı', 'Yıllık Kesinti Kod Dağılımı ', 'Toplam Mains Süresi', 'Toplam Mains Sayısı',
             'Site ID', 'Problem Türü', 'REASON YENİ FORMAT', 'Mains başlangıç', 'Kesinti Başlangıç', 'Kesinti Bitiş',
             'Kesinti Süre \n( Saat)', 'Backup', 'Müdahale Süresi', 'KESİNTİ SÜRE SAAT', 'GELİR', 'AĞIRLIK',
             'AĞIRLIK 2W %', 'SPOF', 'Sabit Jeneratör Durumu', 'Açıklama / Aksiyon', 'Aksiyon', '3G DATA LOST TRAFİK',
             '4G DATA LOST TRAFİK', '3G CLUSTER ETKİ %', '4G CLUSTER ETKİ %', 'TOPLAM DATA LOST KAYIP', 'Teknoloji',
             'Ekipman', 'AKÜ BİLGİSİ', 'Etki Analiz Kodu', 'Bölge Kök Sebep', 'Backup Kırılım', 'AY', 'Üst Kırılım',
             'Alt Kırılım', 'SAHA DURUMU', 'SIRA', None, '2G-3G KESİNTİ SAATİ', 'MAİNS BAŞLANGI', 'MAİNS BİTİŞ',
             'MAİNS İE NO']
TK_FMT_ESKI = {'B': 'dd.mm.yyyy', 'I': '[hh]:mm:ss', 'N': '[hh]:mm', 'O': '[hh]:mm', 'P': '[hh]:mm', 'Q': '[hh]:mm',
          'R': 'hh:mm;@', 'S': '[hh]:mm', 'T': '0.00', 'U': '\\₺#,##0', 'V': '0.0', 'W': '0.00%', 'AB': '0.0',
          'AC': '0.0', 'AD': '0.00', 'AE': '0.00', 'AF': '0.0'}


TK_FMT = {'B': 'dd.mm.yyyy', 'I': '[hh]:mm:ss', 'N': '[hh]:mm', 'O': '[hh]:mm', 'P': '[hh]:mm', 'Q': '[hh]:mm',
          'R': 'hh:mm;@', 'S': '[hh]:mm', 'T': '0.00', 'U': '\\₺#,##0', 'V': '0.0', 'W': '0.00%', 'AB': '#,##0.00',
          'AC': '#,##0.00', 'AD': '0.0', 'AE': '0.0', 'AF': '#,##0.00'}


def gun_ici(x):
    return TD(hours=x.hour, minutes=x.minute, seconds=x.second)


def tum_kesintiler_yaz(ws, rows, top_ag):
    hdr = list(TK_BASLIK); hdr[43] = '=SUM(V:V)'
    ws.append(hdr); baslik_bas(ws)
    kirmizi = Font(color='FFFF0000')
    for r in rows:
        ws.append([
            r['week'], T.combine(r['tarih'], dt.time()), r['cluster'], r['cluster_d'], r['ilce'], r['haftalik'],
            r['yillik'], r['kod_dag'], r['mains_sure'], r['mains_sayi'], r['sid'], r['prob'], r['reason'],
            gun_ici(r['mains_bas']) if r['mains_bas'] else '-', gun_ici(r['k_bas']), gun_ici(r['k_bit']),
            TD(seconds=round(r['sure_sn'])), TD(seconds=r['backup_sn']) if r['backup_sn'] is not None else None,
            TD(seconds=round(r['mudahale'])), round(r['sure_sn'] / 3600, 4), r['gelir'], r['agirlik'],
            r['ag2w'], r['spof'], r['sabit_jen'], r['aciklama'], r['aksiyon'], r['data3g'], r['data4g'],
            r['etki3g'], r['etki4g'], round(r['data3g'] + r['data4g'], 2), r['teknoloji'], r['ekipman'], r['aku'],
            r['etki_kodu'], r['kok'], r['bkp_k'], r['ay'], r['ust'], r['alt'], r['saha_durumu'],
            r['tarih'].month, None, r['g3'] or None,
            hhmm(r['m2']['bas']) if r['m2'] else None, hhmm(r['m2']['bit']) if r['m2'] else None,
            r['m2']['kno'] if r['m2'] else None])
        i = ws.max_row
        if r['etki3g'] >= 10: ws[f'AB{i}'].font = kirmizi
        if r['etki4g'] >= 10: ws[f'AC{i}'].font = kirmizi
    for col, f in TK_FMT.items():
        for c in ws[col][1:]:
            c.number_format = f
    ws.freeze_panes = 'L2'; ws.auto_filter.ref = ws.dimensions
    for col, w in {'A': 7, 'B': 11, 'C': 13, 'D': 13, 'H': 40, 'K': 9, 'L': 22, 'Z': 34, 'AN': 14, 'AO': 22}.items():
        ws.column_dimensions[col].width = w


def ozet_yaz(ws, rows):
    es = {'ENERJİ Tİ': 'Enerji - Takdiri İlahi', 'ENERJİ': 'Enerji', 'FİBER': 'Fiber', 'TRANSMİSYON': 'Transmisyon',
          'HW': 'HW', 'SW': 'SW', 'PLANLI CALISMA': 'Operasyonel Hata',
          'DİĞER': 'Diğer (Yıldırım, Yangın, Sel , Mal sahibi müd.)', 'SICAKLIK': 'Sıcaklık', 'HIRSIZLIK': 'Hırsızlık'}
    acik = ['Kesinti Süresi > 12 saat Olan Tüm Enerji Kesintileri', 'HW (Gelir Bağımsız) Tüm Kesintiler',
            'Gelir 5M TL Üzeri Tüm Enerji Kesintileri', 'Gelir ve Süre Bağımsız Spof >= 3 ',
            'Tüm Görüş Kayıpları Süre Bağımsız', 'Fiber Tüm Kesintiler Süre Bağımsız',
            'Operasyonel Hata Tüm Kesintiler', None, None, None, None, 'Operasyonel Hata Tanımı',
            'Etki analizi doğru belirlememe kaynaklı kesinti', 'Saha Çalışması Esnasında Beklenmeyen kesinti',
            'Bültensiz TR, soft çalışma kaynaklı kesinti']
    ws.append(['Ana Problem Kodları', 'Toplam Kesinti Adet', 'Toplam Kesinti Süre', 'Ort Gelir', 'Kesinti Etki (%)',
               None, 'Kesinti Ana Problem']); baslik_bas(ws, 7)
    top3 = sum(r['data3g'] for r in rows)
    ortlar = []
    for i, (rk, ad) in enumerate(es.items()):
        alt = [r for r in rows if r['reason'] == rk]
        og = sum(r['gelir'] for r in alt) / len(alt) if alt else 0
        if og: ortlar.append(og)
        ws.append([ad, len(alt), round(sum(r['sure_sn'] for r in alt) / 3600, 2), round(og, 2),
                   round(sum(r['data3g'] for r in alt) / top3, 6) if top3 else 0, None, acik[i]])
    ws.append(['Toplam', len(rows), round(sum(r['sure_sn'] for r in rows) / 3600, 2),
               round(sum(ortlar) / len(ortlar), 2) if ortlar else 0, 1, None, acik[11]])
    for t in acik[12:]:
        ws.append([None] * 6 + [t])
    for row in ws.iter_rows(min_row=2, max_row=12):
        row[2].number_format = '0.00'; row[3].number_format = '"₺"#,##0'; row[4].number_format = '0.00%'
    for c, w in {'A': 44, 'B': 12, 'C': 12, 'D': 14, 'E': 12, 'G': 52}.items():
        ws.column_dimensions[c].width = w


def yillik_sheet_yaz(ws, rows):
    ws.append(['Tarih', 'Site ID', 'REASON YENİ FORMAT', 'Kesinti Süre \n( Saat)', 'KOD', 'Kesinti Saha Sayısı',
               'top süre', 'KOD DETAY']); baslik_bas(ws, 8)
    etiket = [('HW', 'HW'), ('ENERJİ', 'ENERJİ'), ('E.Tİ', 'ENERJİ Tİ'), ('PLANLI', 'PLANLI CALISMA'),
              ('FİBER', 'FİBER'), ('SW', 'SW'), ('TR', 'TRANSMİSYON'), ('SICAKLIK', 'SICAKLIK'),
              ('DİĞER', 'DİĞER'), ('HIRSIZLIK', 'HIRSIZLIK')]
    for i, r in enumerate(rows, start=2):
        f = '="' + '&" | '.join(f'{e}: "&COUNTIFS($B:$B,B{i},$C:$C,"{k}")' for e, k in etiket[:1]) + \
            ''.join(f'&" | {e}: "&COUNTIFS($B:$B,B{i},$C:$C,"{k}")' for e, k in etiket[1:])
        ws.append([T.combine(r['tarih'], dt.time()), r['sid'], r['reason'],
                   dt.time(*divmod(int(min(r['sure_sn'], 86399) // 60), 60)), r['kok'],
                   f'=COUNTIF(B:B,B{i})', f'=SUMIF(B:B,B{i},D:D)', f])
        ws[f'A{i}'].number_format = 'dd.mm.yyyy'; ws[f'D{i}'].number_format = 'hh:mm;@'
        ws[f'G{i}'].number_format = '[h]:mm:ss'
    ws.column_dimensions['H'].width = 90


def saha_bilgileri_yaz(ws):
    hdr = ['REGION', 'SUB_REGION', 'CITY', 'COUNTY', 'SITE_NO', 'SITE_ID', 'Sabit Sıte ID', 'Sharıng Paylaşım Tipi',
           'Yer Tipi', 'Saha Yeri', 'Jen İçin Giriş/Çıkış Durumu', 'Jen Bağlanma Durumu',
           'Arıza Ekibinin Giriş/Çıkış Durumu', 'SAHA_TIPI', 'ENVIRONMENT', 'OIS_TYPE', 'BCM_PRIORITY', 'VIP',
           'VIP_Önemi', 'VIP_Öncelik', 'VIP_Simetrik_Yedeklilik', 'VIP_Simetrik_Yedeklilik_Oranı', 'Kule_Tipi',
           'Kule_Modeli', 'Kule_Yükseklik', 'Paylaşım_İşletmeci', 'Paylaşım_Asset_Grup', 'Paylaşım_Asset_Tipi',
           'SITE_STATE', 'İlçe_Çıkış_Uplink', 'Servis_Önemi', 'MPLS_Node_Type', 'Risk_Kategorisi', 'Topolojik_Önem2',
           'Mobil_SPOF2', 'Sabit_SPOF3', 'Lokasyon_SPOF', 'Saha_Geliri', 'Toplam_Gelir', 'MPLS_Yedeklilik',
           'ANAYOL_Tipi2']
    ws.append(hdr); baslik_bas(ws)
    for s in SAHALAR:
        m, sb = random.randint(0, 12), random.randint(0, 10)
        ws.append([BOLGE, s['il'], s['il'], s['ilce'], s['site_no'], s['sid'], None, '-', s['saha_tipi'],
                   random.choice(['-', 'BINA', 'KAFES', 'ARAZİ']),
                   random.choice(['Mesai Saatlerinde', '7/24 İzin Alınarak', '7/24 Jen Bağlanamıyor', '7/24 serbest']),
                   random.choice(['7/24 ok', 'nok', 'SABİT JEN']),
                   random.choice(['GECE GİRİŞ YOK', 'mesai saatleri içerisinde ok', '7/24 ok']),
                   'Mobil'] + [None] * 17 + ['APE', random.choice(['YEŞİL', 'SARI', 'TURUNCU', 'KIRMIZI']),
                                             'TM-10', m, sb, m + sb, None, s['gelir'], 'EVET', 'APE'])


def etki_kodlari_yaz(ws):
    ws.append(['Etki Analiz Kodu', 'Problem Kodu', 'BÇO Kod Dağılımı', 'Üst Kategori Kod', 'Üst Kategori Dağılım',
               None, 'BÖLGE KÖK SEBEP', 'Üst Kategori Etki Analiz ', 'Alt Dal Kırılım', 'Üst kırılım'])
    baslik_bas(ws, 10)
    sag = list(ETKI.items())
    for i in range(max(len(ETKI_SOL), len(sag))):
        sol = ETKI_SOL[i] if i < len(ETKI_SOL) else (None,) * 5
        k, v = sag[i] if i < len(sag) else (None, (None, None, None))
        ws.append(list(sol) + [None, k, v[0], v[1], v[2]])
    for c, w in {'B': 30, 'C': 50, 'E': 28, 'G': 26, 'I': 26, 'J': 18}.items():
        ws.column_dimensions[c].width = w


def cluster_dagilim_yaz(ws):
    ws.append(['BOLGE', 'IL', 'ILCE', 'Cluster_Yeni']); baslik_bas(ws, 4)
    for il in ['İL-B', 'İL-C', 'İL-D']:
        ws.append([BOLGE, il, il, il])
    for ilce, c in A_CLUSTER.items():
        ws.append([BOLGE, 'İL-A', ilce, c])


def revize_yaz(yol, olaylar, mains_ek, bas_gun, son_gun):
    rows, top_ag = revize_satirlari(olaylar, mains_ek, bas_gun=bas_gun, son_gun=son_gun)
    wb = Workbook(); wb.remove(wb.active)
    saha_bilgileri_yaz(wb.create_sheet('Saha Bilgileri'))
    avb_yaz(wb.create_sheet('AVB'), olaylar, bas_gun, son_gun)
    ozet_yaz(wb.create_sheet('Özet Format'), rows)
    tum_kesintiler_yaz(wb.create_sheet('Tüm Kesintiler'), rows, top_ag)
    yillik_sheet_yaz(wb.create_sheet('yıllık'), rows)
    etki_kodlari_yaz(wb.create_sheet('Etki Analiz Kodları'))
    cluster_dagilim_yaz(wb.create_sheet('cluster dağılımı'))
    wb.active = 3
    wb.save(yol)
    return rows


# ------------------------------------------------------------------ günlük data.xlsx (Data + Sayfa1)
SAYFA1_KOL = ['Kayıt Numarası', 'Site ID', 'Detay', 'Bço Notu', 'Şebeke Tipi', 'Problem Kodu', 'İE Açılma Tarihi',
              'Son Clear Zamanı', 'İE Durumu', 'İl', 'Etkilenen Sektör', 'SÜRE', 'Clear Durumu', 'KOD', 'CELL',
              'EKİPMAN', '2G-3G KESİNTİ', 'İlçe', 'Açıklama', 'Bekleme Nedeni', 'Yorum', 'İş Tipi', 'İE Önceliği',
              'İE Açan', 'İE Onay Tarihi', 'TR Geçiş Noktası', 'Arıza Kaynağı', 'Arıza Sınıfı', 'Arıza Sebebi',
              'Arıza Bilgi', 'Owner Group', 'Owner', 'Yer', 'Site No', 'Cell Planlamacı', 'RNC/BSC', 'Yer Durumu',
              'Jeneratör Kodu', 'Yer Tipi', 'Vendor', 'TR Yer Tipi', 'Ülke', 'Operatör', 'Bülten No', 'Problem No',
              'Hat No', 'Öncelik Değeri', 'Müşteri Şikayet Sayısı', 'Major']
DATA_KOL = ['Kayıt Numarası', 'Site ID', 'İE Açılma Tarihi', 'Son Clear Zamanı', 'SÜRE', 'Problem Kodu', 'KOD',
            'CELL', 'EKİPMAN', '2G-3G KESİNTİ', 'İE Durumu', 'Clear Durumu', 'Şebeke Tipi', 'Etkilenen Sektör',
            'Bço Notu', 'İl', 'İlçe', 'İE No', 'Kalan akü süresi', 'Akü bitiş süresi', 'Veri Trafigi Averaj (Mb) ',
            'Veri Trafigi Toplam (Mb) ', 'Ses Trafigi Averaj (Erl)', 'Ses Trafigi Toplam (Erl)', 'STH Alarm Id',
            'STH Adı', 'STH Ülke', 'Açıklama', 'Bekleme Nedeni', 'Yorum', 'Detay', 'İş Tipi', 'İE Önceliği', 'İE Açan',
            'İE Onay Tarihi', 'TR Geçiş Noktası', 'Arıza Kaynağı', 'Arıza Sınıfı', 'Arıza Sebebi', 'Arıza Bilgi',
            'Owner Group', 'Owner', 'Yer', 'Site No', 'Cell Planlamacı', 'RNC/BSC', 'Yer Durumu', 'Jeneratör Kodu',
            'Yer Tipi', 'Vendor', 'TR Yer Tipi', 'Ülke', 'Operatör', 'Bülten No', 'Problem No', 'Hat No',
            'Öncelik Değeri', 'Müşteri Şikayet Sayısı', 'Major']
GURULTU = [('KAPI ACIK', 'BTS EXTERNAL', 'Minor'), ('YUKSEK SICAKLIK', 'BTS EXTERNAL', 'Major'),
           ('DUSUK VOLTAJ', 'ENERJI', 'Major'), ('RECTIFIER BATTERY FUSE', 'ENERJI', 'Minor'),
           ('Suspected Sleeping Cell', 'LTE VENDOR-A', 'Minor'), ('KLIMA', 'BTS EXTERNAL', 'Minor'),
           ('JENERATOR ARIZA', 'ENERJI', 'Major'), ('No Connection', 'TRANSMISYON', 'Minor')]


def fmt_ts(x):
    return x.strftime('%d.%m.%Y %H:%M:%S')


def sure_time(a, b):
    sn = max(0, int((b - a).total_seconds()))
    return dt.time(min(sn // 3600, 23), (sn % 3600) // 60, sn % 60) if sn < 86400 else TD(seconds=sn)


def gunluk_kayitlar(olaylar, mains_ek, gun):
    """Sayfa1 kayıtları (dict listesi): BUTUN SEKTORLER satırları + mains satırları."""
    kayitlar = []
    for e in olaylar:
        s = e['saha']
        g3 = ''
        if e['mains'] and any(t['tek'] == '5G' for t in e['tek']):
            g3 = min(t['bas'] for t in e['tek'] if t['tek'] in ('2G', '3G')).strftime('%H:%M')
        for t in e['tek']:
            kayitlar.append(dict(kno=t['kno'], s=s, tek=t['tek'], prob=e['prob'], sektor='BUTUN SEKTORLER SERVIS DISI',
                                 bas=t['bas'], bit=t['bit'], kod=e['kok'], cell=e['cell'], ekip=e['ekip'], g3=g3,
                                 notu=e['notu'], sinif=e['sinif'], onc='Critical',
                                 detay=f"Cell Unavailable | {s['il']} | {s['ilce'].upper()} | Technology:{t['tek']}"))
        if e['mains']:
            m = e['mains']
            kayitlar.append(dict(kno=m['kno'], s=s, tek=None, prob=m['prob'], sektor=None, bas=m['bas'], bit=m['bit'],
                                 kod=None, cell=None, ekip=None, g3=None, notu='MAINS ALARMI', onc='Major',
                                 sinif='ENERJI' if m['prob'] == 'ELEKTRIK KESINTISI' else 'AEYS',
                                 detay=f"Mains Failure | {s['il']} | {s['ilce'].upper()}"))
    for m in mains_ek:
        if m['bas'].date() == gun:
            s = m['saha']
            kayitlar.append(dict(kno=m['kno'], s=s, tek=None, prob=m['prob'], sektor=None, bas=m['bas'], bit=m['bit'],
                                 kod=None, cell=None, ekip=None, g3=None, notu='MAINS ALARMI', onc='Major',
                                 sinif='ENERJI' if m['prob'] == 'ELEKTRIK KESINTISI' else 'AEYS',
                                 detay=f"Mains Failure | {s['il']} | {s['ilce'].upper()}"))
    kayitlar.sort(key=lambda k: k['bas'], reverse=True)
    return kayitlar


def ortak(k):
    s = k['s']
    return {'Kayıt Numarası': k['kno'], 'Site ID': s['sid'], 'İE Açılma Tarihi': fmt_ts(k['bas']),
            'Son Clear Zamanı': fmt_ts(k['bit']), 'SÜRE': sure_time(k['bas'], k['bit']), 'Problem Kodu': k['prob'],
            'İE Durumu': 'Kapatıldı', 'Clear Durumu': 'OK', 'Şebeke Tipi': k['tek'], 'Etkilenen Sektör': k['sektor'],
            'Bço Notu': k['notu'], 'İl': s['il'], 'İlçe': s['ilce'].upper(), 'İE No': k['kno'], 'Detay': k['detay'],
            'İş Tipi': 'ARIZA', 'İE Önceliği': k['onc'], 'İE Açan': 'SISTEM', 'İE Onay Tarihi': fmt_ts(k['bas']),
            'Operatör': 'OPERATOR-X', 'Arıza Sınıfı': k['sinif'], 'Owner Group': 'TEAM-SAHA1',
            'Owner': f"TEKNISYEN-{random.randint(1, 12):02d}", 'Yer': f"{s['il']} {s['ilce'].upper()} YER",
            'Site No': str(s['site_no']), 'Yer Durumu': 'AKTIF', 'Yer Tipi': 'RN SAHA', 'Vendor': 'VENDOR-A',
            'Ülke': 'XX', 'Öncelik Değeri': str({'Critical': 5, 'Major': 3, 'Minor': 2}[k['onc']]),
            'Açıklama': k['detay']}


def gunluk_yaz(yol, olaylar, mains_ek, gun, n_gurultu):
    kayitlar = gunluk_kayitlar(olaylar, mains_ek, gun)
    wb = Workbook(); ws_d = wb.active; ws_d.title = 'Data'; ws_s = wb.create_sheet('Sayfa1')
    ws_d.append(DATA_KOL); ws_s.append(SAYFA1_KOL)
    for k in kayitlar:
        o = ortak(k)
        s1 = dict(o, KOD=k['kod'], CELL=k['cell'], **{'EKİPMAN': k['ekip'], '2G-3G KESİNTİ': k['g3'] or None})
        ws_s.append([s1.get(c) for c in SAYFA1_KOL])
    data_k = [ortak(k) for k in kayitlar]
    for _ in range(n_gurultu):   # Data sheetine özel, sistemin elemesi gereken gürültü alarmları
        s = random.choice(SAHALAR); p, sinif, onc = random.choice(GURULTU)
        b = T.combine(gun, dt.time(random.randint(0, 23), random.randint(0, 59)))
        k = dict(kno=kayit_no(), s=s, tek=random.choice([None, '4G']), prob=p, sektor=None, bas=b,
                 bit=b + TD(minutes=random.randint(0, 90)), notu='ALARM TEKRARI', sinif=sinif, onc=onc,
                 detay=f"{p} | {s['il']} | {s['ilce'].upper()}")
        data_k.append(dict(ortak(k), **{'Kalan akü süresi': str(random.choice([0, 0, 0, random.randint(40, 300)]))}))
    data_k.sort(key=lambda d: T.strptime(d['İE Açılma Tarihi'], '%d.%m.%Y %H:%M:%S'), reverse=True)
    for d in data_k:
        d.setdefault('Kalan akü süresi', '0')
        d['Akü bitiş süresi'] = d['Son Clear Zamanı']
        ws_d.append([d.get(c) for c in DATA_KOL])
    for ws, kol in ((ws_d, DATA_KOL), (ws_s, SAYFA1_KOL)):
        baslik_bas(ws)
        si = kol.index('SÜRE') + 1
        for row in ws.iter_rows(min_row=2, min_col=si, max_col=si):
            row[0].number_format = 'hh:mm:ss'
        ws.freeze_panes = 'C2'
    wb.save(yol)
    return ws_s.max_row - 1, ws_d.max_row - 1


def referans_yaz(yol):
    wb = Workbook(); wb.remove(wb.active)

    def sheet(ad, baslik, rows):
        ws = wb.create_sheet(ad); ws.append(baslik); baslik_bas(ws, len(baslik))
        for r in rows: ws.append(r)
        for i in range(len(baslik)): ws.column_dimensions[chr(65 + i)].width = 20

    sheet('SAHA DURUMU', ['Site ID', 'İL', 'İLÇE', 'SAHA TİPİ', 'BACKUP', 'JEN BAĞLAMA DURUMU', 'JEN BAĞLANIRMI?'],
          [[s['sid'], s['il'], s['ilce'], s['saha_tipi'], s['backup_ref'], s['saha_durumu'],
            'HAYIR' if s['saha_durumu'] == 'Jen bağlanamıyor' else 'EVET'] for s in SAHALAR])
    sheet('GELİR', ['Site ID', 'TOPLAM_GELİR'], [[s['sid'], s['gelir']] for s in SAHALAR])
    sheet('SPOF', ['Site ID', 'SPOF-1'], [[s['sid'], s['spof']] for s in SAHALAR])
    sheet('SABİT JENERATÖR DURUMU', ['Site ID', 'VAR MI?'], [[s['sid'], s['sabit_jen']] for s in SAHALAR])
    from aku_parca import parca_tanimlari
    aku = []
    for s in SAHALAR:
        if s['aku_tip']:
            aku += [[s['sid'], s['aku_tip'], p] for p in parca_tanimlari(s['sid'], s['aku_tip'], s['aku_adet'])]
        else:
            aku.append([s['sid'], 'Akü değil', ''])
    sheet('AKÜ BİLGİSİ', ['Saha Kodu', 'TİP', 'PARÇA TANIMI'], aku)
    wb['AKÜ BİLGİSİ'].column_dimensions['C'].width = 52
    sheet('SAHA BİLGİLERİ', ['SITE_ID', 'CITY', 'COUNTY'], [[s['sid'], s['il'], s['ilce']] for s in SAHALAR])
    sheet('CLUSTER DAĞILIM', ['ILCE', 'Cluster_Yeni'], [[k, v] for k, v in A_CLUSTER.items()])
    wb.save(yol)


# ================================================================== v3: KAYIP (data lost) KATMANI
KAYIP, ETKI_YUZDE = {}, {}            # (gun, sid, '3G'|'4G') -> MB / cluster içi %
CL_TOPLAM = defaultdict(float)  # (gun, avb_cluster, nt) -> cluster toplam kayıp MB
OLAY_GUN = defaultdict(list)    # (gun, avb_cluster) -> [(saat, olay)]  (AVB etki detayı için)
AVB_OLCEK = 30                  # cluster'da izlenmeyen sahalar dahil toplam trafik çarpanı


def saat_profili(saat):
    return 0.35 if saat < 6 else (1.25 if 18 <= saat <= 23 else 1.0)


def kayip_hesapla(olaylar, gunler, rnd):
    """Olaylardan site-gün bazında 3G/LTE data lost (MB) ve cluster etki % üretir.
    Arka plan: her gün her cluster'da iş emri açılmamış küçük kayıplar (anlık/glitch)."""
    for e in olaylar:
        s = e['saha']; f = 0.3 if e['cell'] == 'SEKTÖR' else 1.0
        for gun, pb, pbit in gun_parca_olay(e):
            h = (pbit - pb).total_seconds() / 3600
            if h <= 0: continue
            prof = saat_profili(pb.hour) * rnd.uniform(0.75, 1.25)
            KAYIP[(gun, s['sid'], '3G')] = KAYIP.get((gun, s['sid'], '3G'), 0) + round(s['tr3'] * h / 24 * prof * f, 4)
            KAYIP[(gun, s['sid'], '4G')] = KAYIP.get((gun, s['sid'], '4G'), 0) + round(s['tr4'] * h / 24 * prof * f, 4)
            OLAY_GUN[(gun, s['avb'])].append((h, e))
    for gun in gunler:
        for c in AVB_CLUSTERLAR:
            aday = [x for x in SAHALAR if x['avb'] == c and (gun, x['sid'], '3G') not in KAYIP]
            for x in rnd.sample(aday, min(len(aday), rnd.randint(8, 25))):
                # iş emri açılmamış kısa kesinti / anlık kayıplar (log-normal: çoğu küçük, bazen büyük)
                KAYIP[(gun, x['sid'], '3G')] = round(min(x['tr3'] * 0.2, rnd.lognormvariate(math.log(25), 1.4)), 4)
                KAYIP[(gun, x['sid'], '4G')] = round(min(x['tr4'] * 0.2, rnd.lognormvariate(math.log(900), 1.4)), 4)
    for (gun, sid, nt), v in KAYIP.items():
        CL_TOPLAM[(gun, SID[sid]['avb'], nt)] += v
    for (gun, sid, nt), v in KAYIP.items():
        t = CL_TOPLAM[(gun, SID[sid]['avb'], nt)]
        ETKI_YUZDE[(gun, sid, nt)] = round(v / t * 100, 1) if t else 0.0


def gun_parca_olay(e):
    return gun_parcala(e['bas'], e['bit'])


def cluster_trafik(c, nt):
    return sum(x['tr3' if nt == '3G' else 'tr4'] for x in SAHALAR if x['avb'] == c) * AVB_OLCEK


AVBSERI = {}  # (gun, cluster) -> (v2g3g, v4g)


def avb_seri_hesapla(gunler, rnd):
    for g in gunler:
        for c in AVB_CLUSTERLAR:
            v2 = 100 - CL_TOPLAM.get((g, c, '3G'), 0) / cluster_trafik(c, '3G') * 100 - abs(rnd.gauss(0, 0.006))
            v4 = 100 - CL_TOPLAM.get((g, c, '4G'), 0) / cluster_trafik(c, '4G') * 100 - abs(rnd.gauss(0, 0.005))
            AVBSERI[(g, c)] = (round(max(v2, 95), 3), round(max(v4, 95), 3))


def pct(vals, p):
    v = sorted(vals); k = (len(v) - 1) * p; f = math.floor(k)
    return round(v[f] + (v[min(f + 1, len(v) - 1)] - v[f]) * (k - f), 3)


def hedefler(gunler):
    h = {}
    for c in AVB_CLUSTERLAR:
        a2 = [AVBSERI[(g, c)][0] for g in gunler]; a4 = [AVBSERI[(g, c)][1] for g in gunler]
        h[c] = (pct(a2, .25), pct(a2, .5), pct(a4, .25), pct(a4, .5))
    return h


# Yapay puan kuralı (gerçek şirket değerlerinden bağımsız): H2 tutarsa 0,15, sadece H1 tutarsa 0,10.
PUAN_H2, PUAN_H1 = 0.15, 0.10
CARPAN_H1, CARPAN_H2 = 0.10, 0.05   # cluster puanı = H1 gün x 0,10 + H2 gün x 0,05 (H2 günü toplam 0,15)


def puan(v, h1, h2):
    return PUAN_H2 if v >= h2 else (PUAN_H1 if v >= h1 else 0)


def avb_yaz(ws, olaylar, bas_gun, son_gun):
    gunler = [bas_gun + TD(days=i) for i in range((son_gun - bas_gun).days + 1)]
    hedef = hedefler(gunler)
    for _ in range(4):
        ws.append([None])
    ws.append(['Günlük Kazanılan puan', 'DATETIME', 'CLUSTER', '2G3G Traffic Availability', '2G&3G HEDEF1(P25)',
               '2G&3GHEDEF2(P50)', 'Averaj', 'Etki Detayı', 'DATETIME2', 'CLUSTER3', 'LTE Traffic Availability',
               '4G HEDEF1(P25)', '4G HEDEF2(P50)', 'Averaj4', 'Günlük Kazanılan puan'])
    for c in ws[5][:15]:
        c.font = BASLIK_FONT; c.fill = BASLIK_FILL
    for g in gunler:
        for c in AVB_CLUSTERLAR:
            v2, v4 = AVBSERI[(g, c)]; h = hedef[c]
            p2, p4 = puan(v2, h[0], h[1]), puan(v4, h[2], h[3])
            detay = None
            if (p2 == 0 or p4 == 0) and OLAY_GUN.get((g, c)):
                parca = []
                for hh, e in sorted(OLAY_GUN[(g, c)], key=lambda x: -ETKI_YUZDE.get((g, x[1]['saha']['sid'], '3G'), 0))[:3]:
                    sid = e['saha']['sid']
                    parca.append(f"{reason(e['prob'], e['saha']['gelir'], e['saha']['spof'])} kaynaklı {sid} "
                                 f"3G %{str(ETKI_YUZDE.get((g, sid, '3G'), 0)).replace('.', ',')}")
                detay = f"{c}- " + ' | '.join(parca)
            ts = T.combine(g, dt.time())
            ws.append([p2, ts, c, v2, h[0], h[1], None, detay, ts, c, v4, h[2], h[3], None, p4])
    for row in ws.iter_rows(min_row=6):
        row[1].number_format = row[8].number_format = 'mm-dd-yy'
        row[3].number_format = row[10].number_format = '0.000'
    for col, w in {'A': 10, 'B': 11, 'C': 8, 'D': 12, 'H': 60, 'I': 11, 'K': 12, 'O': 10}.items():
        ws.column_dimensions[col].width = w


def cluster_kayip_yaz(yol, gunler, rnd):
    """Gerçek 'CLUSTER_BAZLI_TRAFIK_KAYIP' formatı: 2G3G ve LTE sheetleri, her gün TÜM sahalar."""
    wb = Workbook(); wb.remove(wb.active)
    w3 = wb.create_sheet('2G3G'); w4 = wb.create_sheet('LTE')
    w3.append(['TARIH', 'CPSUBREGION', 'IL', 'ILCE', 'NT', 'CLUSTER', 'SITEID', 'DATA_LOST_TRAFFIC', 'CLUSTER_ETKI_%'])
    w4.append(['TARIH', 'CPSUBREGION', 'IL', 'ILCE', 'NT', 'CLUSTER', 'SITEID', 'DATA_LOST_TRAFFIC', 'CLUSTER_ETKI_%'])
    baslik_bas(w3, 9); baslik_bas(w4, 9)
    tekrar = defaultdict(int)
    for g in gunler:
        bolge_top = sum(CL_TOPLAM.get((g, c, '4G'), 0) for c in AVB_CLUSTERLAR)
        for s in sorted(SAHALAR, key=lambda x: (x['avb'], x['sid'])):
            ts = T.combine(g, dt.time())
            l3 = KAYIP.get((g, s['sid'], '3G'), 0.0); l4 = KAYIP.get((g, s['sid'], '4G'), 0.0)
            if l4 > 0: tekrar[s['sid']] += 1
            w3.append([ts, BOLGE, s['il'], s['ilce'], '2G-3G', s['avb'], s['sid'], round(l3, 4), ETKI_YUZDE.get((g, s['sid'], '3G'), 0.0)])
            med = round(s['tr4'] * rnd.uniform(0.9, 1.1), 4)
            dta = round(100 - l4 / (med + l4) * 100, 4) if l4 else 100
            ses = round(s['ses'] * rnd.uniform(0.9, 1.1), 4)
            vlost = round(ses * (100 - dta) / 100, 4)
            vta = round(100 - vlost / (ses + vlost) * 100, 4) if vlost else 100
            # LTE sheeti 2G3G ile aynı kolonlarda (sade). Yukarıdaki med/ses rnd çağrıları,
            # sonraki dosyaların (KPI vb.) rastgele dizisi değişmesin diye korunuyor.
            w4.append([ts, BOLGE, s['il'], s['ilce'], 'LTE', s['avb'], s['sid'], round(l4, 4),
                       ETKI_YUZDE.get((g, s['sid'], '4G'), 0.0)])
    for ws in (w3, w4):
        for row in ws.iter_rows(min_row=2, max_col=1):
            row[0].number_format = 'yyyy-mm-dd'
        ws.freeze_panes = 'A2'
    wb.save(yol)


# ------------------------------------------------------------------ AVB raporu (Ham_Data / özetler) ve KPI
DIGER_BOLGELER = {f'BOLGE-{i}': [f'B{i}_{k}' for k in range(1, n + 1)] for i, n in [(2, 4), (3, 6), (4, 3), (5, 5), (6, 4)]}
KATSAYI = {'A_1': 4, 'A_2': 3, 'İL-B': 3, 'İL-C': 2, 'İL-D': 2}  # yapay cluster katsayıları


def avb_raporu_yaz(yol, gunler, rnd, rapor_son=None, hedef_gunler=None, onceki_ham=None):
    """onceki_ham: ay başından beri olan Ham_Data (günlük rapor için); hedef_gunler: hedeflerin
    (P25/P50) hesaplandığı yıl günleri. İkisi de verilmezse eski davranış aynen korunur."""
    ham = []
    hedef = hedefler(hedef_gunler or gunler)
    for g in gunler:
        for c in AVB_CLUSTERLAR:
            for net, v, h1, h2, nt in (('2G-3G', AVBSERI[(g, c)][0], hedef[c][0], hedef[c][1], '3G'),
                                       ('LTE', AVBSERI[(g, c)][1], hedef[c][2], hedef[c][3], '4G')):
                ham.append(dict(t=g, b=BOLGE, c=c, n=net, v=v, h1=h1, h2=h2, k=KATSAYI[c],
                                dl=round(CL_TOPLAM.get((g, c, nt), 0), 4), md=round(cluster_trafik(c, nt), 4)))
        for b, cl in DIGER_BOLGELER.items():
            for c in cl:
                rr = random.Random(hash((b, c)) & 0xffff)
                hh = {'2G-3G': (round(99.94 + rr.uniform(-.01, .01), 3), round(99.965 + rr.uniform(-.008, .008), 3)),
                      'LTE': (round(99.96 + rr.uniform(-.01, .01), 3), round(99.98 + rr.uniform(-.005, .005), 3))}
                for net in ('2G-3G', 'LTE'):
                    v = round(100 - abs(rnd.gauss(0, 0.03)) - (rnd.random() < 0.06) * rnd.uniform(0.1, 0.8), 3)
                    md = rr.uniform(4e6, 1.2e7) if net == 'LTE' else rr.uniform(1e5, 6e5)
                    ham.append(dict(t=g, b=b, c=c, n=net, v=v, h1=hh[net][0], h2=hh[net][1], k=rr.choice([1, 2, 3, 4]),
                                    dl=round((100 - v) / 100 * md, 4), md=round(md, 4)))
    rows = []
    for r in ham:
        rows.append({'TARİH': pd.Timestamp(r['t']), 'AY': r['t'].month, 'BOLGE': r['b'], 'Cluster': r['c'], 'NETWORK': r['n'],
                     'VOICE_LOST_TRAFFIC': round(r['dl'] / 900, 4), 'MEDIAN_VOICE_TRAFF_ERL': round(r['md'] / 180, 4),
                     'DATA_LOST_TRAFFIC': r['dl'], 'MEDIAN_DATA_TRAFFIC_MB': r['md'], 'TRAFFIC_AVB': r['v'],
                     'HEDEF_1': r['h1'], 'HEDEF_2': r['h2'], 'Cluster Katsayısı': r['k'], 'HEDEF_1_CARPAN': CARPAN_H1,
                     'HEDEF_2_CARPAN': CARPAN_H2, 'Hedef_1 Gerçekleşme': int(r['v'] >= r['h1']),
                     'Hedef_2 Gerçekleşme': int(r['v'] >= r['h2']), 'GUNLUK_KAZANILAN_PUAN': puan(r['v'], r['h1'], r['h2'])})
    ham_df = pd.DataFrame(rows)
    if onceki_ham is not None:
        # Diğer bölgelerin hedef/katsayısı önceki günlerle aynı kalsın
        ref = onceki_ham.drop_duplicates(['Cluster', 'NETWORK']).set_index(['Cluster', 'NETWORK'])
        for i, r in ham_df.iterrows():
            k = (r['Cluster'], r['NETWORK'])
            if k in ref.index and r['BOLGE'] != BOLGE:
                h1, h2 = ref.at[k, 'HEDEF_1'], ref.at[k, 'HEDEF_2']
                ham_df.loc[i, ['HEDEF_1', 'HEDEF_2', 'Cluster Katsayısı']] = [h1, h2, ref.at[k, 'Cluster Katsayısı']]
                ham_df.loc[i, ['Hedef_1 Gerçekleşme', 'Hedef_2 Gerçekleşme', 'GUNLUK_KAZANILAN_PUAN']] = [
                    int(r['TRAFFIC_AVB'] >= h1), int(r['TRAFFIC_AVB'] >= h2), puan(r['TRAFFIC_AVB'], h1, h2)]
        ham_df = pd.concat([onceki_ham, ham_df], ignore_index=True)
    cl_rows, bo_rows = [], []
    for (yy, ay), aydf in ham_df.groupby([ham_df['TARİH'].dt.year, ham_df['TARİH'].dt.month]):
        son = aydf['TARİH'].max().date()
        rt = (son + TD(days=1)).strftime('%d-%m-%Y')   # sistem 1 gün geri kaydırır
        cls = []
        for (b, c, n), g in aydf.groupby(['BOLGE', 'Cluster', 'NETWORK'], sort=False):
            k = int(g['Cluster Katsayısı'].iloc[0]); gun = len(g)
            h1, h2 = int(g['Hedef_1 Gerçekleşme'].sum()), int(g['Hedef_2 Gerçekleşme'].sum())
            p = round(h1 * CARPAN_H1 + h2 * CARPAN_H2, 2)
            cls.append({'RAPOR_TARIHI': rt, 'BOLGE': b, 'Cluster': c, 'NETWORK': n, 'Cluster_Katsayısı': k, 'Toplam_Gün': gun,
                        'Hedef_1_Gerceklesme_Gün': h1, 'Hedef_2_Gerceklesme_Gün': h2, 'HEDEF_1_CARPAN': CARPAN_H1,
                        'HEDEF_2_CARPAN': CARPAN_H2, 'Cluster_Gerçekleşen_Puan': p, 'Cluster_Ağırlıklı_Puan': round(p * k, 2),
                        'Hedef_1 Başarı %': f'{round(h1 / gun * 100)}.0%', 'Hedef_2 Başarı %': f'{round(h2 / gun * 100)}.0%'})
        cdf = pd.DataFrame(cls); cl_rows += cls
        for (b, n), g in cdf.groupby(['BOLGE', 'NETWORK'], sort=False):
            kat, cg = g['Cluster_Katsayısı'].sum(), g['Toplam_Gün'].sum()
            h1, h2, ap = g['Hedef_1_Gerceklesme_Gün'].sum(), g['Hedef_2_Gerceklesme_Gün'].sum(), g['Cluster_Ağırlıklı_Puan'].sum()
            bo_rows.append({'RAPOR_TARIHI': rt, 'BOLGE': b, 'NETWORK': n, 'Toplam_Cluster_Sayısı': len(g),
                            'Toplam_Cluster_Katsayısı': int(kat), 'Toplam_Cluster_x_Gün': int(cg),
                            'Hedef_1_Gerceklesme_Gün': int(h1), 'Hedef_2_Gerceklesme_Gün': int(h2),
                            'Toplam_Ağırlıklı_Puan': round(ap, 2), 'Aylık_Final_Puan': round(ap / kat, 2),
                            'Hedef_1 Başarı %': f'{round(h1 / cg * 100)}.0%', 'Hedef_2 Başarı %': f'{round(h2 / cg * 100)}.0%'})
    acik = pd.DataFrame([
        ['Ham_Data', 'TRAFFIC_AVB', 'İlgili clustera ait gerçekleşen trafik availability (YAPAY VERİ)'],
        ['Ham_Data', 'HEDEF_1', 'Cluster birinci kademe hedef (yıllık P25)'],
        ['Ham_Data', 'HEDEF_2', 'Cluster ikinci kademe hedef (yıllık P50)'],
        ['Ham_Data', 'DATA_LOST_TRAFFIC', 'Cluster günlük kaybedilen veri trafiği (MB)'],
        ['Ham_Data', 'GUNLUK_KAZANILAN_PUAN', '>=HEDEF_2: 0,15 | >=HEDEF_1: 0,10 | altı: 0 (yapay kural)'],
        ['Cluster_Bazlı_Özet', 'Cluster_Gerçekleşen_Puan', 'H1 gün x 0,10 + H2 gün x 0,05 (yapay kural)'],
        ['Bölge_Bazlı_Özet', 'Aylık_Final_Puan', 'Toplam ağırlıklı puan / toplam katsayı'],
    ], columns=['Sekme_Adı', 'Kolon Adı', 'Açıklama'])
    with pd.ExcelWriter(yol, engine='openpyxl') as w:
        pd.DataFrame(bo_rows).to_excel(w, sheet_name='Bölge_Bazlı_Özet', index=False)
        pd.DataFrame(cl_rows).to_excel(w, sheet_name='Cluster_Bazlı_Özet', index=False)
        ham_df.to_excel(w, sheet_name='Ham_Data', index=False)
        acik.to_excel(w, sheet_name='Açıklama', index=False)
    return len(ham_df)


def tr_sayi(v, ondalik, rnd):
    """Gerçek KPI dosyasındaki gibi: çoğunlukla '99,973' virgüllü metin, bazen noktası düşmüş tam sayı (99973)."""
    if v is None: return None
    if rnd.random() < 0.15:
        return int(round(v * 10 ** ondalik))
    return f"{v:.{ondalik}f}".rstrip('0').rstrip(',').replace('.', ',')


def kpi_yaz(yol, son_gun, rnd):
    yillar = [2024, 2025, 2026]
    tr_top3 = sum(cluster_trafik(c, '3G') for c in AVB_CLUSTERLAR)
    tr_top4 = sum(cluster_trafik(c, '4G') for c in AVB_CLUSTERLAR)

    def bolge_avb(t, i):
        k = AVBSERI.get((t, AVB_CLUSTERLAR[0]))
        if k is None: return None
        trf = [cluster_trafik(c, '3G' if i == 0 else '4G') for c in AVB_CLUSTERLAR]
        return sum(AVBSERI[(t, c)][i] * w for c, w in zip(AVB_CLUSTERLAR, trf)) / sum(trf)

    buyume = {2024: 0.85, 2025: 1.0, 2026: 1.12}
    M = [  # (grup başlığı, ondalık, üretici(t, yil), referans=None -> yapay verinin 2025 medyanı)
        ('KPI-2G SES TRAFIK', 2, lambda t, y: 34 * (1.08 - 0.08 * (y - 2024)), None),
        ('KPI-3G SES TRAFIK', 2, lambda t, y: 190 * (1.1 - 0.1 * (y - 2024)), None),
        ('KPI-4.5G SES TRAFIK', 2, lambda t, y: 330 * buyume[y], None),
        ('2G DATA VOLUME TB (DT)', 3, lambda t, y: 0.12 * (1.2 - 0.2 * (y - 2024)), None),
        ('3G DATA VOLUME TB (DT)', 2, lambda t, y: 60 * (1.1 - 0.1 * (y - 2024)), None),
        ('LTE DATA VOLUME TB (DT)', 2, lambda t, y: 820 * buyume[y], None),
        ('CQI-2G3G AVG. ACCESSIBILITY', 3, lambda t, y: 99.6 + rnd.uniform(-0.05, 0.05), None),
        ('CQI-4.5G DL THROUGHPUT(MBPS)', 2, lambda t, y: 82 * buyume[y], None),
        ('KPI-2G DROP', 3, lambda t, y: 0.95 + rnd.uniform(-0.1, 0.1), None),
        ('KPI-3G DROP', 3, lambda t, y: 0.29 + rnd.uniform(-0.03, 0.03), None),
        ('KPI-2G3G DROP', 3, lambda t, y: 0.36 + max(0, 99.97 - (bolge_avb(t, 0) or 99.97)) * 0.5 + rnd.uniform(-0.02, 0.02), None),
        ('KPI-ERAB_DROP', 3, lambda t, y: 0.11 + max(0, 99.98 - (bolge_avb(t, 1) or 99.98)) * 0.3 + rnd.uniform(-0.01, 0.01), None),
        ('KPI-GENEL 2G3G TRAFFIC AVAILABILITY', 3, lambda t, y: bolge_avb(t, 0), None),
        ('KPI-2G3G DATA TRAFFIC AVAILABILITY', 3, lambda t, y: (bolge_avb(t, 0) or 0) + rnd.uniform(0, 0.005) or None, None),
        ('KPI-4.5G DATA TRAFFIC AVAILABILITY', 3, lambda t, y: bolge_avb(t, 1), None),
        ('KPI GENEL LTE TRAFFIC AVAILABILITY', 3, lambda t, y: bolge_avb(t, 1), None),
        ('KPI-VOLTE DROP', 3, lambda t, y: 0.3 + rnd.uniform(-0.05, 0.05), None),
        ('KPI-VOLTE ACCESSIBILITY', 3, lambda t, y: 99.97 + rnd.uniform(-0.01, 0.01), None),
    ]
    wb = Workbook(); ws = wb.active; ws.title = 'BOLGE-1_KPI'
    r1, r2 = [BOLGE], ['DATETIME']
    for ad, *_ in M:
        r1 += [ad, None, None, None, None]; r2 += yillar + ['YTD', 'Referans']
    ws.append(r1); ws.append(r2)
    for c in ws[1] + ws[2]:
        c.font = Font(bold=True); c.alignment = Alignment(horizontal='center', wrap_text=True)
    ytd_vals = defaultdict(list); ref_vals = defaultdict(list); satirlar = []
    g = D(2024, 1, 1)
    while g.year == 2024:   # artık yıl: 29.02 dahil 366 satır (gün.ay.yıl, yıl kolon başlığından okunur)
        satir = [f"{g.day}.{g.month:02d}.{g.year}"]
        for ad, ond, f, ref in M:
            for y in yillar:
                try:
                    t = g.replace(year=y)
                except ValueError:
                    satir.append(None); continue
                if t > son_gun or (y == 2024 and False):
                    satir.append(None); continue
                v = f(t, y)
                if v is not None and 'TRAFFIC' not in ad and 'ACCESS' not in ad and 'DROP' not in ad:
                    v = v * (0.93 if t.weekday() >= 5 else 1.0) * (1 + 0.07 * math.sin((t.timetuple().tm_yday - 200) / 365 * 2 * math.pi)) * rnd.uniform(0.96, 1.04)
                if v is not None and y == 2026: ytd_vals[ad].append(v)
                if v is not None and y == 2025: ref_vals[ad].append(v)
                satir.append(tr_sayi(v, ond, rnd) if v is not None else None)
            satir += [None, None]
        satirlar.append(satir)
        g += TD(days=1)
    for i, (ad, ond, f, ref) in enumerate(M):  # YTD ve Referans her satırda tekrar (gerçek dosyadaki gibi)
        vals = sorted(ytd_vals[ad]); ytd = vals[len(vals) // 2] if vals else None
        for satir in satirlar:
            satir[1 + i * 5 + 3] = tr_sayi(ytd, ond, rnd) if ytd is not None else None
            rv = sorted(ref_vals[ad]); ref_yapay = rv[len(rv) // 2] if rv else 0.0
            satir[1 + i * 5 + 4] = tr_sayi(ref_yapay, ond, rnd)  # referans = yapay verinin 2025 medyanı
    for satir in satirlar:
        ws.append(satir)
    col = 2
    for _ in M:
        ws.merge_cells(start_row=1, start_column=col, end_row=1, end_column=col + 4); col += 5
    ws.column_dimensions['A'].width = 12; ws.freeze_panes = 'B3'
    wb.save(yol)


# ------------------------------------------------------------------ ana akış
if __name__ == '__main__':
    import pandas as pd  # noqa
    os.makedirs(OUT, exist_ok=True)
    rnd = random.Random(2028)
    YILLAR = {2024: (D(2024, 1, 1), D(2024, 12, 31)), 2025: (D(2025, 1, 1), D(2025, 12, 31)), 2026: (D(2026, 1, 1), D(2026, 12, 8))}
    GUNLUK = [D(2026, 12, 9), D(2026, 12, 10), D(2026, 12, 11)]
    MAX_SATIR = 2600  # yıllık revize satırı hedefi ~2000-2600 (350 saha)

    def mains_ek_uret(olaylar, oran, gunler=()):
        ek = []
        for g in gunler:
            for il in ILLER:
                if random.random() < 0.35:
                    for s in random.sample([x for x in SAHALAR if x['il'] == il], random.randint(3, 10)):
                        ek.append(mains_only(s, g))
        for e in olaylar:
            if e['mains'] and random.random() < oran:
                aday = [s for s in SAHALAR if s['il'] == e['saha']['il'] and s is not e['saha']]
                for s in random.sample(aday, random.randint(1, 3)):
                    ek.append(mains_only(s, e['bas'].date()))
        return ek

    tum_olay, yil_veri = [], {}
    for yil, (b, s_) in YILLAR.items():
        gunler = [b + TD(days=i) for i in range((s_ - b).days + 1)]
        olaylar = yil_olaylari(yil, b, s_, {2024: 2150, 2025: 2350, 2026: 2250}[yil])
        while sum(len(gun_parcala(e['bas'], e['bit'])) for e in olaylar) > MAX_SATIR:
            olaylar.pop()
        yil_veri[yil] = (olaylar, gunler); tum_olay += olaylar
    gunluk_olay = {g: [olay_uret(s, g) for s in random.sample(SAHALAR, random.randint(25, 35))] for g in GUNLUK}
    tum_gun = [g for _, (o, gl) in yil_veri.items() for g in gl] + GUNLUK
    kayip_hesapla(tum_olay + [e for v in gunluk_olay.values() for e in v], tum_gun, rnd)
    avb_seri_hesapla(tum_gun, rnd)

    for yil, (olaylar, gunler) in yil_veri.items():
        me = mains_ek_uret(olaylar, 0.6, gunler)
        rows = revize_yaz(f'{OUT}/revize_{yil}.xlsx', olaylar, me, gunler[0], gunler[-1])
        n_avb = avb_raporu_yaz(f'{OUT}/AVB_RAPORU_{yil}.xlsx', gunler + (GUNLUK if yil == 2026 else []), rnd)
        print(f'revize_{yil}: Tüm Kesintiler={len(rows)} | AVB Ham_Data={n_avb}')
    for g, ol in gunluk_olay.items():
        me = mains_ek_uret(ol, 0.5)
        n_s, n_d = gunluk_yaz(f'{OUT}/data_{g.isoformat()}.xlsx', ol, me, g, random.randint(10, 18))
        cluster_kayip_yaz(f'{OUT}/cluster_kayip_{g.isoformat()}.xlsx', [g], rnd)
        print(f'data_{g}: Sayfa1={n_s} Data={n_d}')
    son30 = [D(2026, 12, 8) - TD(days=i) for i in range(29, -1, -1)]
    cluster_kayip_yaz(f'{OUT}/cluster_kayip_gecmis_2026-11-09_2026-12-08.xlsx', son30, rnd)
    kpi_yaz(f'{OUT}/kpi_bolge_BOLGE-1.xlsx', D(2026, 12, 11), rnd)
    referans_yaz(f'{OUT}/referans.xlsx')
    print('zayıf akü:', [s['sid'] for s in ZAYIF_AKU], '| sıcaklık:', [s['sid'] for s in SICAK])

    # Ek günlük örnekler (ör. EK_GUNLER=2026-12-12,2026-12-13). Yukarıdaki tüm dosyalar
    # yazıldıktan SONRA üretilir; böylece mevcut dosyaların rastgele dizisi değişmez.
    ek = [D.fromisoformat(x.strip()) for x in os.environ.get('EK_GUNLER', '').split(',') if x.strip()]
    if ek:
        rnd_ek = random.Random(3000 + len(ek))
        ek_olay = {g: [olay_uret(s, g) for s in random.sample(SAHALAR, random.randint(25, 35))] for g in ek}
        eski_anahtar = set(KAYIP)
        kayip_hesapla([e for v in ek_olay.values() for e in v], ek, rnd_ek)
        # kayip_hesapla CL_TOPLAM'ı tüm anahtarlar için toplar; ek günler dışındaki tekrar toplamalar
        # önceki günlere aittir ve o dosyalar zaten yazıldı. Ek günlerin cluster toplamı / etki % yeniden:
        for k in [k for k in CL_TOPLAM if k[0] in ek]:
            CL_TOPLAM[k] = 0.0
        for (g, sid, nt), v in KAYIP.items():
            if g in ek:
                CL_TOPLAM[(g, SID[sid]['avb'], nt)] += v
        for (g, sid, nt), v in KAYIP.items():
            if g in ek:
                t = CL_TOPLAM[(g, SID[sid]['avb'], nt)]
                ETKI_YUZDE[(g, sid, nt)] = round(v / t * 100, 1) if t else 0.0
        for g, ol in ek_olay.items():
            me = mains_ek_uret(ol, 0.5)
            n_s, n_d = gunluk_yaz(f'{OUT}/data_{g.isoformat()}.xlsx', ol, me, g, random.randint(10, 18))
            cluster_kayip_yaz(f'{OUT}/cluster_kayip_{g.isoformat()}.xlsx', [g], rnd_ek)
            print(f'EK data_{g}: Sayfa1={n_s} Data={n_d}')
        # Günlük AVB raporu: ay başından o güne kadar (gerçek işleyişteki gibi ay içi kümülatif)
        avb_seri_hesapla(ek, rnd_ek)
        yil_gunleri = [D(2026, 1, 1) + TD(days=i) for i in range((D(2026, 12, 8) - D(2026, 1, 1)).days + 1)] + GUNLUK
        # Sisteme yüklenmiş yıllık AVB (repodaki ornek_veri/avb) esas alınır; diğer bölge satırları
        # hash tabanlı üretildiği için her çalıştırmada farklı çıkabilir, birebir aynı kalsın diye.
        _repo_avb = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ornek_veri', 'avb', 'AVB_RAPORU_2026.xlsx')
        onceki = pd.read_excel(_repo_avb if os.path.exists(_repo_avb) else f'{OUT}/AVB_RAPORU_2026.xlsx', sheet_name='Ham_Data')
        for g in sorted(ek):
            ay = onceki[(onceki['TARİH'].dt.year == g.year) & (onceki['TARİH'].dt.month == g.month) & (onceki['TARİH'].dt.date < g)]
            avb_raporu_yaz(f'{OUT}/AVB_RAPORU_{g.isoformat()}.xlsx', [g], rnd_ek, hedef_gunler=yil_gunleri, onceki_ham=ay)
            onceki = pd.concat([onceki, pd.read_excel(f'{OUT}/AVB_RAPORU_{g.isoformat()}.xlsx', sheet_name='Ham_Data')
                                .loc[lambda x: x['TARİH'].dt.date == g]], ignore_index=True)
            print(f'EK AVB_RAPORU_{g}')
