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


FACE = 4  # the face plane, in 1/8 behind x=0: level with the middle of the front glass panes


def front(liv):
    """Low-cab 103 face at x=0 (outward normal west; seen from outside, +z is on the right). Every row
    sits on one plane FACE/8 behind the cell front, the plane of the front glass, so the panel under the
    windows and the forehead read as one flat face with the glass set in it.
      y=5   forehead: the top half rounds back 1/8; the headlight is a lamp in the middle, 1/8 proud
      y=3-4 three windows as one band of glass, two thin mullions just behind it
      y=2   plain face with the tail lamps in the outer bottom quarters
      y=1   face over the recessed underframe strip; coupler and brake hoses below"""
    x, n, b = 0, "west", liv.body
    out = [kit.face_halves((x, 1, z), n, b, liv.underframe, FACE, FACE - 2) for z in (1, 2, 3)]
    out += coupler(x)
    out += [stepped_corner((x, y, z), b) for y in (1, 2, 3, 4) for z in (0, 4)]
    out += [relief((x, 2, 1), n, b, front=OPEN, back={"tl": b, "tr": b, "bl": liv.tail, "br": b}),
            relief((x, 2, 2), n, b, front=OPEN, back={q: b for q in OPEN}),
            relief((x, 2, 3), n, b, front=OPEN, back={"tl": b, "tr": b, "bl": b, "br": liv.tail})]
    for y in (3, 4):
        out += [kit.pane((x, y, z), FRONT_GLASS, "z") for z in (1, 2, 3)]
        out += [mullion((x + 1, y, 1), "south", b), mullion((x + 1, y, 3), "north", b)]
    out += [kit.face_halves((x, 5, z), n, b, b, FACE - 1, FACE) for z in (1, 3)]
    out.append(kit.face_halves((x, 5, 2), n, liv.lamp, b, FACE + 1, FACE))
    for z, inner in ((0, 1), (4, 0)):  # eaves step (letterboard, roof) set back with the face
        out.append(octants((x, 5, z), {(1, 0, inner): b, (1, 0, 1 - inner): b, (1, 1, inner): liv.roof}))
    # the roof ends at x=1 and the forehead rounds up into it: a full-depth roof cell at x=0 would
    # overhang the face by half a block like a visor
    # destination roll behind the top of the middle window
    out.append(kit.multi("byte_panel", (x + 1, 4, 2), {"top_left": "white_concrete", "top_right": "white_concrete"},
                         facing=n, top_left=True, top_right=True, bottom_left=False, bottom_right=False))
    return out


OPEN = {"tl": None, "tr": None, "bl": None, "br": None}


def stepped_corner(pos, material):
    """Front corner (z=0 or z=4) rounded by a half-block step: only the back quarter on the inner side,
    so the face plane runs into it and the side wall turns in half a block at the front."""
    inner = 1 if pos[2] == 0 else 0
    return octants(pos, {(1, 0, inner): material, (1, 1, inner): material})


def mullion(pos, toward, material, layers=2):
    """Thin window post: a copycat_vertical_slice, a square column `layers`/8 thick standing in the
    front corner of the cell on the `toward` side, just behind the glass."""
    edge = 7 if toward == "south" else 0
    step = -layers if toward == "south" else layers
    return kit.oriented("copycats:copycat_vertical_slice", pos, kit.mat(material), layers=str(layers),
                        solid=[(0, 0, edge), (0, 7, edge)], empty=[(0, 0, edge + step), (layers, 0, edge)])


def coupler(x, material="gray_concrete", box="black_concrete"):
    """Coupler at the car end x (0 or LENGTH-1): kit's beam head, held by a draft-gear box hung from the
    floor in the next cell inward, so the head runs back under the body instead of hanging in the air."""
    inward = 1 if x == 0 else -1
    return [cc("beam", (x, 0, 2), material, axis="x"),
            cc("layer", (x + inward, 0, 2), box, facing="down", layers=6)]


# PS16 diamond seen from the side, one row per y from y=7 up (x offset -2..+2 from PANTO_X). Each
# frame cell is an iron-bars lattice; the rows join face to face, so the stepped rhombus is one piece.
DIAMOND = {7: ".###.", 8: "##.##", 9: ".#S#."}  # S: collector shoe across the car


def pantograph(x, frame="gray_concrete", insulator="white_concrete"):
    """Raised-low PS16 diamond on the roof centre, x-2..x+2; z=1 and z=3 carry its two side frames.
      y=6    base frame: 2/8 rails along both sides and cross members at the ends, the roof crown left
             showing between them; four insulators as 2/8 posts at the outer corners, each in the
             corner next to the frame. In the middle of each rail a lattice post lifts the diamond.
      y=7-9  the diamond: a stepped rhombus of lattice (DIAMOND), open in the middle, its side corners
             at y=8 and its top at y=9, where the collector shoe runs across the car with its horns
             reaching out over the eaves (z=0..4)."""
    out = [cc("layer", (px, 6, z), frame, facing="up", layers=2) for px in range(x - 2, x + 3) for z in (1, 3)]
    out += [cc("layer", (px, 6, 2), frame, facing="up", layers=2) for px in (x - 2, x + 2)]
    for px in (x - 2, x + 2):
        for z in (1, 3):
            out.append(post((px, 6, z), toward=(x - px, 2 - z), material=insulator))
    out += [bars((x, 6, z), east=True, west=True) for z in (1, 3)]
    for y, row in DIAMOND.items():
        for i, c in enumerate(row):
            px = x - 2 + i
            if c == "#":
                out += [bars((px, y, z), east=row[i + 1:i + 2] in ("#", "S"), west=i > 0 and row[i - 1] in "#S")
                        for z in (1, 3)]
            elif c == "S":
                out += [place((px, y, z), "minecraft:iron_trapdoor", facing="north", half="top", open=False)
                        for z in range(kit.WIDTH)]
    return out


def bars(pos, east, west):
    return place(pos, "minecraft:iron_bars", east=east, west=west, north=False, south=False)


def post(pos, toward, material, layers=2):
    """copycat_vertical_slice: a full-height square column `layers`/8 thick in the cell corner that
    `toward` (dx, dz signs) points to."""
    cx = 7 if toward[0] > 0 else 0
    cz = 7 if toward[1] > 0 else 0
    ox = cx - (layers if toward[0] > 0 else -layers)
    oz = cz - (layers if toward[1] > 0 else -layers)
    return kit.oriented("copycats:copycat_vertical_slice", pos, kit.mat(material), layers=str(layers),
                        solid=[(cx, 0, cz), (cx, 7, cz)], empty=[(ox, 0, cz), (cx, 0, oz)])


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
    # each tank ends against a box hung from the floor, the way its brackets hold it up
    return tanks + kit.underfloor([
        (9, 9, 1, 6, k), (15, 18, 1, 5, k), (20, 24, 1, 4, liv.underframe),
        (9, 12, 3, 4, k), (14, 17, 3, 6, liv.underframe), (23, 25, 3, 5, k),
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
        coupler(kit.LENGTH - 1),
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
        coupler(0),
        coupler(kit.LENGTH - 1),
        vents(VENTS_MID),
        pantograph(PANTO_X),
        conduit(PANTO_X + 3, kit.LENGTH - 2),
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
