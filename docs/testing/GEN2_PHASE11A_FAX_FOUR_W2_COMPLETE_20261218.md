# Phase 11A: WT-003 completed in W2 of a newly built four-Edition FAX

In the reviewed generated 1,000-player test career, completed WT-003 on
its actual stock Gold calendar. The scheduler used **slots 1, 2, 4, 5,
6, 7, 8** (slot 3 is legitimately empty): **35 actual matches and 1,844
rallies**. Only this Edition was confirmed, producing **36 stock ranking
contributions**. The previously adopted WT-004 is for W3 and stayed
byte-identical and unplayed. W2 ranking, transition, Lifecycle/Health
authority, closed W1 history and W1 contributions stayed intact.

## Exact verification

- First W2 slot root `b0bab8491ed8d6813458079557a107318a8aa80d77b5525bfb7aa7264cea8b19`
  and primary SHA-256 `e89a25b6489c161cf25c331d95c9bf2c498228c1b9a333ed03183140236505e6`.
- Last played, unconfirmed W2 Save: sequence 31, root
  `5c873b3cab8768149d75b4c096cdf09b4c52b55638f4ee5a9ee573fb7d292eeb`.
  The harness's former W1 confirmation ID was correctly rejected when
  reused for a different W2 command. The actual saved matches were not
  restarted: the exact sequence 31 was reopened and only the distinct
  WT-003 result operation was submitted, Previewed and Saved.
- Terminal W2 Save `saved-four-w2-completion-confirm-1` (sequence 32),
  root `c9a575b61935087193f8f4c3001bf1f7ce9705fec22ef6335242d80a8705af3e`;
  final 22,900,736 bytes, SHA-256
  `a7e96e5144570d4f9bc10cd6be6c6b75bce3cba11eb6332623344891905a73a8`.
- All 31 prior physical headers were verified unchanged at confirmation;
  warm and cold checks matched the full W2 source, no Draft, quick check
  and foreign keys good. The fresh query-only independent audit covered
  nine setup revisions and **23 exact commands** without an anchor.
  Acquiring the pinned source, confirming once and cold re-verifying
  took **348.92 s**; game slots had been saved in the preceding exercise.
- 46 scoped authority/fixture tests passed. No W3/W4 play, public
  activation, RNG policy change or general season acceptance is claimed.
