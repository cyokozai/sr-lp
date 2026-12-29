"""Sample lead car for the kit: a 201-series-like Kuha (orange body, black face, AU75-like cooler).

Read this as the worked example for the plan authors: every row of the face is spelled out, and the
rest of the car is kit parts with a side pattern.
"""

from .. import kit
from ..kit import Livery, assemble, cc, face_halves, relief

PLAN = {
    "id": "sample",
    "title": "見本 201系風 クハ",
    "base": "国鉄201系（先頭車）",
    "concept": "kit.py の部品だけで組んだ見本の先頭車。黒い顔、肩の丸い屋根、窪んだ窓、床下機器。",
    "formation": ["クハ201"],
}

LIV = Livery(body="orange_concrete", face="black_concrete", roof="light_gray_concrete",
             underframe="gray_concrete", seat="create:green_seat")

#          0         1         2         3
#          01234567890123456789012345678901234
SIDE = ".WdWPDDPWWWWPDDPWWWWPDDPWWWWPDDPWW."


def front(liv):
    """201-like face at x=0 (outward normal west; as seen from outside, z=0 is on the left).
    The black upper face is set back half a block so the front glass sits almost flush with it, the
    way the slightly raked 201 face reads; the orange lower part stays at the front.
      y=6  roof edge, bevelled down toward the face
      y=5  black face with the two headlights (glowstone) and the destination display (white)
      y=3-4 chamfered black corners, three front windows
      y=2  black window frame in the top half; orange below with tail lights set in
      y=1  orange over the recessed underframe strip; coupler below at y=0"""
    x, n, k = 0, "west", liv.face
    out = kit.lower_front(x, liv)
    out += kit.front_corners(x, (2,), n, liv.body)
    out += kit.front_corners(x, (3, 4), n, k)
    open_top = {"tl": None, "tr": None}
    out += [relief((x, 2, 1), n, liv.body, front={**open_top, "bl": None}, back={"tl": k, "tr": k, "bl": liv.tail}),
            relief((x, 2, 2), n, liv.body, front=open_top, back={"tl": k, "tr": k}),
            relief((x, 2, 3), n, liv.body, front={**open_top, "br": None}, back={"tl": k, "tr": k, "br": liv.tail})]
    out += kit.front_windows(x, (3, 4), (1, 2, 3), liv)
    all_open = {"tl": None, "tr": None, "bl": None, "br": None}
    out += [relief((x, 5, 1), n, k, front=all_open, back={"tl": liv.lamp, "tr": k, "bl": k, "br": k}),
            relief((x, 5, 2), n, k, front=all_open, back={"tl": "white_concrete", "tr": "white_concrete",
                                                          "bl": k, "br": k}),
            relief((x, 5, 3), n, k, front=all_open, back={"tl": k, "tr": liv.lamp, "bl": k, "br": k})]
    # y=5 corners: the eaves step (letterboard to y=5.5, roof to y=6) set back with the face
    for z, south_in in ((0, 1), (4, 0)):
        out.append(kit.octants((x, 5, z), {(1, 0, south_in): k, (1, 0, 1 - south_in): k,
                                           (1, 1, south_in): liv.roof}))
    # the roof ends half a block high, set back with the face
    out += [kit.octants((x, 6, z), {(1, 0, 0): liv.roof, (1, 0, 1): liv.roof}) for z in (1, 2, 3)]
    return out


def underfloor(liv):
    g, b = "light_gray_concrete", liv.underframe
    boxes = kit.underfloor([
        (8, 10, 1, 6, g), (12, 13, 1, 4, b), (14, 17, 1, 7, g), (19, 20, 1, 5, b), (22, 25, 1, 6, g),
        (8, 9, 3, 5, b), (10, 13, 3, 7, g), (15, 16, 3, 4, b), (17, 21, 3, 6, g), (23, 25, 3, 5, b),
        (9, 25, 2, 3, b),
    ])
    tanks = [cc("beam", (x, 0, 1), "light_gray_concrete", axis="x") for x in (11, 18, 21)]
    return boxes + tanks


def build(car):
    liv = LIV
    return assemble(
        kit.side_wall(SIDE, "north", liv),
        kit.side_wall(SIDE, "south", liv),
        kit.roof(liv),
        kit.ceiling(liv),
        kit.floor(liv),
        kit.seats(SIDE, liv),
        kit.poles([(7, 1), (7, 3), (12, 1), (12, 3), (15, 1), (15, 3), (20, 1), (20, 3), (23, 1), (23, 3),
                   (28, 1), (28, 3)]),
        kit.cab(),
        kit.cab_partition(liv),
        kit.bogies(),
        underfloor(liv),
        front(liv),
        kit.end_wall(liv),
        kit.ac_unit(15, 20),
    )
