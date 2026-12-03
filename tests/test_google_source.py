"""The Google Drive reader is tested with fake API clients (no network, no credentials)."""
import json
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "sync"))


class FakeRequest:
    def __init__(self, payload):
        self.payload = payload

    def execute(self):
        return self.payload


def install_fakes(files, tabs, values):
    calls = {}

    class Files:
        def list(self, **kw):
            calls["drive_query"] = kw["q"]
            calls["order"] = kw["orderBy"]
            return FakeRequest({"files": files})

    class Values:
        def get(self, **kw):
            calls["values"] = kw
            return FakeRequest({"values": values})

    class Spreadsheets:
        def get(self, **kw):
            calls["sheet_id"] = kw["spreadsheetId"]
            return FakeRequest({"sheets": [{"properties": {"title": t}} for t in tabs]})

        def values(self):
            return Values()

    class Drive:
        def files(self):
            return Files()

    class Sheets:
        def spreadsheets(self):
            return Spreadsheets()

    def build(name, version, **kw):
        return Drive() if name == "drive" else Sheets()

    creds = types.SimpleNamespace(Credentials=types.SimpleNamespace(from_service_account_info=lambda info, scopes: ("creds", scopes)))
    mods = {
        "google": types.ModuleType("google"), "google.oauth2": types.ModuleType("google.oauth2"),
        "google.oauth2.service_account": creds, "googleapiclient": types.ModuleType("googleapiclient"),
        "googleapiclient.discovery": types.SimpleNamespace(build=build),
    }
    mods["google.oauth2"].service_account = creds
    return mods, calls


class GoogleSourceTests(unittest.TestCase):
    ENV = {"GCP_SA_KEY": json.dumps({"client_email": "bot@x.iam"}), "DRIVE_FOLDER_ID": "FOLDER123"}

    def run_source(self, files, tabs, values=None):
        import importlib
        mods, calls = install_fakes(files, tabs, values or [["a"]])
        with mock.patch.dict(sys.modules, mods), mock.patch.dict(os.environ, self.ENV):
            import sync_prices
            importlib.reload(sync_prices)
            return sync_prices.rows_from_google(), calls

    def test_reads_lp_tab_of_newest_copy_in_the_folder(self):
        files = [{"id": "NEWEST", "name": "Copy of Cost Sheet ", "modifiedTime": "2026-12-02T10:00:00Z"}]
        (rows, modified), calls = self.run_source(files, ["Child Parts", "FG", "LP"], [["x", 1]])
        self.assertEqual(rows, [["x", 1]])
        self.assertEqual(modified, "2026-12-02T10:00:00Z")
        self.assertEqual(calls["sheet_id"], "NEWEST")
        self.assertIn("'FOLDER123' in parents", calls["drive_query"])
        self.assertEqual(calls["order"], "modifiedTime desc")
        self.assertEqual(calls["values"]["range"], "LP")
        self.assertEqual(calls["values"]["valueRenderOption"], "UNFORMATTED_VALUE")

    def test_no_copy_in_folder_is_a_clear_error(self):
        with self.assertRaises(SystemExit) as cm:
            self.run_source([], ["LP"])
        self.assertIn("shared with the service account", str(cm.exception))

    def test_copy_without_lp_tab_is_a_clear_error(self):
        files = [{"id": "X", "name": "Copy of Cost Sheet", "modifiedTime": "t"}]
        with self.assertRaises(SystemExit) as cm:
            self.run_source(files, ["Sheet1"])
        self.assertIn("no 'LP' tab", str(cm.exception))

    def test_read_only_scopes_only(self):
        files = [{"id": "X", "name": "Copy of Cost Sheet", "modifiedTime": "t"}]
        import importlib
        mods, _ = install_fakes(files, ["LP"], [["a"]])
        seen = {}
        mods["google.oauth2.service_account"].Credentials.from_service_account_info = lambda info, scopes: seen.setdefault("scopes", scopes)
        with mock.patch.dict(sys.modules, mods), mock.patch.dict(os.environ, self.ENV):
            import sync_prices
            importlib.reload(sync_prices)
            sync_prices.rows_from_google()
        self.assertTrue(all(s.endswith(".readonly") for s in seen["scopes"]))


if __name__ == "__main__":
    unittest.main()
