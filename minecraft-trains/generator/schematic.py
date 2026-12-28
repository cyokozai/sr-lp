"""Turn cars (lists of Placement) into a vanilla structure compound that Create's Schematicannon prints.

Keys follow the vanilla structure format (tech research 4). Block entity NBT follows tech research 3:
single-material Copycats+ blocks use id copycats:copycat with Material and a matching Item;
multistate blocks use id copycats:multistate_copycat with material_data only (no top-level Material,
issue #414); Create's own copycat_panel and copycat_step use id create:copycat.
"""

from dataclasses import dataclass

from .kit import HEIGHT, LENGTH, WIDTH
from .nbt import Byte, Double, Int
from .shapes import kind_of

GAP = 1  # empty column between cars
PITCH = LENGTH + GAP


@dataclass(frozen=True)
class Version:
    name: str
    data_version: int
    count_key: str
    count_tag: type


VERSIONS = {
    "1.21.1": Version("1.21.1", 3955, "count", Int),  # Create 6.0.10 + Copycats+ 3.0.11, NeoForge
    "1.20.1": Version("1.20.1", 3465, "Count", Byte),  # kept switchable; not built by default
}
DEFAULT_VERSIONS = ("1.21.1",)


def item_stack(version, item):
    return {"id": item, version.count_key: version.count_tag(1)}


def block_entity(p, version):
    kind = kind_of(p.id)
    if kind == "single":
        return {"id": "copycats:copycat", "Material": {"Name": p.material}, "Item": item_stack(version, p.material)}
    if kind == "create_copycat":
        return {"id": "create:copycat", "Material": {"Name": p.material}, "Item": item_stack(version, p.material)}
    if kind == "multi":
        return {"id": "copycats:multistate_copycat", "material_data": {
            part: {"material": {"Name": m}, "consumedItem": item_stack(version, m), "enableCT": Byte(1)}
            for part, m in p.materials}}
    return None


def lay_out(cars):
    """[(car_index, Placement in train coordinates)] with cars one empty column apart along +x."""
    return [(i, p.moved(dx=i * PITCH)) for i, car in enumerate(cars) for p in car]


def car_ranges(n):
    return [(i * PITCH, i * PITCH + LENGTH) for i in range(n)]


def _glue(x_range, height):
    """One Super Glue entity spanning a car. Entity position is the bottom centre of its box and
    From/To are relative to it (SuperGlueEntity.resetPositionToBB / writeBoundingBox)."""
    x0, x1 = x_range
    pos = [Double((x0 + x1) / 2), Double(0.0), Double(WIDTH / 2)]
    nbt = {
        "id": "create:super_glue",
        "Pos": list(pos),
        "From": [Double(x0 - pos[0]), Double(0.0), Double(-WIDTH / 2)],
        "To": [Double(x1 - pos[0]), Double(float(height)), Double(WIDTH / 2)],
    }
    return {"pos": pos, "blockPos": [Int(int(v // 1)) for v in pos], "nbt": nbt}


def structure(cars, version, glue=True):
    placed = [p for _, p in lay_out(cars)]
    height = max(HEIGHT, max(p.pos[1] for p in placed) + 1)
    size = (len(cars) * PITCH - GAP, height, WIDTH)
    palette, index, blocks = [], {}, []
    for p in sorted(placed, key=lambda q: (q.pos[1], q.pos[2], q.pos[0])):
        key = (p.id, p.state)
        if key not in index:
            index[key] = len(palette)
            entry = {"Name": p.id}
            if p.state:
                entry["Properties"] = dict(p.state)
            palette.append(entry)
        block = {"state": Int(index[key]), "pos": [Int(v) for v in p.pos]}
        be = block_entity(p, version)
        if be is not None:
            block["nbt"] = be
        blocks.append(block)
    ranges = car_ranges(len(cars))
    return {
        "DataVersion": Int(version.data_version),
        "size": [Int(v) for v in size],
        "palette": palette,
        "blocks": blocks,
        "entities": [_glue(r, height) for r in ranges] if glue else [],
    }, ranges
