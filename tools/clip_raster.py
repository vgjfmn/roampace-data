#!/usr/bin/env python3
"""從很大的來源檔（例如整個北美）只切出幾個州：產生其餘皆為 0 的分區圖，搭配 build_regions … clip。
    clip_raster.py <admin1.geojson> <us-west.npz> <out.bin> alaska=Alaska hawaii=Hawaii"""
import json, struct, sys
import numpy as np, cv2
ne, npz, out, *want = sys.argv[1:]; want = [w.split('=') for w in want]; z = np.load(npz); m = np.zeros(z['lab'].shape, np.uint8)
for f in json.load(open(ne))['features']:
    for i, (_, nm) in enumerate(want):
        if f['properties']['iso_a2'] == 'US' and f['properties']['name'] == nm:
            for poly in f['geometry']['coordinates']:
                a = np.array(poly[0])
                if a[:, 0].mean() < 0: cv2.fillPoly(m, [np.round((a - [z['x0'], z['y0']]) / .02 - .5).astype(np.int32)], i + 1)
m = cv2.dilate(m, np.ones((7, 7), np.uint8)); m[0] = m[-1] = 0; m[:, 0] = m[:, -1] = 0
mask = np.where(m == 0, 0, 1 << (m.astype('<u8') - 1)).astype('<u8')
open(out, 'wb').write(struct.pack('<3d3i', z['y0'], z['x0'], .02, m.shape[1], m.shape[0], len(want)) + mask.tobytes() + ''.join(w[0] + '\n' for w in want).encode())
