#!/usr/bin/env python3
"""Split each built road graph (.rpg.xz) into parts for GitHub and write regions.json.

    publish_regions.py <v2 dir> <repo dir>
"""
import base64, hashlib, json, os, struct, sys
import numpy as np

NAMES = {
    'taiwan': ['Taiwan', '台灣', '台湾', '台湾', '대만', 'Taiwan', 'Taïwan', 'Taiwán', 'ไต้หวัน', 'Đài Loan', 'Taiwan', 'Taiwan'],
    'singapore': ['Singapore', '新加坡', '新加坡', 'シンガポール', '싱가포르', 'Singapur', 'Singapour', 'Singapur', 'สิงคโปร์', 'Singapore', 'Singapura', 'Singapura'],
    'malaysia': ['Malaysia', '馬來西亞', '马来西亚', 'マレーシア', '말레이시아', 'Malaysia', 'Malaisie', 'Malasia', 'มาเลเซีย', 'Malaysia', 'Malásia', 'Malaysia'],
    'thailand': ['Thailand', '泰國', '泰国', 'タイ', '태국', 'Thailand', 'Thaïlande', 'Tailandia', 'ไทย', 'Thái Lan', 'Tailândia', 'Thailand'],
    'vietnam': ['Vietnam', '越南', '越南', 'ベトナム', '베트남', 'Vietnam', 'Viêt Nam', 'Vietnam', 'เวียดนาม', 'Việt Nam', 'Vietnã', 'Vietnam'],
    'portugal': ['Portugal', '葡萄牙', '葡萄牙', 'ポルトガル', '포르투갈', 'Portugal', 'Portugal', 'Portugal', 'โปรตุเกส', 'Bồ Đào Nha', 'Portugal', 'Portugal'],
    'philippines': ['Philippines', '菲律賓', '菲律宾', 'フィリピン', '필리핀', 'Philippinen', 'Philippines', 'Filipinas', 'ฟิลิปปินส์', 'Philippines', 'Filipinas', 'Filipina'],
}
LANGS = ['en', 'zh-Hant', 'zh-Hans', 'ja', 'ko', 'de', 'fr', 'es', 'th', 'vi', 'pt', 'id']
PART = 40 * 1024 * 1024
RES = 0.1  # coverage grid, degrees
VERSION = '2026-12-22'


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


def coverage(rpg):
    with open(rpg, 'rb') as f:
        head = f.read(56)
        h = struct.unpack('<12i', head[4:52])
        n = h[1]
        f.seek(52)
        lat = np.frombuffer(f.read(n * 4), dtype='<i4') / 1e6
        lng = np.frombuffer(f.read(n * 4), dtype='<i4') / 1e6
    lat0 = np.floor(lat.min() / RES) * RES; lng0 = np.floor(lng.min() / RES) * RES
    w = int((lng.max() - lng0) / RES) + 1; hgt = int((lat.max() - lat0) / RES) + 1
    bits = np.zeros(w * hgt, dtype=bool)
    bits[((lat - lat0) / RES).astype(int) * w + ((lng - lng0) / RES).astype(int)] = True
    return h, {'res': RES, 'lat0': round(float(lat0), 4), 'lng0': round(float(lng0), 4), 'w': w, 'h': hgt,
               'bits': base64.b64encode(np.packbits(bits, bitorder='little').tobytes()).decode()}


def main(src, repo):
    regions = []
    for rid in NAMES:
        rpg = os.path.join(src, f'{rid}.rpg'); xz = rpg + '.xz'
        if not os.path.exists(xz):
            print('skip', rid); continue
        h, cov = coverage(rpg)
        d = os.path.join(repo, rid); os.makedirs(d, exist_ok=True)
        for old in os.listdir(d):
            os.remove(os.path.join(d, old))
        parts = []
        with open(xz, 'rb') as f:
            k = 0
            while True:
                chunk = f.read(PART)
                if not chunk: break
                name = f'{rid}.rpg.xz.{k:02d}'
                with open(os.path.join(d, name), 'wb') as o: o.write(chunk)
                parts.append({'file': f'{rid}/{name}', 'size': len(chunk), 'sha256': hashlib.sha256(chunk).hexdigest()})
                k += 1
        regions.append({'id': rid, 'version': VERSION, 'name': dict(zip(LANGS, NAMES[rid])),
                        'bbox': [h[4] / 1e6, h[5] / 1e6, h[6] / 1e6, h[7] / 1e6],
                        'coverage': cov, 'size': os.path.getsize(rpg), 'sha256': sha(rpg),
                        'packedSize': os.path.getsize(xz), 'format': 'xz', 'parts': parts})
        print(f'{rid}: {os.path.getsize(xz)/1048576:.1f} MB in {len(parts)} parts')
    with open(os.path.join(repo, 'regions.json'), 'w') as f:
        json.dump({'format': 2, 'regions': regions}, f, ensure_ascii=False, indent=1)
    rows = '\n'.join(f"| {r['name']['en']} | {r['version']} | {r['packedSize']/1048576:.0f} MB ({r['size']/1048576:.0f} MB unpacked) | `{r['id']}/` |" for r in regions)
    readme = f'''# RoamPace road data

Offline road graphs used by the RoamPace (隨心漫步) Android app for "follow roads" route planning.
Routes are calculated on the phone; this repository only hosts the data files.

| Region | Data date | Download size | Folder |
| --- | --- | --- | --- |
{rows}

`regions.json` lists every region with its bounding box, a 0.1° coverage map, file parts and SHA-256 checksums.
The parts are one split xz file: join them in order, then `xz -d` to get the `.rpg` graph.

`tools/build_roads.py` rebuilds a graph from an OpenStreetMap `.osm.pbf` extract
(`pip install osmium numpy scipy`); `tools/publish_regions.py` splits and indexes it.

## License and attribution

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
available under the [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
The `.rpg` files are a derived database and are distributed under the same ODbL terms.
'''
    open(os.path.join(repo, 'README.md'), 'w').write(readme)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
