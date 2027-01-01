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


def cell(placements, pos):
    for p in placements:
        if p.pos == pos:
            return p
    return None


def solid_voxels(p):
    """Voxels (0..7 per axis, x=0 is the outer face at the front) the block at p fills."""
    from generator.shapes import SHAPES, voxels
    if p is None:
        return set()
    if p.id not in SHAPES:
        return {(a, b, c) for a in range(8) for b in range(8) for c in range(8)}
    return set(voxels(p.id, p.props))


def setback(placements, pos):
    """Per face voxel (y, z) on the front plane, how far (in 1/8) the cell's surface sits behind x=0."""
    vox = solid_voxels(cell(placements, pos))
    out = {}
    for vx, vy, vz in vox:
        out[(vy, vz)] = min(out.get((vy, vz), 8), vx)
    return {(vy, vz): out.get((vy, vz), 8) for vy in range(8) for vz in range(8)}


class Plan1FaceShapeTest(unittest.TestCase):
    """What main chat saw in car1_end_front_iso.png: a bumper, a face of loose boxes, a box on the
    roof, a heavy skirt. Each is read from the shapes of the lead car (x=0 is its front)."""

    @classmethod
    def setUpClass(cls):
        from generator.plans import plan1_201
        cls.car = plan1_201.build("car1")

    def test_lower_half_is_flush_with_the_black_face_so_it_is_not_a_bumper(self):
        for y in (1, 2):
            for z in (1, 2, 3):
                self.assertEqual(max(setback(self.car, (0, y, z)).values()), 0, (y, z))

    def test_black_face_is_one_plane_with_lamps_and_displays_in_fine_steps(self):
        for y in (3, 4, 5):
            for z in (1, 2, 3):
                self.assertLessEqual(max(setback(self.car, (0, y, z)).values()), 3, (y, z))

    def test_corners_are_one_chamfer_from_the_skirt_line_to_the_gutter(self):
        for z in (0, 4):
            ids = {cell(self.car, (0, y, z)).id for y in range(1, 5)}
            self.assertEqual(ids, {"copycats:copycat_vertical_slope"}, z)

    def test_glass_is_backed_by_black_so_the_face_reads_as_one_dark_surface(self):
        for z in (1, 2, 3):
            self.assertEqual(materials_at(self.car, (0, 3, z)), {"minecraft:black_concrete"}, z)
            self.assertIn("glass", cell(self.car, (0, 4, z)).id, z)
            self.assertEqual(materials_at(self.car, (1, 4, z)), {"minecraft:black_concrete"}, z)

    def test_no_loose_boxes_on_the_roof_over_the_cab(self):
        for x in range(0, 8):
            for z in range(5):
                mats = materials_at(self.car, (x, 6, z))
                self.assertFalse(mats & {"minecraft:black_concrete", "minecraft:red_concrete"}, (x, z, mats))

    def test_skirt_is_thin_and_the_coupler_hangs_from_the_body(self):
        """critique A2: the grey piece under the front (the coupler) floated below the skirt."""
        for z in (0, 1, 3, 4):
            vox = solid_voxels(cell(self.car, (0, 0, z)))
            self.assertLessEqual(max((v[0] for v in vox), default=-1) + 1, 2, z)
        vox = solid_voxels(cell(self.car, (0, 0, 2)))
        self.assertTrue(any(v[1] == 7 for v in vox), "coupler does not reach the underside of the body")
        self.assertLessEqual(max(v[0] for v in vox) + 1, 4)


def voxel_components(placements):
    """6-connected components of the car at 1/8 resolution, as a list of sets of cell positions.
    The bogies are left out: Create carries the body on them, they are not part of its silhouette."""
    solid = set()
    for p in placements:
        if p.id == "create:small_bogey":
            continue
        x, y, z = p.pos
        for vx, vy, vz in solid_voxels(p):
            solid.add(((x * 8 + vx) * 128 + (y * 8 + vy)) * 128 + (z * 8 + vz))
    steps = (128 * 128, -128 * 128, 128, -128, 1, -1)
    seen, comps = set(), []
    for start in solid:
        if start in seen:
            continue
        seen.add(start)
        stack, cells = [start], set()
        while stack:
            v = stack.pop()
            cells.add((v // 16384 // 8, v // 128 % 128 // 8, v % 128 // 8))
            for d in steps:
                n = v + d
                if n in solid and n not in seen and abs(n % 128 - v % 128) <= 1 \
                        and abs(n // 128 % 128 - v // 128 % 128) <= 1:
                    seen.add(n)
                    stack.append(n)
        comps.append(cells)
    return comps


class Plan1FloatingTest(unittest.TestCase):
    """critique A2: parts that look loose (pantograph, coupler) must touch the body face to face."""

    def test_every_car_is_one_connected_piece(self):
        from generator.plans import plan1_201
        for c in CARS:
            comps = sorted(voxel_components(plan1_201.build(c)), key=len)
            loose = [sorted(comp)[:4] for comp in comps[:-1]]
            self.assertEqual(loose, [], c)


class Plan1RoofTest(unittest.TestCase):
    """critique A2 on car2_iso_front.png: a black cross with loose white cubes, a chequered cooler."""

    @classmethod
    def setUpClass(cls):
        from generator.plans import plan1_201
        cls.car = plan1_201.build("car2")
        cls.high = {p.pos: p for p in cls.car if p.pos[1] >= 7}

    def test_only_pantograph_parts_go_above_the_body_and_none_is_black(self):
        """(b)(c): the body stays in y<=6; y>=7 holds pantograph parts only."""
        from generator.kit import PANTO_IDS
        self.assertTrue(self.high)
        for pos, p in self.high.items():
            self.assertIn(p.id, PANTO_IDS, pos)
            self.assertNotIn("black", p.material or "", pos)
        from generator.plans import plan1_201
        for c in CARS:
            for p in plan1_201.build(c):
                if p.id not in PANTO_IDS:
                    self.assertLessEqual(p.pos[1], 6, (c, p.pos, p.id))

    def test_pantograph_is_one_piece_with_the_body(self):
        """(a): no loose lump among the pantograph voxels; they join the base and the body."""
        comps = voxel_components(self.car)
        with_panto = [c for c in comps if any(pos in c for pos in self.high)]
        self.assertEqual(len(with_panto), 1)
        self.assertTrue(set(self.high) <= with_panto[0])
        self.assertTrue(any(y <= 5 for x, y, z in with_panto[0]), "the pantograph does not reach the body")

    def test_each_side_frame_reads_as_a_diamond_from_the_side(self):
        """Seen along z, the frame at z1 (and z3) is narrow at its foot and its top, widest between them,
        open in the middle, and reaches y8 or higher."""
        for fz in (1, 3):
            rows = {}
            for (x, y, z), p in self.high.items():
                if z == fz and p.id == "minecraft:iron_bars":
                    rows.setdefault(y, set()).add(x)
            ys = sorted(rows)
            self.assertGreaterEqual(ys[-1], 8, rows)
            widths = [max(rows[y]) - min(rows[y]) + 1 for y in ys]
            widest = max(widths)
            self.assertLess(widths[0], widest, rows)
            self.assertLess(widths[-1], widest, rows)
            knee = ys[widths.index(widest)]
            self.assertNotIn(min(rows[knee]) + widest // 2, rows[knee], "the diamond has no open middle")
            mids = {(min(r) + max(r)) / 2 for r in rows.values()}
            self.assertEqual(len(mids), 1, "the frame leans")

    def test_shoe_lies_across_the_whole_car_on_top(self):
        top = max(y for x, y, z in self.high)
        shoe_z = {z for (x, y, z), p in self.high.items() if y == top and p.id == "copycats:copycat_flat_pane"}
        self.assertEqual(shoe_z, {0, 2, 4})

    def test_cooler_is_one_colour_with_sloped_ends(self):
        roof_mats = {"minecraft:light_gray_concrete"}
        cooler = [p for p in self.car if p.pos[1] == 6 and 14 <= p.pos[0] <= 21]
        mats = set()
        for p in cooler:
            mats |= {p.material} if p.material else {m for _, m in p.materials}
        self.assertEqual(len(mats - roof_mats), 1, mats)
        self.assertFalse(mats & roof_mats, mats)
        for x in (14, 21):
            ids = {p.id for p in cooler if p.pos[0] == x}
            self.assertEqual(ids, {"copycats:copycat_slope"}, x)


if __name__ == "__main__":
    unittest.main()
