# Phase 11C: W4 input inventory on the reviewed generated W3 publication

This metadata-only probe pins the full closed file SHA, exact W3 publication
and World and Calendar admissions, verifies Saved lineage and the typed
Run Package owner and digest, and reads only the stored source rows.
It does not replay sport, generate an entry, prove readiness, or grant play
authority. Valid sporting commands still have to pass the runtime checks.

Confirmed on the exact Phase 11C generated 1,000-player source, SHA-256
`f8281cde7d49ce1670d6ce61cd2b233571973ee27dddfaa88ed757852545f48d`;
input unchanged. W3 WT004 is an existing Saved Calendar overlay, with one
reviewed Following-field row, one publication-announcement row and **516**
typed prestart participation rows counted by this exact tool. W4 WT005
(Gold, 24 Main/16 qualifying) and WT006 (Platinum, 32/24) are untouched
Calendar rows. Neither has a listed announcement, participation, Following
field or opening Draw row in this package. Geometry alone is not authority.

To go beyond the experimentally reviewed horizon, bring an independently
reviewed timeline with actual entry/publication provenance and Draw/qualification
inputs owned by that Run; then validate them against exact rankings, eligibility,
and revision ownership in the sporting runtime. Do not copy fixture fields
into a purported historical/reference Edition. No original FAX data was read.

```bash
PYTHONPATH=src:. python -m tools.inventory_gen2_fax_saved_calendar_cut \
  --db SEALED_GENERATED_L5_FILE --review APPROVED_W3_REVIEW_JSON \
  --sha256 APPROVED_PRIMARY_SHA256 --first-week 3 --last-week 4
```

Two focused controls also passed: Calendar-only and manual-vs-source evidence
classification, plus refusal of a foreign owner or a misbound Calendar row.
