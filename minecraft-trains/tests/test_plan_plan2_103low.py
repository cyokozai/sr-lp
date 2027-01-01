"""Plan 2 (103 low-cab, Kumoha 102 + Moha 103 + Kuha 103): what a builder gets from the generated cars."""

import unittest

from generator import kit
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

    def front_cells(self, car="car1"):
        return {p.pos: p for p in self.cars[car] if p.pos[0] == 0 and 1 <= p.pos[2] <= 3}

    def test_face_below_above_and_between_the_windows_is_one_surface(self):
        # front-most voxel (1/8 units from the face plane x=0) of every face cell, rows y=1..5
        front = {pos: min(v[0] for v in kit._vox(p.id, dict(p.state)))
                 for pos, p in self.front_cells().items() if 1 <= pos[1] <= 5}
        self.assertEqual(len(front), 15)
        lamp = (0, 5, 2)
        body = {pos: d for pos, d in front.items() if pos != lamp}
        self.assertLessEqual(max(body.values()) - min(body.values()), 1, body)
        self.assertGreaterEqual(min(body.values()), 3, body)
        # the headlight stands 1/8 to 2/8 proud of the forehead beside it, not a box
        self.assertIn(front[(0, 5, 1)] - front[lamp], (1, 2), front)

    def test_headlight_is_in_the_forehead_and_not_on_the_roof(self):
        cells = self.front_cells()
        def has_lamp(p):
            return plan.LIV.lamp in (p.material or "") or any(plan.LIV.lamp in m for _, m in p.materials)
        self.assertTrue(has_lamp(cells[(0, 5, 2)]))
        self.assertFalse(any(has_lamp(p) for pos, p in cells.items() if pos[1] >= 6))


def voxel_components(placements):
    """6-connected groups of occupied 1/8 voxels, largest first, each as a set of (x, y, z)."""
    g = car_grid(placements)
    filled = {(x, y, z) for x, y, z, _ in g.occupied()}
    groups = []
    while filled:
        start = filled.pop()
        group, todo = {start}, [start]
        while todo:
            x, y, z = todo.pop()
            for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                n = (x + d[0], y + d[1], z + d[2])
                if n in filled:
                    filled.remove(n)
                    group.add(n)
                    todo.append(n)
        groups.append(group)
    return sorted(groups, key=len, reverse=True)


class ConnectedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cars = build_cars(plan)

    def test_no_part_floats_free_of_the_car_body(self):
        # the bogey preview shape is display only (Create draws it on the rail), so it is left out
        for name, car in self.cars.items():
            groups = voxel_components([p for p in car if p.id != "create:small_bogey"])
            loose = [(len(g), min(g)) for g in groups[1:]]
            self.assertEqual(loose, [], name)

    def panto_voxels(self):
        x0, x1 = (plan.PANTO_X - 3) * 8, (plan.PANTO_X + 4) * 8
        part = [p for p in self.cars["car2"] if p.pos[1] >= HEIGHT - 1 and x0 <= p.pos[0] * 8 < x1]
        return voxel_components(part)

    def test_pantograph_stands_on_its_base_plate_in_one_piece(self):
        groups = self.panto_voxels()
        panto = groups[0]
        ys = {v[1] for v in panto}
        self.assertEqual(min(ys), (HEIGHT - 1) * 8, "reaches down to the base plate on the roof")
        self.assertIn(max(ys) // 8, (8, 9), "the shoe is at y=8..9")
        above = {v for g in groups for v in g if v[1] >= HEIGHT * 8}
        self.assertLessEqual(above, panto, "every part above the roof hangs on the base")

    def test_pantograph_is_a_diamond_seen_from_the_side(self):
        top, bottom = {}, {}
        for x, y, _ in self.panto_voxels()[0]:
            if y >= HEIGHT * 8:
                top[x // 8] = max(top.get(x // 8, 0), y)
                bottom[x // 8] = min(bottom.get(x // 8, 99), y)
        p = plan.PANTO_X
        self.assertEqual(sorted(top), list(range(p - 2, p + 3)), top)
        for d in (1, 2):
            self.assertEqual(top[p - d], top[p + d], "symmetric")
            self.assertEqual(bottom[p - d], bottom[p + d], "symmetric")
        self.assertLess(top[p - 2], top[p - 1], "the side corners are lower than the top")
        self.assertGreater(bottom[p - 2], bottom[p - 1], "and higher than the bottom")
        inside = {(p, y, z) for y in range(HEIGHT, HEIGHT + 3) for z in (1, 3)}
        held = {q.pos for q in self.cars["car2"]}
        self.assertTrue(any(c not in held for c in inside), "the diamond is open in the middle")

    def test_only_the_pantograph_rises_above_the_body(self):
        panto = {q.pos for q in plan.pantograph(plan.PANTO_X)}
        for name, car in self.cars.items():
            high = {q.pos for q in car if q.pos[1] >= HEIGHT}
            self.assertLessEqual(high, panto, name)
            body = [q for q in car if q.pos not in panto]
            self.assertLessEqual(max(q.pos[1] for q in body), HEIGHT - 1, name)


if __name__ == "__main__":
    unittest.main()
