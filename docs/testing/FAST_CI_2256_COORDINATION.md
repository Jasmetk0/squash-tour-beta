# Test Suite 2.2 / Phase 9 documentation handoff

The engineering and branch-protection decisions remain independent of engine
integration. This note does not change policy, adopt a required check, or
update either PR's head.

## Exact pages and ownership

* [#2256](https://github.com/Jasmetk0/squash-tour-beta/pull/2256) at
  `a0f19c7eec16f34934017f5c7bae97e42838821e` owns the Phase 9 coordination
  policy, including reporting terminology, protected release criteria and
  [the Fast CI design](https://github.com/Jasmetk0/squash-tour-beta/blob/a0f19c7eec16f34934017f5c7bae97e42838821e/docs/coordination/FAST_CI.md).
* [#2257](https://github.com/Jasmetk0/squash-tour-beta/pull/2257) owns actual
  Fast CI workflow evidence and the
  [adoption checklist](FAST_CI_FINAL_ADOPTION.md). It does not own the
  policy for browser/release suites or requirements for enabling branch
  protection. Neither the prior same-image probe nor a local evaluator pass
  changes the backend runner equality policy.
* Both branches touch `docs/PRE_ALPHA_TEST_POLICY.md`. A three-way
  **file-only** preview against `buuk@fa4cd02dc5227768f75b3d12d3501a40ded30a68`
  with #2256 above and #2257 candidate
  `c2bd04aa3060d1448b42970ea63da565394fe70d` produced no conflict
  and retained both the CI-reporting introduction and the Fast CI Final
  candidate section. No repository merge was performed. Recheck if the
  reviewed SHAs change.

When consolidating the docs, keep #2256's release and evidence language.
Keep #2257's precise Fast CI scope and adoption checklist, including that
docs-only indicates routing, not tested runtime. In the design note describe
the implementation as a *candidate* (emitted name `Fast CI Final`, not the
historical prose `Fast CI final`). Link to implementation and exact results
rather than restating operational gates in multiple places. Leave the suggested
cross-image relaxation as an unapproved proposal; the current evidence did
not qualify that change.

Before enabling a required check, pin the exact stabilized checkout and each
approved hosted scenario, keep the current required checks in place, and
verify the Actions source and known negative cases. No rollout is implied by
a textually conflict-free policy combination.
