"""Plan 2 (103 low-cab, Kumoha 102 + Moha 103 + Kuha 103): what a builder gets from the generated cars."""

import unittest

from generator.build import build_cars, car_grid
from generator.kit import BOGEY_X, HEIGHT, LENGTH, PANTO_IDS, WIDTH
from generator.plans import plan2_103low as plan
from generator.voxel import exterior_faces

COPYCAT_KINDS_MIN = 8
VISIBLE_SHARE_MIN = 0.7


class Plan2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cars = build_cars(plan)

    def test_three_cars_in_the_kawagoe_line_order(self):
        self.assertEqual(list(self.cars), ["car1", "car2", "car3"])
        self.assertEqual(plan.PLAN["formation"], ["クモハ102", "モハ103", "クハ103"])

    def test_every_block_is_inside_the_car_and_only_pantograph_parts_rise_above_y6(self):
        for name, car in self.cars.items():
            for p in car:
                x, y, z = p.pos
                self.assertTrue(0 <= x < LENGTH and 0 <= z < WIDTH and y >= 0, (name, p))
                if y >= HEIGHT:
                    self.assertIn(p.id, PANTO_IDS, (name, p))

    def test_each_car_stays_under_the_contraption_limit(self):
        for name, car in self.cars.items():
            self.assertLess(len(car), 2048, name)

    def test_two_bogeys_per_car_at_the_kit_positions(self):
        for name, car in self.cars.items():
            xs = sorted(p.pos[0] for p in car if p.id == "create:small_bogey")
            self.assertEqual(xs, list(BOGEY_X), name)

    def test_both_lead_cars_carry_controls_facing_out_of_their_front(self):
        def controls(car):
            return [(p.pos, p.props["facing"]) for p in car if p.id == "create:controls"]
        self.assertEqual([pos[0] for pos, _ in controls(self.cars["car1"])], [1])
        self.assertEqual([pos[0] for pos, _ in controls(self.cars["car3"])], [LENGTH - 2])
        self.assertEqual(controls(self.cars["car2"]), [])

    def test_only_the_moha_carries_a_pantograph(self):
        panto = {n: any(p.pos[1] >= HEIGHT for p in car) for n, car in self.cars.items()}
        self.assertEqual(panto, {"car1": False, "car2": True, "car3": False})

    def test_no_copycat_board_and_no_glass_as_a_copycat_material(self):
        for name, car in self.cars.items():
            for p in car:
                self.assertNotEqual(p.id, "copycats:copycat_board")
                mats = [p.material] + [m for _, m in p.materials]
                self.assertFalse(any(m and "glass" in m for m in mats), (name, p))

    def test_copycats_cover_most_of_the_visible_surface_with_many_shapes(self):
        for name, car in self.cars.items():
            total, cc = exterior_faces(car_grid(car))
            self.assertGreaterEqual(cc / total, VISIBLE_SHARE_MIN, name)
            kinds = {p.id for p in car if p.id.startswith("copycats:")}
            self.assertGreaterEqual(len(kinds), COPYCAT_KINDS_MIN, (name, sorted(kinds)))

    def test_side_pattern_has_four_double_doors_per_side(self):
        for pattern in (plan.SIDE_CAB, plan.SIDE_MID):
            self.assertEqual(len(pattern), LENGTH)
            self.assertEqual(pattern.count("DD"), 4)


if __name__ == "__main__":
    unittest.main()
