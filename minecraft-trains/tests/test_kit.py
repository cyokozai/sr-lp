"""Kit parts: placements validate themselves, orientation comes from geometry, turning is exact."""

import unittest

from generator import kit
from generator.kit import Livery, assemble, cc, chamfer, face_panel, mirror_x, place, turn
from generator.plans import sample
from generator.shapes import voxels
from generator.voxel import build_grid

LIV = Livery(body="orange_concrete")


def vox(p):
    return voxels(p.id, dict(p.state))


class PlacementTest(unittest.TestCase):
    def test_copycat_needs_an_allowed_material(self):
        with self.assertRaises(ValueError):
            place((0, 0, 0), "copycats:copycat_layer", facing="up", layers=1)
        with self.assertRaises(ValueError):
            cc("layer", (0, 0, 0), "glass", facing="up", layers=1)

    def test_plain_block_takes_no_material(self):
        with self.assertRaises(ValueError):
            place((0, 0, 0), "minecraft:stone", "stone")

    def test_multistate_materials_must_cover_exactly_the_existing_parts(self):
        with self.assertRaises(ValueError):
            kit.multi("byte_panel", (0, 0, 0), {"top_left": "black_concrete"}, facing="west",
                      top_left=True, top_right=True, bottom_left=False, bottom_right=False)

    def test_board_is_refused(self):
        with self.assertRaises(ValueError):
            place((0, 0, 0), "copycats:copycat_board", "stone")

    def test_unknown_property_is_refused(self):
        with self.assertRaises(ValueError):
            cc("slope", (0, 0, 0), "stone", facing="south", half="bottom", layers=3)


class OrientationTest(unittest.TestCase):
    def test_chamfer_cuts_the_outer_corner_and_keeps_the_inner_one(self):
        p = chamfer((0, 3, 0), ("west", "north"), "black_concrete")
        v = vox(p)
        self.assertNotIn((0, 3, 0), v)  # outer corner: west (x=0) and north (z=0)
        self.assertIn((7, 3, 7), v)

    def test_face_panel_left_and_right_are_seen_from_outside(self):
        # On the x=0 face (outward normal west) a viewer outside has +z on the right.
        p = face_panel((0, 5, 1), "west", "black_concrete", bl="white_concrete")
        white = [v for v, part in vox(p).items() if dict(p.materials)[part] == "minecraft:white_concrete"]
        self.assertTrue(all(v[2] < 4 and v[1] < 4 and v[0] == 0 for v in white))


def by_material(p):
    mats = dict(p.materials)
    out = {}
    for v, part in vox(p).items():
        out.setdefault(mats[part].split(":")[1], set()).add(v)
    return out


class FaceDetailTest(unittest.TestCase):
    # On the x=0 face (outward normal west) a viewer outside has +z on the right and +x is depth.
    def test_relief_recesses_a_quarter_by_half_a_block(self):
        p = kit.relief((0, 5, 1), "west", front={"tl": None}, back={"tl": "white_concrete"}, base="black_concrete")
        m = by_material(p)
        self.assertEqual(m["white_concrete"], {(x, y, z) for x in range(4, 8) for y in range(4, 8) for z in range(4)})
        self.assertIn((0, 0, 0), m["black_concrete"])          # front bottom-left is flush
        self.assertNotIn((0, 7, 0), m["black_concrete"])       # front top-left is open

    def test_face_halves_sets_depth_per_half(self):
        p = kit.face_halves((0, 2, 1), "west", top="red_concrete", bottom="orange_concrete", top_depth=7)
        m = by_material(p)
        self.assertEqual(min(v[0] for v in m["red_concrete"]), 1)      # recessed by 1/8
        self.assertEqual(min(v[0] for v in m["orange_concrete"]), 0)   # flush
        self.assertTrue(all(v[1] >= 4 for v in m["red_concrete"]))

    def test_face_sides_left_is_seen_from_outside(self):
        p = kit.face_sides((0, 2, 1), "west", left="red_concrete", right="orange_concrete", right_depth=6)
        m = by_material(p)
        self.assertTrue(all(v[2] < 4 for v in m["red_concrete"]))
        self.assertEqual(min(v[0] for v in m["orange_concrete"]), 2)


class RoofTest(unittest.TestCase):
    def test_roof_section_rises_to_the_centre_and_is_symmetric(self):
        g = build_grid(kit.roof(LIV, 0, 0), (1, 8, 5))
        tops = []
        for z in range(40):
            ys = [y for y in range(64) if g.get(4, y, z)]
            tops.append((max(ys), g.palette[g.get(4, max(ys), z)][0]))
        heights = [t for t, _ in tops]
        self.assertEqual(heights, heights[::-1])
        self.assertEqual(heights[:20], sorted(heights[:20]))
        self.assertGreaterEqual(heights[20] - heights[0], 6)   # crown at least 3/4 block above the eaves
        self.assertEqual(tops[0][1], "#E06101")                # eaves (letterboard) in the body colour
        self.assertEqual(tops[20][1], "#7D7D73")               # crown in the roof colour


class TurnTest(unittest.TestCase):
    def _colours(self, placements):
        g = build_grid([p for p in placements if p.id != "create:small_bogey"], (35, 10, 5))
        return g, {(x, y, z): g.palette[c] for x, y, z, c in g.occupied()}

    def test_turned_car_is_the_original_rotated_voxel_for_voxel(self):
        car = sample.build("car1")
        _, a = self._colours(car)
        _, b = self._colours(turn(car))
        rotated = {(279 - x, y, 39 - z): c for (x, y, z), c in a.items()}
        # vertical slopes are 1 px off-centre in the source, so a few voxels may differ
        diff = set(b.items()) ^ set(rotated.items())
        self.assertLess(len(diff), 0.005 * len(a), sorted(diff)[:10])

    def test_mirror_twice_is_identity(self):
        car = sample.build("car1")
        self.assertEqual(sorted(mirror_x(mirror_x(car)), key=lambda p: p.pos), sorted(car, key=lambda p: p.pos))


class PartsTest(unittest.TestCase):
    def test_side_pattern_must_span_the_car(self):
        with self.assertRaises(ValueError):
            kit.side_wall("W" * 20, "north", LIV)

    def test_bounds_allow_only_pantograph_parts_above_y6(self):
        bars = place((10, 7, 1), "minecraft:iron_bars", east=True, west=True, north=False, south=False)
        self.assertEqual(kit.bounds_errors([bars]), [])
        self.assertTrue(kit.bounds_errors([place((0, 7, 0), "minecraft:stone")]))

    def test_copycat_above_y6_passes_when_it_hangs_on_the_roof_and_is_narrow(self):
        base = kit.panto_base(8, 12)
        post = [cc("vertical_slice", (10, 7, 2), "iron_block", facing="north", layers=2)]
        bridge = [cc("layer", (10, 6, 2), "gray_concrete", facing="up", layers=8)]
        self.assertEqual(kit.bounds_errors(assemble(base, bridge, post)), [])

    def test_loose_copycat_at_y7_is_refused(self):
        base = kit.panto_base(8, 12)
        loose = [cc("layer", (10, 7, 2), "iron_block", facing="up", layers=1)]  # 6/8 above the base top
        self.assertTrue(any("y=6" in e for e in kit.bounds_errors(base + loose)))

    def test_wide_copycat_strip_above_y6_is_refused(self):
        row = [cc("layer", (x, 6, 2), "gray_concrete", facing="up", layers=8) for x in range(2, 9)]
        strip = [cc("layer", (x, 7, 2), "iron_block", facing="up", layers=1) for x in range(2, 9)]
        self.assertTrue(any("wide" in e for e in kit.bounds_errors(row + strip)))

    def test_underfloor_refuses_boxes_on_a_bogey(self):
        with self.assertRaises(ValueError):
            kit.underfloor([(5, 7, 2, 4, "gray_concrete")])

    def test_door_pairs_hinge_apart(self):
        doors = [p for p in kit.side_wall(sample.SIDE, "north", LIV)
                 if p.id == "create:train_door" and p.props["half"] == "lower" and p.pos[0] in (5, 6)]
        self.assertEqual([p.props["hinge"] for p in sorted(doors, key=lambda p: p.pos)], ["left", "right"])


def side_profile(placements, z):
    """{y voxel: sorted x voxels} of the cells at column z, seen along z."""
    rows = {}
    for p in placements:
        if p.pos[2] != z:
            continue
        for vx, vy, _ in vox(p):
            rows.setdefault(p.pos[1] * 8 + vy, set()).add(p.pos[0] * 8 + vx)
    return {y: sorted(xs) for y, xs in rows.items()}


class DiamondPantographTest(unittest.TestCase):
    X = 10

    @classmethod
    def setUpClass(cls):
        cls.panto = kit.diamond_pantograph(cls.X)
        cls.high = [p for p in cls.panto if p.pos[1] >= kit.HEIGHT]

    def test_it_is_one_piece_from_the_base_to_the_shoe(self):
        comps = kit.voxel_components(self.panto)
        self.assertEqual(len(comps), 1, [sorted(c)[:3] for c in comps])
        ys = {v[1] for v in comps[0]}
        self.assertLessEqual(min(ys), 6 * 8 + 1)        # the base on the roof
        self.assertGreaterEqual(max(ys), 8 * 8 + 6)     # the shoe tops out at y=8.75 or higher
        self.assertLess(max(ys), 9 * 8 + 4)             # and under y=9.5

    def test_each_side_frame_reads_as_a_diamond_from_the_side(self):
        for z in (1, 3):
            prof = side_profile(self.high, z)
            ys = sorted(prof)
            span = {y: prof[y][-1] - prof[y][0] + 1 for y in ys}
            widest = max(span.values())
            mids = [y for y in ys if span[y] == widest]
            lo, hi = min(mids), max(mids)
            self.assertTrue(ys[0] < lo and hi < ys[-1], (z, span))
            below = [span[y] for y in ys if y <= lo]
            above = [span[y] for y in ys if y >= hi]
            self.assertEqual(below, sorted(below), (z, "narrows toward the foot", span))
            self.assertEqual(above, sorted(above, reverse=True), (z, "narrows toward the top", span))
            self.assertGreaterEqual(widest, 3 * 8, z)
            for y in mids:                              # open in the middle: a gap of a block or more
                xs = prof[y]
                self.assertGreaterEqual(max(b - a - 1 for a, b in zip(xs, xs[1:])), 8, (z, y, xs))

    def test_members_are_thin(self):
        """No raised block fills more than half its cell: thin wedges and bars, never a cube."""
        for p in self.high:
            self.assertLessEqual(len(vox(p)), 512 // 2, (p.pos, p.id, p.state))
            self.assertNotIn(p.id, ("copycats:copycat_block", "minecraft:iron_bars"))

    def test_shoe_spans_nearly_the_car_width(self):
        top = max(p.pos[1] for p in self.high)
        zs = {p.pos[2] for p in self.high if p.pos[1] == top}
        self.assertGreaterEqual(len(zs), 4)

    def test_materials_are_grey_and_never_glass(self):
        for p in self.panto:
            for m in [p.material] + [v for _, v in p.materials]:
                if m:
                    self.assertNotIn("glass", m)
            self.assertNotEqual(p.id, "copycats:copycat_board")

    def test_it_passes_the_bounds_and_stays_within_five_blocks(self):
        self.assertEqual(kit.bounds_errors(self.panto), [])
        xs = {p.pos[0] for p in self.high}
        self.assertLessEqual(max(xs) - min(xs) + 1, 5)

    def test_the_schematic_check_accepts_it_on_a_car(self):
        from generator.checks import validate
        from generator.schematic import VERSIONS, structure
        compound, ranges = structure([assemble(sample.build("car1"), self.panto)], VERSIONS["1.21.1"])
        self.assertEqual(validate(compound, ranges), [])

    def test_on_the_sample_car_it_joins_the_body(self):
        car = assemble(sample.build("car1"), self.panto)
        body = max(kit.voxel_components([p for p in car if p.id != "create:small_bogey"]), key=len)
        for p in self.panto:
            x, y, z = p.pos
            self.assertTrue(any((x * 8 + a, y * 8 + b, z * 8 + c) in body for a, b, c in vox(p)), p.pos)


class SingleArmPantographTest(unittest.TestCase):
    def test_it_is_one_piece_and_reads_as_a_chevron_from_the_side(self):
        panto = kit.single_arm_pantograph(10, toward="east")
        self.assertEqual(len(kit.voxel_components(panto)), 1)
        self.assertEqual(kit.bounds_errors(panto), [])
        prof = side_profile([p for p in panto if p.pos[1] >= kit.HEIGHT], 2)
        east = {y: xs[-1] for y, xs in prof.items() if y < 9 * 8}
        knee = max(east.values())
        self.assertGreaterEqual(knee, 11 * 8 + 4)        # the knee reaches out east
        self.assertLess(east[min(east)], knee)           # from a foot
        self.assertLess(east[max(east)], knee)           # back to the top


if __name__ == "__main__":
    unittest.main()
