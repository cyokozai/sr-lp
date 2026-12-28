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

    def test_rebuild_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as other:
            build_all(other, only=["sample"], renders=False)
            for name in ("sample_car1.nbt", "sample_set.nbt"):
                with open(self.path("schematics", "1.21.1", name), "rb") as a, \
                        open(os.path.join(other, "schematics", "1.21.1", name), "rb") as b:
                    self.assertEqual(a.read(), b.read())


if __name__ == "__main__":
    unittest.main()
