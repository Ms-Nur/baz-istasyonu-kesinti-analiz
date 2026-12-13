"""Deney 6 - Gerçek proje dosyalarıyla yükleme performansı (canlı Supabase üzerinde ÖLÇÜM).

Sahte satır yerine sistemin kendi dosyaları (ornek_veri/) ve kendi yazma fonksiyonları
kullanılır; ağ gecikmesi varsayılmaz, ölçülür:

  A) Ağ gidiş-dönüş süresi (RTT): 30 x "SELECT 1", medyan (ms)
  B) Yükleme süreleri, iki modda, AYNI SQL ile:
       paketli : sistemin bugünkü yöntemi (1000 satır / paket)
       tek_tek : her satır ayrı komut (paket boyutu 1 = eski yöntem)
     - Revize (Tüm Kesintiler)  -> veritabani.revize_df_upsert
     - AVB yıllık raporu         -> avb_yukle.avb_dosya_yukle
     Excel okuma süresi ayrıca raporlanır (veritabanından bağımsız).
  C) Analiz algoritmalarının saha sayısıyla ölçeklenmesi: canlı veritabanındaki
     kesintilerden 60 / 175 / tüm sahalık alt kümeler (gerçek kayıtlar, çoğaltma yok).

Canlı veriye DOKUNMAZ: yükleme testleri geçici bir şemada (deney_xxxx) yapılır ve
sonunda şema silinir. C) bölümü canlı tabloları yalnızca OKUR.
Sonuçlar hem deneyler/sonuclar.json'a hem de veritabanındaki deney_sonuclari
tablosuna yazılır (arayüz "Deney Sonuçları" sekmesi buradan okur).

Çalıştırma (Cloud Shell, proje kök dizininden):
  cd backend && DATABASE_URL='postgresql://...' python3 -m deneyler.gercek_yukleme_olcum
Süre: tek_tek modundaki AVB yüklemesi (~19.700 satır) ağ gecikmesine bağlı olarak
5-15 dakika sürebilir.
"""
import json
import os
import statistics
import time
import uuid
import warnings
from urllib.parse import quote

import pandas as pd
import psycopg2

warnings.filterwarnings('ignore')

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORNEK = os.path.join(os.path.dirname(KOK), 'ornek_veri')
REVIZE_YIL = 2025
AVB_YIL = 2024


def rtt_olc(url, n=30):
    conn = psycopg2.connect(url)
    c = conn.cursor()
    c.execute('SELECT 1')  # ısınma
    olc = []
    for _ in range(n):
        t = time.perf_counter()
        c.execute('SELECT 1')
        c.fetchone()
        olc.append((time.perf_counter() - t) * 1000)
    conn.close()
    return round(statistics.median(olc), 2), round(min(olc), 2), round(max(olc), 2)


def sema_url(url, sema):
    ek = 'options=' + quote(f'-c search_path={sema}')
    return url + ('&' if '?' in url else '?') + ek


def sonuc_kaydet_db(url, anahtar, veri):
    conn = psycopg2.connect(url)
    conn.autocommit = True
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS deney_sonuclari
                 (anahtar TEXT PRIMARY KEY, veri TEXT, guncelleme TEXT)""")
    c.execute("""INSERT INTO deney_sonuclari (anahtar, veri, guncelleme) VALUES (%s, %s, %s)
                 ON CONFLICT (anahtar) DO UPDATE SET veri = EXCLUDED.veri, guncelleme = EXCLUDED.guncelleme""",
              (anahtar, json.dumps(veri, ensure_ascii=False), time.strftime('%Y-%m-%d %H:%M')))
    conn.close()


def yukleme_testleri(url):
    import veritabani
    import avb_yukle
    from excel_motor import etki_analiz_oku, aku_sozluk_oku, saha_durumu_sozluk_oku, revize_yukle_oku

    sema = 'deney_' + uuid.uuid4().hex[:8]
    ana = psycopg2.connect(url)
    ana.autocommit = True
    ana.cursor().execute(f'CREATE SCHEMA {sema}')
    eski_url, eski_paket = veritabani.DATABASE_URL, veritabani.PAKET_BOYUTU
    veritabani.DATABASE_URL = sema_url(url, sema)
    sonuc = []
    try:
        veritabani.tablo_olustur()
        revize = os.path.join(ORNEK, 'revize', f'revize_{REVIZE_YIL}.xlsx')
        referans = os.path.join(ORNEK, 'referans.xlsx')
        avb = os.path.join(ORNEK, 'avb', f'AVB_RAPORU_{AVB_YIL}.xlsx')

        t = time.perf_counter()
        df = revize_yukle_oku(revize, etki_analiz_oku(revize), aku_sozluk=aku_sozluk_oku(referans),
                              saha_durumu_sozluk=saha_durumu_sozluk_oku(referans), yil=REVIZE_YIL)
        revize_okuma = time.perf_counter() - t
        avb_satir = len(pd.read_excel(avb, sheet_name='Ham_Data', usecols=[0]))

        olcum = {'revize': {}, 'avb': {}}
        for mod, paket in (('paketli', 1000), ('tek_tek', 1)):
            veritabani.PAKET_BOYUTU = paket
            c = veritabani.baglanti_olustur()
            c.cursor().execute('TRUNCATE kesintiler, avb_ham, bolge_ozet, cluster_ozet')
            c.close()
            t = time.perf_counter()
            veritabani.revize_df_upsert(df, yil_varsayilan=REVIZE_YIL)
            olcum['revize'][mod] = time.perf_counter() - t
            print(f'revize {mod}: {olcum["revize"][mod]:.1f} sn', flush=True)
            t = time.perf_counter()
            avb_yukle.avb_dosya_yukle(avb)
            olcum['avb'][mod] = time.perf_counter() - t
            print(f'avb {mod}: {olcum["avb"][mod]:.1f} sn', flush=True)

        for ad, satir, okuma, k in ((f'Revize {REVIZE_YIL} – Tüm Kesintiler', len(df), revize_okuma, 'revize'),
                                    (f'AVB raporu {AVB_YIL} – Ham_Data', avb_satir, None, 'avb')):
            tek, pak = olcum[k]['tek_tek'], olcum[k]['paketli']
            sonuc.append({'test': ad, 'satir': int(satir), 'excel_okuma_sn': None if okuma is None else round(okuma, 2),
                          'tek_tek_sn': round(tek, 2), 'paketli_sn': round(pak, 2),
                          'hizlanma': round(tek / pak, 1) if pak else None})
    finally:
        veritabani.DATABASE_URL, veritabani.PAKET_BOYUTU = eski_url, eski_paket
        ana.cursor().execute(f'DROP SCHEMA {sema} CASCADE')
        ana.close()
    return sonuc


def algoritma_testleri(url):
    from analitik import aku_ml, kpi_anomali, oncelik
    conn = psycopg2.connect(url)
    kes = pd.read_sql('SELECT * FROM kesintiler', conn)
    kpi = pd.read_sql('SELECT tarih, kpi_2g3g FROM kpi_trafik', conn)
    conn.close()
    if kes.empty:
        return [], None, 0
    sahalar = sorted(kes['site_id'].dropna().unique())
    son_yil = pd.to_datetime(kes['tarih']).max().year
    rng = pd.Series(sahalar).sample(frac=1, random_state=7).tolist()
    satirlar = []
    for n in sorted({min(60, len(sahalar)), min(175, len(sahalar)), len(sahalar)}):
        d = kes[kes['site_id'].isin(rng[:n])]
        r = {'saha': n, 'kesinti_satiri': int(len(d))}
        t = time.perf_counter(); veri = aku_ml.veri_seti_olustur(d); r['aku_ml_veri_seti_sn'] = round(time.perf_counter() - t, 2)
        r['aku_ml_ornek'] = int(len(veri))
        t = time.perf_counter(); aku_ml.degerlendir(veri, f'{son_yil}-01-01'); r['aku_ml_egitim_test_sn'] = round(time.perf_counter() - t, 2)
        t = time.perf_counter(); oncelik.analiz(d[pd.to_datetime(d['tarih']).dt.year == son_yil]); r['topsis_sn'] = round(time.perf_counter() - t, 3)
        satirlar.append(r)
        print(r, flush=True)
    anomali = None
    if not kpi.empty:
        t = time.perf_counter(); kpi_anomali.analiz(kpi, kes, 'kpi_2g3g'); anomali = round(time.perf_counter() - t, 3)
    return satirlar, anomali, int(kpi['tarih'].nunique()) if not kpi.empty else 0


def main():
    from deneyler.ortak import sonuc_yaz
    url = os.environ.get('DATABASE_URL')
    if not url:
        raise SystemExit('DATABASE_URL ortam değişkeni gerekli')
    # Supabase "transaction pooler" (6543) bağlantı seçeneklerini (search_path) taşımaz;
    # ölçüm aynı sunucunun "session" moduna (5432) bağlanarak yapılır.
    if ':6543/' in url:
        url = url.replace(':6543/', ':5432/')
        print('Not: transaction pooler (6543) yerine session pooler (5432) kullanılıyor.')
    host = url.split('@')[-1].split('/')[0].split(':')[0]
    rtt, rtt_min, rtt_max = rtt_olc(url)
    print(f'RTT medyan {rtt} ms (min {rtt_min}, maks {rtt_max})', flush=True)
    yukleme = yukleme_testleri(url)
    alg, anomali_sn, kpi_gun = algoritma_testleri(url)
    veri = {
        'aciklama': 'Gerçek proje dosyaları sistemin kendi yazma fonksiyonlarıyla, aynı SQL ile iki modda yüklendi: '
                    'paketli (1000 satır/paket) ve tek tek (her satır ayrı komut). Süreler ölçülmüştür; ağ gecikmesi '
                    'varsayılmamış, ölçülmüştür.',
        'ortam': {'veritabani': 'Supabase' if 'supabase' in host else host, 'istemci': os.environ.get('DENEY_ORTAMI', 'Cloud Shell'),
                  'rtt_ms': rtt, 'rtt_min_ms': rtt_min, 'rtt_maks_ms': rtt_max},
        'yukleme': yukleme, 'algoritmalar': alg, 'kpi_anomali_sn': anomali_sn, 'kpi_gun_sayisi': kpi_gun,
        'olusturma': time.strftime('%Y-%m-%d %H:%M'),
    }
    sonuc_yaz('performans_gercek', dict(veri))
    sonuc_kaydet_db(url, 'performans_gercek', veri)
    print('Sonuçlar kaydedildi (deney_sonuclari tablosu + deneyler/sonuclar.json).')


if __name__ == '__main__':
    main()
