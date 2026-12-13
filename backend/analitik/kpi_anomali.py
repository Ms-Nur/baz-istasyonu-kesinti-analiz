"""KPI trafik availability serisinde anomali günü tespiti.

Yöntem 1 - STL + robust z-skor (ana yöntem)
  Seri haftalık mevsimsellik (periyot 7, trend penceresi 31 gün) ile STL'e (Seasonal-Trend decomposition
  using LOESS, robust) ayrıştırılır; kalıntı (residual) için medyan/MAD tabanlı
  robust z-skor hesaplanır. Availability için yalnız AŞAĞI yönlü sapmalar önemlidir:
  z <= -Z_ESIK (5) olan günler anomali sayılır.
Yöntem 2 - Isolation Forest (karşılaştırma)
  [değer, STL kalıntısı, haftanın günü] üzerinde kontaminasyon oranı %2.

Doğrulama: Kesinti tablosunda aynı gün OLAY_ESIK (6) ve üzeri kesinti olan günler
"olay günü" (ör. fırtına) kabul edilir; anomali günleriyle Precision/Recall/F1.
Her anomali günü o günün kesintileriyle eşleştirilir (sayı, baskın sebep, en çok
trafik kaybettiren sahalar) -> düşüşün olası nedeni raporlanır.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

Z_ESIK = 5.0
STL_TREND = 31  # trend penceresi (gün): ardışık çok günlük olaylar trende emilmesin
OLAY_ESIK = 6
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
    """seri: tarih indeksli günlük değerler -> her gün için z, stl_anomali, if_anomali."""
    from sklearn.ensemble import IsolationForest
    seri = seri.dropna().sort_index()
    if len(seri) < 21:
        return pd.DataFrame()
    kal = stl_kalinti(seri)
    z = robust_z(kal.values)
    df = pd.DataFrame({'deger': seri.values, 'kalinti': kal.values, 'z': z}, index=seri.index)
    df['stl_anomali'] = df['z'] <= -Z_ESIK
    X = np.column_stack([df['deger'], df['kalinti'], df.index.dayofweek])
    iso = IsolationForest(contamination=0.02, random_state=42).fit(X)
    df['if_anomali'] = (iso.predict(X) == -1) & (df['kalinti'] < 0)
    return df


def olay_gunleri(kes: pd.DataFrame) -> pd.Series:
    k = kes.copy()
    k['tarih'] = pd.to_datetime(k['tarih'], errors='coerce')
    return k.groupby(k['tarih'].dt.normalize()).size()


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
    sayilar = olay_gunleri(kes)
    # Değerlendirme yalnız KPI ve kesinti verisinin örtüştüğü günlerde
    ortak = df.index.intersection(sayilar.index.union(df.index))
    kes_min = sayilar.index.min() if len(sayilar) else None
    if kes_min is not None:
        ortak = ortak[ortak >= kes_min]
    gercek = set(sayilar[sayilar >= OLAY_ESIK].index) & set(ortak)
    stl_set = set(df.index[df['stl_anomali']]) & set(ortak)
    if_set = set(df.index[df['if_anomali']]) & set(ortak)

    k = kes.copy()
    k['tarih'] = pd.to_datetime(k['tarih'], errors='coerce').dt.normalize()
    k['kayip'] = pd.to_numeric(k.get('data3g'), errors='coerce').fillna(0) + pd.to_numeric(k.get('data4g'), errors='coerce').fillna(0)
    gunler = []
    for t in sorted(stl_set | if_set):
        g = k[k['tarih'] == t]
        sebep = g['reason_yeni_format'].fillna('-').value_counts()
        gunler.append({
            'tarih': str(t.date()), 'deger': round(float(df.loc[t, 'deger']), 3), 'z': round(float(df.loc[t, 'z']), 2),
            'stl': t in stl_set, 'isolation_forest': t in if_set, 'olay_gunu': t in gercek,
            'kesinti_sayisi': int(len(g)),
            'baskin_sebep': ', '.join(f'{i} ({v})' for i, v in sebep.head(2).items()) if len(g) else '-',
            'en_cok_kayip_sahalar': ', '.join(g.sort_values('kayip', ascending=False)['site_id'].head(3).astype(str)) if len(g) else '-',
        })
    seri_cikti = df
    if yil:
        seri_cikti = df[df.index.year == int(yil)]
    return {
        'metrik': metrik, 'metrik_adi': METRIKLER.get(metrik, metrik),
        'parametre': {'z_esik': Z_ESIK, 'olay_esik': OLAY_ESIK, 'stl_periyot': 7, 'stl_trend': STL_TREND, 'if_kontaminasyon': 0.02},
        'basari': {'STL + robust z': _prf(stl_set, gercek), 'Isolation Forest': _prf(if_set, gercek)},
        'anomali_gunleri': sorted(gunler, key=lambda x: x['tarih'], reverse=True),
        'kacirilan_olay_gunleri': [str(t.date()) for t in sorted(gercek - stl_set)],
        'seri': [{'tarih': str(t.date()), 'deger': round(float(r['deger']), 4), 'z': round(float(r['z']), 2),
                  'anomali': bool(r['stl_anomali'])} for t, r in seri_cikti.iterrows()],
    }
