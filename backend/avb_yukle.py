# avb_yukle.py - AVB Raporu excelini (Bölge_Bazlı_Özet, Cluster_Bazlı_Özet, Ham_Data
# sheetleri) okuyup avb_ham, bolge_ozet, cluster_ozet tablolarına yazar.
import pandas as pd
from datetime import datetime
from veritabani import baglanti_olustur


def baglanti():
    return baglanti_olustur()


def _rapor_tarihi_kaydir(deger):
    """
    Bölge_Bazlı_Özet / Cluster_Bazlı_Özet sheetlerindeki RAPOR_TARIHI, raporun
    sistemden ÇEKİLDİĞİ günü taşır; asıl veri bir gün öncesine (kapanış gününe)
    aittir. Örn. Haziran AVB dosyasında RAPOR_TARIHI='01-07-2026' yazar ama bu
    aslında Haziran'ın (30'unun) kapanışıdır — Temmuz'a değil Haziran'a ait
    sayılmalı. Bu yüzden saklanırken 1 gün geri kaydırılır.
    """
    from datetime import timedelta
    if isinstance(deger, str):
        dt = datetime.strptime(deger.strip(), '%d-%m-%Y')
    else:
        dt = pd.to_datetime(deger).to_pydatetime()
    return (dt - timedelta(days=1)).strftime('%d-%m-%Y')


def _ayni_ay_eski_kayitlari_sil(c, tablo, anahtar_kolon, anahtar_deger, network, rapor_tarihi):
    """
    Aynı ay/yıl için önceden kaydedilmiş, farklı günlü (ör. ayın 22'si) bir
    rapor_tarihi varsa siler. Böylece ay içinde tekrar yüklenen (ör. ayın 30'u)
    bir rapor, o ay için yeni bir satır/kolon açmak yerine var olan tek kaydın
    üzerine işlenir.
    """
    ay, yil = rapor_tarihi[3:5], rapor_tarihi[6:10]
    c.execute(f"""
        DELETE FROM {tablo}
        WHERE {anahtar_kolon}=? AND network=? AND rapor_tarihi != ?
          AND substr(rapor_tarihi, 4, 2) = ? AND substr(rapor_tarihi, 7, 4) = ?
    """, (anahtar_deger, network, rapor_tarihi, ay, yil))


def avb_dosya_yukle(dosya_yolu: str) -> dict:
    """
    AVB Raporu excelini okur, 3 sheeti ilgili tablolara UPSERT eder:
    Ham_Data -> avb_ham, Bölge_Bazlı_Özet -> bolge_ozet, Cluster_Bazlı_Özet -> cluster_ozet.
    """
    simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    conn = baglanti()
    c = conn.cursor()

    ham_eklenen = ham_atlanan = 0
    bolge_eklenen = bolge_atlanan = 0
    cluster_eklenen = cluster_atlanan = 0

    # --- Ham_Data -> avb_ham ---
    try:
        df_ham = pd.read_excel(dosya_yolu, sheet_name='Ham_Data')
        df_ham.columns = [str(k).strip() for k in df_ham.columns]
        # Tüm satırlar önce listeye alınır, sonra tek executemany (paketli) ile
        # yazılır. Satır satır INSERT uzak DB'de yıllık dosyada (~19 bin satır)
        # Cloud Run istek süresini aşıp "upstream request timeout" veriyordu.
        satirlar = {}
        for _, r in df_ham.iterrows():
            try:
                tarih = str(r.get('TARİH'))[:10]
                ay = int(r.get('AY')) if pd.notna(r.get('AY')) else None
                bolge = str(r.get('BOLGE', '')).strip()
                cluster = str(r.get('Cluster', '')).strip()
                network = str(r.get('NETWORK', '')).strip()
                def _f(v):
                    return None if pd.isna(v) else float(v)
                satirlar[(tarih, cluster, network)] = (
                    tarih, ay, bolge, cluster, network,
                    _f(r.get('TRAFFIC_AVB')), _f(r.get('HEDEF_1')), _f(r.get('HEDEF_2')),
                    _f(r.get('GUNLUK_KAZANILAN_PUAN')), simdi
                )
            except Exception as e:
                print(f"   Ham_Data satır hatası: {e}")
                ham_atlanan += 1
        if satirlar:
            c.executemany("""
                INSERT INTO avb_ham
                (tarih, ay, bolge, cluster, network, traffic_avb, hedef_1, hedef_2,
                 gunluk_kazanilan_puan, yukleme_tarihi)
                VALUES (?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(tarih, cluster, network) DO UPDATE SET
                    ay=excluded.ay, bolge=excluded.bolge,
                    traffic_avb=excluded.traffic_avb, hedef_1=excluded.hedef_1,
                    hedef_2=excluded.hedef_2, gunluk_kazanilan_puan=excluded.gunluk_kazanilan_puan,
                    yukleme_tarihi=excluded.yukleme_tarihi
            """, list(satirlar.values()))
            ham_eklenen += len(satirlar)
    except Exception as e:
        print(f"Ham_Data sheeti okunamadı: {e}")

    # --- Bölge_Bazlı_Özet -> bolge_ozet ---
    try:
        df_bolge = pd.read_excel(dosya_yolu, sheet_name='Bölge_Bazlı_Özet')
        df_bolge.columns = [str(k).strip() for k in df_bolge.columns]
        for _, r in df_bolge.iterrows():
            try:
                rapor_tarihi = _rapor_tarihi_kaydir(r.get('RAPOR_TARIHI'))
                bolge = str(r.get('BOLGE', '')).strip()
                network = str(r.get('NETWORK', '')).strip()
                _ayni_ay_eski_kayitlari_sil(c, 'bolge_ozet', 'bolge', bolge, network, rapor_tarihi)
                c.execute("""
                    INSERT INTO bolge_ozet
                    (rapor_tarihi, bolge, network, toplam_cluster_sayisi, aylik_final_puan,
                     hedef_1_basari, hedef_2_basari, yukleme_tarihi)
                    VALUES (?,?,?,?,?,?,?,?)
                    ON CONFLICT(rapor_tarihi, bolge, network) DO UPDATE SET
                        toplam_cluster_sayisi=excluded.toplam_cluster_sayisi,
                        aylik_final_puan=excluded.aylik_final_puan,
                        hedef_1_basari=excluded.hedef_1_basari,
                        hedef_2_basari=excluded.hedef_2_basari,
                        yukleme_tarihi=excluded.yukleme_tarihi
                """, (
                    rapor_tarihi, bolge, network,
                    int(r.get('Toplam_Cluster_Sayısı')) if pd.notna(r.get('Toplam_Cluster_Sayısı')) else None,
                    r.get('Aylık_Final_Puan'),
                    str(r.get('Hedef_1 Başarı %', '')), str(r.get('Hedef_2 Başarı %', '')),
                    simdi
                ))
                bolge_eklenen += 1
            except Exception as e:
                print(f"   Bölge_Bazlı_Özet satır hatası: {e}")
                bolge_atlanan += 1
    except Exception as e:
        print(f"Bölge_Bazlı_Özet sheeti okunamadı: {e}")

    # --- Cluster_Bazlı_Özet -> cluster_ozet ---
    try:
        df_cluster = pd.read_excel(dosya_yolu, sheet_name='Cluster_Bazlı_Özet')
        df_cluster.columns = [str(k).strip() for k in df_cluster.columns]
        for _, r in df_cluster.iterrows():
            try:
                rapor_tarihi = _rapor_tarihi_kaydir(r.get('RAPOR_TARIHI'))
                cluster = str(r.get('Cluster', '')).strip()
                network = str(r.get('NETWORK', '')).strip()
                _ayni_ay_eski_kayitlari_sil(c, 'cluster_ozet', 'cluster', cluster, network, rapor_tarihi)
                c.execute("""
                    INSERT INTO cluster_ozet
                    (rapor_tarihi, bolge, cluster, network, cluster_katsayisi, toplam_gun,
                     cluster_gerceklesen_puan, hedef_1_basari, hedef_2_basari, yukleme_tarihi)
                    VALUES (?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(rapor_tarihi, cluster, network) DO UPDATE SET
                        bolge=excluded.bolge, cluster_katsayisi=excluded.cluster_katsayisi,
                        toplam_gun=excluded.toplam_gun,
                        cluster_gerceklesen_puan=excluded.cluster_gerceklesen_puan,
                        hedef_1_basari=excluded.hedef_1_basari,
                        hedef_2_basari=excluded.hedef_2_basari,
                        yukleme_tarihi=excluded.yukleme_tarihi
                """, (
                    rapor_tarihi, str(r.get('BOLGE', '')).strip(), cluster, network,
                    int(r.get('Cluster_Katsayısı')) if pd.notna(r.get('Cluster_Katsayısı')) else None,
                    int(r.get('Toplam_Gün')) if pd.notna(r.get('Toplam_Gün')) else None,
                    r.get('Cluster_Gerçekleşen_Puan'),
                    str(r.get('Hedef_1 Başarı %', '')), str(r.get('Hedef_2 Başarı %', '')),
                    simdi
                ))
                cluster_eklenen += 1
            except Exception as e:
                print(f"   Cluster_Bazlı_Özet satır hatası: {e}")
                cluster_atlanan += 1
    except Exception as e:
        print(f"Cluster_Bazlı_Özet sheeti okunamadı: {e}")

    conn.commit()
    conn.close()

    return {
        "ham_eklenen": ham_eklenen, "ham_atlanan": ham_atlanan,
        "bolge_eklenen": bolge_eklenen, "bolge_atlanan": bolge_atlanan,
        "cluster_eklenen": cluster_eklenen, "cluster_atlanan": cluster_atlanan,
    }