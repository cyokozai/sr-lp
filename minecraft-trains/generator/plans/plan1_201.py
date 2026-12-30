"""Plan 1: 201-series-like three-car set (Kuha + Moha + Kuha), vermilion body with the black face.

Scale 0.57 m per block. The 201's doors (1.3 m) become 2 blocks and its door pitch (about 4.8 m)
becomes 8, so the four doors sit at x=4, 12, 20, 28 on every car. Between doors: a door-pocket window,
a pillar, a two-cell window, a pillar, a door-pocket window.
"""

from .. import kit
from ..kit import Livery, assemble, cc, chamfer, face_halves, face_layer, face_panel, octants, relief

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
AC_BODY, AC_LOUVER, AC_DARK = "smooth_stone", "light_gray_concrete", "gray_concrete"
FRONT_GLASS = "minecraft:black_stained_glass"
DRIVER_GLASS = "minecraft:gray_stained_glass"

#            0         1         2         3
#            01234567890123456789012345678901234
SIDE_KUHA = ".PdWDDWPWWPWDDWPWWPWDDWPWWPWDDWPWW."
SIDE_MOHA = ".WPWDDWPWWPWDDWPWWPWDDWPWWPWDDWPWW."

N = "west"  # outward normal of the front (x=0); seen from outside z=0 is on the left
OPEN = {"tl": None, "tr": None, "bl": None, "br": None}


def front(liv):
    """201-like face at x=0, one flat plane like the real car. Seen from outside (left = z0):
      y6   the roof's own profile ends at the face
      y5   black band: tail+head lamp units at the outer top; run-number display under the left unit,
           the destination display right of centre; stepped corners under the gutter line
      y3-4 chamfered black corners; the driver's window z1 and the big window z2-z3 (different glass, so
           the game draws the seam between them)
      y1-2 vermilion, flush; y1 carries the side's recessed underframe strip round the front
      y0   coupler and a skirt with slanted ends
    The windows are full tinted glass blocks so the glass is flush with the black panel; a pane would
    sit half a block back and turn the vermilion below into a ledge."""
    x, k, lamp, tail, white = 0, liv.face, liv.lamp, liv.tail, "white_concrete"
    out = kit.lower_front(x, liv)
    out += kit.front_corners(x, (2,), N, liv.body)
    out += [cc("block", (x, 2, z), liv.body) for z in (1, 2, 3)]
    out += kit.front_corners(x, (3, 4), N, k)
    out += [kit.place((x, y, 1), DRIVER_GLASS) for y in (3, 4)]
    out += [kit.place((x, y, z), FRONT_GLASS) for y in (3, 4) for z in (2, 3)]
    out += [relief((x, 5, 1), N, k, front={"tl": None, "tr": None, "br": None}, back={"tl": tail, "tr": lamp, "br": white}),
            relief((x, 5, 2), N, k, front={"br": None}, back={"br": white}),
            relief((x, 5, 3), N, k, front={"tl": None, "tr": None, "bl": None}, back={"tl": lamp, "tr": tail, "bl": white})]
    # y5 corners: black stepped like the chamfer below up to the gutter line, roof colour behind
    for z, south_in in ((0, 1), (4, 0)):
        out.append(octants((x, 5, z), {(1, 0, south_in): k, (1, 0, 1 - south_in): k, (0, 0, south_in): k,
                                       (1, 1, south_in): liv.roof}))
    out += kit.front_skirt(x, liv, N, layers=3)
    out += kit.coupler(x)
    return out


def cab_interior(liv):
    """Dark cab (x1-2) behind the front glass, as the real cab reads through tinted glass. The wall
    behind it has no door: the crew door on the side is the way in."""
    k = "black_concrete"
    out = [face_layer((3, y, z), N, k, 1) for y in (2, 3, 4) for z in (1, 2, 3)]
    out += [cc("block", (x, 1, z), k) for x in (1, 2) for z in (1, 2, 3)]
    out += [face_layer((x, 5, z), "up", k, 2) for x in (1, 2) for z in (1, 2, 3)]
    return out


def ac_unit(x0, x1, liv):
    """AU75-like packaged cooler over the roof crown (y=6, z=1..3): bevelled ends, sloped sides with
    louvre stripes, two recessed condenser fans on top."""
    out = []
    fans = {x0 + 1, x0 + 2, x1 - 2, x1 - 1}
    for x in range(x0, x1 + 1):
        if x in (x0, x1):
            toward = "east" if x == x0 else "west"
            out += [cc("slope", (x, 6, z), AC_BODY, facing=toward, half="bottom") for z in (1, 2, 3)]
            continue
        side = AC_LOUVER if (x - x0) % 2 == 0 else AC_BODY
        out.append(cc("slope_layer", (x, 6, 1), side, facing="south", half="bottom", layers=7))
        out.append(cc("slope_layer", (x, 6, 3), side, facing="north", half="bottom", layers=7))
        if x in fans:
            out.append(octants((x, 6, 2), {(e, 0, s): AC_DARK for e in (0, 1) for s in (0, 1)}))
        else:
            out.append(cc("layer", (x, 6, 2), AC_BODY, facing="up", layers=8))
    return out


def pantograph(x):
    """PS21-like diamond pantograph, lowered, on a raised base over the roof (x-2..x+2):
      y6  base plate above the crown with four white insulators at its corners
      y7  the folded frames as iron bars along the car at z1 and z3, cross members (dark flat panes)
          between them, and the collector shoe across the car at x (dark flat pane)."""
    base, frame = "gray_concrete", "black_concrete"
    out = [cc("layer", (px, 6, z), base, facing="up", layers=5) for px in range(x - 2, x + 3) for z in (1, 2, 3)]
    for px in (x - 2, x + 2):
        for z, s in ((1, 0), (3, 1)):
            out.append(octants((px, 6, z), {(0, 0, 0): base, (1, 0, 0): base, (0, 0, 1): base, (1, 0, 1): base,
                                            (1 if px < x else 0, 1, s): "white_concrete"}))
    out += [kit.place((px, 7, z), "minecraft:iron_bars", east=True, west=True, north=False, south=False)
            for z in (1, 3) for px in (x - 1, x + 1)]
    out += [cc("flat_pane", (px, 7, 2), frame, axis="y") for px in (x - 1, x + 1)]
    out += [cc("flat_pane", (x, 7, z), frame, axis="y") for z in (1, 2, 3)]
    return out


def roof_fittings_kuha():
    """Train-radio aerial and signal flare at the cab end: half-block stubs on the roof."""
    r = LIV.roof
    low = {(e, 0, s): r for e in (0, 1) for s in (0, 1)}
    return [octants((2, 6, 1), {**low, (1, 1, 1): "black_concrete"}),
            octants((3, 6, 3), {**low, (0, 1, 0): "red_concrete"})]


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
        cab_interior(liv),
        kit.bogies(),
        underfloor_kuha(),
        front(liv),
        kit.end_wall(liv),
        kit.coupler(34),
        ac_unit(14, 21, liv),
        roof_fittings_kuha(),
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
        roof_conduit(list(range(1, 3)) + list(range(8, 14))),
        pantograph(5),
        kit.coupler(0), kit.coupler(34),
    )


def build(car):
    if car == "car2":
        return moha()
    lead = kuha()
    return kit.turn(lead) if car == "car3" else lead
