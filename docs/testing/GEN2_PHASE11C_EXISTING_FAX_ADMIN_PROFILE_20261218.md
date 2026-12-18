# Phase 11C: non-creatable FAX profile for the existing Managed Admin page

Backend-only additive contract. After listing Managed runs, a client can GET
`/admin/gen2/runs/{run_id}/existing-profile` for exactly the authorized,
operator-configured, already registered reviewed FAX. Ordinary capabilities
and the new-career dropdown do not list this profile, and Create still
rejects it. The response exposes no file path, seed, pinned review digest,
or private authority. The installed browser bundle is not changed here.

The shape `gen2_managed_existing_tour_profile.v1` identifies the same Run and
its primary Branch, the presentation profile, and a conservative scope:
Preview/Execute/Save, only the approved slot and WT004 result-confirmation
actions, and single reviewed-W3 Restore preflight. Fork, Viewer, calendar
authoring and creation are out of scope. These are control families, not
promises that a particular command is currently available: keep using the
fresh saved/draft position, current Preview and Restore preflight. A closed
or exhausted week remains blocked by the existing server policy.

Unknown or hidden Run: 404. Registered file no longer verifies: 409, without
raw storage details. No path, mode or source can be supplied by a query.
The route independently verifies the existing name/owner/storage through
the same Managed registry. Do not query it as a fallback Create profile.

Five real loopback transport tests exercise opt-in admission, the shape,
non-creatable status and fail-closed routing; positive descriptor uses a
controlled registry double. Actual 1,000-player Managed W3 backend
registration/play/restart/Restore is separately attested on b4b0efda in
the previous report. No new browser or W4/referential acceptance claim.

```bash
PYTHONPATH=src:. python -m pytest --import-mode=importlib -o addopts= -q \
  tests/api/test_gen2_managed_existing_fax_profile.py
```
