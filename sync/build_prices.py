"""Build the public prices.json from parsed FG blocks.

PRIVACY: MSP values and markups are read, used for arithmetic, and dropped. The
returned document contains list prices only. Warning text never contains an MSP.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
from collections import defaultdict
from typing import Any

import catalog
from catalog import Entry, FAMILIES, INCLUDED_LIFT_M
from fg_parser import ParseResult

SCHEMA_VERSION = 1
MAX_JUMP = 0.25  # a price moving more than 25% in one sync is held back for review
PER_METRE_GROUPS = {"cpb", "trolley", "ech"}
LIFT_PRESETS = [3, 4.5, 6, 9, 12]
CHOICE_ORDER = ["standard", "fix", "geared", "hwf", "hst", "aoe", "kww", "hds", "push-pull", "aoe-fp", "isi", "spark", "bare"]
RULES = {"gstPercent": 18, "maxDiscountPercent": 30, "packingPercent": 5}


class BuildError(Exception):
    """Raised when the sheet cannot be turned into a trustworthy price list."""


def list_price(msp: float | None, markup: float) -> int | None:
    if msp is None or msp <= 0:
        return None
    return round(msp / (1 - markup))


def _item_name(e: Entry) -> str:
    c = f"{e.capacity:g}"
    if e.group == "ewm":
        return f"{c} Ton, {e.meta['speed']:g} m/min, model {e.meta['letter']}"
    if e.group == "cpb":
        return f"{e.model}, {c} Ton"
    return f"{e.model}, {c} Ton" if f"{e.capacity:g}" not in e.model else e.model


def _specs(e: Entry) -> list[list[str]]:
    specs = [["Capacity", f"{e.capacity:g} Ton"], ["Series", e.series]]
    if e.group == "ewm":
        specs.append(["Rope speed", f"{e.meta['speed']:g} m/min"])
    if e.group == "ewrh":
        specs.append(["Lift options", "6 / 9 / 12 m"])
    return specs


def build_document(parse: ParseResult, markups: dict[str, float], static_items: list[dict] | None = None,
                   now: dt.datetime | None = None, source_modified: str | None = None) -> tuple[dict, list[str]]:
    """Return (document, warnings). Raises BuildError when nothing usable was found."""
    warnings: list[str] = [n for n in parse.notes if not n.startswith("INFO")]
    items: dict[str, dict] = {}
    msps: dict[tuple, float] = {}  # (series, cap, choice, tier) -> msp, for derived prices
    entries: list[tuple[Entry, Any]] = []

    for block in parse.blocks:
        entry, why = catalog.classify(block)
        if entry is None:
            warnings.append(why or f"{block.where}: skipped")
            continue
        if entry.group not in markups:
            raise BuildError(f"No markup configured for product group '{entry.group}'")
        entries.append((entry, block))

    for entry, block in entries:
        markup = markups[entry.group]
        item = items.setdefault(entry.item_id, {
            "id": entry.item_id, "family": entry.family, "series": entry.series, "model": entry.model,
            "capacity": entry.capacity, "name": _item_name(entry), "specs": _specs(entry),
            "lift": _lift_config(entry), "choices": [], "addons": [], "priceOnRequest": False,
            "_sort": (entry.capacity, entry.meta.get("speed", 0), entry.meta.get("letter", "")),
        })
        price = list_price(block.msp, markup)
        if price is None:
            warnings.append(f"{block.where} {block.part_no}: MSP is missing or zero, product left out")
            continue
        msps[(entry.model, entry.capacity, entry.choice_id, entry.tier)] = block.msp
        choice = _choice(item, entry)
        if entry.tier is not None:
            choice.setdefault("tiers", {})[f"{entry.tier:g}"] = price
        else:
            choice["price"] = price
            if entry.group in PER_METRE_GROUPS and entry.choice_id != "bare":
                choice["includedLift"] = INCLUDED_LIFT_M
                extra = list_price(block.extra_msp, markup)
                if extra:
                    choice["extraPerM"] = extra

    _add_ech_all_operation(items, msps, markups, warnings)
    _add_ewrh_addons(items, entries, markups, warnings)

    for item in items.values():
        item["choices"] = [c for c in item["choices"] if c.get("price") or c.get("tiers")]
        item["choices"].sort(key=lambda c: CHOICE_ORDER.index(c["id"]) if c["id"] in CHOICE_ORDER else 99)
    items = {k: v for k, v in items.items() if v["choices"]}
    if not items:
        raise BuildError("No priced products were found in the FG tab")

    for extra in static_items or []:
        if extra["id"] not in items:
            items[extra["id"]] = {**extra, "choices": [], "addons": [], "lift": None, "priceOnRequest": True,
                                  "_sort": (extra.get("capacity", 0), 0, extra.get("name", ""))}

    families = []
    for fid, name, blurb, icon in FAMILIES:
        fam_items = sorted((i for i in items.values() if i["family"] == fid), key=lambda i: i["_sort"])
        for i in fam_items:
            i.pop("_sort", None)
        families.append({"id": fid, "name": name, "blurb": blurb, "icon": icon, "items": fam_items})

    now = now or dt.datetime.now(dt.timezone.utc)
    doc = {
        "schema": SCHEMA_VERSION,
        "updatedAt": now.isoformat(timespec="seconds"),
        "sourceModifiedAt": source_modified,
        "rules": RULES,
        "families": families,
        "warnings": warnings,
    }
    return doc, warnings


def _lift_config(e: Entry) -> dict | None:
    if e.group in PER_METRE_GROUPS:
        return {"mode": "per-metre", "included": INCLUDED_LIFT_M, "min": 1, "max": 30, "presets": LIFT_PRESETS}
    if e.group == "ewrh":
        return {"mode": "tiers", "tiers": [6, 9, 12], "max": 12}
    return None


def _choice(item: dict, e: Entry) -> dict:
    for c in item["choices"]:
        if c["id"] == e.choice_id:
            return c
    c = {"id": e.choice_id, "label": e.choice_label}
    item["choices"].append(c)
    return c


def _add_ech_all_operation(items: dict, msps: dict, markups: dict, warnings: list[str]) -> None:
    """ECH 'all operation electric' = fixed + (EWRH AOE - EWRH fixed at 6 m), as in the cost sheet's LP tab."""
    markup = markups.get("ech")
    for item in [i for i in items.values() if i["family"] == "electric-chain-hoist"]:
        cap = item["capacity"]
        ref = catalog.ECH_TROLLEY_REF.get(cap)
        fixed = msps.get((item["model"], cap, "fix", None))
        if not ref or fixed is None:
            continue
        aoe = msps.get((ref[0], ref[1], "aoe", 6.0))
        fix_ref = msps.get((ref[0], ref[1], "fix", 6.0))
        if aoe is None or fix_ref is None:
            warnings.append(f"{item['id']}: all-operation-electric price skipped (wire rope hoist reference missing)")
            continue
        base = next(c for c in item["choices"] if c["id"] == "fix")
        price = list_price(fixed + (aoe - fix_ref), markup)
        item["choices"].append({"id": "aoe", "label": "All operation electric", "price": price,
                                "includedLift": INCLUDED_LIFT_M, **({"extraPerM": base["extraPerM"]} if "extraPerM" in base else {})})


def _add_ewrh_addons(items: dict, entries: list, markups: dict, warnings: list[str]) -> None:
    markup = markups.get("ewrh")
    by_cap: dict[tuple, list[float]] = {}
    for entry, block in entries:
        if entry.group == "ewrh" and block.addon_msps:
            if len(block.addon_msps) == len(catalog.EWRH_ADDONS):
                by_cap[(entry.model, entry.capacity)] = block.addon_msps
            else:
                warnings.append(f"{block.where} {block.part_no}: expected {len(catalog.EWRH_ADDONS)} add-on rows, "
                                f"found {len(block.addon_msps)}; add-ons skipped")
    for item in items.values():
        values = by_cap.get((item["model"], item["capacity"]))
        if item["family"] != "wire-rope-hoist" or not values:
            continue
        for (aid, label, applies), msp in zip(catalog.EWRH_ADDONS, values):
            price = list_price(msp, markup)
            if price:
                item["addons"].append({"id": aid, "label": label, "price": price, "appliesTo": list(applies)})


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


def guard_against_previous(new: dict, prev: dict | None, today: str) -> tuple[list[str], list[dict]]:
    """Restore any price that jumped >25% or vanished. Return (hard warnings, change log entries)."""
    if not prev:
        return [], []
    hard: list[str] = []
    changes: list[dict] = []
    new_leaves = {k: (c, f) for k, c, f in _leaves(new)}
    new_ids = {i["id"] for fam in new["families"] for i in fam["items"]}
    names = {i["id"]: i["name"] for fam in prev["families"] for i in fam["items"]}
    for fam in prev["families"]:
        for item in fam["items"]:
            if item["id"] in new_ids or item.get("priceOnRequest"):
                continue
            target = next(f for f in new["families"] if f["id"] == fam["id"])
            target["items"].append(copy.deepcopy(item))
            hard.append(f"{item['name']}: missing from the sheet, previous price kept")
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
