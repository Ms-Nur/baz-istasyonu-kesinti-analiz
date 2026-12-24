"""Makine öğrenmesi ile akü arıza (kısa backup) tahmini.

Problem: Bir sahada BİR SONRAKİ enerji kesintisinde backup süresi KRITIK_DK (60 dk)
veya altında kalacak mı? (İkili sınıflandırma; 1 = "akü yetersiz, saha 1 saat
içinde kesilir"). Kesintinin NE ZAMAN olacağı (şebeke) değil, olduğunda akünün
yetip yetmeyeceği tahmin edilir; bu, akü değişim/bakım kararının asıl sorusudur.

Örnekleme: Backup'ı bilinen her enerji kesintisi bir örnektir. Özellikler YALNIZCA
o kesintiden önceki kayıtlardan hesaplanır (geleceğe sızıntı yok); etiket, o
kesintideki gerçek backup < 60 dk olup olmadığıdır (revizedeki "<1 Saat Altı" kırılımıyla aynı).
Geçiş noktası ve smallcell elektrik kesintileri hariçtir (aku_enerji_maskesi).

Karşılaştırılan yöntemler
- Kural tabanlı (sistemin mevcut Akü Takip mantığı): son 3 enerji kesintisinin
  ortalama backup'ı <= 60 dk ise "kritik" (Akü Takip kuralı).
- Lojistik Regresyon (standartlaştırılmış özellikler, dengeli sınıf ağırlığı)
- Random Forest (300 ağaç, dengeli sınıf ağırlığı)

Değerlendirme: zamana göre ayrım (eğitim: test başlangıcı öncesi kesintiler,
test: sonrası); Precision / Recall / F1 / ROC-AUC / PR-AUC.
"""
from __future__ import annotations

import os

import math
import numpy as np
import pandas as pd

KRITIK_DK = 60
MIN_GECMIS = 1      # örnek olabilmesi için sahanın önceki (backup'ı bilinen) enerji kesintisi sayısı
# Backup geçmişine bakan özellikler yalnız kesitten geriye bu kadar ay içinden hesaplanır (0 = tüm geçmiş).
# Aynı tanım hem öğrenme örneklerine hem bugünkü tahmine uygulanır (eğitim/tahmin tutarlılığı).
PENCERE_AY = int(os.environ.get('ML_PENCERE_AY', '12'))
TEMEL_OZELLIKLER = [
    'son3_ort_backup', 'son_backup', 'min_backup_son5', 'backup_egim',
    'enerji_90g', 'enerji_365g', 'kisa_backup_orani', 'tum_kesinti_90g',
    'gun_son_backup', 'aku_lityum', 'aku_vla', 'aku_yok', 'aku_adet',
    'ay_sin', 'ay_cos', 'gelir_log', 'spof',
]
# Yakın dönem özellikleri (son 3 ayda en düşük backup, son 6 ayda kısa backup oranı) denendi:
# iki farklı test döneminde F1'i artırmadı (12 ay pencere tek başına daha iyi), bu yüzden modele girmiyor;
# hesaplanmaya devam eder, deney karşılaştırmasında kullanılabilir.
YAKIN_OZELLIKLER = ['min_backup_3ay', 'kisa_orani_6ay']
OZELLIKLER = list(TEMEL_OZELLIKLER)
OZELLIK_ACIKLAMA = {
    'son3_ort_backup': 'Son 3 enerji kesintisinin ort. backup (dk)',
    'son_backup': 'Son enerji kesintisinin backup (dk)',
    'min_backup_son5': 'Son 12 ayın son 5 kesintisinde en düşük backup (dk)',
    'backup_egim': 'Backup eğilimi (dk/gün, son 5 kesinti)',
    'enerji_90g': 'Son 90 günde enerji kesintisi sayısı',
    'enerji_365g': 'Son 365 günde enerji kesintisi sayısı',
    'kisa_backup_orani': 'Son 12 ayda backup < 60 dk oranı',
    'tum_kesinti_90g': 'Son 90 günde tüm kesinti sayısı',
    'gun_son_backup': 'Son ölçülen backup üzerinden geçen gün',
    'aku_lityum': 'Akü tipi: Lityum', 'aku_vla': 'Akü tipi: VLA', 'aku_yok': 'Akü yok',
    'aku_adet': 'Akü adedi', 'ay_sin': 'Mevsim (sin)', 'ay_cos': 'Mevsim (cos)',
    'gelir_log': 'log(gelir)', 'spof': 'SPOF',
    'min_backup_3ay': 'Son 3 ayda en düşük backup (dk)', 'kisa_orani_6ay': 'Son 6 ayda backup < 60 dk oranı',
}


def aku_enerji_maskesi(df: pd.DataFrame) -> pd.Series:
    """Sahanın kendi aküsünü ölçen enerji kesintileri: problem türü ELEKTRIK; geçiş noktası
    (TR geçiş noktasının enerjisi kesilir) ve smallcell kesintileri (smallcell'de akü backup'ı
    analiz dışı) hariç."""
    pt = df['problem_turu'].fillna('').astype(str).str.upper()
    m = pt.str.contains('ELEKTRIK') & ~pt.str.contains('GEÇİŞ|GECIS')
    for kol in ('kok_sebep', 'alt_kirilim'):
        if kol in df.columns:
            m &= ~df[kol].fillna('').astype(str).str.upper().str.contains('SMALLCELL')
    return m


def backup_dakika(v):
    """'HH:MM:SS' / 'HH:MM' -> dakika; çözülemezse None."""
    try:
        if v is None or str(v).strip() in ('', '-', 'None', 'nan', 'NaT'):
            return None
        p = str(v).strip().split(':')
        return int(p[0]) * 60 + int(p[1])
    except Exception:
        return None


def _aku_coz(s):
    s = str(s or '').strip()
    if ':' in s:
        tip, adet = s.split(':', 1)
        try:
            return tip.strip().upper(), float(adet)
        except ValueError:
            return tip.strip().upper(), 0.0
    return '', 0.0


def gun_devri_maskesi(df: pd.DataFrame) -> pd.Series:
    """True = gün devreden kesintinin DEVAM satırı (ertesi gün 00:00'da başlayan, önceki gün 23:59'da biten satırın
    devamı). Bu satırda aynı backup tekrar yazılır; saha bir kez kesilmiştir. Kolonlar yoksa hepsi False."""
    if df.empty or 'kesinti_baslangic' not in df or 'kesinti_bitis' not in df:
        return pd.Series(False, index=df.index)
    def dk(v):
        try:
            p = str(v).strip().split(':'); return int(p[0]) * 60 + int(p[1])
        except Exception:
            return None
    t = pd.to_datetime(df['tarih'], errors='coerce')
    sira = pd.DataFrame({'s': df['site_id'], 't': t}).sort_values(['s', 't']).index
    s_, t_ = df.loc[sira, 'site_id'], t.loc[sira]
    bas = df.loc[sira, 'kesinti_baslangic'].map(dk)
    bit = df.loc[sira, 'kesinti_bitis'].map(dk)
    devam = (s_ == s_.shift(1)) & ((t_ - t_.shift(1)).dt.days == 1) & (bas == 0) & (bit.shift(1) >= 23 * 60 + 59)
    return devam.reindex(df.index).fillna(False).astype(bool)


def hazirla(df: pd.DataFrame) -> pd.DataFrame:
    """kesintiler tablosundan gerekli kolonları normalize eder. Gün devreden kesintinin devam satırı atılır
    (saha bir kez kesilmiş, backup bir kez basar)."""
    d = df[~gun_devri_maskesi(df)].copy()
    d['tarih'] = pd.to_datetime(d['tarih'], errors='coerce')
    d = d.dropna(subset=['tarih', 'site_id'])
    d['enerji'] = aku_enerji_maskesi(d)
    d['backup_dk'] = d['backup'].map(backup_dakika)
    return d.sort_values('tarih')


def _egim(t, y):
    if len(t) < 2:
        return 0.0
    x = (t - t.min()).dt.days.astype(float).values
    if np.ptp(x) == 0:
        return 0.0
    return float(np.polyfit(x, np.asarray(y, float), 1)[0])


def alti_ay_siniri(t: pd.Timestamp) -> pd.Timestamp:
    """Akü Takip listesinin "son 6 ay" sınırı: referans günün ayının 1'inden 5 ay geri (o ay dahil 6 takvim ayı).
    Akü Takip, Genel Saha Backup ve ML'deki kural karşılaştırması aynı sınırı kullanır."""
    t = pd.Timestamp(t)
    return t.normalize().replace(day=1) - pd.DateOffset(months=5)


def ozellikler(g: pd.DataFrame, t: pd.Timestamp, ay: int, pencere_ay: int = None) -> dict:
    """Bir sahanın t anından ÖNCEKİ kayıtlarından özellik vektörü (g: sahanın kesintileri).
    Backup geçmişi yalnız t'den geriye pencere_ay ay içinden alınır (0 = tüm geçmiş)."""
    pencere_ay = PENCERE_AY if pencere_ay is None else pencere_ay
    en = g[g['enerji']]
    once_en = en[en['tarih'] < t]
    once_tum = g[g['tarih'] < t]
    olculen = once_en.dropna(subset=['backup_dk'])
    if pencere_ay:
        olculen = olculen[olculen['tarih'] >= t - pd.DateOffset(months=pencere_ay)]
    b3 = olculen[olculen['tarih'] >= t - pd.DateOffset(months=3)]['backup_dk']
    b6 = olculen[olculen['tarih'] >= t - pd.DateOffset(months=6)]['backup_dk']
    bk = olculen['backup_dk']
    son3, son5 = bk.tail(3), olculen.tail(5)
    # Akü tipi/adedi, gelir, SPOF: kesit anında bilinen son kayıttan (geleceğe ait bilgi sızmasın;
    # ör. 2026'da değişen akü 2024 örneklerine yansımasın). Kesit öncesi kayıt yoksa sahanın ilk kaydı.
    ilk = once_tum.iloc[-1] if len(once_tum) else g.iloc[0]
    tip, adet = _aku_coz(ilk.get('aku_bilgisi'))
    gelir = pd.to_numeric(ilk.get('gelir'), errors='coerce')
    spof = pd.to_numeric(ilk.get('spof'), errors='coerce')
    return {
        'son3_ort_backup': float(son3.mean()) if len(son3) else np.nan,
        'son_backup': float(bk.iloc[-1]) if len(bk) else np.nan,
        'min_backup_son5': float(son5['backup_dk'].min()) if len(son5) else np.nan,
        'backup_egim': _egim(son5['tarih'], son5['backup_dk']) if len(son5) >= 2 else 0.0,
        'enerji_90g': int((once_en['tarih'] >= t - pd.Timedelta(days=90)).sum()),
        'enerji_365g': int((once_en['tarih'] >= t - pd.Timedelta(days=365)).sum()),
        'kisa_backup_orani': float((bk < KRITIK_DK).mean()) if len(bk) else 0.0,
        'tum_kesinti_90g': int((once_tum['tarih'] >= t - pd.Timedelta(days=90)).sum()),
        'gun_son_backup': float((t - olculen['tarih'].max()).days) if len(olculen) else 999.0,
        'aku_lityum': int('LITYUM' in tip or 'LİTYUM' in tip), 'aku_vla': int('VLA' in tip),
        'aku_yok': int(not tip or 'DEĞİL' in tip or 'DEGIL' in tip), 'aku_adet': adet,
        'ay_sin': math.sin(2 * math.pi * ay / 12), 'ay_cos': math.cos(2 * math.pi * ay / 12),
        'gelir_log': math.log1p(gelir) if pd.notna(gelir) else 0.0,
        'spof': float(spof) if pd.notna(spof) else 0.0,
        'min_backup_3ay': float(b3.min()) if len(b3) else np.nan,
        'kisa_orani_6ay': float((b6 < KRITIK_DK).mean()) if len(b6) else 0.0,
    }


def veri_seti_olustur(df: pd.DataFrame, pencere_ay: int = None) -> pd.DataFrame:
    """Her (backup'ı bilinen) enerji kesintisi için: önceki kayıtlardan özellikler + etiket."""
    d = hazirla(df)
    satirlar = []
    for site, g in d.groupby('site_id'):
        g = g.sort_values('tarih')
        olaylar = g[g['enerji']].dropna(subset=['backup_dk'])
        # aynı gün parçalanmış satırlar tek olay sayılır
        olaylar = olaylar.drop_duplicates(subset=['tarih'], keep='first')
        for i, (_, e) in enumerate(olaylar.iterrows()):
            if i < MIN_GECMIS:
                continue
            r = {'site_id': site, 'kesit': e['tarih'], **ozellikler(g, e['tarih'], e['tarih'].month, pencere_ay)}
            r['gercek_backup'] = float(e['backup_dk'])
            r['etiket'] = int(e['backup_dk'] < KRITIK_DK)
            satirlar.append(r)
    return pd.DataFrame(satirlar)


def kural_tahmin(X: pd.DataFrame) -> np.ndarray:
    """Sistemin mevcut kuralı (Akü Takip ekranıyla aynı): son 3 enerji kesintisi ort. backup <= 60 dk -> kritik."""
    return (X['son3_ort_backup'].fillna(1e9) <= KRITIK_DK).astype(int).values


def _matris(X: pd.DataFrame) -> np.ndarray:
    M = X[OZELLIKLER].copy()
    # Hiç enerji kesintisi yoksa backup 'bilinmiyor' -> yüksek (güvenli) değer
    for k in ('son3_ort_backup', 'son_backup', 'min_backup_son5', 'min_backup_3ay'):
        if k in M:
            M[k] = M[k].fillna(600.0)
    return M.fillna(0.0).values.astype(float)


def modeller(seed=42):
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return {
        'Lojistik Regresyon': make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight='balanced')),
        'Random Forest': RandomForestClassifier(n_estimators=300, min_samples_leaf=3, class_weight='balanced_subsample',
                                                random_state=seed, n_jobs=-1),
    }


def metrikler(y, tahmin, olasilik=None) -> dict:
    from sklearn.metrics import precision_score, recall_score, f1_score, roc_auc_score, average_precision_score
    m = {
        'precision': round(float(precision_score(y, tahmin, zero_division=0)), 3),
        'recall': round(float(recall_score(y, tahmin, zero_division=0)), 3),
        'f1': round(float(f1_score(y, tahmin, zero_division=0)), 3),
        'tp': int(((tahmin == 1) & (y == 1)).sum()), 'fp': int(((tahmin == 1) & (y == 0)).sum()),
        'fn': int(((tahmin == 0) & (y == 1)).sum()), 'tn': int(((tahmin == 0) & (y == 0)).sum()),
    }
    if olasilik is not None and len(set(y)) > 1:
        m['roc_auc'] = round(float(roc_auc_score(y, olasilik)), 3)
        m['pr_auc'] = round(float(average_precision_score(y, olasilik)), 3)
    return m


def esik_sec(model, egitim: pd.DataFrame, seed=42) -> float:
    """Karar eşiği: eğitim döneminin son %25'i doğrulama olarak ayrılır, model ilk
    %75'te eğitilip doğrulamada F1'i en yüksek yapan eşik seçilir (test verisine
    bakılmaz). Dengesiz sınıflarda sabit 0,5 eşiği recall'u çok düşürür."""
    from sklearn.base import clone
    from sklearn.metrics import f1_score
    kesitler = np.sort(egitim['kesit'].unique())
    if len(kesitler) < 8:
        return 0.5
    sinir = kesitler[int(len(kesitler) * 0.75)]
    a, b = egitim[egitim['kesit'] < sinir], egitim[egitim['kesit'] >= sinir]
    if a['etiket'].nunique() < 2 or b['etiket'].sum() == 0:
        return 0.5
    m = clone(model).fit(_matris(a), a['etiket'].values)
    p = m.predict_proba(_matris(b))[:, 1]
    adaylar = np.unique(np.round(p, 3))
    en_iyi = max(adaylar, key=lambda e: f1_score(b['etiket'].values, (p >= e).astype(int), zero_division=0))
    return float(en_iyi)


def degerlendir(veri: pd.DataFrame, test_baslangic, seed=42) -> dict:
    """Zamana göre ayrımla kural tabanlı ve ML modellerini karşılaştırır."""
    test_baslangic = pd.Timestamp(test_baslangic)
    egitim = veri[veri['kesit'] < test_baslangic]
    test = veri[veri['kesit'] >= test_baslangic]
    ytr, yte = egitim['etiket'].values, test['etiket'].values
    sonuc = {
        'egitim_ornek': int(len(egitim)), 'test_ornek': int(len(test)),
        'egitim_pozitif': int(ytr.sum()), 'test_pozitif': int(yte.sum()),
        'test_pozitif_orani': round(float(yte.mean()), 3) if len(yte) else None,
        'yontemler': {'Kural tabanlı (son 3 ort. ≤ 60 dk)': metrikler(yte, kural_tahmin(test))},
    }
    onem = None
    if len(set(ytr)) > 1 and len(test):
        for ad, m in modeller(seed).items():
            esik = esik_sec(m, egitim, seed)
            m.fit(_matris(egitim), ytr)
            p = m.predict_proba(_matris(test))[:, 1]
            sonuc['yontemler'][ad] = dict(metrikler(yte, (p >= esik).astype(int), p), esik=round(esik, 3))
            if ad == 'Random Forest':
                onem = sorted(zip(OZELLIKLER, m.feature_importances_), key=lambda x: -x[1])
    if onem:
        sonuc['ozellik_onemi'] = [{'ozellik': k, 'aciklama': OZELLIK_ACIKLAMA[k], 'onem': round(float(v), 4)}
                                  for k, v in onem]
    return sonuc


def risk_nedenleri(r) -> list:
    """Bir sahanın ML riskini en çok etkileyen özelliklerin okunur özeti (en fazla 3). Modelin en önemli
    özellikleri (son 3 ort., son backup, son 5'te en düşük, kısa backup oranı, eğilim, akü) eşiklere göre
    yorumlanır; '+' riski artıran, '−' azaltan etken."""
    def v(k):
        x = r.get(k)
        return None if x is None or (isinstance(x, float) and np.isnan(x)) else float(x)
    n = []
    sb, mn, s3, ko, eg, ad = v('son_backup'), v('min_backup_son5'), v('son3_ort_backup'), v('kisa_backup_orani'), v('backup_egim'), v('aku_adet')
    if sb is not None and sb < KRITIK_DK:
        n.append((3, '+', f'Son kesintide backup {sb:.0f} dk ({KRITIK_DK} dk altı)'))
    elif sb is not None and sb < KRITIK_DK + 15:
        n.append((2.5, '+', f'Son kesintide backup {sb:.0f} dk, sınıra çok yakın'))
    if mn is not None and mn < KRITIK_DK and (sb is None or mn < sb):
        n.append((2.6, '+', f'Son 5 kesintide en düşük backup {mn:.0f} dk'))
    if ko is not None and ko >= 0.3:
        n.append((2.2, '+', f'Son {PENCERE_AY or "tüm"} ay kesintilerinde {KRITIK_DK} dk altı oranı %{ko * 100:.0f}' if PENCERE_AY else f'Geçmiş kesintilerde {KRITIK_DK} dk altı oranı %{ko * 100:.0f}'))
    if eg is not None and eg <= -0.1:
        n.append((2.0, '+', f'Backup düşüyor (ayda ~{abs(eg) * 30:.0f} dk)'))
    if s3 is not None and s3 <= KRITIK_DK:
        n.append((1.8, '+', f'Son 3 ortalama {s3:.0f} dk'))
    if r.get('aku_yok'):
        n.append((1.5, '+', 'Akü bilgisi yok'))
    if eg is not None and eg >= 0.1:
        n.append((1.6, '−', f'Backup artıyor (ayda ~{eg * 30:.0f} dk)'))
    if ko is not None and ko == 0 and (sb is None or sb >= KRITIK_DK):
        n.append((1.4, '−', f'Son {PENCERE_AY} ayda hiçbir kesintide {KRITIK_DK} dk altına inmemiş' if PENCERE_AY else f'Hiçbir kesintide {KRITIK_DK} dk altına inmemiş'))
    if s3 is not None and s3 >= 2 * KRITIK_DK:
        n.append((1.3, '−', f'Son 3 ortalama {s3:.0f} dk, sınırın çok üstünde'))
    if ad is not None and ad >= 8:
        n.append((1.0, '−', f'{ad:.0f} adet akü'))
    n.sort(key=lambda x: -x[0])
    return [f'{isaret} {metin}' for _, isaret, metin in n[:3]]


def guncel_risk(df: pd.DataFrame, veri: pd.DataFrame, seed=42, ilk_n=20) -> list:
    """Tüm veriyle eğitilen RF ile: sahada bugün enerji kesilirse backup < 60 dk olma olasılığı."""
    if veri.empty or veri['etiket'].nunique() < 2:
        return []
    rf = modeller(seed)['Random Forest']
    rf.fit(_matris(veri), veri['etiket'].values)
    d = hazirla(df)
    simdi_t = d['tarih'].max() + pd.Timedelta(days=1)
    satirlar = []
    for site, g in d.groupby('site_id'):
        g = g.sort_values('tarih')
        if g['enerji'].sum() == 0:
            continue
        r = {'site_id': site, **ozellikler(g, simdi_t, simdi_t.month)}
        b = g.iloc[-1]
        r.update({'il': b.get('il'), 'cluster': b.get('cluster'), 'aku_bilgisi': b.get('aku_bilgisi')})
        satirlar.append(r)
    simdi = pd.DataFrame(satirlar)
    if simdi.empty:
        return []
    simdi['olasilik'] = rf.predict_proba(_matris(simdi))[:, 1]
    simdi['kural'] = kural_tahmin(simdi)
    out = []
    sirali = simdi.sort_values('olasilik', ascending=False)
    for _, r in (sirali if ilk_n is None else sirali.head(ilk_n)).iterrows():
        out.append({
            'site_id': r['site_id'], 'il': r['il'], 'cluster': r['cluster'], 'aku_bilgisi': r['aku_bilgisi'],
            'olasilik': round(float(r['olasilik']), 3), 'kural_kritik': bool(r['kural']),
            'son3_ort_backup': None if pd.isna(r['son3_ort_backup']) else round(float(r['son3_ort_backup']), 1),
            'son_backup': None if pd.isna(r['son_backup']) else round(float(r['son_backup']), 1),
            'backup_egim': round(float(r['backup_egim']), 3),
            'min_backup_son5': None if pd.isna(r['min_backup_son5']) else round(float(r['min_backup_son5']), 1),
            'kisa_backup_orani': None if pd.isna(r['kisa_backup_orani']) else round(float(r['kisa_backup_orani']), 3),
            'nedenler': risk_nedenleri(r),
        })
    return out


def analiz(df: pd.DataFrame, test_baslangic=None) -> dict:
    d = hazirla(df)
    if d.empty:
        return {'hata': 'Kesinti verisi yok'}
    if test_baslangic is None:
        # Son yılın başı test; yeterli veri yoksa son %25'lik dilim
        son_yil = int(d['tarih'].max().year)
        test_baslangic = pd.Timestamp(f'{son_yil}-01-01')
        if test_baslangic <= d['tarih'].min() + pd.Timedelta(days=180):
            test_baslangic = d['tarih'].min() + (d['tarih'].max() - d['tarih'].min()) * 0.75
    veri = veri_seti_olustur(df)
    if veri.empty:
        return {'hata': 'Örnek oluşturulamadı'}
    sonuc = degerlendir(veri, test_baslangic)
    sonuc.update({
        'tanim': {'kritik_dk': KRITIK_DK, 'min_gecmis': MIN_GECMIS,
                  'test_baslangic': str(pd.Timestamp(test_baslangic).date()),
                  'veri_araligi': [str(d['tarih'].min().date()), str(d['tarih'].max().date())]},
    })
    tum = guncel_risk(df, veri, ilk_n=None)
    sonuc['guncel_risk'] = tum[:20]          # Akademik Analiz ekranı (ilk 20) — değişmedi
    sonuc['tum_risk'] = tum                  # Akü Takip: tüm sahalar için ML risk sütunu/sekmesi
    return sonuc
