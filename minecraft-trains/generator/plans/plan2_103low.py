"""Plan 2 "若草の三枚窓": a 103-series low-cab set in uguisu green (Kumoha 102 + Moha 103 + Kuha 103).

The face is what tells a low-cab 103 apart: a flat, non-gangway end with three windows, the middle
one wider, a single headlight in a housing at the top centre where the face rounds into the roof, and
small tail lamps low on the left and right. The cars are non-air-conditioned, so the roof carries a
row of globe ventilators, and only the Moha (the M car of the MM' pair) carries the PS16 pantograph.
"""

from .. import kit
from ..kit import Livery, assemble, cc, face_layer, octants, place, relief

PLAN = {
    "id": "plan2_103low",
    "title": "若草の三枚窓",
    "base": "国鉄103系 低運転台（川越線 3000 番台の組み方）",
    "concept": "ウグイス一色の低運転台。中央が広い三枚窓、屋根の前端に白熱灯 1 灯のおでこ、"
               "窓下の左右に尾灯。非冷房のグローブ形通風器の列、パンタはモハだけ。",
    "formation": ["クモハ102", "モハ103", "クハ103"],
}

LIV = Livery(body="lime_concrete", roof="light_gray_concrete", underframe="gray_concrete",
             equipment="black_concrete", seat="create:blue_seat",
             glass="minecraft:light_gray_stained_glass_pane", door_header="lime_concrete")

POCKET_GLASS = "minecraft:gray_stained_glass_pane"  # door-pocket windows read darker: the leaf is behind
FRONT_GLASS = "minecraft:black_stained_glass_pane"

# 103 side, scaled by 0.57: between two doors a door-pocket window (T), a two-pane window, a pillar,
# a two-pane window and another door-pocket window. Door pitch 9 blocks (5.1 m; the real car is
# about 4.8 m). The cab car has the crew door (d) behind the face; the middle car a small end window.
#          0         1         2         3
#          01234567890123456789012345678901234
SIDE_CAB = ".dTDDTWWPWWTDDTWWPWWTDDTWWPWWTDDTW."
SIDE_MID = ".WTDDTWWPWWTDDTWWPWWTDDTWWPWWTDDTW."

VENTS_CAB = (4, 8, 11, 15, 19, 23, 26, 30)
VENTS_MID = (3, 13, 16, 19, 22, 25, 28, 31)
PANTO_X = 8


def sides(pattern, liv):
    """Kit side walls with the door-pocket windows glazed darker than the passenger windows."""
    plain = pattern.replace("T", "W")
    out = kit.side_wall(plain, "north", liv) + kit.side_wall(plain, "south", liv)
    pockets = [kit.pane((x, y, z), POCKET_GLASS, "x") for x, c in enumerate(pattern) if c == "T"
               for y in (3, 4) for z in (0, 4)]
    return assemble(out, pockets)


def front(liv):
    """Low-cab 103 face at x=0 (outward normal west; seen from outside, +z is on the right).
      y=5-6 forehead raked back into the roof; the headlight housing stays flush at z=2
      y=3-4 three windows, the middle one the widest; chamfered corners
      y=2   plain face with the tail lamps recessed in the outer bottom quarters
      y=1   skirt like the sides, the coupler and two brake hoses below"""
    x, n, b = 0, "west", liv.body
    out = kit.lower_front(x, liv)
    out += [place((x, 0, z), "minecraft:chain", axis="y") for z in (1, 3)]
    out += kit.front_corners(x, (2, 3, 4), n, b)
    out += [relief((x, 2, 1), n, b, front={"bl": None}, back={"bl": liv.tail}),
            cc("block", (x, 2, 2), b),
            relief((x, 2, 3), n, b, front={"br": None}, back={"br": liv.tail})]
    for y in (3, 4):
        # The side panes end at their post and turn back (east arm), leaving a sealed slot to the
        # middle pane; a half-block pillar behind each slot reads as the mullion, so the middle
        # window (1 block) is wider than the side ones (9/16).
        out += [place((x, y, 1), FRONT_GLASS, north=True, south=False, east=True, west=False),
                place((x, y, 2), FRONT_GLASS, north=True, south=True, east=False, west=False),
                place((x, y, 3), FRONT_GLASS, north=False, south=True, east=True, west=False)]
        out += [half_column((x + 1, y, 1), n, "right", b), half_column((x + 1, y, 3), n, "left", b)]
    # forehead: the face rounds back into the roof (top half of y=5 set back 2/8, then a low slope in
    # the roof colour at y=6); the single headlight sits in a body-coloured hump on the roof edge
    out += [kit.face_halves((x, 5, z), n, b, b, top_depth=6) for z in (1, 2, 3)]
    for z, inner in ((0, 1), (4, 0)):
        out.append(octants((x, 5, z), {(0, 0, inner): b, (1, 0, inner): b, (1, 0, 1 - inner): b}))
    out += [cc("slope_layer", (x, 6, z), liv.roof, facing="east", half="bottom", layers=2) for z in (1, 3)]
    out.append(octants((x, 6, 2), {(0, 0, 0): liv.lamp, (0, 0, 1): liv.lamp, (1, 0, 0): b, (1, 0, 1): b,
                                    (1, 1, 0): b, (1, 1, 1): b}))
    # destination roll behind the top of the middle window
    out.append(kit.multi("byte_panel", (x + 1, 4, 2), {"top_left": "white_concrete", "top_right": "white_concrete"},
                         facing=n, top_left=True, top_right=True, bottom_left=False, bottom_right=False))
    return out


def half_column(pos, normal, which, material):
    """Left or right half (seen from outside the face with `normal`) of a cell, full depth."""
    lp, rp = kit._side_parts(normal)
    part = lp if which == "left" else rp
    other = rp if which == "left" else lp
    return kit.multi("vertical_half_layer", pos, {part: material}, facing=kit.OPPOSITE[normal],
                     **{part: 8, other: 0})


def cab_partition(liv, x=2, material="gray_concrete"):
    """Wall behind the driver at the east face of x=2, over the driver's seat at z=3."""
    out = [face_layer((x, y, 1), "east", material, 1) for y in (2, 3, 4)]
    out += [face_layer((x, y, 3), "east", material, 1) for y in (3, 4)]
    out += [place((x, 2, 2), liv.door, facing="east", half="lower", hinge="left"),
            place((x, 3, 2), liv.door, facing="east", half="upper", hinge="left"),
            face_layer((x, 4, 2), "east", material, 1)]
    return out


def floor(liv, x0=1, x1=kit.LENGTH - 2):
    """Floor as copycat slabs: grey linoleum over the dark underframe (seen through the doors)."""
    return [kit.multi("slab", (x, 1, z), {"top": liv.floor, "bottom": liv.underframe}, axis="y", type="double")
            for x in range(x0, x1 + 1) for z in (1, 2, 3)]


def conduit(x0, x1, z=3, material="gray_concrete"):
    """Roof cable conduit from the pantograph to the car end: the roof slope one layer higher."""
    face = "north" if z == 3 else "south"
    return [cc("slope_layer", (x, 6, z), material, facing=face, half="bottom", layers=3) for x in range(x0, x1 + 1)]


def vents(xs, material="light_gray_concrete"):
    return [p for x in xs for p in kit.ventilator(x, material=material)]


def underfloor_kumoha(liv):
    """M' car: motor-generator and air compressor, battery box, the main air reservoir."""
    g, k = "light_gray_concrete", liv.equipment
    return kit.underfloor([
        (9, 12, 1, 6, g), (13, 14, 1, 4, k), (16, 19, 1, 7, k), (21, 24, 1, 5, g),
        (9, 10, 3, 4, k), (11, 15, 3, 6, g), (17, 18, 3, 4, liv.underframe), (19, 24, 3, 6, k),
        (9, 25, 2, 3, liv.underframe),
    ]) + [cc("beam", (x, 0, 3), g, axis="x") for x in (25,)]


def underfloor_moha(liv):
    """M car: the main controller and the resistor grids (louvred, alternating depth)."""
    g, k = "light_gray_concrete", liv.equipment
    grid = [(x, x, 3, 7 if x % 2 else 5, g) for x in range(15, 26)]
    return kit.underfloor([
        (9, 14, 1, 7, k), (16, 18, 1, 5, g), (20, 24, 1, 6, k),
        (9, 12, 3, 5, liv.underframe), (13, 14, 3, 3, k),
        (9, 25, 2, 3, liv.underframe),
    ] + grid)


def underfloor_kuha(liv):
    """Trailer: air reservoirs (beams), a small box and the battery."""
    g, k = "light_gray_concrete", liv.equipment
    tanks = [cc("beam", (x, 0, z), g, axis="x") for x in range(10, 15) for z in (1,)]
    tanks += [cc("beam", (x, 0, 3), g, axis="x") for x in range(18, 23)]
    return tanks + kit.underfloor([
        (16, 18, 1, 5, k), (20, 24, 1, 4, liv.underframe),
        (9, 12, 3, 4, k), (14, 16, 3, 6, liv.underframe), (24, 25, 3, 5, k),
        (9, 25, 2, 2, liv.underframe),
    ])


POLES = [(x, z) for x in (5, 11, 14, 20, 23, 29) for z in (1, 3)]


def lead_car(liv, underfloor):
    return assemble(
        sides(SIDE_CAB, liv),
        kit.roof(liv, 1),
        kit.ceiling(liv),
        floor(liv),
        kit.seats(SIDE_CAB.replace("T", "W"), liv),
        kit.poles(POLES),
        kit.cab(),
        cab_partition(liv),
        kit.bogies(),
        underfloor,
        front(liv),
        kit.end_wall(liv),
        kit.coupler(kit.LENGTH - 1, normal="east"),
        vents(VENTS_CAB),
    )


def middle_car(liv):
    return assemble(
        sides(SIDE_MID, liv),
        kit.roof(liv),
        kit.ceiling(liv),
        floor(liv),
        kit.seats(SIDE_MID.replace("T", "W"), liv),
        kit.poles(POLES),
        kit.bogies(),
        underfloor_moha(liv),
        kit.end_wall(liv, x=0, normal="west"),
        kit.end_wall(liv),
        kit.coupler(0),
        kit.coupler(kit.LENGTH - 1, normal="east"),
        vents(VENTS_MID),
        kit.panto_base(PANTO_X - 1, PANTO_X + 1),
        kit.pantograph(PANTO_X),
        conduit(PANTO_X + 2, kit.LENGTH - 2),
    )


def build(car):
    liv = LIV
    if car == "car1":
        return lead_car(liv, underfloor_kumoha(liv))
    if car == "car2":
        return middle_car(liv)
    if car == "car3":
        return kit.turn(lead_car(liv, underfloor_kuha(liv)))
    raise ValueError(car)
