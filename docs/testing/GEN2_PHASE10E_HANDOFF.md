# Phase 10E · opt-in native product and evidence boundary

This is a continuation of `de122cdfa91f993b68483069282bea842b0851ea`. It
does not switch new or existing users to managed Gen II, promise historical
package support, or supersede the coordination/merge decision. The managed
loopback Admin still has one operator. This branch neither adopts private FAX
data nor changes the default Gen I, separate ActiveRead, or release path.

| Backlog | Implemented and exercised | Held or intentionally bounded |
| --- | --- | --- |
| A1–4 | Pinned independent work; actual SQLite process loss before and after commit, FULL/BUSY, exact retry, corrupt generated store refusal, two managed processes and three independent careers with Czech names. [Recovery and Windows procedure](GEN2_MANAGED_RECOVERY_ACCEPTANCE.md). | The real Windows-only sharing assertion must run on an authorized NTFS workstation. Linux is not Windows, a forced SQLite page limit is not physical disk exhaustion, and a process exit is not power loss. |
| B5–7 | Authored roster, edits, distinct pairs and repeated actual exhibitions. Browse official Saved match record, original names captured at play, scores and rallies; use its signed L5 object, not another result store. [Manual contract and legacy hashes](GEN2_MANUAL_ROSTER.md). | The authoring UI uses a bounded template; it is not every field of a general player editor. Old v1 roots, exact manual match request rules, and the stock standalone route remain supported. |
| B8 and E17 | Exact stored Tour revision preview; explicit managed Fork and Restore, browsable signed branch directory, selected Saved Official ranking with exact revision/root/season scope. The new child plays and Saves independently of the unchanged source. For a shared ancestor, immediate operator-reviewed Branch is recorded separately from the physical owner's immutable L5 parent edge. | Manual rosters do not acquire a Tour Fork path. Historical rank surface is bounded (first 30 actual rows of the selected snapshot); not a full career analytics/Viewer or public disclosure path. |
| C9–11 | Incomplete internal Edition Drafts use the authenticated L5 journal, Private Working Draft and ordinary Save. Admin shows missing required inputs, invalid values, unresolved immutable source and optional unknown payouts with per-operation impact and repair guidance. It keeps Working and Saved counts separate. [Draft data](GEN2_NATIVE_EDITION_DRAFT.md) and [future adoption proof](GEN2_EDITION_DRAFT_PROMOTION_ACCEPTANCE.md). | No generic policy or acknowledgement mutation. Even a completely filled private Draft cannot publish itself, supply entries/draws or simulate; explicit separately reviewed Package admission is still required. |
| D12–14 | Versioned server-owned profile admission, historical Phase 10D opening SHA preserved, second real 4/4/1 managed profile, exact mixed W52 source, separate Q/Main authority and chronological shared global slots. The 8/4/2 plus delayed 4/4/1 source reuses the already approved draw/seed rules. [Mixed two-order/geometry tests](GEN2_NATIVE_MIXED_QMAIN.md). | Arbitrary caller-supplied packages, arbitrary geometry/byes and generic overlap are not supported. The mixed sources are exercised through the existing verified CLI/native package contract, not presented as an unchecked managed preset. #2258 keeps historical mapping, licensing and release ownership. |
| D15–16 | Actual 32-player, 36-match/six-Edition mixed W52 campaign, final Main in W52, points first published S2 W1, correct 52-week selective expiry. Source/Restored fork have anchored ownership and independently replay 87 commands without relying on an audit anchor. | Cross-season *publication* is proven; Qualification and Main split across seasons are not. That needs a versioned start/end-season authority rather than removing current same-season guards. This is not a dense 1,000-player season. |
| E18–19 | [Existing checkpoint](GEN2_MANUAL_CHECKPOINT_PORTABILITY.md) now supports clean, single-lineage manual v1/v2. A raw v1 SQLite created on exact Phase 10D was opened by current code. Existing-format archive, detached receipt, exact-runtime import to a new path, cold open and independent replay were checked. Restored v2 continued and Saved another real match. | No graphical import/export registration, managed portable receipt custody or multi-branch import. #2207 owns its separate pack/Drive work. Execution-manifest pin remains exact: opening old SQLite bytes does not make an older-engine manifest restore compatible. |
| F20–21 | Generated 64- and 1,000-player opening fixtures, actual results and replay. Measured ordinary Admin JSON conversion hotspot; checked-in native wire optimization preserves bytes and all integrity checks. Separate performance branch holds raw reports. | No adaptive process count, no raised timeout, no dense FAX acceptance, and overlapping cold times do not show a reliable cold speedup. Read syscall/CPU/peak RSS figures are workload- and host-specific. |
| G22–24 | Fixture sharing through real unchanged SQLite copies and authenticated source records, browser phases now wired into opt-in acceptance, actual mixed native backend/front-end/CI classifier controls. Removed one dependency on the **stock SQL service import** by extracting the identical pure authored conversion; the Gen I path still uses it. | Do not remove active stock, migration/fallback, reference geometry/Turn Pro, cross-season public Viewer or full/custom portable contracts. No required check, protections, licence or default changes. |

The browser proofs exercise the built application, actual loopback API,
MatchEngine and SQLite. During the work, real execution exposed three
important distinctions that are easy to miss in a mock: a native root
Fork needs a *new storage pointer* but inherited sporting owner; private
Draft Save cannot masquerade as an ordinary sporting revision in pre-first
game ancestry; and strict JSON arrays must survive review/confirmation
without accepting numeric substitutes for the explicit boolean. Actual Saved
history may require paging; a hot draft counter can reset after switching
runtimes without changing immutable Saved contents. Tests now distinguish
those cases rather than overwriting old evidence or disabling validation.

## Run locally

See [managed Admin launch](GEN2_MANAGED_ADMIN.md). Build locked web assets
from the same revision. Test public-only generated fixtures in fresh private
directories. Use the existing full independent audits, not an isolated
smoke return code, when changing ownership/journal/manifest behavior.

```sh
PYTHONPATH=src:. python -m pytest -q \
  tests/api/test_gen2_managed_recovery.py \
  tests/api/test_gen2_managed_fork.py tests/api/test_gen2_managed_profiles.py \
  tests/api/test_gen2_manual_roster.py tests/api/test_gen2_edition_drafts.py \
  tests/api/test_gen2_manual_checkpoint.py tests/api/test_gen2_inspection_wire.py

CHROME_BIN=/path/to/chrome SQUASH_MANAGED_BROWSER=1 SQUASH_MANAGED_SEASON=1 \
  PYTHONPATH=src:. python -m pytest -q \
  tests/api/test_gen2_managed_browser.py tests/api/test_gen2_managed_drafts_browser.py

PYTHONPATH=src:. python -m pytest -q \
  tests/api/test_gen2_native_qmain_mixed.py \
  tests/api/test_gen2_native_qmain_mixed_campaign.py \
  tests/api/test_gen2_native_qmain_pilot.py
```

## Review and rollout order

1. Keep the prior managed baseline and original Gen I fallback intact. Verify
   private catalogue/locking and the exact recovery/old-v1 controls. The pure
   projection extraction is independently reviewable; it does not delete a
   Run behavior or test.
2. Review manual journal/result references and same-runtime portability
   independently. Then review historical Fork/Restore, primary-vs-sporting
   owner, duplicate names, signed unchanged ancestry, and real browser
   controls.
3. Review private Draft/authenticated pre-first-sport prefix, separate
   Package admission and mixed source policies. Probe both current shape
   and earlier wire/storage evidence; do not promote the broader source.
4. Review the byte-identical wire optimization and separate measurements,
   then the existing [Fast CI Final plan](FAST_CI_FINAL_ADOPTION.md). The new
   path classifier keeps backend and front-end coverage. The Chromium and
   long seasonal probes are explicit local acceptance, not proof inferred
   from the ordinary Fast CI conclusion.
5. The next product gates remain actual authorized Windows NTFS lifecycle
   proof, a target-sized late-FAX playable path, the still-owned #2258 ATP/
   rights gates, fuller graphical portability/history beyond this slice,
   and separate owner-approved exact hosted evidence. No automatic merge,
   required-status change, external distribution or broad legacy retirement.
