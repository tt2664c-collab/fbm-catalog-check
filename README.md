# FBM Catalog Check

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
