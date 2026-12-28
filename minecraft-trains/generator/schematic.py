"""Turn cars into a vanilla structure compound that Create's Schematicannon prints.

Keys follow the vanilla structure format (tech research 4). The two game versions differ only
in DataVersion and the ItemStack compound inside copycat block entities (tech research 3).
"""

from dataclasses import dataclass

from .blocks import COPYCAT_MULTI, COPYCAT_SINGLE
from .car import LENGTH
from .nbt import Byte, Double, Int

GAP = 1  # empty coupling column between cars
PITCH = LENGTH + GAP
WIDTH = 5  # core z 0..2 plus one overlay column each side; fixed so every design anchors the same
HEIGHT = 7
Z_SHIFT = 1  # core z=0 sits at schematic z=1, so the track centre is schematic z=2


@dataclass(frozen=True)
class Version:
    name: str
    data_version: int
    count_key: str
    count_tag: type


VERSIONS = {
    "1.21.1": Version("1.21.1", 3955, "count", Int),  # Create 6.0.10 + Copycats+ 3.0.11, NeoForge
    "1.20.1": Version("1.20.1", 3465, "Count", Byte),  # Create 6.0.8 + Copycats+ 3.0.10
}


def item_stack(version, item):
    return {"id": item, version.count_key: version.count_tag(1)}


def place(cars):
    """Lay cars along +x, one empty column apart, and shift so the minimum corner is 0,0,0.
    Returns (cells, car_x_ranges) with half-open x ranges per car in the shifted frame."""
    placed = {}
    for i, car in enumerate(cars):
        for (x, y, z), cell in car.items():
            placed[(x + i * PITCH, y, z)] = cell
    dx = -min(p[0] for p in placed)
    dz = Z_SHIFT
    cells = {(x + dx, y, z + dz): c for (x, y, z), c in placed.items()}
    ranges = []
    for i, car in enumerate(cars):
        xs = [x + i * PITCH + dx for (x, _, _) in car]
        ranges.append((min(xs), max(xs) + 1))
    return cells, ranges


def _block_entity(cell, version):
    name = cell.state.name
    if name in COPYCAT_SINGLE:
        return {"id": "copycats:copycat", "Material": {"Name": cell.material},
                "Item": item_stack(version, cell.material)}
    if name in COPYCAT_MULTI:
        raise ValueError(f"multistate copycat {name} is not supported by this generator")
    return None


def _glue(x_range, size):
    """One Super Glue entity spanning a car. Entity position is the bottom centre of its box and
    From/To are relative to it (SuperGlueEntity.resetPositionToBB / writeBoundingBox)."""
    x0, x1 = x_range
    _, height, depth = size
    pos = [Double((x0 + x1) / 2), Double(0.0), Double(depth / 2)]
    nbt = {
        "id": "create:super_glue",
        "Pos": list(pos),
        "From": [Double(x0 - pos[0]), Double(0.0), Double(-depth / 2)],
        "To": [Double(x1 - pos[0]), Double(float(height)), Double(depth / 2)],
    }
    return {"pos": pos, "blockPos": [Int(int(v // 1)) for v in pos], "nbt": nbt}


def structure(cars, version, glue=True):
    cells, ranges = place(cars)
    size = (max(p[0] for p in cells) + 1, HEIGHT, WIDTH)
    palette, index, blocks = [], {}, []
    for pos in sorted(cells, key=lambda p: (p[1], p[2], p[0])):
        cell = cells[pos]
        if cell.state not in index:
            index[cell.state] = len(palette)
            entry = {"Name": cell.state.name}
            if cell.state.props:
                entry["Properties"] = dict(cell.state.props)
            palette.append(entry)
        block = {"state": Int(index[cell.state]), "pos": [Int(v) for v in pos]}
        be = _block_entity(cell, version)
        if be is not None:
            block["nbt"] = be
        blocks.append(block)
    return {
        "DataVersion": Int(version.data_version),
        "size": [Int(v) for v in size],
        "palette": palette,
        "blocks": blocks,
        "entities": [_glue(r, size) for r in ranges] if glue else [],
    }, ranges
