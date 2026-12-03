import copy
import datetime as dt
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "sync"))

import build_prices
import catalog
from fg_parser import Block, parse_fg



def sheet(n=120, width=30):
    return [[None] * width for _ in range(n)]


def put(rows, r, c, v):
    rows[r][c] = v


def block(rows, r, c, title, msp, extra=None, addons=()):
    put(rows, r, c, title)
    put(rows, r + 5, c + 2, "Total Raw Material + Process Cost")
    put(rows, r + 10, c + 2, "Minimum Selling Price (MSP)")
    put(rows, r + 10, c + 5, msp)
    if extra is not None:
        put(rows, r + 12, c + 2, "OH + P & Margin  (MSP)")
        put(rows, r + 12, c + 5, extra)
    for i, a in enumerate(addons):
        put(rows, r + 14 + i, c + 2, "Add ons (Fabrication-Assembly, OH & PM Cost)")
        put(rows, r + 14 + i, c + 5, a)


def doc_from(rows, static=None):
    return build_prices.build_document(parse_fg(rows), static or [],
                                       now=dt.datetime(2026, 12, 2, tzinfo=dt.timezone.utc))


class ParserTests(unittest.TestCase):
    def test_finds_side_by_side_blocks_by_label(self):
        rows = sheet()
        block(rows, 2, 0, "Chain Pulley Block (Robo) 1 Ton (RB1/1T) - (Part No. AM101TCPR)", 100.0, 5.0)
        block(rows, 2, 8, "Spark Proof - Chain Pulley Block (Robo) 1 Ton (Part No. AM101TCPRS)", 200.0)
        block(rows, 2, 15, "Chain Pulley Block (Robo) 1 Ton (Part No. AM101TCPRWC)", 300.0)
        res = parse_fg(rows)
        got = {b.part_no: (b.msp, b.extra_msp) for b in res.blocks}
        self.assertEqual(got, {"AM101TCPR": (100.0, 5.0), "AM101TCPRS": (200.0, None), "AM101TCPRWC": (300.0, None)})

    def test_repeated_part_number_is_kept_with_unique_key(self):
        rows = sheet()
        block(rows, 2, 0, "Monorail Travelling Trolley -15T (Part No. AM115TGBT)", 100.0)
        block(rows, 2, 8, "Monorail Travelling Trolley -15T (Part No. AM115TGBT)", 150.0)
        res = parse_fg(rows)
        self.assertEqual(sorted(b.key for b in res.blocks), ["AM115TGBT", "AM115TGBT#8"])

    def test_title_with_bracketed_part_number_and_no_part_no_words(self):
        rows = sheet()
        block(rows, 2, 0, "Chain Pulley Block (Classic) CL3/3 Ton-1Fall (AM303TCPB)", 500.0)
        self.assertEqual([b.part_no for b in parse_fg(rows).blocks], ["AM303TCPB"])

    def test_bracketed_title_without_a_price_row_is_ignored_quietly(self):
        rows = sheet()
        put(rows, 2, 0, "Double Beam Assembly Unit costing sheet (AM0140DBA)")
        res = parse_fg(rows)
        self.assertEqual((res.blocks, res.notes), ([], []))

    def test_truncated_part_number_is_reported_not_guessed(self):
        rows = sheet()
        put(rows, 2, 0, "ELECTRIC WINCH MACHINE 3Ton (PART No. AM")
        res = parse_fg(rows)
        self.assertEqual(res.blocks, [])
        self.assertTrue(any("no complete part number" in n for n in res.notes))

    def test_block_without_msp_row_is_skipped_with_reason(self):
        rows = sheet()
        put(rows, 2, 0, "Chain Pulley Block (Classic) CL1/1 Ton (Part No. AM101TCPB)")
        res = parse_fg(rows)
        self.assertEqual(res.blocks, [])
        self.assertTrue(any("no 'Minimum Selling Price" in n for n in res.notes))


class CatalogTests(unittest.TestCase):
    def classify(self, title, part, key=None):
        b = Block(part_no=part, title=title, row=1, col=0, key=key or part)
        return catalog.classify(b)

    def test_robo_variants(self):
        e, _ = self.classify("Chain Pulley Block (Robo) RB1/2 Ton (Part No. AM102TCPRS)", "AM102TCPRS")
        self.assertEqual((e.model, e.capacity, e.choice_id), ("RB1", 2.0, "spark"))

    def test_classic_names_follow_the_price_list(self):
        e, _ = self.classify("Chain Pulley Block (Classic) 3 Ton-2Fall (Part No. AM203TCPB)", "AM203TCPB")
        self.assertEqual(e.model, "CL2D")

    def test_classic_single_and_double_fall_3_ton_are_different_products(self):
        a, _ = self.classify("Chain Pulley Block (Classic) 3 Ton-2Fall (Part No. AM203TCPB)", "AM203TCPB")
        b, _ = self.classify("Chain Pulley Block (Classic) CL3/3 Ton-1Fall (AM303TCPB)", "AM303TCPB")
        self.assertNotEqual(a.item_id, b.item_id)
        self.assertEqual((a.model, b.model), ("CL2D", "CL3S"))

    def test_unknown_part_number_is_rejected(self):
        e, why = self.classify("ELECTRIC WINCH MACHINE 8Ton (PART No. AM575TEWM", "AM575TEWM")
        self.assertIsNone(e)
        self.assertIn("not recognised", why)

    def test_wire_rope_hoist_lift_and_drive(self):
        e, _ = self.classify("Electric Wire Rope Hoist (EWRH)-M2/3T/9Mtr/Fix Type/2 way Std. Panel (Part No. AM203TEWHFB)",
                             "AM203TEWHFB")
        self.assertEqual((e.model, e.capacity, e.tier, e.choice_id), ("M2", 3.0, 9.0, "fix"))


class BuildTests(unittest.TestCase):
    def make(self, addons=(720, 1440, 360, 100, 200, 300, 400, 72)):
        rows = sheet(300)
        block(rows, 2, 0, "Chain Pulley Block (Classic) CL1/1 Ton (Part No. AM101TCPB)", 6543.21, 111.11)
        block(rows, 2, 15, "Chain Pulley Block (Classic) CL1/1 Ton (Part No. AM101TCPB) - ISI Marked", 8888.88)
        block(rows, 40, 0, "Electric Chain Hoist (ECH)-MC1/1T/3Mtr/Hook (Part No. AMC101TECH)", 7777.77, 2222.22)
        block(rows, 80, 0, "Electric Wire Rope Hoist (EWRH)-M1/1T/6Mtr/AOE/4 Way (Part No. AM101TEWHEA)", 9000.0)
        block(rows, 80, 8, "Electric Wire Rope Hoist (EWRH)-M1/1T/6Mtr/Fix Type/2 Way (Part No. AM101TEWHFA)", 8000.0)
        block(rows, 120, 0, "Electric Wire Rope Hoist (EWRH)-M1/1T/12Mtr/AOE/4 Way (Part No. AM101TEWHEC)", 9500.0,
              addons=list(addons))
        return rows

    def test_price_is_the_msp_rounded_to_whole_rupees(self):
        self.assertEqual(build_prices.price_of(7685.076805), 7685)
        self.assertEqual(build_prices.price_of(59338.5), 59339)
        self.assertIsNone(build_prices.price_of(0))
        self.assertIsNone(build_prices.price_of(None))

    def test_site_shows_exactly_the_fg_msp(self):
        doc, _ = doc_from(self.make())
        item = next(i for f in doc["families"] for i in f["items"] if i["id"] == "cpb-classic-1t")
        by = {c["id"]: c for c in item["choices"]}
        self.assertEqual(by["standard"]["price"], 6543)
        self.assertEqual(by["standard"]["extraPerM"], 111)
        self.assertEqual(by["isi"]["price"], 8889)

    def test_output_carries_prices_only_no_costing_fields(self):
        doc, _ = doc_from(self.make())
        text = json.dumps(doc).lower()
        for word in ("msp", "margin", "overhead", "markup", "raw material", "total cost"):
            self.assertNotIn(word, text)

    def test_ech_has_only_the_blocks_that_exist_in_fg(self):
        doc, _ = doc_from(self.make())
        ech = next(i for f in doc["families"] for i in f["items"] if i["id"] == "ech-mc1-1t")
        self.assertEqual([c["id"] for c in ech["choices"]], ["fix"])
        self.assertEqual(ech["choices"][0]["price"], 7778)

    def test_ewrh_tiers_and_addons(self):
        doc, _ = doc_from(self.make())
        item = next(i for f in doc["families"] for i in f["items"] if i["id"] == "ewrh-m1-1t")
        self.assertEqual(sorted(item["choices"][0].keys() & {"tiers"}), ["tiers"])
        self.assertEqual(len(item["addons"]), 8)
        self.assertEqual(item["addons"][0]["appliesTo"], ["fix", "aoe", "aoe-fp"])

    def test_wrong_number_of_addon_rows_skips_addons_with_warning(self):
        doc, warnings = doc_from(self.make(addons=[1, 2]))
        item = next(i for f in doc["families"] for i in f["items"] if i["id"] == "ewrh-m1-1t")
        self.assertEqual(item["addons"], [])
        self.assertTrue(any("add-on rows" in w for w in warnings))

    def test_unpriced_static_items_are_price_on_request(self):
        static = [{"id": "gantry-x", "family": "gantry-crane", "series": "Fixed", "model": "X", "capacity": 1,
                   "name": "X, 1 Ton", "specs": []}]
        doc, _ = doc_from(self.make(), static)
        item = next(i for f in doc["families"] for i in f["items"] if i["id"] == "gantry-x")
        self.assertTrue(item["priceOnRequest"])
        self.assertEqual(item["choices"], [])


class DiscontinuedTests(unittest.TestCase):
    def ids(self, doc):
        return {i["id"] for f in doc["families"] for i in f["items"]}

    def test_discontinued_item_is_left_out_even_though_the_sheet_still_has_it(self):
        rows = BuildTests().make()
        doc, _ = build_prices.build_document(parse_fg(rows), [], frozenset({"cpb-classic-1t"}))
        self.assertNotIn("cpb-classic-1t", self.ids(doc))
        self.assertIn("ech-mc1-1t", self.ids(doc))

    def test_guard_does_not_bring_a_discontinued_item_back(self):
        prev, _ = doc_from(BuildTests().make())
        new, _ = build_prices.build_document(parse_fg(BuildTests().make()), [], frozenset({"cpb-classic-1t"}))
        hard, _ = build_prices.guard_against_previous(new, prev, "2026-12-03", frozenset({"cpb-classic-1t"}))
        self.assertNotIn("cpb-classic-1t", self.ids(new))
        self.assertEqual(hard, [])


class GuardTests(unittest.TestCase):
    def setUp(self):
        rows = BuildTests().make()
        self.prev, _ = doc_from(rows)

    def edit(self, factor):
        rows = BuildTests().make()
        rows[12][5] = rows[12][5] * factor  # CL1 standard MSP
        doc, _ = doc_from(rows)
        return doc

    def price(self, doc, item="cpb-classic-1t", choice="standard"):
        it = next(i for f in doc["families"] for i in f["items"] if i["id"] == item)
        return next(c for c in it["choices"] if c["id"] == choice)["price"]

    def test_small_change_is_accepted_and_logged(self):
        new = self.edit(1.05)
        hard, changes = build_prices.guard_against_previous(new, self.prev, "2026-12-02")
        self.assertEqual(hard, [])
        self.assertTrue(any(c["new"] == self.price(new) for c in changes))
        self.assertNotEqual(self.price(new), self.price(self.prev))

    def test_jump_over_25_percent_is_held_back(self):
        new = self.edit(1.40)
        hard, _ = build_prices.guard_against_previous(new, self.prev, "2026-12-02")
        self.assertTrue(hard)
        self.assertEqual(self.price(new), self.price(self.prev))

    def test_vanished_product_is_restored(self):
        new = copy.deepcopy(self.prev)
        fam = next(f for f in new["families"] if f["id"] == "electric-chain-hoist")
        fam["items"] = []
        hard, _ = build_prices.guard_against_previous(new, self.prev, "2026-12-02")
        self.assertTrue(any("missing from the sheet" in h for h in hard))
        self.assertTrue(fam["items"])


if __name__ == "__main__":
    unittest.main()
