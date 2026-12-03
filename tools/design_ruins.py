"""Ruins (two-gate / one-gate / L / J) + pointer paths for zones 3-6.
Usage: design_ruins.py <in.tmj> <out.tmj> <tileset.json> [report.json]"""
import sys, json, math, numpy as np
from scipy import ndimage as ndi
import os
inp, outp, tsj = sys.argv[1:4]; rep = sys.argv[4] if len(sys.argv) > 4 else None
KEEP = json.load(open(os.environ['KEEP'])) if os.environ.get('KEEP') else []        # re-use already approved sites
EXCL = tuple(int(v) for v in os.environ['EXCL'].split(',')) if os.environ.get('EXCL') else None   # x0,y0,x1,y1 no-ruin box
m = json.load(open(inp)); W = m['width']
ts = json.load(open(tsj))['tiles']; ids = {t['name']: t['id'] for t in ts}
L = {l['name']: l for l in m['layers']}
G = np.array(L['ground']['data']).reshape(W, W); C = np.array(L['collision']['data']).reshape(W, W); RED = 81
rng = np.random.default_rng(2026)
GR = {ids[n]+1 for n in ('grass-plain', 'grass-plain-2', 'grass-flowered', 'grass-tall')}
grass = np.isin(G, list(GR)) & (C == 0)
def put(x, y, n, solid):
    G[y, x] = ids[n]+1; C[y, x] = RED if solid else 0
# ---------------- templates (True = wall) ----------------
P = 2                                                   # padding so a 2-deep flagstone apron fits outside gates
def pad(a, pil, fl):
    h, w = a.shape; A = np.zeros((h+2*P, w+2*P), bool); A[P:P+h, P:P+w] = a
    F = np.zeros_like(A); F[:fl.shape[0], :fl.shape[1]] = fl if fl.shape == (h+2*P, w+2*P) else False
    return A, {(r+P, c+P) for r, c in pil}
def rect(w, h): a = np.zeros((h, w), bool); a[0, :] = a[-1, :] = a[:, 0] = a[:, -1] = True; return a
def two_gate():                      # 13x9 hall, 3-wide gates in the middle of the west and east walls
    a = rect(13, 9); a[3:6, 0] = False; a[3:6, -1] = False
    A, pil = pad(a, {(3, 4), (3, 8), (5, 4), (5, 8)}, np.zeros((1, 1), bool))
    F = np.zeros_like(A); F[P+1:P+8, P+1:P+12] = True; F[P+3:P+6, 0:P+1] = True; F[P+3:P+6, P+12:] = True
    return A, pil, F
def one_gate():                      # 11x9 keep, single 3-wide gate on the east wall
    a = rect(11, 9); a[3:6, -1] = False
    A, pil = pad(a, {(2, 3), (6, 3)}, np.zeros((1, 1), bool))
    F = np.zeros_like(A); F[P+1:P+8, P+1:P+10] = True; F[P+3:P+6, P+10:] = True
    return A, pil, F
def l_shape():                       # long stem (left) + foot (bottom); open quadrant is up-right
    a = np.zeros((13, 12), bool); a[:, 0] = True; a[-1, :] = True
    A, pil = pad(a, {(1, 3), (8, 6)}, np.zeros((1, 1), bool))
    F = np.zeros_like(A); F[P+6:P+12, P+1:P+7] = True
    return A, pil, F
def j_shape():                       # short stem (right) + long foot with a hook at the left; open quadrant is up-left
    a = np.zeros((10, 14), bool); a[:, 13] = True; a[-1, :] = True; a[6:10, 0] = True
    A, pil = pad(a, {(2, 9), (5, 5)}, np.zeros((1, 1), bool))
    F = np.zeros_like(A); F[P+4:P+9, P+6:P+13] = True
    return A, pil, F
TPL = {'two_gate': two_gate, 'one_gate': one_gate, 'L': l_shape, 'J': j_shape}
OPEN = {'two_gate': (1, 0), 'one_gate': (1, 0), 'L': (1, -1), 'J': (-1, -1)}
def rot_cells(cells, shape, k):
    h, w = shape; out = set()
    for (r, c) in cells:
        rr, cc, hh, ww = r, c, h, w
        for _ in range(k): rr, cc, hh, ww = cc, hh-1-rr, ww, hh
        out.add((rr, cc))
    return out
def build(kind, toward):
    a, pil, fl = TPL[kind](); od = OPEN[kind]; best = None
    for k in range(4):
        o = od
        for _ in range(k): o = (-o[1], o[0])
        s = o[0]*toward[0] + o[1]*toward[1]
        if best is None or s > best[0]: best = (s, k)
    k = best[1]; return np.rot90(a, -k), rot_cells(pil, a.shape, k), np.rot90(fl, -k), k
# ---------------- terrain / constraints ----------------
isl = {}
for z in (3, 4, 5, 6):
    isl[z] = [((o['x']+o['width']/2)/32, (o['y']+o['height']/2)/32) for l in L.values() if l['type'] == 'objectgroup' for o in l['objects'] if o.get('type') == 'island' and o['name'].startswith(f'zone{z}')]
camps = {z: [] for z in (3, 4, 5, 6)}; mb = {}
for o in L['spawns']['objects']:
    p = ((o['x']//32), (o['y']//32)); z = [q['value'] for q in o['properties'] if q['name'] == 'zone_id'][0]
    if o['type'] == 'faction_camp': camps[z].append(p)
    elif o['type'] == 'miniboss': mb[z] = p
dtg = ndi.distance_transform_edt(grass)
ok = dtg >= 4
ok[:45] = ok[-45:] = False; ok[:, :45] = ok[:, -45:] = False
Z2 = (131, 180, 371, 353)
REG = {3: (45, 45, 255, 258), 4: (45, 260, 255, 466), 5: (257, 260, 466, 466), 6: (257, 45, 466, 258)}
def blocked_area(x, y):
    if Z2[0]-16 <= x <= Z2[2]+16 and Z2[1]-16 <= y <= Z2[3]+16: return True      # forest ring + zone 2
    if min(math.hypot(x-cx, y-cy) for cx in (0, 511) for cy in (0, 511)) < 60: return True
    return False
TOWN = (256, 256)
ruins = []; paths = []
def fits(x0, y0, h, w, margin=1):
    if x0-margin < 0 or y0-margin < 0 or x0+w+margin >= W or y0+h+margin >= W: return False
    return bool(grass[y0-margin:y0+h+margin, x0-margin:x0+w+margin].all())
KINDS = ['two_gate', 'two_gate', 'one_gate', 'one_gate', 'L', 'J']
def excluded(x, y): return EXCL is not None and EXCL[0] <= x <= EXCL[2] and EXCL[1] <= y <= EXCL[3]
for z in (3, 4, 5, 6):
    kinds = [str(k) for k in rng.permutation(KINDS)]; x0r, y0r, x1r, y1r = REG[z]; placed = []
    for kr in [k for k in KEEP if k['zone'] == z and not excluded(k['x'], k['y'])]:           # keep approved sites
        x, y = kr['x'], kr['y']; cx_, cy_ = min(camps[z], key=lambda p: math.hypot(x-p[0], y-p[1]))
        toward = (cx_-x, cy_-y); n = math.hypot(*toward); toward = (toward[0]/n, toward[1]/n)
        a, pil, fl, k = build(kr['kind'], toward); h, w = a.shape
        ruins.append(dict(zone=z, kind=kr['kind'], cx=x, cy=y, x0=x-w//2, y0=y-h//2, w=w, h=h, rot=k, camp=(cx_, cy_), camp_dist=kr['camp_dist'], a=a, pil=pil, fl=fl))
        placed.append((x, y)); kinds.remove(kr['kind'])
    tries = 0
    while kinds and tries < 20000:
        tries += 1
        x = int(rng.integers(x0r, x1r)); y = int(rng.integers(y0r, y1r))
        if not ok[y, x] or blocked_area(x, y) or excluded(x, y): continue
        dc = min(math.hypot(x-cx, y-cy) for cx, cy in camps[z])
        if not (30 <= dc <= 80): continue
        if math.hypot(x-mb[z][0], y-mb[z][1]) < 45: continue
        if any(math.hypot(x-rx, y-ry) < 38 for rx, ry in placed): continue
        if any(x0-14 <= x <= x1+14 and y0-14 <= y <= y1+14 for (x0, y0, x1, y1) in [(ix-26, iy-26, ix+26, iy+26) for ix, iy in isl[z]]): continue
        cx_, cy_ = min(camps[z], key=lambda p: math.hypot(x-p[0], y-p[1]))
        toward = (cx_-x, cy_-y); n = math.hypot(*toward); toward = (toward[0]/n, toward[1]/n)
        kind = kinds[0]; a, pil, fl, k = build(kind, toward); h, w = a.shape
        x0, y0 = x-w//2, y-h//2
        if not fits(x0, y0, h, w): continue
        kinds.pop(0); placed.append((x, y))
        ruins.append(dict(zone=z, kind=kind, cx=x, cy=y, x0=x0, y0=y0, w=w, h=h, rot=k, camp=(cx_, cy_), camp_dist=round(dc), a=a, pil=pil, fl=fl))
    if kinds: print('zone', z, 'could not place', kinds)
# ---------------- paint ruins ----------------
def paint(r):
    a, pil, x0, y0 = r['a'], r['pil'], r['x0'], r['y0']; h, w = a.shape
    fl = r['fl']
    for yy in range(h):                                                 # flagstone floors / apron
        for xx in range(w):
            if fl[yy, xx] and not a[yy, xx] and rng.random() < 0.95: put(x0+xx, y0+yy, 'ruin-floor' if rng.random() < .55 else 'ruin-floor-mossy', False)
    for yy in range(h):
        for xx in range(w):
            if not a[yy, xx]: continue
            up = yy > 0 and a[yy-1, xx]; dn = yy < h-1 and a[yy+1, xx]; lf = xx > 0 and a[yy, xx-1]; rt = xx < w-1 and a[yy, xx+1]
            horiz = lf or rt; vert = up or dn
            if horiz and vert or not (horiz or vert): n = 'ruin-pillar' if rng.random() < .75 else 'ruin-pillar-broken'
            elif horiz and (lf and rt): n = 'ruin-wall-h-broken' if rng.random() < .22 else 'ruin-wall-h'
            elif vert and (up and dn): n = 'ruin-wall-v-broken' if rng.random() < .22 else 'ruin-wall-v'
            else: n = 'ruin-pillar-broken'                                  # wall ends
            put(x0+xx, y0+yy, n, True)
    for (rr, cc) in pil:
        if 0 <= rr < h and 0 <= cc < w and not a[rr, cc]: put(x0+cc, y0+rr, 'ruin-pillar' if rng.random() < .6 else 'ruin-pillar-broken', True)
    for _ in range(9):                                                  # rubble round the outside (solid but small)
        ang = rng.random()*2*math.pi; d = max(w, h)/2+rng.integers(1, 4); rx = int(r['cx']+math.cos(ang)*d*1.0); ry = int(r['cy']+math.sin(ang)*d*0.8)
        if 0 <= rx < W and 0 <= ry < W and grass[ry, rx] and G[ry, rx] in GR: put(rx, ry, 'ruin-rubble', True)
for r in ruins: paint(r)
# ---------------- pointer paths (never connect) ----------------
road = np.isin(G, [t['id']+1 for t in ts if t['category'] in ('path', 'bridge')]) & ~np.isin(G, [ids[n]+1 for n in ('path-tile', 'path-tile-dark')])
free_ok = (ndi.distance_transform_edt(~((~grass) & ~np.isin(G, [ids[n]+1 for n in ('ruin-floor', 'ruin-floor-mossy')]))) )
occupied = np.zeros((W, W), bool)
for r in ruins: occupied[r['y0']-6:r['y0']+r['h']+6, r['x0']-6:r['x0']+r['w']+6] = True
stubs = []
def stub(r, target, style, length):
    cx, cy = r['cx'], r['cy']; dx, dy = target[0]-cx, target[1]-cy; n = math.hypot(dx, dy); ux, uy = dx/n, dy/n
    # leave from the ruin's boundary in that direction
    px, py = cx+ux*(max(r['w'], r['h'])/2+2.5), cy+uy*(max(r['w'], r['h'])/2+2.5)
    best = None
    for off in (0, 25, -25, 50, -50, 75, -75):                         # try other bearings if the straight line is blocked
        ang = math.atan2(uy, ux)+math.radians(off); vx, vy = math.cos(ang), math.sin(ang)
        x, y = px, py; cells = []; drift = (rng.random()-0.5)*0.10
        for i in range(length):
            ang += drift/6; vx, vy = math.cos(ang), math.sin(ang); x += vx; y += vy
            gx, gy = int(round(x)), int(round(y))
            if not (0 <= gx < W and 0 <= gy < W): break
            if not grass[gy, gx] or (i >= 5 and (free_ok[gy, gx] < 3 or occupied[gy, gx])): break
            if math.hypot(gx-TOWN[0], gy-TOWN[1]) < 40: break
            cells.append((gx, gy))
        if best is None or len(cells) > len(best): best = cells
        if len(cells) >= length*0.9: break
    cells = best or []
    # 4-connect the stair steps so the path reads as a path
    full = []
    for (a, b) in zip(cells, cells[1:]):
        full.append(a)
        if a[0] != b[0] and a[1] != b[1]: full.append((b[0], a[1]))
    if cells: full.append(cells[-1])
    return full, style
for r in ruins:
    z = r['zone']; tw = min(isl[z], key=lambda p: math.hypot(r['cx']-p[0], r['cy']-p[1]))
    for target, style, ln in ((tw, 'path-tile', int(rng.integers(16, 26))), (TOWN, 'path-gravel', int(rng.integers(16, 26)))):
        cells, st = stub(r, target, style, ln)
        # keep stubs from touching each other or other ruins / roads
        cells = [c for c in cells if not (occupied[c[1], c[0]] and not (abs(c[0]-r['cx']) < r['w']/2+8 and abs(c[1]-r['cy']) < r['h']/2+8))]
        cells = [c for c in cells if not any(math.hypot(c[0]-q[0], c[1]-q[1]) < 5 for s in stubs for q in s[0])]
        for i, (x, y) in enumerate(cells):
            if i > len(cells)*0.55 and rng.random() < 0.28: continue          # the old road fades out
            G[y, x] = ids[st]+1; C[y, x] = 0
        if cells: stubs.append((cells, st, r['zone']))
        r.setdefault('paths', []).append((st, len(cells), 'tower' if target is tw else 'town'))
        for (x, y) in cells: occupied[max(0, y-2):y+3, max(0, x-2):x+3] |= False
# ---------------- objects: one ruin marker each, on landmarks ----------------
oid = m['nextobjectid']
for i, r in enumerate(ruins):
    nm = f"z{r['zone']}_ruin_{i % 6 + 1}_{r['kind']}"
    L['landmarks']['objects'].append({"id": oid, "name": nm, "type": "ruin", "point": True, "x": r['cx']*32+16, "y": r['cy']*32+16, "width": 0, "height": 0, "rotation": 0, "visible": True,
        "properties": [{"name": "zone_id", "type": "int", "value": r['zone']}, {"name": "shape", "type": "string", "value": r['kind']}]}); oid += 1; r['name'] = nm
m['nextobjectid'] = oid
L['ground']['data'] = G.flatten().tolist(); L['collision']['data'] = C.flatten().tolist()
for t in m['tilesets']: t['tilecount'] = max(t['tilecount'], 192); t['imageheight'] = max(t['imageheight'], 768)
json.dump(m, open(outp, 'w'), separators=(',', ':'))
out = [dict(name=r['name'], zone=r['zone'], kind=r['kind'], x=r['cx'], y=r['cy'], w=r['w'], h=r['h'], camp_dist=r['camp_dist'], paths=r['paths']) for r in ruins]
if rep: json.dump(out, open(rep, 'w'), indent=1)
for o in out: print(o)
