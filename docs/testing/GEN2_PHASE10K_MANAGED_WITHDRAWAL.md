# Optional Managed Admin pre-Draw withdrawal

This separate leaf adds the previously tested staged single-Edition
pre-Draw withdrawal to normal graphical Managed Gen II Admin. It does not
change any rules, cross-Edition portfolios, other draw formats, or stock
Viewer access. It only uses the owned Admin branch API.

On the exact clean Saved Draw week, the Admin inspection projects candidate
IDs and Main/Q/reserve lanes using the same signed ranking and frozen
application field builder as the command preview. The choices disappear
immediately after guarded execution, do not return after Save, and cannot
appear in another week, an unsaved draft, or for a different Edition.
No private deliberation or reason text is part of the availability projection.

A user explicitly selects applicants and a reason, then reviews the
authenticated difference before confirming it. The comparison shows exact
before/after Main, Qualification and reserve fields. Candidates and
differences are validated against the current Saved revision, not inferred
from the latest ranking displayed by the frontend. Replacements are
computed on the server. Execute is a Working Draft only, and the separate
Save and Draw affordances keep their existing meanings. No blind write,
Viewer command or read capability, policy settings, nor new client-facing
endpoint was added.

## Reproduction

Build the web UI in this checkout, then run the opt-in locally with
`SQUASH_MANAGED_BROWSER=1` and `CHROME_BIN` pointing to an available
Chromium/Chrome executable:

```sh
(cd web && npm run build)
PYTHONPATH="$PWD/src:$PWD" SQUASH_MANAGED_BROWSER=1 python -m pytest -q \
  tests/api/test_gen2_managed_withdrawal_browser.py
```

The focused suite additionally covers the Admin API exact field projection
and frontend validation of stale or forged options and malformed field
reviews. This is a staged synthetic control, not support for any post-Draw
replacement, WC, LL, or reference FAX use.

## Exact local result

On source `2de9f156a0240c5fde242a0cfae5a52bfa6d355e`, Linux production frontend
build and TypeScript check passed. The two focused frontend suites passed
26 tests, and the real HTTP exact-candidate/withdrawal/replay test passed
in 34.90 seconds. Real Chromium against the built bundle passed in 27.02
seconds: no choice before W6; explicit reason and one selected real applicant;
only Preview during review; exactly Execute (Working Draft) then manual Save;
option no longer available; actual draw, six matches, seven ranked players
and cold read without writes. No match or award involved the withdrawn player.
Independent audit regenerated all 17 signed commands without an anchor.
