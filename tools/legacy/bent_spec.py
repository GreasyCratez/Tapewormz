"""bent_spec.py - Tapewormz's BENT page: what goes on the bronze board (drawn by tools/bent_board.py, the family's
shared board; this file only says what is on this plugin's board).

The board is a tape deck's transport and head amp, and something has been living in it: a tapeworm coils round a reel
in the copper. The bends:
  SLITHER  a pot hot-glued in series with the capstan motor M1   -> a slow pitch wave that crawls from left to right
  GNAW     bodge wires across the head amp U2                      -> bites: a band is eaten out of the sound
  SPOOL    a pot on the supply reel motor M2                       -> the reel slips: the speed wanders and settles
  SLIME    two brass body contacts on the head HD1                 -> oxide shed: highs go, crackle pops start
  BURROW   a coil and cap wired off the head amp                   -> print-through: dull ghosts 0.27 s / 0.54 s later
  HATCH    a crystal-clocked loop counter U3, a wire to its reset  -> the tape loops back: short slices repeat
  DIET     three positions: what GNAW eats (HIGHS / LOWS / MIDS)
  BEND     the toggle that switches all of it in (down = the stock machine, bit for bit)
Bronze solder mask, a tapeworm round a reel in the copper, REV GC-35. The mask and the mascot are registered here, not in
bent_board.py, so that file stays identical in every plugin.

Q-Links in COLUMNS (the house direction): the master board draws two rows of four panels, so this file registers a
two-column layout at run time (the way The Lost Hertz does):
  left column  (Q-Link bank 1, spec "top")     Slither, Gnaw, Spool, Slime
  right column (Q-Link bank 2, spec "bottom")  Burrow, Hatch, Diet, BEND
"""

import math

import bent_board as bb

bb.MASKS.setdefault("bronze", dict(sub=(46, 28, 10), pour=(128, 88, 50), hi=(148, 102, 58), hi2=(182, 132, 82),
                                   hatch=(172, 122, 74), panel=(28, 17, 6), line=(246, 232, 210), dim=(236, 216, 188),
                                   edge=(30, 16, 4), bevel=(160, 112, 62)))

# ---- the mascot: a tapeworm wound round a reel -----------------------------------------------------------------
_mascot_mask = bb.mascot_mask


def _worm_mask(kind, x, y, s=1.0):
    """A reel (ring, three spoke slots, hub) with a segmented worm wound twice round its rim and its head out to the right."""
    if kind != "worm":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        ax, ay = T(cx, cy)
        bb._ell(d, ax, ay, rx * s, ry * s, fill)

    cx, cy = 84, 100
    ell(cx, cy, 58, 58); ell(cx, cy, 43, 43, 0)                           # reel rim
    for k in range(3):                                                    # three spokes
        a = math.radians(90 + k * 120)
        d.line(bb.pts([T(cx, cy), T(cx + math.cos(a) * 44, cy + math.sin(a) * 44)]), fill=255, width=int(bb.P(8 * s)))
    ell(cx, cy, 13, 13); ell(cx, cy, 5, 5, 0)                             # hub
    # the worm: one long loop over the top of the reel, then out to the right and up, head raised
    path = []
    for k in range(0, 46):                                                # angle 150 .. 420 degrees round the reel
        a = math.radians(150 + k * 6.0)
        path.append((cx + math.cos(a) * 68, cy + math.sin(a) * 68))
    path += [(cx + 40, cy + 74), (cx + 78, cy + 68), (cx + 112, cy + 52), (cx + 138, cy + 28), (cx + 160, cy + 6),
             (cx + 178, cy - 14)]
    n = len(path)
    segs = []
    for i in range(0, n, 2):
        px, py = path[i]
        r = 11.0 if i < n - 8 else max(6.0, 11.0 - (i - (n - 8)) * 0.4)
        segs.append((px, py, r))
    for px, py, r in segs:                                                # segmented body: each ring has a seam
        ell(px, py, r, r)
    for px, py, r in segs:
        (ax, ay) = T(px, py)
        d.ellipse([bb.P(ax - r * s), bb.P(ay - r * s), bb.P(ax + r * s), bb.P(ay + r * s)], outline=0, width=int(bb.P(1.3 * s)))
    hx, hy = cx + 190, cy - 28
    ell(hx, hy, 17, 14)                                                   # head
    ell(hx + 6, hy - 5, 3.2, 3.2, 0)                                      # eye
    d.line(bb.pts([T(hx + 8, hy + 4), T(hx + 17, hy + 4)]), fill=0, width=int(bb.P(2.2 * s)))   # mouth
    extras.append(([T(*q) for q in path[::2]], 1.4))
    for px, py, r in segs[::3]:
        dots.append((T(px, py)[0], T(px, py)[1], 1.8 * s))
    return m, extras, dots


bb.mascot_mask = _worm_mask

# ---- the two-column layout (registered into the shared board at import) -----------------------------------------
COL_X = (40, 962)
ROW_Y = (44, 186, 328, 470)


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
M1 = (470, 112)       # capstan motor
U2 = (600, 262)       # head amp
M2 = (452, 392)       # supply reel motor
HD1 = (410, 520)      # the head
U3 = (820, 258)       # loop counter
Y1 = (880, 340)       # its crystal
L1 = (800, 112)       # print-through coil


def coil(d, x, y, r=26):
    """A little wound ferrite drum: the print-through coil."""
    d.ellipse([bb.P(x - r), bb.P(y - r), bb.P(x + r), bb.P(y + r)], fill=(70, 62, 56), outline=(24, 22, 22), width=bb.PW(1))
    d.ellipse([bb.P(x - r * 0.4), bb.P(y - r * 0.4), bb.P(x + r * 0.4), bb.P(y + r * 0.4)], fill=(16, 16, 18))
    for k in range(24):
        a = math.radians(k * 15)
        c, s = math.cos(a), math.sin(a)
        d.line(bb.pts([(x + c * r * 0.42, y + s * r * 0.42), (x + c * (r + 1.5), y + s * (r + 1.5))]), fill=(196, 112, 52),
               width=bb.PW(2.2))
    for k in (-1, 1):
        bb.leads(d, (x + k * 9, y + r), (x + k * 9, y + r + 14), 2.2)
        bb.solder_joint(d, x + k * 9, y + r + 14, 4)


def parts(d, lyr):
    _ = lyr
    bb.motor(d, M1[0], M1[1], 38, "")
    bb.silk_text(d, (M1[0] - 56, M1[1] - 74), "M1  CAPSTAN", 13)
    bb.dip(d, U2[0], U2[1], 28, 196, 52, ["HEAD AMP", "EQ  NR"], print_size=14)
    bb.silk_text(d, (U2[0] - 98, U2[1] - 70), "U2", 14)
    bb.trimpot(d, 700, 196, 26, 20)
    bb.silk_text(d, (684, 160), "VR2", 13)
    bb.motor(d, M2[0], M2[1], 34, "")
    bb.silk_text(d, (M2[0] - 52, M2[1] - 66), "M2  SUPPLY", 13)
    bb.electrolytic(d, 380, 460, 14, "C3 47u")
    # the head, and the two body contacts that make SLIME
    bb.tape_head(d, HD1[0], HD1[1], 74, 42)
    bb.silk_text(d, (HD1[0] - 40, HD1[1] + 32), "HD1  R/P", 13)
    bb.body_contact(d, HD1[0] + 66, HD1[1] - 4)
    bb.body_contact(d, HD1[0] + 108, HD1[1] - 4)
    # BURROW: coil and film cap off the head amp
    coil(d, L1[0], L1[1])
    bb.silk_text(d, (L1[0] - 12, L1[1] + 52), "L1  PRINT", 13)
    bb.film_box(d, 700, 100, 46, 20, "220n")
    # HATCH: loop counter on its crystal
    bb.dip(d, U3[0], U3[1], 14, 120, 40, ["LOOP CTR", "CD4040"], print_size=13)
    bb.silk_text(d, (U3[0] - 62, U3[1] - 36), "U3", 14)
    bb.crystal(d, Y1[0], Y1[1], "4.000")
    bb.silk_text(d, (Y1[0] - 10, Y1[1] - 32), "Y1", 13)
    bb.ceramic(d, Y1[0] + 50, Y1[1] - 4, 9, "22p")


PRODUCT = "Tapewormz"
TABS = ["TAPE", "BENT"]
ACTIVE = 1
DEMO = {"Slither": (0.45, "45 %"), "Gnaw": (0.7, "70 %"), "Spool": (0.0, "Off"), "Slime": (0.3, "30 %"),
        "Burrow": (0.5, "50 %"), "Hatch": (0.25, "25 %"), "Diet": (0, ""), "Bend": (1, "")}

SPEC = dict(
    mask="bronze",
    title="TAPEWORMZ",
    rev="REV GC-35",
    mascot=("worm", 560, 370, 1.0),
    seed=35,
    top=[
        dict(kind="knob", param="Slither", name="Slither", pad_dx=LPAD, to=(M1[0] - 38, M1[1]),
             path=bb.route_hv(lpad(0), (M1[0] - 38, M1[1]))),
        dict(kind="knob", param="Gnaw", name="Gnaw", pad_dx=LPAD, to=(U2[0] - 98, U2[1] + 8),
             path=bb.route_hv(lpad(1), (U2[0] - 98, U2[1] + 8))),
        dict(kind="knob", param="Spool", name="Spool", pad_dx=LPAD, to=(M2[0] + 34, M2[1]),
             path=bb.route_hv(lpad(2), (M2[0] + 34, M2[1]))),
        dict(kind="knob", param="Slime", name="Slime", pad_dx=LPAD, to=(HD1[0] - 37, HD1[1]),
             path=bb.route_hv(lpad(3), (HD1[0] - 37, HD1[1]))),
    ],
    bottom=[
        dict(kind="knob", param="Burrow", name="Burrow", pad_dx=RPAD, to=(L1[0] + 26, L1[1]),
             path=bb.route_hv(rpad(0), (L1[0] + 26, L1[1]))),
        dict(kind="knob", param="Hatch", name="Hatch", pad_dx=RPAD, to=(U3[0] + 60, U3[1]),
             path=bb.route_hv(rpad(1), (U3[0] + 60, U3[1]))),
        dict(kind="seg", param="Diet", name="Diet", options=["HIGHS", "LOWS", "MIDS"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(M1[0], M1[1] + 38), (M1[0], 176), (560, 176), (560, U2[1] - 26)],           # motor -> head amp
        [(U2[0] + 98, U2[1] - 8), (690, U2[1] - 8), (730, 230), (U3[0] - 60, 230)],    # head amp -> counter
        [(U2[0] + 98, U2[1] + 6), (L1[0] - 26, 150), (L1[0] - 26, L1[1] + 24)],         # head amp -> coil
        [(M2[0], M2[1] + 34), (M2[0], 450), (HD1[0] - 37, 450), (HD1[0] - 37, HD1[1] - 21)],
        [(U3[0], U3[1] + 20), (U3[0], 300), (Y1[0] - 30, 342)],                          # counter <-> crystal
    ],
    parts=parts,
    tape=[(540, 336, 52, 14, 24, 5), (830, 190, 40, 13, -18, 6)],
    wires=[
        ((U2[0] - 60, U2[1] - 26), (U2[0] - 40, 214), (U2[0] + 20, 212), (U2[0] + 40, U2[1] - 26), (240, 200, 40)),        # GNAW
        ((HD1[0] + 66, HD1[1] - 14), (HD1[0] + 80, 462), (HD1[0] + 100, 462), (HD1[0] + 108, HD1[1] - 14), (236, 236, 236)),   # SLIME contacts
        ((U3[0] + 30, U3[1] + 20), (U3[0] + 60, 322), (Y1[0] - 20, 300), (Y1[0] - 10, Y1[1] - 16), (60, 160, 236)),        # HATCH reset
    ],
    leads=[((M2[0] - 34, M2[1] - 4), (360, 470), 180, 0, (220, 40, 40), 50)],
    glue=[(M1[0] - 54, M1[1] + 6, 24, 16)],
    kapton=[(U2[0] + 40, U2[1] - 46, 40, 16, -14, 21)],
    sticker=(900, 560),
    notes=[
        (548, 52, "worm in", 20, -4),
        (548, 74, "the capstan", 19, -4),
        (610, 330, "eat the", 19, 3),
        (610, 352, "highs", 19, 3),
        (330, 372, "slips", 20, -5),
        (520, 546, "dirty heads", 19, 2),
        (712, 138, "ghosts", 20, -3),
        (888, 388, "loop it", 19, -4),
        (800, 550, "flip it", 20, -5),
    ],
    arrows=[[(860, 590), (900, 606), (950, 598)]],
    skulls=[(372, 240, 10)],
    stars=[(346, 410), (930, 330)],
    tag=(740, 584),
    legend=(330, 582),
)
