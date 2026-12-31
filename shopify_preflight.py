"""Review proposed Shopify All states inventory CSV changes without uploading them."""
import argparse
from collections import Counter
import csv
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys


CURRENT = "On hand (current)"
NEW = "On hand (new)"
OPTIONS = ("Option 1 Value", "Option 2 Value", "Option 3 Value")
REQUIRED = ("Handle", "Location", OPTIONS[0], CURRENT, NEW)
ALIASES = {f"Option{i} Value": option for i, option in enumerate(OPTIONS, 1)}
IDENTITY_FIELDS = ("Handle", *OPTIONS, "Location", "Bin name")
WHOLE = re.compile(r"-?[0-9]+")


@dataclass(frozen=True)
class Row:
    line: int
    data: dict

    @property
    def key(self):
        return tuple(self.data.get(field, "").casefold() if field == "Location"
                     else self.data.get(field, "") for field in IDENTITY_FIELDS)

    @property
    def valid_identity(self):
        return (all(self.data[field] for field in ("Handle", OPTIONS[0], "Location"))
                and (not self.data.get(OPTIONS[2]) or bool(self.data.get(OPTIONS[1]))))


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        header = [ALIASES.get(value.strip(), value.strip()) for value in next(reader, [])]
        if not header or "" in header or len(set(header)) != len(header):
            raise ValueError("Missing, blank or duplicated column headers.")
        missing = [column for column in REQUIRED if column not in header]
        if missing:
            raise ValueError("Export Shopify Inventory as 'All states'; missing: " + ", ".join(missing))
        rows = []
        while True:
            line = reader.line_num + 1
            cells = next(reader, None)
            if cells is None:
                break
            if not cells or not any(value.strip() for value in cells):
                continue
            if len(cells) != len(header):
                raise ValueError(f"Line {line}: incorrect column count.")
            rows.append(Row(line, {k: v.strip() for k, v in zip(header, cells)}))
        if not rows:
            raise ValueError("No inventory rows found.")
        return rows


def quantity(raw):
    if not raw:
        return None
    if raw.casefold() == "not stocked":
        return "Not stocked"
    if WHOLE.fullmatch(raw):
        return int(raw)
    raise ValueError("Expected a whole number, blank, or Not stocked.")


def audit(rows, reference=None, only_locations=()):
    locations = {location.strip().casefold() for location in only_locations}
    if "" in locations:
        raise ValueError("--only-location cannot be blank.")
    issues = []
    counts = Counter(row.key for row in rows if row.valid_identity)
    changed = no_change = no_edit = planned = 0
    for row in rows:
        d = row.data
        def flag(code, severity):
            issues.append({"line": row.line, "code": code, "severity": severity,
                           "handle": d["Handle"], "location": d["Location"],
                           "bin": d.get("Bin name", ""), "sku": d.get("SKU", "")})

        if not row.valid_identity:
            flag("MISSING_IDENTITY", "error")
        elif counts[row.key] > 1:
            flag("DUPLICATE_TARGET", "error")

        if d[NEW]:
            planned += 1
        try:
            current, new = quantity(d[CURRENT]), quantity(d[NEW])
        except ValueError:
            flag("INVALID_QUANTITY", "error")
            continue
        if new is None:
            no_edit += 1
            continue

        if locations and d["Location"].casefold() not in locations:
            flag("OUTSIDE_SELECTED_LOCATION", "review")
        if current is None:
            flag("MISSING_CURRENT", "review")
        if new == current:
            no_change += 1
        else:
            changed += 1
            if isinstance(current, int) and current > 0 and new == 0:
                flag("STOCK_TO_ZERO", "review")
            elif isinstance(current, int) and new == "Not stocked":
                flag("UNSTOCK_LOCATION", "review")

        if reference is not None and row.valid_identity:
            if row.key not in reference:
                flag("TARGET_NOT_IN_REFERENCE", "review")
            elif reference[row.key] is None:
                flag("REFERENCE_CURRENT_UNKNOWN", "review")
            elif current is not None and current != reference[row.key]:
                flag("CURRENT_DIFFERS_FROM_REFERENCE", "review")

    if planned == 0:
        issues.append({"code": "NO_NEW_QUANTITIES", "severity": "review"})
    counts_by_code = Counter(issue["code"] for issue in issues)
    return {"rows": len(rows), "new_quantity_rows": planned, "proposed_changes": changed,
            "same_number_or_state": no_change, "no_edit_rows": no_edit,
            "reference_checked": reference is not None,
            "issue_counts": dict(sorted(counts_by_code.items()))}, issues


def reference_index(rows):
    lookup = {}
    for row in rows:
        if not row.valid_identity or row.key in lookup:
            raise ValueError(f"Reference line {row.line}: missing or duplicate target.")
        if row.data[NEW]:
            raise ValueError(f"Reference line {row.line}: expected a fresh, unedited export.")
        lookup[row.key] = quantity(row.data[CURRENT])
    return lookup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("--fresh-export", type=Path, help="Optional unedited export from the same store/scope")
    parser.add_argument("--only-location", action="append", default=[], metavar="NAME")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="Include row and target details")
    output.add_argument("--summary-only", action="store_true", help="Print counts only, no identifiers")
    args = parser.parse_args()
    try:
        rows = read_rows(args.csv_file)
        reference = reference_index(read_rows(args.fresh_export)) if args.fresh_export else None
        summary, issues = audit(rows, reference, args.only_location)
    except (OSError, csv.Error, ValueError) as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    if args.summary_only:
        print(json.dumps(summary, indent=2))
    elif args.json:
        print(json.dumps({"summary": summary, "issues": issues}, ensure_ascii=False, indent=2))
    else:
        print(f"{summary['rows']} rows. {summary['new_quantity_rows']} proposed values; "
              f"{summary['no_edit_rows']} left unchanged (blank new quantity).")
        for issue in issues:
            where = (f"Line {issue['line']} | {issue['handle']!r} at {issue['location']!r} | "
                     if "line" in issue else "")
            print(where + issue["severity"].upper() + " " + issue["code"])
    return 2 if any(issue["severity"] == "error" for issue in issues) else int(bool(issues))


if __name__ == "__main__":
    sys.exit(main())
