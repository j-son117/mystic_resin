"""Adds one-way ledge tiles ledge-n/e/s/w. The suffix is the direction you can hop (drop) across it.
Each tile json entry gets "hop_dir": "n|e|s|w" and solid=false; the game decides to block moves that go against it.
Usage: add_ledge_tiles.py <sprites_dir>"""
import sys, json, random
from PIL import Image, ImageDraw
D = sys.argv[1]; T, COLS = 32, 8
sheet = Image.open(f"{D}/tileset_overworld.png").convert("RGBA"); meta = json.load(open(f"{D}/tileset_overworld.json")); tiles = meta["tiles"]
ids = {t["name"]: t["id"] for t in tiles}
if "ledge-s" in ids: sys.exit("already added")
nid = max(ids.values()) + 1
gi = ids["grass-plain"]
def grass(): return sheet.crop(((gi%COLS)*T, (gi//COLS)*T, (gi%COLS)*T+T, (gi//COLS)*T+T)).copy()
K = (40, 30, 30, 255); E1 = (150, 106, 66, 255); E2 = (120, 82, 50, 255); E3 = (176, 132, 86, 255)
def south():
    im = grass(); d = ImageDraw.Draw(im); r = random.Random(3)
    sh = Image.new('RGBA', (T, T), (0, 0, 0, 0)); ImageDraw.Draw(sh).rectangle([0, 28, 31, 31], fill=(0, 0, 0, 40))
    im = Image.alpha_composite(im, sh); d = ImageDraw.Draw(im)                # drop shadow on the lower ground
    top = [14 + r.randint(0, 2) for _ in range(32)]                         # ragged grass lip
    for x in range(32):
        d.line([(x, top[x]), (x, 27)], fill=E1)
        d.point((x, top[x]), fill=K); d.point((x, top[x]-1), fill=(78, 130, 56, 255))
    for x in range(0, 32, 2): d.point((x, top[x]+1), fill=(70, 112, 50, 255))
    for y in (19, 23): d.line([(0, y), (31, y)], fill=E2)
    for _ in range(6):
        x = r.randint(0, 28); y = r.choice((17, 21, 25)); d.rectangle([x, y, x+r.randint(2, 4), y], fill=E3)
    for x in (5, 14, 24): d.line([(x, top[x]+2), (x-1, 27)], fill=E2)       # cracks
    for (x, y) in ((8, 21), (21, 25)): d.ellipse([x, y, x+3, y+2], fill=(150, 150, 158, 255), outline=K)
    d.line([(0, 27), (31, 27)], fill=K)
    return im
S = south()
variants = {"s": S, "n": S.transpose(Image.FLIP_TOP_BOTTOM), "e": S.rotate(90), "w": S.rotate(-90)}
for k in ("n", "e", "s", "w"):
    sheet.paste(variants[k], (((nid)%COLS)*T, (nid//COLS)*T))
    tiles.append({"id": nid, "gid": nid+1, "name": f"ledge-{k}", "solid": False, "category": "ledge", "hop_dir": k}); nid += 1
meta["rows"] = max(meta.get("rows", 24), 24)
sheet.save(f"{D}/tileset_overworld.png"); json.dump(meta, open(f"{D}/tileset_overworld.json", "w", newline="\n"), indent=1)
print("ledge ids", [t["id"] for t in tiles if t["name"].startswith("ledge-")])
