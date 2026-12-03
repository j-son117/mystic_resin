"""Adds zone rectangles (4,5,6), island rectangles (zones 2,5,6), faction camps and mini-boss homes.
Usage: build_zones.py <in.tmj> <out.tmj> <tileset.json>"""
import sys, json, math, numpy as np
from scipy import ndimage as ndi
inp, outp, tsj = sys.argv[1:4]
m = json.load(open(inp)); W = m['width']
ts = json.load(open(tsj))['tiles']; ids = {t['name']: t['id'] for t in ts}
L = {l['name']: l for l in m['layers']}
G = np.array(L['ground']['data']).reshape(W, W); C = np.array(L['collision']['data']).reshape(W, W)
RED = 81; rng = np.random.default_rng(7)
oid = [m['nextobjectid']]
def P(**kw): return [{"name": k, "type": ("bool" if isinstance(v, bool) else "int" if isinstance(v, int) else "string"), "value": v} for k, v in kw.items()]
def obj(layer, name, typ, x, y, w=0, h=0, point=False, **props):
    o = {"id": oid[0], "name": name, "type": typ, "x": x, "y": y, "width": w, "height": h, "rotation": 0, "visible": True, "properties": P(**props)}
    if point: o["point"] = True
    oid[0] += 1; L[layer]['objects'].append(o); return o
# ---------- zones 4-6 (same edges as the user's zone3) ----------
z3 = L['zone3']['objects'][0]
x0, x1 = z3['x'], 16384 - z3['x']; yN, yS, yE = z3['y'], z3['y'] + z3['height'], 16384 - z3['y']
ZONES = {4: (x0, yS, (x0+x1)/2*0 + (z3['x']+z3['width']) - x0, yE - yS, 26, 50),
         5: (z3['x']+z3['width'], yS, x1 - (z3['x']+z3['width']), yE - yS, 51, 75),
         6: (z3['x']+z3['width'], yN, x1 - (z3['x']+z3['width']), yS - yN, 76, 100)}
for zid, (x, y, w, h, lo, hi) in ZONES.items():
    obj(f'zone{zid}', f'zone{zid}', 'zone', x, y, w, h, min_level=lo, max_level=hi, safe=False, zone_id=zid)
# ---------- islands (lakes) ----------
M = 4
def island(layer, name, iid, bbox, lo, hi):
    a, b, c, d = bbox
    obj(layer, name, 'island', (a-M)*32, (b-M)*32, (c-a+1+2*M)*32, (d-b+1+2*M)*32, island_id=iid, min_level=lo, max_level=hi)
island('zone2', 'zone2_island_a', 2, (311, 194, 320, 201), 10, 10)
island('zone2', 'zone2_island_b', 3, (300, 308, 314, 321), 10, 10)
island('zone5', 'zone5_island_small', 5, (327, 443, 344, 459), 50, 60)
island('zone5', 'zone5_island_large', 6, (376, 387, 443, 431), 65, 75)
island('zone6', 'zone6_island_small', 7, (324, 143, 346, 157), 75, 80)
island('zone6', 'zone6_island_large', 8, (365, 82, 432, 125), 80, 95)
ISL = [(311,194,320,201),(300,308,314,321),(327,443,344,459),(376,387,443,431),(324,143,346,157),(365,82,432,125),(72,253,90,263)]
# ---------- candidate land ----------
grass = np.isin(G, [ids[n]+1 for n in ('grass-plain','grass-plain-2','grass-flowered','grass-tall')])
dt = ndi.distance_transform_edt(grass)
ok = dt >= 7
ok[:40] = ok[-40:] = False; ok[:, :40] = ok[:, -40:] = False
for (a, b, c, d) in ISL: ok[b-12:d+13, a-12:c+13] = False
ok[212:327, 163:342] = False                                    # tutorial / town
Z2 = (131, 180, 371, 353)
def near_corner(x, y): return min(math.hypot(x-cx, y-cy) for cx in (0, 511) for cy in (0, 511)) < 55
def snap(tx, ty, region):
    x0_, y0_, x1_, y1_ = region; best = None
    ys, xs = np.where(ok)
    for y, x in zip(ys, xs):
        if not (x0_ <= x <= x1_ and y0_ <= y <= y1_) or near_corner(x, y): continue
        if Z2[0]-14 <= x <= Z2[2]+14 and Z2[1]-14 <= y <= Z2[3]+14 and region is not Z2: continue
        d = math.hypot(x-tx, y-ty)
        if best is None or d < best[0]: best = (d, x, y)
    return int(best[1]), int(best[2])
REG = {3: (24, 24, 255, 258), 4: (24, 260, 255, 487), 5: (257, 260, 478, 487), 6: (257, 24, 478, 258), 2: Z2}
CAMPS = {3: [(95, 70), (190, 60), (150, 135)], 4: [(70, 300), (60, 410), (150, 430)],
         5: [(290, 405), (440, 330), (360, 480)], 6: [(290, 55), (300, 135), (400, 168)]}
MB = {2: (150, 320), 3: (60, 215), 4: (215, 468), 5: (462, 415), 6: (462, 215)}
FAC = {3: ('F1', ('dark_wizard', 'knight', 'rogue_archer')), 6: ('F1', ('dark_wizard', 'knight', 'rogue_archer')),
       4: ('F2', ('necromancer', 'knight', 'rogue_archer')), 5: ('F2', ('necromancer', 'knight', 'rogue_archer'))}
LV = {2: (3, 10), 3: (11, 25), 4: (26, 50), 5: (51, 75), 6: (76, 100)}
# ---------- camp builder ----------
def solid(x, y, n):
    G[y, x] = ids[n] + 1; C[y, x] = RED
def camp(cx, cy, f):
    for dy in range(-5, 6):
        for dx in range(-5, 6):
            r = math.hypot(dx, dy)
            if r <= 3.0 or (r <= 4.6 and rng.random() < 0.55):
                G[cy+dy, cx+dx] = ids['dirt' if rng.random() < .6 else 'dirt-2'] + 1; C[cy+dy, cx+dx] = 0
    solid(cx, cy, 'campfire')
    for dx, dy in ((-3, -1), (3, -1), (0, -3)): solid(cx+dx, cy+dy, f'tent-{f.lower()}')
    for dx, dy in ((-1, -4), (1, -4)): solid(cx+dx, cy+dy, f'flag-{f.lower()}')
    for dx, dy, n in ((-2, 3, 'barrel'), (-1, 3, 'crate'), (3, 2, 'barrel'), (2, 3, 'crate'), (-4, 1, 'tree-stump')): solid(cx+dx, cy+dy, n)
placed = {}
for z in (3, 4, 5, 6):
    f, units = FAC[z]; lo, hi = LV[z]; placed[z] = []
    for (tx, ty), u in zip(CAMPS[z], units):
        x, y = snap(tx, ty, REG[z]); camp(x, y, f); placed[z].append((x, y))
        obj('spawns', f'z{z}_{f.lower()}_camp_{u}', 'faction_camp', x*32+16, y*32+16, point=True,
            zone_id=z, faction=f, unit=u, min_level=lo, max_level=hi, radius_tiles=6, max_mobs=6)
mbpos = {}
for z, (tx, ty) in MB.items():
    x, y = snap(tx, ty, REG[z]); mbpos[z] = (x, y); lo, hi = LV[z]
    obj('spawns', f'z{z}_miniboss', 'miniboss', x*32+16, y*32+16, point=True, zone_id=z, min_level=max(lo, hi-4), max_level=hi,
        roam_radius_tiles=18, hostile_to_all=True, aggro_priority=10)
m['nextobjectid'] = oid[0]
for t in m['tilesets']: t['tilecount'] = 192; t['imageheight'] = 768
L['ground']['data'] = G.flatten().tolist(); L['collision']['data'] = C.flatten().tolist()
json.dump(m, open(outp, 'w'), separators=(',', ':'))
# ---------- report ----------
for z in (3, 4, 5, 6):
    d = min(math.hypot(a-mbpos[z][0], b-mbpos[z][1]) for a, b in placed[z])
    print(f'zone{z}: camps {placed[z]}  miniboss {mbpos[z]}  nearest camp-to-miniboss {d:.0f} tiles')
    cs = placed[z]; print('   camp spacing', [round(math.hypot(a[0]-b[0], a[1]-b[1])) for i, a in enumerate(cs) for b in cs[i+1:]])
print('zone2 miniboss', mbpos[2])
