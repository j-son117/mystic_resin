"""Adds 'water-ford': river-v water with flat stepping stones (walkable). Usage: add_ford_tile.py <sprites_dir>"""
import sys, json
from PIL import Image, ImageDraw
D = sys.argv[1]; T, COLS = 32, 8
sheet = Image.open(f"{D}/tileset_overworld.png").convert("RGBA"); meta = json.load(open(f"{D}/tileset_overworld.json")); tiles = meta["tiles"]
ids = {t["name"]: t["id"] for t in tiles}
if "water-ford" in ids: sys.exit("already added")
i = max(ids.values()) + 1; r = ids["water-river-v"]
im = sheet.crop(((r%COLS)*T, (r//COLS)*T, (r%COLS)*T+T, (r//COLS)*T+T)).copy(); d = ImageDraw.Draw(im); K = (40, 36, 48, 255)
for (x, y, w, h) in ((4, 3, 12, 8), (15, 13, 12, 8), (5, 23, 12, 7)):
    d.ellipse([x+1, y+2, x+w+1, y+h+2], fill=(40, 90, 150, 255))                           # wet shadow
    d.ellipse([x, y, x+w, y+h], fill=(150, 150, 158, 255), outline=K); d.arc([x+2, y+1, x+w-2, y+h-2], 200, 300, fill=(190, 190, 198, 255))
sheet.paste(im, ((i%COLS)*T, (i//COLS)*T)); tiles.append({"id": i, "gid": i+1, "name": "water-ford", "solid": False, "category": "water"})
sheet.save(f"{D}/tileset_overworld.png"); json.dump(meta, open(f"{D}/tileset_overworld.json", "w", newline="\n"), indent=1); print("water-ford id", i)
