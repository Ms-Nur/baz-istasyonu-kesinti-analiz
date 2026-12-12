"""İlk admin kullanıcısını oluşturur. Şifre KODDA TUTULMAZ, ortam değişkeninden okunur.

Kullanım:
    DATABASE_URL=... ADMIN_KULLANICI=admin ADMIN_SIFRE='GüçlüŞifre!' ADMIN_MAIL=ben@ornek.com python admin_olustur.py
"""
import os
import sys
import bcrypt
from veritabani import baglanti_olustur, tablo_olustur

kullanici = os.environ.get("ADMIN_KULLANICI", "admin")
sifre = os.environ.get("ADMIN_SIFRE")
mail = os.environ.get("ADMIN_MAIL", "")
if not sifre or len(sifre) < 8:
    sys.exit("ADMIN_SIFRE ortam değişkeni en az 8 karakter olmalı.")

tablo_olustur()
conn = baglanti_olustur()
c = conn.cursor()
sifre_hash = bcrypt.hashpw(sifre.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
c.execute("""
    INSERT INTO kullanicilar (kullanici_adi, sifre_hash, ad_soyad, mail, rol)
    VALUES (?, ?, ?, ?, 'admin')
    ON CONFLICT (kullanici_adi) DO UPDATE SET sifre_hash = excluded.sifre_hash, rol = 'admin', aktif = 1
""", (kullanici, sifre_hash, "Sistem Yöneticisi", mail))
conn.commit()
conn.close()
print(f"Admin hazır: {kullanici}")
