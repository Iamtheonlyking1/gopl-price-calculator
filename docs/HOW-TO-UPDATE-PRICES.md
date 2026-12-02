# How prices get onto the website

## Updating prices (2 minutes, anyone with access to the cost sheet)

1. Open the master **Cost Sheet** in Google Sheets.
2. **File → Make a copy**. Keep the name **Copy of Cost Sheet** and set **Folder** to **GOPL Price Source**.
3. Done. The website picks up the newest copy within 30 minutes.

To publish right now: GitHub repo → **Actions** → **Sync prices and publish site** → **Run workflow**.

Old copies can stay in the folder. The site always reads the newest one.

## What the website takes from the sheet

Only the **FG** tab. For every product block it reads the *Minimum Selling Price (MSP)* row, adds the list-price markup, and publishes the list price. MSP, part costs and markups are never published. The markups live in a private GitHub secret (`MARKUPS_JSON`).

The markup per product group is stored only in the private secret `MARKUPS_JSON` (keys: `cpb`, `trolley`, `worm`, `crab`, `hcw`, `hydraulic`, `ech`, `ewrh`, `ewm`; each a fraction such as `0.25`). Never put the real numbers in the repository, the docs or the tests: together with a published list price they reveal the MSP.

Note: the cost sheet's LP tab has no list markup for the crab winches (`crab`, `hcw`), so those two were set to the same value as the chain pulley blocks. Change them if that is wrong.

## Safety checks (why a price may not change)

- A price that moves **more than 25%** in one sync is held back at its old value, and the GitHub run fails so you get an email. Check the new number in the sheet, then run the workflow again after fixing it or tell the developer to raise the limit.
- A product that disappears from the sheet keeps its last price.
- The site's footer link **Data checks** lists anything the sync could not use (for example a block with a cut-off part number).

## New product types

Gantry cranes, shearleg tripods and hydraulic pallet trucks are listed as **Price on request** because the cost sheet has no costing for them yet. When you add their blocks to FG, the title format must be understood by `sync/catalog.py`. Ask the developer to add the rule (a few lines). A new capacity of an existing product needs nothing: it appears automatically.

## One-time setup (about 15 minutes)

1. **Google Cloud**: <https://console.cloud.google.com> → new project `gopl-prices` → *APIs & Services → Library* → enable **Google Drive API** and **Google Sheets API**.
2. *IAM & Admin → Service Accounts* → **Create** `price-sync` (no roles). Open it → **Keys → Add key → JSON** → a file downloads. Copy the service account's e-mail (ends with `.iam.gserviceaccount.com`).
3. **Google Drive**: create a folder **GOPL Price Source** → *Share* → add the service account e-mail as **Viewer** → put a **Copy of Cost Sheet** inside. Copy the folder ID (the last part of the folder's URL).
4. **GitHub** repo → *Settings → Secrets and variables → Actions → New repository secret*:
   - `GCP_SA_KEY`: the full contents of the JSON key file
   - `DRIVE_FOLDER_ID`: the folder ID
   - `MARKUPS_JSON`: the JSON from `sync/markups.local.json` on the developer's machine (already set if the developer ran `gh secret set`)
5. *Settings → Pages → Source* = **GitHub Actions**. Then run the workflow once.

Delete the downloaded JSON key file afterwards. The service account can only read what you shared with it.

## Quotes

Saved quotes live in each person's own browser. Use **Saved → Back up quotes** before changing phone or clearing browser data. Quote numbers (`GOPL/Q/2026-27/0001`) count per device, so two people on two phones can produce the same number. If that matters, give each salesperson a prefix.
