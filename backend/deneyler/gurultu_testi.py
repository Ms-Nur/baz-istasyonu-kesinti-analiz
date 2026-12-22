"""Deney 7 - Gürültü ve dayanıklılık testi.

Yapay veride "doğru cevap" bilinir: örnekler (enerji kesintileri) ve etiketleri
(backup < 60 dk) TEMİZ veriden alınır; her örneğin özellikleri ise kontrollü oranda
bozulmuş GEÇMİŞ kayıtlardan hesaplanır (gerçekte sistemin gördüğü kirli geçmiş). Her enerji kesintisi kaydı p olasılıkla şu 4 hatadan birine uğrar:

  eksik_mains       mains alarmı eşleşmedi -> backup bilinmiyor (boş)
  saat_kaymasi      mains/kesinti saatleri kaydı -> backup ±15-60 dk sapar
  yanlis_kok_sebep  kesinti enerji dışı bir sebeple kaydedildi -> enerji listesinden düşer
  anlik_alarm       kayıttan sonraki 1-10 gün içinde sahte, 0-10 dk backup'lı anlık enerji
                    kaydı eklenir (alarm tekrarı; geleceğe ait bilgi geçmişe taşınmaz)

p = %0, 5, 10, 15, 20, 25, 30 için kural tabanlı yöntem ile Random Forest'ın test F1'i
(TEKRAR farklı tohumla ortalama ± std) ölçülür.

Çalıştırma:  cd backend && DATABASE_URL=... python -m deneyler.gurultu_testi
"""
import time

import numpy as np
import pandas as pd

from analitik import aku_ml
from deneyler.ortak import baglanti, kesintiler, sonuc_yaz

ORANLAR = [0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30]
TEKRAR = 5
HATA_TURLERI = ['eksik_mains', 'saat_kaymasi', 'yanlis_kok_sebep', 'anlik_alarm']


def _dk_metin(dk):
    if dk is None or (isinstance(dk, float) and np.isnan(dk)):
        return None
    dk = max(0, int(round(dk)))
    return f'{dk // 60:02d}:{dk % 60:02d}:00'


def bozuk_kopya(df: pd.DataFrame, p: float, rng: np.random.Generator) -> pd.DataFrame:
    d = df.copy()
    from analitik.aku_ml import aku_enerji_maskesi
    enerji = aku_enerji_maskesi(d)
    idx = d.index[enerji & (rng.random(len(d)) < p)]
    ekler = []
    for i in idx:
        tur = HATA_TURLERI[rng.integers(len(HATA_TURLERI))]
        dk = aku_ml.backup_dakika(d.at[i, 'backup'])
        if tur == 'eksik_mains':
            d.at[i, 'backup'] = None
        elif tur == 'saat_kaymasi' and dk is not None:
            d.at[i, 'backup'] = _dk_metin(dk + rng.choice([-1, 1]) * rng.uniform(15, 60))
        elif tur == 'yanlis_kok_sebep':
            d.at[i, 'problem_turu'] = 'HW RRU'
        elif tur == 'anlik_alarm':
            r = d.loc[i].copy()
            r['tarih'] = (pd.to_datetime(r['tarih']) + pd.Timedelta(days=int(rng.integers(1, 11)))).strftime('%Y-%m-%d')
            r['backup'] = _dk_metin(rng.uniform(0, 10))
            ekler.append(r)
    if ekler:
        d = pd.concat([d, pd.DataFrame(ekler)], ignore_index=True)
    return d


def bozuk_ozellikler(temiz: pd.DataFrame, bozuk_df: pd.DataFrame) -> pd.DataFrame:
    """Temiz örnek kümesi (site, kesit, etiket) için özellikleri bozuk geçmişten hesaplar."""
    d = aku_ml.hazirla(bozuk_df)
    gruplar = {s: g.sort_values('tarih') for s, g in d.groupby('site_id')}
    satirlar = []
    for _, r in temiz.iterrows():
        g = gruplar.get(r['site_id'])
        if g is None:
            continue
        satirlar.append({'site_id': r['site_id'], 'kesit': r['kesit'], 'etiket': r['etiket'],
                         **aku_ml.ozellikler(g, r['kesit'], r['kesit'].month)})
    return pd.DataFrame(satirlar)


def hesapla(df: pd.DataFrame, tekrar: int = TEKRAR, ilerleme=None) -> dict:
    """Gürültü deneyini verilen kesinti tablosu üzerinde çalıştırır ve sonuç sözlüğünü döner
    (komut satırı ve sunucudaki otomatik güncelleme aynı fonksiyonu kullanır)."""
    t0 = time.time()
    temiz = aku_ml.veri_seti_olustur(df)
    test_bas = pd.Timestamp(f"{pd.to_datetime(df['tarih']).max().year}-01-01")
    satirlar = []
    for i, p in enumerate(ORANLAR):
        f1 = {'kural': [], 'rf': [], 'lr': []}
        for t in range(tekrar):
            rng = np.random.default_rng(1000 + t)
            veri = bozuk_ozellikler(temiz, bozuk_kopya(df, p, rng)) if p > 0 else temiz
            s = aku_ml.degerlendir(veri, test_bas, seed=t)['yontemler']
            f1['kural'].append(s['Kural tabanlı (son 3 ort. ≤ 60 dk)']['f1'])
            f1['rf'].append(s['Random Forest']['f1'])
            f1['lr'].append(s['Lojistik Regresyon']['f1'])
        satir = {'hata_orani': p}
        for k, v in f1.items():
            satir[f'{k}_f1'] = round(float(np.mean(v)), 3)
            satir[f'{k}_std'] = round(float(np.std(v)), 3)
        satirlar.append(satir)
        print(satir, f'({time.time() - t0:.0f} sn)', flush=True)
        if ilerleme:
            ilerleme((i + 1) / len(ORANLAR))
    return {
        'aciklama': 'Geçmiş enerji kesintisi kayıtlarının p oranı bozulduğunda "sonraki kesintide backup < 60 dk" '
                    'tahmininin test F1 skoru (örnek ve etiketler temiz veriden). Hata türleri: ' + ', '.join(HATA_TURLERI) + '.',
        'tekrar': tekrar, 'test_baslangic': str(test_bas.date()), 'sonuclar': satirlar,
        'sure_sn': round(time.time() - t0),
    }


def main():
    conn = baglanti()
    df = kesintiler(conn)
    conn.close()
    sonuc_yaz('gurultu', hesapla(df))


if __name__ == '__main__':
    main()
