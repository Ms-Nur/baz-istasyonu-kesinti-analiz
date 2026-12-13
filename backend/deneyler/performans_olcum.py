"""Deney 6 - Performans ölçümü.

A) Veritabanına yazma: satır satır INSERT (N gidiş-dönüş) ile paketli yazma
   (psycopg2 execute_batch, 1000'lik paket -> N/1000 gidiş-dönüş) karşılaştırılır.
   Ölçüm yerel PostgreSQL'de yapılır; uzak veritabanı (Supabase) için toplam süre
   "yerel süre + gidiş-dönüş sayısı x RTT" ile modellenir (RTT varsayılan 25 ms,
   --rtt ile değiştirilebilir). Not: AVB yıllık dosyası (~19.700 satır) satır satır
   yazımda Cloud Run'ın 300 sn istek sınırını aşıyordu (upstream request timeout);
   paketli yazıma geçilince sorun giderildi.

B) Analiz algoritmalarının ölçeklenmesi: saha sayısı x1, x2, x4 (saha kimlikleri
   çoğaltılarak) için akü ML veri seti üretimi, TOPSIS ve KPI anomali süreleri.

Çalıştırma:  cd backend && DATABASE_URL=... python -m deneyler.performans_olcum [--rtt 25]
"""
import argparse
import math
import time

import numpy as np
import pandas as pd
import psycopg2.extras

from analitik import aku_ml, kpi_anomali, oncelik
from deneyler.ortak import baglanti, kesintiler, sonuc_yaz

BOYUTLAR = [1000, 5000, 20000]
PAKET = 1000


def yazma_deneyi(conn, rtt_ms: float):
    c = conn.cursor()
    c.execute('CREATE TEMP TABLE perf_deneme (id INT, tarih TEXT, cluster TEXT, deger DOUBLE PRECISION)')
    satirlar = []
    for n in BOYUTLAR:
        veri = [(i, '2026-01-01', f'C{i % 5}', float(i) / 7) for i in range(n)]
        c.execute('TRUNCATE perf_deneme')
        t = time.perf_counter()
        for r in veri:
            c.execute('INSERT INTO perf_deneme VALUES (%s,%s,%s,%s)', r)
        conn.commit()
        tek = time.perf_counter() - t
        c.execute('TRUNCATE perf_deneme')
        t = time.perf_counter()
        psycopg2.extras.execute_batch(c, 'INSERT INTO perf_deneme VALUES (%s,%s,%s,%s)', veri, page_size=PAKET)
        conn.commit()
        paket = time.perf_counter() - t
        gd_tek, gd_paket = n, math.ceil(n / PAKET)
        satirlar.append({
            'satir': n,
            'tek_tek_yerel_sn': round(tek, 3), 'paketli_yerel_sn': round(paket, 3),
            'tek_tek_uzak_sn': round(tek + gd_tek * rtt_ms / 1000, 1),
            'paketli_uzak_sn': round(paket + gd_paket * rtt_ms / 1000, 2),
            'gidis_donus_tek_tek': gd_tek, 'gidis_donus_paketli': gd_paket,
        })
        satirlar[-1]['hizlanma_uzak'] = round(satirlar[-1]['tek_tek_uzak_sn'] / satirlar[-1]['paketli_uzak_sn'], 1)
        print(satirlar[-1])
    c.execute('DROP TABLE perf_deneme')
    conn.commit()
    return satirlar


def cogalt(df: pd.DataFrame, kat: int) -> pd.DataFrame:
    parcalar = []
    for k in range(kat):
        d = df.copy()
        if k:
            d['site_id'] = d['site_id'].astype(str) + f'_{k}'
        parcalar.append(d)
    return pd.concat(parcalar, ignore_index=True)


def algoritma_deneyi(df: pd.DataFrame, kpi: pd.DataFrame):
    satirlar = []
    son_yil = pd.to_datetime(df['tarih']).max().year
    for kat in (1, 2, 4):
        d = cogalt(df, kat)
        r = {'saha': int(d['site_id'].nunique()), 'kesinti_satiri': int(len(d))}
        t = time.perf_counter(); veri = aku_ml.veri_seti_olustur(d); r['aku_ml_veri_seti_sn'] = round(time.perf_counter() - t, 2)
        r['aku_ml_ornek'] = int(len(veri))
        t = time.perf_counter(); aku_ml.degerlendir(veri, f'{son_yil}-01-01'); r['aku_ml_egitim_test_sn'] = round(time.perf_counter() - t, 2)
        t = time.perf_counter(); oncelik.analiz(d[pd.to_datetime(d['tarih']).dt.year == son_yil]); r['topsis_sn'] = round(time.perf_counter() - t, 3)
        satirlar.append(r)
        print(r)
    t = time.perf_counter()
    kpi_anomali.analiz(kpi, df, 'kpi_2g3g')
    return satirlar, round(time.perf_counter() - t, 3), int(kpi['tarih'].nunique())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rtt', type=float, default=25.0, help='uzak DB gidiş-dönüş süresi (ms)')
    a = ap.parse_args()
    conn = baglanti()
    yazma = yazma_deneyi(conn, a.rtt)
    df = kesintiler(conn)
    kpi = pd.read_sql('SELECT tarih, kpi_2g3g FROM kpi_trafik', conn)
    conn.close()
    alg, anomali_sn, kpi_gun = algoritma_deneyi(df, kpi)
    sonuc_yaz('performans', {
        'aciklama': 'A) Satır satır ve paketli (execute_batch) veritabanı yazma süreleri; uzak süre = yerel + '
                    f'gidiş-dönüş x {a.rtt:g} ms. B) Analiz algoritmalarının saha sayısına göre süreleri.',
        'rtt_ms': a.rtt, 'paket_boyutu': PAKET, 'yazma': yazma,
        'algoritmalar': alg, 'kpi_anomali_sn': anomali_sn, 'kpi_gun_sayisi': kpi_gun,
    })


if __name__ == '__main__':
    main()
