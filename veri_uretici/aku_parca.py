"""Yapay akü parça tanımları (KVKK uyumlu).
Gerçek dosyadaki parça tanımı yazım biçimleri (48V lityum modül, 12V VLA blok, farklı yazım şekilleri)
taklit edilir; marka ve üretici kodları uydurmadır, gerçek ürün/saha bilgisi içermez.
Saha bazında deterministiktir (aynı saha -> aynı tanım), ana üretecin rastgele akışını etkilemez.
"""
import random

MARKALAR = ['VOLTAMAR', 'ENERSET', 'KUTUPGÜÇ', 'LITONA', 'NOVASEL', 'AKUTEK']

# (şablon, Ah, ağırlık)  — {m}: marka, {k}: uydurma üretici kodu
LITYUM = [
    ('{m} Lityum Akü 48V 100Ah - LT48100', 100, 30),
    ('{m} 48V 100 AH Lityum Akü', 100, 20),
    ('Lityum Batarya Modülü 48V 100Ah - EM-48100{k}', 100, 15),
    ('Telekomünikasyon Bataryası 48V 100Ah', 100, 10),
    ('Lityum Batarya Modülü 48V 75Ah - EM-4875{k}', 75, 12),
    ('48V 80AH {m} LI-ION AKU', 80, 8),
    ('{m} 48V 50Ah Lityum Modül', 50, 5),
]
VLA = [
    ('12V150AH AKU {m} (ÜRETİCİ KODU: 6-GX-150-GEL)', 150, 25),
    ('12V150AH AKU {m}', 150, 20),
    ('{m} 150AH FX12-150', 150, 10),
    ('AKU 12V 100Ah UZUN TIP', 100, 12),
    ('AKU 12V 100Ah KISA TIP', 100, 10),
    ('12V100AH {m} Kısa Tip Aku', 100, 13),
    ('{m} AKU 12 V 110 AH', 110, 10),
]


def _sec(rnd, liste):
    sablon, ah, _ = rnd.choices(liste, weights=[x[2] for x in liste])[0]
    return sablon.format(m=rnd.choice(MARKALAR), k=rnd.choice(['A1', 'B1', 'B3', 'C2'])), ah


def parca_tanimlari(sid, tip, adet):
    """Sahanın akü satırları için parça tanımı listesi (adet uzunluğunda).
    Lityum: genelde tüm modüller aynı model. VLA: 4 blok = 1 set (48V); 24 blokluk sahada
    iki farklı dönemde kurulmuş iki ayrı model olabilir."""
    if not tip or not adet:
        return []
    rnd = random.Random(f'aku-parca-{sid}')
    if tip == 'Lityum':
        ilk = _sec(rnd, LITYUM)[0]
        return [ilk if i == 0 or rnd.random() > 0.15 else _sec(rnd, LITYUM)[0] for i in range(adet)]
    a = _sec(rnd, VLA)[0]
    b = _sec(rnd, VLA)[0] if adet > 12 and rnd.random() < 0.35 else a
    yarim = adet // 2
    return [a] * yarim + [b] * (adet - yarim)
