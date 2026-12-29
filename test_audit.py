import unittest

import pandas as pd

from audit import audit, group, key, mine_id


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


if __name__ == "__main__":
    unittest.main()
