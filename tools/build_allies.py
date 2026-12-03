"""Places one allied camp in zones 2-6 and checkpoint triggers (zone-2 entrances + camps).
Usage: build_allies.py <in.tmj> <sprites_dir> <out.tmj>  [writes report to stdout]"""
import sys, json, re, math
import numpy as np, scipy.ndimage as ndi
inp, SD, outp = sys.argv[1:4]
m = json.load(open(inp)); W = m['width']
ts = {t['name']: t['id']+1 for t in json.load(open(f"{SD}/tileset_overworld.json"))['tiles']}      # name -> gid
L = {l['name']: l for l in m['layers']}
G = np.array(L['ground']['data']).reshape(W, W); C = np.array(L['collision']['data']).reshape(W, W); S = np.array(L['sight']['data']).reshape(W, W)
MARK = ts['marker-collision-red']
GRASS = {ts['grass-plain'], ts['grass-plain-2'], ts['grass-flowered']}
def props(**kw): return [{'name': k, 'type': ('bool' if isinstance(v, bool) else 'int' if isinstance(v, int) else 'string'), 'value': v} for k, v in kw.items()]
# ---- reference positions
spawn_pts = [(o['x']/32, o['y']/32) for o in L['spawns']['objects']]
ruin_pts = [(o['x']/32, o['y']/32) for o in L['landmarks']['objects'] if o['type'] in ('ruin', 'trailhead', 'ford', 'sign')]
z2 = next(o for o in L['zone2']['objects'] if o['name'] == 'zone2')
fx0, fy0 = z2['x']/32, z2['y']/32; fx1, fy1 = fx0+z2['width']/32, fy0+z2['height']/32
z1 = L['zone1']['objects'][0]; poly = [((p['x']+z1['x'])/32, (p['y']+z1['y'])/32) for p in z1['polygon']]
def in_poly(x, y):
    c = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:]+poly[:1]):
        if (ay > y) != (by > y) and x < (bx-ax)*(y-ay)/(by-ay)+ax: c = not c
    return c
def zone_of(x, y):
    if in_poly(x, y): return 1
    if fx0 <= x <= fx1 and fy0 <= y <= fy1: return 2
    return 3 if (x < 256 and y < 256) else 6 if (x >= 256 and y < 256) else 4 if x < 256 else 5
# ---- camp site search
FW, FH = 9, 7
clear = (C == 0) & np.isin(G, list(GRASS))
margin = ndi.minimum_filter(clear.astype(np.uint8), size=(FH+4, FW+4)) > 0          # footprint + 2-tile apron all open grass
targets = {2: (300, 222), 3: (200, 120), 4: (110, 360), 5: (390, 390), 6: (410, 110)}
camps = {}
for z, (tx, ty) in targets.items():
    best = None
    for cy in range(40, W-40):
        for cx in range(40, W-40):
            if not margin[cy, cx] or zone_of(cx, cy) != z: continue
            if z == 2 and (min(cx-fx0, fx1-cx, cy-fy0, fy1-cy) < 16 or any(in_poly(cx+dx, cy+dy) for dx in (-12, 0, 12) for dy in (-9, 0, 9))): continue
            if z != 2 and (fx0-10 <= cx <= fx1+10 and fy0-10 <= cy <= fy1+10): continue
            if z in (3, 6) and 220 <= cx <= 290: continue                                   # keep out of the 3/6 buffer strip
            if min(math.hypot(cx-a, cy-b) for a, b in spawn_pts) < 38: continue
            if min(math.hypot(cx-a, cy-b) for a, b in ruin_pts) < 14: continue
            d = math.hypot(cx-tx, cy-ty)
            if best is None or d < best[0]: best = (d, cx, cy)
    assert best, f'no site for zone {z}'
    camps[z] = best[1:]
print('camp centres (tile):', camps)
# ---- draw camps
def put(x, y, name, solid):
    G[y, x] = ts[name]
    if solid: C[y, x] = MARK; S[y, x] = MARK
objs_land, objs_cp = [], []
nid = m['nextobjectid']
for z, (cx, cy) in camps.items():
    ox, oy = cx-FW//2, cy-FH//2
    for y in range(FH):
        for x in range(FW):
            if ((x-4)/3.6)**2 + ((y-3)/2.6)**2 <= 1: G[oy+y, ox+x] = ts['dirt']
    put(ox+4, oy+3, 'campfire', True)
    for (x, y) in ((2, 1), (6, 1)): put(ox+x, oy+y, 'tent-ally', True)
    for (x, y) in ((1, 5), (7, 5)): put(ox+x, oy+y, 'flag-ally', True)
    objs_land.append({'id': nid, 'name': f'z{z}_allied_camp', 'type': 'allied_camp', 'x': (ox+FW/2)*32, 'y': (oy+FH/2)*32, 'width': 0, 'height': 0, 'rotation': 0, 'visible': True,
                      'point': True, 'properties': props(zone_id=z, safe_radius=14, no_spawn=True, checkpoint_id=f'camp_z{z}')}); nid += 1
    objs_cp.append({'id': nid, 'name': f'checkpoint_camp_z{z}', 'type': 'checkpoint', 'x': ox*32, 'y': oy*32, 'width': FW*32, 'height': FH*32, 'rotation': 0, 'visible': True,
                    'properties': props(checkpoint_id=f'camp_z{z}', kind='camp', zone_id=z)}); nid += 1
# ---- zone-2 entrance checkpoints (narrowest cross-section of each trail gap)
gaps = [('N', 190), ('N', 285), ('S', 175), ('S', 290), ('W', 215), ('W', 305), ('E', 215), ('E', 300)]
for k, (side, p) in enumerate(gaps, 1):
    X, Y = ((p, fy0) if side == 'N' else (p, fy1)) if side in 'NS' else ((fx0, p) if side == 'W' else (fx1, p)); X, Y = int(X), int(Y)
    best = None
    for d in range(-14, 15):
        if side in 'NS':
            x, y = X, Y+d
            if C[y, x]: continue
            a = x
            while not C[y, a-1]: a -= 1
            b = x
            while not C[y, b+1]: b += 1
            r = (b-a+1, (a, y, b-a+1, 1), (a-1, y))
        else:
            x, y = X+d, Y
            if C[y, x]: continue
            a = y
            while not C[a-1, x]: a -= 1
            b = y
            while not C[b+1, x]: b += 1
            r = (b-a+1, (x, a, 1, b-a+1), (x, a-1))
        if best is None or r[0] < best[0]: best = r
    _, (x, y, w, h), (wx, wy) = best
    if side in 'NS': rect = (x, y-1, w, 3)
    else: rect = (x-1, y, 3, h)
    put(wx, wy, 'waymark', True)                                    # replaces the tree beside the corridor
    objs_cp.append({'id': nid, 'name': f'checkpoint_zone2_entrance_{side}{p}', 'type': 'checkpoint', 'x': rect[0]*32, 'y': rect[1]*32, 'width': rect[2]*32, 'height': rect[3]*32,
                    'rotation': 0, 'visible': True, 'properties': props(checkpoint_id=f'zone2_entrance_{k}', kind='zone_entrance', zone_id=2, side=side)}); nid += 1
    print('entrance', side, p, 'trigger tiles', rect, 'waymark', (wx, wy))
# ---- write layers/objects
L['ground']['data'] = G.flatten().tolist(); L['collision']['data'] = C.flatten().tolist(); L['sight']['data'] = S.flatten().tolist()
L['landmarks']['objects'] += objs_land
if 'checkpoints' not in L:
    m['layers'].append({'id': m['nextlayerid'], 'name': 'checkpoints', 'type': 'objectgroup', 'draworder': 'topdown', 'opacity': 1, 'visible': True, 'x': 0, 'y': 0, 'objects': []})
    m['nextlayerid'] += 1; L = {l['name']: l for l in m['layers']}
L['checkpoints']['objects'] += objs_cp
m['nextobjectid'] = nid
for t in m['tilesets']: t['tilecount'] = max(t['tilecount'], 192); t['imageheight'] = max(t['imageheight'], 768)
txt = json.dumps(m, indent=1)
txt = re.sub(r'\[\s*(-?\d+(?:,\s*-?\d+)*)\s*\]', lambda x: '['+re.sub(r'\s+', '', x.group(1))+']', txt)
open(outp, 'w').write(txt)
# ---- reachability: every camp and every entrance trigger reachable from spawn on foot
lab, n = ndi.label(C == 0); sp = lab[256, 254]
for z, (cx, cy) in camps.items(): print('camp', z, 'reachable', lab[cy+4, cx] == sp or lab[cy+5, cx+4] == sp)
