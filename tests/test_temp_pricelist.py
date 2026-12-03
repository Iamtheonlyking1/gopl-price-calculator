"""Checks on the hand-typed temporary price list."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "sync"))

import sync_prices
import temp_pricelist


class TempPriceListTests(unittest.TestCase):
    def setUp(self):
        self.doc = temp_pricelist.build(frozenset({"ewrh-m2-5t"}))
        self.items = {i["id"]: i for f in self.doc["families"] for i in f["items"]}

    def choice(self, item, cid):
        return next(c for c in self.items[item]["choices"] if c["id"] == cid)

    def test_printed_lift_columns_agree_with_the_per_metre_rate(self):
        """A typing slip in any of the three columns shows up here. The one known oddity is in the printed list."""
        off = []
        for i in self.items.values():
            for c in i["choices"]:
                for lift, price in c.get("liftPrices", {}).items():
                    if abs(c["price"] + (float(lift) - 3) * c["extraPerM"] - price) > 3:
                        off.append((i["id"], c["id"], lift))
        self.assertEqual(off, [("gbt-1t", "spark", "6")])

    def test_spot_prices_and_discontinued(self):
        self.assertEqual(self.choice("cpb-robo-1t", "standard")["price"], 11262)
        self.assertEqual(self.choice("ech-mc1-1t", "aoe")["partNo"], "AMC101TECHE")
        self.assertEqual(self.choice("ewrh-m2-3t", "fix")["tiers"], {"6": 164325, "9": 181125, "12": 202160})
        self.assertEqual(self.choice("ewrh-m2-3t", "fix")["partNos"]["9"], "AM203TEWHFB")
        self.assertEqual(self.choice("gbt-10t", "geared")["partNo"], "AM110TGBT")
        self.assertEqual(self.choice("gbt-1t", "geared")["partNo"], "AM101TGBT")
        self.assertNotIn("ewrh-m2-5t", self.items)
        self.assertTrue(self.items["pallet-4t"]["netPrice"])

    def test_every_choice_has_a_price(self):
        for i in self.items.values():
            self.assertTrue(i["choices"], i["id"])
            for c in i["choices"]:
                self.assertTrue(c.get("price") or c.get("tiers"), (i["id"], c["id"]))

    def test_google_sync_is_paused_and_leaves_prices_alone(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sys, "argv", ["x", "--google", "--out", tmp]):
            self.assertEqual(sync_prices.main(), 0)
            self.assertEqual(list(Path(tmp).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
