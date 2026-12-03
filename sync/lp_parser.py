"""Parse the LP (list price) tab of the GOPL cost sheet.

LP is a hand-laid-out page of small tables. Rows are recognised by their model
labels (never by row number); each table type keeps its list price in fixed
columns, and the table headers are checked so a moved column fails loudly
instead of publishing the wrong number. Only list-price columns are read.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


class LayoutError(Exception):
    """The LP tab no longer looks the way this parser expects."""


def col(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


@dataclass
class Offer:
    """One list price: a product (item) in one type (choice), optionally at one lift tier."""

    item_id: str
    family: str
    series: str
    model: str
    capacity: float
    choice_id: str
    choice_label: str
    price: float | None
    extra: float | None = None  # list price of one extra metre of lift
    tier: float | None = None
    meta: dict = field(default_factory=dict)
    where: str = ""


@dataclass
class Addon:
    item_id: str
    addon_id: str
    label: str
    price: float
    applies_to: tuple


@dataclass
class ParseResult:
    offers: list[Offer]
    addons: list[Addon]
    unpriced: list[Offer]  # products named in LP that have no list price
    notes: list[str]


# Wire rope hoist add-on list-price columns, in the order of the LP header row.
EWRH_ADDONS = [
    ("N", "vfd-mh", "VFD drive in main hoist", ("fix", "aoe", "aoe-fp")),
    ("P", "vfd-aoe", "VFD drive in all operations", ("aoe", "aoe-fp")),
    ("R", "ct-brake", "CT brake", ("aoe", "aoe-fp")),
    ("T", "panel-2-6", "Panel upgrade 2-way to 6-way", ("fix",)),
    ("V", "panel-4-6", "Panel upgrade 4-way to 6-way", ("aoe", "aoe-fp")),
    ("X", "vfd-6way-fix", "6-way VFD in LT (fixed type)", ("fix",)),
    ("Z", "vfd-6way-aoe", "6-way VFD in LT (all operation)", ("aoe", "aoe-fp")),
    ("AB", "ct-limit", "CT limit switch", ("aoe", "aoe-fp")),
]

_CL_ITEM = {"CL3S": "cpb-classic-3t-1fall"}
_ISI_MODEL = {1.0: "CL1S", 2.0: "CL2S", 3.0: "CL2D"}


def _text(v: object) -> str:
    return re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else ""


def _price(v: object) -> float | None:
    if isinstance(v, str):
        try:
            v = float(v.replace(",", "").strip())
        except ValueError:
            return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
        return None
    return float(v)


def _tons(text: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?) ?T", text, re.I)
    return float(m.group(1)) if m else None


class _Reader:
    def __init__(self, rows: list[list]):
        self.rows = rows
        self.offers: list[Offer] = []
        self.addons: list[Addon] = []
        self.unpriced: list[Offer] = []
        self.notes: list[str] = []
        self.seen: dict[str, int] = {}
        self.ewrh_table: str | None = None

    def cell(self, r: int, letters: str) -> object:
        row, i = self.rows[r], col(letters)
        return row[i] if i < len(row) else None

    def occurrence(self, key: str) -> int:
        self.seen[key] = self.seen.get(key, 0) + 1
        return self.seen[key]

    def add(self, r: int, item_id: str, family: str, series: str, model: str, cap: float,
            choice: tuple[str, str], price: object, **kw) -> None:
        offer = Offer(item_id, family, series, model, cap, choice[0], choice[1], _price(price),
                      where=f"LP row {r + 1}", **kw)
        (self.offers if offer.price else self.unpriced).append(offer)

    # -- header checks ----------------------------------------------------
    def check_headers(self, r: int) -> None:
        k, e, f = _text(self.cell(r, "K")).upper(), _text(self.cell(r, "E")).upper(), _text(self.cell(r, "F")).upper()
        if k == "MODEL" and "CAP" in _text(self.cell(r, "M")).upper():
            second = _text(self.cell(r, "O")).upper()
            want = {"AA": "EXTRA"} if ("BARE" in second or "W/C" in second) else {"Q": "PRICE", "W": "LIFT", "AA": "PRICE"}
            for letters, word in want.items():
                if word not in _text(self.cell(r, letters)).upper():
                    raise LayoutError(f"LP row {r + 1}: expected '{word}' in column {letters} header")
        if e == "MODEL" and f == "LIFT":
            if "FIX TYPE" in _text(self.cell(r, "K")).upper():
                self.ewrh_table = "std"
                bad = [c for c, *_ in EWRH_ADDONS if _text(self.cell(r, c)).upper() != "LP"]
                if bad or _text(self.cell(r, "L")).upper() != "LP":
                    raise LayoutError(f"LP row {r + 1}: wire rope hoist 'LP' column headers moved")
            else:
                self.ewrh_table = "flameproof"
                if "LP" not in _text(self.cell(r, "H")).upper():
                    raise LayoutError(f"LP row {r + 1}: flameproof 'AOE (LP)' column header moved")

    # -- tables -------------------------------------------------------------
    def chain_blocks(self, r: int, k: str) -> bool:
        cap = _tons(_text(self.cell(r, "M")))
        robo, classic = re.fullmatch(r"RB(\d)", k), re.fullmatch(r"CL\d[SDF]", k)
        spark, isi = re.fullmatch(r"RB(\d)/([\d.]+) ?TON", k, re.I), re.fullmatch(r"CL\d/(\d+) ?TON ?\(ISI\)", k, re.I)
        price, extra = self.cell(r, "U"), _price(self.cell(r, "AA"))
        if robo or classic:
            if cap is None:
                return False
            series, model = ("Robo", k) if robo else ("Classic", k)
            item = f"cpb-robo-{cap:g}t" if robo else _CL_ITEM.get(k, f"cpb-classic-{cap:g}t")
            self.add(r, item, "chain-pulley-block", series, model, cap, ("standard", "Standard"), price, extra=extra)
            if _price(self.cell(r, "Q")):
                self.add(r, item, "chain-pulley-block", series, model, cap, ("bare", "Bare block (no chain)"), self.cell(r, "Q"))
        elif spark:
            cap = float(spark.group(2))
            self.add(r, f"cpb-robo-{cap:g}t", "chain-pulley-block", "Robo", f"RB{spark.group(1)}", cap,
                     ("spark", "Spark proof"), price, extra=extra)
        elif isi:
            cap = float(isi.group(1))
            self.add(r, f"cpb-classic-{cap:g}t", "chain-pulley-block", "Classic", _ISI_MODEL.get(cap, "CL"), cap,
                     ("isi", "ISI marked"), price, extra=extra)
        else:
            return False
        return True

    def trolleys_and_manual(self, r: int, k: str) -> None:
        if re.fullmatch(r"GBT\d+", k) and (cap := _tons(_text(self.cell(r, "M")))) is not None:
            first = self.occurrence(k) == 1
            choice = ("geared", "Geared trolley") if first else ("spark", "Spark proof")
            args = (r, f"gbt-{cap:g}t", "monorail-trolley", "Monorail trolley", f"GBT{cap:g}", cap)
            self.add(*args, choice, self.cell(r, "Q"), extra=_price(self.cell(r, "W")))
            if first and _price(self.cell(r, "AA")):
                self.add(*args, ("push-pull", "Push-pull type"), self.cell(r, "AA"))
        elif m := re.fullmatch(r"HWF/([\d.]+) ?TON", k, re.I):
            c = float(m.group(1))
            self.add(r, f"worm-{c:g}t", "manual-winch", "Worm gear winch", f"HWF {c:g}T", c, ("hwf", "HWF (standard)"), self.cell(r, "M"))
        elif m := re.fullmatch(r"HJC/([\d.]+) ?T(ON)?", k, re.I):
            c = float(m.group(1))
            self.add(r, f"hjc-{c:g}t", "hydraulics", "Hydraulic mobile floor crane", f"HJC{c:g}", c, ("standard", "With nylon wheel"), self.cell(r, "M"))
        elif m := re.fullmatch(r"HST/([\d.]+) ?T(ON)?", k, re.I):
            c = float(m.group(1))
            for choice, letters in ((("hst", "Single scissor"), "M"), (("hds", "Double scissor"), "O")):
                self.add(r, f"hst-{c:g}t", "hydraulics", "Hydraulic scissor table", f"HST/HDS {c:g}T", c, choice, self.cell(r, letters))

    def chain_hoists(self, r: int, k: str) -> None:
        m = re.fullmatch(r"MC(\d)/(\d+) ?TON", k, re.I)
        if not m:
            return
        series, cap = m.group(1), float(m.group(2))
        args = (r, f"ech-mc{series}-{cap:g}t", "electric-chain-hoist", "MC series", f"MC{series}", cap)
        extra = _price(self.cell(r, "O"))
        if self.occurrence(k.upper()) == 1:
            self.add(*args, ("fix", "Fixed (hook suspended)"), self.cell(r, "M"), extra=extra)
            self.add(*args, ("aoe", "All operation electric"), self.cell(r, "Q"), extra=extra)
        else:
            self.add(*args, ("spark", "Spark proof"), self.cell(r, "M"), extra=extra)

    def wire_rope(self, r: int) -> None:
        m = re.fullmatch(r"M(\d)/([\d.]+) ?T(ON)?", _text(self.cell(r, "E")), re.I)
        lift = re.match(r"(\d+) ?MTR", _text(self.cell(r, "F")), re.I)
        if not m or not lift or not self.ewrh_table:
            return
        series, cap, tier = m.group(1), float(m.group(2)), float(lift.group(1))
        item = f"ewrh-m{series}-{cap:g}t"
        args = (r, item, "wire-rope-hoist", "M series", f"M{series}", cap)
        if self.ewrh_table == "flameproof":
            if _price(self.cell(r, "H")):
                self.add(*args, ("aoe-fp", "All operation electric, flameproof"), self.cell(r, "H"), tier=tier)
            return
        if not (_price(self.cell(r, "H")) or _price(self.cell(r, "L"))):
            return  # a model listed with no price at all (handled by the static "price on request" list)
        self.add(*args, ("fix", "Fixed type"), self.cell(r, "L"), tier=tier, extra=_price(self.cell(r, "J")))
        self.add(*args, ("aoe", "All operation electric"), self.cell(r, "H"), tier=tier, extra=_price(self.cell(r, "J")))
        for letters, aid, label, applies in EWRH_ADDONS:
            if price := _price(self.cell(r, letters)):
                self.addons.append(Addon(item, aid, label, price, applies))

    def electric_winch(self, r: int) -> None:
        m = re.fullmatch(r"AM[\d.]+TEWM([\d.]+)([A-F])", _text(self.cell(r, "M")))
        cap = _tons(_text(self.cell(r, "K")))
        if not m or cap is None:
            return
        speed, letter = float(m.group(1)), m.group(2)
        price = self.cell(r, "P")
        if "no price list" in _text(self.cell(r, "Q")).lower():
            self.notes.append(f"LP row {r + 1}: marked 'No Price list' ({cap:g} Ton electric winch)")
            price = None
        self.add(r, f"ewm-{cap:g}t-{speed:g}{letter.lower()}", "electric-winch", "Electric winch", f"EWM{cap:g}{letter}",
                 cap, ("standard", "Standard"), price, meta={"speed": speed, "letter": letter, "part": m.group(0)})

    def winches_without_list_price(self, r: int) -> None:
        """KCW and HCW winches appear in LP with costing only, no list price column."""
        e, g = _text(self.cell(r, "E")), _text(self.cell(r, "G"))
        found = None
        if m := re.fullmatch(r"KCW/([\d.]+) ?TON", g, re.I):
            found = ("kcw", "Crab winch", "KCW", float(m.group(1)))
        elif e.upper().startswith("HCW-") and (c := _tons(_text(self.cell(r, "F")))) is not None:
            found = ("hcw", "Manual crab winch", "HCW", c)
        if found:
            code, series, prefix, c = found
            self.add(r, f"{code}-{c:g}t", "manual-winch", series, f"{prefix} {c:g}T", c, ("standard", "Standard"), None)


def parse_lp(rows: list[list]) -> ParseResult:
    reader = _Reader(rows)
    for r in range(len(rows)):
        reader.check_headers(r)
        k = _text(reader.cell(r, "K"))
        if not reader.chain_blocks(r, k):
            reader.trolleys_and_manual(r, k)
            reader.chain_hoists(r, k)
        reader.wire_rope(r)
        reader.electric_winch(r)
        reader.winches_without_list_price(r)
    return ParseResult(reader.offers, reader.addons, reader.unpriced, reader.notes)
