"""Offline validation for a seller's product staging CSV."""
import argparse
import csv
import json
import re
import sys
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

REQUIRED = ("sku", "title", "price", "currency", "image_url")
PRICE = re.compile(r"[0-9]+(?:\.[0-9]+)?")


def valid_image_url(url):
    if not url or any(c.isspace() or ord(c) < 32 for c in url) or "\\" in url:
        return False
    try:
        parsed = urlsplit(url)
        _ = parsed.port
        return (parsed.scheme in {"http", "https"} and bool(parsed.hostname)
                and parsed.username is None and parsed.password is None)
    except ValueError:
        return False


def audit(source):
    reader = csv.reader(source, strict=True)
    header = [cell.strip().lower() for cell in next(reader, [])]
    if not header:
        raise ValueError("Missing CSV header.")
    if "" in header or len(header) != len(set(header)):
        raise ValueError("Header has blank or duplicated column names.")
    missing = [name for name in REQUIRED if name not in header]
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing))
    index = {name: header.index(name) for name in REQUIRED}
    issues, seen = [], {}
    rows = 0
    while True:
        line = reader.line_num + 1
        row = next(reader, None)
        if row is None:
            break
        if not row:
            continue
        rows += 1
        sku = row[index["sku"]].strip() if len(row) > index["sku"] else ""

        def flag(field, code, message):
            issues.append(dict(line=line, sku=sku, field=field, code=code, message=message))

        if len(row) != len(header):
            flag("", "COLUMN_COUNT", f"Expected {len(header)} cells; found {len(row)}.")
            continue
        cells = {key: row[i].strip() for key, i in index.items()}
        for key, value in cells.items():
            if not value:
                flag(key, "REQUIRED", "Fill in this field before importing.")
        if sku:
            if sku in seen:
                flag("sku", "DUPLICATE_SKU", f"Matches the SKU on line {seen[sku]}.")
            else:
                seen[sku] = line
        if cells["price"] and (not PRICE.fullmatch(cells["price"]) or Decimal(cells["price"]) <= 0):
            flag("price", "BAD_PRICE", "Use a positive number, without a symbol or thousands separator.")
        if cells["currency"] and not re.fullmatch(r"[A-Z]{3}", cells["currency"]):
            flag("currency", "BAD_CURRENCY_FORMAT", "Use three uppercase letters, for example USD.")
        if cells["image_url"] and not valid_image_url(cells["image_url"]):
            flag("image_url", "BAD_IMAGE_URL", "Use a full http(s) URL without embedded credentials.")
    return {"rows": rows, "flagged_rows": len({i["line"] for i in issues}), "issues": issues}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path, help="UTF-8 CSV with a header")
    parser.add_argument("--json", action="store_true", help="Write the report as JSON to stdout")
    args = parser.parse_args(argv)
    try:
        with args.csv_file.open(encoding="utf-8-sig", newline="") as source:
            report = audit(source)
    except (OSError, UnicodeError, csv.Error, ValueError, ArithmeticError) as err:
        print(f"Input error: {err}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"Checked {report['rows']} row(s); {len(report['issues'])} issue(s) on "
              f"{report['flagged_rows']} row(s).")
        for item in report["issues"]:
            print(f"Line {item['line']} | SKU {item['sku']!r} | "
                  f"{item['field'] or 'row'} | {item['message']}")
    return int(bool(report["issues"]))


if __name__ == "__main__":
    sys.exit(main())
