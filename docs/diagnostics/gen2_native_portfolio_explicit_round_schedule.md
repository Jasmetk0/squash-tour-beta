# Explicit dated knockout rounds in automatic Native Portfolio

The reference FAX v0.3 fixture contains 75 ordinary Editions, 18 distinct
combinations of Main/Q/qualifiers/WC/BYE counts, and 29 Editions spanning
more than one week (16 two-week, 12 three-week, 1 four-week). It cannot be
represented by a single consecutive Q-week and Main-week assumption.

New opt-in portfolio member v4 stores the original immutable Run round
positions and requires the legacy slot arrays to match them exactly. Its
frozen source has an explicit schedule vocabulary marker; older cross-week
sources without it retain their exact prior W52 pilot admission. Existing
binding and match ledger are reused, not duplicated. Actual first round
governs Entry timing, last Main round governs completion and eligibility,
and capacity checks cover each physical round. The existing per-week
transition guard prevents leaving unfinished Main as well as Q rounds.

This slice is intentionally limited to existing standard configured
4/4/1 and 8/4/2 geometries on supported W52/W61 clocks. Not a complete FAX
source installation: larger/padded multi-week brackets, Main and Q wild
cards, source-specific points, stabilization, Finals, repeated annual
publication and full-season acceptance remain separate work.

Tests: actual W61/O37 automatic portfolio, ordinary W9 and explicit cross
Q W9, Main W10/11/12; exact slot ownership and terminal date; prohibit
skipped intermediate Main rounds, remove package source after native
creation, Save and cold restart during the Main, confirm and publish
results, root replay. Negative wrong dates/slot assertions and old
source admission regression. Results recorded against exact tested SHA
on the Draft PR.
