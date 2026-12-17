# AI coordination and review

**Effective 16 December 2026** · [Master §36.10](../SQUASH_ENGINE_MASTER_VISION.md) · [Current assignments](coordination/ASSIGNMENTS.md) · [Prior handoff in full](AI_REVIEW_HANDOFF_EVIDENCE.md) · [Continuity register](coordination/CONTINUITY.md)

## Ownership

Default lead model Sol High; reserve greater effort for a specific justified analysis or implementation. Use SonarCloud and CodeScene as advisory inputs. Check actual required checks and validated defects. Prioritize integrating existing deltas and preserving expiring references.

Radim sets product direction, transfers briefs and authorizes merges. The lead verifies the live repository, chooses one integration path, owns shared interfaces and conflicting files, reviews returned changes, and records the next decision. A specialist implements one bounded result or performs an explicitly read-only review. Do not assume another chat has received a brief or started work.

1. Check the current base, PR head, open branches and latest handoff. Reuse an existing branch when it already owns the work. Verify which environment actually runs and identify interpreter, dependencies and browser before relying on it.
2. Reserve a scope in the existing tracking issue or PR when work starts. Record who writes each shared file. Hand back conflicts to the lead. Do not launch a second implementation or repeat a costly run while the first is active.
3. For each task record outcome, exclusions, owned paths, dependency SHA, branch, acceptance commands, rollback and sensible model effort. Use a disposable checkout, immutable source copies and synthetic public fixtures.
4. Publish one concise evidence update per material checkpoint. Preserve negative results and link replacements. On interruption or allowance exhaustion resume from the same exact branch/PR tip with the last actual test evidence; do not start a parallel clone of the task. Prepare a Codex prompt only for actual delegation/handoff; use the lead directly when it is adequate, and no model or external tool is a mandatory dependency. Archive instructions in old prompts are historical context.
5. The lead independently checks the diff against the real target, review findings, permanent regression coverage and actual test logs. Recheck after base drift. Only Radim decides whether to merge.

## Return format

- Outcome and player-visible consequence. PR, branch, base, head, tested checkout and any overlay.
- Changed paths, input versions and controlled data boundary. Explicitly identify out-of-scope paths.
- Commands or run/job links. Separate pass, skip, failure, cancellation, pending and unexecuted. For timing include host, workload, repetition order, wall/CPU, memory, storage, integrity checks and variance.
- Open findings, rollback, first next step, files released and decision needed. No private payloads or credentials.

## Reusable task brief and review checklist

Before a merge recommendation:

- Verify exact head/base, ancestry, own delta and complete `buuk` diff.
- Inspect configuration/data changes against the trusted base, including changes
  inherited from a predecessor; inspect unstaged and staged changes after tests.
- Check immutable Saved/schema/hash compatibility, source ownership, explicit
  Save, exact retry, rollback and genuinely exercised restart/replay/fork paths.
- Check simultaneous inputs, chronology and then-public AI knowledge.
- Require the relevant final-head checks to execute successfully. Keep local,
  component, HTTP/SQLite, Chromium and full-season evidence distinct.
- Record an author's adversarial pass honestly; do not call it an independent
  second-AI review. Use an actual independent reviewer when available/justified.
- Merge belongs to Radim. Sonar/CodeQL are evidence, not product authority;
  document a validated false positive rather than hiding a real finding.

Fast CI adds a final tracked-worktree guard to its backend, Python-3.12 security
and frontend jobs, including failed test runs after a successful checkout. It
checks the repository root even from `web/`, and catches staged/unstaged writes.
It does not detect a bad value already committed in HEAD, audit untracked outputs,
or cover the separate acceptance workflows; it complements review and isolation.

## Prompt to paste into a NEW Claude Code chat

Historical anchor for older links. [November trial prompt and ledger](AI_REVIEW_HANDOFF_EVIDENCE.md#prompt-to-paste-into-a-new-claude-code-chat). The dated queue is inactive.
