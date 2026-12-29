"""Plan 4 (205 series converted cab car): three cars that pass the build checks and use Copycats+ widely."""

import tempfile
import unittest

from generator.build import build_all
from generator.kit import BOGEY_X, HEIGHT, LENGTH, PANTO_IDS, WIDTH
from generator.nbt import read_gzip
from generator.plans import plan4_205conv as plan

PID = "plan4_205conv"


class Plan4Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out = cls._tmp.name
        cls.summary = build_all(cls.out, only=[PID], renders=False)["plans"][PID]
        cls.cars = {f"car{i + 1}": plan.build(f"car{i + 1}") for i in range(3)}

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_three_cars_kuha_moha_kumoha(self):
        self.assertEqual(len(plan.PLAN["formation"]), 3)
        self.assertTrue(plan.PLAN["formation"][0].startswith("クハ"))
        self.assertTrue(plan.PLAN["formation"][1].startswith("モハ"))
        self.assertTrue(plan.PLAN["formation"][2].startswith("クモハ"))

    def test_side_patterns_are_35_long_with_four_double_doors(self):
        for pattern in (plan.SIDE_CAB, plan.SIDE_MID):
            self.assertEqual(len(pattern), LENGTH)
            self.assertEqual(pattern.count("DD"), 4)

    def test_cars_fit_the_envelope(self):
        for name, car in self.cars.items():
            for p in car:
                x, y, z = p.pos
                self.assertTrue(0 <= x < LENGTH and 0 <= z < WIDTH, (name, p))
                self.assertTrue(y < HEIGHT or p.id in PANTO_IDS, (name, p))

    def test_block_count_and_file_size(self):
        for name in self.cars:
            self.assertLess(self.summary[name]["blocks_total"], 2048)
            s = read_gzip(f"{self.out}/schematics/1.21.1/{PID}_{name}.nbt")
            self.assertEqual(len(s["blocks"]), self.summary[name]["blocks_total"])

    def test_two_bogeys_per_car(self):
        for car in self.cars.values():
            bogeys = sorted(p.pos for p in car if p.id == "create:small_bogey")
            self.assertEqual([b[0] for b in bogeys], list(BOGEY_X))

    def test_controls_only_on_the_cab_cars_facing_their_front(self):
        def controls(car):
            return [p for p in car if p.id == "create:controls"]
        self.assertEqual(controls(self.cars["car2"]), [])
        front1 = controls(self.cars["car1"])
        front3 = controls(self.cars["car3"])
        self.assertEqual(len(front1), 1)
        self.assertEqual(len(front3), 1)
        self.assertLess(front1[0].pos[0], 3)
        self.assertGreater(front3[0].pos[0], LENGTH - 4)

    def test_pantograph_only_on_the_kumoha(self):
        def high(car):
            return [p for p in car if p.pos[1] >= HEIGHT]
        self.assertEqual(high(self.cars["car1"]), [])
        self.assertEqual(high(self.cars["car2"]), [])
        self.assertTrue(high(self.cars["car3"]))

    def test_copycats_cover_most_of_the_outside(self):
        for name in self.cars:
            self.assertGreaterEqual(self.summary[name]["copycat_share_of_visible_faces"], 0.7, name)
            self.assertGreaterEqual(len(self.summary[name]["copycat_blocks_by_id"]), 8, name)

    def test_no_board(self):
        for car in self.cars.values():
            self.assertFalse(any(p.id == "copycats:copycat_board" for p in car))


if __name__ == "__main__":
    unittest.main()
