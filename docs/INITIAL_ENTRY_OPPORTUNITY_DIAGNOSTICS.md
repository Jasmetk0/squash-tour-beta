# Initial Entry opportunity diagnostics (v1)

**Status:** implementation candidate; no sporting-policy change. Scope: an
ordinary ranking-derived initial Draw in a native Entry Portfolio. The
diagnostic is independent of the FAX package and deliberately does not choose
entries, determine eligibility, rank players, allocate WC/RWC, or change history.

## Evidence contract

A complete initial Draw supplies three already-owned sources:

| Evidence | Source | What it establishes |
|---|---|---|
| Rank and points at the published Main-close ranking | exact Official Ranking snapshot | the historical classification, including ranked zero-point players and NR (no row) |
| Initial ranking cut | signed Draw receipt's `approved_field` | active applications surviving upstream eligibility/commitment filtering, split into direct Main, Q and below-Q-cut |
| Initial slot | original canonical Draw Input | initial direct Main, Main WC, Q, Q WC, or no initial place |

Run/Branch/event ownership and all three source fingerprints must agree.
The diagnostic fails on unrelated rankings, fields or repaired Draw Inputs;
it does not guess replacements from current sporting data. It includes all
classified players plus all field/Draw identities, ordered by stable player ID.
The report is private Admin/engineering evidence, not player-AI input or a
Viewer publication. It is not persisted as a new authority.

A player can be below the ordinary Q cut yet receive a WC; those are separate
columns. A ranked player outside the filtered field has an **unknown reason**.
The report cannot distinguish a player who declined, lacked eligibility,
withdrew, was not considered, or was filtered by a competing commitment.
No initial draw place does not prove zero matches: later replacements and
played results are out of scope. An NR player absent from both field and draw
has no row. A draw not completed due to insufficient applications does not
have a persisted frozen field in this reader and is explicitly unsupported.
Do not treat these gaps as negative events or count them as confirmed denials.

## Use

The pure `initial_entry_opportunity_report` receives the exact ranking,
initial field and Draw Input. Its caller owns receipt and Saved-history
authentication; it validates the linkage, not the database.

The private native adapter `inspect_saved_initial_entry_opportunity(rt,
edition_id)` requires an already authenticated, clean Saved runtime for one
owned Edition. It retrieves the original signed Draw receipt, canonical
binding and exact ranking, reuses native `verify_draw`, and calls the same pure
projection. The adapter does not open a database, write or recover a Draft.
For investigation, operate on an isolated copy with SQL query-only enforced;
do not open the user's original career for experimentation. The report is
not available through the public Viewer/API and no batch season export is
provided by this slice.

## Reproduction and follow-up evidence

A compact synthetic contract test uses the real calendar Official ranking,
ranking field resolver, ordinal Main WC and Q WC, and Draw Input builders for
four successive weeks. Every participating ranked player has zero points,
one has a published zero-point result, and all repeatedly apply; the same
low-ranked players remain below the cut without an initial slot. A player
outside the field is labeled separately. The test also reverses the input
application order and rejects mismatched sources. This is a witness of a
possible opportunity trap under the existing rules, not a diagnosis of a
particular reference-season player. The existing real native Portfolio test
reuses its genuine Saved SQLite career to exercise the reader under
query-only enforcement; no second season is needed.

The product's decided classification rule for existing zero-point Tour
players and the exact direct ranking cut must stay intact. The experimental
adjacent-ordinal initial WC review is not calibrated tournament AI; possible
later sporting exploration policies need owner-approved calibration and
versioned evidence. No policy change is included here.

A later private season investigation can assemble this per-Draw evidence
with authenticated source histories: candidate considered/interest, submitted
application, provisional/confirmed/withdrawn status, draw-time lifecycle and
eligibility, overlapping commitment exclusion, actual match participation and
published results. Distinguish each explicit stage from missing evidence,
preserve original edition/slot scope, and do not infer true player ability from
a zero-point classification. Full season replay and calibration are separate
from the focused diagnostics.
