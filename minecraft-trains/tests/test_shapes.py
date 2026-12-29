"""The shape table must reproduce Copycats+ 3.0.11 CCShapes.java and the block classes.

Each expected value below was worked out by hand from the Java source (CCShapes.java, MutableAABB.java,
CopycatByteBlock.calculateMultiFaceShape, CopycatBytePanelBlock.calculateMultiFaceShape), not from
the Python port. Voxels are 1/8 block: voxel k covers source pixels [2k, 2k+2).
"""

import unittest

from generator.shapes import SHAPES, states_of, voxels


def cells(block, **state):
    return set(voxels(block, {k: str(v).lower() for k, v in state.items()}))


def box(x0, x1, y0, y1, z0, z1):
    return {(x, y, z) for x in range(x0, x1) for y in range(y0, y1) for z in range(z0, z1)}


class SlopeTest(unittest.TestCase):
    # CCShapes.SLOPE: step i is aabb(16, (i+1)*2, 2).move(0, 0, 2i), modelled for SOUTH, so the
    # high side is south. forHalves flips Y for top, directions() rotates Y by toYRot.
    def test_south_bottom_rises_toward_south(self):
        expected = set().union(*(box(0, 8, 0, i + 1, i, i + 1) for i in range(8)))
        self.assertEqual(cells("copycats:copycat_slope", facing="south", half="bottom"), expected)

    def test_north_bottom_is_the_mirror(self):
        # rotateY(180): z -> 1 - z, so step i moves to voxel 7 - i
        expected = set().union(*(box(0, 8, 0, i + 1, 7 - i, 8 - i) for i in range(8)))
        self.assertEqual(cells("copycats:copycat_slope", facing="north", half="bottom"), expected)

    def test_east_top_hangs_from_the_ceiling_and_is_deep_at_east(self):
        # rotateY(270): x' = z. flipY for top: step i spans y 8-(i+1) .. 8.
        expected = set().union(*(box(i, i + 1, 7 - i, 8, 0, 8) for i in range(8)))
        self.assertEqual(cells("copycats:copycat_slope", facing="east", half="top"), expected)


class LayerTest(unittest.TestCase):
    # CCShapes.LAYER: aabb(16, 16, layers*2) at z=0, modelled for SOUTH. directions(UP) = rotateX(90).
    def test_up_three_layers_is_the_bottom_three_voxels(self):
        self.assertEqual(cells("copycats:copycat_layer", facing="up", layers=3), box(0, 8, 0, 3, 0, 8))

    def test_south_sits_against_the_north_face(self):
        self.assertEqual(cells("copycats:copycat_layer", facing="south", layers=2), box(0, 8, 0, 8, 0, 2))

    def test_east_sits_against_the_west_face(self):
        self.assertEqual(cells("copycats:copycat_layer", facing="east", layers=1), box(0, 1, 0, 8, 0, 8))

    def test_down_sits_against_the_top_face(self):
        self.assertEqual(cells("copycats:copycat_layer", facing="down", layers=1), box(0, 8, 7, 8, 0, 8))


class SliceTest(unittest.TestCase):
    # CCShapes.SLICE: aabb(16, 2L, 2L).move(0, 0, 16 - 2L): a square bar on the south-bottom edge.
    def test_south_bottom_two_layers(self):
        self.assertEqual(cells("copycats:copycat_slice", facing="south", half="bottom", layers=2),
                         box(0, 8, 0, 2, 6, 8))

    def test_west_top_one_layer(self):
        # rotateY(90): x' = 1 - z, z' = x. Bar z 14..16 -> x 0..2. flipY -> y 14..16.
        self.assertEqual(cells("copycats:copycat_slice", facing="west", half="top", layers=1),
                         box(0, 1, 7, 8, 0, 8))


class HalfPanelTest(unittest.TestCase):
    # aabb(16, 8, 3).move(0, 8, 13), rotateZ(-offset.toYRot()), directions(facing), then the flips.
    def test_north_offset_north(self):
        # rotateZ(-180) -> y 0..8; rotateY(180) -> z 0..3; flipX keeps x 0..16. 3 px rounds to 1 voxel.
        self.assertEqual(cells("copycats:copycat_half_panel", facing="north", offset="north"),
                         box(0, 8, 0, 4, 0, 1))

    def test_up_offset_east(self):
        # rotateZ(90): x' = y (8..16), y' = 1 - x; rotateX(90): y' = z (13..16), z' = 1 - y; flipZ.
        self.assertEqual(cells("copycats:copycat_half_panel", facing="up", offset="east"),
                         box(4, 8, 7, 8, 0, 8))


class BeamAndStepTest(unittest.TestCase):
    def test_beam_along_x(self):
        # aabb(8, 8, 16).move(4, 4, 0), axes(X) = rotateY(-90): x' = z, z' = 1 - x
        self.assertEqual(cells("copycats:copycat_beam", axis="x"), box(0, 8, 2, 6, 2, 6))

    def test_vertical_step_south_is_the_south_east_quarter(self):
        self.assertEqual(cells("copycats:copycat_vertical_step", facing="south"), box(4, 8, 0, 8, 4, 8))

    def test_vertical_slice_south_four_layers(self):
        self.assertEqual(cells("copycats:copycat_vertical_slice", facing="south", layers=4), box(4, 8, 0, 8, 4, 8))


class MultiStateTest(unittest.TestCase):
    def test_byte_top_northeast(self):
        # Block.box(8, 8, 0, 16, 16, 8): x east, y top, z north
        got = voxels("copycats:copycat_byte", {"top_northeast": "true", **{
            p: "false" for p in ("top_northwest", "top_southeast", "top_southwest", "bottom_northeast",
                                 "bottom_northwest", "bottom_southeast", "bottom_southwest")}})
        self.assertEqual(set(got), box(4, 8, 4, 8, 0, 4))
        self.assertEqual(set(got.values()), {"top_northeast"})

    def test_byte_panel_north_bottom_left(self):
        # facing north: horizontal WEST (negative) -> h = 8 - 8i = 0 for left (i=1); vertical UP -> v = 0;
        # d = 0 (north is negative); size (8, 8, 3)
        got = voxels("copycats:copycat_byte_panel", {"facing": "north", "bottom_left": "true",
                                                    "bottom_right": "false", "top_left": "false",
                                                    "top_right": "false"})
        self.assertEqual(set(got), box(0, 4, 0, 4, 0, 1))
        self.assertEqual(set(got.values()), {"bottom_left"})

    def test_stacked_half_layer_parts(self):
        # TOP (positive): aabb(16, 8, 2L).move(0, 8, 16 - 2L); BOTTOM (negative): same at y 0
        got = voxels("copycats:copycat_stacked_half_layer",
                     {"facing": "south", "positive_layers": "2", "negative_layers": "4"})
        top = {v for v, p in got.items() if p == "positive_layers"}
        bottom = {v for v, p in got.items() if p == "negative_layers"}
        self.assertEqual(top, box(0, 8, 4, 8, 6, 8))
        self.assertEqual(bottom, box(0, 8, 0, 4, 4, 8))

    def test_slab_double_has_both_parts(self):
        got = voxels("copycats:copycat_slab", {"axis": "y", "type": "double"})
        self.assertEqual({v for v, p in got.items() if p == "bottom"}, box(0, 8, 0, 4, 0, 8))
        self.assertEqual({v for v, p in got.items() if p == "top"}, box(0, 8, 4, 8, 0, 8))


class CreateBlocksTest(unittest.TestCase):
    def test_train_door_facing_north_is_flush_with_the_south_face(self):
        # vanilla DoorBlock NORTH_AABB = box(0, 0, 13, 16, 16, 16); Create's SlidingDoorBlock uses it
        # while closed and visible (SlidingDoorBlock.java:95-97)
        self.assertEqual(cells("create:train_door", facing="north", half="lower", hinge="left", open=False,
                               powered=False, visible=True), box(0, 8, 0, 8, 7, 8))

    def test_copycat_panel_facing_up_lies_on_the_floor(self):
        # AllShapes.CASING_3PX = shape(0, 0, 0, 16, 3, 16).forDirectional() (modelled for UP)
        self.assertEqual(cells("create:copycat_panel", facing="up"), box(0, 8, 0, 1, 0, 8))


class RegistryTest(unittest.TestCase):
    def test_every_state_of_every_block_has_a_shape(self):
        for block in SHAPES:
            for state in states_of(block):
                voxels(block, state)  # raises on a broken definition

    def test_unknown_property_values_are_rejected(self):
        with self.assertRaises(ValueError):
            voxels("copycats:copycat_layer", {"facing": "up", "layers": "9"})


if __name__ == "__main__":
    unittest.main()
