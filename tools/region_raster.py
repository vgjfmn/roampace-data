#!/usr/bin/env python3
"""產生 build_regions 用的分區圖：region_raster.py <natural-earth admin1.geojson> <來源名稱> <raster.bin> <names.json>
來源名稱 = japan/germany/…，美國為 us-northeast/us-midwest/us-west/us-south。"""
import json, re, struct, sys, unicodedata
import numpy as np, cv2
from scipy import ndimage
from region_defs import *
FIX = {'巴登－符腾堡': '巴登-符騰堡', '缅因州': '緬因州', '印第安纳州': '印第安納州', '內布拉斯加州': '內布拉斯加州'}
SIMP = {'巴登-符騰堡': '巴登-符腾堡', '緬因州': '缅因州', '印第安納州': '印第安纳州', '內布拉斯加州': '内布拉斯加州'}
RES = 0.02; GROW = 2   # 邊界往外多收 2 格（約 4 公里），跨區的短路線才接得起來

def slug(s): return re.sub(r'[^a-z]+', '-', unicodedata.normalize('NFKD', s.replace('ß', 'ss')).encode('ascii', 'ignore').decode().lower()).strip('-')

def main(ne, src, out, names_out):
    country = 'usa' if src in US_PARTS else src
    iso = COUNTRY[country][0]
    F = [f for f in json.load(open(ne))['features'] if f['properties']['iso_a2'] == iso]
    regs = {}
    if country in MANUAL:
        for rid, t in MANUAL[country].items():
            want = set(t[5]); fs = []
            for f in F:
                p = f['properties']
                if want & {p['name'], p.get('region'), p.get('geonunit') if country == 'uk' else None}: fs.append(f)
            assert fs, rid
            n = dict(zip(['en', 'zh-Hant', 'zh-Hans', 'ja', 'ko'], t[:5])); regs[rid] = (n, fs)
        used = [id(f) for _, fs in regs.values() for f in fs]; assert len(used) == len(set(used)), 'overlap'
        left = [f['properties']['name'] for f in F if id(f) not in set(used)]; print('unassigned:', left)
    else:
        for f in F:
            p = f['properties']
            if src in US_PARTS and p['region'] != US_PARTS[src]: continue
            rid = slug(p['name_en'] or p['name'])
            if p['name'] == 'District of Columbia': dc = f; continue   # 併入馬里蘭
            n = {l: p.get(k) for l, k in zip(LANGS, ['name_en', 'name_zht', 'name_zh', 'name_ja', 'name_ko', 'name_de', 'name_fr', 'name_es', '-', 'name_vi', 'name_pt', 'name_id']) if p.get(k)}
            n = {l: FIX.get(v, v).replace('－', '-') for l, v in n.items()}
            if 'zh-Hans' in n: n['zh-Hans'] = SIMP.get(n['zh-Hans'], n['zh-Hans'])
            regs[rid] = (n, [f])
        if src == 'us-south': regs['maryland'][1].append(dc)
    ids = list(regs)
    def rings(f):
        g = f['geometry']; ps = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        for poly in ps:
            for k, r in enumerate(poly):
                a = np.array([[x, y] for x, y, *_ in r])
                if iso == 'US' and a[:, 0].mean() > 0: continue
                yield k, a
    al = np.concatenate([a for rid in ids for f in regs[rid][1] for k, a in rings(f)])
    x0, y0 = np.floor(al.min(0)) - 1; x1, y1 = np.ceil(al.max(0)) + 1
    w, h = int(round((x1 - x0) / RES)), int(round((y1 - y0) / RES))
    lab = np.zeros((h, w), np.uint8)
    for i, rid in enumerate(ids):
        for f in regs[rid][1]:
            for k, a in rings(f):
                pts = np.round((a - [x0, y0]) / RES - .5).astype(np.int32)
                if k == 0: cv2.fillPoly(lab, [pts], i + 1)
    ind = ndimage.distance_transform_edt(lab == 0, return_distances=False, return_indices=True)
    lab = lab[tuple(ind)]; del ind
    np.savez_compressed(out + '.npz', lab=lab, y0=y0, x0=x0, ids=ids)   # 每格屬於哪一區，發布時做涵蓋圖
    mask = np.zeros((h, w), '<u8'); ker = np.ones((2 * GROW + 1,) * 2, np.uint8)
    for i in range(len(ids)): mask |= cv2.dilate((lab == i + 1).astype(np.uint8), ker).astype('<u8') << np.uint64(i)
    with open(out, 'wb') as f:
        f.write(struct.pack('<3d3i', y0, x0, RES, w, h, len(ids))); f.write(mask.tobytes()); f.write(''.join(r + '\n' for r in ids).encode())
    json.dump({r: regs[r][0] for r in ids}, open(names_out, 'w'), ensure_ascii=False, indent=0)
    print(src, len(ids), w, h)

main(*sys.argv[1:])
