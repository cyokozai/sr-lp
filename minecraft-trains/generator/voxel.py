"""1/8-block occupancy of a whole car or train, coloured per voxel.

Grid: x along the train, y up, z across, 8 voxels per block. Cell value 0 is empty; otherwise it is
an index into the palette. A parallel array marks voxels that come from a copycat.
"""

from collections import deque

from .blocks import color_of, is_copycat, is_glass
from .kit import Placement
from .shapes import SHAPES, voxels

U = 8


class Grid:
    def __init__(self, sx, sy, sz):
        self.sx, self.sy, self.sz = sx, sy, sz
        self.cells = bytearray(sx * sy * sz)
        self.copycat = bytearray(sx * sy * sz)
        self.palette = [None]  # index -> (hex, glass)
        self._index = {}

    def idx(self, x, y, z):
        return (x * self.sy + y) * self.sz + z

    def inside(self, x, y, z):
        return 0 <= x < self.sx and 0 <= y < self.sy and 0 <= z < self.sz

    def get(self, x, y, z):
        if not self.inside(x, y, z):
            return 0
        return self.cells[self.idx(x, y, z)]

    def color_index(self, hexcolor, glass):
        key = (hexcolor.upper(), glass)
        if key not in self._index:
            if len(self.palette) >= 255:
                raise ValueError("more than 254 colours in one grid")
            self._index[key] = len(self.palette)
            self.palette.append(key)
        return self._index[key]

    def is_glass(self, ci):
        return ci and self.palette[ci][1]

    def occupied(self):
        sy, sz = self.sy, self.sz
        for i, c in enumerate(self.cells):
            if c:
                z = i % sz
                y = (i // sz) % sy
                x = i // (sz * sy)
                yield x, y, z, c


def _voxel_color(p: Placement, tag):
    if tag == "glass":
        return color_of(p.id), True
    if tag and tag.startswith("glass#"):
        return tag[5:], True
    if tag and tag.startswith("#"):
        return tag, False
    if p.materials:
        return color_of(dict(p.materials)[tag]), False
    if p.material:
        return color_of(p.material), False
    return color_of(p.id), is_glass(p.id)


def build_grid(placements, size_blocks, offset=(0, 0, 0)):
    """Voxelise placements into a new grid of size_blocks (blocks), shifted by offset (blocks)."""
    g = Grid(*(s * U for s in size_blocks))
    paint(g, placements, offset)
    return g


def paint(g, placements, offset=(0, 0, 0)):
    ox, oy, oz = offset
    for p in placements:
        bx, by, bz = ((p.pos[0] + ox) * U, (p.pos[1] + oy) * U, (p.pos[2] + oz) * U)
        cc = 1 if is_copycat(p.id) else 0
        for (vx, vy, vz), tag in voxels(p.id, dict(p.state)).items():
            x, y, z = bx + vx, by + vy, bz + vz
            if not g.inside(x, y, z):
                continue
            hexcolor, glass = _voxel_color(p, tag)
            i = g.idx(x, y, z)
            if g.cells[i] and p.id in SHAPES and SHAPES[p.id].fn.__name__ == "bogey":
                continue  # the bogey preview never paints over real blocks
            g.cells[i] = g.color_index(hexcolor, glass)
            g.copycat[i] = cc
    return g


def greedy_boxes(g):
    """Merge same-coloured voxels into boxes [x0, y0, z0, x1, y1, z1, colour] (exclusive ends)."""
    sx, sy, sz = g.sx, g.sy, g.sz
    cells = g.cells
    done = bytearray(len(cells))
    boxes = []
    for x in range(sx):
        for y in range(sy):
            base = (x * sy + y) * sz
            for z in range(sz):
                c = cells[base + z]
                if not c or done[base + z]:
                    continue
                z1 = z + 1
                while z1 < sz and cells[base + z1] == c and not done[base + z1]:
                    z1 += 1

                def row_ok(xx, yy):
                    b = (xx * sy + yy) * sz
                    return all(cells[b + k] == c and not done[b + k] for k in range(z, z1))

                y1 = y + 1
                while y1 < sy and row_ok(x, y1):
                    y1 += 1
                x1 = x + 1
                while x1 < sx and all(row_ok(x1, yy) for yy in range(y, y1)):
                    x1 += 1
                for xx in range(x, x1):
                    for yy in range(y, y1):
                        b = (xx * sy + yy) * sz
                        for k in range(z, z1):
                            done[b + k] = 1
                boxes.append([x, y, z, x1, y1, z1, c - 1])
    return boxes


NEIGHBOURS = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


def exterior_faces(g):
    """Count faces of solid voxels that touch air reachable from outside the grid (glass blocks the
    flood, so the cabin interior seen through windows is not counted). Returns (total, copycat)."""
    sx, sy, sz = g.sx + 2, g.sy + 2, g.sz + 2
    air = bytearray(sx * sy * sz)  # 1 = exterior air, padded by one voxel

    def pidx(x, y, z):
        return ((x + 1) * sy + (y + 1)) * sz + (z + 1)

    q = deque([(-1, -1, -1)])
    air[pidx(-1, -1, -1)] = 1
    while q:
        x, y, z = q.popleft()
        for dx, dy, dz in NEIGHBOURS:
            nx, ny, nz = x + dx, y + dy, z + dz
            if not (-1 <= nx <= g.sx and -1 <= ny <= g.sy and -1 <= nz <= g.sz):
                continue
            j = pidx(nx, ny, nz)
            if air[j] or g.get(nx, ny, nz):
                continue
            air[j] = 1
            q.append((nx, ny, nz))
    total = cc = 0
    for x, y, z, c in g.occupied():
        for dx, dy, dz in NEIGHBOURS:
            if air[pidx(x + dx, y + dy, z + dz)]:
                total += 1
                cc += g.copycat[g.idx(x, y, z)]
    return total, cc
