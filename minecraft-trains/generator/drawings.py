"""Drawing data (JSON) and a preview SVG per design, computed from the same cars as the schematics.

Every grid is a list of rows; each cell is {"id", "state", "material", "color"} or null.
Each view lists the coordinate of every row and column so the reader never has to guess
the orientation. Coordinates are those of the car's own .nbt file.
"""

from html import escape

from .blocks import is_copycat

HEIGHT = 7
SKIN_YS = (1, 2, 3, 4, 5)  # outer skin rows used by the development
SECTION_CORE_X = (0, 1, 2, 5, 9)


def normalize(car):
    dx = -min(p[0] for p in car)
    dz = 1  # same frame as the schematic (schematic.Z_SHIFT)
    cells = {(x + dx, y, z + dz): c for (x, y, z), c in car.items()}
    return cells, dx


def _cell(c):
    if c is None:
        return None
    return {"id": c.state.name, "state": c.state.key(), "material": c.material, "color": c.color}


def _first(cells, coords):
    for p in coords:
        if p in cells:
            return cells[p]
    return None


def _view(rows, cols, pick, row_axis, col_axis, looking):
    return {
        "looking": looking,
        "row_axis": row_axis, "row_coords": list(rows),
        "col_axis": col_axis, "col_coords": list(cols),
        "cells": [[_cell(pick(r, c)) for c in cols] for r in rows],
    }


def car_drawing(car, label):
    cells, dx = normalize(car)
    nx = max(p[0] for p in cells) + 1
    nz = 5
    xs, zs, ys_down = range(nx), range(nz), range(HEIGHT - 1, -1, -1)
    layers = [[[_cell(cells.get((x, y, z))) for x in xs] for z in zs] for y in range(HEIGHT)]
    views = {
        "side_north": _view(ys_down, range(nx - 1, -1, -1),
                            lambda y, x: _first(cells, [(x, y, z) for z in zs]), "y", "x",
                            "from -z (north) toward +z; +x is on the left"),
        "side_south": _view(ys_down, xs, lambda y, x: _first(cells, [(x, y, z) for z in reversed(zs)]),
                            "y", "x", "from +z (south) toward -z; +x is on the right"),
        "front": _view(ys_down, zs, lambda y, z: _first(cells, [(x, y, z) for x in xs]), "y", "z",
                       "from -x toward +x; z=0 (north) is on the left"),
        "rear": _view(ys_down, range(nz - 1, -1, -1),
                      lambda y, z: _first(cells, [(x, y, z) for x in reversed(xs)]), "y", "z",
                      "from +x toward -x; z=0 (north) is on the right"),
        "roof": _view(zs, xs, lambda z, x: _first(cells, [(x, y, z) for y in ys_down]), "z", "x",
                      "from above; north (z=0) at the top, +x to the right"),
        "sections": [
            {"x": cx + dx, **_view(ys_down, zs, lambda y, z, cx=cx: cells.get((cx + dx, y, z)), "y", "z",
                                   "slice at this x, seen from -x")}
            for cx in SECTION_CORE_X if 0 <= cx + dx < nx
        ],
        "development": _development(cells, nx, nz),
    }
    return {"label": label, "size": [nx, HEIGHT, nz], "layers_index": "layers[y][z][x]",
            "layers": layers, "views": views}


def _development(cells, nx, nz):
    """Outer skin unfolded around the roof, outer faces up, seen from above.
    Rows: north side (y1 at the top .. y5), roof (z 0..nz-1), south side (y5 .. y1).
    Columns: front flap (y1 .. y5), body x 0..nx-1, rear flap (y5 .. y1)."""
    h = len(SKIN_YS)
    rows = h + nz + h
    cols = h + nx + h
    grid = [[None] * cols for _ in range(rows)]
    for x in range(nx):
        for i, y in enumerate(SKIN_YS):
            grid[i][h + x] = _first(cells, [(x, y, z) for z in range(nz)])
            grid[h + nz + h - 1 - i][h + x] = _first(cells, [(x, y, z) for z in reversed(range(nz))])
        for z in range(nz):
            grid[h + z][h + x] = cells.get((x, SKIN_YS[-1], z))  # roof skin is the y5 layer
    for z in range(nz):
        for i, y in enumerate(SKIN_YS):
            grid[h + z][i] = _first(cells, [(x, y, z) for x in range(nx)])
            grid[h + z][h + nx + h - 1 - i] = _first(cells, [(x, y, z) for x in reversed(range(nx))])
    return {
        "layout": "rows: north side y1..y5, roof z0..z%d, south side y5..y1; "
                  "cols: front y1..y5, body x0..x%d, rear y5..y1" % (nz - 1, nx - 1),
        "cells": [[_cell(c) for c in row] for row in grid],
    }


def design_drawing(design, cars):
    return {
        "design": design.key,
        "name": design.name,
        "basis": design.basis,
        "axes": "x along the train (car 1 front at the lowest x), y up, z across (z=0 north)",
        "colors_note": "色はブロックのテクスチャの代表色の目安（未確認の値を含む）。設計図には影響しない",
        "cars": [car_drawing(car, f"{i + 1}号車 {label}") for i, (car, label) in enumerate(zip(cars, design.labels))],
    }


CELL = 9


def _grid_svg(cells, ox, oy, title):
    w, h = len(cells[0]) * CELL, len(cells) * CELL
    out = [f'<text x="{ox}" y="{oy - 4}" font-size="11" fill="#333">{escape(title)}</text>',
           f'<rect x="{ox}" y="{oy}" width="{w}" height="{h}" fill="#F4F4F4"/>']
    for r, row in enumerate(cells):
        for c, cell in enumerate(row):
            x, y = ox + c * CELL, oy + r * CELL
            if cell is None:
                continue
            out.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" fill="{cell["color"]}" stroke="#555" stroke-width="0.3"><title>{escape(cell["state"])}{" / " + escape(cell["material"]) if cell["material"] else ""}</title></rect>')
            if is_copycat(cell["id"]):
                out.append(f'<line x1="{x}" y1="{y + CELL}" x2="{x + CELL}" y2="{y}" stroke="#000" stroke-width="0.6"/>')
    return out, len(cells) * CELL


def design_svg(drawing):
    parts, y = [], 24
    width = 0
    parts.append(f'<text x="8" y="16" font-size="14" font-weight="bold">{escape(drawing["name"])}</text>')
    for car in drawing["cars"]:
        parts.append(f'<text x="8" y="{y + 12}" font-size="12" font-weight="bold">{escape(car["label"])}</text>')
        y += 30
        v = car["views"]
        x = 8
        for key, title in (("side_south", "側面（南）"), ("side_north", "側面（北）")):
            svg, h = _grid_svg(v[key]["cells"], x, y, title)
            parts += svg
            x += len(v[key]["cells"][0]) * CELL + 20
        for key, title in (("front", "前面"), ("rear", "後面")):
            svg, h = _grid_svg(v[key]["cells"], x, y, title)
            parts += svg
            x += max(len(v[key]["cells"][0]) * CELL + 20, 70)
        width = max(width, x)
        y += HEIGHT * CELL + 24
        svg, h = _grid_svg(v["roof"]["cells"], 8, y, "屋根（上から）")
        parts += svg
        x = 8 + len(v["roof"]["cells"][0]) * CELL + 20
        dev = v["development"]["cells"]
        svg, hd = _grid_svg(dev, x, y, "展開図")
        parts += svg
        width = max(width, x + len(dev[0]) * CELL + 8)
        y += max(h, hd) + 24
        x = 8
        for yy in range(HEIGHT):
            plan = car["layers"][yy]
            svg, h = _grid_svg(plan, x, y, f"平面 y={yy}")
            parts += svg
            x += len(plan[0]) * CELL + 12
            if x > 1100:
                width = max(width, x)
                x = 8
                y += h + 22
        y += h + 30
        width = max(width, x)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width + 8}" height="{y}" '
            f'font-family="sans-serif"><rect width="100%" height="100%" fill="#fff"/>' + "".join(parts) + "</svg>\n")
