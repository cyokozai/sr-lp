"""PNG previews of a voxel grid, standard library only (zlib + struct).

Every view is an orthographic projection with a camera direction. Exposed voxel faces are splatted
into a depth buffer; glass is drawn in a second pass and blended over what is behind it; edges are
outlined where depth jumps or the face direction changes. Axis views darken with depth so recesses
(windows, doors) read; the isometric views shade by face direction instead.
"""

import math
import struct
import zlib

from .voxel import U

BG = (242, 242, 240)
TICK = (150, 150, 150)
EDGE = (25, 25, 28)
SHADE = {(0, 1, 0): 1.0, (0, -1, 0): 0.5, (1, 0, 0): 0.78, (-1, 0, 0): 0.78, (0, 0, 1): 0.9, (0, 0, -1): 0.9}
GLASS_ALPHA = 0.62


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


def render(grid, view, scale=3, section_x=None, ticks=True):
    """Render grid from a named view. view 'section' cuts at voxel x=section_x and looks from -x."""
    c, right, up = camera((-1, 0, 0) if view == "section" else VIEWS[view])
    axis_view = view in AXIS_VIEWS
    occ = [(x, y, z, ci) for x, y, z, ci in grid.occupied() if section_x is None or x >= section_x]
    if not occ:
        return Image(8, 8)

    def solid_at(x, y, z):
        if section_x is not None and x < section_x:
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
    gz = [-1e18] * n
    gcol = [None] * n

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

    for x, y, z, ci in occ:
        base, glass = palette[ci]
        for k, nv in enumerate(visible):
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
            if axis_view:
                shade = max(0.5, 1.0 - 0.03 * (dmax - depth))
            else:
                shade = SHADE[nv]
            rgb = _scale(base, shade)
            for du, dv in masks[key]:
                px, py = iu + du, iv + dv
                if 0 <= px < w and 0 <= py < h:
                    j = py * w + px
                    if glass:
                        if depth > gz[j]:
                            gz[j] = depth
                            gcol[j] = rgb
                    elif depth > zbuf[j]:
                        zbuf[j] = depth
                        col[j] = rgb
                        nid[j] = k + 1

    px = img.px
    for j in range(n):
        rgb = col[j]
        if gcol[j] is not None and gz[j] > zbuf[j]:
            rgb = _mix(rgb or BG, gcol[j], GLASS_ALPHA)
        if rgb is not None:
            px[j * 3:j * 3 + 3] = bytes(rgb)
    # outlines: silhouette, depth steps and changes of face direction
    jump = 1.05 if axis_view else 2.5
    for py in range(h):
        for pxx in range(w):
            j = py * w + pxx
            if col[j] is None and gcol[j] is None:
                continue
            edge = 0.0
            for dj in (1, w, -1, -w):
                k2 = j + dj
                if k2 < 0 or k2 >= n or (dj == 1 and pxx == w - 1) or (dj == -1 and pxx == 0):
                    continue
                d1 = zbuf[j] if col[j] is not None else gz[j]
                d2 = zbuf[k2] if col[k2] is not None else gz[k2]
                if col[k2] is None and gcol[k2] is None:
                    edge = 0.8  # silhouette
                    break
                if d2 - d1 > jump:
                    edge = max(edge, 0.7)  # step in depth: a recess or an overhang
                elif col[j] is not None and nid[k2] and nid[k2] != nid[j] and d2 >= d1:
                    edge = max(edge, 0.25)  # fold between faces of different direction
            if edge:
                cur = img.get(pxx, py)
                img.set(pxx, py, _mix(cur, EDGE, edge))
    if ticks and axis_view:
        _ticks(img, right, up, lo, hi, scale, u0, v0)
    return img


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
