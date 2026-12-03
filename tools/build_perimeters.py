"""Village stone wall + tutorial wooden fence + zone-2 forest ring.
Usage: build_perimeters.py <in.tmj> <out.tmj> <tileset.json>"""
import sys, json, math, numpy as np
from scipy import ndimage as ndi
inp, outp, tsj = sys.argv[1:4]
m = json.load(open(inp)); W = m['width']
ts = json.load(open(tsj))['tiles']; ids = {t['name']: t['id'] for t in ts}; cat = {t['id']: t['category'] for t in ts}
L = {l['name']: l for l in m['layers']}
G = np.array(L['ground']['data']).reshape(W, W); C = np.array(L['collision']['data']).reshape(W, W); RED = 81
rng = np.random.default_rng(11)
GR = {ids[n]+1 for n in ('grass-plain', 'grass-plain-2', 'grass-flowered', 'grass-tall')}
def isgrass(x, y): return int(G[y, x]) in GR
def put(x, y, n):
    G[y, x] = ids[n] + 1; C[y, x] = RED
report = {}
# ================= 1. village wall =================
X0, X1, Y0, Y1 = 234, 279, 237, 268
cells = {}
for x in range(X0, X1+1):
    cells[(x, Y0)] = 'h'; cells[(x, Y1)] = 'h'
for y in range(Y0, Y1+1):
    cells[(X0, y)] = 'v'; cells[(X1, y)] = 'v'
gate_cells = set()
for (x, y), k in cells.items():
    if not isgrass(x, y): gate_cells.add((x, y))               # roads cross the wall -> gate
for (x, y), k in cells.items():
    if (x, y) in gate_cells: continue
    put(x, y, 'fence-stone-high-h' if k == 'h' else 'fence-stone-high-v')
for (x, y) in [(X0, Y0), (X1, Y0), (X0, Y1), (X1, Y1)]: put(x, y, 'wall-pillar')
for (x, y) in gate_cells:                                      # gate posts on both sides of each opening
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        q = (x+dx, y+dy)
        if q in cells and q not in gate_cells: put(q[0], q[1], 'wall-pillar')
report['village_gates'] = sorted(gate_cells)
# ================= 2. tutorial fence =================
o = L['zone1']['objects'][0]
poly = [((p['x']+o['x'])/32, (p['y']+o['y'])/32) for p in o['polygon']]
fence = {}
for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
    n = int(max(abs(bx-ax), abs(by-ay))*2)+1
    for i in range(n+1):
        t = i/n; x = int(math.floor(ax+(bx-ax)*t)); y = int(math.floor(ay+(by-ay)*t))
        fence[(x, y)] = 'h' if abs(bx-ax) >= abs(by-ay) else 'v'
fgaps = []
for (x, y), k in fence.items():
    if not isgrass(x, y) or C[y, x]: fgaps.append((x, y)); continue
    put(x, y, 'fence-wood-low-h' if k == 'h' else 'fence-wood-low-v')
report['fence_cells'] = len(fence) - len(fgaps); report['fence_skipped_water_or_road'] = len(fgaps)
# ================= 3. zone-2 forest ring =================
z2 = next(ob for ob in L['zone2']['objects'] if ob['name'] == 'zone2')
fx0, fy0 = z2['x']/32, z2['y']/32; fx1, fy1 = fx0+z2['width']/32, fy0+z2['height']/32
yy, xx = np.mgrid[0:W, 0:W].astype(float)
sd = np.minimum.reduce([xx-fx0, fx1-xx, yy-fy0, fy1-yy])          # >0 inside the rectangle
inside = (xx >= fx0) & (xx <= fx1) & (yy >= fy0) & (yy <= fy1)
sd = np.where(inside, sd, -np.hypot(np.maximum.reduce([fx0-xx, xx-fx1, 0*xx]), np.maximum.reduce([fy0-yy, yy-fy1, 0*yy])))
def field(sig, seed):
    f = ndi.gaussian_filter(np.random.default_rng(seed).standard_normal((W, W)), sig); return (f-f.mean())/f.std()
N1, N2, NP, N3 = field(6.0, 1), field(1.6, 2), field(7.0, 3), field(3.5, 4)
centre = 0.6 + 1.4*N1                                           # the wall wanders in and out of the rectangle line
core = np.abs(sd - centre)
half = np.maximum(1.4, 3.4 + 1.9*N3 + 0.8*N2)                   # varying thickness: ~3 to ~12 tiles
fill = (core < half) | (core < 1.5)                             # always a solid spine
fringe = (core >= half) & (core < half + 2.6) & (np.random.default_rng(5).random((W, W)) < 0.28)
fill |= fringe
fill &= (sd > -9) & (sd < 10)
# keep roads/bridges/water free; leave a corridor round roads and bridges
road = np.isin(G, [t['id']+1 for t in ts if t['category'] in ('path', 'bridge')])
free = ndi.distance_transform_edt(~road) > 2.5
usable = np.isin(G, list(GR)) & (C == 0) & free
# designed trail gaps (3 wide)
gaps = [('N', 190), ('N', 285), ('S', 175), ('S', 290), ('W', 215), ('W', 305), ('E', 215), ('E', 300)]
for side, p in gaps:
    for k in range(-1, 2):
        if side in 'NS': X, Y = p+k, (fy0 if side == 'N' else fy1)
        else: X, Y = (fx0 if side == 'W' else fx1), p+k
        d2 = np.hypot(xx-X, yy-Y); fill &= ~((d2 < 9.5) & ((np.abs(xx-X) < 1.6) if side in 'NS' else (np.abs(yy-Y) < 1.6)))
fill &= usable
fill[:30] = False; fill[:, :30] = False
# species: broadleaf vs pine patches, tall trees as 2-tile stacks
done = np.zeros((W, W), bool); n_tree = 0
for x in range(W):
    runs_start = True
    for y in range(W-1):
        if not fill[y, x] or done[y, x]:
            runs_start = True if not fill[y, x] else runs_start; continue
        pine = NP[y, x] > 0.15; dense = core[y, x] < half[y, x] - 0.6
        below = fill[y+1, x] and not done[y+1, x]
        r = rng.random()
        if runs_start and rng.random() < 0.5 and dense:      # stagger neighbouring columns
            put(x, y, 'tree-short'); done[y, x] = True; runs_start = False; continue
        runs_start = False
        if below and (dense or r < 0.35) and r < 0.9:
            put(x, y, 'tree-pine-top' if pine else 'tree-tall-top'); put(x, y+1, 'tree-pine-trunk' if pine else 'tree-tall-trunk'); done[y+1, x] = True
        elif dense:
            put(x, y, 'tree-short' if r < 0.75 else ('tree-bush' if r < 0.9 else 'tree-bush-berries'))
        else:
            put(x, y, ('tree-bush', 'tree-short', 'tree-bush-berries', 'tree-stump')[int(rng.random()*4)])
        done[y, x] = True
report['forest_cells'] = int(done.sum())
for t in m['tilesets']: t['tilecount'] = max(t['tilecount'], 192); t['imageheight'] = max(t['imageheight'], 768)
L['ground']['data'] = G.flatten().tolist(); L['collision']['data'] = C.flatten().tolist()
json.dump(m, open(outp, 'w'), separators=(',', ':'))
print(report)
# ================= reachability check =================
walk = (C == 0)
lab, n = ndi.label(walk)
sp = lab[256, 254]
pts = {o2['name']: (int(o2['x']//32), int(o2['y']//32)+2) for l in ('spawns',) for o2 in L[l]['objects']}
bad = [k for k, (x, y) in pts.items() if lab[y, x] != sp]
print('unreachable from spawn (walk-only, incl. over bridges):', bad)
