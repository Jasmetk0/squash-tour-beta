# FAX world design — reserved owner workspace

## Scope and owner instruction

This file applies only to `docs/fax-world-design/**`.
The root [AGENTS.md](../../AGENTS.md) still governs all other project rules.

**[DECIDED — owner workflow instruction, 11 December 2026]**
Radim reserved this FAX world / FAX Package design workspace for himself and the
continuation of the ChatGPT conversation that created branch
`design/fax-world-radim`. The user explicitly excluded other Work/Codex
workstreams from editing this work.

## Writer boundary

- Only this owning design conversation may author this folder under Radim's
  ongoing instructions. Another chat or agent needs Radim's explicit handoff
  naming this workspace before taking over writing.
- Work, Codex, Claude, general coordinators, PR-cleanup agents and other
  workstreams may read the documents, but must not edit, rebase, replace,
  cherry-pick, merge, close, delete or reassign this branch/PR.
- A general "continue", "clean up PRs", integration task or stale-PR sweep is
  not a handoff for this workspace. Keep its long-lived Draft PR open.
- Do not request automated implementation/review or assign this PR to another
  workstream. Inactivity and green checks do not authorize a takeover.
- Radim owns product decisions, handoff and any future merge.

These are explicit collaboration instructions, not a GitHub access-control
mechanism. Draft state and this file do not technically block another actor
using an account that already has repository write permission.

## Authoring boundary

Keep this design slice within this folder. The workspace holds proposed FAX
content and discussion notes; it is not a second canonical Master.
Read the current Master before each substantive new design decision.
Preserve existing DECIDED / TARGET / PROVISIONAL / OPEN / DEFERRED / LATER states.

**Owner scope clarification, 11 December 2026:** future confirmation blocks
must focus on concrete FAX Package content. The accepted B1 block mixes
general engine rules, shared default policies and FAX-specific values;
keep its acceptance and label those scopes accurately. Use general engine
decisions as referenced constraints instead of repeatedly asking the owner
to approve them as new FAX content. For example, the six-rating country
model is an engine contract; a named FAX country's values and effective
years are authored World Package content. Do not infer a storage/schema
location for a shared default from its inclusion in these design notes.

**Owner clarification, 11 December 2026 — proposal-only workspace:** All FAX content developed or confirmed in this conversation remains a revisable design proposal. Confirmation means acceptance as the current working variant, not final canon, implementation authorization, a production Package update, merge approval or release approval. A later explicit owner decision on the exact final content and its transfer is required. Existing Master decisions remain authoritative outside this workspace; recording them here as a working baseline does not revoke or change them. B2 is selected only as part of the first revisable test proposal (FAX-TOUR-BASE-001), not as final canon or implementation authorization.

Do not turn examples, assistant recommendations, fixture values or a general
request to continue into approved product decisions. Record an explicit owner
decision with its date, exact scope and a link/reference to its source.
A new user decision may supersede older canon; identify that conflict explicitly
and retain it for the next authorized Master checkpoint.

Do not modify runtime, tests, production Packages, shared fixtures, the Master,
CURRENT_STATE, ROADMAP or other teams' PRs as part of this design slice.
A later transfer to any of those surfaces needs Radim's explicit instruction
for that concrete scope. This does not block unrelated work outside this folder.

## Verification

For documentation-only work, check sources, status labels, links, ownership and
the changed-file scope. Do not run full simulation or benchmarks for prose.
If implementation is later authorized, apply the root test policy to that
separate change and preserve the source/snapshot and history invariants.
