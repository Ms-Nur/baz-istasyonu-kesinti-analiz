"""Yapay saha yük dosyası (KVKK uyumlu, gerçek veriden bağımsız).
Kolonlar: Saha ID | Şehir | Yük Akımı (A) | Model Adı | Akü Kapasitesi (Ah)
Saha listesi ve akü kapasitesi Proje 2'nin yapay referans dosyasından (AKÜ BİLGİSİ › PARÇA TANIMI) alınır;\nyük akımı, revizedeki gerçekleşen backup ile tutarlı olacak şekilde yapay üretilir.
Kullanım: python veri_uretici/yuk_dosyasi_uret.py  -> ornek_veri/aku_yuk/saha_yuk.xlsx
"""
import os, re, random
import pandas as pd

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ornek_veri')
rnd = random.Random(4242)
ref = pd.read_excel(os.path.join(KOK, 'referans.xlsx'), sheet_name='SAHA DURUMU')
rev = pd.concat([pd.read_excel(os.path.join(KOK, 'revize', f'revize_{y}.xlsx'), sheet_name='Tüm Kesintiler') for y in (2025, 2026)])
# Akü kapasitesi referansın AKÜ BİLGİSİ › PARÇA TANIMI kolonundan hesaplanır (yük dosyası ile parça tanımı tutarlı)
parca = pd.read_excel(os.path.join(KOK, 'referans.xlsx'), sheet_name='AKÜ BİLGİSİ')

def blok_ah(tanim):
    t = str(tanim).upper().replace(' ', '')
    m = re.search(r'(\d+)AH', t)
    return int(m.group(1)) if m else None

def saha_kapasite(g):
    """Lityum: 48V modüllerin Ah toplamı. VLA: 12V bloklar 4'lü seri set (48V); setler paralel -> set Ah toplamı."""
    ah = 0
    for tip, tanim in zip(g['TİP'], g['PARÇA TANIMI']):
        b = blok_ah(tanim)
        if not b:
            continue
        ah += b if tip == 'Lityum' else b / 4      # 4 blok = 1 set
    return int(round(ah)) or None

AKU_AH = {sid: saha_kapasite(g) for sid, g in parca[parca['TİP'].isin(['Lityum', 'Vla'])].groupby('Saha Kodu')}

def dk(x):
    if pd.isna(x): return None
    m = re.match(r'(\d+):(\d+)', str(x)); return int(m.group(1)) * 60 + int(m.group(2)) if m else None
en = rev[rev['Problem Türü'].astype(str).str.contains('ELEKTRIK KESINTISI') & ~rev['Problem Türü'].astype(str).str.contains('GEÇİŞ')].copy()
en['bkp'] = en['Backup'].map(dk)
en = en[en['bkp'].fillna(0) > 0].sort_values('Tarih')
son3 = en.groupby('Site ID')['bkp'].apply(lambda s: s.tail(3).mean())

MODEL = {'Macro': ['MK-M3', 'MK-M5', 'MK-M7'], 'Smallcell': ['MK-S1', 'MK-S2']}
satir = []
for _, r in ref.iterrows():
    sid, tip = r['Site ID'], str(r['SAHA TİPİ'])
    model = rnd.choice(MODEL.get(tip, MODEL['Macro']))
    ah = AKU_AH.get(sid)
    if not ah:                                # akü yok -> kapasite boş (analiz dışında kalır)
        satir.append({'Saha ID': sid, 'Şehir': r['İL'], 'Yük Akımı (A)': round(rnd.uniform(4, 12) if tip == 'Smallcell' else rnd.uniform(20, 60), 1),
                      'Model Adı': model, 'Akü Kapasitesi (Ah)': None})
        continue
    saglik = rnd.uniform(0.45, 1.05)          # gerçekleşen / teorik oranı (akü sağlığı)
    lo, hi = (3, 15) if tip == "Smallcell" else (15, 90)
    a = rnd.uniform(4, 12) if tip == 'Smallcell' else rnd.uniform(20, 60)
    gercek = son3.get(sid)
    if gercek and gercek > 0:                 # kapasite sabit (parça tanımı); yük akımı gerçekleşen backup ile tutarlı üretilir
        a = ah * 0.8 * 60 * saglik / gercek   # teorik = Ah·0,8/A·60, gerçekleşen = sağlık·teorik
    a = round(min(hi, max(lo, a)) * 2) / 2
    satir.append({'Saha ID': sid, 'Şehir': r['İL'], 'Yük Akımı (A)': a, 'Model Adı': model, 'Akü Kapasitesi (Ah)': ah})
df = pd.DataFrame(satir)
os.makedirs(os.path.join(KOK, 'aku_yuk'), exist_ok=True)
yol = os.path.join(KOK, 'aku_yuk', 'saha_yuk.xlsx')
with pd.ExcelWriter(yol) as w:
    df.to_excel(w, sheet_name='Saha Yük', index=False)
    pd.DataFrame({'Açıklama': [
        'Yapay örnek veridir; gerçek saha, yük ya da ekipman bilgisi içermez.',
        'Yük Akımı (A): sahanın -48 V DC tüketim akımı.',
        'Akü Kapasitesi (Ah): referans AKÜ BİLGİSİ parça tanımından; lityum = 48V modül Ah toplamı, VLA = (12V blok sayısı ÷ 4) × blok Ah. Boş = sahada akü yok.',
        'Teorik backup (dk) = Akü Kapasitesi × 0,8 ÷ Yük Akımı × 60 (0,8 = kullanılabilir kapasite).']}).to_excel(w, sheet_name='Açıklama', index=False)
print(yol, len(df))
