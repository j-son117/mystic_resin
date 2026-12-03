#!/usr/bin/env python3
"""Houses collision/sight, clear lake-shore sight, bridges + towers on lakes, tower interior maps.
usage: build_lake_towers.py <in.tmj> <out_dir>"""
import json, re, sys, random, copy
from collections import deque

W = 512
WATER = {0,1,2,3,64,65}
SHORE = set(range(4,16)) | {91,92,93,94}
LAND_OK = set(range(16,24)) | {18,19,32,33,34,35,36,37}
BRIDGE_V, PLATFORM, STONE, WINDOW, DOOR = 39, 35, 63, 57, 58
RIDGE, ROOF, ROOFL, ROOFR, EAVE, EAVEL, EAVER = 62, 59, 60, 61, 72, 73, 74
PILLAR_W, RFLOOR, RMOSS, RPILLAR = 164, 172, 173, 169
SOLID = 81  # marker gid used on collision/sight layers

src, outdir = sys.argv[1], sys.argv[2]
m = json.load(open(src))
L = {l['name']: l for l in m['layers']}
g, c, s = L['ground']['data'], L['collision']['data'], L['sight']['data']
gid = lambda i: i + 1
def idx(x, y): return y * W + x
def gid_at(x, y): return g[idx(x, y)] - 1

report = []

# ---------- 1. houses in the tutorial zone ----------
bld = {i for i in range(56, 64)} | {72, 73, 74, 75}
house_fixed = 0
for y in range(230, 290):
    for x in range(175, 312):
        i = idx(x, y); t = g[i] - 1
        if t in bld and t != DOOR and not (c[i] and s[i]):
            c[i] = SOLID; s[i] = SOLID; house_fixed += 1
report.append(f'house tiles given collision+sight: {house_fixed}')

# ---------- 2. lakes ----------
isw = [1 if (g[i]-1) in WATER else 0 for i in range(W*W)]
R = 2
core = [0]*(W*W)
for y in range(R, W-R):
    for x in range(30, W-R):
        if all(isw[idx(x+dx, y+dy)] for dy in range(-R, R+1) for dx in range(-R, R+1)): core[idx(x, y)] = 1
seen = [0]*(W*W); cores = []
for i in range(W*W):
    if core[i] and not seen[i]:
        q = deque([i]); seen[i] = 1; cs = []
        while q:
            j = q.popleft(); cs.append(j); x, y = j % W, j // W
            for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
                nx, ny = x+dx, y+dy
                if 0 <= nx < W and 0 <= ny < W and core[idx(nx, ny)] and not seen[idx(nx, ny)]:
                    seen[idx(nx, ny)] = 1; q.append(idx(nx, ny))
        cores.append(cs)
want = {  # approx centre -> (name, kind)
    (399, 99): ('ne_big', 'big'), (409, 410): ('se_big', 'big'),
    (335, 150): ('north_small', 'small'), (334, 452): ('south_small', 'small'),
    (306, 314): ('centre_small', 'small'), (82, 258): ('west_small', 'small'),
    (314, 197): ('tiny_small', 'small')}
lakes = []
for cs in cores:
    xs = [j % W for j in cs]; ys = [j // W for j in cs]
    cx, cy = sum(xs)//len(xs), sum(ys)//len(ys)
    for (wx, wy), (name, kind) in want.items():
        if abs(cx-wx) <= 4 and abs(cy-wy) <= 4:
            lakes.append(dict(name=name, kind=kind, cells=cs, cx=cx, cy=cy)); break
assert len(lakes) == 7, [(l['name']) for l in lakes]

# zone for the tower (rects)
zones = []
for ln in ('zone2','zone3','zone4','zone5','zone6'):
    for o in L[ln]['objects']:
        if o.get('width') and o.get('height'):
            pr = {p['name']: p['value'] for p in o.get('properties', [])}
            zones.append((o['width']*o['height'], o['x'], o['y'], o['width'], o['height'], o['name'], pr))
def zone_of(tx, ty):
    px, py = tx*32+16, ty*32+16
    hit = [z for z in zones if z[1] <= px < z[1]+z[3] and z[2] <= py < z[2]+z[4]]
    if not hit: return None
    z = min(hit)
    pr = z[6]; zid = pr.get('zone_id') or int(re.match(r'zone(\d)', z[5]).group(1))
    return z[5], zid, pr.get('min_level'), pr.get('max_level')

# clear odd sight blockers around each lake (shore / water tiles near the lake)
cleared = 0
for lk in lakes:
    zone = set()
    for j in lk['cells']:
        x, y = j % W, j // W
        for dy in range(-6, 7):
            for dx in range(-6, 7):
                nx, ny = x+dx, y+dy
                if 0 <= nx < W and 0 <= ny < W: zone.add(idx(nx, ny))
    lk['zone'] = zone
    for i in zone:
        t = g[i]-1
        if (t in WATER or t in SHORE) and s[i]:
            s[i] = 0; cleared += 1
report.append(f'lake sight tiles cleared: {cleared}')

# ---------- 3. towers ----------
SMALL = dict(w=3, rows=[[RIDGE]*3, [ROOFL, ROOF, ROOFR], [EAVEL, EAVE, EAVER], [STONE, WINDOW, STONE], [STONE, DOOR, STONE]])
BIG = dict(w=7, rows=[[RIDGE]*7, [ROOFL]+[ROOF]*5+[ROOFR], [EAVEL]+[EAVE]*5+[EAVER],
    [STONE, WINDOW, STONE, WINDOW, STONE, WINDOW, STONE], [STONE]*7,
    [STONE, WINDOW, STONE, STONE, STONE, WINDOW, STONE], [STONE]*7, [STONE, STONE, STONE, DOOR, STONE, STONE, STONE]])
def island(x, y): return (gid_at(x, y)) in WATER or gid_at(x, y) in SHORE
def placeable(x, y): t = gid_at(x, y); return t in WATER or t in SHORE or t in LAND_OK

towers = []
for lk in lakes:
    D = BIG if lk['kind'] == 'big' else SMALL
    bw, bh = D['w'], len(D['rows'])
    best = None
    for tx in range(lk['cx']-35, lk['cx']+36):
        for ty in range(lk['cy']-30, lk['cy']+31):
            body = [(tx+i, ty+j) for j in range(bh) for i in range(bw)]
            if not all(0 <= x < W and 0 <= y < W for x, y in body): continue
            wat = sum(1 for x, y in body if island(x, y))
            if wat < 0.9*len(body): continue
            plat = [(tx-1, ty+j) for j in range(2, bh)] + [(tx+bw, ty+j) for j in range(2, bh)] + \
                   [(tx+i, ty+bh+k) for i in range(-1, bw+1) for k in range(2)]
            if not all(0 <= x < W and 0 <= y < W and placeable(x, y) for x, y in plat+body): continue
            if any(s[idx(x, y)] == 0 and c[idx(x, y)] == 0 and False for x, y in body): continue
            dx = tx + bw//2
            # bridge straight south from below the apron
            by = ty + bh + 2; br = []
            ok = False
            while by < W and len(br) <= 18:
                if island(dx, by): br.append((dx, by)); by += 1
                else:
                    ok = gid_at(dx, by) in LAND_OK; break
            if not ok: continue
            score = abs(tx+bw/2-lk['cx']) + abs(ty+bh/2-lk['cy']) + 0.5*len(br) - 0.2*wat
            if best is None or score < best[0]: best = (score, tx, ty, br, plat)
    assert best, f"no tower spot for {lk['name']}"
    _, tx, ty, br, plat = best
    # paint
    for (x, y) in plat:
        i = idx(x, y); g[i] = gid(PLATFORM); c[i] = 0; s[i] = 0
    for (x, y) in br:
        i = idx(x, y); g[i] = gid(BRIDGE_V); c[i] = 0; s[i] = 0
    for j, row in enumerate(D['rows']):
        for k, t in enumerate(row):
            i = idx(tx+k, ty+j); g[i] = gid(t)
            if t == DOOR: c[i] = 0; s[i] = 0
            else: c[i] = SOLID; s[i] = SOLID
    if lk['kind'] == 'big':   # pillars flank the door
        for px in (tx+1, tx+bw-2):
            i = idx(px, ty+bh); g[i] = gid(PILLAR_W); c[i] = SOLID; s[i] = SOLID
    doorx, doory = tx+bw//2, ty+bh-1
    z = zone_of(doorx, doory)
    towers.append(dict(id=f"tower_{lk['name']}", lake=lk['name'], kind=lk['kind'], tx=tx, ty=ty, bw=bw, bh=bh,
                       doorx=doorx, doory=doory, bridge=len(br), zone=z))
    report.append(f"{lk['name']:13s} {lk['kind']:5s} body=({tx},{ty}) {bw}x{bh} door=({doorx},{doory}) bridge={len(br)} zone={z}")

# ---------- 4. 'towers' object layer ----------
def prop(n, t, v): return dict(name=n, type=t, value=v)
nid = m['nextobjectid']
objs = []
for t in towers:
    z = t['zone'] or (None, None, None, None)
    props = [prop('tower_id', 'string', t['id']), prop('tower_size', 'string', t['kind']),
             prop('target_map', 'string', f"towers/{t['id']}.tmj"), prop('target_spawn', 'string', 'entrance'),
             prop('return_x', 'int', t['doorx']*32+16), prop('return_y', 'int', (t['doory']+1)*32+16),
             prop('checkpoint_id', 'string', t['id'] + '_cleared')]
    if z[1] is not None: props += [prop('zone_id', 'int', int(z[1]))]
    if z[2] is not None: props += [prop('min_level', 'int', int(z[2])), prop('max_level', 'int', int(z[3]))]
    objs.append(dict(height=32, id=nid, name=t['id']+'_door', opacity=1, properties=props, rotation=0,
                     type='tower_door', visible=True, width=32, x=t['doorx']*32, y=t['doory']*32)); nid += 1
lid = m['nextlayerid']
m['layers'] = [l for l in m['layers'] if l['name'] != 'towers']
m['layers'].append(dict(draworder='topdown', id=lid, name='towers', objects=objs, opacity=1, type='objectgroup', visible=True, x=0, y=0))
m['nextlayerid'] = lid + 1; m['nextobjectid'] = nid

def dump(obj):
    t = json.dumps(obj, indent=1)
    return re.sub(r'\[\s*(-?\d+(?:\s*,\s*-?\d+)*)\s*\]', lambda mm: '[' + re.sub(r'\s+', '', mm.group(1)) + ']', t)
open(f'{outdir}/main_world.tmj', 'w').write(dump(m))

# ---------- 5. interior maps ----------
random.seed(7)
tileset = copy.deepcopy(m['tilesets'][0]); tileset['image'] = '../../sprites/tileset_overworld.png'
def interior(t):
    big = t['kind'] == 'big'
    n = 31 if big else 15
    ground = [gid(RFLOOR)]*(n*n); col = [0]*(n*n); sig = [0]*(n*n)
    for i in range(n*n):
        if random.random() < 0.12: ground[i] = gid(RMOSS)
    def wall(x, y, tile=STONE):
        i = y*n+x; ground[i] = gid(tile); col[i] = SOLID; sig[i] = SOLID
    cx = n//2
    for k in range(n): wall(k, 0); wall(0, k); wall(n-1, k)
    for k in range(n): wall(k, n-1)
    i = (n-1)*n+cx; ground[i] = gid(DOOR); col[i] = 0; sig[i] = 0     # exit door
    if big:
        for x in range(9, 22): wall(x, 4); wall(x, 12) if x != cx else None   # inner chamber
        for y in range(4, 13): wall(9, y); wall(21, y)
        for y in (6, 22):
            for x in (5, 25): wall(x, y, RPILLAR)
        for y in (16, 20, 24):
            for x in (6, 12, 18, 24): wall(x, y, RPILLAR)
        spawn = (cx, n-3); boss = (cx, 8); chest = (cx, 6)
    else:
        for (x, y) in ((4, 4), (10, 4), (4, 10), (10, 10)): wall(x, y, RPILLAR)
        spawn = (cx, n-3); boss = None; chest = (cx, 3)
    ex = dict(height=32, id=1, name='exit', opacity=1, rotation=0, type='tower_exit', visible=True, width=64, x=(cx-1)*32+0, y=(n-1)*32,
              properties=[prop('target_map', 'string', 'main_world.tmj'), prop('return_x', 'int', t['doorx']*32+16), prop('return_y', 'int', (t['doory']+1)*32+16), prop('tower_id', 'string', t['id'])])
    ex['x'] = (cx)*32 - 16; ex['y'] = (n-1)*32; ex['width'] = 32; ex['height'] = 32; ex['x'] = cx*32
    pts = [ex, dict(height=0, id=2, name='entrance', opacity=1, point=True, rotation=0, type='player_start', visible=True, width=0, x=spawn[0]*32+16, y=spawn[1]*32+16),
           dict(height=0, id=3, name='reward_chest', opacity=1, point=True, rotation=0, type='tower_reward', visible=True, width=0, x=chest[0]*32+16, y=chest[1]*32+16,
                properties=[prop('tier', 'string', 'rare'), prop('unlock', 'string', 'spell_or_gear')])]
    if boss: pts.append(dict(height=0, id=4, name='tower_boss', opacity=1, point=True, rotation=0, type='tower_boss', visible=True, width=0, x=boss[0]*32+16, y=boss[1]*32+16,
                properties=[prop('checkpoint_id', 'string', t['id']+'_cleared')]))
    z = t['zone'] or (None,)*4
    mp = [prop('tower_id', 'string', t['id']), prop('tower_size', 'string', t['kind']), prop('return_map', 'string', 'main_world.tmj')]
    if z[1] is not None: mp += [prop('zone_id', 'int', int(z[1])), prop('min_level', 'int', int(z[2])), prop('max_level', 'int', int(z[3]))]
    layers = [dict(data=ground, height=n, id=1, name='ground', opacity=1, type='tilelayer', visible=True, width=n, x=0, y=0),
              dict(data=col, height=n, id=2, name='collision', opacity=1, type='tilelayer', visible=True, width=n, x=0, y=0),
              dict(data=[0]*(n*n), height=n, id=3, name='above', opacity=1, type='tilelayer', visible=True, width=n, x=0, y=0),
              dict(data=sig, height=n, id=4, name='sight', opacity=1, type='tilelayer', visible=True, width=n, x=0, y=0),
              dict(draworder='topdown', id=5, name='objects', objects=pts, opacity=1, type='objectgroup', visible=True, x=0, y=0)]
    return dict(compressionlevel=-1, height=n, infinite=False, layers=layers, nextlayerid=6, nextobjectid=5, orientation='orthogonal',
                properties=mp, renderorder='right-down', tiledversion='1.12.2', tileheight=32, tilesets=[tileset], tilewidth=32, type='map', version='1.10', width=n)
import os
os.makedirs(f'{outdir}/towers', exist_ok=True)
for t in towers:
    open(f"{outdir}/towers/{t['id']}.tmj", 'w').write(dump(interior(t)))
print('\n'.join(report))
