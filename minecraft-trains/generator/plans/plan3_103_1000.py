"""Plan 3: 103 series 1000-like (subway through-running), light grey with a blue-green band.

Face (x=0 of a lead car, outward normal west; seen from outside, z=0 is on the left):
  y=6  roof end
  y=5  wide destination display across the top, recessed half a block
  y=4  front glass raised one row above the side windows (the high cab), gangway door glass between
  y=3  stainless trim strip (iron_block) under the glass; head and tail lights recessed below it
  y=2  the blue-green band, at the same height as on the sides
  y=1  body over the recessed underframe strip; skirt and coupler below at y=0
The gangway door (z=2, y=2..4) is set back 1/8 so it reads as a door in the flat face.

Formation follows the 3-car Kawagoe-line 3000 set (Kumoha 102 + Moha 103 + Kuha 103). In the 103 MM'
unit the Moha 103 carries the controller and the pantograph and the (Ku)Moha 102 the motor generator
and the compressor, so only car 2 gets the PS16-like pantograph.
"""

from .. import kit
from ..kit import Livery, assemble, cc, face_halves, face_layer, octants, relief

PLAN = {
    "id": "plan3_103_1000",
    "title": "案3 地下鉄対応の灰と緑",
    "base": "国鉄103系1000番台（高運転台・非常用貫通扉）",
    "concept": "灰の地に青緑の帯。高い位置の前面窓、窓下のステンレスの飾り帯、シールドビーム2灯、"
               "中央の貫通扉、横に広い行先表示器。屋根に AU75 風の冷房1基、モハに菱形パンタ。",
    "formation": ["クモハ102", "モハ103", "クハ103"],
}

LIV = Livery(body="light_gray_concrete", roof="polished_andesite", underframe="gray_concrete",
             equipment="black_concrete", band_lo="cyan_concrete", seat="create:blue_seat")
TRIM = "iron_block"        # stainless trim strip under the front glass
SIGN = "white_concrete"    # destination display face
SIGN_FRAME = "black_concrete"
SKIRT = "gray_concrete"
DOOR_GLASS = "black_concrete"  # the gangway door window reads dark, like the front glass

#            0         1         2         3
#            01234567890123456789012345678901234
SIDE_CAB = ".dPWDDWPWWPWDDWPWWWPWDDWPWWPWDDWPW."
SIDE_MID = ".WPWDDWPWWPWDDWPWWWPWDDWPWWPWDDWPW."


def step_corner(pos, outer, top, bottom):
    """Front corner cell built from 1/2-block cubes with the outer column left out, so a band (top half)
    can run around the corner. outer = (east, south) of the missing column."""
    cols = [(e, s) for e in (0, 1) for s in (0, 1) if (e, s) != outer]
    mats = {(e, 1, s): top for e, s in cols}
    mats.update({(e, 0, s): bottom for e, s in cols})
    return octants(pos, mats)


def front(liv):
    x, n, b = 0, "west", liv.body
    out = kit.lower_front(x, liv)
    corners = {0: (0, 0), 4: (0, 1)}
    # every row of the face has the same stepped corner, so the outline reads as one rounded edge
    out += [step_corner((x, 1, z), o, b, liv.underframe) for z, o in corners.items()]
    # y=2: band at the side band's height, around the corners and across the door
    out += [step_corner((x, 2, z), o, liv.band_lo, b) for z, o in corners.items()]
    out += [face_halves((x, 2, z), n, liv.band_lo, b) for z in (1, 3)]
    out.append(face_halves((x, 2, 2), n, liv.band_lo, b, 7, 7))
    # y=3: stainless strip under the glass; lamps (tail outside, sealed-beam head inside) below it
    out += [step_corner((x, 3, z), o, TRIM, b) for z, o in corners.items()]
    out.append(relief((x, 3, 1), n, b, front={"tl": TRIM, "tr": TRIM, "bl": None, "br": None},
                      back={"bl": liv.tail, "br": liv.lamp}))
    out.append(relief((x, 3, 3), n, b, front={"tl": TRIM, "tr": TRIM, "bl": None, "br": None},
                      back={"bl": liv.lamp, "br": liv.tail}))
    out.append(face_halves((x, 3, 2), n, TRIM, b, 7, 7))
    # y=4: raised front glass either side; the gangway door's own small window between them
    out += [step_corner((x, 4, z), o, b, b) for z, o in corners.items()]
    out += kit.front_windows(x, (4,), (1, 3), liv)
    out.append(face_halves((x, 4, 2), n, DOOR_GLASS, b, 4, 7))
    # y=5: wide destination display over the door, recessed, framed in black at the ends
    # corners: body in the bottom half; the top half (roof colour) set back with the display
    for z, (_, s_out) in corners.items():
        s_in = 1 - s_out
        out.append(octants((x, 5, z), {(1, 0, s_in): b, (0, 0, s_in): b, (1, 1, s_in): liv.roof}))
    open_top = {"tl": None, "tr": None}
    out.append(relief((x, 5, 1), n, b, front=open_top, back={"tl": SIGN_FRAME, "tr": SIGN}))
    out.append(relief((x, 5, 2), n, b, front=open_top, back={"tl": SIGN, "tr": SIGN}))
    out.append(relief((x, 5, 3), n, b, front=open_top, back={"tl": SIGN, "tr": SIGN_FRAME}))
    return out


def skirt(liv, x=0, n="west"):
    """End beam set back half a block under the face (in line with the recessed underframe strip at
    y=1) over a skirt plate 1/4 thick behind it, so only the coupler comes out to the face. The corners
    carry only the inner top 1/2 cube of the beam."""
    out = [face_halves((x, 0, z), n, liv.underframe, SKIRT, 4, 2) for z in (1, 3)]
    for z, s_out in ((0, 0), (4, 1)):
        out.append(octants((x, 0, z), {(1, 1, 1 - s_out): liv.underframe}))
    return out


def underfloor_kumoha(liv):
    """Kumoha 102: motor generator and compressor, air tanks."""
    g, k = liv.underframe, liv.equipment
    out = kit.underfloor([(9, 12, 1, 6, g), (14, 15, 1, 5, k), (17, 20, 1, 7, g), (22, 25, 1, 5, k),
                          (9, 10, 3, 5, k), (11, 14, 3, 7, g), (16, 18, 3, 6, k), (20, 25, 3, 6, g),
                          (9, 25, 2, 3, k), (2, 4, 2, 2, g), (30, 32, 2, 4, g)])
    out += [cc("beam", (x, 0, 3), "light_gray_concrete", axis="x") for x in (19,)]
    out += [cc("beam", (x, 0, 1), "light_gray_concrete", axis="x") for x in (13, 21)]
    return out


def underfloor_moha(liv):
    """Moha 103: main controller and the ribbed resistor grids on both sides."""
    g, k = liv.underframe, liv.equipment
    ribs = [(x, x, z, 6 if x % 2 else 4, k) for x in range(17, 26) for z in (1, 3)]
    out = kit.underfloor([(9, 14, 1, 7, g), (9, 11, 3, 6, g), (12, 15, 3, 5, k), (9, 25, 2, 3, k),
                          (2, 4, 2, 2, g), (30, 32, 2, 4, g)] + ribs)
    out += [cc("beam", (16, 0, z), "light_gray_concrete", axis="x") for z in (1, 3)]
    return out


def underfloor_kuha(liv):
    """Kuha 103: battery box, ATC device and air tanks; the rest is open."""
    g, k = liv.underframe, liv.equipment
    out = kit.underfloor([(9, 11, 1, 6, g), (17, 19, 1, 5, k), (12, 14, 3, 7, g), (21, 24, 3, 5, g),
                          (9, 25, 2, 2, k), (2, 4, 2, 2, g), (30, 32, 2, 4, g)])
    out += [cc("beam", (x, 0, 1), "light_gray_concrete", axis="x") for x in (13, 14, 15)]
    return out


def interior(pattern, liv):
    poles = [(x, z) for x, c in enumerate(pattern) if c == "P" and x > 3 for z in (1, 3)]
    return [kit.ceiling(liv), floor(liv), kit.seats(pattern, liv), kit.poles(poles)]


def floor(liv):
    """kit.floor's cells as copycat blocks (the floor shows through the doors and windows)."""
    return [cc("block", p.pos, p.id) for p in kit.floor(liv)]


def lead(liv, underfloor):
    """Lead car with the face at x=0 and a plain end at x=34."""
    return assemble(
        kit.side_wall(SIDE_CAB, "north", liv),
        kit.side_wall(SIDE_CAB, "south", liv),
        kit.roof(liv),
        *interior(SIDE_CAB, liv),
        kit.cab(),
        kit.cab_partition(liv),
        kit.bogies(),
        underfloor(liv),
        skirt(liv),
        front(liv),
        kit.end_wall(liv),
        kit.ac_unit(14, 20),
    )


def middle(liv):
    return assemble(
        kit.side_wall(SIDE_MID, "north", liv),
        kit.side_wall(SIDE_MID, "south", liv),
        kit.roof(liv),
        *interior(SIDE_MID, liv),
        kit.bogies(),
        underfloor_moha(liv),
        kit.end_wall(liv, x=0, normal="west"),
        kit.end_wall(liv),
        kit.ac_unit(14, 20),
        kit.panto_base(3, 7, material="stone"),  # a shade under the roof, not a dark patch
        kit.pantograph(5),
    )


def build(car):
    if car == "car1":
        return lead(LIV, underfloor_kumoha)
    if car == "car2":
        return middle(LIV)
    return kit.turn(lead(LIV, underfloor_kuha))
