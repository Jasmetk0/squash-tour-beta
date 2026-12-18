# Phase 11A: first actual W1 slot of the four-Edition FAX setup

Engine `78975f4a801a828dc32febe9d6595429e62c3389`. On a disposable
copy of the exact reviewed generated 1,000-player inert four-Edition
frame, the separately opted-in runtime performed three individual
stock Draw adoptions and Saves: **WT-001, WT-002, WT-003**. An unsaved
Draw did not unblock Play. WT-003 was adopted at its reviewed W1 time,
but remains owned and unplayed until W2; WT-004 is not due in W1.

The genuine first W1 slot then recorded and saved **16 actual matches**
with sets and rally logs, from WT-001/002 **only**. The unchanged WT-003
authority remained unplayed/unconfirmed in the resulting state. No
normal runtime, Viewer, default policy, later slot or W2 play was enabled.

- Input Stage-9 root:
  `c6a190f8bcfd67abde3a3f5874530a7b3d77c81e2bf862e836cce8e2f7e86d9b`;
  input primary SHA-256:
  `1ec45dd5451f1ce61d568d9b104a4d26d3da398e15a19a8df33aca03c2877c01`.
- Actual first-slot Save `saved-four-first-actual-slot-1`:
  `829fd5cc9109bb6e84ad8dd3dbc163dee2c041d3c3e1d1f7f48b41849c5a5a0d`;
  primary 7,344,128 bytes, SHA-256
  `64082a6343a07006aaeb36c2acbbf547afd561f15d344cd81f5d9b04d509330b`.
- Nine earlier signed headers preserved exactly; SQLite integrity/FK
  checks passed, no Draft. An independently restarted read-only audit
  replayed all nine setup revisions and **four later commands**, rechecking
  the actual earlier cursor-zero source of each Draw even though the
  physical pointer was already at the first-slot Save. No anchor, no
  input-byte mutation.
- Twenty-nine focused selector/authority/pilot controls also passed; the
  full correctness exercise (Preview, Execute, Save and fresh replay)
  took **175.85 s**, not an A/B or a full season.
