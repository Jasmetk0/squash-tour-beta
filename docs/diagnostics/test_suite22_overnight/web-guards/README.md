# Preview identity and persisted Entry decisions

These are additional frontend component contracts over synthetic client responses in jsdom.
The three affected test files use the same production UI as before. No production, selection, dependency, sporting or persistence code changes. The test client does not contact a server or write a real Saved history.

## Cases and controls

| Guard | Earlier ambiguity | Added check |
| --- | --- | --- |
| ATP Setup fingerprint, both Admin routes | The combined stale-head description never changed the source fingerprint | Keep the current head. Vary only the last hex digit of the 64-character fingerprint. Check the approval control, the confirm button before and after a click and the absence of confirm or Save calls. The matching control enables explicit confirmation |
| Preview revision | Both the branch and clean Working Draft previously disagreed at once | Hold Draft and preview equal while only Branch disagrees, then hold Branch and preview equal while only the Draft base disagrees. Check each failure independently on the shared ATP page |
| Existing stale preview controls | A valid preview also has a disabled confirm button before approval | Explicitly check that approval is unavailable and no Save was requested, retaining both original assertions |
| Persisted populated Entry slot | The existing negative supplied only an empty proposal | Keep a populated proposal and mark it persisted. Require the existing-slot warning, no approval or commit controls and no call to apply |

All original test lines remain in order. The new revision contains seven additional cases and strengthens two original cases. It does not redefine the product's handling of stale data.

## Reproduction and evidence

[Paired trials](web-evidence-v2.json) record 23 launches, including exact filters, shuffle seeds, test names, expected failure sites, CPU, peak RSS, block counts and SHA-256 digests of the reports. Each altered source was confined to a private export and restored. Both pins used Node 20.20.2, npm 10.8.2, Vitest 4.1.12, the same dependency tree, one worker, fresh processes, isolation and no cache.

| Git revision | Order | Passed | Wall s | CPU s | Peak KiB |
| --- | --- | ---: | ---: | ---: | ---: |
| `642e209574408af660c8c44713e6e6133812aad9` | F K A | 18 | 11.972 | 9.295 | 148372 |
| `636ed1fb5839bab7e8b961935228d25c9e025ea3` | F K A | 25 | 12.564 | 9.701 | 154380 |
| `642e209574408af660c8c44713e6e6133812aad9` | A K F | 18 | 10.347 | 7.929 | 149620 |
| `636ed1fb5839bab7e8b961935228d25c9e025ea3` | A K F | 25 | 12.895 | 9.969 | 153096 |

F, K and A denote the Entry freeze panel, ATP Calendar reference page and ATP reference page. Three unchanged validator cases passed on both revisions. The [TypeScript check](typescript.json) passed and an additional [joint launch](all-guards.json) passed all 28 cases on the new revision. Both ran in the actual isolated checkout. No elapsed or runner-time saving is claimed.

All seven single-fault experiments survived the relevant original tests. The candidate rejected all seven with ten expected assertion failures across those experiments. The independent [review](web-00749.json) verified the first five faults and identified the coupled revision comparisons in the [intermediate candidate](web-evidence.json), `00749db8055a0f37d62f2ffab5aa906c2c959b20`. Both single-comparison omissions survived this intermediate candidate. The two new cases identify them separately. The preliminary low-priority attempts with unrelated failures are preserved. The final paired series used normal priority and unchanged timeouts.

```bash
cd web
node node_modules/typescript/bin/tsc --noEmit --pretty false
node node_modules/vitest/vitest.mjs run --maxWorkers=1 --no-cache \
  src/components/RunCurrentEntryFreezePanel.test.tsx \
  src/pages/admin/ATPCalendarReferenceApplyPage.test.tsx \
  src/pages/admin/ATPReferenceApplyPage.test.tsx \
  src/api/atpReferencePackages.test.ts
```

A fresh server-side acceptance and a real browser remain separate obligations.
The review and test measurements apply only to their recorded revisions. Reverting the three test diffs and this evidence directory restores the original suite.
