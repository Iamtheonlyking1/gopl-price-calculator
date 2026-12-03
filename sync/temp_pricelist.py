"""TEMPORARY price source: the printed GOPL price list W.E.F. 26.11.2026 (LP 01.2026), typed in by hand.

Used while sync/source.json says "pricelist". The Google Sheet sync (lp_parser.py) is the long-term source
and is untouched. Goods only: spare parts, loose chain and labour charges are not included.
"""
from __future__ import annotations

import datetime as dt

from build_prices import FAMILIES, INCLUDED_LIFT_M, LIFT_PRESETS, MAX_LIFT_M, RULES

LABEL = "Price list W.E.F. 26.11.2026"

# model, part number, tons, price 3 m, 4.5 m, 6 m, extra per metre
CLASSIC = [("CL1S", "AM101TCPB", 1, 7547, 8258, 8969, 474), ("CL2S", "AM202TCPB", 2, 10764, 11594, 12423, 553),
           ("CL2D", "AM203TCPB", 3, 13599, 14882, 16165, 855), ("CL3S", "AM303TCPB", 3, 14393, 15469, 16545, 717),
           ("CL3D", "AM305TCPB", 5, 21507, 23312, 25117, 1203), ("CL3F", "AM310TCPB", 10, 34058, 37322, 40585, 2176)]
ISI = [("CL1S", "AM101TCPB", 1, 9514, 10823, 12132, 872), ("CL2S", "AM202TCPB", 2, 13592, 15341, 17091, 1166),
       ("CL2D", "AM203TCPB", 3, 18492, 21629, 24766, 2091)]
ROBO = [("RB1", "AM101TCPR", 1, 11262, 12091, 12921, 553), ("RB1", "AM102TCPR", 2, 11890, 12720, 13549, 553),
        ("RB1", "AM103TCPR", 3, 14460, 15744, 17027, 855), ("RB2", "AM205TCPR", 5, 23297, 25254, 27210, 1305),
        ("RB2", "AM27.5TCPR", 7.5, 32749, 35435, 38121, 1791), ("RB2", "AM210TCPR", 10, 37523, 40937, 44352, 2277),
        ("RB3", "AM315TCPR", 15, 123621, 129168, 134716, 3698), ("RB3", "AM320TCPR", 20, 143319, 150373, 157426, 4702),
        ("RB3", "AM325TCPR", 25, 200716, 209276, 217835, 5706), ("RB3", "AM330TCPR", 30, 405000, 415044, 425088, 6696)]
ROBO_SPARK = [(1, 39486, 40316, 41145, 553), (2, 42020, 42850, 43679, 553), (3, 46953, 48236, 49519, 855),
              (5, 81733, 83690, 85647, 1305), (7.5, 103027, 105713, 108398, 1791), (10, 126712, 130126, 133541, 2277)]
ROBO_BARE = {1: 9603, 2: 11215, 3: 11815, 5: 18935, 7.5: 25286, 10: 28959}
CLASSIC_BARE = {"CL1S": 6063, "CL2S": 9062, "CL2D": 10899, "CL3S": 12071, "CL3D": 17179, "CL3F": 28147}
GBT = [(1, 5962, 6314, 6667, 235), (2, 7449, 7802, 8154, 235), (3, 9930, 10283, 10636, 235), (5, 13225, 13577, 13930, 235),
       (10, 28843, 29195, 29548, 235), (15, 49594, 50101, 50608, 338), (20, 70666, 71680, 72694, 676)]
GBT_SPARK = [(1, 22011, 22363, 22515, 235), (2, 26689, 27042, 27395, 235), (3, 36693, 37045, 37398, 235),
             (5, 48630, 48983, 49336, 235), (10, 101497, 101850, 102203, 235)]
PPT = {1: 3752, 2: 5219, 3: 7162, 5: 9995}
HWF = [("HWF1", "AM0.5THWF", 0.5, 5230, 322), ("HWF2", "AM001THWF", 1, 6775, 403), ("HWF3", "AM01.5THWF", 1.5, 9424, 529)]
HCW = [("HCW1", "AM101THCW", 1, 26675, 403), ("HCW2", "AM202THCW", 2, 35610, 529), ("HCW3", "AM303THCW", 3, 60860, 1035),
       ("HCW4", "AM405THCW", 5, 114885, 1380), ("HCW5", "AM510THCW", 10, 211710, 4025), ("HCW6", "AM615THCW", 15, 321931, 6325)]
# model, part suffix, tons, then (price, extra) for all-operation, hook suspended and flameproof
ECH = [("MC1", "101", 1, (131285, 533), (82840, 473), (207555, 473)), ("MC1", "102", 2, (133991, 996), (85299, 781), (216158, 781)),
       ("MC2", "203", 3, (158818, 1360), (100800, 1125), (242370, 1125)), ("MC3", "305", 5, (184514, 1360), (124106, 1125), (308150, 1125))]

# Wire rope hoists. series, part prefix, tons, lifts, fixed prices, all-operation prices, flameproof prices,
# extra per metre (fixed and all-operation, flameproof), fixed add-ons (V3F MH, 6-way VFD LT, 2-6 way panel),
# all-operation add-ons (V3F AOE, V3F LT, CT brake, 4-6 way panel)
EWRH = [
    ("M0", "AM005", 0.5, (5,), (67650,), (96800,), None, (None, None), (31580, 43427, 19825), (51068, 32375, None, 8773)),
    ("M1", "AM101", 1, (6, 9, 12), (108770, 128877, 134256), (157574, 183609, 189054), (350736, 419981, 425611), (5253, 12312), (31580, 43427, 19825), (51068, 32375, 8121, 8773)),
    ("M1", "AM102", 2, (6, 9), (114594, 137000), (163645, 192500), None, (None, None), (31580, 43427, 19825), (51068, 32375, 8121, 8773)),
    ("M2", "AM202", 2, (6, 9, 12), (154877, 172172, 177893), (215828, 250290, 254231), (435293, 525351, 531779), (6400, 16081), (35080, 43427, 19825), (53501, 32375, 8121, 8773)),
    ("M2", "AM203", 3, (6, 9, 12), (164325, 181125, 202160), (222735, 255762, 262565), (468634, 552984, 559910), (6600, 16212), (35080, 43427, 19825), (53501, 32375, 8121, 8773)),
    ("M2", "AM205", 5, (6, 9, 12), (209880, 227480, 237380), (270820, 300520, 309320), None, (6800, None), (42490, 43546, 19832), (60860, 32487, 8307, 8773)),
    ("M3", "AM305", 5, (6, 9, 12), (225175, 244882, 249468), (312375, 333473, 356184), (629917, 685532, 725849), (7316, 16988), (42490, 43546, 19832), (60860, 32487, 8307, 8773)),
    ("M3", "AM37.5", 7.5, (6, 9, 12), (258061, 291130, 303739), (347103, 400788, 412662), (703308, 794016, 806292), (10969, 17164), (52370, 47878, 19832), (70740, 35548, 8307, 9291)),
    ("M4", "AM410", 10, (6, 9, 12), (323488, 363528, 377360), (416423, 478872, 489332), None, (12168, None), (56300, 47894, 20525), (76570, 36818, 8307, 9449)),
    ("M5", "AM510", 10, (6, 9, 12), (344960, 378560, 398720), (426720, 482720, 502880), (845335, 931582, 1017829), (12980, 28749), (56300, 47894, 21243), (76570, 38106, 8490, 9449)),
    ("M5", "AM515", 15, (6, 9, 12), (454720, 491680, 514080), (548800, 607040, 629440), None, (14663, None), (70800, 47894, 21243), (91070, 38106, 10960, 9449)),
]
CT_LIMIT = 2327
# tons, speed, letters, prices, VFD, SLI
WINCH = [(1, 6, "A", [181245], 31580, 71551), (1, 9, "A", [213359], 35080, 71551),
         (2, 4.6, "AB", [231041, 232519], 35080, 71551), (2, 7.5, "AB", [281000, 286600], 42490, 71551),
         (3, 5.2, "AB", [288893, 318007], 42490, 74664), (3, 7.5, "AB", [316949, 326091], 52370, 74664),
         (5, 6.5, "ABCDEF", [396058, 495757, 539164, 405993, 459552, 510000], 56300, 74664),
         (5, 8, "ABCDEF", [508386, 547806, 447855, 527987, 540528, 548334], 70800, 74664),
         (5, 9.6, "ABCDEF", [539164, 547806, 566668, 569502, 577411, 623666], 70800, 74664),
         (7.5, 4.4, "ABCD", [547451, 561485, 591035, 627106], 56300, 74664),
         (7.5, 5.5, "ABCD", [613855, 628324, 649091, 694334], 70800, 74664),
         (10, 4.8, "ABCD", [739090, 762171, 818767, 834015], 70800, 80892), (10, 4.5, "E", [895000], 70800, 80892),
         (15, 4.5, "ABCD", [972917, 995923, 1220186, 1255200], 100450, 80892),
         (20, 4, "AB", [1545629, 1727895], 122400, 80892)]
WINCH_PREFIX = {1: "AM101", 2: "AM202", 3: "AM303", 5: "AM405", 7.5: "AM575", 10: "AM610", 15: "AM715", 20: "AM820"}
# model, tons, [(part, total height, eye height, base PCD, price)]
TRIPOD = [("TF01", 1, [("AM101TTFH1", 2800, 2600, 1600, 12282), ("AM101TTFH2", 4700, 4500, 2100, 18681), ("AM101TTFH3", 5500, 5300, 3500, 19309)]),
          ("TF02", 2, [("AM202TTFH1", 2850, 2600, 1600, 15691), ("AM202TTFH2", 4750, 4500, 2200, 23478), ("AM202TTFH3", 5550, 5300, 3500, 24372)]),
          ("TF03", 3, [("AM303TTFH1", 2850, 2600, 1600, 22088), ("AM303TTFH2", 4750, 4500, 2200, 31859), ("AM303TTFH3", 5550, 5300, 3500, 33268)]),
          ("TF04", 5, [("AM405TTFH1", 4800, 4500, 2200, 46279), ("AM405TTFH2", 5600, 5300, 3500, 48588)])]
# model, part, tons, span, max height, min height, price
GANTRY_ADJ = [("EA1", "AM101TEA1", 1, 3500, 5000, 3000, 132438), ("EA2", "AM202TEA2", 2, 3500, 5000, 3000, 165918),
              ("EA3", "AM303TEA3", 3, 3500, 5000, 4000, 196998), ("EA4", "AM405TEA4", 5, 3500, 6000, 4000, 272400)]
# model, tons, [(part, span, height under beam, price)]
GANTRY_FIX = [("EF1", 1, [("AM101TEF1S1", 3000, 3000, 67596), ("AM101TEF1S2", 3500, 4500, 104736)]),
              ("EF2", 2, [("AM202TEF2S1", 3000, 3000, 75882), ("AM202TEF2S2", 3500, 4500, 114960)]),
              ("EF3", 3, [("AM303TEF3S1", 3000, 3000, 100026), ("AM303TEF3S2", 3500, 4500, 155844)]),
              ("EF4", 5, [("AM405TEF4S1", 3500, 5500, 219282)])]

NOTES = [
    "Price list: spark proof trolley GBT1 6 Mtr is printed as 22515; the other columns suggest about 22716. Printed value used.",
    "Price list: several 5 Ton electric winch prices do not rise with winding capacity (e.g. 6.5D is below 6.5C). Please confirm.",
    "Price list: hydraulic pallet truck part numbers are not clearly mapped to sizes, so none are shown.",
]


def _choice(cid: str, label: str, name: str, suffix: str = "", part: str | None = None, **extra) -> dict:
    c = {"id": cid, "label": label, "listName": name, "listSuffix": suffix}
    if part:
        c["partNo"] = part
    c.update({k: v for k, v in extra.items() if v is not None})
    return c


def _metre(cid: str, label: str, name: str, suffix: str, part: str, p3: int, p45: int | None, p6: int | None, extra: int) -> dict:
    listed = {"4.5": p45, "6": p6} if p45 else None
    return _choice(cid, label, name, suffix, part, price=p3, includedLift=INCLUDED_LIFT_M, extraPerM=extra, liftPrices=listed)


class _Catalog:
    def __init__(self):
        self.items: dict[str, dict] = {}

    def item(self, item_id: str, family: str, series: str, model: str, cap: float, name: str | None = None,
             lift: dict | None = None, specs: list | None = None, order=(), **extra) -> dict:
        if item_id not in self.items:
            self.items[item_id] = {
                "id": item_id, "family": family, "series": series, "model": model, "capacity": cap,
                "name": name or f"{model}, {cap:g} Ton", "specs": [["Capacity", f"{cap:g} Ton"], ["Series", series], *(specs or [])],
                "lift": lift, "choices": [], "addons": [], "priceOnRequest": False, "_sort": (cap, *order, model), **extra}
        return self.items[item_id]


def _per_metre() -> dict:
    return {"mode": "per-metre", "included": INCLUDED_LIFT_M, "min": 1, "max": MAX_LIFT_M, "presets": LIFT_PRESETS}


def _addon(aid: str, label: str, price: int, applies: tuple | None = None) -> dict:
    return {"id": aid, "label": label, "price": price, **({"appliesTo": list(applies)} if applies else {})}


def _chain_blocks(cat: _Catalog) -> None:
    for series, rows in (("Robo", ROBO), ("Classic", CLASSIC)):
        for model, part, cap, p3, p45, p6, extra in rows:
            item_id = f"cpb-robo-{cap:g}t" if series == "Robo" else f"cpb-classic-{cap:g}t" + ("-1fall" if model == "CL3S" else "")
            name = f"{model}/{cap:g}TON" if series == "Robo" else model
            it = cat.item(item_id, "chain-pulley-block", series, model, cap, lift=_per_metre())
            it["choices"].append(_metre("standard", "Standard", name, "", part, p3, p45, p6, extra))
            bare = ROBO_BARE.get(cap) if series == "Robo" else CLASSIC_BARE.get(model)
            if bare:
                it["choices"].append(_choice("bare", "Bare block, without chain (dealers)", name, " (Bare Block)", part, price=bare))
    for model, part, cap, p3, p45, p6, extra in ISI:
        cat.items[f"cpb-classic-{cap:g}t"]["choices"].insert(1, _metre("isi", "ISI marked", model, " (ISI)", part, p3, p45, p6, extra))
    for cap, p3, p45, p6, extra in ROBO_SPARK:
        it = cat.items[f"cpb-robo-{cap:g}t"]
        std = it["choices"][0]
        it["choices"].insert(1, _metre("spark", "Spark proof", std["listName"], " (Spark Proof)", std["partNo"], p3, p45, p6, extra))


def _trolleys_and_winches(cat: _Catalog) -> None:
    for cap, p3, p45, p6, extra in GBT:
        it = cat.item(f"gbt-{cap:g}t", "monorail-trolley", "Monorail trolley", f"GBT{cap:g}", cap, name=f"GBT{cap:g}, {cap:g} Ton", lift=_per_metre())
        it["choices"].append(_metre("geared", "Geared trolley", f"GBT{cap:g}", "", f"AM1{cap:02g}TGBT", p3, p45, p6, extra))
        if cap in PPT:
            it["choices"].append(_choice("push-pull", "Push-pull type", f"PPT{cap:g}", "", f"AM1{cap:02g}TPPT", price=PPT[cap]))
    for cap, p3, p45, p6, extra in GBT_SPARK:
        cat.items[f"gbt-{cap:g}t"]["choices"].append(
            _metre("spark", "Spark proof", f"GBT{cap:g}", " (Spark Proof)", f"AM1{cap:02g}TGBT", p3, p45, p6, extra))
    for rows, code, series, cid, label in ((HWF, "worm", "Worm gear winch", "hwf", "Without wire rope and hook"),
                                           (HCW, "hcw", "Manual crab winch", "standard", "Standard")):
        for model, part, cap, price, hook in rows:
            it = cat.item(f"{code}-{cap:g}t", "manual-winch", series, model, cap, order=(code,))
            it["choices"].append(_choice(cid, label, model, "", part, price=price))
            it["addons"].append(_addon("eye-hook", "Eye hook with bulldog clamp", hook))
    for cap, speed, letters, prices, vfd, sli in WINCH:
        for letter, price in zip(letters, prices):
            code = f"{WINCH_PREFIX[cap]}TEWM{speed:g}{letter}"
            it = cat.item(f"ewm-{cap:g}t-{speed:g}{letter.lower()}", "electric-winch", "Electric winch", f"EWM{cap:g}{letter}", cap,
                          name=f"{cap:g} Ton, {speed:g} m/min, model {letter}", specs=[["Rope speed", f"{speed:g} m/min"]], order=(speed, letter))
            it["choices"].append(_choice("standard", "Standard", code, "", code, price=price))
            it["addons"] += [_addon("vfd", "VFD", vfd), _addon("sli", "SLI (safe load indicator)", sli)]


def _hoists(cat: _Catalog) -> None:
    for model, suffix, cap, aoe, fix, flame in ECH:
        it = cat.item(f"ech-{model.lower()}-{cap:g}t", "electric-chain-hoist", "MC series", model, cap, lift=_per_metre())
        name, part = f"{model}/{cap:g}TON", f"AMC{suffix}TECH"
        for cid, label, tail, pn, (price, extra) in (("fix", "Hook suspended", "", part, fix),
                                                     ("aoe", "All operation electric", " (All Operation Electric)", part + "E", aoe),
                                                     ("spark", "Flameproof, hook suspended", " (Flame Proof)", part, flame)):
            it["choices"].append(_metre(cid, label, name, tail, pn, price, None, None, extra))
    for model, prefix, cap, lifts, fixed, allop, flame, (extra, flame_extra), fix_add, aoe_add in EWRH:
        it = cat.item(f"ewrh-{model.lower()}-{cap:g}t", "wire-rope-hoist", "M series", model, cap,
                      lift={"mode": "tiers", "tiers": list(lifts), "max": MAX_LIFT_M})
        for cid, label, tail, drive, prices, rate in (("fix", "Fixed type", " (Fixed Type)", "F", fixed, extra),
                                                      ("aoe", "All operation electric", " (All Operation Electric)", "E", allop, extra),
                                                      ("aoe-fp", "All operation electric, flameproof", " (Flameproof)", "E", flame, flame_extra)):
            if not prices:
                continue
            if model == "M0":  # single 5 m size, with its own part number pattern
                parts = {"5": f"{prefix}TEWH{'EF' if drive == 'F' else 'EA'}"}
            else:  # the last letter is the lift: A = 6 m, B = 9 m, C = 12 m
                parts = {f"{m:g}": f"{prefix}TEWH{drive}{x}" for m, x in zip(lifts, "ABC")}
            c = _choice(cid, label, f"{model}/{cap:g}TON", tail, tiers={f"{m:g}": p for m, p in zip(lifts, prices)}, partNos=parts)
            if rate:
                c["extraPerM"] = rate
            it["choices"].append(c)
        vfd_mh, vfd_lt_fix, panel26 = fix_add
        vfd_aoe, vfd_lt_aoe, brake, panel46 = aoe_add
        it["addons"] = [_addon("vfd-mh", "VFD drive in main hoist", vfd_mh, ("fix", "aoe")),
                        _addon("vfd-aoe", "VFD drive in all operations", vfd_aoe, ("aoe",))]
        if brake:
            it["addons"].append(_addon("ct-brake", "CT brake", brake, ("aoe",)))
        it["addons"] += [_addon("panel-2-6", "Panel upgrade 2-way to 6-way", panel26, ("fix",)),
                         _addon("panel-4-6", "Panel upgrade 4-way to 6-way", panel46, ("aoe",)),
                         _addon("vfd-6way-fix", "6-way VFD in LT (fixed type)", vfd_lt_fix, ("fix",)),
                         _addon("vfd-6way-aoe", "VFD drive for LT (all operation)", vfd_lt_aoe, ("aoe",)),
                         _addon("ct-limit", "CT limit switch (net)", CT_LIMIT, ("aoe",))]


def _structures_and_hydraulics(cat: _Catalog) -> None:
    for cap, price in ((1, 45833), (2, 54979)):
        it = cat.item(f"hjc-{cap:g}t", "hydraulics", "Hydraulic mobile floor crane", f"HJC{cap:g}", cap, name=f"HJC{cap:g}", order=("a",))
        it["choices"].append(_choice("standard", "With nylon wheel", f"HJC/{cap:g}TON", "", f"AM10{cap:g}THJC", price=price))
    for cap, part, single, double in ((1, "AM101", 52320, 57639), (1.5, "AM1.5", 59183, 67006)):
        it = cat.item(f"hst-{cap:g}t", "hydraulics", "Hydraulic scissor table", f"HST/HDS {cap:g}T", cap, order=("b",))
        it["choices"] += [_choice("hst", "Single scissor with nylon wheel", f"HST/{cap:g}TON", "", f"{part}THST", price=single),
                          _choice("hds", "Double scissor with nylon wheel", f"HDS/{cap:g}TON", "", f"{part}THDS", price=double)]
    for cap, sizes in ((1.5, ((550, 14500), (685, 15000))), (2.5, ((550, 15500), (685, 16000))), (4, ((None, 42000),))):
        it = cat.item(f"pallet-{cap:g}t", "pallet-truck", "Pallet truck", f"HPT{cap:g}", cap, name=f"Pallet truck, {cap:g} Ton", netPrice=True)
        for width, price in sizes:
            label = f"Nylon wheel, fork width {width} mm" if width else "Nylon wheel"
            it["choices"].append(_choice(f"w{width or 0}", label, f"HPT/{cap:g}TON", "", price=price))
    for model, cap, rows in TRIPOD:
        it = cat.item(f"tripod-{model.lower()}", "tripod", "Fixed height", model, cap)
        for n, (part, total, eye, pcd, price) in enumerate(rows, 1):
            it["choices"].append(_choice(f"h{n}", f"Total height {total} mm, eye height {eye} mm, base PCD {pcd} mm", model, "", part, price=price))
    for model, part, cap, span, high, low, price in GANTRY_ADJ:
        it = cat.item(f"gantry-{model.lower()}", "gantry-crane", "Adjustable height", model, cap, order=("a",))
        it["choices"].append(_choice("standard", f"Span {span} mm, height {low} to {high} mm, nylon wheel", model, "", part, price=price))
    for model, cap, rows in GANTRY_FIX:
        it = cat.item(f"gantry-{model.lower()}", "gantry-crane", "Fixed height", model, cap, order=("b",))
        for n, (part, span, height, price) in enumerate(rows, 1):
            it["choices"].append(_choice(f"s{n}", f"Span {span} mm, height under beam {height} mm, nylon wheel", model, "", part, price=price))


def build(discontinued: frozenset[str] = frozenset(), now: dt.datetime | None = None) -> dict:
    cat = _Catalog()
    for add in (_chain_blocks, _trolleys_and_winches, _hoists, _structures_and_hydraulics):
        add(cat)
    families = []
    for fid, name, blurb, icon in FAMILIES:
        items = sorted((i for i in cat.items.values() if i["family"] == fid and i["id"] not in discontinued), key=lambda i: i["_sort"])
        families.append({"id": fid, "name": name, "blurb": blurb, "icon": icon,
                         "items": [{k: v for k, v in i.items() if k != "_sort"} for i in items]})
    now = now or dt.datetime.now(dt.timezone.utc)
    return {"schema": 1, "updatedAt": now.isoformat(timespec="seconds"), "sourceModifiedAt": None, "priceList": LABEL,
            "rules": RULES, "families": families, "warnings": list(NOTES)}
