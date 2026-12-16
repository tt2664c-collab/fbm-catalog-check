"""Compare two same-marketplace, same-scope Amazon inventory snapshots offline."""
import argparse
from collections import Counter
import csv
from decimal import Decimal, localcontext
import json
from pathlib import Path
import re
import sys

from catalog_check import PRICE, prepare


def snapshot(path, label):
    with path.open("rb") as raw:
        bom = raw.read(2)
    encoding = "utf-16" if bom in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    with path.open(encoding=encoding, newline="") as source:
        reader, header, columns, _, _, _ = prepare(source, "listing-export", {}, None)
        if "quantity" not in columns:
            raise ValueError(f"{label}: missing quantity column.")
        rows = {}
        while True:
            line = reader.line_num + 1
            row = next(reader, None)
            if row is None:
                break
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError(f"{label}, line {line}: incorrect column count.")
            sku = row[columns["sku"]].strip()
            if not sku or sku in rows:
                raise ValueError(f"{label}, line {line}: missing or duplicate SKU.")
            price = row[columns["price"]].strip()
            quantity = row[columns["quantity"]].strip()
            currency = row[columns["currency"]].strip() if "currency" in columns else ""
            if price and (not PRICE.fullmatch(price) or Decimal(price) <= 0):
                raise ValueError(f"{label}, line {line}: invalid price.")
            if quantity and not re.fullmatch(r"[0-9]+", quantity):
                raise ValueError(f"{label}, line {line}: invalid quantity.")
            if currency and not re.fullmatch(r"[A-Z]{3}", currency):
                raise ValueError(f"{label}, line {line}: invalid currency format.")
            rows[sku] = (Decimal(price) if price else None,
                         int(quantity) if quantity else None, currency or None)
        if not rows:
            raise ValueError(f"{label}: no product rows; cannot compare.")
        return rows


def compare(before, after, threshold):
    events = []
    unknown = Counter()
    overlap = before.keys() & after.keys()
    if not overlap:
        raise ValueError("No shared SKUs. Verify both exports cover the same store and scope.")
    for sku in sorted(before.keys() | after.keys()):
        if sku not in before:
            events.append({"sku": sku, "code": "ONLY_IN_NEW", "alert": False})
            continue
        if sku not in after:
            events.append({"sku": sku, "code": "ONLY_IN_OLD", "alert": False})
            continue
        old_price, old_qty, old_currency = before[sku]
        new_price, new_qty, new_currency = after[sku]
        if old_currency and new_currency and old_currency != new_currency:
            raise ValueError("Conflicting currencies for a shared SKU; use same-marketplace exports.")
        if old_price is None or new_price is None:
            unknown["price"] += 1
        elif old_price != new_price:
            # Compare without float conversion or rounded percentages.
            with localcontext() as ctx:
                ctx.prec = (len(old_price.as_tuple().digits) + len(new_price.as_tuple().digits)
                            + len(threshold.as_tuple().digits)
                            + abs(old_price.as_tuple().exponent - new_price.as_tuple().exponent)
                            + abs(threshold.as_tuple().exponent) + 10)
                alert = abs(new_price - old_price) * 100 >= old_price * threshold
                percentage = format((new_price - old_price) / old_price * 100, "+.2f")
            events.append({"sku": sku, "code": "PRICE_CHANGED", "alert": alert,
                           "before": str(old_price), "after": str(new_price),
                           "percent_change": percentage})
        if old_qty is None or new_qty is None:
            unknown["quantity"] += 1
        elif old_qty != new_qty:
            events.append({"sku": sku, "code": "QUANTITY_CHANGED",
                           "alert": old_qty > 0 and new_qty == 0,
                           "before": old_qty, "after": new_qty})
    summary = {"before_rows": len(before), "after_rows": len(after),
               "matched_skus": len(overlap), "changed_skus": len({e["sku"] for e in events}),
               "review_alerts": sum(e["alert"] for e in events),
               "event_counts": dict(sorted(Counter(e["code"] for e in events).items())),
               "uncompared_shared_skus": {key: unknown[key] for key in ("price", "quantity")}}
    return summary, events


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--price-alert-pct", default="20", metavar="PERCENT")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="Print detailed results including SKUs and values")
    output.add_argument("--summary-only", action="store_true", help="Print JSON counts without SKUs or values")
    args = parser.parse_args(argv)
    try:
        if not PRICE.fullmatch(args.price_alert_pct):
            raise ValueError("Price alert threshold must be a positive number such as 20.")
        threshold = Decimal(args.price_alert_pct)
        if threshold <= 0:
            raise ValueError("Price alert threshold must be greater than zero.")
        summary, events = compare(snapshot(args.before, "Before"), snapshot(args.after, "After"),
                                  threshold)
    except (OSError, UnicodeError, csv.Error, ValueError, ArithmeticError) as error:
        print(f"Input error: {error}", file=sys.stderr)
        return 2
    if args.summary_only:
        print(json.dumps(summary, indent=2))
    elif args.json:
        print(json.dumps({"summary": summary, "events": events}, ensure_ascii=False, indent=2))
    else:
        print(f"Matched {summary['matched_skus']} SKU(s), {summary['changed_skus']} changed or "
              f"only in one file, {summary['review_alerts']} alert(s).")
        unknown = summary["uncompared_shared_skus"]
        print(f"Not comparable (blank value): price {unknown['price']}, quantity {unknown['quantity']}.")
        for event in events:
            detail = (f" {event['before']} -> {event['after']}" if "before" in event else "")
            pct = f" ({event['percent_change']}%)" if "percent_change" in event else ""
            print(f"{'REVIEW ' if event['alert'] else ''}{event['code']} {event['sku']!r}{detail}{pct}")
    return int(summary["review_alerts"] > 0)


if __name__ == "__main__":
    sys.exit(main())
