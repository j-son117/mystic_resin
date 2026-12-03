#!/usr/bin/env python3
"""
Layered character sprite generator for mystic_resin.

Every sheet is 96x128: 3 columns (stand, step A, step B) x 4 rows
(down, left, right, up), 32x32 frames.  Layers share that layout exactly,
so any combination can be stacked at runtime or pre-composited here.

Draw order (back to front):
  shadow -> body -> outfit -> head gear   ( -> weapon layers, later )

Usage: python3 generate_sprites.py <output_dir>
"""
import sys, json, os
from PIL import Image, ImageDraw, ImageOps

OUT_DIR = sys.argv[1]
T = 32
OUTLINE = (28, 22, 40, 255)

def pal(l, b, d): return {'L': l + (255,), 'B': b + (255,), 'D': d + (255,)}

# ------------------------------ palettes ------------------------------
SKIN   = pal((252,222,188), (242,200,160), (208,150,116))
EYE, EYE_HI, BLUSH, MOUTH = (28,22,40,255), (255,255,255,255), (238,150,146,255), (186,110,96,255)

BROWN  = pal((164,114,74),  (112,72,44),   (74,46,30))
BLOND  = pal((252,224,128), (222,172,72),  (160,110,40))
SHIRT  = pal((108,156,232), (64,112,196),  (40,76,142))
PANTS  = pal((176,130,88),  (130,92,58),   (92,62,40))
LEATH  = pal((150,104,66),  (100,66,42),   (62,40,28))
STEEL  = pal((220,230,244), (150,166,188), (92,104,128))
MAIL   = pal((120,130,150), (84,92,112),   (56,62,78))
RED    = pal((218,84,84),   (176,48,56),   (118,28,40))
ROBE   = pal((146,116,222), (96,66,176),   (62,42,122))
GREEN  = pal((120,176,96),  (72,130,82),   (46,92,60))
TAN    = pal((196,158,104), (164,124,80),  (118,86,54))
ROLL   = pal((150,170,214), (104,124,176), (72,88,134))
GREY   = pal((240,240,250), (200,202,218), (140,142,168))
CREAM, GOLD, GOLD_D = (240,232,205,255), (238,198,72,255), (190,148,40,255)

def R(d, x0, y0, x1, y1, c):
    if x1 >= x0 and y1 >= y0: d.rectangle([x0, y0, x1, y1], fill=c)
def P(d, pts, c):
    for x, y in pts: d.point((x, y), fill=c)

# ------------------------------ poses ------------------------------
def pose(step):
    dy   = -1 if step else 0                       # upper body bobs up on step frames
    swing= -1 if step == 1 else (1 if step == 2 else 0)
    near = -2 if step == 1 else (2 if step == 2 else 0)   # side-view leg/arm swing
    lift = (step == 1, step == 2)                  # which front/back leg is lifted
    return dy, swing, near, lift

def hands(view, step):
    """Hand anchor points (frame-local pixel coords) for attaching weapons later."""
    dy, sw, near, _ = pose(step)
    if view in ('front', 'back'):
        return {'left': [9.0, 24.0 + dy + sw], 'right': [23.0, 24.0 + dy - sw]}
    return {'near': [15.5 + near, 24.0 + dy]}

# ------------------------------ BODY ------------------------------
def head_skin(d, dy, view):
    S = SKIN
    rows = [(4,10,21),(5,9,22)] + [(y,8,23) for y in range(6,14)] + [(14,9,22),(15,10,21)]
    for y, x0, x1 in rows:
        R(d, x0, y+dy, x1, y+dy, S['B'])
    R(d, 9, 5+dy, 12, 5+dy, S['L'])
    R(d, 8, 7+dy, 8, 11+dy, S['L'])
    R(d, 23, 7+dy, 23, 12+dy, S['D']); R(d, 22, 13+dy, 22, 14+dy, S['D'])
    R(d, 10, 15+dy, 21, 15+dy, S['D'])
    if view == 'front':
        P(d, [(8,10+dy),(8,11+dy),(23,10+dy),(23,11+dy)], S['D'])         # ears
        R(d, 11, 10+dy, 12, 12+dy, EYE); R(d, 19, 10+dy, 20, 12+dy, EYE)
        P(d, [(11,10+dy),(19,10+dy)], EYE_HI)
        R(d, 10, 13+dy, 11, 13+dy, BLUSH); R(d, 20, 13+dy, 21, 13+dy, BLUSH)
        R(d, 15, 14+dy, 16, 14+dy, MOUTH)
    elif view == 'left':
        R(d, 11, 10+dy, 12, 12+dy, EYE); P(d, [(11,10+dy)], EYE_HI)
        R(d, 7, 11+dy, 7, 12+dy, S['B']); P(d, [(7,12+dy)], S['D'])         # nose
        R(d, 13, 13+dy, 14, 13+dy, BLUSH); R(d, 9, 14+dy, 10, 14+dy, MOUTH)
        R(d, 17, 9+dy, 18, 12+dy, S['D']); P(d, [(17,10+dy)], S['B'])      # ear
    else:
        P(d, [(8,10+dy),(8,11+dy),(23,10+dy),(23,11+dy)], S['D'])

def body_layer(d, view, step):
    dy, sw, near, lift = pose(step)
    S = SKIN
    if view in ('front', 'back'):
        for lx, lf in ((11, lift[0]), (17, lift[1])):
            bot = 30 - (2 if lf else 0)
            R(d, lx, 24, lx+3, bot, S['B']); R(d, lx+3, 24, lx+3, bot, S['D'])
        R(d, 15, 24, 16, 25, S['D'])
        R(d, 10, 16+dy, 21, 24+dy, S['D'])
        for x0, a in ((8, sw), (22, -sw)):
            R(d, x0, 17+dy+a, x0+1, 24+dy+a, S['B'])
            R(d, x0 if x0 == 8 else x0+1, 17+dy+a, x0 if x0 == 8 else x0+1, 24+dy+a,
              S['L'] if x0 == 8 else S['D'])
            R(d, x0, 24+dy+a, x0+1, 24+dy+a, S['D'])
    else:
        for lx, dark in ((14 - near, True), (12 + near, False)):
            R(d, lx, 24, lx+3, 30, S['D'] if dark else S['B'])
        R(d, 11, 16+dy, 20, 24+dy, S['D'])
        ax = 14 + near
        R(d, ax, 17+dy, ax+2, 24+dy, S['B']); R(d, ax, 17+dy, ax, 24+dy, S['L'])
        R(d, ax, 24+dy, ax+2, 24+dy, S['D'])
    head_skin(d, dy, view)

# ------------------------------ OUTFIT helpers ------------------------------
def legs_cloth(d, step, pants, boots, boot_rows=3, side=False):
    dy, sw, near, lift = pose(step)
    if not side:
        for lx, lf in ((11, lift[0]), (17, lift[1])):
            bot = 30 - (2 if lf else 0)
            R(d, lx, 24, lx+3, bot-boot_rows, pants['B']); R(d, lx, 24, lx, bot-boot_rows, pants['L'])
            R(d, lx+3, 24, lx+3, bot-boot_rows, pants['D'])
            R(d, lx, bot-boot_rows+1, lx+3, bot, boots['B'])
            R(d, lx, bot-boot_rows+1, lx+3, bot-boot_rows+1, boots['L'])
            R(d, lx, bot, lx+3, bot, boots['D'])
        R(d, 15, 24, 16, 25, pants['D'])
    else:
        for lx, dark in ((14 - near, True), (12 + near, False)):
            pc, bc = (pants['D'], boots['D']) if dark else (pants['B'], boots['B'])
            R(d, lx, 24, lx+3, 30-boot_rows, pc)
            if not dark: R(d, lx, 24, lx, 30-boot_rows, pants['L'])
            R(d, lx-1, 31-boot_rows, lx+3, 30, bc)
            if not dark: R(d, lx-1, 31-boot_rows, lx+3, 31-boot_rows, boots['L'])
            R(d, lx-1, 30, lx+3, 30, boots['D'])

def torso(d, dy, p, x0=10, x1=21, y0=16, y1=23):
    R(d, x0, y0+dy, x1, y1+dy, p['B'])
    R(d, x0, y0+1+dy, x0+1, y1-1+dy, p['L']); R(d, x1-1, y0+1+dy, x1, y1-1+dy, p['D'])
    R(d, x0, y1+dy, x1, y1+dy, p['D'])

def sleeves(d, step, dy, p, y_end=21):
    sw = pose(step)[1]
    for x0, a in ((8, sw), (22, -sw)):
        R(d, x0, 17+dy+a, x0+1, y_end+dy+a, p['B'])
        R(d, x0 if x0 == 8 else x0+1, 17+dy+a, x0 if x0 == 8 else x0+1, y_end+dy+a,
          p['L'] if x0 == 8 else p['D'])

def side_arm(d, step, dy, p, y_end=21):
    near = pose(step)[2]; ax = 14 + near
    R(d, ax, 17+dy, ax+2, y_end+dy, p['B']); R(d, ax, 17+dy, ax, y_end+dy, p['L'])
    R(d, ax+2, 17+dy, ax+2, y_end+dy, p['D'])
    return ax

def quiver(d, x0, y0, dy, tilt=False):
    R(d, x0, y0+dy, x0+3, y0+8+dy, LEATH['B']); R(d, x0, y0+dy, x0+3, y0+dy, LEATH['L'])
    R(d, x0+3, y0+dy, x0+3, y0+8+dy, LEATH['D']); R(d, x0, y0+8+dy, x0+3, y0+8+dy, LEATH['D'])
    P(d, [(x0, y0-2+dy), (x0+2, y0-1+dy)], RED['B']); P(d, [(x0+1, y0-2+dy), (x0+3, y0-1+dy)], CREAM)
    R(d, x0+1, y0+3+dy, x0+2, y0+3+dy, GOLD_D)

# ------------------------------ OUTFITS ------------------------------
def outfit_normal(d, view, step):
    dy, sw, near, lift = pose(step)
    if view != 'left':
        legs_cloth(d, step, PANTS, LEATH)
        torso(d, dy, SHIRT)
        sleeves(d, step, dy, SHIRT, 21)
        R(d, 10, 22+dy, 21, 22+dy, LEATH['B'])
        if view == 'front':
            R(d, 13, 16+dy, 18, 16+dy, CREAM); R(d, 15, 16+dy, 16, 17+dy, SKIN['D'])
            R(d, 15, 22+dy, 16, 22+dy, GOLD)
            P(d, [(15,19+dy),(15,20+dy)], SHIRT['D'])
        else:
            R(d, 13, 16+dy, 18, 16+dy, SHIRT['L'])
    else:
        legs_cloth(d, step, PANTS, LEATH, side=True)
        torso(d, dy, SHIRT, 11, 20)
        R(d, 11, 22+dy, 20, 22+dy, LEATH['B']); R(d, 12, 22+dy, 13, 22+dy, GOLD)
        R(d, 12, 16+dy, 17, 16+dy, CREAM)
        side_arm(d, step, dy, SHIRT, 21)

def outfit_knight(d, view, step):
    dy, sw, near, lift = pose(step)
    if view != 'left':
        legs_cloth(d, step, MAIL, STEEL)
        torso(d, dy, STEEL, 10, 21, 16, 22)
        R(d, 15, 17+dy, 16, 21+dy, STEEL['L'])
        R(d, 10, 23+dy, 21, 23+dy, LEATH['B'])
        sleeves(d, step, dy, STEEL, 22)
        for x0, a in ((8, sw), (22, -sw)):                            # gauntlets
            R(d, x0, 23+dy+a, x0+1, 24+dy+a, STEEL['B']); R(d, x0, 24+dy+a, x0+1, 24+dy+a, STEEL['D'])
        if view == 'front':
            R(d, 13, 18+dy, 18, 25+dy, RED['B']); R(d, 13, 18+dy, 13, 25+dy, RED['L'])
            R(d, 18, 18+dy, 18, 25+dy, RED['D']); R(d, 15, 18+dy, 16, 24+dy, GOLD)
            R(d, 13, 25+dy, 18, 25+dy, GOLD_D)
        else:
            R(d, 11, 17+dy, 20, 22+dy, STEEL['B']); R(d, 15, 17+dy, 16, 22+dy, STEEL['D'])
            R(d, 11, 17+dy, 20, 17+dy, STEEL['L'])
            R(d, 12, 23+dy, 19, 26+dy, RED['B']); R(d, 12, 26+dy, 19, 26+dy, GOLD_D)   # cape-ish tabard
        R(d, 7, 16+dy, 10, 18+dy, STEEL['B']); R(d, 21, 16+dy, 24, 18+dy, STEEL['B'])  # pauldrons
        R(d, 7, 16+dy, 10, 16+dy, STEEL['L']); R(d, 21, 16+dy, 24, 16+dy, STEEL['L'])
        R(d, 7, 18+dy, 10, 18+dy, STEEL['D']); R(d, 21, 18+dy, 24, 18+dy, STEEL['D'])
    else:
        legs_cloth(d, step, MAIL, STEEL, side=True)
        torso(d, dy, STEEL, 11, 20, 16, 22)
        R(d, 11, 23+dy, 20, 23+dy, LEATH['B'])
        R(d, 12, 19+dy, 15, 25+dy, RED['B']); R(d, 12, 25+dy, 15, 25+dy, GOLD_D)
        ax = side_arm(d, step, dy, STEEL, 22)
        R(d, ax, 23+dy, ax+2, 24+dy, STEEL['B']); R(d, ax, 24+dy, ax+2, 24+dy, STEEL['D'])
        R(d, ax-1, 16+dy, ax+3, 18+dy, STEEL['B']); R(d, ax-1, 16+dy, ax+3, 16+dy, STEEL['L'])
        R(d, ax-1, 18+dy, ax+3, 18+dy, STEEL['D'])

def outfit_wizard(d, view, step):
    dy, sw, near, lift = pose(step)
    p = ROBE
    if view != 'left':
        for lx, lf in ((11, lift[0]), (17, lift[1])):                 # pointed shoes
            bot = 30 - (1 if lf else 0)
            R(d, lx-1, bot-1, lx+4, bot, LEATH['D']); R(d, lx-1, bot-1, lx+4, bot-1, LEATH['B'])
        torso(d, dy, p, 10, 21, 16, 23)
        R(d, 10, 24, 21, 26, p['B']); R(d, 10, 24, 11, 26, p['L']); R(d, 20, 24, 21, 26, p['D'])
        s1, s2 = (1 if step == 2 else 0), (1 if step == 1 else 0)
        R(d, 9+s1, 27, 22-s2, 28, p['B']); R(d, 9+s1, 27, 10+s1, 28, p['L']); R(d, 21-s2, 27, 22-s2, 28, p['D'])
        R(d, 9+s1, 28, 22-s2, 28, GOLD)
        R(d, 10, 22+dy, 21, 22+dy, p['D'])                            # cloth sash
        for x0, a in ((7, sw), (22, -sw)):                            # bell sleeves
            R(d, x0, 17+dy+a, x0+2, 22+dy+a, p['B'])
            R(d, x0, 17+dy+a, x0, 22+dy+a, p['L']); R(d, x0+2, 17+dy+a, x0+2, 22+dy+a, p['D'])
            R(d, x0, 22+dy+a, x0+2, 22+dy+a, GOLD)
        if view == 'front':
            R(d, 14, 16+dy, 17, 16+dy, SKIN['D'])
            R(d, 15, 17+dy, 16, 21+dy, p['D']); R(d, 15, 23, 16, 26, p['D'])        # robe opening
            R(d, 15, 22+dy, 16, 22+dy, GOLD)                                         # buckle
            P(d, [(12,18+dy),(19,19+dy),(13,20+dy),(18,17+dy)], GOLD)                # star flecks
            R(d, 18, 23+dy, 19, 26+dy, p['D'])                                       # sash tail
        else:
            R(d, 11, 17+dy, 20, 17+dy, p['L']); R(d, 15, 18+dy, 16, 26, p['D'])
    else:
        for lx, dark in ((14 - near, True), (12 + near, False)):
            R(d, lx-2, 29, lx+3, 30, LEATH['D'] if dark else LEATH['B'])
        torso(d, dy, p, 11, 20, 16, 23)
        R(d, 10, 24, 21, 26, p['B']); R(d, 10, 24, 11, 26, p['L']); R(d, 20, 24, 21, 26, p['D'])
        R(d, 9, 27, 22, 28, p['B']); R(d, 9, 28, 22, 28, GOLD)
        R(d, 11, 22+dy, 20, 22+dy, GOLD)
        ax = 14 + near
        R(d, ax-1, 17+dy, ax+2, 22+dy, p['B']); R(d, ax-1, 17+dy, ax-1, 22+dy, p['L'])
        R(d, ax+2, 17+dy, ax+2, 22+dy, p['D']); R(d, ax-1, 22+dy, ax+2, 22+dy, GOLD)

def outfit_archer(d, view, step):
    dy, sw, near, lift = pose(step)
    if view != 'left':
        legs_cloth(d, step, TAN, LEATH)
        for lx, lf in ((11, lift[0]), (17, lift[1])):
            bot = 30 - (2 if lf else 0)
            R(d, lx, bot-3, lx+3, bot-3, TAN['L'])                    # boot cuff
        torso(d, dy, GREEN)
        R(d, 10, 22+dy, 21, 22+dy, LEATH['B'])
        sleeves(d, step, dy, GREEN, 19)
        for x0, a in ((8, sw), (22, -sw)):                            # leather bracers
            R(d, x0, 20+dy+a, x0+1, 22+dy+a, LEATH['B']); R(d, x0, 20+dy+a, x0+1, 20+dy+a, LEATH['L'])
        for i in range(8):                                            # quiver strap
            P(d, [(11+i if view == 'front' else 20-i, 16+i+dy)], LEATH['B'])
            P(d, [(12+i if view == 'front' else 19-i, 16+i+dy)], LEATH['D'])
        if view == 'front':
            R(d, 10, 22+dy, 12, 24+dy, LEATH['B']); R(d, 10, 22+dy, 12, 22+dy, LEATH['L'])   # pouch
            R(d, 15, 22+dy, 16, 22+dy, GOLD)
        else:
            quiver(d, 17, 17, dy); R(d, 10, 22+dy, 21, 22+dy, LEATH['B'])
    else:
        legs_cloth(d, step, TAN, LEATH, side=True)
        torso(d, dy, GREEN, 11, 20)
        R(d, 11, 22+dy, 20, 22+dy, LEATH['B']); R(d, 12, 22+dy, 13, 22+dy, GOLD)
        quiver(d, 20, 15, dy)
        R(d, 18, 16+dy, 20, 18+dy, LEATH['B'])
        ax = side_arm(d, step, dy, GREEN, 19)
        R(d, ax, 20+dy, ax+2, 22+dy, LEATH['B']); R(d, ax, 20+dy, ax+2, 20+dy, LEATH['L'])

# ------------------------------ HEAD GEAR ------------------------------
def hair_normal(d, view, step):
    dy = pose(step)[0]; p = BROWN
    R(d, 12, 2+dy, 19, 2+dy, p['B']); R(d, 10, 3+dy, 21, 3+dy, p['B'])
    R(d, 9, 4+dy, 22, 4+dy, p['B']); R(d, 8, 5+dy, 23, 7+dy, p['B'])
    P(d, [(11,3+dy),(10,4+dy),(12,4+dy),(9,5+dy),(10,5+dy)], p['L'])
    if view == 'front':
        R(d, 8, 8+dy, 23, 8+dy, p['B'])
        R(d, 8, 9+dy, 10, 9+dy, p['B']); R(d, 13, 9+dy, 14, 9+dy, p['B'])
        R(d, 17, 9+dy, 18, 9+dy, p['B']); R(d, 21, 9+dy, 23, 9+dy, p['B'])
        R(d, 8, 10+dy, 9, 11+dy, p['B']); R(d, 22, 10+dy, 23, 11+dy, p['B'])
        P(d, [(13,9+dy),(14,9+dy),(17,9+dy),(18,9+dy),(8,11+dy),(23,11+dy)], p['D'])
    elif view == 'left':
        R(d, 9, 8+dy, 15, 8+dy, p['B']); R(d, 9, 9+dy, 11, 9+dy, p['D'])
        R(d, 18, 8+dy, 23, 13+dy, p['B']); R(d, 19, 14+dy, 22, 14+dy, p['B'])
        R(d, 21, 9+dy, 23, 13+dy, p['D']); R(d, 19, 14+dy, 21, 14+dy, p['D'])
    else:
        R(d, 8, 8+dy, 23, 13+dy, p['B']); R(d, 9, 14+dy, 22, 14+dy, p['B']); R(d, 10, 15+dy, 21, 15+dy, p['D'])
        R(d, 8, 12+dy, 23, 13+dy, p['D'])
        for x in range(10, 22, 3): R(d, x, 9+dy, x, 11+dy, p['D'])
        P(d, [(11,9+dy),(15,10+dy),(19,9+dy)], p['L'])

def hair_archer(d, view, step):
    dy = pose(step)[0]; p = BLOND
    # crown + spikes (shared by all views)
    R(d, 9, 3+dy, 22, 3+dy, p['B']); R(d, 8, 4+dy, 23, 7+dy, p['B'])
    R(d, 10, 2+dy, 11, 2+dy, p['B']); R(d, 14, 2+dy, 16, 2+dy, p['B']); R(d, 19, 2+dy, 20, 2+dy, p['B'])
    P(d, [(10,1+dy),(15,1+dy),(20,1+dy),(22,2+dy)], p['B'])
    P(d, [(10,2+dy),(15,2+dy),(20,2+dy)], p['L'])
    # swept strands: dark and light diagonal strokes
    for x in (11, 15, 19):
        P(d, [(x,4+dy),(x+1,5+dy),(x+1,6+dy)], p['D'])
    for x in (9, 13, 17, 21):
        P(d, [(x,4+dy),(x+1,5+dy),(x+1,6+dy)], p['L'])
    if view == 'front':
        R(d, 8, 8+dy, 23, 8+dy, p['B'])
        P(d, [(9,9+dy),(13,9+dy),(14,9+dy),(17,9+dy),(18,9+dy),(22,9+dy)], p['B'])   # jagged fringe, clear of the eyes
        P(d, [(14,9+dy),(17,9+dy)], p['D'])
        R(d, 8, 9+dy, 9, 11+dy, p['B']); R(d, 22, 9+dy, 23, 11+dy, p['B'])
        P(d, [(8,12+dy),(23,12+dy)], p['D']); P(d, [(9,11+dy),(22,11+dy)], p['D'])
        P(d, [(11,8+dy),(16,8+dy),(20,8+dy)], p['D'])
    elif view == 'left':
        R(d, 9, 8+dy, 15, 8+dy, p['B']); P(d, [(9,9+dy),(11,9+dy),(14,9+dy)], p['B'])
        R(d, 18, 8+dy, 23, 13+dy, p['B']); R(d, 19, 14+dy, 22, 14+dy, p['B'])
        P(d, [(19,15+dy),(21,15+dy),(23,14+dy),(24,13+dy)], p['B'])
        for k in (19, 22):
            P(d, [(k,9+dy),(k,10+dy),(k-1,11+dy),(k-1,12+dy)], p['D'])
        P(d, [(20,9+dy),(21,11+dy),(20,12+dy)], p['L'])
    else:
        R(d, 8, 8+dy, 23, 13+dy, p['B']); R(d, 9, 14+dy, 22, 14+dy, p['B'])
        P(d, [(10,15+dy),(13,15+dy),(16,15+dy),(19,15+dy),(22,15+dy),(9,14+dy),(22,14+dy)], p['B'])
        for x in (9, 13, 17, 21):
            P(d, [(x,8+dy),(x,9+dy),(x+1,10+dy),(x+1,11+dy),(x,12+dy),(x,13+dy)], p['D'])
        for x in (11, 15, 19):
            P(d, [(x,8+dy),(x,9+dy),(x+1,10+dy),(x+1,11+dy),(x,12+dy)], p['L'])

def hat_wizard(d, view, step):
    dy = pose(step)[0]; p = ROBE; g = GREY
    if view == 'front':
        R(d, 8, 9+dy, 9, 12+dy, g['B']); R(d, 22, 9+dy, 23, 12+dy, g['B'])
        P(d, [(8,12+dy),(23,12+dy)], g['D']); P(d, [(8,10+dy),(22,10+dy)], g['L'])
    elif view == 'left':
        R(d, 18, 8+dy, 23, 13+dy, g['B']); R(d, 19, 14+dy, 22, 14+dy, g['B'])
        R(d, 22, 9+dy, 23, 13+dy, g['D']); P(d, [(19,9+dy),(19,11+dy)], g['L'])
        R(d, 9, 8+dy, 11, 8+dy, g['B'])
    else:
        R(d, 8, 8+dy, 23, 13+dy, g['B']); R(d, 9, 14+dy, 22, 14+dy, g['B']); R(d, 10, 15+dy, 21, 15+dy, g['D'])
        R(d, 8, 12+dy, 23, 13+dy, g['D'])
        for x in range(10, 22, 3): R(d, x, 9+dy, x, 11+dy, g['D'])
        P(d, [(11,9+dy),(15,10+dy),(19,9+dy)], g['L'])
    if view == 'left':
        cone = [(1,17,20),(2,15,20),(3,13,20),(4,12,21),(5,10,22)]
    else:
        cone = [(1,16,18),(2,14,19),(3,13,20),(4,12,21),(5,10,21)]
    for y, x0, x1 in cone:
        R(d, x0, y+dy, x1, y+dy, p['B']); R(d, x0, y+dy, x0+1, y+dy, p['L']); R(d, x1, y+dy, x1, y+dy, p['D'])
    R(d, 9, 6+dy, 22, 6+dy, GOLD)                                    # band
    R(d, 9, 6+dy, 10, 6+dy, (255,226,120,255))
    R(d, 5, 7+dy, 26, 8+dy, p['B']); R(d, 5, 7+dy, 8, 7+dy, p['L'])  # brim
    R(d, 4, 8+dy, 27, 8+dy, p['D'])
    P(d, [(15,3+dy),(13,5+dy)], GOLD)                                # stars
    R(d, 9, 9+dy, 22, 9+dy, (40, 24, 80, 70))                        # shadow under brim

def helmet_knight(d, view, step):
    dy = pose(step)[0]; p = STEEL
    R(d, 12, 2+dy, 19, 2+dy, p['B']); R(d, 10, 3+dy, 21, 3+dy, p['B'])
    R(d, 9, 4+dy, 22, 4+dy, p['B']); R(d, 8, 5+dy, 23, 7+dy, p['B'])
    R(d, 9, 3+dy, 12, 3+dy, p['L']); R(d, 8, 5+dy, 10, 6+dy, p['L']); R(d, 22, 5+dy, 23, 7+dy, p['D'])
    R(d, 8, 8+dy, 23, 8+dy, p['D']); P(d, [(10,8+dy),(14,8+dy),(18,8+dy),(21,8+dy)], p['L'])   # rim + rivets
    if view == 'left':
        R(d, 12, 0+dy, 21, 2+dy, RED['B']); R(d, 12, 0+dy, 21, 0+dy, RED['L'])
        R(d, 14, 9+dy, 20, 13+dy, p['B']); R(d, 14, 9+dy, 20, 9+dy, p['L']); R(d, 20, 9+dy, 20, 13+dy, p['D'])
        P(d, [(17,11+dy)], p['D']); R(d, 7, 8+dy, 9, 10+dy, p['B']); R(d, 7, 8+dy, 9, 8+dy, p['L'])
    else:
        R(d, 13, 1+dy, 18, 2+dy, RED['B']); R(d, 13, 1+dy, 15, 1+dy, RED['L']); R(d, 15, 3+dy, 16, 7+dy, p['L'])
        if view == 'front':
            R(d, 8, 9+dy, 9, 13+dy, p['B']); R(d, 22, 9+dy, 23, 13+dy, p['B'])
            R(d, 8, 9+dy, 8, 13+dy, p['L']); R(d, 23, 9+dy, 23, 13+dy, p['D'])
            R(d, 8, 13+dy, 9, 13+dy, p['D']); R(d, 22, 13+dy, 23, 13+dy, p['D'])
            R(d, 15, 8+dy, 16, 12+dy, p['B']); R(d, 15, 8+dy, 15, 12+dy, p['L'])
        else:
            R(d, 8, 9+dy, 23, 9+dy, p['B']); R(d, 9, 10+dy, 22, 10+dy, p['B'])
            R(d, 10, 11+dy, 21, 11+dy, p['D']); R(d, 11, 12+dy, 20, 12+dy, p['D']); R(d, 12, 13+dy, 19, 13+dy, p['D'])

def shadow_layer(d, view, step):
    d.ellipse([6, 27, 25, 31], fill=(0, 0, 0, 70))

# ------------------------------ assembly ------------------------------
def outline(img):
    px = img.load(); res = img.copy(); rp = res.load()
    for y in range(T):
        for x in range(T):
            if px[x, y][3] <= 128:
                for nx, ny in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
                    if 0 <= nx < T and 0 <= ny < T and px[nx, ny][3] > 128:
                        rp[x, y] = OUTLINE; break
    return res

def render_cell(fn, view, step, do_outline=True):
    img = Image.new("RGBA", (T, T), (0, 0, 0, 0))
    fn(ImageDraw.Draw(img), view, step)
    return outline(img) if do_outline else img

def make_sheet(fn, do_outline=True):
    sheet = Image.new("RGBA", (T*3, T*4), (0, 0, 0, 0))
    for step in range(3):
        sheet.paste(render_cell(fn, 'front', step, do_outline), (step*T, 0))
        left = render_cell(fn, 'left', step, do_outline)
        sheet.paste(left, (step*T, T))
        sheet.paste(ImageOps.mirror(left), (step*T, 2*T))
        sheet.paste(render_cell(fn, 'back', step, do_outline), (step*T, 3*T))
    return sheet

def compose(*layers):
    base = Image.new("RGBA", layers[0].size, (0, 0, 0, 0))
    for l in layers: base.alpha_composite(l)
    return base

CLASSES = {
    'normal': (outfit_normal, hair_normal),
    'knight': (outfit_knight, helmet_knight),
    'wizard': (outfit_wizard, hat_wizard),
    'archer': (outfit_archer, hair_archer),
}

os.makedirs(f"{OUT_DIR}/assets/sprites/layers", exist_ok=True)
os.makedirs(f"{OUT_DIR}/assets/sprites/characters", exist_ok=True)

shadow = make_sheet(shadow_layer, do_outline=False)
body = make_sheet(body_layer)
shadow.save(f"{OUT_DIR}/assets/sprites/layers/shadow.png")
body.save(f"{OUT_DIR}/assets/sprites/layers/body_base.png")

sheets = {}
for name, (outfit_fn, head_fn) in CLASSES.items():
    o, h = make_sheet(outfit_fn), make_sheet(head_fn)
    o.save(f"{OUT_DIR}/assets/sprites/layers/outfit_{name}.png")
    h.save(f"{OUT_DIR}/assets/sprites/layers/head_{name}.png")
    full = compose(shadow, body, o, h)
    full.save(f"{OUT_DIR}/assets/sprites/characters/player_{name}.png")
    sheets[name] = full
sheets['normal'].save(f"{OUT_DIR}/assets/sprites/player.png")

# hand anchors (for weapons later); right-facing is the mirror of left
anchors = {"frame_size": T, "rows": ["down", "left", "right", "up"], "columns": 3, "hands": {}}
for row, view in (("down", "front"), ("left", "left"), ("right", "left"), ("up", "back")):
    anchors["hands"][row] = []
    for step in range(3):
        h = hands(view, step)
        if row == "right": h = {k: [T - v[0], v[1]] for k, v in h.items()}
        anchors["hands"][row].append(h)
with open(f"{OUT_DIR}/assets/sprites/layers/anchors.json", "w", newline="\n") as f:
    json.dump(anchors, f, indent=2); f.write("\n")

# preview
strip = Image.new("RGBA", (T*3*4 + 12, T*4), (86, 150, 60, 255))
for i, name in enumerate(CLASSES):
    strip.alpha_composite(sheets[name], (i*(T*3+4), 0))
strip.resize((strip.width*5, strip.height*5), Image.NEAREST).save(f"{OUT_DIR}/preview_classes.png")
print("ok", {n: s.size for n, s in sheets.items()})
