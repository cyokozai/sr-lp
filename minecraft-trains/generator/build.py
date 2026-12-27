"""Generate every output: schematics for both game versions, BOM, drawings.

Usage (from minecraft-trains/):  python -m generator [--out out] [--version 1.21.1 ...]
"""

import argparse
import csv
import json
import os

from .bom import NOTES, bom
from .car import build_train
from .checks import MAX_FILE_BYTES, validate
from .designs import DESIGNS
from .drawings import design_drawing, design_svg
from .nbt import write_gzip
from .schematic import VERSIONS, structure

DESIGN_KEYS = tuple(d.key for d in DESIGNS)
PARTS = ("car1", "car2", "car3", "set")


class BuildError(Exception):
    pass


def _write_schematic(path, compound, ranges):
    errors = validate(compound, ranges)
    if errors:
        raise BuildError(f"{path}:\n  " + "\n  ".join(errors))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    write_gzip(path, compound)
    size = os.path.getsize(path)
    if size >= MAX_FILE_BYTES:
        raise BuildError(f"{path}: {size} bytes, Schematic Table limit is {MAX_FILE_BYTES}")


def _parts(cars, version, glue=True):
    yield from ((f"car{i + 1}", structure([car], version, glue)) for i, car in enumerate(cars))
    yield "set", structure(cars, version, glue)


def build_all(out_root, versions=tuple(VERSIONS)):
    summary = {"notes": NOTES, "designs": {}}
    for design in DESIGNS:
        cars = build_train(design)
        for vname in versions:
            version = VERSIONS[vname]
            for part, (compound, ranges) in _parts(cars, version):
                _write_schematic(os.path.join(out_root, "schematics", vname, f"{design.key}_{part}.nbt"),
                                 compound, ranges)
            compound, ranges = structure(cars, version, glue=False)
            _write_schematic(os.path.join(out_root, "schematics", vname, "noglue", f"{design.key}_set.nbt"),
                             compound, ranges)
        # the BOM does not depend on the version; count it from the 1.21.1 compounds
        scopes = {part: bom(compound) for part, (compound, _) in _parts(cars, VERSIONS["1.21.1"])}
        summary["designs"][design.key] = {"name": design.name, "labels": list(design.labels), **scopes}
        _write_bom_csv(os.path.join(out_root, "bom", f"{design.key}.csv"), scopes)
        drawing = design_drawing(design, cars)
        os.makedirs(os.path.join(out_root, "drawings"), exist_ok=True)
        with open(os.path.join(out_root, "drawings", f"{design.key}.json"), "w", encoding="utf-8") as f:
            json.dump(drawing, f, ensure_ascii=False, separators=(",", ":"))
        with open(os.path.join(out_root, "drawings", f"{design.key}.svg"), "w", encoding="utf-8") as f:
            f.write(design_svg(drawing))
    os.makedirs(os.path.join(out_root, "bom"), exist_ok=True)
    with open(os.path.join(out_root, "bom", "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    return summary


SECTIONS = (
    ("placed_by_id", "blocks_by_id"),
    ("placed_by_state", "blocks_by_state"),
    ("copycat_body", "copycat_bodies_by_id"),
    ("copycat_material", "copycat_materials"),
    ("cannon_item", "cannon_items"),
)


def _write_bom_csv(path, scopes):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scope", "section", "item", "count", "stacks"])
        for part in PARTS:
            s = scopes[part]
            for section, key in SECTIONS:
                for item, n in s[key].items():
                    w.writerow([part, section, item, n, -(-n // 64)])
            for key in ("blocks_total", "copycat_bodies", "cannon_items_total", "door_upper_halves_skipped",
                        "super_glue_entities", "cannon_shots", "gunpowder", "stacks", "shulker_boxes"):
                w.writerow([part, "total", key, s[key], ""])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="out")
    parser.add_argument("--version", action="append", choices=sorted(VERSIONS))
    args = parser.parse_args(argv)
    summary = build_all(args.out, tuple(args.version or VERSIONS))
    for key, d in summary["designs"].items():
        print(key, " ".join(f"{p}={d[p]['blocks_total']}" for p in PARTS),
              f"gunpowder={d['set']['gunpowder']} shulkers={d['set']['shulker_boxes']}")
