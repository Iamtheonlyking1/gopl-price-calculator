"""Build the public prices.json from the parsed LP (list price) tab.

Every price is an LP list price rounded to whole rupees.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import math

from lp_parser import Offer, ParseResult

SCHEMA_VERSION = 1
MAX_JUMP = 0.25  # a price moving more than 25% in one sync is held back for review
INCLUDED_LIFT_M = 3.0  # chain pulley blocks, trolleys and chain hoists include 3 m
MAX_LIFT_M = 30
PER_METRE_FAMILIES = {"chain-pulley-block", "monorail-trolley", "electric-chain-hoist"}
NO_LIFT_CHOICES = {"bare", "push-pull"}  # no lifting chain, so no per-metre charge
STANDARD_CHOICES = ("standard", "fix", "geared")
LIFT_PRESETS = [3, 4.5, 6, 9, 12]
CHOICE_ORDER = ["standard", "fix", "geared", "hwf", "hst", "aoe", "hds", "push-pull", "aoe-fp", "isi", "spark", "bare"]
RULES = {"gstPercent": 18, "maxDiscountPercent": 30, "packingPercent": 5}
FAMILIES = [  # order of the cards on the site
    ("chain-pulley-block", "Chain Pulley Blocks", "Robo and Classic series, 1 to 25 Ton", "chain"),
    ("monorail-trolley", "Monorail Travelling Trolleys", "Geared and push-pull, 1 to 20 Ton", "trolley"),
    ("electric-chain-hoist", "Electric Chain Hoists", "MC series, 1 to 5 Ton", "hoist"),
    ("wire-rope-hoist", "Electric Wire Rope Hoists", "M series", "rope"),
    ("electric-winch", "Electric Winch Machines", "1 to 30 Ton", "winch"),
    ("manual-winch", "Manual and Crab Winches", "Worm gear and crab winches", "winch-manual"),
    ("hydraulics", "Hydraulic Equipment", "Floor cranes and scissor tables", "hydraulic"),
    ("gantry-crane", "Portable Gantry Cranes", "Fixed and adjustable height", "gantry"),
    ("tripod", "Shearleg Tripods", "Chain pulley stands", "tripod"),
    ("pallet-truck", "Hydraulic Pallet Trucks", "Hand pallet trucks", "pallet"),
]


class BuildError(Exception):
    """Raised when the sheet cannot be turned into a trustworthy price list."""


def price_of(value: float | None) -> int | None:
    """A list price in whole rupees (None when missing or zero)."""
    if value is None or value <= 0:
        return None
    return math.floor(value + 0.5)  # round half up (Python's round() would send 0.5 to the even rupee)


def _item_name(o: Offer) -> str:
    c = f"{o.capacity:g}"
    if o.family == "electric-winch":
        return f"{c} Ton, {o.meta['speed']:g} m/min, model {o.meta['letter']}"
    if o.family == "chain-pulley-block":
        return f"{o.model}, {c} Ton"
    return o.model if c in o.model else f"{o.model}, {c} Ton"


def _new_item(o: Offer) -> dict:
    specs = [["Capacity", f"{o.capacity:g} Ton"], ["Series", o.series]]
    if o.family == "electric-winch":
        specs.append(["Rope speed", f"{o.meta['speed']:g} m/min"])
    lift = None
    if o.family in PER_METRE_FAMILIES:
        lift = {"mode": "per-metre", "included": INCLUDED_LIFT_M, "min": 1, "max": MAX_LIFT_M, "presets": LIFT_PRESETS}
    elif o.family == "wire-rope-hoist":
        lift = {"mode": "tiers", "tiers": [6, 9, 12], "max": MAX_LIFT_M}
    return {"id": o.item_id, "family": o.family, "series": o.series, "model": o.model, "capacity": o.capacity,
            "name": _item_name(o), "specs": specs, "lift": lift, "choices": [], "addons": [], "priceOnRequest": False,
            "_sort": (o.capacity, o.meta.get("speed", 0), o.meta.get("letter", ""), o.model)}


def _list_name(o: Offer) -> tuple[str, str]:
    """(model name as written on the price list, type suffix). Wire rope hoists get the lift between the two."""
    c, tag = f"{o.capacity:g}TON", {"spark": " (Spark Proof)", "bare": " (Bare Block)"}.get(o.choice_id, "")
    if o.family == "chain-pulley-block":
        if o.series == "Robo":
            return f"{o.model}/{c}", tag
        return (f"CL{o.model[2]}/{c}", " (ISI)") if o.choice_id == "isi" else (o.model, tag)
    if o.family == "monorail-trolley":
        return (f"PPT/{c}", "") if o.choice_id == "push-pull" else (o.model, tag)
    if o.family == "electric-chain-hoist":
        return f"{o.model}/{c}", " (All Operation Electric)" if o.choice_id == "aoe" else tag
    if o.family == "wire-rope-hoist":
        types = {"fix": "Fixed Type", "aoe": "All Operation Electric", "aoe-fp": "Flameproof"}
        return f"{o.model}/{c}", f" ({types[o.choice_id]})"
    if o.family == "electric-winch":
        return o.meta["part"], ""
    # worm gear winches and hydraulics: the price list prefix is the type (HWF, HST, HDS) or the product (HJC)
    return f"{'HJC' if o.item_id.startswith('hjc-') else o.choice_id.upper()}/{c}", ""


def _part_number(o: Offer, parts: dict[str, str]) -> str | None:
    if o.family == "electric-winch":
        return o.meta["part"]
    return parts.get(f"{o.item_id}|{o.choice_id}" + (f"|{o.tier:g}" if o.tier is not None else ""))


def build_document(parse: ParseResult, static_items: list[dict] | None = None, discontinued: frozenset[str] = frozenset(),
                   now: dt.datetime | None = None, source_modified: str | None = None,
                   parts: dict[str, str] | None = None) -> tuple[dict, list[str]]:
    """Return (document, warnings). Raises BuildError when nothing usable was found."""
    warnings: list[str] = list(parse.notes)
    items: dict[str, dict] = {}
    for o in parse.offers:
        if o.item_id in discontinued:
            continue
        item = items.setdefault(o.item_id, _new_item(o))
        choice = next((c for c in item["choices"] if c["id"] == o.choice_id), None)
        if choice is None:
            name, suffix = _list_name(o)
            choice = {"id": o.choice_id, "label": o.choice_label, "listName": name, "listSuffix": suffix}
            item["choices"].append(choice)
        if o.tier is not None:
            choice.setdefault("tiers", {})[f"{o.tier:g}"] = price_of(o.price)
            if part := _part_number(o, parts or {}):
                choice.setdefault("partNos", {})[f"{o.tier:g}"] = part
        else:
            choice["price"] = price_of(o.price)
            if part := _part_number(o, parts or {}):
                choice["partNo"] = part
            if o.family in PER_METRE_FAMILIES and o.choice_id not in NO_LIFT_CHOICES:
                choice["includedLift"] = INCLUDED_LIFT_M
        if o.extra and o.choice_id not in NO_LIFT_CHOICES:
            choice["extraPerM"] = price_of(o.extra)
    if not items:
        raise BuildError("No list prices were found in the LP tab")

    for a in parse.addons:
        if a.item_id in items:
            items[a.item_id]["addons"].append(
                {"id": a.addon_id, "label": a.label, "price": price_of(a.price), "appliesTo": list(a.applies_to)})
    for item in items.values():
        warnings += _apply_standard_extra(item)
        item["choices"].sort(key=lambda c: CHOICE_ORDER.index(c["id"]) if c["id"] in CHOICE_ORDER else 99)

    on_request = [dict(_new_item(o), lift=None) for o in parse.unpriced]
    on_request += [{**s, "choices": [], "addons": [], "lift": None, "_sort": (s.get("capacity", 0), 0, "", s.get("name", ""))}
                   for s in static_items or []]
    for item in on_request:
        if item["id"] not in items and item["id"] not in discontinued:
            items[item["id"]] = {**item, "priceOnRequest": True}

    families = []
    for fid, name, blurb, icon in FAMILIES:
        fam_items = sorted((i for i in items.values() if i["family"] == fid), key=lambda i: i["_sort"])
        for i in fam_items:
            i.pop("_sort", None)
        families.append({"id": fid, "name": name, "blurb": blurb, "icon": icon, "items": fam_items})

    now = now or dt.datetime.now(dt.timezone.utc)
    doc = {"schema": SCHEMA_VERSION, "updatedAt": now.isoformat(timespec="seconds"), "sourceModifiedAt": source_modified,
           "rules": RULES, "families": families, "warnings": warnings}
    return doc, warnings


def _apply_standard_extra(item: dict) -> list[str]:
    """A type with no extra-per-metre price of its own uses the machine's standard one."""
    if not item["lift"]:
        return []
    ordered = sorted(item["choices"], key=lambda c: c["id"] not in STANDARD_CHOICES)
    standard = next((c["extraPerM"] for c in ordered if c.get("extraPerM")), None)
    if standard is None:
        return [f"{item['name']}: LP has no extra/metre price for this machine"]
    for c in item["choices"]:
        if c["id"] not in NO_LIFT_CHOICES:
            c.setdefault("extraPerM", standard)
    return []


# --- Safety net: hold back suspicious changes, log real ones ------------------

def _leaves(doc: dict):
    for fam in doc["families"]:
        for item in fam["items"]:
            for ch in item["choices"]:
                if "price" in ch:
                    yield (item["id"], ch["id"], "price"), ch, "price"
                if "extraPerM" in ch:
                    yield (item["id"], ch["id"], "extraPerM"), ch, "extraPerM"
                for tier, v in ch.get("tiers", {}).items():
                    yield (item["id"], ch["id"], f"tier{tier}"), ch["tiers"], tier
            for ad in item["addons"]:
                yield (item["id"], ad["id"], "addon"), ad, "price"


def guard_against_previous(new: dict, prev: dict | None, today: str,
                           discontinued: frozenset[str] = frozenset()) -> tuple[list[str], list[dict]]:
    """Restore any price that jumped >25% or vanished. Return (hard warnings, change log entries)."""
    if not prev:
        return [], []
    hard: list[str] = []
    changes: list[dict] = []
    new_leaves = {k: (c, f) for k, c, f in _leaves(new)}
    priced_ids = {i["id"] for fam in new["families"] for i in fam["items"] if not i.get("priceOnRequest")}
    names = {i["id"]: i["name"] for fam in prev["families"] for i in fam["items"]}
    for fam in prev["families"]:
        for item in fam["items"]:
            if item["id"] in priced_ids or item.get("priceOnRequest") or item["id"] in discontinued:
                continue
            target = next(f for f in new["families"] if f["id"] == fam["id"])
            target["items"] = [i for i in target["items"] if i["id"] != item["id"]] + [copy.deepcopy(item)]
            hard.append(f"{item['name']}: no price in the sheet any more, previous price kept")
    prev_leaves = {k: (c, f) for k, c, f in _leaves(prev)}
    for key, (container, field) in new_leaves.items():
        if key not in prev_leaves:
            continue
        prev_container, prev_field = prev_leaves[key]
        old, cur = prev_container[prev_field], container[field]
        if old and abs(cur - old) / old > MAX_JUMP:
            container[field] = old
            hard.append(f"{names.get(key[0], key[0])} ({key[1]}): change of {(cur - old) / old:+.0%} held back for review")
        elif old != cur:
            changes.append({"date": today, "id": key[0], "item": names.get(key[0], key[0]), "what": f"{key[1]} {key[2]}",
                            "old": old, "new": cur})
    return hard, changes


def write_json(path: str, doc: dict) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1, sort_keys=False)
        fh.write("\n")
