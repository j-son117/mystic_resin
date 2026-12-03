"""Builds the starting town (3 houses, 3 guildhalls, meeting house) into a .tmj. No perimeter wall.
Usage: build_town.py <in.tmj> <out.tmj> <tileset.json> [preview.png]"""
import sys, json
from PIL import Image
inp, outp, tsj = sys.argv[1:4]
prev = sys.argv[4] if len(sys.argv) > 4 else None
m = json.load(open(inp)); W = m['width']
ids = {t['name']: t['id'] for t in json.load(open(tsj))['tiles']}
L = {l['name']: l for l in m['layers']}
G, C = L['ground']['data'], L['collision']['data']
RED = 81
def put(x, y, name, solid=None):
    i = ids[name]
    if G[y*W+x] == RED: return                    # never touch the spawn markers
    G[y*W+x] = i + 1
    s = (name not in ('building-door',) and ids and any(k in name for k in
         ('roof','wall','window','chimney','banner','sign','well','lamp','barrel','crate'))) if solid is None else solid
    C[y*W+x] = RED if s else 0
doors = []
def building(x0, y0, w, h, kind, label):
    v = {'house': '', 'mage': '-mage', 'knight': '-knight', 'rogue': '-rogue', 'meeting': '-meeting'}[kind]
    def r(n): return (n.replace('building-', '') + v) if v else 'building-' + n.replace('building-', '')
    roof_rows = h - 3                              # ridge + roof rows (+eave row below)
    for x in range(x0, x0+w):
        put(x, y0, 'building-roof-ridge' if not v else 'roof-ridge'+v)
        for y in range(y0+1, y0+roof_rows):
            n = 'roof'
            if x == x0: n = 'roof-left'
            elif x == x0+w-1: n = 'roof-right'
            put(x, y, ('building-'+n) if not v else n+v)
        n = 'roof-eave' + ('-left' if x == x0 else '-right' if x == x0+w-1 else '')
        put(x, y0+roof_rows, ('building-'+n) if not v else n+v)
    stone = kind in ('knight', 'meeting')
    wall = 'building-wall-stone' if stone else 'building-wall'
    for x in range(x0, x0+w):
        put(x, y0+h-2, wall); put(x, y0+h-1, wall if kind != 'house' else wall)
    dx = x0 + w//2
    put(dx, y0+h-1, 'building-door')
    wins = [x0+1, x0+w-2] if w >= 5 else []
    if kind == 'house': wins = [x0+1, x0+w-2]
    for x in wins: put(x, y0+h-2, 'building-window')
    if kind != 'house':
        for x in (dx-1, dx+1): put(x, y0+h-1, 'banner-'+kind)
        if w >= 9:
            for x in (dx-3, dx+3): put(x, y0+h-2, 'building-window')
    if kind == 'house': put(x0+w-2, y0+1, 'building-chimney')
    doors.append((label, dx, y0+h-1))
    return dx
# --- ground clean-up (no encounter grass inside town) ---
for y in range(238, 270):
    for x in range(236, 278):
        if G[y*W+x] == ids['grass-tall']+1: G[y*W+x] = ids['grass-plain']+1
# --- streets / plaza (paths) ---
def paving(x0, y0, x1, y1, n):
    for y in range(y0, y1+1):
        for x in range(x0, x1+1): put(x, y, n, False)
paving(238, 247, 274, 248, 'path-gravel')          # north street
paving(238, 264, 274, 265, 'path-gravel')          # south street
paving(255, 247, 256, 265, 'path-gravel')          # avenue through the plaza
paving(249, 250, 262, 257, 'path-tile')            # plaza
# re-assert spawn markers are intact
for (x, y) in [(255,255),(256,255),(255,256),(256,256)]: G[y*W+x] = RED
# --- buildings (doors face south) ---
building(240, 242, 7, 5, 'mage',    'mage_guild')
building(251, 241, 9, 6, 'meeting', 'meeting_house')
building(264, 242, 7, 5, 'knight',  'knight_guild')
building(240, 259, 5, 5, 'house',   'house_1')
building(247, 259, 5, 5, 'house',   'house_2')
building(258, 259, 7, 5, 'rogue',   'rogue_guild')
building(268, 259, 5, 5, 'house',   'house_3')
# plaza dressing
put(251, 252, 'well'); put(248, 250, 'lamp-post'); put(263, 250, 'lamp-post'); put(248, 257, 'lamp-post'); put(263, 257, 'lamp-post')
for x in (238, 273): put(x, 246, 'lamp-post')
put(239, 246, 'sign'); put(272, 246, 'sign'); put(247, 246, 'barrel'); put(248, 246, 'crate'); put(263, 246, 'barrel')
# --- landmarks: one point per door (for future warps) ---
lm = L['landmarks']; oid = m['nextobjectid']
lm['objects'] = [o for o in lm['objects'] if o.get('type') != 'door']
for label, dx, dy in doors:
    lm['objects'].append({"id": oid, "name": label+"_door", "type": "door", "point": True, "x": dx*32+16, "y": dy*32+16, "rotation": 0, "visible": True})
    oid += 1
m['nextobjectid'] = oid
for t in m['tilesets']:
    t['tilecount'] = 160; t['imageheight'] = 640
json.dump(m, open(outp, 'w'), separators=(',', ':'))
if prev:
    ts = Image.open(sys.argv[3].replace('.json', '.png')).convert('RGBA'); T = 32
    x0, y0, x1, y1 = 234, 238, 278, 268
    im = Image.new('RGBA', ((x1-x0)*T, (y1-y0)*T))
    for y in range(y0, y1):
        for x in range(x0, x1):
            i = G[y*W+x]-1; im.paste(ts.crop(((i%8)*T, (i//8)*T, (i%8)*T+T, (i//8)*T+T)), ((x-x0)*T, (y-y0)*T))
    im.save(prev)
print("doors:", doors)
