"""Removes the auto-placed allied camps, keeps the hand-placed ones, and gives each hand-placed camp
an `allied_camp` object (landmarks layer) and a `checkpoint` trigger (checkpoints layer).
Usage: fix_allies.py <current.tmj> <before_allies.tmj> <out.tmj>"""
import sys, json, re, numpy as np, scipy.ndimage as ndi
cur, ref, outp = sys.argv[1:4]
m = json.load(open(cur)); P = json.load(open(ref)); W = m['width']
L = {l['name']: l for l in m['layers']}; LP = {l['name']: l for l in P['layers']}
ts = {t['name']: t['id']+1 for t in json.load(open('/mnt/user-data/outputs/allies/sprites/tileset_overworld.json'))['tiles']}
A = {n: np.array(L[n]['data']).reshape(W, W) for n in ('ground', 'collision', 'sight')}
B = {n: np.array(LP[n]['data']).reshape(W, W) for n in ('ground', 'collision', 'sight')}
MINE = {2: (300, 217), 3: (197, 127), 4: (101, 357), 5: (392, 384), 6: (422, 132)}     # centres of the camps I auto-placed
for z, (cx, cy) in MINE.items():
    for n in A: A[n][cy-3:cy+4, cx-4:cx+5] = B[n][cy-3:cy+4, cx-4:cx+5]                 # restore the land underneath
# cells the user erased around the old camp (ground left empty): refill from the earlier map
hole = (A['ground'] == 0) & (B['ground'] != 0)
for n in A: A[n][hole] = B[n][hole]
# ---- the hand-placed camps = remaining campfire tiles inside camp-sized clusters of ally tents
fires = [(int(x), int(y)) for y, x in np.argwhere(A['ground'] == ts['campfire'])]
tents = np.argwhere(A['ground'] == ts['tent-ally'])
def zone_of(x, y):
    z2 = next(o for o in L['zone2']['objects'] if o['name'] == 'zone2'); fx0, fy0 = z2['x']/32, z2['y']/32; fx1, fy1 = fx0+z2['width']/32, fy0+z2['height']/32
    if fx0 <= x <= fx1 and fy0 <= y <= fy1: return 2
    return 3 if (x < 256 and y < 256) else 6 if (x >= 256 and y < 256) else 4 if x < 256 else 5
mine_fires = set()
camps = []
for (fx, fy) in fires:
    near = [t for t in tents if abs(t[1]-fy) <= 3 and abs(t[0]-fx) <= 6 or (abs(t[0]-fx) <= 6 and abs(t[1]-fy) <= 3)]
    if len([1 for ty, tx in tents if abs(tx-fx) <= 6 and abs(ty-fy) <= 3]) >= 2: camps.append((fx, fy))
camps.sort(); print('hand-placed camps (campfire tile):', camps)
# ---- objects
drop = {o['id'] for l in m['layers'] if l['type'] == 'objectgroup' for o in l['objects'] if o['name'].startswith(('z2_allied', 'z3_allied', 'z4_allied', 'z5_allied', 'z6_allied', 'checkpoint_camp_')) and o['id'] < 98}
for l in m['layers']:
    if l['type'] == 'objectgroup': l['objects'] = [o for o in l['objects'] if o['id'] not in drop]
def props(**kw): return [{'name': k, 'type': ('bool' if isinstance(v, bool) else 'int' if isinstance(v, int) else 'string'), 'value': v} for k, v in kw.items()]
z6 = [o for o in L['checkpoints']['objects'] if o['id'] in (98, 99)]
L['checkpoints']['objects'] = [o for o in L['checkpoints']['objects'] if o['id'] not in (98, 99)]
nid = m['nextobjectid']; land, cps = [], []
for (fx, fy) in camps:
    z = zone_of(fx, fy); cxp, cyp = (fx+0.5)*32, (fy+0.5)*32
    ids = (98, 99) if z == 6 else (nid, nid+1)
    if z != 6: nid += 2
    land.append({'id': ids[0], 'name': f'z{z}_allied_camp', 'type': 'allied_camp', 'x': cxp, 'y': cyp, 'width': 0, 'height': 0, 'rotation': 0, 'visible': True, 'point': True,
                 'properties': props(zone_id=z, safe_radius=14, no_spawn=True, checkpoint_id=f'camp_z{z}')})
    cps.append({'id': ids[1], 'name': f'checkpoint_camp_z{z}', 'type': 'checkpoint', 'x': cxp-4.5*32, 'y': cyp-3.5*32, 'width': 9*32, 'height': 7*32, 'rotation': 0, 'visible': True,
                'properties': props(checkpoint_id=f'camp_z{z}', kind='camp', zone_id=z)})
    print('camp zone', z, 'centre tile', (fx, fy))
L['landmarks']['objects'] += land; L['checkpoints']['objects'] += cps
m['nextobjectid'] = nid
for n in A: L[n]['data'] = A[n].flatten().tolist()
lab, k = ndi.label(A['collision'] == 0); sp = lab[256, 254]
for (fx, fy) in camps: print('reachable', (fx, fy), lab[fy+2, fx] == sp)
print('empty ground cells left:', int((A['ground'] == 0).sum()), '(before:', int((np.array(L['ground']['data']).reshape(W,W)==0).sum()), ')')
txt = json.dumps(m, indent=1); txt = re.sub(r'\[\s*(-?\d+(?:,\s*-?\d+)*)\s*\]', lambda x: '['+re.sub(r'\s+', '', x.group(1))+']', txt)
open(outp, 'w').write(txt)
