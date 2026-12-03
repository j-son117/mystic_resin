"""Zone 3 / zone 6 separation: dense forest strip + brook + hidden ford + winding trail + signs + pointer stubs.
Usage: build_border.py <in.tmj> <out.tmj> <tileset.json>"""
import sys, json, math, numpy as np
from scipy import ndimage as ndi
inp, outp, tsj = sys.argv[1:4]
m = json.load(open(inp)); W = m['width']
ts = json.load(open(tsj))['tiles']; ids = {t['name']: t['id'] for t in ts}
L = {l['name']: l for l in m['layers']}
G = np.array(L['ground']['data']).reshape(W, W); C = np.array(L['collision']['data']).reshape(W, W); RED = 81
rng = np.random.default_rng(33)
GR = [ids[n]+1 for n in ('grass-plain', 'grass-plain-2', 'grass-flowered', 'grass-tall')]
def put(x, y, n, solid): G[y, x] = ids[n]+1; C[y, x] = RED if solid else 0
def field(sig, seed):
    f = ndi.gaussian_filter(np.random.default_rng(seed).standard_normal((W, W)), sig); return (f-f.mean())/f.std()
def line1d(n, sig, seed): f = ndi.gaussian_filter(np.random.default_rng(seed).standard_normal(n), sig); return (f-f.mean())/f.std()
Y0, Y1 = 24, 186
ys = np.arange(W); xs_ = 256 + 2.4*np.sin(ys/17.0) + 1.2*line1d(W, 6, 42); xc = xs_ + 1.6*line1d(W, 10, 41)     # brook centre, strip centre (follows the brook)
yy, xx = np.mgrid[0:W, 0:W].astype(float)
core = np.abs(xx - xc[:, None]); N3, N2, NP = field(4.0, 5), field(1.6, 6), field(6.0, 7)
half = np.maximum(3.0, 8.6 + 2.4*N3 + 0.8*N2)
fill = (core < half) | (core < 3.0)
fill |= (core >= half) & (core < half+2.6) & (np.random.default_rng(8).random((W, W)) < 0.26)
fill[:Y0] = False; fill[Y1:] = False
road = np.isin(G, [t['id']+1 for t in ts if t['category'] in ('path', 'bridge', 'ruin')])
usable = np.isin(G, GR) & (C == 0) & (ndi.distance_transform_edt(~road) > 2.2)
fill &= usable
# ---------- brook (2 wide) ----------
brook = {}
for y in range(Y0+2, 172):
    bx = int(round(xs_[y])); brook[y] = bx
# ---------- trail + ford ----------
def width_at(y):
    xs = np.where(fill[y, 225:290])[0]
    return (xs.max()-xs.min()) if len(xs) else 0
YF = max(range(122, 160), key=lambda y: min(width_at(y), width_at(y+1)))                  # cross where the forest is deepest
ford_cells = [(brook[YF], YF), (brook[YF]+1, YF), (brook[YF], YF+1), (brook[YF]+1, YF+1)]
def zigzag(x_start, x_end, y_start, y_end, step):
    """1-wide 4-connected trail from (x_start,y_start) to (x_end,y_end) with dog-legs so you can't see down it"""
    cells = []; x, y = x_start, y_start; dirn = 1 if x_end > x_start else -1
    while x != x_end:
        run = int(rng.integers(3, 6))
        for _ in range(run):
            if x == x_end: break
            cells.append((x, y)); x += dirn
        if x == x_end: break
        jog = int(rng.integers(-3, 4)); jog = jog if abs(y+jog-y_end) <= 5 else (1 if y_end > y else -1)*abs(jog or 2)
        for _ in range(abs(jog)): y += (1 if jog > 0 else -1); cells.append((x, y))
    while y != y_end: cells.append((x, y)); y += (1 if y_end > y else -1)
    cells.append((x, y)); return cells
bx = brook[YF]
fw = [x for x in range(bx-1, 200, -1) if not fill[YF, x] and not fill[YF, x-1] and not fill[YF, x-2]][:1]   # west edge of the strip
fe = [x for x in range(bx+2, 330) if not fill[YF, x] and not fill[YF, x+1] and not fill[YF, x+2]][:1]
x_west_edge, x_east_edge = fw[0], fe[0]
west = zigzag(x_west_edge, bx-1, YF-1 + int(rng.integers(-2, 3)), YF, 1)
east = zigzag(bx+2, x_east_edge, YF, YF-1 + int(rng.integers(-2, 3)), 1)
trail = set(west) | set(east)
# a clump of bushes just in front of each trailhead (the way in is a gap you have to notice)
# ---------- plant forest ----------
fill_f = fill.copy()
for (x, y) in trail:
    for dy in range(-1, 2):
        for dx in range(-1, 2):
            if (dx == 0 or dy == 0) and 0 <= y+dy < W and 0 <= x+dx < W: pass
    fill_f[y, x] = False
for y in brook:                                                   # brook bed (trees stay off it, with a 1-tile bank)
    for dx in (-1, 0, 1, 2): fill_f[y, brook[y]+dx] = False
done = np.zeros((W, W), bool)
for x in range(W):
    runs_start = True
    for y in range(W-1):
        if not fill_f[y, x] or done[y, x]:
            runs_start = True if not fill_f[y, x] else runs_start; continue
        pine = NP[y, x] > -0.35; dense = core[y, x] < half[y, x] - 0.6
        below = fill_f[y+1, x] and not done[y+1, x]; r = rng.random()
        if runs_start and rng.random() < 0.5 and dense:
            put(x, y, 'tree-short', True); done[y, x] = True; runs_start = False; continue
        runs_start = False
        if below and (dense or r < 0.35) and r < 0.92:
            put(x, y, 'tree-pine-top' if pine else 'tree-tall-top', True); put(x, y+1, 'tree-pine-trunk' if pine else 'tree-tall-trunk', True); done[y+1, x] = True
        elif dense: put(x, y, 'tree-short' if r < 0.75 else ('tree-bush' if r < 0.9 else 'tree-bush-berries'), True)
        else: put(x, y, ('tree-bush', 'tree-short', 'tree-bush-berries', 'tree-stump')[int(rng.integers(4))], True)
        done[y, x] = True
# ---------- carve brook, junction, ford, trail ----------
for y, bxx in brook.items():
    for dx in (0, 1): put(bxx+dx, y, 'water-river-v', True)
jx = brook[110] + 2
while G[110, jx] != ids['water-river-h']+1 and jx < 262: put(jx, 110, 'water-river-h', True); jx += 1                      # join the east-west river
put(brook[110], 110, 'water-river-h', True); put(brook[110]+1, 110, 'water-river-h', True)
for (x, y) in ford_cells: put(x, y, 'water-ford', False)
for i, (x, y) in enumerate(west + east):
    if (x, y) not in ford_cells: put(x, y, 'grass-flowered' if i % 6 == 3 else 'grass-plain-2', False)      # hidden: only the gap in the trees (and a few flowers) gives it away
# ---------- signs ----------
signs = []
def sign_at(x, y):
    for dy in range(0, 4):
        if np.isin(G[y+dy, x], GR) and C[y+dy, x] == 0: put(x, y+dy, 'sign', True); signs.append((x, y+dy)); return
for y in (44, 84, 124, 164):
    xe = int(min(x for x in range(200, 262) if fill_f[y, x]) - 3) if fill_f[y, 200:262].any() else 238
    sign_at(xe, y)
sign_at(x_west_edge-3, YF-4); sign_at(x_east_edge+3, YF-4)
# ---------- pointer stubs from the nearest ruin on each side to the trailheads ----------
L_ruins = [(o['name'], int(o['x']//32), int(o['y']//32)) for o in L['landmarks']['objects'] if o.get('type') == 'ruin']
grass_ok = np.isin(G, GR) & (C == 0)
free = ndi.distance_transform_edt(~np.isin(G, [ids[n]+1 for n in ('path-tile', 'path-gravel', 'path-dirt', 'path-grass')]))
stubs = []
def stub(src, target, length):
    cx, cy = src; dx, dy = target[0]-cx, target[1]-cy; n = math.hypot(dx, dy); ux, uy = dx/n, dy/n
    x, y = cx+ux*10, cy+uy*10; cells = []
    for i in range(length):
        x += ux; y += uy; gx, gy = int(round(x)), int(round(y))
        if not grass_ok[gy, gx] or (i >= 8 and free[gy, gx] < 4): break
        cells.append((gx, gy))
    full = []
    for a, b in zip(cells, cells[1:]):
        full.append(a)
        if a[0] != b[0] and a[1] != b[1]: full.append((b[0], a[1]))
    if cells: full.append(cells[-1])
    for i, (px, py) in enumerate(full):
        if i > len(full)*0.55 and rng.random() < 0.28: continue
        put(px, py, 'path-tile', False)
    return len(full)
tw, te = (x_west_edge, YF), (x_east_edge, YF)
rw = min([r for r in L_ruins if r[1] < 256], key=lambda r: math.hypot(r[1]-tw[0], r[2]-tw[1])); re_ = min([r for r in L_ruins if r[1] > 256], key=lambda r: math.hypot(r[1]-te[0], r[2]-te[1]))
lens = (stub((rw[1], rw[2]), tw, 22), stub((re_[1], re_[2]), te, 22))
# ---------- objects ----------
oid = m['nextobjectid']
def obj(name, typ, x, y, w=0, h=0, point=True, **props):
    global oid
    o = {"id": oid, "name": name, "type": typ, "x": x, "y": y, "width": w, "height": h, "rotation": 0, "visible": True,
         "properties": [{"name": k, "type": ("bool" if isinstance(v, bool) else "int" if isinstance(v, int) else "string"), "value": v} for k, v in props.items()]}
    if point: o["point"] = True
    L['landmarks']['objects'].append(o); oid += 1
x_lo = int(min(x for x in range(200, 262) if fill_f[Y0:Y1, x].any())); x_hi = int(max(x for x in range(256, 320) if fill_f[Y0:Y1, x].any()))
obj('zone3_zone6_buffer', 'buffer', x_lo*32, Y0*32, (x_hi-x_lo)*32, (Y1-Y0)*32, point=False, no_spawn=True, leash=True)
obj('border_ford', 'ford', (bx+1)*32, YF*32+32, secret=True, zones='3-6')
obj('border_trail_west', 'trailhead', x_west_edge*32+16, west[0][1]*32+16, side='zone3', pointer_from=rw[0])
obj('border_trail_east', 'trailhead', x_east_edge*32+16, east[-1][1]*32+16, side='zone6', pointer_from=re_[0])
for i, (sx, sy) in enumerate(signs): obj(f'border_sign_{i+1}', 'sign', sx*32+16, sy*32+16, text='danger ahead')
m['nextobjectid'] = oid
L['ground']['data'] = G.flatten().tolist(); L['collision']['data'] = C.flatten().tolist()
for t in m['tilesets']: t['tilecount'] = max(t['tilecount'], 192); t['imageheight'] = max(t['imageheight'], 768)
json.dump(m, open(outp, 'w'), separators=(',', ':'))
walk = (C == 0); lab, n = ndi.label(walk); sp = lab[256, 254]
print('ford', ford_cells, 'west edge', x_west_edge, 'east edge', x_east_edge, 'stub lengths', lens, 'pointer ruins', rw[0], re_[0])
print('west trailhead reachable from spawn:', lab[west[0][1], west[0][0]] == sp, ' east trail reachable:', lab[east[-1][1], east[-1][0]] == sp)
