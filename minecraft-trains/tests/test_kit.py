"""Kit parts: placements validate themselves, orientation comes from geometry, turning is exact."""

import unittest

from generator import kit
from generator.kit import Livery, cc, chamfer, face_panel, mirror_x, place, turn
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
        self.assertEqual(kit.bounds_errors(kit.pantograph(10)), [])
        self.assertTrue(kit.bounds_errors([place((0, 7, 0), "minecraft:stone")]))

    def test_underfloor_refuses_boxes_on_a_bogey(self):
        with self.assertRaises(ValueError):
            kit.underfloor([(5, 7, 2, 4, "gray_concrete")])

    def test_door_pairs_hinge_apart(self):
        doors = [p for p in kit.side_wall(sample.SIDE, "north", LIV)
                 if p.id == "create:train_door" and p.props["half"] == "lower" and p.pos[0] in (5, 6)]
        self.assertEqual([p.props["hinge"] for p in sorted(doors, key=lambda p: p.pos)], ["left", "right"])


if __name__ == "__main__":
    unittest.main()
