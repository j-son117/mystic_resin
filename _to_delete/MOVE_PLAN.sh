#!/usr/bin/env bash
# Moves files that are not needed to COMPILE or RUN the game into _to_delete/ (it never deletes anything).
#
#   bash _to_delete/MOVE_PLAN.sh                     # dry run: only prints what it would move
#   bash _to_delete/MOVE_PLAN.sh --go                # moves group A (stale leftovers)
#   bash _to_delete/MOVE_PLAN.sh --go --one-time     # also moves group B (map-building scripts already baked into the map)
#
# Run it from anywhere; it works relative to the project root (the folder above _to_delete).
# To put something back, just mv it back from _to_delete/<folder>/ to where it was.
set -u
cd "$(dirname "$0")/.."
GO=0; ONE=0
for a in "$@"; do
  [ "$a" = "--go" ] && GO=1
  [ "$a" = "--one-time" ] && ONE=1
done

move() {                       # move <dest-folder-inside-_to_delete> <path>...
  local dest="_to_delete/$1"; shift
  for f in "$@"; do
    if [ -e "$f" ]; then
      if [ $GO -eq 1 ]; then mkdir -p "$dest"; mv -n "$f" "$dest/" && echo "moved   $f  ->  $dest/"
      else echo "would move  $f  ->  $dest/"; fi
    else
      echo "missing (skipped)  $f"
    fi
  done
}

echo "== group A: stale leftovers (nothing in the build or the game uses these)"
move old_test_binaries a.out run_cls run_core run_prog run_tests
move assets_extra assets/sprites/preview_tileset_labeled.png

if [ $ONE -eq 1 ]; then
  echo "== group B: one-time map/art builders (their results are already in main_world.tmj and the tileset; tools/map/build is moved as a whole folder)"
  move tools_one_time \
    tools/map/build tools/art/tileset/add_ally_tiles.py tools/art/tileset/add_camp_tiles.py tools/art/tileset/add_ford_tile.py \
    tools/art/tileset/add_ledge_tiles.py tools/art/tileset/add_ruin_tiles.py tools/art/tileset/add_town_tiles.py \
    tools/art/tileset/add_wall_tiles.py tools/art/tileset/retile.py \
    tools/art/tileset/tileset_remap_2026-12-02.json tools/art/tileset/LEGACY_TILE_IDS.md
fi

[ $GO -eq 0 ] && echo && echo "Dry run only. Nothing was moved. Add --go to move."
