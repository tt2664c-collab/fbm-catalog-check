# Changelog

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
