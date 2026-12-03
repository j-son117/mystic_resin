"""Cleans up and thickens the hand-drawn river network of main_world.tmj, re-does shores/beaches, adds bridges.

usage: python3 rework_rivers.py <in.tmj> <out.tmj> [tileset.png] [preview_dir]

Reads the water that is already painted on the `ground` layer (anything made of water / river / shore tiles):
  * big bodies (ocean, lakes)  = water that survives a 5x5 opening
  * thin water that is left    = your river lines -> thinned to a centre line, then re-drawn with a width that grows
                                 downstream (more rivers joining = wider), orientation tiles set from the flow direction
Then rebuilds shore tiles, sand beaches, grass edges, bridges (small and wide) and the collision layer.
Grass / sand are regenerated; tiles that are not terrain (e.g. the red centre markers) are kept as they are.
"""
import json, re, sys, random, math, os
import numpy as np
from scipy import ndimage as ndi
from skimage.morphology import skeletonize

SRC, DST = sys.argv[1], sys.argv[2]
TILESET = sys.argv[3] if len(sys.argv) > 3 else None
PREVIEW = sys.argv[4] if len(sys.argv) > 4 else None
SEED = 11
W = H = 512
rng = random.Random(SEED); nrng = np.random.default_rng(SEED)

WATER = (0, 1); RIVER_H, RIVER_V = 2, 3
SHORE = {'n': 4, 'e': 5, 's': 6, 'w': 7}
SHORE_CAPE = {'ne': 8, 'se': 9, 'sw': 10, 'nw': 11}
SHORE_ELL = {'ne': 91, 'se': 92, 'sw': 93, 'nw': 94}
SAND = (16, 17); GRASS = (20, 21); FLOWERS = 22
EDGE = {'n': 24, 'e': 25, 's': 26, 'w': 27}
EDGE_CAPE = {'ne': 95, 'se': 96, 'sw': 97, 'nw': 98}
EDGE_ELL = {'ne': 99, 'se': 100, 'sw': 101, 'nw': 102}
BRIDGE_H, BRIDGE_V = 38, 39                       # 1-thick: deck runs east-west (h) / north-south (v)
BR_H = (103, 104, 105)                            # wide, deck east-west: rail north / middle / rail south
BR_V = (106, 107, 108)                            # wide, deck north-south: rail west / middle / rail east
MARK_RED = 80
ROCK_IDS = (109, 110, 111, 112)                    # rock, rock-2, rock-dark, snow
PEAK, PEAK_SNOW = 113, 114
EDGE_ROCK = {'n': 115, 'e': 116, 's': 117, 'w': 118}
EDGE_ROCK_CAPE = {'ne': 119, 'se': 120, 'sw': 121, 'nw': 122}
EDGE_ROCK_ELL = {'ne': 123, 'se': 124, 'sw': 125, 'nw': 126}
TREE_SHORT, TREE_TALL, TREE_BUSH, TREE_BERRY, TREE_PINE, STUMP, BOULDER, ROCKS_S = 40, (41, 42), 43, 44, (45, 46), 47, 70, 71
TUT = (222, 222, 290, 290)

D4 = {'n': (0, -1), 'e': (1, 0), 's': (0, 1), 'w': (-1, 0)}
DG = {'ne': (1, -1), 'se': (1, 1), 'sw': (-1, 1), 'nw': (-1, -1)}
COVER = {'n': ('ne', 'nw'), 'e': ('ne', 'se'), 's': ('se', 'sw'), 'w': ('sw', 'nw')}
OPP = {'ne': 'sw', 'se': 'nw', 'sw': 'ne', 'nw': 'se'}
S3 = np.ones((3, 3), bool)

def classify(P, x, y):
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

# ---- load ---------------------------------------------------------------------------------------
d = json.load(open(SRC))
layers = {l['name']: l for l in d['layers']}
g_old = np.array(layers['ground']['data']).reshape(H, W) - 1
YY, XX = np.mgrid[0:H, 0:W]

# ---- 1. find ocean/lakes (big water) and the river lines (thin water) ----------------------------
WATER_IDS = list(range(0, 16)) + [2, 3, 38, 39] + list(range(91, 95))
W_all = np.isin(g_old, WATER_IDS)
BIG = ndi.binary_opening(W_all, np.ones((5, 5), bool)) | np.isin(g_old, list(range(4, 16)) + list(range(91, 95)))
# --- thinner ocean: the player never walks there, it only has to read as the western border -------------
lab_b, _ = ndi.label(BIG)
ocean_old = lab_b == lab_b[256, 2]
_ys = np.arange(H)
newcoast = (17 + 3.5 * np.sin(_ys / 53 + 0.6) + 2.5 * np.sin(_ys / 19 + 1.7) + 3 * np.exp(-((_ys - 120) / 22) ** 2)
            - 3 * np.exp(-((_ys - 330) / 26) ** 2) + 3 * np.exp(-((_ys - 440) / 20) ** 2))
newcoast = np.clip(np.round(newcoast), 11, 26).astype(int)
W_all &= ~ocean_old
BIG = (BIG & ~ocean_old) | (XX < newcoast[:, None])
print('ocean width: %d-%d tiles (was ~%d on average)' % (newcoast.min(), newcoast.max(), int(ocean_old.sum() / H)))
R0 = W_all & ~BIG
dist_big = ndi.distance_transform_edt(~BIG)
border = (XX < 2) | (XX > W - 3) | (YY < 2) | (YY > H - 3)

# ---- 2. centre lines, flow direction, width -------------------------------------------------------
S = skeletonize(R0)
S |= R0 & ((dist_big <= 3) | border)                       # keep the ends attached to the lake / ocean / map edge
S &= ~BIG
def meander(a, b):
    """Smoothly wandering 4-connected path from a to b (used to carry a river on to the new, nearer coast)."""
    from scipy.interpolate import PchipInterpolator
    (x0, y0), (x1, y1) = a, b
    L = max(1.0, math.hypot(x1 - x0, y1 - y0)); n = max(3, int(L / 14))
    nx_, ny_ = -(y1 - y0) / L, (x1 - x0) / L
    off = np.cumsum([rng.uniform(-1, 1) for _ in range(n + 1)]); off -= np.linspace(off[0], off[-1], n + 1)
    amp = min(7.0, 0.05 * L + 2) / max(1e-6, np.abs(off).max())
    ts_ = np.linspace(0, 1, n + 1); sh = np.sin(np.pi * ts_) ** 0.6
    px_ = x0 + (x1 - x0) * ts_ + nx_ * off * amp * sh; py_ = y0 + (y1 - y0) * ts_ + ny_ * off * amp * sh
    tt = np.linspace(0, 1, int(L * 3) + 2)
    fx, fy = PchipInterpolator(ts_, px_)(tt), PchipInterpolator(ts_, py_)(tt)
    pts = [(int(round(min(max(x, 0), W - 1))), int(round(min(max(y, 0), H - 1)))) for x, y in zip(fx, fy)]
    path = [pts[0]]
    for (x, y) in pts[1:]:
        cx, cy = path[-1]
        while (cx, cy) != (x, y):
            if abs(x - cx) >= abs(y - cy) and x != cx: cx += 1 if x > cx else -1
            else: cy += 1 if y > cy else -1
            if path[-1] != (cx, cy): path.append((cx, cy))
    return path

def connect4(S):
    """Make diagonal steps 4-connected so the water never touches only at a corner."""
    S = S.copy()
    for y, x in zip(*np.nonzero(S)):
        for dx, dy in ((1, 1), (1, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < W and 0 <= ny < H and S[ny, nx] and not S[y, nx] and not S[ny, x]: S[y, nx] = True
    return S
S = connect4(S) & ~BIG
# rivers that used to end in the old (wider) ocean: carry them on to the new coast
d_oo = ndi.distance_transform_edt(~ocean_old)
_, i_bigc = ndi.distance_transform_edt(~BIG, return_indices=True)
lab_m, nm = ndi.label(S & (d_oo <= 3), np.ones((3, 3)))
labS_m, _ = ndi.label(S, np.ones((3, 3)))
for i in range(1, nm + 1):
    m = lab_m == i
    ys_m, xs_m = np.nonzero(m); k = np.argmin(d_oo[m])
    a = (int(xs_m[k]), int(ys_m[k]))
    if (labS_m == labS_m[a[1], a[0]]).sum() < 4: continue          # ignore stray specks
    tgt = (int(i_bigc[1][a[1], a[0]]), int(i_bigc[0][a[1], a[0]]))
    for px_, py_ in meander(a, tgt):
        if not BIG[py_, px_]: S[py_, px_] = True
S = connect4(S) & ~BIG
# flow = towards the big water. BFS (8-connected) from the cells touching it.
from collections import deque
from skimage.draw import line as draw_line
N8 = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
def flow_bfs():
    dist = np.full((H, W), -1, np.int32); q = deque()
    for y, x in zip(*np.nonzero(S & ndi.binary_dilation(BIG, S3))): dist[y, x] = 1; q.append((x, y))
    while q:
        x, y = q.popleft()
        for dx, dy in N8:
            nx, ny = x + dx, y + dy
            if 0 <= nx < W and 0 <= ny < H and S[ny, nx] and dist[ny, nx] < 0:
                dist[ny, nx] = dist[y, x] + 1; q.append((nx, ny))
    return dist
dist = flow_bfs()
# small gaps in your lines: join any loose piece to the nearest connected river / lake if it is close (<= 10 tiles)
for _ in range(20):
    lab, n = ndi.label(S & (dist < 0), np.ones((3, 3)))
    if n == 0: break
    conn = S & (dist >= 0)
    d_riv, i_riv = ndi.distance_transform_edt(~conn, return_indices=True)
    d_big, i_big = ndi.distance_transform_edt(~BIG, return_indices=True)
    linked = 0
    for i in range(1, n + 1):
        m = lab == i
        if m.sum() < 6: S[m] = False; continue            # ignore stray specks
        yy, xx = np.nonzero(m)
        k1 = np.argmin(d_riv[m]); k2 = np.argmin(d_big[m])
        if d_riv[m].min() <= d_big[m].min() * (0.4 if d_riv[m].min() > 10 else 1): dd, ty, tx, k = d_riv[m].min(), i_riv[0][m][k1], i_riv[1][m][k1], k1
        else: dd, ty, tx, k = d_big[m].min(), i_big[0][m][k2], i_big[1][m][k2], k2
        if dd <= 10:
            ry, rx = line_pts = draw_line(int(yy[k]), int(xx[k]), int(ty), int(tx))
            for py, px in zip(ry, rx):
                if not BIG[py, px]: S[py, px] = True
            linked += 1
        elif dd <= 160:                                   # a river whose old mouth is now far from the (thinner) ocean
            for px_, py_ in meander((int(xx[k]), int(yy[k])), (int(tx), int(ty))):
                if not BIG[py_, px_]: S[py_, px_] = True
            linked += 1
    S = connect4(S) & ~BIG
    dist = flow_bfs()
    if not linked: break
orphans = int((S & (dist < 0)).sum())
print('centre line cells:', int(S.sum()), '| not connected to any lake/ocean:', orphans)
S &= dist >= 0
cells = sorted(zip(*np.nonzero(S)), key=lambda p: -dist[p])
parent = {}; acc = {(x, y): 1 for y, x in cells}
for y, x in cells:
    best = None
    for dx, dy in N8:
        nx, ny = x + dx, y + dy
        if 0 <= nx < W and 0 <= ny < H and S[ny, nx] and dist[ny, nx] == dist[y, x] - 1:
            best = (nx, ny); break
    if best: parent[(x, y)] = best; acc[best] += acc[(x, y)]
accs = np.array(sorted(acc.values()))
T1, T2, T3 = 70, 300, 900
cls = {c: 1 + (a >= T1) + (a >= T2) + (a >= T3) for c, a in acc.items()}
print('river width classes (cells):', {k: sum(1 for v in cls.values() if v == k) for k in (1, 2, 3, 4)})

# orientation from the flow direction 3 steps downstream
ORI_S = np.zeros((H, W), np.uint8); ORI_T = np.zeros((H, W), np.uint8)
for (x, y) in acc:
    p = (x, y)
    for _ in range(3):
        if p in parent: p = parent[p]
    vx, vy = p[0] - x, p[1] - y
    if vx == 0 and vy == 0:
        for dx, dy in N8:                                  # a mouth cell: look at where it enters the water
            if 0 <= x + dx < W and 0 <= y + dy < H and BIG[y + dy, x + dx]: vx, vy = dx, dy; break
    ORI_S[y, x] = 1 if abs(vx) >= 2 * abs(vy) else 2 if abs(vy) >= 2 * abs(vx) else 3     # 3 = diagonal (no bridges here)
    ORI_T[y, x] = 1 if abs(vx) >= abs(vy) else 2                                         # tile used for the flow texture

# ---- paint the river with its widths ------------------------------------------------------------
RIVER = np.zeros((H, W), bool)
SIZES = {1: (0, 0), 2: (0, 1), 3: (-1, 1), 4: (-1, 2)}      # (low, high) offsets of the square brush
for k, (lo, hi) in SIZES.items():
    pts = [(x, y) for (x, y), c in cls.items() if c == k]
    m = np.zeros((H, W), bool)
    for x, y in pts: m[y, x] = True
    se = np.ones((hi - lo + 1, hi - lo + 1), bool)
    org = (-(lo + hi) // 2 if False else 0)
    r = np.zeros((H, W), bool)
    for ox in range(lo, hi + 1):
        for oy in range(lo, hi + 1):
            r |= np.roll(np.roll(m, ox, axis=1), oy, axis=0)
    RIVER |= r
RIVER &= ~BIG
# orientation of every river cell = orientation of the nearest centre-line cell
_, idx = ndi.distance_transform_edt(~S, return_indices=True)
ORIENT = np.where(RIVER, ORI_S[idx[0], idx[1]], 0).astype(np.uint8)
ORIENT[RIVER & (ORIENT == 0)] = 3
ORIENT_T = np.where(RIVER, ORI_T[idx[0], idx[1]], 0).astype(np.uint8)
print('river cells:', int(RIVER.sum()), '(was', int(R0.sum()), 'thin cells)')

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
            o = ORIENT_T[y, x]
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


# ---- 6. bridges: small (1 tile thick) and wide (2-3 tiles thick) ---------------------------------
WATERM = BIG | RIVER
BRIDGE = np.zeros((H, W), bool)
MAXW = 5

def run_h(y, x):   # extent of the river cells in row y around x
    if not (RIVER[y, x] and not BIG[y, x]): return None
    a = x
    while a - 1 >= 0 and RIVER[y, a - 1] and not BIG[y, a - 1]: a -= 1
    b = x
    while b + 1 < W and RIVER[y, b + 1] and not BIG[y, b + 1]: b += 1
    if b - a + 1 > MAXW or a - 1 < 0 or b + 1 >= W or WATERM[y, a - 1] or WATERM[y, b + 1]: return None
    return a, b

def run_v(y, x):
    if not (RIVER[y, x] and not BIG[y, x]): return None
    a = y
    while a - 1 >= 0 and RIVER[a - 1, x] and not BIG[a - 1, x]: a -= 1
    b = y
    while b + 1 < H and RIVER[b + 1, x] and not BIG[b + 1, x]: b += 1
    if b - a + 1 > MAXW or a - 1 < 0 or b + 1 >= H or WATERM[a - 1, x] or WATERM[b + 1, x]: return None
    return a, b

def crossing(x, y, t=1):
    """A bridge of thickness t whose first row/column is at (x, y). Returns (tiles {(x,y): id}, bankA, bankB) or None."""
    if not RIVER[y, x] or BIG[y, x]: return None
    if ORIENT[y, x] == 2:                       # river flows north-south -> bridge deck runs east-west
        if y + t > H: return None
        runs = [run_h(y + i, x) for i in range(t)]
        if None in runs or len(set(runs)) != 1: return None
        a, b = runs[0]
        if sum(ORIENT[y + i, xx] == 2 for i in range(t) for xx in range(a, b + 1)) < 0.6 * t * (b - a + 1): return None
        ids = [BRIDGE_H] if t == 1 else [BR_H[0]] + [BR_H[1]] * (t - 2) + [BR_H[2]]
        return {(xx, y + i): ids[i] for i in range(t) for xx in range(a, b + 1)}, (a - 1, y), (b + 1, y)
    if ORIENT[y, x] == 1:                       # river flows east-west -> deck runs north-south
        if x + t > W: return None
        runs = [run_v(y, x + i) for i in range(t)]
        if None in runs or len(set(runs)) != 1: return None
        a, b = runs[0]
        if sum(ORIENT[yy, x + i] == 1 for i in range(t) for yy in range(a, b + 1)) < 0.6 * t * (b - a + 1): return None
        ids = [BRIDGE_V] if t == 1 else [BR_V[0]] + [BR_V[1]] * (t - 2) + [BR_V[2]]
        return {(x + i, yy): ids[i] for i in range(t) for yy in range(a, b + 1)}, (x, a - 1), (x, b + 1)
    return None

def place(c):
    for (x, y), t in c[0].items(): tile[y, x] = t; BRIDGE[y, x] = True

centres = [(x, y) for y, x in zip(*np.nonzero(S)) if dist_big[y, x] > 10]
rng.shuffle(centres)
placed = []; stats = {1: 0, 2: 0, 3: 0}
TARGET = max(20, len(centres) // 30)
for (x, y) in centres:
    if len(placed) >= TARGET: break
    if any((x - px) ** 2 + (y - py) ** 2 < 26 ** 2 for px, py in placed): continue
    want = rng.choices((1, 2, 3), weights=(55, 25, 20))[0]
    for t in sorted({want, 2, 1}, reverse=True) if want > 1 else (1,):
        if t > want: continue
        for (cx, cy) in ((x, y), (x - 1, y), (x, y - 1)):
            if 0 <= cx < W and 0 <= cy < H:
                c = crossing(cx, cy, t)
                if c: place(c); placed.append((x, y)); stats[t] += 1; break
        else: continue
        break

# every walkable area must be reachable from the spawn: add small bridges where needed
CENTER = (256, 256)
for _ in range(120):
    walk = (~WATERM) | BRIDGE
    lab, n = ndi.label(walk); cl = lab[CENTER[1], CENTER[0]]
    sizes = ndi.sum(walk, lab, range(1, n + 1))
    todo = [i for i in range(1, n + 1) if i != cl and sizes[i - 1] >= 12]
    if not todo: break
    done = False
    cand = [(x, y) for y, x in zip(*np.nonzero(RIVER & ~BIG & (ORIENT > 0) & (ORIENT < 3)))]
    for comp in sorted(todo, key=lambda i: -sizes[i - 1]):
        for (x, y) in cand:
            if BRIDGE[y, x]: continue
            c = crossing(x, y, 1)
            if not c: continue
            la, lb = lab[c[1][1], c[1][0]], lab[c[2][1], c[2][0]]
            if {la, lb} == {cl, comp}: place(c); stats[1] += 1; done = True; break
        if done: break
    if not done: break
walk = (~WATERM) | BRIDGE
lab, n = ndi.label(walk); cl = lab[CENTER[1], CENTER[0]]
sizes = ndi.sum(walk, lab, range(1, n + 1))
cut = [int(s) for i, s in enumerate(sizes, 1) if i != cl and s >= 12]
print('bridges: small', stats[1], '| wide (2 thick)', stats[2], '| wide (3 thick)', stats[3])
print('walkable areas not connected to the spawn (islands):', cut)

# ---- 6b. borders: mountains in the east, forest along the north and south ---------------------------
GRASS_IDS = (20, 21, 22)
_xs = np.arange(W); _ys = np.arange(H)
OCC = np.zeros((H, W), bool)                                 # cells blocked by trees / rocks
hrng = np.random.default_rng(SEED + 5)
def hash2(): return hrng.random((H, W))
HA, HB = hash2(), hash2()

# -- mountains (east). A canyon is left open along any river that runs through them.
xm = np.round(488 + 5 * np.sin(_ys / 43 + 1.1) + 3 * np.sin(_ys / 15 + 0.4)).astype(int)
M = (XX >= xm[:, None]) & ~ndi.binary_dilation(WATERM, np.ones((5, 5), bool)) & ~SANDM
for _ in range(200):
    P = np.pad(~M, 1, mode='edge')
    by, bx = np.nonzero(M & ndi.binary_dilation(~M, S3))
    bad = [(x, y) for x, y in zip(bx, by) if classify(P, x, y) is None]
    if not bad: break
    for x, y in bad: M[y, x] = False
P = np.pad(~M, 1, mode='edge'); depth_in = ndi.distance_transform_edt(M)
for y, x in zip(*np.nonzero(M)):
    c = classify(P, x, y)
    if c and c[0] == 'edge': tile[y, x] = EDGE_ROCK[c[1]]
    elif c and c[0] == 'cape': tile[y, x] = EDGE_ROCK_CAPE[c[1]]
    elif c and c[0] == 'ell': tile[y, x] = EDGE_ROCK_ELL[c[1]]
    else:
        snowy = x >= 503 + 3 * math.sin(y / 9.0)
        if depth_in[y, x] >= 3 and HA[y, x] < 0.10: tile[y, x] = PEAK_SNOW if snowy else PEAK
        elif snowy: tile[y, x] = ROCK_IDS[3]
        elif HB[y, x] < 0.12: tile[y, x] = ROCK_IDS[2]
        else: tile[y, x] = ROCK_IDS[int(HB[y, x] * 10) % 2]
OCC |= M
# foothills: a few boulders on the grass in front of the mountains
near_rock = ndi.distance_transform_edt(~M) <= 7
grassy = np.isin(tile, GRASS_IDS) & ~M & ~ndi.binary_dilation(WATERM, S3)
fh = grassy & near_rock & (HA < 0.04)
tile[fh] = np.where(HB[fh] < 0.55, BOULDER, ROCKS_S); OCC |= fh

# -- forest (north and south): solid wall at the map edge, thinning out towards the middle
inner_n = 24 + 4 * np.sin(_xs / 37 + 0.3) + 3 * np.sin(_xs / 13 + 2.0)
inner_s = 24 + 4 * np.sin(_xs / 41 + 1.2) + 3 * np.sin(_xs / 11 + 0.5)
inner = np.where(YY < H // 2, inner_n[None, :], inner_s[None, :])
edge_depth = np.minimum(YY, H - 1 - YY)
pdens = np.where(edge_depth < 7, 1.0, np.clip(1 - (edge_depth - 7) / np.maximum(inner - 7, 1), 0, 1) * 0.85)
okcell = np.isin(tile, GRASS_IDS) & ~OCC & ~ndi.binary_dilation(WATERM, S3) & (edge_depth < inner)
stack_of = {}
rr = random.Random(SEED + 9)
order = sorted(zip(*np.nonzero(okcell)), key=lambda p: (p[0], p[1]))
for y, x in order:
    if OCC[y, x] or rr.random() >= pdens[y, x]: continue
    r = rr.random()
    if r < (0.62 if edge_depth[y, x] < 7 else 0.55) and y >= 1 and okcell[y - 1, x] and not OCC[y - 1, x]:        # two-tile tree: tall oak or pine
        top, trunk = TREE_TALL if r < 0.30 else TREE_PINE
        tile[y - 1, x], tile[y, x] = top, trunk; OCC[y - 1, x] = OCC[y, x] = True; stack_of[(x, y)] = (x, y - 1); stack_of[(x, y - 1)] = (x, y)
    else:
        r2 = rr.random()
        wall = edge_depth[y, x] < 7
        if wall: tile[y, x] = TREE_SHORT if r2 < 0.80 else TREE_BUSH if r2 < 0.95 else TREE_BERRY
        else: tile[y, x] = TREE_SHORT if r2 < 0.50 else TREE_BUSH if r2 < 0.78 else TREE_BERRY if r2 < 0.90 else STUMP
        OCC[y, x] = True

# -- make sure the borders did not wall anything off: clear a tree if a pocket of grass is cut off from the spawn
FOREST_WALL = edge_depth < 7
def pockets():
    walk = (~(WATERM | OCC)) | BRIDGE
    lab, n = ndi.label(walk); cl = lab[CENTER[1], CENTER[0]]
    sizes = ndi.sum(walk, lab, range(1, n + 1))
    return lab, cl, [i for i in range(1, n + 1) if i != cl and sizes[i - 1] >= 6]
for _ in range(200):
    lab, cl, pk = pockets()
    pk = [i for i in pk if (lab == i).sum() >= 6]
    if not pk: break
    done = False
    for comp in pk:
        for y, x in zip(*np.nonzero(OCC & ~FOREST_WALL & ~M)):
            nb = {lab[y + dy, x + dx] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= x + dx < W and 0 <= y + dy < H}
            if comp in nb and cl in nb:
                cells_ = [(x, y)] + ([stack_of[(x, y)]] if (x, y) in stack_of else [])
                for cx, cy in cells_: tile[cy, cx] = GRASS[int((cx + cy) % 3 == 0)]; OCC[cy, cx] = False
                done = True; break
        if done: break
    if not done: break
lab, cl, pk = pockets()
big_pk = sorted(int((lab == i).sum()) for i in pk)
print('mountain cells:', int(M.sum()), '| forest/rock blocking cells:', int(OCC.sum() - M.sum()), '| cut-off areas (islands, trapped grass):', big_pk)

# ---- 7. write the map ---------------------------------------------------------------------------
TERRAIN = set(WATER_IDS) | {16, 17, 20, 21, 22, 24, 25, 26, 27} | set(range(95, 109))
BORDER_IDS = set(range(109, 127)) | {40, 41, 42, 43, 44, 45, 46, 47, 70, 71}
in_band = (XX >= 470) | (YY < 24) | (YY > H - 25)
keep = ~np.isin(g_old, list(TERRAIN)) & ~(np.isin(g_old, list(BORDER_IDS)) & in_band)   # e.g. the red centre markers
tile = np.where(keep, g_old, tile)
gid = (tile + 1).astype(int)
layers['ground']['data'] = gid.flatten().tolist()
layers['collision']['data'] = np.where((WATERM & ~BRIDGE) | OCC, MARK_RED + 1, 0).flatten().tolist()
for ts in d['tilesets']:
    ts['tilecount'] = 128; ts['imageheight'] = 512
s = json.dumps(d, indent=1)
s = re.sub(r'\[\s*(-?\d+(?:,\s*-?\d+)*)\s*\]', lambda m: '[' + re.sub(r'\s+', '', m.group(1)) + ']', s)
open(DST, 'w').write(s)

# ---- 8. previews --------------------------------------------------------------------------------
if TILESET and PREVIEW:
    from PIL import Image
    ts_img = Image.open(TILESET).convert('RGBA'); cache = {}
    def tile_img(i):
        if i not in cache: cache[i] = ts_img.crop(((i % 8) * 32, (i // 8) * 32, (i % 8) * 32 + 32, (i // 8) * 32 + 32))
        return cache[i]
    def render(x0, y0, w, h):
        im = Image.new('RGBA', (w * 32, h * 32))
        for yy in range(h):
            for xx in range(w): im.paste(tile_img(int(gid[y0 + yy, x0 + xx]) - 1), (xx * 32, yy * 32))
        return im
    ov = np.zeros((H, W, 3), np.uint8); ov[:] = (96, 166, 70)
    ov[SANDM] = (226, 205, 150); ov[M] = (110, 104, 100); ov[OCC & ~M] = (40, 110, 50); ov[RIVER] = (90, 170, 235); ov[BIG] = (50, 110, 200); ov[BRIDGE] = (140, 70, 20)
    Image.fromarray(ov).resize((1024, 1024), Image.NEAREST).save(f'{PREVIEW}/overview2.png')
    for nm, (x0, y0) in json.loads(os.environ.get('CROPS', '{}')).items():
        render(min(x0, W - 36), min(y0, H - 22), 36, 22).save(f'{PREVIEW}/{nm}.png')
