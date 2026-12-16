import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CMD = [sys.executable, str(ROOT / "catalog_diff.py")]


class DiffCLI(unittest.TestCase):
    def run_demo(self, *options):
        return subprocess.run(CMD + [str(ROOT / "examples/before.txt"),
                                     str(ROOT / "examples/after.txt"), *options],
                              text=True, capture_output=True)

    def compare(self, old, new, *options):
        with tempfile.TemporaryDirectory() as td:
            before, after = (Path(td) / name for name in ("old.txt", "new.txt"))
            before.write_text(old, encoding="utf-8-sig")
            after.write_text(new, encoding="utf-16")
            return subprocess.run(CMD + [str(before), str(after), *options],
                                  text=True, capture_output=True)

    def test_demo(self):
        r = self.run_demo("--json")
        self.assertEqual(r.returncode, 1, r.stderr)
        report = json.loads(r.stdout)
        self.assertEqual(report["summary"]["matched_skus"], 3)
        self.assertEqual(report["summary"]["review_alerts"], 2)
        self.assertEqual(report["summary"]["uncompared_shared_skus"], {"price": 0, "quantity": 1})
        self.assertEqual([e["code"] for e in report["events"]],
                         ["PRICE_CHANGED", "QUANTITY_CHANGED", "ONLY_IN_OLD", "ONLY_IN_NEW"])
        self.assertEqual(report["events"][0]["percent_change"], "-35.02")

    def test_safe_summary(self):
        r = self.run_demo("--summary-only")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertNotIn("DEMO", r.stdout)
        self.assertNotIn("12.99", r.stdout)
        self.assertEqual(json.loads(r.stdout)["changed_skus"], 4)

    def test_no_numeric_difference_and_missing_values(self):
        r = self.compare("sku\tprice\tquantity\n001\t2.50\t\n005\t\t2\n",
                         "SKU\tprice\tquantity\n005\t3\t2\n001\t2.5\t0\n", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual(data["events"], [])
        self.assertEqual(data["summary"]["uncompared_shared_skus"], {"price": 1, "quantity": 1})

    def test_threshold_and_padded_sku(self):
        old = "sku,price,quantity\n001,25.00,0\n1,10,9\n"
        new = "sku,price,quantity\n1,10.00,8\n001,20.00,0\n"
        low = self.compare(old, new, "--price-alert-pct", "20", "--json")
        high = self.compare(old, new, "--price-alert-pct", "20.0001")
        self.assertEqual(low.returncode, 1, low.stderr)
        self.assertEqual(high.returncode, 0, high.stderr)
        self.assertEqual([i["sku"] for i in json.loads(low.stdout)["events"]], ["001", "1"])

    def test_no_shared_skus_is_not_a_full_catalog_deletion(self):
        r = self.compare("sku,price,quantity\nTEST-A,25,2\n",
                         "sku,price,quantity\nTEST-B,25,2\n", "--summary-only")
        self.assertEqual(r.returncode, 2)
        self.assertIn("No shared SKUs", r.stderr)
        self.assertFalse(r.stdout)

    def test_bad_inputs_do_not_produce_a_misleading_diff(self):
        base = "sku,price,quantity,currency\nA,25,2,USD\n"
        for other in ["sku,price\nA,25\n", "sku,price,quantity\n",
                      "sku,price,quantity\nA,25,2\nA,26,3\n",
                      "sku,price,quantity\nA,25,2.1\n",
                      "sku,price,quantity\nA,25\n",
                      "sku,price,quantity\nA,0,2\n",
                      "sku,price,quantity,currency\nA,25,2,EUR\n"]:
            with self.subTest(other=other):
                r = self.compare(base, other)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertFalse(r.stdout)

    def test_zero_threshold_rejected(self):
        self.assertEqual(self.run_demo("--price-alert-pct", "0").returncode, 2)
