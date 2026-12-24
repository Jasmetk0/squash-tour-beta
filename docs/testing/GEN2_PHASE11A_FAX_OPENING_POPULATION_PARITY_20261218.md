# Phase 11A: reusable reviewed FAX opening population

The existing FAX materializer now uses a side-effect-free, reviewed-source
population builder shared with future native genesis preparation. The
computation refuses non-W61/Year Week 37, different package fingerprint,
different Saved head, altered generation inputs or an unrelated sporting
owner. Its derived lifecycle policy and generator are the existing v87
implementation, not a second population engine. Materializer transactions,
confirmation and writes remain in their current authority owner.

Explicit test (Linux / Python 3.11.18): **1 passed in 102.48 s**.
`tests/api/gen2_fax_opening_population_parity.py` executes the real frozen
World+Calendar materializer with explicitly reviewed **test-only**
qualification awards, 1,000 players, actual Preview/Confirm and Saved state.
The derived InitialWorld and bootstrap lifecycle fingerprints match the
unchanged original kernel, and the actual Saved projection matches the
review. Wrong history owner and wrong Saved head are refused.
Existing legacy SQLAlchemy reset-signature warnings remain; this is not a
performance claim.

This is an extracted **population** step. The new function cannot create a
Run, authorize Entry or Draw, or write a Saved row. Parentless FAX still
requires a versioned genesis binding the exact frozen sources, its signed
pre-Run publications, decisions, draws and Health under Gen II authority.
Do not widen generic native Category import to skip these controls.
