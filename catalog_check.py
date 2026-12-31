"""Offline validation for a seller's product staging CSV."""
import argparse
import csv
from ipaddress import IPv6Address
import json
import re
import sys
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

STAGING_REQUIRED = ("sku", "title", "price", "currency", "image_url")
FIELDS = STAGING_REQUIRED + ("quantity",)
LISTING_REQUIRED = ("sku", "price")
ALIASES = {
    "quantity": ("quantity", "available quantity", "库存", "可售数量", "数量"),
    "sku": ("sku", "seller sku", "merchant sku", "卖家sku", "卖家 sku", "商品sku", "商品 sku"),
    "title": ("title", "item name", "product name", "商品名称", "商品标题", "标题"),
    "price": ("price", "listing price", "价格", "售价", "销售价格"),
    "currency": ("currency", "currency code", "币种", "货币"),
    "image_url": ("image url", "main image url", "图片链接", "主图链接", "图片地址"),
}
PRICE = re.compile(r"[0-9]+(?:\.[0-9]+)?")


def valid_image_url(url):
    if not url or any(c.isspace() or ord(c) < 32 for c in url) or "\\" in url:
        return False
    try:
        parsed = urlsplit(url)
        _ = parsed.port
        if parsed.netloc.startswith("["):
            IPv6Address(parsed.hostname or "")
        return (parsed.scheme in {"http", "https"} and bool(parsed.hostname)
                and parsed.username is None and parsed.password is None)
    except ValueError:
        return False


def normalize(name):
    return re.sub(r"[\s_-]+", " ", name.strip().casefold())


def mappings(values):
    pairs = {}
    for value in values:
        key, sep, header = value.partition("=")
        if not sep or key not in FIELDS or not header.strip() or key in pairs:
            raise ValueError("--column needs a unique FIELD=HEADER, for example sku=Custom SKU.")
        pairs[key] = header
    return pairs


def prepare(source, profile, overrides, delimiter):
    first = source.readline()
    source.seek(0)
    if delimiter is None:
        # Count CSV fields rather than literal punctuation, which may be quoted.
        choices = []
        for candidate in (",", "\t", ";"):
            try:
                count = len(next(csv.reader([first], delimiter=candidate, strict=True), []))
            except csv.Error:
                count = 0
            choices.append((count, candidate))
        delimiter = max(choices, key=lambda choice: choice[0])[1]
    reader = csv.reader(source, delimiter=delimiter, strict=True)
    raw_header = next(reader, [])
    header = [normalize(name) for name in raw_header]
    if not header:
        raise ValueError("Missing header.")
    if "" in header:
        raise ValueError("Header has blank column names.")
    if profile == "auto":
        has_staging = all(set(header).intersection(ALIASES[field]) for field in STAGING_REQUIRED)
        is_amazon_inventory = (delimiter == "\t" and
                               {"sku", "asin", "price", "quantity"}.issubset(header))
        is_localized_amazon = (delimiter == "\t" and
                               {"卖家 sku", "价格", "数量"}.issubset(header))
        profile = ("listing-export" if "seller sku" in header or
                   ((is_amazon_inventory or is_localized_amazon) and not has_staging)
                   else "staging")
    # Localized Amazon exports may repeat unmapped placeholders. A duplicate
    # source for any field the tool actually reads still fails in the mapping below.
    if profile == "staging" and len(header) != len(set(header)):
        raise ValueError("Staging header has duplicated column names.")
    required = STAGING_REQUIRED if profile == "staging" else LISTING_REQUIRED
    index = {}
    for name in FIELDS:
        aliases = (normalize(overrides[name]),) if name in overrides else ALIASES[name]
        hits = [i for i, label in enumerate(header) if label in aliases]
        if len(hits) > 1:
            raise ValueError(f"Multiple columns for {name}; use --column {name}=HEADER.")
        if hits:
            index[name] = hits[0]
        elif name in overrides:
            raise ValueError(f"Mapped header not found for {name}: {overrides[name]!r}.")
    if len(set(index.values())) != len(index):
        raise ValueError("One source column cannot map to multiple fields.")
    missing = [name for name in required if name not in index]
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing))
    return reader, raw_header, index, required, profile, delimiter


def audit(source, profile="staging", overrides=None, delimiter=None, schema_only=False):
    reader, header, index, required, profile, delimiter = prepare(
        source, profile, overrides or {}, delimiter
    )
    schema = {
        "profile": profile,
        "delimiter": {",": "comma", "\t": "tab", ";": "semicolon"}[delimiter],
        "columns": {key: header[i] for key, i in index.items()},
        "unchecked_fields": [key for key in FIELDS if key not in index],
    }
    if schema_only:
        return schema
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
            if key in required and not value:
                flag(key, "REQUIRED", "Fill in this field before importing.")
        if sku:
            if sku in seen:
                flag("sku", "DUPLICATE_SKU", f"Matches the SKU on line {seen[sku]}.")
            else:
                seen[sku] = line
        if cells["price"] and (not PRICE.fullmatch(cells["price"]) or Decimal(cells["price"]) <= 0):
            flag("price", "BAD_PRICE", "Use a positive number, without a symbol or thousands separator.")
        if cells.get("quantity") and not re.fullmatch(r"[0-9]+", cells["quantity"]):
            flag("quantity", "BAD_QUANTITY", "Use a whole number of zero or more; verify the source quantity.")
        if cells.get("currency") and not re.fullmatch(r"[A-Z]{3}", cells["currency"]):
            flag("currency", "BAD_CURRENCY_FORMAT", "Use three uppercase letters, for example USD.")
        if cells.get("image_url") and not valid_image_url(cells["image_url"]):
            flag("image_url", "BAD_IMAGE_URL", "Use a full http(s) URL without embedded credentials.")
    if not rows:
        raise ValueError("No product rows found.")
    return {"rows": rows, "flagged_rows": len({i["line"] for i in issues}),
            "issues": issues, "schema": schema}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", type=Path, help="Delimited text export: CSV, TSV or TXT")
    parser.add_argument("--profile", choices=("auto", "staging", "listing-export"), default="auto")
    parser.add_argument("--column", action="append", default=[], metavar="FIELD=HEADER")
    parser.add_argument("--delimiter", choices=("auto", "comma", "tab", "semicolon"), default="auto")
    parser.add_argument("--encoding", choices=("auto", "utf-8-sig", "utf-16", "gb18030"), default="auto")
    parser.add_argument("--schema-only", action="store_true", help="Print only mapping; do not inspect rows")
    parser.add_argument("--summary-only", action="store_true", help="Output JSON counts, without SKU or row values")
    parser.add_argument("--json", action="store_true", help="Write the full report as JSON")
    args = parser.parse_args(argv)
    if args.schema_only and args.summary_only:
        parser.error("--schema-only and --summary-only cannot be used together")
    try:
        encoding = args.encoding
        if encoding == "auto":
            with args.table.open("rb") as raw:
                bom = raw.read(2)
            encoding = "utf-16" if bom in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
        delimiter = {"auto": None, "comma": ",", "tab": "\t", "semicolon": ";"}[args.delimiter]
        with args.table.open(encoding=encoding, newline="") as source:
            report = audit(source, args.profile, mappings(args.column), delimiter, args.schema_only)
    except (OSError, UnicodeError, csv.Error, ValueError, ArithmeticError) as err:
        print(f"Input error: {err}", file=sys.stderr)
        return 2
    if args.schema_only:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    if args.summary_only:
        from collections import Counter
        print(json.dumps({
            "rows": report["rows"], "flagged_rows": report["flagged_rows"],
            "issue_counts": dict(sorted(Counter(i["code"] for i in report["issues"]).items())),
            "unchecked_fields": report["schema"]["unchecked_fields"],
        }, indent=2))
    elif args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("Profile: " + report["schema"]["profile"])
        skipped = report["schema"]["unchecked_fields"]
        if skipped:
            print("Not checked (columns absent): " + ", ".join(skipped))
        print(f"Checked {report['rows']} row(s); {len(report['issues'])} issue(s) on "
              f"{report['flagged_rows']} row(s).")
        for item in report["issues"]:
            print(f"Line {item['line']} | SKU {item['sku']!r} | "
                  f"{item['field'] or 'row'} | {item['message']}")
    return int(bool(report["issues"]))


if __name__ == "__main__":
    sys.exit(main())
