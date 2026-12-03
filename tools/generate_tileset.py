#!/usr/bin/env python3
"""
Overworld tileset generator for mystic_resin.

Output:  assets/sprites/tileset_overworld.png   (8 columns x 10 rows of 32x32 tiles = 256x320)
         assets/sprites/tileset_overworld.json  (tile names, ids, solid flags)
In Tiled: gid = id + 1.  All tiles are opaque (objects are baked onto a ground texture),
so they can be painted straight onto the 'ground' layer.

Usage: python3 generate_tileset.py <output_dir>
"""
import sys, math, json, os
from PIL import Image, ImageDraw, ImageFont

OUTDIR = sys.argv[1]
T, COLS, ROWS = 32, 8, 16
OUT = (28, 22, 40, 255)

def C(r, g, b, a=255): return (r, g, b, a)
def mix(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)

# ---------------------------------------------------------------- palette
G_L, G_M, G_B, G_D, G_DD = C(140,208,96), C(108,178,78), C(96,166,70), C(66,128,58), C(44,94,50)
SAND_B, SAND_L, SAND_D = C(234,212,154), C(248,232,180), C(204,178,120)
DIRT_B, DIRT_L, DIRT_D = C(164,122,82), C(196,154,108), C(128,92,60)
W_B, W_D, W_L, FOAM = C(64,130,210), C(44,98,174), C(122,182,242), C(214,238,255)
WOOD  = {'L': C(232,188,124), 'B': C(204,152,94), 'D': C(152,106,64), 'DD': C(110,74,48)}
STONE = {'L': C(212,212,220), 'B': C(162,164,176), 'D': C(118,120,134), 'DD': C(84,86,100)}
LEAF  = {'L': C(152,216,100), 'B': C(100,172,74), 'D': C(68,132,62), 'DD': C(46,98,54)}
LEAF2 = {'L': C(172,228,112), 'B': C(120,188,82), 'D': C(80,144,66), 'DD': C(56,108,58)}
PINE  = {'L': C(92,160,100), 'B': C(54,118,78), 'D': C(36,86,64), 'DD': C(24,62,50)}
BARK  = {'L': C(180,130,88), 'B': C(134,92,60), 'D': C(96,64,44)}
WALL_B, WALL_L, WALL_D, WALL_G = C(238,220,182), C(251,240,212), C(194,170,126), C(224,202,162)
ROOF_C = [C(206,92,64), C(194,82,60), C(216,106,74)]
ROOF_L, ROOF_D, ROOF_DD = C(238,138,98), C(150,56,46), C(108,40,38)
IRON = C(58,62,78)

# ---------------------------------------------------------------- helpers
def H(x, y=0, s=0):
    h = (x * 374761393 + y * 668265263 + s * 2147483647 + 1013904223) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h ^= h >> 16
    return (h & 0xFFFF) / 65535.0

def R(d, x0, y0, x1, y1, c):
    if x1 >= x0 and y1 >= y0: d.rectangle([x0, y0, x1, y1], fill=c)
def mod(px, x, y, c, w=32, h=32): px[x % w, y % h] = c

def outline_img(img, color=OUT):
    w, h = img.size; px = img.load(); res = img.copy(); rp = res.load()
    for y in range(h):
        for x in range(w):
            if px[x, y][3] <= 128:
                for nx, ny in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
                    if 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] > 128:
                        rp[x, y] = color; break
    return res

def in_ell(x, y, e):
    x0, y0, x1, y1 = e
    cx, cy, rx, ry = (x0+x1)/2, (y0+y1)/2, (x1-x0)/2 + 0.5, (y1-y0)/2 + 0.5
    return ((x-cx)/rx)**2 + ((y-cy)/ry)**2 <= 1.0

def shade_shape(layer, mask_fn, bbox, pal, seed=1, stipple=0.16, dark_key='DD'):
    px = layer.load()
    x0, y0, x1, y1 = bbox
    cx, cy, rx, ry = (x0+x1)/2, (y0+y1)/2, (x1-x0)/2 + 1, (y1-y0)/2 + 1
    for y in range(layer.height):
        for x in range(layer.width):
            if mask_fn(x, y):
                v = ((x-cx)/rx)*0.55 + ((y-cy)/ry)*0.85 + (H(x, y, seed) - 0.5) * stipple * 4
                px[x, y] = pal['L'] if v < -0.5 else pal['B'] if v < 0.1 else pal['D'] if v < 0.55 else pal[dark_key]

def compose_obj(bg, draw_fn, shadow=None, size=None, ol=OUT):
    size = size or bg.size
    layer = Image.new('RGBA', size, (0, 0, 0, 0))
    draw_fn(layer, ImageDraw.Draw(layer))
    layer = outline_img(layer, ol)
    out = bg.copy()
    if shadow:
        sh = Image.new('RGBA', size, (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse(shadow, fill=(10, 30, 20, 80)) if len(shadow) == 4 else None
        out.alpha_composite(sh)
    out.alpha_composite(layer)
    return out

def band_shadow(bg, box):
    sh = Image.new('RGBA', bg.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rectangle(box, fill=(10, 30, 20, 70))
    out = bg.copy(); out.alpha_composite(sh); return out

def stack(img_a, img_b):
    im = Image.new('RGBA', (T, T*2)); im.paste(img_a, (0, 0)); im.paste(img_b, (0, T)); return im

# ---------------------------------------------------------------- ground textures (all tile seamlessly)
def tex_grass(seed=1, tufts=26):
    im = Image.new('RGBA', (T, T), G_B); px = im.load()
    for i in range(12):
        x, y = int(H(i,1,seed)*32), int(H(i,2,seed)*32)
        for dx in range(4):
            for dy in range(2): mod(px, x+dx, y+dy, G_M)
    for i in range(tufts):
        x, y = int(H(i,3,seed)*32), int(H(i,4,seed)*32)
        for p in ((x,y),(x-1,y-1),(x+1,y-1)): mod(px, *p, G_D)
        mod(px, x, y-2, G_L)
    return im

def tex_flowers(seed=2):
    im = tex_grass(seed, 12); px = im.load()
    cols = [C(252,252,246), C(244,142,172), C(252,222,96), C(190,160,248)]
    for i in range(7):
        x, y = 3 + int(H(i,5,seed)*26), 3 + int(H(i,6,seed)*26)
        pc = cols[i % len(cols)]
        for p in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)): mod(px, *p, pc)
        mod(px, x, y, C(250,200,60) if pc != cols[2] else C(240,150,50))
        mod(px, x, y+2, G_D)
    return im

def tex_tall():
    im = Image.new('RGBA', (T, T), C(46,108,56)); px = im.load()
    for r in range(4):
        for c in range(4):
            cx, cy = c*8 + (4 if r % 2 else 0) + 2, r*8 + 7
            for p in ((cx-1,cy+1),(cx,cy+1),(cx+1,cy+1)): mod(px, *p, G_DD)
            for k in range(5): mod(px, cx, cy-k, C(74,152,70) if k < 4 else C(150,214,98))
            for k, (dx, dy) in enumerate(((-1,-1),(-2,-2),(-2,-3),(-3,-4))):
                mod(px, cx+dx, cy+dy, G_D if k < 3 else C(88,168,76))
            for k, (dx, dy) in enumerate(((1,-1),(2,-2),(2,-3),(3,-4))):
                mod(px, cx+dx, cy+dy, C(112,186,84) if k < 3 else C(172,228,112))
    return im

def tex_sand(var=0):
    im = Image.new('RGBA', (T, T), SAND_B); px = im.load()
    for i in range(60):
        x, y = int(H(i,1,var+10)*32), int(H(i,2,var+10)*32)
        mod(px, x, y, SAND_D if H(i,3,var) < 0.6 else SAND_L)
    for i in range(5 if var == 0 else 3):
        x, y = int(H(i,4,var+11)*32), int(H(i,5,var+11)*32)
        for dx in range(4): mod(px, x+dx, y, SAND_D)
        for dx in range(1, 3): mod(px, x+dx, y-1, SAND_L)
    if var == 1:
        for i in range(5):
            x, y = int(H(i,6,12)*30), int(H(i,7,12)*30)
            mod(px, x, y, C(176,164,150)); mod(px, x+1, y, C(176,164,150)); mod(px, x, y-1, C(214,204,190))
        for p in ((6,22),(7,22),(7,21),(6,21)): mod(px, *p, C(250,236,226))
    return im

def tex_dirt(var=0):
    im = Image.new('RGBA', (T, T), DIRT_B); px = im.load()
    for i in range(70):
        x, y = int(H(i,1,var+20)*32), int(H(i,2,var+20)*32)
        mod(px, x, y, DIRT_D if H(i,3,var) < 0.6 else DIRT_L)
    for i in range(6 if var == 0 else 9):
        x, y = int(H(i,4,var+21)*30), int(H(i,5,var+21)*30)
        for p in ((x,y),(x+1,y),(x,y+1),(x+1,y+1)): mod(px, *p, C(150,136,122))
        mod(px, x, y, C(196,186,172)); mod(px, x+1, y+1, C(110,98,88))
    if var == 1:
        for i in range(3):
            x, y = int(H(i,8,30)*26), int(H(i,9,30)*26)
            for k in range(5): mod(px, x+k, y+(k % 2), DIRT_D)
    return im

def tex_gravel():
    im = Image.new('RGBA', (T, T), C(150,146,142)); px = im.load()
    for i in range(70):
        x, y = int(H(i,1,40)*32), int(H(i,2,40)*32)
        mod(px, x, y, C(120,116,116))
    for i in range(34):
        x, y = int(H(i,3,41)*32), int(H(i,4,41)*32)
        base = [C(188,184,178), C(168,160,148), C(204,198,188), C(150,148,156)][i % 4]
        for p in ((x,y),(x+1,y),(x,y+1),(x+1,y+1)): mod(px, *p, base)
        mod(px, x, y, mix(base, (255,255,255,255), 0.4)); mod(px, x+1, y+1, mix(base, (0,0,0,255), 0.3))
    return im

def tex_pathdirt():
    im = Image.new('RGBA', (T, T), C(198,160,110)); px = im.load()
    for i in range(10):
        x, y = int(H(i,1,50)*32), int(H(i,2,50)*32)
        for dx in range(5):
            for dy in range(3): mod(px, x+dx, y+dy, C(208,172,122))
    for i in range(46):
        x, y = int(H(i,3,51)*32), int(H(i,4,51)*32)
        mod(px, x, y, C(166,126,86) if H(i,5,51) < 0.7 else C(222,190,142))
    for i in range(4):
        x, y = int(H(i,6,52)*30), int(H(i,7,52)*30)
        mod(px, x, y, C(150,140,128)); mod(px, x+1, y, C(176,166,152))
    return im

def tex_pathgrass():
    im = Image.new('RGBA', (T, T), C(150,184,86)); px = im.load()
    for i in range(9):
        x, y = int(H(i,1,60)*32), int(H(i,2,60)*32)
        for dx in range(5):
            for dy in range(3):
                if H(dx, dy, i) < 0.85: mod(px, x+dx, y+dy, C(180,156,102))
    for i in range(18):
        x, y = int(H(i,3,61)*32), int(H(i,4,61)*32)
        for p in ((x,y),(x-1,y-1),(x+1,y-1)): mod(px, *p, G_D)
        mod(px, x, y-2, C(176,214,110))
    return im

def tex_flag(var=0):
    im = Image.new('RGBA', (T, T), C(190,184,170)); px = im.load(); d = ImageDraw.Draw(im)
    if var == 0:
        base, mortar, hi = C(194,188,174), C(132,126,118), C(222,216,202)
        for i in range(2):
            for j in range(2):
                sh = 0.85 + 0.15 * H(i, j, 70)
                R(d, i*16, j*16, i*16+15, j*16+15, tuple(int(v*sh) for v in base[:3]) + (255,))
        for k in (0, 16):
            R(d, k, 0, k, 31, mortar); R(d, 0, k, 31, k, mortar)
            R(d, k+1, 1, k+1, 14, hi) if k < 32 else None
        for i in range(2):
            for j in range(2): R(d, i*16+1, j*16+1, i*16+13, j*16+1, hi)
        for i in range(10):
            mod(px, int(H(i,1,71)*32), int(H(i,2,71)*32), C(160,154,142))
    else:
        mortar = C(60,62,76)
        for r in range(4):
            off = (r % 2) * 8
            for k in range(2):
                x0 = (k*16 + off) % 32
                shade = 0.8 + 0.2 * H(r, k, 72)
                col = tuple(int(v*shade) for v in (104,110,134)) + (255,)
                for dx in range(15):
                    for dy in range(7): mod(px, x0+dx, r*8+dy, col)
                for dx in range(15): mod(px, x0+dx, r*8, C(138,146,172))
                for dy in range(7): mod(px, x0+15, r*8+dy, mortar)
            for dx in range(32): mod(px, dx, r*8+7, mortar)
    return im

def tex_water(frame=0):
    im = Image.new('RGBA', (T, T), W_B); px = im.load()
    for i in range(16):
        x, y = int(H(i,1,80)*32), int(H(i,2,80)*32)
        for p in ((x,y),(x+1,y)): mod(px, *p, W_D if frame == 0 else W_L if i % 3 == 0 else W_D)
    for i in range(7):
        x, y = int(H(i,3,81)*32) + 4*frame, int(H(i,4,81)*32) + frame
        L = 4 + int(H(i,5,81)*3)
        for dx in range(L): mod(px, x+dx, y, W_L)
        for dx in range(1, L-1): mod(px, x+dx, y+1, W_D)
        if i % 3 == 0: mod(px, x+1, y-1, FOAM)
    return im

def tex_river():
    im = Image.new('RGBA', (T, T), C(60,142,208)); px = im.load()
    for i in range(16):
        x, y = int(H(i,1,90)*32), int(H(i,2,90)*32)
        L = 6 + int(H(i,3,90)*8)
        for dx in range(L): mod(px, x+dx, y, C(132,194,246) if dx % 5 != 4 else C(60,142,208))
        for dx in range(2, L-1): mod(px, x+dx, y+1, C(40,104,180))
    for i in range(5):
        x, y = int(H(i,4,91)*32), int(H(i,5,91)*32)
        for dx in range(3): mod(px, x+dx, y, FOAM)
    return im

# ---------------------------------------------------------------- transitions (shore, grass edges)
def wv(t): return 2.2*math.sin(2*math.pi*t/16.0) + 1.4*math.sin(2*math.pi*3*t/32.0)
def wv_smooth(t): return 2.6*math.sin(2*math.pi*t/32.0) + 1.0*math.sin(2*math.pi*2*t/32.0)
WAVE = [wv]
def band(side, x, y, depth):
    w = WAVE[0]
    if side == 'n': return y < depth + w(x)
    if side == 's': return (31 - y) < depth + w(x)
    if side == 'w': return x < depth + w(y)
    return (31 - x) < depth + w(y)
def quad(sx, sy, x, y, depth, r=8):
    inside = band('e' if sx > 0 else 'w', x, y, depth) and band('n' if sy < 0 else 's', x, y, depth)
    if inside:
        vx = (32 - depth) if sx > 0 else depth - 1
        vy = depth - 1 if sy < 0 else (32 - depth)
        dx, dy = (x - vx) * sx, (y - vy) * sy
        if 0 <= dx < r and 0 <= dy < r and (r-dx)**2 + (r-dy)**2 > r*r: inside = False
    return inside

def make_land_fn(kind, depth):
    if kind in 'nesw' and len(kind) == 1: return lambda x, y: band(kind, x, y, depth)
    sy = -1 if kind[-2] == 'n' else 1; sx = 1 if kind[-1] == 'e' else -1
    if kind.startswith('cape'): return lambda x, y: quad(sx, sy, x, y, depth)
    return lambda x, y: not quad(sx, sy, x, y, depth)

def render_trans(land_tex, other_tex, land_fn, mode):
    im = Image.new('RGBA', (T, T)); px = im.load(); lt, ot = land_tex.load(), other_tex.load()
    for y in range(T):
        for x in range(T):
            isl = land_fn(x, y)
            c = lt[x, y] if isl else ot[x, y]
            n4 = [land_fn(x+1,y), land_fn(x-1,y), land_fn(x,y+1), land_fn(x,y-1)]
            far = [land_fn(x+2,y), land_fn(x-2,y), land_fn(x,y+2), land_fn(x,y-2), land_fn(x+1,y+1), land_fn(x-1,y-1), land_fn(x+1,y-1), land_fn(x-1,y+1)]
            if mode == 'shore':
                if not isl:
                    if any(n4): c = FOAM if H(x, y, 7) < 0.9 else W_L
                    elif any(far): c = mix(c, W_L, 0.55)
                else:
                    if not all(n4): c = mix(c, C(120,92,58), 0.38)
                    elif not all(far): c = mix(c, C(120,92,58), 0.16)
            else:
                if isl and not all(n4): c = G_D
                elif not isl and any(n4): c = mix(c, (30,30,30,255), 0.22)
        # tufts overhanging the edge
            px[x, y] = c
    return im

# ---------------------------------------------------------------- objects
def tree_short(bg):
    def f(layer, d):
        R(d, 13, 21, 18, 29, BARK['B']); R(d, 13, 21, 14, 29, BARK['L']); R(d, 17, 21, 18, 29, BARK['D'])
        R(d, 11, 28, 14, 29, BARK['D']); R(d, 17, 28, 20, 29, BARK['D'])
        ells = [(3,1,28,24), (1,8,13,22), (18,8,30,22)]
        shade_shape(layer, lambda x, y: any(in_ell(x, y, e) for e in ells), (1,1,30,24), LEAF, 3)
        px = layer.load()
        for i in range(7):
            x, y = 6 + int(H(i,1,5)*10), 3 + int(H(i,2,5)*9)
            if px[x, y][3]: px[x, y] = LEAF['L']; px[x+1, y] = LEAF['L'] if px[x+1, y][3] else px[x+1, y]
    return compose_obj(bg, f, shadow=(5, 25, 27, 31))

def tree_tall(bg2):
    def f(layer, d):
        R(d, 13, 42, 18, 60, BARK['B']); R(d, 13, 42, 14, 60, BARK['L']); R(d, 17, 42, 18, 60, BARK['D'])
        R(d, 11, 57, 14, 61, BARK['D']); R(d, 17, 57, 20, 61, BARK['D']); R(d, 12, 59, 19, 61, BARK['B'])
        ells = [(3,1,28,45), (1,14,12,36), (19,14,30,36)]
        shade_shape(layer, lambda x, y: any(in_ell(x, y, e) for e in ells), (1,1,30,45), LEAF, 9)
        px = layer.load()
        for i in range(10):
            x, y = 6 + int(H(i,1,6)*16), 4 + int(H(i,2,6)*24)
            if px[x, y][3] and px[x+1, y][3]: px[x, y] = LEAF['L']; px[x+1, y] = LEAF['L']
    return compose_obj(bg2, f, shadow=(5, 57, 27, 63), size=(T, 2*T))

def tree_pine(bg2):
    def f(layer, d):
        R(d, 14, 50, 17, 60, BARK['B']); R(d, 14, 50, 14, 60, BARK['L']); R(d, 17, 50, 17, 60, BARK['D'])
        px = layer.load()
        for apex, base, hw in ((24, 52, 15), (12, 38, 12), (1, 24, 9)):
            for y in range(apex, base + 1):
                t = (y - apex) / (base - apex); w = max(1, int(hw * (0.15 + 0.85*t)))
                for x in range(16 - w, 16 + w + 1):
                    if y >= base - 1 and (x + y) % 4 == 0: continue
                    v = ((x - 16) / max(w, 1)) * 0.7 + t * 0.35 + (H(x, y, 4) - 0.5) * 0.5
                    px[x, y] = PINE['L'] if v < -0.35 else PINE['B'] if v < 0.1 else PINE['D'] if v < 0.5 else PINE['DD']
    return compose_obj(bg2, f, shadow=(6, 57, 26, 63), size=(T, 2*T))

def bush(bg, berries=False):
    def f(layer, d):
        ells = [(3,10,28,28), (1,14,12,28), (19,14,30,28), (9,6,22,20)]
        shade_shape(layer, lambda x, y: any(in_ell(x, y, e) for e in ells), (1,6,30,28), LEAF2, 12)
        if berries:
            for (x, y) in ((8,16),(14,12),(21,17),(12,21),(19,22)):
                R(d, x, y, x+1, y+1, C(214,50,64)); layer.putpixel((x, y), C(255,150,150))
    return compose_obj(bg, f, shadow=(3, 24, 29, 31))

def stump(bg):
    def f(layer, d):
        d.ellipse([7, 17, 24, 29], fill=BARK['B']); R(d, 7, 21, 24, 26, BARK['B'])
        R(d, 7, 21, 9, 26, BARK['L']); R(d, 22, 21, 24, 26, BARK['D'])
        d.ellipse([7, 13, 24, 24], fill=C(226,184,126)); d.ellipse([10, 15, 21, 22], outline=C(184,138,88)); d.ellipse([13, 17, 18, 20], outline=C(184,138,88))
    return compose_obj(bg, f, shadow=(5, 25, 27, 31))

def boulder(bg):
    def f(layer, d):
        shade_shape(layer, lambda x, y: in_ell(x, y, (2,8,29,28)) or in_ell(x, y, (6,5,22,16)), (2,5,29,28), STONE, 21, 0.22)
        for p in ((12,12),(13,13),(13,14),(14,15),(15,16),(20,18),(21,19),(21,20)): d.point(p, fill=STONE['DD'])
    return compose_obj(bg, f, shadow=(3, 24, 29, 31))

def rocks(bg):
    def f(layer, d):
        shade_shape(layer, lambda x, y: in_ell(x, y, (4,17,14,25)) or in_ell(x, y, (15,13,27,24)), (4,13,27,25), STONE, 22, 0.2)
    return compose_obj(bg, f, shadow=(3, 22, 29, 30))

def sign(bg):
    def f(layer, d):
        R(d, 14, 15, 17, 28, WOOD['D']); R(d, 14, 15, 14, 28, WOOD['B'])
        R(d, 5, 4, 26, 15, WOOD['B']); R(d, 5, 4, 26, 5, WOOD['L']); R(d, 5, 14, 26, 15, WOOD['D']); R(d, 5, 4, 6, 15, WOOD['L'])
        R(d, 9, 8, 22, 8, WOOD['DD']); R(d, 9, 11, 19, 11, WOOD['DD'])
    return compose_obj(bg, f, shadow=(9, 25, 22, 30))

def well(bg):
    def f(layer, d):
        R(d, 6, 4, 7, 18, WOOD['D']); R(d, 24, 4, 25, 18, WOOD['D']); R(d, 5, 3, 26, 6, WOOD['B']); R(d, 5, 3, 26, 3, WOOD['L'])
        R(d, 4, 18, 27, 27, STONE['B']); d.ellipse([4, 24, 27, 30], fill=STONE['B'])
        d.ellipse([4, 13, 27, 24], fill=STONE['L']); d.ellipse([8, 15, 23, 22], fill=C(34,72,128))
        d.ellipse([10, 16, 21, 20], fill=C(50,100,170)); R(d, 4, 20, 6, 27, STONE['L']); R(d, 25, 20, 27, 27, STONE['D'])
        for y in (21, 25): R(d, 5, y, 26, y, STONE['D'])
        R(d, 15, 6, 16, 14, C(90,70,50))
    return compose_obj(bg, f, shadow=(3, 26, 29, 31))

def crate(bg):
    def f(layer, d):
        R(d, 5, 7, 26, 27, WOOD['B']); R(d, 5, 7, 26, 10, WOOD['L']); R(d, 5, 7, 7, 27, WOOD['D']); R(d, 24, 7, 26, 27, WOOD['D']); R(d, 5, 25, 26, 27, WOOD['D'])
        d.line([8, 12, 23, 24], fill=WOOD['D']); d.line([23, 12, 8, 24], fill=WOOD['D'])
    return compose_obj(bg, f, shadow=(4, 24, 28, 31))

def barrel(bg):
    def f(layer, d):
        d.ellipse([7, 8, 24, 29], fill=WOOD['B']); R(d, 9, 14, 22, 24, WOOD['B'])
        d.ellipse([8, 5, 23, 14], fill=WOOD['L']); d.ellipse([10, 7, 21, 12], outline=WOOD['D'])
        for y in (15, 23): R(d, 8, y, 23, y+1, C(86,90,108))
        R(d, 8, 16, 11, 22, WOOD['L']); R(d, 20, 16, 23, 22, WOOD['D'])
    return compose_obj(bg, f, shadow=(5, 25, 27, 31))

def lamp(bg):
    def f(layer, d):
        R(d, 12, 26, 19, 29, IRON); R(d, 14, 24, 17, 26, IRON); R(d, 15, 10, 16, 25, IRON)
        R(d, 11, 4, 20, 11, IRON); R(d, 12, 5, 19, 10, C(255,228,120)); R(d, 12, 5, 14, 10, C(255,246,190)); R(d, 15, 5, 16, 10, IRON)
        d.polygon([(10, 4), (21, 4), (16, 0)], fill=IRON)
    return compose_obj(bg, f, shadow=(8, 26, 24, 31))

def flowerbed(bg):
    def f(layer, d):
        R(d, 2, 9, 29, 27, WOOD['D']); R(d, 2, 9, 29, 10, WOOD['B']); R(d, 4, 11, 27, 25, C(96,66,44))
        px = layer.load()
        cols = [C(250,120,150), C(252,222,96), C(252,252,246), C(176,150,246)]
        for i in range(9):
            x, y = 6 + int(H(i,1,31)*18), 13 + int(H(i,2,31)*9)
            R(d, x, y+2, x, y+3, G_D); 
            for p in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)): px[p] = cols[i % 4]
            px[x, y] = C(250,200,60)
    return compose_obj(bg, f)

def lily(bg):
    def f(layer, d):
        d.ellipse([8, 11, 24, 23], fill=C(70,150,84)); d.polygon([(16, 17), (25, 13), (25, 21)], fill=(0, 0, 0, 0))
        px = layer.load()
        for y in range(11, 24):
            for x in range(8, 25):
                if px[x, y][3] and not (x > 16 and abs(y - 17) < (x - 16) * 0.5):
                    pass
        d.ellipse([10, 13, 20, 20], fill=C(98,182,100)); d.ellipse([10, 13, 15, 16], fill=C(142,214,128))
        for p in ((13,14),(12,15),(13,15),(14,15),(13,16)): px[p] = C(250,150,184)
        px[13, 15] = C(252,222,96)
    out = bg.copy(); layer = Image.new('RGBA', (T, T), (0,0,0,0)); ImageDraw.Draw(layer)
    f(layer, ImageDraw.Draw(layer)); layer = outline_img(layer, C(24,70,70)); out.alpha_composite(layer); return out

def reeds(bg):
    def f(layer, d):
        for i, (x, top) in enumerate(((8,10),(11,5),(14,12),(17,4),(20,9),(23,13))):
            R(d, x, top, x, 27, C(110,150,70) if i % 2 else C(150,170,84))
            if i in (1, 3, 4): R(d, x-1, top, x+1, top+4, C(120,80,50)); R(d, x, top-2, x, top-1, C(120,80,50))
        R(d, 6, 26, 25, 28, C(70,110,60))
    out = bg.copy(); layer = Image.new('RGBA', (T, T), (0,0,0,0)); f(layer, ImageDraw.Draw(layer))
    layer = outline_img(layer, C(20,60,70)); out.alpha_composite(layer); return out

# ---------------------------------------------------------------- fences
def fence_tile(draw_fn, shadow_box, bg):
    layer = Image.new('RGBA', (T, T), (0, 0, 0, 0)); draw_fn(ImageDraw.Draw(layer)); layer = outline_img(layer)
    out = band_shadow(bg, shadow_box); out.alpha_composite(layer); return out

def wood_low_h(d):
    R(d, 0, 15, 31, 16, WOOD['D']); R(d, 0, 22, 31, 23, WOOD['D'])
    for k in range(4):
        x0 = k*8 + 1
        R(d, x0, 12, x0+4, 27, WOOD['B']); R(d, x0+1, 10, x0+3, 11, WOOD['B']); d.point((x0+2, 9), fill=WOOD['B'])
        R(d, x0, 12, x0, 27, WOOD['L']); R(d, x0+4, 12, x0+4, 27, WOOD['D']); d.point((x0+3, 10), fill=WOOD['D']); d.point((x0+1, 10), fill=WOOD['L'])
def wood_low_v(d):
    R(d, 14, 0, 17, 31, WOOD['B']); R(d, 14, 0, 14, 31, WOOD['L']); R(d, 17, 0, 17, 31, WOOD['D'])
    for y0 in (3, 19):
        R(d, 12, y0, 19, y0+8, WOOD['B']); R(d, 12, y0, 19, y0+1, WOOD['L']); R(d, 12, y0, 12, y0+8, WOOD['L']); R(d, 19, y0+1, 19, y0+8, WOOD['D']); R(d, 12, y0+8, 19, y0+8, WOOD['D'])
def wood_high_h(d):
    for k in range(4):
        x0 = k*8; top = 3 + (k % 2)
        R(d, x0, top, x0+6, 27, WOOD['B']); R(d, x0, top, x0+6, top, WOOD['L']); R(d, x0, top, x0+1, 27, WOOD['L']); R(d, x0+6, top+1, x0+6, 27, WOOD['D'])
        R(d, x0+2, 11, x0+5, 11, WOOD['D']); R(d, x0+2, 22, x0+5, 22, WOOD['D'])
        d.point((x0+3, 8 + (k % 3)), fill=WOOD['DD']); d.point((x0+4, 17 + (k % 2)), fill=WOOD['DD'])
def wood_high_v(d):
    R(d, 12, 0, 19, 31, WOOD['B']); R(d, 12, 0, 13, 31, WOOD['L']); R(d, 18, 0, 19, 31, WOOD['D'])
    for y in (7, 23): R(d, 12, y, 19, y, WOOD['DD'])
    for y in (3, 11, 19, 27): d.point((15, y), fill=WOOD['DD'])
def stone_wall(d, x0, x1, y0, y1, courses, widths, offsets, caps=True):
    R(d, x0, y0, x1, y1, STONE['DD'])
    y = y0
    for ci, h in enumerate(courses):
        off = offsets[ci % len(offsets)]; xs = []
        pos = x0 - off
        wl = widths[ci % len(widths)]
        i = 0
        while pos < x1 + 1:
            w = wl[i % len(wl)]; xs.append((pos, pos + w - 1)); pos += w; i += 1
        for k, (a, b) in enumerate(xs):
            a2, b2 = max(a + 1, x0), min(b, x1)
            if b2 < a2: continue
            col = [STONE['B'], STONE['L'], STONE['B'], STONE['D']][(k + ci) % 4] if not (caps and ci == 0) else STONE['L']
            R(d, a2, y + 1, b2, y + h - 1, col)
            R(d, a2, y + 1, b2, y + 1, STONE['L']); R(d, b2, y + 2, b2, y + h - 1, mix(col, STONE['DD'], 0.4)) if b2 < x1 + 1 else None
        y += h
def stone_low_h(d):
    stone_wall(d, 0, 31, 14, 27, [7, 7], [[12, 8, 12], [8, 12, 12]], [0, 4])
def stone_high_h(d):
    stone_wall(d, 0, 31, 3, 27, [6, 6, 6, 7], [[16, 16]], [0, 8, 0, 8])
def stone_col(d, x0, x1, y_blocks):
    R(d, x0, 0, x1, 31, STONE['DD'])
    for k, (a, b) in enumerate(y_blocks):
        col = [STONE['B'], STONE['L'], STONE['B']][k % 3]
        R(d, x0 + 1, a + 1, x1 - 1, b, col); R(d, x0 + 1, a + 1, x1 - 1, a + 2, STONE['L']); R(d, x1 - 1, a + 3, x1 - 1, b, STONE['D']); R(d, x0 + 1, a + 3, x0 + 1, b, mix(col, STONE['L'], 0.4))
def stone_low_v(d): stone_col(d, 10, 21, [(0,9),(10,20),(21,31)])
def stone_high_v(d): stone_col(d, 9, 22, [(0,7),(8,15),(16,23),(24,31)])

# ---------------------------------------------------------------- buildings
def tex_wall(seed=3):
    im = Image.new('RGBA', (T, T), WALL_B); d = ImageDraw.Draw(im)
    for r in range(4):
        y = r*8
        R(d, 0, y, 31, y, WALL_L); R(d, 0, y+7, 31, y+7, WALL_D)
        for i in range(5):
            x = int(H(i, r, seed)*28); yy = y + 2 + int(H(i, r, seed+1)*3)
            R(d, x, yy, x+2, yy, WALL_G)
    return im

def tex_wall_stone():
    im = Image.new('RGBA', (T, T), STONE['B']); d = ImageDraw.Draw(im)
    stone_wall(d, 0, 31, 0, 31, [8, 8, 8, 8], [[12, 10, 10], [8, 12, 12], [11, 11, 10], [14, 9, 9]], [0, 5, 0, 7], caps=False)
    return im

def window_tile():
    im = tex_wall(); d = ImageDraw.Draw(im); px = im.load()
    for x0, x1 in ((2, 5), (26, 29)):
        R(d, x0, 6, x1, 25, C(92,142,98)); R(d, x0, 6, x1, 6, C(130,180,134)); R(d, x1, 7, x1, 25, C(62,104,70))
        for y in range(9, 25, 3): R(d, x0 + 1, y, x1 - 1, y, C(62,104,70))
    R(d, 7, 4, 24, 25, C(122,80,48)); R(d, 7, 4, 24, 5, C(160,110,70)); R(d, 7, 25, 24, 25, C(84,54,34))
    R(d, 9, 7, 22, 23, C(150,204,240)); R(d, 9, 16, 22, 23, C(116,168,222)); R(d, 15, 7, 16, 23, C(122,80,48)); R(d, 9, 14, 22, 15, C(122,80,48))
    for p in ((10,8),(11,8),(10,9),(18,8),(19,8),(18,9),(10,17),(11,17),(18,17),(19,17)): px[p] = C(236,248,255)
    R(d, 5, 26, 26, 27, C(160,110,70)); R(d, 5, 26, 26, 26, C(196,146,96)); R(d, 6, 28, 25, 28, WALL_D)
    return im

def door_tile():
    im = tex_wall(); d = ImageDraw.Draw(im); px = im.load()
    R(d, 5, 2, 26, 4, C(122,80,48)); R(d, 5, 2, 26, 2, C(160,110,70))
    R(d, 7, 5, 24, 31, C(84,54,34))
    R(d, 8, 6, 23, 31, C(160,106,64)); R(d, 8, 6, 23, 7, C(190,134,86))
    for x in (11, 15, 19): R(d, x, 8, x, 31, C(126,82,50))
    R(d, 8, 8, 23, 8, C(126,82,50)); R(d, 10, 12, 21, 18, C(142,92,56)); R(d, 10, 12, 21, 12, C(176,124,80)); R(d, 10, 22, 21, 28, C(142,92,56)); R(d, 10, 22, 21, 22, C(176,124,80))
    R(d, 20, 19, 21, 20, C(250,206,70)); px[20, 19] = C(255,240,160)
    R(d, 4, 28, 27, 31, C(178,174,170)); R(d, 4, 28, 27, 28, C(210,206,200)); R(d, 4, 31, 27, 31, C(130,126,124))
    R(d, 9, 28, 22, 29, C(150,106,64))
    return im

def tex_roof(): 
    im = Image.new('RGBA', (T, T), ROOF_D); px = im.load()
    for r in range(4):
        off = (r % 2) * 4
        for k in range(4):
            x0 = k*8 + off; col = ROOF_C[(k + r*2) % 3]
            for dx in range(8):
                for dy in range(8):
                    c = col
                    if dy == 0: c = ROOF_L
                    elif dy >= 6: c = mix(col, ROOF_DD, 0.35 if dy == 6 else 0.7)
                    elif dx == 0: c = mix(col, ROOF_L, 0.35)
                    elif dx == 7: c = mix(col, ROOF_DD, 0.35)
                    if dy == 7 and dx in (0, 7): c = ROOF_DD
                    mod(px, x0 + dx, r*8 + dy, c)
    return im

def roof_ridge():
    im = tex_roof(); d = ImageDraw.Draw(im)
    R(d, 0, 0, 31, 0, ROOF_DD); R(d, 0, 1, 31, 1, C(238,138,98)); R(d, 0, 2, 31, 4, C(190,72,54)); R(d, 0, 3, 31, 3, C(210,92,66)); R(d, 0, 5, 31, 5, ROOF_DD)
    for x in range(0, 32, 8): R(d, x, 2, x, 4, ROOF_D)
    return im
def roof_side(left):
    im = tex_roof(); d = ImageDraw.Draw(im)
    if left: R(d, 0, 0, 1, 31, ROOF_DD); R(d, 2, 0, 4, 31, C(150,100,64)); R(d, 2, 0, 2, 31, C(190,140,92)); R(d, 5, 0, 5, 31, ROOF_D)
    else:    R(d, 30, 0, 31, 31, ROOF_DD); R(d, 27, 0, 29, 31, C(150,100,64)); R(d, 29, 0, 29, 31, C(104,70,46)); R(d, 26, 0, 26, 31, ROOF_D)
    return im
def roof_eave(side=None):
    im = tex_roof() if side is None else roof_side(side == 'l'); d = ImageDraw.Draw(im)
    R(d, 0, 25, 31, 25, ROOF_DD); R(d, 0, 26, 31, 29, C(150,100,64)); R(d, 0, 26, 31, 26, C(196,146,96)); R(d, 0, 29, 31, 29, C(104,70,46)); R(d, 0, 30, 31, 31, C(176,150,112))
    if side == 'l': R(d, 0, 25, 1, 31, ROOF_DD)
    if side == 'r': R(d, 30, 25, 31, 31, ROOF_DD)
    return im
def chimney():
    bg = tex_roof()
    def f(layer, d):
        R(d, 18, 2, 28, 24, C(168,94,74)); R(d, 18, 2, 19, 24, C(200,124,98)); R(d, 27, 2, 28, 24, C(124,66,54))
        for y in range(5, 24, 4): R(d, 18, y, 28, y, C(112,60,52))
        for y in range(7, 24, 8):
            for x in (22, 26): R(d, x, y-2, x, y, C(112,60,52))
        R(d, 16, 0, 30, 3, STONE['B']); R(d, 16, 0, 30, 0, STONE['L']); R(d, 16, 3, 30, 3, STONE['D'])
    return compose_obj(bg, f)

# ---------------------------------------------------------------- misc terrain
def ledge():
    g = tex_grass(1); im = g.copy(); px = im.load(); d = ImageDraw.Draw(im)
    R(d, 0, 14, 31, 14, C(46,70,44)); R(d, 0, 15, 31, 15, G_L)
    for y in range(16, 28):
        for x in range(32):
            v = H(x, 0, 5)
            px[x, y] = C(178,138,98) if (v < 0.3 and y < 20) else C(150,110,76) if v < 0.7 else C(120,86,58)
            if H(x, y, 6) < 0.05: px[x, y] = C(96,68,46)
    R(d, 0, 28, 31, 29, C(84,58,42))
    for y in (30, 31):
        for x in range(32): px[x, y] = mix(g.getpixel((x, y)), (20, 40, 30, 255), 0.25)
    return im

def stairs():
    bg = tex_grass(1); im = bg.copy(); d = ImageDraw.Draw(im)
    R(d, 0, 0, 2, 31, STONE['D']); R(d, 29, 0, 31, 31, STONE['D']); R(d, 0, 0, 0, 31, STONE['DD']); R(d, 31, 0, 31, 31, STONE['DD'])
    for i in range(4):
        y = i*8
        R(d, 3, y, 28, y+4, STONE['L']); R(d, 3, y+5, 28, y+7, STONE['B']); R(d, 3, y+7, 28, y+7, STONE['D']); R(d, 3, y, 28, y, mix(STONE['L'], (255,255,255,255), 0.4))
    return im

def stepping_stones():
    bg = tex_grass(4); layer = Image.new('RGBA', (T, T), (0,0,0,0))
    for (cx, cy, r) in ((7,6,5),(16,15,6),(25,25,5)):
        shade_shape(layer, lambda x, y, cx=cx, cy=cy, r=r: in_ell(x, y, (cx-r, cy-r+1, cx+r, cy+r-1)), (cx-r, cy-r, cx+r, cy+r), STONE, cx, 0.1)
    layer = outline_img(layer); out = bg.copy(); out.alpha_composite(layer); return out

def bridge_h():
    bg = tex_water(0); d_im = bg.copy(); d = ImageDraw.Draw(d_im)
    sh = Image.new('RGBA', (T, T), (0,0,0,0)); ImageDraw.Draw(sh).rectangle([0, 27, 31, 30], fill=(10,30,70,90)); d_im.alpha_composite(sh)
    layer = Image.new('RGBA', (T, T), (0,0,0,0)); ld = ImageDraw.Draw(layer)
    R(ld, 0, 9, 31, 23, WOOD['B'])
    for x in range(0, 32, 8): R(ld, x, 9, x, 23, WOOD['D']); R(ld, x+1, 9, x+1, 23, WOOD['L'])
    R(ld, 0, 9, 31, 9, WOOD['L']); R(ld, 0, 23, 31, 23, WOOD['D'])
    R(ld, 0, 5, 31, 6, WOOD['B']); R(ld, 0, 5, 31, 5, WOOD['L']); R(ld, 0, 25, 31, 26, WOOD['B']); R(ld, 0, 25, 31, 25, WOOD['L']); R(ld, 0, 26, 31, 26, WOOD['D'])
    for x0 in (2, 18):
        R(ld, x0, 2, x0+3, 9, WOOD['D']); R(ld, x0, 2, x0+3, 3, WOOD['L']); R(ld, x0, 22, x0+3, 28, WOOD['D']); R(ld, x0, 22, x0+3, 23, WOOD['L'])
    layer = outline_img(layer); d_im.alpha_composite(layer); return d_im

# ---------------------------------------------------------------- assemble
tiles = []
def add(name, img, solid, cat):
    if img.size != (T, T): raise SystemExit(f"{name}: bad size {img.size}")
    tiles.append((name, img.convert('RGBA'), solid, cat))

g1, g2 = tex_grass(1), tex_grass(2)
grass_bg = tex_grass(1); grass_bg2 = stack(grass_bg, grass_bg)
water0 = tex_water(0)
sand, dirt = tex_sand(0), tex_dirt(0)

# row 0: water
WAVE[0] = wv_smooth
add('water-still', tex_water(0), True, 'water'); add('water-still-2', tex_water(1), True, 'water')
rv = tex_river(); add('water-river-h', rv, True, 'water'); add('water-river-v', rv.transpose(Image.TRANSPOSE), True, 'water')
for s in 'nesw': add(f'shore-{s}', render_trans(sand, water0, make_land_fn(s, 14), 'shore'), True, 'shore')
# row 1: shore corners (no wave: clean rounded quarters that meet the edge tiles at depth 14)
WAVE[0] = lambda t: 0.0
for c in ('ne', 'se', 'sw', 'nw'): add(f'shore-cape-{c}', render_trans(sand, water0, make_land_fn('cape-' + c, 14), 'shore'), True, 'shore')
for c in ('ne', 'se', 'sw', 'nw'): add(f'shore-bay-{c}', render_trans(sand, water0, make_land_fn('bay-' + c, 14), 'shore'), True, 'shore')
# row 2: ground
add('sand', sand, False, 'ground'); add('sand-2', tex_sand(1), False, 'ground')
add('dirt', dirt, False, 'ground'); add('dirt-2', tex_dirt(1), False, 'ground')
add('grass-plain', g1, False, 'ground'); add('grass-plain-2', g2, False, 'ground')
add('grass-flowered', tex_flowers(), False, 'ground'); add('grass-tall', tex_tall(), False, 'encounter')
WAVE[0] = wv
# row 3: grass edges  (name = the side that is GRASS)
for s in 'nesw': add(f'edge-grass-sand-{s}', render_trans(g1, sand, make_land_fn(s, 13), 'edge'), False, 'edge')
for s in 'nesw': add(f'edge-grass-dirt-{s}', render_trans(g1, dirt, make_land_fn(s, 13), 'edge'), False, 'edge')
# row 4: paths & bridges
add('path-gravel', tex_gravel(), False, 'path'); add('path-dirt', tex_pathdirt(), False, 'path'); add('path-grass', tex_pathgrass(), False, 'path')
add('path-tile', tex_flag(0), False, 'path'); add('path-tile-dark', tex_flag(1), False, 'path'); add('stepping-stones', stepping_stones(), False, 'path')
bh = bridge_h(); add('bridge-wood-h', bh, False, 'bridge'); add('bridge-wood-v', bh.transpose(Image.TRANSPOSE), False, 'bridge')
# row 5: trees
add('tree-short', tree_short(grass_bg), True, 'tree')
tt = tree_tall(grass_bg2); add('tree-tall-top', tt.crop((0, 0, T, T)), True, 'tree'); add('tree-tall-trunk', tt.crop((0, T, T, 2*T)), True, 'tree')
add('tree-bush', bush(grass_bg), True, 'tree'); add('tree-bush-berries', bush(grass_bg, True), True, 'tree')
tp = tree_pine(grass_bg2); add('tree-pine-top', tp.crop((0, 0, T, T)), True, 'tree'); add('tree-pine-trunk', tp.crop((0, T, T, 2*T)), True, 'tree')
add('tree-stump', stump(grass_bg), True, 'tree')
# row 6: fences
for nm, fn, sb in (('fence-wood-low-h', wood_low_h, (0,28,31,30)), ('fence-wood-low-v', wood_low_v, (20,0,22,31)),
                   ('fence-wood-high-h', wood_high_h, (0,28,31,30)), ('fence-wood-high-v', wood_high_v, (20,0,22,31)),
                   ('fence-stone-low-h', stone_low_h, (0,28,31,30)), ('fence-stone-low-v', stone_low_v, (22,0,24,31)),
                   ('fence-stone-high-h', stone_high_h, (0,28,31,30)), ('fence-stone-high-v', stone_high_v, (23,0,25,31))):
    add(nm, fence_tile(fn, sb, grass_bg), True, 'fence')
# row 7: buildings
add('building-wall', tex_wall(), True, 'building'); add('building-window', window_tile(), True, 'building'); add('building-door', door_tile(), False, 'door')
add('building-roof', tex_roof(), True, 'building'); add('building-roof-left', roof_side(True), True, 'building'); add('building-roof-right', roof_side(False), True, 'building')
add('building-roof-ridge', roof_ridge(), True, 'building'); add('building-wall-stone', tex_wall_stone(), True, 'building')
# row 8: props
add('lily-pad', lily(water0), True, 'water'); add('reeds', reeds(water0), True, 'water'); add('ledge', ledge(), False, 'ledge'); add('stairs', stairs(), False, 'ground')
add('sign', sign(grass_bg), True, 'prop'); add('well', well(grass_bg), True, 'prop'); add('boulder', boulder(grass_bg), True, 'prop'); add('rocks-small', rocks(grass_bg), True, 'prop')
# row 9: roof eaves + extras
add('building-roof-eave', roof_eave(), True, 'building'); add('building-roof-eave-left', roof_eave('l'), True, 'building'); add('building-roof-eave-right', roof_eave('r'), True, 'building')
add('building-chimney', chimney(), True, 'building'); add('lamp-post', lamp(grass_bg), True, 'prop'); add('barrel', barrel(grass_bg), True, 'prop'); add('crate', crate(grass_bg), True, 'prop'); add('flower-bed', flowerbed(grass_bg), True, 'prop')

# row 10: editor-only marker tiles (solid colour). Paint these on the collision / above / sight
# layers in Tiled so they are easy to see. The game never draws those layers.
def marker(rgb):
    im = Image.new('RGBA', (T, T), rgb + (255,)); ImageDraw.Draw(im).rectangle([0, 0, T-1, T-1], outline=tuple(max(0, c-60) for c in rgb) + (255,))
    return im
add('marker-collision-red', marker((230, 40, 40)), True, 'marker')
add('marker-above-yellow', marker((245, 215, 40)), False, 'marker')
add('marker-sight-orange', marker((245, 140, 30)), False, 'marker')
# Object-layer marker tiles: place with Tiled's Insert Tile tool on the landmarks / spawns object layers.
from PIL import ImageFont
try: _font = ImageFont.load_default(size=22)
except TypeError: _font = ImageFont.load_default()
def obj_marker(rgb, letter, fg=(255, 255, 255)):
    im = Image.new('RGBA', (T, T), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([1, 1, T-2, T-2], radius=6, fill=rgb + (255,), outline=(20, 20, 20, 255), width=2)
    bb = d.textbbox((0, 0), letter, font=_font); w, h = bb[2]-bb[0], bb[3]-bb[1]
    d.text(((T-w)//2 - bb[0], (T-h)//2 - bb[1]), letter, font=_font, fill=fg + (255,))
    return im
for nm, rgb, ch, fg in (('obj-tower', (120, 50, 170), 'T', (255,255,255)), ('obj-zone-boss-entrance', (200, 40, 150), 'B', (255,255,255)),
                        ('obj-final-boss-gate', (30, 30, 30), 'G', (255,215,0)), ('obj-camp-f1', (40, 90, 220), '1', (255,255,255)),
                        ('obj-camp-f2', (40, 160, 70), '2', (255,255,255)), ('obj-safe-house', (40, 190, 200), 'S', (20,20,20)),
                        ('obj-mob-spawn', (150, 200, 60), 'M', (20,20,20)), ('obj-roaming-miniboss', (240, 130, 170), 'R', (20,20,20))):
    add(nm, obj_marker(rgb, ch, fg), False, 'object-marker')
# Extra shoreline tiles for convex corners (land on two adjacent sides) so lakes/coasts can have rounded corners.
def ell_fn(kind, depth, r=8):
    sy = -1 if kind[0] == 'n' else 1; sx = 1 if kind[1] == 'e' else -1
    def f(x, y):
        X = x if sx > 0 else 31 - x; Y = y if sy < 0 else 31 - y
        if (31 - X) < depth or Y < depth: return True
        dx = (31 - depth) - X; dy = Y - depth
        return 0 <= dx < r and 0 <= dy < r and (r-dx)**2 + (r-dy)**2 > r*r
    return f
WAVE[0] = lambda t: 0.0
for c in ('ne', 'se', 'sw', 'nw'): add(f'shore-ell-{c}', render_trans(sand, water0, ell_fn(c, 14), 'shore'), True, 'shore')
for c in ('ne', 'se', 'sw', 'nw'): add(f'edge-grass-sand-cape-{c}', render_trans(g1, sand, make_land_fn('cape-' + c, 13), 'edge'), False, 'edge')
for c in ('ne', 'se', 'sw', 'nw'): add(f'edge-grass-sand-ell-{c}', render_trans(g1, sand, ell_fn(c, 13), 'edge'), False, 'edge')
# Wide-bridge pieces. A bridge crossing a river 1 tile 'thick' uses bridge-wood-h / -v. A thicker bridge is stacked from
# a rail-on-one-side row, any number of no-rail middle rows, and a rail-on-the-other-side row.
def bridge_var(top, bottom):
    d_im = tex_water(0)
    layer = Image.new('RGBA', (T, T), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    y0 = 9 if top else 0; y1 = 23 if bottom else 31
    R(ld, 0, y0, 31, y1, WOOD['B'])
    for x in range(0, 32, 8): R(ld, x, y0, x, y1, WOOD['D']); R(ld, x+1, y0, x+1, y1, WOOD['L'])
    if top:
        R(ld, 0, y0, 31, y0, WOOD['L']); R(ld, 0, 5, 31, 6, WOOD['B']); R(ld, 0, 5, 31, 5, WOOD['L'])
        for x0 in (2, 18): R(ld, x0, 2, x0+3, 9, WOOD['D']); R(ld, x0, 2, x0+3, 3, WOOD['L'])
    if bottom:
        R(ld, 0, y1, 31, y1, WOOD['D']); R(ld, 0, 25, 31, 26, WOOD['B']); R(ld, 0, 25, 31, 25, WOOD['L']); R(ld, 0, 26, 31, 26, WOOD['D'])
        for x0 in (2, 18): R(ld, x0, 22, x0+3, 28, WOOD['D']); R(ld, x0, 22, x0+3, 23, WOOD['L'])
    layer = outline_img(layer); d_im.alpha_composite(layer); return d_im
bn, bm, bs = bridge_var(True, False), bridge_var(False, False), bridge_var(False, True)
add('bridge-wood-h-n', bn, False, 'bridge'); add('bridge-wood-h-mid', bm, False, 'bridge'); add('bridge-wood-h-s', bs, False, 'bridge')
add('bridge-wood-v-w', bn.transpose(Image.TRANSPOSE), False, 'bridge'); add('bridge-wood-v-mid', bm.transpose(Image.TRANSPOSE), False, 'bridge'); add('bridge-wood-v-e', bs.transpose(Image.TRANSPOSE), False, 'bridge')
# ---- mountains (east border): rock fields, snowy rock, peaks, and grass->rock edges ----------------
ROCK = {'L': C(176,168,156), 'B': C(136,128,120), 'D': C(100,94,90), 'DD': C(66,62,62)}
SNOWC = {'L': C(252,254,255), 'B': C(224,234,246), 'D': C(176,194,222)}
def tex_rock(var=0, snow=False, dark=False):
    base = SNOWC if snow else ROCK
    im = Image.new('RGBA', (T, T), base['B']); px = im.load()
    for y in range(T):
        for x in range(T):
            v = math.sin(2*math.pi*2*y/32 + 1.3*math.sin(2*math.pi*x/32 + var*1.7) + var*0.9)
            if v > 0.55: px[x, y] = base['L']
            elif v < -0.6: px[x, y] = base['D']
    for i in range(14):                                   # cracks
        x, y = int(H(i,1,var+40)*30), int(H(i,2,var+40)*30)
        n = 3 + int(H(i,3,var+40)*4); dx = 1 if H(i,4,var+40) < 0.5 else -1
        for k in range(n): mod(px, x+dx*k, y+(k//2), (ROCK['DD'] if not snow else SNOWC['D']))
    for i in range(40):                                   # speckles
        x, y = int(H(i,5,var+41)*32), int(H(i,6,var+41)*32)
        mod(px, x, y, base['L'] if H(i,7,var+41) < 0.5 else base['D'])
    if snow:
        for i in range(7):
            x, y = int(H(i,8,var+42)*28), int(H(i,9,var+42)*28)
            for k in range(3): mod(px, x+k, y, ROCK['B']); mod(px, x+k, y+1, ROCK['D'])
    if dark:
        for y in range(T):
            for x in range(T): px[x, y] = mix(px[x, y], (24, 22, 34), 0.30)
    return im
def peak_tile(bg, snowcap=True):
    im = bg.copy(); d = ImageDraw.Draw(im)
    sh = Image.new('RGBA', (T, T), (0, 0, 0, 0)); ImageDraw.Draw(sh).polygon([(3,29),(29,29),(31,26),(8,26)], fill=(20,18,26,90)); im.alpha_composite(sh)
    layer = Image.new('RGBA', (T, T), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    ld.polygon([(2,28),(16,3),(16,28)], fill=ROCK['L']); ld.polygon([(16,3),(30,28),(16,28)], fill=ROCK['D'])
    ld.polygon([(10,28),(16,14),(20,28)], fill=ROCK['B'])
    if snowcap:
        ld.polygon([(16,3),(10,14),(13,12),(16,16),(19,12),(22,14)], fill=SNOWC['L'])
        ld.polygon([(16,3),(22,14),(19,12),(16,16)], fill=SNOWC['D'])
    layer = outline_img(layer); im.alpha_composite(layer); return im
rk = tex_rock(0)
add('mountain-rock', rk, True, 'mountain'); add('mountain-rock-2', tex_rock(1), True, 'mountain')
add('mountain-rock-dark', tex_rock(2, dark=True), True, 'mountain'); add('mountain-snow', tex_rock(3, snow=True), True, 'mountain')
add('mountain-peak', peak_tile(tex_rock(1), False), True, 'mountain'); add('mountain-peak-snow', peak_tile(tex_rock(3, snow=True), True), True, 'mountain')
WAVE[0] = wv
for sd in 'nesw': add(f'edge-grass-rock-{sd}', render_trans(g1, rk, make_land_fn(sd, 13), 'edge'), True, 'edge')
WAVE[0] = lambda t: 0.0
for c in ('ne', 'se', 'sw', 'nw'): add(f'edge-grass-rock-cape-{c}', render_trans(g1, rk, make_land_fn('cape-' + c, 13), 'edge'), True, 'edge')
for c in ('ne', 'se', 'sw', 'nw'): add(f'edge-grass-rock-ell-{c}', render_trans(g1, rk, ell_fn(c, 13), 'edge'), True, 'edge')
assert len(tiles) <= COLS * ROWS, len(tiles)
sheet = Image.new('RGBA', (T*COLS, T*ROWS), (0, 0, 0, 0))
for i, (_, im, _, _) in enumerate(tiles): sheet.paste(im, ((i % COLS)*T, (i // COLS)*T))
os.makedirs(f"{OUTDIR}/assets/sprites", exist_ok=True)
sheet.save(f"{OUTDIR}/assets/sprites/tileset_overworld.png")
meta = {"tile_size": T, "columns": COLS, "rows": ROWS, "gid_note": "Tiled gid = id + 1",
        "tiles": [{"id": i, "gid": i+1, "name": n, "solid": s, "category": c} for i, (n, _, s, c) in enumerate(tiles)]}
with open(f"{OUTDIR}/assets/sprites/tileset_overworld.json", "w", newline="\n") as f: json.dump(meta, f, indent=1); f.write("\n")
names = {n: i for i, (n, *_ ) in enumerate(tiles)}

# labeled preview (3x) + a demo scene to check everything works together
Z = 3
prev = sheet.resize((sheet.width*Z, sheet.height*Z), Image.NEAREST).convert('RGBA'); pd = ImageDraw.Draw(prev)
for i in range(len(tiles)):
    x, y = (i % COLS)*T*Z, (i // COLS)*T*Z
    pd.rectangle([x, y, x+T*Z-1, y+T*Z-1], outline=(255,255,255,70))
    pd.text((x+3, y+2), str(i), fill=(0,0,0,255)); pd.text((x+2, y+1), str(i), fill=(255,255,255,255))
prev.save(f"{OUTDIR}/preview_tileset_labeled.png")

W_, H_ = 22, 15
scene = [['grass-plain' if (x + y) % 3 else 'grass-plain-2' for x in range(W_)] for y in range(H_)]
def put(x, y, n): scene[y][x] = n
for x in range(W_):
    for y in (0, 1, 2): put(x, y, 'water-still' if (x + y) % 2 else 'water-still-2')
    put(x, 3, 'shore-s'); put(x, 4, 'sand'); put(x, 5, 'sand-2' if x % 3 == 0 else 'sand'); put(x, 6, 'edge-grass-sand-s')
put(0, 3, 'shore-cape-se'); put(W_-1, 3, 'shore-cape-sw')
for y in range(3, 15):
    put(18, y, 'water-river-v')
put(18, 11, 'bridge-wood-v')
for y in range(7, 15): put(9, y, 'path-dirt') if y != 14 else put(9, y, 'path-tile')
for x in range(9, 18): put(x, 12, 'path-gravel') if x != 9 else None
put(9, 12, 'path-tile')
# house
for x in range(3, 8): put(x, 7, 'building-roof-ridge')
for x in range(3, 8): put(x, 8, 'building-roof')
put(3, 8, 'building-roof-left'); put(7, 8, 'building-roof-right'); put(5, 7, 'building-chimney') if False else None
for x in range(3, 8): put(x, 9, 'building-roof-eave')
put(3, 9, 'building-roof-eave-left'); put(7, 9, 'building-roof-eave-right')
for x in range(3, 8): put(x, 10, 'building-wall')
put(4, 10, 'building-window'); put(6, 10, 'building-window'); put(5, 11, 'building-door'); put(5, 10, 'building-wall')
put(4, 11, 'building-wall-stone'); put(3, 11, 'building-wall-stone'); put(6, 11, 'building-wall-stone'); put(7, 11, 'building-wall-stone')
put(3, 10, 'building-wall'); put(7, 10, 'building-wall')
for x in range(10, 17): put(x, 8, 'fence-wood-low-h')
for x in range(10, 17): put(x, 9, 'fence-stone-low-h') if False else None
put(12, 10, 'grass-tall'); put(13, 10, 'grass-tall'); put(12, 11, 'grass-tall'); put(13, 11, 'grass-tall')
put(14, 10, 'grass-flowered'); put(15, 10, 'grass-flowered')
put(1, 7, 'tree-tall-top'); put(1, 8, 'tree-tall-trunk'); put(0, 9, 'tree-short'); put(2, 11, 'tree-bush'); put(1, 12, 'tree-bush-berries')
put(20, 7, 'tree-pine-top'); put(20, 8, 'tree-pine-trunk'); put(19, 9, 'tree-short'); put(21, 10, 'tree-short')
put(7, 13, 'sign'); put(11, 13, 'lamp-post'); put(14, 13, 'well'); put(16, 13, 'boulder'); put(2, 13, 'flower-bed'); put(12, 14, 'barrel'); put(13, 14, 'crate')
put(4, 14, 'fence-stone-high-h'); put(5, 14, 'fence-stone-high-h'); put(6, 14, 'fence-wood-high-h')
put(15, 14, 'ledge'); put(16, 14, 'ledge'); put(17, 14, 'ledge'); put(8, 12, 'stepping-stones')
put(10, 6, 'lily-pad') if False else None
img = Image.new('RGBA', (W_*T, H_*T))
for y in range(H_):
    for x in range(W_): img.paste(tiles[names[scene[y][x]]][1], (x*T, y*T))
img.resize((img.width*2, img.height*2), Image.NEAREST).save(f"{OUTDIR}/preview_scene.png")
print("ok", len(tiles), "tiles", sheet.size)
