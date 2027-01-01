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

    def test_air_conditioners_are_flat_boxes_without_steps(self):
        """The top over the middle cells is one flat plane across the whole width (z=1..3), half a block
        over the crown at most; only the end cells slope, and each end falls steadily (one slope, no
        stair of slope_layers)."""
        g = car_grid(self.cars["car1"])
        crown = int(6.5 * U) - 1
        for x0, x1 in ((8, 12), (21, 25)):
            middle = {self._top(g, vx, vz) for vx in range((x0 + 1) * U, x1 * U) for vz in range(U, 4 * U)}
            self.assertEqual(len(middle), 1, (x0, sorted(middle)))
            (top,) = middle
            self.assertLessEqual(top - crown, U // 2, (x0, top))
            for x, step in ((x0, 1), (x1, -1)):
                xs = range(x * U, (x + 1) * U)[::step]
                for vz in range(U, 4 * U):
                    profile = [self._top(g, vx, vz) for vx in xs]
                    rises = [b - a for a, b in zip(profile, profile[1:])]
                    self.assertTrue(all(r in (0, 1) for r in rises), (x, vz, profile))
                    self.assertLessEqual(profile[-1], top, (x, vz, profile))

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

    def _first_opaque(self, g, vx_range, vy, vz):
        for i, vx in enumerate(vx_range):
            c = g.get(vx, vy, vz)
            if c and not g.is_glass(c):
                return i
        return None

    def test_cab_windows_are_set_back_two_eighths_onto_an_opaque_face(self):
        """Looking straight at either lead face through the cab window rows (y=3-4), every ray beside the
        gangway door stops on an opaque surface in the front block: the window face 2/8 behind the
        face, the corner pillars flush. Nothing of the cab interior shows."""
        for name, mirror in (("car1", False), ("car3", True)):
            g = car_grid(self.cars[name])
            xs = [g.sx - 1 - v for v in range(U)] if mirror else list(range(U))
            zs = {0: (4, 8), 1: (0, 8), 3: (0, 8), 4: (0, 4)}  # window part of each column, in 1/8
            if mirror:
                zs = {4 - z: (8 - b, 8 - a) for z, (a, b) in zs.items()}
            for y in (3, 4):
                for z in (0, 1, 3, 4):
                    lo, hi = zs[z]
                    for vz in range(z * U, (z + 1) * U):
                        for vy in range(y * U, (y + 1) * U):
                            depth = self._first_opaque(g, xs, vy, vz)
                            self.assertIsNotNone(depth, (name, y, z, vz, vy))
                            expected = 2 if lo <= vz - z * U < hi else 0
                            self.assertEqual(depth, expected, (name, y, z, vz, vy))

    def test_no_part_floats_free_of_the_car(self):
        for name, car in self.cars.items():
            g = car_grid(car)
            # the bogeys are their own entities under the car (kit.bogies), drawn in the cells around x
            bogey = {(bx + d, 0, 2) for bx in BOGEY_X for d in (-1, 0, 1)}
            occupied = {(x, y, z) for x, y, z, _ in g.occupied() if (x // U, y // U, z // U) not in bogey}
            start = next(iter(occupied))
            seen, stack = {start}, [start]
            while stack:
                x, y, z = stack.pop()
                for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                    n = (x + d[0], y + d[1], z + d[2])
                    if n in occupied and n not in seen:
                        seen.add(n)
                        stack.append(n)
            loose = occupied - seen
            self.assertEqual(len(loose), 0, (name, len(loose), sorted(loose)[:5]))

if __name__ == "__main__":
    unittest.main()
