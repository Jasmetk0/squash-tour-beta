# Phase 13 — FAX source prerequisite diagnostic, 18 December 2026

**Read-only, no sporting default or source changes.** Based on #2270 exact head `42719e17f0b8268fdfbb353dd0300fca580bf514`, implementation `a9c2f603e8a1169bc7818c98137b483e43cf96bf`. The existing full audit output schema and gate exit behavior stay unchanged. Operator may now request a distinct summary:

```bash
PYTHONPATH=src:. python -m tools.audit_fax_native_playability --canonical-summary --output /tmp/fax-source-summary.json
```

[Verification 50379160671](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50379160671), verification-only head `497c376f353c46c0fc5e9d600e7129026d046122`: **11 passed in 0.79 s**; summary actual checked-in source, expected nonzero legacy gate exit, checked-in inputs unchanged. Source calendar fingerprint `e2150e66eef92943b56b2d22f3de26b8fe6c161669bd5d24c770c516f560e197`.

| Source template | Editions | Expected matches on full play | Missing physical Ranked award inputs | Additional shared Calendar gap |
| --- | ---: | ---: | ---: | ---: |
| Gold 24 | 40 | 1,400 | 40 | 40 |
| Platinum 32 | 40 | 2,040 | 40 | 0 |
| Total | 80 | 3,440 | 80 | 40 |

- Missing actual physical qualification stages: winner 80, final 80, semifinal 80, qualification_round 40. Additional shared Calendar qualification_round gate on Gold is a separate requirement, not a fictional extra round. No invalid supplied values found. Do not waive the shared gate or invent a stage award.
- No explicit native announcement field in the source snapshot; two W1 editions lack any preceding in-Run week. This is a source-field diagnostic, not proof that the later canonical signed setup cannot announce them. Actual announcement/Entry authority needs independent review.
- Legacy v2 probe still blocks 80/80, separately from canonical Q/Main capability. Its limited 4/8 Main geometry is not the newer executor. The old W2 bootstrap timing assumption blocks four. Expected matches are geometry, not results.
- Master PAQ-096 / numerical qualification tables remain product decisions. `tests/api/fax_reference_points.py` already contains **test-only** Gold 40/20/10/5 and Platinum 70/35/18/9 calibration (Q winner/final/semifinal/round). Gold's fourth value is test input for shared gate only, not a physical round. The existing permission applies to isolated test registry only. No proposal applied to authoritative package, registry, Master, or release.
- Positive reviewed W3 source replay and W4+ progression are separate gates; neither this summary nor the passing four-overlapping-edition synthetic contract certifies the full 80-event reference, 25 seasons, ATP or release.

## Integration incident

#2270 actual merge checkout `2592d28e8d5a28f70a8ddd4db599b329de9551e3`. Fast CI [50376891118](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50376891118) attempt 1 failed at the focused preflight checkout (three connection refusals, Git exit 128); backend preflight passed 477 cases, exact collection 5,901, frontend and security passed. Shards not executed because required focused preflight failed. One failed-only retry requested; attempt 2 again failed at checkout (HTTP/2 CANCEL/bad pack header, two HTTP 503s). No code assertion from that job ran; no additional automatic retries or lowered gate. GitHub reran some dependent/upstream successful checks as part of retry, not a separately requested full-matrix run.

Independent [four overlapping editions workflow 50376890832 attempt 2](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50376890832/attempts/2) recovered from initial checkout connection failures: one actual HTTP/SQLite overlapping-Edition test passed in 205.77 s (one deselected), artifact 17263640934. Other exact-head workflow successes include Viewer browser, two native signed seasons, hybrid platform, preserved Saved archive and selector audit. This does not substitute for the pending exact Fast CI matrix. Keep #2270 HOLD; no merge.
