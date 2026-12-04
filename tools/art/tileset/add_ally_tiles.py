"""Appends ally camp tiles: tent-ally, flag-ally, waymark (checkpoint stone). Usage: add_ally_tiles.py <sprites_dir>"""
import sys, json
from PIL import Image, ImageDraw
D = sys.argv[1]; T, COLS = 32, 8
sheet = Image.open(f"{D}/tileset_overworld.png").convert("RGBA"); meta = json.load(open(f"{D}/tileset_overworld.json")); tiles = meta["tiles"]
ids = {t["name"]: t["id"] for t in tiles}
if "tent-ally" in ids: sys.exit("already added")
def tile(n):
    i = ids[n]; return sheet.crop(((i%COLS)*T, (i//COLS)*T, (i%COLS)*T+T, (i//COLS)*T+T)).copy()
nid = [max(ids.values()) + 1]
def add(name, img, solid, cat):
    i = nid[0]; nid[0] += 1
    assert i < COLS*(sheet.height//T)
    sheet.paste(img, ((i%COLS)*T, (i//COLS)*T)); tiles.append({"id": i, "gid": i+1, "name": name, "solid": solid, "category": cat})
K = (28, 22, 30, 255)
def tent():
    im = tile("grass-plain"); d = ImageDraw.Draw(im); body = (70, 110, 190, 255); trim = (240, 236, 220, 255)
    d.ellipse([2, 22, 30, 30], fill=(0, 0, 0, 55))
    d.polygon([(3, 27), (16, 4), (29, 27)], fill=body, outline=K)
    d.polygon([(16, 4), (29, 27), (21, 27)], fill=(48, 80, 150, 255))
    d.polygon([(12, 27), (16, 14), (20, 27)], fill=(24, 18, 28, 255))
    d.line([(16, 4), (16, 1)], fill=K, width=2); d.polygon([(16, 1), (22, 2), (16, 4)], fill=trim, outline=K)
    d.line([(6, 22), (26, 22)], fill=trim, width=1)
    return im
def flag():
    im = tile("grass-plain"); d = ImageDraw.Draw(im)
    d.ellipse([9, 25, 23, 30], fill=(0, 0, 0, 55))
    d.rectangle([15, 3, 16, 28], fill=(96, 62, 34, 255), outline=K)
    d.polygon([(17, 4), (28, 6), (25, 11), (28, 16), (17, 15)], fill=(70, 110, 190, 255), outline=K)
    d.ellipse([19, 8, 23, 12], fill=(240, 236, 220, 255))
    return im
def waymark():
    im = tile("grass-plain"); d = ImageDraw.Draw(im)
    d.ellipse([5, 24, 27, 31], fill=(0, 0, 0, 60))
    d.polygon([(9, 27), (11, 8), (21, 8), (23, 27)], fill=(138, 138, 148, 255), outline=K)           # standing stone
    d.polygon([(21, 8), (23, 27), (19, 27), (18, 10)], fill=(104, 104, 116, 255))
    d.polygon([(16, 11), (19, 17), (16, 23), (13, 17)], outline=(110, 220, 255, 255), fill=(40, 90, 120, 255))   # glowing rune
    d.line([(16, 13), (16, 21)], fill=(200, 250, 255, 255), width=1)
    return im
add("tent-ally", tent(), True, "prop"); add("flag-ally", flag(), True, "prop"); add("waymark", waymark(), True, "prop")
sheet.save(f"{D}/tileset_overworld.png"); json.dump(meta, open(f"{D}/tileset_overworld.json", "w", newline="\n"), indent=1)
print("added ids", nid[0]-3, "to", nid[0]-1)
