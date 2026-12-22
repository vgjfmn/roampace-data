#!/usr/bin/env python3
"""Build a RoamPace road graph (.rpg) from an OpenStreetMap .osm.pbf extract.

    build_roads.py <in.osm.pbf> <out.rpg>

Graph = junction nodes + edges carrying their in-between shape points, so it can
be memory-mapped on the phone and searched with A*. Little-endian layout:

  header   'RPG1', version, N, E, G, minLat, minLng, maxLat, maxLng (E6),
           cellE6, gridW, gridH, C                         (13 x int32)
  nodes    lat[N], lng[N]                                   int32 E6
  edges    u[E], v[E], length_m[E] (float32), flags[E] (uint8, padded to 4),
           geomStart[E+1]                                   int32
  adj      first[N+1], entry[2E]  entry = edge<<1 | (1 if leaving via v)
  geom     lat[G], lng[G]                                   int32 E6
  grid     cellStart[gridW*gridH+1], cellEdge[C]            int32

flags: 1 = walkable, 2 = car u->v, 4 = car v->u
Data © OpenStreetMap contributors, ODbL.
"""
import math, struct, sys, time
from array import array
import numpy as np
import osmium

FOOT_HW = {'footway', 'path', 'pedestrian', 'steps', 'living_street', 'residential', 'service',
           'unclassified', 'tertiary', 'tertiary_link', 'secondary', 'secondary_link', 'primary',
           'primary_link', 'trunk', 'trunk_link', 'track', 'cycleway', 'road', 'corridor', 'bridleway'}
CAR_HW = {'motorway', 'motorway_link', 'trunk', 'trunk_link', 'primary', 'primary_link', 'secondary',
          'secondary_link', 'tertiary', 'tertiary_link', 'unclassified', 'residential', 'living_street',
          'service', 'road'}
NO = {'no', 'private'}
CELL = 0.005  # degrees


def way_flags(t):
    hw = t.get('highway')
    if not hw or t.get('area') == 'yes':
        return 0
    access = t.get('access')
    f = 0
    foot = t.get('foot')
    if hw in FOOT_HW and foot not in NO and (access not in NO or foot in ('yes', 'designated', 'permissive')):
        f |= 1
    if foot in ('yes', 'designated') and hw not in ('motorway', 'motorway_link'):
        f |= 1
    car_ok = (hw in CAR_HW and access not in NO and t.get('motor_vehicle') not in NO
              and t.get('motorcar') not in NO
              and not (hw == 'service' and t.get('service') in ('parking_aisle', 'driveway', 'drive-through')))
    if car_ok:
        ow = t.get('oneway')
        implied = hw in ('motorway', 'motorway_link') or t.get('junction') in ('roundabout', 'circular')
        if ow in ('yes', '1', 'true') or (ow is None and implied):
            f |= 2
        elif ow == '-1':
            f |= 4
        else:
            f |= 6
    return f


class Ways(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.ids = array('q'); self.lat = array('i'); self.lng = array('i')
        self.start = array('q', [0]); self.flags = array('B')

    def way(self, w):
        f = way_flags(w.tags)
        if not f:
            return
        n0 = len(self.ids)
        try:
            for n in w.nodes:
                if not n.location.valid():
                    raise ValueError
                self.ids.append(n.ref)
                self.lat.append(round(n.location.lat * 1e6)); self.lng.append(round(n.location.lon * 1e6))
        except ValueError:
            del self.ids[n0:]; del self.lat[n0:]; del self.lng[n0:]
            return
        if len(self.ids) - n0 < 2:
            del self.ids[n0:]; del self.lat[n0:]; del self.lng[n0:]
            return
        self.start.append(len(self.ids)); self.flags.append(f)


def seg_len(lat1, lng1, lat2, lng2):
    """Equirectangular metres between E6 points (accurate to <0.1% at walking scale)."""
    p1 = math.radians(lat1 / 1e6); p2 = math.radians(lat2 / 1e6)
    x = math.radians((lng2 - lng1) / 1e6) * math.cos((p1 + p2) / 2)
    y = p2 - p1
    return 6371008.8 * math.hypot(x, y)


def main(src, dst):
    t0 = time.time()
    h = Ways()
    h.apply_file(src, locations=True, idx='flex_mem')
    ids = np.frombuffer(h.ids, dtype=np.int64); lat = np.frombuffer(h.lat, dtype=np.int32)
    lng = np.frombuffer(h.lng, dtype=np.int32); start = np.frombuffer(h.start, dtype=np.int64)
    flags = np.frombuffer(h.flags, dtype=np.uint8)
    W = len(flags)
    print(f'ways {W}, way nodes {len(ids)}  ({time.time()-t0:.0f}s)')

    # junctions: used more than once, or a way end
    uniq, inv, cnt = np.unique(ids, return_inverse=True, return_counts=True)
    is_j = cnt > 1
    is_j[inv[start[:-1]]] = True
    is_j[inv[start[1:] - 1]] = True
    jid = np.full(len(uniq), -1, dtype=np.int64)
    jcount = int(is_j.sum())
    # order junctions by grid cell for memory locality
    first_pos = np.zeros(len(uniq), dtype=np.int64); first_pos[inv[::-1]] = np.arange(len(ids))[::-1]
    jl = np.nonzero(is_j)[0]
    jlat = lat[first_pos[jl]]; jlng = lng[first_pos[jl]]
    order = np.lexsort((np.floor(jlng / 1e6 / CELL), np.floor(jlat / 1e6 / CELL)))
    jl = jl[order]; jlat = jlat[order]; jlng = jlng[order]
    jid[jl] = np.arange(jcount)
    node_of = jid[inv]  # per way-node: junction id or -1
    print(f'junctions {jcount}  ({time.time()-t0:.0f}s)')

    eu = array('i'); ev = array('i'); el = array('f'); ef = array('B'); gs = array('i', [0])
    glat = array('i'); glng = array('i')
    for w in range(W):
        a, b = int(start[w]), int(start[w + 1]); f = int(flags[w])
        cur = int(node_of[a]); length = 0.0; g0 = len(glat)
        for i in range(a + 1, b):
            length += seg_len(lat[i - 1], lng[i - 1], lat[i], lng[i])
            n = int(node_of[i])
            if n < 0:
                glat.append(int(lat[i])); glng.append(int(lng[i])); continue
            if n == cur and len(glat) == g0:
                length = 0.0; continue  # zero-length loop
            eu.append(cur); ev.append(n); el.append(length); ef.append(f); gs.append(len(glat))
            cur = n; length = 0.0; g0 = len(glat)
    E = len(eu); G = len(glat)
    print(f'edges {E}, shape points {G}  ({time.time()-t0:.0f}s)')

    euA = np.frombuffer(eu, dtype=np.int32); evA = np.frombuffer(ev, dtype=np.int32)
    # 小塊孤立路網（校園、社區內步道）會讓起訖點吸附上去卻走不出來：步行、開車各自去掉 300 節點以下的區塊
    import scipy.sparse as sp, scipy.sparse.csgraph as cg
    efA = np.frombuffer(ef, dtype=np.uint8).copy()
    for bits in (1, 6):
        use = (efA & bits) > 0
        m = sp.coo_matrix((np.ones(int(use.sum())), (euA[use], evA[use])), shape=(jcount, jcount))
        _, lab = cg.connected_components(m, directed=False)
        size = np.bincount(lab)
        small = use & (size[lab[euA]] < 300)
        efA[small] &= ~np.uint8(bits)
        print(f'flags {bits}: cleared {int(small.sum())} edges in small components')
    ef = array('B', efA.tobytes())
    # adjacency CSR
    owners = np.concatenate([euA, evA]); entries = np.concatenate([np.arange(E) * 2, np.arange(E) * 2 + 1]).astype(np.int32)
    o = np.argsort(owners, kind='stable'); entries = entries[o]
    first = np.zeros(jcount + 1, dtype=np.int32); np.cumsum(np.bincount(owners, minlength=jcount), out=first[1:])

    # spatial grid over edge points
    minLat, maxLat = int(jlat.min()), int(jlat.max()); minLng, maxLng = int(jlng.min()), int(jlng.max())
    cellE6 = int(CELL * 1e6)
    gw = (maxLng - minLng) // cellE6 + 1; gh = (maxLat - minLat) // cellE6 + 1
    gsA = np.frombuffer(gs, dtype=np.int32); glatA = np.frombuffer(glat, dtype=np.int32); glngA = np.frombuffer(glng, dtype=np.int32)
    cells = array('q')
    step = cellE6 * 0.4
    for e in range(E):
        u, v = int(euA[e]), int(evA[e])
        pts = [(int(jlat[u]), int(jlng[u]))] + list(zip(glatA[gsA[e]:gsA[e + 1]].tolist(), glngA[gsA[e]:gsA[e + 1]].tolist())) + [(int(jlat[v]), int(jlng[v]))]
        seen = set()
        for k in range(len(pts)):
            la, lo = pts[k]
            samples = [(la, lo)]
            if k:
                pla, plo = pts[k - 1]
                d = max(abs(la - pla), abs(lo - plo))
                if d > step:
                    m = int(d // step)
                    samples += [(pla + (la - pla) * s / (m + 1), plo + (lo - plo) * s / (m + 1)) for s in range(1, m + 1)]
            for sla, slo in samples:
                cx = int((slo - minLng) // cellE6); cy = int((sla - minLat) // cellE6)
                if 0 <= cx < gw and 0 <= cy < gh:
                    c = cy * gw + cx
                    if c not in seen:
                        seen.add(c); cells.append((c << 32) | e)
    cellsA = np.frombuffer(cells, dtype=np.int64); cellsA.sort()
    cid = (cellsA >> 32).astype(np.int64); cedge = (cellsA & 0xFFFFFFFF).astype(np.int32)
    cstart = np.zeros(gw * gh + 1, dtype=np.int32); np.cumsum(np.bincount(cid, minlength=gw * gh), out=cstart[1:])
    C = len(cedge)
    print(f'grid {gw}x{gh}, cell entries {C}  ({time.time()-t0:.0f}s)')

    with open(dst, 'wb') as out:
        out.write(b'RPG1'); out.write(struct.pack('<12i', 1, jcount, E, G, minLat, minLng, maxLat, maxLng, cellE6, gw, gh, C))
        for arr in (jlat.astype('<i4'), jlng.astype('<i4'), euA, evA, np.frombuffer(el, dtype='<f4')):
            out.write(arr.astype(arr.dtype.newbyteorder('<')).tobytes())
        fb = np.frombuffer(ef, dtype=np.uint8).tobytes(); out.write(fb + b'\0' * ((-len(fb)) % 4))
        for arr in (gsA, first, entries, glatA, glngA, cstart, cedge):
            out.write(arr.astype('<i4').tobytes())
    print(f'wrote {dst}  ({time.time()-t0:.0f}s)')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
