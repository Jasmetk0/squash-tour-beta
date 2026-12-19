# FAX v0.3 — automatic first Main (v4 pilot)

Extends #2282 without rewriting source v1/v2/v3 or their receipts. W56/W57
are in season index **0**, the actual preceding season; the new reference
calendar starts in season index 1. v4 owns the same single W57 slot, but no
operator-supplied player decisions are accepted. Its exact source snapshots
the versioned Entry tuning, perception policy and explicit absence of host
location. It is not a full-season or sports-rule change.

The common EntryEngine scorer handles the missing host with an explicit
unlocated decision (null travel score, no distance or travel-tolerance term).
Existing located Entry inputs and weighted score retain their original
calculation. Existing native self-perception derives each player's observed
attributes once in the slot, from owned Saved sporting records and native
player profiles, then the common deterministic RNG branches by actual
decision date, Edition, slot and player. The existing portfolio, lifecycle
eligibility validation and submission authority publish one simultaneous
result; QUALIFICATION interest in the Main window is an application to the
entire Edition, not a direct field promise (Master §15.1).

**Provisional calibration** (PAQ-085/112): relative public champion award
drives category prestige via the existing tuning; field strength defaults
are unchanged. No fabricated venue, travel obligation, future ranking, draw
or result is consulted. Existing tuning is not full player-AI calibration.
The signed receipt stores the policy and preference fingerprints, count of
all targets, portfolio, resolution and canonical submissions. Cold read
rebuilds it from the real Saved checkpoint and independently replays from
root. Draw, accepted fields, later decision slots and further progression
remain blocked; future phases must extend lifecycle boundaries explicitly.
