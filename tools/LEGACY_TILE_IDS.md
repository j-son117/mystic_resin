# Tile ids changed on 2026-12-02

The tileset was reorganised into row-aligned groups (water, ground, paths, cliffs, nature,
fences, buildings, ruins, props, markers). Every map that uses it was remapped.

`tileset_remap_2026-12-02.json` maps old tile id -> new tile id (Tiled gid = id + 1).

Older scripts in this folder (add_*_tiles.py, build_*.py, fix_allies.py, restore_camp.py,
build_lake_towers.py, generate_tileset.py ...) still use the OLD ids. Before re-running one,
convert its id constants with the mapping file. `retile.py` is the script that did the remap.
