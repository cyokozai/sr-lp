"""Plan 1 (201-like, three cars) read back from the files the build writes."""

import os
import tempfile
import unittest

from generator.build import build_all
from generator.kit import PANTO_IDS
from generator.nbt import read_gzip

PID = "plan1_201"
CARS = ("car1", "car2", "car3")


def blocks_of(s):
    for b in s["blocks"]:
        entry = s["palette"][b["state"]]
        yield [int(v) for v in b["pos"]], entry["Name"], entry.get("Properties", {})


class Plan1Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out = cls._tmp.name
        cls.plan = build_all(cls.out, only=[PID], renders=False)["plans"][PID]
        cls.cars = {c: read_gzip(os.path.join(cls.out, "schematics", "1.21.1", f"{PID}_{c}.nbt")) for c in CARS}

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_three_cars_and_the_set_are_written(self):
        names = sorted(os.listdir(os.path.join(self.out, "schematics", "1.21.1")))
        self.assertEqual(names, [f"{PID}_{c}.nbt" for c in CARS] + [f"{PID}_set.nbt"])
        self.assertEqual(self.plan["plan"]["formation"], ["クハ201", "モハ201", "クハ201"])

    def test_cars_stay_inside_35_by_5_and_under_y7_except_the_pantograph(self):
        for c, s in self.cars.items():
            for (x, y, z), name, _ in blocks_of(s):
                self.assertTrue(0 <= x < 35 and 0 <= z < 5, (c, x, y, z, name))
                self.assertTrue(y < 7 or name in PANTO_IDS, (c, x, y, z, name))
            self.assertLess(len(s["blocks"]), 2048, c)

    def test_bogies_sit_at_x6_and_x28(self):
        for c, s in self.cars.items():
            xs = sorted(x for (x, y, z), name, _ in blocks_of(s) if name == "create:small_bogey")
            self.assertEqual(xs, [6, 28], c)

    def test_both_lead_cars_have_controls_pointing_along_the_track_from_their_cab_end(self):
        def controls(c):
            return [(x, p["facing"]) for (x, y, z), name, p in blocks_of(self.cars[c]) if name == "create:controls"]
        self.assertEqual(controls("car2"), [])
        (x1, f1), = controls("car1")
        (x3, f3), = controls("car3")
        self.assertLessEqual(x1, 2)
        self.assertGreaterEqual(x3, 32)
        self.assertEqual({f1, f3}, {"east", "west"})

    def test_pantograph_only_on_the_motor_car(self):
        set_s = read_gzip(os.path.join(self.out, "schematics", "1.21.1", f"{PID}_set.nbt"))
        high = {x // 36 for (x, y, z), name, _ in blocks_of(set_s) if y >= 7}
        self.assertEqual(high, {1})

    def test_copycats_cover_most_of_the_outside_with_many_shapes(self):
        for c in CARS:
            car = self.plan[c]
            self.assertGreaterEqual(car["copycat_share_of_visible_faces"], 0.7, c)
            kinds = [k for k in car["copycat_blocks_by_id"] if k.startswith("copycats:")]
            self.assertGreaterEqual(len(kinds), 8, (c, kinds))



def materials_at(placements, pos):
    """Every material visible in the cell at pos: the block itself, or its copycat materials."""
    for p in placements:
        if p.pos == pos:
            if p.material:
                return {p.material}
            if p.materials:
                return {m for _, m in p.materials}
            return {p.id}
    return set()


class Plan1FaceTest(unittest.TestCase):
    """The 201 face read from the placements of the lead car (x=0 is its front)."""

    @classmethod
    def setUpClass(cls):
        from generator.plans import plan1_201
        cls.car = plan1_201.build("car1")

    def test_upper_half_of_the_face_is_black_and_the_lower_half_vermilion(self):
        orange, black = "minecraft:orange_concrete", "minecraft:black_concrete"
        for z in range(5):
            for y in (3, 4, 5):
                self.assertNotIn(orange, materials_at(self.car, (0, y, z)), (y, z))
            for y in (1, 2):
                self.assertIn(orange, materials_at(self.car, (0, y, z)), (y, z))
                self.assertNotIn(black, materials_at(self.car, (0, y, z)), (y, z))

    def test_two_headlights_at_the_top_corners(self):
        lit = [z for z in range(5) if "minecraft:glowstone" in materials_at(self.car, (0, 5, z))]
        self.assertEqual(lit, [1, 3])

    def test_side_wall_behind_the_front_corner_is_solid(self):
        """No window right behind the front corner, so the corner does not stand out as a blade."""
        for z in (0, 4):
            for y in (3, 4):
                self.assertNotIn("glass", " ".join(materials_at(self.car, (1, y, z))), (y, z))


if __name__ == "__main__":
    unittest.main()
