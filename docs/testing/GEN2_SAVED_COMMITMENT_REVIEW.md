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

Ported onto the published overnight core `f348b743` without enabling any
write route or later sporting authority. The combined local assertion
passed 4 checks in 23.34 s, including actual native fixed-overlap
qualification results, a genuine common known slot, clean cold read and
anchor-free replay. The known elimination case keeps unresolved opponent
and travel unknown instead of reporting “no conflict.” The capability is
a private loopback Admin GET, not a public Viewer feature or contractual
proof of a Still Competing declaration. No hosted Actions.
