"""Shape table: (block id, blockstate) -> occupancy on an 8x8x8 grid (1/8 block per voxel).

Copycats+ shapes are a port of CCShapes.java (Copycats+ 3.0.11 for 1.21.1) with the same transform
pipeline (MutableAABB.rotateX/Y/Z, flipX/Y/Z, directions(), axes(), halves()). Boxes are kept in the
source's 1/16 pixel units until voxelisation. Create shapes come from AllShapes.java and the block
classes of Create 6.0.10. Vanilla shapes are the block models as remembered (not read from source);
they only colour the previews.

A shape is a list of (box, tag). box = (x0, y0, z0, x1, y1, z1) in pixels. tag is the storage part
for a multistate copycat, "glass" for a see-through box, a "#rrggbb" literal colour, or None.

Voxelisation keeps a voxel when the box covers more than half of it on every axis. A box too thin for
that keeps the voxels it covers at least half of (a 2 px pane in the middle becomes 2 voxels), so thin
panes and plates stay visible and the rounding is the same on both sides of the block.
"""

import itertools
from dataclasses import dataclass, field
from functools import lru_cache
from math import ceil, floor

HORIZONTAL = ("north", "south", "west", "east")
DIRECTIONS = ("down", "up", "north", "south", "west", "east")
AXES = ("x", "y", "z")
HALVES = ("bottom", "top")
LAYERS = tuple(str(i) for i in range(1, 9))
LAYERS0 = tuple(str(i) for i in range(0, 9))
BOOL = ("false", "true")
Y_ROT = {"south": 0, "west": 90, "north": 180, "east": 270}  # Direction.toYRot

FULL = (0, 0, 0, 16, 16, 16)


# ---- MutableAABB transforms (pixel space, 16 = one block). Min/max may swap; normalised at the end.

def rot_y(b, angle):
    x0, y0, z0, x1, y1, z1 = b
    a = angle % 360
    if a == 90:
        return (16 - z0, y0, x0, 16 - z1, y1, x1)
    if a == 180:
        return (16 - x0, y0, 16 - z0, 16 - x1, y1, 16 - z1)
    if a == 270:
        return (z0, y0, 16 - x0, z1, y1, 16 - x1)
    return b


def rot_x(b, angle):
    x0, y0, z0, x1, y1, z1 = b
    a = angle % 360
    if a == 90:
        return (x0, z0, 16 - y0, x1, z1, 16 - y1)
    if a == 180:
        return (x0, 16 - y0, 16 - z0, x1, 16 - y1, 16 - z1)
    if a == 270:
        return (x0, 16 - z0, y0, x1, 16 - z1, y1)
    return b


def rot_z(b, angle):
    x0, y0, z0, x1, y1, z1 = b
    a = angle % 360
    if a == 90:
        return (y0, 16 - x0, z0, y1, 16 - x1, z1)
    if a == 180:
        return (16 - x0, 16 - y0, z0, 16 - x1, 16 - y1, z1)
    if a == 270:
        return (16 - y0, x0, z0, 16 - y1, x1, z1)
    return b


def flip(b, axis, on=True):
    if not on:
        return b
    x0, y0, z0, x1, y1, z1 = b
    if axis == "x":
        return (16 - x0, y0, z0, 16 - x1, y1, z1)
    if axis == "y":
        return (x0, 16 - y0, z0, x1, 16 - y1, z1)
    return (x0, y0, 16 - z0, x1, y1, 16 - z1)


def norm(b):
    x0, y0, z0, x1, y1, z1 = b
    return (min(x0, x1), min(y0, y1), min(z0, z1), max(x0, x1), max(y0, y1), max(z0, z1))


def aabb(sx, sy, sz, mx=0, my=0, mz=0):
    """CopycatRenderContext.aabb(size).move(offset), in pixels."""
    return (mx, my, mz, mx + sx, my + sy, mz + sz)


def directions(b, d):
    """CCShapes.directions: models are built for SOUTH."""
    if d in Y_ROT:
        return rot_y(b, Y_ROT[d])
    if d == "up":
        return rot_x(b, 90)
    return rot_x(b, -90)


def axes(b, a):
    """CCShapes.axes: models are built for the Z axis."""
    if a == "z":
        return b
    if a == "y":
        return rot_x(b, 90)
    return rot_y(b, -90)


def halves(b, h):
    return flip(b, "y", h == "top")


def each(boxes, fn, *args):
    return [(fn(b, *args), t) for b, t in boxes]


# ---- Copycats+ shapes (CCShapes.java line references are to the 1.21.1 HEAD file)

def _layers(state, key="layers"):
    return int(state[key])


def slope(s):  # SLOPE: 8 steps, (i+1)/8 high, rising toward the facing side
    steps = [(aabb(16, (i + 1) * 2, 2, 0, 0, i * 2), None) for i in range(8)]
    return each(each(steps, halves, s["half"]), directions, s["facing"])


def vertical_slope(s):  # VERTICAL_SLOPE (x runs past 16 in the source; clipped on voxelisation)
    steps = [(aabb((i + 1) * 2, 16, 2, 15 - i * 2, 0, i * 2), None) for i in range(8)]
    return each(steps, directions, s["facing"])


def slope_layer(s):  # SLOPE_LAYER
    n = _layers(s)
    if n <= 4:
        steps = [(aabb(16, (i + 1) / 8 * 16 * n / 4, 2, 0, 0, i * 2), None) for i in range(8)]
    else:
        steps = [(aabb(16, 16 * (n - 4) / 4 + (i + 1) / 8 * 16 * (1 - (n - 4) / 4), 2, 0, 0, i * 2), None)
                 for i in range(8)]
    return each(each(steps, halves, s["half"]), directions, s["facing"])


def layer(s):  # LAYER
    return each([(aabb(16, 16, _layers(s) * 2), None)], directions, s["facing"])


def slice_(s):  # SLICE
    n = _layers(s) * 2
    return each(each([(aabb(16, n, n, 0, 0, 16 - n), None)], halves, s["half"]), directions, s["facing"])


def vertical_slice(s):  # VERTICAL_SLICE
    n = _layers(s) * 2
    return each([(aabb(n, 16, n, 16 - n, 0, 16 - n), None)], directions, s["facing"])


def corner_slice(s):  # CORNER_SLICE
    n = _layers(s) * 2
    return each(each([(aabb(n, n, n, 16 - n, 0, 16 - n), None)], halves, s["half"]), directions, s["facing"])


def beam(s):  # BEAM
    return each([(aabb(8, 8, 16, 4, 4, 0), None)], axes, s["axis"])


def vertical_step(s):  # VERTICAL_STEP
    return each([(aabb(8, 16, 8, 8, 0, 8), None)], directions, s["facing"])


def half_panel(s):  # HALF_PANEL, including the "cryptic mess" of flips
    d, offset = s["facing"], s["offset"]
    b = rot_z(aabb(16, 8, 3, 0, 8, 13), -Y_ROT[offset])
    b = directions(b, d)
    if d in ("east", "west"):
        b = flip(rot_x(b, -90), "y", d == "west")
    if d == "north":
        b = flip(b, "x")
    if d == "up":
        b = flip(b, "z")
    return [(b, None)]


def vertical_stairs(s):  # VERTICAL_STAIR
    shape = s["vertical_stair_shape"]
    if shape == "straight":
        boxes = [aabb(16, 16, 8, 0, 0, 8), aabb(8, 16, 8, 8, 0, 0)]
    elif shape.startswith("outer"):
        boxes = [flip(b, "y", shape == "outer_top") for b in (aabb(16, 16, 8, 0, 0, 8), aabb(8, 8, 8, 8, 0, 0))]
    else:
        boxes = [flip(b, "y", shape == "inner_top")
                 for b in (aabb(16, 16, 8, 0, 0, 8), aabb(8, 16, 8, 8, 0, 0), aabb(8, 8, 8))]
    boxes = [flip(b, "x", s["side"] == "right") for b in boxes]
    return each([(b, None) for b in boxes], directions, s["facing"])


def flat_pane(s):  # HORIZONTAL_PANE
    return each([(aabb(16, 16, 2, 0, 0, 7), None)], axes, s["axis"])


def slab(s):  # SLAB_BOTTOM / SLAB_TOP, parts "bottom" / "top"
    out = []
    if s["type"] in ("bottom", "double"):
        out.append((aabb(16, 16, 8), "bottom"))
    if s["type"] in ("top", "double"):
        out.append((aabb(16, 16, 8, 0, 0, 8), "top"))
    return each(out, axes, s["axis"])


BYTE_PARTS = {  # CopycatByteBlock.byByte: (east?, top?, south?) -> property
    (x, y, z): f"{'top' if y else 'bottom'}_{'south' if z else 'north'}{'east' if x else 'west'}"
    for x in (0, 1) for y in (0, 1) for z in (0, 1)
}


def byte(s):  # CopycatByteBlock.calculateMultiFaceShape
    return [((8 * x, 8 * y, 8 * z, 8 * x + 8, 8 * y + 8, 8 * z + 8), p)
            for (x, y, z), p in BYTE_PARTS.items() if s[p] == "true"]


_PANEL_H = {"down": "east", "up": "east", "north": "west", "south": "east", "east": "north", "west": "south"}
_PANEL_V = {"down": "south", "up": "north", "north": "up", "south": "up", "east": "up", "west": "up"}
_PANEL_PART = {(0, 0): "bottom_right", (1, 0): "bottom_left", (0, 1): "top_right", (1, 1): "top_left"}
_AXIS_OF = {"down": 1, "up": 1, "north": 2, "south": 2, "west": 0, "east": 0}
_POSITIVE = {"up", "south", "east"}


def byte_panel(s):  # CopycatBytePanelBlock.calculateMultiFaceShape
    facing = s["facing"]
    hd, vd = _PANEL_H[facing], _PANEL_V[facing]
    out = []
    for (i, j), part in _PANEL_PART.items():
        if s[part] != "true":
            continue
        lo = [0, 0, 0]
        size = [8, 8, 8]
        lo[_AXIS_OF[hd]] = i * 8 if hd in _POSITIVE else 8 - i * 8
        lo[_AXIS_OF[vd]] = j * 8 if vd in _POSITIVE else 8 - j * 8
        lo[_AXIS_OF[facing]] = 13 if facing in _POSITIVE else 0
        size[_AXIS_OF[facing]] = 3
        out.append(((lo[0], lo[1], lo[2], lo[0] + size[0], lo[1] + size[1], lo[2] + size[2]), part))
    return out


def half_layer(s):  # HALF_LAYER_BOTTOM (negative) / HALF_LAYER_TOP (positive)
    out = []
    if int(s["negative_layers"]):
        out.append((aabb(16, int(s["negative_layers"]) * 2, 8), "negative_layers"))
    if int(s["positive_layers"]):
        out.append((aabb(16, int(s["positive_layers"]) * 2, 8, 0, 0, 8), "positive_layers"))
    return each(each(out, halves, s["half"]), axes, s["axis"])


def vertical_half_layer(s):  # VERTICAL_HALF_LAYER_LEFT (positive) / _RIGHT (negative)
    out = []
    p, n = int(s["positive_layers"]) * 2, int(s["negative_layers"]) * 2
    if p:
        out.append((aabb(8, 16, p, 8, 0, 16 - p), "positive_layers"))
    if n:
        out.append((aabb(8, 16, n, 0, 0, 16 - n), "negative_layers"))
    return each(out, directions, s["facing"])


def stacked_half_layer(s):  # STACKED_HALF_LAYER_TOP (positive) / _BOTTOM (negative)
    out = []
    p, n = int(s["positive_layers"]) * 2, int(s["negative_layers"]) * 2
    if p:
        out.append((aabb(16, 8, p, 0, 8, 16 - p), "positive_layers"))
    if n:
        out.append((aabb(16, 8, n, 0, 0, 16 - n), "negative_layers"))
    return each(out, directions, s["facing"])


# ---- Create 6.0.10 (AllShapes.java)

def _from_north(boxes, facing):
    """Rotate boxes modelled for NORTH to a horizontal facing (VoxelShaper.forHorizontal(NORTH))."""
    return [(rot_y(b, Y_ROT[facing] - 180), t) for b, t in boxes]


def _from_up(b, facing):
    """VoxelShaper.forDirectional(UP): the UP model's bottom face goes to the side opposite facing."""
    return {"up": b, "down": flip(b, "y"), "north": rot_x(b, 90), "south": rot_x(b, -90),
            "east": rot_z(b, 90), "west": rot_z(b, -90)}[facing]


def copycat_panel(s):  # CASING_3PX = shape(0, 0, 0, 16, 3, 16).forDirectional()
    return [(_from_up((0, 0, 0, 16, 3, 16), s["facing"]), None)]


def copycat_step(s):  # STEP_BOTTOM / STEP_TOP, modelled for SOUTH
    b = (0, 0, 8, 16, 8, 16) if s["half"] == "bottom" else (0, 8, 8, 16, 16, 16)
    return [(rot_y(b, Y_ROT[s["facing"]]), None)]


def controls(s):  # CONTROLS = shape(0,0,6,16,16,16).add(0,0,4,16,2,16).forHorizontal(NORTH)
    return _from_north([((0, 0, 6, 16, 16, 16), None), ((0, 0, 4, 16, 2, 16), "#2b2b2b")], s["facing"])


def seat(s):  # SEAT = cuboid(0, 0, 0, 16, 8, 16)
    return [((0, 0, 0, 16, 8, 16), None)]


DOOR_BOXES = {"east": (0, 0, 0, 3, 16, 16), "south": (0, 0, 0, 16, 16, 3), "west": (13, 0, 0, 16, 16, 16),
              "north": (0, 0, 13, 16, 16, 16)}  # vanilla DoorBlock closed boxes, by facing


def door(s):
    """vanilla DoorBlock closed boxes; Create's SlidingDoorBlock uses them while closed and visible
    (SlidingDoorBlock.java:95-97). Plain colour, used for the copycat doors."""
    return [(DOOR_BOXES[s["facing"]], None)]


# create:train_door face, read from Create 6.0.10 textures train_door_top.png / train_door_bottom.png
# (16x16, averaged per region): brass frame #F0CF7B with a dark outer edge, slate panel #32383B, a tall
# window across the middle with a pale frame #ACD4D9 (34 + 6 transparent pixels).
TRAIN_DOOR_FACE = {  # (u0, v0, u1, v1) in pixels, snapped to the 2-pixel voxel grid so the pieces tile
    "lower": [((0, 0, 2, 16), "#8A7444"), ((14, 0, 16, 16), "#8A7444"), ((2, 0, 14, 2), "#8A7444"),
              ((2, 2, 14, 14), "#32383B"), ((2, 14, 4, 16), "#32383B"), ((12, 14, 14, 16), "#32383B"),
              ((4, 14, 12, 16), "glass#ACD4D9")],
    "upper": [((0, 0, 2, 16), "#8A7444"), ((14, 0, 16, 16), "#8A7444"), ((2, 14, 14, 16), "#8A7444"),
              ((2, 0, 4, 14), "#32383B"), ((12, 0, 14, 14), "#32383B"), ((4, 10, 12, 14), "#32383B"),
              ((4, 0, 12, 10), "glass#ACD4D9")],
}


def train_door(s):
    """The door slab of door(), painted with the texture regions of TRAIN_DOOR_FACE (u along the slab,
    v up). The pattern is symmetric, so hinge and facing need no mirroring."""
    x0, y0, z0, x1, y1, z1 = DOOR_BOXES[s["facing"]]
    along_x = (x1 - x0) == 16
    out = []
    for (u0, v0, u1, v1), tag in TRAIN_DOOR_FACE[s["half"]]:
        if along_x:
            out.append(((u0, v0, z0, u1, v1, z1), tag))
        else:
            out.append(((x0, v0, u0, x1, v1, u1), tag))
    return out


def bogey(s):
    """Display only: Create draws the bogey as an animated model bigger than its block. This is a rough
    frame and two wheelsets so the previews show where the bogey sits; it spills into the next cells."""
    frame = [((-10, 3, 1, 26, 9, 3), None), ((-10, 3, 13, 26, 9, 15), None), ((-2, 6, 3, 18, 9, 13), None)]
    wheels = [((x, 0, 2, x + 8, 8, 4), "#1c1c1c") for x in (-6, 14)] + \
             [((x, 0, 12, x + 8, 8, 14), "#1c1c1c") for x in (-6, 14)]
    boxes = frame + wheels
    if s["axis"] == "z":
        boxes = [(rot_y(b, 90), t) for b, t in boxes]
    return boxes


# ---- vanilla (models from memory; preview only)

def pane(s):
    out = [((7, 0, 7, 9, 16, 9), "glass")]
    # arms run to the centre so the voxelised pane has no gap next to the post
    arms = {"north": (7, 0, 0, 9, 16, 8), "south": (7, 0, 8, 9, 16, 16),
            "west": (0, 0, 7, 8, 16, 9), "east": (8, 0, 7, 16, 16, 9)}
    out += [(b, "glass") for side, b in arms.items() if s[side] == "true"]
    return out


def bars(s):
    """Iron bars: the pane shape, drawn see-through (the game draws a lattice)."""
    return [(b, "glass#8C8C8C") for b, _ in pane(s)]


def stairs(s):
    half, facing, shape = s["half"], s["facing"], s["shape"]
    # quarters of the upper half, modelled for facing north (high side north)
    nw, ne, sw, se = (0, 8, 0, 8, 16, 8), (8, 8, 0, 16, 16, 8), (0, 8, 8, 8, 16, 16), (8, 8, 8, 16, 16, 16)
    tops = {"straight": [nw, ne], "outer_left": [nw], "outer_right": [ne],
            "inner_left": [nw, ne, sw], "inner_right": [nw, ne, se]}[shape]
    boxes = [(0, 0, 0, 16, 8, 16)] + tops
    boxes = [rot_y(b, Y_ROT[facing] - 180) for b in boxes]
    return [(flip(b, "y", half == "top"), None) for b in boxes]


def fence(s):
    out = [((6, 0, 6, 10, 16, 10), None)]
    rails = {"north": (7, 0, 0, 9, 0, 6), "south": (7, 0, 10, 9, 0, 16),
             "west": (0, 0, 7, 6, 0, 9), "east": (10, 0, 7, 16, 0, 9)}
    for side, (x0, _, z0, x1, _, z1) in rails.items():
        if s[side] == "true":
            out += [((x0, 6, z0, x1, 9, z1), None), ((x0, 12, z0, x1, 15, z1), None)]
    return out


def fence_gate(s):
    """vanilla FenceGateBlock, closed: posts at both ends and two rails, across the facing axis."""
    if s["open"] == "true":
        boxes = [((0, 5, 7, 2, 16, 9), None), ((14, 5, 7, 16, 16, 9), None)]
    else:
        boxes = [((0, 5, 7, 2, 16, 9), None), ((14, 5, 7, 16, 16, 9), None),
                 ((2, 6, 7, 14, 9, 9), None), ((2, 12, 7, 14, 15, 9), None)]
    if s["in_wall"] == "true":
        boxes = [((x0, y0 - 3, z0, x1, y1 - 3, z1), t) for (x0, y0, z0, x1, y1, z1), t in boxes]
    return _from_north(boxes, s["facing"])


def wall(s):
    out = [((4, 0, 4, 12, 16, 12), None)] if s["up"] == "true" else []
    arms = {"north": (5, 0, 0, 11, 0, 8), "south": (5, 0, 8, 11, 0, 16),
            "west": (0, 0, 5, 8, 0, 11), "east": (8, 0, 5, 16, 0, 11)}
    for side, (x0, _, z0, x1, _, z1) in arms.items():
        if s[side] != "none":
            out.append(((x0, 0, z0, x1, 14 if s[side] == "low" else 16, z1), None))
    return out


def trapdoor(s):
    if s["open"] == "true":
        return _from_north([((0, 0, 13, 16, 16, 16), None)], s["facing"])
    return [((0, 0, 0, 16, 3, 16) if s["half"] == "bottom" else (0, 13, 0, 16, 16, 16), None)]


def ladder(s):
    return _from_north([((0, 0, 13, 16, 16, 16), None)], s["facing"])


def button(s):
    face, facing = s["face"], s["facing"]
    if face == "wall":
        return _from_north([((5, 6, 14, 11, 10, 16), None)], facing)
    b = (5, 0, 6, 11, 2, 10) if facing in ("north", "south") else (6, 0, 5, 10, 2, 11)
    return [(flip(b, "y", face == "ceiling"), None)]


def plate(s):
    return [((1, 0, 1, 15, 1, 15), None)]


def chain(s):
    return each([((6.5, 6.5, 0, 9.5, 9.5, 16), None)], axes, s["axis"])


def rod(s):  # lightning rod / end rod: a column along the facing axis
    b = (6, 0, 6, 10, 16, 10)
    return [(_from_up(b, s["facing"]), None)]


def lantern(s):
    if s["hanging"] == "true":
        return [((5, 1, 5, 11, 8, 11), None), ((6, 8, 6, 10, 10, 10), "#3a3a3a")]
    return [((5, 0, 5, 11, 7, 11), None), ((6, 7, 6, 10, 9, 10), "#3a3a3a")]


def carpet(s):
    return [((0, 0, 0, 16, 1, 16), None)]


def vslab(s):
    return [({"bottom": (0, 0, 0, 16, 8, 16), "top": (0, 8, 0, 16, 16, 16), "double": FULL}[s["type"]], None)]


def full(s):
    return [(FULL, None)]


def full_glass(s):
    return [(FULL, "glass")]


# ---- registry

@dataclass(frozen=True)
class ShapeDef:
    fn: object
    props: dict  # geometric property -> allowed values
    extra: dict = field(default_factory=dict)  # other properties -> allowed values (first is the default)
    kind: str = "plain"  # plain | single (Copycats+ single) | multi (Copycats+ multistate) | create_copycat
    parts: tuple = ()  # storage parts of a multistate block


WL = {"waterlogged": BOOL}
H4 = {"facing": HORIZONTAL}
SIDES = {k: BOOL for k in ("north", "south", "west", "east")}
DOOR_PROPS = {"facing": HORIZONTAL, "half": ("lower", "upper")}
DOOR_EXTRA = {"hinge": ("left", "right"), "open": BOOL, "powered": BOOL}
BYTE_PROPS = {p: BOOL for p in BYTE_PARTS.values()}
PANEL_PROPS = {"facing": DIRECTIONS, **{p: BOOL for p in _PANEL_PART.values()}}
HALF_LAYER_PARTS = ("positive_layers", "negative_layers")


def _cc(fn, props, extra=WL):
    return ShapeDef(fn, props, extra, "single")


def _multi(fn, props, parts):
    return ShapeDef(fn, props, WL, "multi", parts)


SHAPES = {
    # Copycats+ single material (CCBlockEntityTypes.COPYCAT validBlocks)
    "copycats:copycat_block": _cc(full, {}, {}),
    "copycats:copycat_ghost_block": _cc(full, {}, {}),
    "copycats:copycat_slope": _cc(slope, {"facing": HORIZONTAL, "half": HALVES}),
    "copycats:copycat_vertical_slope": _cc(vertical_slope, {"facing": HORIZONTAL}),
    "copycats:copycat_slope_layer": _cc(slope_layer, {"facing": HORIZONTAL, "half": HALVES, "layers": LAYERS}),
    "copycats:copycat_layer": _cc(layer, {"facing": DIRECTIONS, "layers": LAYERS}),
    "copycats:copycat_slice": _cc(slice_, {"facing": HORIZONTAL, "half": HALVES, "layers": LAYERS}),
    "copycats:copycat_vertical_slice": _cc(vertical_slice, {"facing": HORIZONTAL, "layers": LAYERS}),
    "copycats:copycat_corner_slice": _cc(corner_slice, {"facing": HORIZONTAL, "half": HALVES, "layers": LAYERS}),
    "copycats:copycat_half_panel": _cc(half_panel, {"facing": DIRECTIONS, "offset": HORIZONTAL}),
    "copycats:copycat_beam": _cc(beam, {"axis": AXES}),
    "copycats:copycat_vertical_step": _cc(vertical_step, {"facing": HORIZONTAL}),
    "copycats:copycat_vertical_stairs": _cc(vertical_stairs, {
        "facing": HORIZONTAL, "side": ("left", "right"),
        "vertical_stair_shape": ("straight", "outer_top", "outer_bottom", "inner_top", "inner_bottom")}),
    "copycats:copycat_stairs": _cc(stairs, {"facing": HORIZONTAL, "half": HALVES, "shape": (
        "straight", "inner_left", "inner_right", "outer_left", "outer_right")}),
    "copycats:copycat_flat_pane": _cc(flat_pane, {"axis": AXES}),
    "copycats:copycat_pane": _cc(lambda st: [(b, None) for b, _ in pane(st)], SIDES),
    "copycats:copycat_wall": _cc(wall, {"up": BOOL, **{k: ("none", "low", "tall") for k in
                                                       ("north", "south", "west", "east")}}),
    "copycats:copycat_fence": _cc(fence, SIDES),
    "copycats:copycat_fence_gate": _cc(fence_gate, {"facing": HORIZONTAL, "open": BOOL, "in_wall": BOOL},
                                       {"powered": BOOL}),
    "copycats:copycat_trapdoor": _cc(trapdoor, {"facing": HORIZONTAL, "half": HALVES, "open": BOOL},
                                     {"powered": BOOL, "waterlogged": BOOL}),
    "copycats:copycat_iron_trapdoor": _cc(trapdoor, {"facing": HORIZONTAL, "half": HALVES, "open": BOOL},
                                          {"powered": BOOL, "waterlogged": BOOL}),
    "copycats:copycat_ladder": _cc(ladder, H4, {"waterlogged": BOOL, "rails": ("true", "false"),
                                               "steps": ("true", "false")}),
    "copycats:copycat_stone_button": _cc(button, {"face": ("wall", "floor", "ceiling"), "facing": HORIZONTAL},
                                         {"powered": BOOL}),
    "copycats:copycat_wooden_button": _cc(button, {"face": ("wall", "floor", "ceiling"), "facing": HORIZONTAL},
                                          {"powered": BOOL}),
    "copycats:copycat_stone_pressure_plate": _cc(plate, {}, {"powered": BOOL}),
    "copycats:copycat_wooden_pressure_plate": _cc(plate, {}, {"powered": BOOL}),
    "copycats:copycat_light_weighted_pressure_plate": _cc(plate, {}, {"power": tuple(map(str, range(16)))}),
    "copycats:copycat_heavy_weighted_pressure_plate": _cc(plate, {}, {"power": tuple(map(str, range(16)))}),
    # Copycats+ multistate (CCBlockEntityTypes.MULTI_STATE_COPYCAT validBlocks; copycat_board is banned)
    "copycats:copycat_slab": _multi(slab, {"axis": AXES, "type": ("bottom", "top", "double")}, ("top", "bottom")),
    "copycats:copycat_byte": _multi(byte, BYTE_PROPS, tuple(BYTE_PARTS.values())),
    "copycats:copycat_byte_panel": _multi(byte_panel, PANEL_PROPS, tuple(_PANEL_PART.values())),
    "copycats:copycat_half_layer": _multi(half_layer, {"axis": ("x", "z"), "half": HALVES,
                                                       "positive_layers": LAYERS0, "negative_layers": LAYERS0},
                                          HALF_LAYER_PARTS),
    "copycats:copycat_vertical_half_layer": _multi(vertical_half_layer, {
        "facing": HORIZONTAL, "positive_layers": LAYERS0, "negative_layers": LAYERS0}, HALF_LAYER_PARTS),
    "copycats:copycat_stacked_half_layer": _multi(stacked_half_layer, {
        "facing": HORIZONTAL, "positive_layers": LAYERS0, "negative_layers": LAYERS0}, HALF_LAYER_PARTS),
    # Create copycats (block entity id create:copycat)
    "create:copycat_panel": ShapeDef(copycat_panel, {"facing": DIRECTIONS}, WL, "create_copycat"),
    "create:copycat_step": ShapeDef(copycat_step, {"facing": HORIZONTAL, "half": HALVES}, WL, "create_copycat"),
    # Create train parts (AllBlocks.java: small_bogey, controls, *_seat, train_door, ...)
    "create:small_bogey": ShapeDef(bogey, {"axis": ("x", "z")}, WL),
    "create:controls": ShapeDef(controls, H4, {"open": BOOL, "waterlogged": BOOL, "virtual": BOOL}),
    "create:train_door": ShapeDef(train_door, DOOR_PROPS, {**DOOR_EXTRA, "visible": ("true", "false")}),
    "create:framed_glass_door": ShapeDef(door, DOOR_PROPS, {**DOOR_EXTRA, "visible": ("true", "false")}),
    "create:andesite_door": ShapeDef(door, DOOR_PROPS, {**DOOR_EXTRA, "visible": ("true", "false")}),
    "copycats:copycat_door": _cc(door, DOOR_PROPS, DOOR_EXTRA),
    "copycats:copycat_iron_door": _cc(door, DOOR_PROPS, DOOR_EXTRA),
    # vanilla
    "minecraft:glass_pane": ShapeDef(pane, SIDES, WL),
    "minecraft:iron_bars": ShapeDef(bars, SIDES, WL),
    "minecraft:chain": ShapeDef(chain, {"axis": AXES}, WL),
    "minecraft:lightning_rod": ShapeDef(rod, {"facing": DIRECTIONS}, {"powered": BOOL, "waterlogged": BOOL}),
    "minecraft:end_rod": ShapeDef(rod, {"facing": DIRECTIONS}),
    "minecraft:lantern": ShapeDef(lantern, {"hanging": BOOL}, WL),
    "minecraft:soul_lantern": ShapeDef(lantern, {"hanging": BOOL}, WL),
    "minecraft:iron_trapdoor": ShapeDef(trapdoor, {"facing": HORIZONTAL, "half": HALVES, "open": BOOL},
                                        {"powered": BOOL, "waterlogged": BOOL}),
    "minecraft:smooth_stone_slab": ShapeDef(vslab, {"type": ("bottom", "top", "double")}, WL),
}

COLORS_16 = ("white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray", "light_gray",
             "cyan", "purple", "blue", "brown", "green", "red", "black")
for _c in COLORS_16:
    SHAPES[f"minecraft:{_c}_stained_glass_pane"] = ShapeDef(pane, SIDES, WL)
    SHAPES[f"minecraft:{_c}_stained_glass"] = ShapeDef(full_glass, {})
    SHAPES[f"minecraft:{_c}_carpet"] = ShapeDef(carpet, {})
    SHAPES[f"create:{_c}_seat"] = ShapeDef(seat, {}, WL)
    for _kind in ("concrete", "terracotta", "wool"):
        SHAPES[f"minecraft:{_c}_{_kind}"] = ShapeDef(full, {})
for _b in ("iron_block", "smooth_stone", "quartz_block", "smooth_quartz", "stone", "polished_andesite",
           "terracotta", "glowstone", "sea_lantern", "andesite", "polished_blackstone", "blackstone"):
    SHAPES[f"minecraft:{_b}"] = ShapeDef(full, {})
SHAPES["minecraft:glass"] = ShapeDef(full_glass, {})
SHAPES["minecraft:tinted_glass"] = ShapeDef(full_glass, {})
for _b in ("railway_casing", "andesite_casing", "brass_casing"):
    SHAPES[f"create:{_b}"] = ShapeDef(full, {})


def kind_of(block):
    return SHAPES[block].kind


def full_state(block, state):
    """Validate a state and fill the defaults of missing properties. Returns a dict of strings."""
    if block not in SHAPES:
        raise ValueError(f"unknown block {block}")
    d = SHAPES[block]
    allowed = {**d.props, **d.extra}
    out = {}
    for k, v in state.items():
        if k not in allowed:
            raise ValueError(f"{block} has no property {k}")
        if v not in allowed[k]:
            raise ValueError(f"{block}[{k}={v}] is not one of {allowed[k]}")
        out[k] = v
    for k, values in d.props.items():
        if k not in out:
            raise ValueError(f"{block} needs property {k}")
    for k, values in d.extra.items():
        out.setdefault(k, values[0])
    return out


def states_of(block):
    d = SHAPES[block]
    keys = list(d.props)
    for values in itertools.product(*(d.props[k] for k in keys)):
        yield full_state(block, dict(zip(keys, values)))


def parts_of(block, state):
    """Storage parts that exist in this state (multistate only)."""
    return {t for _, t in shape_boxes(block, state) if t in SHAPES[block].parts}


def shape_boxes(block, state):
    s = full_state(block, state)
    return [(norm(b), t) for b, t in SHAPES[block].fn(s)]


def _range(lo, hi, clip):
    if clip:
        lo, hi = max(lo, 0), min(hi, 16)
    if hi <= lo:
        return range(0)
    a = floor((lo - 1) / 2) + 1
    b = ceil((hi - 1) / 2)
    if b <= a:
        # thin box: keep every voxel it covers at least half of (both, when it straddles a boundary),
        # so the rounding stays mirror-symmetric; a box thinner than that keeps the voxel it is in
        ks = [k for k in range(floor(lo / 2), ceil(hi / 2)) if min(hi, 2 * k + 2) - max(lo, 2 * k) >= 1]
        if not ks:
            ks = [min(max(floor((lo + hi) / 4), 0), 7) if clip else floor((lo + hi) / 4)]
        return range(ks[0], ks[-1] + 1)
    return range(a, b)


@lru_cache(maxsize=None)
def _voxels(block, key):
    state = dict(key)
    clip = block != "create:small_bogey"  # the bogey preview is allowed to spill into neighbours
    out = {}
    for (x0, y0, z0, x1, y1, z1), tag in shape_boxes(block, state):
        for x in _range(x0, x1, clip):
            for y in _range(y0, y1, clip):
                for z in _range(z0, z1, clip):
                    out[(x, y, z)] = tag
    return out


def voxels(block, state):
    """{(x, y, z) voxel within the block (0..7): tag}. Raises ValueError on an invalid state."""
    s = full_state(block, state)
    geo = tuple(sorted((k, v) for k, v in s.items() if k in SHAPES[block].props))
    return _voxels(block, geo)
