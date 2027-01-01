"""Plan 4 (205 series converted cab car): three cars that pass the build checks and use Copycats+ widely."""

import tempfile
import unittest

from generator.build import build_all
from generator.kit import BOGEY_X, HEIGHT, LENGTH, PANTO_IDS, WIDTH
from generator.nbt import read_gzip
from generator.shapes import SHAPES, voxels
from generator.plans import plan4_205conv as plan

PID = "plan4_205conv"


def painted(p):
    """{voxel (0..7 each): material} of a placement, for copycats and plain blocks alike."""
    tags = voxels(p.id, p.props)
    mats = dict(p.materials)
    return {v: mats.get(t, p.material or p.id) for v, t in tags.items()}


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

    def at(self, car, pos):
        return next((p for p in self.cars[car] if p.pos == pos), None)

    def test_windscreen_and_lamp_row_are_one_dark_flush_sheet(self):
        # y=3..5 across the face: every cell reaches the face plane (voxel x=0) and is dark or a lamp,
        # so the lamp row and the screen read as one surface instead of a lip over a hole
        lit = {"minecraft:glowstone", "minecraft:red_concrete", "minecraft:orange_concrete"}
        for y in (3, 4, 5):
            for z in (1, 2, 3):
                p = self.at("car1", (0, y, z))
                face = {m for v, m in painted(p).items() if v[0] == 0}
                self.assertTrue(face, (y, z, p))
                self.assertTrue(face <= {"minecraft:black_concrete"} | lit, (y, z, face))

    def test_front_corners_close_against_the_face(self):
        # the corner cell's face toward the middle of the front is full, so no gap opens beside the sheet
        for car, x in (("car1", 0), ("car3", 34)):
            for y in (3, 4):
                for z, edge in ((0, 7), (4, 0)):
                    vox = painted(self.at(car, (x, y, z)))
                    self.assertGreaterEqual(sum(1 for v in vox if v[2] == edge and v[1] == 3), 7, (car, y, z))

    def test_band_under_the_windscreen_is_flush_with_the_screen(self):
        for z in (1, 2, 3):
            band = painted(self.at("car1", (0, 2, z)))
            self.assertTrue(any(v[0] == 0 and m == "minecraft:light_blue_concrete" for v, m in band.items()))

    def test_yellow_band_over_the_side_windows_is_thin_and_flush(self):
        for x in range(2, 33):
            for z, outer in ((0, 0), (4, 7)):
                yellow = [v for v, m in painted(self.at("car1", (x, 5, z))).items() if m == "minecraft:yellow_concrete"]
                self.assertTrue(yellow, (x, z))
                self.assertLessEqual(max(v[1] for v in yellow) + 1, 2, (x, z))  # at most 2/8 tall
                self.assertTrue(any(v[2] == outer for v in yellow), (x, z))      # on the side face

    def test_front_skirt_is_at_most_half_a_block_tall(self):
        for z in (1, 3):
            vox = painted(self.at("car1", (0, 0, z)))
            self.assertTrue(vox)
            self.assertLessEqual(len({v[1] for v in vox}), 4, z)    # at most half a block tall

    def test_nothing_hangs_loose_from_the_body(self):
        # every voxel of every placement (bogeys excepted: Create seats them on the rail) must be linked
        # through faces to the one big body, so no coupler, hose head, tank or pantograph floats
        for name, car in self.cars.items():
            cells = set()
            for p in car:
                if p.id == "create:small_bogey":
                    continue
                x, y, z = p.pos
                tags = voxels(p.id, p.props) if p.id in SHAPES else [
                    (a, b, c) for a in range(8) for b in range(8) for c in range(8)]
                cells |= {(x * 8 + a, y * 8 + b, z * 8 + c) for a, b, c in tags}
            start = next(iter(cells))
            seen, todo = {start}, [start]
            while todo:
                x, y, z = todo.pop()
                for n in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1)):
                    if n in cells and n not in seen:
                        seen.add(n)
                        todo.append(n)
            loose = sorted(cells - seen)
            self.assertEqual(loose, [], (name, len(loose), loose[:3]))

if __name__ == "__main__":
    unittest.main()
