from fastapi import FastAPI, UploadFile, File, Query, Form, BackgroundTasks, Response
import pandas as pd
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
import shutil
import os
import time
from export_motor import tum_kesintiler_export_et, ozet_format_export_et, avb_export_et, avb_sheet_kopyala, avb_sheet_kopyala_coklu, avb_sablon_ileri_al
import tempfile
import threading
import json
import uuid
from typing import List, Optional
from export_motor import tum_kesintiler_export_et, ozet_format_export_et, avb_export_et, avb_sheet_kopyala, avb_sablon_ileri_al
import bcrypt
import secrets
import smtplib
from email.mime.text import MIMEText
from jose import JWTError, jwt
from datetime import datetime, timedelta
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi import Depends, HTTPException, status
from pydantic import BaseModel
from excel_motor import revize_yukle_oku, aku_excel_oku, sicaklik_excel_oku
from export_motor import tum_kesintiler_export_et
import openpyxl
import math
from veritabani import baglanti_olustur, haftalik_kesinti_sayisi_hesapla, revize_df_upsert, aku_df_upsert, sicaklik_df_upsert
# JWT ayarları
from config import AVB_CANLI_YIL, SECRET_KEY, UYGULAMA_ADI, UYGULAMA_KISA_ADI, CORS_ORIGINS, BOLGE, BOLGE_IL_ESLESME, BOLGE_CLUSTER_ESLESME  # gizli bilgiler ortam değişkeninden
ALGORITHM = "HS256"
TOKEN_SURE_SAAT = 8
security = HTTPBearer()
def token_olustur(kullanici_adi: str, rol: str) -> str:
    bitis = datetime.utcnow() + timedelta(hours=TOKEN_SURE_SAAT)
    return jwt.encode(
        {"sub": kullanici_adi, "rol": rol, "exp": bitis},
        SECRET_KEY, algorithm=ALGORITHM
    )

def token_dogrula(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Geçersiz token")

def rol_kontrol(gerekli_rol: str):
    def kontrol(token_data = Depends(token_dogrula)):
        rol_sira = {"goruntuleyen": 1, "yetkili": 2, "admin": 3}
        if rol_sira.get(token_data.get("rol"), 0) < rol_sira.get(gerekli_rol, 0):
            raise HTTPException(status_code=403, detail="Yetersiz yetki")
        return token_data
    return kontrol

# --- Mail gönderimi (yeni kullanıcı şifresi + şifre sıfırlama bağlantısı) ---
# SMTP_USER / SMTP_SIFRE ortam değişkeni olarak sunucuda tanımlanmalı (Gmail'de
# normal şifre değil, Hesap > Güvenlik > Uygulama Şifreleri'nden alınan 16 haneli
# "uygulama şifresi" kullanılır). FRONTEND_URL, şifre sıfırlama mailindeki linkin
# gideceği React uygulamasının adresidir (prod'da gerçek domain/IP ile değiştirilmeli).
SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_SIFRE = os.environ.get("SMTP_SIFRE", "")
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:3000")

def _mail_gonder(alici: str, konu: str, govde: str) -> bool:
    """Mail gönderir; başarılıysa True. (Şifre içeren mail logda yazdırılmaz.)"""
    if not alici:
        return False
    if not SMTP_USER or not SMTP_SIFRE:
        print(f"[MAIL GÖNDERİLEMEDİ - SMTP_USER/SMTP_SIFRE tanımlı değil] Alıcı: {alici} | Konu: {konu}")
        return False
    try:
        msg = MIMEText(govde, "plain", "utf-8")
        msg["Subject"] = konu
        msg["From"] = SMTP_USER
        msg["To"] = alici
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as sunucu:
            sunucu.starttls()
            sunucu.login(SMTP_USER, SMTP_SIFRE)
            sunucu.sendmail(SMTP_USER, [alici], msg.as_string())
        return True
    except Exception as e:
        print(f"Mail gönderilemedi ({alici}):", e)
        return False

def _rastgele_sifre(uzunluk: int = None) -> str:
    """5-12 karakter arası basit şifre (karışan 0/O, 1/l/I hariç harf+rakam)."""
    uzunluk = uzunluk or (5 + secrets.randbelow(8))
    alfabe = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789"
    return "".join(secrets.choice(alfabe) for _ in range(uzunluk))

def _sifre_maili(kullanici_adi: str, sifre: str, yeni_hesap: bool) -> tuple:
    baslik = "Hesabınız Oluşturuldu" if yeni_hesap else "Yeni Şifreniz"
    govde = (f"Kullanıcı adınız: {kullanici_adi}\nŞifreniz: {sifre}\n\n"
             f"Giriş yaptıktan sonra dilerseniz şifrenizi 'Şifre Değiştir' ile değiştirebilirsiniz. "
             f"Unutursanız giriş ekranındaki 'Şifremi Unuttum' ile bu mail adresine yeni şifre isteyebilirsiniz.")
    return f"{UYGULAMA_KISA_ADI} - {baslik}", govde

def _sifre_yenile_ve_gonder(kullanici_adi: str, mail: str) -> bool:
    """Yeni rastgele şifre üretip maile gönderir; mail gittiyse şifreyi DB'de günceller
    (mail gitmezse eski şifre geçerli kalır, kullanıcı kilitlenmez)."""
    yeni = _rastgele_sifre()
    konu, govde = _sifre_maili(kullanici_adi, yeni, yeni_hesap=False)
    if not _mail_gonder(mail, konu, govde):
        return False
    conn = baglanti_olustur()
    c = conn.cursor()
    c.execute("UPDATE kullanicilar SET sifre_hash=?, sifre_sifirlama_token=NULL, token_son_tarih=NULL WHERE kullanici_adi=?",
              (bcrypt.hashpw(yeni.encode('utf-8'), bcrypt.gensalt()).decode('utf-8'), kullanici_adi))
    conn.commit()
    conn.close()
    return True

AY_SIRA = {
    'Ocak':1,'Şubat':2,'Mart':3,'Nisan':4,'Mayıs':5,'Haziran':6,
    'Temmuz':7,'Ağustos':8,'Eylül':9,'Ekim':10,'Kasım':11,'Aralık':12
}

GIRIS_SORUNU_KODLARI = [
    "GİRİŞ SORUNU-HW",
    "GİRİŞ SORUNU-SICAKLIK",
    "GİRİŞ SORUNU-ENERJİ-HW",
    "GİRİŞ SORUNU-ENERJİ",
    "GİRİŞ SORUNU-HW-TN",
    "SITE ACCESS",
    "TEPKİLİ",
]

CEYREK_AYLAR = {
    1: ['Ocak', 'Şubat', 'Mart'],
    2: ['Nisan', 'Mayıs', 'Haziran'],
    3: ['Temmuz', 'Ağustos', 'Eylül'],
    4: ['Ekim', 'Kasım', 'Aralık'],
}

AY_TO_CEYREK = {ay: q for q, aylar in CEYREK_AYLAR.items() for ay in aylar}


def _ceyrek_aylar_birlesik(ceyrek_str: str):
    if not ceyrek_str or ceyrek_str == "0":
        return None
    aylar = []
    for parca in str(ceyrek_str).split(','):
        parca = parca.strip()
        if parca.isdigit() and int(parca) in CEYREK_AYLAR:
            aylar.extend(CEYREK_AYLAR[int(parca)])
    return aylar if aylar else None


from excel_motor import (
    sayfa1_oku, etki_analiz_oku, gelir_sozluk_oku, spof_sozluk_oku,
    saha_durumu_sozluk_oku, sabit_jen_sozluk_oku, aku_sozluk_oku,
    saha_bilgileri_sozluk_oku, cluster_dagilim_sozluk_oku, data_lost_sozluk_oku,
    saha_durumu_tam_oku, saha_durumu_referansa_yaz, saha_durumu_referanstan_sil, kesinti_turetilmis_hesapla,
    _kolon_normalize, SITE_ID_ADAYLARI, mains_3kolon_backfill_oku, guvenli_tarih_parse,
    mains_tum_kolonlar_backfill_oku
)
from veritabani import (
    tablo_olustur, veri_kaydet, tum_veriyi_oku,
    yillik_hesaplamalari_guncelle, agirlik_2w_yuzde_guncelle,
    baglanti_olustur, mains_3kolon_guncelle, revize_disinda_kalanlari_sil,
    data_lost_guncelle, mains_tum_kolonlar_guncelle, yansimayan_sahalar_oku,
    saha_durumu_override_sil, df_oku,
    referans_dosya_kaydet_db, referans_dosya_yukle_db,
    cluster_kayip_kaydet_db, cluster_kayip_yukle_db, cluster_kayip_db_temizle
)

from export_motor import tum_kesintiler_export_et, ozet_format_export_et, avb_export_et, ozet_format_hesapla
from cluster_kayip_guncelle import cluster_kayip_guncelle, cluster_kayip_tarih_sil, cluster_kayip_komple_temizle

from fastapi.responses import JSONResponse as _JSONResponse
import math as _math


def _json_nan_temizle(v):
    """NaN/Infinity -> None (JSON standardı NaN kabul etmez; aksi halde yanıt
    fonksiyon bittikten SONRA 500 Internal Server Error ile düşer)."""
    if isinstance(v, float):
        return None if (_math.isnan(v) or _math.isinf(v)) else v
    if isinstance(v, dict):
        return {k: _json_nan_temizle(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_json_nan_temizle(x) for x in v]
    return v


class NaNGuvenliJSON(_JSONResponse):
    def render(self, content) -> bytes:
        return super().render(_json_nan_temizle(content))


app = FastAPI(title=UYGULAMA_ADI, default_response_class=NaNGuvenliJSON)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---- İşlem geçmişi (Admin › İşlem geçmişi): değiştiren istekler kayıt altına alınır; isteği asla bozmaz ----
_ISLEM_AD = [
    ("/veri-yukle", "Günlük data / cluster kayıp yüklendi"), ("/revize-yukle", "Revize yüklendi"), ("/avb-yukle", "AVB yüklendi"),
    ("/referans-yukle", "Referans yüklendi"), ("/admin/avb-sablon-ileri-al", "AVB şablonu ileri alındı"), ("/admin/kullanici-sil", "Kullanıcı silindi"),
    ("/aku/yuk-yukle", "Saha yük dosyası yüklendi"), ("/manuel/", "Manuel saha işlemi"), ("/cluster/ariza", "Cluster arıza notu"),
    ("/kpi/referans-ayarla", "KPI referansı ayarlandı"), ("/admin/tarih-sil", "Tarihe göre kesinti silindi"),
    ("/admin/cluster-kayip-tarih-sil", "Cluster kayıp tarih silindi"), ("/admin/cluster-kayip-komple-temizle", "Cluster kayıp komple temizlendi"),
    ("/admin/hazir-yenile", "Hazır dosyalar yenilendi"), ("/admin/il-cluster-yenile", "İl / cluster yenilendi"),
    ("/veri/mains-yenile-tarih", "Mains yenilendi (arşivden)"), ("/veri/mains-yenile", "Mains yenilendi (dosyayla)"), ("/veri/mains-3kolon", "Mains geriye dönük dolduruldu"),
    ("/kpi/excel-yukle", "KPI excel yüklendi"), ("/admin/kullanici-ekle", "Kullanıcı eklendi"), ("/admin/kullanici-rol", "Kullanıcı rolü değişti"),
    ("/admin/kullanici-durum", "Kullanıcı durumu değişti"), ("/admin/sifre-sifirla", "Şifre sıfırlandı"),
    ("/aku/", "Akü takip işlemi"), ("/sicaklik/", "Sıcaklık takip işlemi"), ("/kpi/gun-not", "KPI gün notu"), ("/kesinti", "Kesinti kaydı düzenlendi"),
]
_ISLEM_ATLA = ("/auth/", "/kpi/not-konum", "/sifre", "/giris")


def _islem_adi(yol: str) -> str:
    for on, ad in _ISLEM_AD:
        if yol.startswith(on):
            return ad
    return yol


def _islem_yaz(kayit: tuple):
    try:
        conn = baglanti_olustur(); c = conn.cursor()
        c.execute("INSERT INTO islem_log (zaman, kullanici, yontem, yol, islem, ayrinti, durum) VALUES (?,?,?,?,?,?,?)", kayit)
        conn.commit(); conn.close()
    except Exception as e:
        print(f"[islem-log] yazılamadı: {e}")


@app.middleware("http")
async def _islem_gunlugu(request, call_next):
    response = await call_next(request)
    try:
        yol = request.url.path
        if request.method in ("POST", "PUT", "DELETE") and not any(yol.startswith(a) for a in _ISLEM_ATLA):
            kullanici = None
            h = request.headers.get("authorization", "")
            if h.lower().startswith("bearer "):
                try:
                    kullanici = jwt.decode(h[7:], SECRET_KEY, algorithms=[ALGORITHM]).get("sub")
                except Exception:
                    kullanici = None
            if kullanici:
                from starlette.concurrency import run_in_threadpool
                ayr = str(request.url.query)[:300] or ("/".join(yol.split("/")[3:])[:120] if yol.count("/") > 2 else "")
                await run_in_threadpool(_islem_yaz, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), kullanici, request.method, yol[:200],
                                                     _islem_adi(yol), ayr, int(response.status_code)))
    except Exception as e:
        print(f"[islem-log] {e}")
    return response


@app.get("/admin/islem-log")
def admin_islem_log(limit: int = 100, token_data=Depends(rol_kontrol("admin"))):
    conn = baglanti_olustur()
    df = df_oku("SELECT zaman, kullanici, yontem, yol, islem, ayrinti, durum FROM islem_log ORDER BY id DESC LIMIT ?", conn,
                params=[int(max(1, min(limit, 1000)))])
    son = df_oku("SELECT yol, MAX(zaman) AS z FROM islem_log WHERE durum < 400 GROUP BY yol", conn)
    conn.close()
    return {"kayitlar": df.to_dict("records"), "son_calisma": {r["yol"]: r["z"] for _, r in son.iterrows()}}


REFERANS_DOSYA = 'data/referans/referans.xlsx'
CLUSTER_KAYIP = 'data/cluster_kayip/Cluster Kayıp Analizi.xlsx'
CIKTI_DOSYA = 'data/revize/revize_cikti.xlsx'
YUKLENEN_DATA_KLASORU = 'data/yuklenen_data'


def _yukleme_logla(kaynak: str, bas: str, bit: str, kayit: int = None, yil: int = None):
    """Kapsama haritası için yükleme aralığını kaydeder; hata yüklemeyi asla bozmaz."""
    try:
        conn = baglanti_olustur(); c = conn.cursor()
        c.execute("INSERT INTO veri_yukleme_log (kaynak, yil, bas, bit, kayit, zaman) VALUES (?,?,?,?,?,?)",
                  (kaynak, yil, bas, bit, kayit, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit(); conn.close()
    except Exception as e:
        print(f"[yukleme-log] yazılamadı: {e}")


def _data_xlsx_arsivle(dosya_yolu: str, tarihler) -> list:
    for _t in sorted(set(str(t)[:10] for t in tarihler if t)):
        _yukleme_logla("gunluk", _t, _t, yil=int(_t[:4]) if _t[:4].isdigit() else None)
    kaydedilen = []
    try:
        os.makedirs(YUKLENEN_DATA_KLASORU, exist_ok=True)
        for t in sorted(set(str(t)[:10] for t in tarihler if t)):
            hedef = os.path.join(YUKLENEN_DATA_KLASORU, f"{t}.xlsx")
            shutil.copy2(dosya_yolu, hedef)
            kaydedilen.append(t)
    except Exception as e:
        print(f"data.xlsx arşivleme hatası: {e}")
    return kaydedilen

AKSIYON_TURLERI_AKU = ["Değişim yapıldı", "Alarm kontrolleri yapıldı", "İlave yapıldı"]
AKSIYON_TURLERI_SICAKLIK = ["Bakım Yapıldı", "Değişim Yapıldı"]


def _guncel_yil() -> int:
    return datetime.now().year

def _ay_filtre_sql(ay: str):
    if not ay:
        return '', []
    ay_listesi = [a.strip() for a in ay.split(',') if a.strip()]
    if not ay_listesi:
        return '', []
    placeholders = ','.join('?' * len(ay_listesi))
    return f" AND ay IN ({placeholders})", ay_listesi


AY_ISIM_TERS = {v: k for k, v in AY_SIRA.items()}


def _nan_temizle(kayitlar: list) -> list:
    for satir in kayitlar:
        for k, v in satir.items():
            if isinstance(v, float) and pd.isna(v):
                satir[k] = None
    return kayitlar

# BOLGE_IL_ESLESME / BOLGE_CLUSTER_ESLESME -> config.py


def _kpi_tarih_parse(ham):
    try:
        gun, ay, _yil = str(ham).strip().split('.')
        return int(gun), int(ay)
    except (ValueError, AttributeError):
        return None, None


def _kpi_kolon_normalize(ham_degerler: list, tipik_override=None):
    virgullu = []
    for v in ham_degerler:
        if isinstance(v, str) and v.strip():
            try:
                virgullu.append(float(v.strip().replace(',', '.')))
            except ValueError:
                pass
    if tipik_override is not None:
        tipik = tipik_override
    elif virgullu:
        virgullu.sort()
        tipik = virgullu[len(virgullu) // 2]
    else:
        tipik = None

    sonuc = []
    for v in ham_degerler:
        if v is None or v == '':
            sonuc.append(None)
            continue
        if isinstance(v, str):
            try:
                sonuc.append(round(float(v.strip().replace(',', '.')), 4))
            except ValueError:
                sonuc.append(None)
            continue
        if tipik and tipik > 0 and v:
            en_iyi_bolen, en_iyi_fark = 1, abs(math.log10(abs(v)) - math.log10(tipik))
            for bolen in (10, 100, 1000, 10000):
                fark = abs(math.log10(abs(v) / bolen) - math.log10(tipik))
                if fark < en_iyi_fark:
                    en_iyi_bolen, en_iyi_fark = bolen, fark
            sonuc.append(round(v / en_iyi_bolen, 4))
        else:
            sonuc.append(round(float(v), 4))
    return sonuc


def _bolge_kpi_excel_oku(dosya_yolu: str):
    """Ham bölge KPI excelini okuyup (gunluk_kayitlar, referanslar) döner.
    satır1: metrik grup başlığı (birleşik hücre, forward-fill gerekir)
    satır2: alt başlık ('2025'/'2026'/'YTD'/'Referans')
    satır3+: günlük veri (365 satır/yıl)."""
    wb = openpyxl.load_workbook(dosya_yolu, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    satirlar = list(ws.iter_rows(values_only=True))
    baslik1, baslik2 = satirlar[0], satirlar[1]
    veri_satirlari = satirlar[2:]

    ff = []
    son = None
    for v in baslik1:
        if v is not None and str(v).strip() != '':
            son = v
        ff.append(son)

    HEDEF_METRIKLER = {
        '2g3g': 'KPI-GENEL 2G3G TRAFFIC AVAILABILITY',
        'lte': 'KPI GENEL LTE TRAFFIC AVAILABILITY',
    }
    HEDEF_HACIMLER = {
        'data_volume_2g': '2G DATA VOLUME TB (DT)',
        'data_volume_3g': '3G DATA VOLUME TB (DT)',
        'data_volume_lte': 'LTE DATA VOLUME TB (DT)',
        'ses_trafik_2g': 'KPI-2G SES TRAFIK',
        'ses_trafik_3g': 'KPI-3G SES TRAFIK',
        'ses_trafik_45g': 'KPI-4.5G SES TRAFIK',
    }
    HEDEF_ORANLAR = {
        'drop_2g3g': 'KPI-2G3G DROP',
        'drop_erab': 'KPI-ERAB_DROP',
    }

    def kolonlari_bul(metrik_adi):
        bulunan = {}
        for i, (a, b) in enumerate(zip(ff, baslik2)):
            if a and str(a).strip().upper() == metrik_adi.upper():
                etiket = str(b).strip() if b is not None else ''
                if etiket:
                    bulunan[etiket] = i
        return bulunan

    kpi_kolonlari = {k: kolonlari_bul(ad) for k, ad in HEDEF_METRIKLER.items()}
    hacim_kolonlari = {k: kolonlari_bul(ad) for k, ad in HEDEF_HACIMLER.items()}
    oran_kolonlari = {k: kolonlari_bul(ad) for k, ad in HEDEF_ORANLAR.items()}

    if not kpi_kolonlari['2g3g'] or not kpi_kolonlari['lte']:
        raise ValueError(
            "Excel'de 'KPI-GENEL 2G3G TRAFFIC AVAILABILITY' / "
            "'KPI GENEL LTE TRAFFIC AVAILABILITY' kolonları bulunamadı"
        )

    def yil_etiketleri(kolon_sozlugu):
        return [e for e in kolon_sozlugu if e.isdigit() and len(e) == 4]

    def blok_tipik(kolon_sozlugu):
        virgullu = []
        for idx in kolon_sozlugu.values():
            for r in veri_satirlari:
                v = r[idx]
                if isinstance(v, str) and v.strip():
                    try:
                        virgullu.append(float(v.strip().replace(',', '.')))
                    except ValueError:
                        pass
        if not virgullu:
            return None
        virgullu.sort()
        return virgullu[len(virgullu) // 2]

    tum_bloklar = {**kpi_kolonlari, **hacim_kolonlari, **oran_kolonlari}
    blok_tipikleri = {key: blok_tipik(kolonlar) for key, kolonlar in tum_bloklar.items()}

    normalize_cache = {}

    def normalize_kolon(blok_key, idx):
        cache_key = (blok_key, idx)
        if cache_key not in normalize_cache:
            ham = [r[idx] for r in veri_satirlari]
            normalize_cache[cache_key] = _kpi_kolon_normalize(ham, tipik_override=blok_tipikleri[blok_key])
        return normalize_cache[cache_key]

    gunluk_kayitlar = {}
    for satir_no, satir in enumerate(veri_satirlari):
        gun, ay = _kpi_tarih_parse(satir[0])
        if gun is None:
            continue
        for alan_adi, kolonlar, anahtar_haritasi in (
            ('kpi', kpi_kolonlari, {'2g3g': 'kpi_2g3g', 'lte': 'kpi_lte'}),
            ('hacim', hacim_kolonlari, {k: k for k in hacim_kolonlari}),
            ('oran', oran_kolonlari, {k: k for k in oran_kolonlari}),
        ):
            for kaynak_key, alt_kolonlar in kolonlar.items():
                for yil_etiket in yil_etiketleri(alt_kolonlar):
                    try:
                        tarih_str = f"{int(yil_etiket):04d}-{ay:02d}-{gun:02d}"
                        datetime.strptime(tarih_str, '%Y-%m-%d')
                    except ValueError:
                        continue
                    deger = normalize_kolon(kaynak_key, alt_kolonlar[yil_etiket])[satir_no]
                    kayit = gunluk_kayitlar.setdefault(tarih_str, {})
                    kayit[anahtar_haritasi[kaynak_key]] = deger

    def ilk_dolu(liste):
        for v in liste:
            if v is not None:
                return v
        return None

    referanslar = {}
    for metrik_key, kolonlar in {**kpi_kolonlari, **oran_kolonlari}.items():
        referans_idx = kolonlar.get('Referans')
        ytd_idx = kolonlar.get('YTD')
        referanslar[metrik_key] = {
            'referans': ilk_dolu(normalize_kolon(metrik_key, referans_idx)) if referans_idx is not None else None,
            'ytd': ilk_dolu(normalize_kolon(metrik_key, ytd_idx)) if ytd_idx is not None else None,
        }

    wb.close()
    return gunluk_kayitlar, referanslar


def _revize_sablon_yolu(yil: int) -> str:
    return f'data/revize/revize_{yil}.xlsx'

def _revize_hazir_yolu(yil: int) -> str:
    return f'data/revize/revize_{yil}_hazir.xlsx'

def _revize_sablon_bul(yil: int) -> str:
    """O yılın şablonu yoksa (Cloud Run dosya sistemi kalıcı değil; repoda olmayan yeni
    bir yıl, ör. 2027, yeniden başlatmada silinir) en yakın mevcut yılın şablonu kullanılır."""
    yol = _revize_sablon_yolu(yil)
    if os.path.exists(yol):
        return yol
    import glob, re as _re
    adaylar = []
    for f in glob.glob('data/revize/revize_*.xlsx'):
        m = _re.fullmatch(r'.*revize_(\d{4})\.xlsx', f.replace('\\', '/'))
        if m:
            adaylar.append((abs(int(m.group(1)) - yil), f))
    return min(adaylar)[1] if adaylar else yol

def _hazir_uret(yil: int):
    """Filtresiz indirmenin 'hazır' dosyasını DB'den üretir."""
    sablon = _revize_sablon_bul(yil)
    hazir = _revize_hazir_yolu(yil)
    shutil.copy2(sablon, hazir)
    wb_hazir = openpyxl.load_workbook(hazir)
    tum_kesintiler_export_et(sablon, hazir, yil=yil, wb=wb_hazir, kaydet=False)
    ozet_format_export_et(hazir, yil=yil, wb=wb_hazir, kaydet=False)
    if yil >= AVB_CANLI_YIL:
        avb_export_et(hazir, wb=wb_hazir, kaydet=False)
    wb_hazir.save(hazir)
    wb_hazir.close()

def _revize_yil_tespit(dosya_yolu: str) -> int:
    """Revize dosyasının yılını 'Tüm Kesintiler' sheetindeki Tarih kolonundan bulur
    (en çok geçen yıl). Okunamazsa içinde bulunulan yıl döner."""
    try:
        t = pd.read_excel(dosya_yolu, sheet_name='Tüm Kesintiler', usecols=['Tarih'])['Tarih']
        tarih = pd.to_datetime(t, errors='coerce', dayfirst=True).dropna()
        if len(tarih):
            return int(tarih.dt.year.mode().iloc[0])
    except Exception as e:
        print(f"[revize-yukle] yil tespit edilemedi: {e}")
    return _guncel_yil()

def _db_yillari():
    conn = baglanti_olustur()
    try:
        cur = conn.cursor()
        cur.execute("SELECT DISTINCT yil FROM kesintiler WHERE yil IS NOT NULL ORDER BY yil")
        return [int(r['yil']) for r in cur.fetchall()]
    finally:
        conn.close()


@app.on_event("startup")
def baslangic():
    """Uygulama başlarken veritabanı tablosunu oluştur."""
    tablo_olustur()
    try:
        if cluster_kayip_yukle_db(CLUSTER_KAYIP):
            print("[BASLANGIC] Cluster Kayip Analizi DB'den yuklendi")
    except Exception as e:
        print(f"[BASLANGIC] cluster_kayip_yukle_db hatasi: {e}")


@app.get("/saglik")
def saglik():
    return {"durum": "OK"}

@app.post("/veri-yukle")
async def veri_yukle(
    data_dosyalar: List[UploadFile] = File(None),
    cluster_kayip_dosyalar: List[UploadFile] = File(None),
    avb_dosya: UploadFile = File(None), token_data = Depends(rol_kontrol("admin"))):
    """
    Günlük data.xlsx (birden fazla seçilebilir) ve opsiyonel Cluster Kayıp Analizi
    dosyalarını (birden fazla seçilebilir) yükler.
    """
    data_dosyalar = [d for d in (data_dosyalar or []) if d and d.filename]
    cluster_kayip_dosyalar = [d for d in (cluster_kayip_dosyalar or []) if d and d.filename]

    if not data_dosyalar and not cluster_kayip_dosyalar:
        return {"basarili": False, "hata": "En az bir data.xlsx veya Cluster Kayıp Analizi dosyası seçin"}

    try:
        sonuc_kayip = None
        if cluster_kayip_dosyalar:
            sonuc_kayip = {'3g_eklenen': 0, '4g_eklenen': 0, '3g_degistirilen': 0, '4g_degistirilen': 0}
            for kayip_dosya in cluster_kayip_dosyalar:
                with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp2:
                    shutil.copyfileobj(kayip_dosya.file, tmp2)
                    kayip_tmp = tmp2.name
                sonuc_k = cluster_kayip_guncelle(kayip_tmp, CLUSTER_KAYIP)
                os.unlink(kayip_tmp)
                if sonuc_k.get('basarili') is False:
                    return {"basarili": False, "hata": sonuc_k.get('hata'),
                            "cakisan_tarihler": sonuc_k.get('cakisan_tarihler', [])}
                sonuc_kayip['3g_eklenen'] += sonuc_k.get('3g_eklenen', 0)
                sonuc_kayip['4g_eklenen'] += sonuc_k.get('4g_eklenen', 0)
                sonuc_kayip['3g_degistirilen'] += sonuc_k.get('3g_degistirilen', 0)
                sonuc_kayip['4g_degistirilen'] += sonuc_k.get('4g_degistirilen', 0)
            try:
                cluster_kayip_kaydet_db(CLUSTER_KAYIP)
            except Exception as e:
                print(f"cluster_kayip_kaydet_db hatasi: {e}")

        guncellenen_retroaktif = 0
        if cluster_kayip_dosyalar and not data_dosyalar:
            data_lost_s = data_lost_sozluk_oku(CLUSTER_KAYIP)
            guncellenen_retroaktif = data_lost_guncelle(data_lost_s)

        toplam_islenen = 0
        toplam_eklenen = 0
        toplam_atlanan = 0

        if data_dosyalar:
            etki_df = etki_analiz_oku(_revize_sablon_bul(_guncel_yil()))
            gelir_s = gelir_sozluk_oku(REFERANS_DOSYA)
            spof_s = spof_sozluk_oku(REFERANS_DOSYA)
            saha_durumu_s = saha_durumu_sozluk_oku(REFERANS_DOSYA)
            sabit_jen_s = sabit_jen_sozluk_oku(REFERANS_DOSYA)
            aku_s = aku_sozluk_oku(REFERANS_DOSYA)
            saha_bilgileri_s = saha_bilgileri_sozluk_oku(REFERANS_DOSYA)
            cluster_dagilim_s = cluster_dagilim_sozluk_oku(REFERANS_DOSYA)
            data_lost_s = data_lost_sozluk_oku(CLUSTER_KAYIP)

            for data_dosya in data_dosyalar:
                with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
                    shutil.copyfileobj(data_dosya.file, tmp)
                    data_tmp = tmp.name

                sonuc_df = sayfa1_oku(
                    data_tmp,
                    etki_df=etki_df,
                    gelir_sozluk=gelir_s,
                    spof_sozluk=spof_s,
                    saha_durumu_sozluk=saha_durumu_s,
                    sabit_jen_sozluk=sabit_jen_s,
                    aku_sozluk=aku_s,
                    saha_bilgileri_sozluk=saha_bilgileri_s,
                    cluster_dagilim_sozluk=cluster_dagilim_s,
                    data_lost_sozluk=data_lost_s
                )

                kayit_sonuc = veri_kaydet(sonuc_df)
                toplam_islenen += len(sonuc_df)
                toplam_eklenen += kayit_sonuc['eklenen']
                toplam_atlanan += kayit_sonuc['atlanan']
                _data_xlsx_arsivle(data_tmp, sonuc_df['tarih'].tolist())
                os.unlink(data_tmp)

            yillik_hesaplamalari_guncelle()
            from ilce_guncelle import ilce_guncelle_referanstan
            ilce_guncelle_referanstan()
            agirlik_2w_yuzde_guncelle()

        avb_sonuc = None
        if avb_dosya and avb_dosya.filename:
            with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp3:
                shutil.copyfileobj(avb_dosya.file, tmp3)
                avb_tmp = tmp3.name
            from avb_yukle import avb_dosya_yukle
            avb_sonuc = avb_dosya_yukle(avb_tmp)
            os.unlink(avb_tmp)

        try:
            yil = _guncel_yil()
            sablon = _revize_sablon_bul(yil)
            hazir = _revize_hazir_yolu(yil)
            tum_kesintiler_export_et(sablon, hazir, yil=yil)
            ozet_format_export_et(hazir, yil=yil)
            if yil >= AVB_CANLI_YIL:
                avb_export_et(hazir)
            print(f"{yil} hazır dosya güncellendi")
        except Exception as e:
            print(f"Hazır dosya güncelleme hatası: {e}")

        return {
            "basarili": True,
            "islenen_saha": toplam_islenen,
            "eklenen": toplam_eklenen,
            "atlanan": toplam_atlanan,
            "cluster_kayip": sonuc_kayip,
            "guncellenen_retroaktif": guncellenen_retroaktif,
            "avb": avb_sonuc
        }

    except Exception as e:
        import traceback
        return {"basarili": False, "hata": str(e), "detay": traceback.format_exc()}

@app.post("/veri/mains-3kolon-geriye-doldur")
async def mains_3kolon_geriye_doldur_endpoint(
    data_dosyalari: List[UploadFile] = File(...),
    token_data = Depends(rol_kontrol("admin"))
):
    """
    Geçmiş (2026) günlük data.xlsx dosyalarından SADECE mains_baslangic_2, mains_bitis,
    mains_ie_no kolonlarını geriye dönük doldurur. Var olan (site_id, tarih) kayıtları
    UPDATE edilir, yeni kayıt eklenmez.
    """
    toplam_guncellenen = 0
    toplam_atlanan = 0
    hatalar = []
    for dosya in data_dosyalari:
        tmp_yol = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
                shutil.copyfileobj(dosya.file, tmp)
                tmp_yol = tmp.name
            df = mains_3kolon_backfill_oku(tmp_yol)
            sonuc = mains_3kolon_guncelle(df)
            toplam_guncellenen += sonuc['guncellenen']
            toplam_atlanan += sonuc['atlanan']
        except Exception as e:
            hatalar.append(f"{dosya.filename}: {e}")
        finally:
            if tmp_yol and os.path.exists(tmp_yol):
                os.unlink(tmp_yol)

    try:
        for yil in (_db_yillari() or [_guncel_yil()]):
            sablon = _revize_sablon_bul(yil)
            tum_kesintiler_export_et(sablon, _revize_hazir_yolu(yil), yil=yil)
    except Exception as e:
        hatalar.append(f"hazır dosya güncelleme: {e}")

    return {
        "basarili": True,
        "guncellenen": toplam_guncellenen,
        "atlanan": toplam_atlanan,
        "hatalar": hatalar
    }

@app.post("/veri/mains-yenile", dependencies=[Depends(rol_kontrol("admin"))])
async def mains_yenile_endpoint(data_dosyalari: List[UploadFile] = File(...)):
    """
    Mains eşleştirme mantığında bir kod düzeltmesi yapıldıktan sonra, data.xlsx'i
    tarihi silip tekrar yüklemeden mevcut kayıtları güncellemek için kullanılır.
    SADECE mains_baslangic, mains_baslangic_2, mains_bitis, mains_ie_no,
    toplam_mains_sure_saat, toplam_mains_sayi kolonları UPDATE edilir.
    """
    toplam_guncellenen = 0
    toplam_atlanan = 0
    hatalar = []
    for dosya in data_dosyalari:
        tmp_yol = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
                shutil.copyfileobj(dosya.file, tmp)
                tmp_yol = tmp.name
            df = mains_tum_kolonlar_backfill_oku(tmp_yol)
            sonuc = mains_tum_kolonlar_guncelle(df)
            toplam_guncellenen += sonuc['guncellenen']
            toplam_atlanan += sonuc['atlanan']
            _data_xlsx_arsivle(tmp_yol, df['tarih'].tolist())
        except Exception as e:
            hatalar.append(f"{dosya.filename}: {e}")
        finally:
            if tmp_yol and os.path.exists(tmp_yol):
                os.unlink(tmp_yol)

    try:
        for yil in (_db_yillari() or [_guncel_yil()]):
            sablon = _revize_sablon_bul(yil)
            hazir = _revize_hazir_yolu(yil)
            tum_kesintiler_export_et(sablon, hazir, yil=yil)
            ozet_format_export_et(hazir, yil=yil)
            if yil >= AVB_CANLI_YIL:
                avb_export_et(hazir)
    except Exception as e:
        hatalar.append(f"hazır dosya güncelleme: {e}")

    return {
        "basarili": True,
        "guncellenen": toplam_guncellenen,
        "atlanan": toplam_atlanan,
        "hatalar": hatalar
    }

@app.get("/veri/yuklenen-tarihler", dependencies=[Depends(rol_kontrol("admin"))])
async def yuklenen_tarihler():
    """Mains Yenile'nin dosya seçmeden (arşivden) çalışabileceği, daha önce yüklenmiş
    data.xlsx tarihlerini döner."""
    try:
        if not os.path.isdir(YUKLENEN_DATA_KLASORU):
            return {"tarihler": []}
        tarihler = sorted(
            f[:-5] for f in os.listdir(YUKLENEN_DATA_KLASORU) if f.endswith('.xlsx')
        )
        return {"tarihler": tarihler}
    except Exception as e:
        return {"tarihler": [], "hata": str(e)}

@app.post("/veri/mains-yenile-tarih", dependencies=[Depends(rol_kontrol("admin"))])
async def mains_yenile_tarih_endpoint(data: dict):
    """
    "Mains Yenile"nin dosya seçmeden çalışan hali: daha önce arşivlenmiş
    (data/yuklenen_data/<tarih>.xlsx) dosyalar üzerinden aynı güncellemeyi yapar.
    """
    tarihler = data.get('tarihler') or []
    toplam_guncellenen = 0
    toplam_atlanan = 0
    atlanan_tarihler = []
    hatalar = []
    for t in tarihler:
        dosya_yolu = os.path.join(YUKLENEN_DATA_KLASORU, f"{t}.xlsx")
        if not os.path.exists(dosya_yolu):
            atlanan_tarihler.append(t)
            continue
        try:
            df = mains_tum_kolonlar_backfill_oku(dosya_yolu)
            sonuc = mains_tum_kolonlar_guncelle(df)
            toplam_guncellenen += sonuc['guncellenen']
            toplam_atlanan += sonuc['atlanan']
        except Exception as e:
            hatalar.append(f"{t}: {e}")

    try:
        for yil in (_db_yillari() or [_guncel_yil()]):
            sablon = _revize_sablon_bul(yil)
            hazir = _revize_hazir_yolu(yil)
            tum_kesintiler_export_et(sablon, hazir, yil=yil)
            ozet_format_export_et(hazir, yil=yil)
            if yil >= AVB_CANLI_YIL:
                avb_export_et(hazir)
    except Exception as e:
        hatalar.append(f"hazır dosya güncelleme: {e}")

    return {
        "basarili": True,
        "guncellenen": toplam_guncellenen,
        "atlanan": toplam_atlanan,
        "atlanan_tarihler": atlanan_tarihler,
        "hatalar": hatalar
    }

@app.post("/avb-yukle")
async def avb_yukle_endpoint(avb_dosyalar: List[UploadFile] = File(...), token_data = Depends(rol_kontrol("admin"))):
    try:
        from avb_yukle import avb_dosya_yukle
        toplam = {"ham_eklenen": 0, "ham_atlanan": 0, "bolge_eklenen": 0,
                  "bolge_atlanan": 0, "cluster_eklenen": 0, "cluster_atlanan": 0}
        for avb_dosya in avb_dosyalar:
            with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
                shutil.copyfileobj(avb_dosya.file, tmp)
                avb_tmp = tmp.name
            sonuc = avb_dosya_yukle(avb_tmp)
            os.unlink(avb_tmp)
            for k in toplam:
                toplam[k] += sonuc.get(k, 0)

        return {"basarili": True, "avb": toplam}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.post("/referans-yukle")
async def referans_yukle(referans_dosya: UploadFile = File(...), token_data = Depends(rol_kontrol("admin"))):
    """
    Referans excelini (SAHA DURUMU, GELİR, SPOF, SABİT JENERATÖR DURUMU, AKÜ BİLGİSİ,
    SAHA BİLGİLERİ, CLUSTER DAĞILIM sheetleri) tek seferde yükler.
    """
    ZORUNLU_KOLONLAR = {
        'SAHA DURUMU': {'site id': SITE_ID_ADAYLARI, 'jen bağlama durumu': ['JEN BAĞLAMA DURUMU']},
        'GELİR': {'site id': SITE_ID_ADAYLARI, 'toplam gelir': ['TOPLAM_GELİR', 'TOPLAM GELİR']},
        'SPOF': {'site id': SITE_ID_ADAYLARI, 'spof-1': ['SPOF-1', 'SPOF1', 'SPOF 1']},
        'SABİT JENERATÖR DURUMU': {'site id': SITE_ID_ADAYLARI, 'var mı?': ['VAR MI?']},
        'AKÜ BİLGİSİ': {'site id': SITE_ID_ADAYLARI, 'tip': ['TİP']},
        'SAHA BİLGİLERİ': {'site id': SITE_ID_ADAYLARI, 'city': ['CITY'], 'county': ['COUNTY']},
        'CLUSTER DAĞILIM': {'ilce': ['ILCE', 'İLÇE'], 'cluster_yeni': ['Cluster_Yeni']},
    }
    gecici_yol = f"data/referans/_gelen_{referans_dosya.filename}"
    try:
        with open(gecici_yol, "wb") as f:
            shutil.copyfileobj(referans_dosya.file, f)

        from openpyxl import load_workbook
        wb = load_workbook(gecici_yol, read_only=True)
        eksik_sheet = [s for s in ZORUNLU_KOLONLAR if s not in wb.sheetnames]
        if eksik_sheet:
            wb.close()
            return {"basarili": False, "hata": f"Eksik sheet(ler): {', '.join(eksik_sheet)}"}

        hata_detaylari = []
        for sheet_adi, alanlar in ZORUNLU_KOLONLAR.items():
            ws = wb[sheet_adi]
            baslik_satiri = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), ())
            normalize_mevcut = {_kolon_normalize(h) for h in baslik_satiri if h is not None}
            eksik_alan = [alan for alan, adaylar in alanlar.items()
                          if not any(_kolon_normalize(aday) in normalize_mevcut for aday in adaylar)]
            if eksik_alan:
                hata_detaylari.append(f"{sheet_adi}: {', '.join(eksik_alan)}")
        wb.close()
        if hata_detaylari:
            return {"basarili": False, "hata": f"Eksik kolon(lar) — {'; '.join(hata_detaylari)}"}

        shutil.move(gecici_yol, REFERANS_DOSYA)
        try:
            referans_dosya_kaydet_db(REFERANS_DOSYA)
        except Exception as e:
            print(f"referans_dosya_kaydet_db hatasi: {e}")
        # Karşılıklı güncelleme: Genel Saha Backup ekranındaki düzenlemeler zaten referansa da yazılıyor.
        # Yeni yüklenen referans artık doğru kaynak; eski ekran düzenlemeleri (override) referanstaki değeri
        # ezmesin diye temizlenir. Böylece referansta EVET'e çevrilen saha ekranda da EVET görünür.
        temizlenen = 0
        try:
            conn = baglanti_olustur(); c = conn.cursor()
            c.execute("DELETE FROM saha_durumu_override")
            temizlenen = int(c.rowcount or 0)
            conn.commit(); conn.close()
        except Exception as e:
            print(f"saha_durumu_override temizlenemedi: {e}")
        return {"basarili": True, "override_temizlenen": temizlenen}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}
    finally:
        if os.path.exists(gecici_yol):
            os.remove(gecici_yol)

@app.get("/revize-indir")
def revize_indir(
    week_filtresi: Optional[str] = Query(None),
    site_id: Optional[str] = Query(None),
    sade: Optional[bool] = Query(False),
    yil: Optional[int] = Query(None), token_data = Depends(rol_kontrol("goruntuleyen"))):
    try:
        yil = yil if yil is not None else _guncel_yil()
        sablon = _revize_sablon_bul(yil)
        if not week_filtresi and not site_id:
            # Cloud Run'da yeni açılan instance'ta 'hazır' dosya yoktur (dosya sistemi
            # kalıcı değil) -> yoksa burada üretilir; önceden 500 Internal Server Error veriyordu.
            if not os.path.exists(_revize_hazir_yolu(yil)):
                _hazir_uret(yil)
            return FileResponse(
                path=f'data/revize/revize_{yil}_hazir.xlsx',
                filename=f'revize_{yil}.xlsx',
                media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                headers={"Cache-Control": "no-cache, no-store, must-revalidate"}
            )
        haftalik_liste = [w.strip().upper() for w in week_filtresi.replace(';', ',').split(',') if w.strip()] if week_filtresi else None
        # site_id artık ';' veya ',' ile ayrılmış birden fazla saha kabul eder - arama
        # ekranındaki çoklu saha desteğiyle aynı davranış (tek sahada eskisiyle birebir).
        site_id_listesi = [s.strip().upper() for s in site_id.replace(';', ',').split(',') if s.strip()] if site_id else None
        etiket = (week_filtresi or '').replace(',', '_').replace(';', '_') + (f'_{"_".join(site_id_listesi)}' if site_id_listesi else '')
        # Çıktı dosya yolu artık her istekte benzersiz (uuid) - eskiden site_id/week'e göre
        # SABİT bir yoldu. Export ~1-2 dk sürebiliyor; kullanıcı bu sürede tekrar "İndir"e
        # bastığında AYNI sabit dosyaya çakışan iki istek birden yazıyordu, bu da Excel'de
        # "dosya biçimi veya uzantısı geçerli değil" hatasına yol açıyordu. Benzersiz yol
        # bu çakışmayı tamamen ortadan kaldırır; indirilen dosya adı (filename) hâlâ anlamlı kalır.
        cikti = f'data/revize/revize_{yil}_ozel_{uuid.uuid4().hex}.xlsx'
        tum_kesintiler_export_et(sablon, cikti, week_filtresi=haftalik_liste, yil=yil, site_id=site_id_listesi)
        if not sade:
            ozet_format_export_et(cikti, week_filtresi=haftalik_liste, yil=yil)
        if yil >= AVB_CANLI_YIL:
            # AVB sheeti hafta/saha filtresinden BAĞIMSIZ (her zaman tüm yıl, filtre
            # uygulanmaz) - avb_export_et() DB'den okuma deniyor (her seferinde
            # "averaj" kolonu hatasıyla başarısız oluyor, satır aşağıda düşmüyor
            # ama zaman kaybettiriyor) + 1425 satırlık şablonu baştan kopyalayıp
            # iconset/koşullu biçimlendirmeyi yeniden kuruyor - bu, her filtreli
            # indirmede saniyeler süren TAMAMEN GEREKSİZ iş (sonuç filtreden
            # bağımsız olduğu için zaten değişmiyor) ve Cloud Run'da art arda
            # indirmelerde 429 (Rate exceeded) hatasına yol açan asıl darboğazdı.
            # Zaten güncel olan 'hazir' dosyasındaki AVB sheeti DB'ye hiç gitmeden
            # birebir kopyalanır - 'hazir' yoksa (ör. ilk kurulum) eski yönteme döner.
            hazir_dosya = f'data/revize/revize_{yil}_hazir.xlsx'
            if os.path.exists(hazir_dosya):
                avb_sheet_kopyala(hazir_dosya, cikti, 'AVB')
            else:
                avb_export_et(cikti)
        return FileResponse(
            path=cikti,
            filename=f'revize_{yil}_{etiket or "filtreli"}.xlsx',
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
            background=BackgroundTask(lambda p=cikti: os.remove(p) if os.path.exists(p) else None)
        )
    except Exception as e:
        import traceback
        return {"basarili": False, "hata": str(e), "detay": traceback.format_exc()}

def _revize_yukle_durum_yaz(is_id: str, durum: str, sonuc: dict = None, hata: str = None):
    """Revize yükleme işinin durumunu veritabanına yazar (bellekte değil). Cloud Run
    birden fazla instance çalıştırabilir: POST isteği bir instance'a, sonraki GET
    /revize-yukle-durum isteği BAŞKA bir instance'a gidebilir. Bellekte (process-local
    dict) tutulsaydı diğer instance bu is_id'yi hiç tanımaz, "Bilinmeyen is_id" hatası
    verirdi - DB'de tutulduğu için hangi instance'a giderse gitsin aynı sonucu görür.
    GEÇİCİ TANI LOGLARI: Cloud Run loglarında bu INSERT'in gerçekten çalışıp
    çalışmadığını (ve varsa gizli bir exception'ı) görebilmek için eklendi."""
    print(f"[revize_yukle_is] YAZILIYOR is_id={is_id} durum={durum}")
    conn = baglanti_olustur()
    try:
        c = conn.cursor()
        c.execute("""
            INSERT INTO revize_yukle_is (is_id, durum, sonuc, hata)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(is_id) DO UPDATE SET durum=excluded.durum, sonuc=excluded.sonuc, hata=excluded.hata
        """, (is_id, durum, json.dumps(sonuc) if sonuc is not None else None, hata))
        conn.commit()
        print(f"[revize_yukle_is] YAZILDI is_id={is_id} rowcount={c.rowcount}")
    except Exception as e:
        import traceback
        print(f"[revize_yukle_is] HATA is_id={is_id}: {e}")
        traceback.print_exc()
        raise
    finally:
        conn.close()

def _kesinti_export_arka_plan(is_id: str, sablon: str, hazir: str, yil: int):
    """Tekil satır düzenlemesi (kesinti/guncelle) sonrası hazır excel'i arka planda
    yeniden üretir. Durumu revize_yukle_is tablosuna yazar - frontend bunu
    /kesinti/guncelle-durum ile sorgulayıp dosyanın GERÇEKTEN güncellendiğini
    kullanıcıya bildirir, böylece erken indirilen dosyanın eski kalması önlenir."""
    try:
        tum_kesintiler_export_et(sablon, hazir, yil=yil)
        _revize_yukle_durum_yaz(is_id, "tamamlandi")
    except Exception as e:
        _revize_yukle_durum_yaz(is_id, "hata", hata=str(e))

def _revize_yukle_arka_plan(is_id: str, gecici_yol: str, yil: int):
    """Ağır revize işleme adımlarının tamamı burada, response döndükten SONRA arka
    planda çalışır - Cloud Run/Firebase'in request timeout'una hiç takılmaz.
    GEÇİCİ TANI LOGLARI: 12->17 dk'ya çıkan yükleme süresini adım adım ölçüp hangi
    adımın yavaşladığını Cloud Run loglarından görebilmek için eklendi."""
    t0 = time.time()
    def _log(adim):
        print(f"[revize-yukle] is_id={is_id} {adim} ({time.time() - t0:.1f}s)")
    try:
        sablon = _revize_sablon_bul(yil)
        etki_df = etki_analiz_oku(gecici_yol)
        _log("etki_df okundu")
        saha_durumu_s = saha_durumu_sozluk_oku(REFERANS_DOSYA)
        aku_s = aku_sozluk_oku(REFERANS_DOSYA)
        _log("referanslar okundu")
        wb_revize = openpyxl.load_workbook(gecici_yol, data_only=True)
        df = revize_yukle_oku(gecici_yol, etki_df, aku_sozluk=aku_s, saha_durumu_sozluk=saha_durumu_s, yil=yil, wb=wb_revize)
        _log("revize_yukle_oku bitti")
        sonuc = revize_df_upsert(df, yil_varsayilan=yil)
        _log("upsert bitti")
        try:
            _tt = pd.to_datetime(df["tarih"], errors="coerce").dropna()
            if not _tt.empty:
                _yukleme_logla("revize", _tt.min().strftime("%Y-%m-%d"), _tt.max().strftime("%Y-%m-%d"), int(len(df)), yil=int(yil))
        except Exception as _e:
            _log(f"kapsam logu yazilamadi: {_e}")
        # Yeni yüklenen satırlarda il/ilçe/cluster boş gelebilir (revize dosyasında
        # il kolonu yok) - referanstan hemen doldurulur; aksi halde o yıl için
        # İlçe Analizi boş, Akü analizi hatalı dönüyordu ("İl/Cluster Yenile" gerekmez).
        try:
            from ilce_guncelle import ilce_guncelle_referanstan
            ilce_guncelle_referanstan()
            _log("il/cluster referanstan dolduruldu")
        except Exception as e:
            _log(f"il/cluster doldurulamadi: {e}")
        # Yüklenen dosyadaki hafta(lar) tespit edilip silme kapsamı bunlarla
        # sınırlanır: hafta filtreli (ör. sadece W22,W23) bir revize dosyası
        # yüklendiğinde, dosyada bulunmayan DİĞER haftalar "revizede yok" sayılıp
        # yanlışlıkla silinmesin. Tam yıl dosyası yüklendiğinde df zaten tüm
        # haftaları içerdiğinden davranış eskisiyle aynı kalır.
        haftalar = sorted({str(w).strip().upper() for w in df['week'].dropna()}) if 'week' in df.columns else None
        silinen = revize_disinda_kalanlari_sil(df, yil, haftalar=haftalar or None)
        _log(f"silinen={silinen} haftalar={haftalar}")
        yillik_hesaplamalari_guncelle()
        _log("yillik_hesaplamalar bitti")
        agirlik_2w_yuzde_guncelle()
        _log("agirlik guncellendi")
        avb_sheet_kopyala_coklu(gecici_yol, sablon, [('AVB', yil < AVB_CANLI_YIL), ('Etki Analiz Kodları', False)], wb_kaynak=wb_revize)
        _log("avb_sheet_kopyala bitti")
        wb_revize.close()
        hazir = _revize_hazir_yolu(yil)
        shutil.copy2(sablon, hazir)
        wb_hazir = openpyxl.load_workbook(hazir)
        tum_kesintiler_export_et(sablon, hazir, yil=yil, wb=wb_hazir, kaydet=False)
        _log("tum_kesintiler_export_et bitti")
        ozet_format_export_et(hazir, yil=yil, wb=wb_hazir, kaydet=False)
        _log("ozet_format_export_et bitti")
        if yil >= AVB_CANLI_YIL:
            avb_export_et(hazir, wb=wb_hazir, kaydet=False)
            _log("avb_export_et bitti")
        wb_hazir.save(hazir)
        wb_hazir.close()
        _log("hazir kaydedildi")
        _revize_yukle_durum_yaz(is_id, "tamamlandi", sonuc={"basarili": True, **sonuc, "silinen": silinen, "yil": yil})
        _log("TAMAMLANDI")
    except Exception as e:
        _revize_yukle_durum_yaz(is_id, "hata", hata=str(e))
    finally:
        if os.path.exists(gecici_yol):
            os.remove(gecici_yol)

@app.post("/revize-yukle")
def revize_yukle(background_tasks: BackgroundTasks, revize_dosya: UploadFile = File(...),
                  yil: int = Form(None), token_data = Depends(rol_kontrol("admin"))):
    gecici_yol = f"data/revize/_gelen_{revize_dosya.filename}"
    with open(gecici_yol, "wb") as f:
        shutil.copyfileobj(revize_dosya.file, f)
    # Yıl seçilmediyse (Otomatik) dosyadaki Tarih kolonundan bulunur.
    if not yil:
        yil = _revize_yil_tespit(gecici_yol)
    # Yeni yıl (ör. 2027) için şablon yoksa yüklenen dosya şablon olarak kullanılır.
    if not os.path.exists(_revize_sablon_yolu(yil)):
        shutil.copy2(gecici_yol, _revize_sablon_yolu(yil))
    is_id = str(uuid.uuid4())
    print(f"[revize-yukle] POST basladi is_id={is_id} yil={yil}")
    try:
        _revize_yukle_durum_yaz(is_id, "devam_ediyor")
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"basarili": False, "hata": f"is_id yazilamadi: {e}"}
    background_tasks.add_task(_revize_yukle_arka_plan, is_id, gecici_yol, yil)
    print(f"[revize-yukle] POST tamamlandi is_id={is_id}")
    return {"basarili": True, "is_id": is_id, "durum": "devam_ediyor", "yil": yil}

@app.get("/revize-yukle-durum/{is_id}")
def revize_yukle_durum(is_id: str, token_data = Depends(rol_kontrol("admin"))):
    conn = baglanti_olustur()
    try:
        c = conn.cursor()
        c.execute("SELECT durum, sonuc, hata FROM revize_yukle_is WHERE is_id=?", (is_id,))
        kayit = c.fetchone()
    finally:
        conn.close()
    if not kayit:
        print(f"[revize-yukle-durum] BULUNAMADI is_id={is_id}")
        return {"basarili": False, "hata": "Bilinmeyen is_id"}
    if kayit["durum"] == "tamamlandi":
        return {"durum": "tamamlandi", "sonuc": json.loads(kayit["sonuc"]) if kayit["sonuc"] else None}
    if kayit["durum"] == "hata":
        return {"durum": "hata", "hata": kayit["hata"]}
    return {"durum": kayit["durum"]}

@app.get("/istatistik")
def istatistik(token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Veritabanı genel istatistiklerini döner."""
    try:
        df = tum_veriyi_oku()
        tarihler = df['tarih'].apply(guvenli_tarih_parse).dropna()
        return {
            "toplam_kesinti": len(df),
            "tekil_saha": df['site_id'].nunique(),
            "tarih_aralik": {
                "baslangic": tarihler.min().strftime('%d.%m.%Y') if not tarihler.empty else None,
                "bitis": tarihler.max().strftime('%d.%m.%Y') if not tarihler.empty else None
            },
            "reason_dagilimi": df['reason_yeni_format'].value_counts().to_dict()
        }
    except Exception as e:
        return {"hata": str(e)}

@app.get("/karsilastirma")
def karsilastirma(yillar: Optional[str] = Query(None), token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Seçilen yıllara göre karşılaştırma. yillar verilmezse DB'deki tüm yıllar kullanılır."""
    try:
        df = tum_veriyi_oku()
        yil_listesi = [int(y.strip()) for y in yillar.split(',') if y.strip()] if yillar else sorted(df['yil'].dropna().unique().astype(int).tolist())
        sonuc = {}
        for yil in yil_listesi:
            alt = df[df['yil'] == yil]
            sonuc[str(yil)] = {
                'toplam_kesinti': int(len(alt)),
                'tekil_saha': int(alt['site_id'].nunique()),
                'reason_dagilimi': alt['reason_yeni_format'].value_counts().to_dict(),
                'toplam_sure': round(float(pd.to_numeric(alt['kesinti_sure_saat'], errors='coerce').sum()), 2)
            }
        return sonuc
    except Exception as e:
        return {"hata": str(e)}

@app.get("/avb/cluster-trend")
def avb_cluster_trend(token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Bölge (config.BOLGE) clusterlarının aylık puan trendi (Cluster_Bazlı_Özet)."""
    try:
        conn = baglanti_olustur()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT rapor_tarihi, cluster, network, cluster_gerceklesen_puan,
                   hedef_1_basari, hedef_2_basari
            FROM cluster_ozet
            WHERE UPPER(bolge) = ?
            ORDER BY rapor_tarihi, cluster, network
        """, (BOLGE.upper(),))
        rows = cursor.fetchall()
        conn.close()
        return [{"rapor_tarihi": r['rapor_tarihi'], "cluster": r['cluster'], "network": r['network'],
                 "puan": r['cluster_gerceklesen_puan'], "hedef1_basari": r['hedef_1_basari'], "hedef2_basari": r['hedef_2_basari']}
                for r in rows]
    except Exception as e:
        return {"hata": str(e)}

@app.get("/avb/cluster-ceyrek-ortalama")
def avb_cluster_ceyrek_ortalama(token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Tüm bölge clusterlarının çeyrek (Q1-Q4) bazlı ortalama cluster gerçekleşme puanı."""
    try:
        conn = baglanti_olustur()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT rapor_tarihi, bolge, cluster, network, cluster_gerceklesen_puan
            FROM cluster_ozet
        """)
        rows = cursor.fetchall()
        conn.close()

        from datetime import datetime
        toplam = {}
        for row in rows:
            rapor_tarihi = row['rapor_tarihi']
            bolge = row['bolge']
            cluster = row['cluster']
            network = row['network']
            puan = row['cluster_gerceklesen_puan']
            if puan is None:
                continue
            try:
                dt = datetime.strptime(rapor_tarihi, '%d-%m-%Y')
            except:
                continue
            ceyrek = f"Q{(dt.month - 1) // 3 + 1}"
            anahtar = (ceyrek, dt.year, bolge, cluster, network)
            toplam.setdefault(anahtar, []).append(puan)

        sonuc = []
        for (ceyrek, yil, bolge, cluster, network), puanlar in toplam.items():
            sonuc.append({
                "ceyrek": ceyrek, "yil": yil, "bolge": bolge, "cluster": cluster,
                "network": network, "ortalama_puan": round(sum(puanlar) / len(puanlar), 2)
            })
        return sonuc
    except Exception as e:
        return {"hata": str(e)}

@app.get("/avb/bolge-karsilastirma")
def avb_bolge_karsilastirma(tarih: str = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    try:
        conn = baglanti_olustur()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT rapor_tarihi FROM bolge_ozet")
        tarihler = [r['rapor_tarihi'] for r in cursor.fetchall()]

        if not tarihler:
            conn.close()
            return []

        from datetime import datetime
        def tarih_parse(t):
            try:
                return datetime.strptime(t, '%d-%m-%Y')
            except:
                return datetime.min

        secilen = tarih if tarih and tarih in tarihler else max(tarihler, key=tarih_parse)

        cursor.execute("""
            SELECT rapor_tarihi, bolge, network, aylik_final_puan,
                   hedef_1_basari, hedef_2_basari
            FROM bolge_ozet
            WHERE rapor_tarihi = ?
            ORDER BY aylik_final_puan DESC
        """, (secilen,))
        rows = cursor.fetchall()
        conn.close()
        return [{"rapor_tarihi": r['rapor_tarihi'], "bolge": r['bolge'], "network": r['network'],
                 "aylik_final_puan": r['aylik_final_puan'], "hedef1_basari": r['hedef_1_basari'],
                 "hedef2_basari": r['hedef_2_basari']}
                for r in rows]
    except Exception as e:
        return {"hata": str(e)}

@app.get("/karsilastirma/reason-aylik")
def karsilastirma_reason_aylik(reason: str, yillar: Optional[str] = Query(None), token_data = Depends(rol_kontrol("goruntuleyen"))):
    try:
        df = tum_veriyi_oku()
        df = df[df['reason_yeni_format'] == reason]
        yil_listesi = [int(y.strip()) for y in yillar.split(',') if y.strip()] if yillar else sorted(df['yil'].dropna().unique().astype(int).tolist())
        sonuc = {}
        for yil in yil_listesi:
            alt = df[df['yil'] == yil]
            aylik = alt.groupby('ay').size().to_dict()
            sonuc[str(yil)] = dict(sorted(aylik.items(), key=lambda x: AY_SIRA.get(x[0], 99)))
        return sonuc
    except Exception as e:
        return {"hata": str(e)}

    try:
        conn = baglanti_olustur()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT rapor_tarihi FROM bolge_ozet")
        tarihler = [r[0] for r in cursor.fetchall()]
        from datetime import datetime
        def tarih_parse(t):
            try:
                return datetime.strptime(t, '%d-%m-%Y')
            except:
                return datetime.min
        secilen = tarih if tarih and tarih in tarihler else max(tarihler, key=tarih_parse)
        cursor.execute("""
            SELECT rapor_tarihi, bolge, network, aylik_final_puan,
                   hedef_1_basari, hedef_2_basari
            FROM bolge_ozet
            WHERE rapor_tarihi = ?
            ORDER BY aylik_final_puan DESC
        """, (secilen,))
        rows = cursor.fetchall()
        conn.close()
        return [{"rapor_tarihi": r[0], "bolge": r[1], "network": r[2],
                 "aylik_final_puan": r[3], "hedef1_basari": r[4], "hedef2_basari": r[5]}
                for r in rows]
    except Exception as e:
        return {"hata": str(e)}

@app.get("/karsilastirma/yillar")
def karsilastirma_yillar(token_data = Depends(rol_kontrol("goruntuleyen"))):
    try:
        df = tum_veriyi_oku()
        return sorted(df['yil'].dropna().unique().astype(int).tolist())
    except Exception as e:
        return {"hata": str(e)}
@app.get("/avb/gunluk-puan")
def avb_gunluk_puan(cluster: str = None, network: str = "2G-3G", bolge: str = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Günlük kazanılan puan verisi (Ham_Data). bolge verilirse yalnız o bölgenin cluster'ları."""
    try:
        conn = baglanti_olustur()
        cursor = conn.cursor()
        if bolge and not cluster:
            cursor.execute("""
                SELECT tarih, cluster, network, traffic_avb, hedef_1, hedef_2, gunluk_kazanilan_puan
                FROM avb_ham
                WHERE network = ? AND UPPER(bolge) = ?
                ORDER BY tarih, cluster
            """, (network, bolge.strip().upper()))
        elif cluster:
            cursor.execute("""
                SELECT tarih, cluster, network, traffic_avb, hedef_1, hedef_2, gunluk_kazanilan_puan
                FROM avb_ham
                WHERE cluster = ? AND network = ?
                ORDER BY tarih
            """, (cluster, network))
        else:
            cursor.execute("""
                SELECT tarih, cluster, network, traffic_avb, hedef_1, hedef_2, gunluk_kazanilan_puan
                FROM avb_ham
                WHERE network = ?
                ORDER BY tarih, cluster
            """, (network,))
        rows = cursor.fetchall()
        conn.close()
        return [{"tarih": r['tarih'], "cluster": r['cluster'], "network": r['network'],
                 "traffic_avb": r['traffic_avb'], "hedef_1": r['hedef_1'], "hedef_2": r['hedef_2'],
                 "gunluk_puan": r['gunluk_kazanilan_puan']}
                for r in rows]
    except Exception as e:
        return {"hata": str(e)}

@app.get("/dashboard/ozet")
def dashboard_ozet(token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Genel ozet - KPI kartlari icin"""
    try:
        conn = baglanti_olustur()
        df = df_oku("SELECT * FROM kesintiler", conn)
        conn.close()

        sonuc = {}
        for yil in (df['yil'].dropna().unique().astype(int).tolist() or [_guncel_yil()]):
            alt = df[df['yil'] == yil]
            sure = pd.to_numeric(alt['kesinti_sure_saat'], errors='coerce')
            sonuc[str(yil)] = {
                'toplam_kesinti': int(len(alt)),
                'tekil_saha': int(alt['site_id'].nunique()),
                'toplam_sure': round(float(sure.sum()), 1),
                'ort_sure': round(float(sure.mean()), 2),
                'reason_dagilimi': alt['reason_yeni_format'].value_counts().to_dict(),
                'cluster_dagilimi': alt['cluster'].value_counts().to_dict(),
                'aylik_trend': dict(sorted(alt.groupby('ay').size().to_dict().items(), key=lambda x: AY_SIRA.get(x[0], 99))),
            }
        return sonuc
    except Exception as e:
        return {"hata": str(e)}

@app.get("/dashboard/etki-analiz")
def dashboard_etki_analiz(yil: int = None, ceyrek: int = 0, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Alt Kırılım bazlı 3G/4G Data Lost Trafik % dağılımı (Etki Analiz pivotuyla birebir)."""
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        df = df_oku(
            "SELECT alt_kirilim, data3g, data4g, ay FROM kesintiler WHERE yil=? AND alt_kirilim IS NOT NULL AND alt_kirilim != ''",
            conn, params=(yil,)
        )
        conn.close()

        if ceyrek in CEYREK_AYLAR:
            df = df[df['ay'].isin(CEYREK_AYLAR[ceyrek])]

        df['data3g'] = pd.to_numeric(df['data3g'], errors='coerce').fillna(0)
        df['data4g'] = pd.to_numeric(df['data4g'], errors='coerce').fillna(0)

        grup = df.groupby('alt_kirilim')[['data3g', 'data4g']].sum()
        toplam3g = grup['data3g'].sum()
        toplam4g = grup['data4g'].sum()

        satirlar = []
        for alt_kirilim, row in grup.sort_values('data3g', ascending=False).iterrows():
            satirlar.append({
                'alt_kirilim': alt_kirilim,
                'yuzde_3g': round(float(row['data3g'] / toplam3g * 100), 2) if toplam3g else 0,
                'yuzde_4g': round(float(row['data4g'] / toplam4g * 100), 2) if toplam4g else 0,
            })

        return {
            'satirlar': satirlar,
            'toplam_3g_yuzde': 100.0 if toplam3g else 0.0,
            'toplam_4g_yuzde': 100.0 if toplam4g else 0.0,
        }
    except Exception as e:
        return {"hata": str(e)}

@app.get("/dashboard/dagilim-analizi")
def dashboard_dagilim_analizi(yil: int = None, ceyrek: int = 0, teknoloji: str = "3g", token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Revizedeki Üst Kırılım / Alt Kırılım kolonlarının, 3G (varsayılan) veya 4G DATA LOST TRAFİK toplamına göre
    yüzde dağılımı. Hesap mantığı iki teknolojide aynı; yalnız toplanan kolon değişir."""
    kol = "data4g" if str(teknoloji).lower() == "4g" else "data3g"
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        df = df_oku(
            f"SELECT ust_kirilim, alt_kirilim, {kol} AS data3g, ay FROM kesintiler WHERE yil=? AND ust_kirilim IS NOT NULL AND ust_kirilim != ''",
            conn, params=(yil,)
        )
        conn.close()

        if ceyrek in CEYREK_AYLAR:
            df = df[df['ay'].isin(CEYREK_AYLAR[ceyrek])]

        df['data3g'] = pd.to_numeric(df['data3g'], errors='coerce').fillna(0)
        genel_toplam = df['data3g'].sum()

        ust_grup = df.groupby('ust_kirilim')['data3g'].sum().sort_values(ascending=False)

        ust_kirilimlar = []
        for ust_kirilim, ust_deger in ust_grup.items():
            alt_df = df[df['ust_kirilim'] == ust_kirilim]
            alt_df = alt_df[alt_df['alt_kirilim'].notna() & (alt_df['alt_kirilim'] != '')]
            alt_grup = alt_df.groupby('alt_kirilim')['data3g'].sum().sort_values(ascending=False)
            alt_kirilimlar = [
                {'kategori': alt_kirilim, 'yuzde': round(float(deger / genel_toplam * 100), 2) if genel_toplam else 0}
                for alt_kirilim, deger in alt_grup.items()
            ]
            ust_kirilimlar.append({
                'kategori': ust_kirilim,
                'yuzde': round(float(ust_deger / genel_toplam * 100), 2) if genel_toplam else 0,
                'alt_kirilimlar': alt_kirilimlar,
            })

        return {'ust_kirilimlar': ust_kirilimlar, 'genel_toplam_yuzde': 100.0 if genel_toplam else 0.0, 'teknoloji': '4g' if kol == 'data4g' else '3g'}
    except Exception as e:
        return {"hata": str(e)}


def _ekipman_tek_kategori(s: str) -> str:
    """Tek bir ekipman token'ını kanonik kategorisine çevirir."""
    if not s:
        return ''
    if 'LVD' in s:
        return 'LVD'
    if 'SIGORTA' in s:
        return 'SİGORTA'
    if 'RRU' in s:
        return 'RRU'
    if 'OPTIK' in s:
        return 'OPTİK'
    if 'SFP' in s:
        return 'SFP'
    if 'KONNEKTOR' in s:
        return 'RADYO KONNEKTÖRÜ'
    if 'MMU' in s:
        return 'MMU'
    if 'RADYO' in s or 'RADIO' in s:
        return 'RADYO'
    if 'NPU' in s:
        return 'NPU'
    if 'TN' in s and 'ANTEN' not in s and 'PATCH' not in s:
        return 'TN'
    if 'BASEBAND' in s:
        return 'BASEBAND'
    if 'DUW' in s:
        return 'DUW'
    if 'SIU' in s:
        return 'SİU'
    if 'CAT' in s:
        return 'CAT5'
    if 'JUMPER' in s:
        return 'JUMPER'
    if 'DUG' in s:
        return 'DUG'
    if 'RUS' in s:
        return 'RUS'
    return s


def _ekipman_kategorileri(ham: str) -> list:
    """Revizedeki 'Ekipman' kolonu bazen '-' ile ayrılmış BİRDEN FAZLA ekipmanı
    birlikte listeler - her parça kendi kategorisine ayrıştırılıp ayrı ayrı sayılır."""
    if not ham:
        return []
    ham_s = str(ham).strip().upper()
    for a, b in (('İ', 'I'), ('Ş', 'S'), ('Ğ', 'G'), ('Ü', 'U'), ('Ö', 'O'), ('Ç', 'C')):
        ham_s = ham_s.replace(a, b)
    if not ham_s:
        return []

    kategoriler = []
    for parca in ham_s.split('-'):
        kategori = _ekipman_tek_kategori(parca.strip())
        if kategori and kategori not in kategoriler:
            kategoriler.append(kategori)
    return kategoriler


@app.get("/dashboard/ekipman-dagilimi")
def dashboard_ekipman_dagilimi(alt_kirilim: str, yil: int = None, ceyrek: int = 0, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Dağılım Analizi'nde bir alt kırılıma tıklanınca açılan ekipman dağılımı."""
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        df = df_oku(
            "SELECT ekipman, ay FROM kesintiler WHERE yil=? AND alt_kirilim=? AND ekipman IS NOT NULL AND ekipman != ''",
            conn, params=(yil, alt_kirilim)
        )
        conn.close()

        if ceyrek in CEYREK_AYLAR:
            df = df[df['ay'].isin(CEYREK_AYLAR[ceyrek])]

        if df.empty:
            return {"satirlar": [], "toplam_adet": 0}

        kategori_listeleri = df['ekipman'].map(_ekipman_kategorileri)
        patlatilmis = kategori_listeleri.explode()
        patlatilmis = patlatilmis[patlatilmis.notna() & (patlatilmis != '')]
        if patlatilmis.empty:
            return {"satirlar": [], "toplam_adet": 0}

        grup = patlatilmis.value_counts()
        toplam = int(grup.sum())

        satirlar = [
            {'ekipman': kategori, 'adet': int(adet), 'yuzde': round(float(adet / toplam * 100), 2) if toplam else 0}
            for kategori, adet in grup.items()
        ]
        return {"satirlar": satirlar, "toplam_adet": toplam}
    except Exception as e:
        return {"hata": str(e)}

@app.get("/dashboard/ozet-format")
def dashboard_ozet_format(yil: int = None, ceyrek: int = 0, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Revize dosyasındaki 'Özet Format' sheetiyle birebir aynı tablo."""
    try:
        yil = yil if yil is not None else _guncel_yil()
        df = tum_veriyi_oku()
        df = df[df['yil'] == yil]
        if ceyrek in CEYREK_AYLAR:
            df = df[df['ay'].isin(CEYREK_AYLAR[ceyrek])]
        return ozet_format_hesapla(df)
    except Exception as e:
        return {"hata": str(e)}

@app.get("/dashboard/ilce")
def dashboard_ilce(yil: int = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Ilce bazli kesinti ozeti"""
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        df = df_oku(
            "SELECT ilce, il, cluster, reason_yeni_format, kesinti_sure_saat, site_id FROM kesintiler WHERE yil=?",
            conn, params=(yil,)
        )
        conn.close()

        df['kesinti_sure_saat'] = pd.to_numeric(df['kesinti_sure_saat'], errors='coerce')
        df['il'] = df['il'].fillna('')
        df['cluster'] = df['cluster'].fillna('-')

        # ilce adini il ile birlesik yap (Merkez karisikligi icin) - revize yuklemesiyle
        # eklenen yeni satirlarda 'il' bos (NULL) gelebilir.
        df['ilce_goster'] = df.apply(
            lambda r: r['ilce'] + ' (' + str(r['il']).strip()[:3].title() + ')'
            if r['ilce'] == 'Merkez' and pd.notna(r['il']) and str(r['il']).strip()
            else r['ilce'], axis=1
        )

        ilce_ozet = df.groupby(['ilce_goster', 'il']).agg(
            kesinti_sayisi=('site_id', 'count'),
            tekil_saha=('site_id', 'nunique'),
            toplam_sure=('kesinti_sure_saat', 'sum'),
            ort_sure=('kesinti_sure_saat', 'mean'),
        ).reset_index()

        cluster_by_ilce = df.groupby(['ilce_goster', 'cluster']).size().reset_index(name='adet')
        cluster_by_ilce = cluster_by_ilce.loc[cluster_by_ilce.groupby('ilce_goster')['adet'].idxmax()]
        cluster_map = dict(zip(cluster_by_ilce['ilce_goster'], cluster_by_ilce['cluster']))

        reason_by_ilce = df.groupby(['ilce_goster', 'reason_yeni_format']).size().reset_index(name='adet')
        reason_by_ilce = reason_by_ilce.loc[reason_by_ilce.groupby('ilce_goster')['adet'].idxmax()]
        reason_map = dict(zip(reason_by_ilce['ilce_goster'], reason_by_ilce['reason_yeni_format']))

        result = []
        for _, row in ilce_ozet.iterrows():
            result.append({
                'ilce': row['ilce_goster'],
                'il': row['il'],
                'cluster': cluster_map.get(row['ilce_goster'], '-'),
                'kesinti_sayisi': int(row['kesinti_sayisi']),
                'tekil_saha': int(row['tekil_saha']),
                'toplam_sure': round(float(row['toplam_sure']), 1) if not pd.isna(row['toplam_sure']) else 0,
                'ort_sure': round(float(row['ort_sure']), 2) if not pd.isna(row['ort_sure']) else 0,
                'en_cok_reason': reason_map.get(row['ilce_goster'], '-'),
            })

        result.sort(key=lambda x: x['kesinti_sayisi'], reverse=True)
        return result
    except Exception as e:
        return {"hata": str(e)}

@app.get("/dashboard/ilce-detay")
def dashboard_ilce_detay(ilce: str, yil: int = None, ay: str = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        query = "SELECT * FROM kesintiler WHERE ilce=? AND yil=?"
        params = [ilce, yil]
        if ay:
            query += " AND ay=?"
            params.append(ay)
        df = df_oku(query, conn, params=params)
        conn.close()

        df['kesinti_sure_saat'] = pd.to_numeric(df['kesinti_sure_saat'], errors='coerce')

        def _sure_saat(s):
            try:
                if not s or str(s).strip() in ('', 'nan', 'None', '-'):
                    return 0
                p = str(s).split(':')
                return int(p[0]) + int(p[1]) / 60 + (int(p[2]) / 3600 if len(p) > 2 else 0)
            except:
                return 0
        df['_mudahale_saat'] = df['mudahale_suresi'].apply(_sure_saat)

        saha_ozet = df.groupby('site_id').agg(
            kesinti_sayisi=('id', 'count'),
            toplam_sure=('_mudahale_saat', 'sum')
        ).reset_index().sort_values('kesinti_sayisi', ascending=False).head(10)
        saha_ozet['toplam_sure'] = saha_ozet['toplam_sure'].round(1)
        saha_ozet['alt_kirilim_dagilimi'] = saha_ozet['site_id'].map(
            df[df['site_id'].isin(saha_ozet['site_id'])].groupby(['site_id', 'alt_kirilim']).size()
            .unstack(fill_value=0).apply(lambda r: r[r > 0].to_dict(), axis=1)
        )

        mudahale_top = df.groupby('site_id').agg(
            mudahale_saat=('_mudahale_saat', 'sum'),
            kesinti_sayisi=('id', 'count')
        ).reset_index().sort_values('mudahale_saat', ascending=False).head(10)
        mudahale_top['mudahale_saat'] = mudahale_top['mudahale_saat'].round(1)
        mudahale_top['alt_kirilim_dagilimi'] = mudahale_top['site_id'].map(
            df[df['site_id'].isin(mudahale_top['site_id'])].groupby(['site_id', 'alt_kirilim']).size()
            .unstack(fill_value=0).apply(lambda r: r[r > 0].to_dict(), axis=1)
        )

        reason_top_sahalar = {}
        for reason, grp in df.groupby('reason_yeni_format'):
            reason_top_sahalar[reason] = grp.groupby('site_id').agg(
                kesinti_sayisi=('id', 'count'),
                toplam_sure=('kesinti_sure_saat', 'sum')
            ).reset_index().sort_values('kesinti_sayisi', ascending=False).head(5).to_dict('records')

        return {
            'ilce': ilce,
            'ay': ay,
            'yil': yil,
            'toplam_kesinti': int(len(df)),
            'tekil_saha': int(df['site_id'].nunique()),
            'toplam_sure': round(float(df['kesinti_sure_saat'].sum()), 1),
            'reason_dagilimi': df['reason_yeni_format'].value_counts().to_dict(),
            'reason_top_sahalar': reason_top_sahalar,
            'aylik_trend': dict(sorted(df.groupby('ay').size().to_dict().items(), key=lambda x: AY_SIRA.get(x[0], 99))),
            'en_uzun_kesintiler': df.nlargest(5, 'kesinti_sure_saat')[
                ['site_id', 'tarih', 'reason_yeni_format', 'kesinti_sure_saat']
            ].to_dict('records'),
            'saha_listesi': saha_ozet.to_dict('records'),
            'mudahale_top_sahalar': mudahale_top.to_dict('records'),
        }
    except Exception as e:
        return {"hata": str(e)}

@app.get("/dashboard/cluster-detay")
def dashboard_cluster_detay(yil: int = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Cluster bazli ozet"""
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        df = df_oku(
            "SELECT cluster, il, ilce, reason_yeni_format, kesinti_sure_saat, site_id, ay, kok_sebep FROM kesintiler WHERE yil=?",
            conn, params=(yil,)
        )
        conn.close()

        df['kesinti_sure_saat'] = pd.to_numeric(df['kesinti_sure_saat'], errors='coerce')

        result = []
        for cluster, grp in df.groupby('cluster'):
            gs_grp = grp[grp['kok_sebep'].isin(GIRIS_SORUNU_KODLARI)]
            giris_sorunu_ilce_kod = {}
            if not gs_grp.empty:
                for (ilce, kod), adet in gs_grp.groupby(['ilce', 'kok_sebep']).size().items():
                    giris_sorunu_ilce_kod.setdefault(ilce, {})[kod] = int(adet)

            result.append({
                'cluster': cluster,
                'kesinti_sayisi': int(len(grp)),
                'tekil_saha': int(grp['site_id'].nunique()),
                'toplam_sure': round(float(grp['kesinti_sure_saat'].sum()), 1),
                'ort_sure': round(float(grp['kesinti_sure_saat'].mean()), 2),
                'reason_dagilimi': grp['reason_yeni_format'].value_counts().to_dict(),
                'aylik_trend': dict(sorted(grp.groupby('ay').size().to_dict().items(), key=lambda x: AY_SIRA.get(x[0], 99))),
                'ilce_dagilimi': grp.groupby('ilce').size().sort_values(ascending=False).head(5).to_dict(),
                'giris_sorunu_ilce_kod': giris_sorunu_ilce_kod,
            })

        result.sort(key=lambda x: x['kesinti_sayisi'], reverse=True)
        return result
    except Exception as e:
        return {"hata": str(e)}

@app.get("/dashboard/cluster-ay-detay")
def dashboard_cluster_ay_detay(yil: int = None, ay: str = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Belirli bir ay icin cluster bazli detay"""
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        ay_sql, ay_params = _ay_filtre_sql(ay)
        query = "SELECT cluster, il, ilce, reason_yeni_format, kesinti_sure_saat, site_id, ay, kok_sebep FROM kesintiler WHERE yil=?" + ay_sql
        df = df_oku(query, conn, params=[yil] + ay_params)
        conn.close()

        df['kesinti_sure_saat'] = pd.to_numeric(df['kesinti_sure_saat'], errors='coerce')

        result = []
        for cluster, grp in df.groupby('cluster'):
            gs_grp = grp[grp['kok_sebep'].isin(GIRIS_SORUNU_KODLARI)]
            giris_sorunu_ilce_kod = {}
            if not gs_grp.empty:
                for (ilce, kod), adet in gs_grp.groupby(['ilce', 'kok_sebep']).size().items():
                    giris_sorunu_ilce_kod.setdefault(ilce, {})[kod] = int(adet)

            result.append({
                'cluster': cluster,
                'kesinti_sayisi': int(len(grp)),
                'reason_dagilimi': grp['reason_yeni_format'].value_counts().to_dict(),
                'ilce_dagilimi': grp.groupby('ilce').size().sort_values(ascending=False).head(5).to_dict(),
                'giris_sorunu_ilce_kod': giris_sorunu_ilce_kod,
            })

        result.sort(key=lambda x: x['kesinti_sayisi'], reverse=True)
        return result
    except Exception as e:
        return {"hata": str(e)}

@app.get("/dashboard/il-ozet")
def dashboard_il_ozet(yil: int = None, il: str = None, ay: str = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Il bazli ozet - il secilince otomatik goster"""
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        query = "SELECT * FROM kesintiler WHERE yil=?"
        params = [yil]
        if il:
            query += " AND il=?"
            params.append(il)
        if ay:
            query += " AND ay=?"
            params.append(ay)
        df = df_oku(query, conn, params=params)
        conn.close()

        df['kesinti_sure_saat'] = pd.to_numeric(df['kesinti_sure_saat'], errors='coerce')

        return {
            'il': il or 'TUMU',
            'ay': ay,
            'toplam_kesinti': int(len(df)),
            'tekil_saha': int(df['site_id'].nunique()),
            'toplam_sure': round(float(df['kesinti_sure_saat'].sum()), 1),
            'reason_dagilimi': df['reason_yeni_format'].value_counts().to_dict(),
            'aylik_trend': dict(sorted(df.groupby('ay').size().to_dict().items(), key=lambda x: AY_SIRA.get(x[0], 99))),
            'ilce_dagilimi': df.groupby('ilce').size().sort_values(ascending=False).head(8).to_dict(),
            'saha_listesi': df.groupby('site_id').agg(
                kesinti_sayisi=('id', 'count'),
                toplam_sure=('kesinti_sure_saat', 'sum')
            ).reset_index().sort_values('kesinti_sayisi', ascending=False).head(10).to_dict('records'),
        }
    except Exception as e:
        return {"hata": str(e)}

@app.get("/dashboard/il-ilce-reason")
def dashboard_il_ilce_reason(il: str, yil: int = None, ay: str = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Seçilen ilin ilçeleri bazında Reason Dağılımı."""
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        query = "SELECT ilce, reason_yeni_format FROM kesintiler WHERE yil=? AND il=?"
        params = [yil, il]
        ay_sql, ay_params = _ay_filtre_sql(ay)
        query += ay_sql
        params += ay_params
        df = df_oku(query, conn, params=params)
        conn.close()

        sonuc = []
        for ilce, grp in df.groupby('ilce'):
            reason_dagilimi = grp['reason_yeni_format'].value_counts().to_dict()
            toplam = int(len(grp))
            en_cok_reason = max(reason_dagilimi, key=reason_dagilimi.get) if reason_dagilimi else None
            sonuc.append({
                'ilce': ilce,
                'toplam_kesinti': toplam,
                'reason_dagilimi': reason_dagilimi,
                'en_cok_reason': en_cok_reason,
                'en_cok_yuzde': round(reason_dagilimi[en_cok_reason] / toplam * 100, 1) if en_cok_reason else 0,
            })
        sonuc.sort(key=lambda x: x['toplam_kesinti'], reverse=True)
        return sonuc
    except Exception as e:
        return {"hata": str(e)}


@app.get("/dashboard/ilce-reason-top-sahalar")
def dashboard_ilce_reason_top_sahalar(ilceler: str, reason: str, yil: int = None, ay: str = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Çoklu ilçe seçiminde, seçilen kod (reason) için HER İLÇENİN KENDİ en çok kesintisi
    olan ilk 5 sahasını ayrı ayrı döner."""
    try:
        yil = yil if yil is not None else _guncel_yil()
        ilce_listesi = [i.strip() for i in ilceler.split(',') if i.strip()]
        if not ilce_listesi:
            return {}
        conn = baglanti_olustur()
        placeholders = ','.join('?' * len(ilce_listesi))
        query = f"SELECT site_id, ilce, kesinti_sure_saat FROM kesintiler WHERE yil=? AND reason_yeni_format=? AND ilce IN ({placeholders})"
        params = [yil, reason] + ilce_listesi
        ay_sql, ay_params = _ay_filtre_sql(ay)
        query += ay_sql
        params += ay_params
        df = df_oku(query, conn, params=params)
        conn.close()
        if df.empty:
            return {}
        sonuc = {}
        for ilce, grp in df.groupby('ilce'):
            top3 = grp.groupby('site_id').agg(
                kesinti_sayisi=('site_id', 'count'),
                toplam_sure=('kesinti_sure_saat', 'sum')
            ).reset_index().sort_values('kesinti_sayisi', ascending=False).head(5)
            top3['toplam_sure'] = top3['toplam_sure'].round(1)
            sonuc[ilce] = top3.to_dict('records')
        return sonuc
    except Exception as e:
        return {"hata": str(e)}


def _cluster_dagilimi_listesi() -> list:
    """Revizedeki 'Cluster Dağılımı' kolonundaki gerçek değerleri DB'den olduğu gibi döner."""
    conn = baglanti_olustur()
    try:
        cur = conn.cursor()
        cur.execute("SELECT DISTINCT cluster_dagilimi FROM kesintiler WHERE cluster_dagilimi IS NOT NULL AND cluster_dagilimi != '' ORDER BY cluster_dagilimi")
        return [r['cluster_dagilimi'] for r in cur.fetchall()]
    finally:
        conn.close()


@app.get("/dashboard/ust-kategori-3g-oran")
def dashboard_ust_kategori_3g_oran(yil: int = None, ceyrek: str = "0", cluster: str = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Revizedeki 'Üst Kırılım' kolonundaki üst kategorilere göre 3G DATA Lost Trafik oran dağılımı."""
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        query = "SELECT ust_kirilim, data3g, ay FROM kesintiler WHERE yil=? AND ust_kirilim IS NOT NULL AND ust_kirilim != ''"
        params = [yil]
        if cluster and cluster != "TUMU":
            query += " AND cluster_dagilimi=?"
            params.append(cluster)
        df = df_oku(query, conn, params=params)
        conn.close()
        aylar = _ceyrek_aylar_birlesik(ceyrek)
        if aylar:
            df = df[df['ay'].isin(aylar)]
        df['data3g'] = pd.to_numeric(df['data3g'], errors='coerce').fillna(0)

        grup = df.groupby('ust_kirilim')['data3g'].sum()
        toplam = grup.sum()

        satirlar = [
            {'kategori': kategori, 'yuzde_3g': round(float(deger / toplam * 100), 1) if toplam else 0}
            for kategori, deger in grup.sort_values(ascending=False).items()
        ]
        return {'satirlar': satirlar, 'clusterlar': _cluster_dagilimi_listesi()}
    except Exception as e:
        return {"hata": str(e)}

@app.get("/dashboard/ust-kategori-yillik")
def dashboard_ust_kategori_yillik(yillar: str = None, ceyrek: str = "0", cluster: str = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Revizedeki 'Üst Kırılım' kolonundaki üst kategorilerin, seçilen yıllar arasında
    kesinti SAYISI karşılaştırması."""
    try:
        tum_yillar = _db_yillari()
        yil_listesi = [int(y) for y in yillar.split(',') if y.strip()] if yillar else tum_yillar
        secili_ceyrekler = sorted({
            int(p.strip()) for p in str(ceyrek).split(',')
            if p.strip().isdigit() and int(p.strip()) in CEYREK_AYLAR
        }) if ceyrek and ceyrek != "0" else [1, 2, 3, 4]
        mod = "ceyrek" if len(secili_ceyrekler) > 2 else "kategori"

        if not yil_listesi:
            return {"kesinti_sayisi": {}, "yillar": tum_yillar, "ceyrekler": secili_ceyrekler, "mod": mod, "clusterlar": _cluster_dagilimi_listesi()}

        conn = baglanti_olustur()
        placeholders = ','.join('?' * len(yil_listesi))
        query = f"SELECT ust_kirilim, yil, ay FROM kesintiler WHERE yil IN ({placeholders}) AND ust_kirilim IS NOT NULL AND ust_kirilim != ''"
        params = list(yil_listesi)
        if cluster and cluster != "TUMU":
            query += " AND cluster_dagilimi=?"
            params.append(cluster)
        df = df_oku(query, conn, params=params)
        conn.close()

        df['_ceyrek'] = df['ay'].map(AY_TO_CEYREK)
        df = df[df['_ceyrek'].isin(secili_ceyrekler)]
        if df.empty:
            return {"kesinti_sayisi": {}, "yillar": tum_yillar, "ceyrekler": secili_ceyrekler, "mod": mod, "clusterlar": _cluster_dagilimi_listesi()}

        kesinti_sayisi = {}
        if mod == "kategori":
            gruplu = df.groupby(['ust_kirilim', '_ceyrek', 'yil']).size()
            for (kategori, q, yil), adet in gruplu.items():
                kesinti_sayisi.setdefault(str(kategori), {}).setdefault(f"Q{int(q)}", {})[str(int(yil))] = int(adet)
        else:
            gruplu = df.groupby(['_ceyrek', 'yil']).size()
            for (q, yil), adet in gruplu.items():
                kesinti_sayisi.setdefault(f"Q{int(q)}", {})[str(int(yil))] = int(adet)

        return {"kesinti_sayisi": kesinti_sayisi, "yillar": tum_yillar, "ceyrekler": secili_ceyrekler, "mod": mod, "clusterlar": _cluster_dagilimi_listesi()}
    except Exception as e:
        return {"hata": str(e)}

def _cluster_tekrarli_sahalar_hesapla():
    """
    Cluster Kayıp Analizi.xlsx (3G + 4G sheetleri) birikmiş günlük verisinden,
    data lost kaybına üst üste günler halinde etki eden ("tekrarlı") sahaları çıkarır.
    """
    if not os.path.exists(CLUSTER_KAYIP):
        return []

    parcalar = []
    for sheet in ['3G', '4G']:
        try:
            df = pd.read_excel(CLUSTER_KAYIP, sheet_name=sheet)
        except Exception:
            continue
        df.columns = [str(c).strip() for c in df.columns]
        if 'NT' not in df.columns:
            df['NT'] = sheet
        df['TARIH'] = pd.to_datetime(df['TARIH'], errors='coerce').dt.date
        df['SITEID'] = df['SITEID'].astype(str).str.strip()
        df['DATA_LOST_TRAFFIC'] = pd.to_numeric(df['DATA_LOST_TRAFFIC'], errors='coerce').fillna(0)
        df['CLUSTER_ETKI_%'] = pd.to_numeric(df['CLUSTER_ETKI_%'], errors='coerce').fillna(0)
        parcalar.append(df[['SITEID', 'TARIH', 'NT', 'DATA_LOST_TRAFFIC', 'CLUSTER_ETKI_%']])

    if not parcalar:
        return []

    tum_df = pd.concat(parcalar, ignore_index=True).dropna(subset=['TARIH'])
    if tum_df.empty:
        return []

    guncel_tarih = tum_df['TARIH'].max()
    pencere_baslangic = guncel_tarih - timedelta(days=29)
    tum_df = tum_df[tum_df['TARIH'] >= pencere_baslangic]

    etkilenen_df = tum_df[(tum_df['DATA_LOST_TRAFFIC'] > 0) & (tum_df['CLUSTER_ETKI_%'] >= 5)]
    if etkilenen_df.empty:
        return []

    son_30_gun_tekrar_sozluk = etkilenen_df.groupby('SITEID')['TARIH'].nunique().to_dict()

    conn = baglanti_olustur()
    site_idler = tuple(etkilenen_df['SITEID'].unique().tolist())
    soru_isaretleri = ','.join('?' * len(site_idler))
    kesinti_df = df_oku(
        f"SELECT site_id, tarih, alt_kirilim, cluster FROM kesintiler WHERE site_id IN ({soru_isaretleri})",
        conn, params=site_idler
    )
    conn.close()
    kesinti_df['site_id'] = kesinti_df['site_id'].astype(str).str.strip()
    kesinti_sozluk = {
        (r['site_id'], str(r['tarih'])): r['alt_kirilim']
        for _, r in kesinti_df.iterrows()
    }
    cluster_sozluk = {}
    if not kesinti_df.empty:
        dolu_cluster = kesinti_df[kesinti_df['cluster'].notna() & (kesinti_df['cluster'].astype(str).str.strip() != '')]
        if not dolu_cluster.empty:
            cluster_sozluk = dolu_cluster.sort_values('tarih').groupby('site_id')['cluster'].last().to_dict()

    conn2 = baglanti_olustur()
    ariza_df = df_oku(
        f"SELECT id, site_id, not_metni, ekleyen, tarih, olusturma_tarihi FROM cluster_ariza_notlar WHERE site_id IN ({soru_isaretleri})",
        conn2, params=site_idler
    )
    conn2.close()
    ariza_sozluk = {}
    if not ariza_df.empty:
        ariza_df['site_id'] = ariza_df['site_id'].astype(str).str.strip()
        for site_id, grp in ariza_df.sort_values('olusturma_tarihi').groupby('site_id'):
            son = grp.iloc[-1]
            ariza_sozluk[site_id] = {
                'id': int(son['id']), 'not_metni': son['not_metni'],
                'ekleyen': son['ekleyen'], 'tarih': son['tarih'],
            }

    sonuc = []
    for site_id, grp in etkilenen_df.groupby('SITEID'):
        tarihler = sorted(grp['TARIH'].unique())
        if not tarihler:
            continue

        streak = [tarihler[-1]]
        for t in reversed(tarihler[:-1]):
            if (streak[-1] - t).days == 1:
                streak.append(t)
            else:
                break
        streak.reverse()

        son_tarih = streak[-1]
        temiz_gun = (guncel_tarih - son_tarih).days

        if len(streak) < 2 or temiz_gun >= 3:
            continue

        son_gun_satirlari = grp[grp['TARIH'] == son_tarih]
        nt_detay = [
            {'nt': r['NT'], 'cluster_etki_yuzde': round(float(r['CLUSTER_ETKI_%']), 2)}
            for _, r in son_gun_satirlari.iterrows()
        ]

        alt_kirilim_dagilimi = {}
        is_emri_acilmayan = []
        for t in streak:
            kod = kesinti_sozluk.get((site_id, str(t)))
            if not kod:
                is_emri_acilmayan.append(str(t))
            else:
                if kod not in alt_kirilim_dagilimi:
                    alt_kirilim_dagilimi[kod] = {'adet': 0, 'tarihler': []}
                alt_kirilim_dagilimi[kod]['adet'] += 1
                alt_kirilim_dagilimi[kod]['tarihler'].append(str(t))

        sonuc.append({
            'site_id': site_id,
            'cluster': cluster_sozluk.get(site_id, ''),
            'ilk_tarih': str(streak[0]),
            'son_tarih': str(son_tarih),
            'ardisik_gun_sayisi': len(streak),
            'nt_detay': nt_detay,
            'alt_kirilim_dagilimi': alt_kirilim_dagilimi,
            'is_emri_acilmayan_tarihler': is_emri_acilmayan,
            'son_30_gun_tekrar': int(son_30_gun_tekrar_sozluk.get(site_id, 0)),
            'son_ariza_notu': ariza_sozluk.get(site_id),
        })

    sonuc.sort(key=lambda x: x['ardisik_gun_sayisi'], reverse=True)
    return sonuc


@app.get("/dashboard/cluster-tekrarli-sahalar")
def dashboard_cluster_tekrarli_sahalar(token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Cluster Analizi haritasının altındaki 'Cluster Analiz Raporu' butonu için tekrarlı saha listesi."""
    try:
        return _cluster_tekrarli_sahalar_hesapla()
    except Exception as e:
        return {"hata": str(e)}


@app.post("/cluster/ariza-ekle")
async def cluster_ariza_ekle(data: dict, token_data = Depends(rol_kontrol("yetkili"))):
    """Cluster Analiz Raporu'ndaki bir saha için manuel arıza problemi notu ekler."""
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        tarih = data.get('tarih', simdi[:10])
        ekleyen = token_data.get('sub', '')
        c.execute("""
            INSERT INTO cluster_ariza_notlar (site_id, cluster, not_metni, ekleyen, tarih, olusturma_tarihi)
            VALUES (?, ?, ?, ?, ?, ?)
            RETURNING id
        """, (
            data.get('site_id'), data.get('cluster', ''), data.get('not_metni', ''),
            ekleyen, tarih, simdi
        ))
        yeni_id = c.fetchone()['id']
        conn.commit()
        conn.close()
        return {"basarili": True, "id": yeni_id, "ekleyen": ekleyen, "tarih": tarih}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}


@app.get("/cluster/ariza-gecmis")
def cluster_ariza_gecmis(site_id: str, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Bir sahanın tüm geçmiş manuel arıza tespiti notlarını (en yeniden eskiye) döner."""
    try:
        conn = baglanti_olustur()
        df = df_oku(
            "SELECT id, cluster, not_metni, ekleyen, tarih, olusturma_tarihi FROM cluster_ariza_notlar WHERE site_id=? ORDER BY olusturma_tarihi DESC",
            conn, params=(site_id,)
        )
        conn.close()
        return df.to_dict('records')
    except Exception as e:
        return {"hata": str(e)}


@app.delete("/cluster/ariza-sil/{not_id}")
async def cluster_ariza_sil(not_id: int, token_data = Depends(rol_kontrol("admin"))):
    """Silinen not site_id'nin en güncel notuysa, kalan en son not (varsa) da döner."""
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("SELECT site_id FROM cluster_ariza_notlar WHERE id=?", (not_id,))
        row = c.fetchone()
        site_id = row['site_id'] if row else None
        c.execute("DELETE FROM cluster_ariza_notlar WHERE id=?", (not_id,))
        conn.commit()
        yeni_son = None
        if site_id:
            c.execute("""
                SELECT id, not_metni, ekleyen, tarih FROM cluster_ariza_notlar
                WHERE site_id=? ORDER BY olusturma_tarihi DESC LIMIT 1
            """, (site_id,))
            r = c.fetchone()
            if r:
                yeni_son = {"id": r['id'], "not_metni": r['not_metni'], "ekleyen": r['ekleyen'], "tarih": r['tarih']}
        conn.close()
        return {"basarili": True, "site_id": site_id, "son_ariza_notu": yeni_son}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}


@app.put("/cluster/ariza-guncelle/{not_id}")
async def cluster_ariza_guncelle(not_id: int, data: dict, token_data = Depends(rol_kontrol("yetkili"))):
    """Var olan bir arıza tespiti notunun metnini günceller (yeni kayıt eklemez)."""
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("UPDATE cluster_ariza_notlar SET not_metni=? WHERE id=?", (data.get('not_metni', ''), not_id))
        conn.commit()
        conn.close()
        return {"basarili": True}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}


def _gelir_bandi(gelir):
    try:
        g = float(gelir)
    except (TypeError, ValueError):
        return '-'
    if g <= 1_000_000:
        return '+1m'
    elif g <= 5_000_000:
        return '1-5m'
    elif g <= 10_000_000:
        return '5-10m'
    elif g <= 15_000_000:
        return '10-15m'
    else:
        return '15m+'


def _backup_dakika(backup_str):
    """'HH:MM:SS' metnini dakikaya çevirir. Çözülemezse None döner."""
    try:
        if not backup_str or str(backup_str).strip() in ('', '-', 'None', 'nan', 'NaT'):
            return None
        parcalar = str(backup_str).strip().split(':')
        return int(parcalar[0]) * 60 + int(parcalar[1])
    except:
        return None


def _revize_aksiyon_yaz(site_id: str, aksiyon_metni: str, yil: int = None):
    """
    Akü takipte aksiyon girilince, sahanın REASON YENİ FORMAT'ı ENERJİ/ENERJİ Tİ olan
    en son kesinti satırındaki 'aksiyon' kolonuna yazar ve hazır revize dosyasını yeniler.
    """
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("""
            SELECT id FROM kesintiler
            WHERE site_id=? AND yil=? AND reason_yeni_format IN ('ENERJİ','ENERJİ Tİ')
            ORDER BY tarih DESC LIMIT 1
        """, (site_id, yil))
        row = c.fetchone()
        if row:
            c.execute("UPDATE kesintiler SET aksiyon=? WHERE id=?", (aksiyon_metni, row['id']))
            conn.commit()
        conn.close()
        if row:
            tum_kesintiler_export_et(_revize_sablon_bul(yil), _revize_hazir_yolu(yil), yil=yil)
    except Exception as e:
        print(f"Revize aksiyon yazma hatası: {e}")

def _gun_devri_satirlarini_at(df: pd.DataFrame) -> pd.DataFrame:
    """Gün devreden enerji kesintisinin devam satırını atar (analitik.aku_ml.gun_devri_maskesi ile aynı kural):
    1. gün 23:59'da biten, ertesi gün 00:00'da başlayan satıra aynı backup tekrar yazılır; saha bir kez kesilmiştir."""
    from analitik.aku_ml import gun_devri_maskesi
    return df[~gun_devri_maskesi(df)]


def _backup_egilimi(grup: pd.DataFrame, en_son_tarih) -> dict:
    """Sahanın son 12 aydaki enerji kesintilerinin backup dizisi (eskiden yeniye, en fazla 10) ve eğilimi.
    Eğilim: son 3 olayın ortalaması, öncekilerin ortalamasına göre %20+ düşük → düşüyor, %20+ yüksek → artıyor,
    arada → stabil; 4'ten az olay → az veri. (grup: tarihe göre yeniden eskiye sıralı, gün devri satırları atılmış)"""
    g = grup.copy()
    g['_t'] = pd.to_datetime(g['tarih'], errors='coerce')
    if pd.notna(en_son_tarih):
        g = g[g['_t'] >= en_son_tarih - pd.DateOffset(months=12)]
    g = g.head(10).iloc[::-1]
    dizi = [{'tarih': str(r['tarih'])[:10], 'dk': _backup_dakika(r['backup'])} for _, r in g.iterrows()]
    dk = [x['dk'] for x in dizi if x['dk'] is not None]
    if len(dk) < 4:
        egilim = 'az veri'
    else:
        son, once = sum(dk[-3:]) / 3, sum(dk[:-3]) / len(dk[:-3])
        egilim = 'stabil' if once <= 0 else ('düşüyor' if son < once * 0.8 else 'artıyor' if son > once * 1.2 else 'stabil')
    return {'backup_dizi': dizi, 'egilim': egilim}


def _aku_analiz_hesapla(yil: int = None):
    """
    Akü analiz: revizenin en güncel halinden son 3 kesintinin backup süresi baz alınır.
    Ortalaması 1 saat ve altı ise Kritik, 1-2 saat arası ise Uyarı.
    yil=None (veya DB'deki en güncel yıl) -> "canlı mod": tüm yıllardaki kesintiler
    üzerinden hesaplanır. yil açıkça GEÇMİŞ bir yıl olarak verilirse o yıl sadece o
    yılın verisiyle dondurulmuş bir görünüm olarak hesaplanır.
    """
    db_yillari = _db_yillari()
    guncel_yil = max(db_yillari) if db_yillari else _guncel_yil()
    canli_mod = (yil is None) or (yil == guncel_yil)

    conn = baglanti_olustur()
    if canli_mod:
        df = df_oku("""
            SELECT site_id, tarih, backup, aku_bilgisi, il, ilce, cluster, problem_turu, spof, gelir, saha_durumu,
                   kesinti_baslangic, kesinti_bitis
            FROM kesintiler
            WHERE problem_turu LIKE '%ELEKTRIK%' AND problem_turu NOT LIKE '%GEÇİŞ%' AND problem_turu NOT LIKE '%GECIS%' AND COALESCE(kok_sebep,'') NOT ILIKE '%SMALLCELL%' AND COALESCE(alt_kirilim,'') NOT ILIKE '%SMALLCELL%'
            AND aku_bilgisi != '' AND aku_bilgisi IS NOT NULL
            ORDER BY site_id, tarih DESC
        """, conn)
        en_son_satir = df_oku("SELECT MAX(tarih) AS en_son FROM kesintiler", conn)
    else:
        df = df_oku("""
            SELECT site_id, tarih, backup, aku_bilgisi, il, ilce, cluster, problem_turu, spof, gelir, saha_durumu,
                   kesinti_baslangic, kesinti_bitis
            FROM kesintiler
            WHERE problem_turu LIKE '%ELEKTRIK%' AND problem_turu NOT LIKE '%GEÇİŞ%' AND problem_turu NOT LIKE '%GECIS%' AND COALESCE(kok_sebep,'') NOT ILIKE '%SMALLCELL%' AND COALESCE(alt_kirilim,'') NOT ILIKE '%SMALLCELL%'
            AND aku_bilgisi != '' AND aku_bilgisi IS NOT NULL
            AND yil = ?
            ORDER BY site_id, tarih DESC
        """, conn, params=(yil,))
        en_son_satir = df_oku("SELECT MAX(tarih) AS en_son FROM kesintiler WHERE yil=?", conn, params=(yil,))
    notlar = df_oku("SELECT * FROM aku_notlar ORDER BY olusturma_tarihi DESC", conn)
    conn.close()
    # gün devreden kesinti tek kesinti: aynı backup iki kez "son 3"e girmesin
    df = _gun_devri_satirlarini_at(df).sort_values(['site_id', 'tarih'], ascending=[True, False])

    en_son_tarih = pd.to_datetime(en_son_satir.iloc[0]['en_son'], errors='coerce') if not en_son_satir.empty else pd.NaT
    from analitik.aku_ml import alti_ay_siniri
    alt_sinir_tarih = alti_ay_siniri(en_son_tarih) if pd.notna(en_son_tarih) else None

    sonuc = []
    for site_id, grup in df.groupby('site_id'):
        son3 = grup.head(3)
        if len(son3) < 3:
            continue
        if alt_sinir_tarih is not None:
            en_eski_kesinti_tarih = pd.to_datetime(son3.iloc[-1]['tarih'], errors='coerce')
            if pd.notna(en_eski_kesinti_tarih) and en_eski_kesinti_tarih < alt_sinir_tarih:
                continue
        aku_bilgisi = son3.iloc[0]['aku_bilgisi']
        il = son3.iloc[0]['il']
        ilce = son3.iloc[0]['ilce']
        cluster = son3.iloc[0]['cluster']
        spof = son3.iloc[0]['spof'] if pd.notna(son3.iloc[0]['spof']) else None
        gelir = son3.iloc[0]['gelir'] if pd.notna(son3.iloc[0]['gelir']) else None
        saha_durumu = son3.iloc[0]['saha_durumu'] if pd.notna(son3.iloc[0]['saha_durumu']) else '-'

        kesintiler_list = []
        dakikalar = []
        for _, row in son3.iterrows():
            dk = _backup_dakika(row['backup'])
            kesintiler_list.append({
                'tarih': str(row['tarih']),
                'backup': row['backup'],
                'backup_dakika': dk,
                'yetersiz': dk is None or dk < 60,
                'sifir': dk == 0 or dk is None,
            })
            dakikalar.append(dk if dk is not None else 0)

        ort_dk = sum(dakikalar) / len(dakikalar) if dakikalar else 0

        if ort_dk <= 60:
            durum = "Kritik"
        elif ort_dk <= 120:
            durum = "Uyarı"
        else:
            durum = None

        son_not = None
        site_notlar = notlar[notlar['site_id'] == site_id]
        if not site_notlar.empty:
            son_not = site_notlar.iloc[0].to_dict()
            if son_not and son_not.get('aksiyon_alindi'):
                son_not_tarih = son_not.get('tarih', '')
                son_kesinti_tarih = str(grup.iloc[0]['tarih'])
                son_kesinti_dk = _backup_dakika(grup.iloc[0]['backup'])
                if (son_not_tarih and son_kesinti_tarih > son_not_tarih
                        and son_kesinti_dk is not None and son_kesinti_dk < 60):
                    durum = "Tekrar Uyarı"
                elif son_not_tarih and son_kesinti_tarih <= son_not_tarih:
                    durum = "Takip Ediliyor"

        if durum is None:
            continue

        sonuc.append({
            'site_id': site_id,
            'aku_bilgisi': aku_bilgisi,
            'ort_backup_dk': round(ort_dk, 1),
            'il': il,
            'ilce': ilce,
            'cluster': cluster,
            'spof': spof,
            'gelir_bandi': _gelir_bandi(gelir),
            'saha_durumu': saha_durumu,
            'son_kesintiler': kesintiler_list,
            'durum': durum,
            'son_not': son_not,
            **_backup_egilimi(grup, en_son_tarih),
        })

    mevcut_site_idler = [s['site_id'] for s in sonuc if not s.get('manuel')]
    conn2 = baglanti_olustur()
    manuel_df = df_oku("SELECT * FROM manuel_sahalar WHERE tip='aku'", conn2)

    aku_referans = {str(k).strip().upper(): v for k, v in aku_sozluk_oku(REFERANS_DOSYA).items()}
    saha_bilgileri_referans = saha_bilgileri_sozluk_oku(REFERANS_DOSYA)
    gelir_referans = {str(k).strip().upper(): v for k, v in gelir_sozluk_oku(REFERANS_DOSYA).items()}
    spof_referans = {str(k).strip().upper(): v for k, v in spof_sozluk_oku(REFERANS_DOSYA).items()}
    saha_durumu_referans = {str(k).strip().upper(): v for k, v in saha_durumu_sozluk_oku(REFERANS_DOSYA).items()}

    for _, m in manuel_df.iterrows():
        site_id = m['site_id']
        if site_id in mevcut_site_idler:
            continue
        site_notlar = notlar[notlar['site_id'] == site_id]
        son_not = site_notlar.iloc[0].to_dict() if not site_notlar.empty else None

        durum = "Manuel"
        oneri = m['aciklama']

        son_kesinti_tarih = None
        if son_not and son_not.get('aksiyon_alindi'):
            son_not_tarih = son_not.get('tarih', '')
            kesinti_kontrol = df[
                (df['site_id'] == site_id) &
                (df['tarih'].astype(str) > son_not_tarih)
            ]
            if not kesinti_kontrol.empty:
                durum = "Tekrar Uyarı"
                oneri = "Manuel eklenen sahada aksiyon alınmıştı ancak tekrar kesinti mevcut"
                son_kesinti_tarih = str(kesinti_kontrol.iloc[0]['tarih'])
            else:
                durum = "Takip Ediliyor"
                oneri = "Aksiyon alındı, takipte"

        site_id_norm = str(site_id).strip().upper()
        il_ref, ilce_ref = saha_bilgileri_referans.get(site_id, ('', ''))
        cluster_ref = f"{il_ref} Merkez" if il_ref else ''
        aku_bilgisi_ref = aku_referans.get(site_id_norm, '-')
        spof_ref = spof_referans.get(site_id_norm)
        gelir_ref = gelir_referans.get(site_id_norm)
        saha_durumu_ref = saha_durumu_referans.get(site_id_norm, '-')

        sonuc.append({
            'site_id': site_id,
            'aku_bilgisi': aku_bilgisi_ref or '-',
            'ort_backup_dk': None,
            'il': il_ref,
            'ilce': ilce_ref,
            'cluster': cluster_ref,
            'spof': spof_ref,
            'gelir_bandi': _gelir_bandi(gelir_ref),
            'saha_durumu': saha_durumu_ref,
            'son_kesintiler': [],
            'durum': durum,
            'oneri': oneri,
            'son_not': son_not,
            'manuel': True,
            'manuel_id': int(m['id']),
            'manuel_aciklama': m['aciklama'],
            'son_kesinti_tarih': son_kesinti_tarih if durum == "Tekrar Uyarı" else None,
        })
    conn2.close()

    durum_sira = {"Tekrar Uyarı": 0, "Kritik": 1, "Uyarı": 2, "Manuel": 3, "Takip Ediliyor": 4}
    sonuc.sort(key=lambda x: durum_sira.get(x['durum'], 4))
    return sonuc


@app.get("/aku/analiz")
def aku_analiz(yil: int = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    try:
        return _aku_analiz_hesapla(yil)
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}

@app.post("/aku/not-ekle")
async def aku_not_ekle(data: dict, background_tasks: BackgroundTasks, token_data = Depends(rol_kontrol("yetkili"))):
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        tarih = data.get('tarih', simdi[:10])
        c.execute("""
            INSERT INTO aku_notlar (site_id, not_metni, aksiyon_turu, aksiyon_alindi, tarih, olusturma_tarihi)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            data.get('site_id'),
            data.get('not_metni', ''),
            data.get('aksiyon_turu', ''),
            1 if data.get('aksiyon_turu') else 0,
            tarih,
            simdi
        ))
        conn.commit()
        conn.close()
        if data.get('aksiyon_turu'):
            aksiyon_metni = f"{data.get('aksiyon_turu')} - {data.get('not_metni', '')} ({tarih})"
            background_tasks.add_task(_revize_aksiyon_yaz, data.get('site_id'), aksiyon_metni)
        return {"basarili": True}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.get("/aku/excel-indir")
def aku_excel_indir(yil: int = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Akü analiz sonuçlarını (aku/analiz ile birebir aynı veri) Excel olarak indir"""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import PatternFill, Font, Alignment
        from openpyxl.worksheet.datavalidation import DataValidation
        import tempfile

        veriler = _aku_analiz_hesapla(yil)

        wb = Workbook()
        ws = wb.active
        ws.title = "Akü Analiz"

        basliklar = ["Site ID", "İlçe", "Cluster", "Akü Bilgisi", "Manuel Eklendi", "Manuel Açıklama",
                     "Durum", "Ort. Backup (dk)", "SPOF", "Gelir Bandı", "Saha Durumu", "Önem Derecesi",
                     "Kesinti 1 Tarihi", "Backup 1", "Kesinti 2 Tarihi", "Backup 2",
                     "Kesinti 3 Tarihi", "Backup 3", "Son Not", "Aksiyon Türü", "Aksiyon Tarihi"]

        baslik_fill = PatternFill('solid', fgColor='FF185FA5')
        baslik_font = Font(color='FFFFFFFF', bold=True)
        for col, baslik in enumerate(basliklar, 1):
            h = ws.cell(row=1, column=col, value=baslik)
            h.fill = baslik_fill
            h.font = baslik_font
            h.alignment = Alignment(horizontal='center')

        durum_renk = {
            "Kritik": "FFFFC7CE",
            "Tekrar Uyarı": "FFFFF2CC",
            "Uyarı": "FFFFF2CC",
            "Manuel": "FFFFF3CD",
            "Takip Ediliyor": "FFE2EFDA",
        }

        aksiyon_turu_col = basliklar.index("Aksiyon Türü") + 1

        satir = 2
        for s in veriler:
            manuel_mi = bool(s.get('manuel'))
            onem_derecesi = f"SPOF: {s['spof'] if s['spof'] is not None else '-'} | Gelir: {s['gelir_bandi']} | Saha Durumu: {s['saha_durumu']}"
            row_data = [
                s['site_id'], s['ilce'], s['cluster'], s['aku_bilgisi'],
                "Evet" if manuel_mi else "Hayır",
                s.get('manuel_aciklama', '') if manuel_mi else '',
                s['durum'],
                s.get('ort_backup_dk') if s.get('ort_backup_dk') is not None else '',
                s['spof'] if s['spof'] is not None else '-',
                s['gelir_bandi'],
                s['saha_durumu'],
                onem_derecesi,
            ]
            for i in range(3):
                if i < len(s['son_kesintiler']):
                    k = s['son_kesintiler'][i]
                    row_data.append(k['tarih'])
                    row_data.append(k['backup'][:5] if k['backup'] else '')
                else:
                    row_data.append('')
                    row_data.append('')
            row_data.extend([
                s['son_not']['not_metni'] if s['son_not'] else '',
                s['son_not']['aksiyon_turu'] if s['son_not'] and s['son_not'].get('aksiyon_turu') else '',
                s['son_not']['tarih'] if s['son_not'] and s['son_not'].get('aksiyon_alindi') else '',
            ])

            fill = PatternFill('solid', fgColor=durum_renk.get(s['durum'], 'FFFFFFFF'))
            for col, deger in enumerate(row_data, 1):
                c = ws.cell(row=satir, column=col, value=deger)
                c.fill = fill
            satir += 1

        if satir > 2:
            dv = DataValidation(type="list", formula1=f'"{",".join(AKSIYON_TURLERI_AKU)}"', allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(f"{ws.cell(row=2, column=aksiyon_turu_col).coordinate}:{ws.cell(row=satir - 1, column=aksiyon_turu_col).coordinate}")

        for col in ws.columns:
            max_len = max((len(str(c.value)) for c in col if c.value), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 2, 40)

        with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
            wb.save(tmp.name)
            tmp_path = tmp.name

        return FileResponse(
            path=tmp_path,
            filename='aku_analiz.xlsx',
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            headers={"Cache-Control": "no-cache"}
        )
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}

_AY_ADLARI_TR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def _son12_ay_baslangic(conn):
    """Veri olan son günün ayı dahil geriye 12 takvim ayının ilk günü (yıl geçişinde sıfırlanmaz)."""
    en_son = df_oku("SELECT MAX(tarih) AS en_son FROM kesintiler", conn)
    t = pd.to_datetime(en_son.iloc[0]['en_son'], errors='coerce') if not en_son.empty else pd.NaT
    if pd.isna(t):
        t = pd.Timestamp.today()
    return (t.normalize().replace(day=1) - pd.DateOffset(months=11)).strftime('%Y-%m-%d')


def _sicaklik_analiz_hesapla(yil: int = None, son12: bool = False):
    """Sıcaklık kaynaklı kesinti analizi.
    son12=True: son 12 ay (yıllar arası; aylık dağılım "Ay (YY)" anahtarlarıyla, kronolojik).
    Aksi halde yil (verilmezse güncel yıl) — yıllık görünüm ve ortak kritik saha analizi için."""
    conn = baglanti_olustur()
    if son12:
        df = df_oku("""
            SELECT site_id, tarih, ay, kesinti_sure_saat, backup,
                   aku_bilgisi, il, ilce, cluster, yil
            FROM kesintiler
            WHERE reason_yeni_format = 'SICAKLIK'
            AND tarih >= ?
            ORDER BY site_id, tarih DESC
        """, conn, params=(_son12_ay_baslangic(conn),))
    else:
        yil = yil if yil is not None else _guncel_yil()
        df = df_oku("""
            SELECT site_id, tarih, ay, kesinti_sure_saat, backup,
                   aku_bilgisi, il, ilce, cluster, yil
            FROM kesintiler
            WHERE reason_yeni_format = 'SICAKLIK'
            AND yil = ?
            ORDER BY site_id, tarih DESC
        """, conn, params=(yil,))

    notlar = df_oku(
        "SELECT * FROM sicaklik_notlar ORDER BY olusturma_tarihi DESC",
        conn
    )
    conn.close()

    df['kesinti_sure_saat'] = pd.to_numeric(df['kesinti_sure_saat'], errors='coerce')

    sonuc = []
    for site_id, grup in df.groupby('site_id'):
        kesinti_sayisi = len(grup)
        toplam_sure = round(float(grup['kesinti_sure_saat'].sum()), 2)
        ort_sure = round(float(grup['kesinti_sure_saat'].mean()), 2)
        son3 = grup.head(3)

        if kesinti_sayisi >= 3:
            risk = "Kritik"
        elif kesinti_sayisi == 2:
            risk = "Riskli"
        else:
            risk = "Uyarı"

        if son12:
            _t = pd.to_datetime(grup['tarih'], errors='coerce').dropna().sort_values()
            aylik = {}
            for d in _t:
                k = f"{_AY_ADLARI_TR[d.month - 1]} ({d.year % 100:02d})"
                aylik[k] = aylik.get(k, 0) + 1
        else:
            aylik = grup.groupby('ay').size().to_dict()

        site_notlar = notlar[notlar['site_id'] == site_id]
        son_not = site_notlar.iloc[0].to_dict() if not site_notlar.empty else None

        if son_not:
            son_not_tarih = son_not.get('tarih', '')
            son_kesinti_tarih = str(grup.iloc[0]['tarih'])
            if son_not_tarih and son_kesinti_tarih > son_not_tarih and kesinti_sayisi >= 2:
                risk = "Tekrar Uyarı"
            elif son_not_tarih and son_kesinti_tarih <= son_not_tarih:
                risk = "Takip Ediliyor"

        sonuc.append({
            'site_id': site_id,
            'il': str(grup.iloc[0]['il']) if pd.notna(grup.iloc[0]['il']) else '',
            'ilce': str(grup.iloc[0]['ilce']) if pd.notna(grup.iloc[0]['ilce']) else '',
            'cluster': str(grup.iloc[0]['cluster']) if pd.notna(grup.iloc[0]['cluster']) else '',
            'kesinti_sayisi': kesinti_sayisi,
            'toplam_sure': float(toplam_sure) if pd.notna(toplam_sure) else 0,
            'ort_sure': float(ort_sure) if pd.notna(ort_sure) else 0,
            'risk': risk,
            'aylik_dagilim': aylik,
            'son_kesintiler': son3[['tarih', 'kesinti_sure_saat']].fillna(0).to_dict('records'),
            'son_not': son_not,
        })

    mevcut_site_idler = [s['site_id'] for s in sonuc if not s.get('manuel')]
    conn2 = baglanti_olustur()
    manuel_df = df_oku("""
        SELECT * FROM manuel_sahalar WHERE tip='sicaklik'
    """, conn2)
    conn2.close()

    saha_bilgileri_referans = saha_bilgileri_sozluk_oku(REFERANS_DOSYA)
    gelir_referans = {str(k).strip().upper(): v for k, v in gelir_sozluk_oku(REFERANS_DOSYA).items()}
    spof_referans = {str(k).strip().upper(): v for k, v in spof_sozluk_oku(REFERANS_DOSYA).items()}
    saha_durumu_referans = {str(k).strip().upper(): v for k, v in saha_durumu_sozluk_oku(REFERANS_DOSYA).items()}

    for _, m in manuel_df.iterrows():
        site_id = m['site_id']
        site_notlar = notlar[notlar['site_id'] == site_id]
        son_not = site_notlar.iloc[0].to_dict() if not site_notlar.empty else None

        risk = "Manuel"
        durum = "Manuel"
        oneri = m['aciklama']

        son_kesinti_tarih = None
        if son_not and son_not.get('aksiyon_alindi'):
            son_not_tarih = son_not.get('tarih', '')
            kesinti_kontrol = df[
                (df['site_id'] == site_id) &
                (df['tarih'].astype(str) > son_not_tarih)
            ]

            if not kesinti_kontrol.empty:
                risk = "Tekrar Uyarı"
                durum = "Tekrar Uyarı"
                oneri = "Manuel eklenen sahada aksiyon alınmıştı ancak tekrar kesinti mevcut"
                son_kesinti_tarih = str(kesinti_kontrol.iloc[0]['tarih'])
            else:
                risk = "Takip Ediliyor"
                durum = "Takip Ediliyor"
                oneri = "Aksiyon alındı, takipte"

        site_id_norm = str(site_id).strip().upper()
        il_ref, ilce_ref = saha_bilgileri_referans.get(site_id, ('', ''))
        cluster_ref = f"{il_ref} Merkez" if il_ref else ''
        spof_ref = spof_referans.get(site_id_norm)
        gelir_ref = gelir_referans.get(site_id_norm)
        saha_durumu_ref = saha_durumu_referans.get(site_id_norm, '-')

        sonuc.append({
            'site_id': site_id,
            'aku_bilgisi': '-',
            'il': il_ref,
            'ilce': ilce_ref,
            'cluster': cluster_ref,
            'spof': spof_ref,
            'gelir_bandi': _gelir_bandi(gelir_ref),
            'saha_durumu': saha_durumu_ref,
            'son_kesintiler': [],
            'durum': durum,
            'risk': risk,
            'oneri': oneri,
            'son_not': son_not,
            'manuel': True,
            'manuel_id': int(m['id']),
            'manuel_aciklama': m['aciklama'],
            'son_kesinti_tarih': son_kesinti_tarih if durum == "Tekrar Uyarı" else None,
        })

    risk_sira = {"Tekrar Uyarı": 0, "Kritik": 1, "Riskli": 2, "Uyarı": 3, "Manuel": 4, "Takip Ediliyor": 5}
    sonuc.sort(key=lambda x: risk_sira.get(x['risk'], 6))
    return sonuc


@app.get("/sicaklik/analiz")
def sicaklik_analiz(yil: int = None, son12: bool = False, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Sıcaklık kaynaklı kesinti analizi (son12=true: son 12 ay, yıl geçişinde sıfırlanmaz)"""
    try:
        return _sicaklik_analiz_hesapla(yil, son12)
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}

@app.get("/sicaklik/ortak-kritik-sahalar")
def sicaklik_ortak_kritik_sahalar(token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Veritabanındaki TÜM yıllarda risk seviyesi 'Kritik' olarak tekrar eden ORTAK sahaları döner."""
    try:
        yillar = _db_yillari()
        if len(yillar) < 2:
            return []
        kritik_setleri = []
        detaylar = {}
        for yil in yillar:
            veriler = _sicaklik_analiz_hesapla(yil)
            kritikler = {s['site_id'] for s in veriler if s.get('risk') == 'Kritik' and not s.get('manuel')}
            kritik_setleri.append(kritikler)
            for s in veriler:
                if s['site_id'] in kritikler:
                    detaylar.setdefault(s['site_id'], {})[yil] = {
                        'kesinti_sayisi': s.get('kesinti_sayisi'),
                        'toplam_sure': s.get('toplam_sure'),
                        'il': s.get('il'), 'ilce': s.get('ilce'), 'cluster': s.get('cluster'),
                    }
        ortak = set.intersection(*kritik_setleri) if kritik_setleri else set()
        sonuc = []
        for site_id in ortak:
            yillik = detaylar.get(site_id, {})
            ilk = next(iter(yillik.values()), {})
            sonuc.append({
                'site_id': site_id,
                'il': ilk.get('il', ''),
                'ilce': ilk.get('ilce', ''),
                'cluster': ilk.get('cluster', ''),
                'yillik_detay': yillik,
                'kritik_yil_sayisi': len(yillik),
            })
        sonuc.sort(key=lambda x: x['site_id'])
        return sonuc
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}

@app.post("/sicaklik/not-ekle")
async def sicaklik_not_ekle(data: dict, token_data = Depends(rol_kontrol("yetkili"))):
    try:
        from datetime import datetime
        conn = baglanti_olustur()
        c = conn.cursor()
        simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        c.execute("""
            INSERT INTO sicaklik_notlar
            (site_id, not_metni, aksiyon_turu, aksiyon_alindi, tarih, olusturma_tarihi)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            data.get('site_id'),
            data.get('not_metni', ''),
            data.get('aksiyon_turu', ''),
            1 if data.get('aksiyon_turu') else 0,
            data.get('tarih', simdi[:10]),
            simdi
        ))
        conn.commit()
        conn.close()
        return {"basarili": True}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.get("/aksiyon/aylik-ozet")
def aksiyon_aylik_ozet(token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Aylık aksiyon özeti - grafik için"""
    try:
        conn = baglanti_olustur()

        aku_df = df_oku("""
            SELECT id, site_id, tarih, aksiyon_turu, not_metni FROM aku_notlar
            WHERE aksiyon_turu IS NOT NULL AND aksiyon_turu != ''
            ORDER BY tarih DESC
        """, conn)

        sic_df = df_oku("""
            SELECT id, site_id, tarih, aksiyon_turu, not_metni FROM sicaklik_notlar
            WHERE aksiyon_turu IS NOT NULL AND aksiyon_turu != ''
            ORDER BY tarih DESC
        """, conn)
        conn.close()

        def aylik_grupla(df):
            if df.empty:
                return []
            df = df.copy()
            df['ay'] = pd.to_datetime(df['tarih'], errors='coerce').dt.strftime('%Y-%m')
            return df.groupby(['ay', 'aksiyon_turu']).size().reset_index(
                name='adet').to_dict('records')

        def saha_listesi(df):
            if df.empty:
                return []
            return df[['id', 'site_id', 'tarih', 'aksiyon_turu', 'not_metni']].to_dict('records')

        return {
            'aku': aylik_grupla(aku_df),
            'sicaklik': aylik_grupla(sic_df),
            'aku_detay': saha_listesi(aku_df),
            'sicaklik_detay': saha_listesi(sic_df),
        }
    except Exception as e:
        return {"hata": str(e)}

@app.delete("/aku/not-sil/{not_id}")
async def aku_not_sil(not_id: int, token_data = Depends(rol_kontrol("yetkili"))):
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("DELETE FROM aku_notlar WHERE id=?", (not_id,))
        conn.commit()
        conn.close()
        return {"basarili": True}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.delete("/aku/not-sil-saha/{site_id}")
async def aku_not_sil_saha(site_id: str, token_data = Depends(rol_kontrol("yetkili"))):
    """Bir sahaya ait tüm akü aksiyon kayıtlarını topluca siler."""
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("DELETE FROM aku_notlar WHERE site_id=?", (site_id,))
        silinen = c.rowcount
        conn.commit()
        conn.close()
        return {"basarili": True, "silinen": silinen}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.post("/aku/not-sil-coklu")
async def aku_not_sil_coklu(data: dict, token_data = Depends(rol_kontrol("yetkili"))):
    """Seçilen id listesindeki akü aksiyon kayıtlarını topluca siler."""
    try:
        ids = [int(i) for i in (data.get('ids') or [])]
        if not ids:
            return {"basarili": False, "hata": "id listesi boş"}
        conn = baglanti_olustur()
        c = conn.cursor()
        yer_tutucu = ",".join(["?"] * len(ids))
        c.execute(f"DELETE FROM aku_notlar WHERE id IN ({yer_tutucu})", ids)
        silinen = c.rowcount
        conn.commit()
        conn.close()
        return {"basarili": True, "silinen": silinen}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.delete("/sicaklik/not-sil/{not_id}")
async def sicaklik_not_sil(not_id: int, token_data = Depends(rol_kontrol("yetkili"))):
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("DELETE FROM sicaklik_notlar WHERE id=?", (not_id,))
        conn.commit()
        conn.close()
        return {"basarili": True}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.delete("/sicaklik/not-sil-saha/{site_id}")
async def sicaklik_not_sil_saha(site_id: str, token_data = Depends(rol_kontrol("yetkili"))):
    """Bir sahaya ait tüm sıcaklık aksiyon kayıtlarını topluca siler."""
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("DELETE FROM sicaklik_notlar WHERE site_id=?", (site_id,))
        silinen = c.rowcount
        conn.commit()
        conn.close()
        return {"basarili": True, "silinen": silinen}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.post("/sicaklik/not-sil-coklu")
async def sicaklik_not_sil_coklu(data: dict, token_data = Depends(rol_kontrol("yetkili"))):
    """Seçilen id listesindeki sıcaklık aksiyon kayıtlarını topluca siler."""
    try:
        ids = [int(i) for i in (data.get('ids') or [])]
        if not ids:
            return {"basarili": False, "hata": "id listesi boş"}
        conn = baglanti_olustur()
        c = conn.cursor()
        yer_tutucu = ",".join(["?"] * len(ids))
        c.execute(f"DELETE FROM sicaklik_notlar WHERE id IN ({yer_tutucu})", ids)
        silinen = c.rowcount
        conn.commit()
        conn.close()
        return {"basarili": True, "silinen": silinen}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.get("/dashboard/ay-detay")
def dashboard_ay_detay(ay: str, yil: int = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Belirli bir aya ait detay"""
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        df = df_oku(
            "SELECT * FROM kesintiler WHERE ay=? AND yil=?",
            conn, params=(ay, yil)
        )
        conn.close()

        df['kesinti_sure_saat'] = pd.to_numeric(df['kesinti_sure_saat'], errors='coerce')

        return {
            'ay': ay,
            'yil': yil,
            'toplam_kesinti': int(len(df)),
            'tekil_saha': int(df['site_id'].nunique()),
            'toplam_sure': round(float(df['kesinti_sure_saat'].sum()), 1),
            'reason_dagilimi': df['reason_yeni_format'].value_counts().to_dict(),
            'cluster_dagilimi': df['cluster'].value_counts().to_dict(),
        }
    except Exception as e:
        return {"hata": str(e)}

@app.post("/auth/giris")
async def giris(data: dict):
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("SELECT kullanici_adi, sifre_hash, ad_soyad, rol, aktif FROM kullanicilar WHERE kullanici_adi=?",
                  (data.get('kullanici_adi'),))
        kullanici = c.fetchone()
        conn.close()

        if not kullanici:
            raise HTTPException(status_code=401, detail="Kullanıcı bulunamadı")

        k_adi = kullanici['kullanici_adi']
        sifre_hash = kullanici['sifre_hash']
        ad_soyad = kullanici['ad_soyad']
        rol = kullanici['rol']
        aktif = kullanici['aktif']

        if not aktif:
            raise HTTPException(status_code=401, detail="Hesap devre dışı")

        if not bcrypt.checkpw(data.get('sifre', '').encode('utf-8'), sifre_hash.encode('utf-8')):
            raise HTTPException(status_code=401, detail="Hatalı şifre")

        token = token_olustur(k_adi, rol)
        return {
            "token": token,
            "kullanici_adi": k_adi,
            "ad_soyad": ad_soyad,
            "rol": rol
        }
    except HTTPException:
        raise
    except Exception as e:
        return {"hata": str(e)}

@app.get("/auth/ben")
async def ben(token_data = Depends(token_dogrula)):
    return token_data

@app.post("/auth/sifre-unuttum")
def sifre_unuttum(data: dict):
    """Giriş ekranı 'Şifremi Unuttum': mail sistemde kayıtlıysa şifre sıfırlanır ve
    kullanıcı adı + yeni rastgele şifre (5-12 karakter) o maile gönderilir."""
    mail = (data.get('mail') or '').strip()
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("SELECT kullanici_adi FROM kullanicilar WHERE LOWER(mail)=LOWER(?) AND aktif=1", (mail,))
        satirlar = c.fetchall()
        conn.close()
        for satir in satirlar:
            if not _sifre_yenile_ve_gonder(satir['kullanici_adi'], mail):
                return {"basarili": False, "hata": "Mail gönderilemedi, lütfen yöneticiye başvurun."}
    except Exception as e:
        print("sifre-unuttum hata:", e)
        return {"basarili": False, "hata": "İşlem yapılamadı, lütfen tekrar deneyin."}
    return {"basarili": True, "mesaj": "Eğer bu mail sistemde kayıtlıysa, kullanıcı adınız ve yeni şifreniz gönderildi."}

@app.post("/auth/sifre-sifirla-onayla")
async def sifre_sifirla_onayla(data: dict):
    """Mail ile gelen sıfırlama bağlantısındaki token ile yeni şifre belirlenir."""
    token = data.get('token')
    yeni_sifre = data.get('yeni_sifre', '')
    if not token or len(yeni_sifre) < 6:
        return {"basarili": False, "hata": "Geçersiz istek veya şifre en az 6 karakter olmalı"}
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("SELECT kullanici_adi, token_son_tarih FROM kullanicilar WHERE sifre_sifirlama_token=?", (token,))
        satir = c.fetchone()
        if not satir:
            conn.close()
            return {"basarili": False, "hata": "Geçersiz veya süresi dolmuş bağlantı"}
        kullanici_adi, son_tarih = satir['kullanici_adi'], satir['token_son_tarih']
        if not son_tarih or datetime.fromisoformat(son_tarih) < datetime.utcnow():
            conn.close()
            return {"basarili": False, "hata": "Bağlantının süresi dolmuş, yeniden talep edin"}
        yeni_hash = bcrypt.hashpw(yeni_sifre.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        c.execute("UPDATE kullanicilar SET sifre_hash=?, sifre_sifirlama_token=NULL, token_son_tarih=NULL WHERE kullanici_adi=?",
                  (yeni_hash, kullanici_adi))
        conn.commit()
        conn.close()
        return {"basarili": True}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.post("/auth/sifre-degistir")
async def sifre_degistir(data: dict, token_data = Depends(token_dogrula)):
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("SELECT sifre_hash FROM kullanicilar WHERE kullanici_adi=?",
                  (token_data['sub'],))
        kullanici = c.fetchone()

        if not bcrypt.checkpw(data.get('eski_sifre', '').encode('utf-8'), kullanici['sifre_hash'].encode('utf-8')):
            raise HTTPException(status_code=400, detail="Mevcut şifre hatalı")

        if len(data.get('yeni_sifre', '')) < 5:
            raise HTTPException(status_code=400, detail="Yeni şifre en az 5 karakter olmalı")
        yeni_hash = bcrypt.hashpw(data.get('yeni_sifre', '').encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        c.execute("UPDATE kullanicilar SET sifre_hash=? WHERE kullanici_adi=?",
                  (yeni_hash, token_data['sub']))
        conn.commit()
        conn.close()
        return {"basarili": True}
    except HTTPException:
        raise
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.get("/admin/kullanicilar", dependencies=[Depends(rol_kontrol("admin"))])
async def kullanicilari_listele():
    conn = baglanti_olustur()
    c = conn.cursor()
    c.execute("SELECT id, kullanici_adi, ad_soyad, mail, rol, aktif, olusturma_tarihi FROM kullanicilar")
    rows = c.fetchall()
    conn.close()
    return [{"id": r['id'], "kullanici_adi": r['kullanici_adi'], "ad_soyad": r['ad_soyad'], "mail": r['mail'], "rol": r['rol'], "aktif": r['aktif'], "tarih": r['olusturma_tarihi']} for r in rows]

@app.post("/admin/kullanici-ekle", dependencies=[Depends(rol_kontrol("admin"))])
def kullanici_ekle(data: dict):
    """Admin kullanıcı adı/ad soyad/mail/rol girer; şifreyi admin görmez - sistem
    5-12 karakter rastgele şifre üretip kullanıcı adıyla birlikte maile gönderir.
    Mail gönderilemezse kullanıcı oluşturulmaz (aksi halde kimse şifreyi bilemezdi)."""
    kullanici_adi = (data.get('kullanici_adi') or '').strip()
    mail = (data.get('mail') or '').strip()
    rol = data.get('rol') or 'goruntuleyen'
    if not kullanici_adi or not mail or '@' not in mail:
        return {"basarili": False, "hata": "Kullanıcı adı ve geçerli bir mail zorunlu"}
    if rol not in ("goruntuleyen", "yetkili", "admin"):
        return {"basarili": False, "hata": "Geçersiz rol"}
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("SELECT 1 FROM kullanicilar WHERE kullanici_adi=?", (kullanici_adi,))
        if c.fetchone():
            conn.close()
            return {"basarili": False, "hata": "Bu kullanıcı adı zaten var"}
        yeni_sifre = _rastgele_sifre()
        c.execute("""
            INSERT INTO kullanicilar (kullanici_adi, sifre_hash, ad_soyad, mail, rol)
            VALUES (?, ?, ?, ?, ?)
        """, (kullanici_adi, bcrypt.hashpw(yeni_sifre.encode('utf-8'), bcrypt.gensalt()).decode('utf-8'),
              (data.get('ad_soyad') or '').strip() or kullanici_adi, mail, rol))
        konu, govde = _sifre_maili(kullanici_adi, yeni_sifre, yeni_hesap=True)
        if not _mail_gonder(mail, konu, govde):
            conn.rollback()
            conn.close()
            return {"basarili": False, "hata": "Mail gönderilemedi, kullanıcı oluşturulmadı (SMTP ayarlarını kontrol edin)"}
        conn.commit()
        conn.close()
        return {"basarili": True, "mesaj": f"Kullanıcı oluşturuldu, giriş bilgileri {mail} adresine gönderildi"}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.post("/admin/sifre-sifirla", dependencies=[Depends(rol_kontrol("admin"))])
def sifre_sifirla(data: dict):
    """Admin şifreyi görmez: yeni rastgele şifre kullanıcının kayıtlı mailine gönderilir."""
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("SELECT mail FROM kullanicilar WHERE kullanici_adi=?", (data.get('kullanici_adi'),))
        satir = c.fetchone()
        conn.close()
        if not satir or not satir['mail']:
            return {"basarili": False, "hata": "Bu kullanıcının kayıtlı bir maili yok"}
        if not _sifre_yenile_ve_gonder(data.get('kullanici_adi'), satir['mail']):
            return {"basarili": False, "hata": "Mail gönderilemedi, şifre değiştirilmedi (SMTP ayarlarını kontrol edin)"}
        return {"basarili": True, "mesaj": f"Yeni şifre {satir['mail']} adresine gönderildi"}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.post("/admin/kullanici-durum", dependencies=[Depends(rol_kontrol("admin"))])
async def kullanici_durum(data: dict, token_data = Depends(token_dogrula)):
    if data.get('kullanici_adi') == token_data.get('sub'):
        return {"basarili": False, "hata": "Kendi hesabınızı pasif yapamazsınız"}
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("UPDATE kullanicilar SET aktif=? WHERE kullanici_adi=?",
                  (data.get('aktif', 1), data.get('kullanici_adi')))
        conn.commit()
        conn.close()
        return {"basarili": True}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.post("/admin/kullanici-rol-guncelle", dependencies=[Depends(rol_kontrol("admin"))])
async def kullanici_rol_guncelle(data: dict, token_data = Depends(token_dogrula)):
    """Bir kullanıcının rolünü değiştirir (görüntüleyen / yetkili / admin=yedek admin).
    Admin kendi rolünü değiştiremez; sistemde en az bir aktif admin kalır."""
    if data.get('rol') not in ("goruntuleyen", "yetkili", "admin"):
        return {"basarili": False, "hata": "Geçersiz rol"}
    if data.get('kullanici_adi') == token_data.get('sub'):
        return {"basarili": False, "hata": "Kendi rolünüzü değiştiremezsiniz"}
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        if data.get('rol') != 'admin':
            c.execute("SELECT COUNT(*) AS n FROM kullanicilar WHERE rol='admin' AND aktif=1 AND kullanici_adi<>?",
                      (data.get('kullanici_adi'),))
            if c.fetchone()['n'] < 1:
                conn.close()
                return {"basarili": False, "hata": "Sistemde en az bir aktif admin kalmalı"}
        c.execute("UPDATE kullanicilar SET rol=? WHERE kullanici_adi=?",
                  (data.get('rol'), data.get('kullanici_adi')))
        conn.commit()
        conn.close()
        return {"basarili": True}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.delete("/admin/kullanici-sil", dependencies=[Depends(rol_kontrol("admin"))])
async def kullanici_sil(kullanici_adi: str = Query(...)):
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("DELETE FROM kullanicilar WHERE kullanici_adi=?", (kullanici_adi,))
        conn.commit()
        conn.close()
        return {"basarili": True}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.post("/admin/il-cluster-yenile", dependencies=[Depends(rol_kontrol("admin"))])
async def admin_il_cluster_yenile():
    """DB'deki TÜM kayıtların il/ilçe/cluster/cluster_dagilimi alanlarını referans.xlsx
    baz alınarak yeniden hesaplar.
    PERFORMANS: Her yıl için tum_kesintiler_export_et/ozet_format_export_et/avb_export_et
    eskiden 'hazir' dosyasını AYRI AYRI 3 kere (kendi wb=None varsayılanıyla, kendi
    shutil.copy2+load_workbook+save+close ile) işliyordu. _revize_yukle_arka_plan'daki
    ile AYNI desen: dosya BİR KEZ kopyalanıp açılır, üç fonksiyona da aynı workbook
    (kaydet=False ile) paylaştırılır, en sonda TEK save/close yapılır - çıktı birebir
    aynı, sadece yıl başına disk I/O 3x açma/kaydetmeden 1x açma/kaydetmeye iner.
    """
    try:
        from ilce_guncelle import ilce_guncelle_referanstan
        guncellenen = ilce_guncelle_referanstan()
        for yil in (_db_yillari() or [_guncel_yil()]):
            _hazir_uret(yil)
        return {"basarili": True, "guncellenen": guncellenen}
    except Exception as e:
        import traceback
        return {"basarili": False, "hata": str(e), "detay": traceback.format_exc()}

@app.post("/admin/hazir-yenile", dependencies=[Depends(rol_kontrol("admin"))])
async def admin_hazir_yenile():
    """Filtresiz /revize-indir isteğinin verdiği 'hazır' Excel dosyalarını, veritabanında
    kayıtlı tüm yıllar için yeniden üretir.
    PERFORMANS: bkz. admin_il_cluster_yenile - aynı 3x->1x açma/kaydetme optimizasyonu
    (shutil.copy2 + tek openpyxl.load_workbook + kaydet=False + tek save/close) burada
    da uygulanır. Çıktı birebir aynı kalır.
    """
    try:
        for yil in (_db_yillari() or [_guncel_yil()]):
            sablon = _revize_sablon_bul(yil)
            hazir = _revize_hazir_yolu(yil)
            shutil.copy2(sablon, hazir)
            wb_hazir = openpyxl.load_workbook(hazir)
            tum_kesintiler_export_et(sablon, hazir, yil=yil, wb=wb_hazir, kaydet=False)
            ozet_format_export_et(hazir, yil=yil, wb=wb_hazir, kaydet=False)
            if yil >= AVB_CANLI_YIL:
                avb_export_et(hazir, wb=wb_hazir, kaydet=False)
            wb_hazir.save(hazir)
            wb_hazir.close()
        return {"basarili": True}
    except Exception as e:
        import traceback
        return {"basarili": False, "hata": str(e), "detay": traceback.format_exc()}

@app.post("/admin/avb-sablon-ileri-al", dependencies=[Depends(rol_kontrol("admin"))])
async def admin_avb_sablon_ileri_al(
    tarih: str = Query(..., description="YYYY-MM-DD, bu tarihe kadar (dahil) AVB verisi kalıcı olarak şablona yazılır"),
    yil: int = None
):
    """
    AVB sheetindeki 1 Ocak-14 Haziran / 15 Haziran-sonrası ayrımını verilen tarihe
    kadar İLERİ TAŞIR.
    """
    yil = yil if yil is not None else _guncel_yil()
    sablon = _revize_sablon_bul(yil)
    hazir = _revize_hazir_yolu(yil)
    try:
        tum_kesintiler_export_et(sablon, hazir, yil=yil)
        ozet_format_export_et(hazir, yil=yil)
        if yil >= AVB_CANLI_YIL:
            avb_export_et(hazir)

        sonuc = avb_sablon_ileri_al(hazir, sablon, tarih, yil=yil)
        if not sonuc.get('basarili'):
            return {"basarili": False, "hata": sonuc.get('hata')}

        tum_kesintiler_export_et(sablon, hazir, yil=yil)
        ozet_format_export_et(hazir, yil=yil)
        if yil >= AVB_CANLI_YIL:
            avb_export_et(hazir)

        return {"basarili": True, "kesim_tarihi": sonuc.get('kesim_tarihi'), "yil": yil}
    except Exception as e:
        import traceback
        return {"basarili": False, "hata": str(e), "detay": traceback.format_exc()}

@app.delete("/admin/cluster-kayip-tarih-sil", dependencies=[Depends(rol_kontrol("admin"))])
async def admin_cluster_kayip_tarih_sil(tarih: str = Query(..., description="YYYY-MM-DD"),
                                        bitis: str = Query(None, description="YYYY-MM-DD (aralık sonu, dahil)")):
    """Birikmiş Cluster Kayıp Analizi dosyasından (3G/4G) bu tarihi ya da tarih aralığını siler."""
    try:
        if bitis and bitis < tarih:
            tarih, bitis = bitis, tarih
        sonuc = cluster_kayip_tarih_sil(tarih, CLUSTER_KAYIP, bitis=bitis)
        cluster_kayip_kaydet_db(CLUSTER_KAYIP)
        return sonuc
    except Exception as e:
        import traceback
        return {"basarili": False, "hata": str(e), "detay": traceback.format_exc()}

@app.delete("/admin/cluster-kayip-komple-temizle", dependencies=[Depends(rol_kontrol("admin"))])
async def admin_cluster_kayip_komple_temizle():
    """Birikmiş Cluster Kayıp Analizi dosyasını (TÜM tarihler, 3G+4G) komple siler."""
    try:
        sonuc = cluster_kayip_komple_temizle(CLUSTER_KAYIP)
        cluster_kayip_db_temizle()
        return sonuc
    except Exception as e:
        import traceback
        return {"basarili": False, "hata": str(e), "detay": traceback.format_exc()}

@app.delete("/admin/tarih-sil", dependencies=[Depends(rol_kontrol("admin"))])
async def admin_tarih_sil(tarih: str = Query(..., description="YYYY-MM-DD"),
                         bitis: str = Query(None, description="YYYY-MM-DD (aralık sonu, dahil)")):
    """
    Belirtilen tarihe (ya da tarih..bitis aralığına, iki uç dahil) ait TÜM kesinti
    kayıtlarını siler. Düzeltilmiş data.xlsx tekrar yüklenmeden önce kullanılır.
    """
    try:
        bitis = bitis or tarih
        if bitis < tarih:
            tarih, bitis = bitis, tarih
        conn = baglanti_olustur()
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) AS adet FROM kesintiler WHERE tarih BETWEEN ? AND ?", (tarih, bitis))
        silinecek = cur.fetchone()['adet']
        cur.execute("DELETE FROM kesintiler WHERE tarih BETWEEN ? AND ?", (tarih, bitis))
        conn.commit()
        conn.close()
        yillik_hesaplamalari_guncelle()
        agirlik_2w_yuzde_guncelle()
        try:
            yillar = range(int(tarih[:4]), int(bitis[:4]) + 1)
        except (ValueError, TypeError):
            yillar = [_guncel_yil()]
        for yil in yillar:
            sablon = _revize_sablon_bul(yil)
            hazir = _revize_hazir_yolu(yil)
            tum_kesintiler_export_et(sablon, hazir, yil=yil)
            ozet_format_export_et(hazir, yil=yil)
            if yil >= AVB_CANLI_YIL:
                avb_export_et(hazir)
        return {"basarili": True, "silinen": silinecek}
    except Exception as e:
        import traceback
        return {"basarili": False, "hata": str(e), "detay": traceback.format_exc()}

@app.get("/sicaklik/excel-indir")
def sicaklik_excel_indir(yil: int = None, son12: bool = False, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Sıcaklık analiz sonuçlarını (sicaklik/analiz ile birebir aynı veri) Excel olarak indir"""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import PatternFill, Font, Alignment
        from openpyxl.worksheet.datavalidation import DataValidation
        import tempfile

        veriler = _sicaklik_analiz_hesapla(yil, son12)

        wb = Workbook()
        ws = wb.active
        ws.title = "Sıcaklık Analiz"

        basliklar = ["Site ID", "İlçe", "Cluster", "Manuel Eklendi", "Manuel Açıklama",
                     "Kesinti Sayısı", "Toplam Süre (sa)", "Ort. Süre (sa)", "Risk", "Aylık Dağılım",
                     "Son Not", "Aksiyon Türü", "Aksiyon Tarihi"]

        baslik_fill = PatternFill('solid', fgColor='FFE24B4A')
        baslik_font = Font(color='FFFFFFFF', bold=True)

        for col, baslik in enumerate(basliklar, 1):
            h = ws.cell(row=1, column=col, value=baslik)
            h.fill = baslik_fill
            h.font = baslik_font
            h.alignment = Alignment(horizontal='center')

        risk_renk = {
            "Kritik": "FFFFC7CE",
            "Tekrar Uyarı": "FFFFF2CC",
            "Riskli": "FFFFF2CC",
            "Uyarı": "FFDEEBF7",
            "Manuel": "FFFFF3CD",
            "Takip Ediliyor": "FFE2EFDA",
        }

        aksiyon_turu_col = basliklar.index("Aksiyon Türü") + 1

        satir = 2
        for s in veriler:
            manuel_mi = bool(s.get('manuel'))
            aylik_str = ' | '.join([f"{ay}:{adet}" for ay, adet in (s.get('aylik_dagilim') or {}).items()])
            row_data = [
                s['site_id'], s['ilce'], s['cluster'],
                "Evet" if manuel_mi else "Hayır",
                s.get('manuel_aciklama', '') if manuel_mi else '',
                s.get('kesinti_sayisi', ''),
                s.get('toplam_sure', ''),
                s.get('ort_sure', ''),
                s.get('risk', s.get('durum', '')),
                aylik_str,
                s['son_not']['not_metni'] if s['son_not'] else '',
                s['son_not']['aksiyon_turu'] if s['son_not'] and s['son_not'].get('aksiyon_turu') else '',
                s['son_not']['tarih'] if s['son_not'] else '',
            ]
            fill = PatternFill('solid', fgColor=risk_renk.get(s.get('risk', s.get('durum', '')), 'FFFFFFFF'))
            for col, deger in enumerate(row_data, 1):
                c = ws.cell(row=satir, column=col, value=deger)
                c.fill = fill
            satir += 1

        if satir > 2:
            dv = DataValidation(type="list", formula1=f'"{",".join(AKSIYON_TURLERI_SICAKLIK)}"', allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(f"{ws.cell(row=2, column=aksiyon_turu_col).coordinate}:{ws.cell(row=satir - 1, column=aksiyon_turu_col).coordinate}")

        for col in ws.columns:
            max_len = max((len(str(c.value)) for c in col if c.value), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 2, 40)

        with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
            wb.save(tmp.name)
            tmp_path = tmp.name

        return FileResponse(
            path=tmp_path,
            filename='sicaklik_analiz.xlsx',
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            headers={"Cache-Control": "no-cache"}
        )
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}

@app.get("/yansimayan-sahalar-indir")
def yansimayan_sahalar_indir(token_data = Depends(rol_kontrol("goruntuleyen"))):
    """AVB sheeti üretilirken tespit edilen, 'tüm kesintiler' tablosunda hiç kaydı/iş emri
    olmayan sahaların üst üste biriktirilen TÜM kayıtlarını Excel olarak indirir."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import PatternFill, Font, Alignment
        import tempfile

        df = yansimayan_sahalar_oku()

        wb = Workbook()
        ws = wb.active
        ws.title = "Yansımayan Sahalar"

        basliklar = ["Tarih", "Cluster", "Teknoloji", "Site ID", "Kayıp %", "Eklenme Tarihi"]
        baslik_fill = PatternFill('solid', fgColor='FFE24B4A')
        baslik_font = Font(color='FFFFFFFF', bold=True)
        for col, baslik in enumerate(basliklar, 1):
            h = ws.cell(row=1, column=col, value=baslik)
            h.fill = baslik_fill
            h.font = baslik_font
            h.alignment = Alignment(horizontal='center')

        for satir_no, (_, s) in enumerate(df.iterrows(), start=2):
            ws.cell(row=satir_no, column=1, value=s['tarih'])
            ws.cell(row=satir_no, column=2, value=s['cluster'])
            ws.cell(row=satir_no, column=3, value=s['network'])
            ws.cell(row=satir_no, column=4, value=s['site_id'])
            ws.cell(row=satir_no, column=5, value=s['etki_yuzde'])
            ws.cell(row=satir_no, column=6, value=s['eklenme_tarihi'])

        for col in ws.columns:
            max_len = max((len(str(c.value)) for c in col if c.value), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 2, 40)

        with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
            wb.save(tmp.name)
            tmp_path = tmp.name

        return FileResponse(
            path=tmp_path,
            filename='yansimayan_sahalar.xlsx',
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            headers={"Cache-Control": "no-cache"}
        )
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}

@app.get("/manuel/liste")
def manuel_liste(token_data = Depends(rol_kontrol("goruntuleyen"))):
    try:
        conn = baglanti_olustur()
        df = df_oku("SELECT * FROM manuel_sahalar ORDER BY olusturma_tarihi DESC", conn)
        conn.close()
        return df.to_dict('records')
    except Exception as e:
        return {"hata": str(e)}

class ManuelSahaModel(BaseModel):
    site_id: str
    tip: str
    aciklama: str = ""

@app.post("/manuel/ekle")
async def manuel_ekle(data: ManuelSahaModel, token_data = Depends(rol_kontrol("yetkili"))):
    try:
        from datetime import datetime
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("""
            INSERT INTO manuel_sahalar (site_id, tip, aciklama, ekleyen)
            VALUES (?, ?, ?, ?)
        """, (
            data.site_id.upper().strip(),
            data.tip,
            data.aciklama,
            token_data.get('sub', '')
        ))
        conn.commit()
        conn.close()
        return {"basarili": True}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

@app.delete("/manuel/sil/{manuel_id}")
async def manuel_sil(manuel_id: int, token_data = Depends(rol_kontrol("yetkili"))):
    try:
        conn = baglanti_olustur()
        c = conn.cursor()

        c.execute("SELECT site_id, tip FROM manuel_sahalar WHERE id=?", (manuel_id,))
        row = c.fetchone()

        if row:
            site_id, tip = row['site_id'], row['tip']
            if tip == 'aku':
                c.execute("DELETE FROM aku_notlar WHERE site_id=?", (site_id,))
            elif tip == 'sicaklik':
                c.execute("DELETE FROM sicaklik_notlar WHERE site_id=?", (site_id,))

        c.execute("DELETE FROM manuel_sahalar WHERE id=?", (manuel_id,))
        conn.commit()
        conn.close()
        return {"basarili": True}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}

KESINTI_KOLONLARI = [
    "week", "tarih", "cluster_dagilimi", "ilce",
    "toplam_mains_sure_saat", "toplam_mains_sayi",
    "site_id", "problem_turu", "kok_sebep", "reason_yeni_format", "mains_baslangic", "kesinti_baslangic",
    "kesinti_bitis", "kesinti_sure", "kesinti_sure_saat", "backup", "mudahale_suresi", "gelir",
    "agirlik", "agirlik_2w_yuzde", "spof", "aciklama", "aksiyon",
    "data3g", "data4g", "teknoloji", "aku_bilgisi", "saha_durumu",
    "mains_baslangic_2", "mains_bitis", "mains_ie_no", "kesinti_2g3g_saat"
]
@app.get("/kesinti/ara")
def kesinti_ara(site_id: str = None, tarih: str = None, week: str = None, yil: int = None,
                token_data = Depends(rol_kontrol("goruntuleyen"))):
    # yil verilmezse artık _guncel_yil()'e zorlanmıyor - önceki hali, yıl
    # seçilmediğinde sessizce sadece güncel yılı aradığı için aranan saha
    # başka bir yıldaysa hiç sonuç dönmüyordu. Şimdi yil verilmezse TÜM
    # yıllarda arama yapılır.
    # NOT: Bu fonksiyonun gövdesi artık try/except içinde - önceden hatalar
    # yakalanmıyordu ve Starlette'in jenerik "Internal Server Error" (boş, tanısız)
    # 500'üne düşüyordu. Artık diğer endpoint'lerdeki standart desenle aynı:
    # hata JSON içinde {"basarili": False, "hata": ..., "detay": ...} olarak döner.
    try:
        conn = baglanti_olustur()
        cur = conn.cursor()
        kosullar = []
        parametreler = []
        week_listesi = None
        if yil is not None:
            kosullar.append("yil = ?")
            parametreler.append(yil)
        if site_id:
            # site_id artık ';' veya ',' ile ayrılmış birden fazla saha kabul eder -
            # eskiden tek değerle exact match yapıldığı için örn. "PMG4V;X62KN" DB'de
            # hiçbir satıra eşleşmediğinden sessizce boş sonuç dönüyordu.
            site_id_listesi = [s.strip().upper() for s in site_id.replace(';', ',').split(',') if s.strip()]
            if len(site_id_listesi) > 1:
                yer_tutucu_site = ",".join(["?"] * len(site_id_listesi))
                kosullar.append(f"site_id IN ({yer_tutucu_site})")
                parametreler.extend(site_id_listesi)
            elif site_id_listesi:
                kosullar.append("site_id = ?")
                parametreler.append(site_id_listesi[0])
        if tarih:
            kosullar.append("tarih = ?")
            parametreler.append(tarih)
        if week:
            week_listesi = [w.strip().upper() for w in week.split(",") if w.strip()]
            yer_tutucu = ",".join(["?"] * len(week_listesi))
            kosullar.append(f"week IN ({yer_tutucu})")
            parametreler.extend(week_listesi)
        nerede = f"WHERE {' AND '.join(kosullar)}" if kosullar else ""
        # "yil" KESINTI_KOLONLARI'nda yok (o liste /kesinti/guncelle'de hangi
        # alanların UPDATE edilebileceğini de belirliyor - oraya eklemek istenmeyen
        # yan etkilere yol açabilir), bu yüzden burada ayrıca SELECT ediliyor;
        # yoksa satir["yil"] hep None kalır ve aşağıdaki haftalik_kesinti_sayisi
        # eşlemesi her satırda sessizce 0 dönerdi.
        sorgu = f"SELECT id, yil, {', '.join(KESINTI_KOLONLARI)} FROM kesintiler {nerede} ORDER BY tarih"
        cur.execute(sorgu, parametreler)
        satirlar = [dict(r) for r in cur.fetchall()]
        # DB'de bazı float kolonlarda (ör. 0/0 türetilmiş hesap, bozuk veri girişi)
        # NaN veya Infinity saklanmış olabilir - FastAPI/Starlette JSONResponse
        # allow_nan=False ile serileştirdiği için bu değerler "ValueError: Out of
        # range float values are not JSON compliant" hatasıyla, FONKSİYON BİTTİKTEN
        # SONRA (bu yüzden yukarıdaki try/except'e hiç düşmeden) 500 Internal Server
        # Error'a yol açıyordu. X62KN sahasının 2026 verisindeki asıl hata buydu.
        for satir in satirlar:
            for k, v in satir.items():
                if isinstance(v, float) and (pd.isna(v) or math.isinf(v)):
                    satir[k] = None
        # yil belirtilmemişse satırlar birden fazla yıla ait olabilir - haftalık
        # sayı her yıl için ayrı hesaplanıp satırın kendi yılıyla eşleştirilir,
        # yoksa farklı yıllardaki aynı site_id/week sayıları karışırdı.
        distinct_yillar = sorted({s["yil"] for s in satirlar if s.get("yil") is not None}) or [yil if yil is not None else _guncel_yil()]
        sayi_haritasi = {y: haftalik_kesinti_sayisi_hesapla(week_listesi, y) for y in distinct_yillar}
        for satir in satirlar:
            sozluk = sayi_haritasi.get(satir.get("yil"), {})
            if week_listesi:
                satir["haftalik_kesinti_sayisi"] = sozluk.get(satir["site_id"], 0)
            else:
                satir["haftalik_kesinti_sayisi"] = sozluk.get((satir["site_id"], satir["week"]), 0)
        conn.close()
        return satirlar
    except Exception as e:
        import traceback
        return {"basarili": False, "hata": str(e), "detay": traceback.format_exc()}

@app.post("/kesinti/guncelle")
async def kesinti_guncelle(data: dict, background_tasks: BackgroundTasks, token_data = Depends(rol_kontrol("admin"))):
    """Hata JSON içinde basarili:false + hata/detay olarak dönüyor.
    tum_kesintiler_export_et (tüm yıllık hazır excel'i yeniden üretir, tek satır
    güncellemesi için orantısız derecede ağır - revize yüklemede ölçülen süre
    ~280sn) artık arka planda çalışıyor: response hemen döner, Cloud Run/Firebase
    request timeout'una takılıp "Internal Server Error" verme riski ortadan kalkar.
    Hesaplama sonucu (basarili/hata) değişmiyor, sadece hazır excel'in diske
    yazılması birkaç saniye/dakika gecikmeli oluyor - ekrandaki veri DB'den
    okunduğu için bundan etkilenmiyor. Export'un GERÇEKTEN bitip bitmediğini
    (indirilen dosyanın güncel olup olmadığını) takip edebilmek için bir
    export_is_id döner - frontend bunu /kesinti/guncelle-durum/{is_id} ile
    pollayıp dosyanın hazır olduğunu kullanıcıya bildirir."""
    try:
        kayit_id = data.pop("id")
        conn = baglanti_olustur()
        cur = conn.cursor()
        kolonlar = [k for k in data.keys() if k in KESINTI_KOLONLARI]
        set_ifadesi = ", ".join(f"{k}=?" for k in kolonlar)
        degerler = [data[k] for k in kolonlar]
        cur.execute(f"UPDATE kesintiler SET {set_ifadesi} WHERE id=?", degerler + [kayit_id])

        cur.execute("SELECT * FROM kesintiler WHERE id=?", (kayit_id,))
        satir = cur.fetchone()
        if not satir:
            conn.close()
            return {"basarili": False, "hata": f"id={kayit_id} bulunamadı"}
        guncel_satir = dict(satir)
        yil = guncel_satir.get('yil') or _guncel_yil()
        etki_df = etki_analiz_oku(_revize_sablon_bul(yil))
        turetilmis = kesinti_turetilmis_hesapla(guncel_satir, etki_df)
        # agirlik / toplam_data_lost_kayip gibi sayısal (real) alanlar, kaynak veri
        # (ör. Gelir) boşsa kesinti_turetilmis_hesapla'dan '' (boş string) olarak
        # dönebiliyor. '' doğrudan UPDATE'e yazılınca Postgres "real" kolonu için
        # "invalid input syntax for type real: \"\"" hatası veriyordu. '' -> NULL.
        turetilmis = {k: (None if v == '' else v) for k, v in turetilmis.items()}
        turetilmis_set = ", ".join(f"{k}=?" for k in turetilmis)
        cur.execute(f"UPDATE kesintiler SET {turetilmis_set} WHERE id=?",
                    list(turetilmis.values()) + [kayit_id])

        conn.commit()
        conn.close()
        yillik_hesaplamalari_guncelle()
        agirlik_2w_yuzde_guncelle()
        is_id = str(uuid.uuid4())
        _revize_yukle_durum_yaz(is_id, "devam_ediyor")
        background_tasks.add_task(_kesinti_export_arka_plan, is_id, _revize_sablon_bul(yil), _revize_hazir_yolu(yil), yil)
        return {"basarili": True, "export_is_id": is_id}
    except Exception as e:
        import traceback
        return {"basarili": False, "hata": str(e), "detay": traceback.format_exc()}

@app.get("/kesinti/guncelle-durum/{is_id}")
def kesinti_guncelle_durum(is_id: str, token_data = Depends(rol_kontrol("yetkili"))):
    """kesinti/guncelle'nin arka planda tetiklediği hazır excel export'unun durumunu
    döner - frontend 'Dosya hazırlanıyor' göstergesini bu endpoint'le kapatır."""
    conn = baglanti_olustur()
    try:
        c = conn.cursor()
        c.execute("SELECT durum, hata FROM revize_yukle_is WHERE is_id=?", (is_id,))
        kayit = c.fetchone()
    finally:
        conn.close()
    if not kayit:
        return {"basarili": False, "hata": "Bilinmeyen is_id"}
    if kayit["durum"] == "hata":
        return {"durum": "hata", "hata": kayit["hata"]}
    return {"durum": kayit["durum"]}

@app.delete("/kesinti/sil/{kayit_id}")
async def kesinti_sil(kayit_id: int, token_data = Depends(rol_kontrol("admin"))):
    """Kesinti Kaydı Düzenleme ekranındaki tek bir satırı siler."""
    try:
        conn = baglanti_olustur()
        cur = conn.cursor()
        cur.execute("SELECT yil FROM kesintiler WHERE id=?", (kayit_id,))
        satir = cur.fetchone()
        if not satir:
            conn.close()
            return {"basarili": False, "hata": f"id={kayit_id} bulunamadı"}
        yil = satir['yil'] or _guncel_yil()
        cur.execute("DELETE FROM kesintiler WHERE id=?", (kayit_id,))
        conn.commit()
        conn.close()
        yillik_hesaplamalari_guncelle()
        agirlik_2w_yuzde_guncelle()
        tum_kesintiler_export_et(_revize_sablon_bul(yil), _revize_hazir_yolu(yil), yil=yil)
        return {"basarili": True}
    except Exception as e:
        import traceback
        return {"basarili": False, "hata": str(e), "detay": traceback.format_exc()}

@app.post("/aku/excel-yukle")
async def aku_excel_yukle(aku_dosya: UploadFile = File(...), token_data = Depends(rol_kontrol("yetkili"))):
    gecici_yol = f"data/_gelen_aku_{aku_dosya.filename}"
    with open(gecici_yol, "wb") as f:
        shutil.copyfileobj(aku_dosya.file, f)
    try:
        df = pd.read_excel(gecici_yol)
        conn = baglanti_olustur()
        c = conn.cursor()
        simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        guncellenen = 0
        manuel_eklenen = 0
        for _, row in df.iterrows():
            site_id = str(row.get('Site ID', '') or '').strip().upper()
            if not site_id:
                continue

            aksiyon_turu_raw = row.get('Aksiyon Türü', '')
            not_metni_raw = row.get('Son Not', '')
            aksiyon_turu = '' if pd.isna(aksiyon_turu_raw) else str(aksiyon_turu_raw).strip()
            not_metni = '' if pd.isna(not_metni_raw) else str(not_metni_raw).strip()
            aksiyon_tarihi = row.get('Aksiyon Tarihi', '')
            aksiyon_tarihi = str(aksiyon_tarihi)[:10] if (aksiyon_tarihi and not pd.isna(aksiyon_tarihi) and str(aksiyon_tarihi) not in ('nan', 'NaT')) else ''

            if aksiyon_turu or not_metni:
                c.execute("SELECT not_metni, aksiyon_turu, tarih FROM aku_notlar WHERE site_id=? ORDER BY olusturma_tarihi DESC LIMIT 1", (site_id,))
                mevcut = c.fetchone()
                degisti = (not mevcut) or mevcut['not_metni'] != not_metni or mevcut['aksiyon_turu'] != aksiyon_turu or (aksiyon_tarihi and mevcut['tarih'] != aksiyon_tarihi)
                if degisti:
                    tarih_kayit = aksiyon_tarihi or simdi[:10]
                    c.execute("""
                        INSERT INTO aku_notlar (site_id, not_metni, aksiyon_turu, aksiyon_alindi, tarih, olusturma_tarihi)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (site_id, not_metni, aksiyon_turu, 1 if aksiyon_turu else 0, tarih_kayit, simdi))
                    guncellenen += 1
                    if aksiyon_turu:
                        _revize_aksiyon_yaz(site_id, f"{aksiyon_turu} - {not_metni} ({tarih_kayit})")

            manuel_mi = str(row.get('Manuel Eklendi', '') or '').strip().lower() in ('evet', 'true', '1')
            if not manuel_mi:
                c.execute("""
                    SELECT COUNT(*) AS adet FROM kesintiler
                    WHERE site_id=? AND problem_turu LIKE '%ELEKTRIK%' AND problem_turu NOT LIKE '%GEÇİŞ%' AND problem_turu NOT LIKE '%GECIS%' AND COALESCE(kok_sebep,'') NOT ILIKE '%SMALLCELL%' AND COALESCE(alt_kirilim,'') NOT ILIKE '%SMALLCELL%'
                    AND aku_bilgisi != '' AND aku_bilgisi IS NOT NULL
                """, (site_id,))
                if c.fetchone()['adet'] == 0:
                    manuel_mi = True
            if manuel_mi:
                c.execute("SELECT id FROM manuel_sahalar WHERE site_id=? AND tip='aku'", (site_id,))
                if not c.fetchone():
                    c.execute("""
                        INSERT INTO manuel_sahalar (site_id, tip, aciklama, ekleyen)
                        VALUES (?, 'aku', ?, ?)
                    """, (site_id, str(row.get('Manuel Açıklama', '') or ''), token_data.get('sub', '')))
                    manuel_eklenen += 1

        conn.commit()
        conn.close()
        return {"basarili": True, "guncellenen": guncellenen, "manuel_eklenen": manuel_eklenen}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}
    finally:
        os.remove(gecici_yol)

@app.post("/sicaklik/excel-yukle")
async def sicaklik_excel_yukle(sicaklik_dosya: UploadFile = File(...), token_data = Depends(rol_kontrol("yetkili"))):
    gecici_yol = f"data/_gelen_sicaklik_{sicaklik_dosya.filename}"
    with open(gecici_yol, "wb") as f:
        shutil.copyfileobj(sicaklik_dosya.file, f)
    try:
        df = pd.read_excel(gecici_yol)
        conn = baglanti_olustur()
        c = conn.cursor()
        simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        guncellenen = 0
        manuel_eklenen = 0
        for _, row in df.iterrows():
            site_id = str(row.get('Site ID', '') or '').strip().upper()
            if not site_id:
                continue

            aksiyon_turu_raw = row.get('Aksiyon Türü', '')
            not_metni_raw = row.get('Son Not', '')
            aksiyon_turu = '' if pd.isna(aksiyon_turu_raw) else str(aksiyon_turu_raw).strip()
            not_metni = '' if pd.isna(not_metni_raw) else str(not_metni_raw).strip()
            aksiyon_tarihi = row.get('Aksiyon Tarihi', '')
            aksiyon_tarihi = str(aksiyon_tarihi)[:10] if (aksiyon_tarihi and not pd.isna(aksiyon_tarihi) and str(aksiyon_tarihi) not in ('nan', 'NaT')) else ''

            if aksiyon_turu or not_metni:
                c.execute("SELECT not_metni, aksiyon_turu, tarih FROM sicaklik_notlar WHERE site_id=? ORDER BY olusturma_tarihi DESC LIMIT 1", (site_id,))
                mevcut = c.fetchone()
                degisti = (not mevcut) or mevcut['not_metni'] != not_metni or mevcut['aksiyon_turu'] != aksiyon_turu or (aksiyon_tarihi and mevcut['tarih'] != aksiyon_tarihi)
                if degisti:
                    c.execute("""
                        INSERT INTO sicaklik_notlar (site_id, not_metni, aksiyon_turu, aksiyon_alindi, tarih, olusturma_tarihi)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (site_id, not_metni, aksiyon_turu, 1 if aksiyon_turu else 0, aksiyon_tarihi or simdi[:10], simdi))
                    guncellenen += 1

            manuel_mi = str(row.get('Manuel Eklendi', '') or '').strip().lower() in ('evet', 'true', '1')
            if not manuel_mi:
                c.execute("""
                    SELECT COUNT(*) AS adet FROM kesintiler
                    WHERE site_id=? AND reason_yeni_format = 'SICAKLIK'
                """, (site_id,))
                if c.fetchone()['adet'] == 0:
                    manuel_mi = True
            if manuel_mi:
                c.execute("SELECT id FROM manuel_sahalar WHERE site_id=? AND tip='sicaklik'", (site_id,))
                if not c.fetchone():
                    c.execute("""
                        INSERT INTO manuel_sahalar (site_id, tip, aciklama, ekleyen)
                        VALUES (?, 'sicaklik', ?, ?)
                    """, (site_id, str(row.get('Manuel Açıklama', '') or ''), token_data.get('sub', '')))
                    manuel_eklenen += 1

        conn.commit()
        conn.close()
        return {"basarili": True, "guncellenen": guncellenen, "manuel_eklenen": manuel_eklenen}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}
    finally:
        os.remove(gecici_yol)

@app.post("/kpi/excel-yukle")
async def kpi_excel_yukle(kpi_dosya: UploadFile = File(...), bolge: str = Form(BOLGE),
                           token_data = Depends(rol_kontrol("yetkili"))):
    """Ham bölge tipi KPI excelini okuyup kpi_trafik/kpi_referans tablolarına yazar."""
    bolge = (bolge or BOLGE).strip().upper()
    gecici_yol = f"data/_gelen_kpi_{kpi_dosya.filename}"
    with open(gecici_yol, "wb") as f:
        shutil.copyfileobj(kpi_dosya.file, f)
    try:
        gunluk_kayitlar, referanslar = _bolge_kpi_excel_oku(gecici_yol)
        conn = baglanti_olustur()
        c = conn.cursor()
        simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        for tarih_str, kayit in gunluk_kayitlar.items():
            yil = int(tarih_str[:4])
            ay = AY_ISIM_TERS.get(int(tarih_str[5:7]), '')
            c.execute("""
                INSERT INTO kpi_trafik (tarih, bolge, yil, ay, kpi_2g3g, kpi_lte,
                    data_volume_2g, data_volume_3g, data_volume_lte,
                    ses_trafik_2g, ses_trafik_3g, ses_trafik_45g,
                    drop_2g3g, drop_erab, yukleme_tarihi)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(tarih, bolge) DO UPDATE SET
                    yil=excluded.yil, ay=excluded.ay,
                    kpi_2g3g=COALESCE(excluded.kpi_2g3g, kpi_trafik.kpi_2g3g),
                    kpi_lte=COALESCE(excluded.kpi_lte, kpi_trafik.kpi_lte),
                    data_volume_2g=COALESCE(excluded.data_volume_2g, kpi_trafik.data_volume_2g),
                    data_volume_3g=COALESCE(excluded.data_volume_3g, kpi_trafik.data_volume_3g),
                    data_volume_lte=COALESCE(excluded.data_volume_lte, kpi_trafik.data_volume_lte),
                    ses_trafik_2g=COALESCE(excluded.ses_trafik_2g, kpi_trafik.ses_trafik_2g),
                    ses_trafik_3g=COALESCE(excluded.ses_trafik_3g, kpi_trafik.ses_trafik_3g),
                    ses_trafik_45g=COALESCE(excluded.ses_trafik_45g, kpi_trafik.ses_trafik_45g),
                    drop_2g3g=COALESCE(excluded.drop_2g3g, kpi_trafik.drop_2g3g),
                    drop_erab=COALESCE(excluded.drop_erab, kpi_trafik.drop_erab),
                    yukleme_tarihi=excluded.yukleme_tarihi
            """, (
                tarih_str, bolge, yil, ay,
                kayit.get('kpi_2g3g'), kayit.get('kpi_lte'),
                kayit.get('data_volume_2g'), kayit.get('data_volume_3g'), kayit.get('data_volume_lte'),
                kayit.get('ses_trafik_2g'), kayit.get('ses_trafik_3g'), kayit.get('ses_trafik_45g'),
                kayit.get('drop_2g3g'), kayit.get('drop_erab'),
                simdi
            ))
        yillar_bu_yukleme = sorted({int(t[:4]) for t in gunluk_kayitlar.keys()})
        # Yıllık referans: Y yılının referansı = (Y-1) yılı gerçekleşmelerinin medyanı
        # (2024 -> 2025 referansı, 2025 -> 2026 referansı). Önceki yıl verisi yoksa
        # (ilk yıl) excel'deki 'Referans' kolonu kullanılır.
        REF_KOLON = {'2g3g': 'kpi_2g3g', 'lte': 'kpi_lte', 'drop_2g3g': 'drop_2g3g', 'drop_erab': 'drop_erab'}

        def _onceki_yil_medyan(metrik_key, yil_bu):
            kolon = REF_KOLON.get(metrik_key)
            if not kolon:
                return None
            c.execute(f"SELECT {kolon} AS v FROM kpi_trafik WHERE bolge=? AND yil=? AND {kolon} IS NOT NULL",
                      (bolge, yil_bu - 1))
            degerler = sorted(float(r['v']) for r in c.fetchall() if r['v'] is not None)
            if not degerler:
                return None
            n = len(degerler)
            return round((degerler[n // 2] if n % 2 else (degerler[n // 2 - 1] + degerler[n // 2]) / 2), 3)

        for yil_bu in yillar_bu_yukleme:
            for metrik_key, deger in referanslar.items():
                onceki = _onceki_yil_medyan(metrik_key, yil_bu)
                deger = dict(deger, referans=onceki if onceki is not None else deger.get('referans'))
                c.execute("""
                    INSERT INTO kpi_referans (bolge, metrik, yil, referans_deger, ytd_deger, guncelleme_tarihi)
                    VALUES (?,?,?,?,?,?)
                    ON CONFLICT(bolge, metrik, yil) DO UPDATE SET
                        referans_deger=excluded.referans_deger, ytd_deger=excluded.ytd_deger,
                        guncelleme_tarihi=excluded.guncelleme_tarihi
                """, (bolge, metrik_key, yil_bu, deger.get('referans'), deger.get('ytd'), simdi))
        conn.commit()
        conn.close()
        return {"basarili": True, "islenen_gun": len(gunluk_kayitlar), "referans": referanslar}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}
    finally:
        if os.path.exists(gecici_yol):
            os.remove(gecici_yol)


@app.post("/kpi/referans-ayarla")
async def kpi_referans_ayarla(bolge: str = Form(BOLGE), metrik: str = Form(...),
                               yil_baslangic: int = Form(...), yil_bitis: int = Form(...),
                               referans_deger: float = Form(...),
                               token_data = Depends(rol_kontrol("yetkili"))):
    """Referans/Hedef'i excel'den BAĞIMSIZ, manuel olarak bir yıl aralığı için ayarlar."""
    bolge = (bolge or BOLGE).strip().upper()
    metrik = (metrik or "").strip()
    if metrik not in ("2g3g", "lte", "drop_2g3g", "drop_erab"):
        return {"basarili": False, "hata": "Geçersiz metrik"}
    if yil_bitis < yil_baslangic:
        yil_baslangic, yil_bitis = yil_bitis, yil_baslangic
    simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    conn = baglanti_olustur()
    c = conn.cursor()
    for yil in range(yil_baslangic, yil_bitis + 1):
        c.execute("""
            INSERT INTO kpi_referans (bolge, metrik, yil, referans_deger, ytd_deger, guncelleme_tarihi)
            VALUES (?, ?, ?, ?, (SELECT ytd_deger FROM kpi_referans WHERE bolge=? AND metrik=? AND yil=?), ?)
            ON CONFLICT(bolge, metrik, yil) DO UPDATE SET
                referans_deger=excluded.referans_deger, guncelleme_tarihi=excluded.guncelleme_tarihi
        """, (bolge, metrik, yil, referans_deger, bolge, metrik, yil, simdi))
    conn.commit()
    conn.close()
    return {"basarili": True, "bolge": bolge, "metrik": metrik,
            "yil_araligi": [yil_baslangic, yil_bitis], "referans_deger": referans_deger}


@app.get("/kpi/referans")
def kpi_referans_getir(bolge: str = BOLGE, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Yıl bazında referans/hedef döner."""
    bolge = bolge.strip().upper()
    conn = baglanti_olustur()
    df = df_oku("SELECT metrik, yil, referans_deger, ytd_deger, guncelleme_tarihi FROM kpi_referans WHERE bolge=?", conn, params=[bolge])
    conn.close()
    sonuc = {}
    for _, row in df.iterrows():
        sonuc.setdefault(row['metrik'], {})[str(int(row['yil']))] = {
            "referans": row['referans_deger'], "ytd": row['ytd_deger'],
            "guncelleme_tarihi": row['guncelleme_tarihi']
        }
    son_yil = int(df['yil'].max()) if not df.empty else None
    return {"metrikler": sonuc, "son_yil": son_yil}


@app.get("/kpi/aylik-median")
def kpi_aylik_median(bolge: str = BOLGE, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Her yıl x ay için 2G3G/LTE medyan değerleri + tüm yılların birleşik medyanı."""
    bolge = bolge.strip().upper()
    conn = baglanti_olustur()
    df = df_oku(
        "SELECT yil, ay, kpi_2g3g, kpi_lte, data_volume_2g, data_volume_3g, data_volume_lte, "
        "ses_trafik_2g, ses_trafik_3g, ses_trafik_45g, drop_2g3g, drop_erab "
        "FROM kpi_trafik WHERE bolge=?", conn, params=[bolge]
    )
    conn.close()
    if df.empty:
        return {"yillar": [], "veri": []}

    agg_kurallari = dict(
        kpi_2g3g_median=('kpi_2g3g', 'median'), kpi_lte_median=('kpi_lte', 'median'),
        data_volume_2g_toplam=('data_volume_2g', 'sum'), data_volume_3g_toplam=('data_volume_3g', 'sum'),
        data_volume_lte_toplam=('data_volume_lte', 'sum'),
        ses_trafik_2g_toplam=('ses_trafik_2g', 'sum'), ses_trafik_3g_toplam=('ses_trafik_3g', 'sum'),
        ses_trafik_45g_toplam=('ses_trafik_45g', 'sum'),
        drop_2g3g_median=('drop_2g3g', 'median'), drop_erab_median=('drop_erab', 'median'),
    )
    yillik = df.groupby(['yil', 'ay']).agg(**agg_kurallari).reset_index()
    coklu_yil = df.groupby('ay').agg(**agg_kurallari).reset_index()
    coklu_yil['yil'] = 'Tüm Yıllar Median'

    birlesik = pd.concat([yillik, coklu_yil], ignore_index=True)
    birlesik['ay_sira'] = birlesik['ay'].map(AY_SIRA)
    birlesik = birlesik.sort_values(['ay_sira', 'yil']).drop(columns='ay_sira')

    veri = _nan_temizle(birlesik.round(4).to_dict('records'))
    return {"yillar": sorted(df['yil'].unique().tolist()), "veri": veri}


@app.get("/kpi/yil-ici-kumulatif")
def kpi_yil_ici_kumulatif(bolge: str = BOLGE, yil: int = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Seçili yıl için günlük kümülatif (o güne kadarki) medyan serisi - 2G3G ve LTE."""
    bolge = bolge.strip().upper()
    yil = yil if yil is not None else _guncel_yil()
    conn = baglanti_olustur()
    df = df_oku("SELECT tarih, kpi_2g3g, kpi_lte FROM kpi_trafik WHERE bolge=? AND yil=? ORDER BY tarih", conn, params=[bolge, yil])
    conn.close()
    if df.empty:
        return []
    df['kpi_2g3g_kumulatif_median'] = df['kpi_2g3g'].expanding().median().round(4)
    df['kpi_lte_kumulatif_median'] = df['kpi_lte'].expanding().median().round(4)
    return df[['tarih', 'kpi_2g3g_kumulatif_median', 'kpi_lte_kumulatif_median']].to_dict('records')


@app.get("/kpi/gunluk-tum-yillar")
def kpi_gunluk_tum_yillar(bolge: str = BOLGE, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """TÜM yılları aynı anda göstermek ve 'Veri Median' tablosu için günlük seriler."""
    bolge = bolge.strip().upper()
    conn = baglanti_olustur()
    df = df_oku(
        "SELECT tarih, yil, kpi_2g3g, kpi_lte FROM kpi_trafik WHERE bolge=? ORDER BY tarih",
        conn, params=[bolge]
    )
    conn.close()
    if df.empty:
        return {"yillar": [], "veri": []}

    df['tarih_dt'] = pd.to_datetime(df['tarih'], errors='coerce')
    df['gun'] = df['tarih_dt'].dt.day
    df['ay_sira'] = df['tarih_dt'].dt.month
    yillar = sorted(df['yil'].unique().tolist())

    sonuc = {}
    for yil_v, grp in df.sort_values('tarih').groupby('yil'):
        grp = grp.reset_index(drop=True)
        km2 = grp['kpi_2g3g'].expanding().median().round(4)
        kml = grp['kpi_lte'].expanding().median().round(4)
        for i in range(len(grp)):
            ay_sira, gun = int(grp.loc[i, 'ay_sira']), int(grp.loc[i, 'gun'])
            key = (ay_sira, gun)
            satir = sonuc.setdefault(key, {'ay_sira': ay_sira, 'gun': gun})
            v2, vl = grp.loc[i, 'kpi_2g3g'], grp.loc[i, 'kpi_lte']
            satir[f'kpi_2g3g_{yil_v}'] = None if pd.isna(v2) else round(float(v2), 4)
            satir[f'kpi_lte_{yil_v}'] = None if pd.isna(vl) else round(float(vl), 4)
            k2, kl = km2.iloc[i], kml.iloc[i]
            satir[f'kpi_2g3g_kumulatif_{yil_v}'] = None if pd.isna(k2) else round(float(k2), 4)
            satir[f'kpi_lte_kumulatif_{yil_v}'] = None if pd.isna(kl) else round(float(kl), 4)

    satirlar = sorted(sonuc.values(), key=lambda s: (s['ay_sira'], s['gun']))
    for s in satirlar:
        g2 = [s[f'kpi_2g3g_{y}'] for y in yillar if s.get(f'kpi_2g3g_{y}') is not None]
        gl = [s[f'kpi_lte_{y}'] for y in yillar if s.get(f'kpi_lte_{y}') is not None]
        s['kpi_2g3g_gunluk_median'] = round(float(pd.Series(g2).median()), 4) if g2 else None
        s['kpi_lte_gunluk_median'] = round(float(pd.Series(gl).median()), 4) if gl else None

    return {"yillar": yillar, "veri": satirlar}


@app.get("/kpi/yoy-tablo")
def kpi_yoy_tablo(bolge: str = BOLGE, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Yıl x Ay medyan tablosu + önceki yıla göre fark (delta)."""
    bolge = bolge.strip().upper()
    conn = baglanti_olustur()
    df = df_oku("SELECT yil, ay, kpi_2g3g, kpi_lte, drop_2g3g, drop_erab FROM kpi_trafik WHERE bolge=?", conn, params=[bolge])
    conn.close()
    if df.empty:
        return []
    tablo = df.groupby(['yil', 'ay']).agg(
        kpi_2g3g_median=('kpi_2g3g', 'median'), kpi_lte_median=('kpi_lte', 'median'),
        drop_2g3g_median=('drop_2g3g', 'median'), drop_erab_median=('drop_erab', 'median'),
    ).reset_index()
    tablo['ay_sira'] = tablo['ay'].map(AY_SIRA)
    tablo = tablo.sort_values(['ay_sira', 'yil'])
    tablo['kpi_2g3g_delta'] = tablo.groupby('ay_sira')['kpi_2g3g_median'].diff().round(4)
    tablo['kpi_lte_delta'] = tablo.groupby('ay_sira')['kpi_lte_median'].diff().round(4)
    tablo['drop_2g3g_delta'] = tablo.groupby('ay_sira')['drop_2g3g_median'].diff().round(4)
    tablo['drop_erab_delta'] = tablo.groupby('ay_sira')['drop_erab_median'].diff().round(4)
    return _nan_temizle(tablo.drop(columns='ay_sira').round(4).to_dict('records'))


@app.get("/kpi/kesinti-capraz")
def kpi_kesinti_capraz(bolge: str = BOLGE, yil: int = None, ay: str = None,
                        token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Seçili yıl+ay için düşük KPI'yı açıklayabilecek kesinti kırılımı."""
    bolge = bolge.strip().upper()
    clusterlar = BOLGE_CLUSTER_ESLESME.get(bolge, [])
    if not clusterlar or not yil or not ay:
        return []
    conn = baglanti_olustur()
    placeholders = ','.join('?' * len(clusterlar))
    df = df_oku(f"""
        SELECT il, ilce, cluster, reason_yeni_format, alt_kirilim, kesinti_sure_saat, site_id, data3g, data4g
        FROM kesintiler WHERE yil=? AND ay=? AND cluster IN ({placeholders})
    """, conn, params=[yil, ay] + clusterlar)
    conn.close()
    if df.empty:
        return []
    df['data3g'] = pd.to_numeric(df['data3g'], errors='coerce').fillna(0)
    df['data4g'] = pd.to_numeric(df['data4g'], errors='coerce').fillna(0)
    ozet = df.groupby('reason_yeni_format').agg(
        kesinti_sayisi=('site_id', 'count'), toplam_sure=('kesinti_sure_saat', 'sum'),
        data3g=('data3g', 'sum'), data4g=('data4g', 'sum'),
    ).reset_index()
    toplam3g = ozet['data3g'].sum()
    toplam4g = ozet['data4g'].sum()
    ozet['yuzde_3g'] = (ozet['data3g'] / toplam3g * 100) if toplam3g else 0.0
    ozet['yuzde_4g'] = (ozet['data4g'] / toplam4g * 100) if toplam4g else 0.0
    ozet = ozet.sort_values('kesinti_sayisi', ascending=False)
    return ozet.round(2).to_dict('records')

AY_KISA_EXCEL = {1:'Oca',2:'Şub',3:'Mar',4:'Nis',5:'May',6:'Haz',7:'Tem',8:'Ağu',9:'Eyl',10:'Eki',11:'Kas',12:'Ara'}

YIL_RENK_PALETI_EXCEL = ['#9BBB59', '#F79646', '#4BACC6', '#8064A2', '#C0504D', '#4F81BD']
YIL_ISARET_PALETI_EXCEL = ['D', 's', '^', '*', 'o', 'P']


def _ay_medyan_listesi(yil_sozluk):
    """yil_sozluk: {yıl: [12 değer veya None]} -> aylık medyan listesi (12 değer)."""
    sonuc = []
    for idx in range(12):
        degerler = [v[idx] for v in yil_sozluk.values() if v[idx] is not None and not pd.isna(v[idx])]
        sonuc.append(round(float(pd.Series(degerler).median()), 4) if degerler else None)
    return sonuc


def _ay_median_grafik_resim(baslik, ay_etiket_listesi, yil_seri, medyan_seri, tablo_notu=None):
    """Aylık Median grafiği: yıl başına farklı işaret + siyah kesikli medyan çizgisi +
    altında renkli veri tablosu. yil_seri: {yıl: [12 değer veya None]}."""
    import io
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    x = np.arange(len(ay_etiket_listesi))
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.3, 5.4), dpi=150,
                                    gridspec_kw={'height_ratios': [2.2, 1]})
    for i, (y, degerler) in enumerate(yil_seri.items()):
        ax1.plot(x, [np.nan if v is None else v for v in degerler],
                  color=YIL_RENK_PALETI_EXCEL[i % len(YIL_RENK_PALETI_EXCEL)],
                  marker=YIL_ISARET_PALETI_EXCEL[i % len(YIL_ISARET_PALETI_EXCEL)],
                  markersize=7, linewidth=1.6, label=str(y))
    if medyan_seri is not None:
        ax1.plot(x, [np.nan if v is None else v for v in medyan_seri], color='black', marker='x',
                  markersize=7, linewidth=1.4, linestyle='--', label=f"{len(yil_seri)} Yıl Median")
    ax1.set_title(baslik, fontsize=12, fontweight='bold', pad=28)
    _tum_degerler = [v for degerler in yil_seri.values() for v in degerler if v is not None and not (isinstance(v, float) and np.isnan(v))]
    if medyan_seri is not None:
        _tum_degerler += [v for v in medyan_seri if v is not None and not (isinstance(v, float) and np.isnan(v))]
    if _tum_degerler:
        _min_v, _max_v = min(_tum_degerler), max(_tum_degerler)
        _pad = (_max_v - _min_v) * 0.3 or (abs(_max_v) * 0.001 or 0.01)
        ax1.set_ylim(_min_v - _pad, _max_v + _pad)
    ax1.set_xticks(x)
    ax1.set_xticklabels([])
    ax1.legend(loc='lower center', bbox_to_anchor=(0.5, 1.0), fontsize=8, ncol=len(yil_seri) + (1 if medyan_seri is not None else 0) or 1, frameon=False)
    ax1.grid(True, color='#D9D9D9', linewidth=0.6, linestyle='-', alpha=0.8)
    ax1.set_axisbelow(True)
    ax1.spines['top'].set_visible(False)
    ax1.spines['right'].set_visible(False)

    ax2.axis('off')
    _medyan_var = medyan_seri is not None
    satir_etiketleri = [str(y) for y in yil_seri.keys()] + ([f"{len(yil_seri)} Yıl Median"] if _medyan_var else [])
    hucreler = [[('' if v is None else f"{v:.3f}".replace('.', ',')) for v in degerler]
                for degerler in list(yil_seri.values()) + ([medyan_seri] if _medyan_var else [])]
    tablo = ax2.table(cellText=hucreler, rowLabels=satir_etiketleri, colLabels=ay_etiket_listesi,
                        loc='center', cellLoc='center')
    tablo.auto_set_font_size(False)
    tablo.set_fontsize(7)
    for i in range(len(yil_seri) + (1 if _medyan_var else 0)):
        hucre = tablo[(i + 1, -1)]
        renk = YIL_RENK_PALETI_EXCEL[i % len(YIL_RENK_PALETI_EXCEL)] if i < len(yil_seri) else '#000000'
        hucre.set_text_props(color=renk, fontweight='bold')
    if tablo_notu:
        ax2.text(0, -0.1, tablo_notu, fontsize=7, style='italic', transform=ax2.transAxes)

    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format='png', bbox_inches='tight')
    plt.close(fig)
    buf.seek(0)
    return buf


AY_BASLANGIC_GUN = [1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335]


def _gunluk_kumulatif_grafik_resim(baslik, gunluk_seri, tablo_ay_sonu, tablo_ay_etiket):
    """'Yıl İçi Median (Günlük Kümüle)' grafiği: her yılın GÜNLÜK kümülatif medyan
    serisi işaretsiz, sürekli bir çizgi olarak çizilir. gunluk_seri: {yıl: [(gün,değer), ...]}."""
    import io
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.3, 5.4), dpi=150,
                                    gridspec_kw={'height_ratios': [2.2, 1]})
    _tum_degerler = []
    for i, (y, noktalar) in enumerate(gunluk_seri.items()):
        xs = [p[0] for p in noktalar]
        ys = [np.nan if (p[1] is None or (isinstance(p[1], float) and np.isnan(p[1]))) else p[1] for p in noktalar]
        ax1.plot(xs, ys, color=YIL_RENK_PALETI_EXCEL[i % len(YIL_RENK_PALETI_EXCEL)],
                  linewidth=1.5, label=f"{y} Yıl İçi Median")
        _tum_degerler += [v for v in ys if v is not None and not (isinstance(v, float) and np.isnan(v))]
    ax1.set_title(baslik, fontsize=12, fontweight='bold', pad=28)
    if _tum_degerler:
        _min_v, _max_v = min(_tum_degerler), max(_tum_degerler)
        _pad = (_max_v - _min_v) * 0.1 or (abs(_max_v) * 0.001 or 0.01)
        ax1.set_ylim(_min_v - _pad, _max_v + _pad)
    ax1.set_xlim(1, 366)
    ax1.set_xticks(AY_BASLANGIC_GUN)
    ax1.set_xticklabels([])
    ax1.legend(loc='lower center', bbox_to_anchor=(0.5, 1.0), fontsize=8, ncol=len(gunluk_seri) or 1, frameon=False)
    ax1.grid(True, color='#D9D9D9', linewidth=0.6, linestyle='-', alpha=0.8)
    ax1.set_axisbelow(True)
    ax1.spines['top'].set_visible(False)
    ax1.spines['right'].set_visible(False)

    ax2.axis('off')
    satir_etiketleri = [str(y) for y in tablo_ay_sonu.keys()]
    hucreler = [[('' if v is None else f"{v:.3f}".replace('.', ',')) for v in degerler]
                for degerler in tablo_ay_sonu.values()]
    tablo = ax2.table(cellText=hucreler, rowLabels=satir_etiketleri, colLabels=tablo_ay_etiket,
                        loc='center', cellLoc='center')
    tablo.auto_set_font_size(False)
    tablo.set_fontsize(7)
    for i in range(len(tablo_ay_sonu)):
        hucre = tablo[(i + 1, -1)]
        hucre.set_text_props(color=YIL_RENK_PALETI_EXCEL[i % len(YIL_RENK_PALETI_EXCEL)], fontweight='bold')

    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format='png', bbox_inches='tight')
    plt.close(fig)
    buf.seek(0)
    return buf

@app.get("/kpi/excel-indir")
def kpi_excel_indir(bolge: str = BOLGE, gizli_yillar: str = "", aylik_medyan_gizli: int = 0,
                     gunluk_medyan_gizli: int = 0, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """KPI Trafik Availability verisini 'KPI_Median_Analiz_<BOLGE>_...' şablonuyla aynı
    yapıda (Grafikler + Veri_Median + Aylik_Median sheetleri, gömülü Excel grafikleri
    dahil) indirir."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import PatternFill, Font, Alignment
        from openpyxl.utils import get_column_letter
        from openpyxl.drawing.image import Image as XLImage
        import tempfile

        bolge = bolge.strip().upper()
        conn = baglanti_olustur()
        df = df_oku(
            "SELECT tarih, yil, ay, kpi_2g3g, kpi_lte FROM kpi_trafik WHERE bolge=? ORDER BY tarih",
            conn, params=[bolge]
        )
        conn.close()
        if df.empty:
            return {"hata": "Bu bölge için KPI verisi bulunamadı"}

        df['tarih_dt'] = pd.to_datetime(df['tarih'], errors='coerce')
        df['gun'] = df['tarih_dt'].dt.day
        df['ay_sira'] = df['tarih_dt'].dt.month
        yillar = sorted(df['yil'].unique().tolist())
        n = len(yillar)

        _gizli_yillar_set = {int(p) for p in gizli_yillar.split(',') if p.strip().isdigit()}
        yillar_gorunur = [y for y in yillar if y not in _gizli_yillar_set] or yillar

        baslik_fill = PatternFill('solid', fgColor='FF185FA5')
        baslik_font = Font(color='FFFFFFFF', bold=True)
        baslik_hizala = Alignment(horizontal='center', wrap_text=True)

        wb = Workbook()

        ws_v = wb.active
        ws_v.title = "Veri_Median"
        c2g_v = 2
        c2g_km = c2g_v + n
        c2g_gun = c2g_km + n
        c2g_trend = c2g_gun + 1
        clt_v = c2g_trend + 1
        clt_km = clt_v + n
        clt_gun = clt_km + n
        clt_trend = clt_gun + 1

        ws_v.cell(row=1, column=1, value=bolge)
        ws_v.merge_cells(start_row=1, start_column=c2g_v, end_row=1, end_column=c2g_trend)
        h1 = ws_v.cell(row=1, column=c2g_v, value='2G3G TRAFFIC AVAILABILITY (%)')
        h1.fill, h1.font, h1.alignment = baslik_fill, baslik_font, baslik_hizala
        ws_v.merge_cells(start_row=1, start_column=clt_v, end_row=1, end_column=clt_trend)
        h2 = ws_v.cell(row=1, column=clt_v, value='LTE TRAFFIC AVAILABILITY (%)')
        h2.fill, h2.font, h2.alignment = baslik_fill, baslik_font, baslik_hizala

        basliklar = (
            ['Tarih (Gün/Ay)'] + [str(y) for y in yillar]
            + [f'2G3G YIL İÇİ MEDIAN {y}' for y in yillar] + ['Günlük Median', 'Median Trend (7G Ort.)']
            + [str(y) for y in yillar]
            + [f'LTE YIL İÇİ MEDIAN {y}' for y in yillar] + ['Günlük Median', 'Median Trend (7G Ort.)']
        )
        for col, b in enumerate(basliklar, 1):
            h = ws_v.cell(row=2, column=col, value=b)
            h.font = Font(bold=True)
            h.alignment = baslik_hizala

        deger_sozluk = {(int(r['ay_sira']), int(r['gun']), r['yil']): r for _, r in df.iterrows()}
        gun_sirasi = sorted(set(zip(df['ay_sira'].astype(int), df['gun'].astype(int))))

        c2g_v_h, c2g_gun_h, clt_v_h, clt_gun_h = (
            get_column_letter(c2g_v), get_column_letter(c2g_gun),
            get_column_letter(clt_v), get_column_letter(clt_gun)
        )

        satir_no = 3
        satir_no_listesi = []
        for ay_sira, gun in gun_sirasi:
            r = satir_no
            ws_v.cell(row=r, column=1, value=f"{gun:02d} {AY_KISA_EXCEL[ay_sira]}")
            for i, y in enumerate(yillar):
                kayit = deger_sozluk.get((ay_sira, gun, y))
                v2g3g = None if kayit is None or pd.isna(kayit['kpi_2g3g']) else round(float(kayit['kpi_2g3g']), 4)
                vlte = None if kayit is None or pd.isna(kayit['kpi_lte']) else round(float(kayit['kpi_lte']), 4)
                ws_v.cell(row=r, column=c2g_v + i, value=v2g3g)
                ws_v.cell(row=r, column=clt_v + i, value=vlte)
                kol2 = get_column_letter(c2g_v + i)
                kolL = get_column_letter(clt_v + i)
                ws_v.cell(row=r, column=c2g_km + i,
                          value=f'=IF(ISNUMBER({kol2}{r}),MEDIAN(${kol2}$3:{kol2}{r}),"")')
                ws_v.cell(row=r, column=clt_km + i,
                          value=f'=IF(ISNUMBER({kolL}{r}),MEDIAN(${kolL}$3:{kolL}{r}),"")')
            ws_v.cell(row=r, column=c2g_gun,
                      value=f'=IF(COUNT({c2g_v_h}{r}:{get_column_letter(c2g_v + n - 1)}{r})=0,"",'
                            f'MEDIAN({c2g_v_h}{r}:{get_column_letter(c2g_v + n - 1)}{r}))')
            ws_v.cell(row=r, column=clt_gun,
                      value=f'=IF(COUNT({clt_v_h}{r}:{get_column_letter(clt_v + n - 1)}{r})=0,"",'
                            f'MEDIAN({clt_v_h}{r}:{get_column_letter(clt_v + n - 1)}{r}))')
            satir_no_listesi.append(r)
            satir_no += 1
        son_satir = satir_no - 1

        for idx, r in enumerate(satir_no_listesi):
            if idx < 7:
                t2 = f'=IF({c2g_gun_h}{r}="","",AVERAGE({c2g_gun_h}$3:{c2g_gun_h}{r}))'
                tl = f'=IF({clt_gun_h}{r}="","",AVERAGE({clt_gun_h}$3:{clt_gun_h}{r}))'
            else:
                r0 = satir_no_listesi[idx - 6]
                t2 = f'=IF({c2g_gun_h}{r}="","",AVERAGE({c2g_gun_h}{r0}:{c2g_gun_h}{r}))'
                tl = f'=IF({clt_gun_h}{r}="","",AVERAGE({clt_gun_h}{r0}:{clt_gun_h}{r}))'
            ws_v.cell(row=r, column=c2g_trend, value=t2)
            ws_v.cell(row=r, column=clt_trend, value=tl)

        for col in range(1, clt_trend + 1):
            ws_v.column_dimensions[ws_v.cell(row=2, column=col).column_letter].width = 14

        ws_a = wb.create_sheet("Aylik_Median")
        yillik_ay = df.groupby(['ay_sira', 'yil']).agg(
            kpi_2g3g_median=('kpi_2g3g', 'median'), kpi_lte_median=('kpi_lte', 'median')
        ).reset_index()
        tum_yil_ay = df.groupby('ay_sira').agg(
            kpi_2g3g_median=('kpi_2g3g', 'median'), kpi_lte_median=('kpi_lte', 'median')
        ).reset_index()

        c2g_ay = 2
        c2g_ay_med = c2g_ay + n
        clt_ay = c2g_ay_med + 1
        clt_ay_med = clt_ay + n

        ws_a.merge_cells(start_row=1, start_column=c2g_ay, end_row=1, end_column=c2g_ay_med)
        h1 = ws_a.cell(row=1, column=c2g_ay, value='2G3G – Aylık Median (%)')
        h1.fill, h1.font, h1.alignment = baslik_fill, baslik_font, baslik_hizala
        ws_a.merge_cells(start_row=1, start_column=clt_ay, end_row=1, end_column=clt_ay_med)
        h2 = ws_a.cell(row=1, column=clt_ay, value='LTE – Aylık Median (%)')
        h2.fill, h2.font, h2.alignment = baslik_fill, baslik_font, baslik_hizala

        ay_basliklari = (
            ['Ay'] + [str(y) for y in yillar] + [f'{n} Yıl Median']
            + [str(y) for y in yillar] + [f'{n} Yıl Median']
        )
        for col, b in enumerate(ay_basliklari, 1):
            h = ws_a.cell(row=2, column=col, value=b)
            h.font = Font(bold=True)
            h.alignment = baslik_hizala
            ws_a.column_dimensions[h.column_letter].width = 13

        for ay_sira in range(1, 13):
            satir = 2 + ay_sira
            ws_a.cell(row=satir, column=1, value=AY_ISIM_TERS[ay_sira])
            for i, y in enumerate(yillar):
                sat = yillik_ay[(yillik_ay['ay_sira'] == ay_sira) & (yillik_ay['yil'] == y)]
                v2 = None if sat.empty or pd.isna(sat.iloc[0]['kpi_2g3g_median']) else round(float(sat.iloc[0]['kpi_2g3g_median']), 4)
                vl = None if sat.empty or pd.isna(sat.iloc[0]['kpi_lte_median']) else round(float(sat.iloc[0]['kpi_lte_median']), 4)
                ws_a.cell(row=satir, column=c2g_ay + i, value=v2)
                ws_a.cell(row=satir, column=clt_ay + i, value=vl)
            tum = tum_yil_ay[tum_yil_ay['ay_sira'] == ay_sira]
            if not tum.empty:
                t2 = None if pd.isna(tum.iloc[0]['kpi_2g3g_median']) else round(float(tum.iloc[0]['kpi_2g3g_median']), 4)
                tl = None if pd.isna(tum.iloc[0]['kpi_lte_median']) else round(float(tum.iloc[0]['kpi_lte_median']), 4)
                ws_a.cell(row=satir, column=c2g_ay_med, value=t2)
                ws_a.cell(row=satir, column=clt_ay_med, value=tl)

        ws_g = wb.create_sheet("Grafikler", 0)
        ws_g['A1'] = f"{bolge} KPI – {'/'.join(str(y) for y in yillar)} Traffic Availability (%) – Aylık Median ve Yıl İçi Median"

        ay_kisa_list = [AY_ISIM_TERS[i] for i in range(1, 13)]

        yil_ay_2g3g, yil_ay_lte = {}, {}
        for y in yillar:
            v2, vl = [], []
            for ay_sira in range(1, 13):
                sat = yillik_ay[(yillik_ay['ay_sira'] == ay_sira) & (yillik_ay['yil'] == y)]
                v2.append(None if sat.empty or pd.isna(sat.iloc[0]['kpi_2g3g_median']) else round(float(sat.iloc[0]['kpi_2g3g_median']), 4))
                vl.append(None if sat.empty or pd.isna(sat.iloc[0]['kpi_lte_median']) else round(float(sat.iloc[0]['kpi_lte_median']), 4))
            yil_ay_2g3g[y], yil_ay_lte[y] = v2, vl
        medyan_ay_2g3g, medyan_ay_lte = [], []
        for ay_sira in range(1, 13):
            tum = tum_yil_ay[tum_yil_ay['ay_sira'] == ay_sira]
            medyan_ay_2g3g.append(None if tum.empty or pd.isna(tum.iloc[0]['kpi_2g3g_median']) else round(float(tum.iloc[0]['kpi_2g3g_median']), 4))
            medyan_ay_lte.append(None if tum.empty or pd.isna(tum.iloc[0]['kpi_lte_median']) else round(float(tum.iloc[0]['kpi_lte_median']), 4))

        ay_sonu_km_2g3g, ay_sonu_km_lte = {}, {}
        gunluk_km_2g3g, gunluk_km_lte = {}, {}
        for y in yillar:
            alt = df[df['yil'] == y].sort_values('tarih').reset_index(drop=True)
            alt['_km2'] = alt['kpi_2g3g'].expanding().median()
            alt['_kml'] = alt['kpi_lte'].expanding().median()
            alt['_gun_sira'] = alt['tarih_dt'].dt.dayofyear
            gunluk_km_2g3g[y] = list(zip(alt['_gun_sira'].tolist(),
                                          [None if pd.isna(v) else round(float(v), 4) for v in alt['_km2']]))
            gunluk_km_lte[y] = list(zip(alt['_gun_sira'].tolist(),
                                         [None if pd.isna(v) else round(float(v), 4) for v in alt['_kml']]))
            son = alt.groupby('ay_sira').last()
            v2, vl = [], []
            for ay_sira in range(1, 13):
                if ay_sira in son.index:
                    v2.append(round(float(son.loc[ay_sira, '_km2']), 4))
                    vl.append(round(float(son.loc[ay_sira, '_kml']), 4))
                else:
                    v2.append(None); vl.append(None)
            ay_sonu_km_2g3g[y], ay_sonu_km_lte[y] = v2, vl
        medyan_km_2g3g = _ay_medyan_listesi(ay_sonu_km_2g3g)
        medyan_km_lte = _ay_medyan_listesi(ay_sonu_km_lte)

        yil_ay_2g3g_g = {y: yil_ay_2g3g[y] for y in yillar_gorunur}
        yil_ay_lte_g = {y: yil_ay_lte[y] for y in yillar_gorunur}
        ay_sonu_km_2g3g_g = {y: ay_sonu_km_2g3g[y] for y in yillar_gorunur}
        ay_sonu_km_lte_g = {y: ay_sonu_km_lte[y] for y in yillar_gorunur}
        gunluk_km_2g3g_g = {y: gunluk_km_2g3g[y] for y in yillar_gorunur}
        gunluk_km_lte_g = {y: gunluk_km_lte[y] for y in yillar_gorunur}

        resimler = [
            (_ay_median_grafik_resim('2G3G – Aylık Median', ay_kisa_list, yil_ay_2g3g_g,
                                      None if aylik_medyan_gizli else medyan_ay_2g3g), 'A3'),
            (_ay_median_grafik_resim('LTE – Aylık Median', ay_kisa_list, yil_ay_lte_g,
                                      None if aylik_medyan_gizli else medyan_ay_lte), 'N3'),
            (_gunluk_kumulatif_grafik_resim('2G3G – YIL İÇİ MEDIAN (Günlük Kümüle) · tablo: ay sonu',
                                             gunluk_km_2g3g_g, ay_sonu_km_2g3g_g, ay_kisa_list), 'A30'),
            (_gunluk_kumulatif_grafik_resim('LTE – YIL İÇİ MEDIAN (Günlük Kümüle) · tablo: ay sonu',
                                             gunluk_km_lte_g, ay_sonu_km_lte_g, ay_kisa_list), 'N30'),
        ]
        for buf, anchor in resimler:
            resim = XLImage(buf)
            resim.width, resim.height = 560, 365
            ws_g.add_image(resim, anchor)

        dosya_adi = f"KPI_Median_Analiz_{bolge}_{min(yillar)}-{max(yillar)}.xlsx"
        with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
            wb.save(tmp.name)
            tmp_path = tmp.name

        return FileResponse(
            path=tmp_path, filename=dosya_adi,
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            headers={"Cache-Control": "no-cache"}
        )
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}

@app.get("/aku/genel-backup-durumlari")
def aku_genel_backup_durumlari(response: Response, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """referans.xlsx SAHA DURUMU sayfasındaki tüm sahalar + DB override + revizeden hesaplanan ort. backup süresi."""
    response.headers["Cache-Control"] = "no-store"
    try:
        referans_df = saha_durumu_tam_oku(REFERANS_DOSYA)

        conn = baglanti_olustur()
        try:
            override_df = df_oku("SELECT * FROM saha_durumu_override", conn)
        except Exception:
            override_df = pd.DataFrame()
        backup_df = df_oku("""
            SELECT site_id, backup, tarih, kesinti_baslangic, kesinti_bitis FROM kesintiler
            WHERE problem_turu LIKE '%ELEKTRIK%' AND problem_turu NOT LIKE '%GEÇİŞ%' AND problem_turu NOT LIKE '%GECIS%' AND COALESCE(kok_sebep,'') NOT ILIKE '%SMALLCELL%' AND COALESCE(alt_kirilim,'') NOT ILIKE '%SMALLCELL%' AND aku_bilgisi != '' AND aku_bilgisi IS NOT NULL
            ORDER BY site_id, tarih DESC
        """, conn)
        en_son_df = df_oku("SELECT MAX(tarih) AS en_son FROM kesintiler", conn)
        conn.close()
        backup_df = _gun_devri_satirlarini_at(backup_df).sort_values(['site_id', 'tarih'], ascending=[True, False])

        # Akü Takip ile aynı dönem: son 6 ay (veri olan son günün ayı dahil 6 takvim ayı), yıl şartı yok.
        # Bu dönemdeki en son 3 enerji kesintisinin backup ortalaması; 3'ten az ise olanların ortalaması (adet de döner).
        from analitik.aku_ml import alti_ay_siniri
        backup_df['_t'] = pd.to_datetime(backup_df['tarih'], errors='coerce')
        ort_backup, ort_adet = {}, {}
        en_son = pd.to_datetime(en_son_df.iloc[0]['en_son'], errors='coerce') if not en_son_df.empty else pd.NaT
        if pd.notna(en_son):
            sinir = alti_ay_siniri(en_son)   # Akü Takip ile aynı referans: veri olan son gün
            for site_id, grup in backup_df[backup_df['_t'] >= sinir].groupby('site_id'):
                son3 = grup.head(3)
                dakikalar = [(_backup_dakika(b) or 0) for b in son3['backup']]
                if dakikalar:
                    ort_backup[site_id] = round(sum(dakikalar) / len(dakikalar) / 60, 2)
                    ort_adet[site_id] = len(dakikalar)

        override_sozluk = {}
        for _, r in override_df.iterrows():
            override_sozluk[str(r['site_id']).strip().upper()] = r

        sonuc = []
        for _, r in referans_df.iterrows():
            site_id = str(r.get('Site ID', '') or '').strip().upper()
            if not site_id:
                continue
            ov = override_sozluk.get(site_id)
            def _bos(v):
                return '' if pd.isna(v) else v
            def alan(ov_alan, ref_baslik):
                ov_deger = _bos(ov.get(ov_alan)) if ov is not None else ''
                return ov_deger if ov_deger else _bos(r.get(ref_baslik, ''))
            sonuc.append({
                'site_id': site_id,
                'il': alan('il', 'İL'),
                'ilce': _bos(r.get('İLÇE', '')),
                'saha_tipi': _bos(r.get('SAHA TİPİ', '')),
                'jen_baglama_durumu': alan('jen_baglama_durumu', 'JEN BAĞLAMA DURUMU'),
                'jen_baglanirmi': alan('jen_baglanirmi', 'JEN BAĞLANIRMI?'),
                'backup': alan('backup', 'BACKUP'),
                'backup_suresi_saat': ort_backup.get(site_id),
                'backup_olay_sayisi': ort_adet.get(site_id, 0),
            })
        return sonuc
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}


@app.post("/aku/genel-backup-durumu-guncelle")
async def aku_genel_backup_durumu_guncelle(data: dict, token_data = Depends(rol_kontrol("yetkili"))):
    """Genel Saha Backup Durumları ekranından tekil saha düzenlemesi — önce DB'de tutulur,
    referans.xlsx'e Excel indir/yükle akışında yansır."""
    try:
        site_id = str(data.get('site_id', '')).strip().upper()
        if not site_id:
            return {"basarili": False, "hata": "Site ID zorunlu"}
        conn = baglanti_olustur()
        c = conn.cursor()
        simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        c.execute("""
            INSERT INTO saha_durumu_override (site_id, il, jen_baglama_durumu, jen_baglanirmi, backup, guncelleyen, guncelleme_tarihi)
            VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(site_id) DO UPDATE SET
                il=excluded.il, jen_baglama_durumu=excluded.jen_baglama_durumu,
                jen_baglanirmi=excluded.jen_baglanirmi, backup=excluded.backup,
                guncelleyen=excluded.guncelleyen, guncelleme_tarihi=excluded.guncelleme_tarihi
        """, (
            site_id, data.get('il', ''), data.get('jen_baglama_durumu', ''),
            data.get('jen_baglanirmi', ''), data.get('backup', ''), token_data.get('sub', ''), simdi
        ))
        conn.commit()
        conn.close()
        try:
            saha_durumu_referansa_yaz(REFERANS_DOSYA, [{
                'site_id': site_id, 'il': data.get('il', ''),
                'jen_baglama_durumu': data.get('jen_baglama_durumu', ''),
                'jen_baglanirmi': data.get('jen_baglanirmi', ''),
                'backup': data.get('backup', ''),
            }])
        except Exception as e:
            print(f"saha_durumu_referansa_yaz hatasi: {e}")
        return {"basarili": True}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}


@app.post("/aku/genel-backup-durumu-toplu-guncelle")
async def aku_genel_backup_durumu_toplu_guncelle(data: dict, token_data = Depends(rol_kontrol("yetkili"))):
    """"Toplu Düzenle" ile birden çok sahadaki değişikliği tek istekte kaydeder."""
    try:
        guncellemeler = data.get('guncellemeler') or []
        if not isinstance(guncellemeler, list) or not guncellemeler:
            return {"basarili": False, "hata": "Güncellenecek saha listesi boş"}

        conn = baglanti_olustur()
        c = conn.cursor()
        simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        kullanici = token_data.get('sub', '')
        referans_guncellemeleri = []
        guncellenen = 0

        for g in guncellemeler:
            site_id = str(g.get('site_id', '')).strip().upper()
            if not site_id:
                continue
            kayit = {
                'site_id': site_id,
                'il': g.get('il', ''),
                'jen_baglama_durumu': g.get('jen_baglama_durumu', ''),
                'jen_baglanirmi': g.get('jen_baglanirmi', ''),
                'backup': g.get('backup', ''),
            }
            c.execute("""
                INSERT INTO saha_durumu_override (site_id, il, jen_baglama_durumu, jen_baglanirmi, backup, guncelleyen, guncelleme_tarihi)
                VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(site_id) DO UPDATE SET
                    il=excluded.il, jen_baglama_durumu=excluded.jen_baglama_durumu,
                    jen_baglanirmi=excluded.jen_baglanirmi, backup=excluded.backup,
                    guncelleyen=excluded.guncelleyen, guncelleme_tarihi=excluded.guncelleme_tarihi
            """, (
                kayit['site_id'], kayit['il'], kayit['jen_baglama_durumu'],
                kayit['jen_baglanirmi'], kayit['backup'], kullanici, simdi
            ))
            guncellenen += 1
            referans_guncellemeleri.append(kayit)

        conn.commit()
        conn.close()

        if referans_guncellemeleri:
            try:
                saha_durumu_referansa_yaz(REFERANS_DOSYA, referans_guncellemeleri)
            except Exception as e:
                print(f"saha_durumu_referansa_yaz (toplu) hatasi: {e}")

        return {"basarili": True, "guncellenen": guncellenen}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}


@app.get("/referans-indir")
def referans_indir(token_data = Depends(rol_kontrol("admin"))):
    """Güncel data/referans/referans.xlsx dosyasını indirir."""
    if not os.path.exists(REFERANS_DOSYA):
        return {"basarili": False, "hata": "Referans dosyası bulunamadı"}
    return FileResponse(
        path=REFERANS_DOSYA, filename='referans.xlsx',
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={"Cache-Control": "no-cache"}
    )


@app.get("/aku/genel-backup-excel-indir")
def aku_genel_backup_excel_indir(token_data = Depends(rol_kontrol("goruntuleyen"))):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import PatternFill, Font, Alignment
        import tempfile

        veriler = aku_genel_backup_durumlari(Response(), token_data)
        if isinstance(veriler, dict) and veriler.get('hata'):
            return veriler

        wb = Workbook()
        ws = wb.active
        ws.title = "Genel Saha Backup Durumları"
        basliklar = ["Site ID", "İl", "İlçe", "Saha Tipi", "Jen Bağlama Durumu", "Jen Bağlanır mı?", "Backup", "Ort. Backup (sa) (Revize)"]
        baslik_fill = PatternFill('solid', fgColor='FF185FA5')
        baslik_font = Font(color='FFFFFFFF', bold=True)
        for col, b in enumerate(basliklar, 1):
            h = ws.cell(row=1, column=col, value=b)
            h.fill = baslik_fill
            h.font = baslik_font
            h.alignment = Alignment(horizontal='center')

        for i, s in enumerate(veriler, 2):
            ws.cell(row=i, column=1, value=s['site_id'])
            ws.cell(row=i, column=2, value=s['il'])
            ws.cell(row=i, column=3, value=s['ilce'])
            ws.cell(row=i, column=4, value=s['saha_tipi'])
            ws.cell(row=i, column=5, value=s['jen_baglama_durumu'])
            ws.cell(row=i, column=6, value=s['jen_baglanirmi'])
            ws.cell(row=i, column=7, value=s['backup'])
            ws.cell(row=i, column=8, value=s['backup_suresi_saat'])

        for col in ws.columns:
            max_len = max((len(str(c.value)) for c in col if c.value), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 2, 40)

        with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
            wb.save(tmp.name)
            tmp_path = tmp.name

        return FileResponse(
            path=tmp_path, filename='genel_saha_backup_durumlari.xlsx',
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            headers={"Cache-Control": "no-cache"}
        )
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}


@app.post("/aku/genel-backup-excel-yukle")
async def aku_genel_backup_excel_yukle(dosya: UploadFile = File(...), token_data = Depends(rol_kontrol("yetkili"))):
    """Genel Saha Backup Durumları excelini yükler: DB override + referans.xlsx SAHA DURUMU sayfasını günceller."""
    gecici_yol = f"data/_gelen_genelbackup_{dosya.filename}"
    with open(gecici_yol, "wb") as f:
        shutil.copyfileobj(dosya.file, f)
    try:
        df = pd.read_excel(gecici_yol)

        mevcut_site_idler = set()
        try:
            mevcut_df = saha_durumu_tam_oku(REFERANS_DOSYA)
            mevcut_site_idler = {
                str(s).strip().upper() for s in mevcut_df.get('Site ID', [])
                if str(s).strip()
            }
        except Exception as e:
            print(f"Genel backup yukle - mevcut liste okunamadi: {e}")

        conn = baglanti_olustur()
        c = conn.cursor()
        simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        guncellenen = 0
        referans_guncellemeleri = []
        yuklenen_site_idler = set()

        def temiz(val):
            return '' if pd.isna(val) else str(val).strip()

        for _, row in df.iterrows():
            site_id = str(row.get('Site ID', '') or '').strip().upper()
            if not site_id:
                continue
            yuklenen_site_idler.add(site_id)
            kayit = {
                'site_id': site_id,
                'il': temiz(row.get('İl', '')),
                'jen_baglama_durumu': temiz(row.get('Jen Bağlama Durumu', '')),
                'jen_baglanirmi': temiz(row.get('Jen Bağlanır mı?', '')),
                'backup': temiz(row.get('Backup', '')),
            }
            c.execute("""
                INSERT INTO saha_durumu_override (site_id, il, jen_baglama_durumu, jen_baglanirmi, backup, guncelleyen, guncelleme_tarihi)
                VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(site_id) DO UPDATE SET
                    il=excluded.il, jen_baglama_durumu=excluded.jen_baglama_durumu,
                    jen_baglanirmi=excluded.jen_baglanirmi, backup=excluded.backup,
                    guncelleyen=excluded.guncelleyen, guncelleme_tarihi=excluded.guncelleme_tarihi
            """, (
                kayit['site_id'], kayit['il'], kayit['jen_baglama_durumu'],
                kayit['jen_baglanirmi'], kayit['backup'], token_data.get('sub', ''), simdi
            ))
            guncellenen += 1
            referans_guncellemeleri.append(kayit)

        conn.commit()
        conn.close()

        if referans_guncellemeleri:
            saha_durumu_referansa_yaz(REFERANS_DOSYA, referans_guncellemeleri)

        silinecekler = list(mevcut_site_idler - yuklenen_site_idler)
        silinen = 0
        if silinecekler:
            try:
                saha_durumu_override_sil(silinecekler)
                silinen = saha_durumu_referanstan_sil(REFERANS_DOSYA, silinecekler)
            except Exception as e:
                print(f"Genel backup yukle - silme hatasi: {e}")

        return {"basarili": True, "guncellenen": guncellenen, "silinen": silinen}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}
    finally:
        os.remove(gecici_yol)

@app.get("/avb/bolge-tarihleri")
def avb_bolge_tarihleri(token_data = Depends(rol_kontrol("goruntuleyen"))):
    try:
        conn = baglanti_olustur()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT rapor_tarihi FROM bolge_ozet")
        tarihler = [r['rapor_tarihi'] for r in cursor.fetchall()]
        if not tarihler:
            conn.close()
            return []

        from datetime import datetime
        def tarih_parse(t):
            try:
                return datetime.strptime(t, '%d-%m-%Y')
            except:
                return datetime.min
        tarihler.sort(key=tarih_parse, reverse=True)
        return tarihler
    except Exception as e:
        return {"hata": str(e)}
@app.get("/dashboard/cluster-reason-detay")
def dashboard_cluster_reason_detay(cluster: str, reason: str, yil: int = None, ay: str = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Bir cluster + reason için saha bazlı detay."""
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        query = "SELECT * FROM kesintiler WHERE cluster=? AND reason_yeni_format=? AND yil=?"
        params = [cluster, reason, yil]
        ay_sql, ay_params = _ay_filtre_sql(ay)
        query += ay_sql
        params += ay_params
        df = df_oku(query, conn, params=params)
        conn.close()

        if df.empty:
            return []

        df['_tarih_dt'] = pd.to_datetime(df['tarih'], errors='coerce')

        sonuc = []
        for site_id, grp in df.groupby('site_id'):
            alt_liste = []
            for alt, alt_grp in grp.groupby('alt_kirilim'):
                son = alt_grp.loc[alt_grp['_tarih_dt'].idxmax()]
                alt_liste.append({
                    'alt_kirilim': alt if alt else '-',
                    'adet': int(len(alt_grp)),
                    'son_tarih': son['tarih'],
                    'data3g': None if pd.isna(son['data3g']) else son['data3g'],
                    'data4g': None if pd.isna(son['data4g']) else son['data4g'],
                })
            alt_liste.sort(key=lambda x: x['adet'], reverse=True)
            sonuc.append({
                'site_id': site_id,
                'ilce': grp['ilce'].iloc[0],
                'kesinti_sayisi': int(len(grp)),
                'alt_kirilimlar': alt_liste,
            })
        sonuc.sort(key=lambda x: x['kesinti_sayisi'], reverse=True)
        return sonuc
    except Exception as e:
        return {"hata": str(e)}
@app.get("/dashboard/cluster-yillik-alt-kirilim")
def dashboard_cluster_yillik_alt_kirilim(cluster: str, yillar: str, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Bir cluster için seçilen yıllara göre alt kırılım dağılımı."""
    try:
        yil_listesi = [int(y.strip()) for y in yillar.split(',') if y.strip()]
        conn = baglanti_olustur()
        placeholders = ','.join('?' * len(yil_listesi))
        df = df_oku(
            f"SELECT yil, alt_kirilim FROM kesintiler WHERE cluster=? AND yil IN ({placeholders})",
            conn, params=[cluster] + yil_listesi
        )
        conn.close()
        sonuc = {}
        for yil in yil_listesi:
            alt = df[df['yil'] == yil].copy()
            alt['alt_kirilim'] = alt['alt_kirilim'].fillna('-').replace('', '-')
            sonuc[str(yil)] = alt['alt_kirilim'].value_counts().to_dict()
        return sonuc
    except Exception as e:
        return {"hata": str(e)}
@app.get("/dashboard/cluster-reason-detay-indir")
def dashboard_cluster_reason_detay_indir(cluster: str, reason: str, yil: int = None, ay: str = None, token_data = Depends(rol_kontrol("goruntuleyen"))):
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        query = "SELECT * FROM kesintiler WHERE cluster=? AND reason_yeni_format=? AND yil=?"
        params = [cluster, reason, yil]
        ay_sql, ay_params = _ay_filtre_sql(ay)
        query += ay_sql
        params += ay_params
        df = df_oku(query, conn, params=params)
        conn.close()

        satirlar = []
        if not df.empty:
            df['_tarih_dt'] = pd.to_datetime(df['tarih'], errors='coerce')
            for site_id, grp in df.groupby('site_id'):
                ilce = grp['ilce'].iloc[0]
                toplam_kesinti = len(grp)
                for alt, alt_grp in grp.groupby('alt_kirilim'):
                    son = alt_grp.loc[alt_grp['_tarih_dt'].idxmax()]
                    satirlar.append({
                        'Site ID': site_id,
                        'İlçe': ilce,
                        'Toplam Kesinti': toplam_kesinti,
                        'Alt Kırılım': alt if alt else '-',
                        'Alt Kırılım Adet': int(len(alt_grp)),
                        'En Son Kesinti Tarihi': son['tarih'],
                        '3G Data': None if pd.isna(son['data3g']) else son['data3g'],
                        '4G Data': None if pd.isna(son['data4g']) else son['data4g'],
                    })
            satirlar.sort(key=lambda x: x['Toplam Kesinti'], reverse=True)

        export_df = pd.DataFrame(satirlar)
        os.makedirs('data/gecici', exist_ok=True)
        etiket = f"{cluster}_{reason}".replace(' ', '_').replace('/', '_')
        cikti_yolu = f'data/gecici/cluster_reason_{etiket}_{yil}.xlsx'
        export_df.to_excel(cikti_yolu, index=False, engine='openpyxl')

        return FileResponse(
            path=cikti_yolu,
            filename=f'{etiket}_{yil}.xlsx',
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"}
        )
    except Exception as e:
        return {"hata": str(e)}


# ============================================================================
# AKADEMİK ANALİZ (bitirme projesi katkıları) - analitik/ paketi
#   /analitik/aku-ml        : ML ile akü (kısa backup) arıza tahmini, kural tabanlı karşılaştırma
#   /analitik/kpi-anomali   : STL + robust z / Isolation Forest ile KPI anomali günleri
#   /analitik/saha-oncelik  : AHP + TOPSIS çok kriterli saha önceliklendirme
#   /analitik/deneyler      : performans ve gürültü/dayanıklılık deney sonuçları (JSON)
# Ağır hesaplar veri imzasına (satır sayısı + son yükleme zamanı) göre önbelleğe alınır.
# ============================================================================
_ANALITIK_ONBELLEK = {}


def _veri_imzasi(tablo: str) -> str:
    conn = baglanti_olustur()
    try:
        c = conn.cursor()
        c.execute(f"SELECT COUNT(*) AS n, MAX(yukleme_tarihi) AS t FROM {tablo}")
        r = c.fetchone()
        return f"{r['n']}|{r['t']}"
    finally:
        conn.close()


def _onbellekli(anahtar, hesapla):
    if anahtar in _ANALITIK_ONBELLEK:
        return _ANALITIK_ONBELLEK[anahtar]
    sonuc = hesapla()
    if len(_ANALITIK_ONBELLEK) > 50:
        _ANALITIK_ONBELLEK.clear()
    _ANALITIK_ONBELLEK[anahtar] = sonuc
    return sonuc


@app.get("/analitik/aku-ml")
def analitik_aku_ml(token_data = Depends(rol_kontrol("goruntuleyen"))):
    from analitik import aku_ml
    try:
        def hesapla():
            conn = baglanti_olustur()
            df = df_oku("SELECT site_id, tarih, backup, problem_turu, kok_sebep, alt_kirilim, aku_bilgisi, gelir, spof, il, cluster, "
                        "kesinti_baslangic, kesinti_bitis FROM kesintiler", conn)
            conn.close()
            return aku_ml.analiz(df)
        return _onbellekli(("aku_ml", _veri_imzasi("kesintiler")), hesapla)
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}


@app.get("/analitik/kpi-anomali")
def analitik_kpi_anomali(metrik: str = "kpi_2g3g", yil: Optional[int] = None, bolge: str = BOLGE,
                         token_data = Depends(rol_kontrol("goruntuleyen"))):
    from analitik import kpi_anomali
    if metrik not in kpi_anomali.METRIKLER:
        return {"hata": "Geçersiz metrik"}
    try:
        def hesapla():
            conn = baglanti_olustur()
            kpi = df_oku("SELECT tarih, kpi_2g3g, kpi_lte FROM kpi_trafik WHERE UPPER(bolge)=?", conn, params=[bolge.strip().upper()])
            kes = df_oku("SELECT site_id, tarih, reason_yeni_format, data3g, data4g FROM kesintiler", conn)
            conn.close()
            return kpi_anomali.analiz(kpi, kes, metrik, yil)
        anahtar = ("kpi_anomali", metrik, yil, bolge, _veri_imzasi("kpi_trafik"), _veri_imzasi("kesintiler"))
        return _onbellekli(anahtar, hesapla)
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}


@app.get("/analitik/saha-oncelik")
def analitik_saha_oncelik(yil: Optional[int] = None, agirliklar: Optional[str] = None,
                          token_data = Depends(rol_kontrol("goruntuleyen"))):
    """agirliklar: 'gelir,spof,kesinti_sayisi,kesinti_saat,ort_backup_dk,data3g_mb,data4g_mb' sırasıyla 7 sayı (boş = AHP)."""
    from analitik import oncelik
    try:
        w = [float(x) for x in agirliklar.split(',')] if agirliklar else None
        yil = yil or (max(_db_yillari()) if _db_yillari() else _guncel_yil())
        conn = baglanti_olustur()
        kes = df_oku("SELECT * FROM kesintiler WHERE yil=?", conn, params=[yil])
        conn.close()
        sonuc = oncelik.analiz(kes, w)
        sonuc['yil'] = yil
        return sonuc
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}


@app.get("/analitik/saha-oncelik/detay")
def analitik_saha_oncelik_detay(site_id: str, yil: Optional[int] = None, agirliklar: Optional[str] = None,
                                token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Tek sahanın TOPSIS öncelik hesabının adımları (kriter değerleri, katkılar, d+, d-, C)."""
    from analitik import oncelik
    try:
        w = [float(x) for x in agirliklar.split(',')] if agirliklar else None
        yil = yil or (max(_db_yillari()) if _db_yillari() else _guncel_yil())
        conn = baglanti_olustur()
        kes = df_oku("SELECT * FROM kesintiler WHERE yil=?", conn, params=[yil])
        conn.close()
        sonuc = oncelik.saha_detay(kes, site_id, w)
        sonuc['yil'] = yil
        return sonuc
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}


# Gürültü deneyi veriye bağlı: kesinti verisi değişince (imza farklı) arka planda kendiliğinden yeniden çalışır.
# Performans ölçümü (yükleme süreleri) makineye/ağa bağlı olduğu için Cloud Shell'den elle çalıştırılır.
import threading as _threading
_DENEY_IS = {"calisiyor": False, "ilerleme": 0.0, "basladi": None, "hata": None, "imza": None}
_DENEY_KILIT = _threading.Lock()


def _deney_kaydet(anahtar: str, veri: dict):
    import json as _json
    conn = baglanti_olustur(); c = conn.cursor()
    c.execute("""INSERT INTO deney_sonuclari (anahtar, veri, guncelleme) VALUES (?, ?, ?)
                 ON CONFLICT (anahtar) DO UPDATE SET veri = EXCLUDED.veri, guncelleme = EXCLUDED.guncelleme""",
              (anahtar, _json.dumps(veri, ensure_ascii=False), datetime.now().strftime('%Y-%m-%d %H:%M')))
    conn.commit(); conn.close()


def _gurultu_arka_plan(imza: str):
    try:
        from deneyler import gurultu_testi
        conn = baglanti_olustur()
        df = df_oku("SELECT * FROM kesintiler", conn)
        conn.close()
        veri = gurultu_testi.hesapla(df, ilerleme=lambda x: _DENEY_IS.update(ilerleme=round(x, 2)))
        veri["imza"] = imza
        veri["olusturma"] = datetime.now().strftime('%Y-%m-%d %H:%M')
        _deney_kaydet("gurultu", veri)
        _DENEY_IS.update(hata=None)
    except Exception as e:
        import traceback; traceback.print_exc()
        _DENEY_IS.update(hata=str(e))
    finally:
        _DENEY_IS.update(calisiyor=False)


def _gurultu_baslat(imza: str) -> bool:
    with _DENEY_KILIT:
        if _DENEY_IS["calisiyor"]:
            return False
        _DENEY_IS.update(calisiyor=True, ilerleme=0.0, basladi=datetime.now().strftime('%Y-%m-%d %H:%M'), imza=imza)
    _threading.Thread(target=_gurultu_arka_plan, args=(imza,), daemon=True).start()
    return True


@app.get("/analitik/deneyler")
def analitik_deneyler(token_data = Depends(rol_kontrol("goruntuleyen"))):
    import json as _json
    yol = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deneyler", "sonuclar.json")
    sonuc = {}
    if os.path.exists(yol):
        with open(yol, encoding="utf-8") as f:
            sonuc = _json.load(f)
    # Cloud Shell'den canlı veritabanında çalıştırılan / sunucuda otomatik güncellenen sonuçlar dosyadakilerin önüne geçer
    try:
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("SELECT to_regclass('deney_sonuclari') AS t")
        if c.fetchone()['t']:
            c.execute("SELECT anahtar, veri FROM deney_sonuclari")
            for r in c.fetchall():
                sonuc[r['anahtar']] = _json.loads(r['veri'])
        conn.close()
    except Exception as e:
        print("deney_sonuclari okunamadi:", e)
    # Gürültü testi güncel mi? Değilse (veri değişti / ilk kez) arka planda kendiliğinden yeniden çalıştırılır.
    try:
        imza = _veri_imzasi("kesintiler")
        guncel = (sonuc.get("gurultu") or {}).get("imza") == imza
        if not guncel and not _DENEY_IS["calisiyor"]:
            _gurultu_baslat(imza)
        sonuc["durum"] = {"gurultu": {"guncel": guncel, "calisiyor": _DENEY_IS["calisiyor"], "ilerleme": _DENEY_IS["ilerleme"],
                                      "basladi": _DENEY_IS["basladi"], "hata": _DENEY_IS["hata"]}}
    except Exception as e:
        print("deney durumu:", e)
    return sonuc if any(k != "durum" for k in sonuc) else {"hata": "Deney sonuçları henüz üretilmedi", **sonuc}


@app.post("/analitik/deneyler/yenile")
def analitik_deneyler_yenile(token_data = Depends(rol_kontrol("admin"))):
    """Gürültü deneyini veri değişmemiş olsa da yeniden çalıştırır (arka planda)."""
    basladi = _gurultu_baslat(_veri_imzasi("kesintiler"))
    return {"basarili": True, "basladi": basladi, "calisiyor": _DENEY_IS["calisiyor"]}


# ============================================================================
# KONTROL MERKEZİ (yeni arayüzün ana ekranı) ve SAHA ÖZET KARTI
# Yeni hesap YOK: mevcut kesinti, akü, KPI anomali ve AHP-TOPSIS sonuçlarını
# bir araya getirir. Ağır kısımlar veri imzasına göre önbellekten gelir.
# ============================================================================
def _oncelik_tam(yil: int) -> dict:
    """Seçili yılın tüm sahalar için AHP-TOPSIS sıralaması (önbellekli)."""
    from analitik import oncelik

    def hesapla():
        conn = baglanti_olustur()
        kes = df_oku("SELECT * FROM kesintiler WHERE yil=?", conn, params=[yil])
        conn.close()
        r = oncelik.analiz(kes, None, ilk_n=100000)
        return {'saha_sayisi': r['saha_sayisi'], 'sira': {x['site_id']: x for x in r['siralama']},
                'ilk': [{'site_id': x['site_id'], 'sira': x['topsis_sira'], 'il': x['il']} for x in r['siralama'][:5]]}
    return _onbellekli(("oncelik_tam", yil, _veri_imzasi("kesintiler")), hesapla)


def _aku_durum_sozluk() -> dict:
    return _onbellekli(("aku_durum", _veri_imzasi("kesintiler")),
                       lambda: {a['site_id']: a['durum'] for a in _aku_analiz_hesapla(None) if a.get('site_id')})


def _referans_saha_sayilari() -> dict:
    try:
        if os.path.exists(REFERANS_DOSYA):
            sayac = {}
            for _, (il, _ilce) in saha_bilgileri_sozluk_oku(REFERANS_DOSYA).items():
                sayac[il] = sayac.get(il, 0) + 1
            return sayac
    except Exception as e:
        print("referans saha sayisi okunamadi:", e)
    return {}


@app.get("/merkez/ozet")
def merkez_ozet(token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Ana ekran: il blokları, Bugün paneli ve son kesintiler şeridi."""
    try:
        yillar = _db_yillari()
        yil = max(yillar) if yillar else _guncel_yil()
        conn = baglanti_olustur()
        son = df_oku("SELECT MAX(tarih) AS t FROM kesintiler", conn)
        son_tarih = str(son.iloc[0]['t'])[:10] if not son.empty and son.iloc[0]['t'] else None
        bas30 = (pd.to_datetime(son_tarih) - pd.Timedelta(days=29)).strftime('%Y-%m-%d') if son_tarih else '1900-01-01'
        il_df = df_oku("""SELECT il,
                SUM(CASE WHEN yil=? THEN 1 ELSE 0 END) AS yil_kesinti,
                SUM(CASE WHEN tarih>=? THEN 1 ELSE 0 END) AS son30,
                SUM(CASE WHEN tarih=? THEN 1 ELSE 0 END) AS son_gun,
                COUNT(DISTINCT site_id) AS kesintili_saha
            FROM kesintiler WHERE il IS NOT NULL AND il<>'' GROUP BY il""", conn, params=[yil, bas30, son_tarih or ''])
        serit = df_oku("""SELECT site_id, tarih, reason_yeni_format, kesinti_sure_saat, il FROM kesintiler
            ORDER BY tarih DESC, kesinti_baslangic DESC LIMIT 15""", conn)
        conn.close()

        ref = _referans_saha_sayilari()
        iller = []
        for _, r in il_df.iterrows():
            saha = int(ref.get(r['il'], 0) or r['kesintili_saha'] or 0)
            iller.append({'il': r['il'], 'saha': saha, 'yil_kesinti': int(r['yil_kesinti'] or 0),
                          'son30': int(r['son30'] or 0), 'son_gun': int(r['son_gun'] or 0),
                          'oran30': (float(r['son30'] or 0) / saha) if saha else 0.0})
        ort = (sum(i['son30'] for i in iller) / max(1, sum(i['saha'] for i in iller))) if iller else 0
        for i in iller:  # renk: son 30 günde saha başına kesinti, bölge ortalamasına göre
            k = i['oran30'] / ort if ort else 0
            i['durum'] = 'kritik' if k >= 1.25 else ('dikkat' if k >= 1.0 else 'normal')
            i['oran30'] = round(i['oran30'], 3)
        iller.sort(key=lambda x: x['il'])

        aku = _aku_durum_sozluk()
        kritik_aku = sum(1 for d in aku.values() if d in ('Kritik', 'Tekrar Uyarı'))

        anomali = None
        try:
            r = analitik_kpi_anomali(metrik="kpi_2g3g", yil=None, bolge=BOLGE, token_data=token_data)
            gunler = [g for g in (r.get('anomali_gunleri') or []) if g.get('kayan_medyan')]
            if gunler:
                g = gunler[0]
                anomali = {'tarih': g['tarih'], 'deger': g['deger'], 'z': g['z']}
        except Exception as e:
            print("anomali ozeti alinamadi:", e)

        onc = _oncelik_tam(yil)
        return {
            'yil': yil, 'son_tarih': son_tarih, 'iller': iller,
            'toplam_saha': sum(i['saha'] for i in iller), 'yil_kesinti': sum(i['yil_kesinti'] for i in iller),
            'kritik_aku': kritik_aku, 'son_anomali': anomali,
            'oncelikli': onc['ilk'][:3], 'oncelik_saha_sayisi': onc['saha_sayisi'],
            'serit': [{'site_id': x['site_id'], 'tarih': str(x['tarih'])[:10], 'neden': x['reason_yeni_format'] or '-',
                       'sure': round(float(x['kesinti_sure_saat'] or 0), 1)} for _, x in serit.iterrows()],
        }
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}


@app.get("/saha-ozet/{site_id}")
def saha_ozet(site_id: str, token_data = Depends(rol_kontrol("goruntuleyen"))):
    """Saha kartı: kesinti, akü, KPI etkisi (data kaybı) ve öncelik sırası tek yerde."""
    try:
        sid = site_id.strip().upper()
        yillar = _db_yillari()
        yil = max(yillar) if yillar else _guncel_yil()
        conn = baglanti_olustur()
        k = df_oku("""SELECT site_id, tarih, yil, il, ilce, reason_yeni_format, kesinti_sure_saat, data3g, data4g
            FROM kesintiler WHERE UPPER(site_id)=? ORDER BY tarih DESC""", conn, params=[sid])
        conn.close()
        if k.empty:
            return {"bulunamadi": True, "site_id": sid}
        ky = k[k['yil'] == yil]
        sebep = ky['reason_yeni_format'].fillna('-').value_counts().head(2)
        onc = _oncelik_tam(yil)['sira'].get(k.iloc[0]['site_id'])
        aku_durum = _aku_durum_sozluk().get(k.iloc[0]['site_id'])
        kayip = pd.to_numeric(ky['data3g'], errors='coerce').fillna(0).sum() + pd.to_numeric(ky['data4g'], errors='coerce').fillna(0).sum()
        return {
            'site_id': k.iloc[0]['site_id'], 'il': k.iloc[0]['il'], 'ilce': k.iloc[0]['ilce'], 'yil': yil,
            'son_kesinti': str(k.iloc[0]['tarih'])[:10],
            'kesinti_sayisi': int(len(ky)), 'tum_yillar_kesinti': int(len(k)),
            'kesinti_saat': round(float(pd.to_numeric(ky['kesinti_sure_saat'], errors='coerce').fillna(0).sum()), 1),
            'baskin_sebep': ', '.join(f'{i} ({v})' for i, v in sebep.items()) or '-',
            'ort_backup_dk': onc['ort_backup_dk'] if onc else None, 'aku_durum': aku_durum,
            'data_kayip_mb': round(float(kayip)),
            'topsis_sira': onc['topsis_sira'] if onc else None, 'mevcut_sira': onc['mevcut_sira'] if onc else None,
            'oncelik_saha_sayisi': _oncelik_tam(yil)['saha_sayisi'],
        }
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}



# React build EN SONDA bağlanır: "/" mount'u kendisinden sonra tanımlanan tüm
# endpoint'leri gölgeler (ör. /analitik/*), bu yüzden dosyanın en altında kalmalı.
# ======================================================================
# EK ANALİZLER (Analiz Dashboard + Akü backup ihtiyaç) — analitik/ek_analiz.py
# ======================================================================
from analitik import ek_analiz as _ek


def _ek_kesinti_oku(yil: int = None, ceyrek: int = 0, il: str = None, tum_yillar: bool = False):
    conn = baglanti_olustur()
    sql = ("SELECT site_id, tarih, il, ilce, cluster, ay, yil, kesinti_baslangic, kesinti_sure_saat, backup, "
           "problem_turu, kok_sebep, ust_kirilim, alt_kirilim, reason_yeni_format, data3g, data4g, "
           "mains_baslangic, mains_bitis, kesinti_bitis, spof, gelir FROM kesintiler")
    params = ()
    if not tum_yillar:
        sql += " WHERE yil=?"
        params = (yil if yil is not None else _guncel_yil(),)
    df = df_oku(sql, conn, params=params)
    conn.close()
    if ceyrek in CEYREK_AYLAR:
        df = df[df['ay'].isin(CEYREK_AYLAR[ceyrek])]
    if il:
        df = df[df['il'] == il]
    return df


@app.get("/dashboard/saat-gun")
def dashboard_saat_gun(yil: int = None, ceyrek: int = 0, il: str = None, mod: str = 'baslangic', kapsam: str = 'enerji',
                       token_data=Depends(rol_kontrol("goruntuleyen"))):
    try:
        return _ek.saat_gun(_ek_kesinti_oku(yil, ceyrek, il), mod, kapsam == 'enerji')
    except Exception as e:
        return {"hata": str(e)}


@app.get("/dashboard/mttr-mtbf")
def dashboard_mttr_mtbf(yil: int = None, ceyrek: int = 0, il: str = None, grup: str = 'kok',
                        token_data=Depends(rol_kontrol("goruntuleyen"))):
    try:
        df = _ek_kesinti_oku(yil, ceyrek, il)
        return {"satirlar": _ek.mttr_mtbf(df, grup), "diger_kapsam": _ek.diger_kapsam(df)}
    except Exception as e:
        return {"hata": str(e)}


@app.get("/dashboard/kutu")
def dashboard_kutu(yil: int = None, ceyrek: int = 0, il: str = None, token_data=Depends(rol_kontrol("goruntuleyen"))):
    try:
        df = _ek_kesinti_oku(yil, ceyrek, il)
        return {"satirlar": _ek.kutu(df), "diger_kapsam": _ek.diger_kapsam(df)}
    except Exception as e:
        return {"hata": str(e)}


@app.get("/dashboard/pareto")
def dashboard_pareto(yil: int = None, ceyrek: int = 0, il: str = None, token_data=Depends(rol_kontrol("goruntuleyen"))):
    try:
        return _ek.pareto(_ek_kesinti_oku(yil, ceyrek, il))
    except Exception as e:
        return {"hata": str(e)}


@app.post("/aku/yuk-yukle")
async def aku_yuk_yukle(yuk_dosya: UploadFile = File(...), token_data=Depends(rol_kontrol("yetkili"))):
    gecici = f"data/_gelen_yuk_{os.path.basename(yuk_dosya.filename or 'yuk.xlsx')}"
    with open(gecici, "wb") as f:
        shutil.copyfileobj(yuk_dosya.file, f)
    try:
        df = _ek.yuk_dosyasi_oku(gecici)
        simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        conn = baglanti_olustur()
        c = conn.cursor()
        c.execute("SELECT site_id FROM saha_yuk")
        mevcut = {r['site_id'] for r in c.fetchall()}
        satirlar = [(r.site_id, r.sehir, None if pd.isna(r.yuk_akim) else float(r.yuk_akim), str(r.model),
                     None if pd.isna(r.aku_kapasite) else float(r.aku_kapasite), simdi) for r in df.itertuples()]
        c.executemany("""INSERT INTO saha_yuk (site_id, sehir, yuk_akim, model, aku_kapasite, guncelleme_tarihi)
                         VALUES (?, ?, ?, ?, ?, ?)
                         ON CONFLICT (site_id) DO UPDATE SET sehir=EXCLUDED.sehir, yuk_akim=EXCLUDED.yuk_akim,
                         model=EXCLUDED.model, aku_kapasite=EXCLUDED.aku_kapasite, guncelleme_tarihi=EXCLUDED.guncelleme_tarihi""",
                      satirlar)
        conn.commit()
        conn.close()
        yeni = sum(1 for r in satirlar if r[0] not in mevcut)
        return {"basarili": True, "islenen": len(satirlar), "eklenen": yeni, "guncellenen": len(satirlar) - yeni,
                "dosya": yuk_dosya.filename}
    except Exception as e:
        return {"basarili": False, "hata": str(e)}
    finally:
        try:
            os.remove(gecici)
        except OSError:
            pass


@app.get("/aku/yuk-durum")
def aku_yuk_durum(token_data=Depends(rol_kontrol("goruntuleyen"))):
    conn = baglanti_olustur()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) AS adet, MAX(guncelleme_tarihi) AS son FROM saha_yuk")
    r = c.fetchone()
    conn.close()
    return {"saha": r['adet'], "son_guncelleme": r['son']}


@app.get("/aku/backup-ihtiyac")
def aku_backup_ihtiyac(il: str = None, token_data=Depends(rol_kontrol("goruntuleyen"))):
    try:
        conn = baglanti_olustur()
        yuk = df_oku("SELECT site_id, sehir, yuk_akim, model, aku_kapasite FROM saha_yuk", conn)
        conn.close()
        if yuk.empty:
            return {"hata": "Saha yük dosyası henüz yüklenmedi."}
        return _ek.backup_ihtiyac(_ek_kesinti_oku(tum_yillar=True), yuk, il or None)
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}


@app.get("/aku/ihtiyac-geri-test")
def aku_ihtiyac_geri_test(token_data=Depends(rol_kontrol("goruntuleyen"))):
    """Backup ihtiyaç yöntem doğrulaması: önceki yöntem (medyan + 30 dk, tüm geçmiş) ile yeni yöntem
    (son 12 ay ağırlıklı P85/P90, gün devri tek olay) geçmiş kesim tarihlerinde karşılaştırılır."""
    try:
        def hesapla():
            conn = baglanti_olustur()
            yuk = df_oku("SELECT site_id, sehir, yuk_akim, model, aku_kapasite FROM saha_yuk", conn)
            conn.close()
            return _ek.ihtiyac_geri_test(_ek_kesinti_oku(tum_yillar=True), yuk)
        conn = baglanti_olustur(); c = conn.cursor()
        c.execute("SELECT COUNT(*) AS n, MAX(guncelleme_tarihi) AS t FROM saha_yuk"); y = c.fetchone(); conn.close()
        return _onbellekli(("ihtiyac_geri_test", _veri_imzasi("kesintiler"), f"{y['n']}|{y['t']}"), hesapla)
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}


# ======================================================================
# KPI GÜN DETAYI VE NOTLARI
# ======================================================================
@app.get("/kpi/gunluk-son")
def kpi_gunluk_son(bolge: str = BOLGE, gun: int = 45, bas: str = None, bit: str = None, token_data=Depends(rol_kontrol("goruntuleyen"))):
    """Son N günün (veya bas–bit aralığının: ay / çeyrek) 2G3G/LTE availability serisi + yılın referansı."""
    bolge = bolge.strip().upper()
    conn = baglanti_olustur()
    if bas and bit:
        df = df_oku("SELECT tarih, yil, kpi_2g3g, kpi_lte FROM kpi_trafik WHERE bolge=? AND kpi_2g3g IS NOT NULL AND tarih>=? AND tarih<=? ORDER BY tarih DESC",
                    conn, params=[bolge, bas[:10], bit[:10]])
    else:
        df = df_oku("SELECT tarih, yil, kpi_2g3g, kpi_lte FROM kpi_trafik WHERE bolge=? AND kpi_2g3g IS NOT NULL ORDER BY tarih DESC LIMIT ?",
                    conn, params=[bolge, int(max(7, min(gun, 370)))])
    yillar = df_oku("SELECT DISTINCT yil FROM kpi_trafik WHERE bolge=? AND kpi_2g3g IS NOT NULL ORDER BY yil", conn, params=[bolge])
    son_t = df_oku("SELECT MAX(tarih) AS t FROM kpi_trafik WHERE bolge=? AND kpi_2g3g IS NOT NULL", conn, params=[bolge])
    ref = df_oku("SELECT metrik, yil, referans_deger FROM kpi_referans WHERE bolge=?", conn, params=[bolge])
    conn.close()
    df = df.sort_values('tarih')
    referans = {}
    for _, r in ref.iterrows():
        referans.setdefault(r['metrik'], {})[str(int(r['yil']))] = r['referans_deger']
    seri = [{"tarih": r['tarih'], "yil": int(r['yil']),
             "kpi_2g3g": None if pd.isna(r['kpi_2g3g']) else round(float(r['kpi_2g3g']), 4),
             "kpi_lte": None if pd.isna(r['kpi_lte']) else round(float(r['kpi_lte']), 4)} for _, r in df.iterrows()]
    return {"seri": seri, "referans": referans, "yillar": [int(y) for y in yillar["yil"].dropna()],
            "son_tarih": None if son_t.empty else son_t["t"].iloc[0]}


@app.get("/kpi/gun-detay")
def kpi_gun_detay(tarih: str, token_data=Depends(rol_kontrol("goruntuleyen"))):
    """Bir günün 3G ve 4G data lost trafik kırılımı (reason bazında) + en çok etkileyen sahalar."""
    conn = baglanti_olustur()
    df = df_oku("SELECT site_id, il, ilce, reason_yeni_format, alt_kirilim, data3g, data4g, kesinti_sure_saat "
                "FROM kesintiler WHERE tarih=?", conn, params=[tarih])
    conn.close()
    if df.empty:
        return {"tarih": tarih, "k3": [], "k4": [], "sahalar": [], "kesinti": 0}
    for k in ('data3g', 'data4g'):
        df[k] = pd.to_numeric(df[k], errors='coerce').fillna(0)
    def kirilim(kol):
        t = df[kol].sum()
        g = df.groupby('reason_yeni_format').agg(d=(kol, 'sum'), saha=('site_id', 'nunique')).sort_values('d', ascending=False)
        return [{"ad": a, "pay": round(float(r['d'] / t * 100), 1) if t else 0, "saha": int(r['saha'])} for a, r in g.iterrows() if r['d'] > 0]
    df['top'] = df['data3g'] + df['data4g']
    sahalar = df.sort_values('top', ascending=False).head(5)
    return {"tarih": tarih, "kesinti": int(len(df)), "k3": kirilim('data3g'), "k4": kirilim('data4g'),
            "sahalar": [{"site_id": r['site_id'], "il": r['il'], "ilce": r['ilce'], "sebep": r['reason_yeni_format']} for _, r in sahalar.iterrows()]}


@app.get("/kpi/gun-notlar")
def kpi_gun_notlar(baslangic: str = None, bitis: str = None, teknoloji: str = None, token_data=Depends(rol_kontrol("goruntuleyen"))):
    conn = baglanti_olustur()
    sql, par = "SELECT id, tarih, teknoloji, not_metni, ekleyen, olusturma_tarihi FROM kpi_gun_notlar WHERE 1=1", []
    if baslangic:
        sql += " AND tarih >= ?"; par.append(baslangic)
    if bitis:
        sql += " AND tarih <= ?"; par.append(bitis)
    if teknoloji:
        sql += " AND teknoloji = ?"; par.append(teknoloji)
    df = df_oku(sql + " ORDER BY tarih, id", conn, params=par)
    kon = df_oku("SELECT tarih, teknoloji, dx, dy, genislik FROM kpi_not_konum" + (" WHERE teknoloji=?" if teknoloji else ""), conn,
                 params=[teknoloji] if teknoloji else [])
    conn.close()
    konum = {f"{r['tarih']}|{r['teknoloji']}": {"dx": float(r['dx']), "dy": float(r['dy']),
                                                 "w": None if pd.isna(r['genislik']) else float(r['genislik'])} for _, r in kon.iterrows()}
    return {"notlar": df.to_dict('records'), "konum": konum}


@app.post("/kpi/gun-not")
def kpi_gun_not_ekle(data: dict, token_data=Depends(rol_kontrol("yetkili"))):
    metin = str(data.get('not_metni', '')).strip()[:120]
    tarih = str(data.get('tarih', '')).strip()[:10]
    tek = str(data.get('teknoloji', '2g3g')).strip().lower()
    if not metin or len(tarih) != 10 or tek not in ('2g3g', 'lte'):
        return {"basarili": False, "hata": "Tarih, teknoloji (2g3g/lte) ve not metni gerekli."}
    conn = baglanti_olustur()
    c = conn.cursor()
    c.execute("INSERT INTO kpi_gun_notlar (tarih, teknoloji, not_metni, ekleyen, olusturma_tarihi) VALUES (?, ?, ?, ?, ?)",
              (tarih, tek, metin, token_data.get('sub') if isinstance(token_data, dict) else None,
               datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
    conn.commit()
    conn.close()
    return {"basarili": True}


@app.delete("/kpi/gun-not/{not_id}")
def kpi_gun_not_sil(not_id: int, token_data=Depends(rol_kontrol("yetkili"))):
    conn = baglanti_olustur()
    c = conn.cursor()
    c.execute("DELETE FROM kpi_gun_notlar WHERE id=?", (not_id,))
    conn.commit()
    conn.close()
    return {"basarili": True}


@app.get("/avb/puan-kaybi")
def avb_puan_kaybi_ep(cluster: str = None, network: str = '2G-3G', yil: int = None, ay: int = None, ceyrek: int = None,
                      token_data=Depends(rol_kontrol("goruntuleyen"))):
    """AVB puan kaybının kaynağı: cluster'ın ay içinde kaybettiği günlük puanları o günün kesintilerine bağlar."""
    try:
        conn = baglanti_olustur()
        if yil and ceyrek:
            ay = int(ceyrek) * 3   # çeyreğin son ayı (katsayı bu ayın raporundan)
        if not yil or not ay:
            son = df_oku("SELECT MAX(tarih) AS t FROM avb_ham WHERE bolge=?", conn, params=[BOLGE])['t'].iloc[0]
            if not son:
                conn.close()
                return {"hata": "AVB verisi yok."}
            yil, ay = int(str(son)[:4]), int(str(son)[5:7])
        bas = f"{yil}-{(ay - 2 if ceyrek else ay):02d}-01"
        bit = f"{yil + (ay == 12)}-{(ay % 12) + 1:02d}-01"
        avb = df_oku("SELECT tarih, cluster, network, gunluk_kazanilan_puan FROM avb_ham WHERE bolge=? AND tarih>=? AND tarih<?",
                     conn, params=[BOLGE, bas, bit])
        kes = df_oku("SELECT tarih, site_id, cluster_dagilimi, reason_yeni_format, ust_kirilim, kesinti_sure_saat, data3g, data4g, etki3g, etki4g "
                     "FROM kesintiler WHERE tarih>=? AND tarih<?", conn, params=[bas, bit])
        co = df_oku("SELECT rapor_tarihi, cluster, cluster_katsayisi FROM cluster_ozet WHERE bolge=? AND network=?", conn, params=[BOLGE, network])
        bo = df_oku("SELECT rapor_tarihi, aylik_final_puan FROM bolge_ozet WHERE bolge=? AND network=?", conn, params=[BOLGE, network])
        conn.close()
        cluster_listesi = sorted(avb['cluster'].dropna().unique().tolist())
        if not cluster_listesi:
            return {"hata": "Bu ay için AVB verisi yok.", "yil": yil, "ay": ay}
        cluster = cluster if cluster in cluster_listesi else cluster_listesi[0]

        def ay_raporu(df):
            if df.empty:
                return df
            d = df.copy()
            d['rt'] = pd.to_datetime(d['rapor_tarihi'], format='%d-%m-%Y', errors='coerce') - pd.Timedelta(days=1)
            d = d[(d['rt'].dt.year == yil) & (d['rt'].dt.month == ay)]
            return d[d['rt'] == d['rt'].max()] if not d.empty else d
        co_ay, bo_ay = ay_raporu(co), ay_raporu(bo)
        katsayi = {r['cluster']: float(r['cluster_katsayisi']) for _, r in co_ay.iterrows()} if not co_ay.empty else None
        final = float(bo_ay['aylik_final_puan'].iloc[0]) if not bo_ay.empty else None
        if ceyrek:
            final = None   # aylık final puan çeyreğe toplanmaz; "ne olurdu" yalnız cluster puanı için
        kayip_df = None
        if os.path.exists(CLUSTER_KAYIP):
            try:
                sayfa = '3G' if network.upper().startswith('2G') else '4G'
                kayip_df = pd.read_excel(CLUSTER_KAYIP, sheet_name=sayfa)
                kd = pd.to_datetime(kayip_df['TARIH'], errors='coerce')
                kayip_df = kayip_df[(kd >= bas) & (kd < bit)]
            except Exception:
                kayip_df = None
        sonuc = _ek.avb_puan_kaybi(avb, kes, cluster, network, katsayi, final, kayip=kayip_df)
        sonuc.update({"yil": yil, "ay": None if ceyrek else ay, "ceyrek": ceyrek, "clusterlar": cluster_listesi})
        return sonuc
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}


@app.get("/rapor/haftalik")
def rapor_haftalik(bitis: str = None, token_data=Depends(rol_kontrol("goruntuleyen"))):
    """Tek sayfalık haftalık rapor verisi: bitiş gününe kadar son 7 gün (varsayılan: kesinti verisinin son günü)."""
    try:
        from export_motor import ozet_format_hesapla
        conn = baglanti_olustur()
        # Seçilen gün hangi haftadaysa o hafta (Pazartesi–Pazar, revizedeki W numarasıyla aynı ISO hafta) raporlanır.
        # Hafta henüz bitmediyse veri olan son güne kadar alınır; geçen hafta da aynı gün sayısıyla karşılaştırılır.
        son_veri = df_oku("SELECT MAX(tarih) AS t FROM kesintiler", conn)['t'].iloc[0]
        secilen = pd.to_datetime(bitis or son_veri)
        if not bitis and son_veri and secilen.weekday() < 3:
            # varsayılan: son verinin haftası henüz 1–3 gün ise bir önceki (tamamlanmış) hafta açılır
            secilen = secilen - pd.Timedelta(days=int(secilen.weekday()) + 1)
        if son_veri and secilen > pd.to_datetime(son_veri):
            secilen = pd.to_datetime(son_veri)   # veri olmayan gelecek hafta seçilirse veri olan son hafta
        pzt = secilen - pd.Timedelta(days=int(secilen.weekday()))
        b = min(pzt + pd.Timedelta(days=6), pd.to_datetime(son_veri)) if son_veri else pzt + pd.Timedelta(days=6)
        if b < pzt:
            b = pzt + pd.Timedelta(days=6)
        bas = pzt.strftime('%Y-%m-%d')
        onceki_bas = (pzt - pd.Timedelta(days=7)).strftime('%Y-%m-%d')
        onceki_bit = (b - pd.Timedelta(days=7)).strftime('%Y-%m-%d')
        secilen_str = secilen.strftime('%Y-%m-%d')
        bitis = b.strftime('%Y-%m-%d')
        kes = df_oku("SELECT * FROM kesintiler WHERE tarih>=? AND tarih<=?", conn, params=[onceki_bas, bitis])
        kpi = df_oku("SELECT tarih, kpi_2g3g, kpi_lte FROM kpi_trafik WHERE bolge=? AND tarih>=? AND tarih<=?", conn, params=[BOLGE, bas, bitis])
        ref = df_oku("SELECT metrik, referans_deger FROM kpi_referans WHERE bolge=? AND yil=?", conn, params=[BOLGE, int(b.year)])
        notlar = df_oku("SELECT tarih, teknoloji, not_metni FROM kpi_gun_notlar WHERE tarih>=? AND tarih<=? ORDER BY tarih", conn, params=[bas, bitis])
        bo = df_oku("SELECT rapor_tarihi, network, aylik_final_puan FROM bolge_ozet WHERE bolge=?", conn, params=[BOLGE])
        conn.close()
        bu = kes[kes['tarih'] >= bas].copy()
        once = kes[(kes['tarih'] < bas) & (kes['tarih'] <= onceki_bit)]
        for k in ('kesinti_sure_saat', 'data3g', 'data4g'):
            bu[k] = pd.to_numeric(bu[k], errors='coerce').fillna(0)
        refd = {r['metrik']: r['referans_deger'] for _, r in ref.iterrows()}
        kpi['kpi_2g3g'] = pd.to_numeric(kpi['kpi_2g3g'], errors='coerce')
        # dağılım: üst kırılım bazında 3G ve 4G data lost payı + en büyük alt kırılım (aynı hesap, kolon farklı)
        def _dagilim(kol):
            t = bu[kol].sum() or 1
            d = []
            for u, g in bu.groupby('ust_kirilim'):
                alt = g.groupby('alt_kirilim')[kol].sum().sort_values(ascending=False)
                d.append({"ust": u, "pay": round(g[kol].sum() / t * 100, 1),
                          "alt": alt.index[0] if len(alt) else "", "alt_pay": round(alt.iloc[0] / t * 100, 1) if len(alt) else 0})
            d.sort(key=lambda x: -x['pay'])
            return d
        dag, dag4 = _dagilim('data3g'), _dagilim('data4g')
        oz = ozet_format_hesapla(bu) if not bu.empty else {}
        # Özet Format: tüm satırlar, Dashboard'daki Özet Format sırasıyla; Toplam ayrı
        oz_list = [{"ad": k, **v} for k, v in oz.items() if k != 'Toplam']
        oz_toplam = oz.get('Toplam')
        dusuk = []
        r2 = refd.get('2g3g')
        for _, r in kpi.dropna(subset=['kpi_2g3g']).iterrows():
            if r2 is not None and r['kpi_2g3g'] < r2 - 0.002:
                nt = notlar[(notlar['tarih'] == r['tarih']) & (notlar['teknoloji'] == '2g3g')]['not_metni'].tolist()
                dusuk.append({"tarih": r['tarih'], "deger": round(float(r['kpi_2g3g']), 3), "notlar": nt})
        top = bu.groupby('site_id').agg(kesinti=('site_id', 'size'), sure=('kesinti_sure_saat', 'sum'),
                                        il=('il', 'first'), ilce=('ilce', 'first'),
                                        sebep=('reason_yeni_format', lambda s: s.mode().iat[0] if not s.mode().empty else '')).sort_values(['kesinti', 'sure'], ascending=False).head(5)
        sg = _ek.saat_gun(bu, 'baslangic', False)
        bo_son = None
        if not bo.empty:
            bo['rt'] = pd.to_datetime(bo['rapor_tarihi'], format='%d-%m-%Y', errors='coerce')
            x = bo[(bo['network'] == '2G-3G') & (bo['rt'] <= b + pd.Timedelta(days=1))].sort_values('rt')
            bo_son = float(x['aylik_final_puan'].iloc[-1]) if not x.empty else None
        return {
            "baslangic": bas, "bitis": bitis, "secilen": secilen_str, "bolge": BOLGE, "hafta": int(pzt.isocalendar()[1]),
            "hafta_tam": bool((b - pzt).days == 6),
            "kesinti": int(len(bu)), "kesinti_onceki": int(len(once)),
            "ort_sure": round(float(bu['kesinti_sure_saat'].mean()), 2) if len(bu) else None,
            "ort_sure_onceki": round(float(pd.to_numeric(once['kesinti_sure_saat'], errors='coerce').mean()), 2) if len(once) else None,
            "kpi_2g3g": round(float(kpi['kpi_2g3g'].mean()), 3) if kpi['kpi_2g3g'].notna().any() else None, "kpi_ref": r2,
            "avb_final": bo_son, "dagilim": dag[:7], "dagilim4g": dag4[:7], "ozet": oz_list, "ozet_toplam": oz_toplam, "dusuk_gunler": dusuk,
            "sahalar": [{"site_id": i, **{k: (round(float(v), 1) if isinstance(v, float) else v) for k, v in r.items()}} for i, r in top.iterrows()],
            "yogun_aralik": sg['yogun_aralik'], "yogun_pay": sg['yogun_pay'],
        }
    except Exception as e:
        import traceback
        return {"hata": str(e), "detay": traceback.format_exc()}


@app.get("/dashboard/pareto-excel")
def dashboard_pareto_excel(yil: int = None, ceyrek: int = 0, il: str = None, token_data=Depends(rol_kontrol("goruntuleyen"))):
    """Pareto'da kesintilerin %50'sini oluşturan sahaların listesi (Excel)."""
    p = _ek.pareto(_ek_kesinti_oku(yil, ceyrek, il))
    df = pd.DataFrame(p['sahalar']).rename(columns={
        'sira': 'Sıra', 'site_id': 'Saha', 'il': 'İl', 'ilce': 'İlçe', 'kesinti': 'Kesinti', 'sure': 'Süre (saat)',
        'data_kaybi': 'Data kaybı (3G+4G)', 'baskin': 'Baskın sebep', 'birikimli': 'Birikimli pay (%)', 'aralik_gun': 'Kesinti aralığı (ort. gün)'})
    yol = f"data/_pareto_{yil or _guncel_yil()}_{ceyrek}.xlsx"
    with pd.ExcelWriter(yol) as w:
        df.to_excel(w, sheet_name='Pareto sahaları', index=False)
        pd.DataFrame({'Bilgi': [f"Yıl: {yil or _guncel_yil()} · Çeyrek: {'Tümü' if not ceyrek else 'Ç' + str(ceyrek)}",
                                f"Kesintilerin %50'si ilk {p['kesim']} sahadan ({p['saha_sayisi']} sahadan), toplam {p['toplam']} kesinti",
                                "Kesinti aralığı: sahada iki kesinti arası ortalama gün"]}).to_excel(w, sheet_name='Açıklama', index=False)
    return FileResponse(yol, filename=f"Pareto_sahalar_{yil or _guncel_yil()}.xlsx",
                        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.put("/kpi/not-konum")
def kpi_not_konum(data: dict, token_data=Depends(rol_kontrol("yetkili"))):
    """Grafikteki not kutusunun yerini kaydeder (noktaya göre kaydırma, grafik genişliğinin yüzdesi)."""
    try:
        tarih = str(data.get('tarih', ''))[:10]
        tek = str(data.get('teknoloji', '2g3g')).lower()
        dx, dy = float(data.get('dx', 0)), float(data.get('dy', 0))
        gen = data.get('genislik')
        gen = None if gen in (None, "") else max(90.0, min(360.0, float(gen)))
    except (TypeError, ValueError):
        return {"basarili": False}
    conn = baglanti_olustur()
    c = conn.cursor()
    c.execute("""INSERT INTO kpi_not_konum (tarih, teknoloji, dx, dy, genislik) VALUES (?, ?, ?, ?, ?)
                 ON CONFLICT (tarih, teknoloji) DO UPDATE SET dx=EXCLUDED.dx, dy=EXCLUDED.dy,
                 genislik=COALESCE(EXCLUDED.genislik, kpi_not_konum.genislik)""", (tarih, tek, dx, dy, gen))
    conn.commit()
    conn.close()
    return {"basarili": True}


# ---------------- Veri & İndirme: kaynak kapsama haritası (yalnız okuma) ----------------
_KAYIP_TARIH_ON = {"mtime": None, "gunler": set()}

def _cluster_kayip_gunleri():
    """Birikmiş Cluster Kayıp dosyasındaki (3G/4G) TARIH günleri; dosya değişmedikçe önbellekten."""
    if not os.path.exists(CLUSTER_KAYIP):
        return set()
    mt = os.path.getmtime(CLUSTER_KAYIP)
    if _KAYIP_TARIH_ON["mtime"] == mt:
        return _KAYIP_TARIH_ON["gunler"]
    gunler = set()
    try:
        xl = pd.ExcelFile(CLUSTER_KAYIP)
        for sh in xl.sheet_names:
            d = xl.parse(sh)
            kol = next((k for k in d.columns if str(k).strip().upper() == "TARIH"), None)
            if kol is not None:
                gunler |= set(pd.to_datetime(d[kol], errors="coerce").dropna().dt.strftime("%Y-%m-%d"))
    except Exception as e:
        print(f"[kapsama] cluster kayıp okunamadı: {e}")
    _KAYIP_TARIH_ON.update(mtime=mt, gunler=gunler)
    return gunler


@app.get("/veri/kapsama")
def veri_kapsama(donem: str = None, token_data=Depends(rol_kontrol("goruntuleyen"))):
    """Her kaynağın hangi günleri kapsadığı + son tarihler. donem: 'YYYY-MM' veya 'son30'.
    Revize kapsamı: o yılın en kalabalık yükleme zaman damgası (revize tek seferde yazılır)."""
    try:
        conn = baglanti_olustur()
        k = df_oku("SELECT tarih, yil, yukleme_tarihi FROM kesintiler", conn)
        avb = df_oku("SELECT DISTINCT tarih FROM avb_ham", conn)
        kpi = df_oku("SELECT DISTINCT tarih FROM kpi_trafik WHERE kpi_2g3g IS NOT NULL OR kpi_lte IS NOT NULL", conn)
        ref = df_oku("SELECT guncelleme_tarihi AS t FROM referans_dosya", conn)
        conn.close()
        k["gun"] = pd.to_datetime(k["tarih"], errors="coerce").dt.strftime("%Y-%m-%d")
        k = k.dropna(subset=["gun"])
        revize_gun, revize_ozet = set(), []
        for yil, g in k.groupby(k["gun"].str[:4]):
            vc = g["yukleme_tarihi"].value_counts()
            if vc.empty or vc.iloc[0] < 50:
                continue
            ts = vc.index[0]
            rg = g[g["yukleme_tarihi"] == ts]
            gunler = set(rg["gun"])
            revize_gun |= gunler
            revize_ozet.append({"yil": int(yil), "bas": min(gunler), "bit": max(gunler), "kayit": int(len(rg)), "yuklendi": ts})
        _sezgisel_ts = {r["yuklendi"] for r in revize_ozet}
        # Yükleme logu varsa (yeni yüklemeler) revize aralığı doğrudan dosyanın Tarih min/max'ından alınır
        try:
            lconn = baglanti_olustur()
            log = df_oku("SELECT kaynak, yil, bas, bit, kayit, zaman FROM veri_yukleme_log ORDER BY id", lconn)
            lconn.close()
        except Exception:
            log = pd.DataFrame(columns=["kaynak", "yil", "bas", "bit", "kayit", "zaman"])
        for _, r in log[log["kaynak"] == "revize"].groupby("yil").tail(1).iterrows():
            y = int(r["yil"])
            revize_ozet = [x for x in revize_ozet if x["yil"] != y]
            revize_ozet.append({"yil": y, "bas": r["bas"], "bit": r["bit"], "kayit": int(r["kayit"] or 0), "yuklendi": r["zaman"], "kaynak": "log"})
            revize_gun |= {d.strftime("%Y-%m-%d") for d in pd.date_range(r["bas"], r["bit"])} & set(k["gun"])
        log_gunluk = set(log[log["kaynak"] == "gunluk"]["bas"].dropna())
        revize_ozet.sort(key=lambda r: r["yil"])
        # günlük data: revize batch'i dışında yazılmış satırların günleri
        rev_ts = {r["yuklendi"] for r in revize_ozet if r.get("kaynak") != "log"} | _sezgisel_ts
        gk = k[~k["yukleme_tarihi"].isin(rev_ts)]
        gunluk_gun = (set(gk["gun"]) | log_gunluk) & set(k["gun"])
        # yıl bazlı kesinti adedi (önceki sistemdeki "yıl detay" bilgisi)
        yil_adet = {str(y): int(n) for y, n in k["gun"].str[:4].value_counts().sort_index().items()}
        kayip_gun = _cluster_kayip_gunleri()
        avb_gun = set(pd.to_datetime(avb["tarih"], errors="coerce").dropna().dt.strftime("%Y-%m-%d"))
        kpi_gun = set(pd.to_datetime(kpi["tarih"], errors="coerce").dropna().dt.strftime("%Y-%m-%d"))
        tum_kesinti_gun = set(k["gun"])
        son_veri = max([max(s) for s in (tum_kesinti_gun, avb_gun, kpi_gun, kayip_gun) if s] or [datetime.now().strftime("%Y-%m-%d")])
        # dönem
        if donem == "son30":
            bit = pd.Timestamp(son_veri)
            gunler = [(bit - pd.Timedelta(days=i)).strftime("%Y-%m-%d") for i in range(29, -1, -1)]
        else:
            donem = donem or son_veri[:7]
            bas = pd.Timestamp(donem + "-01")
            gunler = [d.strftime("%Y-%m-%d") for d in pd.date_range(bas, bas + pd.offsets.MonthEnd(0))]
        kaynaklar = [("Günlük data", gunluk_gun, "#0369A1"), ("Revize", revize_gun, "#2563EB"),
                     ("Cluster kayıp", kayip_gun, "#0F766E"), ("AVB raporu", avb_gun, "#7C3AED"), ("KPI", kpi_gun, "#EA580C")]
        satirlar = [{"ad": ad, "renk": renk, "gunler": [g in s for g in gunler], "son": max(s) if s else None} for ad, s, renk in kaynaklar]
        son_gunluk = max(gunluk_gun) if gunluk_gun else None
        return {
            "gunler": gunler, "satirlar": satirlar, "donem": donem, "son_veri": son_veri,
            "son_gunluk": son_gunluk, "son_gunluk_kayit": int((gk["gun"] == son_gunluk).sum()) if son_gunluk else 0,
            "revize": revize_ozet, "avb_son": max(avb_gun) if avb_gun else None, "kpi_son": max(kpi_gun) if kpi_gun else None,
            "kayip_son": max(kayip_gun) if kayip_gun else None,
            "referans": (ref["t"].iloc[0] if not ref.empty else None),
            "yil_adet": yil_adet, "son_kesinti": max(tum_kesinti_gun) if tum_kesinti_gun else None,
            "toplam_kesinti": int(len(k)), "kesinti_bas": min(tum_kesinti_gun) if tum_kesinti_gun else None,
            "kesinti_bit": max(tum_kesinti_gun) if tum_kesinti_gun else None,
            "aylar": sorted({g[:7] for g in tum_kesinti_gun | avb_gun | kpi_gun}, reverse=True)[:24],
            "hazir": {str(r["yil"]): ({"guncellendi": datetime.fromtimestamp(os.path.getmtime(_revize_hazir_yolu(r["yil"]))).strftime("%Y-%m-%d %H:%M"),
                                        "boyut": os.path.getsize(_revize_hazir_yolu(r["yil"]))} if os.path.exists(_revize_hazir_yolu(r["yil"])) else None)
                      for r in revize_ozet},
        }
    except Exception as e:
        import traceback; traceback.print_exc()
        return {"hata": str(e)}


@app.get("/kpi/ozet-kartlar")
def kpi_ozet_kartlar(bolge: str = BOLGE, teknoloji: str = "2g3g", token_data=Depends(rol_kontrol("goruntuleyen"))):
    """KPI üst kartları (yalnız okuma): yıl medyanı vs referans, hedefi tutan ay (aylık medyan ≥ referans),
    son 30 günde referansın 0,002 pp+ altında kalan gün, aynı dönem yıllık değişim."""
    try:
        bolge = bolge.strip().upper()
        tek = "lte" if teknoloji.lower() == "lte" else "2g3g"
        kol = "kpi_lte" if tek == "lte" else "kpi_2g3g"
        conn = baglanti_olustur()
        df = df_oku(f"SELECT tarih, yil, ay, {kol} AS v FROM kpi_trafik WHERE bolge=? AND {kol} IS NOT NULL", conn, params=[bolge])
        ref = df_oku("SELECT yil, referans_deger FROM kpi_referans WHERE bolge=? AND metrik=?", conn, params=[bolge, tek])
        notlar = df_oku("SELECT DISTINCT tarih FROM kpi_gun_notlar", conn)
        conn.close()
        if df.empty:
            return {"bos": True}
        df["t"] = pd.to_datetime(df["tarih"], errors="coerce")
        df = df.dropna(subset=["t"]).sort_values("t")
        refd = {int(r.yil): float(r.referans_deger) for r in ref.itertuples() if pd.notna(r.referans_deger)}
        yil = int(df["yil"].max())
        son = df["t"].max()
        cy = df[df["yil"] == yil]
        med = float(cy["v"].median())
        aylik = {}
        for y, g in df.groupby("yil"):
            r = refd.get(int(y))
            m = g.groupby("ay")["v"].median()
            aylik[int(y)] = {"tutan": int((m >= r).sum()) if r is not None else None, "ay": int(len(m))}
        s30 = df[df["t"] > son - pd.Timedelta(days=30)]
        r_y = refd.get(yil)
        dusus = s30[s30["v"] < (r_y - 0.002)] if r_y is not None else s30.iloc[0:0]
        notlu = set(pd.to_datetime(notlar["tarih"], errors="coerce").dropna().dt.strftime("%Y-%m-%d"))
        dusus_gun = set(dusus["t"].dt.strftime("%Y-%m-%d"))
        onceki = df[(df["yil"] == yil - 1) & (df["t"] <= son - pd.DateOffset(years=1))]
        onceki_med = float(onceki["v"].median()) if not onceki.empty else None
        return {
            "yil": yil, "son": son.strftime("%Y-%m-%d"), "medyan": round(med, 4), "referans": r_y,
            "aylik": aylik, "dusus_gun": len(dusus_gun), "notlu_dusus": len(dusus_gun & notlu),
            "onceki_medyan": None if onceki_med is None else round(onceki_med, 4),
            "degisim": None if onceki_med is None else round(med - onceki_med, 4),
        }
    except Exception as e:
        import traceback; traceback.print_exc()
        return {"hata": str(e)}


@app.get("/avb/ozet-kartlar")
def avb_ozet_kartlar(token_data=Depends(rol_kontrol("goruntuleyen"))):
    """İstatistik & AVB üst kartları (yalnız okuma): bölgenin son raporundaki aylık final puan ve
    H1/H2 başarısı (2G-3G, LTE) + bir önceki ayın son raporu ile karşılaştırma."""
    try:
        conn = baglanti_olustur()
        df = df_oku("SELECT rapor_tarihi, network, aylik_final_puan, hedef_1_basari, hedef_2_basari FROM bolge_ozet WHERE UPPER(bolge)=?",
                    conn, params=[BOLGE.strip().upper()])
        gun = df_oku("SELECT MAX(tarih) AS t, COUNT(DISTINCT tarih) AS n FROM avb_ham WHERE tarih >= (SELECT SUBSTR(MAX(tarih),1,7) FROM avb_ham)", conn)
        conn.close()
        if df.empty:
            return {"bos": True}
        df["t"] = pd.to_datetime(df["rapor_tarihi"], format="%d-%m-%Y", errors="coerce")
        df = df.dropna(subset=["t"])
        son_t = df["t"].max()
        ay_bas = son_t.replace(day=1)
        # ay içi kümülatif: geçen ayın aynı gününe (veya öncesine) kadarki raporla karşılaştır
        onceki_ay_bas = (ay_bas - pd.Timedelta(days=1)).replace(day=1)
        onceki = df[(df["t"] >= onceki_ay_bas) & (df["t"] < ay_bas) & (df["t"].dt.day <= son_t.day)]
        onceki_t = onceki["t"].max() if not onceki.empty else None
        oa = df[(df["t"] >= onceki_ay_bas) & (df["t"] < ay_bas)]
        ay_son_t = oa["t"].max() if not oa.empty else None
        yz = lambda x: (None if x is None or (isinstance(x, float) and pd.isna(x)) else float(str(x).replace("%", "").replace(",", ".").strip() or "nan"))
        def oku(t, net):
            if t is None: return None
            r = df[(df["t"] == t) & (df["network"].str.upper() == net)]
            if r.empty: return None
            r = r.iloc[0]
            return {"puan": None if pd.isna(r["aylik_final_puan"]) else round(float(r["aylik_final_puan"]), 2),
                    "h1": yz(r["hedef_1_basari"]), "h2": yz(r["hedef_2_basari"])}
        return {"rapor": son_t.strftime("%Y-%m-%d"), "onceki_rapor": onceki_t.strftime("%Y-%m-%d") if onceki_t is not None else None,
                "gun_sayisi": int(gun["n"].iloc[0]) if not gun.empty and gun["n"].iloc[0] is not None else None,
                "g23": oku(son_t, "2G-3G"), "lte": oku(son_t, "LTE"),
                "g23_onceki": oku(onceki_t, "2G-3G"), "lte_onceki": oku(onceki_t, "LTE"),
                "onceki_ay_son": ay_son_t.strftime("%Y-%m-%d") if ay_son_t is not None else None,
                "g23_ay_son": oku(ay_son_t, "2G-3G"), "lte_ay_son": oku(ay_son_t, "LTE")}
    except Exception as e:
        import traceback; traceback.print_exc()
        return {"hata": str(e)}


@app.get("/avb/cluster-ozet")
def avb_cluster_ozet(network: str = "2G-3G", yil: int = None, ay: int = None, ceyrek: int = None,
                     token_data=Depends(rol_kontrol("goruntuleyen"))):
    """Cluster bazlı özet (yalnız okuma). Dönem verilmezse son rapor. Ay: o ayın son raporu.
    Çeyrek: 3 ayın son raporlarındaki cluster puanları toplanır (katsayı çeyreğin son raporundan).
    H1/H2 gün sayıları aynı dönemin Ham_Data'sından sayılır."""
    try:
        bolge = BOLGE.strip().upper()
        conn = baglanti_olustur()
        co = df_oku("SELECT rapor_tarihi, cluster, cluster_katsayisi, toplam_gun, cluster_gerceklesen_puan, hedef_1_basari, hedef_2_basari FROM cluster_ozet WHERE UPPER(bolge)=? AND network=?",
                    conn, params=[bolge, network])
        bo = df_oku("SELECT rapor_tarihi, aylik_final_puan FROM bolge_ozet WHERE UPPER(bolge)=? AND network=?", conn, params=[bolge, network])
        if co.empty:
            conn.close(); return {"bos": True}
        co["t"] = pd.to_datetime(co["rapor_tarihi"], format="%d-%m-%Y", errors="coerce")
        co["vt"] = co["t"] - pd.Timedelta(days=1)          # rapor bir önceki güne kadarki veriyi kapsar
        bo["t"] = pd.to_datetime(bo["rapor_tarihi"], format="%d-%m-%Y", errors="coerce")
        if not yil:
            son = co["t"].max(); yil, ay = int((son - pd.Timedelta(days=1)).year), int((son - pd.Timedelta(days=1)).month)
            ceyrek = None
        aylar = [int(ceyrek) * 3 - 2, int(ceyrek) * 3 - 1, int(ceyrek) * 3] if ceyrek else [int(ay)]
        raporlar = []
        for a in aylar:
            d = co[(co["vt"].dt.year == yil) & (co["vt"].dt.month == a)]
            if not d.empty:
                raporlar.append(d["t"].max())
        if not raporlar:
            conn.close(); return {"bos": True, "yil": yil, "ay": None if ceyrek else ay, "ceyrek": ceyrek}
        sec = co[co["t"].isin(raporlar)].copy()
        bas = f"{yil}-{aylar[0]:02d}-01"
        son_rapor = max(raporlar)
        bit = (son_rapor - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        ham = df_oku("SELECT cluster, traffic_avb, hedef_1, hedef_2 FROM avb_ham WHERE network=? AND UPPER(bolge)=? AND tarih >= ? AND tarih <= ?",
                     conn, params=[network, bolge, bas, bit])
        conn.close()
        yz = lambda x: None if x is None or str(x).strip() in ("", "nan", "None") else float(str(x).replace("%", "").replace(",", "."))
        satir = []
        for cl, g in sec.groupby("cluster"):
            h = ham[ham["cluster"] == cl]
            h1 = int((h["traffic_avb"] >= h["hedef_1"]).sum()) if not h.empty else None
            h2 = int((h["traffic_avb"] >= h["hedef_2"]).sum()) if not h.empty else None
            p = pd.to_numeric(g["cluster_gerceklesen_puan"], errors="coerce")
            p = None if p.isna().all() else round(float(p.sum()), 2)
            ks = g[g["t"] == g["t"].max()]["cluster_katsayisi"]
            k = None if ks.empty or pd.isna(ks.iloc[0]) else int(ks.iloc[0])
            gun = pd.to_numeric(g["toplam_gun"], errors="coerce").sum()
            gun = int(gun) if gun else None
            if len(raporlar) == 1:
                r1 = g.iloc[0]
                h1b, h2b = yz(r1["hedef_1_basari"]), yz(r1["hedef_2_basari"])
            else:
                h1b = round(h1 / gun * 100) if h1 is not None and gun else None
                h2b = round(h2 / gun * 100) if h2 is not None and gun else None
            satir.append({"cluster": cl, "katsayi": k, "gun": gun, "h1_gun": h1, "h2_gun": h2, "puan": p,
                          "agirlikli": None if p is None or k is None else round(p * k, 2), "h1_basari": h1b, "h2_basari": h2b})
        satir.sort(key=lambda x: x["cluster"])
        fin = pd.to_numeric(bo[bo["t"].isin(raporlar)]["aylik_final_puan"], errors="coerce").dropna()
        return {"rapor": son_rapor.strftime("%Y-%m-%d"), "network": network, "satirlar": satir, "yil": yil,
                "ay": None if ceyrek else ay, "ceyrek": ceyrek, "ay_sayisi": len(raporlar),
                "toplam_katsayi": sum(x["katsayi"] or 0 for x in satir),
                "toplam_agirlikli": round(sum(x["agirlikli"] or 0 for x in satir), 2),
                "aylik_final": None if fin.empty else round(float(fin.sum()), 2)}
    except Exception as e:
        import traceback; traceback.print_exc()
        return {"hata": str(e)}


@app.get("/dashboard/il-karsilastirma")
def dashboard_il_karsilastirma(yil: int = None, token_data=Depends(rol_kontrol("goruntuleyen"))):
    """İl karşılaştırma (yalnız okuma): seçili yılın kesinti sayısı ile önceki yılın AYNI DÖNEMİ
    (seçili yılın son kesinti gününe kadar, 1 Ocak'tan) il bazında."""
    try:
        yil = yil if yil is not None else _guncel_yil()
        conn = baglanti_olustur()
        df = df_oku("SELECT il, tarih, yil, site_id, kesinti_sure_saat FROM kesintiler WHERE yil IN (?, ?)", conn, params=(yil, yil - 1))
        conn.close()
        df["t"] = pd.to_datetime(df["tarih"], errors="coerce")
        df["il"] = df["il"].fillna("").astype(str).str.strip()
        df = df[df["il"] != ""]
        bu = df[df["yil"] == yil]
        if bu.empty:
            return {"yil": yil, "iller": []}
        son = bu["t"].max()
        esik = son - pd.DateOffset(years=1)
        once = df[(df["yil"] == yil - 1) & (df["t"] <= esik)]
        b = bu.groupby("il").size(); o = once.groupby("il").size()
        iller = []
        for il in sorted(set(b.index) | set(o.index)):
            n, p = int(b.get(il, 0)), int(o.get(il, 0))
            iller.append({"il": il, "bu": n, "onceki": p, "degisim": None if not p else round((n - p) / p * 100, 1)})
        iller.sort(key=lambda r: -r["bu"])
        return {"yil": yil, "son": son.strftime("%Y-%m-%d"), "onceki_son": esik.strftime("%Y-%m-%d"), "iller": iller}
    except Exception as e:
        import traceback; traceback.print_exc()
        return {"hata": str(e)}


from fastapi.staticfiles import StaticFiles

if os.path.isdir("static"):  # Docker imajında React build buraya kopyalanır
    app.mount("/", StaticFiles(directory="static", html=True), name="static")
