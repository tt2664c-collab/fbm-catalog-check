"""Reproduce localized header patterns with fictional data, not published seller rows."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
HEADERS = ["商品名称", "商品编码", "卖家 SKU", "价格", "数量", "不适用项目",
           "不适用项目", "商品编码", "配送渠道", "状态"]


class LocalizedReports(unittest.TestCase):
    def write(self, path, header, rows):
        with path.open("w", encoding="utf-8-sig", newline="") as dest:
            writer = csv.writer(dest, delimiter="\t")
            writer.writerow(header)
            writer.writerows(rows)

    def run_cli(self, cli, *args):
        return subprocess.run([sys.executable, str(ROOT / cli), *map(str, args)],
                              text=True, capture_output=True)

    def test_localized_unused_duplicate_columns_and_blank_quantity(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = Path(tmp) / "before.txt"
            new = Path(tmp) / "after.txt"
            self.write(old, HEADERS, [
                ["示例一", "DEMO", "TEST-A", "20", "", "", "", "DEMO", "DEMO-AF", "示例"],
                ["示例二", "DEMO", "TEST-B", "10", "7", "", "", "DEMO", "DEMO-MF", "示例"],
            ])
            self.write(new, HEADERS, [
                ["示例一", "DEMO", "TEST-A", "18", "2", "", "", "DEMO", "DEMO-AF", "示例"],
                ["示例二", "DEMO", "TEST-B", "10", "0", "", "", "DEMO", "DEMO-MF", "示例"],
            ])
            check = self.run_cli("catalog_check.py", old, "--json")
            self.assertEqual(check.returncode, 0, check.stderr)
            result = json.loads(check.stdout)
            self.assertEqual(result["schema"]["profile"], "listing-export")
            self.assertEqual(result["schema"]["columns"]["quantity"], "数量")
            self.assertEqual(result["issues"], [])
            diff = self.run_cli("catalog_diff.py", old, new, "--summary-only")
            self.assertEqual(diff.returncode, 1, diff.stderr)
            result = json.loads(diff.stdout)
            self.assertEqual(result["review_alerts"], 1)
            self.assertEqual(result["uncompared_shared_skus"]["quantity"], 1)
            self.assertEqual(result["event_counts"], {"PRICE_CHANGED": 1, "QUANTITY_CHANGED": 1})

    def test_duplicate_mapped_column_is_never_silently_selected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.txt"
            self.write(path, ["卖家 SKU", "价格", "数量", "数量"], [["TEST-A", "20", "5", "0"]])
            r = self.run_cli("catalog_check.py", path, "--schema-only")
            self.assertEqual(r.returncode, 2)
            self.assertIn("Multiple columns for quantity", r.stderr)
            self.write(path, HEADERS, [["示例", "", "TEST-A", "20", "", "", "", "", "", ""]])
            r = self.run_cli("catalog_check.py", path, "--column", "title=不适用项目")
            self.assertEqual(r.returncode, 2)
            self.assertIn("Multiple columns for title", r.stderr)
