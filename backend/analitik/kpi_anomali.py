"""KPI trafik availability serisinde anomali günü tespiti.

Yöntem 1 - Kayan medyan + robust z (ana yöntem, nedensel)
  Her günün değeri, ÖNCEKİ 28 günün medyanıyla karşılaştırılır (yalnız geçmiş
  kullanılır; günlük işletmede o gün hesaplanabilir, serinin sonunda da çalışır).
  Fark için medyan/MAD tabanlı robust z-skor; z <= -RM_Z (3,0) -> anomali.
Yöntem 2 - STL + robust z
  Seri haftalık mevsimsellik (periyot 7, trend penceresi 31 gün) ile STL'e
  (Seasonal-Trend decomposition using LOESS, robust) ayrıştırılır; kalıntının
  robust z-skoru <= -STL_Z (5) -> anomali. (Geriye dönük analiz; trend hem geçmiş hem
  gelecek günlerden kestirildiği için seri sonundaki çok günlük olayları zayıflatır.)
Yöntem 3 - Isolation Forest: [değer, STL kalıntısı, haftanın günü], kontaminasyon %2.

Doğrulama (KPI'dan bağımsız): kesinti kayıtlarında o teknolojinin günlük toplam
data kaybı (2G3G -> 3G DATA LOST, LTE -> 4G DATA LOST) en yüksek %3'lük dilimdeyse
"olay günü" sayılır; Precision / Recall / F1. Her anomali günü o günün kesintileriyle
eşleştirilir (sayı, baskın sebep, en çok kayıp yaşatan sahalar).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

RM_Z = 3.0          # kayan medyan yöntemi eşiği (350 sahalık veride F1 en yüksek)
RM_PENCERE = 28     # kayan medyan için geçmiş gün sayısı
STL_Z = 5.0
STL_TREND = 31      # STL trend penceresi (gün)
OLAY_YUZDELIK = 0.97
KAYIP_KOLON = {'kpi_2g3g': 'data3g', 'kpi_lte': 'data4g'}
DIGER_METRIK = {'kpi_2g3g': 'kpi_lte', 'kpi_lte': 'kpi_2g3g'}
# Çok değişkenli yöntem: iki teknolojinin kayan medyan z skorları birleştirilir,
# z_b = (z_2g3g + z_lte) / √2 (bağımsız standart normallerin toplamı yine standart normal) ve z_b <= -RM_Z.
# Büyük bir olay çoğu zaman iki KPI'yı birden 'hafif' düşürür; tek tek eşiği geçmeyen bu günler yakalanır.
METRIKLER = {'kpi_2g3g': '2G3G Traffic Availability', 'kpi_lte': 'LTE Traffic Availability'}


def robust_z(x: np.ndarray) -> np.ndarray:
    med = np.nanmedian(x)
    mad = np.nanmedian(np.abs(x - med))
    if not mad:
        mad = np.nanstd(x) / 1.4826 or 1.0
    return 0.6745 * (x - med) / mad


def stl_kalinti(seri: pd.Series) -> pd.Series:
    from statsmodels.tsa.seasonal import STL
    s = seri.asfreq('D').interpolate(limit_direction='both')
    res = STL(s, period=7, trend=STL_TREND, robust=True).fit()
    return pd.Series(res.resid, index=s.index).reindex(seri.index)


def tespit(seri: pd.Series) -> pd.DataFrame:
    """seri: tarih indeksli günlük değerler -> her gün için z skorları ve 3 yöntemin kararı."""
    from sklearn.ensemble import IsolationForest
    seri = seri.dropna().sort_index()
    if len(seri) < 35:
        return pd.DataFrame()
    s = seri.asfreq('D').interpolate(limit_direction='both')
    kal = stl_kalinti(seri)
    fark = s - s.shift(1).rolling(RM_PENCERE, min_periods=7).median()
    df = pd.DataFrame({'deger': seri, 'kalinti': kal}).dropna(subset=['deger'])
    df['z_stl'] = robust_z(df['kalinti'].values)
    df['z'] = pd.Series(robust_z(fark.values), index=fark.index).reindex(df.index)
    df['rm_anomali'] = df['z'] <= -RM_Z
    df['stl_anomali'] = df['z_stl'] <= -STL_Z
    X = np.column_stack([df['deger'], df['kalinti'], df.index.dayofweek])
    iso = IsolationForest(contamination=0.02, random_state=42).fit(X)
    df['if_anomali'] = (iso.predict(X) == -1) & (df['kalinti'] < 0)
    return df


def olay_gunleri(kes: pd.DataFrame, kolon: str, gunler: pd.DatetimeIndex) -> set:
    """Kesinti kayıtlarından günlük toplam data kaybı; en yüksek %3'lük günler."""
    k = kes.copy()
    k['tarih'] = pd.to_datetime(k['tarih'], errors='coerce').dt.normalize()
    kayip = pd.to_numeric(k[kolon], errors='coerce').fillna(0).groupby(k['tarih']).sum()
    kayip = kayip.reindex(gunler).fillna(0)
    esik = kayip.quantile(OLAY_YUZDELIK)
    return set(kayip.index[(kayip >= esik) & (kayip > 0)])


def _prf(tahmin: set, gercek: set) -> dict:
    tp = len(tahmin & gercek)
    p = tp / len(tahmin) if tahmin else 0.0
    r = tp / len(gercek) if gercek else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {'precision': round(p, 3), 'recall': round(r, 3), 'f1': round(f, 3),
            'tespit': len(tahmin), 'olay_gunu': len(gercek), 'dogru': tp}


def analiz(kpi: pd.DataFrame, kes: pd.DataFrame, metrik='kpi_2g3g', yil=None) -> dict:
    kpi = kpi.copy()
    kpi['tarih'] = pd.to_datetime(kpi['tarih'], errors='coerce')
    seri = pd.to_numeric(kpi.set_index('tarih')[metrik], errors='coerce').dropna()
    seri = seri[~seri.index.duplicated()]
    df = tespit(seri)
    if df.empty:
        return {'hata': 'Yeterli KPI verisi yok (en az 21 gün)'}
    kes_tarih = pd.to_datetime(kes['tarih'], errors='coerce')
    ortak = df.index[(df.index >= kes_tarih.min()) & (df.index <= kes_tarih.max())]
    gercek = olay_gunleri(kes, KAYIP_KOLON[metrik], ortak)
    rm_set = set(df.index[df['rm_anomali']]) & set(ortak)
    cd_set = set()
    diger = DIGER_METRIK.get(metrik)
    if diger and diger in kpi.columns:
        s2 = pd.to_numeric(kpi.set_index('tarih')[diger], errors='coerce').dropna()
        s2 = s2[~s2.index.duplicated()].sort_index()
        if len(s2) >= 35:
            fark2 = s2.asfreq('D').interpolate(limit_direction='both')
            fark2 = fark2 - fark2.shift(1).rolling(RM_PENCERE, min_periods=7).median()
            z2 = pd.Series(robust_z(fark2.values), index=fark2.index).reindex(df.index)
            df['z_cok'] = (df['z'] + z2) / np.sqrt(2)
            cd_set = set(df.index[df['z_cok'] <= -RM_Z]) & set(ortak)
    stl_set = set(df.index[df['stl_anomali']]) & set(ortak)
    if_set = set(df.index[df['if_anomali']]) & set(ortak)

    k = kes.copy()
    k['tarih'] = pd.to_datetime(k['tarih'], errors='coerce').dt.normalize()
    k['kayip'] = pd.to_numeric(k.get('data3g'), errors='coerce').fillna(0) + pd.to_numeric(k.get('data4g'), errors='coerce').fillna(0)
    gunler = []
    for t in sorted(rm_set | stl_set | if_set | cd_set):
        g = k[k['tarih'] == t]
        sebep = g['reason_yeni_format'].fillna('-').value_counts()
        gunler.append({
            'tarih': str(t.date()), 'deger': round(float(df.loc[t, 'deger']), 3),
            'z': None if pd.isna(df.loc[t, 'z']) else round(float(df.loc[t, 'z']), 2),
            'kayan_medyan': t in rm_set, 'stl': t in stl_set, 'isolation_forest': t in if_set, 'cok_degiskenli': t in cd_set, 'olay_gunu': t in gercek,
            'kesinti_sayisi': int(len(g)),
            'baskin_sebep': ', '.join(f'{i} ({v})' for i, v in sebep.head(2).items()) if len(g) else '-',
            'en_cok_kayip_sahalar': ', '.join(g.sort_values('kayip', ascending=False)['site_id'].head(3).astype(str)) if len(g) else '-',
        })
    seri_cikti = df
    if yil:
        seri_cikti = df[df.index.year == int(yil)]
    return {
        'metrik': metrik, 'metrik_adi': METRIKLER.get(metrik, metrik),
        'parametre': {'rm_z': RM_Z, 'rm_pencere': RM_PENCERE, 'stl_z': STL_Z, 'stl_periyot': 7, 'stl_trend': STL_TREND,
                      'if_kontaminasyon': 0.02, 'cok_degiskenli': 'z_cok' in df.columns, 'olay_yuzdelik': OLAY_YUZDELIK, 'kayip_kolon': KAYIP_KOLON[metrik]},
        'basari': {'Kayan medyan + robust z': _prf(rm_set, gercek), 'STL + robust z': _prf(stl_set, gercek),
                   'Isolation Forest': _prf(if_set, gercek),
                   **({'Çok değişkenli (2G3G + LTE)': _prf(cd_set, gercek)} if 'z_cok' in df.columns else {})},
        'anomali_gunleri': sorted(gunler, key=lambda x: x['tarih'], reverse=True),
        'kacirilan_olay_gunleri': [str(t.date()) for t in sorted(gercek - rm_set)],
        'seri': [{'tarih': str(t.date()), 'deger': round(float(r['deger']), 4),
                  'anomali': bool(r['rm_anomali']), 'olay_gunu': t in gercek} for t, r in seri_cikti.iterrows()],
    }
