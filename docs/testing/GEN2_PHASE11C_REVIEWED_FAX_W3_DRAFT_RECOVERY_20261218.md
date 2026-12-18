# Phase 11C: explicitly reviewed unsaved next-slot recovery

An optional local operator launch may recover one exact confirmed, journaled
W3 next-slot (and nothing else). Capture the fingerprint from the owned
working slot's Admin response before restart. The operator then passes
`--recover-draft-fingerprint` with that exact value and the usual Run/source
review, against an existing private catalogue. It is not accepted at
registration or through HTTP. The old default refuses an unreviewed Draft.

The fingerprint binds the Run, Branch, immutable Saved head/root and journal
link. Cold startup first verifies the actual signed Saved prefix with no
anchor, then re-executes the original approved slot without writing. It
compares the exact canonical body and reconstructed staged components,
checks the journal again once its read snapshot ends, and exposes only the
redacted recovery status. A successful launch does not Save. A missing,
different, malformed, oversized, foreign or extra row is not recovered.
Save still requires an ordinary current position token and explicit action.

Actual dedicated proof on the existing generated 1,000-player W3 publication:
played one 8-match slot and exited before Save, refused missing and wrong
pins, relaunched with the exact operator pin and recovered matching checkpoint
and Tour fingerprints with the original Saved head still unmoved, then Saved
explicitly. A third process reopened normally after Save with no Draft/recovery
marker. Final revision `gen2-saved-42dab3f8765c4447baf054e7dcdc0015`, total
905.761 s including registration and all cold starts. Sealed source SHA-256
`f8281cde7d49ce1670d6ce61cd2b233571973ee27dddfaa88ed757852545f48d` unchanged.
18 focused admission and journal controls passed separately.

```bash
PYTHONPATH=src:. python -m tests.api.gen2_managed_fax_w3_draft_acceptance \
  --root NEW_PRIVATE_TEST_CATALOGUE --review APPROVED_W3_REVIEW_JSON \
  --name 'Phase 11C Generated Four-Edition Witness' \
  --source SEALED_GENERATED_L5_FILE --sha256 APPROVED_PRIMARY_SHA256
```

This witness opts in after stopping the server cleanly, before Save. It
does not simulate OS power loss, auto-recover multiple journal entries,
claim existing GUI support or extend the reviewed sporting scope.
