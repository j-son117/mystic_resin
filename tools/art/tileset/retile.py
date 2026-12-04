#!/usr/bin/env python3
"""Reorganise tileset_overworld into logical, row-aligned groups and remap every map that uses it.
usage: retile.py <project_root> <out_root>
Writes new tileset png/json, remapped maps, tools/tileset_remap.json and a labeled preview into <out_root>."""
import json, re, sys, os, hashlib, glob
from PIL import Image, ImageDraw, ImageFont

root, out = sys.argv[1], sys.argv[2]
N = None
# (group name, [rows of 8 old ids])
LAYOUT = [
 ('water',     [[0,1,2,3,178,64,65,N],                      # still, still-2, river-h, river-v, ford, lily-pad, reeds
                [4,5,6,7,8,9,10,11],                        # shore n e s w + capes ne se sw nw
                [12,13,14,15,91,92,93,94]]),               # bays + ells
 ('ground',    [[16,17,18,19,20,21,22,23],                  # sand sand2 dirt dirt2 grass grass2 flowered tall-grass
                [24,25,26,27,95,96,97,98],                  # grass->sand edges n e s w + capes
                [99,100,101,102,28,29,30,31]]),             # grass->sand ells, grass->dirt edges n e s w
 ('paths',     [[32,33,34,35,36,37,67,N],                   # gravel dirt grass tile tile-dark stepping-stones stairs
                [38,39,103,104,105,106,107,108]]),          # bridges
 ('cliffs',    [[109,110,111,112,113,114,N,N],              # mountains
                [115,116,117,118,119,120,121,122],          # grass->rock edges n e s w + capes
                [123,124,125,126,N,N,N,N],                  # grass->rock ells
                [66,174,175,176,177,N,N,N]]),               # ledges
 ('nature',    [[40,41,42,43,44,45,46,47]]),                # trees, bushes, stump
 ('fences',    [[48,49,50,51,52,53,54,55],
                [164,N,N,N,N,N,N,N]]),
 ('buildings', [[56,63,57,58,75,N,N,N],                     # wall, stone wall, window, door, chimney
                [62,59,60,61,72,73,74,N],                   # generic roof set
                [127,128,129,130,131,132,133,155],          # mage roof set + banner
                [134,135,136,137,138,139,140,156],          # knight
                [141,142,143,144,145,146,147,157],          # rogue
                [148,149,150,151,152,153,154,158]]),        # meeting house
 ('ruins',     [[165,166,167,168,169,170,171,N],
                [172,173,N,N,N,N,N,N]]),
 ('props',     [[68,69,70,71,76,77,78,79],                  # sign well boulder rocks lamp barrel crate flower-bed
                [181,159,160,161,162,163,179,180]]),        # waymark campfire tents flags (enemy + ally)
 ('markers',   [[80,81,82,N,N,N,N,N],                       # collision / above / sight editor markers
                [83,84,85,86,87,88,89,90]]),                # object markers (tower, boss, camp, safe house, spawns...)
]
COLS = 8
order, group_of = [], {}
for gname, rows in LAYOUT:
    for r in rows:
        assert len(r) == COLS, r
        for t in r:
            order.append(t)
            if t is not None: group_of[t] = gname
used = [t for t in order if t is not None]
assert sorted(used) == list(range(182)), (set(range(182)) - set(used), [t for t in used if used.count(t) > 1])
ROWS = len(order) // COLS
new_of = {old: new for new, old in enumerate(order) if old is not None}   # old id -> new id
gmap = {0: 0}; gmap.update({o + 1: n + 1 for o, n in new_of.items()})

# ---------- tileset image + json ----------
old_png = Image.open(f'{root}/assets/sprites/tileset_overworld.png').convert('RGBA')
tile = lambda im, i: im.crop(((i % COLS) * 32, (i // COLS) * 32, (i % COLS) * 32 + 32, (i // COLS) * 32 + 32))
new_png = Image.new('RGBA', (COLS * 32, ROWS * 32), (0, 0, 0, 0))
for new, old in enumerate(order):
    if old is not None: new_png.paste(tile(old_png, old), ((new % COLS) * 32, (new // COLS) * 32))
os.makedirs(f'{out}/assets/sprites', exist_ok=True)
new_png.save(f'{out}/assets/sprites/tileset_overworld.png')
tj = json.load(open(f'{root}/assets/sprites/tileset_overworld.json'))
tiles = []
for t in tj['tiles']:
    t = dict(t); old = t['id']; new = new_of[old]
    t['id'] = new; t['gid'] = new + 1; t['group'] = group_of[old]; tiles.append(t)
tiles.sort(key=lambda t: t['id'])
tj2 = dict(tj); tj2['tiles'] = tiles; tj2['rows'] = ROWS; tj2['columns'] = COLS
tj2['gid_note'] = 'Tiled gid = id + 1. Tiles are grouped in row-aligned sections (see each tile\'s "group"); blank cells at row ends are free slots.'
json.dump(tj2, open(f'{out}/assets/sprites/tileset_overworld.json', 'w'), indent=1)

# ---------- maps ----------
def dump(obj):
    t = json.dumps(obj, indent=1)
    return re.sub(r'\[\s*(-?\d+(?:\s*,\s*-?\d+)*)\s*\]', lambda mm: '[' + re.sub(r'\s+', '', mm.group(1)) + ']', t)
maps = ['assets/maps/main_world.tmj', 'assets/maps/main_world.before_sight.tmj', 'assets/maps/main_world.before_towers.tmj'] + \
       [os.path.relpath(p, root) for p in sorted(glob.glob(f'{root}/assets/maps/towers/*.tmj'))]
hash_tile = lambda im, i: hashlib.md5(tile(im, i).tobytes()).hexdigest()
old_h = {i: hash_tile(old_png, i) for i in range(192)}
new_h = {i: hash_tile(new_png, i) for i in range(ROWS * COLS)}
for rel in maps:
    m = json.load(open(f'{root}/{rel}'))
    assert m['tilesets'][0]['name'] == 'world' and len(m['tilesets']) == 1
    cells = 0
    for l in m['layers']:
        if 'data' in l and l.get('type', 'tilelayer') == 'tilelayer':
            old = l['data']; l['data'] = [gmap[v] for v in old]
            for a, b in zip(old, l['data']):                      # exact visual check per cell
                if a:
                    assert old_h[a - 1] == new_h[b - 1], (rel, a, b); cells += 1
    ts = m['tilesets'][0]; ts['columns'] = COLS; ts['tilecount'] = ROWS * COLS; ts['imageheight'] = ROWS * 32; ts['imagewidth'] = COLS * 32
    os.makedirs(os.path.dirname(f'{out}/{rel}'), exist_ok=True)
    open(f'{out}/{rel}', 'w').write(dump(m))
    print(f'{rel}: remapped, {cells} painted cells verified identical')

# ---------- mapping + labeled preview ----------
os.makedirs(f'{out}/tools', exist_ok=True)
names = {t['id']: t['name'] for t in tiles}
json.dump({'note': 'old tile id -> new tile id (Tiled gid = id + 1) for the 2026-12-02 tileset reorganisation',
           'old_to_new': {str(o): n for o, n in sorted(new_of.items())},
           'groups': [{'group': g, 'first_row': sum(len(r2) for _, r2 in LAYOUT[:i]), 'rows': len(rows)} for i, (g, rows) in enumerate(LAYOUT)]},
          open(f'{out}/tools/tileset_remap_2026-12-02.json', 'w'), indent=1)
S = 3; LBL = 14
prev = Image.new('RGBA', (COLS * 32 * S + 150, ROWS * 32 * S), (40, 40, 48, 255)); d = ImageDraw.Draw(prev)
try: f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 11)
except Exception: f = ImageFont.load_default()
for i in range(ROWS * COLS):
    x, y = (i % COLS) * 32 * S, (i // COLS) * 32 * S
    d.rectangle([x, y, x + 32 * S - 1, y + 32 * S - 1], outline=(70, 70, 80, 255))
    if order[i] is not None:
        prev.alpha_composite(tile(new_png, i).resize((32 * S, 32 * S), Image.NEAREST), (x, y))
        d.rectangle([x, y, x + 24, y + 13], fill=(0, 0, 0, 190)); d.text((x + 2, y + 1), str(i), fill=(255, 255, 255, 255), font=f)
r0 = 0
for g, rows in LAYOUT:
    d.text((COLS * 32 * S + 8, r0 * 32 * S + 4), g.upper(), fill=(255, 220, 120, 255), font=f)
    d.line([COLS * 32 * S, r0 * 32 * S, COLS * 32 * S + 140, r0 * 32 * S], fill=(255, 220, 120, 255))
    r0 += len(rows)
prev.convert('RGB').save(f'{out}/assets/sprites/preview_tileset_labeled.png')
print('rows', ROWS, 'tiles', len(used))
