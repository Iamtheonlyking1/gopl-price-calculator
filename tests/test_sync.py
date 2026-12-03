"""LP parser and price builder tests. All numbers here are made up."""
import copy
import datetime as dt
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "sync"))

import build_prices
from lp_parser import LayoutError, col, parse_lp


def sheet(n=60):
    return [[None] * 30 for _ in range(n)]


def put(rows, r, **cells):
    for letters, value in cells.items():
        rows[r][col(letters)] = value


def make():
    rows = sheet()
    put(rows, 0, K="MODEL", M="CAP IN TON", O="BARE BLOCK(msp)", AA="EXTRA/MTR/LIFT")
    put(rows, 1, K="RB1", M="1TON", O=111, Q=900.4, S=222, U=1000.5, Z=333, AA=50)
    put(rows, 2, K="RB1/1TON", M="1TON", S=444, U=4000, AA=60)
    put(rows, 3, K="CL2D", M="3TON", Q=1500, U=2000, AA=80)
    put(rows, 4, K="CL3S", M="3TON", Q=1600, U=2100, AA=90)
    put(rows, 6, K="MODEL", M="CAP IN TON", O="3 MTR (msp)", Q="PRICE", W="XTRA/MTR/LIFT", Y="PPT", AA="PRICE")
    put(rows, 7, K="GBT1", M="1TON", O=555, Q=700, W=20, AA=300)
    put(rows, 8, K="GBT1", M="1TON", O=666, Q=2500)
    put(rows, 10, K="MC1/1TON", L=777, M=8000, O=40, Q=12000)
    put(rows, 11, K="MC1/1TON", L=888, M=20000, O=0)
    header = {c: "LP" for c in ("J", "L", "N", "P", "R", "T", "V", "X", "Z", "AB")}
    put(rows, 13, E="Model", F="LIFT", G="AOE (MSP)", H="LP", K="FIX TYPE (MSP)", **{k: v for k, v in header.items() if k != "J"})
    put(rows, 14, E="M1/1TON", F="6 MTR", G=999, H=15000, K=998, L=10000, N=2000, R=800)
    put(rows, 15, E="M1/1TON", F="12 MTR", G=997, H=18000, I=996, J=150, K=995, L=13000)
    put(rows, 17, E="Model", F="LIFT", G="AOE", H="AOE ( LP)")
    put(rows, 18, E="M1/1TON", F="6 MTR", G=994, H=35000)
    put(rows, 20, K="1 Ton", M=" AM101TEWM6A", O=993, P=18000)
    put(rows, 21, K="25 Ton", M="AM925TEWM4.6A", O=992, P=99000, Q="No Price list")
    put(rows, 23, E="KWW/0.5TON", F=991, G="KCW/2TON", H=990)
    put(rows, 24, E="HCW-1/1T", F="1 Ton", G=989)
    return rows


def doc_from(rows, static=None, gone=frozenset()):
    return build_prices.build_document(parse_lp(rows), static or [], gone, now=dt.datetime(2026, 12, 3, tzinfo=dt.timezone.utc))


def item(doc, item_id):
    return next(i for f in doc["families"] for i in f["items"] if i["id"] == item_id)


def choices(doc, item_id):
    return {c["id"]: c for c in item(doc, item_id)["choices"]}


class ListPriceTests(unittest.TestCase):
    def setUp(self):
        self.doc, self.warnings = doc_from(make())

    def test_prices_come_from_list_columns_rounded_half_up(self):
        c = choices(self.doc, "cpb-robo-1t")
        self.assertEqual((c["standard"]["price"], c["standard"]["extraPerM"]), (1001, 50))
        self.assertEqual(c["bare"]["price"], 900)
        self.assertEqual((c["spark"]["price"], c["spark"]["extraPerM"]), (4000, 60))
        self.assertNotIn("extraPerM", c["bare"])

    def test_classic_1_fall_and_2_fall_are_separate(self):
        self.assertEqual(choices(self.doc, "cpb-classic-3t")["standard"]["price"], 2000)
        self.assertEqual(choices(self.doc, "cpb-classic-3t-1fall")["standard"]["price"], 2100)

    def test_missing_extra_uses_the_standard_extra_of_the_same_machine(self):
        self.assertEqual(choices(self.doc, "gbt-1t")["spark"]["extraPerM"], 20)
        self.assertEqual(choices(self.doc, "ech-mc1-1t")["spark"]["extraPerM"], 40)
        ewrh = choices(self.doc, "ewrh-m1-1t")
        self.assertEqual({ewrh[k]["extraPerM"] for k in ("fix", "aoe", "aoe-fp")}, {150})
        self.assertNotIn("extraPerM", choices(self.doc, "gbt-1t")["push-pull"])

    def test_chain_hoist_types(self):
        c = choices(self.doc, "ech-mc1-1t")
        self.assertEqual([c[k]["price"] for k in ("fix", "aoe", "spark")], [8000, 12000, 20000])

    def test_wire_rope_tiers_and_addons(self):
        self.assertEqual(choices(self.doc, "ewrh-m1-1t")["fix"]["tiers"], {"6": 10000, "12": 13000})
        self.assertEqual([(a["id"], a["price"]) for a in item(self.doc, "ewrh-m1-1t")["addons"]],
                         [("vfd-mh", 2000), ("ct-brake", 800)])

    def test_products_without_a_list_price_are_on_request(self):
        for item_id in ("kcw-2t", "hcw-1t", "ewm-25t-4.6a"):
            self.assertTrue(item(self.doc, item_id)["priceOnRequest"], item_id)
        self.assertEqual(item(self.doc, "ewm-1t-6a")["choices"][0]["price"], 18000)

    def test_no_msp_column_value_reaches_the_output(self):
        text = json.dumps(self.doc)
        for msp in (111, 222, 333, 444, 555, 666, 777, 888, 999, 998, 997, 996, 995, 994, 993, 992, 991, 990, 989):
            self.assertNotRegex(text, rf"[:\s\[]{msp}[,\s\]}}]")

    def test_moved_column_fails_loudly(self):
        rows = make()
        put(rows, 13, N="something else")
        with self.assertRaises(LayoutError):
            parse_lp(rows)

    def test_exact_model_names_and_part_numbers(self):
        doc, _ = build_prices.build_document(parse_lp(make()), [], parts={"cpb-robo-1t|spark": "PNS", "ewrh-m1-1t|fix|6": "PN6"})
        spark = choices(doc, "cpb-robo-1t")["spark"]
        self.assertEqual((spark["listName"] + spark["listSuffix"], spark["partNo"]), ("RB1/1TON (Spark Proof)", "PNS"))
        fix = choices(doc, "ewrh-m1-1t")["fix"]
        self.assertEqual((fix["listName"], fix["listSuffix"], fix["partNos"]), ("M1/1TON", " (Fixed Type)", {"6": "PN6"}))
        self.assertEqual(choices(doc, "gbt-1t")["push-pull"]["listName"], "PPT/1TON")
        self.assertEqual(choices(doc, "ewm-1t-6a")["standard"]["partNo"], "AM101TEWM6A")

    def test_discontinued_item_is_left_out(self):
        doc, _ = doc_from(make(), gone=frozenset({"ewrh-m1-1t"}))
        with self.assertRaises(StopIteration):
            item(doc, "ewrh-m1-1t")


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.prev, _ = doc_from(make())

    def edit(self, value):
        rows = make()
        put(rows, 1, U=value)
        return doc_from(rows)[0]

    def test_small_change_is_accepted_and_logged(self):
        new = self.edit(1050)
        hard, changes = build_prices.guard_against_previous(new, self.prev, "2026-12-03")
        self.assertEqual((hard, changes[0]["new"]), ([], 1050))

    def test_jump_over_25_percent_is_held_back(self):
        new = self.edit(2000)
        hard, _ = build_prices.guard_against_previous(new, self.prev, "2026-12-03")
        self.assertTrue(hard)
        self.assertEqual(choices(new, "cpb-robo-1t")["standard"]["price"], 1001)

    def test_blanked_price_keeps_the_last_price_and_asks_for_review(self):
        rows = make()
        put(rows, 20, P=None)
        new, _ = doc_from(rows)
        hard, _ = build_prices.guard_against_previous(new, self.prev, "2026-12-03")
        self.assertTrue(hard)
        self.assertEqual(item(new, "ewm-1t-6a")["choices"][0]["price"], 18000)
        self.assertEqual(sum(i["id"] == "ewm-1t-6a" for f in new["families"] for i in f["items"]), 1)

    def test_vanished_product_is_restored_unless_discontinued(self):
        new = copy.deepcopy(self.prev)
        next(f for f in new["families"] if f["id"] == "electric-chain-hoist")["items"] = []
        again = copy.deepcopy(new)
        hard, _ = build_prices.guard_against_previous(new, self.prev, "2026-12-03")
        self.assertTrue(hard and choices(new, "ech-mc1-1t"))
        hard, _ = build_prices.guard_against_previous(again, self.prev, "2026-12-03", frozenset({"ech-mc1-1t"}))
        self.assertEqual(hard, [])


if __name__ == "__main__":
    unittest.main()
