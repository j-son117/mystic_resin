#!/usr/bin/env python3
"""
Adds natural-looking obstacles (tree groves, rock ridges, boulder fields, ruined courtyards and walls) to the open
ground of chosen zones, so the player can kite and mobs have something to path around.

  python3 tools/map/add_obstacles.py                 # zones 2 and 3, seed 7
  python3 tools/map/add_obstacles.py --zones 2,3,4   # more zones later
  python3 tools/map/add_obstacles.py --seed 11       # a different layout
  python3 tools/map/add_obstacles.py --undo          # put the map back exactly as it was

Every piece is built COMPLETE, the way the hand-made map builds them:
  * trees      big round tree = 96 (one tile). Tall trees are always two tiles: 97 canopy over 98 trunk, 101 pine top
               over 102 pine bottom. A grove is a dense body of 96 with tall pairs and bushes thinning out at the edge.
  * cliffs     the rock edge tiles are chosen by the rock mask around each cell (grass side -> edge tile, grass
               diagonal -> inner corner, two grass sides -> outer corner). Masks are cleaned until every cell has a
               tile that fits, so there are no ragged half-pieces. Cliffs are at least 2 tiles thick.
  * ruins      courtyards have pedestal corners (172), mossy walls (168/169/170/171), rubble at doorways (173),
               a stone floor (176/177) and free-standing pedestals inside. Wall lines are capped with pedestals.
  * boulders   clusters that touch each other, with small rocks (187) beside them. Cliffs get rocks at the foot.
A lint pass checks every placed tile (no tree half without its other half, no cliff tile that does not fit its
neighbours, no wall run without end pieces) and the script stops without saving if it finds one.

Where things go
  * Only plain grass. Never on roads, water, bridges, buildings, existing trees or cliffs.
  * Clear space around every camp, guard post, checkpoint, tower door, chest, NPC, gate, landmark, allied camp and zone edge.
  * Scenes (a grove with copses, a ridge with boulders, a ruin with its wall lines...) are spread out with a
    best-candidate scatter, and a soft "woodland / rocky" noise field decides which scene goes where.
  * After every piece the walkable map is re-checked; a piece that would seal off ground is thrown away.
  * Everything solid blocks both walking and sight (collision and sight layers get 201), like the hand-made map.
    Floors do not block. Put tile ids in LOW below to let a kind of tile be shot over instead.
  * The first run records every tile it changes in assets/maps/main_world.obstacles.json, so running again (or
    --undo) restores the original first. The script is repeatable.
"""
import argparse, json, math, os, random, sys
import numpy as np
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # project root (this file is in tools/map/)
MAP_DEFAULT = os.path.join(ROOT, 'assets', 'maps', 'main_world.tmj')
SOLID = 201                                   # the marker tile used in the collision and sight layers
GRASS = {28, 29, 30}                          # tile ids (gid - 1) that obstacles may be placed on

# ---- tile ids (gid - 1) --------------------------------------------------------------------------
TREE, CANOPY, TRUNK, BUSH, BERRY, PINE_TOP, PINE_BOT, STUMP = 96, 97, 98, 99, 100, 101, 102, 103
RUIN_H, RUIN_V, RUIN_CREN, RUIN_COLUMN, RUIN_CAP, RUBBLE, ROCK_PILE = 168, 169, 170, 171, 172, 173, 174
FLOOR_A, FLOOR_B = 176, 177
BOULDER, ROCKS = 186, 187
CLIFF_PLAIN, PEAK = (64, 65, 66), 68
FLOORS = {FLOOR_A, FLOOR_B}                   # walkable decoration; everything else blocks walking
LOW = set()                                   # tile ids that block walking but NOT sight (e.g. {BUSH, BERRY, STUMP, RUBBLE, ROCKS})


def blocks_walk(t):
    return t not in FLOORS


def blocks_sight(t):
    return t not in FLOORS and t not in LOW


# ---- cliff autotile ---------------------------------------------------------------------------
def autotile(rock):
    """For a boolean rock mask returns (ids, bad): ids 0 = not rock, 1 = interior (pick a plain variant), 72..83 = edge
    and corner tiles. bad marks rock cells that no tile fits (1-thick strips, tips, diagonal-only joins).
    Matches the hand-made map: edges 72 N / 73 E / 74 S / 75 W name the grass side, inner corners 76 NE / 77 SE /
    78 SW / 79 NW name the grass diagonal, outer corners 80 NE / 81 SE / 82 SW / 83 NW name the grass corner."""
    R = np.pad(rock, 1)
    N, S, Wd, E = R[:-2, 1:-1], R[2:, 1:-1], R[1:-1, :-2], R[1:-1, 2:]
    NW, NE, SW, SE = R[:-2, :-2], R[:-2, 2:], R[2:, :-2], R[2:, 2:]
    gN, gE, gS, gW = ~N, ~E, ~S, ~Wd
    o = gN.astype(int) + gE + gS + gW
    out = np.zeros(rock.shape, int)
    bad = np.zeros(rock.shape, bool)
    m0 = rock & (o == 0)
    nd = (~NE).astype(int) + (~SE) + (~SW) + (~NW)
    out[m0 & (nd == 0)] = 1
    out[m0 & (nd == 1) & ~NE] = 76
    out[m0 & (nd == 1) & ~SE] = 77
    out[m0 & (nd == 1) & ~SW] = 78
    out[m0 & (nd == 1) & ~NW] = 79
    bad |= m0 & (nd >= 2)
    m1 = rock & (o == 1)
    out[m1 & gN & SE & SW] = 72
    out[m1 & gE & NW & SW] = 73
    out[m1 & gS & NE & NW] = 74
    out[m1 & gW & NE & SE] = 75
    bad |= m1 & (out == 0)
    m2 = rock & (o == 2)
    out[m2 & gN & gW & SE] = 83
    out[m2 & gN & gE & SW] = 80
    out[m2 & gS & gW & NE] = 82
    out[m2 & gS & gE & NW] = 81
    bad |= m2 & (out == 0)
    bad |= rock & (o >= 3)
    bad |= rock & ((NE & ~N & ~E) | (SE & ~S & ~E) | (SW & ~S & ~Wd) | (NW & ~N & ~Wd))   # diagonal-only joins
    return out, bad


def clean_rock(mask, allow, min_cells=14):
    """Turns a rough mask into one every cell of which has a fitting tile (or an empty mask if that fails)."""
    sq = np.ones((3, 3), bool)
    m = ndimage.binary_closing(np.pad(mask, 2), sq)[2:-2, 2:-2] & allow
    m = ndimage.binary_opening(m, sq)
    for _ in range(80):
        _, bad = autotile(m)
        if not bad.any():
            break
        m &= ~bad
        lab, n = ndimage.label(m)
        if n:
            sizes = np.bincount(lab.ravel())
            m &= ~np.isin(lab, [i for i in range(1, n + 1) if sizes[i] < min_cells])
    lab, n = ndimage.label(m)
    if n:
        sizes = np.bincount(lab.ravel())
        m &= ~np.isin(lab, [i for i in range(1, n + 1) if sizes[i] < min_cells])
    _, bad = autotile(m)
    return m if not bad.any() else np.zeros_like(m)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--map', default=MAP_DEFAULT)
    ap.add_argument('--zones', default='2,3')
    ap.add_argument('--seed', type=int, default=7)
    ap.add_argument('--undo', action='store_true')
    ap.add_argument('--scenes', default='2:30,3:48', help='scenes per zone, e.g. 2:30,3:48')
    args = ap.parse_args()

    SIDE = os.path.splitext(args.map)[0] + '.obstacles.json'        # remembers the original tiles, next to the map
    m = json.load(open(args.map))
    W, H = m['width'], m['height']
    layers = {l['name']: l for l in m['layers']}
    ground = np.array(layers['ground']['data'], dtype=np.int32).reshape(H, W)
    col = np.array(layers['collision']['data'], dtype=np.int32).reshape(H, W)
    sight = np.array(layers['sight']['data'], dtype=np.int32).reshape(H, W)

    # ---- put the map back the way it was before any earlier run ----
    if os.path.exists(SIDE):
        old = json.load(open(SIDE))
        for idx, (g, c, s) in old['tiles'].items():
            y, x = divmod(int(idx), W)
            ground[y, x], col[y, x], sight[y, x] = g, c, s
        os.remove(SIDE)
        print('restored %d tiles from the previous run' % len(old['tiles']))
    if args.undo:
        save(m, layers, ground, col, sight, args.map)
        print('undone')
        return
    g0, c0, s0 = ground.copy(), col.copy(), sight.copy()

    zones = {}
    for l in m['layers']:
        if l['type'] == 'objectgroup' and l['name'].startswith('zone'):
            for o in l['objects']:
                if o.get('type') == 'zone':
                    pr = {p['name']: p['value'] for p in o.get('properties', [])}
                    zones[int(pr['zone_id'])] = (round(o['x'] / 32), round(o['y'] / 32), round(o['width'] / 32), round(o['height'] / 32))
    want = [int(z) for z in args.zones.split(',')]
    scenes_per_zone = {int(a.split(':')[0]): int(a.split(':')[1]) for a in args.scenes.split(',')}
    rng = random.Random(args.seed)

    # ---- where obstacles may go ----
    gid_id = ground - 1
    base_ok = np.isin(gid_id, list(GRASS)) & (col == 0) & (sight == 0)
    prot = np.zeros((H, W), bool)

    def protect(mask, r):
        if mask.any():
            prot[:] |= ndimage.distance_transform_edt(~mask) <= r

    protect((gid_id >= 0) & (gid_id <= 23), 2)                                   # water and shore
    protect(np.isin(gid_id, [26, 27, 48, 49, 50, 51, 52, 54]), 2)                # roads, paving, stairs
    protect((gid_id >= 56) & (gid_id <= 63), 4)                                  # bridges
    protect(((gid_id >= 104) & (gid_id <= 112)) | ((gid_id >= 120) & (gid_id <= 177)) | ((gid_id >= 184) & (gid_id <= 215)), 3)  # buildings, walls, props
    protect((gid_id >= 64) & (gid_id <= 95), 3)                                  # existing cliffs
    pt = {'faction_camp': 5, 'miniboss': 9, 'camp_guard': 5, 'checkpoint': 5, 'tower_door': 7, 'chest': 3, 'npc': 4}
    for l in m['layers']:
        if l['type'] != 'objectgroup' or l['name'] in ('zone1', 'zone2', 'zone3', 'zone4', 'zone5', 'zone6'):
            continue
        for o in l['objects']:
            t = o.get('type', '')
            if t in ('zone', 'island', 'world_spawn'):
                continue
            props = {p['name']: p['value'] for p in o.get('properties', [])}
            r = pt.get(t, 4)
            if t == 'faction_camp':
                r = props.get('radius_tiles', 6) + 5
            if t == 'allied_camp':
                r = props.get('safe_radius', 14) + 3
            x0, y0 = o['x'] / 32, o['y'] / 32
            w, h = o.get('width', 0) / 32, o.get('height', 0) / 32
            xs0, xs1 = int(x0 - r), int(x0 + w + r) + 1
            ys0, ys1 = int(y0 - r), int(y0 + h + r) + 1
            yy, xx = np.mgrid[max(0, ys0):min(H, ys1), max(0, xs0):min(W, xs1)]
            dx = np.maximum(np.maximum(x0 - xx, xx - (x0 + w)), 0)
            dy = np.maximum(np.maximum(y0 - yy, yy - (y0 + h)), 0)
            prot[max(0, ys0):min(H, ys1), max(0, xs0):min(W, xs1)] |= (dx * dx + dy * dy) <= r * r

    region = {}
    for z in want:
        zx, zy, zw, zh = zones[z]
        mk = np.zeros((H, W), bool)
        mk[zy + 8:zy + zh - 8, zx + 8:zx + zw - 8] = True                        # keep the zone edges clear
        if z != 2 and 2 in zones:                                               # zone 2 sits on top of the others
            ax, ay, aw, ah = zones[2]
            mk[ay - 4:ay + ah + 4, ax - 4:ax + aw + 4] = False
        region[z] = mk
    static_ok = base_ok & ~prot
    forest0 = np.isin(gid_id, [TREE, CANOPY, TRUNK, PINE_TOP, PINE_BOT])          # existing forest, for lobes that grow out of it
    taken = np.zeros((H, W), bool)                                              # placed tiles + 3 ring (nothing else starts here)
    occ = np.zeros((H, W), bool)                                                # placed tiles + 2 ring (scene members nestle to this)
    changed = {}                                                                 # (x, y) -> new tile id

    # ---- soft noise fields: woodland and rockiness vary slowly over the land ----
    def make_field():
        ph = [(rng.random() * 6.28, rng.choice((70, 95, 130)), rng.random() * 6.28) for _ in range(3)]
        def f(x, y):
            v = 0.0
            for a, wl, th in ph:
                v += math.sin((x * math.cos(th) + y * math.sin(th)) / wl * 6.28 + a)
            return 0.5 + v / 6.0
        return f
    wood_f, rock_f = make_field(), make_field()

    # ---- windows: builders work on small local arrays ----
    class Win:
        def __init__(s, cx, cy, R):
            s.x0, s.y0 = max(0, cx - R), max(0, cy - R)
            s.x1, s.y1 = min(W, cx + R + 1), min(H, cy + R + 1)
            s.h, s.w = s.y1 - s.y0, s.x1 - s.x0
            s.cx, s.cy = cx - s.x0, cy - s.y0
        def sl(s):
            return (slice(s.y0, s.y1), slice(s.x0, s.x1))
        def avail(s, zone, scene):
            return (static_ok & region[zone] & ~(occ if scene else taken))[s.sl()]
        def glob(s, tiles):
            return {(x + s.x0, y + s.y0): t for (x, y), t in tiles.items()}

    def noisy_blob(win, rx, ry, rot, rough):
        yy, xx = np.mgrid[0:win.h, 0:win.w]
        dx, dy = xx - win.cx, yy - win.cy
        c, s = math.cos(rot), math.sin(rot)
        u, v = (dx * c + dy * s) / rx, (-dx * s + dy * c) / ry
        d, th = np.hypot(u, v), np.arctan2(v, u)
        p = [rng.random() * 6.28 for _ in range(3)]
        r = 1 + rough * (0.55 * np.sin(3 * th + p[0]) + 0.3 * np.sin(5 * th + p[1]) + 0.15 * np.sin(2 * th + p[2]))
        return d <= r

    def capsules(win, pts, radii):
        yy, xx = np.mgrid[0:win.h, 0:win.w]
        mk = np.zeros((win.h, win.w), bool)
        for (px, py), r in zip(pts, radii):
            if r > 0:
                ya, yb = max(0, int(py - r) - 1), min(win.h, int(py + r) + 2)
                xa, xb = max(0, int(px - r) - 1), min(win.w, int(px + r) + 2)
                mk[ya:yb, xa:xb] |= (xx[ya:yb, xa:xb] - px) ** 2 + (yy[ya:yb, xa:xb] - py) ** 2 <= r * r
        return mk

    def keep_large(mk, n):
        lab, k = ndimage.label(mk)
        if k == 0:
            return mk
        sizes = np.bincount(lab.ravel())
        return mk & ~np.isin(lab, [i for i in range(1, k + 1) if sizes[i] < n])

    # ---- applying features ----
    def apply(tiles):
        for (x, y), tid in tiles.items():
            ground[y, x] = tid + 1
            col[y, x] = SOLID if blocks_walk(tid) else 0
            sight[y, x] = SOLID if blocks_sight(tid) else 0

    def seals(tiles):
        """True when the piece would shut a patch of walkable ground in (it could not be reached any more)."""
        xs = [k[0] for k in tiles]; ys = [k[1] for k in tiles]
        X0, X1 = max(0, min(xs) - 14), min(W, max(xs) + 15)
        Y0, Y1 = max(0, min(ys) - 14), min(H, max(ys) + 15)
        before = col[Y0:Y1, X0:X1] == 0
        after = before.copy()
        for (x, y), t in tiles.items():
            if blocks_walk(t):
                after[y - Y0, x - X0] = False
        def closed(walk):
            lab, n = ndimage.label(walk)
            if n == 0:
                return np.zeros_like(walk)
            edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])).tolist()) - {0}
            return walk & ~np.isin(lab, list(edge))
        return bool((closed(after) & ~closed(before)).any())

    stats = {}
    rejects = {'blocked': 0, 'sealed': 0, 'lint': 0, 'empty': 0}

    def try_place(tiles, zone, kind, scene=False):
        if not tiles:
            rejects['empty'] += 1; return False
        xs = np.array([k[0] for k in tiles]); ys = np.array([k[1] for k in tiles])
        if xs.min() < 0 or ys.min() < 0 or xs.max() >= W or ys.max() >= H:
            rejects['blocked'] += 1; return False
        ok = (static_ok & region[zone] & ~(occ if scene else taken))[ys, xs]
        if not ok.all():
            rejects['blocked'] += 1; return False
        if seals(tiles):
            rejects['sealed'] += 1; return False
        probs = lint_tiles(tiles)
        if probs:
            rejects['lint'] += 1
            print('  lint rejected a %s: %s' % (kind, probs[:3]))
            return False
        apply(tiles)
        X0, X1, Y0, Y1 = max(0, xs.min() - 5), min(W, xs.max() + 6), max(0, ys.min() - 5), min(H, ys.max() + 6)
        patch = np.zeros((Y1 - Y0, X1 - X0), bool); patch[ys - Y0, xs - X0] = True
        for ring, arr in ((3, taken), (2, occ)):
            arr[Y0:Y1, X0:X1] |= ndimage.binary_dilation(patch, np.ones((3, 3), bool), iterations=ring)
        changed.update(tiles)
        stats[kind] = stats.get(kind, 0) + 1
        return True

    # ---- lint: every piece complete -----------------------------------------------------------
    def lint_tiles(tiles):
        """Checks a piece before it is applied (neighbours are looked up in the piece first, then the map)."""
        def at(x, y):
            if (x, y) in tiles:
                return tiles[(x, y)]
            return int(ground[y, x]) - 1
        bad = []
        for (x, y), t in tiles.items():
            if t == CANOPY and at(x, y + 1) != TRUNK: bad.append('canopy without trunk at %d,%d' % (x, y))
            if t == TRUNK and at(x, y - 1) != CANOPY: bad.append('trunk without canopy at %d,%d' % (x, y))
            if t == PINE_TOP and at(x, y + 1) != PINE_BOT: bad.append('pine top without bottom at %d,%d' % (x, y))
            if t == PINE_BOT and at(x, y - 1) != PINE_TOP: bad.append('pine bottom without top at %d,%d' % (x, y))
            if t in (RUIN_H, RUIN_CREN) and not ({at(x - 1, y), at(x + 1, y)} & {RUIN_H, RUIN_CREN, RUIN_CAP, RUBBLE}):
                bad.append('wall piece alone at %d,%d' % (x, y))
            if t in (RUIN_V, RUIN_COLUMN) and not ({at(x, y - 1), at(x, y + 1)} & {RUIN_V, RUIN_COLUMN, RUIN_CAP, RUBBLE}):
                bad.append('pillar wall alone at %d,%d' % (x, y))
        cl = [(x, y) for (x, y), t in tiles.items() if 64 <= t <= 83]
        if cl:
            xs = [c[0] for c in cl]; ys = [c[1] for c in cl]
            X0, X1, Y0, Y1 = max(0, min(xs) - 2), min(W, max(xs) + 3), max(0, min(ys) - 2), min(H, max(ys) + 3)
            rk = np.zeros((Y1 - Y0, X1 - X0), bool)
            for yy in range(Y0, Y1):
                for xx in range(X0, X1):
                    rk[yy - Y0, xx - X0] = 64 <= at(xx, yy) <= 87
            exp, badm = autotile(rk)
            for (x, y) in cl:
                e, t = exp[y - Y0, x - X0], tiles[(x, y)]
                if badm[y - Y0, x - X0] or (e == 1 and t not in CLIFF_PLAIN + (PEAK,)) or (e > 1 and e != t):
                    bad.append('cliff tile %d does not fit at %d,%d (wants %s)' % (t, x, y, e))
        return bad

    # ================================ FEATURE BUILDERS ================================
    # each returns {(x, y): tile id} in map coordinates, or {} when it does not fit

    def pair(pine_share):
        return (PINE_TOP, PINE_BOT) if rng.random() < pine_share else (CANOPY, TRUNK)

    def plant(win, mask, full, A, pine_share, edge_p):
        """Turns a tree mask into tiles. mask = where this piece plants, full = mask plus existing forest (for edge distance)."""
        t = {}
        dist = ndimage.distance_transform_edt(full)
        cells = [(x, y) for y, x in zip(*np.nonzero(mask))]
        rng.shuffle(cells)
        for (x, y) in cells:                                                     # tall two-tile trees first: always as a pair
            if (x, y) in t or y + 1 >= win.h or not mask[y + 1, x] or (x, y + 1) in t:
                continue
            if rng.random() < (edge_p if dist[y, x] <= 2.3 else 0.04):
                t[(x, y)], t[(x, y + 1)] = pair(pine_share)
        for (x, y) in cells:                                                     # everything else is a single tile
            if (x, y) in t:
                continue
            if dist[y, x] <= 1.5:
                r = rng.random()
                if r < 0.55: t[(x, y)] = TREE
                elif r < 0.78: t[(x, y)] = rng.choice((BUSH, BUSH, BERRY))
                elif r < 0.88: t[(x, y)] = STUMP
            else:
                t[(x, y)] = rng.choice((BUSH, BERRY)) if rng.random() < 0.08 else TREE
        ring = ndimage.binary_dilation(full, np.ones((3, 3), bool), iterations=2) & ~full & A     # sparse strays outside the body
        rcells = [(x, y) for y, x in zip(*np.nonzero(ring))]
        rng.shuffle(rcells)
        used = set()
        for (x, y) in rcells:
            if (x, y) in used or rng.random() > 0.09:
                continue
            r = rng.random()
            if r < 0.5: t[(x, y)] = rng.choice((BUSH, BUSH, BERRY))
            elif r < 0.65: t[(x, y)] = STUMP
            elif r < 0.85: t[(x, y)] = TREE
            elif y + 1 < win.h and ring[y + 1, x] and (x, y + 1) not in used:
                t[(x, y)], t[(x, y + 1)] = pair(pine_share)
                used.add((x, y + 1))
            else:
                continue
            used |= {(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        return t

    def grove(zone, cx, cy, rx, ry, scene=False, lobe=None, trails=None):
        win = Win(cx, cy, int(max(rx, ry) * 1.7) + 5)
        A = win.avail(zone, scene)
        if not A[win.cy, win.cx] and lobe is None:
            return {}
        rot = math.atan2(lobe[1], lobe[0]) if lobe else rng.random() * 3.14
        mask = noisy_blob(win, rx, ry, rot, 0.28) & A
        mask = ndimage.binary_fill_holes(ndimage.binary_closing(np.pad(mask, 2), np.ones((3, 3), bool))[2:-2, 2:-2]) & A
        if mask.sum() > 60:
            mask = ndimage.binary_opening(mask, np.ones((2, 2), bool))
        mask = keep_large(mask, 20)
        if mask.sum() < 24:
            return {}
        nt = trails if trails is not None else (rng.choice((0, 1, 1, 2)) if rx * ry > 40 else 0)
        for _ in range(nt):                                                      # winding 2-wide trail through the thicket
            a = rng.random() * 6.28
            L = max(rx, ry) + 4
            sx, sy = win.cx + math.cos(a) * L, win.cy + math.sin(a) * L
            ex, ey = win.cx - math.cos(a) * L, win.cy - math.sin(a) * L
            steps = int(2.4 * L) + 4
            wob = rng.random() * 6.28
            for s in range(steps + 1):
                f = s / steps
                px = sx + (ex - sx) * f + math.cos(a + 1.57) * 1.6 * math.sin(f * 6 + wob)
                py = sy + (ey - sy) * f + math.sin(a + 1.57) * 1.6 * math.sin(f * 6 + wob)
                for ox in (0, 1):
                    for oy in (0, 1):
                        qx, qy = int(round(px)) + ox, int(round(py)) + oy
                        if 0 <= qx < win.w and 0 <= qy < win.h:
                            mask[qy, qx] = False
        mask = keep_large(mask, 10)
        if mask.sum() < 20:
            return {}
        full = mask | forest0[win.sl()]
        return win.glob(plant(win, mask, full, A, rng.choice((0.15, 0.4, 0.7, 0.9)), 0.34))

    def copse(zone, cx, cy, scene=True):                                         # a small clump: a few tall trees and bushes
        win = Win(cx, cy, 9)
        A = win.avail(zone, scene)
        mask = noisy_blob(win, rng.uniform(2.4, 3.6), rng.uniform(2.0, 3.0), rng.random() * 3.14, 0.3) & A
        mask = keep_large(ndimage.binary_opening(mask, np.ones((2, 2), bool)), 8)
        if mask.sum() < 8:
            return {}
        return win.glob(plant(win, mask, mask, A, rng.choice((0.2, 0.8)), 0.5))

    def tongue(zone, scene=False):
        """A lobe of forest growing out of an existing forest edge."""
        zmask = static_ok & region[zone] & ~taken
        edge = forest0 & ndimage.binary_dilation(zmask, np.ones((3, 3), bool))
        pts = np.argwhere(edge & region[zone])
        if len(pts) == 0:
            return {}
        for _ in range(12):
            y, x = pts[rng.randrange(len(pts))]
            y0, y1, x0, x1 = max(0, y - 4), min(H, y + 5), max(0, x - 4), min(W, x + 5)
            fy, fx = np.nonzero(forest0[y0:y1, x0:x1])
            vx, vy = x - (fx.mean() + x0), y - (fy.mean() + y0)
            n = math.hypot(vx, vy)
            if n < 0.3:
                continue
            vx, vy = vx / n, vy / n
            rx, ry = rng.uniform(3.5, 7.5), rng.uniform(4.5, 9)
            t = grove(zone, int(round(x + vx * rx * 0.4)), int(round(y + vy * rx * 0.4)), rx, ry, scene=scene, lobe=(vx, vy), trails=0)
            if t:
                return t
        return {}

    def rock_mask_to_tiles(mask):
        ids, _ = autotile(mask)
        t = {}
        deep = ndimage.binary_erosion(mask, np.ones((3, 3), bool))
        peaks = []
        for y, x in zip(*np.nonzero(mask)):
            v = int(ids[y, x])
            if v == 1:
                if deep[y, x] and rng.random() < 0.05 and not any(abs(x - px) < 3 and abs(y - py) < 3 for px, py in peaks):
                    t[(x, y)] = PEAK; peaks.append((x, y))
                else:
                    t[(x, y)] = rng.choices(CLIFF_PLAIN, (46, 46, 8))[0]
            else:
                t[(x, y)] = v
        return t

    def foot_rocks(win, mask, A, tiles, per=9):
        """Small rocks and the odd boulder resting against the foot of a cliff."""
        ring = ndimage.binary_dilation(mask, np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)) & ~mask & A
        cells = [(x, y) for y, x in zip(*np.nonzero(ring))]
        rng.shuffle(cells)
        picked = []
        want = max(2, int(ring.sum() / per))
        for (x, y) in cells:
            if len(picked) >= want:
                break
            if all(max(abs(x - px), abs(y - py)) >= 4 for px, py in picked):
                picked.append((x, y))
                tiles[(x, y)] = BOULDER if rng.random() < 0.35 else ROCKS
                if rng.random() < 0.5:                                           # pair it with a second rock beside it
                    for dx, dy in rng.sample([(1, 0), (-1, 0), (0, 1), (0, -1)], 4):
                        q = (x + dx, y + dy)
                        if 0 <= q[0] < win.w and 0 <= q[1] < win.h and ring[q[1], q[0]] and q not in tiles:
                            tiles[q] = ROCKS
                            break

    def ridge(zone, cx, cy, scene=False, kind=None):
        kind = kind or rng.choice(('ridge', 'ridge', 'ridge', 'mesa'))
        L = rng.uniform(12, 26) if kind == 'ridge' else rng.uniform(6, 10)
        win = Win(cx, cy, int(L / 2 + 10))
        A = win.avail(zone, scene)
        if not A[win.cy, win.cx]:
            return {}
        rot = rng.choice((0.0, 1.5708)) + rng.uniform(-0.3, 0.3)                 # ridges run roughly along the grid, like the hand-made cliffs
        if kind == 'ridge':
            u = (math.cos(rot), math.sin(rot)); n = (-u[1], u[0])
            bend = rng.uniform(-2.5, 2.5)
            r0 = rng.uniform(2.1, 3.0)
            N = int(L * 3)
            ph, ph2 = rng.random() * 6.28, rng.random() * 6.28
            gaps = []
            if L > 17 and rng.random() < 0.7:
                gaps = [rng.uniform(0.3, 0.7)] if L < 22 else [rng.uniform(0.25, 0.4), rng.uniform(0.6, 0.75)]
            pts, rad = [], []
            for i in range(N + 1):
                t = i / N
                px = win.cx + u[0] * (t - 0.5) * L + n[0] * bend * math.sin(math.pi * t)
                py = win.cy + u[1] * (t - 0.5) * L + n[1] * bend * math.sin(math.pi * t)
                wob = 0.88 + 0.22 * math.sin(t * 8 + ph) + 0.12 * math.sin(t * 19 + ph2)
                r = r0 * wob * min(1.0, 0.5 + (t * L) / 3.5, 0.5 + ((1 - t) * L) / 3.5)
                if any(abs(t - g) * L < 1.8 for g in gaps):
                    r = 0
                pts.append((px, py)); rad.append(r)
            mask = capsules(win, pts, rad)
        else:
            mask = noisy_blob(win, rng.uniform(3.2, 5.5), rng.uniform(2.8, 4.4), rot, 0.3)
        mask = clean_rock(mask, A, 16)
        if mask.sum() < 16:
            return {}
        tiles = rock_mask_to_tiles(mask)
        foot_rocks(win, mask, A & ~mask, tiles)
        return win.glob(tiles)

    def boulders(zone, cx, cy, scene=False, n=None):
        """A compact cluster of boulders (and the odd rock pile) with small rocks beside them."""
        n = n or rng.choice((3, 4, 4, 5))
        win = Win(cx, cy, 8)
        A = win.avail(zone, scene)
        if not A[win.cy, win.cx]:
            return {}
        cand = [(x, y) for y in range(win.cy - 2, win.cy + 3) for x in range(win.cx - 2, win.cx + 3)
                if 0 <= x < win.w and 0 <= y < win.h and A[y, x]]
        cand.sort(key=lambda q: math.hypot(q[0] - win.cx, q[1] - win.cy) + rng.uniform(-0.9, 0.9))
        cells = []
        for q in cand:
            if len(cells) >= n:
                break
            if not cells or any(max(abs(q[0] - c[0]), abs(q[1] - c[1])) == 1 for c in cells):
                cells.append(q)
        if len(cells) < 3:
            return {}
        t = {q: (BOULDER if rng.random() < 0.7 else ROCK_PILE) for q in cells}
        for (x, y) in list(t):                                                   # no solid 2x2 blocks of rock
            if all(k in t and t[k] != ROCKS for k in ((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1))):
                t[(x + 1, y + 1)] = ROCKS
        ring = [(x + dx, y + dy) for (x, y) in cells for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                if (x + dx, y + dy) not in t and 0 <= x + dx < win.w and 0 <= y + dy < win.h and A[y + dy, x + dx]]
        rng.shuffle(ring)
        for q in ring[:rng.choice((1, 2, 3))]:
            if q not in t:
                t[q] = ROCKS
        return win.glob(t)

    def ruin_court(zone, cx, cy, w, h, scene=False):
        x0, y0 = cx - w // 2, cy - h // 2
        x1, y1 = x0 + w - 1, y0 + h - 1
        okc = static_ok & region[zone] & ~(occ if scene else taken)
        t = {}
        for x in range(x0, x1 + 1):                                              # top and bottom walls
            for y in (y0, y1):
                t[(x, y)] = RUIN_H
        for x in range(x0 + 2, x1 - 1):                                          # the odd crenellated piece, never two in a row
            for y in (y0, y1):
                if rng.random() < 0.14 and t[(x - 1, y)] != RUIN_CREN:
                    t[(x, y)] = RUIN_CREN
        for y in range(y0, y1 + 1):                                              # side walls, the odd broken column
            for x in (x0, x1):
                t[(x, y)] = RUIN_V
        for y in range(y0 + 2, y1 - 1):
            for x in (x0, x1):
                if rng.random() < 0.12 and t[(x, y - 1)] != RUIN_COLUMN:
                    t[(x, y)] = RUIN_COLUMN
        for c in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            t[c] = RUIN_CAP
        gap_cells = set()
        doors = []
        for d in rng.sample(('N', 'S', 'E', 'W'), rng.choice((1, 2, 2))):        # 3-wide doorway, rubble on both flanks
            if d in 'NS':
                y = y0 if d == 'N' else y1
                k = rng.randint(x0 + 3, x1 - 3)
                gap, flank, out = [(k - 1, y), (k, y), (k + 1, y)], [(k - 2, y), (k + 2, y)], (0, -1 if d == 'N' else 1)
            else:
                x = x0 if d == 'W' else x1
                k = rng.randint(y0 + 3, y1 - 3)
                gap, flank, out = [(x, k - 1), (x, k), (x, k + 1)], [(x, k - 2), (x, k + 2)], (-1 if d == 'W' else 1, 0)
            for q in gap:
                t[q] = rng.choice((FLOOR_A, FLOOR_B))
            for q in flank:
                t[q] = RUBBLE
            gap_cells |= set(gap)
            doors.append((gap, out))
        for (x, y), v in list(t.items()):                                        # the odd collapsed wall piece, only inside a plain run
            if v in (RUIN_H, RUIN_V) and rng.random() < 0.07:
                nb = [t.get((x + dx, y + dy)) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
                if all(n in (RUIN_H, RUIN_V, RUIN_CREN, RUIN_COLUMN, None) for n in nb):
                    t[(x, y)] = RUBBLE
        for y in range(y0 + 1, y1):                                              # stone floor, a few cracks showing grass
            for x in range(x0 + 1, x1):
                if rng.random() > 0.06 or (x, y) in gap_cells:
                    t[(x, y)] = rng.choice((FLOOR_A, FLOOR_B))
        deco = {}
        for gap, out in doors:                                                   # a worn path leading out of each doorway
            for k in range(1, rng.randint(3, 6) + 1):
                for q in gap:
                    if rng.random() < (1.0 if k < 3 else 0.7):
                        deco[(q[0] + out[0] * k, q[1] + out[1] * k)] = rng.choice((FLOOR_A, FLOOR_B))
        lane = set()
        for gap, out in doors:
            for q in gap:
                for k in range(0, 5):
                    lane |= {(q[0] - out[0] * k + dx, q[1] - out[1] * k + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        spots = [(x, y) for y in range(y0 + 2, y1 - 1) for x in range(x0 + 2, x1 - 1) if (x, y) not in lane]
        rng.shuffle(spots)
        placed = []
        for p in spots:                                                          # free-standing pedestals, well apart
            if len(placed) >= rng.choice((2, 3, 4)):
                break
            if all(max(abs(p[0] - q[0]), abs(p[1] - q[1])) >= 3 for q in placed):
                t[p] = RUIN_CAP; placed.append(p)
        ring = [(x, y) for y in range(y0 - 5, y1 + 6) for x in range(x0 - 5, x1 + 6)
                if (x < x0 - 1 or x > x1 + 1 or y < y0 - 1 or y > y1 + 1) and (x, y) not in deco]
        rng.shuffle(ring)
        rocks = []
        for (x, y) in ring:                                                      # rocks scattered around the outside
            if len(rocks) >= rng.randint(5, 9):
                break
            if all(max(abs(x - px), abs(y - py)) >= 3 for px, py in rocks):
                rocks.append((x, y))
                deco[(x, y)] = rng.choice((ROCKS, ROCKS, ROCKS, ROCK_PILE))
        for (x, y), v in deco.items():                                           # outside decoration is dropped where it does not fit
            if 0 <= x < W and 0 <= y < H and okc[y, x]:
                t[(x, y)] = v
        return t

    def wall_run(ax, ay, dx, dy, total):
        """A ruined wall starting at (ax, ay) and heading (dx, dy): runs capped with pedestals, 3-wide gaps between them."""
        t = {}
        pos = 0
        horizontal = dy == 0
        while pos < total:
            ln = min(rng.randint(5, 10), total - pos)
            if ln < 5:
                break
            for k in range(ln):
                xy = (ax + dx * (pos + k), ay + dy * (pos + k))
                if k == 0 or k == ln - 1:
                    t[xy] = RUIN_CAP
                elif rng.random() < 0.1 and 1 < k < ln - 2:
                    t[xy] = RUIN_CREN if horizontal else RUIN_COLUMN
                else:
                    t[xy] = RUIN_H if horizontal else RUIN_V
            pos += ln + 3
        return t

    # ================================ SCENES ================================
    def sample_anchor(zone, anchors):
        """Best-candidate scatter: far from other scenes, but favouring the woodland and rocky districts of the noise fields."""
        ys, xs = np.nonzero(static_ok & region[zone] & ~taken)
        if len(xs) == 0:
            return None
        best, bs = None, -1
        for _ in range(60):
            i = rng.randrange(len(xs))
            p = (int(xs[i]), int(ys[i]))
            d = min([math.hypot(p[0] - a[0], p[1] - a[1]) for a in anchors] or [999])
            dens = max(wood_f(*p), rock_f(*p))
            score = min(d, 34) * (0.3 + dens)
            if score > bs:
                best, bs = p, score
        return best

    def near(cx, cy, lo, hi):
        a, r = rng.random() * 6.28, rng.uniform(lo, hi)
        return int(cx + math.cos(a) * r), int(cy + math.sin(a) * r)

    def satellites(z, cx, cy, kinds, lo, hi):
        """Scene members around the main piece: each tries a few spots, nestling close to what is already there."""
        for kind, tries in kinds:
            for _ in range(tries):
                px, py = near(cx, cy, lo, hi)
                if not (0 <= px < W and 0 <= py < H):
                    continue
                if kind == 'copse' and try_place(copse(z, px, py), z, 'copse', scene=True): break
                if kind == 'rocks' and try_place(boulders(z, px, py), z, 'boulders', scene=True): break
                if kind == 'rocks2' and try_place(boulders(z, px, py, n=rng.choice((2, 3))), z, 'boulders', scene=True): break

    def scene_grove(z, cx, cy):
        rx, ry = rng.uniform(5, 10), rng.uniform(4.5, 8.5)
        if not try_place(grove(z, cx, cy, rx, ry), z, 'grove'):
            return False
        r = max(rx, ry)
        kinds = [('copse', 4)] * rng.choice((1, 2, 3)) + ([('rocks2', 4)] if rng.random() < 0.6 else [])
        satellites(z, cx, cy, kinds, r + 5, r + 12)
        return True

    def scene_ridge(z, cx, cy):
        if not try_place(ridge(z, cx, cy), z, 'ridge'):
            return False
        satellites(z, cx, cy, [('rocks', 5)] * rng.choice((1, 2)) + ([('copse', 5)] if rng.random() < 0.6 else []), 7, 14)
        return True

    def scene_ruin(z, cx, cy):
        w, h = rng.randint(9, 13), rng.randint(7, 9)
        if not try_place(ruin_court(z, cx, cy, w, h), z, 'ruin'):
            return False
        x0, y0 = cx - w // 2, cy - h // 2
        x1, y1 = x0 + w - 1, y0 + h - 1
        # the old compound wall runs on from the courtyard's own walls, past a 3-wide gap
        ext = [((x1 + 4, y0), (1, 0)), ((x0 - 4, y0), (-1, 0)), ((x1 + 4, y1), (1, 0)), ((x0 - 4, y1), (-1, 0)),
               ((x0, y0 - 4), (0, -1)), ((x1, y0 - 4), (0, -1)), ((x0, y1 + 4), (0, 1)), ((x1, y1 + 4), (0, 1))]
        rng.shuffle(ext)
        made = 0
        for (ax, ay), (dx, dy) in ext:
            if made >= rng.choice((1, 2, 2)):
                break
            if try_place(wall_run(ax, ay, dx, dy, rng.randint(9, 17)), z, 'wall', scene=True):
                made += 1
        return True

    def scene_rocks(z, cx, cy):
        if not try_place(boulders(z, cx, cy), z, 'boulders'):
            return False
        satellites(z, cx, cy, [('rocks', 5)] * rng.choice((1, 2, 2)), 6, 11)
        return True

    def scene_knoll(z, cx, cy):
        if not try_place(ridge(z, cx, cy, kind='mesa'), z, 'mesa'):
            return False
        satellites(z, cx, cy, [('copse', 5)], 6, 11)
        return True

    def scene_tongue(z, cx, cy):
        return try_place(tongue(z), z, 'forest lobe')

    for z in want:
        anchors = []
        target = scenes_per_zone.get(z, 30)
        attempts, done = 0, 0
        ruin_w = 0.55 if z == 3 else 0.12
        while done < target and attempts < target * 14:
            attempts += 1
            p = sample_anchor(z, anchors)
            if p is None:
                break
            wd, rk = wood_f(*p), rock_f(*p)
            choices = [(scene_grove, 0.25 + 1.2 * wd), (scene_tongue, 0.15 + 0.5 * wd), (scene_ridge, 0.2 + 1.3 * rk),
                       (scene_rocks, 0.35 + 0.5 * rk), (scene_knoll, 0.25), (scene_ruin, ruin_w * (0.5 + rk))]
            r = rng.random() * sum(w for _, w in choices)
            for fn, w in choices:
                r -= w
                if r < 0:
                    break
            if fn(z, p[0], p[1]):
                anchors.append(p)
                done += 1
        print('zone %d: %d scenes placed (%d attempts)' % (z, done, attempts))
    print('pieces: ' + ', '.join('%d %s' % (v, k) for k, v in sorted(stats.items())))
    print('rejected: ' + ', '.join('%d %s' % (v, k) for k, v in rejects.items() if v))

    # ---- final lint over everything that changed ----
    probs = lint_final(changed, ground)
    if probs:
        print('LINT FAILED (nothing saved):')
        for p in probs[:20]:
            print('  ' + p)
        sys.exit(1)
    print('lint: all %d placed tiles belong to complete pieces' % len(changed))

    # ---- remember what we changed, then save ----
    rec = {str(y * W + x): [int(g0[y, x]), int(c0[y, x]), int(s0[y, x])] for (x, y) in changed}
    json.dump({'tiles': rec, 'seed': args.seed, 'zones': want}, open(SIDE, 'w'), separators=(',', ':'))
    save(m, layers, ground, col, sight, args.map)
    print('saved %s (%d tiles changed)' % (args.map, len(changed)))


def lint_final(changed, ground):
    """Independent check on the finished map: every placed tile must belong to a complete piece."""
    H, W = ground.shape
    g = ground - 1

    def at(x, y):
        return int(g[y, x]) if 0 <= x < W and 0 <= y < H else -1
    bad, rockset = [], set()
    for (x, y) in changed:
        t = at(x, y)
        if t == CANOPY and at(x, y + 1) != TRUNK: bad.append('canopy without trunk %d,%d' % (x, y))
        if t == TRUNK and at(x, y - 1) != CANOPY: bad.append('trunk without canopy %d,%d' % (x, y))
        if t == PINE_TOP and at(x, y + 1) != PINE_BOT: bad.append('pine top without bottom %d,%d' % (x, y))
        if t == PINE_BOT and at(x, y - 1) != PINE_TOP: bad.append('pine bottom without top %d,%d' % (x, y))
        if t in (RUIN_H, RUIN_CREN) and not ({at(x - 1, y), at(x + 1, y)} & {RUIN_H, RUIN_CREN, RUIN_CAP, RUBBLE}):
            bad.append('wall piece alone %d,%d' % (x, y))
        if t in (RUIN_V, RUIN_COLUMN) and not ({at(x, y - 1), at(x, y + 1)} & {RUIN_V, RUIN_COLUMN, RUIN_CAP, RUBBLE}):
            bad.append('pillar wall alone %d,%d' % (x, y))
        if 64 <= t <= 83:
            rockset.add((x, y))
    if rockset:
        xs = [c[0] for c in rockset]; ys = [c[1] for c in rockset]
        X0, X1, Y0, Y1 = max(0, min(xs) - 3), min(W, max(xs) + 4), max(0, min(ys) - 3), min(H, max(ys) + 4)
        rk = (g[Y0:Y1, X0:X1] >= 64) & (g[Y0:Y1, X0:X1] <= 87)
        exp, badm = autotile(rk)
        for (x, y) in rockset:
            e, t = exp[y - Y0, x - X0], at(x, y)
            if badm[y - Y0, x - X0] or (e == 1 and t not in CLIFF_PLAIN + (PEAK,)) or (e > 1 and e != t):
                bad.append('cliff tile %d does not fit %d,%d (wants %d)' % (t, x, y, e))
    return bad


def save(m, layers, ground, col, sight, path):
    layers['ground']['data'] = ground.ravel().tolist()
    layers['collision']['data'] = col.ravel().tolist()
    layers['sight']['data'] = sight.ravel().tolist()
    json.dump(m, open(path, 'w'), separators=(',', ':'))


if __name__ == '__main__':
    main()
