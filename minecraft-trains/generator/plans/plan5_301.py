"""Plan 5: unpainted aluminium with a yellow band, after the JNR 301 series (Kuha + Moha + Kuha).

The face is what makes a 301: a flush emergency gangway door in the middle, the two cab windows on
either side of it set well back into the face with slanted jambs, the headlights low under the
windows, and a yellow band under the windows. The body is bare aluminium (iron_block) with the
yellow tape over the side windows.
"""

from .. import kit
from ..kit import Livery, assemble, cc, oriented, relief

PLAN = {
    "id": "plan5_301",
    "title": "案5 アルミ地の黄帯（301系風）",
    "base": "国鉄301系",
    "concept": "塗らないアルミの銀に窓上の黄帯。中央に非常用の貫通扉、左右の窓を深く窪ませた顔。",
    "formation": ["クハ301", "モハ301", "クハ301"],
}

YELLOW = "yellow_concrete"
DISPLAY = "black_concrete"
SKIRT = "light_gray_concrete"
LIV = Livery(body="iron_block", roof="light_gray_concrete", underframe="gray_concrete",
             equipment="black_concrete", band_hi=YELLOW, pillar="iron_block",
             door_header="iron_block", seat="create:green_seat",
             glass="minecraft:gray_stained_glass_pane", front_glass="minecraft:black_stained_glass_pane")

# 301 / 103 window rhythm at a scale of 0.57: door 1,300 mm -> 2 blocks, door pitch about 8 blocks,
# between doors: door-pocket window, pillar, two windows, pillar, door-pocket window.
#                0         1         2         3
#                01234567890123456789012345678901234
SIDE_KUHA = ".dWPWDDWPWWPWDDWPWWPWDDWPWWPWDDWPW."
SIDE_MOHA = ".WPWDDWPWWPWDDWPWWWPWDDWPWWPWDDWPW."


def _post(pos, toward_z, material, layers=3):
    """A vertical post (copycat_vertical_slice) in the front corner of the cell on the side toward_z
    ('north' or 'south'), flush with the face: the frame beside the gangway door."""
    zc = 7 if toward_z == "south" else 0
    return oriented("copycats:copycat_vertical_slice", pos, material, solid=[(0, 3, zc)],
                    empty=[(7, 3, 7 - zc), (4, 3, 3)], layers=layers)


def _jamb(pos, side, material):
    """Front corner beside a recessed window: a vertical 45-degree slope with the inner front corner
    cut away, so the jamb slants from the corner of the face back to the cab glass (the 301's windows
    are set into the face with slanted sides)."""
    return kit.chamfer(pos, ("west", "south" if side == "north" else "north"), material)


def _corner(pos, side, body, top):
    """Square front corner from 1/2-block cubes: the lower half in the body colour, the upper half in
    `top`. With the roof colour (y=5) only the inner half rises, like the eaves. With the band colour
    (y=2) only the front cubes take it, so the band stays on the face and the side shows half a block."""
    zin = 1 if side == "north" else 0
    cubes = {(e, 0, s): body for e in (0, 1) for s in (0, 1)}
    if top == LIV.roof:
        cubes.update({(e, 1, zin): top for e in (0, 1)})
    else:
        cubes.update({(0, 1, s): top for s in (0, 1)})
        cubes.update({(1, 1, s): body for s in (0, 1)})
    return kit.octants(pos, cubes)


def lower_front(x, liv):
    """Rows y=0-1 of the face. y=1: plain aluminium flush with the face (a dark strip here read as
    one black box with the skirt). y=0: the skirt, a light grey 2/8 plate in the top half hanging from
    the face (z=1..3); the coupler is a beam one block back, showing under the skirt."""
    out = [kit.face_halves((x, 1, z), "west", liv.body, liv.body) for z in (1, 2, 3)]
    out += kit.front_corners(x, (1,), "west", liv.body)
    out += [kit.multi("stacked_half_layer", (x, 0, z), {"positive_layers": SKIRT},
                      facing="west", positive_layers=2, negative_layers=0) for z in (1, 2, 3)]
    out += kit.coupler(x + 1)
    return out


def front(liv):
    """301-like face at x=0 (outward normal west; z=0 is on the left as seen from outside).
      y=6  the roof runs out to the face, so its rounded section is the top of the face
      y=5  aluminium header: destination display over the door, run number over the left window
      y=3-4 gangway door (create:framed_glass_door) flush with the face, framed by posts; the cab
           windows one block back, the corners stepping into them (vertical stairs)
      y=2  yellow band in the top half; headlights and tail lights set into the bottom half
      y=1  aluminium over a flush underframe strip, with the skirt hanging from it at y=0"""
    x, n, b = 0, "west", liv.body
    out = lower_front(x, liv)
    # y=2: band over lamps
    out += [kit.stacked((x, 1, z), "east", b, liv.underframe, 8, 4) for z in (0, 4)]
    out += [_corner((x, 2, 0), "north", b, YELLOW), _corner((x, 2, 4), "south", b, YELLOW)]
    band = {"tl": YELLOW, "tr": YELLOW}
    out += [relief((x, 2, 1), n, b, front={**band, "bl": None, "br": None},
                   back={"bl": liv.lamp, "br": liv.tail}),
            relief((x, 2, 2), n, b, front=band),
            relief((x, 2, 3), n, b, front={**band, "bl": None, "br": None},
                   back={"bl": liv.tail, "br": liv.lamp})]
    # y=3-4: stepped jambs at the corners and posts beside the door frame the cab glass, set back a
    # block (x=1); the gangway door is flush
    for y in (3, 4):
        out += [_jamb((x, y, 0), "north", b), _jamb((x, y, 4), "south", b)]
        out += [_post((x, y, 1), "south", b, 1), _post((x, y, 3), "north", b, 1)]
        out += [kit.pane((x + 1, y, z), liv.front_glass, "z") for z in (1, 3)]
    out += [kit.place((x, y, 2), "create:framed_glass_door", facing="east", half=h, hinge="left")
            for y, h in ((3, "lower"), (4, "upper"))]
    # y=5: header
    out += [_corner((x, 5, 0), "north", b, liv.roof), _corner((x, 5, 4), "south", b, liv.roof)]
    # roller-blind displays read dark (white letters on black): run number over the left window,
    # destination over the door. White concrete is too close to iron_block to read at all.
    out += [relief((x, 5, 1), n, b, front={"bl": None}, back={"bl": DISPLAY}),
            relief((x, 5, 2), n, b, front={"bl": None, "br": None},
                   back={"bl": DISPLAY, "br": DISPLAY}),
            kit.face_halves((x, 5, 3), n, b, b, 8, 7)]
    return out


def au712(x0, x1, body="smooth_stone", fan="black_concrete", louver="smooth_stone"):
    """Low split air conditioner (AU712-like), x0..x1 inclusive on the roof (y=6, z=1..3): a flat top
    half a block over the crown (y=7.0), ends and long sides ramping down to it from the crown height
    (slope_layer 6 runs from 1/2 to 1), two fan grilles flush in the top, louvres on the long sides."""
    out = []
    for x in range(x0, x1 + 1):
        if x in (x0, x1):
            rise = "east" if x == x0 else "west"
            out += [cc("slope_layer", (x, 6, z), body, facing=rise, half="bottom", layers=6) for z in (1, 2, 3)]
            continue
        side = louver if x0 + 1 < x < x1 - 1 or x1 - x0 < 4 else body
        out.append(cc("slope_layer", (x, 6, 1), side, facing="south", half="bottom", layers=6))
        out.append(cc("slope_layer", (x, 6, 3), side, facing="north", half="bottom", layers=6))
        top = fan if x in (x0 + 1, x1 - 1) else body
        out.append(cc("layer", (x, 6, 2), top, facing="up", layers=8))
    return out


def ps21(x0, x1, frame="gray_concrete", insulator="white_concrete"):
    """Lowered diamond pantograph (PS21-like) over x0..x1 (5 cells). On the roof (y=6) the base frame
    is the roof slab with rails and four white insulators on top, from 1/2-block cubes. Above the roof
    (y=7) the folded diamond frames are iron bars along the car on both sides, the collector shoe a
    thin plate across the car at the middle (copycat_flat_pane), with end-rod horns at both ends."""
    roof, xm = LIV.roof, (x0 + x1) // 2
    out = []
    for x in range(x0, x1 + 1):
        for z, zin in ((1, 1), (3, 0)):
            top = insulator if x in (x0, x1) else frame
            out.append(kit.octants((x, 6, z), {**{(e, 0, s): roof for e in (0, 1) for s in (0, 1)},
                                               (0, 1, zin): top, (1, 1, zin): top}))
            if x0 < x < x1 and x != xm:
                out.append(kit.place((x, 7, z), "minecraft:iron_bars", east=True, west=True,
                                     north=False, south=False))
    out += [cc("flat_pane", (xm, 7, z), "iron_block", axis="y") for z in (1, 2, 3)]
    out += [kit.place((xm, 7, 0), "minecraft:end_rod", facing="north"),
            kit.place((xm, 7, 4), "minecraft:end_rod", facing="south")]
    return out


def roof_pipe(x0, x1, material="gray_concrete"):
    """Bus line along the crown (z=2): the crown slab with a thin pipe on top, from 1/2-block cubes."""
    roof = LIV.roof
    return [kit.octants((x, 6, 2), {(0, 0, 0): roof, (1, 0, 0): roof, (0, 0, 1): roof, (1, 0, 1): roof,
                                    (0, 1, 0): material, (1, 1, 0): material})
            for x in range(x0, x1 + 1)]


def underfloor_kuha(liv):
    g, d, k = "light_gray_concrete", liv.underframe, liv.equipment
    boxes = kit.underfloor([
        (9, 11, 1, 6, d), (13, 14, 1, 4, k), (16, 19, 1, 7, d), (21, 22, 1, 5, g), (23, 25, 1, 6, d),
        (9, 10, 3, 5, k), (11, 14, 3, 7, d), (16, 17, 3, 4, g), (18, 21, 3, 6, d), (23, 25, 3, 5, k),
        (9, 25, 2, 3, d),
    ])
    tanks = [cc("beam", (x, 0, 1), g, axis="x") for x in (12, 15, 20)]
    return boxes + tanks


def underfloor_moha(liv):
    g, d, k = "light_gray_concrete", liv.underframe, liv.equipment
    boxes = kit.underfloor([
        (8, 12, 1, 7, d), (13, 13, 1, 5, k), (14, 19, 1, 7, k), (21, 25, 1, 6, d),
        (8, 9, 3, 5, g), (10, 15, 3, 7, d), (16, 17, 3, 4, k), (18, 24, 3, 7, d), (25, 26, 3, 5, g),
        (8, 26, 2, 4, d),
    ])
    tanks = [cc("beam", (x, 0, 3), g, axis="x") for x in (17,)] + \
            [cc("beam", (x, 0, 1), g, axis="x") for x in (20,)]
    return boxes + tanks


def kuha(liv=LIV):
    side = SIDE_KUHA
    return assemble(
        kit.side_wall(side, "north", liv),
        kit.side_wall(side, "south", liv),
        kit.roof(liv),
        kit.ceiling(liv),
        kit.floor(liv),
        kit.seats(side, liv),
        kit.poles([(x, z) for x in (7, 15, 23, 31) for z in (1, 3)]),
        kit.cab(),
        kit.cab_partition(liv),
        kit.bogies(),
        underfloor_kuha(liv),
        front(liv),
        kit.end_wall(liv),
        au712(8, 12),
        au712(21, 25),
        kit.ventilator(4) + kit.ventilator(16) + kit.ventilator(29),
    )


def moha(liv=LIV):
    side = SIDE_MOHA
    return assemble(
        kit.side_wall(side, "north", liv),
        kit.side_wall(side, "south", liv),
        kit.roof(liv),
        kit.ceiling(liv),
        kit.floor(liv),
        kit.seats(side, liv),
        kit.poles([(x, z) for x in (6, 14, 20, 28) for z in (1, 3)]),
        kit.bogies(),
        underfloor_moha(liv),
        kit.end_wall(liv, x=0, normal="west"),
        kit.end_wall(liv),
        ps21(4, 8),
        roof_pipe(9, 12),
        au712(13, 17),
        au712(23, 27),
        kit.ventilator(20) + kit.ventilator(30),
    )


def build(car):
    if car == "car1":
        return kuha()
    if car == "car2":
        return moha()
    return kit.turn(kuha())
