# Gen II Saved facts for conditional commitment review

Master §13.6 distinguishes a provisional scheduling risk from a real slot
collision and requires an explicit conditional declaration for the
Still Competing withdrawal path. Native Portfolio Entry currently has no
persisted conditional declaration. Nothing in this change excuses, withdraws,
rebooks, blocks, assigns penalties, or infers whether travel is possible.

One authenticated, read-only Admin query is available for a player with two
confirmed, drawn same-week Portfolio applications. It requires the exact
Saved revision and both original Draw fingerprints. The original Draw and
actual accepted MatchEngine results determine whether the candidate advanced,
has no accepted result, won the tournament, or was eliminated. The standard
feeder resolves an upcoming match only when both opponents are known.
The shared Entry Obligation reducer distinguishes the same known global slot
from different positions. If either future opponent/slot is unknown the
comparison stays unknown. A score does not imply a conditional Entry status.

The route uses the usual coherent inspection scope; it has no POST method and
is not exposed to Viewer. The local scenario deliberately reaches two
concurrent commitments but does not execute an overlapping slot or attach a
disciplinary/default scheduling policy.

## Admin warning-row read

Only a clean, owned Saved W52 position can advertise
`gen2_saved_commitment_review_capability.v1`. The usual Admin inspection
recovers applicable warnings from the exact signed earlier Main/Final cutoff
receipts once both Draws are in the current play week. It checks that the
player is drawn in both Editions and still has both confirmed Saved
applications. The capability includes only the reviewed warning pair, player,
warning type and its original cutoff position, plus the Saved revision/root.
It does not turn a later calculated potential overlap into a historical warning.
Only the opt-in concrete same-venue availability policy signs these warnings.
Ordinary portfolios return before looking at cutoff history. For the concrete
capability the inspector considers at most two cutoff positions per eligible
current Edition, de-duplicates those positions, and looks up each signed
receipt once. It does not introduce any general scheduling, priority, or
travel policy.

The App uses both existing verified post-draw selectors and the actual
chronological Q/Main schedules rather than Edition ID order, then reads the
existing GET endpoint. The app checks the snapshot, Run/Branch, revision/root,
player, two Draw fingerprints, signed application position and exact reported
match dates/slots. The warning row shows only one of three facts: actual
shared known slot, known different slots (not travel proof), or at least one
undetermined slot. It clears results on scope changes. It adds no commands,
private history detail, withdrawal/disciplines, or travel decisions.

The focused integration fixture deliberately uses the isolated native
overlap configuration; it is not an ordinary flow for an expanded Managed
catalogue and does not add a selectable overlap profile. Frontend tests use
the same read contract without moving an isolated test career into that
registry.

On the overnight core the read-only backend port passed four local
checks (23.34 s), including the exact real eight-player fixture, cold
reopen and anchor-free replay. The Admin UI adds one explicit evidence
read for an earlier signed cutoff warning only in the concrete pilot.
Exact overhead guards and the real native fixture passed three checks
on `4f41d308` (20.38 s), and the dedicated UI test file passed five
cases on the otherwise identical requests/state behavior. Exact
`80f3bb3a` TypeScript and production Vite build passed (7.20 s build
after TypeScript); that follow-up only narrows a wire schedule value to
`unknown` before verifying it. No matching ordinary Managed catalogue
overlap exists in this verified scope, so a real browser acceptance of
this particular overlap control is **not** claimed. The underlying real
loopback sport proof, separate UI behavior tests and build are each
recorded honestly.

## Retrospective accepted participation (additive Admin evidence)

A reviewed player can be confirmed in two Editions and later be observed
actually playing in both without ever having an identical match slot. That
is distinct from a projected opponent or a potential cutoff warning.
The authenticated commitment response relates real accepted records only:

- earlier Edition played both before and after the player's first accepted
  later-Edition match;
- earlier Edition reached a terminal real loss/championship before the
  player's first accepted later-Edition match;
- insufficient evidence (including when the earlier Edition started but
  this athlete only began playing it after debuting in the later Edition).

The review exposes the two debut receipts and uses its already authenticated
earlier last match. Duplicated actual physical positions fail closed. No
extra ledger read, application state mutation, travel inference, presumed
declaration, sanction or early withdrawal is added. The existing Admin
warning component ignores this optional metadata; no Viewer exposure.

The local same-venue generated W52 proof interleaves eight separate global
slots, exercises no actual overlapping physical slot, and only compares
timing factually after signed accepted play.

Accepted physical positions are compared by play week as well as global slot
number. The same number in another week is not a collision; this defensive
comparison does not enable cross-week reviews. An earlier championship in
the chronology requires the athlete's actual accepted winning Main terminal,
not an inferred graph state or any unplayed feeder.
