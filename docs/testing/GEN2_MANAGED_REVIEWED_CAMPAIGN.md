# Managed Admin: reviewed synthetic Q/Main campaign

The experimental local Admin now offers the server-owned
`synthetic-w52-reviewed-campaign-v1` profile. Its frozen Category runs a
same-week pair in W4 and a cross-week pair with shared W8 Qualification
and the second Main in W9. Each window uses the already reviewed graph
and unchanged authority, slots, scoring, ranking and replay; there is no
free-form authoring, historical ATP/FAX data, or default-mode change.

- Open ordinary Admin → **New Run** → **Gen II careers (experimental)**.
  Choose the campaign and inspect its four Edition dates before confirming.
- At S1 W2 and W6 select each Edition in turn. Manually select seven from
  active players on the Saved ranking, review the exact command, execute
  and Save. The paired Edition excludes already booked players. This is
  manual entry, not automated Entry AI.
- The transition guard now appears in the Admin's week findings using the
  same native guard as Preview. It is not a warning against unrelated Drafts.
  Shared next slots identify the owning Editions and display per-player
  calendar conflicts separately from ordinary unresolved slot requirements.
- Save and confirm each finished Edition; the week transition publishes
  the resulting ranking through the existing native policy.
- Draft slot validation reports a malformed known phase even with the
  other phase still unspecified. A cross-stage overlap targets the Main
  field for repair; none of these private Draft findings authorize scheduling.

Run exact local checks from a checked-out source and configured development
environment. The final opt-in test uses built Admin, Chromium, loopback
HTTP, a disposable SQLite career, a new process and anchor-free replay:

```bash
PYTHONPATH=src python -m pytest -q tests/domain/tournaments/test_edition_draft.py \
  tests/api/test_gen2_managed_reviewed_campaign.py
cd web && npm ci && npm run build && cd ..
PYTHONPATH=src SQUASH_MANAGED_BROWSER=1 CHROME_BIN=/path/to/chromium \
  python -m pytest -q tests/api/test_gen2_managed_campaign_browser.py
```

[Exact synthetic evidence](evidence/gen2-managed-reviewed-campaign-phase10h-20261217.json):
four completed Editions and 24 real matches. The deciding Q winner entered
the opening Main round in every Edition. W10 published 924 points across 22
ranking rows, equal to the sum of all signed awards. Refreshing the saved
career in a fresh server made zero POSTs and independent replay matched the
same Saved head. This evidence does not include timing of a complete season.

This does not validate general editable campaigns, historical packages,
native Stage authoring or automatic entry policy.
