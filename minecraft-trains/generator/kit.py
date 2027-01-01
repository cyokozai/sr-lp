"""Car parts built from Copycats+ shapes. Every part returns a list of Placement.

Car frame (one car, before it is laid into a train):
  x 0..34 along the car (x=0 is the front of a lead car), y 0..6 (y=0 is the bogey level, one block
  above the rail; the floor top is the top of y=1), z 0..4 across (z=0 north side, z=4 south side).
  Only the pantograph may go to y>=7: PANTO_IDS blocks, or copycats in one piece that hangs on y=6 and
  is at most PANTO_MAX_WIDTH blocks long (raised_errors()).

Orientation is never guessed by hand: helpers such as chamfer() and face_panel() pick the blockstate
by asking the shape table which state fills or leaves the voxels they need. mirror_x() and turn()
transform placements the same way, so a lead car built at x=0 can be turned for the other end.
"""

from dataclasses import dataclass
from functools import lru_cache

from .blocks import FORBIDDEN, MATERIALS, is_copycat
from .shapes import BYTE_PARTS, SHAPES, full_state, kind_of, parts_of, states_of, voxels

LENGTH, HEIGHT, WIDTH = 35, 7, 5
BOGEY_X = (6, 28)
BOGEY_Z = 2
PANTO_IDS = frozenset({"minecraft:iron_bars", "minecraft:chain", "minecraft:lightning_rod",
                       "minecraft:end_rod", "minecraft:iron_trapdoor", "copycats:copycat_flat_pane"})
PANTO_MAX_WIDTH = 5  # blocks along x that one raised copycat piece may span

OPPOSITE = {"north": "south", "south": "north", "east": "west", "west": "east", "up": "down", "down": "up"}
NORMAL = {"north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0),
          "up": (0, 1, 0), "down": (0, -1, 0)}


def mat(name):
    return name if ":" in name else f"minecraft:{name}"


def _s(v):
    return str(v).lower() if isinstance(v, bool) else str(v)


@dataclass(frozen=True)
class Placement:
    """One block in car coordinates. material: single-material copycat. materials: multistate part ->
    material. state is the full blockstate (defaults filled) as sorted (key, value) string pairs."""
    pos: tuple
    id: str
    state: tuple = ()
    material: str = None
    materials: tuple = ()

    def __post_init__(self):
        if self.id in FORBIDDEN:
            raise ValueError(f"{self.id} is forbidden (schematic crash issues)")
        state = full_state(self.id, dict(self.state))
        object.__setattr__(self, "state", tuple(sorted(state.items())))
        kind = kind_of(self.id)
        if kind in ("single", "create_copycat"):
            if self.material not in MATERIALS or self.materials:
                raise ValueError(f"{self.id} at {self.pos} needs one allowed material, got {self.material}")
        elif kind == "multi":
            parts = parts_of(self.id, state)
            got = dict(self.materials)
            if self.material is not None or set(got) != parts:
                raise ValueError(f"{self.id} at {self.pos}: materials {sorted(got)} must cover parts {sorted(parts)}")
            for m in got.values():
                if m not in MATERIALS:
                    raise ValueError(f"{self.id} at {self.pos}: material {m} is not an allowed full cube")
        elif self.material is not None or self.materials:
            raise ValueError(f"{self.id} is not a copycat and takes no material")

    @property
    def props(self):
        return dict(self.state)

    def moved(self, dx=0, dy=0, dz=0):
        x, y, z = self.pos
        return Placement((x + dx, y + dy, z + dz), self.id, self.state, self.material, self.materials)


def place(pos, block, material=None, materials=None, **state):
    block = mat(block)
    return Placement(tuple(pos), block, tuple((k, _s(v)) for k, v in state.items()),
                     mat(material) if material else None,
                     tuple(sorted((k, mat(v)) for k, v in (materials or {}).items())))


def cc(kind, pos, material, **state):
    """Single-material Copycats+ block, e.g. cc("slope", (3, 5, 0), "orange_concrete", facing="south", half="bottom")."""
    return place(pos, f"copycats:copycat_{kind}", material, **state)


def multi(kind, pos, materials, **state):
    return place(pos, f"copycats:copycat_{kind}", None, materials, **state)


# ---- orientation by geometry

def _vox(block, state):
    return voxels(block, state)


def oriented(block, pos, material=None, materials_by_region=None, solid=(), empty=(), **fixed):
    """First state of `block` (with `fixed` props) whose voxels include every `solid` voxel and none of
    the `empty` voxels (voxel coords 0..7). Raises if no state fits."""
    block = mat(block)
    fixed = {k: _s(v) for k, v in fixed.items()}
    for state in states_of(block):
        if any(state.get(k) != v for k, v in fixed.items() if k in SHAPES[block].props):
            continue
        vox = _vox(block, state)
        if all(p in vox for p in solid) and not any(p in vox for p in empty):
            extra = {k: v for k, v in fixed.items() if k not in SHAPES[block].props}
            return place(pos, block, material, None, **{**state, **extra})
    raise ValueError(f"no state of {block} fills {solid} and leaves {empty} with {fixed}")


def _corner_voxel(normals, inner=False):
    """Voxel at the corner of a cell that the outward normals point to (or the opposite corner)."""
    c = [3, 3, 3]
    for n in normals:
        for i, d in enumerate(NORMAL[n]):
            if d:
                c[i] = (7 if d > 0 else 0) if not inner else (0 if d > 0 else 7)
    return tuple(c)


def chamfer(pos, normals, material):
    """Vertical 45-degree chamfer: copycat_vertical_slope with the outer corner (where both horizontal
    outward normals point) cut away. normals e.g. ("west", "north") for the front-left corner of car 1."""
    out_c = _corner_voxel(normals)
    in_c = _corner_voxel(normals, inner=True)
    return oriented("copycats:copycat_vertical_slope", pos, mat(material), solid=[in_c], empty=[out_c])


def bevel(pos, rise_toward, material, half="bottom"):
    """Full 45-degree copycat_slope rising toward `rise_toward` (its high side)."""
    return cc("slope", pos, material, facing=rise_toward, half=half)


def face_layer(pos, normal, material, layers=1):
    """A copycat_layer against the cell face whose outward normal is `normal`."""
    return cc("layer", pos, material, facing=OPPOSITE[normal], layers=layers)


_RIGHT = {"west": (0, 0, 1), "east": (0, 0, -1), "north": (-1, 0, 0), "south": (1, 0, 0)}


@lru_cache(maxsize=None)
def _panel_parts(normal):
    """Viewer-relative quarter name ('tl','tr','bl','br', seen from outside) -> byte_panel part."""
    right = _RIGHT[normal]
    all_on = {p: "true" for p in ("top_left", "top_right", "bottom_left", "bottom_right")}
    vox = voxels("copycats:copycat_byte_panel", {"facing": normal, **all_on})
    out = {}
    for part in all_on:
        pts = [v for v, t in vox.items() if t == part]
        cx = sum(sum(a * b for a, b in zip(v, right)) for v in pts) / len(pts)
        cy = sum(v[1] for v in pts) / len(pts)
        mid = sum(3.5 * abs(r) * (1 if r > 0 else -1) for r in right)
        out[("t" if cy > 3.5 else "b") + ("r" if cx > mid else "l")] = part
    return out


def face_panel(pos, normal, base, **quarters):
    """copycat_byte_panel on the face with outward `normal`. quarters tl/tr/bl/br (as seen from outside)
    override the base material, e.g. face_panel(p, "west", "black_concrete", bl="white_concrete")."""
    names = _panel_parts(normal)
    materials = {names[q]: quarters.get(q, base) for q in ("tl", "tr", "bl", "br")}
    return multi("byte_panel", pos, materials, facing=normal,
                 **{p: True for p in materials})


def stacked(pos, anchor, top, bottom, top_layers=2, bottom_layers=2):
    """copycat_stacked_half_layer anchored at the face whose outward normal is `anchor`: two half-height
    plates with their own material and depth (layers 1..8, 8 = the full cell)."""
    return multi("stacked_half_layer", pos, {"positive_layers": top, "negative_layers": bottom},
                 facing=anchor, positive_layers=top_layers, negative_layers=bottom_layers)


def _viewer_uv(normal, v):
    """(right, up) position of voxel v on the face with outward `normal`, as seen from outside, plus
    its depth from that face (0 = at the face)."""
    right = _RIGHT[normal]
    r = sum(((v[i] if right[i] > 0 else 7 - v[i]) if right[i] else 0) for i in range(3))
    n = NORMAL[normal]
    d = sum(((7 - v[i]) if n[i] > 0 else v[i]) if n[i] else 0 for i in range(3))
    return r, v[1], d


@lru_cache(maxsize=None)
def _byte_parts(normal):
    """(front?, quarter) -> copycat_byte property, for the face with outward `normal`."""
    out = {}
    for (ex, top, south), prop in BYTE_PARTS.items():
        v = (ex * 4 + 1, top * 4 + 1, south * 4 + 1)
        r, u, d = _viewer_uv(normal, v)
        out[(d < 4, ("t" if u >= 4 else "b") + ("r" if r >= 4 else "l"))] = prop
    return out


def relief(pos, normal, base, front=None, back=None):
    """copycat_byte as a two-depth face: eight 1/2-block cubes. The front quarters (tl/tr/bl/br as seen
    from outside) are flush with the face, the back ones half a block deep. Every front quarter is
    `base` unless `front` names it: a material, or None to leave it open so the back quarter shows as
    a recess (lamp housings, display windows). Back quarters exist only where `back` names them."""
    front = {**{q: base for q in ("tl", "tr", "bl", "br")}, **(front or {})}
    names = _byte_parts(normal)
    materials = {names[(True, q)]: m for q, m in front.items() if m}
    materials.update({names[(False, q)]: m for q, m in (back or {}).items() if m})
    return multi("byte", pos, materials, **{p: p in materials for p in BYTE_PARTS.values()})


def octants(pos, materials):
    """copycat_byte from {(east, top, south): material} with each key 0 or 1, for cells that need a
    hand-made 1/2-block shape (stepped corners). relief() is the face-relative form."""
    names = {k: v for k, v in BYTE_PARTS.items()}
    mats = {names[tuple(int(b) for b in k)]: m for k, m in materials.items()}
    return multi("byte", pos, mats, **{p: p in mats for p in BYTE_PARTS.values()})


def face_halves(pos, normal, top, bottom, top_depth=8, bottom_depth=8):
    """Top and bottom half of a face, each its own material and depth in 1/8 (8 = flush with the face,
    7 = set back by 1/8). copycat_stacked_half_layer anchored at the opposite (inner) face."""
    return stacked(pos, OPPOSITE[normal], top, bottom, top_depth, bottom_depth)


@lru_cache(maxsize=None)
def _side_parts(normal):
    anchor = OPPOSITE[normal]
    vox = voxels("copycats:copycat_vertical_half_layer",
                 {"facing": anchor, "positive_layers": "8", "negative_layers": "8"})
    pos_r = [(_viewer_uv(normal, v)[0]) for v, t in vox.items() if t == "positive_layers"]
    return ("positive_layers", "negative_layers") if sum(pos_r) / len(pos_r) < 3.5 else \
        ("negative_layers", "positive_layers")


def face_sides(pos, normal, left, right, left_depth=8, right_depth=8):
    """Left and right half of a face (as seen from outside), each its own material and depth in 1/8.
    copycat_vertical_half_layer anchored at the inner face."""
    lp, rp = _side_parts(normal)
    depth = {lp: left_depth, rp: right_depth}
    return multi("vertical_half_layer", pos, {lp: left, rp: right}, facing=OPPOSITE[normal],
                 positive_layers=depth["positive_layers"], negative_layers=depth["negative_layers"])


def pane(pos, glass, along):
    """Glass pane running along axis 'x' or 'z' (arms on both ends)."""
    x = along == "x"
    return place(pos, glass, east=x, west=x, north=not x, south=not x)


# ---- transforms

NO_SEARCH = frozenset({"create:small_bogey"})  # preview shape spills out of the cell; axis is unchanged


def _transform_state(p, vfn):
    if p.id in NO_SEARCH:
        return dict(p.state), dict(p.materials)
    old = _vox(p.id, dict(p.state))
    want = {vfn(v): t for v, t in old.items()}
    props = SHAPES[p.id].props
    parts = SHAPES[p.id].parts
    best, best_score = None, 0.0
    for st in [dict(p.state)] + list(states_of(p.id)):
        new = _vox(p.id, st)
        partmap = {}
        consistent = True
        for v, t in want.items():
            if t in parts and v in new:
                if partmap.setdefault(t, new[v]) != new[v]:
                    consistent = False
                    break
        if not consistent or (parts and len(partmap) != len({t for t in want.values() if t in parts})):
            continue
        a = {(v, None if t in parts else t) for v, t in new.items()}
        b = {(v, None if t in parts else t) for v, t in want.items()}
        score = len(a & b) / len(a | b)
        if score > best_score + 1e-9:
            best, best_score = (st, partmap), score
        if score == 1.0:
            break
    # Copycats+ shapes are not all exact mirrors of each other (VERTICAL_SLOPE is offset by 1 px in
    # the source), so the closest state wins as long as it is nearly the same shape.
    if best is None or best_score < 0.8:
        raise ValueError(f"no state of {p.id} matches the transformed {dict(p.state)}")
    st, partmap = best
    merged = {**dict(p.state), **{k: v for k, v in st.items() if k in props}}
    mats = {partmap[k]: v for k, v in p.materials}
    return merged, mats


def _transform(placements, pfn, vfn, flip_hinge):
    out = []
    for p in placements:
        state, mats = _transform_state(p, vfn)
        if flip_hinge and "hinge" in state:
            state["hinge"] = {"left": "right", "right": "left"}[state["hinge"]]
        out.append(place(pfn(p.pos), p.id, p.material, mats or None, **state))
    return out


def mirror_x(placements, length=LENGTH):
    """Mirror front to back (x -> length-1-x). Left and right sides stay put."""
    return _transform(placements, lambda q: (length - 1 - q[0], q[1], q[2]),
                      lambda v: (7 - v[0], v[1], v[2]), True)


def turn(placements, length=LENGTH):
    """Rotate the car 180 degrees about the vertical axis (what a real car turned around looks like)."""
    return _transform(placements, lambda q: (length - 1 - q[0], q[1], WIDTH - 1 - q[2]),
                      lambda v: (7 - v[0], v[1], 7 - v[2]), False)


def assemble(*groups):
    """Merge placement lists; a later group replaces earlier blocks at the same position."""
    cells = {}
    for group in groups:
        for p in group:
            cells[p.pos] = p
    return [cells[k] for k in sorted(cells)]


# ---- livery

@dataclass(frozen=True)
class Livery:
    body: str                                 # main body colour
    roof: str = "light_gray_concrete"
    underframe: str = "gray_concrete"         # recessed lower edge and underfloor boxes
    equipment: str = "black_concrete"         # second underfloor colour
    face: str = None                          # front upper colour (None: body)
    pillar: str = None                        # window pillars (None: body)
    band_lo: str = None                       # band in the top half of the waist, under the windows
    band_hi: str = None                       # band in the bottom half of the shoulder, over the windows
    shoulder: str = None                      # sloped shoulder colour (None: body)
    door: str = "create:train_door"
    door_header: str = "gray_concrete"        # panel above a door; gray_concrete is close to the slate
                                              # panel of create:train_door (#32383B, from its texture)
    glass: str = "minecraft:gray_stained_glass_pane"
    front_glass: str = "minecraft:black_stained_glass_pane"  # cab windows read dark, as on the real cars
    seat: str = "create:blue_seat"
    ceiling: str = "white_concrete"
    floor: str = "minecraft:light_gray_concrete"
    lamp: str = "glowstone"                   # emits light in the game; the preview never shadows it
    tail: str = "red_concrete"

    def get(self, key):
        v = getattr(self, key)
        return v if v is not None else self.body


SIDE_Z = {"north": 0, "south": 4}
INWARD = {"north": "south", "south": "north"}


# ---- body parts

def side_wall(pattern, side, liv):
    """Rows y=1..4 of one side. pattern has one code per x (len 35):
      W window (pane y3-4)   P pillar (full block y3-4)   B blank panel (y3-4)
      D door leaf (use pairs 'DD')   d single crew door   . nothing (front or end module)
    y=1 is a skirt: body colour in the top half, a recessed underframe strip in the bottom half.
    y=2 is the waist (band_lo in its top half when set). Doors fill y=2-3 with a header at y=4."""
    if len(pattern) != LENGTH:
        raise ValueError(f"side pattern must be {LENGTH} long, got {len(pattern)}")
    z = SIDE_Z[side]
    inner = INWARD[side]
    out = []
    for x, code in enumerate(pattern):
        if code == ".":
            continue
        out.append(stacked((x, 1, z), inner, liv.body, liv.underframe, 8, 4))
        if code in "Dd":
            leaf = "left" if code == "d" or pattern[x - 1] != "D" else "right"
            for y, half in ((2, "lower"), (3, "upper")):
                out.append(place((x, y, z), liv.door, facing=inner, half=half, hinge=leaf))
            out.append(face_layer((x, 4, z), side, liv.door_header, 2))
            continue
        if liv.band_lo:
            out.append(stacked((x, 2, z), side, liv.band_lo, liv.body))
        else:
            out.append(face_layer((x, 2, z), side, liv.body, 2))
        for y in (3, 4):
            if code == "W":
                out.append(pane((x, y, z), liv.glass, "x"))
            elif code == "P":
                out.append(cc("block", (x, y, z), liv.get("pillar")))
            elif code == "B":
                out.append(face_layer((x, y, z), side, liv.body, 2))
            else:
                raise ValueError(f"unknown side code {code!r}")
    return out


def roof(liv, x0=0, x1=LENGTH - 1):
    """Roof over rows y=5..6 for x0..x1 (inclusive). Section, from the side wall inward:
      y=5, z=0/4: copycat_half_layer. Outer half: the letterboard in the body colour (band_hi when set)
                  up to y=5.5, its top is the rain gutter line. Inner half: roof colour up to y=6.
      y=6, z=1/3: copycat_slope_layer (2 layers) rising from y=6 to y=6.5 toward the centre.
      y=6, z=2:   copycat_layer (4 layers), the flat crown at y=6.5.
    The smoothed-normal shading in render.py reads this staircase as a rounded roof."""
    out = []
    eaves = liv.band_hi or liv.get("shoulder")
    for x in range(x0, x1 + 1):
        for side, z in SIDE_Z.items():
            outer, inner = ("negative_layers", "positive_layers") if z == 0 else ("positive_layers", "negative_layers")
            out.append(multi("half_layer", (x, 5, z), {outer: eaves, inner: liv.roof}, axis="z", half="bottom",
                             **{outer: 4, inner: 8}))
        out.append(cc("slope_layer", (x, 6, 1), liv.roof, facing="south", half="bottom", layers=2))
        out.append(cc("layer", (x, 6, 2), liv.roof, facing="up", layers=4))
        out.append(cc("slope_layer", (x, 6, 3), liv.roof, facing="north", half="bottom", layers=2))
    return out


def ceiling(liv, x0=1, x1=LENGTH - 2):
    return [cc("layer", (x, 5, z), liv.ceiling, facing="down", layers=1)
            for x in range(x0, x1 + 1) for z in (1, 2, 3)]


def floor(liv, x0=1, x1=LENGTH - 2):
    return [place((x, 1, z), liv.floor) for x in range(x0, x1 + 1) for z in (1, 2, 3)]


def bogies():
    return [place((x, 0, BOGEY_Z), "create:small_bogey", axis="x") for x in BOGEY_X]


def underfloor(boxes, liv=None):
    """Underfloor equipment hung from the floor at y=0. boxes: (x0, x1, z, layers, material) with
    x1 inclusive; layers 1..8 is the depth below the floor in 1/8 block. Keep clear of the bogeys."""
    out = []
    for x0, x1, z, layers, material in boxes:
        for x in range(x0, x1 + 1):
            if any(abs(x - b) <= 1 for b in BOGEY_X) and z in (1, 2, 3):
                raise ValueError(f"underfloor box at x={x} z={z} hits a bogey")
            out.append(cc("layer", (x, 0, z), material, facing="down", layers=layers))
    return out


def seats(pattern, liv):
    """Long seats along the windows (Create seats, so passengers can sit) and poles at the seat ends."""
    out = []
    for side, z in SIDE_Z.items():
        zi = 1 if z == 0 else 3
        for x, code in enumerate(pattern):
            if code == "W" and 3 <= x <= LENGTH - 3:
                out.append(place((x, 2, zi), liv.seat))
    return out


def poles(xs, liv=None):
    """Vertical grab poles (chains) at (x, z) from the floor to the ceiling (y=2..4)."""
    return [place((x, y, z), "minecraft:chain", axis="y") for x, z in xs for y in (2, 3, 4)]


def cab(controls_z=3, facing="east", x=1):
    """Train controls (needed to drive; facing must be along the track) and the driver's seat behind."""
    dx = 1 if facing == "east" else -1
    return [place((x, 2, controls_z), "create:controls", facing=facing),
            place((x + dx, 2, controls_z), "create:black_seat")]


def cab_partition(liv, x=3, material="gray_concrete", normal="west"):
    """Wall behind the cab (rows y=2..4, z=1..3) with a door in the middle, so the front glass does
    not look straight through the car."""
    inner = OPPOSITE[normal]
    out = [face_layer((x, y, z), normal, material, 1) for y in (2, 3, 4) for z in (1, 3)]
    out += [place((x, 2, 2), liv.door, facing=inner, half="lower", hinge="left"),
            place((x, 3, 2), liv.door, facing=inner, half="upper", hinge="left"),
            face_layer((x, 4, 2), normal, material, 1)]
    return out


def end_wall(liv, x=LENGTH - 1, normal="east", bellows="black_concrete"):
    """Car end with a gangway door in the middle and a bellows frame around it (rows y=1..5)."""
    inner = OPPOSITE[normal]
    out = [stacked((x, 1, z), inner, liv.body, liv.underframe, 8, 4) for z in range(5)]
    for y in (2, 3, 4):
        for z in (0, 4):
            out.append(cc("block", (x, y, z), liv.body))
        # bellows frame around the door: the quarters next to the door, up to the door top
        for z in (1, 3):
            frame = _door_side(normal, z, bellows)
            if y == 4:
                frame = {k: v for k, v in frame.items() if k.startswith("b")}
            out.append(face_panel((x, y, z), normal, liv.body, **frame))
    out.append(place((x, 2, 2), liv.door, facing=inner, half="lower", hinge="left"))
    out.append(place((x, 3, 2), liv.door, facing=inner, half="upper", hinge="left"))
    out.append(face_panel((x, 4, 2), normal, liv.body, bl=bellows, br=bellows))
    out += [face_layer((x, 5, z), normal, liv.body, 2) for z in (1, 2, 3)]
    return out


def _door_side(normal, z, material):
    """Quarters of a face panel at column z that touch the middle column (z=2), seen from outside."""
    toward_middle_is_right = (_RIGHT[normal][2] > 0) == (z < 2)
    side = "r" if toward_middle_is_right else "l"
    return {"t" + side: material, "b" + side: material}


# ---- front parts (x=0 face of a lead car; turn() the car for the other end)

def front_corners(x, ys, normal, material):
    """Chamfered front corners at z=0 and z=4 for the rows ys."""
    return [chamfer((x, y, z), (normal, side), material)
            for y in ys for side, z in SIDE_Z.items()]


def front_windows(x, ys, zs, liv):
    """Front glass, recessed half a block behind the face (pane in the middle of the cell)."""
    return [pane((x, y, z), liv.front_glass, "z") for y in ys for z in zs]


def front_skirt(x, liv, normal="west", material=None, layers=2):
    """Plate below the front at y=0 (z=1..3) with slanted ends, for cars that carry a skirt."""
    m = material or liv.underframe
    out = [face_layer((x, 0, z), normal, m, layers) for z in (1, 2, 3)]
    out += [chamfer((x, 0, z), (normal, side), m) for side, z in SIDE_Z.items()]
    return out


def coupler(x, material="gray_concrete", y=0, z=2, normal="west"):
    """Coupler at the car end: a copycat_beam along the track at mid height of y=0 (about 0.7 m above
    the rail at 1 block = 0.57 m), with its head as a 1/2-block cube flush with the end face."""
    return [cc("beam", (x, y, z), material, axis="x")]


def lower_front(x, liv, normal="west"):
    """Row y=1 of the face: skirt profile like the sides (body over a recessed underframe strip),
    chamfered corners. The coupler goes below it at y=0 (coupler())."""
    inner = OPPOSITE[normal]
    out = [stacked((x, 1, z), inner, liv.body, liv.underframe, 8, 4) for z in (1, 2, 3)]
    out += front_corners(x, (1,), normal, liv.body)
    out += coupler(x, normal=normal)
    return out


# ---- roof equipment

def ac_unit(x0, x1, material="iron_block", grille="light_gray_concrete"):
    """Packaged air conditioner (AU75-like) on the roof centre, y=6, z=1..3, x0..x1 inclusive.
    Sloped ends and sloped long sides; the middle cells use the grille colour."""
    out = []
    for x in range(x0, x1 + 1):
        end = "east" if x == x0 else "west" if x == x1 else None
        if end:
            out += [bevel((x, 6, z), end, material) for z in (1, 2, 3)]
            continue
        m = grille if x0 + 1 < x < x1 - 1 else material
        out.append(cc("slope_layer", (x, 6, 1), m, facing="south", half="bottom", layers=7))
        out.append(cc("block", (x, 6, 2), material))
        out.append(cc("slope_layer", (x, 6, 3), m, facing="north", half="bottom", layers=7))
    return out


def ventilator(x, z=2, material="light_gray_concrete"):
    """Small roof ventilator replacing the crown cell (x, 6, z): a box from the roof to y=6.875, which
    stands 3/8 block above the crown at the centre."""
    return [cc("layer", (x, 6, z), material, facing="up", layers=7)]


def panto_base(x0, x1, material="gray_concrete"):
    return [cc("layer", (x, 6, z), material, facing="up", layers=2) for x in range(x0, x1 + 1) for z in (1, 2, 3)]


def _wedge(pos, material, thick, layers, half):
    """copycat_slope_layer as one half of a frame arm: a wedge `layers`/4 block high at its `thick` end
    ("east" or "west") and a point at the other, standing on the cell floor (half="bottom") or hanging
    from its ceiling (half="top")."""
    t, p = (7, 0) if thick == "east" else (0, 7)
    a, b = (0, 1) if half == "bottom" else (7, 6)
    return oriented("copycats:copycat_slope_layer", pos, mat(material), solid=[(t, a, 3), (t, b, 3)],
                    empty=[(p, b, 3)], half=half, layers=layers)


def diamond_pantograph(x, frame="smooth_stone", shoe="iron_block", insulator="white_concrete",
                       base="gray_concrete", sides=("west", "east"), zs=(1, 3)):
    """Diamond pantograph (PS16 / PS21 half raised) standing on its own panto_base(x-2, x+1).
    The centre line runs along the west face of cell x, so the part spans x-2..x+1 (4 blocks).

    Seen from the side, each of the two frames (z=1 and z=3) is a rhombus of thin copycat_slope_layer
    wedges: the foot at y=7.0 on the centre line, the knees at y=8.0 two blocks out, the top at y=9.0.
    Each arm is two wedges that overlap where they meet, one standing under the arm line and one
    hanging over it, so the arm is at most 3/4 block thick at its middle and a point at its ends, and
    the rhombus stays open inside.
      y=6  the base plate; under the foot of each frame an insulator half a block wide rises from it
           (copycat_half_layer: one half at the base's 2/8, the other full height)
      y=7  lower arms; a 2/8 cross tube joins the two frames at each knee
      y=8  upper arms
      y=9  the collector shoe across the car (z=0..4), a 4/8 x 2/8 bar on the centre line
    sides keeps one half only ("west" or "east"), zs moves or drops frames; single_arm_pantograph()
    is the one-sided form."""
    out = panto_base(x - 2, x + 1, base)
    for z in zs:
        out.append(_insulator((x - 1, 6, z), base, insulator, "east") if "west" in sides else
                   _insulator((x, 6, z), base, insulator, "west"))
        for side in sides:
            # inner: the column next to the centre line; outer: the knee column
            inner, outer, out_face, in_face = (x - 1, x - 2, "west", "east") if side == "west" else \
                (x, x + 1, "east", "west")
            out += [_wedge((inner, 7, z), frame, out_face, 3, "bottom"),  # lower arm, foot (x, 7.0) to knee
                    _wedge((outer, 7, z), frame, in_face, 2, "top"),
                    _wedge((outer, 8, z), frame, in_face, 2, "bottom"),   # upper arm, knee to top (x, 9.0)
                    _wedge((inner, 8, z), frame, out_face, 3, "top")]
    if len(zs) > 1:
        out += [_bar_z((x - 2 if side == "west" else x + 1, 7, 2), frame, side, "top") for side in sides]
    out += [_bar_z((x - 1, 9, z), shoe, "east", "bottom") for z in range(WIDTH)]
    out += [_bar_z((x, 9, z), shoe, "west", "bottom") for z in range(WIDTH)]
    return assemble(out)


def _bar_z(pos, material, side, half, layers=2):
    """copycat_slice: a square bar `layers`/8 thick running across the car (along z) on the `side`
    edge ("east" / "west") of the cell, at its top or bottom."""
    vx = 7 if side == "east" else 0
    vy = 7 if half == "top" else 0
    away = 7 - layers if side == "east" else layers
    return oriented("copycats:copycat_slice", pos, mat(material), solid=[(vx, vy, 0), (vx, vy, 7)],
                    empty=[(away, vy, 3)], half=half, layers=layers)


def _insulator(pos, base, insulator, face):
    """copycat_half_layer in a base cell: the half at `face` ("east" / "west", the pantograph's centre
    line) rises the full block in the insulator colour, the other half keeps the base's 2/8."""
    block = "copycats:copycat_half_layer"
    tall, low = ((7, 7, 3), (0, 7, 3)) if face == "east" else ((0, 7, 3), (7, 7, 3))
    for state in states_of(block):
        if {state["positive_layers"], state["negative_layers"]} != {"2", "8"} or state["half"] != "bottom":
            continue
        v = _vox(block, state)
        if tall in v and low not in v and (low[0], 0, 3) in v:
            return place(pos, block, None, {v[tall]: insulator, v[(low[0], 0, 3)]: base}, **state)
    raise ValueError(f"no copycat_half_layer state has a full-height {face} half")


def single_arm_pantograph(x, toward="east", frame="smooth_stone", shoe="iron_block", insulator="white_concrete",
                          base="gray_concrete"):
    """Single-arm pantograph (PS33 half raised): one side of diamond_pantograph(), a single frame on the
    roof centre (z=2) whose knee points `toward` ("east" or "west"), seen from the side as a "く"."""
    return diamond_pantograph(x, frame, shoe, insulator, base, sides=(toward,), zs=(2,))


# ---- bounds

def voxel_components(placements):
    """6-connected pieces of the placements at 1/8 resolution, as a list of sets of voxels (x, y, z)
    in car voxel coordinates (block * 8 + 0..7)."""
    solid = {}
    for p in placements:
        bx, by, bz = (c * 8 for c in p.pos)
        for vx, vy, vz in _vox(p.id, dict(p.state)):
            solid[(bx + vx, by + vy, bz + vz)] = p
    return _components(solid)


def _components(solid):
    seen, comps = set(), []
    for start in solid:
        if start in seen:
            continue
        seen.add(start)
        stack, comp = [start], set()
        while stack:
            v = stack.pop()
            comp.add(v)
            for dx, dy, dz in NORMAL.values():
                n = (v[0] + dx, v[1] + dy, v[2] + dz)
                if n in solid and n not in seen:
                    seen.add(n)
                    stack.append(n)
        comps.append(comp)
    return comps


_CUBE = tuple((a, b, c) for a in range(8) for b in range(8) for c in range(8))


def raised_errors(blocks):
    """Errors for the blocks at y>=HEIGHT. blocks: (pos, block id, state dict) in car coordinates.
    A raised block passes when it is in PANTO_IDS, or when it is a copycat in a raised piece (6-connected
    at 1/8 over all raised blocks) that touches a y=HEIGHT-1 block face to face and spans at most
    PANTO_MAX_WIDTH blocks along x. The bogey preview is left out (it spills out of its cell)."""
    errors = []
    raised, anchor = {}, set()
    for pos, bid, state in blocks:
        if bid == "create:small_bogey":
            continue
        x, y, z = pos
        if y == HEIGHT - 1:
            cell = voxels(bid, state) if bid in SHAPES else _CUBE
            anchor.update((x * 8 + vx, y * 8 + vy, z * 8 + vz) for vx, vy, vz in cell)
        elif y >= HEIGHT:
            if bid not in PANTO_IDS and not is_copycat(bid):
                errors.append(f"{bid} at {pos} is above y={HEIGHT - 1}; only pantograph parts may be")
                continue
            for vx, vy, vz in voxels(bid, state):
                raised[(x * 8 + vx, y * 8 + vy, z * 8 + vz)] = (pos, bid)
    for comp in _components(raised):
        members = {raised[v] for v in comp}
        copycats = sorted(f"{bid} at {pos}" for pos, bid in members if is_copycat(bid))
        if not copycats:
            continue
        xs = [pos[0] for pos, _ in members]
        if not any((vx, vy - 1, vz) in anchor for vx, vy, vz in comp if vy == HEIGHT * 8):
            errors.append(f"{copycats[0]} is above y={HEIGHT - 1} in a piece that does not rest on y={HEIGHT - 1}")
        elif max(xs) - min(xs) + 1 > PANTO_MAX_WIDTH:
            errors.append(f"{copycats[0]} is above y={HEIGHT - 1} in a piece {max(xs) - min(xs) + 1} blocks wide "
                          f"(limit {PANTO_MAX_WIDTH})")
    return errors


def bounds_errors(placements):
    errors = []
    inside = []
    for p in placements:
        x, y, z = p.pos
        if not (0 <= x < LENGTH and 0 <= z < WIDTH and y >= 0):
            errors.append(f"{p.id} at {p.pos} is outside x 0..{LENGTH - 1}, z 0..{WIDTH - 1}")
        else:
            inside.append((p.pos, p.id, dict(p.state)))
    return errors + raised_errors(inside)
