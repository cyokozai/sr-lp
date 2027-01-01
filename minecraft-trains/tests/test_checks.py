"""The validator must catch each hazard, so the generator can refuse to write a bad file."""

import unittest

from generator.checks import validate
from generator.nbt import Int, String


def structure(blocks, palette, size=(20, 7, 3)):
    return {
        "DataVersion": Int(3955),
        "size": [Int(v) for v in size],
        "palette": palette,
        "blocks": blocks,
        "entities": [],
    }


def block(state, x, y=1, z=0, nbt=None):
    b = {"state": Int(state), "pos": [Int(x), Int(y), Int(z)]}
    if nbt is not None:
        b["nbt"] = nbt
    return b


BOGEY = {"Name": "create:small_bogey", "Properties": {"axis": "x", "waterlogged": "false"}}
SLOPE = {"Name": "copycats:copycat_slope", "Properties": {"facing": "south", "half": "bottom"}}
GOOD_SLOPE_NBT = {"id": "copycats:copycat", "Material": {"Name": "minecraft:orange_concrete"},
                  "Item": {"id": "minecraft:orange_concrete", "count": Int(1)}}


class ValidateTest(unittest.TestCase):
    def test_a_clean_car_passes(self):
        s = structure([block(0, 3, 0, 1), block(0, 16, 0, 1), block(1, 5, 5, 0, GOOD_SLOPE_NBT)], [BOGEY, SLOPE])
        self.assertEqual(validate(s, [(0, 20)]), [])

    def test_copycat_board_is_rejected(self):
        board = {"Name": "copycats:copycat_board"}
        s = structure([block(0, 3, 0, 1), block(0, 16, 0, 1), block(1, 5)], [BOGEY, board])
        self.assertTrue(any("copycat_board" in e for e in validate(s, [(0, 20)])))

    def test_material_and_item_mismatch_is_rejected(self):
        bad = dict(GOOD_SLOPE_NBT, Item={"id": "minecraft:lime_concrete", "count": Int(1)})
        s = structure([block(0, 3, 0, 1), block(0, 16, 0, 1), block(1, 5, 5, 0, bad)], [BOGEY, SLOPE])
        self.assertTrue(any("Material" in e for e in validate(s, [(0, 20)])))

    def test_create_copycat_id_on_a_copycats_plus_block_is_rejected(self):
        bad = dict(GOOD_SLOPE_NBT, id="create:copycat")
        s = structure([block(0, 3, 0, 1), block(0, 16, 0, 1), block(1, 5, 5, 0, bad)], [BOGEY, SLOPE])
        self.assertTrue(any("create:copycat" in e for e in validate(s, [(0, 20)])))

    def test_multistate_with_top_level_material_is_rejected(self):
        slab = {"Name": "copycats:copycat_slab", "Properties": {"axis": "y", "type": "bottom"}}
        bad = {"id": "copycats:multistate_copycat", "Material": {"Name": "minecraft:stone"}, "material_data": {}}
        s = structure([block(0, 3, 0, 1), block(0, 16, 0, 1), block(1, 5, 1, 0, bad)], [BOGEY, slab])
        self.assertTrue(any("multistate" in e for e in validate(s, [(0, 20)])))

    def test_non_cube_material_is_rejected(self):
        bad = dict(GOOD_SLOPE_NBT, Material={"Name": "minecraft:glass"}, Item={"id": "minecraft:glass", "count": Int(1)})
        s = structure([block(0, 3, 0, 1), block(0, 16, 0, 1), block(1, 5, 5, 0, bad)], [BOGEY, SLOPE])
        self.assertTrue(any("material" in e.lower() for e in validate(s, [(0, 20)])))

    def test_bogeys_closer_than_three_are_rejected(self):
        s = structure([block(0, 3, 0, 1), block(0, 5, 0, 1)], [BOGEY])
        self.assertTrue(any("bogey" in e for e in validate(s, [(0, 20)])))

    def test_bogeys_too_close_across_cars_are_rejected(self):
        s = structure([block(0, 3, 0, 1), block(0, 18, 0, 1), block(0, 20, 0, 1), block(0, 30, 0, 1)], [BOGEY],
                      size=(40, 7, 3))
        self.assertTrue(any("bogey" in e for e in validate(s, [(0, 19), (20, 40)])))

    def test_too_many_blocks_in_one_car_is_rejected(self):
        stone = {"Name": "minecraft:stone"}
        blocks = [block(0, 3, 0, 1), block(0, 16, 0, 1)]
        blocks += [block(1, x, y, z) for x in range(20) for y in range(1, 120) for z in range(3)][:2050]
        s = structure(blocks, [BOGEY, stone], size=(20, 120, 3))
        self.assertTrue(any("2048" in e for e in validate(s, [(0, 20)])))

    def test_car_without_two_bogeys_is_rejected(self):
        s = structure([block(0, 3, 0, 1)], [BOGEY])
        self.assertTrue(any("bogey" in e for e in validate(s, [(0, 20)])))

    def test_only_pantograph_parts_may_rise_above_y6(self):
        stone = {"Name": "minecraft:stone"}
        bars = {"Name": "minecraft:iron_bars", "Properties": {"east": "true", "west": "true", "north": "false",
                                                             "south": "false", "waterlogged": "false"}}
        ok = structure([block(0, 3, 0, 1), block(0, 16, 0, 1), block(1, 5, 7, 1)], [BOGEY, bars])
        bad = structure([block(0, 3, 0, 1), block(0, 16, 0, 1), block(1, 5, 7, 1)], [BOGEY, stone])
        self.assertEqual(validate(ok, [(0, 35)]), [])
        self.assertTrue(any("above y=6" in e for e in validate(bad, [(0, 35)])))

    def test_copycat_above_y6_must_hang_on_y6(self):
        layer = lambda layers: {"Name": "copycats:copycat_layer", "Properties": {"facing": "up", "layers": str(layers)}}
        nbt = GOOD_SLOPE_NBT
        base = [block(1, 5, 6, 1, nbt)]                 # full-height copycat layer at y=6
        ok = structure([block(0, 3, 0, 1), block(0, 16, 0, 1)] + base + [block(2, 5, 7, 1, nbt)],
                       [BOGEY, layer(8), layer(1)])
        loose = structure([block(0, 3, 0, 1), block(0, 16, 0, 1)] + base + [block(2, 8, 7, 1, nbt)],
                          [BOGEY, layer(8), layer(1)])
        self.assertEqual(validate(ok, [(0, 35)]), [])
        self.assertTrue(any("y=6" in e for e in validate(loose, [(0, 35)])))

    def test_unknown_block_above_y6_is_rejected(self):
        odd = {"Name": "minecraft:diamond_block"}
        s = structure([block(0, 3, 0, 1), block(0, 16, 0, 1), block(1, 5, 7, 1)], [BOGEY, odd])
        self.assertTrue(any("above y=6" in e for e in validate(s, [(0, 35)])))

    def test_block_in_the_gap_between_cars_is_rejected(self):
        stone = {"Name": "minecraft:stone"}
        s = structure([block(0, 3, 0, 1), block(0, 16, 0, 1), block(0, 39, 0, 1), block(0, 52, 0, 1),
                       block(1, 35, 2, 1)], [BOGEY, stone], size=(71, 7, 5))
        self.assertTrue(any("gap" in e for e in validate(s, [(0, 35), (36, 71)])))

    def test_multistate_parts_must_match_the_state(self):
        panel = {"Name": "copycats:copycat_byte_panel", "Properties": {
            "facing": "west", "top_left": "true", "top_right": "false", "bottom_left": "false",
            "bottom_right": "false", "waterlogged": "false"}}
        part = {"material": {"Name": "minecraft:black_concrete"},
                "consumedItem": {"id": "minecraft:black_concrete", "count": Int(1)}}
        good = {"id": "copycats:multistate_copycat", "material_data": {"top_left": part}}
        bad = {"id": "copycats:multistate_copycat", "material_data": {"top_left": part, "top_right": part}}
        for nbt, ok in ((good, True), (bad, False)):
            s = structure([block(0, 3, 0, 1), block(0, 16, 0, 1), block(1, 0, 3, 2, nbt)], [BOGEY, panel])
            self.assertEqual(validate(s, [(0, 35)]) == [], ok)


if __name__ == "__main__":
    unittest.main()
