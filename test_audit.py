import unittest

import pandas as pd

from audit import audit, group, key, mine_id, verify_sha256


class AuditTest(unittest.TestCase):
    def test_mixed_input_regression(self):
        inputs = pd.Series(["1503627", 1503627, 1503627.0, None, "", "  "], dtype=object)
        self.assertTrue(inputs.str.replace("O", "0").iloc[1:3].isna().all())
        self.assertEqual([mine_id(x) for x in inputs], [1503627, 1503627, 1503627, None, None, None])

    def test_known_legacy_values(self):
        self.assertEqual([mine_id(x) for x in ["0503836", "15-1953", "150362O"]], [503836, 0, 1503620])
        for value in (1503627.5, -1, float("inf"), "unknown"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                mine_id(value)

    def test_normalized_receipt_key(self):
        a = key(26, 1, "s", "BIT", " BLACKHAWK  COAL SALES ", 11611)
        self.assertEqual(a, key(26, 1, "S", "bit", "blackhawk coal sales", 11611.0))
        self.assertNotEqual(a, key(26, 1, "S", "bit", "blackhawk coal sales", 11611.01))

    def test_ambiguity_and_match_counts(self):
        from collections import Counter
        a, b, c = (key(i, 1, "S", "BIT", "supplier", 100) for i in range(1, 4))
        counts = Counter()
        left = group([(a, (6, 123)), (b, (7, 456)), (b, (8, None)), (c, (9, 789))], counts, "EIA")
        right = group([(a, {"mine_id_msha": None}), (b, {"mine_id_msha": None})], counts, "PUDL")
        audit(left, right, counts)
        self.assertEqual((counts["ID missing in PUDL"], counts["EIA ambiguous"], counts["EIA unmatched"]), (1, 2, 1))


    def test_missing_key_fields(self):
        from collections import Counter
        fields = [26, 1, "S", "BIT", "supplier", 100]
        for i in range(len(fields)):
            missing = fields.copy()
            missing[i] = None
            self.assertIsNone(key(*missing))
        counts = Counter()
        left = group([(None, (6, 123))], counts, "EIA")
        right = group([], counts, "PUDL")
        audit(left, right, counts)
        self.assertEqual(counts["EIA unmatchable"], 1)

    def test_duplicates_on_both_sides(self):
        from collections import Counter
        a = key(26, 1, "S", "BIT", "supplier", 100)
        counts = Counter()
        left = group([(a, (6, 123)), (a, (7, 456))], counts, "EIA")
        right = group([(a, {"mine_id_msha": None})] * 2, counts, "PUDL")
        audit(left, right, counts)
        self.assertEqual((counts["ambiguous keys"], counts["EIA ambiguous"],
                          counts["PUDL ambiguous"], counts["unique pairs"]), (1, 2, 2, 0))

    def test_preserved_conflicting_and_zero_ids(self):
        from collections import Counter
        keys = [key(i, 1, "S", "BIT", "supplier", 100) for i in range(1, 5)]
        counts = Counter()
        left = group(zip(keys, [(6, 123), (7, 456), (8, "15-1953"), (9, None)]), counts, "EIA")
        right = group(zip(keys, [{"mine_id_msha": x} for x in (123, 789, None, None)]), counts, "PUDL")
        audit(left, right, counts)
        self.assertEqual((counts["ID preserved"], counts["ID differs"], counts["ID missing in PUDL"],
                          counts["source ID missing"], counts["source ID zero (included in other counts)"],
                          counts["missing in PUDL with source zero (included above)"]), (1, 1, 1, 1, 1, 1))

    def test_checksum_validation(self):
        from hashlib import sha256
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sample.parquet"
            path.write_bytes(b"sample")
            expected = sha256(b"sample").hexdigest()
            verify_sha256(path, expected)
            with self.assertRaises(ValueError):
                verify_sha256(path, "not a hash")
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify_sha256(path, expected)


if __name__ == "__main__":
    unittest.main()
