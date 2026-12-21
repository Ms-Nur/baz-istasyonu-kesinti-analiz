"""Yapay saha yük dosyası (KVKK uyumlu, gerçek veriden bağımsız).
Kolonlar: Saha ID | Şehir | Yük Akımı (A) | Model Adı | Akü Kapasitesi (Ah)
Saha listesi ve akü tipi Proje 2'nin yapay referans/revize dosyalarından alınır; değerler rastgele üretilir.
Kullanım: python veri_uretici/yuk_dosyasi_uret.py  -> ornek_veri/aku_yuk/saha_yuk.xlsx
"""
import os, re, random
import pandas as pd

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ornek_veri')
rnd = random.Random(4242)
ref = pd.read_excel(os.path.join(KOK, 'referans.xlsx'), sheet_name='SAHA DURUMU')
rev = pd.concat([pd.read_excel(os.path.join(KOK, 'revize', f'revize_{y}.xlsx'), sheet_name='Tüm Kesintiler') for y in (2025, 2026)])
aku = rev[rev['AKÜ BİLGİSİ'].astype(str).str.contains(':')].groupby('Site ID')['AKÜ BİLGİSİ'].agg(lambda s: s.mode().iat[0])

def dk(x):
    if pd.isna(x): return None
    m = re.match(r'(\d+):(\d+)', str(x)); return int(m.group(1)) * 60 + int(m.group(2)) if m else None
en = rev[rev['Problem Türü'].astype(str).str.contains('ELEKTRIK KESINTISI') & ~rev['Problem Türü'].astype(str).str.contains('GEÇİŞ')].copy()
en['bkp'] = en['Backup'].map(dk)
en = en[en['bkp'].fillna(0) > 0].sort_values('Tarih')
son3 = en.groupby('Site ID')['bkp'].apply(lambda s: s.tail(3).mean())

def kapasite(tip):
    m = re.match(r'(\w+):(\d+)', str(tip))
    if not m: return None
    t, n = m.group(1).lower(), int(m.group(2))
    return n * 100 if t.startswith('lit') else (200 if n <= 12 else 400)   # lityum modül 100 Ah, VLA 1-2 dizi

MODEL = {'Macro': ['MK-M3', 'MK-M5', 'MK-M7'], 'Smallcell': ['MK-S1', 'MK-S2']}
satir = []
for _, r in ref.iterrows():
    sid, tip = r['Site ID'], str(r['SAHA TİPİ'])
    model = rnd.choice(MODEL.get(tip, MODEL['Macro']))
    ah = kapasite(aku.get(sid)) or (rnd.choice([100, 200]) if tip == 'Smallcell' else rnd.choice([200, 300, 400]))
    saglik = rnd.uniform(0.45, 1.05)          # gerçekleşen / teorik oranı (akü sağlığı)
    a = rnd.uniform(4, 12) if tip == 'Smallcell' else rnd.uniform(20, 60)
    a = round(a * 2) / 2
    gercek = son3.get(sid)
    if gercek and gercek > 0:                 # kapasiteyi, gerçekleşen backup ile tutarlı üret
        ah = max(50, round(a * (gercek / saglik) / 60 / 0.8 / 50) * 50)
    satir.append({'Saha ID': sid, 'Şehir': r['İL'], 'Yük Akımı (A)': a, 'Model Adı': model, 'Akü Kapasitesi (Ah)': ah})
df = pd.DataFrame(satir)
os.makedirs(os.path.join(KOK, 'aku_yuk'), exist_ok=True)
yol = os.path.join(KOK, 'aku_yuk', 'saha_yuk.xlsx')
with pd.ExcelWriter(yol) as w:
    df.to_excel(w, sheet_name='Saha Yük', index=False)
    pd.DataFrame({'Açıklama': [
        'Yapay örnek veridir; gerçek saha, yük ya da ekipman bilgisi içermez.',
        'Yük Akımı (A): sahanın -48 V DC tüketim akımı.',
        'Akü Kapasitesi (Ah): sahadaki toplam nominal akü kapasitesi.',
        'Teorik backup (dk) = Akü Kapasitesi × 0,8 ÷ Yük Akımı × 60 (0,8 = kullanılabilir kapasite).']}).to_excel(w, sheet_name='Açıklama', index=False)
print(yol, len(df))
