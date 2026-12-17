# Additional state evidence · Phase 6 through Phase 10B

**Historical source notes, not current integration status.** The current status is [CURRENT_STATE.md](CURRENT_STATE.md). The earlier complete state remains byte-identical in [CURRENT_STATE_EVIDENCE.md](CURRENT_STATE_EVIDENCE.md).

Audit 17 December 2026: compared `CURRENT_STATE.md` at buuk `fa4cd02dc5227768f75b3d12d3501a40ded30a68` (blob `f8f5dce60d0fd67c2f1cbf8711ad7ed8e34f3be8`) with [the final source state at #2260](https://github.com/Jasmetk0/squash-tour-beta/blob/88579ca41b9efa1cf0dac88e5e2981fe6555f297/CURRENT_STATE.md) (blob `0d6489beae1392636e186a9e6afae2d4b7257b59`). The earlier document is an ordered subsequence of source lines; no old line was removed. The following is the ordered additive line sequence, including the original historical labels and acceptance limitations. Relative links are intentionally preserved; code and docs introduced in the runtime candidate become available in the integration tree only after #2261. Until then use the pinned source tree.

---

# Generation II Phase 6 | internal integration candidate, 14 December 2026

The baseline is `e8fb488147ea606d6083334c53c3f381c972e970`. Draft #2189 combines the pinned
compatibility tree `43fb8b9019f3cdd877044fa1971e23da84304231` and the FAX
pilot. A new process can resume a private SQLite snapshot after independent
verification. [Archive procedure](docs/diagnostics/gen2_phase6/checkpoints.md).
Use [the direct Admin launch](docs/GEN2_ACTIVE_WEB.md) only on loopback.
Closed Edition evidence is separate from replay. The API-only mode, stock
client and Viewer do not opt in. See #2177 for exact tested revisions,
failures and the difference between representative W52 and late FAX.
The second FAX schedule, 25-season acceptance, reference Windows hardware,
quality gates, release clearance and owner approval remain outstanding.

# Phase 10B · natively created Gen II ranked tournament (candidate, 16 December 2026)

Continues #2259 at `41a33dd113710d104c57c41f854c25b5fa1dbc5b`.
The [native creation and sporting path](docs/GEN2_NATIVE_CREATION.md)
supports a reviewed optional custom Edition Package and the shared Main-only
application, draw, match, confirmation and ranking commands. The eight-player
custom fixture covers W1 through W4, a three-match ranked tournament,
process restart, ledger fork, Restore and independent replay.
See the Phase 10B draft for exact-head checks and local lineage measurements.
Reference seasons, general package composition and production creation remain
outside the demonstrated boundary.

# Phase 10 · native L5 creation (candidate, 16 December 2026)

Based on #2254 at `637396937bc13b21decb34bd37add27c84869f6f`.
The [internal creation path](docs/GEN2_NATIVE_CREATION.md) starts a small
configured custom Tour directly in L5. It reuses shared rules and creates
a parentless native Saved revision. The empty Run, full Admin integration
and reference FAX W6 acceptance are separate. See [the Phase 9 evidence](https://github.com/Jasmetk0/squash-tour-beta/issues/2243#issuecomment-7786954197)
and the draft PR for the tested boundary. No merge or release approval.


# Copied FAX opening 001 and 002 — draft

The [opt-in HTTP path](docs/FAX_OPENING_PAIR.md) produces weekly v87 evidence,
a shared test-only zero-point YW31 publication and two Saved Draws. The
`native` path uses the ordinary Tour for W1 Q/Main, confirmations, Week
Transition and Saved W2. Earlier `play` copies retain package verification.
The read-only Saved review reports missing histories for 003/004 on that copy.
The separately approved fresh test path uses `history-four` to prepare 003/004
and their YW32/33 publications, then derives each Draw in its own week.
A third explicit choice, [history-seven](docs/FAX_REGULAR_ENTRY_SCHEDULE.md#history-seven),
extends the disposable history through 007. The W6 acceptance checks the
remaining 008 block. Default preparation, release ranking and full-season
acceptance remain open.

# Automatic Entry slot validation — draft for owner review

The authoritative driver resolves all Saved prestart decisions at a selected
historical week and slot, or a running legacy slot with frozen timing and
identity. A valid v87 submission preserves its historical date and cannot
create Tour membership. The copied FAX release gate still requires its own
evidence. See [the command and evidence contract](docs/PRESTART_ENTRY.md).

# Prestart v87 evidence — follow-up draft

A Saved action now needs a dated player-AI Turn Pro decision from an intact
Run Package, matching native opening identity and lifecycle policy. Replay
uses that decision's recorded model, seed, age and personal observation.
Historical applications and definitive WCs are checked individually in the
Saved reader and native Draw adoption. Opening v2 evidence alone proves
opening status only. A Main applicant below the cut keeps that application
in Qualification (§15.1). Adoption checks Turn Pro at the original application,
even if a later Qualification record exists. No dates are assigned to
existing professionals.
The legacy copied-FAX lifecycle remains insufficient for this check.

# Shared prestart Entry timing — draft for owner review

The Calendar timing service accepts versioned prestart dates. The #2080
schedule selects only the reviewed pair. A separate public event and exact
Official publication must be imported through Package preview/confirm as
unchanged historical records before timing confirmation. The new binding is
part of the Calendar saved by ordinary Save. See tests/api/test_prestart_entry.py
for isolated HTTP/SQLite examples. No actual historical player or ranking data
ships here. The v1 Run clock and legacy ranking tables retain their meaning.
This is backend preparation only. Native Draw generation, automatic eligibility,
FAX helper enablement and unattended acceptance remain separate.

# FAX pre-start plan — 11 December 2026 (Draft #2080 over #2075)

The [approved W1 plan](docs/PRE_ALPHA_FAX_REFERENCE_PREPARATION.md) can be
reviewed and stored with a disposable FAX Calendar. Planned copies report
`FAX_PRESTART_EVIDENCE_REQUIRED` and reject current-week ranking substitution
in the FAX adapters. The historical unplanned copy below has a different
evidence boundary. Shared pre-start publication, Turn Pro and Entry remain
open. Neither copy has completed a reference Edition or a season.

# FAX reference point coverage and W1 Save — 11 December 2026 (Draft #2075)

On `buuk b23afeb8`, the original 80-Edition source lacks Q awards. The
[isolated graded copy](docs/PRE_ALPHA_FAX_REFERENCE_PREPARATION.md) now checks
the physical Gold Main R32 before creating a Run and on Saved inspection.
On `5d0491ef`, real HTTP/SQLite verified 1,000 active identities, 80 planned
Editions and Entry decisions for both W1 Editions after explicit Save and API restart.
`FAX-ACCEPT-WT-001` and `002` stop at `application_validation_policy_unresolved`.
The owner approved [pre-start timing](tests/support/fax_reference_opening_v1.json)
for both test Editions. Historical publication, Turn Pro and automated Entry
validation still need shared implementation.
The copy has no played Editions or signed season yet.
