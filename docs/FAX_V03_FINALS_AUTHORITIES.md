# FAX v0.3 — Finals authority adapter

Stacked on #2276. The reviewed source is the exact v0.3 design; the original
80-edition acceptance baseline and historical Saved Runs are unchanged.

- The existing Finals Race configuration and participant selection commands
  receive the explicit Best 15, cutoff publication SW55, all seven ordinary
  World Tour categories, and direct-winner IDs D01/D02/D03/WC. The shared
  canonical champion resolver and Race selection kernel determine participants;
  repeated winners get one place and seeds follow only Race order. The
  adapter rejects source/configuration drift; actual upstream authenticity and
  complete Race projection remain obligations of the consuming Run.
- The selected field feeds the shared Finals Entry Field bridge, existing group
  Format, Topology and Match Schedule builders, with explicit BO3 and 2x4
  geometry and crossings A1-B2 / B1-A2. Exact seed placement is supplied by the
  caller, not invented as a new engine-wide algorithm. Group matches map to
  the reviewed three days; the shared advancement and knockout bracket builders
  map semifinal/final matches to the other two reserved days, BO5.
- Normal completed-group ranking rewards use the existing hybrid composition
  helper, 350 per actually played win, plus at most one terminal KO award
  (900/1650/2450). This is a preview, not an installed ranking source.
  Group standings use the canonical RET/W/O and explicit Admin tie mechanism;
  abnormal group ranking awards fail closed, as required by the v0.3 fixture.
  No unplayed or hypothetical champion points are assigned.

This component does not install a public Calendar Edition, persist Race,
authenticate source fingerprints, handle participant replacements, or write
Saved revisions, official ranking results or history. Native v3 groups still
derive slot numbers from lifecycle slots and require normal application/ranking
Entry, which cannot consume this exact Race-bound field without an explicit
new authority/adoption path. Gen II must bind the actual signed publications,
canonical award/result sources, replacement state and exact group schedule into
its native ledger, preserve simultaneous slot/Health and ranking semantics, and
test independent Save/Restore/restart. The blocked preview remains blocked.

The focused witness uses synthetic Race input/champion evidence, real shared
selection/Entry/Draw/schedule/standings/bracket builders and genuine rally-by-rally
MatchEngine results in 15 component games. It does not claim that those players
qualified during a simulated FAX season, that groups ran through the native
Saved Tour, or that rest/Health effects have been calibrated.
