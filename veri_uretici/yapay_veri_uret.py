"""Proje 2 - Yapay veri üreteci v2.
Gerçek dosya formatlarını (data.xlsx: Data+Sayfa1, revize.xlsx: 7 sheet) birebir taklit eder.
Türetilmiş kolonlar Proje 1 (excel_motor.sayfa1_oku / export_motor) mantığıyla hesaplanır.
Tüm saha/il/ilçe/kurum isimleri anonim ve rastgeledir. seed=2026 -> tekrarlanabilir."""
import random, string, datetime as dt, os, math
from collections import defaultdict, Counter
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


SAHALAR, _ids = [], set()
for il, ilceler in ILLER.items():
    for _ in range({'İL-A': 24, 'İL-B': 14, 'İL-C': 13, 'İL-D': 9}[il]):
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
ZAYIF_AKU = random.sample([s for s in SAHALAR if s['aku_tip']], 6)
SICAK = random.sample([s for s in SAHALAR if s not in ZAYIF_AKU], 5)
for s in ZAYIF_AKU:
    s['backup_ref'] = '<1 saat'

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
    ('ELEKTRIK KESINTISI.', ['ENERJİ', 'ENERJİ', 'GİRİŞ SORUNU-ENERJİ', 'SMALLCELL ENERJİ', 'SHARING-ENERJİ', 'TEPKİLİ', 'HW-ENERJİ'], ['-'], 34, 'ENERJI'),
    ('GEÇİŞ NOKTASI ELEKTRIK KESINTISI', ['ENERJİ'], ['-'], 2, 'ENERJI'),
    ('HW RRU', ['HW', 'GİRİŞ SORUNU-HW', 'SW', 'OPERASYONEL HATA'], ['RRU'], 10, 'LTE VENDOR-A'),
    ('HW BASEBAND', ['HW', 'GİRİŞ SORUNU-HW', 'SW'], ['BASEBAND'], 4, 'LTE VENDOR-A'),
    ('HW SFP', ['HW', 'OPERASYONEL HATA'], ['SFP', 'RRU-SFP'], 3, 'LTE VENDOR-A'),
    ('HW DUG', ['HW'], ['DUG'], 1, 'NODEB VENDOR-A'),
    ('TRANSMİSYON', ['GÖRÜŞ KAYBI', 'GÖRÜŞ KAYBI', 'HW-TN', 'TR', 'TR GEÇİŞ'], ['-', 'MMU', 'RADYO', 'TN'], 10, 'TRANSMISYON'),
    ('SICAKLIK', ['SICAKLIK', 'GİRİŞ SORUNU-SICAKLIK'], ['-'], 6, 'BTS EXTERNAL'),
    ('PLANLI CALISMA', ['PLANLI CALISMA', '5G PLANLI', 'UPGRADE'], ['-'], 4, 'PLANLI CALISMA'),
    ('FİBER KESİNTİ', ['FİBER'], ['-'], 5, 'TRANSMISYON'),
    ('SW Error', ['SW', 'LİSANS ARIZA', 'BİLİNMİYOR'], ['-'], 4, 'LTE VENDOR-A'),
    ('HIRSIZLIK', ['HIRSIZLIK'], ['-'], 1, 'BTS EXTERNAL'),
    ('DOĞAL AFET', ['DOĞAL AFET', 'HASAR'], ['-'], 1, 'BTS EXTERNAL'),
]
TIP = {t[0]: t for t in TIPLER}
NOTLAR = {
    'ELEKTRIK': ['ŞEBEKE ENERJİSİ KESİK, AKÜ GRUBU TÜKENDİ.', 'DAĞITIM ŞİRKETİ ARIZASI, ENERJİ GELİNCE SAHA DÜZELDİ.',
                 'BÖLGESEL ELEKTRİK KESİNTİSİ YAŞANMIŞTIR.', 'MOBİL JENERATÖR BAĞLANDI.'],
    'HW': ['ARIZALI KART DEĞİŞTİRİLMİŞTİR.', 'RRU RESTART EDİLMİŞTİR.', 'SFP DEĞİŞİMİ YAPILMIŞTIR.'],
    'TRANSMİSYON': ['LİNK HİZALAMASI YAPILDI.', 'GÖRÜŞ KAYBI GİDERİLDİ.', 'TN KARTI DEĞİŞTİRİLDİ.'],
    'SICAKLIK': ['KLİMA ARIZALI, YÜKSEK SICAKLIK.', 'KLİMA GAZ DOLUMU YAPILDI.', 'FAN DEĞİŞİMİ YAPILDI.'],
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
def olay_uret(saha, gun, prob=None, backup_dk=None, sure_dk=None, bas_saat=None):
    if prob is None:
        w = [t[3] * (2 if t[0] == 'SICAKLIK' and gun.month in (6, 7, 8) else 1)
             * (2 if t[0].startswith('ELEKTRIK') and gun.month in (1, 2, 12) else 1) for t in TIPLER]
        prob = random.choices(TIPLER, weights=w)[0][0]
    _, koklar, ekipler, _, sinif = TIP[prob]
    kok = random.choice(koklar)
    if saha['saha_tipi'] == 'Smallcell' and prob.startswith('ELEKTRIK'):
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
    e = dict(saha=saha, prob=prob, kok=kok, sinif=sinif, ekip=random.choice(ekipler),
             cell=random.choices(['ALL', 'SEKTÖR', '4G', '2G'], weights=[70, 20, 7, 3])[0],
             bas=bas, bit=bit, tek=tek_kayit, notu=not_sec(prob), mains=None)
    if prob.endswith('ELEKTRIK KESINTISI.') or prob.startswith('GEÇİŞ'):
        if backup_dk is None:
            backup_dk = random.choice([random.randint(0, 55), random.randint(60, 120), random.randint(120, 300)])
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
    for _ in range(3):    # gece yarısını aşan kesinti (gün parçalama testi)
        ekle(random.choice(SAHALAR), random.choice(gunler[:-1]), prob='ELEKTRIK KESINTISI.',
             bas_saat=dt.time(21, random.randint(0, 59)), sure_dk=random.randint(200, 420))
    # fırtına günleri: aynı gün çok sayıda enerji kesintisi (AVB düşüşü, anomali)
    for g in random.sample([x for x in gunler if x.month in (1, 2, 11, 12)], 3):
        for s in random.sample(SAHALAR, random.randint(6, 9)):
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


def revize_satirlari(olaylar, mains_ek):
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
                data3g=e['data3g'], data4g=e['data4g'], etki3g=e['etki3g'], etki4g=e['etki4g'],
                teknoloji=e['cell'], ekipman=e['ekip'], aku=s['aku_str'], etki_kodu=etki_kodu, kok=e['kok'],
                bkp_k=bkp_k, ay=AYLAR[gun.month - 1], ust=ust, alt=alt, saha_durumu=s['saha_durumu'],
                g3=g3, m2=e['mains'], il=s['il']))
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
TK_FMT = {'B': 'dd.mm.yyyy', 'I': '[hh]:mm:ss', 'N': '[hh]:mm', 'O': '[hh]:mm', 'P': '[hh]:mm', 'Q': '[hh]:mm',
          'R': 'hh:mm;@', 'S': '[hh]:mm', 'T': '0.00', 'U': '\\₺#,##0', 'V': '0.0', 'W': '0.00%', 'AB': '0.0',
          'AC': '0.0', 'AD': '0.00', 'AE': '0.00', 'AF': '0.0'}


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
            r['etki3g'], r['etki4g'], round(r['data3g'] + r['data4g'], 1), r['teknoloji'], r['ekipman'], r['aku'],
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


def avb_yaz(ws, olaylar, bas_gun, son_gun):
    """Cluster bazlı günlük 2G3G / LTE Traffic Availability + hedefler + günlük puan."""
    etki = defaultdict(list)  # (gun, avb_cluster) -> [(saat, olay)]
    for e in olaylar:
        etki[(e['bas'].date(), e['saha']['avb'])].append(((e['bit'] - e['bas']).total_seconds() / 3600, e))
    gunler = [bas_gun + TD(days=i) for i in range((son_gun - bas_gun).days + 1)]
    seri = {}
    for g in gunler:
        for c in AVB_CLUSTERLAR:
            yuk = sum(h * (0.25 if e['cell'] == 'SEKTÖR' else 1) for h, e in etki.get((g, c), []))
            n = {'A_1': 9, 'A_2': 15, 'İL-B': 14, 'İL-C': 13, 'İL-D': 9}[c]
            v2 = 100 - yuk / (24 * n) * 100 * random.uniform(0.6, 1.0) - abs(random.gauss(0, 0.012))
            v4 = 100 - yuk / (24 * n) * 100 * random.uniform(0.4, 0.9) - abs(random.gauss(0, 0.010))
            seri[(g, c)] = (round(max(v2, 96), 3), round(max(v4, 96), 3))

    def pct(vals, p):
        v = sorted(vals); k = (len(v) - 1) * p; f = math.floor(k)
        return round(v[f] + (v[min(f + 1, len(v) - 1)] - v[f]) * (k - f), 3)

    hedef = {}
    for c in AVB_CLUSTERLAR:
        a2 = [seri[(g, c)][0] for g in gunler]; a4 = [seri[(g, c)][1] for g in gunler]
        hedef[c] = (pct(a2, .25), pct(a2, .5), pct(a4, .25), pct(a4, .5))

    def puan(v, h1, h2):
        return 0.2 if v >= h2 else (0.14 if v >= h1 else 0)

    for _ in range(4):
        ws.append([None])
    ws.append(['Günlük Kazanılan puan', 'DATETIME', 'CLUSTER', '2G3G Traffic Availability', '2G&3G HEDEF1(P25)',
               '2G&3GHEDEF2(P50)', 'Averaj', 'Etki Detayı', 'DATETIME2', 'CLUSTER3', 'LTE Traffic Availability',
               '4G HEDEF1(P25)', '4G HEDEF2(P50)', 'Averaj4', 'Günlük Kazanılan puan'])
    for c in ws[5][:15]:
        c.font = BASLIK_FONT; c.fill = BASLIK_FILL
    for g in gunler:
        for c in AVB_CLUSTERLAR:
            v2, v4 = seri[(g, c)]; h = hedef[c]
            p2, p4 = puan(v2, h[0], h[1]), puan(v4, h[2], h[3])
            detay = None
            if p2 == 0 and etki.get((g, c)):
                h_, e = max(etki[(g, c)], key=lambda x: x[0])
                detay = f"{c}- {reason(e['prob'], e['saha']['gelir'], e['saha']['spof']).title()} kaynaklı " \
                        f"{e['saha']['sid']} %{str(e['etki3g']).replace('.', ',')}"
            ts = T.combine(g, dt.time())
            ws.append([p2, ts, c, v2, h[0], h[1], None, detay, ts, c, v4, h[2], h[3], None, p4])
    for row in ws.iter_rows(min_row=6):
        row[1].number_format = row[8].number_format = 'mm-dd-yy'
        row[3].number_format = row[10].number_format = '0.000'
    for col, w in {'A': 10, 'B': 11, 'C': 8, 'D': 12, 'H': 40, 'I': 11, 'K': 12, 'O': 10}.items():
        ws.column_dimensions[col].width = w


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
    rows, top_ag = revize_satirlari(olaylar, mains_ek)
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


def cluster_kayip_yaz(yol, olaylar_gunlere):
    wb = Workbook(); wb.remove(wb.active)
    for nt in ('3G', '4G'):
        ws = wb.create_sheet(nt)
        ws.append(['TARIH', 'BOLGE', 'CLUSTER', 'SITEID', 'NT', 'DATA_LOST_TRAFFIC', 'CLUSTER_ETKI_%']); baslik_bas(ws, 7)
        for gun, ol in olaylar_gunlere:
            for e in ol:
                ws.append([T.combine(gun, dt.time()), BOLGE, e['saha']['avb'], e['saha']['sid'], nt,
                           e['data3g' if nt == '3G' else 'data4g'], e['etki3g' if nt == '3G' else 'etki4g']])
            for s in random.sample(SAHALAR, 2):  # iş emri açılmamış (yansımayan) etki
                ws.append([T.combine(gun, dt.time()), BOLGE, s['avb'], s['sid'], nt,
                           round(random.uniform(1, 20), 1), round(random.uniform(0.5, 7), 2)])
            for row in ws.iter_rows(min_row=2, max_col=1):
                row[0].number_format = 'dd.mm.yyyy'
    wb.save(yol)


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
    aku = []
    for s in SAHALAR:
        aku += [[s['sid'], s['aku_tip']]] * s['aku_adet'] if s['aku_tip'] else [[s['sid'], 'Akü değil']]
    sheet('AKÜ BİLGİSİ', ['Saha Kodu', 'TİP'], aku)
    sheet('SAHA BİLGİLERİ', ['SITE_ID', 'CITY', 'COUNTY'], [[s['sid'], s['il'], s['ilce']] for s in SAHALAR])
    sheet('CLUSTER DAĞILIM', ['ILCE', 'Cluster_Yeni'], [[k, v] for k, v in A_CLUSTER.items()])
    wb.save(yol)


# ------------------------------------------------------------------ ana akış
if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    GUNLUK = [D(2026, 12, 9), D(2026, 12, 10), D(2026, 12, 11)]

    def mains_ek_uret(olaylar, oran, gunler=()):
        ek = []
        for g in gunler:   # arka plan: kesintiye dönüşmeyen il bazlı mains alarmları
            for il in ILLER:
                if random.random() < 0.35:
                    for s in random.sample([x for x in SAHALAR if x['il'] == il], random.randint(1, 3)):
                        ek.append(mains_only(s, g))
        for e in olaylar:
            if e['mains'] and random.random() < oran:
                aday = [s for s in SAHALAR if s['il'] == e['saha']['il'] and s is not e['saha']]
                for s in random.sample(aday, random.randint(1, 3)):
                    ek.append(mains_only(s, e['bas'].date()))
        return ek

    o25 = yil_olaylari(2025, D(2025, 1, 1), D(2025, 12, 31), 205)
    m25 = mains_ek_uret(o25, 0.6, [D(2025, 1, 1) + TD(days=i) for i in range(365)])
    r25 = revize_yaz(f'{OUT}/revize_2025.xlsx', o25, m25, D(2025, 1, 1), D(2025, 12, 31))

    o26 = yil_olaylari(2026, D(2026, 1, 1), D(2026, 12, 8), 200)
    m26 = mains_ek_uret(o26, 0.6, [D(2026, 1, 1) + TD(days=i) for i in range(342)])
    r26 = revize_yaz(f'{OUT}/revize_2026.xlsx', o26, m26, D(2026, 1, 1), D(2026, 12, 8))

    gun_ozet, kayip = [], []
    for g in GUNLUK:
        ol = [olay_uret(s, g) for s in random.sample(SAHALAR, random.randint(15, 19))]
        me = mains_ek_uret(ol, 0.5)
        n_s, n_d = gunluk_yaz(f'{OUT}/data_{g.isoformat()}.xlsx', ol, me, g, random.randint(10, 18))
        gun_ozet.append((g, n_s, n_d, len(ol))); kayip.append((g, ol))
    cluster_kayip_yaz(f'{OUT}/cluster_kayip_2026-12-09_11.xlsx', kayip)
    referans_yaz(f'{OUT}/referans.xlsx')

    print('revize 2025 Tüm Kesintiler:', len(r25), '| revize 2026:', len(r26))
    for g, n_s, n_d, n_o in gun_ozet:
        print(f'data_{g}: Sayfa1={n_s} Data={n_d} olay={n_o}')
    print('zayıf akü:', [s['sid'] for s in ZAYIF_AKU], '| sıcaklık:', [s['sid'] for s in SICAK])
