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

    def test_isometric_view_shows_three_face_shades(self):
        g = build_grid([cc("block", (0, 0, 0), "white_concrete")], (1, 1, 1))
        w, h, px = decode(render(g, "iso_front", 12).png())
        shades = {px(x, y) for x in range(w) for y in range(h)}
        self.assertGreaterEqual(len(shades), 4)  # background, three faces (plus outline)


if __name__ == "__main__":
    unittest.main()
