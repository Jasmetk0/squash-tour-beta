# Native package-owned Finals admission (candidate #2316)

Stacked on #2315 at `3463fd4ab6b6648dc36bec3690107acc6de5da3b`. This is a
new vertical slice, not an independently mergeable replacement for #2315.

## Sporting and Saved authority

- The reservation supplies capacity, Best N, category scope, explicit direct-winner
  IDs and exact Run calendar cutoff. Only owned same-season ordinary Editions
  completed before that cutoff can contribute.
- A clean Saved cutoff and its authenticated lifecycle, official publication and
  transition are mandatory. The complete expected terminal receipt universe,
  actual canonical Edition source and field, every award and its exact published
  contribution are reconciled. A direct winner is independently verified against
  the actual championship match. No external/client roster input is accepted.
- The existing shared Race and initial participant selection kernels calculate
  Best N, deterministic tie-breaks, deduplicated direct entries and seeds in Race
  order. The existing Portfolio Preview/Confirm/Save workflow writes the full
  immutable admission with an exact Saved-step parent, reservation and package
  identity. On reopen it is independently rederived. Public Admin API exposes
  Saved standings/participants, without private tie tokens or draft leakage.
- Before admission the cutoff blocks on Race. After admission the separate
  Draw-adoption blocker prevents future weeks and all manual Finals Draw/Play
  until general group/KO execution is connected. No native Finals match is
  claimed by this PR.

## Verification

Code head `fda169c68d4d32eb9a7a4fa126d63dbd09a12a96`; workflow-only child `c3c67f10c44b2ac5b9757eb4e0df3821b24440d2`.
[Actions run 50613813486](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50613813486)
passed all 3 lanes: 54 domain/package/admission cases, 122 existing Finals
contracts, 1 actual native L5 scenario (36.16 s), total **177**.

The actual 72-player synthetic W52 scenario uses two completed ordinary Editions,
14 published individual awards, 8 unique selected players and a verified direct
champion. It rejects a supplied roster, confirms and Saves the new admission,
exposes Saved-only public data, then verifies on restart and independent replay.
Negative unit cases cover Run-clock season/category filters, the same-week cutoff
boundary, missing/duplicate terminal receipts, dirty drafts and detached Saved steps.

## Remaining scope

No full 76-Edition private FAX simulation or benchmark; the existing v1 Race types
still bound cutoff labels to weeks 1–61, season indices 0–49 and capacity 128.
The next slice must bind the exact admission to the generic group Draw and native
shared-slot ownership, prove all actual Finals results and point publication,
then Restore and next-season continuity. Withdrawal/replacement/admin tie cases
and multi-season/per-format generalization still need explicit integration.
Measure large-cutoff admission time and restart cost before optimization.
No merge or private checkpoint upload.
