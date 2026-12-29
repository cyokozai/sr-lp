"""PNG previews: valid files whose pixels show the block colours, depth and glass."""

import struct
import unittest
import zlib

from generator.kit import cc, place
from generator.render import render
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


if __name__ == "__main__":
    unittest.main()
