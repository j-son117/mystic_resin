#!/usr/bin/env python3
"""
Places the open-world WILDLIFE spawn points on the map (the `world_spawn` objects in the `spawns` layer).

  python3 tools/map/place_wildlife.py                  # zones 2 and 3
  python3 tools/map/place_wildlife.py --zones 2,3,4    # more zones later
  python3 tools/map/place_wildlife.py --seed 9         # a different scatter

What it does (all numbers live in data/spawns.json under "wildlife"):
  * zone 2 wildlife scales across the zone's level band; wildlife everywhere else is a fixed level (10)
  * bears (tanky), mountain lions (high damage), eagles (fast) and vipers (ranged), mixed by weight
  * each kind has its own roam mode: eagles always patrol a wide leash, vipers always stand still, bears and lions
    roam only for `roam_share` of them
  * points go only on open ground that is connected to the main land, with 2 tiles of room around them, and
    never near camps, guard posts, checkpoints, towers, chests, NPCs, gates, allied camps, a miniboss or the town
  * repeatable: it removes its earlier world_spawn points for those zones first
The game reads the points through loadCampsFromMap (world_spawn objects), so no code change is needed to add more.
"""
import argparse, json, math, os, random
import numpy as np
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # project root (this file is in tools/map/)


def prop_list(**k):
    t = {bool: 'bool', int: 'int', float: 'float'}
    return [{'name': n, 'type': t.get(type(v), 'string'), 'value': v} for n, v in k.items()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--map', default=os.path.join(ROOT, 'assets', 'maps', 'main_world.tmj'))
    ap.add_argument('--spawns', default=os.path.join(ROOT, 'data', 'spawns.json'))
    ap.add_argument('--zones', default='2,3')
    ap.add_argument('--seed', type=int, default=5)
    args = ap.parse_args()

    cfg = json.load(open(args.spawns))['wildlife']
    m = json.load(open(args.map))
    W, H = m['width'], m['height']
    layers = {l['name']: l for l in m['layers']}
    col = np.array(layers['collision']['data'], dtype=np.int32).reshape(H, W)
    ground = np.array(layers['ground']['data'], dtype=np.int32).reshape(H, W)
    rng = random.Random(args.seed)
    want = [int(z) for z in args.zones.split(',')]

    zones, zprops = {}, {}
    for l in m['layers']:
        if l['type'] == 'objectgroup' and l['name'].startswith('zone'):
            for o in l['objects']:
                if o.get('type') == 'zone':
                    pr = {p['name']: p['value'] for p in o.get('properties', [])}
                    zones[int(pr['zone_id'])] = (round(o['x'] / 32), round(o['y'] / 32), round(o['width'] / 32), round(o['height'] / 32))
                    zprops[int(pr['zone_id'])] = pr

    # ---- ground that is open, roomy and connected to the main land ----
    walk = col == 0
    lab, n = ndimage.label(walk)
    mainland = int(np.argmax(np.bincount(lab.ravel())[1:])) + 1
    roomy = ndimage.distance_transform_edt(walk) >= 3.0                          # at least 2 clear tiles around
    ok = roomy & (lab == mainland)

    # ---- keep away from things that matter ----
    keep_out = np.zeros((H, W), bool)
    radius = {'faction_camp': 12, 'camp_guard': 7, 'miniboss': 12, 'checkpoint': 8, 'tower_door': 10, 'chest': 4, 'npc': 6, 'gate': 8}
    yy, xx = np.mgrid[0:H, 0:W]
    for l in m['layers']:
        if l['type'] != 'objectgroup' or l['name'].startswith('zone'):
            continue
        for o in l['objects']:
            t = o.get('type', '')
            if t == 'world_spawn':                                               # our own points do not keep us away
                continue
            pr = {p['name']: p['value'] for p in o.get('properties', [])}
            r = radius.get(t, 6)
            if t == 'faction_camp':
                r = pr.get('radius_tiles', 6) + 8
            if t == 'allied_camp':
                r = pr.get('safe_radius', 14) + 4
            x0, y0 = o['x'] / 32, o['y'] / 32
            w, h = o.get('width', 0) / 32, o.get('height', 0) / 32
            ya, yb, xa, xb = max(0, int(y0 - r - 1)), min(H, int(y0 + h + r + 2)), max(0, int(x0 - r - 1)), min(W, int(x0 + w + r + 2))
            dx = np.maximum(np.maximum(x0 - xx[ya:yb, xa:xb], xx[ya:yb, xa:xb] - (x0 + w)), 0)
            dy = np.maximum(np.maximum(y0 - yy[ya:yb, xa:xb], yy[ya:yb, xa:xb] - (y0 + h)), 0)
            keep_out[ya:yb, xa:xb] |= dx * dx + dy * dy <= r * r
    gid_id = ground - 1
    towns = ((gid_id >= 120) & (gid_id <= 167)) | ((gid_id >= 104) & (gid_id <= 112)) | np.isin(gid_id, [48, 51])   # buildings, town walls, paving
    keep_out |= ndimage.distance_transform_edt(~towns) <= 9
    keep_out |= ndimage.distance_transform_edt(~np.isin(gid_id, [26, 27, 54, 56, 57, 58, 59, 60, 61, 62, 63])) <= 1   # roads and bridges

    # ---- remove the previous run ----
    sp = layers['spawns']
    sp['objects'] = [o for o in sp['objects'] if not (o.get('type') == 'world_spawn' and
                     {p['name']: p['value'] for p in o.get('properties', [])}.get('zone_id') in want)]
    nid = m['nextobjectid']
    made = []

    def add(name, unit, zone, tx, ty, lo, hi, roam, leash):
        nonlocal nid
        o = dict(id=nid, name=name, type='world_spawn', point=True, x=tx * 32 + 16, y=ty * 32 + 16, width=0, height=0,
                 rotation=0, visible=True, opacity=1,
                 properties=prop_list(faction='wildlife', leash_tiles=int(leash), max_level=int(hi), min_level=int(lo),
                                      roam=bool(roam), unit=unit, zone_id=int(zone)))
        nid += 1
        sp['objects'].append(o)
        made.append((zone, unit, tx, ty, roam))

    report = []
    for z in want:
        zx, zy, zw, zh = zones[z]
        zone_mask = np.zeros((H, W), bool)
        zone_mask[zy + 6:zy + zh - 6, zx + 6:zx + zw - 6] = True
        if z != 2 and 2 in zones:
            ax, ay, aw, ah = zones[2]
            zone_mask[ay - 4:ay + ah + 4, ax - 4:ax + aw + 4] = False
        cand = np.argwhere(zone_mask & ok & ~keep_out)
        if len(cand) == 0:
            report.append('zone %d: no open ground found' % z); continue
        if z == 2:
            lo, hi = int(zprops[2].get('min_level', 3)), int(zprops[2].get('max_level', 10))
            roam_share = cfg['roam_share_zone2']
        else:
            lo = hi = int(cfg['level_outside_zone2'])
            roam_share = cfg['roam_share']

        # spread the slots out evenly (Poisson-disc style: keep each new slot far from the others)
        slots = int(cfg['points_per_zone'])
        idx = list(range(len(cand)))
        rng.shuffle(idx)
        spacing = max(8.0, math.sqrt(len(cand) / max(1, slots)) * 0.8)
        chosen = []
        for i in idx:
            y, x = int(cand[i][0]), int(cand[i][1])
            if all((x - cx) ** 2 + (y - cy) ** 2 >= spacing ** 2 for cx, cy in chosen):
                chosen.append((x, y))
                if len(chosen) >= slots:
                    break
        # fill any shortfall at a smaller spacing
        s2 = spacing
        while len(chosen) < slots and s2 > 3:
            s2 *= 0.85
            for i in idx:
                y, x = int(cand[i][0]), int(cand[i][1])
                if all((x - cx) ** 2 + (y - cy) ** 2 >= s2 ** 2 for cx, cy in chosen):
                    chosen.append((x, y))
                    if len(chosen) >= slots:
                        break

        units = cfg['units']
        total_w = sum(u['weight'] for u in units)
        n = 0
        for (x, y) in chosen:
            r = rng.random() * total_w
            for u in units:
                r -= u['weight']
                if r < 0:
                    break
            mode = u.get('roam', 'share')
            roam = True if mode == 'always' else False if mode == 'never' else rng.random() < roam_share
            n += 1
            add('wild_z%d_%03d' % (z, n), u['unit'], z, x, y, lo, hi, roam, int(u.get('leash_tiles', cfg['leash_tiles'])))
        zs = [t for t in made if t[0] == z]
        counts = ', '.join('%d %s' % (sum(1 for t in zs if t[1] == u['unit']), u['unit'].replace('wild_', '') + 's') for u in units)
        report.append('zone %d: %d points (%s), %d roaming, levels %d-%d, spacing about %.0f tiles' % (
            z, len(zs), counts, sum(1 for t in zs if t[4]), lo, hi, spacing))

    m['nextobjectid'] = nid
    json.dump(m, open(args.map, 'w'), separators=(',', ':'))
    print('\n'.join(report))
    json.dump([list(map(lambda v: v if not isinstance(v, (np.integer,)) else int(v), t)) for t in made], open('/tmp/wildlife_made.json', 'w'))


if __name__ == '__main__':
    main()
