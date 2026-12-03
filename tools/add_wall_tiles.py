"""Appends a stone wall pillar tile (corners / gate posts). Usage: add_wall_tiles.py <sprites_dir>"""
import sys, json
from PIL import Image, ImageDraw
D = sys.argv[1]; T, COLS = 32, 8
sheet = Image.open(f"{D}/tileset_overworld.png").convert("RGBA"); meta = json.load(open(f"{D}/tileset_overworld.json")); tiles = meta["tiles"]
ids = {t["name"]: t["id"] for t in tiles}
if "wall-pillar" in ids: sys.exit("already added")
i = max(ids.values()) + 1
bg = sheet.crop(((ids['grass-plain']%COLS)*T, (ids['grass-plain']//COLS)*T, (ids['grass-plain']%COLS)*T+T, (ids['grass-plain']//COLS)*T+T)).copy()
d = ImageDraw.Draw(bg); K = (40, 36, 48, 255)
d.ellipse([5, 24, 27, 31], fill=(0, 0, 0, 55))
d.rectangle([9, 9, 22, 28], fill=(176, 176, 184, 255), outline=K)
for y in (14, 19, 24): d.line([(10, y), (21, y)], fill=(120, 120, 130, 255))
d.line([(16, 9), (16, 14)], fill=(120, 120, 130, 255)); d.line([(13, 14), (13, 19)], fill=(120, 120, 130, 255)); d.line([(19, 19), (19, 24)], fill=(120, 120, 130, 255))
d.rectangle([7, 5, 24, 10], fill=(206, 206, 214, 255), outline=K)
d.line([(8, 6), (23, 6)], fill=(236, 236, 242, 255))
sheet.paste(bg, ((i%COLS)*T, (i//COLS)*T))
tiles.append({"id": i, "gid": i+1, "name": "wall-pillar", "solid": True, "category": "fence"})
sheet.save(f"{D}/tileset_overworld.png"); json.dump(meta, open(f"{D}/tileset_overworld.json", "w", newline="\n"), indent=1)
print("added id", i)
