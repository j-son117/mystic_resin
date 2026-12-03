"""Builds the ocean (west coast), lakes and rivers of main_world.tmj.

usage: python3 build_water.py <in.tmj> <out.tmj> [tileset.png for previews] [preview_dir]

Writes the `ground` layer (water, shores, sand beaches, grass, bridges) and the `collision`
layer (red marker tile on every water cell). Everything else in the map is left alone.
Deterministic: the same input gives the same world (change SEED for a different one).
"""
import json, re, sys, random, math
import numpy as np
from scipy import ndimage as ndi

SRC, DST = sys.argv[1], sys.argv[2]
TILESET = sys.argv[3] if len(sys.argv) > 3 else None
PREVIEW = sys.argv[4] if len(sys.argv) > 4 else None
SEED = 7
W = H = 512
rng = random.Random(SEED)
nrng = np.random.default_rng(SEED)

# ---- tile ids (0-based ids from tileset_overworld.json; Tiled gid = id + 1) -------------------
WATER = (0, 1); RIVER_H, RIVER_V = 2, 3
SHORE = {'n': 4, 'e': 5, 's': 6, 'w': 7}
SHORE_CAPE = {'ne': 8, 'se': 9, 'sw': 10, 'nw': 11}
SHORE_ELL = {'ne': 91, 'se': 92, 'sw': 93, 'nw': 94}
SAND = (16, 17); GRASS = (20, 21); FLOWERS = 22
EDGE = {'n': 24, 'e': 25, 's': 26, 'w': 27}
EDGE_CAPE = {'ne': 95, 'se': 96, 'sw': 97, 'nw': 98}
EDGE_ELL = {'ne': 99, 'se': 100, 'sw': 101, 'nw': 102}
BRIDGE_H, BRIDGE_V = 38, 39          # deck runs east-west (h) / north-south (v)
MARK_RED = 80                        # collision marker tile
TUT = (222, 222, 290, 290)           # tutorial zone box (x0, y0, x1, y1): kept dry

# ---- helpers ------------------------------------------------------------------------------------
D4 = {'n': (0, -1), 'e': (1, 0), 's': (0, 1), 'w': (-1, 0)}
DG = {'ne': (1, -1), 'se': (1, 1), 'sw': (-1, 1), 'nw': (-1, -1)}
COVER = {'n': ('ne', 'nw'), 'e': ('ne', 'se'), 's': ('se', 'sw'), 'w': ('sw', 'nw')}
OPP = {'ne': 'sw', 'se': 'nw', 'sw': 'ne', 'nw': 'se'}
S3 = np.ones((3, 3), bool)

def classify(P, x, y):
    """P = padded bool array marking the 'other' terrain. Returns which transition tile cell (x,y) needs."""
    sides = [k for k, (dx, dy) in D4.items() if P[y + 1 + dy, x + 1 + dx]]
    diags = [k for k, (dx, dy) in DG.items() if P[y + 1 + dy, x + 1 + dx]]
    if not sides:
        if not diags: return ('plain',)
        return ('cape', diags[0]) if len(diags) == 1 else None
    if len(sides) == 1:
        return ('edge', sides[0]) if all(k in COVER[sides[0]] for k in diags) else None
    if len(sides) == 2 and not ({'n', 's'} <= set(sides) or {'e', 'w'} <= set(sides)):
        corner = ('n' if 'n' in sides else 's') + ('e' if 'e' in sides else 'w')
        return ('ell', corner) if OPP[corner] not in diags else None
    return None

def smooth_field(seed, cells=12):
    g = np.random.default_rng(seed).random((cells, cells))
    f = ndi.zoom(g, (H / cells, W / cells), order=3)[:H, :W]
    return (f - f.min()) / (f.max() - f.min())

# ---- load map -----------------------------------------------------------------------------------
d = json.load(open(SRC))
layers = {l['name']: l for l in d['layers']}
old_ground = np.array(layers['ground']['data']).reshape(H, W)

# ---- 1. ocean (west coast) + lakes ---------------------------------------------------------------
ys = np.arange(H); xs = np.arange(W)
coast = 44 + 8 * np.sin(ys / 41 + 0.7) + 5 * np.sin(ys / 17 + 2.1) + 4 * np.sin(ys / 83 + 4.0)
for cy, amp, wid in ((70, 10, 22), (190, -9, 24), (300, 12, 28), (410, 16, 24), (480, -8, 20)):
    coast += amp * np.exp(-((ys - cy) / wid) ** 2)
BIG = xs[None, :] < coast[:, None]

LAKES = {
    'nw': (120, 110, 28, 20), 'ne': (400, 100, 30, 22), 'sw': (110, 400, 26, 20), 'se': (410, 410, 30, 22),
    'e': (462, 255, 13, 10), 'w': (82, 258, 9, 7),
    'nw2': (180, 52, 11, 7), 'ne2': (335, 150, 12, 8), 'sw2': (190, 462, 12, 8), 'se2': (335, 452, 11, 8),
    'rN': (214, 200, 9, 6), 'rE': (316, 198, 7, 5), 'rS': (306, 314, 10, 7), 'rW': (196, 322, 7, 5),
}
YY, XX = np.mgrid[0:H, 0:W]
for (cx, cy, rx, ry) in ((20, 205, 3, 4), (14, 332, 4, 3), (26, 445, 3, 3)):      # small islands off the coast
    BIG &= ~(((XX - cx) / rx) ** 2 + ((YY - cy) / ry) ** 2 < 1)
for i, (name, (cx, cy, rx, ry)) in enumerate(LAKES.items()):
    th = np.arctan2((YY - cy) / ry, (XX - cx) / rx)
    p = [rng.uniform(0, 6.28) for _ in range(3)]
    r = 1 + 0.16 * np.sin(2 * th + p[0]) + 0.11 * np.sin(3 * th + p[1]) + 0.07 * np.sin(5 * th + p[2])
    BIG |= ((XX - cx) / rx) ** 2 + ((YY - cy) / ry) ** 2 < r ** 2

# ---- 2. rivers (always 2 tiles wide, built from straight pieces) --------------------------------
def route(a, b):
    """Smooth meandering centre line from a to b, turned into a 4-connected list of cells."""
    from scipy.interpolate import PchipInterpolator
    (x0, y0), (x1, y1) = a, b
    L = math.hypot(x1 - x0, y1 - y0); n = max(3, int(L / 14))
    nx, ny = -(y1 - y0) / L, (x1 - x0) / L
    off = np.cumsum([rng.uniform(-1, 1) for _ in range(n + 1)]); off -= np.linspace(off[0], off[-1], n + 1)
    amp = min(9.0, 0.06 * L + 3) / max(1e-6, np.abs(off).max())
    ts = np.linspace(0, 1, n + 1)
    px = x0 + (x1 - x0) * ts + nx * off * amp * np.sin(np.pi * ts) ** 0.6
    py = y0 + (y1 - y0) * ts + ny * off * amp * np.sin(np.pi * ts) ** 0.6
    tt = np.linspace(0, 1, int(L * 3))
    fx, fy = PchipInterpolator(ts, px)(tt), PchipInterpolator(ts, py)(tt)
    pts = [(int(round(min(max(x, 3), W - 5))), int(round(min(max(y, 3), H - 5)))) for x, y in zip(fx, fy)]
    path = [pts[0]]
    for (x, y) in pts[1:]:
        cx, cy = path[-1]
        while (cx, cy) != (x, y):                 # connect with single 4-neighbour steps
            if abs(x - cx) >= abs(y - cy) and x != cx: cx += 1 if x > cx else -1
            else: cy += 1 if y > cy else -1
            if path[-1] != (cx, cy): path.append((cx, cy))
    return path

def center(n): return LAKES[n][:2]
ocean = lambda y: (3, y)
RIVERS = [('nw', ocean(100)), ('ne', 'nw'), ('sw', ocean(420)), ('se', 'sw'), ('e', 'ne'), ('e', 'se'),
          ('rN', 'nw'), ('rS', 'se'), ('nw2', 'nw'), ('sw2', 'sw'), ('w', ocean(262)), ('ne2', 'ne'),
          ('se2', 'se'), ('rW', 'sw'), ('rE', 'ne2')]

def paint(path):
    o = np.zeros((H, W), np.uint8)
    for i, (x, y) in enumerate(path):
        din = (x - path[i-1][0], y - path[i-1][1]) if i > 0 else None
        dout = (path[i+1][0] - x, path[i+1][1] - y) if i < len(path) - 1 else None
        if din and dout and din != dout: kind = 3
        else:
            dd = dout or din
            kind = 1 if dd[0] != 0 else 2
        for ddx in (0, 1):
            for ddy in (0, 1):
                cx, cy = min(x + ddx, W - 1), min(y + ddy, H - 1)
                o[cy, cx] = kind if o[cy, cx] in (0, kind) else 3
    return o

def hits_tutorial(m, margin=6):
    x0, y0, x1, y1 = TUT
    return m[y0 - margin:y1 + margin, x0 - margin:x1 + margin].any()

ORIENT = np.zeros((H, W), np.uint8); PATHS = []
for a, b in RIVERS:
    A = center(a); B = center(b) if isinstance(b, str) else b
    for attempt in range(400):
        path = route(A, B); o = paint(path)
        if not hits_tutorial(o): break
    else: raise SystemExit(f'could not route {a}->{b} around the tutorial')
    merge = (ORIENT > 0) & (o > 0) & (ORIENT != o)
    ORIENT = np.where(o > 0, o, ORIENT); ORIENT[merge] = 3
    PATHS.append((a, path, o))
RIVER = ORIENT > 0
assert not hits_tutorial(BIG, 4), 'a lake reaches the tutorial'

# ---- 3. clean the shoreline so every water cell has a matching tile --------------------------
def land_mask(): return ~(BIG | RIVER)

def relax_water():
    for _ in range(300):
        land = land_mask(); P = np.pad(land, 1, mode='edge')
        by, bx = np.nonzero(BIG & ndi.binary_dilation(land, S3))
        bad = [(x, y) for x, y in zip(bx, by) if classify(P, x, y) is None]
        if not bad: return 0
        for x, y in bad: BIG[y, x] = False
    return len(bad)

for _ in range(5):
    lab, n = ndi.label(BIG)
    for i in range(1, n + 1):
        m = lab == i
        if m.sum() < 30: BIG[m] = False
    if relax_water() == 0 and not ((ndi.label(BIG)[1] and False)): pass
left = relax_water()
print('water cells without a matching tile after cleanup:', left)

# ---- 4. sand beaches ----------------------------------------------------------------------------
dist = ndi.distance_transform_edt(~BIG)
bw = 2.4 + 2.2 * smooth_field(SEED + 1) + np.where(XX < 170, 1.5, 0.0)
SANDM = (dist > 0) & (dist <= bw) & land_mask()
near_water = ndi.binary_dilation(BIG, S3)

def relax_sand():
    global SANDM
    for _ in range(400):
        land = land_mask(); grass = land & ~SANDM; P = np.pad(grass, 1, mode='edge')
        by, bx = np.nonzero(SANDM & ndi.binary_dilation(grass, S3))
        bad = [(x, y) for x, y in zip(bx, by) if classify(P, x, y) is None]
        if not bad: return 0
        for x, y in bad:
            if near_water[y, x]:
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < W and 0 <= ny < H and grass[ny, nx]: SANDM[ny, nx] = True
            else: SANDM[y, x] = False
    return len(bad)

left = relax_sand()
print('sand cells without a matching tile after cleanup:', left)

# ---- 5. assign tiles ----------------------------------------------------------------------------
tile = np.full((H, W), -1, np.int32)
land = land_mask(); P_land = np.pad(land, 1, mode='edge')
grass_m = land & ~SANDM; P_grass = np.pad(grass_m, 1, mode='edge')
gr = np.random.default_rng(SEED + 2)
unmatched = 0
for y in range(H):
    for x in range(W):
        if BIG[y, x]:
            c = classify(P_land, x, y)
            if c is None: unmatched += 1; c = ('plain',)
            k = c[0]
            tile[y, x] = (WATER[(x + y) % 2] if k == 'plain' else SHORE[c[1]] if k == 'edge'
                          else SHORE_CAPE[c[1]] if k == 'cape' else SHORE_ELL[c[1]])
        elif RIVER[y, x]:
            o = ORIENT[y, x]
            tile[y, x] = RIVER_H if o == 1 else RIVER_V if o == 2 else WATER[(x + y) % 2]
        elif SANDM[y, x]:
            c = classify(P_grass, x, y)
            if c is None: unmatched += 1; c = ('plain',)
            k = c[0]
            tile[y, x] = (SAND[(x * 7 + y * 3) % 5 == 0] if k == 'plain' else EDGE[c[1]] if k == 'edge'
                          else EDGE_CAPE[c[1]] if k == 'cape' else EDGE_ELL[c[1]])
        else:
            r = gr.random()
            tile[y, x] = FLOWERS if r < 0.012 else GRASS[(x + y) % 3 == 0]
print('cells that fell back to a plain tile:', unmatched)

# ---- 6. bridges + making sure everything is reachable --------------------------------------------
WATERM = BIG | RIVER
BRIDGE = np.zeros((H, W), bool)

def crossing(x, y):
    """If river cell (x,y) is on a straight piece with land on both banks, return (cells, tile, bankA, bankB)."""
    if BIG[y, x] or not RIVER[y, x]: return None
    o = ORIENT[y, x]
    if o == 2:                                   # flows north-south -> cross east-west
        a = x
        while a - 1 >= 0 and RIVER[y, a - 1] and not BIG[y, a - 1] and ORIENT[y, a - 1] == 2: a -= 1
        b = x
        while b + 1 < W and RIVER[y, b + 1] and not BIG[y, b + 1] and ORIENT[y, b + 1] == 2: b += 1
        if b - a + 1 > 3 or a - 1 < 0 or b + 1 >= W or WATERM[y, a - 1] or WATERM[y, b + 1]: return None
        return [(i, y) for i in range(a, b + 1)], BRIDGE_H, (a - 1, y), (b + 1, y)
    if o == 1:
        a = y
        while a - 1 >= 0 and RIVER[a - 1, x] and not BIG[a - 1, x] and ORIENT[a - 1, x] == 1: a -= 1
        b = y
        while b + 1 < H and RIVER[b + 1, x] and not BIG[b + 1, x] and ORIENT[b + 1, x] == 1: b += 1
        if b - a + 1 > 3 or a - 1 < 0 or b + 1 >= H or WATERM[a - 1, x] or WATERM[b + 1, x]: return None
        return [(x, i) for i in range(a, b + 1)], BRIDGE_V, (x, a - 1), (x, b + 1)
    return None

def place(c):
    cells, t, _, _ = c
    for (x, y) in cells: tile[y, x] = t; BRIDGE[y, x] = True

for name, path, o in PATHS:                      # a bridge about every 45 tiles along each river
    since = 30
    for (x, y) in path:
        since += 1
        if since >= 45:
            for (cx, cy) in ((x, y), (x + 1, y), (x, y + 1)):
                c = crossing(cx, cy) if 0 <= cx < W and 0 <= cy < H and dist[cy, cx] > 12 else None
                if c: place(c); since = 0; break

CENTER = (256, 256)
cand = [(x, y) for y, x in zip(*np.nonzero(RIVER & ~BIG & (ORIENT > 0) & (ORIENT < 3)))]
for _ in range(80):
    walk = (~WATERM) | BRIDGE
    lab, n = ndi.label(walk); cl = lab[CENTER[1], CENTER[0]]
    sizes = ndi.sum(walk, lab, range(1, n + 1))
    todo = [i for i in range(1, n + 1) if i != cl and sizes[i - 1] >= 12]
    if not todo: break
    done = False
    for comp in sorted(todo, key=lambda i: -sizes[i - 1]):
        for (x, y) in cand:
            c = crossing(x, y)
            if not c or BRIDGE[y, x]: continue
            la, lb = lab[c[2][1], c[2][0]], lab[c[3][1], c[3][0]]
            if {la, lb} == {cl, comp}: place(c); done = True; break
        if done: break
    if not done: break
walk = (~WATERM) | BRIDGE
lab, n = ndi.label(walk); cl = lab[CENTER[1], CENTER[0]]
sizes = ndi.sum(walk, lab, range(1, n + 1))
cut = [(int(s)) for i, s in enumerate(sizes, 1) if i != cl and s >= 12]
print('bridges placed:', int(ndi.label(BRIDGE)[1]), '| walkable areas not connected to the spawn:', cut)
print('reachable land cells:', int(sizes[cl - 1]), 'of', int((~WATERM).sum()))

# ---- 7. write the map ---------------------------------------------------------------------------
gid = (tile + 1).astype(int)
gid[255:257, 255:257] = 81                       # keep the 4 red 'enter tile' markers at the centre
layers['ground']['data'] = gid.flatten().tolist()
coll = np.where(WATERM & ~BRIDGE, MARK_RED + 1, 0)
layers['collision']['data'] = coll.flatten().tolist()
for ts in d['tilesets']:
    ts['tilecount'] = 104; ts['imageheight'] = 416

s = json.dumps(d, indent=1)
s = re.sub(r'\[\s*(-?\d+(?:,\s*-?\d+)*)\s*\]', lambda m: '[' + re.sub(r'\s+', '', m.group(1)) + ']', s)
open(DST, 'w').write(s)

# ---- 8. previews (optional) ---------------------------------------------------------------------
if TILESET and PREVIEW:
    from PIL import Image
    ts = Image.open(TILESET).convert('RGBA')
    def tile_img(i): return ts.crop(((i % 8) * 32, (i // 8) * 32, (i % 8) * 32 + 32, (i // 8) * 32 + 32))
    cache = {}
    def render(x0, y0, w, h):
        im = Image.new('RGBA', (w * 32, h * 32))
        for yy in range(h):
            for xx in range(w):
                g = int(gid[y0 + yy, x0 + xx]) - 1
                if g not in cache: cache[g] = tile_img(g)
                im.paste(cache[g], (xx * 32, yy * 32))
        return im
    cols = {}
    ov = np.zeros((H, W, 3), np.uint8); ov[:] = (96, 166, 70)
    ov[SANDM] = (226, 205, 150); ov[RIVER] = (90, 170, 235); ov[BIG] = (50, 110, 200); ov[BRIDGE] = (140, 90, 40)
    ov[TUT[1]:TUT[3], TUT[0]:TUT[2]][~WATERM[TUT[1]:TUT[3], TUT[0]:TUT[2]]] //= 1
    Image.fromarray(ov).resize((1024, 1024), Image.NEAREST).save(f'{PREVIEW}/overview.png')
    import os
    for nm, (x0, y0) in json.loads(os.environ.get('CROPS', '{}')).items():
        render(x0, y0, 36, 22).save(f'{PREVIEW}/{nm}.png')
