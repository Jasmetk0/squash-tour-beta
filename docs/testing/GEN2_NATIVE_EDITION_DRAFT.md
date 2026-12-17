# Gen II internal Edition Draft pilot

Bounded native same-week synthetic Q/Main planning implements the narrower
portion of the [Phase 10D configuration boundary](GEN2_CONFIGURATION_DRAFT_BOUNDARY.md).
It does not affect Gen I, package admission, sporting clocks, public editions,
or executable events. A private Draft does not become an entry option even
when its fields are complete: there is deliberately no promotion path here.

* `GET …/calendar-tour/edition-drafts` returns the selected Run/branch
  position and independent Working and Saved projections. Findings give the
  affected field, classification, severity, operations, reason and repair.
* `POST …/calendar-tour/edition-drafts/preview` takes the exact position, a
  unique command ID and one Draft. Execute requires that exact reviewed
  request fingerprint and literal confirmation. The ordinary Save makes the
  edit durable; the Working journal supports local process restart and exact
  retry. Scoped reviews cannot mutate a different Run or branch.
* Missing Ranked Q/Main points affect only this Edition; explicit zero is a
  value, not missing. Missing optional prize money is unknown, never an
  inferred zero or a sporting blocker. A source-package reference remains
  unresolved; it does not grant entitlement or construct a replacement.
* Findings are derived from the exact selected state. Historical Restore and
  Fork preserve the underlying signed data; ordinary archived history,
  executable Tour entries and public projections never consume the private
  component. Existing unrelated actions retain their normal preconditions,
  including any required clean Working journal.

Local targeted checks (locked CPython, synthetic storage only):

```sh
PYTHONPATH=src:. python -m pytest -q \
  tests/domain/tournaments/test_edition_draft.py \
  tests/api/test_gen2_edition_drafts.py \
  tests/api/test_gen2_native_creation.py
```

Open: form authoring and explicit promotion/approval against authorized
Package and lifecycle rules, UI beyond the bounded Admin surface, dependency
mapping and any cross-object Notification Center policy. This is not a
general object reminder, a historical Package or release acceptance.
