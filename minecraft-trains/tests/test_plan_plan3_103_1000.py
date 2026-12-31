"""Plan 3 (103 series 1000-like): three cars that pass the build checks and use copycats well."""

import tempfile
import unittest

from generator import kit
from generator.blocks import color_of
from generator.build import build_plan, car_grid
from generator.plans import plan3_103_1000 as plan
from generator.shapes import kind_of
from generator.voxel import U


class Plan3Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.summary, cls.files, _ = build_plan(plan, cls._tmp.name, renders=False)
        cls.cars = {f"car{i + 1}": plan.build(f"car{i + 1}") for i in range(3)}

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def ids(self, car):
        return [p.id for p in self.cars[car]]

    def test_three_cars_are_written(self):
        self.assertEqual(plan.PLAN["id"], "plan3_103_1000")
        self.assertEqual(len(plan.PLAN["formation"]), 3)
        names = sorted(p.rsplit("/", 1)[-1] for p in self.files)
        self.assertEqual(names, [f"plan3_103_1000_{n}.nbt" for n in ("car1", "car2", "car3", "set")])

    def test_cars_fit_the_frame_and_block_limit(self):
        for name, car in self.cars.items():
            self.assertEqual(kit.bounds_errors(car), [], name)
            self.assertLess(self.summary[name]["blocks_total"], 2048, name)

    def test_bogeys_at_6_and_28(self):
        for name, car in self.cars.items():
            xs = sorted(p.pos[0] for p in car if p.id == "create:small_bogey")
            self.assertEqual(xs, [6, 28], name)

    def test_both_lead_cars_drive_outward_and_the_middle_car_has_no_cab(self):
        def controls(car):
            return [(p.pos[0], p.props["facing"]) for p in self.cars[car] if p.id == "create:controls"]
        # kit.cab(): the controls face the driver's seat behind them (east for a front at x=0)
        self.assertEqual([f for _, f in controls("car1")], ["east"])
        self.assertTrue(all(x < 4 for x, _ in controls("car1")))
        self.assertEqual([f for _, f in controls("car3")], ["west"])
        self.assertTrue(all(x > 30 for x, _ in controls("car3")))
        self.assertEqual(controls("car2"), [])

    def test_only_the_moha_carries_a_pantograph(self):
        above = {name: [p for p in car if p.pos[1] >= 7] for name, car in self.cars.items()}
        self.assertEqual(above["car1"], [])
        self.assertEqual(above["car3"], [])
        self.assertTrue(above["car2"])

    def test_copycats_cover_the_visible_surface(self):
        for name in self.cars:
            self.assertGreaterEqual(self.summary[name]["copycat_share_of_visible_faces"], 0.7, name)

    def test_at_least_eight_copycat_shapes(self):
        for name, car in self.cars.items():
            kinds = {i for i in self.ids(name) if kind_of(i) in ("single", "multi")}
            self.assertGreaterEqual(len(kinds), 8, f"{name}: {sorted(kinds)}")

    def test_copycats_cover_at_least_72_percent_of_the_visible_surface(self):
        for name in self.cars:
            self.assertGreaterEqual(self.summary[name]["copycat_share_of_visible_faces"], 0.72, name)

    def test_roof_is_not_darker_than_the_body(self):
        def lum(block):
            h = color_of(block).lstrip("#")
            r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
            return 0.2126 * r + 0.7152 * g + 0.0722 * b
        crown = next(p for p in self.cars["car2"] if p.pos == (30, 6, 2))
        self.assertGreaterEqual(lum(crown.material), lum(plan.LIV.body))

    def test_skirt_is_set_back_under_the_face(self):
        # front half of the y=0 row at the face (x=0): only the coupler (z=2) reaches it
        g = car_grid(self.cars["car1"])
        reached = {vz // U for vx in range(U // 2) for vy in range(U) for vz in range(5 * U) if g.get(vx, vy, vz)}
        self.assertEqual(reached, {2})

    def test_no_board(self):
        for name in self.cars:
            self.assertNotIn("copycats:copycat_board", self.ids(name))


if __name__ == "__main__":
    unittest.main()
