"""Appends town tiles (coloured roofs + guild banners) to tileset_overworld.png/json.
Existing ids 0..126 are untouched. Usage: add_town_tiles.py <sprites_dir>"""
import sys, json, numpy as np
from PIL import Image, ImageDraw
D = sys.argv[1]
T, COLS = 32, 8
sheet = Image.open(f"{D}/tileset_overworld.png").convert("RGBA")
meta = json.load(open(f"{D}/tileset_overworld.json"))
tiles = meta["tiles"]
ids = {t["name"]: t["id"] for t in tiles}
if "roof-mage" in ids: sys.exit("already added")
ROWS = 20
new = Image.new("RGBA", (T*COLS, T*ROWS), (0, 0, 0, 0)); new.paste(sheet, (0, 0)); sheet = new
def tile(i): return sheet.crop(((i%COLS)*T, (i//COLS)*T, (i%COLS)*T+T, (i//COLS)*T+T))
def recolor(img, hue, sat, val):
    a = np.array(img.convert("RGBA")); al = a[..., 3].copy()
    hsv = np.array(Image.fromarray(a[..., :3]).convert("HSV")).astype(float)
    m = (hsv[..., 1] > 40)                       # only coloured pixels (leave dark outlines)
    hsv[..., 0] = np.where(m, hue, hsv[..., 0])
    hsv[..., 1] = np.where(m, np.clip(hsv[..., 1]*sat, 0, 255), np.clip(hsv[..., 1]*sat, 0, 255))
    hsv[..., 2] = np.clip(hsv[..., 2]*val, 0, 255)
    rgb = np.array(Image.fromarray(hsv.astype("uint8"), "HSV").convert("RGB"))
    return Image.fromarray(np.dstack([rgb, al]), "RGBA")
nid = [127]
def add(name, img, solid, cat):
    i = nid[0]; nid[0] += 1
    sheet.paste(img, ((i%COLS)*T, (i//COLS)*T))
    tiles.append({"id": i, "gid": i+1, "name": name, "solid": solid, "category": cat})
base = ["building-roof","building-roof-left","building-roof-right","building-roof-ridge",
        "building-roof-eave","building-roof-eave-left","building-roof-eave-right"]
short = ["roof","roof-left","roof-right","roof-ridge","roof-eave","roof-eave-left","roof-eave-right"]
variants = {"mage": (150, 1.0, 0.95), "knight": (140, 0.18, 0.95), "rogue": (80, 0.95, 0.85), "meeting": (28, 0.9, 1.12)}
for v, (h, s, val) in variants.items():
    for b, sh in zip(base, short):
        add(f"{sh}-{v}", recolor(tile(ids[b]), h, s, val), True, "building")
# banners hung on a wall tile (door side), one per building type
def banner(wall, col, emblem):
    im = tile(ids[wall]).copy(); d = ImageDraw.Draw(im)
    dark = (30, 24, 36, 255)
    d.rectangle([8, 1, 23, 2], fill=(120, 84, 48, 255), outline=dark)      # rod
    d.polygon([(9,3),(22,3),(22,24),(15.5,29),(9,24)], fill=col, outline=dark)
    w = (245, 238, 215, 255)
    if emblem == "star":
        d.polygon([(16,8),(17.5,12),(21,12),(18.5,14.5),(19.5,18.5),(16,16),(12.5,18.5),(13.5,14.5),(11,12),(14.5,12)], fill=w)
    elif emblem == "shield":
        d.polygon([(11,8),(21,8),(21,15),(16,21),(11,15)], fill=w); d.line([(16,9),(16,19)], fill=col, width=2)
    elif emblem == "dagger":
        d.polygon([(16,7),(18,10),(18,17),(14,17),(14,10)], fill=w); d.rectangle([12,17,20,18], fill=w); d.rectangle([15,19,17,22], fill=w)
    else:  # meeting: two joined circles
        d.ellipse([10,10,17,17], outline=w, width=2); d.ellipse([15,10,22,17], outline=w, width=2)
    return im
add("banner-mage", banner("building-wall", (58, 80, 190, 255), "star"), True, "building")
add("banner-knight", banner("building-wall-stone", (176, 40, 44, 255), "shield"), True, "building")
add("banner-rogue", banner("building-wall", (48, 140, 70, 255), "dagger"), True, "building")
add("banner-meeting", banner("building-wall-stone", (214, 168, 40, 255), "rings"), True, "building")
assert nid[0] <= COLS*ROWS
meta["rows"] = ROWS
sheet.save(f"{D}/tileset_overworld.png")
json.dump(meta, open(f"{D}/tileset_overworld.json", "w", newline="\n"), indent=1)
print("added up to id", nid[0]-1)
