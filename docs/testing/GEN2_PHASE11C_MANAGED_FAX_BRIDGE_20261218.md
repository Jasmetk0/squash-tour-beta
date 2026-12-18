# Phase 11C: explicitly reviewed FAX in the Managed Admin catalogue

Local experimental candidate. This branch retains all ordinary Managed request
position checks and the W3 pilot's exact source/replay guards. An explicit local
launch may register one closed and SHA-pinned four-edition W3 publication into
a private Managed catalogue; no HTTP profile can create one. Registration uses
the existing atomic catalogue transaction, an isolated verification copy, and
independent semantic replay before publication. A later launch can reopen the
managed copy with the same review and exact name, without the original source.
The first reviewed FAX cold read completes before service readiness rather than
raising the ordinary command timeout.

```sh
PYTHONPATH=src:. python -m tools.serve_gen2_managed_reviewed_fax CATALOGUE \
  --review REVIEW.json --display-name "EXACT REVIEWED NAME" --port 8765 \
  --source SEALED.sqlite --source-sha256 EXACT_SHA256
```

On a subsequent launch omit the last two source arguments. All options are local
operator configuration; no source path is accepted from a browser. The
validated copy appears via the normal Managed catalogue and branches routes.
No Viewer, Fork, W4, unsaved-draft cold recovery or default exposure is intended.
No frontend change or GUI proof is asserted.

Initial test checkpoint: ten focused cases passed (real local catalogue refusal,
wrong digest, sidecar, dormant opening and public create-profile rejection, plus
existing W3 controls). The existing stock catalogue test also fails on the
unmodified baseline at the stale exact public profile-list assertion
(`synthetic-w52-entry-portfolio-v1` and `synthetic-w52-auto-entry-v1` already
present). This cut doesn't rebaseline it. Positive real W3 Managed play
and Restore still pending at this checkpoint.
