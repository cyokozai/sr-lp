"""Behaviour of the generated files, read back from disk with the project's own NBT reader."""

import csv
import json
import os
import tempfile
import unittest

from generator.build import DESIGN_KEYS, build_all
from generator.nbt import read_gzip

VERSIONS = {"1.21.1": 3955, "1.20.1": 3465}
CAR_LENGTH = 20
GAP = 1
# Set layout, worked out by hand from the rules: core cars 20 long and 1 apart, lamps one block
# in front of car 1 (x=0) and behind car 3, side bands one block outside the 3-wide core.
SET_SIZE = [64, 7, 5]
CAR_RANGES = [(0, 21), (22, 42), (43, 64)]
GAP_XS = [21, 42]
BOGEY_XS = [4, 17, 25, 38, 46, 59]


def palette_names(structure):
    return [p["Name"] for p in structure["palette"]]


def blocks_named(structure, name):
    pal = structure["palette"]
    return [b for b in structure["blocks"] if pal[b["state"]]["Name"] == name]


class GeneratedFilesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out = cls._tmp.name
        build_all(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def path(self, *parts):
        return os.path.join(self.out, *parts)

    def schematic(self, version, name):
        return read_gzip(self.path("schematics", version, name))

    def each_schematic(self):
        for version in VERSIONS:
            for design in DESIGN_KEYS:
                for suffix in ("car1", "car2", "car3", "set"):
                    name = f"{design}_{suffix}.nbt"
                    yield version, design, suffix, name

    def test_five_designs(self):
        self.assertEqual(len(DESIGN_KEYS), 5)

    def test_data_version_matches_the_target_game_version(self):
        for version, _, _, name in self.each_schematic():
            self.assertEqual(self.schematic(version, name)["DataVersion"], VERSIONS[version], name)

    def test_gzipped_size_is_under_the_schematic_table_limit(self):
        # ServerSchematicLoader rejects size > maxTotalSchematicSize * 1000 (default 256)
        for version, _, _, name in self.each_schematic():
            size = os.path.getsize(self.path("schematics", version, name))
            self.assertLess(size, 256 * 1000, name)

    def test_each_car_moves_fewer_than_2048_blocks(self):
        for version, _, suffix, name in self.each_schematic():
            if suffix == "set":
                continue
            self.assertLess(len(self.schematic(version, name)["blocks"]), 2048, name)

    def test_set_keeps_cars_apart_and_bogeys_at_least_three_apart(self):
        for version in VERSIONS:
            for design in DESIGN_KEYS:
                s = self.schematic(version, f"{design}_set.nbt")
                self.assertEqual(s["size"], SET_SIZE, design)
                bogeys = blocks_named(s, "create:small_bogey")
                xs = sorted(b["pos"][0] for b in bogeys)
                self.assertEqual(xs, BOGEY_XS, design)
                self.assertTrue(all(b - a >= 3 for a, b in zip(xs, xs[1:])))
                self.assertTrue(all(b["pos"][1] == 0 and b["pos"][2] == 2 for b in bogeys))
                for b in bogeys:
                    self.assertEqual(s["palette"][b["state"]]["Properties"]["axis"], "x")
                for gap_x in GAP_XS:
                    self.assertFalse([b for b in s["blocks"] if b["pos"][0] == gap_x], (design, gap_x))

    def test_no_copycat_board_anywhere(self):
        for version, _, _, name in self.each_schematic():
            self.assertNotIn("copycats:copycat_board", palette_names(self.schematic(version, name)), name)

    def test_copycat_block_entities_are_well_formed_for_each_version(self):
        seen = 0
        for version, _, _, name in self.each_schematic():
            s = self.schematic(version, name)
            pal = s["palette"]
            for b in s["blocks"]:
                block = pal[b["state"]]["Name"]
                if not block.startswith("copycats:"):
                    continue
                nbt = b["nbt"]
                self.assertNotEqual(nbt.get("id"), "create:copycat", name)
                if nbt["id"] == "copycats:multistate_copycat":
                    self.assertNotIn("Material", nbt)
                    continue
                self.assertEqual(nbt["id"], "copycats:copycat")
                self.assertEqual(nbt["Material"]["Name"], nbt["Item"]["id"])
                if version == "1.21.1":
                    self.assertEqual(nbt["Item"]["count"], 1)
                    self.assertNotIn("Count", nbt["Item"])
                else:
                    self.assertEqual(nbt["Item"]["Count"], 1)
                    self.assertNotIn("count", nbt["Item"])
                seen += 1
        self.assertGreater(seen, 0)

    def test_set_has_one_super_glue_per_car_that_stops_at_the_gap(self):
        for version in VERSIONS:
            for design in DESIGN_KEYS:
                s = self.schematic(version, f"{design}_set.nbt")
                glue = sorted(s["entities"], key=lambda e: e["pos"][0])
                self.assertEqual([e["nbt"]["id"] for e in glue], ["create:super_glue"] * 3)
                for car, e in enumerate(glue):
                    x0, x1 = CAR_RANGES[car]
                    lo = [e["pos"][i] + e["nbt"]["From"][i] for i in range(3)]
                    hi = [e["pos"][i] + e["nbt"]["To"][i] for i in range(3)]
                    self.assertEqual((lo[0], hi[0]), (x0, x1), design)
                    self.assertEqual((lo[2], hi[2]), (0, 5))
                    self.assertEqual((lo[1], hi[1]), (0, 7))
                    self.assertEqual(e["blockPos"], [int(v // 1) for v in e["pos"]])
                noglue = read_gzip(self.path("schematics", version, "noglue", f"{design}_set.nbt"))
                self.assertEqual(noglue["entities"], [])
                self.assertEqual(noglue["blocks"], s["blocks"])

    def test_lead_car_controls_face_the_assembly_direction(self):
        # The station assembles toward +x (east). CarriageContraption counts controls whose
        # facing equals the assembly direction as forward controls; at least one is required.
        for version in VERSIONS:
            for design in DESIGN_KEYS:
                s = self.schematic(version, f"{design}_set.nbt")
                controls = blocks_named(s, "create:controls")
                facing = {tuple(b["pos"]): s["palette"][b["state"]]["Properties"]["facing"] for b in controls}
                # canvas: x=1, y=2, z=1 of each lead car (core coordinates); +1 in x and z in the set
                self.assertEqual(facing, {(2, 2, 2): "east", (61, 2, 2): "west"}, design)

    def test_lead_bogey_is_the_frontmost_and_sits_three_blocks_in(self):
        s = self.schematic("1.21.1", f"{DESIGN_KEYS[0]}_set.nbt")
        xs = sorted(b["pos"][0] for b in blocks_named(s, "create:small_bogey"))
        self.assertEqual(xs[0], 4)
        self.assertEqual(min(b["pos"][0] for b in s["blocks"]), 0)

    def test_only_bogeys_on_the_bogey_layer(self):
        for version, _, _, name in self.each_schematic():
            s = self.schematic(version, name)
            pal = s["palette"]
            names = {pal[b["state"]]["Name"] for b in s["blocks"] if b["pos"][1] == 0}
            self.assertEqual(names, {"create:small_bogey"}, name)

    def test_bom_counts_add_up_to_the_schematic_blocks(self):
        with open(self.path("bom", "summary.json"), encoding="utf-8") as f:
            summary = json.load(f)
        for design in DESIGN_KEYS:
            d = summary["designs"][design]
            for suffix in ("car1", "car2", "car3", "set"):
                s = self.schematic("1.21.1", f"{design}_{suffix}.nbt")
                scope = d[suffix]
                self.assertEqual(sum(scope["blocks_by_id"].values()), len(s["blocks"]), (design, suffix))
                self.assertEqual(sum(scope["blocks_by_state"].values()), len(s["blocks"]))
                copycats = [b for b in s["blocks"] if s["palette"][b["state"]]["Name"].startswith("copycats:")]
                self.assertEqual(scope["copycat_bodies"], len(copycats))
                self.assertEqual(sum(scope["copycat_materials"].values()), len(copycats))
            set_total = sum(d["set"]["blocks_by_id"].values())
            self.assertEqual(set_total, sum(sum(d[c]["blocks_by_id"].values()) for c in ("car1", "car2", "car3")))
            self.assertEqual(d["set"]["super_glue_entities"], 3)
            with open(self.path("bom", f"{design}.csv"), encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            placed = [r for r in rows if r["scope"] == "set" and r["section"] == "placed_by_id"]
            self.assertEqual(sum(int(r["count"]) for r in placed), set_total)

    def test_drawings_describe_every_car_with_views(self):
        for design in DESIGN_KEYS:
            with open(self.path("drawings", f"{design}.json"), encoding="utf-8") as f:
                drawing = json.load(f)
            self.assertEqual(len(drawing["cars"]), 3)
            car = drawing["cars"][0]
            self.assertEqual(len(car["layers"]), 7)
            self.assertEqual(len(car["layers"][0]), 5)
            self.assertEqual(len(car["layers"][0][0]), CAR_LENGTH + 1)
            for view in ("side_north", "side_south", "front", "rear", "roof", "development"):
                self.assertIn(view, car["views"])
            dev = car["views"]["development"]
            self.assertEqual(len(dev["cells"]), 5 + 5 + 5)
            self.assertEqual(len(dev["cells"][0]), 5 + CAR_LENGTH + 1 + 5)
            cell = car["views"]["side_north"]["cells"][3][0]
            self.assertRegex(cell["color"], r"^#[0-9A-F]{6}$")
            self.assertTrue(os.path.exists(self.path("drawings", f"{design}.svg")))

    def test_pantograph_only_on_car2_at_x3_to_4(self):
        for design in DESIGN_KEYS:
            s = self.schematic("1.21.1", f"{design}_set.nbt")
            pal = s["palette"]
            pans = sorted(b["pos"] for b in s["blocks"]
                          if pal[b["state"]]["Name"] in ("minecraft:iron_bars", "minecraft:lightning_rod"))
            # car 2 core x=0 is set x=22, roof equipment row y=6, core z=1 is set z=2
            self.assertEqual(pans, [[25, 6, 2], [26, 6, 2]], design)

    def test_bands_are_slices_outside_the_wall(self):
        # plan4: light blue in the top of y2, yellow in the bottom of y4, both outside the core walls
        s = self.schematic("1.21.1", "plan4_205conv_car2.nbt")
        pal = s["palette"]
        found = {}
        for b in s["blocks"]:
            e = pal[b["state"]]
            if e["Name"] == "copycats:copycat_slice":
                x, y, z = b["pos"]
                found.setdefault((y, z), set()).add(
                    (e["Properties"]["half"], e["Properties"]["facing"], e["Properties"]["layers"],
                     b["nbt"]["Material"]["Name"]))
        self.assertEqual(found[(2, 0)], {("top", "south", "3", "minecraft:light_blue_concrete")})
        self.assertEqual(found[(2, 4)], {("top", "north", "3", "minecraft:light_blue_concrete")})
        self.assertEqual(found[(4, 0)], {("bottom", "south", "3", "minecraft:yellow_concrete")})
        self.assertEqual(set(found), {(2, 0), (2, 4), (4, 0), (4, 4)})

    def test_front_lamps_are_layers_on_the_nose(self):
        # plan1 car1: number, headlights and destination at y4, tail lamps at y2, all in front of x=1
        s = self.schematic("1.21.1", "plan1_201_car1.nbt")
        pal = s["palette"]
        lamps = sorted((b["pos"][1], b["pos"][2], b["nbt"]["Material"]["Name"]) for b in s["blocks"]
                       if pal[b["state"]]["Name"] == "copycats:copycat_layer" and b["pos"][0] == 0
                       and pal[b["state"]]["Properties"]["facing"] == "west")
        white, red = "minecraft:white_concrete", "minecraft:red_concrete"
        self.assertEqual(lamps, [(2, 1, red), (2, 3, red), (4, 1, white), (4, 2, white), (4, 3, white)])

    def test_doors_are_create_train_doors(self):
        s = self.schematic("1.21.1", "plan2_103low_car2.nbt")
        doors = blocks_named(s, "create:train_door")
        # 4 doors per side, 2 sides, 2 halves
        self.assertEqual(len(doors), 16)

    def test_rebuild_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as other:
            build_all(other)
            for version, _, _, name in self.each_schematic():
                with open(self.path("schematics", version, name), "rb") as a, \
                        open(os.path.join(other, "schematics", version, name), "rb") as b:
                    self.assertEqual(a.read(), b.read(), name)


if __name__ == "__main__":
    unittest.main()
