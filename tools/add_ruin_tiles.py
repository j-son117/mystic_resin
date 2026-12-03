"""Appends ruin tiles (mossy walls, broken walls, pillars, rubble, flagstone floors).
Usage: add_ruin_tiles.py <sprites_dir>"""
import sys, json, random
from PIL import Image, ImageDraw
D = sys.argv[1]; T, COLS = 32, 8
sheet = Image.open(f"{D}/tileset_overworld.png").convert("RGBA"); meta = json.load(open(f"{D}/tileset_overworld.json")); tiles = meta["tiles"]
ids = {t["name"]: t["id"] for t in tiles}
if "ruin-wall-h" in ids: sys.exit("already added")
nid = [max(ids.values()) + 1]
def base(n='grass-plain'):
    i = ids[n]; return sheet.crop(((i%COLS)*T, (i//COLS)*T, (i%COLS)*T+T, (i//COLS)*T+T)).copy()
def add(name, img, solid, cat):
    i = nid[0]; nid[0] += 1; sheet.paste(img, ((i%COLS)*T, (i//COLS)*T))
    tiles.append({"id": i, "gid": i+1, "name": name, "solid": solid, "category": cat})
K = (40, 36, 48, 255); S1 = (156, 156, 164, 255); S2 = (118, 118, 130, 255); S3 = (186, 186, 194, 255); MOSS = (92, 132, 72, 255); MOSS2 = (66, 104, 58, 255)
def bricks(d, x0, y0, x1, y1, seed, horizontal=True):
    r = random.Random(seed); d.rectangle([x0, y0, x1, y1], fill=S1, outline=K)
    if horizontal:
        for yy in range(y0+4, y1, 4):
            d.line([(x0+1, yy), (x1-1, yy)], fill=S2)
            off = r.randint(0, 6)
            for xx in range(x0+off, x1, 8): d.line([(xx, yy-4), (xx, yy)], fill=S2)
    else:
        for xx in range(x0+4, x1, 4):
            d.line([(xx, y0+1), (xx, y1-1)], fill=S2)
            off = r.randint(0, 6)
            for yy in range(y0+off, y1, 8): d.line([(xx-4, yy), (xx, yy)], fill=S2)
def moss(d, x0, y0, x1, y1, seed, n=7):
    r = random.Random(seed)
    for _ in range(n):
        x = r.randint(x0, x1-2); y = r.randint(y0, y1-2); d.rectangle([x, y, x+r.randint(1, 3), y+r.randint(0, 1)], fill=MOSS if r.random() < .6 else MOSS2)
def wall_h(broken, seed):
    im = base(); d = ImageDraw.Draw(im); d.ellipse([2, 21, 30, 29], fill=(0, 0, 0, 50))
    if not broken:
        bricks(d, 0, 10, 31, 23, seed); d.line([(1, 11), (30, 11)], fill=S3)
    else:
        bricks(d, 0, 14, 31, 23, seed)
        for x0, h in ((1, 6), (7, 3), (15, 5), (22, 2), (26, 5)): d.rectangle([x0, 14-h, x0+5, 14], fill=S1, outline=K); d.line([(x0+1, 14-h+1), (x0+4, 14-h+1)], fill=S3)
    moss(d, 1, 10 if not broken else 8, 30, 22, seed+1); return im
def wall_v(broken, seed):
    im = base(); d = ImageDraw.Draw(im); d.ellipse([7, 26, 25, 31], fill=(0, 0, 0, 50))
    if not broken:
        bricks(d, 10, 0, 21, 31, seed, False); d.line([(11, 1), (11, 30)], fill=S3)
    else:
        bricks(d, 10, 0, 21, 13, seed, False); bricks(d, 10, 20, 21, 31, seed+3, False)
        d.rectangle([8, 14, 23, 19], fill=S2, outline=K); d.rectangle([12, 15, 16, 18], fill=S1)       # collapsed gap with rubble
        d.rectangle([4, 24, 8, 28], fill=S1, outline=K); d.rectangle([22, 17, 27, 21], fill=S1, outline=K)
    moss(d, 10, 1, 21, 30, seed+1); return im
def pillar(broken):
    im = base(); d = ImageDraw.Draw(im); d.ellipse([4, 22, 28, 31], fill=(0, 0, 0, 55))
    if not broken:
        d.rectangle([9, 8, 22, 28], fill=S1, outline=K); d.rectangle([7, 5, 24, 10], fill=S3, outline=K)
    else:
        d.rectangle([9, 16, 22, 28], fill=S1, outline=K); d.polygon([(9, 16), (12, 11), (15, 15), (18, 10), (22, 16)], fill=S3, outline=K)
        d.rectangle([2, 25, 7, 29], fill=S1, outline=K); d.rectangle([23, 26, 29, 30], fill=S2, outline=K)
    for y in (14, 20, 25): d.line([(10, y), (21, y)], fill=S2)
    moss(d, 9, 10, 22, 27, 91, 5); return im
def rubble():
    im = base(); d = ImageDraw.Draw(im); d.ellipse([3, 20, 29, 30], fill=(0, 0, 0, 50))
    for (x, y, w, h, c) in ((4, 16, 12, 10, S2), (15, 15, 12, 11, S1), (9, 8, 14, 12, S1)):
        d.ellipse([x, y, x+w, y+h], fill=c, outline=K); d.line([(x+3, y+3), (x+w-4, y+2)], fill=S3)
    moss(d, 7, 10, 24, 24, 6, 5); return im
def floor(seed, mossy):
    im = Image.new("RGBA", (T, T), S2); d = ImageDraw.Draw(im); r = random.Random(seed)
    d.rectangle([0, 0, 31, 31], fill=(112, 112, 124, 255))
    for (a, b, c, e) in ((0, 0, 15, 15), (16, 0, 31, 12), (0, 16, 11, 31), (12, 13, 31, 31)):
        d.rectangle([a, b, c, e], fill=(136, 136, 146, 255) if r.random() < .5 else (128, 128, 138, 255), outline=(92, 92, 104, 255))
    for _ in range(3): x = r.randint(2, 28); y = r.randint(2, 28); d.line([(x, y), (x+r.randint(-5, 5), y+r.randint(2, 6))], fill=(86, 86, 98, 255))
    if mossy: moss(d, 1, 1, 30, 30, seed, 14)
    else: moss(d, 1, 1, 30, 30, seed, 3)
    return im
add("ruin-wall-h", wall_h(False, 1), True, "ruin"); add("ruin-wall-v", wall_v(False, 2), True, "ruin")
add("ruin-wall-h-broken", wall_h(True, 3), True, "ruin"); add("ruin-wall-v-broken", wall_v(True, 4), True, "ruin")
add("ruin-pillar", pillar(False), True, "ruin"); add("ruin-pillar-broken", pillar(True), True, "ruin"); add("ruin-rubble", rubble(), True, "ruin")
add("ruin-floor", floor(7, False), False, "ruin"); add("ruin-floor-mossy", floor(9, True), False, "ruin")
meta["rows"] = max(meta.get("rows", 24), 24)
sheet.save(f"{D}/tileset_overworld.png"); json.dump(meta, open(f"{D}/tileset_overworld.json", "w", newline="\n"), indent=1)
print("added up to id", nid[0]-1)
