"""Behaviour of the generated files for the sample plan, read back from disk."""

import json
import os
import tempfile
import unittest

from generator.build import build_all, car_grid
from generator.nbt import Int, read_gzip
from generator.plans import sample
from generator.shapes import SHAPES, kind_of


class SampleOutputsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out = cls._tmp.name
        cls.summary = build_all(cls.out, only=["sample"])

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def path(self, *parts):
        return os.path.join(self.out, *parts)

    def test_only_1_21_1_schematics_are_written(self):
        self.assertEqual(os.listdir(self.path("schematics")), ["1.21.1"])
        self.assertEqual(sorted(os.listdir(self.path("schematics", "1.21.1"))), ["sample_car1.nbt", "sample_set.nbt"])

    def test_car_schematic_header(self):
        s = read_gzip(self.path("schematics", "1.21.1", "sample_car1.nbt"))
        self.assertEqual(s["DataVersion"], 3955)
        self.assertEqual(list(s["size"]), [35, 7, 5])
        for b in s["blocks"]:
            x, y, z = b["pos"]
            self.assertTrue(0 <= x < 35 and 0 <= y < 7 and 0 <= z < 5, b["pos"])

    def test_copycat_block_entities(self):
        s = read_gzip(self.path("schematics", "1.21.1", "sample_car1.nbt"))
        kinds = set()
        for b in s["blocks"]:
            entry = s["palette"][b["state"]]
            if entry["Name"] not in SHAPES:
                continue
            kind = kind_of(entry["Name"])
            nbt = b.get("nbt")
            if kind == "single":
                kinds.add(kind)
                self.assertEqual(nbt["id"], "copycats:copycat")
                self.assertEqual(nbt["Item"]["id"], nbt["Material"]["Name"])
                self.assertIs(type(nbt["Item"]["count"]), Int)
            elif kind == "multi":
                kinds.add(kind)
                self.assertEqual(nbt["id"], "copycats:multistate_copycat")
                self.assertNotIn("Material", nbt)
                for part in nbt["material_data"].values():
                    self.assertEqual(part["consumedItem"]["id"], part["material"]["Name"])
            else:
                self.assertTrue(nbt is None or not str(nbt.get("id", "")).startswith("copycats:"))
        self.assertEqual(kinds, {"single", "multi"})

    def test_bom_matches_the_schematic_and_reports_copycat_share(self):
        s = read_gzip(self.path("schematics", "1.21.1", "sample_car1.nbt"))
        car = self.summary["plans"]["sample"]["car1"]
        self.assertEqual(car["blocks_total"], len(s["blocks"]))
        self.assertGreater(car["copycat_share_of_visible_faces"], 0.5)
        self.assertLess(car["blocks_total"], 2048)
        with open(self.path("bom", "summary.json"), encoding="utf-8") as f:
            self.assertIn("sample", json.load(f)["plans"])

    def test_geometry_boxes_cover_every_voxel_once(self):
        with open(self.path("geometry", "sample.json"), encoding="utf-8") as f:
            geo = json.load(f)
        self.assertEqual(geo["unit"], 8)
        car = geo["cars"][0]
        self.assertEqual(car["size"], [35, 7, 5])
        self.assertEqual(car["origin"], [0, 0, 0])
        volume = 0
        for x0, y0, z0, x1, y1, z1, ci in car["boxes"]:
            self.assertTrue(0 <= x0 < x1 <= 280 and 0 <= y0 < y1 <= 80 and 0 <= z0 < z1 <= 40)
            self.assertLess(ci, len(car["palette"]))
            volume += (x1 - x0) * (y1 - y0) * (z1 - z0)
        g = car_grid(sample.build("car1"))
        self.assertEqual(volume, sum(1 for _ in g.occupied()))
        self.assertTrue(all(car["palette"][i] for i in car["glass"]))

    def test_renders_are_pngs(self):
        names = os.listdir(self.path("renders", "sample"))
        for view in ("iso_front", "iso_rear", "side_south", "side_north", "front", "rear", "top", "sheet"):
            self.assertIn(f"car1_{view}.png", names)
        with open(self.path("renders", "sample", "car1_sheet.png"), "rb") as f:
            self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")

    def test_layer_plans_cover_every_layer_of_the_car(self):
        s = read_gzip(self.path("schematics", "1.21.1", "sample_car1.nbt"))
        top = max(7, max(b["pos"][1] for b in s["blocks"]) + 1)  # y=0..6, and y>=7 when a pantograph is there
        pngs = sorted(n for n in os.listdir(self.path("renders", "sample")) if "_layer_" in n)
        csvs = sorted(os.listdir(self.path("layers")))
        self.assertEqual(pngs, sorted(f"car1_layer_y{k}.png" for k in range(top)))
        self.assertEqual(csvs, sorted(f"sample_car1_y{k}.csv" for k in range(top)))
        with open(self.path("renders", "sample", "car1_layer_y2.png"), "rb") as f:
            self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")

    def test_layer_csv_cells_match_the_schematic(self):
        # read independently from the .nbt the cannon prints: every block once, at its x/z, with its
        # id, full blockstate and copycat material(s)
        import csv
        s = read_gzip(self.path("schematics", "1.21.1", "sample_car1.nbt"))
        expected = {}
        for b in s["blocks"]:
            entry = s["palette"][b["state"]]
            state = ",".join(f"{k}={v}" for k, v in sorted(entry.get("Properties", {}).items()))
            nbt = b.get("nbt", {})
            if "Material" in nbt:
                mat = nbt["Material"]["Name"]
            else:
                mat = ",".join(f"{part}={d['material']['Name']}" for part, d in sorted(nbt.get("material_data", {}).items()))
            expected[tuple(b["pos"])] = f"{entry['Name']}[{state}] {mat}".strip()
        got = {}
        for name in os.listdir(self.path("layers")):
            y = int(name.rsplit("_y", 1)[1][:-4])
            with open(self.path("layers", name), encoding="utf-8", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], ["z\\x"] + [str(x) for x in range(35)])
            self.assertEqual([r[0] for r in rows[1:]], [str(z) for z in range(5)])
            for z, r in enumerate(rows[1:]):
                for x, cell in enumerate(r[1:]):
                    if cell:
                        got[(x, y, z)] = cell
        self.assertEqual(got, expected)

    def test_rebuild_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as other:
            build_all(other, only=["sample"], renders=False)
            for name in ("sample_car1.nbt", "sample_set.nbt"):
                with open(self.path("schematics", "1.21.1", name), "rb") as a, \
                        open(os.path.join(other, "schematics", "1.21.1", name), "rb") as b:
                    self.assertEqual(a.read(), b.read())


class ThreeCarFormationTest(unittest.TestCase):
    """A plan with three cars: car3 is car1 turned around, car2 is car1 too (shape does not matter here)."""

    @classmethod
    def setUpClass(cls):
        import types
        from generator.build import build_plan
        from generator.kit import turn
        plan = types.SimpleNamespace(
            PLAN={"id": "trio", "title": "t", "base": "b", "concept": "c", "formation": ["a", "b", "c"]},
            build=lambda car: turn(sample.build("car1")) if car == "car3" else sample.build("car1"))
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out = cls._tmp.name
        cls.summary, cls.files, cls.pngs = build_plan(plan, cls.out)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_set_schematic_spaces_the_cars_one_block_apart(self):
        s = read_gzip(os.path.join(self.out, "schematics", "1.21.1", "trio_set.nbt"))
        self.assertEqual(list(s["size"])[0], 3 * 35 + 2)
        bogeys = sorted(b["pos"][0] for b in s["blocks"] if s["palette"][b["state"]]["Name"] == "create:small_bogey")
        self.assertEqual(bogeys, [6, 28, 42, 64, 78, 100])
        xs = {b["pos"][0] for b in s["blocks"]}
        self.assertNotIn(35, xs)
        self.assertNotIn(71, xs)
        self.assertEqual(len(s["entities"]), 3)  # one super glue box per car

    def test_each_car_and_the_set_are_written(self):
        names = sorted(os.listdir(os.path.join(self.out, "schematics", "1.21.1")))
        self.assertEqual(names, ["trio_car1.nbt", "trio_car2.nbt", "trio_car3.nbt", "trio_set.nbt"])

    def test_geometry_origins_follow_the_formation(self):
        with open(os.path.join(self.out, "geometry", "trio.json"), encoding="utf-8") as f:
            geo = json.load(f)
        self.assertEqual([c["origin"] for c in geo["cars"]], [[0, 0, 0], [288, 0, 0], [576, 0, 0]])
        self.assertTrue(all(c["size"] == [35, 7, 5] for c in geo["cars"]))

    def test_formation_renders_exist(self):
        names = os.listdir(os.path.join(self.out, "renders", "trio"))
        self.assertIn("set_iso_front.png", names)
        self.assertIn("car3_sheet.png", names)

    def test_bom_counts_the_whole_set(self):
        self.assertEqual(self.summary["set"]["blocks_total"],
                         sum(self.summary[c]["blocks_total"] for c in ("car1", "car2", "car3")))
        self.assertGreater(self.summary["set"]["shulker_boxes"], 0)


if __name__ == "__main__":
    unittest.main()
