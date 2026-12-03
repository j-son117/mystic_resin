"""Re-places one auto-layout allied camp. Usage: restore_camp.py <in.tmj> <out.tmj> <zone> <centre_x_tile> <centre_y_tile>"""
import sys, json, re, numpy as np
inp, outp, z, cx, cy = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
m = json.load(open(inp)); W = m['width']; L = {l['name']: l for l in m['layers']}
ts = {t['name']: t['id']+1 for t in json.load(open('/mnt/user-data/outputs/allies/sprites/tileset_overworld.json'))['tiles']}
G, C, S = (np.array(L[n]['data']).reshape(W, W) for n in ('ground', 'collision', 'sight')); MARK = ts['marker-collision-red']
ox, oy = cx-4, cy-3
for y in range(7):
    for x in range(9):
        if ((x-4)/3.6)**2 + ((y-3)/2.6)**2 <= 1: G[oy+y, ox+x] = ts['dirt']
def put(x, y, name): G[oy+y, ox+x] = ts[name]; C[oy+y, ox+x] = MARK; S[oy+y, ox+x] = MARK
put(4, 3, 'campfire')
for p in ((2, 1), (6, 1)): put(*p, 'tent-ally')
for p in ((1, 5), (7, 5)): put(*p, 'flag-ally')
def props(**kw): return [{'name': k, 'type': ('bool' if isinstance(v, bool) else 'int' if isinstance(v, int) else 'string'), 'value': v} for k, v in kw.items()]
nid = m['nextobjectid']
L['landmarks']['objects'].append({'id': nid, 'name': f'z{z}_allied_camp', 'type': 'allied_camp', 'x': (ox+4.5)*32, 'y': (oy+3.5)*32, 'width': 0, 'height': 0, 'rotation': 0, 'visible': True, 'point': True,
    'properties': props(zone_id=z, safe_radius=14, no_spawn=True, checkpoint_id=f'camp_z{z}')})
L['checkpoints']['objects'].append({'id': nid+1, 'name': f'checkpoint_camp_z{z}', 'type': 'checkpoint', 'x': ox*32, 'y': oy*32, 'width': 9*32, 'height': 7*32, 'rotation': 0, 'visible': True,
    'properties': props(checkpoint_id=f'camp_z{z}', kind='camp', zone_id=z)})
m['nextobjectid'] = nid+2
for n, a in (('ground', G), ('collision', C), ('sight', S)): L[n]['data'] = a.flatten().tolist()
t = json.dumps(m, indent=1); t = re.sub(r'\[\s*(-?\d+(?:,\s*-?\d+)*)\s*\]', lambda x: '['+re.sub(r'\s+', '', x.group(1))+']', t); open(outp, 'w').write(t)
print('placed camp zone', z, 'at', (cx, cy), 'ids', nid, nid+1)
