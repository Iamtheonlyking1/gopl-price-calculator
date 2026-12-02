"""Turn parsed FG blocks into catalog entries (what the product is), without prices.

Everything here is derived from the block's part number and title text. Part
numbers follow a strict grammar per family, so an unknown or truncated part
number is rejected with a warning instead of being guessed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from fg_parser import Block

# --- Families shown on the site (order = order of the cards) -----------------
FAMILIES = [
    ("chain-pulley-block", "Chain Pulley Blocks", "Robo and Classic series, 1 to 25 Ton", "chain"),
    ("monorail-trolley", "Monorail Travelling Trolleys", "Geared and push-pull, 1 to 20 Ton", "trolley"),
    ("electric-chain-hoist", "Electric Chain Hoists", "MC series, 1 to 5 Ton", "hoist"),
    ("wire-rope-hoist", "Electric Wire Rope Hoists", "M series, 6 / 9 / 12 m lift", "rope"),
    ("electric-winch", "Electric Winch Machines", "1 to 30 Ton", "winch"),
    ("manual-winch", "Manual and Crab Winches", "Worm gear and crab winches", "winch-manual"),
    ("hydraulics", "Hydraulic Equipment", "Floor cranes and scissor tables", "hydraulic"),
    ("gantry-crane", "Portable Gantry Cranes", "Fixed and adjustable height", "gantry"),
    ("tripod", "Shearleg Tripods", "Chain pulley stands", "tripod"),
    ("pallet-truck", "Hydraulic Pallet Trucks", "Hand pallet trucks", "pallet"),
]

INCLUDED_LIFT_M = 3.0  # chain pulley blocks, trolleys and chain hoists include 3 m

_CAP_RE = re.compile(r"(\d+(?:\.\d+)?)\s*t(?:on)?\b", re.I)
_CLASSIC_MODEL = {1.0: "CL1S", 2.0: "CL2S", 3.0: "CL2D", 5.0: "CL3D", 10.0: "CL3F"}

# ECH "all operation electric" = fixed price + (wire-rope-hoist AOE - Fix) at 6 m,
# for the matching capacity. Copied from the cost sheet's own LP formulas.
ECH_TROLLEY_REF = {1.0: ("M1", 1.0), 2.0: ("M1", 2.0), 3.0: ("M2", 3.0), 5.0: ("M3", 5.0)}

EWRH_ADDONS = [  # order of the "Add ons" rows inside a 12 m AOE block
    ("vfd-mh", "VFD drive in main hoist", ("fix", "aoe", "aoe-fp")),
    ("vfd-aoe", "VFD drive in all operations", ("aoe", "aoe-fp")),
    ("ct-brake", "CT brake", ("aoe", "aoe-fp")),
    ("panel-2-6", "Panel upgrade 2-way to 6-way", ("fix",)),
    ("panel-4-6", "Panel upgrade 4-way to 6-way", ("aoe", "aoe-fp")),
    ("vfd-6way-fix", "6-way VFD in LT (fixed type)", ("fix",)),
    ("vfd-6way-aoe", "6-way VFD in LT (all operation)", ("aoe", "aoe-fp")),
    ("ct-limit", "CT limit switch", ("aoe", "aoe-fp")),
]


@dataclass
class Entry:
    """One priced block mapped onto the product it belongs to."""

    block_key: str
    group: str  # markup group, e.g. "cpb", "ech"
    family: str
    item_id: str
    series: str
    model: str
    capacity: float
    choice_id: str
    choice_label: str
    tier: float | None = None  # lift tier in metres (wire rope hoist)
    has_extra: bool = False
    meta: dict = field(default_factory=dict)


def capacity_of(title: str) -> float | None:
    m = _CAP_RE.search(title)
    return float(m.group(1)) if m else None


def _fmt(n: float) -> str:
    return f"{n:g}"


def _entry(block: Block, group: str, family: str, item_id: str, series: str, model: str, cap: float,
           choice: tuple[str, str], tier: float | None = None, **meta) -> Entry:
    return Entry(block.key, group, family, item_id, series, model, cap, choice[0], choice[1], tier,
                 has_extra=block.extra_msp is not None, meta=meta)


def classify(block: Block) -> tuple[Entry | None, str | None]:
    """Return (entry, None) or (None, reason)."""
    pn, title = block.part_no, block.title
    dup = "#" in block.key
    cap = capacity_of(title)
    if cap is None:
        return None, f"{block.where} {pn}: capacity not found in title"
    c = _fmt(cap)

    m = re.fullmatch(r"AM[\d.]+T(CPR|CPB)(S|WC)?", pn)
    if m:
        kind, suffix = m.group(1), m.group(2)
        if kind == "CPR":
            rb = re.search(r"RB(\d)", title)
            if not rb:
                return None, f"{block.where} {pn}: Robo series (RBn) not found in title"
            model, series = f"RB{rb.group(1)}", "Robo"
            choice = {None: ("standard", "Standard"), "S": ("spark", "Spark proof"),
                      "WC": ("bare", "Bare block (no chain)")}[suffix]
            if dup:
                choice = ("spark", "Spark proof")
        else:
            model, series = _CLASSIC_MODEL.get(cap, f"CL-{c}T"), "Classic"
            choice = ("isi", "ISI marked") if dup or "isi" in title.lower() else ("standard", "Standard")
        return _entry(block, "cpb", "chain-pulley-block", f"cpb-{series.lower()}-{c}t", series, model, cap, choice), None

    m = re.fullmatch(r"AM[\d.]+T(GBT|PPT)(S)?", pn)
    if m:
        kind = m.group(1)
        if kind == "PPT":
            choice = ("push-pull", "Push-pull type")
        elif m.group(2) or dup:
            choice = ("spark", "Spark proof")
        else:
            choice = ("geared", "Geared trolley")
        return _entry(block, "trolley", "monorail-trolley", f"gbt-{c}t", "Monorail trolley", f"GBT{c}", cap, choice), None

    m = re.fullmatch(r"AM[\d.]+T(HWF|KWW)", pn)
    if m:
        label = "HWF (standard)" if m.group(1) == "HWF" else "KWW"
        return _entry(block, "worm", "manual-winch", f"worm-{c}t", "Worm gear winch", f"HWF/KWW {c}T", cap,
                      (m.group(1).lower(), label)), None
    if re.fullmatch(r"AM[\d.]+T?KCW", pn):
        return _entry(block, "crab", "manual-winch", f"kcw-{c}t", "Crab winch", f"KCW {c}T", cap, ("standard", "Standard")), None
    if re.fullmatch(r"AM[\d.]+THCW", pn):
        return _entry(block, "hcw", "manual-winch", f"hcw-{c}t", "Manual crab winch", f"HCW {c}T", cap, ("standard", "Standard")), None

    m = re.fullmatch(r"AM[\d.]+T(HJC|HST|HDS)", pn)
    if m:
        code = m.group(1)
        if code == "HJC":
            return _entry(block, "hydraulic", "hydraulics", f"hjc-{c}t", "Hydraulic mobile floor crane", f"HJC{c}", cap,
                          ("standard", "With nylon wheel")), None
        label = "Single scissor" if code == "HST" else "Double scissor"
        return _entry(block, "hydraulic", "hydraulics", f"hst-{c}t", "Hydraulic scissor table", f"HST/HDS {c}T", cap,
                      (code.lower(), label)), None

    m = re.fullmatch(r"AMC[\d.]+TECH(S)?", pn)
    if m:
        mc = re.search(r"MC(\d)", title)
        if not mc:
            return None, f"{block.where} {pn}: MC series not found in title"
        choice = ("spark", "Spark proof") if m.group(1) else ("fix", "Fixed (hook suspended)")
        return _entry(block, "ech", "electric-chain-hoist", f"ech-mc{mc.group(1)}-{c}t", "MC series",
                      f"MC{mc.group(1)}", cap, choice), None

    m = re.fullmatch(r"AM[\d.]+TEWH([EF])([ABC])(S)?", pn)
    if m:
        drive, _, fp = m.groups()
        ms = re.search(r"\(EWRH\)-M(\d)/", title, re.I)
        lift = re.search(r"/\s*(\d+)\s*Mtr", title, re.I)
        if not ms or not lift:
            return None, f"{block.where} {pn}: series or lift not found in title"
        if drive == "F":
            choice = ("fix", "Fixed type")
        elif fp:
            choice = ("aoe-fp", "All operation electric, flameproof")
        else:
            choice = ("aoe", "All operation electric")
        return _entry(block, "ewrh", "wire-rope-hoist", f"ewrh-m{ms.group(1)}-{c}t", "M series", f"M{ms.group(1)}",
                      cap, choice, tier=float(lift.group(1))), None

    m = re.fullmatch(r"AM[\d.]+TEWM([\d.]+)([A-F])", pn)
    if m:
        speed, letter = m.groups()
        return _entry(block, "ewm", "electric-winch", f"ewm-{c}t-{speed}{letter.lower()}", "Electric winch",
                      f"EWM{c}{letter}", cap, ("standard", "Standard"), speed=float(speed), letter=letter), None

    return None, f"{block.where} {pn}: part number not recognised (incomplete or new product type)"
