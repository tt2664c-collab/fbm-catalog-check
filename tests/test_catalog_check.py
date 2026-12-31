import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from catalog_check import audit, valid_image_url


HEADER = "sku,title,price,currency,image_url\n"
ROOT = Path(__file__).resolve().parents[1]


class Checks(unittest.TestCase):
    def check(self, content):
        return audit(io.StringIO(content, newline=""))

    def test_clean_quoted_csv(self):
        report = self.check(HEADER + 'X,"Cup, clear",2.50,USD,https://example.com/1.jpg\n')
        self.assertEqual((report["rows"], report["flagged_rows"], report["issues"]), (1, 0, []))

    def test_all_sample_issues(self):
        with (ROOT / "examples/catalog.csv").open(newline="") as source:
            report = audit(source)
        self.assertEqual((report["rows"], report["flagged_rows"]), (4, 2))
        self.assertEqual([issue["code"] for issue in report["issues"]],
                         ["REQUIRED", "REQUIRED", "DUPLICATE_SKU", "BAD_PRICE",
                          "BAD_CURRENCY_FORMAT", "BAD_IMAGE_URL"])

    def test_duplicate_line_number_after_multiline_title(self):
        report = self.check(HEADER + '\nX,"two\nlines",2,USD,https://example.com/a\n'
                            'X,Cup,2,USD,https://example.com/a\n')
        self.assertEqual(report["issues"][0]["line"], 5)
        self.assertIn("line 3", report["issues"][0]["message"])

    def test_misaligned_rows(self):
        report = self.check(HEADER + "A,Example,10,USD\n")
        self.assertEqual(report["issues"][0]["code"], "COLUMN_COUNT")

    def test_missing_or_duplicate_headers(self):
        for header in ["sku,title\n", "sku,sku,price,currency,image_url\n", ""]:
            with self.subTest(header=header), self.assertRaises(ValueError):
                self.check(header)

    def test_invalid_urls(self):
        for url in ["https://", "http://[x]", "https://a.test:99999/a", "https://a.test/my image",
                    "https://name:password@example.com/image", "file:///private/image.jpg"]:
            with self.subTest(url=url):
                self.assertFalse(valid_image_url(url))

    def test_valid_ipv6_image_host(self):
        self.assertTrue(valid_image_url("https://[2001:db8::1]/image.png"))

    def test_cli_exit_codes_and_bom(self):
        command = [sys.executable, str(ROOT / "catalog_check.py")]
        result = subprocess.run(command + [str(ROOT / "examples/catalog.csv"), "--json"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(json.loads(result.stdout)["issues"]), 6)
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "test.csv"
            file.write_text(HEADER + "Y,Cup,3,USD,https://example.com/x\n", encoding="utf-8-sig")
            clean = subprocess.run(command + [str(file)], capture_output=True, text=True)
            self.assertEqual(clean.returncode, 0)
            file.write_text("sku,title\n", encoding="utf-8")
            bad = subprocess.run(command + [str(file)], capture_output=True, text=True)
            self.assertEqual(bad.returncode, 2)
            self.assertIn("Missing columns", bad.stderr)


    def test_listing_export_uses_original_headers(self):
        with (ROOT / "examples/listing-export.txt").open(newline="") as source:
            report = audit(source, profile="auto")
        self.assertEqual(report["schema"]["profile"], "listing-export")
        self.assertEqual(report["schema"]["unchecked_fields"], ["currency", "image_url"])
        self.assertEqual([i["code"] for i in report["issues"]], ["DUPLICATE_SKU", "BAD_PRICE"])
        self.assertEqual(report["rows"], 3)

    def test_chinese_headers_and_custom_mapping(self):
        text = "店内编号;商品名称;销售价格;币种;主图链接\n100;杯子;12.30;USD;https://example.com/a\n"
        report = audit(io.StringIO(text), overrides={"sku": "店内编号"})
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["schema"]["columns"]["sku"], "店内编号")

    def test_ambiguous_and_conflicting_mapping(self):
        with self.assertRaisesRegex(ValueError, "Multiple columns"):
            audit(io.StringIO("sku,seller-sku,price\nA,B,2\n"), profile="auto")
        with self.assertRaisesRegex(ValueError, "cannot map"):
            audit(io.StringIO("sku,price\nA,2\n"), profile="listing-export",
                  overrides={"title": "price"})

    def test_blank_required_listing_fields(self):
        report = audit(io.StringIO("seller-sku,price,item-name,image-url\nA,,,\n"), profile="auto")
        self.assertEqual([(i["field"], i["code"]) for i in report["issues"]], [("price", "REQUIRED")])

    def test_no_rows_is_not_a_pass(self):
        with self.assertRaisesRegex(ValueError, "No product rows"):
            self.check(HEADER)

    def test_utf16_schema_only_excludes_row_values(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "export.txt"
            path.write_text("seller-sku\tprice\nPRIVATE-ITEM\t0\n", encoding="utf-16")
            result = subprocess.run([sys.executable, str(ROOT / "catalog_check.py"),
                                     str(path), "--schema-only"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("PRIVATE-ITEM", result.stdout)
        self.assertEqual(json.loads(result.stdout)["columns"], {"sku": "seller-sku", "price": "price"})


if __name__ == "__main__":
    unittest.main()
