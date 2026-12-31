"""Plan 5 (301-like, unpainted aluminium with a yellow band): three cars that pass the build checks."""

import unittest

from generator.build import build_cars, car_grid
from generator.checks import validate
from generator.kit import BOGEY_X, LENGTH, bounds_errors
from generator.plans import plan5_301
from generator.schematic import VERSIONS, structure
from generator.shapes import kind_of
from generator.voxel import U, exterior_faces


class Plan5Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cars = build_cars(plan5_301)

    def test_three_cars_in_formation_order(self):
        self.assertEqual(list(self.cars), ["car1", "car2", "car3"])
        self.assertEqual(len(plan5_301.PLAN["formation"]), 3)

    def test_each_car_passes_bounds_and_schematic_checks(self):
        for name, car in self.cars.items():
            self.assertEqual(bounds_errors(car), [], name)
            compound, ranges = structure([car], VERSIONS["1.21.1"])
            self.assertEqual(validate(compound, ranges), [], name)
            self.assertLess(len(car), 2048, name)

    def test_bogeys_at_6_and_28(self):
        for name, car in self.cars.items():
            xs = sorted(p.pos[0] for p in car if p.id == "create:small_bogey")
            self.assertEqual(xs, list(BOGEY_X), name)

    def test_controls_only_in_the_lead_cars_facing_their_own_front(self):
        def controls(car):
            return [p for p in car if p.id == "create:controls"]
        self.assertEqual(controls(self.cars["car2"]), [])
        (c1,) = controls(self.cars["car1"])
        (c3,) = controls(self.cars["car3"])
        self.assertLess(c1.pos[0], 4)
        self.assertGreater(c3.pos[0], LENGTH - 5)
        self.assertEqual({c1.props["facing"], c3.props["facing"]}, {"east", "west"})

    def test_middle_car_carries_the_pantograph(self):
        above = {n: [p for p in car if p.pos[1] >= 7] for n, car in self.cars.items()}
        self.assertTrue(above["car2"])
        self.assertEqual(above["car1"], [])
        self.assertEqual(above["car3"], [])

    def test_lead_cars_have_two_headlights_under_the_cab_windows(self):
        for name, x in (("car1", 0), ("car3", LENGTH - 1)):
            lamps = [p for p in self.cars[name] if p.pos[0] == x and "minecraft:glowstone" in dict(p.materials).values()]
            self.assertEqual(len(lamps), 2, name)
            self.assertTrue(all(p.pos[1] == 2 for p in lamps), name)

    def test_copycats_cover_most_of_the_visible_surface_with_many_shapes(self):
        for name, car in self.cars.items():
            total, cc = exterior_faces(car_grid(car))
            self.assertGreaterEqual(cc / total, 0.7, name)
            kinds = {p.id for p in car if p.id.startswith("copycats:") and kind_of(p.id) in ("single", "multi")}
            self.assertGreaterEqual(len(kinds), 8, f"{name}: {sorted(kinds)}")

    def _top(self, g, vx, vz):
        return max((y for y in range(g.sy) if g.get(vx, y, vz)), default=-1)

    def test_air_conditioners_are_low_flat_boxes_with_lower_ends(self):
        g = car_grid(self.cars["car1"])
        for x0, x1 in ((8, 12), (21, 25)):
            def tops(xs, zs):
                return [self._top(g, vx, vz) for x in xs for vx in range(x * U, (x + 1) * U)
                        for vz in range(zs[0] * U, (zs[-1] + 1) * U)]
            middle, ends = tops(range(x0 + 1, x1), (2,)), tops((x0, x1), (1, 2, 3))
            self.assertEqual(len(set(t for t in middle)), 1, (x0, sorted(set(middle))))
            self.assertLessEqual(max(ends), max(middle), (x0, max(ends), max(middle)))
            crown = int(6.5 * U) - 1
            self.assertLessEqual(max(middle) - crown, U // 2, (x0, max(middle)))

    def test_front_skirt_hangs_from_the_body_without_a_gap(self):
        for name, mirror in (("car1", False), ("car3", True)):
            g = car_grid(self.cars[name])
            sx = g.sx
            for vx in range(U):
                gx = sx - 1 - vx if mirror else vx
                for vz in range(g.sz):
                    for vy in range(U):
                        if g.get(gx, vy, vz):
                            run = all(g.get(gx, y, vz) for y in range(vy, U + 1))
                            self.assertTrue(run, (name, vx, vy, vz))

    def test_pillars_around_the_cab_windows_are_thin_seen_from_the_front(self):
        g = car_grid(self.cars["car1"])
        for y in (3, 4):
            for z in (0, 1, 3, 4):
                zs = {vz for vx in range(U) for vy in range(y * U, (y + 1) * U)
                      for vz in range(z * U, (z + 1) * U) if g.get(vx, vy, vz)}
                self.assertLessEqual(len(zs), 2, (y, z, sorted(zs)))


if __name__ == "__main__":
    unittest.main()
