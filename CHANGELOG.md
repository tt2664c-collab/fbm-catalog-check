# Changelog

## v0.4.0 preview
- Preflight Shopify All states inventory edits without signing in or uploading a file.
- Check intended locations, stock-to-zero, lost safeguards, duplicate targets and optionally drift versus a fresh export.
- Recognize one documented-in-the-field Chinese All Listings header shape, including the 数量 column.
- Tolerate repeated discarded columns in listing exports; still fail on duplicate fields used by the checker.
- Add a regression with fictional records and clarify how to verify alerts in a seller pilot.

## v0.3.0
- Compare inventory snapshots by SKU; highlight configurable price moves and stock falling to zero.
- Distinguish SKUs appearing in only one snapshot from known inventory or offer changes.
- Stop on ambiguous or invalid snapshot data, and count blanks as noncomparable.
- Add fictional before/after examples, a seller pilot checklist, and seven CLI tests.

## v0.2.1
- Verify three Amazon inventory report shapes against published schemas using fictional rows.
- Add quantity validation and a counts-only audit.

## v0.2.0
- Add delimited report support, header aliases, column overrides, and schema-only output.
