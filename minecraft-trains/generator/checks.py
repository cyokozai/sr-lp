"""Hazard checks on a structure compound. The build refuses to write a file that fails any."""

from .blocks import COPYCAT_MULTI, COPYCAT_SINGLE, FORBIDDEN, MATERIALS

MAX_BLOCKS_MOVED = 2048  # server kinetics.maxBlocksMoved default (CKinetics.java:33)
MIN_BOGEY_GAP = 3  # StationBlockEntity.java:708, bogeys_too_close
MAX_FILE_BYTES = 256 * 1000  # ServerSchematicLoader: size > maxTotalSchematicSize * 1000
BOGEY = "create:small_bogey"


def validate(structure, car_ranges):
    errors = []
    palette = structure["palette"]
    for name in {p["Name"] for p in palette} & FORBIDDEN:
        errors.append(f"{name} is forbidden (schematic crash issues #447/#453/#454/#467)")

    bogey_xs = []
    for b in structure["blocks"]:
        name = palette[b["state"]]["Name"]
        where = f"{name} at {list(b['pos'])}"
        if name == BOGEY:
            bogey_xs.append(b["pos"][0])
        if not name.startswith("copycats:"):
            continue
        nbt = b.get("nbt", {})
        if nbt.get("id") == "create:copycat":
            errors.append(f"{where}: create:copycat id on a Copycats+ block triggers migration (#414)")
        if name in COPYCAT_MULTI:
            if "Material" in nbt:
                errors.append(f"{where}: multistate block with top-level Material (#414)")
        elif name in COPYCAT_SINGLE:
            material = nbt.get("Material", {}).get("Name")
            if nbt.get("Item", {}).get("id") != material:
                errors.append(f"{where}: Material and Item differ, the copycat would reset to base")
            if material not in MATERIALS:
                errors.append(f"{where}: material {material} is not an allowed full cube")

    for x0, x1 in car_ranges:
        inside = [b for b in structure["blocks"] if x0 <= b["pos"][0] < x1]
        if len(inside) >= MAX_BLOCKS_MOVED:
            errors.append(f"car x{x0}-{x1}: {len(inside)} blocks, limit is under {MAX_BLOCKS_MOVED}")
        n = sum(1 for x in bogey_xs if x0 <= x < x1)
        if n != 2:
            errors.append(f"car x{x0}-{x1}: {n} bogeys, each car needs exactly 2")

    xs = sorted(bogey_xs)
    for a, b in zip(xs, xs[1:]):
        if b - a < MIN_BOGEY_GAP:
            errors.append(f"bogeys at x={a} and x={b} are closer than {MIN_BOGEY_GAP}")
    return errors
