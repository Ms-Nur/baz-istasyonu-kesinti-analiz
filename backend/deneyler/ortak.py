"""Deney scriptleri için ortak yardımcılar."""
import json
import os
from datetime import datetime

import pandas as pd

SONUC_DOSYASI = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sonuclar.json')


def baglanti():
    import psycopg2
    url = os.environ.get('DATABASE_URL')
    if not url:
        raise SystemExit('DATABASE_URL ortam değişkeni gerekli')
    return psycopg2.connect(url)


def kesintiler(conn) -> pd.DataFrame:
    import warnings
    warnings.filterwarnings('ignore')
    return pd.read_sql('SELECT * FROM kesintiler', conn)


def sonuc_yaz(anahtar: str, veri: dict):
    tum = {}
    if os.path.exists(SONUC_DOSYASI):
        with open(SONUC_DOSYASI, encoding='utf-8') as f:
            tum = json.load(f)
    veri['olusturma'] = datetime.now().strftime('%Y-%m-%d %H:%M')
    tum[anahtar] = veri
    with open(SONUC_DOSYASI, 'w', encoding='utf-8') as f:
        json.dump(tum, f, ensure_ascii=False, indent=1)
    print(f'-> {SONUC_DOSYASI} [{anahtar}] yazıldı')
