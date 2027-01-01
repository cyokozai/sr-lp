"""PNG previews of a voxel grid, standard library only (zlib + struct).

Every view is an orthographic projection with a camera direction. Exposed voxel faces are splatted
into a depth buffer; glass is drawn in a second pass and blended over what is behind it; edges are
outlined at the silhouette, where depth jumps and where the surface turns.

Lighting is what makes 1/8-block detail readable, but the renders are also how people judge a design's
colours, so a face must still read as its material (tests/test_render.py LegendColourTest). The light
sits just above and slightly right of the viewer (fixed to the camera, so every view is lit the same
way): a face turned to the viewer shows its legend colour, the top and the long side of an isometric
view stay close to it, and the end face is a step darker so the corner reads. Each face is shaded by a
smoothed surface normal, so a voxel staircase reads as one slope and a rounded roof reads as round.
Each face also casts a shadow ray toward the light: recesses under an overhang (a window under the
letterboard, a door under its header) go a little darker. Faces next to other solids get a little
ambient occlusion. Axis views also darken with depth.
"""

import math
import struct
import zlib

from .blocks import EMISSIVE, color_of
from .voxel import U

EMISSIVE_RGB = frozenset(color_of(b).upper() for b in EMISSIVE)

BG = (242, 242, 240)
TICK = (150, 150, 150)
EDGE = (25, 25, 28)
SHADE = {(0, 1, 0): 1.0, (0, -1, 0): 0.5, (1, 0, 0): 0.78, (-1, 0, 0): 0.78, (0, 0, 1): 0.9, (0, 0, -1): 0.9}
GLASS_ALPHA = 0.55
SKY = (196, 212, 228)      # reflected in glass
LIGHT = (0.08, 0.4, 0.91)  # (right, up, towards viewer) in camera terms. Slightly right, so the long
                           # side of an isometric view (on the right) is lit more than the end face.
AMBIENT = 0.7              # high, so no visible face falls to a brown or grey version of its colour
EXPOSURE = 1.03            # a face turned to the viewer comes out at its legend colour, not brighter
SHADOW_FROM = (-0.35, 0.75, 0.55)  # direction of the cast shadows, camera terms: from the upper left,
                           # steep enough that an overhang shades the recess under it. Faces turned away
                           # from it (the long side of an isometric view) take no cast shadow.
SHADOW_STEPS = 16          # half-voxel steps along the shadow ray (8 voxels = 1 block): only nearby
                           # overhangs cast, so recesses read without hiding what is in them
SHADOW = 0.8               # brightness left in a shadow. Minecraft has no cast shadows, only soft corner
                           # darkening, so the preview keeps shadows light: a readability aid.
NORMAL_BLEND = 0.0         # share of the face's own normal in the shading normal (0: fully smoothed)


def _norm(v):
    n = math.sqrt(sum(a * a for a in v))
    return tuple(a / n for a in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def camera(towards_viewer):
    """(c, right, up) for a camera looking along -towards_viewer with y up."""
    c = _norm(towards_viewer)
    if abs(c[1]) > 0.999:  # straight down: north is up on the page
        return c, (1.0, 0.0, 0.0), (0.0, 0.0, -1.0)
    right = _norm((c[2], 0.0, -c[0]))
    up = _cross(c, right)
    return c, right, up


VIEWS = {
    "side_south": (0, 0, 1),     # looking north at the z=4 side, front (x=0) on the left
    "side_north": (0, 0, -1),    # looking south at the z=0 side, front on the right
    "front": (-1, 0, 0),         # looking at the x=0 end
    "rear": (1, 0, 0),
    "top": (0, 1, 0),
    "iso_front": (-0.95, 0.75, 1.0),  # from above, front-left, seeing the south side
    "iso_rear": (0.95, 0.75, -1.0),   # from above, rear-right, seeing the north side
}
AXIS_VIEWS = {"side_south", "side_north", "front", "rear", "top", "section"}


class Image:
    def __init__(self, w, h, bg=BG):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg) * (w * h))

    def set(self, x, y, rgb):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(rgb)

    def get(self, x, y):
        i = (y * self.w + x) * 3
        return tuple(self.px[i:i + 3])

    def png(self):
        raw = bytearray()
        row = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw += self.px[y * row:(y + 1) * row]

        def chunk(tag, data):
            body = tag + data
            return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))

    def save(self, path):
        with open(path, "wb") as f:
            f.write(self.png())


def _hex(h):
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def _scale(rgb, k):
    return tuple(max(0, min(255, int(c * k))) for c in rgb)


def _mix(a, b, t):
    return tuple(int(x * (1 - t) + y * t) for x, y in zip(a, b))


NORMALS = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


def _face(n):
    """Origin offset and the two edge vectors of the unit face with outward normal n."""
    axis = [i for i in range(3) if n[i]][0]
    o = [0, 0, 0]
    if n[axis] > 0:
        o[axis] = 1
    others = [i for i in range(3) if i != axis]
    e1 = [0, 0, 0]
    e2 = [0, 0, 0]
    e1[others[0]] = 1
    e2[others[1]] = 1
    return tuple(o), tuple(e1), tuple(e2)


def _masks(e1s, e2s, sub=4, grow=0.35):
    """Pixel offsets covered by a parallelogram (edges e1s, e2s in pixels) for each sub-pixel origin."""
    det = e1s[0] * e2s[1] - e1s[1] * e2s[0]
    if abs(det) < 1e-9:
        return None
    l1 = math.hypot(*e1s) or 1
    l2 = math.hypot(*e2s) or 1
    g1, g2 = grow / l1, grow / l2
    xs = [0, e1s[0], e2s[0], e1s[0] + e2s[0]]
    ys = [0, e1s[1], e2s[1], e1s[1] + e2s[1]]
    out = {}
    for fu in range(sub):
        for fv in range(sub):
            ou, ov = fu / sub, fv / sub
            pts = []
            for du in range(math.floor(min(xs) - 1), math.ceil(max(xs) + 2)):
                for dv in range(math.floor(min(ys) - 1), math.ceil(max(ys) + 2)):
                    px, py = du + 0.5 - ou, dv + 0.5 - ov
                    a = (px * e2s[1] - py * e2s[0]) / det
                    b = (e1s[0] * py - e1s[1] * px) / det
                    if -g1 <= a <= 1 + g1 and -g2 <= b <= 1 + g2:
                        pts.append((du, dv))
            out[(fu, fv)] = pts
    return out


def render(grid, view, scale=3, section_x=None, ticks=True, x_range=None):
    """Render grid from a named view. view 'section' cuts at voxel x=section_x and looks from -x.
    x_range (voxels, end exclusive) keeps only that slice of the car, for close-ups of one end."""
    c, right, up = camera((-1, 0, 0) if view == "section" else VIEWS[view])
    axis_view = view in AXIS_VIEWS
    occ = [(x, y, z, ci) for x, y, z, ci in grid.occupied() if (section_x is None or x >= section_x)
           and (x_range is None or x_range[0] <= x < x_range[1])]
    if not occ:
        return Image(8, 8)

    def solid_at(x, y, z):
        if section_x is not None and x < section_x:
            return 0
        if x_range is not None and not x_range[0] <= x < x_range[1]:
            return 0
        return grid.get(x, y, z)

    def proj(p):
        return (p[0] * right[0] + p[1] * right[1] + p[2] * right[2]) * scale, \
               -(p[0] * up[0] + p[1] * up[1] + p[2] * up[2]) * scale

    lo = [min(o[i] for o in occ) for i in range(3)]
    hi = [max(o[i] for o in occ) + 1 for i in range(3)]
    corners = [(a, b, d) for a in (lo[0], hi[0]) for b in (lo[1], hi[1]) for d in (lo[2], hi[2])]
    pu = [proj(p)[0] for p in corners]
    pv = [proj(p)[1] for p in corners]
    margin = 14 if ticks and axis_view else 6
    u0, v0 = min(pu) - margin, min(pv) - margin
    w, h = int(max(pu) - u0 + margin) + 1, int(max(pv) - v0 + margin) + 1
    img = Image(w, h)
    n = w * h
    zbuf = [-1e18] * n
    col = [None] * n
    nid = [0] * n
    gz = [-1e18] * n       # nearest glass depth (for outlines)
    glass_layers = {}      # pixel -> {face plane: (depth, rgb)} of every glass face in line

    visible = [nv for nv in NORMALS if sum(a * b for a, b in zip(nv, c)) > 1e-6]
    faces = {}
    for nv in visible:
        o, e1, e2 = _face(nv)
        e1s = (proj(e1)[0], proj(e1)[1])
        e2s = (proj(e2)[0], proj(e2)[1])
        m = _masks(e1s, e2s, sub=1 if axis_view else 4, grow=0.0 if axis_view else 0.35)
        if m:
            faces[nv] = (o, m)
    dmax = max(sum((p[i] + 0.5) * c[i] for i in range(3)) for p in corners)
    sub = 1 if axis_view else 4
    palette = [None] + [(_hex(hx), gl) for hx, gl in grid.palette[1:]]
    glow = {i for i, e in enumerate(grid.palette) if e and e[0].upper() in EMISSIVE_RGB}
    def world(v):
        return _norm(tuple(v[0] * right[i] + v[1] * up[i] + v[2] * c[i] for i in range(3)))
    lit = _Lighting(grid, palette, section_x, world(LIGHT), world(SHADOW_FROM), x_range)
    normals = []      # per-pixel shading normal ids index into this list
    normal_id = {}

    for x, y, z, ci in occ:
        base, glass = palette[ci]
        for nv in visible:
            if nv not in faces:
                continue
            nb = solid_at(x + nv[0], y + nv[1], z + nv[2])
            if glass:
                if nb:
                    continue
            elif nb and not palette[nb][1]:
                continue
            o, masks = faces[nv]
            fx, fy, fz = x + o[0], y + o[1], z + o[2]
            plane = (nv, fx if nv[0] else fy if nv[1] else fz)
            cu, cv = proj((fx, fy, fz))
            cu -= u0
            cv -= v0
            iu, iv = math.floor(cu), math.floor(cv)
            if sub == 1:
                iu, iv = round(cu), round(cv)
                key = (0, 0)
            else:
                key = (min(sub - 1, int((cu - iu) * sub)), min(sub - 1, int((cv - iv) * sub)))
            depth = ((x + 0.5 + nv[0] * 0.5) * c[0] + (y + 0.5 + nv[1] * 0.5) * c[1]
                     + (z + 0.5 + nv[2] * 0.5) * c[2])
            shade, sn = lit.shade(x, y, z, nv, glass)
            if axis_view:
                shade *= max(0.75, 1.0 - 0.006 * (dmax - depth))
            rgb = _scale(base, shade * EXPOSURE) if ci not in glow else base
            if glass:
                rgb = _mix(rgb, SKY, 0.2)
            nkey = tuple(round(a, 1) for a in sn)
            if nkey not in normal_id:
                normal_id[nkey] = len(normals) + 1
                normals.append(sn)
            k = normal_id[nkey]
            for du, dv in masks[key]:
                px, py = iu + du, iv + dv
                if 0 <= px < w and 0 <= py < h:
                    j = py * w + px
                    if glass:
                        if depth > gz[j]:
                            gz[j] = depth
                        # one entry per face plane, so faces that overlap by the anti-gap growth
                        # of the splat do not tint the same pane twice
                        glass_layers.setdefault(j, {})[plane] = (depth, rgb)
                    elif depth > zbuf[j]:
                        zbuf[j] = depth
                        col[j] = rgb
                        nid[j] = k

    px = img.px
    for j in range(n):
        rgb = col[j]
        for depth, grgb in sorted(glass_layers[j].values()) if j in glass_layers else ():
            if depth > zbuf[j]:
                rgb = _mix(rgb or BG, grgb, GLASS_ALPHA)
        if rgb is not None:
            px[j * 3:j * 3 + 3] = bytes(rgb)
    # outlines: silhouette, depth steps and turns of the surface (not the steps of a voxel staircase)
    jump = 1.05 if axis_view else 2.5
    for py in range(h):
        for pxx in range(w):
            j = py * w + pxx
            if col[j] is None and j not in glass_layers:
                continue
            edge = 0.0
            for dj in (1, w, -1, -w):
                k2 = j + dj
                if k2 < 0 or k2 >= n or (dj == 1 and pxx == w - 1) or (dj == -1 and pxx == 0):
                    continue
                d1 = zbuf[j] if col[j] is not None else gz[j]
                d2 = zbuf[k2] if col[k2] is not None else gz[k2]
                if col[k2] is None and k2 not in glass_layers:
                    edge = 0.8  # silhouette
                    break
                if d2 - d1 > jump:
                    edge = max(edge, 0.7)  # step in depth: a recess or an overhang
                elif col[j] is not None and nid[k2] and nid[k2] != nid[j] and d2 >= d1:
                    a_, b_ = normals[nid[j] - 1], normals[nid[k2] - 1]
                    if sum(p * q for p, q in zip(a_, b_)) < 0.85:
                        edge = max(edge, 0.3)  # the surface turns
            if edge:
                cur = img.get(pxx, py)
                img.set(pxx, py, _mix(cur, EDGE, edge))
    if ticks and axis_view:
        _ticks(img, right, up, lo, hi, scale, u0, v0)
    return img


class _Lighting:
    """Shading of voxel faces: smoothed normal, shadow ray toward the light, ambient occlusion."""

    def __init__(self, grid, palette, section_x, light, shadow_from, x_range=None):
        self.g = grid
        self.light = light
        self.shadow_from = shadow_from
        sx, sy, sz = grid.sx, grid.sy, grid.sz
        solid = bytearray(len(grid.cells))
        cut = section_x if section_x is not None else -1
        for i, ci in enumerate(grid.cells):
            if ci and not palette[ci][1]:
                x = i // (sy * sz)
                if (cut >= 0 and x < cut) or (x_range is not None and not x_range[0] <= x < x_range[1]):
                    continue
                solid[i] = 1
        self.solid = solid
        self.dims = (sx, sy, sz)
        self._normals = {}

    def at(self, x, y, z):
        sx, sy, sz = self.dims
        if 0 <= x < sx and 0 <= y < sy and 0 <= z < sz:
            return self.solid[(x * sy + y) * sz + z]
        return 0

    def smooth_normal(self, x, y, z):
        key = (x, y, z)
        n = self._normals.get(key)
        if n is None:
            gx = gy = gz = 0
            at = self.at
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        if (dx or dy or dz) and at(x + dx, y + dy, z + dz):
                            gx += dx
                            gy += dy
                            gz += dz
            m = math.sqrt(gx * gx + gy * gy + gz * gz)
            n = (-gx / m, -gy / m, -gz / m) if m > 1e-6 else None
            self._normals[key] = n
        return n

    def shade(self, x, y, z, nv, glass):
        """(brightness 0..1, shading normal) of the face of voxel (x, y, z) with outward normal nv."""
        sn = None if glass else self.smooth_normal(x, y, z)
        if sn is None or sum(a * b for a, b in zip(sn, nv)) <= 0.0:
            n = nv
        else:
            n = _norm(tuple(NORMAL_BLEND * a + (1 - NORMAL_BLEND) * b for a, b in zip(nv, sn)))
        L = self.light
        diff = max(0.0, n[0] * L[0] + n[1] * L[1] + n[2] * L[2])
        ao = 1.0
        if not glass:
            ox, oy, oz = x + nv[0], y + nv[1], z + nv[2]
            axis = [i for i in range(3) if nv[i]][0]
            count = 0
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    if a or b:
                        d = [a, b]
                        d.insert(axis, 0)
                        count += self.at(ox + d[0], oy + d[1], oz + d[2])
            ao = 1.0 - 0.045 * count
        # glass too: the frame's shadow shows the recess
        return (AMBIENT + (1 - AMBIENT) * diff) * ao * self.transmit(x, y, z, nv), n

    def transmit(self, x, y, z, nv):
        """1 when nothing is in the way toward SHADOW_FROM, SHADOW when a solid voxel is."""
        L = self.shadow_from
        if nv[0] * L[0] + nv[1] * L[1] + nv[2] * L[2] <= 0:
            return 1.0  # the ray would run into the face's own wall
        px, py, pz = x + 0.5 + nv[0] * 0.55, y + 0.5 + nv[1] * 0.55, z + 0.5 + nv[2] * 0.55
        sx, sy, sz = self.dims
        solid = self.solid
        for i in range(1, SHADOW_STEPS + 1):
            t = i * 0.5
            qx, qy, qz = math.floor(px + L[0] * t), math.floor(py + L[1] * t), math.floor(pz + L[2] * t)
            if not (0 <= qx < sx and 0 <= qy < sy and 0 <= qz < sz):
                return 1.0
            if (qx, qy, qz) != (x, y, z) and solid[(qx * sy + qy) * sz + qz]:
                return SHADOW
        return 1.0


def _ticks(img, right, up, lo, hi, scale, u0, v0):
    """Block ticks along the bottom (screen x) and left (screen y) edges; longer every 5 blocks."""
    for axis in range(3):
        if abs(right[axis]) > 0.99:
            for b in range(lo[axis] // U, hi[axis] // U + 1):
                p = [0, 0, 0]
                p[axis] = b * U
                u = int(round(sum(p[i] * right[i] for i in range(3)) * scale - u0))
                ln = 9 if b % 5 == 0 else 4
                for t in range(ln):
                    img.set(u, img.h - 1 - t, TICK)
        if abs(up[axis]) > 0.99:
            for b in range(lo[axis] // U, hi[axis] // U + 1):
                p = [0, 0, 0]
                p[axis] = b * U
                v = int(round(-sum(p[i] * up[i] for i in range(3)) * scale - v0))
                ln = 9 if b % 5 == 0 else 4
                for t in range(ln):
                    img.set(t, v, TICK)


def stack(images, gap=10):
    """Stack images vertically, left aligned."""
    w = max(i.w for i in images)
    h = sum(i.h for i in images) + gap * (len(images) - 1)
    out = Image(w, h, (255, 255, 255))
    y = 0
    for im in images:
        for row in range(im.h):
            a = (row * im.w) * 3
            b = ((y + row) * w) * 3
            out.px[b:b + im.w * 3] = im.px[a:a + im.w * 3]
        y += im.h + gap
    return out


def row(images, gap=10):
    """Place images side by side, top aligned."""
    w = sum(i.w for i in images) + gap * (len(images) - 1)
    h = max(i.h for i in images)
    out = Image(w, h, (255, 255, 255))
    x = 0
    for im in images:
        for r in range(im.h):
            a = (r * im.w) * 3
            b = (r * w + x) * 3
            out.px[b:b + im.w * 3] = im.px[a:a + im.w * 3]
        x += im.w + gap
    return out


# 3x5 capitals, digits and the punctuation of block ids and blockstates, for the layer plans.
_GLYPHS = {
    "0": "###|#.#|#.#|#.#|###", "1": ".#.|##.|.#.|.#.|###", "2": "###|..#|###|#..|###",
    "3": "###|..#|.##|..#|###", "4": "#.#|#.#|###|..#|..#", "5": "###|#..|###|..#|###",
    "6": "###|#..|###|#.#|###", "7": "###|..#|.#.|.#.|.#.", "8": "###|#.#|###|#.#|###",
    "9": "###|#.#|###|..#|###",
    "A": ".#.|#.#|###|#.#|#.#", "B": "##.|#.#|##.|#.#|##.", "C": ".##|#..|#..|#..|.##",
    "D": "##.|#.#|#.#|#.#|##.", "E": "###|#..|##.|#..|###", "F": "###|#..|##.|#..|#..",
    "G": ".##|#..|#.#|#.#|.##", "H": "#.#|#.#|###|#.#|#.#", "I": "###|.#.|.#.|.#.|###",
    "J": "..#|..#|..#|#.#|.#.", "K": "#.#|#.#|##.|#.#|#.#", "L": "#..|#..|#..|#..|###",
    "M": "#.#|###|###|#.#|#.#", "N": "##.|#.#|#.#|#.#|#.#", "O": ".#.|#.#|#.#|#.#|.#.",
    "P": "##.|#.#|##.|#..|#..", "Q": ".#.|#.#|#.#|##.|.##", "R": "##.|#.#|##.|#.#|#.#",
    "S": ".##|#..|.#.|..#|##.", "T": "###|.#.|.#.|.#.|.#.", "U": "#.#|#.#|#.#|#.#|###",
    "V": "#.#|#.#|#.#|#.#|.#.", "W": "#.#|#.#|###|###|#.#", "X": "#.#|#.#|.#.|#.#|#.#",
    "Y": "#.#|#.#|.#.|.#.|.#.", "Z": "###|..#|.#.|#..|###",
    " ": "...|...|...|...|...", ":": "...|.#.|...|.#.|...", "_": "...|...|...|...|###",
    "=": "...|###|...|###|...", ",": "...|...|...|.#.|#..", "[": "##.|#..|#..|#..|##.",
    "]": ".##|..#|..#|..#|.##", "-": "...|...|###|...|...", ".": "...|...|...|...|.#.",
    "/": "..#|..#|.#.|#..|#..", "(": ".#.|#..|#..|#..|.#.", ")": ".#.|..#|..#|..#|.#.",
    "+": "...|.#.|###|.#.|...", "#": "#.#|###|#.#|###|#.#", "<": "..#|.#.|#..|.#.|..#",
    ">": "#..|.#.|..#|.#.|#..",
}
TEXT_K = 2                  # pixels per font dot
ADVANCE = 4 * TEXT_K        # 3 dots and a gap
LINE = 7 * TEXT_K
CELL = 24                   # pixels per block in a layer plan
GRID = (205, 205, 205)
GRID5 = (120, 120, 120)     # every 5 blocks, to count along the car
INK = (30, 30, 30)


def text_width(s):
    return len(s) * ADVANCE


def text(img, x, y, s, rgb=INK):
    """Draw s in capitals with its top left at (x, y). A character the font lacks raises ValueError."""
    for i, ch in enumerate(s.upper()):
        rows = _GLYPHS.get(ch)
        if rows is None:
            raise ValueError(f"no glyph for {ch!r} in {s!r}")
        for r, bits in enumerate(rows.split("|")):
            for c, bit in enumerate(bits):
                if bit == "#":
                    for dy in range(TEXT_K):
                        for dx in range(TEXT_K):
                            img.set(x + i * ADVANCE + c * TEXT_K + dx, y + r * TEXT_K + dy, rgb)


def _fill(img, x0, y0, w, h, rgb):
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            img.set(x, y, rgb)


def _ink_on(rgb):
    return INK if 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2] > 110 else (245, 245, 245)


def layer_plan(cells, legend, size, title):
    """One layer of a car seen from above, to build by counting blocks.

    cells {(x, z): code}; legend [(code, rgb, label)]; size (length, width) in blocks. North (z=0) is at
    the top and x runs to the right, as in the top view. Each cell is filled with its block's colour and
    carries its legend code. x is numbered above and below the grid, z on the left, with a darker line
    every 5 blocks. The legend lists the codes that occur in this layer."""
    colour = {code: rgb for code, rgb, _ in legend}
    used = [e for e in legend if e[0] in set(cells.values())]
    sx, sz = size
    left, top = 3 * ADVANCE + 6, 2 * LINE + 10
    gw, gh = sx * CELL, sz * CELL
    width = max(left + gw, text_width(title), *(CELL + 12 + text_width(label) for _, _, label in used)) + 12
    height = top + gh + LINE + 8 + len(used) * (CELL + 4) + 8
    img = Image(width, height, (255, 255, 255))
    text(img, 4, 4, title)
    for x in range(sx):
        label = str(x)
        u = left + x * CELL + (CELL - text_width(label)) // 2 + TEXT_K // 2
        text(img, u, top - LINE, label)
        text(img, u, top + gh + 4, label)
    for z in range(sz):
        label = str(z)
        text(img, left - 6 - text_width(label), top + z * CELL + (CELL - 5 * TEXT_K) // 2, label)
    for (x, z), code in cells.items():
        rgb = colour[code]
        _fill(img, left + x * CELL, top + z * CELL, CELL, CELL, rgb)
        label = str(code)
        text(img, left + x * CELL + (CELL - text_width(label)) // 2 + TEXT_K // 2,
             top + z * CELL + (CELL - 5 * TEXT_K) // 2, label, _ink_on(rgb))
    for x in range(sx + 1):
        _fill(img, left + x * CELL, top, 1, gh + 1, GRID5 if x % 5 == 0 or x == sx else GRID)
    for z in range(sz + 1):
        _fill(img, left, top + z * CELL, gw + 1, 1, GRID5 if z in (0, sz) else GRID)
    y = top + gh + LINE + 8
    for code, rgb, label in used:
        _fill(img, 4, y, CELL, CELL, rgb)
        text(img, 4 + (CELL - text_width(str(code))) // 2 + TEXT_K // 2, y + (CELL - 5 * TEXT_K) // 2, str(code),
             _ink_on(rgb))
        text(img, CELL + 12, y + (CELL - 5 * TEXT_K) // 2, label)
        y += CELL + 4
    return img
