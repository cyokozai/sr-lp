"""Build one car as {(x, y, z): Cell} in car-local coordinates.

Core: x 0..19 (x=0 is the front of a lead car), y 0..6, z 0..2 (z=0 north wall, z=2 south wall).
Overlays sit outside the core: x=-1 for lamps and front bands on a lead car's nose, z=-1 and
z=3 for side bands. The train runs along x; the station assembles toward +x.
"""

from .blocks import BlockState, Cell
from .designs import ROOF, UNDERFLOOR

LENGTH = 20
BOGEY_X = (3, 16)
SEAT_X = (5, 10, 15)
CONTROLS = (1, 2, 1)
SIDE_LEAD = "CCDWWWWDWWWWDWWWWDWP"
SIDE_MIDDLE = "PWDWWWWDWWWWDWWWWDWP"

WHITE = "minecraft:white_concrete"
RED = "minecraft:red_concrete"
ORANGE = "minecraft:orange_concrete"
TRIM = "minecraft:iron_block"
BAND_LAYERS = 3  # 6/16 of the block: the canvas asks for 4/10
LAMP_MODS = {"hl": WHITE, "hl2": WHITE, "hlb": WHITE, "num": WHITE, "dest": WHITE, "tl": RED}

# outer overlay cell and the facing that puts a slice or layer against the wall
SIDE_OUTER = {0: (-1, "south"), 2: (3, "north")}


def full(name):
    return Cell(BlockState.of(name))


def pane(name, along_x):
    return Cell(BlockState.of(name, east=along_x, west=along_x, north=not along_x, south=not along_x,
                              waterlogged=False))


def slope(material, facing):
    return Cell(BlockState.of("copycats:copycat_slope", facing=facing, half="bottom"), material)


def slice_(material, facing, half):
    return Cell(BlockState.of("copycats:copycat_slice", facing=facing, half=half, layers=BAND_LAYERS), material)


def layer(material, facing, layers):
    return Cell(BlockState.of("copycats:copycat_layer", facing=facing, layers=layers), material)


def door(half, facing):
    return Cell(BlockState.of("create:train_door", facing=facing, half=half, hinge="left", open=False,
                              powered=False, visible=True))


def _side_base(design, code, along_x=True):
    base = code.split("|")[0]
    if base == "BODY":
        return full(design.body)
    if base == "K":
        return full(design.black)
    if base == "W":
        return pane("minecraft:glass_pane", along_x)
    raise ValueError(f"unknown side code {code}")


def _band_for(design, mods):
    if "lo" in mods:
        return design.band_lo, "top"
    if "hi" in mods:
        return design.band_hi, "bottom"
    return None, None


def _side_wall(car, design, pattern, cab_cols):
    for x, ch in enumerate(pattern):
        for z in (0, 2):
            outer_z, facing_in = SIDE_OUTER[z]
            for y in (2, 3, 4):
                if ch == "C":
                    code = cab_cols[x][y - 2]
                elif ch == "D":
                    if y < 4:
                        car[(x, y, z)] = door("lower" if y == 2 else "upper", facing_in)
                        continue
                    code = "BODY"
                elif y == 3:
                    code = "W" if ch == "W" else "BODY"
                else:
                    code = "BODY" + ("|lo" if y == 2 and design.band_lo else "") + \
                        ("|hi" if y == 4 and design.band_hi else "")
                car[(x, y, z)] = _side_base(design, code)
                material, half = _band_for(design, code.split("|")[1:])
                if material:
                    car[(x, y, outer_z)] = slice_(material, facing_in, half)


def _front(car, design):
    """The nose face at x=0. One overlay per cell at x=-1: a lamp wins over a band or trim."""
    for row, y in zip(design.front, (4, 3, 2)):
        for z, code in enumerate(row):
            base, *mods = code.split("|")
            if base in ("W", "WR", "DW"):
                car[(0, y, z)] = pane("minecraft:glass_pane", along_x=False)
            elif base == "FW":
                car[(0, y, z)] = pane("minecraft:gray_stained_glass_pane", along_x=False)
            elif base == "TD":
                car[(0, y, z)] = full(design.through_door or design.body)
            else:
                car[(0, y, z)] = _side_base(design, base)
            lamp = next((LAMP_MODS[m] for m in mods if m in LAMP_MODS), None)
            if base == "FW":
                # lamps behind the one-piece glass: only the destination sign fits (centre, x=1)
                if "dest" in mods:
                    car[(1, y, z)] = layer(ORANGE, "east", 1)
                continue
            if lamp:
                car[(-1, y, z)] = layer(lamp, "west", 1)
            elif "lo" in mods:
                car[(-1, y, z)] = slice_(design.band_lo, "east", "top")
            elif "lo:Y" in mods:
                car[(-1, y, z)] = slice_(design.band_hi, "east", "top")
            elif "trim" in mods:
                car[(-1, y, z)] = slice_(TRIM, "east", "bottom")


def _roof_equipment(car, design, equipment):
    for x0, x1, code in equipment:
        if code == "AC":
            for x in range(x0, x1 + 1):
                if x == x0:
                    car[(x, 6, 1)] = slope(design.roof_unit, "east")
                elif x == x1:
                    car[(x, 6, 1)] = slope(design.roof_unit, "west")
                else:
                    car[(x, 6, 1)] = full(design.roof_unit)
        elif code == "VT":
            for x in range(x0, x1 + 1):
                car[(x, 6, 1)] = layer(design.vent, "up", 4)
        elif code == "PN":
            for x in range(x0, x1 + 1):
                car[(x, 6, 1)] = Cell(BlockState.of("minecraft:iron_bars", east=x < x1, west=x > x0,
                                                    north=False, south=False, waterlogged=False))
        elif code == "PA":
            for x in range(x0, x1 + 1):
                car[(x, 6, 1)] = Cell(BlockState.of("minecraft:lightning_rod", facing="up", powered=False,
                                                    waterlogged=False))
        else:
            raise ValueError(f"unknown roof code {code}")


def build_car(design, role):
    """role: 'lead' (cab at x=0), 'middle', or 'trail' (a lead car turned 180 degrees)."""
    if role == "trail":
        return turn_180(build_car(design, "lead"))
    lead = role == "lead"
    car = {}
    for x in BOGEY_X:
        car[(x, 0, 1)] = Cell(BlockState.of("create:small_bogey", axis="x", waterlogged=False))
    for x in range(LENGTH):
        for z in range(3):
            car[(x, 1, z)] = full(UNDERFLOOR)
        car[(x, 5, 0)] = slope(ROOF, "south")
        car[(x, 5, 1)] = full(ROOF)
        car[(x, 5, 2)] = slope(ROOF, "north")
    _side_wall(car, design, SIDE_LEAD if lead else SIDE_MIDDLE, {0: design.cab0, 1: design.cab1})
    for x in ((LENGTH - 1,) if lead else (0, LENGTH - 1)):
        car[(x, 4, 1)] = full(design.body)  # gangway header; y2-3 stay open
    for x in SEAT_X:
        car[(x, 2, 1)] = full(design.seat)
    if lead:
        _front(car, design)
        car[CONTROLS] = Cell(BlockState.of("create:controls", facing="east", open=False, virtual=False,
                                           waterlogged=False))
    _roof_equipment(car, design, design.roof_end if lead else design.roof_mid)
    return car


def turn_180(car):
    return {(LENGTH - 1 - x, y, 2 - z): cell.turned_180() for (x, y, z), cell in car.items()}


def build_train(design):
    return [build_car(design, role) for role in ("lead", "middle", "trail")]
