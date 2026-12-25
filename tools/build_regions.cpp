// 從 OSM .pbf 一次切出多個地區的 RoamPace 路網（RPK1 精簡格式；手機下載後由 RoadPack.kt 還原成 RPG1）。
//   g++ -O3 -march=native -std=c++20 -pthread build_regions.cpp -lz -o build_regions
//   build_regions <in.osm.pbf> <raster.bin> <outdir> [clip]
// raster.bin 由 region_raster.py 產生：每格 0.02 度，屬於哪些地區（位元遮罩，邊界互相重疊幾公里）。
// 資料 © OpenStreetMap contributors，ODbL。
#include <zlib.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <string_view>
#include <thread>
#include <vector>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
using namespace std;
typedef uint8_t u8; typedef uint32_t u32; typedef int32_t i32; typedef int64_t i64; typedef uint64_t u64;
struct R { const u8 *p, *e; bool more() const { return p < e; }
  u64 v() { u64 r = 0; int s = 0; while (p < e) { u8 b = *p++; r |= u64(b & 127) << s; if (!(b & 128)) break; s += 7; } return r; }
  i64 z() { u64 x = v(); return i64(x >> 1) ^ -i64(x & 1); }
  R sub() { u64 n = v(); R r{p, p + n}; p += n; return r; }
  void skip(int w) { if (w == 0) v(); else if (w == 1) p += 8; else if (w == 2) { u64 n = v(); p += n; } else p += 4; } };
struct Blob { const u8* p; u32 n; };
static vector<Blob> blobs;
static bool inflateBlob(const Blob& b, vector<u8>& out) {
  R r{b.p, b.p + b.n}; R raw{0, 0}, zl{0, 0}; u64 rs = 0;
  while (r.more()) { u64 k = r.v(); if (k == (1 << 3 | 2)) raw = r.sub(); else if (k == (2 << 3)) rs = r.v(); else if (k == (3 << 3 | 2)) zl = r.sub(); else r.skip(k & 7); }
  if (raw.p) { out.assign(raw.p, raw.e); return true; }
  if (!zl.p) { fprintf(stderr, "unsupported blob\n"); exit(1); }
  out.resize(rs); uLongf n = rs; return uncompress(out.data(), &n, zl.p, zl.e - zl.p) == Z_OK; }
// 0 = nodes, 1 = ways, 2 = relations
static int kind(const vector<u8>& d) { R r{d.data(), d.data() + d.size()};
  while (r.more()) { u64 k = r.v(); if (k == (2 << 3 | 2)) { R g = r.sub(); while (g.more()) { u64 kk = g.v(); int f = kk >> 3; if (f == 1 || f == 2) return 0; if (f == 3) return 1; if (f == 4) return 2; g.skip(kk & 7); } } else r.skip(k & 7); }
  return 2; }
template <class F> void par(size_t a, size_t b, F f) { atomic<size_t> i(a); vector<thread> t; int n = max(1u, thread::hardware_concurrency());
  for (int k = 0; k < n; k++) t.emplace_back([&, k] { size_t j; while ((j = i++) < b) f(j, k); }); for (auto& x : t) x.join(); }

static bool in(string_view s, initializer_list<string_view> l) { for (auto x : l) if (x == s) return true; return false; }
struct Tags { string_view highway, area, access, foot, motor_vehicle, motorcar, service, oneway, junction; };
static int wayFlags(const Tags& t) {
  if (t.highway.empty() || t.area == "yes") return 0;
  auto no = [](string_view s) { return s == "no" || s == "private"; };
  bool footHw = in(t.highway, {"footway","path","pedestrian","steps","living_street","residential","service","unclassified","tertiary","tertiary_link","secondary","secondary_link","primary","primary_link","trunk","trunk_link","track","cycleway","road","corridor","bridleway"});
  bool carHw = in(t.highway, {"motorway","motorway_link","trunk","trunk_link","primary","primary_link","secondary","secondary_link","tertiary","tertiary_link","unclassified","residential","living_street","service","road"});
  bool mw = in(t.highway, {"motorway", "motorway_link"}); int f = 0;
  if (footHw && !no(t.foot) && (!no(t.access) || in(t.foot, {"yes","designated","permissive"}))) f |= 1;
  if (in(t.foot, {"yes","designated"}) && !mw) f |= 1;
  if (carHw && !no(t.access) && !no(t.motor_vehicle) && !no(t.motorcar) && !(t.highway == "service" && in(t.service, {"parking_aisle","driveway","drive-through"}))) {
    bool implied = mw || in(t.junction, {"roundabout","circular"});
    if (in(t.oneway, {"yes","1","true"}) || (t.oneway.empty() && implied)) f |= 2; else if (t.oneway == "-1") f |= 4; else f |= 6; }
  return f; }
struct WayBuf { vector<i64> refs; vector<u32> len; vector<u8> flag; };
static const double RE = 6371008.8, D2R = M_PI / 180;
static double segLen(i32 a1, i32 o1, i32 a2, i32 o2) { double p1 = a1 * 1e-6 * D2R, p2 = a2 * 1e-6 * D2R; return RE * hypot((o2 - o1) * 1e-6 * D2R * cos((p1 + p2) / 2), p2 - p1); }
struct DSU { vector<u32> p; DSU(size_t n) : p(n) { for (size_t i = 0; i < n; i++) p[i] = i; } u32 f(u32 x) { while (p[x] != x) x = p[x] = p[p[x]]; return x; } void u(u32 a, u32 b) { a = f(a); b = f(b); if (a != b) p[max(a, b)] = min(a, b); } };
static u64 hilbert(u32 x, u32 y) { u64 d = 0; for (u32 s = 1u << 25; s; s >>= 1) { u32 rx = (x & s) > 0, ry = (y & s) > 0; d += u64(s) * s * ((3 * rx) ^ ry); if (!ry) { if (rx) { x = (1u << 26) - 1 - x; y = (1u << 26) - 1 - y; } swap(x, y); } } return d; }
static void pv(vector<u8>& o, u64 v) { while (v > 127) { o.push_back(v | 128); v >>= 7; } o.push_back(v); }
static void pz(vector<u8>& o, i64 v) { pv(o, u64(v << 1) ^ u64(v >> 63)); }

template <class F> static void eachDense(const vector<u8>& d, F f) { R r{d.data(), d.data() + d.size()}; i64 gran = 100, oa = 0, oo = 0; vector<R> gs;
  while (r.more()) { u64 k = r.v(); if (k == (2 << 3 | 2)) gs.push_back(r.sub()); else if (k == (17 << 3)) gran = r.v(); else if (k == (19 << 3)) oa = r.v(); else if (k == (20 << 3)) oo = r.v(); else r.skip(k & 7); }
  for (R g : gs) while (g.more()) { u64 k = g.v(); if (k != (2 << 3 | 2)) { g.skip(k & 7); continue; }
    R dn = g.sub(), I{0, 0}, A{0, 0}, O{0, 0}; while (dn.more()) { u64 q = dn.v(); if (q == (1 << 3 | 2)) I = dn.sub(); else if (q == (8 << 3 | 2)) A = dn.sub(); else if (q == (9 << 3 | 2)) O = dn.sub(); else dn.skip(q & 7); }
    i64 id = 0, x = 0, y = 0; while (I.more()) { id += I.z(); y += A.z(); x += O.z(); f(id, i64(llround((oa + gran * y) * 1e-3)), i64(llround((oo + gran * x) * 1e-3))); } } }

int main(int c, char** a) {
  if (c < 4) return 1;
  int fd = open(a[1], O_RDONLY); struct stat st; fstat(fd, &st); const u8* m = (const u8*)mmap(0, st.st_size, PROT_READ, MAP_SHARED, fd, 0);
  for (const u8 *p = m, *e = m + st.st_size; p < e;) { u32 hl = u32(p[0]) << 24 | p[1] << 16 | p[2] << 8 | p[3]; p += 4; R h{p, p + hl}; p += hl; string_view ty; u64 ds = 0;
    while (h.more()) { u64 k = h.v(); if (k == (1 << 3 | 2)) { R s = h.sub(); ty = {(const char*)s.p, size_t(s.e - s.p)}; } else if (k == (3 << 3)) ds = h.v(); else h.skip(k & 7); }
    if (p + ds > e) { fprintf(stderr, "truncated file\n"); return 1; }
    if (ty == "OSMData") blobs.push_back({p, u32(ds)}); p += ds; }
  // 檔案依 節點→路→關聯 排序：二分找分界
  auto firstOf = [&](int k) { size_t lo = 0, hi = blobs.size(); vector<u8> b; while (lo < hi) { size_t q = (lo + hi) / 2; inflateBlob(blobs[q], b); if (kind(b) >= k) hi = q; else lo = q + 1; } return lo; };
  size_t w0 = firstOf(1), r0 = firstOf(2); printf("blobs %zu ways %zu..%zu\n", blobs.size(), w0, r0); fflush(stdout);
  // 地區遮罩
  FILE* f = fopen(a[2], "rb"); double hd[3]; i32 dim[3]; if (!f || fread(hd, 8, 3, f) != 3 || fread(dim, 4, 3, f) != 3) return 1; vector<u64> mask(size_t(dim[0]) * dim[1]); if (fread(mask.data(), 8, mask.size(), f) != mask.size()) return 1; vector<string> names;
  { string s; int ch; while ((ch = fgetc(f)) != EOF) { if (ch == '\n') names.push_back(s), s.clear(); else s += ch; } } fclose(f);
  auto mkc = [&](i64 y, i64 x0) { double x = x0 * 1e-6; if (hd[1] < -30 && x > 100) return u64(0); int cx = clamp(int((x - hd[1]) / hd[2]), 0, dim[0] - 1), cy = clamp(int((y * 1e-6 - hd[0]) / hd[2]), 0, dim[1] - 1); return mask[size_t(cy) * dim[0] + cx]; };
  // 來源檔遠大於要的範圍時（argv[4] = clip）：先記下範圍內的節點，只收碰到它們的路，省記憶體
  vector<i64> keepIds; bool clip = c > 4 && string(a[4]) == "clip";
  if (clip) { vector<vector<i64>> part(w0); par(0, w0, [&](size_t i, int) { static thread_local vector<u8> d; inflateBlob(blobs[i], d); eachDense(d, [&](i64 id, i64 y, i64 x) { if (mkc(y, x)) part[i].push_back(id); }); });
    for (auto& v : part) { keepIds.insert(keepIds.end(), v.begin(), v.end()); vector<i64>().swap(v); } printf("clip nodes %zu\n", keepIds.size()); fflush(stdout); }
  vector<WayBuf> wb(r0 - w0);
  par(w0, r0, [&](size_t i, int) { static thread_local vector<u8> d; if (!inflateBlob(blobs[i], d)) { fprintf(stderr, "bad blob\n"); exit(1); }
    WayBuf& o = wb[i - w0]; R r{d.data(), d.data() + d.size()}; vector<string_view> st; vector<R> gs;
    while (r.more()) { u64 k = r.v(); if (k == (1 << 3 | 2)) { R s = r.sub(); while (s.more()) { s.v(); R x = s.sub(); st.push_back({(const char*)x.p, size_t(x.e - x.p)}); } } else if (k == (2 << 3 | 2)) gs.push_back(r.sub()); else r.skip(k & 7); }
    vector<signed char> key(st.size(), -1); const char* K[] = {"highway","area","access","foot","motor_vehicle","motorcar","service","oneway","junction"};
    for (size_t j = 0; j < st.size(); j++) for (int q = 0; q < 9; q++) if (st[j] == K[q]) key[j] = q;
    for (R g : gs) while (g.more()) { u64 k = g.v(); if (k != (3 << 3 | 2)) { g.skip(k & 7); continue; } R w = g.sub(), ks{0, 0}, vs{0, 0}, rf{0, 0};
      while (w.more()) { u64 q = w.v(); if (q == (2 << 3 | 2)) ks = w.sub(); else if (q == (3 << 3 | 2)) vs = w.sub(); else if (q == (8 << 3 | 2)) rf = w.sub(); else w.skip(q & 7); }
      Tags t; string_view* T[] = {&t.highway,&t.area,&t.access,&t.foot,&t.motor_vehicle,&t.motorcar,&t.service,&t.oneway,&t.junction};
      while (ks.more() && vs.more()) { u32 kk = ks.v(), vv = vs.v(); if (key[kk] >= 0) *T[key[kk]] = st[vv]; }
      int f = wayFlags(t); if (!f) continue; i64 id = 0; u32 n = 0; size_t s0 = o.refs.size(); while (rf.more()) { id += rf.z(); o.refs.push_back(id); n++; }
      if (clip && (!n || !(binary_search(keepIds.begin(), keepIds.end(), o.refs[s0]) || binary_search(keepIds.begin(), keepIds.end(), id)))) { o.refs.resize(s0); continue; } o.len.push_back(n); o.flag.push_back(f); } });
  size_t tot = 0, W = 0; for (auto& b : wb) tot += b.refs.size(), W += b.len.size();
  vector<i64> refs; refs.reserve(tot); vector<u32> wl; wl.reserve(W); vector<u8> wf; wf.reserve(W);
  for (auto& b : wb) { refs.insert(refs.end(), b.refs.begin(), b.refs.end()); wl.insert(wl.end(), b.len.begin(), b.len.end()); wf.insert(wf.end(), b.flag.begin(), b.flag.end()); b = WayBuf(); }
  vector<i64> ids(refs); { size_t h = ids.size() / 2; thread t([&] { sort(ids.begin(), ids.begin() + h); }); sort(ids.begin() + h, ids.end()); t.join(); inplace_merge(ids.begin(), ids.begin() + h, ids.end()); }
  ids.erase(unique(ids.begin(), ids.end()), ids.end()); ids.shrink_to_fit(); size_t NN = ids.size();
  printf("ways %zu refs %zu nodes %zu\n", W, tot, NN); fflush(stdout);
  const i32 NA = INT32_MIN; vector<i32> la(NN, NA), lo(NN, NA);
  par(0, w0, [&](size_t i, int) { static thread_local vector<u8> d; inflateBlob(blobs[i], d); R r{d.data(), d.data() + d.size()}; i64 gran = 100, oa = 0, oo = 0; vector<R> gs;
    while (r.more()) { u64 k = r.v(); if (k == (2 << 3 | 2)) gs.push_back(r.sub()); else if (k == (17 << 3)) gran = r.v(); else if (k == (19 << 3)) oa = r.v(); else if (k == (20 << 3)) oo = r.v(); else r.skip(k & 7); }
    for (R g : gs) while (g.more()) { u64 k = g.v(); if (k != (2 << 3 | 2)) { if (k == (1 << 3 | 2)) { fprintf(stderr, "plain nodes unsupported\n"); exit(1); } g.skip(k & 7); continue; }
      R dn = g.sub(), I{0, 0}, A{0, 0}, O{0, 0}; while (dn.more()) { u64 q = dn.v(); if (q == (1 << 3 | 2)) I = dn.sub(); else if (q == (8 << 3 | 2)) A = dn.sub(); else if (q == (9 << 3 | 2)) O = dn.sub(); else dn.skip(q & 7); }
      i64 id = 0, x = 0, y = 0; size_t pos = 0; bool first = true;
      while (I.more()) { id += I.z(); y += A.z(); x += O.z(); if (first) { pos = lower_bound(ids.begin(), ids.end(), id) - ids.begin(); first = false; }
        while (pos < NN && ids[pos] < id) pos++; if (pos < NN && ids[pos] == id) { la[pos] = lround((oa + gran * y) * 1e-3); lo[pos] = lround((oo + gran * x) * 1e-3); } } } });
  // 路 → 節點索引；用到兩次以上或端點 = 路口
  vector<u32> ix(tot); { size_t h = (tot + 63) / 64; par(0, 64, [&](size_t b, int) { for (size_t i = b * h; i < min(tot, (b + 1) * h); i++) ix[i] = lower_bound(ids.begin(), ids.end(), refs[i]) - ids.begin(); }); }
  vector<i64>().swap(refs); vector<i64>().swap(ids);
  vector<u8> use(NN, 0); vector<char> ok(W);
  { size_t p = 0; for (size_t w = 0; w < W; w++) { bool g = wl[w] >= 2; for (u32 i = 0; i < wl[w]; i++) g &= la[ix[p + i]] != NA; ok[w] = g; if (g) { for (u32 i = 0; i < wl[w]; i++) { u8& u = use[ix[p + i]]; if (u < 2) u++; } use[ix[p]] = 2; use[ix[p + wl[w] - 1]] = 2; } p += wl[w]; } }
  // 原始邊
  struct E0 { u32 u, v, g0, n; u8 f; }; vector<E0> es; vector<u32> gp;
  { size_t p = 0; for (size_t w = 0; w < W; w++) { if (ok[w]) { u32 s = ix[p], g0 = gp.size(); for (u32 i = 1; i < wl[w]; i++) { u32 q = ix[p + i]; if (use[q] < 2) { gp.push_back(q); continue; } if (!(q == s && gp.size() == g0)) es.push_back({s, q, g0, u32(gp.size() - g0), wf[w]}); s = q; g0 = gp.size(); } } p += wl[w]; } }
  vector<u32>().swap(ix); printf("edges %zu shape %zu\n", es.size(), gp.size()); fflush(stdout);
  for (int bits : {1, 6}) { DSU d(NN); for (auto& e : es) if (e.f & bits) d.u(e.u, e.v); vector<u32> sz(NN, 0); vector<char> seen(NN, 0);
    for (auto& e : es) if (e.f & bits) for (u32 q : {e.u, e.v}) if (!seen[q]) { seen[q] = 1; sz[d.f(q)]++; }
    size_t cl = 0; for (auto& e : es) if ((e.f & bits) && sz[d.f(e.u)] < 300) { e.f &= ~bits; cl++; } printf("cleared %zu (bits %d)\n", cl, bits); }
  es.erase(remove_if(es.begin(), es.end(), [](const E0& e) { return !e.f; }), es.end());
  // 合併度數 2 的節點
  vector<u32> deg(NN, 0), inc0(NN, ~0u), inc1(NN, ~0u);
  for (u32 e = 0; e < es.size(); e++) for (int s = 0; s < 2; s++) { u32 q = s ? es[e].v : es[e].u, code = e * 2 + s; if (deg[q] == 0) inc0[q] = code; else if (deg[q] == 1) inc1[q] = code; deg[q]++; }
  auto tf = [&](u32 e, bool rev) { u8 f = es[e].f; return rev ? u8((f & 1) | ((f & 2) << 1) | ((f & 4) >> 1)) : f; };
  struct E1 { u32 u, v; u64 g0; u32 n; u8 f; }; vector<E1> ce; vector<i32> cla, clo; vector<char> vis(es.size(), 0);
  vector<pair<u32, bool>> fw, bk; vector<i32> pa, po; vector<char> kp; vector<pair<int, int>> stk;
  for (u32 e0 = 0; e0 < es.size(); e0++) { if (vis[e0]) continue; vis[e0] = 1; fw.assign(1, {e0, false}); bk.clear();
    for (int dir = 0; dir < 2; dir++) { u32 cur = e0; bool rev = false; for (;;) { u32 n = (dir == 0) != rev ? es[cur].v : es[cur].u; if (deg[n] != 2) break; u32 x = inc0[n], y = inc1[n]; if (x >> 1 == y >> 1) break;
        u32 oc = x >> 1 == cur ? y : x, oe = oc >> 1; bool orev = dir == 0 ? (oc & 1) : !(oc & 1); if (vis[oe] || tf(oe, orev) != tf(cur, rev)) break; vis[oe] = 1; (dir == 0 ? fw : bk).push_back({oe, orev}); cur = oe; rev = orev; } }
    reverse(bk.begin(), bk.end()); bk.insert(bk.end(), fw.begin(), fw.end()); pa.clear(); po.clear();
    auto add = [&](u32 q) { pa.push_back(la[q]); po.push_back(lo[q]); }; auto& f0 = bk[0]; u32 S = f0.second ? es[f0.first].v : es[f0.first].u, T = S; add(S);
    for (auto [e, rv] : bk) { const E0& x = es[e]; if (!rv) for (u32 i = 0; i < x.n; i++) add(gp[x.g0 + i]); else for (u32 i = x.n; i--;) add(gp[x.g0 + i]); T = rv ? x.u : x.v; add(T); }
    int n = pa.size(); kp.assign(n, 0); kp[0] = kp[n - 1] = 1; stk.assign(1, {0, n - 1}); double kx = cos(pa[0] * 1e-6 * D2R) * 0.111195, ky = 0.111195;
    while (!stk.empty()) { auto [i, j] = stk.back(); stk.pop_back(); if (j <= i + 1) continue; double dx = (po[j] - po[i]) * kx, dy = (pa[j] - pa[i]) * ky, L = dx * dx + dy * dy, best = -1; int bi = -1;
      for (int k = i + 1; k < j; k++) { double px = (po[k] - po[i]) * kx, py = (pa[k] - pa[i]) * ky, d; double t = L == 0 ? 0 : clamp((px * dx + py * dy) / L, 0.0, 1.0); double qx = px - t * dx, qy = py - t * dy; d = qx * qx + qy * qy; if (d > best) best = d, bi = k; }
      if (best > 4.0) { kp[bi] = 1; stk.push_back({i, bi}); stk.push_back({bi, j}); } }
    E1 o{S, T, cla.size(), 0, tf(f0.first, f0.second)}; for (int k = 1; k < n - 1; k++) if (kp[k]) { cla.push_back(pa[k]); clo.push_back(po[k]); o.n++; } ce.push_back(o); }
  vector<E0>().swap(es); vector<u32>().swap(gp); vector<u32>().swap(deg); vector<u32>().swap(inc0); vector<u32>().swap(inc1); printf("merged edges %zu shape %zu\n", ce.size(), cla.size()); fflush(stdout);
  auto mk = [&](u32 q) { return mkc(la[q], lo[q]); };
  const int Q = 4; auto qz = [&](i32 x) { return i32(llround(double(x) / Q)); };
  vector<u32> num(NN, ~0u);
  for (size_t r = 0; r < names.size(); r++) { u64 bit = 1ull << r; vector<u32> sel, nd;
    for (u32 e = 0; e < ce.size(); e++) if ((mk(ce[e].u) | mk(ce[e].v)) & bit) { sel.push_back(e); for (u32 q : {ce[e].u, ce[e].v}) if (num[q] == ~0u) { num[q] = 0; nd.push_back(q); } }
    if (sel.empty()) { printf("REGION %s empty\n", names[r].c_str()); continue; }
    i32 mnA = INT32_MAX, mnO = INT32_MAX, mxA = INT32_MIN, mxO = INT32_MIN; for (u32 q : nd) mnA = min(mnA, la[q]), mxA = max(mxA, la[q]), mnO = min(mnO, lo[q]), mxO = max(mxO, lo[q]);
    { vector<pair<u64, u32>> hk; hk.reserve(nd.size()); for (u32 q : nd) hk.push_back({hilbert((lo[q] - mnO) >> 2, (la[q] - mnA) >> 2), q}); sort(hk.begin(), hk.end()); for (u32 i = 0; i < nd.size(); i++) nd[i] = hk[i].second, num[nd[i]] = i; }
    // 每條邊都從編號較小的一端開始
    struct S { u32 u, v, e; bool rev; }; vector<S> ss; ss.reserve(sel.size()); for (u32 e : sel) { u32 u = num[ce[e].u], v = num[ce[e].v]; bool rv = v < u; ss.push_back({min(u, v), max(u, v), e, rv}); }
    sort(ss.begin(), ss.end(), [](const S& x, const S& y) { return x.u != y.u ? x.u < y.u : x.v != y.v ? x.v < y.v : x.e < y.e; });
    vector<u8> o; size_t G = 0; for (auto& s : ss) G += ce[s.e].n; i32 cell = 5000; while ((double(mxA - mnA) / cell + 1) * (double(mxO - mnO) / cell + 1) > 4e6) cell += 2500;
    i32 h[] = {1, i32(nd.size()), i32(ss.size()), i32(G), Q, cell}; o.insert(o.end(), {'R', 'P', 'K', '1'}); o.insert(o.end(), (u8*)h, (u8*)h + sizeof h);
    i32 pv0 = 0; for (u32 q : nd) { i32 x = qz(la[q]); pz(o, x - pv0); pv0 = x; } pv0 = 0; for (u32 q : nd) { i32 x = qz(lo[q]); pz(o, x - pv0); pv0 = x; }
    { size_t i = 0; for (u32 u = 0; u < nd.size(); u++) { size_t j = i; while (j < ss.size() && ss[j].u == u) j++; pv(o, j - i); i = j; } }
    for (auto& s : ss) pv(o, s.v - s.u); for (auto& s : ss) { u8 fl = ce[s.e].f; o.push_back(s.rev ? u8((fl & 1) | ((fl & 2) << 1) | ((fl & 4) >> 1)) : fl); } for (auto& s : ss) pv(o, ce[s.e].n);
    for (int ax = 0; ax < 2; ax++) { auto& P = ax ? clo : cla; auto& NP = ax ? lo : la; for (auto& s : ss) { const E1& e = ce[s.e]; i32 pr = qz(NP[nd[s.u]]); for (u32 k = 0; k < e.n; k++) { i32 x = qz(P[e.g0 + (s.rev ? e.n - 1 - k : k)]); pz(o, x - pr); pr = x; } } }
    string fn = string(a[3]) + "/" + names[r] + ".rpk"; FILE* w = fopen(fn.c_str(), "wb"); fwrite(o.data(), 1, o.size(), w); fclose(w);
    printf("REGION %s nodes %zu edges %zu shape %zu raw %zu\n", names[r].c_str(), nd.size(), ss.size(), G, o.size()); fflush(stdout);
    for (u32 q : nd) num[q] = ~0u; }
}
