# How prices get onto the website

> **Right now the site uses a temporary printed price list** (W.E.F. 26.11.2026, typed into `sync/temp_pricelist.py`).
> The Google Sheet sync is paused, not removed. To go back to the Google Sheet: finish the one-time setup below,
> change `"source"` in `sync/source.json` to `"google"`, push, then run the workflow once with **reset** ticked.

## Updating prices (2 minutes, anyone with access to the cost sheet)

1. Open the master **Cost Sheet** in Google Sheets.
2. **File → Make a copy**. Keep the name **Copy of Cost Sheet** and set **Folder** to **GOPL Price Source**.
3. Done. The website picks up the newest copy within 30 minutes.

To publish right now: GitHub repo → **Actions** → **Sync prices and publish site** → **Run workflow**.

Old copies can stay in the folder. The site always reads the newest one.

## What the website takes from the sheet

Only the **LP** (list price) tab. The site shows each list price rounded to the rupee.

- A type with no extra/metre price of its own uses the standard extra/metre price of the same machine.
- Wire rope hoists longer than 12 m cost the 12 m price plus the extra/metre price.
- A product with no list price in LP shows **Price on request**.
- Keep the table headers and columns where they are. If a column moves, the sync stops with an error instead of publishing wrong numbers.

## Safety checks (why a price may not change)

- A price that moves **more than 25%** in one sync is held back at its old value, and the GitHub run fails so you get an email. Check the new number in the sheet, then run the workflow again after fixing it or tell the developer to raise the limit.
- A product that disappears from the sheet keeps its last price.
- The site's footer link **Data checks** lists anything the sync could not use (for example a row marked 'No Price list').

## New products

Add the row to the matching table in LP, using the same style of model label (for example `RB2`, `GBT5`, `MC1/1TON`, `M2/3TON` with `6 MTR`, or an electric winch part number). A new kind of table needs a few lines in `sync/lp_parser.py`. To stop selling a model, add its id to `sync/discontinued.json`.

## One-time setup (about 15 minutes)

1. **Google Cloud**: <https://console.cloud.google.com> → new project `gopl-prices` → *APIs & Services → Library* → enable **Google Drive API** and **Google Sheets API**.
2. *IAM & Admin → Service Accounts* → **Create** `price-sync` (no roles). Open it → **Keys → Add key → JSON** → a file downloads. Copy the service account's e-mail (ends with `.iam.gserviceaccount.com`).
3. **Google Drive**: create a folder **GOPL Price Source** → *Share* → add the service account e-mail as **Viewer** → put a **Copy of Cost Sheet** inside. Copy the folder ID (the last part of the folder's URL).
4. **GitHub** repo → *Settings → Secrets and variables → Actions → New repository secret*:
   - `GCP_SA_KEY`: the full contents of the JSON key file
   - `DRIVE_FOLDER_ID`: the folder ID
5. *Settings → Pages → Source* = **GitHub Actions**. Then run the workflow once.

Delete the downloaded JSON key file afterwards. The service account can only read what you shared with it.

## Quotes

Saved quotes live in each person's own browser. Use **Saved → Back up quotes** before changing phone or clearing browser data. Quote numbers (`GOPL/Q/2026-27/0001`) count per device, so two people on two phones can produce the same number. If that matters, give each salesperson a prefix.
