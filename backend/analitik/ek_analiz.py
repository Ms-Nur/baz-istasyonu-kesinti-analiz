"""Analiz Dashboard ve Akü Takip için ek analizler.

Hepsi kesintiler tablosundaki mevcut kolonlardan hesaplanır; yükleme ya da mevcut
hesaplama mantığını değiştirmez.

- saat_gun        : kesinti başlangıç saati / devam eden kesinti × haftanın günü
- mttr_mtbf       : kök sebep ya da cluster bazında onarım süresi ve iki kesinti arası gün
- kutu            : kök sebebe göre kesinti süresi dağılımı (kutu grafiği)
- pareto          : sahalara göre kesinti yoğunluğu + en çok kesilen sahalar
- backup_ihtiyac  : saha yük dosyası + enerji kesintileri -> teorik / gerçekleşen / ihtiyaç backup
"""
import math
import os
import pandas as pd

from analitik.aku_ml import aku_enerji_maskesi, backup_dakika

GUNLER = ['Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt', 'Paz']
SAAT_DILIM = ['00–03', '03–06', '06–09', '09–12', '12–15', '15–18', '18–21', '21–24']

# Üst kırılım -> ekranda gösterilen kök sebep grubu (renkler frontend'de sabit)
_UST_GRUP = {
    'enerji': 'Enerji', 'hw': 'HW', 'hw diğer': 'HW Diğer', 'transmisyon rl': 'Transmisyon',
    'transmisyon': 'Transmisyon', 'yüksek sıcaklık': 'Sıcaklık', 'fiber kesinti': 'Fiber', 'fiber': 'Fiber',
}
GRUP_SIRA = ['Enerji', 'HW', 'HW Diğer', 'Transmisyon', 'Sıcaklık', 'Fiber', 'Diğer']


def _ust_grup(v) -> str:
    return _UST_GRUP.get(str(v or '').strip().lower(), 'Diğer')


def _hazirla(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d['tarih_dt'] = pd.to_datetime(d['tarih'], errors='coerce')
    d = d[d['tarih_dt'].notna()]
    d['sure'] = pd.to_numeric(d['kesinti_sure_saat'], errors='coerce')
    d['grup'] = d['ust_kirilim'].map(_ust_grup)
    return d


def _saat(v):
    """'HH:MM' / 'HH:MM:SS' / 'YYYY-MM-DD HH:MM' -> ondalık saat."""
    s = str(v or '').strip()
    if not s or s in ('-', 'nan', 'None', 'NaT'):
        return None
    s = s.split(' ')[-1]
    try:
        p = s.split(':')
        return int(p[0]) + int(p[1]) / 60
    except Exception:
        return None


def saat_gun(df: pd.DataFrame, mod: str = 'baslangic', sadece_enerji: bool = True) -> dict:
    """mod='baslangic': kesinti yalnızca başladığı 3 saatlik dilime sayılır.
    mod='devam'     : kesinti sürdüğü HER dilime sayılır (07:00-17:00 -> 06-09, 09-12, 12-15, 15-18);
                      gece yarısını geçen kesinti ertesi günün dilimlerine taşar."""
    d = _hazirla(df)
    if sadece_enerji:
        d = d[d['grup'] == 'Enerji']
    M = [[0] * 8 for _ in range(7)]
    for _, r in d.iterrows():
        bas = _saat(r.get('kesinti_baslangic'))
        if bas is None:
            continue
        g0 = int(r['tarih_dt'].weekday())
        if mod != 'devam':
            M[g0][min(7, int(bas // 3))] += 1
            continue
        sure = r['sure'] if pd.notna(r['sure']) and r['sure'] > 0 else 0
        son = bas + min(sure, 72)              # en fazla 3 gün yayılır
        dilim = int(bas // 3)
        while dilim * 3 < son or dilim == int(bas // 3):
            M[(g0 + dilim // 8) % 7][dilim % 8] += 1
            dilim += 1
            if dilim * 3 >= son:
                break
    toplam = sum(map(sum, M))
    # en yoğun 2 ardışık dilim (okuma cümlesi için)
    kol = [sum(M[g][s] for g in range(7)) for s in range(8)]
    en = max(range(7), key=lambda s: kol[s] + kol[s + 1])
    hs = sum(M[g][s] for g in (5, 6) for s in (5, 6, 7)) / 2
    hi = sum(M[g][s] for g in range(5) for s in (5, 6, 7)) / 5
    return {'gunler': GUNLER, 'dilimler': SAAT_DILIM, 'matris': M, 'toplam': int(toplam), 'mod': mod,
            'yogun_aralik': f"{SAAT_DILIM[en][:2]}–{SAAT_DILIM[en + 1][-2:]}",
            'yogun_pay': round((kol[en] + kol[en + 1]) / toplam * 100, 1) if toplam else 0,
            'haftasonu_aksam_fark': round((hs / hi - 1) * 100, 1) if hi else 0}


def _site_araliklari(d: pd.DataFrame) -> pd.Series:
    """Her saha için ardışık kesintiler arası ortalama gün (en az 2 kesinti)."""
    def ort(s):
        t = s.sort_values().drop_duplicates()
        return t.diff().dt.days.dropna().mean() if len(t) >= 2 else None
    return d.groupby('site_id')['tarih_dt'].apply(ort).dropna()


def mttr_mtbf(df: pd.DataFrame, grup: str = 'kok') -> list:
    d = _hazirla(df)
    anahtar = 'grup' if grup == 'kok' else 'cluster'
    sonuc = []
    gruplar = GRUP_SIRA if grup == 'kok' else sorted(d['cluster'].dropna().unique())
    for g in gruplar:
        x = d[d[anahtar] == g]
        if x.empty:
            continue
        ara = _site_araliklari(x)
        satir = {'ad': g, 'adet': int(len(x)), 'mttr': round(float(x['sure'].mean()), 2),
                 'medyan': round(float(x['sure'].median()), 2),
                 'mtbf': round(float(ara.mean()), 1) if len(ara) else None}
        if grup == 'kok':
            # en kötü cluster = bu kök sebepte iki kesinti arası süresi en kısa olan
            cl = []
            for c, xc in x.groupby('cluster'):
                a = _site_araliklari(xc)
                if len(a) >= 2:
                    cl.append((a.mean(), c))
            satir['en_kotu_cluster'] = min(cl)[1] if cl else '-'
        sonuc.append(satir)
    return sonuc


def diger_kapsam(df: pd.DataFrame) -> list:
    """'Diğer' grubuna düşen üst kırılımlar (ekranda parantez içinde gösterilir)."""
    d = _hazirla(df)
    return sorted(str(x) for x in d.loc[d['grup'] == 'Diğer', 'ust_kirilim'].dropna().unique() if str(x).strip())


def kutu(df: pd.DataFrame) -> list:
    d = _hazirla(df)
    sonuc = []
    for g in GRUP_SIRA:
        s = d.loc[d['grup'] == g, 'sure'].dropna()
        s = s[s > 0]
        if len(s) < 5:
            continue
        q1, md, q3 = s.quantile([.25, .5, .75])
        iqr = q3 - q1
        ic = s[(s >= q1 - 1.5 * iqr) & (s <= q3 + 1.5 * iqr)]
        aykiri = sorted(s[s > q3 + 1.5 * iqr].tolist(), reverse=True)
        sonuc.append({'ad': g, 'adet': int(len(s)), 'q1': round(q1, 2), 'medyan': round(md, 2), 'q3': round(q3, 2),
                      'min': round(float(ic.min()), 2), 'max': round(float(ic.max()), 2),
                      'aykiri': [round(v, 2) for v in aykiri[:12]], 'aykiri_sayi': len(aykiri)})
    return sonuc


def pareto(df: pd.DataFrame) -> dict:
    d = _hazirla(df)
    if d.empty:
        return {'sahalar': [], 'toplam': 0, 'kesim': 0, 'saha_sayisi': 0}
    ara = _site_araliklari(d)
    g = d.groupby('site_id')
    tablo = pd.DataFrame({
        'kesinti': g.size(),
        'sure': g['sure'].sum(),
        'data_kaybi': g.apply(lambda x: pd.to_numeric(x['data3g'], errors='coerce').fillna(0).sum()
                              + pd.to_numeric(x['data4g'], errors='coerce').fillna(0).sum()),
        'il': g['il'].agg(lambda s: s.mode().iat[0] if not s.mode().empty else ''),
        'ilce': g['ilce'].agg(lambda s: s.mode().iat[0] if not s.mode().empty else ''),
        'baskin': g['reason_yeni_format' if 'reason_yeni_format' in d.columns else 'alt_kirilim'].agg(lambda s: s.mode().iat[0] if not s.mode().empty else ''),
    }).sort_values(['kesinti', 'sure'], ascending=False)
    toplam = int(tablo['kesinti'].sum())
    tablo['birikimli'] = tablo['kesinti'].cumsum() / toplam * 100
    kesim = int((tablo['birikimli'] < 50).sum()) + 1
    sahalar = []
    for i, (sid, r) in enumerate(tablo.head(kesim).iterrows()):
        sahalar.append({'sira': i + 1, 'site_id': sid, 'il': r['il'], 'ilce': r['ilce'], 'kesinti': int(r['kesinti']),
                        'sure': round(float(r['sure']), 1), 'data_kaybi': round(float(r['data_kaybi']), 1),
                        'baskin': r['baskin'], 'birikimli': round(float(r['birikimli']), 1),
                        'aralik_gun': round(float(ara[sid]), 1) if sid in ara.index else None})
    return {'sahalar': sahalar, 'toplam': toplam, 'kesim': kesim, 'saha_sayisi': int(len(tablo)),
            'dagilim': tablo['kesinti'].astype(int).tolist()}


def saha_mtbf(df: pd.DataFrame, site_id: str):
    d = _hazirla(df[df['site_id'] == site_id])
    a = _site_araliklari(d)
    return round(float(a.iloc[0]), 1) if len(a) else None


# ---------------------------------------------------------------- akü: backup ihtiyaç analizi
KULLANILABILIR = float(os.getenv("AKU_KULLANILABILIR", "0.8"))  # kullanılabilir kapasite oranı (DoD); ortam değişkeniyle değiştirilebilir
SAGLIK_ESIK = 0.6             # gerçekleşen / teorik bunun altındaysa akü değişimi
PAY_DK = 30                   # ihtiyaç backup'a eklenen güvenlik payı
IHTIYAC_PENCERE_AY = int(os.environ.get('IHTIYAC_PENCERE_AY', '12'))  # ihtiyaç yalnız son N ayın olaylarından
HEDEF_KRITIK = float(os.environ.get('IHTIYAC_HEDEF_KRITIK', '0.90'))   # SPOF / yüksek gelirli saha: olayların %90'ı karşılansın
HEDEF_NORMAL = float(os.environ.get('IHTIYAC_HEDEF_NORMAL', '0.85'))   # diğer sahalar: %85
YUKSEK_GELIR = float(os.environ.get('IHTIYAC_YUKSEK_GELIR', '5000000'))  # bu gelirin üstü "yüksek gelir"
AZ_OLAY = 2                   # son 12 ayda bu sayı veya altı olay: ortalama + 'Uyarı'
MODUL_AH = 100                # kapasite artırımı 100 Ah modüllere yuvarlanır
JEN_AH = 400                  # eksik kapasite bunun üstündeyse jeneratör

YUK_KOLONLAR = {
    'site_id': ['saha id', 'site id', 'saha kodu', 'site_id'],
    'sehir': ['şehir', 'sehir', 'il', 'city'],
    'yuk_akim': ['yük akımı (a)', 'yük akımı', 'yuk akimi', 'yük akım', 'akım (a)'],
    'model': ['model adı', 'model adi', 'model'],
    'aku_kapasite': ['akü kapasitesi (ah)', 'akü kapasitesi', 'aku kapasitesi', 'kapasite (ah)'],
}


def yuk_dosyasi_oku(yol: str) -> pd.DataFrame:
    df = pd.read_excel(yol)
    kol = {c: str(c).strip().lower() for c in df.columns}
    es = {}
    for hedef, adlar in YUK_KOLONLAR.items():
        for c, k in kol.items():
            if k in adlar:
                es[c] = hedef
                break
    eksik = [h for h in YUK_KOLONLAR if h not in es.values()]
    if eksik:
        raise ValueError('Eksik kolon: ' + ', '.join(eksik))
    df = df.rename(columns=es)[list(YUK_KOLONLAR)]
    df['site_id'] = df['site_id'].astype(str).str.strip().str.upper()
    df['yuk_akim'] = pd.to_numeric(df['yuk_akim'], errors='coerce')
    df['aku_kapasite'] = pd.to_numeric(df['aku_kapasite'], errors='coerce')
    return df[(df['site_id'] != '') & (df['site_id'] != 'NAN')]


def _sure_dk(bas, bit):
    """'HH:MM' iki saat arası dakika (gece yarısını geçerse +24 saat). Biri yoksa None."""
    a, b = _saat(bas), _saat(bit)
    if a is None or b is None:
        return None
    f = (b - a) * 60
    return f + 1440 if f < 0 else f


def _saat_dk(v):
    """'21:54' / '21:54:00' / '0:00:00' → dakika (gün içi); okunamazsa None."""
    try:
        p = str(v).strip().split(':')
        return int(p[0]) * 60 + int(p[1])
    except Exception:
        return None


def enerji_olaylarini_birlestir(d: pd.DataFrame) -> pd.DataFrame:
    """Gün devreden enerji kesintisi revizede iki (veya daha fazla) satır olarak gelir: 1. gün kesinti 23:59'da
    biter, ertesi gün 00:00'da başlayan satıra aynı backup tekrar yazılır. Bu satırlar TEK olay sayılır:
    backup ilk günün backup'ı, kesik süre günlerin toplamıdır. (Aynı sahada ertesi gün 00:00 başlangıçlı satır
    ve önceki gün 23:59 bitişli satır varsa birleşir.)"""
    if d.empty:
        return d.assign(gun_sayisi=1)
    d = d.sort_values(['site_id', 'tarih_dt']).copy()
    bas_dk = d['kesinti_baslangic'].map(_saat_dk) if 'kesinti_baslangic' in d else pd.Series(None, index=d.index)
    bit_dk = d['kesinti_bitis'].map(_saat_dk) if 'kesinti_bitis' in d else pd.Series(None, index=d.index)
    onceki_site = d['site_id'].shift(1)
    onceki_t = d['tarih_dt'].shift(1)
    onceki_bit = bit_dk.shift(1)
    devam = (d['site_id'] == onceki_site) & ((d['tarih_dt'] - onceki_t).dt.days == 1) & (bas_dk == 0) & (onceki_bit >= 23 * 60 + 59)
    d['olay_no'] = (~devam).cumsum()
    g = d.groupby('olay_no', sort=False)
    out = g.agg(site_id=('site_id', 'first'), tarih=('tarih', 'first'), tarih_dt=('tarih_dt', 'first'),
                il=('il', 'first'), ilce=('ilce', 'first'), bkp=('bkp', 'first'), sure_dk=('sure_dk', 'sum'),
                gun_sayisi=('site_id', 'size'), son_tarih_dt=('tarih_dt', 'last'))
    for k in ('spof', 'gelir'):
        if k in d:
            out[k] = g[k].first()
    out['donus'] = out['bkp'] + out['sure_dk']
    return out.reset_index(drop=True)


def _agirlikli_yuzdelik(degerler, agirliklar, q):
    """Ağırlıklı yüzdelik (q: 0–1). Değerler küçükten büyüğe dizilir, birikimli ağırlık q'ya ulaştığı değer alınır."""
    v = pd.Series(degerler, dtype=float).reset_index(drop=True)
    w = pd.Series(agirliklar, dtype=float).reset_index(drop=True)
    sira = v.sort_values().index
    v, w = v[sira].values, w[sira].values
    bir = w.cumsum() / w.sum()
    i = int((bir >= q).argmax())
    return float(v[i])


def backup_ihtiyac(kes: pd.DataFrame, yuk: pd.DataFrame, il: str = None) -> dict:
    """Backup ihtiyaç analizi.
    Şebeke dönüş süresi (olay) = backup + sahanın kesik kaldığı süre; gün devreden kesinti tek olay.
    İhtiyaç = son 12 ayın olaylarında ağırlıklı yüzdelik: SPOF / yüksek gelirli sahada %95, diğerlerinde %90.
      Ağırlık: 6–12 ay önce 1, son 6 ay 2, sahanın son kesintisinden geriye 3 ay 3.
    Son 12 ayda 2 veya daha az olay: son olay son 1 ay içindeyse ihtiyaç = olayların ortalaması ve öneri 'Uyarı'
      (kritik öncelik verilmez); değilse hesaba katılmaz.
    Gerçek dayanım = akünün bittiği son 3 olayın backup ortalaması; eğilim önceki olaylarla karşılaştırılır."""
    d = kes[aku_enerji_maskesi(kes)].copy()
    # Backup 00:00 (akü hiç dayanmadı) sayılır; boş backup'lı kayıt (olmaması gerekir) hesaba girmez
    d['bkp'] = d['backup'].map(backup_dakika)
    d = d[d['bkp'].notna()].copy()
    d['sure_dk'] = pd.to_numeric(d['kesinti_sure_saat'], errors='coerce').fillna(0) * 60
    d['tarih_dt'] = pd.to_datetime(d['tarih'], errors='coerce')
    d = d[d['tarih_dt'].notna()]
    if il:
        d = d[d['il'] == il]
        yuk = yuk[yuk['sehir'] == il]
    ham_satir = int(len(d))
    d = enerji_olaylarini_birlestir(d)          # gün devri birleşik olaylar
    d = d.sort_values('tarih_dt')

    # --- yoğunluk matrisi: backup × açık (olay sayısı) ---
    bb = [0, 30, 60, 90, 120, 180, 10 ** 7]
    ab = [0, 30, 60, 120, 240, 480, 10 ** 7]
    bl = ['0–30', '30–60', '60–90', '90–120', '120–180', '180+']
    al = ['0–30', '30–60', '60–120', '120–240', '240–480', '480+']
    bi = pd.cut(d['bkp'], bb, right=False, labels=bl)
    ai = pd.cut(d['sure_dk'], ab, right=False, labels=al)
    M = pd.crosstab(ai, bi).reindex(index=al, columns=bl, fill_value=0)
    egri = [{'ek_dk': x, 'pay': round(float((d['sure_dk'] <= x).mean() * 100), 1) if len(d) else 0}
            for x in range(0, 241, 30)]

    # --- pencere ve ağırlıklar ---
    son_t = d['tarih_dt'].max()
    p = d[d['tarih_dt'] >= son_t - pd.DateOffset(months=IHTIYAC_PENCERE_AY)].copy() if pd.notna(son_t) else d.copy()
    site_son = p.groupby('site_id')['tarih_dt'].transform('max')
    p['agirlik'] = 1.0
    p.loc[p['tarih_dt'] >= son_t - pd.DateOffset(months=6), 'agirlik'] = 2.0
    p.loc[p['tarih_dt'] >= site_son - pd.DateOffset(months=3), 'agirlik'] = 3.0

    # --- gerçek dayanım: ihtiyaçla aynı 12 aylık pencereden son 3 olay ortalaması + eğilim (eski yıllar karışmaz) ---
    son3 = p.groupby('site_id')['bkp'].apply(lambda s: s.tail(3).mean())
    onceki = p.groupby('site_id')['bkp'].apply(lambda s: s.iloc[:-3].tail(6).mean() if len(s) > 3 else float('nan'))
    n_tum = d.groupby('site_id').size()

    def kritik_mi(g):
        spof = pd.to_numeric(g['spof'], errors='coerce').max() if 'spof' in g else None
        gelir = pd.to_numeric(g['gelir'], errors='coerce').max() if 'gelir' in g else None
        return bool((spof is not None and pd.notna(spof) and spof > 0) or (gelir is not None and pd.notna(gelir) and gelir > YUKSEK_GELIR))

    satirlar = []
    sayac = {'Akü değişimi': 0, 'Kapasite artırımı': 0, 'Jeneratör': 0, 'Uyarı': 0, 'İzle': 0, 'Yeterli': 0}
    saglik_list, dislanan = [], 0
    pg = dict(tuple(p.groupby('site_id')))
    for _, y in yuk.iterrows():
        sid = y['site_id']
        if sid not in son3.index or not (y['yuk_akim'] and y['yuk_akim'] > 0) or not (y['aku_kapasite'] and y['aku_kapasite'] > 0):
            continue
        g = pg.get(sid)
        np_ = 0 if g is None else int(len(g))
        if np_ == 0:
            dislanan += 1
            continue
        kritik = kritik_mi(g)
        hedef = HEDEF_KRITIK if kritik else HEDEF_NORMAL
        az_olay = np_ <= AZ_OLAY
        if az_olay:
            if g['tarih_dt'].max() < son_t - pd.DateOffset(months=1):
                dislanan += 1
                continue
            ihtiyac = float(g['donus'].mean())
            dayanak = f'Az olay ({np_}) · son 1 ayda kesinti var · ortalama'
        else:
            ihtiyac = _agirlikli_yuzdelik(g['donus'], g['agirlik'], hedef)
            dayanak = f'P{round(hedef * 100)} · son {IHTIYAC_PENCERE_AY} ay {np_} olay (ağırlıklı)'
        teorik = y['aku_kapasite'] * KULLANILABILIR / y['yuk_akim'] * 60
        gercek = float(son3[sid])
        saglik = gercek / teorik if teorik else 0
        onc = onceki.get(sid)
        egilim = None if onc is None or pd.isna(onc) or onc <= 0 else ('düşüyor' if gercek < onc * 0.8 else 'artıyor' if gercek > onc * 1.2 else 'sabit')
        eksik_dk = max(0.0, ihtiyac - teorik)
        eksik_ah = math.ceil(eksik_dk / 60 * y['yuk_akim'] / KULLANILABILIR / MODUL_AH) * MODUL_AH if eksik_dk else 0
        if az_olay:
            oneri = 'Uyarı'
            detay = (f'Veri az ({np_} olay): akü sağlığı %{round(saglik * 100)}'
                     + (f', ortalama dönüşe göre +{eksik_ah} Ah gerekebilir' if eksik_ah else '') + '; sahada kontrol edilsin')
        elif saglik < SAGLIK_ESIK:
            oneri = 'Akü değişimi'
            detay = f'Akü değişimi{f" + {eksik_ah} Ah" if eksik_ah else ""} (sağlık %{round(saglik * 100)})'
        elif eksik_dk > 0:
            oneri = 'Jeneratör' if eksik_ah > JEN_AH else 'Kapasite artırımı'
            detay = (f'Eksik {eksik_ah} Ah: akü ile karşılanamaz, sabit/mobil jeneratör' if oneri == 'Jeneratör'
                     else f'+{eksik_ah} Ah ({eksik_ah // MODUL_AH} × {MODUL_AH} Ah lityum modül)')
        elif gercek < ihtiyac:
            oneri, detay = 'İzle', 'Kapasite yeterli, sağlık düşüyor; 3 ay sonra tekrar bak'
        else:
            oneri, detay = 'Yeterli', 'Gerek yok'
        if egilim == 'düşüyor' and oneri in ('İzle', 'Yeterli'):
            detay += ' · backup düşüş eğiliminde'
        sayac[oneri] += 1
        saglik_list.append(saglik)
        satirlar.append({'site_id': sid, 'il': y['sehir'], 'model': y['model'], 'yuk_akim': round(float(y['yuk_akim']), 1),
                         'aku_kapasite': int(y['aku_kapasite']), 'teorik': round(teorik), 'gercek': round(gercek),
                         'saglik': round(saglik * 100), 'ihtiyac': round(ihtiyac),
                         'ek_sure': round(max(0.0, ihtiyac - gercek)) if oneri == 'Akü değişimi' else round(eksik_dk),
                         'eksik_ah': int(eksik_ah), 'oneri': oneri, 'detay': detay, 'olay': int(n_tum.get(sid, 0)),
                         'olay_pencere': np_, 'dayanak': dayanak, 'kritik': kritik, 'hedef': round(hedef * 100),
                         'egilim': egilim, 'son_donus': round(float(g['donus'].iloc[-1])),
                         'gun_devri': int((g['gun_sayisi'] > 1).sum())})
    oncelik = {'Jeneratör': 0, 'Akü değişimi': 1, 'Kapasite artırımı': 2, 'Uyarı': 3, 'İzle': 4, 'Yeterli': 5}
    satirlar.sort(key=lambda r: (oncelik[r['oneri']], not r['kritik'], -r['ek_sure']))
    return {'satirlar': satirlar, 'sayac': sayac,
            'medyan_saglik': round(float(pd.Series(saglik_list).median() * 100)) if saglik_list else None,
            'matris': {'backup': bl, 'acik': al, 'degerler': M.values.tolist(), 'olay': int(len(d))},
            'egri': egri, 'dislanan': dislanan,
            'birlesen': ham_satir - int(len(d)),
            'parametre': {'kullanilabilir': KULLANILABILIR, 'saglik_esik': SAGLIK_ESIK, 'pay_dk': 0,
                          'pencere_ay': IHTIYAC_PENCERE_AY, 'hedef_kritik': round(HEDEF_KRITIK * 100),
                          'hedef_normal': round(HEDEF_NORMAL * 100), 'az_olay': AZ_OLAY,
                          'yuksek_gelir': YUKSEK_GELIR, 'modul_ah': MODUL_AH, 'jen_ah': JEN_AH},
            'yuklu_saha': int(len(yuk))}


def avb_puan_kaybi(avb: pd.DataFrame, kes: pd.DataFrame, cluster: str, network: str, katsayi: dict = None,
                   bolge_final: float = None, en_fazla: int = 8, kayip: pd.DataFrame = None) -> dict:
    """Bir cluster'ın ay içindeki her gününde, alınabilecek en yüksek günlük puana göre kaybedilen puanı
    o gün o cluster'da data kaybettiren sahalara bağlar.
    Öncelik cluster kayıp dosyası (SITEID, DATA_LOST_TRAFFIC, CLUSTER_ETKI_%): kayıp sahaları ve clustera etki %'si
    oradan gelir; sahanın o gün revize/günlük datada kesinti kaydı yoksa "iş emri yansımamış" diye işaretlenir.
    Kayıp dosyasında o gün veri yoksa kesinti kayıtlarına (etki3g/etki4g) bakılır."""
    a = avb[(avb['cluster'] == cluster) & (avb['network'] == network)].copy()
    if a.empty:
        return {"hata": "Bu cluster için AVB verisi yok."}
    a['puan'] = pd.to_numeric(a['gunluk_kazanilan_puan'], errors='coerce').fillna(0)
    tam = float(pd.to_numeric(avb['gunluk_kazanilan_puan'], errors='coerce').max() or 0)
    kol = 'data3g' if network.upper().startswith('2G') else 'data4g'
    ek_kol = 'etki3g' if kol == 'data3g' else 'etki4g'
    k = kes.copy()
    cd = k['cluster_dagilimi'].fillna('').astype(str)
    k = k[(cd == cluster) | cd.str.startswith(cluster + ' ')]
    k[kol] = pd.to_numeric(k[kol], errors='coerce').fillna(0)
    k['sure'] = pd.to_numeric(k['kesinti_sure_saat'], errors='coerce').fillna(0)
    kp = None
    if kayip is not None and not kayip.empty:
        kp = kayip[(kayip['CLUSTER'].astype(str) == cluster)].copy()
        kp['tarih'] = pd.to_datetime(kp['TARIH'], errors='coerce').dt.strftime('%Y-%m-%d')
        kp['etki'] = pd.to_numeric(kp['CLUSTER_ETKI_%'], errors='coerce').fillna(0)
        kp['lost'] = pd.to_numeric(kp['DATA_LOST_TRAFFIC'], errors='coerce').fillna(0)
        kp = kp[kp['lost'] > 0]
    kayiplar = []
    for _, r in a.sort_values('tarih').iterrows():
        kayip_p = round(tam - r['puan'], 4)
        if kayip_p <= 1e-9:
            continue
        t = str(r['tarih'])
        g = k[k['tarih'] == t].sort_values(kol, ascending=False)
        kes_siteler = set(g['site_id'])
        etkiler = []
        kg = kp[kp['tarih'] == t].sort_values('etki', ascending=False) if kp is not None else pd.DataFrame()
        if not kg.empty:
            for _, x in kg.head(10).iterrows():
                sid = str(x['SITEID'])
                kr = g[g['site_id'] == sid]
                etkiler.append({"site_id": sid, "etki": round(float(x['etki']), 1),
                                "is_emri": bool(len(kr)),
                                "sebep": str(kr.iloc[0]['reason_yeni_format'] or '') if len(kr) else 'İş emri yansımamış',
                                "sure": round(float(kr.iloc[0]['sure']), 1) if len(kr) else None})
        else:
            for _, x in g.head(10).iterrows():
                e = pd.to_numeric(pd.Series([x.get(ek_kol)]), errors='coerce').iloc[0]
                etkiler.append({"site_id": x['site_id'], "etki": None if pd.isna(e) else round(float(e), 1), "is_emri": True,
                                "sebep": str(x.get('reason_yeni_format') or ''), "sure": round(float(x['sure']), 1)})
        if etkiler:
            ilk = etkiler[0]
            toplam_saha = len(kg) if not kg.empty else len(g)
            yok = int((~kg['SITEID'].astype(str).isin(kes_siteler)).sum()) if not kg.empty else 0
            ek = (f" +{toplam_saha - 1} saha" if toplam_saha > 1 else "") + (f" ({yok} iş emri yok)" if yok and ilk['is_emri'] else "")
            if ilk['is_emri']:
                sure_tr = f"{ilk['sure']:.1f}".replace('.', ',') if ilk['sure'] is not None else ''
                etiket = f"{t[8:10]}.{t[5:7]} · {ilk['site_id']} {ilk['sebep']}{' · ' + sure_tr + ' sa' if sure_tr else ''}{ek}"
                kr = g[g['site_id'] == ilk['site_id']]
                sebep = _ust_grup(kr.iloc[0].get('ust_kirilim')) if len(kr) else 'Diğer'
            else:
                etiket = f"{t[8:10]}.{t[5:7]} · {ilk['site_id']} %{str(ilk['etki']).replace('.', ',')} · iş emri yansımamış{ek}"
                sebep = 'İş emri yok'
        else:
            etiket, sebep = f"{t[8:10]}.{t[5:7]} · kayıp verisi ve kesinti kaydı yok (performans)", 'Diğer'
        kayiplar.append({"tarih": t, "etiket": etiket, "kayip": kayip_p, "grup": sebep,
                         "kesinti": int(len(g)), "sahalar": [e['site_id'] for e in etkiler], "etkiler": etkiler,
                         "yansimayan": int((~kg['SITEID'].astype(str).isin(kes_siteler)).sum()) if not kg.empty else 0,
                         "kayip_saha": int(len(kg)) if not kg.empty else int(len(g))})
    potansiyel = round(tam * len(a), 4)
    gercek = round(float(a['puan'].sum()), 4)
    sirali = sorted(kayiplar, key=lambda x: -x['kayip'])
    goster = sorted(sirali[:en_fazla], key=lambda x: x['tarih'])
    kalan = sirali[en_fazla:]
    if kalan:
        goster.append({"tarih": "", "etiket": f"Diğer {len(kalan)} gün", "kayip": round(sum(x['kayip'] for x in kalan), 4),
                       "grup": 'Diğer', "kesinti": sum(x['kesinti'] for x in kalan), "sahalar": []})
    # ne olurdu: kaybı en büyük 2 gün olmasaydı
    ek_puan = round(sum(x['kayip'] for x in sirali[:2]), 4)
    ne_olurdu = {"gunler": [x['tarih'] for x in sirali[:2]], "cluster_puan": round(gercek + ek_puan, 2)}
    if katsayi and cluster in katsayi and bolge_final is not None:
        top_k = sum(katsayi.values())
        ne_olurdu["bolge_final"] = round(bolge_final + katsayi[cluster] * ek_puan / top_k, 2) if top_k else None
        ne_olurdu["katsayi"] = katsayi[cluster]
    return {"cluster": cluster, "network": network, "gun": int(len(a)), "tam_puan": tam, "potansiyel": potansiyel,
            "gerceklesen": round(gercek, 2), "kayiplar": goster, "ne_olurdu": ne_olurdu, "bolge_final": bolge_final}


# ---------------------------------------------------------------- backup ihtiyaç: geri test (yöntem doğrulaması)
def _enerji_olaylari(kes: pd.DataFrame, birlestir: bool) -> pd.DataFrame:
    d = kes[aku_enerji_maskesi(kes)].copy()
    d['bkp'] = d['backup'].map(backup_dakika)
    d = d[d['bkp'].notna()].copy()
    d['sure_dk'] = pd.to_numeric(d['kesinti_sure_saat'], errors='coerce').fillna(0) * 60
    d['tarih_dt'] = pd.to_datetime(d['tarih'], errors='coerce')
    d = d[d['tarih_dt'].notna()]
    if birlestir:
        d = enerji_olaylarini_birlestir(d)
    else:
        d['donus'] = d['bkp'] + d['sure_dk']
    return d.sort_values('tarih_dt')


def _ihtiyac_eski(d: pd.DataFrame, kesim: pd.Timestamp) -> dict:
    """Önceki yöntem: gün devri satırları ayrı, tüm geçmiş, saha medyanı (3'ten az olayda ilçe medyanı) + 30 dk."""
    x = d[d['tarih_dt'] < kesim]
    n = x.groupby('site_id').size()
    med_s = x.groupby('site_id')['donus'].median()
    med_i = x.groupby('ilce')['donus'].median()
    ilce = x.groupby('site_id')['ilce'].agg(lambda s: s.mode().iat[0] if not s.mode().empty else '')
    out = {}
    for sid in n.index:
        b = med_s[sid] if n[sid] >= 3 else med_i.get(ilce.get(sid))
        if b is not None and pd.notna(b):
            out[sid] = float(b) + 30
    return out


def _ihtiyac_yeni(d: pd.DataFrame, kesim: pd.Timestamp) -> dict:
    """Yeni yöntem: gün devri tek olay, son 12 ay ağırlıklı P90 (kritik) / P85; ≤2 olay → son 1 ayda olay varsa ortalama."""
    x = d[(d['tarih_dt'] < kesim) & (d['tarih_dt'] >= kesim - pd.DateOffset(months=IHTIYAC_PENCERE_AY))].copy()
    if x.empty:
        return {}
    site_son = x.groupby('site_id')['tarih_dt'].transform('max')
    x['agirlik'] = 1.0
    x.loc[x['tarih_dt'] >= kesim - pd.DateOffset(months=6), 'agirlik'] = 2.0
    x.loc[x['tarih_dt'] >= site_son - pd.DateOffset(months=3), 'agirlik'] = 3.0
    out = {}
    for sid, g in x.groupby('site_id'):
        spof = pd.to_numeric(g['spof'], errors='coerce').max() if 'spof' in g else None
        gelir = pd.to_numeric(g['gelir'], errors='coerce').max() if 'gelir' in g else None
        kritik = bool((spof is not None and pd.notna(spof) and spof > 0) or (gelir is not None and pd.notna(gelir) and gelir > YUKSEK_GELIR))
        if len(g) <= AZ_OLAY:
            if g['tarih_dt'].max() >= kesim - pd.DateOffset(months=1):
                out[sid] = float(g['donus'].mean())
        else:
            out[sid] = _agirlikli_yuzdelik(g['donus'], g['agirlik'], HEDEF_KRITIK if kritik else HEDEF_NORMAL)
    return out


def ihtiyac_geri_test(kes: pd.DataFrame, yuk: pd.DataFrame, kesimler_ay=(12, 9, 6), test_ay: int = 6) -> dict:
    """Geri test: kesim tarihine (son veri − k ay) kadarki veriyle ihtiyaç hesaplanır, sonraki test_ay ayın GERÇEK
    olaylarıyla karşılaştırılır. Gerçek olaylar her iki yöntem için de aynı (gün devri birleşik) kabul edilir.
      kapsama      : test olaylarının yüzde kaçında şebeke dönüşü ≤ tahmin edilen ihtiyaç (yeni yöntemin hedefi %85–90)
      karar isabeti: 'kapasite yetersiz' (teorik < ihtiyaç) dediği sahada test döneminde gerçekten dönüş > teorik oldu mu
      ortalama ihtiyaç: tahminin büyüklüğü (gereksiz büyük kapasite önerisinin göstergesi)"""
    ham = _enerji_olaylari(kes, birlestir=False)
    olay = _enerji_olaylari(kes, birlestir=True)
    if olay.empty:
        return {'hata': 'Enerji kesintisi verisi yok'}
    son_t = olay['tarih_dt'].max()
    teorik = {}
    for _, y in yuk.iterrows():
        if y['yuk_akim'] and y['yuk_akim'] > 0 and y['aku_kapasite'] and y['aku_kapasite'] > 0:
            teorik[y['site_id']] = y['aku_kapasite'] * KULLANILABILIR / y['yuk_akim'] * 60
    ortak = {'eski': {'olay': 0, 'kapsanan': 0}, 'yeni': {'olay': 0, 'kapsanan': 0}}
    donemler, toplam = [], {'eski': {'olay': 0, 'kapsanan': 0, 'tp': 0, 'fp': 0, 'fn': 0, 'tn': 0, 'ihtiyac': []},
                            'yeni': {'olay': 0, 'kapsanan': 0, 'tp': 0, 'fp': 0, 'fn': 0, 'tn': 0, 'ihtiyac': []}}
    for k in kesimler_ay:
        kesim = son_t - pd.DateOffset(months=k)
        bitis = kesim + pd.DateOffset(months=test_ay)
        test = olay[(olay['tarih_dt'] >= kesim) & (olay['tarih_dt'] < bitis)]
        if test.empty:
            continue
        tahmin = {'eski': _ihtiyac_eski(ham, kesim), 'yeni': _ihtiyac_yeni(olay, kesim)}
        satir = {'kesim': kesim.strftime('%Y-%m-%d'), 'test_bitis': min(bitis, son_t).strftime('%Y-%m-%d')}
        # aynı sahalar üzerinde adil karşılaştırma (iki yöntemin de tahmin ürettiği sahalar)
        ortak_s = set(tahmin['eski']) & set(tahmin['yeni'])
        to = test[test['site_id'].isin(ortak_s)]
        for ad, th in tahmin.items():
            ortak[ad]['olay'] += len(to)
            ortak[ad]['kapsanan'] += int((to['donus'] <= to['site_id'].map(th)).sum())
        for ad, th in tahmin.items():
            t = test[test['site_id'].isin(th.keys())]
            kap = int((t['donus'] <= t['site_id'].map(th)).sum())
            top = toplam[ad]
            top['olay'] += len(t); top['kapsanan'] += kap
            # karar isabeti (yük dosyası olan sahalar): tahmin 'yetersiz' = teorik < ihtiyaç
            tp = fp = fn = tn = 0
            maks = test.groupby('site_id')['donus'].max()
            for sid, ih in th.items():
                if sid not in teorik:
                    continue
                tahmin_yetersiz = teorik[sid] < ih
                gercek_yetersiz = bool(maks.get(sid, 0) > teorik[sid])
                tp += tahmin_yetersiz and gercek_yetersiz; fp += tahmin_yetersiz and not gercek_yetersiz
                fn += (not tahmin_yetersiz) and gercek_yetersiz; tn += (not tahmin_yetersiz) and not gercek_yetersiz
            for kk, vv in (('tp', tp), ('fp', fp), ('fn', fn), ('tn', tn)):
                top[kk] += vv
            top['ihtiyac'] += list(th.values())
            satir[ad] = {'saha': len(th), 'olay': int(len(t)), 'kapsama': round(kap / len(t) * 100, 1) if len(t) else None}
        donemler.append(satir)

    def ozet(v):
        p = v['tp'] / (v['tp'] + v['fp']) if v['tp'] + v['fp'] else None
        r = v['tp'] / (v['tp'] + v['fn']) if v['tp'] + v['fn'] else None
        f1 = 2 * p * r / (p + r) if p and r else None
        return {'olay': v['olay'], 'kapsama': round(v['kapsanan'] / v['olay'] * 100, 1) if v['olay'] else None,
                'isabet': None if p is None else round(p * 100, 1), 'yakalama': None if r is None else round(r * 100, 1),
                'f1': None if f1 is None else round(f1, 3), 'tp': v['tp'], 'fp': v['fp'], 'fn': v['fn'], 'tn': v['tn'],
                'ort_ihtiyac': round(float(pd.Series(v['ihtiyac']).median())) if v['ihtiyac'] else None}
    ortak_ozet = {ad: (round(v['kapsanan'] / v['olay'] * 100, 1) if v['olay'] else None) for ad, v in ortak.items()}
    return {'donemler': donemler, 'eski': ozet(toplam['eski']), 'yeni': ozet(toplam['yeni']),
            'ortak_kapsama': ortak_ozet, 'ortak_olay': ortak['eski']['olay'],
            'parametre': {'kesimler_ay': list(kesimler_ay), 'test_ay': test_ay, 'hedef_kritik': round(HEDEF_KRITIK * 100),
                          'hedef_normal': round(HEDEF_NORMAL * 100), 'pencere_ay': IHTIYAC_PENCERE_AY}}
