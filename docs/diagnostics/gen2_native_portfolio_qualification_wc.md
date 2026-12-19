# Native Gen II portfolio — reviewed initial Qualification WC

Stacked candidate after #2293. Edition v7 opts into the existing canonical Qualification WC authority and Draw Input v13. No change to prior Edition schemas or draw algorithms.

## Source and execution

* Main WC remain distinct from Q WC. The initial ordinary Q admission cut reserves the explicit Q places; the complete frozen ranking/application pool after Main WC is retained for nominations and reserves.
* Q nomination unavailability does not withdraw a valid ordinary application. A player already accepted directly or in Main cannot occupy a Q WC place. Missing eligibility, out-of-range review positions, duplicate nominations or exhausted reserves fail closed.
* Explicit identity-review data is supported. Because the Run identity and the lifecycle/NR order depend on its actual creation inputs, a pre-generated list of identities from another Run is not a generally valid source.
* The opt-in `reviewed_initial_wc_field_positions.v1` review format therefore supports explicit one-based ordinal nominations and reserve order. Main positions refer to direct Main followed by the frozen Q/below-cut pool before Main WC. Q positions refer to the Q/below-cut pool after Main WC. Main ordinal review cannot imply a withdrawal; Q unavailability affects nominations only. The operator label and reason are frozen in the owned package; the canonical authority stores the materialized player identities, not a mutable later ranking lookup.
* This ordinal review is a configurable deterministic engineering/test policy, **not** the final tournament AI or calibrated sporting policy. No package is silently opted in. Historic draws continue to replay from their own versioned input.
* Actual Draw binds the exact Q WC authority and resolved players through the existing canonical draw compiler. The receipt and replay verify the source capacity, authority fingerprint and exact Q entrants. The earlier concrete-availability Final Commitment report is preliminary and explicitly marks pending Q WC allocation; actual Draw rechecks the final selected participants.

## Scope

All 75 ordinary FAX v0.3 Editions use four Q WC and binary Q sections. The exact combined Main/Q capacity matrix is structurally checked. Full season playability, AI nominations, dynamic later withdrawal/repair/fallback, padded Q WC, and public forecast combination are not established by this slice.

Evidence is recorded in PR #2294 and isolated Actions runs. Local executor provisioning was unavailable; no external release, integration merge, or mutation of existing saved careers is requested.
