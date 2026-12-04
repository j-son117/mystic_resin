#!/usr/bin/env python3
"""
Checks the walkable shape of the map, so the layout stays fair for kiting and pathing.

  python3 tools/map/check_map.py                  # whole map
  python3 tools/map/check_map.py --zones 2,3      # only the rectangles of those zones
  python3 tools/map/check_map.py --zones 3 --list # also list every sealed pocket

Reports, per area:
  * walkable regions: how many separate pieces of ground there are (rivers and cliffs split the world,
    so a few big ones are normal) and how many tiny SEALED pockets exist (ground nothing can walk into)
  * key objects (camps, checkpoints, towers, chests, NPCs, gates) that cannot reach the biggest region
  * tight lanes: walkable tiles squeezed between two blocked tiles (1 tile wide). A few are fine for
    chokepoints; hundreds mean the layout is a snag-fest for chasing mobs
  * dead ends: pockets you can walk into but whose only mouth is narrow (<= 3 tiles). These are the places
    a player can get trapped, and they should have a way out
"""
import argparse, json, os
import numpy as np
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # project root (this file is in tools/map/)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--map', default=os.path.join(ROOT, 'assets', 'maps', 'main_world.tmj'))
    ap.add_argument('--zones', default='')
    ap.add_argument('--list', action='store_true')
    args = ap.parse_args()
    m = json.load(open(args.map))
    W, H = m['width'], m['height']
    layers = {l['name']: l for l in m['layers']}
    col = np.array(layers['collision']['data'], dtype=np.int32).reshape(H, W)
    zones = {}
    for l in m['layers']:
        if l['type'] == 'objectgroup' and l['name'].startswith('zone'):
            for o in l['objects']:
                if o.get('type') == 'zone':
                    pr = {p['name']: p['value'] for p in o.get('properties', [])}
                    zones[int(pr['zone_id'])] = (round(o['x'] / 32), round(o['y'] / 32), round(o['width'] / 32), round(o['height'] / 32))
    keys = []
    for l in m['layers']:
        if l['type'] == 'objectgroup' and l['name'] in ('spawns', 'checkpoints', 'towers', 'chests', 'npcs'):
            for o in l['objects']:
                keys.append((l['name'], o.get('name', ''), int(o['x'] // 32), int(o['y'] // 32)))

    areas = [('whole map', (0, 0, W, H))] if not args.zones else [('zone %s' % z, zones[int(z)]) for z in args.zones.split(',')]
    for name, (x0, y0, w, h) in areas:
        blocked = col[y0:y0 + h, x0:x0 + w] != 0
        walk = ~blocked
        lab, n = ndimage.label(walk)
        sizes = np.bincount(lab.ravel())[1:] if n else np.array([])
        big = int(np.argmax(sizes)) + 1 if n else 0
        sealed = [i + 1 for i in range(n) if sizes[i] <= 30]
        print('%s (%dx%d tiles): %.1f%% blocked' % (name, w, h, 100 * blocked.mean()))
        print('  walkable regions: %d (largest %d tiles), %d tiny sealed pockets (%d tiles)' % (
            n, sizes.max() if n else 0, len(sealed), int(sum(sizes[i - 1] for i in sealed))))
        if args.list:
            for i in sealed:
                ys, xs = np.nonzero(lab == i)
                print('     pocket of %d tiles near x=%d y=%d' % (sizes[i - 1], x0 + int(xs.mean()), y0 + int(ys.mean())))
        stranded = []
        for layer, oname, kx, ky in keys:
            if x0 <= kx < x0 + w and y0 <= ky < y0 + h and walk[ky - y0, kx - x0] and lab[ky - y0, kx - x0] != big:
                stranded.append('%s/%s' % (layer, oname))
        print('  key objects cut off from the biggest region: %s' % (', '.join(stranded[:8]) + (' ...' if len(stranded) > 8 else '') if stranded else 'none'))
        lr = walk[:, 1:-1] & blocked[:, :-2] & blocked[:, 2:]
        ud = walk[1:-1, :] & blocked[:-2, :] & blocked[2:, :]
        print('  tight lanes (1 tile wide): %d tiles' % (int(lr.sum()) + int(ud.sum())))
        # dead ends: open the ground up by 2 tiles; whatever cannot be reached from the biggest region
        # through lanes of width >= 4 is a pocket with a narrow mouth
        wide = ndimage.binary_erosion(walk, structure=np.ones((3, 3), bool), iterations=2)
        wl, wn = ndimage.label(wide)
        pockets = 0
        if wn:
            ws = np.bincount(wl.ravel())[1:]
            wbig = int(np.argmax(ws)) + 1
            for i in range(wn):
                if i + 1 != wbig and 12 <= ws[i] <= 400:
                    pockets += 1
        print('  dead-end pockets with a narrow mouth (can trap, but have a way out): %d' % pockets)


if __name__ == '__main__':
    main()
