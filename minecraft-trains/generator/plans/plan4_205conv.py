"""Plan 4 "改造顔の銀": a 205-series set whose cab cars were converted from middle cars.

The converted face is one large dark curved windscreen with the head and tail lights inside its top
corners and the LED destination display at its top centre, set in a rounded FRP mask. The body is
unpainted stainless with a blue band under the windows and a yellow band over them (the band colours
are a proposal; the real Tsurumi-line colours were not found). Formation クハ + モハ + クモハ (2M1T,
as the 1100 sets); the single-arm pantograph sits on the クモハ.
"""

from .. import kit
from ..kit import Livery, assemble, cc, face_halves, face_layer, octants, relief

PLAN = {
    "id": "plan4_205conv",
    "title": "案4 改造顔の銀（205系 先頭車化改造車風）",
    "base": "国鉄205系 先頭車化改造車（1100 番台の 3 両編成）",
    "concept": "中間車に後から付けた運転台。1 枚の大きな黒い曲面ガラスの中に灯具と LED の行先表示、"
               "FRP の丸い縁取り。ステンレスの車体に窓下の青と窓上の黄の帯。",
    "formation": ["クハ204", "モハ204", "クモハ205"],
}

FRP = "white_concrete"          # the moulded front mask
GLASS_DARK = "black_concrete"   # the windscreen: one dark sheet with the lamps, as the real tinted screen
LED = "orange_concrete"

LIV = Livery(body="iron_block", roof="smooth_stone", band_lo="light_blue_concrete", band_hi="yellow_concrete",
             underframe="gray_concrete", door_header="iron_block", seat="create:light_blue_seat")

# 20 m at 0.57 m a block is 35 blocks. Four 1.3 m doors (2 blocks) at 4.8 m pitch leave 7 blocks between
# doors: two one-piece drop windows (2 blocks each) with pillars; no door-pocket windows on the 205.
BAY = "PWWPWWP"
SIDE_MID = "." + "WP" + "DD" + BAY + "DD" + BAY + "DD" + BAY + "DD" + "PW" + "."
SIDE_CAB = "." + "dP" + SIDE_MID[3:]


def front(liv):
    """Converted face at x=0 (outward normal west; seen from outside, z=0 is on the left).
      y=6  roof brow sloping down to the face
      y=3-5 one flush dark sheet: the windscreen, with the head and tail lights in its top corners and
           the LED display at its top centre inlaid in the same plane; 45-degree dark corners wrap it
           onto the sides
      y=2  FRP mask with the blue band in its top half, flush with the sheet, stepped round corners
      y=1  FRP mask over the recessed underframe strip
      y=0  a half-block skirt slab under the floor, the coupler in the middle on a hanger"""
    x, n = 0, "west"
    k = GLASS_DARK
    # y=0: a half-block skirt slab under the face, full depth so it meets the recessed underframe above it
    out = [octants((x, 0, z), {(a, 1, c): liv.underframe for a in (0, 1) for c in (0, 1)}) for z in (1, 3)]
    out += kit.lower_front(x, Livery(body=FRP, underframe=liv.underframe))
    out.append(cc("layer", (x + 1, 0, 2), "gray_concrete", facing="down", layers=3))  # coupler hanger
    out += [face_halves((x, 2, z), n, liv.band_lo, FRP) for z in (1, 2, 3)]
    # y=1 corners: FRP in the top half (front-outer octant cut, like the chamfer above), the recessed
    # underframe strip below, so the corner ends at the sides' skirt line instead of standing as a leg
    for z, south in ((0, 0), (4, 1)):
        inner = 1 - south
        out.append(octants((x, 1, z), {(1, 1, south): FRP, (0, 1, inner): FRP, (1, 1, inner): FRP,
                                       (1, 0, inner): liv.underframe}))
    for z, south in ((0, 0), (4, 1)):
        inner = 1 - south
        out.append(octants((x, 2, z), {(1, 1, south): liv.band_lo, (1, 0, south): FRP,
                                       (0, 1, inner): liv.band_lo, (0, 0, inner): FRP,
                                       (1, 1, inner): liv.band_lo, (1, 0, inner): FRP}))
    out += [corner((x, y, z), k) for y in (3, 4) for z in (0, 4)]
    # y=5 corners: the dark sheet ends in the inner half under the roof, so the corner steps in above
    # the chamfer instead of standing out as a cube on the side
    for z in (0, 4):
        inner = 1 if z == 0 else 0
        out.append(octants((x, 5, z), {(0, 0, inner): k, (1, 0, inner): k,
                                       (0, 1, inner): liv.roof, (1, 1, inner): liv.roof}))
    out += [face_layer((x, y, z), n, k, 2) for y in (3, 4) for z in (1, 2, 3)]
    out += [relief((x, 5, 1), n, k, front={"tl": liv.lamp, "tr": liv.tail}),
            relief((x, 5, 2), n, k, front={"tl": LED, "tr": LED}),
            relief((x, 5, 3), n, k, front={"tl": liv.tail, "tr": liv.lamp})]
    out += [cc("slope_layer", (x, 6, z), liv.roof, facing="east", half="bottom", layers=2) for z in (1, 2, 3)]
    return out


def corner(pos, material):
    """45-degree front corner at x=0 for z=0 or z=4, with its full faces against the face cell next
    to it and against the side behind it. kit.chamfer() picks the same state for both sides and leaves
    the z=4 corner open toward z=3, so the voxels are pinned down here."""
    x, y, z = pos
    edge, far = (7, 1) if z == 0 else (0, 6)
    return kit.oriented("copycats:copycat_vertical_slope", pos, material,
                        solid=[(7, 3, edge), (1, 3, edge), (7, 3, far)], empty=[(0, 3, 7 - edge)])


def eaves(liv, x0=1, x1=33):
    """y=5 over the side windows: a thin yellow band (2/8 tall) on the side face, the roof behind it.
    Replaces kit.roof's half-block letterboard, which read as a thick ledge."""
    out = []
    for z in (0, 4):
        outer, inner = ("negative_layers", "positive_layers") if z == 0 else ("positive_layers", "negative_layers")
        out += [kit.multi("half_layer", (x, 5, z), {outer: liv.band_hi, inner: liv.roof}, axis="z", half="bottom",
                          **{outer: 2, inner: 8}) for x in range(x0, x1 + 1)]
    return out


def ps33(x, frame="light_gray_concrete", arm="gray_concrete"):
    """Lowered single-arm pantograph (PS33-like), hinge at x, knee at x+3, low on the roof.
    y=6: base frame plates across the roof at x and x+3, the folded arms along the centre rising from
         the hinge to the knee (slope layers), arrester posts in front of the hinge.
    y=7: the collector head across the car at x+2 as iron trapdoors in the bottom of the cell, resting
         just above the arms (about 0.3 m over the roof crown)."""
    out = [cc("layer", (bx, 6, z), frame, facing="up", layers=5) for bx in (x, x + 3) for z in (1, 3)]
    out += [cc("layer", (x, 6, 2), arm, facing="up", layers=6),
            cc("slope_layer", (x + 1, 6, 2), arm, facing="east", half="bottom", layers=7),
            cc("layer", (x + 2, 6, 2), arm, facing="up", layers=8),
            cc("slope_layer", (x + 3, 6, 2), arm, facing="west", half="bottom", layers=7)]
    out += [kit.place((x - 1, 6, z), "minecraft:end_rod", facing="up") for z in (1, 3)]
    out += [kit.place((x + 2, 7, z), "minecraft:iron_trapdoor", facing="north", half="bottom", open=False)
            for z in (1, 2, 3)]
    return out


G, K, L = "gray_concrete", "black_concrete", "light_gray_concrete"

# Underfloor equipment, one row per piece: (kind, x0, x1, z, ...). Kinds:
#   box     depth in 1/8 block below the floor, material         (kit.underfloor)
#   step    a box whose outer half hangs `outer` deep and inner half `inner` deep (copycat_half_layer)
#   grille  resistor or cooling-fin grille: copycat fences joined along the track
#   tank    air tank: copycat beams along the track
UNDER = {
    "car1": [("step", 9, 12, 1, 4, 6, L, G), ("step", 9, 11, 3, 5, 6, G, K), ("tank", 14, 17, 1),
             ("box", 15, 18, 3, 6, G), ("step", 20, 24, 1, 5, 6, G, K), ("tank", 21, 23, 3), ("box", 8, 25, 2, 2, G)],
    "car2": [("step", 8, 12, 1, 6, 7, G, K), ("grille", 8, 10, 3, G), ("box", 11, 12, 3, 7, K),
             ("step", 14, 18, 3, 5, 6, L, G), ("tank", 14, 18, 1), ("step", 20, 25, 1, 6, 7, G, K),
             ("box", 21, 25, 3, 5, G), ("box", 8, 25, 2, 2, G)],
    "car3": [("step", 8, 12, 1, 6, 7, G, K), ("grille", 8, 12, 3, G), ("step", 14, 19, 1, 6, 7, L, G),
             ("box", 14, 16, 3, 6, K), ("tank", 17, 19, 3), ("grille", 21, 25, 1, G), ("step", 21, 25, 3, 5, 6, G, K),
             ("box", 8, 25, 2, 3, G)],
}


def underfloor(rows):
    out = []
    for kind, x0, x1, z, *rest in rows:
        xs = range(x0, x1 + 1)
        if kind == "box":
            out += kit.underfloor([(x0, x1, z, *rest)])
        elif kind == "step":
            outer_d, inner_d, outer_m, inner_m = rest
            kit.underfloor([(x0, x1, z, 1, G)])  # only for its bogey clearance check
            o, i = ("negative_layers", "positive_layers") if z < 2 else ("positive_layers", "negative_layers")
            out += [kit.multi("half_layer", (x, 0, z), {o: outer_m, i: inner_m}, axis="z", half="top",
                              **{o: outer_d, i: inner_d}) for x in xs]
        elif kind == "grille":
            out += [cc("fence", (x, 0, z), rest[0], east=x < x1, west=x > x0, north=False, south=False) for x in xs]
        elif kind == "tank":
            mid = (x0 + x1) // 2   # the middle cell is a strap hung from the floor, the rest are the tank
            out += [cc("layer", (x, 0, z), L, facing="down", layers=4) if x == mid
                    else cc("beam", (x, 0, z), L, axis="x") for x in xs]
    return out


def car_end(liv, x=34, normal="east"):
    """Gangway end (kit.end_wall) with the coupler and the jumper and air hose heads hanging under the
    end beam on both sides of it. The coupler stub hangs from a short strap one cell inside, and the
    jumper boxes are half a block deep so they meet the underframe above."""
    east = 1 if normal == "east" else 0
    inside = x - 1 if normal == "east" else x + 1
    out = kit.end_wall(liv, x=x, normal=normal) + kit.coupler(x, normal=normal)
    out.append(cc("layer", (inside, 0, 2), "gray_concrete", facing="down", layers=3))
    out += [octants((x, 0, z), {(east, 1, 0): "black_concrete", (east, 1, 1): "black_concrete",
                                (1 - east, 1, 0): "black_concrete", (1 - east, 1, 1): "black_concrete",
                                (east, 0, 1 - z // 3): "gray_concrete"}) for z in (1, 3)]
    return out


def body(pattern, liv):
    return [kit.side_wall(pattern, "north", liv), kit.side_wall(pattern, "south", liv),
            kit.roof(liv), eaves(liv), kit.ceiling(liv), kit.floor(liv), kit.seats(pattern, liv),
            kit.poles([(x, z) for x in (2, 5, 11, 14, 20, 23, 29, 32) for z in (1, 3)]), kit.bogies()]


def cab_car(car, liv):
    groups = body(SIDE_CAB, liv)
    groups += [kit.cab(), kit.cab_partition(liv, x=2, material="black_concrete"), underfloor(UNDER[car]), front(liv),
               car_end(liv), kit.ac_unit(14, 20)]
    if car == "car3":
        groups += [ps33(6)]
    return assemble(*groups)


def middle_car(car, liv):
    groups = body(SIDE_MID, liv)
    groups += [underfloor(UNDER[car]), car_end(liv), car_end(liv, x=0, normal="west"),
               kit.ac_unit(14, 20)]
    return assemble(*groups)


def build(car):
    if car == "car1":
        return cab_car(car, LIV)
    if car == "car2":
        return middle_car(car, LIV)
    return kit.turn(cab_car(car, LIV))
