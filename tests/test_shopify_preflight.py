import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
COMMAND = [sys.executable, str(ROOT / "shopify_preflight.py")]
HEADER = ["Handle", "Option1 Value", "SKU", "Location", "Bin name", "On hand (current)", "On hand (new)"]


class ShopifyCLI(unittest.TestCase):
    def run_case(self, rows, *options, header=HEADER):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "inventory.csv"
            with file.open("w", encoding="utf-8-sig", newline="") as out:
                csv.writer(out).writerows([header, *rows])
            return subprocess.run(COMMAND + [str(file), *options], capture_output=True, text=True)

    def test_demo_counts_and_public_report(self):
        r = subprocess.run(COMMAND + [str(ROOT / "examples/shopify-planned.csv"), "--fresh-export",
                           str(ROOT / "examples/shopify-fresh.csv"), "--only-location", "East",
                           "--summary-only"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stderr)
        result = json.loads(r.stdout)
        self.assertEqual(result["rows"], 4)
        self.assertEqual(result["new_quantity_rows"], 3)
        self.assertNotIn("demo-cup", r.stdout)
        self.assertNotIn("East", r.stdout)
        self.assertEqual(result["issue_counts"], {
            "CURRENT_DIFFERS_FROM_REFERENCE": 1, "MISSING_CURRENT": 1,
            "OUTSIDE_SELECTED_LOCATION": 1, "STOCK_TO_ZERO": 1})

    def test_same_sku_across_variants_locations_and_bins(self):
        r = self.run_case([
            ["cup", "Blue", "SKU-1", "East", "B-1", "4", "5"],
            ["cup", "Blue", "SKU-1", "West", "B-1", "4", "5"],
            ["cup", "Blue", "SKU-1", "East", "B-2", "4", "5"],
            ["cup", "Red", "", "East", "B-1", "4", "5"]], "--summary-only")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["proposed_changes"], 4)

    def test_duplicate_target_even_with_different_sku_and_location_case(self):
        r = self.run_case([["cup", "Blue", "SKU-1", "East", "", "4", "5"],
                           ["cup", "Blue", "SKU-2", "east", "", "4", "6"]], "--json")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(json.loads(r.stdout)["summary"]["issue_counts"], {"DUPLICATE_TARGET": 2})

    def test_signed_integers_allowed_and_transition_to_not_stocked_reviewed(self):
        r = self.run_case([["cup", "Blue", "", "East", "", "-3", "-2"],
                           ["cup", "Red", "", "East", "", "1", "Not stocked"]], "--summary-only")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(json.loads(r.stdout)["issue_counts"], {"UNSTOCK_LOCATION": 1})

    def test_blank_is_not_zero_and_gives_batch_level_warning(self):
        r = self.run_case([["cup", "Blue", "", "East", "", "0", ""]], "--summary-only")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(json.loads(r.stdout)["issue_counts"], {"NO_NEW_QUANTITIES": 1})

    def test_wrong_template_and_fraction_fail(self):
        other = self.run_case([["cup", "3"]], header=["Handle", "East"])
        self.assertEqual(other.returncode, 2)
        self.assertIn("All states", other.stderr)
        fraction = self.run_case([["cup", "Blue", "", "East", "", "0", "1.5"]], "--summary-only")
        self.assertEqual(fraction.returncode, 2)
        self.assertEqual(json.loads(fraction.stdout)["issue_counts"], {"INVALID_QUANTITY": 1})

    def test_edited_reference_and_unknown_target(self):
        r = self.run_case([["not-in-reference", "Blue", "", "East", "", "5", "6"]],
                          "--fresh-export", str(ROOT / "examples/shopify-fresh.csv"), "--summary-only")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(json.loads(r.stdout)["issue_counts"], {"TARGET_NOT_IN_REFERENCE": 1})
        r = self.run_case([["cup", "Blue", "", "East", "", "5", "6"]],
                          "--fresh-export", str(ROOT / "examples/shopify-planned.csv"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("fresh, unedited export", r.stderr)
