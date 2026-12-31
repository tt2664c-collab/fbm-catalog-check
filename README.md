# FBM Catalog Check

## Shopify: check bulk inventory edits before import

```sh
python3 shopify_preflight.py examples/shopify-planned.csv --fresh-export examples/shopify-fresh.csv --only-location East
```

Use an **Inventory → All states** UTF-8 CSV, not the Available-only CSV or product-catalog CSV.
Before importing, check what will change, whether quantities go to zero, whether a
different warehouse was edited, and whether quantity protection was disabled by a blank
current value. With an optional fresh, unedited export from the same store and locations,
the checker also spots changed or missing reference targets.

It matches handle + option values + location + bin (when present), not just SKU. Blank
new values leave quantities alone; negative whole numbers and `Not stocked` are accepted
as Shopify inputs. A new `Not stocked` setting is flagged for review when replacing a number.
Duplicate targets, invalid quantities and missing keys are errors. Exit codes: 0 clean,
1 needs review, 2 invalid file or rows. Add `--summary-only` for shareable issue counts
without product identifiers or location names in successful output.

The tool reads files locally. Shopify is the final authority at import time, and the
fresh export can itself become stale. This checks **quantity changes only**; it does not
approve the whole import, such as dimensions, bins, HS codes or COO modifications.
The demo uses fictional products. See [Shopify's format guide](https://help.shopify.com/en/manual/inventory-and-locations/setup/inventory-csv).

## Review an inventory change in 30 seconds

```sh
python3 catalog_diff.py examples/before.txt examples/after.txt
```

The fictional demo flags a price drop from 19.99 to 12.99 and stock falling from 7 to 0.
It also lists SKUs present only in one file. Those are differences in these files, not
proof of marketplace removals. To try on your own data, substitute complete before/after
exports from **the same store, marketplace, report type, and filters**. The program does not
know where a file came from; if currency columns are absent, it cannot verify the currency.
It does not apply changes on Amazon.

- Default price alert: absolute change of at least 20%; adjust with `--price-alert-pct 10`.
- Blank price/quantity is unknown, never zero. Missing quantity columns, duplicate SKUs,
  inconsistent rows, conflicting explicit currencies, and zero SKU overlap stop the comparison.
- `--summary-only` omits SKUs and cell values from successful output. `--json` includes them.
- Exit status: 0 no alerts (other changes can still exist), 1 alerts, 2 invalid input.

Generated examples and automated checks are reproducible; real seller verification is
still pending. To help test it, see [the pilot checklist](PILOT.md).

## Check a single file

A small offline checker for a staging spreadsheet **before** preparing a marketplace upload. It reports blank required cells, duplicate SKUs, non-positive prices, currency-format mistakes, malformed image links, and rows with the wrong number of columns. It does not modify the source file, upload data, or fetch links.

## Run it

Requires Python 3.10+; no packages to install.

```sh
python3 catalog_check.py examples/catalog.csv
python3 catalog_check.py examples/catalog.csv --json > report.json
python3 -m unittest discover -s tests -v
```

The example deliberately contains 6 issues across 2 of 4 data rows. The tool exits with **0** for no issues, **1** for a completed check with issues, and **2** if the input cannot be read or parsed. JSON results include the CSV line number (start of the record), SKU, field, code, and suggested correction.

## Check your own data

Export a working copy as comma-separated UTF-8 CSV, with these columns in any order:

| Column | Accepted value |
| --- | --- |
| `sku` | Nonempty; duplicate comparison is case-sensitive after trimming |
| `title` | Nonempty |
| `price` | Positive number, e.g. `12.90`; no currency symbol |
| `currency` | Three uppercase letters, e.g. `USD`; format only |
| `image_url` | Full HTTP(S) URL, without credentials; syntax only |

Extra columns are ignored. UTF-8 files with a byte-order mark are supported. A report with zero issues does **not** mean the product will be accepted by Amazon or another marketplace. This is not an official Amazon import template. It does not verify category rules, inventory, marketplace eligibility, actual currency codes, or whether an image URL works.

## Contribute

Found a CSV format the checker misreads? Share an anonymized example with invented SKUs and no seller, supplier or customer data. Add a test to `tests/test_catalog_check.py` if you submit a fix.

MIT licensed. The example data is fictional.

## Read a listing export without renaming columns (v0.2)

Pass the original delimited text file. Auto mode recognizes CSV, tabs and semicolons, UTF-8 and UTF-16 with BOM. A `seller-sku`/ `Seller SKU` header selects listing-export mode; otherwise the original staging checks apply. Listing-export mode requires only SKU and price; it explicitly lists absent fields as unchecked and does not infer a currency. When an optional column exists, populated values are checked, but blank cells in optional columns are not required. When a quantity column is present, nonblank quantities are checked for whole numbers of zero or more.

```sh
python3 catalog_check.py examples/listing-export.txt
python3 catalog_check.py path/to/original-export.txt --schema-only
python3 catalog_check.py path/to/export.csv --profile listing-export --column 'sku=Internal SKU'
```

Use `--schema-only` to see the recognized headers without exposing product data. For unsupported headers, use `--column FIELD=HEADER` rather than editing the export. For an older Chinese text export, try `--encoding gb18030` if UTF-8 decoding fails. Native XLSX files are not supported. `examples/listing-export.txt` is synthetic, not a real store export or an official template. Amazon's [inventory report help](https://sellercentral.amazon.com/help/hub/reference/external/G561?locale=en-US) describes the tab-delimited download.

## v0.2.1: Amazon inventory report compatibility

CLI tests cover three English, UTF-8 BOM, tab-delimited layouts documented by
[Amazon](https://developer-docs.amazon.com/sp-api/docs/report-type-values-inventory):
Inventory Report, Open Listings Report Lite, and All Listings Report.
The tests use fictional records, not exports from seller accounts. Nonempty quantities
must be nonnegative whole numbers for this check; zero is valid, and blank quantities
are not flagged. Nothing connects to Amazon or modifies the report.

```sh
python3 catalog_check.py inventory.txt --summary-only
python3 -m unittest discover -s tests -v
```

Summary mode reports counts only (no SKUs or cell values). Other locales and report types
have not been verified, and the checks do not assess marketplace compliance.
