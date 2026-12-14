"""AHP + TOPSIS ile çok kriterli saha bakım önceliklendirme.

Mevcut sistem önceliği tek boyutlu "AĞIRLIK = kesinti saati x gelir" ile verir.
Bu modül 6 kriteri birlikte değerlendirir:

  K1 gelir              (fayda: yüksek gelir -> öncelik)
  K2 spof               (fayda: tek hata noktası etkisi)
  K3 kesinti_sayisi     (fayda: sık kesilen saha)
  K4 kesinti_saat       (fayda: toplam kesinti süresi)
  K5 ort_backup_dk      (maliyet: DÜŞÜK backup -> öncelik)
  K6 data_kayip_mb      (fayda: kaybedilen 3G+4G trafik)

AHP: Saaty 1-9 ölçeğinde ikili karşılaştırma matrisinden ağırlıklar (temel
özvektör) ve tutarlılık oranı CR = CI / RI (CR < 0,10 kabul edilir).
TOPSIS: vektör normalizasyonu -> ağırlıklandırma -> pozitif/negatif ideal
çözüme uzaklık -> yakınlık katsayısı C = d- / (d+ + d-), C büyük = öncelikli.
Karşılaştırma: TOPSIS sırası ile mevcut "Σ ağırlık" sırası arasında Spearman
sıra korelasyonu ve ilk 10 örtüşmesi.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

KRITERLER = ['gelir', 'spof', 'kesinti_sayisi', 'kesinti_saat', 'ort_backup_dk', 'data_kayip_mb']
KRITER_ADI = {'gelir': 'Gelir', 'spof': 'SPOF', 'kesinti_sayisi': 'Kesinti sayısı', 'kesinti_saat': 'Kesinti süresi (sa)',
              'ort_backup_dk': 'Ort. backup (dk)', 'data_kayip_mb': 'Data kaybı (MB)'}
YON = {'gelir': 1, 'spof': 1, 'kesinti_sayisi': 1, 'kesinti_saat': 1, 'ort_backup_dk': -1, 'data_kayip_mb': 1}

# Varsayılan uzman yargısı (satır kriteri sütun kriterine göre ne kadar önemli):
# gelir ve trafik kaybı en önemli, ardından süre/sıklık, SPOF ve backup.
AHP_MATRIS = np.array([
    #  gel  spof  say  saat  bkp  kayip
    [1,    3,    2,   1,    3,   1],    # gelir
    [1/3,  1,    1/2, 1/3,  1,   1/3],  # spof
    [1/2,  2,    1,   1/2,  2,   1/2],  # kesinti_sayisi
    [1,    3,    2,   1,    3,   1],    # kesinti_saat
    [1/3,  1,    1/2, 1/3,  1,   1/3],  # ort_backup_dk
    [1,    3,    2,   1,    3,   1],    # data_kayip_mb
], dtype=float)
RI = {1: 0, 2: 0, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45}


def ahp_agirlik(M: np.ndarray) -> dict:
    vals, vecs = np.linalg.eig(M)
    i = int(np.argmax(vals.real))
    w = np.abs(vecs[:, i].real)
    w = w / w.sum()
    n = M.shape[0]
    lam = float(vals[i].real)
    ci = (lam - n) / (n - 1) if n > 2 else 0.0
    cr = ci / RI[n] if RI.get(n) else 0.0
    return {'agirlik': w, 'lambda_max': round(lam, 4), 'ci': round(ci, 4), 'cr': round(cr, 4), 'tutarli': cr < 0.10}


def topsis(X: np.ndarray, w: np.ndarray, yon: np.ndarray) -> np.ndarray:
    norm = np.sqrt((X ** 2).sum(axis=0))
    norm[norm == 0] = 1
    V = X / norm * w
    ideal = np.where(yon > 0, V.max(axis=0), V.min(axis=0))
    anti = np.where(yon > 0, V.min(axis=0), V.max(axis=0))
    d_pos = np.sqrt(((V - ideal) ** 2).sum(axis=1))
    d_neg = np.sqrt(((V - anti) ** 2).sum(axis=1))
    return d_neg / np.where(d_pos + d_neg == 0, 1, d_pos + d_neg)


def saha_matrisi(kes: pd.DataFrame) -> pd.DataFrame:
    from analitik.aku_ml import backup_dakika
    k = kes.copy()
    k['backup_dk'] = k['backup'].map(backup_dakika)
    k['enerji'] = k['problem_turu'].fillna('').str.upper().str.contains('ELEKTRIK')
    for c in ('gelir', 'spof', 'kesinti_sure_saat', 'data3g', 'data4g', 'agirlik'):
        k[c] = pd.to_numeric(k.get(c), errors='coerce')
    g = k.groupby('site_id')
    df = pd.DataFrame({
        'il': g['il'].last(), 'cluster': g['cluster'].last(),
        'gelir': g['gelir'].max().fillna(0), 'spof': g['spof'].max().fillna(0),
        'kesinti_sayisi': g.size(), 'kesinti_saat': g['kesinti_sure_saat'].sum().fillna(0),
        'ort_backup_dk': k[k['enerji']].groupby('site_id')['backup_dk'].mean(),
        'data_kayip_mb': (g['data3g'].sum().fillna(0) + g['data4g'].sum().fillna(0)),
        'mevcut_skor': g['agirlik'].sum().fillna(0),
    })
    # Enerji kesintisi olmayan sahanın backup'ı bilinmiyor -> en iyi (en yüksek) değer
    df['ort_backup_dk'] = df['ort_backup_dk'].fillna(df['ort_backup_dk'].max() if df['ort_backup_dk'].notna().any() else 0)
    return df.reset_index().rename(columns={'index': 'site_id'})


def analiz(kes: pd.DataFrame, agirliklar: list | None = None, ilk_n=25) -> dict:
    from scipy.stats import spearmanr
    df = saha_matrisi(kes)
    if df.empty:
        return {'hata': 'Kesinti verisi yok'}
    ahp = ahp_agirlik(AHP_MATRIS)
    if agirliklar and len(agirliklar) == len(KRITERLER) and sum(agirliklar) > 0:
        w = np.array(agirliklar, float) / sum(agirliklar)
        kaynak = 'kullanici'
    else:
        w = ahp['agirlik']
        kaynak = 'AHP'
    X = df[KRITERLER].astype(float).values
    df['topsis'] = topsis(X, w, np.array([YON[k] for k in KRITERLER]))
    df['topsis_sira'] = df['topsis'].rank(ascending=False, method='min').astype(int)
    df['mevcut_sira'] = df['mevcut_skor'].rank(ascending=False, method='min').astype(int)
    rho = spearmanr(df['topsis'], df['mevcut_skor']).correlation
    top_t = set(df.nsmallest(10, 'topsis_sira')['site_id'])
    top_m = set(df.nsmallest(10, 'mevcut_sira')['site_id'])
    sirali = df.sort_values('topsis', ascending=False).head(ilk_n)

    def _liste(sira_kol, diger_kol, puan_kol):
        return [{'sira': int(r[sira_kol]), 'site_id': r['site_id'], 'diger_sira': int(r[diger_kol]),
                 'puan': round(float(r[puan_kol]), 4), 'ortak': r['site_id'] in (top_t & top_m)}
                for _, r in df.nsmallest(10, sira_kol).iterrows()]
    return {
        'kriterler': [{'kriter': k, 'ad': KRITER_ADI[k], 'yon': 'fayda' if YON[k] > 0 else 'maliyet',
                       'agirlik': round(float(w[i]), 4), 'ahp_agirlik': round(float(ahp['agirlik'][i]), 4)}
                      for i, k in enumerate(KRITERLER)],
        'ahp': {k: v for k, v in ahp.items() if k != 'agirlik'},
        'ahp_matris': AHP_MATRIS.round(3).tolist(),
        'agirlik_kaynagi': kaynak,
        'karsilastirma': {'spearman_rho': round(float(rho), 3) if rho == rho else None,
                          'ilk10_ortak': len(top_t & top_m), 'ortak_ilk10': sorted(top_t & top_m),
                          'sadece_topsis_ilk10': sorted(top_t - top_m), 'sadece_mevcut_ilk10': sorted(top_m - top_t),
                          'ilk10_topsis': _liste('topsis_sira', 'mevcut_sira', 'topsis'),
                          'ilk10_mevcut': _liste('mevcut_sira', 'topsis_sira', 'mevcut_skor')},
        'saha_sayisi': int(len(df)),
        'siralama': [{
            'site_id': r['site_id'], 'il': r['il'], 'cluster': r['cluster'],
            'topsis': round(float(r['topsis']), 4), 'topsis_sira': int(r['topsis_sira']), 'mevcut_sira': int(r['mevcut_sira']),
            'gelir': float(r['gelir']), 'spof': float(r['spof']), 'kesinti_sayisi': int(r['kesinti_sayisi']),
            'kesinti_saat': round(float(r['kesinti_saat']), 1), 'ort_backup_dk': round(float(r['ort_backup_dk']), 1),
            'data_kayip_mb': round(float(r['data_kayip_mb']), 0),
        } for _, r in sirali.iterrows()],
    }
