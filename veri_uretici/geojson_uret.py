"""Şematik (gerçek olmayan) il/ilçe sınırları üretir: 4 il yan yana, ilçeler hücre birleşimi."""
import json, random
from shapely.geometry import Polygon, mapping
from shapely.ops import unary_union
random.seed(7)
LON0, LAT0, CW, CH = 31.0, 39.5, 0.30, 0.45   # hücre genişlik/yükseklik (derece)
NX, NY = 16, 2                                # 4 il x 4 hücre, 2 satır
SUB = 6                                       # kenar başına ara nokta

def nokta(i, j):
    jx = 0 if i in (0, NX) else random.Random(i * 1000 + j).uniform(-0.06, 0.06)
    jy = 0 if j in (0, NY) else random.Random(j * 7777 + i).uniform(-0.08, 0.08)
    return (LON0 + i * CW + jx, LAT0 + j * CH + jy)

def kenar(a, b):
    """a->b kenarı, ortak kenarlar her iki hücrede aynı olsun diye anahtarlı gürültü."""
    key = tuple(sorted([a, b])); r = random.Random(hash(key) & 0xffffffff)
    pa, pb = nokta(*key[0]), nokta(*key[1])
    pts = [pa]
    for k in range(1, SUB):
        t = k / SUB
        x = pa[0] + (pb[0] - pa[0]) * t; y = pa[1] + (pb[1] - pa[1]) * t
        sinir = (key[0][0] == key[1][0] and key[0][0] in (0, NX)) or (key[0][1] == key[1][1] and key[0][1] in (0, NY))
        d = 0 if sinir else r.uniform(-0.025, 0.025)
        if key[0][0] == key[1][0]: x += d
        else: y += d
        pts.append((x, y))
    pts.append(pb)
    return pts if (a, b) == key else pts[::-1]

def hucre(i, j):
    c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
    pts = []
    for k in range(4):
        pts += kenar(c[k], c[(k + 1) % 4])[:-1]
    return Polygon(pts)

ILCE_HUCRE = {  # il -> ilçe -> [(i,j)] (il içi yerel x 0..3)
    'İL-A': {'A-Merkez': [(0, 0), (1, 0)], 'A-Kuzey': [(0, 1), (1, 1)], 'A-Güney': [(2, 0)], 'A-Ova': [(2, 1)], 'A-Sahil': [(3, 0), (3, 1)]},
    'İL-B': {'B-Merkez': [(0, 0), (1, 0), (0, 1)], 'B-Liman': [(1, 1), (2, 1), (3, 1)], 'B-Yayla': [(2, 0), (3, 0)]},
    'İL-C': {'C-Merkez': [(0, 1), (1, 1), (1, 0)], 'C-Vadi': [(0, 0)], 'C-Dağ': [(2, 0), (3, 0), (2, 1), (3, 1)]},
    'İL-D': {'D-Merkez': [(0, 0), (0, 1), (1, 0), (1, 1)], 'D-Göl': [(2, 0), (3, 0), (2, 1), (3, 1)]},
}
il_f, ilce_f, etiket = [], [], []
for n, (il, ilceler) in enumerate(ILCE_HUCRE.items()):
    parcalar = []
    for ilce, hucreler in ilceler.items():
        g = unary_union([hucre(n * 4 + x, y) for x, y in hucreler]).simplify(0.0005)
        parcalar.append(g)
        ilce_f.append({"type": "Feature", "properties": {"il": il, "ilce": ilce}, "geometry": mapping(g)})
    g = unary_union(parcalar).simplify(0.0005)
    il_f.append({"type": "Feature", "properties": {"name": il, "il": il, "cluster": f"{il} Merkez", "ad": il}, "geometry": mapping(g)})
    c = g.centroid; etiket.append((il, round(c.y, 2), round(c.x, 2)))
arka = Polygon([(LON0 - 0.8, LAT0 - 0.5), (LON0 + NX * CW + 0.8, LAT0 - 0.5), (LON0 + NX * CW + 0.8, LAT0 + NY * CH + 0.5), (LON0 - 0.8, LAT0 + NY * CH + 0.5)])

def yaz(dosya, ad, fc, aciklama):
    js = json.loads(json.dumps(fc), parse_float=lambda v: round(float(v), 4))
    open(dosya, 'w', encoding='utf-8').write(f"// {aciklama}\nconst {ad} = {json.dumps(js, ensure_ascii=False, separators=(',', ':'))};\n\nexport default {ad};\n")

yaz('ilGeoJSON.js', 'IL_GEOJSON', {"type": "FeatureCollection", "features": il_f},
    "ŞEMATİK il sınırları (gerçek coğrafya değildir) - veri_uretici/geojson_uret.py ile üretilmiştir.")
yaz('ilceGeoJSON.js', 'ILCE_GEOJSON', {"type": "FeatureCollection", "features": ilce_f},
    "ŞEMATİK ilçe sınırları (gerçek coğrafya değildir) - veri_uretici/geojson_uret.py ile üretilmiştir.")
yaz('turkiyeArkaplanGeoJSON.js', 'TURKIYE_ARKAPLAN_GEOJSON',
    {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"ad": "BOLGE-1 çevresi"}, "geometry": mapping(arka)}]},
    "ŞEMATİK bölge arka planı (gerçek coğrafya değildir).")
print(etiket)
