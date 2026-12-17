# Test Suite 2.2: runner drift experiment (not a CI check)

[Run 49895936804](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49895936804)
completed all 13 critical shards, but the aggregate rejected 3, 6 and 7: collection
reported Ubuntu 26.04 image 20261129.15.1; those shards reported
20261214.36.1. The archived reports matched on checkout, lock, installed versions,
settings and Python/pytest/SQLite version strings. They did **not** establish
that the runners were equivalent; no game assertion failure was observed.

| Candidate | What it controls | Cost and remaining risk |
| --- | --- | --- |
| Fixed Debian 12 / CPython 3.11.18 OCI digest | Immutable Linux amd64 userspace, exact Python binary and bundled system tools, hash-locked wheels | Pull/startup and image refresh ownership; a container shares host kernel, CPU, mount, quotas, timing, and Actions infrastructure. Debian behavior may differ from Ubuntu, including disk-full, SQLite and subprocess fixtures. A pinned Ubuntu runner label alone does not pin the build. |
| Reviewed host compatibility | Runs natively and can tolerate a **specifically qualified pair** without an image pull | Must prove the actual pair on the same checkout; reject new images, missing detail or drift. A handful of hashes is not enough to assert transitive libraries, runtime behavior or valid performance comparisons. Reference stays exact-image until a policy is reviewed. |

I would compare both before choosing a production strategy. If native used
runtime changes and fixed userland stays stable, prefer fixed userspace, subject
to proving the required contracts on it. If both pairs land on the same
host-image version, the result is only a same-image control; do not loop
reruns or use that result to accept historic or future mixed images. Nothing
changes the aggregate or run identity on this branch.

## Run only after owner approval

[GitHub requires a manual workflow to exist on the default branch](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch).
The candidate file is **prepared, not a registered dispatch target**. Do not
merge it for registration. If not previously registered, propose a separate
diagnostic-only patch/event for one approved push to a uniquely reserved
diagnostic branch, limited to that exact branch, with a matching expected
checkout and confirmation of the other workflow push filters. Do not add a
broad push or pull request trigger. Review this as a separate approval,
including the exact ref and commit. If registered, supply the allowed ref and
its full commit as <code>checkout</code>; a mismatch fails before any checkout
or test. With the optional control enabled, the budget is at most two
8-minute GitHub jobs; each runs two focused tests natively and in the pinned
control, not the Fast CI matrix.

Compare the JSON artifacts from the same authorized run and attempt on the
exact checkout under the existing locked venv:

    python -m tools.probe_fast_ci_pair compare RUN ATTEMPT CHECKOUT \
      sample-a/native.json sample-b/native.json \
      sample-a/pinned.json sample-b/pinned.json --with-pinned

Without the OCI control, supply only the two native JSON files. The compare
command reports exit 0 only for bounded cross-image agreement across the
requested modes, 1 for same-image or runtime divergence, and 2 for missing,
invalid, stale or mismatched evidence. If one mode differs and the other agrees,
look at their separate status in the JSON rather than the exit status alone.
The probe deliberately emits no paths, secrets, SQLite data or production
acceptance artifact. Reports are diagnostic, not an attestation; a comparison
must not automatically populate any trusted list. Existing node roster,
checkout/base/run/lock checks, exact image provenance and skip policy are
unchanged.

Before any host-compatibility policy, review both observed image revisions
and capture comparable **transitive** used native libraries, runner inputs,
verified artifact identity, exact decision scope and negative witnesses for
missing/mixed proof. Before switching to fixed runtime, qualify the
container under those same boundaries, including file/volume behavior and
subprocesses, then repeat the exact final-tree matrix once approved.
A supported rollout needs both green execution and independently verified
coverage; neither historical telemetry nor a diagnostic is a substitute.

References: [published GitHub runner images and image version logs](https://github.com/actions/runner-images#image-releases),
[GitHub container job scope and shell](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/run-jobs-in-a-container),
[Docker Official Python images](https://hub.docker.com/_/python).
