import gzip
import unittest

from generator.nbt import Byte, Double, Int, IntArray, Long, Short, String, dumps, loads, read_gzip, write_gzip


class NbtEncodingTest(unittest.TestCase):
    def test_tiny_compound_matches_the_nbt_spec_bytes(self):
        # TAG_Compound "" { TAG_Byte "a" = 1 } TAG_End
        expected = bytes([0x0A, 0x00, 0x00, 0x01, 0x00, 0x01, ord("a"), 0x01, 0x00])
        self.assertEqual(dumps({"a": Byte(1)}), expected)

    def test_int_list_and_empty_list_bytes(self):
        # list of two ints: type 9, name "l", elem type 3, length 2, values
        body = dumps({"l": [Int(1), Int(2)], "e": []})
        self.assertIn(bytes([0x09, 0x00, 0x01, ord("l"), 0x03, 0, 0, 0, 2, 0, 0, 0, 1, 0, 0, 0, 2]), body)
        # an empty list is written with element type TAG_End (0) and length 0
        self.assertIn(bytes([0x09, 0x00, 0x01, ord("e"), 0x00, 0, 0, 0, 0]), body)

    def test_round_trip_keeps_every_tag_type(self):
        value = {
            "b": Byte(-3),
            "s": Short(300),
            "i": Int(-70000),
            "l": Long(1 << 40),
            "d": Double(1.5),
            "str": String("日本語"),
            "nested": {"list": [{"x": Int(1)}, {"x": Int(2)}], "doubles": [Double(0.5), Double(-2.0)]},
            "ia": IntArray([1, 2, 3]),
        }
        decoded = loads(dumps(value))
        self.assertEqual(decoded, value)
        # re-encoding the decoded tree gives identical bytes, so tag types survived
        self.assertEqual(dumps(decoded), dumps(value))

    def test_untyped_python_int_is_rejected(self):
        with self.assertRaises(TypeError):
            dumps({"bad": 1})

    def test_gzip_file_round_trip(self):
        import tempfile, os

        value = {"DataVersion": Int(3955), "name": String("x")}
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.nbt")
            write_gzip(path, value)
            with open(path, "rb") as f:
                raw = f.read()
            self.assertEqual(raw[:2], b"\x1f\x8b")
            self.assertEqual(gzip.decompress(raw), dumps(value))
            self.assertEqual(read_gzip(path), value)


if __name__ == "__main__":
    unittest.main()
