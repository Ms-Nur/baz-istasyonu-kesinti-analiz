"""AHP + TOPSIS ile çok kriterli saha bakım önceliklendirme.

Mevcut sistem önceliği tek boyutlu "AĞIRLIK = kesinti saati x gelir" ile verir.
Bu modül 7 kriteri birlikte değerlendirir:

  K1 gelir              (fayda: yüksek gelir -> öncelik)
  K2 spof               (fayda: tek hata noktası etkisi)
  K3 kesinti_sayisi     (fayda: sık kesilen saha)
  K4 kesinti_saat       (fayda: toplam kesinti süresi)
  K5 ort_backup_dk      (maliyet: DÜŞÜK backup -> öncelik; son 3 enerji kesintisinin ortalaması)
  K6 data3g_mb          (fayda: kaybedilen 3G (2G-3G) veri trafiği, MB)
  K7 data4g_mb          (fayda: kaybedilen 4G (LTE) veri trafiği, MB)
  3G ve 4G ayrı kriterdir: toplamda 4G hacmi ~%97 olduğundan tek kriterde 3G kaybı etkisiz kalıyordu.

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

KRITERLER = ['gelir', 'spof', 'kesinti_sayisi', 'kesinti_saat', 'ort_backup_dk', 'data3g_mb', 'data4g_mb']
KRITER_ADI = {'gelir': 'Gelir', 'spof': 'SPOF', 'kesinti_sayisi': 'Kesinti sayısı', 'kesinti_saat': 'Kesinti süresi (sa)',
              'ort_backup_dk': 'Ort. backup (dk)', 'data3g_mb': '3G data kaybı (MB)', 'data4g_mb': '4G data kaybı (MB)'}
YON = {'gelir': 1, 'spof': 1, 'kesinti_sayisi': 1, 'kesinti_saat': 1, 'ort_backup_dk': -1, 'data3g_mb': 1, 'data4g_mb': 1}

# Varsayılan uzman yargısı: alan uzmanının (projeyi yürüten saha mühendisi) Saaty 1-9 ölçeğinde
# ikili karşılaştırmaları. Satır kriteri, sütun kriterine göre kaç kat önemli.
# 21 karşılaştırma (20.12.2026): Gelir, 3G ve 4G data kaybından 2 kat; 3G = 4G = SPOF = Kesinti süresi.
# Sonuç ağırlıklar ≈ Gelir %26,3 · 3G %16,0 · 4G %16,0 · SPOF %14,1 · Kesinti süresi %14,1 ·
# Ort. backup %7,5 · Kesinti sayısı %6,1 ; λmax ≈ 7,124, CR ≈ 0,016 (< 0,10 tutarlı).
AHP_MATRIS = np.array([
    #  gelir spof  sayi  saat  bkp   3G    4G
    [1,    2,    3,    2,    3,    2,    2],    # gelir
    [1/2,  1,    2,    1,    2,    1,    1],    # spof
    [1/3,  1/2,  1,    1/2,  1/2,  1/3,  1/3],  # kesinti_sayisi
    [1/2,  1,    2,    1,    2,    1,    1],    # kesinti_saat
    [1/3,  1/2,  2,    1/2,  1,    1/3,  1/3],  # ort_backup_dk
    [1/2,  1,    3,    1,    3,    1,    1],    # data3g_mb
    [1/2,  1,    3,    1,    3,    1,    1],    # data4g_mb
], dtype=float)
RI = {1: 0, 2: 0, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45}


def ahp_agirlik(M: np.ndarray) -> dict:
    vals, vecs = np.linalg.eig(M)
    i = int(np.argmax(vals.real))
    w = np.abs(vecs[:, i].real)
    w = w / w.sum()
    n = M.shape[0]
    lam = float(vals[i].real)
    ci = max(0.0, (lam - n) / (n - 1)) if n > 2 else 0.0  # tam tutarlı matriste yuvarlama -0 vermesin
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
    from analitik.aku_ml import backup_dakika, gun_devri_maskesi
    # Gün devreden kesinti tek kesinti: devam satırı kesinti sayısına ve son 3 backup'a girmez,
    # süresi ise ilk güne eklenir (toplam kesinti saati değişmez).
    kes = kes.copy()
    devam = gun_devri_maskesi(kes)
    if devam.any():
        kes['_sure'] = pd.to_numeric(kes.get('kesinti_sure_saat'), errors='coerce').fillna(0)
        kes['_olay'] = (~devam.reindex(kes.sort_values(['site_id', 'tarih']).index)).cumsum().reindex(kes.index)
        top = kes.groupby('_olay')['_sure'].transform('sum')
        kes.loc[~devam, 'kesinti_sure_saat'] = top[~devam]
        for c in ('data3g', 'data4g', 'agirlik'):
            if c in kes:
                kes[c] = pd.to_numeric(kes[c], errors='coerce')
                kes.loc[~devam, c] = kes.groupby('_olay')[c].transform('sum')[~devam]
        kes = kes[~devam].drop(columns=['_sure', '_olay'])
    k = kes.copy()
    k['backup_dk'] = k['backup'].map(backup_dakika)
    from analitik.aku_ml import aku_enerji_maskesi
    k['enerji'] = aku_enerji_maskesi(k)
    for c in ('gelir', 'spof', 'kesinti_sure_saat', 'data3g', 'data4g', 'agirlik'):
        k[c] = pd.to_numeric(k.get(c), errors='coerce')
    g = k.groupby('site_id')
    # Ort. backup: Akü Takip kuralıyla aynı -> sahanın SON 3 enerji kesintisinin ortalaması.
    # (Yılın tamamı alınsaydı, yıl başında arızalı olup sonradan değiştirilen akünün
    # eski kısa backup'ları ortalamayı düşürür, iyileşme görünmezdi.)
    en = k[k['enerji'] & k['backup_dk'].notna()].sort_values(['site_id', 'tarih'])
    son3_backup = en.groupby('site_id').tail(3).groupby('site_id')['backup_dk'].mean()
    df = pd.DataFrame({
        'il': g['il'].last(), 'cluster': g['cluster'].last(),
        'gelir': g['gelir'].max().fillna(0), 'spof': g['spof'].max().fillna(0),
        'kesinti_sayisi': g.size(), 'kesinti_saat': g['kesinti_sure_saat'].sum().fillna(0),
        'ort_backup_dk': son3_backup,
        'data3g_mb': g['data3g'].sum().fillna(0), 'data4g_mb': g['data4g'].sum().fillna(0),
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
            'data3g_mb': round(float(r['data3g_mb']), 0), 'data4g_mb': round(float(r['data4g_mb']), 0),
        } for _, r in sirali.iterrows()],
    }


def saha_detay(kes: pd.DataFrame, site_id: str, agirliklar: list | None = None) -> dict:
    """Tek bir sahanın TOPSIS önceliğinin nasıl hesaplandığını adım adım döndürür.

    Her kriter için: sahanın ham değeri, bölge medyanı, aciliyet yüzdeliği (sahaların
    yüzde kaçından daha acil), normalize-ağırlıklı değer (v), ideal / en iyi değerler ve
    ideale (d+) / en iyiye (d-) uzaklığa katkı. Sonuç C = d- / (d+ + d-).
    """
    df = saha_matrisi(kes)
    if df.empty:
        return {'hata': 'Kesinti verisi yok'}
    sid = str(site_id).strip().upper()
    eslesen = df.index[df['site_id'].astype(str).str.upper() == sid]
    if len(eslesen) == 0:
        return {'bulunamadi': True, 'site_id': sid}
    i = int(eslesen[0])
    if agirliklar and len(agirliklar) == len(KRITERLER) and sum(agirliklar) > 0:
        w = np.array(agirliklar, float) / sum(agirliklar)
    else:
        w = ahp_agirlik(AHP_MATRIS)['agirlik']
    yon = np.array([YON[k] for k in KRITERLER])
    X = df[KRITERLER].astype(float).values
    norm = np.sqrt((X ** 2).sum(axis=0))
    norm[norm == 0] = 1
    V = X / norm * w
    ideal = np.where(yon > 0, V.max(axis=0), V.min(axis=0))
    anti = np.where(yon > 0, V.min(axis=0), V.max(axis=0))
    pos = (V[i] - ideal) ** 2
    neg = (V[i] - anti) ** 2
    d_pos, d_neg = float(np.sqrt(pos.sum())), float(np.sqrt(neg.sum()))
    c = d_neg / (d_pos + d_neg) if (d_pos + d_neg) else 0.0
    puanlar = topsis(X, w, yon)
    sira = int((puanlar > puanlar[i]).sum() + 1)
    mevcut = df['mevcut_skor'].values
    mevcut_sira = int((mevcut > mevcut[i]).sum() + 1)
    kriterler = []
    for j, k in enumerate(KRITERLER):
        kol = X[:, j]
        # aciliyet yüzdeliği: fayda kriterinde değeri düşük, maliyet kriterinde değeri yüksek sahaların oranı
        yuzdelik = float((kol < kol[i]).mean() if yon[j] > 0 else (kol > kol[i]).mean()) * 100
        kriterler.append({
            'kriter': k, 'ad': KRITER_ADI[k], 'yon': 'fayda' if yon[j] > 0 else 'maliyet',
            'agirlik': round(float(w[j]), 4), 'deger': round(float(kol[i]), 2),
            'medyan': round(float(np.median(kol)), 2), 'en_kotu': round(float(kol.max() if yon[j] > 0 else kol.min()), 2),
            'aciliyet_yuzdelik': round(yuzdelik, 1),
            'v': round(float(V[i, j]), 5), 'ideal': round(float(ideal[j]), 5), 'anti': round(float(anti[j]), 5),
            'katki_dpos': round(float(pos[j]), 6), 'katki_dneg': round(float(neg[j]), 6),
        })
    return {
        'site_id': df.at[i, 'site_id'], 'il': df.at[i, 'il'], 'saha_sayisi': int(len(df)),
        'topsis': round(c, 4), 'topsis_sira': sira, 'mevcut_sira': mevcut_sira,
        'mevcut_skor': round(float(mevcut[i]), 2), 'd_pos': round(d_pos, 5), 'd_neg': round(d_neg, 5),
        'kriterler': kriterler,
    }
