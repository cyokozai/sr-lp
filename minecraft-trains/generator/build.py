"""Generate every output for every plan in generator/plans/.

Usage (from minecraft-trains/):  python -m generator [--out out] [--plan sample] [--version 1.21.1] [--no-render]

Outputs per plan:
  out/schematics/<version>/<plan>_car<N>.nbt and <plan>_set.nbt
  out/bom/<plan>.csv and out/bom/summary.json
  out/renders/<plan>/*.png  (car<N>_layer_y<k>.png: one layer seen from above, to build by counting)
  out/layers/<plan>_car<N>_y<k>.csv  (the same layer as a grid: block id, blockstate, material per cell)
  out/geometry/<plan>.json  (1/8-block boxes for the design canvas)
"""

import argparse
import csv
import json
import os
from collections import Counter

from .blocks import color_of
from .bom import NOTES, bom
from .checks import MAX_FILE_BYTES, validate
from .kit import HEIGHT, LENGTH, WIDTH, bounds_errors
from .nbt import write_gzip
from .plans import load_plans
from .render import layer_plan, render, row, stack
from .schematic import DEFAULT_VERSIONS, PITCH, VERSIONS, structure
from .voxel import U, build_grid, exterior_faces, greedy_boxes

RENDER_HEIGHT = 10  # blocks of headroom in the preview grid (pantographs go above y=6)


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
    return size


def build_cars(plan):
    cars = {}
    for i, _ in enumerate(plan.PLAN["formation"]):
        name = f"car{i + 1}"
        car = plan.build(name)
        errors = bounds_errors(car)
        if errors:
            raise BuildError(f"{plan.PLAN['id']} {name}:\n  " + "\n  ".join(errors))
        cars[name] = car
    return cars


def car_grid(car):
    return build_grid(car, (LENGTH, RENDER_HEIGHT, WIDTH))


def train_grid(cars):
    from .voxel import Grid, paint
    g = Grid(len(cars) * PITCH * U, RENDER_HEIGHT * U, WIDTH * U)
    for i, car in enumerate(cars):
        paint(g, car, (i * PITCH, 0, 0))
    return g


def geometry(plan, cars):
    out = {"plan": plan.PLAN["id"], "title": plan.PLAN["title"], "unit": U, "cars": []}
    for i, (name, car) in enumerate(cars.items()):
        g = car_grid(car)
        out["cars"].append({
            "name": name,
            "label": plan.PLAN["formation"][i],
            "size": [LENGTH, HEIGHT, WIDTH],  # pantograph boxes may reach above it (y >= 56)
            "origin": [i * PITCH * U, 0, 0],
            "palette": [hx.lower() for hx, _ in g.palette[1:]],
            "glass": [k for k, (_, gl) in enumerate(g.palette[1:]) if gl],
            "boxes": greedy_boxes(g),
        })
    return out


def describe(p):
    """A placement as the layer plans name it: 'id[k=v,...] material', every blockstate key spelled out,
    multistate materials as part=material."""
    state = ",".join(f"{k}={v}" for k, v in p.state)
    if p.material:
        mat = p.material
    else:
        mat = ",".join(f"{part}={m}" for part, m in sorted(p.materials))
    return f"{p.id}[{state}] {mat}".strip()


def _plan_colour(p):
    if p.material:
        return color_of(p.material)
    if p.materials:
        return color_of(Counter(m for _, m in p.materials).most_common(1)[0][0])
    return color_of(p.id)


def layers(car):
    """({y: {(x, z): description}}, {description: (code, hex colour)}) of one car. Codes are numbered in
    build order (bottom layer first, then z, then x) and are the same on every layer of the car."""
    by_y, legend = {}, {}
    top = max(HEIGHT, max(p.pos[1] for p in car) + 1)
    for y in range(top):
        by_y[y] = {}
    for p in sorted(car, key=lambda q: (q.pos[1], q.pos[2], q.pos[0])):
        x, y, z = p.pos
        d = describe(p)
        if (x, z) in by_y[y]:
            raise BuildError(f"two blocks at {p.pos}: {by_y[y][(x, z)]} and {d}")
        by_y[y][(x, z)] = d
        legend.setdefault(d, (len(legend) + 1, _plan_colour(p)))
    return by_y, legend


def write_layers(pid, cars, csv_root, png_root=None):
    os.makedirs(csv_root, exist_ok=True)
    written = []
    for name, car in cars.items():
        by_y, legend = layers(car)
        for y, cells in by_y.items():
            path = os.path.join(csv_root, f"{pid}_{name}_y{y}.csv")
            with open(path, "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["z\\x"] + list(range(LENGTH)))
                for z in range(WIDTH):
                    w.writerow([z] + [cells.get((x, z), "") for x in range(LENGTH)])
            written.append(path)
            if png_root is None:
                continue
            entries = [(code, tuple(int(hx[i:i + 2], 16) for i in (1, 3, 5)), d.replace("minecraft:", ""))
                       for d, (code, hx) in legend.items()]
            img = layer_plan({xz: legend[d][0] for xz, d in cells.items()}, entries, (LENGTH, WIDTH),
                             f"{pid} {name} y={y}  top view, north (z=0) up, x to the right")
            path = os.path.join(png_root, f"{name}_layer_y{y}.png")
            img.save(path)
            written.append(path)
    return written


def write_renders(root, cars, sections=(1, 17)):
    os.makedirs(root, exist_ok=True)
    written = []
    for name, car in cars.items():
        g = car_grid(car)
        views = {
            "iso_front": render(g, "iso_front", 4),
            "iso_rear": render(g, "iso_rear", 4),
            "end_front_iso": render(g, "iso_front", 10, x_range=(0, 9 * U)),
            "end_rear_iso": render(g, "iso_rear", 10, x_range=((LENGTH - 9) * U, LENGTH * U)),
            "side_south": render(g, "side_south", 4),
            "side_north": render(g, "side_north", 4),
            "top": render(g, "top", 4),
            "front": render(g, "front", 8),
            "rear": render(g, "rear", 8),
        }
        for sx in sections:
            views[f"section_x{sx}"] = render(g, "section", 8, section_x=sx * U)
        for view, img in views.items():
            path = os.path.join(root, f"{name}_{view}.png")
            img.save(path)
            written.append(path)
        ends = [views["front"], views["rear"]] + [views[f"section_x{sx}"] for sx in sections]
        sheet = stack([views["iso_front"], views["iso_rear"], views["side_south"], views["side_north"],
                       views["top"], row(ends), row([views["end_front_iso"], views["end_rear_iso"]])])
        path = os.path.join(root, f"{name}_sheet.png")
        sheet.save(path)
        written.append(path)
    if len(cars) > 1:
        g = train_grid(list(cars.values()))
        for view, scale in (("iso_front", 2), ("side_south", 2)):
            path = os.path.join(root, f"set_{view}.png")
            render(g, view, scale).save(path)
            written.append(path)
    return written


def build_plan(plan, out_root, versions=DEFAULT_VERSIONS, renders=True):
    pid = plan.PLAN["id"]
    cars = build_cars(plan)
    car_list = list(cars.values())
    files = {}
    for vname in versions:
        version = VERSIONS[vname]
        parts = [(name, structure([car], version)) for name, car in cars.items()]
        parts.append(("set", structure(car_list, version)))
        for part, (compound, ranges) in parts:
            path = os.path.join(out_root, "schematics", vname, f"{pid}_{part}.nbt")
            files[path] = _write_schematic(path, compound, ranges)
    scopes = {name: bom(structure([car], VERSIONS["1.21.1"])[0]) for name, car in cars.items()}
    scopes["set"] = bom(structure(car_list, VERSIONS["1.21.1"])[0])
    for name, car in cars.items():
        total, ccf = exterior_faces(car_grid(car))
        scopes[name]["visible_faces"] = total
        scopes[name]["copycat_visible_faces"] = ccf
        scopes[name]["copycat_share_of_visible_faces"] = round(ccf / total, 4) if total else 0.0
        scopes[name]["copycat_share_of_blocks"] = round(scopes[name]["copycat_blocks"] / scopes[name]["blocks_total"], 4)
    _write_bom_csv(os.path.join(out_root, "bom", f"{pid}.csv"), scopes)
    os.makedirs(os.path.join(out_root, "geometry"), exist_ok=True)
    with open(os.path.join(out_root, "geometry", f"{pid}.json"), "w", encoding="utf-8") as f:
        json.dump(geometry(plan, cars), f, ensure_ascii=False, separators=(",", ":"))
    pngs = write_renders(os.path.join(out_root, "renders", pid), cars, plan.PLAN.get("sections", (1, 17))) \
        if renders else []
    write_layers(pid, cars, os.path.join(out_root, "layers"), os.path.join(out_root, "renders", pid) if renders else None)
    return {"plan": {k: plan.PLAN[k] for k in ("id", "title", "base", "concept", "formation")}, **scopes}, files, pngs


def build_all(out_root, versions=DEFAULT_VERSIONS, only=None, renders=True):
    summary = {"notes": NOTES, "plans": {}}
    for plan in load_plans():
        if only and plan.PLAN["id"] not in only:
            continue
        summary["plans"][plan.PLAN["id"]], _, _ = build_plan(plan, out_root, versions, renders)
    os.makedirs(os.path.join(out_root, "bom"), exist_ok=True)
    with open(os.path.join(out_root, "bom", "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    return summary


SECTIONS = (
    ("placed_by_id", "blocks_by_id"),
    ("placed_by_state", "blocks_by_state"),
    ("copycat_block", "copycat_blocks_by_id"),
    ("copycat_body_item", "copycat_body_items"),
    ("copycat_material", "copycat_materials"),
    ("cannon_item", "cannon_items"),
)
TOTALS = ("blocks_total", "copycat_blocks", "copycat_share_of_blocks", "visible_faces", "copycat_visible_faces",
          "copycat_share_of_visible_faces", "cannon_items_total", "door_upper_halves_skipped",
          "super_glue_entities", "cannon_shots", "gunpowder", "stacks", "shulker_boxes")


def _write_bom_csv(path, scopes):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scope", "section", "item", "count", "stacks"])
        for part, s in scopes.items():
            for section, key in SECTIONS:
                for item, n in s[key].items():
                    w.writerow([part, section, item, n, -(-n // 64)])
            for key in TOTALS:
                if key in s:
                    w.writerow([part, "total", key, s[key], ""])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="out")
    parser.add_argument("--version", action="append", choices=sorted(VERSIONS))
    parser.add_argument("--plan", action="append")
    parser.add_argument("--no-render", action="store_true")
    args = parser.parse_args(argv)
    summary = build_all(args.out, tuple(args.version or DEFAULT_VERSIONS), args.plan, not args.no_render)
    for pid, d in summary["plans"].items():
        cars = [k for k in d if k.startswith("car")]
        print(pid, " ".join(f"{c}={d[c]['blocks_total']}blk cc={d[c]['copycat_share_of_visible_faces']:.0%}"
                            for c in cars), f"set gunpowder={d['set']['gunpowder']} shulkers={d['set']['shulker_boxes']}")
