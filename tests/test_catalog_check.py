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
        self.assertEqual(report, {"rows": 1, "flagged_rows": 0, "issues": []})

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


if __name__ == "__main__":
    unittest.main()
