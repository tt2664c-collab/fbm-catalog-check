"""CLI tests using Amazon's published fields and entirely fictional records."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
# https://developer-docs.amazon.com/sp-api/docs/report-type-values-inventory
B2B_FIELDS = ["Business Price", "Quantity Price Type"]
B2B_FIELDS += [name for i in range(1, 6)
               for name in (f"Quantity Lower Bound {i}", f"Quantity Price {i}")]
B2B_FIELDS += ["Progressive Price Type"]
B2B_FIELDS += [name for i in range(1, 4)
               for name in (f"Progressive Lower Bound {i}", f"Progressive Price {i}")]
INVENTORY = "sku asin price quantity".split() + B2B_FIELDS
LITE = "seller-sku quantity price product-id".split() + B2B_FIELDS
ALL = ("item-name item-description listing-id seller-sku price quantity open-date image-url "
       "item-is-marketplace product-id-type zshop-shipping-fee item-note item-condition "
       "zshop-category1 zshop-browse-path zshop-storefront-feature asin1 asin2 asin3 "
       "will-ship-internationally expedited-shipping zshop-boldface product-id "
       "bid-for-featured-placement add-delete pending-quantity fulfillment-channel "
       "merchant-shipping-group status").split()


class AmazonReportCLI(unittest.TestCase):
    def invoke(self, header, rows, *args):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "report.txt"
            with file.open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, header, delimiter="\t")
                writer.writeheader()
                writer.writerows(rows)
            return subprocess.run([sys.executable, str(ROOT / "catalog_check.py"), str(file), *args],
                                  capture_output=True, text=True)

    def test_all_three_documented_shapes_in_default_mode(self):
        for header in INVENTORY, LITE, ALL:
            with self.subTest(header=header[0]):
                sku = "sku" if "sku" in header else "seller-sku"
                rows = [{sku: "TEST-A", "price": "9.50", "quantity": "0"},
                        {sku: "TEST-A", "price": "9.50", "quantity": "-1"},
                        {sku: "TEST-B", "price": "-2", "quantity": ""},
                        {sku: "TEST-C", "price": "8", "quantity": "1.5"}]
                result = self.invoke(header, rows, "--json")
                self.assertEqual(result.returncode, 1, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["schema"]["profile"], "listing-export")
                self.assertEqual(report["rows"], 4)
                self.assertEqual(report["flagged_rows"], 3)
                self.assertEqual([i["code"] for i in report["issues"]],
                                 ["DUPLICATE_SKU", "BAD_QUANTITY", "BAD_PRICE", "BAD_QUANTITY"])

    def test_counts_only_omits_sku_and_input_values(self):
        r = self.invoke(INVENTORY, [{"sku": "PRIVATE-SKU", "price": "-987.61", "quantity": "0"}],
                        "--summary-only")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertNotIn("PRIVATE-SKU", r.stdout)
        self.assertNotIn("-987.61", r.stdout)
        self.assertEqual(json.loads(r.stdout), {
            "rows": 1, "flagged_rows": 1,
            "issue_counts": {"BAD_PRICE": 1},
            "unchecked_fields": ["title", "currency", "image_url"],
        })

    def test_tab_staging_with_asin_and_quantity_stays_strict(self):
        header = "sku asin price quantity title currency image_url".split()
        r = self.invoke(header, [{"sku": "TEST-A", "price": "10", "quantity": "3"}], "--json")
        self.assertEqual(r.returncode, 1, r.stderr)
        report = json.loads(r.stdout)
        self.assertEqual(report["schema"]["profile"], "staging")
        self.assertEqual([issue["field"] for issue in report["issues"]],
                         ["title", "currency", "image_url"])
