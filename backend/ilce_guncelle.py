import sys
sys.path.insert(0, '.')
from veritabani import baglanti_olustur
from excel_motor import saha_bilgileri_sozluk_oku, cluster_dagilim_sozluk_oku, cluster_hesapla

REFERANS = 'data/referans/referans.xlsx'

from config import (ILLER, COKLU_CLUSTER_IL, COKLU_CLUSTER_ILCELERI_1,
                    COKLU_CLUSTER_1, COKLU_CLUSTER_2)

IL_MAP = {il: il for il in ILLER}


def _cluster_dagilim_bos_doldur(c):
    """
    ilce_guncelle_referanstan()'daki ana güncelleme döngüsünden sonra, cluster
    kolonu dolu ama cluster_dagilimi HALA BOŞ kalan satırları doldurur (ör. site_id
    referans.xlsx'teki SAHA BİLGİLERİ sheetinde artık yoksa, ana döngü o satıra hiç
    dokunmaz ve eski boş değer donuk kalır). Dolu olan cluster_dagilimi değerlerine
    dokunmaz. Kural:
      cluster = '<İL> Merkez' (tek cluster'lı iller)
        -> cluster_dagilimi = cluster (aynı değer)
      cluster = '<COKLU_CLUSTER_IL> Merkez'
        -> ilce COKLU_CLUSTER_ILCELERI_1 içindeyse COKLU_CLUSTER_1, değilse COKLU_CLUSTER_2
    """
    c.execute("""
        SELECT id, cluster, ilce FROM kesintiler
        WHERE (cluster_dagilimi IS NULL OR TRIM(cluster_dagilimi) = '')
          AND cluster IS NOT NULL AND TRIM(cluster) <> ''
    """)
    satirlar = c.fetchall()

    doldurulan = 0
    for satir in satirlar:
        rid, cluster, ilce = satir['id'], satir['cluster'], satir['ilce']
        cluster_s = str(cluster).strip()
        ilce_s = str(ilce or '').strip()

        if cluster_s == f'{COKLU_CLUSTER_IL} Merkez':
            yeni_dagilim = COKLU_CLUSTER_1 if ilce_s in COKLU_CLUSTER_ILCELERI_1 else COKLU_CLUSTER_2
        elif cluster_s in {f'{il} Merkez' for il in ILLER}:
            yeni_dagilim = cluster_s
        else:
            continue

        c.execute("UPDATE kesintiler SET cluster_dagilimi=? WHERE id=?", (yeni_dagilim, rid))
        doldurulan += 1

    return doldurulan


def ilce_guncelle_referanstan():
    """
    Referans dosyasındaki SAHA BİLGİLERİ + CLUSTER DAĞILIM sheetlerinden DB'deki TÜM
    kayıtların il/ilçe/cluster/cluster_dagilimi alanlarını günceller.
    cluster/cluster_dagilimi de buraya eklendi (önceden sadece il/ilce güncelleniyordu) -
    aksi halde bir saha upload anında yanlış/eksik referans bilgisiyle işlenmişse (ör.
    SAHA BİLGİLERİ'nde o sırada yoksa) cluster kalıcı olarak yanlış kalıyordu; referans
    sonradan düzeltilse bile sadece il/ilce senkronlanıp cluster eski (yanlış) haliyle
    donuk kalıyordu.
    """
    try:
        saha_bilgileri = saha_bilgileri_sozluk_oku(REFERANS)
        try:
            cluster_dagilim_sozluk = cluster_dagilim_sozluk_oku(REFERANS)
        except Exception:
            cluster_dagilim_sozluk = {}
        conn = baglanti_olustur()
        c = conn.cursor()
        guncellenen = 0
        for site_id, (il, ilce) in saha_bilgileri.items():
            il_norm = IL_MAP.get(il, il.upper())
            cluster, cluster_dagilimi = cluster_hesapla(il, ilce, cluster_dagilim_sozluk)
            c.execute(
                "UPDATE kesintiler SET il=?, ilce=?, cluster=?, cluster_dagilimi=? WHERE site_id=?",
                (il_norm, ilce, cluster, cluster_dagilimi, site_id)
            )
            guncellenen += c.rowcount

        # Ana döngü sadece referans.xlsx'te (SAHA BİLGİLERİ) bulunan site_id'leri günceller.
        # Orada artık yer almayan ama DB'de cluster_dagilimi'si boş kalmış satırlar için
        # sadece BOŞ olanlar, kendi cluster/ilce bilgisine göre (dolu olanlara dokunmadan) doldurulur.
        doldurulan = _cluster_dagilim_bos_doldur(c)

        conn.commit()
        conn.close()
        print(f"Il/ilce/cluster guncellendi: {guncellenen} satir, bos cluster_dagilimi dolduruldu: {doldurulan} satir")
        return guncellenen
    except Exception as e:
        print(f"Il/ilce guncelleme hatasi: {e}")
        return 0


if __name__ == '__main__':
    ilce_guncelle_referanstan()