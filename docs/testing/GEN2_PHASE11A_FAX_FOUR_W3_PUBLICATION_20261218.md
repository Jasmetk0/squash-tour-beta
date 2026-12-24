# Phase 11A: Stock W3 ranking on the completed four-Edition FAX opening

On the reviewed **generated** 1,000-player career the actual stock W2 → W3
Week Transition Saved a ranking for **894 players** with **1,000 Health states**.
It preserved all 32 earlier physical headers, previous Week 1/2 history and
ranking contributions, and the already reviewed, unplayed WT004 Draw. The
ranking contains 36, 51 and 36 counted results for WT001, WT002 and WT003.
No W3 match was played in this probe.

- Runtime: `6546cacbea88b6904eb3ad9980cdb3efd2e6b113`, exact local
  publication source tree `be87c89ace7eb2bba0f33bd7b647d5934756548d`.
- Stock Preview had zero blockers in the measured run. Its 159.35 s
  timestamp includes cold setup before Preview; it is not the latency
  of an isolated Admin HTTP request.
- Final Save `saved-phase11a-native-four-w3`, sequence 33, root
  `226ef6b279ec6ec3d7fa03225300120b497ebb8ffaa09e443e5dc37babe7d122`.
  Sealed primary 24,387,584 bytes, SHA-256
  `b64af3f0b0ce7c34068e96916821674517eae5045cc07977c2787148fbb4acd7`.
  SQLite quick check and foreign-key check passed, no pending Draft.
- Separate query-only audit matched the Saved head and root, with **nine
  setup revisions and 24 exact commands, no anchor**. The sealed source
  remained unchanged. Use its recorded CPython 3.11.18 for this generated
  artifact; the runtime gate correctly rejected CPython 3.12.16.
- The initial publication guard treated typed countable results as dumped
  dictionaries when looking up expiry. This cut computes expiry on the
  original typed stock results before serialization. It does not change
  points, historical rules or RNG.

This is not a full reference FAX season, W3 play, default Admin activation,
hosted CI, or a release decision.