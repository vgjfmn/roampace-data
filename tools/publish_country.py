#!/usr/bin/env python3
"""把一個大國的 .rpk.xz 切片放進該國分支的資料夾，並輸出清單片段。
    publish_country.py <country> <osm 工作資料夾> <分支資料夾> <manifest.json>"""
import base64, glob, hashlib, json, lzma, os, shutil, struct, sys
import numpy as np
from scipy import ndimage
from region_defs import LANGS, COUNTRY, US_PARTS
PART = 40 * 1024 * 1024; VERSION = '2026-12-25'; RAW = 'https://raw.githubusercontent.com/vgjfmn/roampace-data/%s/'

def varints(b, count):
    """讀出前 count 個 varint（向量化）。"""
    a = np.frombuffer(b, np.uint8, min(len(b), count * 5)); end = np.nonzero(a < 128)[0][:count]
    st = np.concatenate([[0], end[:-1] + 1]); ln = end - st + 1; r = np.zeros(count, np.int64)
    for k in range(5): m = ln > k; r[m] |= (a[st[m] + k].astype(np.int64) & 127) << (7 * k)
    return (r >> 1) ^ -(r & 1)

def main(country, work, dst, out):
    srcs = list(US_PARTS) if country == 'usa' else [country]
    regs = []
    for src in srcs:
        z = np.load(f'{work}/rast/{src}.npz'); lab = z['lab']; ids = list(z['ids']); names = json.load(open(f'{work}/rast/{src}.json'))
        for i, rid in enumerate(ids):
            xz = f'{work}/out/{src}/{rid}.rpk.xz'
            if not os.path.exists(xz):
                assert rid in ('alaska', 'hawaii'), f'missing {xz}'   # 目前的來源檔沒有這兩州
                print('skip', rid); continue
            raw = lzma.open(xz).read(); assert raw[:4] == b'RPK1'
            _, n, e, g, q, cell = struct.unpack('<6i', raw[4:28])
            v = varints(raw[28:28 + n * 10], n * 2); la = np.cumsum(v[:n]) * q / 1e6; lo = np.cumsum(v[n:]) * q / 1e6
            # 涵蓋圖：0.04 度一格，只算屬於本區、且附近真的有路的格子
            R = .04; y0 = float(np.floor(la.min() / R) * R); x0 = float(np.floor(lo.min() / R) * R)
            w = int((lo.max() - x0) / R) + 1; h = int((la.max() - y0) / R) + 1
            has = np.zeros((h + 4, w + 4), bool); has[((la - y0) / R).astype(int) + 2, ((lo - x0) / R).astype(int) + 2] = True
            has = ndimage.binary_dilation(has, np.ones((3, 3)), 2)
            ry = np.clip((((np.arange(h + 4) - 1.5) * R + y0 - z['y0']) / .02).astype(int), 0, lab.shape[0] - 1)
            rx = np.clip((((np.arange(w + 4) - 1.5) * R + x0 - z['x0']) / .02).astype(int), 0, lab.shape[1] - 1)
            cov = has if rid == 'canarias' else has & (lab[np.ix_(ry, rx)] == i + 1)
            d = f'{dst}/{rid}'; shutil.rmtree(d, ignore_errors=True); os.makedirs(d); parts = []; data = open(xz, 'rb').read()
            for k in range(0, len(data), PART):
                c = data[k:k + PART]; fn = f'{rid}/{rid}.rpk.xz.{k // PART:02d}'; open(f'{dst}/{fn}', 'wb').write(c)
                parts.append({'file': fn, 'size': len(c), 'sha256': hashlib.sha256(c).hexdigest()})
            nm = dict(names[rid])
            regs.append({'id': f'{country}-{rid}', 'version': VERSION, 'country': country, 'countryName': dict(zip(LANGS, COUNTRY[country][1])),
                'name': nm, 'bbox': [round(float(x), 6) for x in (la.min(), lo.min(), la.max(), lo.max())],
                'coverage': {'res': R, 'lat0': round(y0 - 2 * R, 4), 'lng0': round(x0 - 2 * R, 4), 'w': w + 4, 'h': h + 4, 'exact': True,
                             'bits': base64.b64encode(np.packbits(cov.ravel(), bitorder='little').tobytes()).decode()},
                'size': 52 + 4 * (4 * n + 6 * e + 2 * g) + e, 'sha256': hashlib.sha256(raw).hexdigest(), 'packedSize': len(data),
                'format': 'rpk-xz', 'base': RAW % country, 'parts': parts})
    json.dump(regs, open(out, 'w'), ensure_ascii=False)
    rows = '\n'.join(f"| {r['name']['en']} | {r['packedSize'] / 1048576:.1f} MB |" for r in regs)
    open(f'{dst}/README.md', 'w').write(f'''# RoamPace road data: {COUNTRY[country][1][0]}

Offline road graphs for the RoamPace (隨心漫步) Android app, {VERSION}. The index is `regions.json` on the `main` branch.

| Region | Download size |
| --- | --- |
{rows}

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
These files are a derived database, distributed under the same terms. Build tools: `tools/` on `main`.
''')
    print(country, len(regs), 'regions', round(sum(r['packedSize'] for r in regs) / 1048576), 'MB, biggest', max((r['packedSize'] >> 20, r['id']) for r in regs))

main(*sys.argv[1:])
