# Phase 11C: reviewed native FAX in the ordinary Managed Admin backend

Runtime SHA: `b4b0efda8e4ef5d168125c8711ecb1a73f5602a3`. Private, operator-configured,
loopback registration of one exact sealed W3 publication, not a generic HTTP
import or creatable profile. An absent configuration never exposes this Run.
The normal Managed catalogue and Tour Snapshot/Preview/Execute/Save/Restore
routes are reused. Readiness waits for semantic admission, with live HTTP
deadlines unchanged.

Actual local proof: generated 1,000-player four-edition release-test world,
W3 publication at sequence 33 from a new physical Run (not the older physical
artifact or substitute history). Closed input SHA-256
`f8281cde7d49ce1670d6ce61cd2b233571973ee27dddfaa88ed757852545f48d`,
24,117,248 B, unchanged after the full proof.

- Registered exact source in a fresh private catalogue; wrong or foreign
  owner and out-of-scope routes rejected, including Viewer/Fork.
- The ordinary route executed and Saved the eight slot-1 matchups; stale
  tokens could not issue new writes, exact retry returned the same receipt,
  and switching to a separate manual Run while a Draft existed was refused.
- Separate server start reopened the Saved result. Append-only Restore
  returned to the exact authenticated W3 publication without removing the
  previous future; fresh command IDs repeated the same eight slot-1 matchups.
- Another cold start reopened the redo. One new slot played eight distinct
  matchup identities and Saved revision
  `gen2-saved-60e3cd83aa9245df91107ceb2dffa809`, root
  `e1d3c3229b412960011f61d65a5597338daf39ee278a31a7622fcf50dd5ca79a`.
  Launching the default backend hid the FAX registration and kept the
  ordinary manual Run available.
- 20 focused registry and admission controls green, separate from the live
  run. One older stock profile-list assertion already omits two profiles
  on the unmodified baseline; not rebaselined here.

CPython 3.11.18/Linux: initial registration + first full startup 441.456 s;
subsequent full cold starts 251.046 and 242.719 s. Warm slot Preview
0.853–0.905 s, Execute 2.785–3.410 s, Save 0.229–0.462 s. Restore 2.826 s.
Whole witness 1040.465 s, peak child RSS 1,039,660 KiB; 26,218,496 B across
the final catalogue including the companion manual Run. These are one measured
run, not A/B improvement statistics. Long cold readiness is a product blocker.

```bash
PYTHONPATH=src:. python -m tests.api.gen2_managed_reviewed_fax_acceptance \
  --root NEW_PRIVATE_TEST_CATALOGUE --review APPROVED_W3_REVIEW_JSON \
  --name 'Phase 11C Generated Four-Edition Witness' \
  --source SEALED_GENERATED_L5_FILE --sha256 APPROVED_PRIMARY_SHA256
```

Not covered: existing browser UI profile resolution, W4 or beyond, original
reference data, stock/Viewer fallback, ordinary FAX Fork or automatic
recovery of an unsaved journal. Keep existing-profile presentation separate
from the Create profile list; a future frontend change should query only the
exact admitted Run, and enable only actions the scoped backend supports.
