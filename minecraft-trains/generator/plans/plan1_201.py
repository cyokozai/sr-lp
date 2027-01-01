"""Plan 1: 201-series-like three-car set (Kuha + Moha + Kuha), vermilion body with the black face.

Scale 0.57 m per block. The 201's doors (1.3 m) become 2 blocks and its door pitch (about 4.8 m)
becomes 8, so the four doors sit at x=4, 12, 20, 28 on every car. Between doors: a door-pocket window,
a pillar, a two-cell window, a pillar, a door-pocket window.
"""

from .. import kit
from ..kit import Livery, assemble, cc, face_halves, face_layer, octants

PLAN = {
    "id": "plan1_201",
    "title": "案1 朱色の快速（201系風）",
    "base": "国鉄201系（クハ201＋モハ201＋クハ201）",
    "concept": "左右非対称のブラックフェイスと朱色の単色。上部 2 灯、左に運行番号・右に行先の表示器、"
               "屋根に集中式冷房、モハに菱形パンタ。",
    "formation": ["クハ201", "モハ201", "クハ201"],
}

LIV = Livery(body="orange_concrete", face="black_concrete", roof="light_gray_concrete",
             underframe="gray_concrete", seat="create:green_seat",
             door_header="orange_concrete")
AC_BODY = "smooth_stone"
FRONT_GLASS = "minecraft:black_stained_glass"
DRIVER_GLASS = "minecraft:gray_stained_glass"

#            0         1         2         3
#            01234567890123456789012345678901234
SIDE_KUHA = ".PdWDDWPWWPWDDWPWWPWDDWPWWPWDDWPWW."
SIDE_MOHA = ".WPWDDWPWWPWDDWPWWPWDDWPWWPWDDWPWW."

N = "west"  # outward normal of the front (x=0); seen from outside z=0 is on the left
OPEN = {"tl": None, "tr": None, "bl": None, "br": None}


def front(liv):
    """201-like face at x=0: one flat plane from the skirt line to the roof, like the real car.
    Seen from outside (left = z0):
      y3-5 one black surface: a black panel under the windows (y3), so no vermilion sill shows through
           the glass; the driver's window z1 and the big window z2-z3 at y4 (tinted glass, black
           behind it so the glass reads as part of the panel); at the top the two head lamps over the
           window corners, the run-number display under the left lamp and the destination display
           right of centre, each set 1/8 into the panel
      y1-2 vermilion, flush with the black above
      y1-4 one chamfer at each corner, vermilion under the black; at y5 it steps in half blocks under the roof
      y0   a thin half-height skirt either side of a coupler hanging from the body"""
    x, k, lamp, white = 0, liv.face, liv.lamp, "white_concrete"
    out = [cc("block", (x, y, z), liv.body) for y in (1, 2) for z in (1, 2, 3)]
    out += kit.front_corners(x, (1, 2), N, liv.body)
    out += kit.front_corners(x, (3, 4), N, k)
    for z, o in ((0, 0), (4, 1)):  # top corner: the chamfer stepped in half blocks, roof over it
        i = 1 - o
        out.append(octants((x, 5, z), {(0, 0, i): k, (1, 0, i): k, (1, 0, o): k,
                                       (0, 1, i): liv.roof, (1, 1, i): liv.roof}))
    out += [cc("block", (x, 3, z), k) for z in (1, 2, 3)]
    out.append(kit.place((x, 4, 1), DRIVER_GLASS))
    out += [kit.place((x, 4, z), FRONT_GLASS) for z in (2, 3)]
    out += [face_layer((x + 1, 4, z), N, k, 1) for z in (1, 2, 3)]
    out += [face_halves((x, 5, 1), N, lamp, "gray_concrete", 7, 7),
            face_halves((x, 5, 2), N, k, white, 8, 7),
            face_halves((x, 5, 3), N, lamp, white, 7, 7)]
    out += [skirt_plate((x, 0, z), liv.underframe) for z in (1, 3)]
    out += coupler(x, depth=1)
    return out


def coupler(x, depth=2):
    """Coupler hanging from the underside of the body: the top half of (x, 0, 2), the outer `depth`
    half blocks of it (1 = only the half under the cab front, 2 = the whole cell), so it touches the
    body face to face instead of floating at mid height."""
    halves = (0,) if depth == 1 else (0, 1)
    return [octants((x, 0, 2), {(e, 1, s): "gray_concrete" for e in halves for s in (0, 1)})]


def skirt_plate(pos, material):
    """3/16-thick plate on the upper half of the front face of the cell, hanging from the body."""
    return kit.oriented("copycats:copycat_half_panel", pos, material,
                        solid=[(0, 4, 0), (0, 7, 0), (0, 4, 7), (0, 7, 7)], empty=[(0, 0, 0), (3, 5, 3)])


def ac_unit(x0, x1, liv):
    """AU75-like packaged cooler over the roof crown (y=6, z=1..3): one flat box in one colour, its
    long sides sloped down to the roof and both ends bevelled."""
    out = []
    for x in range(x0, x1 + 1):
        if x in (x0, x1):
            toward = "east" if x == x0 else "west"
            out += [cc("slope", (x, 6, z), AC_BODY, facing=toward, half="bottom") for z in (1, 2, 3)]
            continue
        out.append(cc("slope_layer", (x, 6, 1), AC_BODY, facing="south", half="bottom", layers=7))
        out.append(cc("layer", (x, 6, 2), AC_BODY, facing="up", layers=8))
        out.append(cc("slope_layer", (x, 6, 3), AC_BODY, facing="north", half="bottom", layers=7))
    return out


PANTO_HALF = 3  # the base runs from x-3 to x+3: seven blocks, about 4 m, the length of a folded PS21


def panto_plan(cx, cz):
    """Top half of base cell (cx along the car from its west end, cz 0..2 across) per 1/2-block quarter
    (east, south): "frame" on the outline of a diamond whose points sit on the centre line at both ends,
    "web" inside it, "insulator" in the four outer corners, None elsewhere."""
    n = 2 * PANTO_HALF + 1  # base length in blocks
    out = {}
    for e in (0, 1):
        for s in (0, 1):
            u, v = 2 * cx + e, 2 * cz + s
            d = abs(u + 0.5 - n) / n + abs(v + 0.5 - 3) / 3
            if u in (0, 2 * n - 1) and v in (0, 5):
                out[(e, s)] = "insulator"
            elif 0.7 < d <= 1:
                out[(e, s)] = "frame"
            elif d <= 0.7:
                out[(e, s)] = "web"
            else:
                out[(e, s)] = None
    return out


def pantograph(x):
    """PS21-like diamond pantograph, lowered, seen mostly from above (x-3..x+3, z1..3):
      y6  bottom half: a dark base plate at the crown. Top half, in 1/2 blocks (panto_plan): the folded
          upper and lower frames as a raised diamond, its outline in bright metal and the folded
          lattice inside it in grey, and four white insulators in the corners
      y7  the collector shoe across the car at x, a thin plate lying on the diamond"""
    base, frame, web, insulator = "gray_concrete", "iron_block", "light_gray_concrete", "white_concrete"
    tops = {"frame": frame, "web": web, "insulator": insulator}
    out = []
    for cx in range(2 * PANTO_HALF + 1):
        for cz in range(3):
            parts = {(e, 0, s): base for e in (0, 1) for s in (0, 1)}
            parts.update({(e, 1, s): tops[t] for (e, s), t in panto_plan(cx, cz).items() if t})
            out.append(octants((x - PANTO_HALF + cx, 6, 1 + cz), parts))
    out += [kit.place((x, 7, z), "minecraft:iron_trapdoor", facing="north", half="bottom", open=False)
            for z in (1, 2, 3)]
    return out


def underfloor_kuha():
    g, d = "light_gray_concrete", "gray_concrete"
    out = kit.underfloor([
        (9, 11, 1, 6, d), (12, 14, 1, 7, g), (16, 18, 1, 5, d), (20, 23, 1, 6, g),
        (9, 10, 3, 5, g), (11, 15, 3, 7, d), (17, 20, 3, 6, g), (21, 25, 3, 5, d),
        (9, 25, 2, 3, d),
    ])
    out += [cc("beam", (x, 0, 1), g, axis="x") for x in (24, 25)]
    return out


def roof_conduit(xs):
    """Cable conduit from the pantograph along the roof crown, raised 1/4 block above it."""
    return [cc("layer", (x, 6, 2), "black_concrete", facing="up", layers=6) for x in xs]


def underfloor_moha():
    g, d = "light_gray_concrete", "gray_concrete"
    tanks = [cc("beam", (x, 0, 3), g, axis="x") for x in (24, 25)]
    return tanks + kit.underfloor([
        (9, 14, 1, 7, d), (15, 17, 1, 6, g), (18, 24, 1, 7, d),
        (9, 12, 3, 6, g), (13, 19, 3, 7, d), (20, 23, 3, 6, g),
        (9, 25, 2, 4, d),
    ])


def poles():
    return kit.poles([(x, z) for x in (7, 11, 15, 19, 23, 27) for z in (1, 3)])


def kuha():
    liv = LIV
    return assemble(
        kit.side_wall(SIDE_KUHA, "north", liv),
        kit.side_wall(SIDE_KUHA, "south", liv),
        kit.roof(liv),
        kit.ceiling(liv),
        kit.floor(liv),
        kit.seats(SIDE_KUHA, liv),
        poles(),
        kit.cab(),
        kit.bogies(),
        underfloor_kuha(),
        front(liv),
        kit.end_wall(liv),
        coupler(34),
        ac_unit(14, 21, liv),
    )


def moha():
    liv = LIV
    return assemble(
        kit.side_wall(SIDE_MOHA, "north", liv),
        kit.side_wall(SIDE_MOHA, "south", liv),
        kit.roof(liv),
        kit.ceiling(liv, 1, 33),
        kit.floor(liv, 1, 33),
        kit.seats(SIDE_MOHA, liv),
        poles(),
        kit.bogies(),
        underfloor_moha(),
        kit.end_wall(liv, x=0, normal="west"),
        kit.end_wall(liv),
        ac_unit(14, 21, liv),
        roof_conduit([1] + list(range(9, 14))),
        pantograph(5),
        coupler(0), coupler(34),
    )


def build(car):
    if car == "car2":
        return moha()
    lead = kuha()
    return kit.turn(lead) if car == "car3" else lead
