"""Appends camp tiles (campfire, tents, flags) to tileset_overworld.png/json. Ids 0..158 untouched.
Usage: add_camp_tiles.py <sprites_dir>"""
import sys, json
from PIL import Image, ImageDraw
D = sys.argv[1]; T, COLS, ROWS = 32, 8, 24
sheet = Image.open(f"{D}/tileset_overworld.png").convert("RGBA")
meta = json.load(open(f"{D}/tileset_overworld.json")); tiles = meta["tiles"]
ids = {t["name"]: t["id"] for t in tiles}
if "campfire" in ids: sys.exit("already added")
new = Image.new("RGBA", (T*COLS, T*ROWS), (0, 0, 0, 0)); new.paste(sheet, (0, 0)); sheet = new
def tile(n):
    i = ids[n]; return sheet.crop(((i%COLS)*T, (i//COLS)*T, (i%COLS)*T+T, (i//COLS)*T+T)).copy()
nid = [max(ids.values()) + 1]
def add(name, img, solid, cat):
    i = nid[0]; nid[0] += 1
    sheet.paste(img, ((i%COLS)*T, (i//COLS)*T))
    tiles.append({"id": i, "gid": i+1, "name": name, "solid": solid, "category": cat})
K = (28, 22, 30, 255)
def campfire():
    im = tile("dirt"); d = ImageDraw.Draw(im)
    d.ellipse([5, 17, 27, 29], fill=(0, 0, 0, 60))
    for a in range(0, 360, 45):                                   # stone ring
        import math; x = 16 + 10*math.cos(math.radians(a)); y = 22 + 6*math.sin(math.radians(a))
        d.ellipse([x-3, y-3, x+3, y+3], fill=(130, 130, 138, 255), outline=K)
    d.line([(9, 25), (23, 19)], fill=(96, 62, 34, 255), width=3); d.line([(9, 19), (23, 25)], fill=(110, 72, 40, 255), width=3)
    d.polygon([(16, 4), (22, 15), (20, 21), (12, 21), (10, 15)], fill=(236, 110, 30, 255), outline=K)
    d.polygon([(16, 9), (19.5, 16), (18, 20), (14, 20), (12.5, 16)], fill=(255, 196, 60, 255))
    d.polygon([(16, 14), (17.5, 18), (14.5, 18)], fill=(255, 245, 190, 255))
    return im
def tent(body, trim):
    im = tile("grass-plain"); d = ImageDraw.Draw(im)
    d.ellipse([2, 22, 30, 30], fill=(0, 0, 0, 55))
    d.polygon([(3, 27), (16, 4), (29, 27)], fill=body, outline=K)
    d.polygon([(16, 4), (29, 27), (21, 27)], fill=tuple(max(0, c-35) for c in body[:3]) + (255,))
    d.polygon([(12, 27), (16, 14), (20, 27)], fill=(24, 18, 28, 255))
    d.line([(16, 4), (16, 1)], fill=K, width=2); d.polygon([(16, 1), (22, 2), (16, 4)], fill=trim, outline=K)
    d.line([(6, 22), (26, 22)], fill=trim, width=1)
    return im
def flag(cloth):
    im = tile("grass-plain"); d = ImageDraw.Draw(im)
    d.ellipse([9, 25, 23, 30], fill=(0, 0, 0, 55))
    d.rectangle([15, 3, 16, 28], fill=(96, 62, 34, 255), outline=K)
    d.polygon([(17, 4), (28, 6), (25, 11), (28, 16), (17, 15)], fill=cloth, outline=K)
    d.ellipse([19, 8, 23, 12], fill=(240, 235, 220, 255))
    return im
add("campfire", campfire(), True, "prop")
add("tent-f1", tent((86, 44, 120, 255), (200, 50, 70, 255)), True, "prop")
add("tent-f2", tent((70, 112, 96, 255), (226, 218, 190, 255)), True, "prop")
add("flag-f1", flag((120, 40, 150, 255)), True, "prop")
add("flag-f2", flag((60, 150, 120, 255)), True, "prop")
assert nid[0] <= COLS*ROWS
meta["rows"] = ROWS
sheet.save(f"{D}/tileset_overworld.png")
json.dump(meta, open(f"{D}/tileset_overworld.json", "w", newline="\n"), indent=1)
print("added up to id", nid[0]-1)
