"""PNG previews: valid files whose pixels show the block colours, depth and glass."""

import struct
import unittest
import zlib

from generator.blocks import color_of
from generator.kit import cc, place
from generator.render import layer_plan, render
from generator.voxel import build_grid


def decode(png):
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    pos, idat, w, h = 8, b"", 0, 0
    while pos < len(png):
        n = struct.unpack(">I", png[pos:pos + 4])[0]
        tag, data = png[pos + 4:pos + 8], png[pos + 8:pos + 8 + n]
        if tag == b"IHDR":
            w, h, depth, ctype = struct.unpack(">IIBB", data[:10])
            assert (depth, ctype) == (8, 2)
        elif tag == b"IDAT":
            idat += data
        pos += 12 + n
    raw = zlib.decompress(idat)
    rows = [raw[y * (w * 3 + 1) + 1:(y + 1) * (w * 3 + 1)] for y in range(h)]
    return w, h, lambda x, y: tuple(rows[y][x * 3:x * 3 + 3])


def lab(rgb):
    """CIE L*a*b* (D65) of an sRGB colour, to compare a rendered face with the legend colour."""
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(float(c)) for c in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


def legend(material):
    h = color_of(material)
    return lab((int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)))


def delta(rgb, material):
    """(lightness difference, colour difference dE76) of a rendered colour against the legend."""
    a, b = lab(rgb), legend(material)
    return a[0] - b[0], sum((p - q) ** 2 for p, q in zip(a, b)) ** 0.5


class RenderTest(unittest.TestCase):
    def test_single_block_side_view_shows_its_colour(self):
        g = build_grid([cc("block", (0, 0, 0), "orange_concrete")], (1, 1, 1))
        w, h, px = decode(render(g, "side_south", 4).png())
        r, gg, b = px(w // 2, h // 2)
        self.assertGreater(r, 200)   # orange_concrete #E06101
        self.assertLess(b, 30)

    def test_recessed_face_is_darker_than_the_front_face(self):
        # a full block next to a 1-voxel layer on the far side: the layer face sits 7 voxels deeper
        g = build_grid([cc("block", (0, 0, 0), "white_concrete"),
                        cc("layer", (1, 0, 0), "white_concrete", facing="south", layers=1)], (2, 1, 1))
        w, h, px = decode(render(g, "side_south", 4, ticks=False).png())
        near = px(w // 4, h // 2)
        far = px(3 * w // 4, h // 2)
        self.assertGreater(sum(near), sum(far))

    def test_glass_blends_with_what_is_behind(self):
        # side_south looks from +z, so the glass at z=1 is in front of the black block at z=0
        g = build_grid([place((0, 0, 1), "minecraft:white_stained_glass"),
                        cc("block", (0, 0, 0), "black_concrete")], (1, 1, 2))
        w, h, px = decode(render(g, "side_south", 4, ticks=False).png())
        c = px(w // 2, h // 2)
        self.assertTrue(60 < c[0] < 220, c)  # neither the white glass nor the black block alone

    def test_two_windows_in_line_tint_twice(self):
        # looking through both side windows of a car must read darker than through one pane
        one = build_grid([place((0, 0, 0), "minecraft:gray_stained_glass")], (1, 1, 3))
        two = build_grid([place((0, 0, 0), "minecraft:gray_stained_glass"),
                          place((0, 0, 2), "minecraft:gray_stained_glass")], (1, 1, 3))
        lum = []
        for g in (one, two):
            w, h, px = decode(render(g, "side_south", 6, ticks=False).png())
            lum.append(sum(px(w // 2, h // 2)))
        self.assertLess(lum[1] + 40, lum[0], lum)

    def test_lamp_material_is_not_shadowed(self):
        # glowstone and sea lanterns light themselves in the game; a lamp deep in a housing stays bright
        def lamp_brightness(material):
            g = build_grid([cc("layer", (0, 0, 0), material, facing="south", layers=1),
                            cc("block", (0, 1, 0), "black_concrete")], (1, 2, 1))
            w, h, px = decode(render(g, "side_south", 8, ticks=False).png())
            return px(w // 2, int(h * 0.75))
        lamp = lamp_brightness("glowstone")
        self.assertGreater(sum(lamp), 560, lamp)   # glowstone #FBDA74 is 589 at full brightness

    def test_isometric_view_shows_three_face_shades(self):
        g = build_grid([cc("block", (0, 0, 0), "white_concrete")], (1, 1, 1))
        w, h, px = decode(render(g, "iso_front", 12).png())
        shades = {px(x, y) for x in range(w) for y in range(h)}
        self.assertGreaterEqual(len(shades), 4)  # background, three faces (plus outline)

    def test_overhang_casts_a_shadow_into_a_recess(self):
        # two recessed back plates (layer against the north face, seen from +z); only the left one has
        # a block sticking out above it. The light comes from the upper left, so the left plate is darker.
        parts = [cc("layer", (x, 0, 0), "white_concrete", facing="south", layers=1) for x in (0, 2)]
        parts.append(cc("block", (0, 1, 0), "white_concrete"))
        g = build_grid(parts, (3, 2, 1))
        w, h, px = decode(render(g, "side_south", 8, ticks=False).png())
        shaded = px(int(w * 0.25), int(h * 0.8))
        open_ = px(int(w * 0.85), int(h * 0.8))
        self.assertLess(sum(shaded) + 60, sum(open_), (shaded, open_))

    def test_slope_shades_smoothly_without_stripes(self):
        # a 45-degree slope is a voxel staircase of up and side faces; shading by face direction alone
        # paints it in alternating stripes. Walk down the middle of the sloped surface and count how
        # often the brightness turns from rising to falling.
        g = build_grid([cc("slope", (0, 0, 0), "white_concrete", facing="north", half="bottom")], (1, 1, 1))
        w, h, px = decode(render(g, "iso_front", 24, ticks=False).png())
        col = [sum(px(w // 2, y)) for y in range(h)]
        inside = [v for v in col if v != sum((242, 242, 240))]
        inside = inside[len(inside) // 5:len(inside) // 2]  # the sloped surface, away from its edges
        steps = [b - a for a, b in zip(inside, inside[1:]) if abs(b - a) > 12]
        turns = sum(1 for a, b in zip(steps, steps[1:]) if (a > 0) != (b > 0))
        self.assertLessEqual(turns, 1, steps)



class LayerPlanTest(unittest.TestCase):
    def test_cells_and_legend_show_the_block_colours(self):
        legend = [(1, (200, 30, 30), "minecraft:red_concrete"), (2, (30, 30, 200), "copycats:copycat_slab [type=top]")]
        img = layer_plan({(0, 0): 1, (3, 1): 2, (4, 1): 2}, legend, (5, 2), "sample car1 y=2")
        w, h, px = decode(img.png())
        counts = {}
        for y in range(h):
            for x in range(w):
                counts[px(x, y)] = counts.get(px(x, y), 0) + 1
        # a cell is filled with its block's colour: blue covers two cells, red one, plus a legend swatch each
        self.assertGreater(counts.get((30, 30, 200), 0), counts.get((200, 30, 30), 0) * 1.3)
        self.assertGreater(counts.get((200, 30, 30), 0), 100)

    def test_a_wider_layer_gives_a_wider_plan(self):
        legend = [(1, (200, 30, 30), "x")]
        narrow = layer_plan({(0, 0): 1}, legend, (5, 5), "t")
        wide = layer_plan({(0, 0): 1}, legend, (35, 5), "t")
        self.assertGreater(wide.w, narrow.w + 30 * 10)

    def test_unknown_characters_are_refused(self):
        with self.assertRaises(ValueError):
            layer_plan({(0, 0): 1}, [(1, (0, 0, 0), "caf\u00e9")], (1, 1), "t")


class LegendColourTest(unittest.TestCase):
    """The renders are what people judge a design by, so a material must read as its legend colour:
    the top and the long side of a car within a small step of it, the end face a little darker so the
    corner still reads. Measured as CIE L*a*b* differences against blocks.COLORS."""

    BODY = ("orange_concrete", "light_gray_concrete", "white_concrete", "cyan_concrete", "red_concrete",
            "green_concrete")

    def test_every_face_of_an_isometric_cube_reads_as_its_material(self):
        for material in self.BODY:
            g = build_grid([cc("block", (x, y, z), material) for x in range(2) for y in range(2) for z in range(2)],
                           (2, 2, 2))
            w, h, px = decode(render(g, "iso_front", 6, ticks=False).png())

            def face(fx, fy, r=3):
                cx, cy = int(w * fx), int(h * fy)
                pts = [px(x, y) for x in range(cx - r, cx + r + 1) for y in range(cy - r, cy + r + 1)]
                return tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))

            top, end, side = face(0.5, 0.25), face(0.25, 0.62), face(0.75, 0.62)
            with self.subTest(material=material):
                for name, rgb, darkest, worst in (("top", top, -10, 14), ("long side", side, -10, 14),
                                                  ("end", end, -16, 18)):
                    dl, de = delta(rgb, material)
                    self.assertTrue(darkest <= dl <= 5 and de <= worst, (name, rgb, round(dl, 1), round(de, 1)))
                # the three faces still differ by at least 4 % in brightness, so the box reads as a box
                self.assertGreater(sum(top), sum(side) * 1.04, (top, side))
                self.assertGreater(sum(side), sum(end) * 1.04, (side, end))

    def test_axis_view_shows_the_legend_colour(self):
        for material in self.BODY:
            g = build_grid([cc("block", (0, 0, 0), material)], (1, 1, 1))
            w, h, px = decode(render(g, "side_south", 8, ticks=False).png())
            dl, de = delta(px(w // 2, h // 2), material)
            with self.subTest(material=material):
                self.assertLessEqual(de, 5, (round(dl, 1), round(de, 1)))

    def test_sample_car_body_and_roof_average_to_their_legend_colours(self):
        # the mean over every pixel of one material on the real car, recess shadows and outlines included
        # (outlines and the darker end face pull a saturated orange down in chroma, hence dE 18).
        # The material's pixels are the ones that change when its palette colour is swapped for a marker.
        from generator.build import build_cars, car_grid
        from generator.plans import sample
        g = car_grid(build_cars(sample)["car1"])
        x_range = (0, 9 * 8)
        base = decode(render(g, "iso_front", 4, x_range=x_range).png())
        for material, darkest, worst in (("orange_concrete", -10, 18), ("light_gray_concrete", -10, 10)):
            i = g.palette.index((color_of(material).upper(), False))
            saved = g.palette[i]
            g.palette[i] = ("#FF00FF", False)
            try:
                mark = decode(render(g, "iso_front", 4, x_range=x_range).png())
            finally:
                g.palette[i] = saved
            w, h, px = base
            pts = [px(x, y) for y in range(h) for x in range(w) if px(x, y) != mark[2](x, y)]
            mean = tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))
            dl, de = delta(mean, material)
            with self.subTest(material=material):
                self.assertTrue(darkest <= dl <= 5 and de <= worst, (mean, round(dl, 1), round(de, 1)))


if __name__ == "__main__":
    unittest.main()
