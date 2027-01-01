"""Hazard checks on a structure compound. The build refuses to write a file that fails any."""

from .blocks import FORBIDDEN, MATERIALS
from .kit import LENGTH, WIDTH, raised_errors
from .shapes import SHAPES, kind_of, parts_of

MAX_BLOCKS_MOVED = 2048  # server kinetics.maxBlocksMoved default (CKinetics.java:33)
MIN_BOGEY_GAP = 3  # StationBlockEntity.java:708, bogeys_too_close
MAX_FILE_BYTES = 256 * 1000  # ServerSchematicLoader: size > maxTotalSchematicSize * 1000
BOGEY = "create:small_bogey"


def _copycat_errors(where, name, props, nbt):
    errors = []
    kind = kind_of(name) if name in SHAPES else None
    if name.startswith("copycats:") and nbt.get("id") == "create:copycat":
        errors.append(f"{where}: create:copycat id on a Copycats+ block triggers migration (#414)")
    if kind == "multi":
        if "Material" in nbt:
            errors.append(f"{where}: multistate block with top-level Material (#414)")
        if nbt.get("id") != "copycats:multistate_copycat":
            errors.append(f"{where}: multistate block needs id copycats:multistate_copycat")
        data = nbt.get("material_data", {})
        if set(data) != parts_of(name, props):
            errors.append(f"{where}: material_data parts {sorted(data)} differ from the state's parts")
        for part, d in data.items():
            if d.get("consumedItem", {}).get("id") != d.get("material", {}).get("Name"):
                errors.append(f"{where}: part {part} consumedItem differs from its material")
            if d.get("material", {}).get("Name") not in MATERIALS:
                errors.append(f"{where}: part {part} material is not an allowed full cube")
    elif kind in ("single", "create_copycat"):
        want = "copycats:copycat" if kind == "single" else "create:copycat"
        if nbt.get("id") != want:
            errors.append(f"{where}: block entity id must be {want}")
        material = nbt.get("Material", {}).get("Name")
        if nbt.get("Item", {}).get("id") != material:
            errors.append(f"{where}: Material and Item differ, the copycat would reset to base")
        if material not in MATERIALS:
            errors.append(f"{where}: material {material} is not an allowed full cube")
    return errors


def validate(structure, car_ranges):
    errors = []
    palette = structure["palette"]
    for name in {p["Name"] for p in palette} & FORBIDDEN:
        errors.append(f"{name} is forbidden (schematic crash issues #447/#453/#454/#467)")

    bogey_xs = []
    per_car = [0] * len(car_ranges)
    in_car = [[] for _ in car_ranges]
    for b in structure["blocks"]:
        entry = palette[b["state"]]
        name = entry["Name"]
        x, y, z = (int(v) for v in b["pos"])
        where = f"{name} at {[x, y, z]}"
        if name == BOGEY:
            bogey_xs.append(x)
        errors += _copycat_errors(where, name, entry.get("Properties", {}), b.get("nbt", {}))
        car = [i for i, (x0, x1) in enumerate(car_ranges) if x0 <= x < x1]
        if not car:
            errors.append(f"{where} is in the gap between cars")
            continue
        per_car[car[0]] += 1
        lx = x - car_ranges[car[0]][0]
        if not (0 <= lx < LENGTH and 0 <= z < WIDTH and y >= 0):
            errors.append(f"{where} is outside the car")
        else:
            in_car[car[0]].append(((lx, y, z), name, dict(entry.get("Properties", {}))))

    for (x0, _), blocks in zip(car_ranges, in_car):
        errors += [f"car x{x0}: {e}" for e in raised_errors(blocks)]

    for (x0, x1), n in zip(car_ranges, per_car):
        if n >= MAX_BLOCKS_MOVED:
            errors.append(f"car x{x0}-{x1}: {n} blocks, limit is under {MAX_BLOCKS_MOVED}")
        nb = sum(1 for x in bogey_xs if x0 <= x < x1)
        if nb != 2:
            errors.append(f"car x{x0}-{x1}: {nb} bogeys, each car needs exactly 2")
    xs = sorted(bogey_xs)
    for a, b in zip(xs, xs[1:]):
        if b - a < MIN_BOGEY_GAP:
            errors.append(f"bogeys at x={a} and x={b} are closer than {MIN_BOGEY_GAP}")
    return errors
