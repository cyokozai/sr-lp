"""Sample lead car for the kit: a 201-series-like Kuha (orange body, black face, AU75-like cooler)."""

from .. import kit
from ..kit import Livery, assemble, cc, face_layer, face_panel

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
SIDE = ".WdPPDDPWWWWPDDPWWWWPDDPWWWWPDDPWW."


def front(liv):
    """201-like face at x=0: black upper half with two headlights and a destination display over a
    three-pane window, orange lower half with tail lights, chamfered corners."""
    x, n, k = 0, "west", liv.face
    out = kit.lower_front(x, liv)
    out += kit.front_corners(x, (2,), n, liv.body)
    out += kit.front_corners(x, (3, 4), n, k)
    out += [face_panel((x, 2, 1), n, liv.body, tl=liv.tail),
            face_layer((x, 2, 2), n, liv.body, 1),
            face_panel((x, 2, 3), n, liv.body, tr=liv.tail)]
    out += kit.front_windows(x, (3, 4), (1, 2, 3), liv)
    out += [face_panel((x, 5, 1), n, k, bl=liv.lamp),
            face_panel((x, 5, 2), n, k, tl=liv.lamp, tr=liv.lamp),
            face_panel((x, 5, 3), n, k, br=liv.lamp)]
    # the shoulders over the face are black too
    out += [cc("slope_layer", (x, 5, z), k, facing=f, half="bottom", layers=6) for z, f in ((0, "south"), (4, "north"))]
    return out


def underfloor(liv):
    g, b = liv.underframe, liv.equipment
    return kit.underfloor([
        (9, 12, 1, 5, g), (14, 15, 1, 6, b), (17, 21, 1, 5, g), (23, 25, 1, 4, b),
        (9, 10, 3, 6, b), (12, 16, 3, 5, g), (18, 19, 3, 6, b), (21, 25, 3, 5, g),
        (10, 24, 2, 3, b),
    ])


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
