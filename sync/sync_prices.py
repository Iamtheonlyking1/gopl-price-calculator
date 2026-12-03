#!/usr/bin/env python3
"""Sync prices from the GOPL cost sheet into site/data/prices.json.

Sources (pick one):
  --xlsx PATH          a downloaded copy of the cost sheet (local runs, testing)
  --google             read the newest "Copy of Cost Sheet" in the Drive folder given
                       by DRIVE_FOLDER_ID, using the service account in GCP_SA_KEY

Price = the list price in the LP tab.

Exit code 1 means a human should look: a price jumped >25%, a product vanished,
or the sheet layout changed. In that case the previous prices are kept.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_prices
import temp_pricelist
from lp_parser import LayoutError, parse_lp

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
SHEET_NAME = "Copy of Cost Sheet"
PRICE_TAB = "LP"
CHANGES_KEEP = 300


def rows_from_xlsx(path: str) -> tuple[list[list], str | None]:
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    return [list(r) for r in wb[PRICE_TAB].iter_rows(values_only=True)], None


def rows_from_google() -> tuple[list[list], str | None]:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    info = json.loads(os.environ["GCP_SA_KEY"])
    folder = os.environ["DRIVE_FOLDER_ID"]
    creds = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/drive.readonly",
                      "https://www.googleapis.com/auth/spreadsheets.readonly"])
    drive = build("drive", "v3", credentials=creds, cache_discovery=False)
    sheets = build("sheets", "v4", credentials=creds, cache_discovery=False)
    found = drive.files().list(
        q=f"'{folder}' in parents and name contains '{SHEET_NAME}' and trashed = false "
          "and mimeType = 'application/vnd.google-apps.spreadsheet'",
        orderBy="modifiedTime desc", pageSize=5, fields="files(id,name,modifiedTime)",
        supportsAllDrives=True, includeItemsFromAllDrives=True).execute()["files"]
    if not found:
        sys.exit(f"No spreadsheet named '{SHEET_NAME}' found in the Drive folder (is it shared with the service account?)")
    newest = found[0]
    tabs = [s["properties"]["title"] for s in sheets.spreadsheets().get(
        spreadsheetId=newest["id"], fields="sheets.properties.title").execute()["sheets"]]
    if PRICE_TAB not in tabs:
        sys.exit(f"The newest copy has no '{PRICE_TAB}' tab (tabs: {tabs})")
    values = sheets.spreadsheets().values().get(
        spreadsheetId=newest["id"], range=PRICE_TAB, valueRenderOption="UNFORMATTED_VALUE").execute().get("values", [])
    return values, newest["modifiedTime"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--xlsx")
    src.add_argument("--google", action="store_true")
    src.add_argument("--pricelist", action="store_true", help="the temporary printed price list (temp_pricelist.py)")
    ap.add_argument("--out", default=str(DATA))
    ap.add_argument("--reset", action="store_true",
                    help="accept every price as-is and clear the change log (use only after the pricing rules changed)")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads(Path(__file__).with_name("source.json").read_text())["source"]
    discontinued = frozenset(json.loads(Path(__file__).with_name("discontinued.json").read_text())["items"])
    if args.pricelist:
        return publish(out, temp_pricelist.build(discontinued), discontinued, args.reset)
    if args.google and source != "google":
        print(f"Google Sheet sync is paused while sync/source.json says '{source}'. Nothing changed.")
        return 0
    rows, modified = rows_from_google() if args.google else rows_from_xlsx(args.xlsx)
    static = json.loads((Path(__file__).with_name("static_unpriced.json")).read_text())

    try:
        parse = parse_lp(rows)
        parts = json.loads(Path(__file__).with_name("part_numbers.json").read_text())["parts"]
        doc, warnings = build_prices.build_document(parse, static, discontinued, source_modified=modified, parts=parts)
    except (build_prices.BuildError, LayoutError) as exc:
        print(f"SYNC FAILED: {exc}", file=sys.stderr)
        return 1

    return publish(out, doc, discontinued, args.reset)


def publish(out: Path, doc: dict, discontinued: frozenset, reset: bool) -> int:
    """Apply the safety net against the published prices, then write prices.json and changes.json."""
    warnings = doc["warnings"]
    prices_path, changes_path = out / "prices.json", out / "changes.json"
    prev = None if reset or not prices_path.exists() else json.loads(prices_path.read_text())
    today = dt.date.today().isoformat()
    hard, changes = build_prices.guard_against_previous(doc, prev, today, discontinued)
    doc["warnings"] = warnings + [f"REVIEW: {h}" for h in hard]

    if prev and _same_prices(prev, doc):
        print("No price changes.")
        return 1 if hard else 0
    build_prices.write_json(str(prices_path), doc)
    old_changes = [] if reset or not changes_path.exists() else json.loads(changes_path.read_text())
    build_prices.write_json(str(changes_path), (changes + old_changes)[:CHANGES_KEEP])

    n_items = sum(len(f["items"]) for f in doc["families"])
    print(f"Wrote {n_items} products, {len(changes)} price changes, {len(warnings)} notes, {len(hard)} held for review.")
    for h in hard:
        print(f"REVIEW: {h}", file=sys.stderr)
    return 1 if hard else 0


def _same_prices(a: dict, b: dict) -> bool:
    strip = lambda d: {k: v for k, v in d.items() if k not in ("updatedAt", "sourceModifiedAt")}
    return strip(a) == strip(b)


if __name__ == "__main__":
    sys.exit(main())
