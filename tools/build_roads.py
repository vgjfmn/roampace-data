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
    # ---- 合併只是被切開的路段（度數 2、通行方向相容的節點），再用 Douglas-Peucker 簡化形狀點 ----
    # 為了大國的記憶體：全部用緊湊陣列，找到一條鏈就立刻輸出，不暫存所有鏈
    del h, ids, lat, lng, start, flags, uniq, inv, cnt, is_j, jid, first_pos, node_of, jl, order
    import gc; gc.collect()
    ef_np = np.frombuffer(ef, dtype=np.uint8)
    alive = np.nonzero(ef_np != 0)[0]
    deg = np.bincount(euA[alive], minlength=jcount) + np.bincount(evA[alive], minlength=jcount)
    ends_node = np.concatenate([euA[alive], evA[alive]]); ends_code = np.concatenate([alive * 2, alive * 2 + 1]).astype(np.int64)
    keep = deg[ends_node] == 2
    ends_node = ends_node[keep]; ends_code = ends_code[keep]
    o = np.argsort(ends_node, kind='stable'); ends_node = ends_node[o]; ends_code = ends_code[o]
    incA_np = np.full(jcount, -1, dtype=np.int64); incB_np = np.full(jcount, -1, dtype=np.int64)
    incA_np[ends_node[0::2]] = ends_code[0::2]; incB_np[ends_node[1::2]] = ends_code[1::2]
    del ends_node, ends_code, keep, o
    incA = array('q', incA_np.tobytes()); incB = array('q', incB_np.tobytes()); del incA_np, incB_np
    U = array('i', euA.astype(np.int32).tobytes()); V = array('i', evA.astype(np.int32).tobytes())
    F = ef; D = array('i', deg.astype(np.int32).tobytes()); del deg
    gs0 = gs; el0 = el; G0lat = glat; G0lng = glng
    JL = array('i', jlat.astype(np.int32).tobytes()); JG = array('i', jlng.astype(np.int32).tobytes())

    def tf(e, rev):
        f = F[e]
        return (f & 1) | ((f & 2) << 1) | ((f & 4) >> 1) if rev else f

    TOL2 = 2.0 * 2.0  # metres^2

    def dp(xs, ys):
        n = len(xs)
        if n <= 2: return [0, n - 1] if n == 2 else [0]
        kx = math.cos(math.radians(xs[0] / 1e6)) * 0.111195; ky = 0.111195
        keepf = bytearray(n); keepf[0] = keepf[-1] = 1
        stack = [(0, n - 1)]
        while stack:
            i, j = stack.pop()
            if j <= i + 1: continue
            ax, ay = ys[i] * kx, xs[i] * ky; dx, dy = ys[j] * kx - ax, xs[j] * ky - ay; L2 = dx * dx + dy * dy
            best, bk = -1.0, -1
            for k in range(i + 1, j):
                px, py = ys[k] * kx - ax, xs[k] * ky - ay
                if L2 == 0: d = px * px + py * py
                else:
                    t = (px * dx + py * dy) / L2
                    t = 0.0 if t < 0 else 1.0 if t > 1 else t
                    qx, qy = px - t * dx, py - t * dy; d = qx * qx + qy * qy
                if d > best: best, bk = d, k
            if best > TOL2:
                keepf[bk] = 1; stack.append((i, bk)); stack.append((bk, j))
        return [k for k in range(n) if keepf[k]]

    ceu = array('i'); cev = array('i'); cel = array('f'); cef = array('B'); cgs = array('i', [0]); cglat = array('i'); cglng = array('i')
    visited = bytearray(E)
    nchains = 0
    for e0 in alive.tolist():
        if visited[e0]: continue
        visited[e0] = 1
        fwd = [(e0, False)]; back = []
        for direction in (1, -1):
            cur, rev = e0, False
            while True:
                n = (U[cur] if rev else V[cur]) if direction == 1 else (V[cur] if rev else U[cur])
                if D[n] != 2: break
                a, b = incA[n], incB[n]
                if a >> 1 == cur and b >> 1 == cur: break
                oc = b if a >> 1 == cur else a
                oe = oc >> 1
                orev = (oc & 1) == 1 if direction == 1 else (oc & 1) == 0
                if visited[oe] or tf(oe, orev) != tf(cur, rev): break
                visited[oe] = 1
                (fwd if direction == 1 else back).append((oe, orev)); cur, rev = oe, orev
        back.reverse(); ch = back + fwd
        la = []; lo = []; length = 0.0
        for e, rev in ch:
            a, b = gs0[e], gs0[e + 1]
            pla = [JL[U[e]]]; pla.extend(G0lat[a:b]); pla.append(JL[V[e]])
            plo = [JG[U[e]]]; plo.extend(G0lng[a:b]); plo.append(JG[V[e]])
            if rev: pla.reverse(); plo.reverse()
            if la: del pla[0]; del plo[0]
            la += pla; lo += plo; length += el0[e]
        e1, r0 = ch[0]; e2, r1 = ch[-1]
        ks = dp(la, lo)
        for k in ks[1:-1]:
            cglat.append(la[k]); cglng.append(lo[k])
        ceu.append(V[e1] if r0 else U[e1]); cev.append(U[e2] if r1 else V[e2]); cel.append(length); cef.append(tf(e1, r0)); cgs.append(len(cglat))
        nchains += 1
    del visited, incA, incB, U, V, D, gs0, el0, G0lat, G0lng, JL, JG, alive
    gc.collect()
    print(f'chains {nchains}  ({time.time()-t0:.0f}s)')
    # 只保留還是端點的節點，依網格重新編號
    used = np.zeros(jcount, dtype=bool); ceuA = np.frombuffer(ceu, dtype=np.int32); cevA = np.frombuffer(cev, dtype=np.int32)
    used[ceuA] = True; used[cevA] = True
    old = np.nonzero(used)[0]
    nlat = jlat[old]; nlng = jlng[old]
    order = np.lexsort((np.floor(nlng / 1e6 / CELL), np.floor(nlat / 1e6 / CELL)))
    old = old[order]; jlat = nlat[order]; jlng = nlng[order]
    remap = np.full(jcount, -1, dtype=np.int32); remap[old] = np.arange(len(old), dtype=np.int32)
    jcount = len(old)
    euA = remap[ceuA]; evA = remap[cevA]
    el = cel; ef = cef; gs = cgs; glat = cglat; glng = cglng
    E = len(ceu); G = len(cglat)
    print(f'after merge: nodes {jcount}, edges {E}, shape points {G}  ({time.time()-t0:.0f}s)')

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
