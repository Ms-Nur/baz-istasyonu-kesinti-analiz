"""Proje 2 - Ek yapay veri üreteci: aylık AVB raporları + bölge KPI exceli + boş Cluster Kayıp şablonu.
BOLGE-1 değerleri revize_2025/2026.xlsx içindeki AVB sheetinden okunur (tutarlılık için);
diğer bölgeler rastgele üretilir. Kullanım: python ek_veri_uret.py <revize_klasoru> <cikti_klasoru>"""
import sys, os, random, math, datetime as dt
from collections import defaultdict
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

random.seed(2027)
REV, OUT = (sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else ('out2', 'out2')
AYLAR = ['OCAK', 'SUBAT', 'MART', 'NISAN', 'MAYIS', 'HAZIRAN', 'TEMMUZ', 'AGUSTOS', 'EYLUL', 'EKIM', 'KASIM', 'ARALIK']
DIGER_BOLGELER = {f'BOLGE-{i}': [f'B{i}_{k}' for k in range(1, n + 1)] for i, n in [(2, 4), (3, 6), (4, 3), (5, 5), (6, 4)]}
KATSAYI = 5


def revize_avb_oku(yil):
    df = pd.read_excel(f'{REV}/revize_{yil}.xlsx', sheet_name='AVB', header=4)
    df = df.rename(columns={'DATETIME': 'tarih', 'CLUSTER': 'cluster', '2G3G Traffic Availability': 'v2',
                            '2G&3G HEDEF1(P25)': 'h1_2', '2G&3GHEDEF2(P50)': 'h2_2', 'LTE Traffic Availability': 'v4',
                            '4G HEDEF1(P25)': 'h1_4', '4G HEDEF2(P50)': 'h2_4'})
    df['tarih'] = pd.to_datetime(df['tarih'])
    return df[['tarih', 'cluster', 'v2', 'h1_2', 'h2_2', 'v4', 'h1_4', 'h2_4']]


def puan(v, h1, h2):
    return 0.2 if v >= h2 else (0.14 if v >= h1 else 0.0)


def ham_satirlari(yil, ay, bolge1_df):
    """Bir ayın Ham_Data satırları (tüm bölgeler)."""
    rows = []
    b = bolge1_df[(bolge1_df['tarih'].dt.year == yil) & (bolge1_df['tarih'].dt.month == ay)]
    for _, r in b.iterrows():
        for net, v, h1, h2 in (('2G-3G', r.v2, r.h1_2, r.h2_2), ('LTE', r.v4, r.h1_4, r.h2_4)):
            rows.append(['BOLGE-1', r.cluster, r.tarih, net, v, h1, h2])
    gunler = sorted(b['tarih'].unique())
    for bolge, clusterlar in DIGER_BOLGELER.items():
        for c in clusterlar:
            rr = random.Random(hash((bolge, c)) & 0xffff)
            h = {'2G-3G': (round(99.94 + rr.uniform(-.01, .01), 3), round(99.965 + rr.uniform(-.008, .008), 3)),
                 'LTE': (round(99.96 + rr.uniform(-.01, .01), 3), round(99.98 + rr.uniform(-.005, .005), 3))}
            for g in gunler:
                for net in ('2G-3G', 'LTE'):
                    v = 100 - abs(random.gauss(0, 0.035)) - (random.random() < 0.06) * random.uniform(0.1, 0.8)
                    rows.append([bolge, c, pd.Timestamp(g), net, round(v, 3), *h[net]])
    out = []
    for bolge, c, t, net, v, h1, h2 in rows:
        p = puan(v, h1, h2)
        out.append({'TARİH': t, 'AY': t.month, 'BOLGE': bolge, 'Cluster': c, 'NETWORK': net,
                    'VOICE_LOST_TRAFFIC': round(max(0, (100 - v)) * random.uniform(30, 90), 4),
                    'MEDIAN_VOICE_TRAFF_ERL': round(random.uniform(20000, 70000), 4),
                    'DATA_LOST_TRAFFIC': round(max(0, (100 - v)) * random.uniform(2000, 9000), 4),
                    'MEDIAN_DATA_TRAFFIC_MB': round(random.uniform(5e6, 1.2e7), 1),
                    'TRAFFIC_AVB': v, 'HEDEF_1': h1, 'HEDEF_2': h2, 'Cluster Katsayısı': KATSAYI,
                    'HEDEF_1_CARPAN': 0.14, 'HEDEF_2_CARPAN': 0.06,
                    'Hedef_1 Gerçekleşme': int(v >= h1), 'Hedef_2 Gerçekleşme': int(v >= h2),
                    'GUNLUK_KAZANILAN_PUAN': p})
    return pd.DataFrame(out)


def ozetler(ham, rapor_tarihi):
    cl = []
    for (bolge, c, net), g in ham.groupby(['BOLGE', 'Cluster', 'NETWORK'], sort=False):
        n, h1, h2 = len(g), int(g['Hedef_1 Gerçekleşme'].sum()), int(g['Hedef_2 Gerçekleşme'].sum())
        p = round(h1 * 0.14 + h2 * 0.06, 2)
        cl.append({'RAPOR_TARIHI': rapor_tarihi, 'BOLGE': bolge, 'Cluster': c, 'NETWORK': net,
                   'Cluster_Katsayısı': KATSAYI, 'Toplam_Gün': n, 'Hedef_1_Gerceklesme_Gün': h1,
                   'Hedef_2_Gerceklesme_Gün': h2, 'HEDEF_1_CARPAN': 0.14, 'HEDEF_2_CARPAN': 0.06,
                   'Cluster_Gerçekleşen_Puan': p, 'Cluster_Ağırlıklı_Puan': round(p * KATSAYI, 2),
                   'Hedef_1 Başarı %': f'{round(h1 / n * 100)}.0%', 'Hedef_2 Başarı %': f'{round(h2 / n * 100)}.0%'})
    cl = pd.DataFrame(cl)
    bo = []
    for (bolge, net), g in cl.groupby(['BOLGE', 'NETWORK'], sort=False):
        kats, gun = g['Cluster_Katsayısı'].sum(), g['Toplam_Gün'].sum()
        h1, h2, ap = g['Hedef_1_Gerceklesme_Gün'].sum(), g['Hedef_2_Gerceklesme_Gün'].sum(), g['Cluster_Ağırlıklı_Puan'].sum()
        bo.append({'RAPOR_TARIHI': rapor_tarihi, 'BOLGE': bolge, 'NETWORK': net, 'Toplam_Cluster_Sayısı': len(g),
                   'Toplam_Cluster_Katsayısı': kats, 'Toplam_Cluster_x_Gün': gun, 'Hedef_1_Gerceklesme_Gün': h1,
                   'Hedef_2_Gerceklesme_Gün': h2, 'Toplam_Ağırlıklı_Puan': round(ap, 2),
                   'Aylık_Final_Puan': round(ap / kats, 2), 'Hedef_1 Başarı %': f'{round(h1 / gun * 100)}.0%',
                   'Hedef_2 Başarı %': f'{round(h2 / gun * 100)}.0%'})
    return pd.DataFrame(bo), cl


ACIKLAMA = pd.DataFrame([
    ['Ham_Data', 'TRAFFIC_AVB', 'İlgili clustera ait gerçekleşen trafik availability (YAPAY VERİ)'],
    ['Ham_Data', 'HEDEF_1', 'Cluster birinci kademe hedef (P25)'],
    ['Ham_Data', 'HEDEF_2', 'Cluster ikinci kademe hedef (P50)'],
    ['Ham_Data', 'GUNLUK_KAZANILAN_PUAN', '>=HEDEF_2: 0,20 | >=HEDEF_1: 0,14 | altı: 0'],
    ['Cluster_Bazlı_Özet', 'Cluster_Gerçekleşen_Puan', 'H1 gün x 0,14 + H2 gün x 0,06'],
    ['Bölge_Bazlı_Özet', 'Aylık_Final_Puan', 'Toplam ağırlıklı puan / toplam katsayı'],
], columns=['Sekme_Adı', 'Kolon Adı', 'Açıklama'])


def avb_raporlari():
    b1 = pd.concat([revize_avb_oku(2025), revize_avb_oku(2026)])
    os.makedirs(f'{OUT}/avb', exist_ok=True)
    yazilan = []
    for ay in range(1, 12):  # 2026 Ocak-Kasım
        ham = ham_satirlari(2026, ay, b1)
        sonraki = dt.date(2026, ay + 1, 1)
        bo, cl = ozetler(ham, sonraki.strftime('%d-%m-%Y'))
        yol = f'{OUT}/avb/AVB_RAPORU_2026_{ay:02d}_{AYLAR[ay - 1]}.xlsx'
        with pd.ExcelWriter(yol, engine='openpyxl') as w:
            bo.to_excel(w, 'Bölge_Bazlı_Özet', index=False)
            cl.to_excel(w, 'Cluster_Bazlı_Özet', index=False)
            ham.to_excel(w, 'Ham_Data', index=False)
            ACIKLAMA.to_excel(w, 'Açıklama', index=False)
        yazilan.append((os.path.basename(yol), len(ham)))
    return yazilan, b1


def kpi_exceli(b1):
    """Bölge KPI exceli: satır1 metrik grubu, satır2 alt başlık (yıl/YTD/Referans), satır3+ günlük."""
    gunluk = b1.groupby('tarih')[['v2', 'v4']].mean()
    METRIK = [  # (grup başlığı, alt başlıklar, üretici)
        ('KPI-GENEL 2G3G TRAFFIC AVAILABILITY', True, lambda t, y: gunluk['v2'].get(t)),
        ('KPI GENEL LTE TRAFFIC AVAILABILITY', True, lambda t, y: gunluk['v4'].get(t)),
        ('2G DATA VOLUME TB (DT)', False, lambda t, y: 0.42 * (0.85 if y == 2026 else 1)),
        ('3G DATA VOLUME TB (DT)', False, lambda t, y: 2.9 * (0.8 if y == 2026 else 1)),
        ('LTE DATA VOLUME TB (DT)', False, lambda t, y: 58 * (1.12 if y == 2026 else 1)),
        ('KPI-2G SES TRAFIK', False, lambda t, y: 21000 * (0.9 if y == 2026 else 1)),
        ('KPI-3G SES TRAFIK', False, lambda t, y: 16500 * (0.85 if y == 2026 else 1)),
        ('KPI-4.5G SES TRAFIK', False, lambda t, y: 88000 * (1.1 if y == 2026 else 1)),
        ('KPI-2G3G DROP', True, lambda t, y: 0.34 + max(0, 99.97 - (gunluk['v2'].get(t) or 99.97)) * 0.4),
        ('KPI-ERAB_DROP', True, lambda t, y: 0.11 + max(0, 99.98 - (gunluk['v4'].get(t) or 99.98)) * 0.2),
    ]
    REF = {'KPI-GENEL 2G3G TRAFFIC AVAILABILITY': 99.95, 'KPI GENEL LTE TRAFFIC AVAILABILITY': 99.96,
           'KPI-2G3G DROP': 0.36, 'KPI-ERAB_DROP': 0.12}
    son = dt.date(2026, 12, 11)
    wb = Workbook(); ws = wb.active; ws.title = 'BOLGE-1'
    r1, r2 = ['TARİH'], ['']
    for ad, ekli, _ in METRIK:
        alt = ['2025', '2026'] + (['YTD', 'Referans'] if ekli else [])
        r1 += [ad] + [None] * (len(alt) - 1); r2 += alt
    ws.append(r1); ws.append(r2)
    col = 2
    for ad, ekli, _ in METRIK:
        n = 4 if ekli else 2
        ws.merge_cells(start_row=1, start_column=col, end_row=1, end_column=col + n - 1); col += n
    for c in ws[1] + ws[2]:
        c.font = Font(bold=True); c.alignment = Alignment(horizontal='center', wrap_text=True)
    for c in ws[1]:
        c.fill = PatternFill('solid', fgColor='DDEBF7')
    gun = dt.date(2025, 1, 1)
    ytd = defaultdict(list)
    while gun.year == 2025:
        satir = [gun.strftime('%d.%m.%Y')]
        for ad, ekli, f in METRIK:
            for y in (2025, 2026):
                t = pd.Timestamp(gun.replace(year=y))
                if y == 2026 and t.date() > son:
                    satir.append(None); continue
                v = f(t, y)
                if v is None: satir.append(None); continue
                if 'TRAFFIC' not in ad and 'DROP' not in ad:
                    hafta_sonu = 0.93 if t.weekday() >= 5 else 1.0
                    mevsim = 1 + 0.08 * math.sin((t.dayofyear - 200) / 365 * 2 * math.pi)
                    v = v * hafta_sonu * mevsim * random.uniform(0.96, 1.04)
                v = round(v, 4); satir.append(v)
                if ekli and y == 2026: ytd[ad].append(v)
            if ekli:
                satir += [None, None]
        ws.append(satir)
        gun += dt.timedelta(days=1)
    # YTD ve Referans: ilk veri satırına tek değer (sistem ilk dolu değeri okur)
    col = 2
    for ad, ekli, _ in METRIK:
        if ekli:
            vals = sorted(ytd[ad]); ws.cell(row=3, column=col + 2, value=round(vals[len(vals) // 2], 4))
            ws.cell(row=3, column=col + 3, value=REF[ad]); col += 4
        else:
            col += 2
    ws.column_dimensions['A'].width = 12
    ws.freeze_panes = 'B3'
    yol = f'{OUT}/kpi_bolge_BOLGE-1.xlsx'; wb.save(yol)
    return os.path.basename(yol)


def bos_cluster_kayip(yol):
    wb = Workbook(); wb.remove(wb.active)
    for nt in ('3G', '4G'):
        ws = wb.create_sheet(nt); ws.append(['TARIH', 'BOLGE', 'CLUSTER', 'SITEID', 'NT', 'DATA_LOST_TRAFFIC', 'CLUSTER_ETKI_%'])
    wb.save(yol)


if __name__ == '__main__':
    raporlar, b1 = avb_raporlari()
    print('AVB:', raporlar)
    print('KPI:', kpi_exceli(b1))
    bos_cluster_kayip(f'{OUT}/Cluster Kayıp Analizi.xlsx')
    print('boş cluster kayıp şablonu yazıldı')
