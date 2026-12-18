# Managed Gen II Tour action inspection: client contract proposal

Status: private Admin endpoint candidate, not an activated browser mode. The
existing browser continues to request full Tour inspection. No change to
Viewer, Manual careers, public endpoints, defaults, or command policy.

## Wire contract

GET `/admin/gen2/runs/{run}/branches/{branch}/calendar-tour/action-inspection`
takes no query selectors. It returns
`gen2_calendar_tour_action_inspection.v1`, a separate read shape, with
`action_state` and the singular `current_ranking` instead of `state`. It
does not serialize the historical ranking collection, receipts, transitions or
the nested full-authority schema marker. Live controls and evidence, current
ranking, authentic Saved HEAD, Working Draft version, checkpoint and Tour
fingerprints are derived under the same guards. The Managed wrapper returns
the normal `X-Gen2-Managed-Snapshot` under the same branch authority. The
endpoint does not bypass hydration, validation, closed-edition/season evidence,
or physical read consistency. The existing Saved APIs remain the history source.

## Why there is no client switch in this candidate

`web/src/api/gen2ManagedTour.ts` returns a full `TourView` today; that schema
requires historical rankings and transitions. Inserting fabricated empty
histories, a singleton `rankings` list, or rewriting the new schema discriminator
would make a partial read look like complete history. This is especially unsafe
around `confirmedSavedTourView` in `calendarTour.ts`, which requires real
transitions to reject a shortcut across a season boundary. It must never receive
the action shape.

Making only `ManagedTourCareer.tsx` load the action endpoint is incomplete:
Execute, Save and Restore refetch in `gen2ManagedTour.ts`, Fork checks both child
and parent through `gen2ManagedFork.ts`, and the edition-draft commit lane
refetches directly in `ManagedEditionDrafts.tsx`. Those paths would silently
switch to the full DTO. Saved and post-draw helpers also currently accept the
full type despite using only scope/position fields. This is a separate,
cross-lane client change, not a safe query-only switch.

## Safe next slice

1. Define separate validated wire discriminators, and an explicit Managed live
   position type shared by both modes: exact Run, selected and sporting Branch
   where present, Saved HEAD, Draft version/saved flags, existing fingerprints,
   week, editions, players, blockers and live evidence. Expose current ranking
   separately from the transport: legacy chooses its latest existing
   publication; action requires exactly one matching current publication.
   Narrow Saved/post-draw helpers to the fields they actually verify. Do not
   optionalize complete history or pass the action response through the legacy
   full validator/Save shortcut.
2. Keep read mode on the validated Managed position. An explicit, exact
   Managed-only page selector such as `inspection=action-v1` can select the
   mode for a single open page; duplicate or conflicting selectors are
   invalid. Remount or invalidate the whole position (including all pending
   reviews and in-flight reads) when the Run, Branch, profile or mode changes.
   Do not reuse a previous position while the new response is loading or after
   a validation error. Never silently request full after an action failure.
3. Centralize live refetch from the existing position and mode. Use it in
   Execute, Save, Restore, edition-draft operations and both Fork verification
   reads, keeping each existing postcondition. Validate schema, scope, nonempty
   head, a single exact snapshot token, fingerprint shapes, Draft state,
   calendar/week, blocker arrays, and required current-ranking fields before
   arming controls. Leave Preview/Execute/Save/Restore/Fork requests, exact
   tokens, receipts, CAS and historical endpoint behavior unchanged. Do not
   propagate the mode into Saved and public routes or persist it as a default.

## Acceptance before enabling that selector

- Prove the legacy page still requests only full inspection; one exact opt-in
  requests only action inspection, including after every command and
  recovery-path refetch. Wrong/ambiguous DTO, token, scope or selector disables
  controls, with no fallback. Changing branch/mode while a read is delayed
  must not install the old result or rearm its reviews.
- Compare the two modes against one signed synthetic career across clean HEAD,
  dirty Draft, and Save. Match displayed controls, blockers, results, current
  ranking and warnings. Prove Preview equivalence; run one real Execute/Save,
  then Restore/Fork and edition-draft recovery, verifying unchanged receipt,
  token, identity and Saved-lineage acceptance. Include stale token, missing
  ranking and malformed mixed-schema negatives.
- Open Saved ranking, sport/match history and an archived season from action
  mode; verify the pages use the appropriate separately authenticated Saved
  sources. Do not show absent history as empty.
- Measure end-to-end route/browser latency and resource use with the real client
  on the pinned synthetic checkpoint before proposing default use. Native
  response-size/GET gains are not a Managed/browser or steady-state speed
  measurement.

## Linux evidence, 2026-12-18

- Native loopback through in-process ASGI, exact read-only synthetic 1,000-player S2 W18 copy: full/action/action/full response sizes were 21,434,199 / 1,246,999 / 1,246,999 / 21,434,199 bytes (94.18% smaller). GET wall times were 6.939 / 3.541 / 3.128 / 3.951 s (median full 5.445 s, action 3.335 s). This is a four-read comparison in a shared process, not a cold-start, browser, or network result. The first full read can include cache effects.
- Each arm agreed on live identity, signed fingerprints and all fields retained by the documented projection. The input checksum and Saved/Draft state did not change; the full response remained byte-identical.
- The signed local Managed HTTP witness uses the checked-in synthetic profile inputs (include `config/` in sparse checkouts). It validates actual clean and dirty SQLite career reads, one token, no-store, identical Preview and no DB/WAL writes from reads/Preview. Its only Execute is explicit fixture preparation.
- This is a separate read endpoint, not a browser rollout. No CI dispatch, default switch or supported production latency claim.

### Decoder foundation — not wired to the browser

The separate frontend decoder validates a distinct v1 wire schema, exact
Run/Branch and optional already-reviewed snapshot, immutable sporting branch
alias, current published ranking and Draft identity. It does not manufacture
full-history arrays or enable actions from an uninitialized response. The
signed substrate remains server-owned; a client check does not grant authority.

On local source `0ff63d8288161ebc134f0aeb37d21966396cf7da`, the optional
one-run bridge passed: real signed synthetic Managed SQLite/HTTP produced W1
clean and W2 dirty bodies plus headers (13.1 s shell elapsed), then the
exact TypeScript decoder accepted both (0.9 s). Same Saved Head, Draft +1,
rotated token, matching current ranking window. The focused decoder-only suite
passed six tests and strict TypeScript checking before the bridge. No capture,
browser routing, production configuration or default is included.

To reproduce, request an owned fresh pytest base directory and enable the
synthetic capture only while running
`tests/api/test_gen2_managed_action_projection.py` with
`SQUASH_CAPTURE_SYNTHETIC_ACTION_WIRE=1`. Then pass its resulting
`managed-action-wire.json` path via `SQUASH_SYNTHETIC_ACTION_WIRE_CAPTURE`
to the single `gen2ManagedActionInspection.signed.test.ts` Vitest test.
Without that opt-in input ordinary frontend tests do not create a server or
read a saved career. Do not commit captures.

### Combined renderer/authority foundation (04:47 Prague)

On exact local source `f646e2c051508469f1823f60a4e1b403271101c1`, tree
`a884a475028f8b309bc1a8bfe7c9d2b92b5568eb`, existing managed commands use
a narrow typed position and the current renderer consumes only the latest
ranking, not an array of historical rankings. Saved reads still require
their separately verified scope and revision. All existing command/Save,
Restore, Fork and draft requests, postconditions and exact refetch paths
are unchanged; the actual browser intentionally still uses the full GET.

- Locked TypeScript/Vite production build, 45 focused frontend tests across
  four files, and the exact optional signed-wire decoder check passed.
- The real unmodified browser scenario with Chromium, Managed Admin and
  SQLite passed in 85.19 s. It played two qualifiers and nine total
  matches, followed the actual qualifiers into Main, verified W5 ranking
  awards, Save and cold reopen, and reviewed a separate fork with original
  branch history unchanged. This is regression evidence for the ordinary
  full read, not a browser rollout or performance check for compact mode.
- The first combined local compile found sparse checkout omissions, then
  missing Node declarations for the optional test harness. A complete web
  checkout and the existing test-only Node shim resolved those failures.
  No new runtime dependency, permission or default was introduced.

### Strict read model on actual restored, forked and published data

Exact source `049fe4124bb053c9d936fac567e2b604918915fb`, tree
`59f5c7990b6e9190d6089e04bb5bf88e8e50486f`, integrates the independently
tested auxiliary, roster/draw, slot/conflict and Edition display decoders.
One explicit experimental same-origin GET is available to internal callers;
it rejects a foreign or ambiguous snapshot and has no automatic Full
fallback, write or route mounting. Its ready result exposes live authority,
the single current ranking, and checked display fields, not a faux full
Tour history. The ordinary browser still calls the standard full GET.

- On a physical copy of the already-tested synthetic browser fixture,
  actual signed Managed HTTP returned an independently scoped restored W4
  primary and inherited W4 Fork. Both selected positions had 16 players and
  ranks, one actual Edition, eight Main slots, and no published results in
  the selected W4 projection. Next slots were 2 and 3 respectively.
  The older published W5 remained immutable in the primary's Saved lineage.
  Full and compact accepted shape, scope, token, fingerprints and inputs
  checked exactly. Original source and disposable copy's DB/WAL bytes were
  unchanged. One copied HTTP proof in 16.4 s, then TypeScript confirmation.
- An independent generated two-qualification-round fixture really played
  six matches, Saved W5, cold reopened and completed its existing replay
  check, then its published DTO capture produced six matched rows and
  seven ranking awards in the same strict display decoder. Python 1 passed
  in 27.51 s. This is not the restored fixture and not a claimed W5 read
  through the live Fork.
- Integrated TypeScript checks: 26 focused tests across seven files,
  three actual restored/Fork capture tests, one actual published capture
  test, and full TS typecheck against ES2020. An initial ES2022-only array
  shortcut in the optional test was replaced without changing application
  behavior; the exact corrected Fork test and ES2020 check both passed.

No private/generated DB, capture, token or per-player wire output is
published. Recommended next work remains a separately scoped, mode-stable
browser acceptance; the API speed measurements do not install that mode.

### Actual Chromium loopback wire experiment (05:07 Prague)

Two independent local processes opened separate read-only disposable copies of
the same owned 235-revision, 1,000-player synthetic S2 W18 state. In each,
Chromium loaded the loopback health document and issued Full / Action / Action /
Full GETs. The browser timed response headers, the transfer, and then parsing;
projection/attestation time is outside the reported ready-JSON measure.

| Median over four warm GETs per arm | Full | Action |
| --- | ---: | ---: |
| Body bytes (identical within each arm) | 21,434,199 | 1,246,999 |
| First response headers | 5.400 s | 3.742 s |
| Body available | 5.439 s | 3.748 s |
| JSON parsed | 5.561 s | 3.757 s |

Warm JSON median was 32.45% lower, with the unchanged 94.18% fewer bytes.
Both blocks agreed on the normalized projection digest and exact Run,
Branch, Saved Head and sporting/checkpoint fingerprints. Full and compact
body SHA-256 values were stable, no mutations were attempted, and the original
and copies' SQLite bytes were verified unchanged. First Full calls can include
cache warming. The actual wall-time arms overlap, so this is not a guarantee
for every request. Startup was 65.05 s and 64.59 s respectively and is **excluded**:
the optional read does not accelerate opening the retained signed state.

This is actual browser Fetch + JSON against the native loopback API, not
network, full Managed UI, FAX, ATP, or Windows performance. No browser route
was switched. The first block used the same Chromium script in an ephemeral
driver. The second used the tracked guarded reproduction
`PYTHONPATH=src:. python -m tools.gen2_controlled_bench.managed_action_browser --synthetic <path-to-generated-fixture>`
on exact source `2ec0ad740d32a156725221792eb1a73430251e37` (tree
`be9ed1388bf1c1c134ac45bd5dda0ca8b0b72352`). The harness only accepts the
exact generated fixture, needs local Chromium/Node and rejects a wrong
checksum, an active journal or low RAM/disk before opening the server.
[Recorded metrics and attestation hashes](GEN2_MANAGED_ACTION_BROWSER_ABBA_20261218.json);
no response bodies or stored career bytes are checked in.

### Separate read-only browser pilot (05:13 Prague)

On a separate integration leaf, the exact query
`?inspection=read-only-v1` on a normally verified native Managed Tour
Run/Branch opens a **read-only** inspection. It does not change the ordinary
query-free route, draw eligibility, browser action defaults, private registry,
or any Viewer. It requires the exact registered Tour profile and a verified
Branch directory entry even on the primary Branch; it does not equate the
possibly newer live response head with a cached directory listing. Empty,
duplicate or unknown selectors fail closed and mount no career controls.

The pilot displays the current ranking and selected-profile evidence/next
slot, with an explicit notice for a blocked slot. It has no Preview, Execute,
Save, Restore, Fork, or history-writing APIs. Reload clears the older
display; no error or incomplete response silently falls back. Its explicit
**Open full controls** link returns to the same exact Run and Branch without
the selector. The browser section is lazy-loaded; the locked production
build emitted a separate 15.65 kB raw / 5.18 kB gzip-estimated chunk rather
than loading that implementation with the normal initial App. This is not
a default activation, a write-capable compact mode, or an opening-speed claim.

Exact local source `9f77ee2624001ee6e16a1d85ebcadd7409bc14e1` (tree
`3bcd58cacd1bbfe55a65199eba7f3261a18e4b4e`): production TypeScript/Vite
build, **44/44 focused Vitest** across existing and pilot views, plus
actual **Chromium + signed Managed HTTP/SQLite** on the owned copied
synthetic Fork (**1 passed, 12.39 s**). The browser saw the expected next
slot and ranking. It issued exactly two compact GETs (open/reload), no
ordinary GET until the explicit full-controls link (one GET thereafter),
no mutations, and rejected a duplicate selector. The checked SQLite/WAL
and catalogue hashes of both the source and the copy were unchanged.
The first two local proof attempts intentionally failed the server's
ordinary private-directory check on the test copy; the corrected test
creates all owned directories as 0700, without weakening the server.

Reproduce via the existing generated Q/Main-browser fixture followed by
`test_nonempty_generated_browser_fork_action_wire` on its disposable
`managed` output with `SQUASH_SYNTHETIC_BROWSER_ACTION_SOURCE` and
`SQUASH_SYNTHETIC_ACTION_BROWSER=1`, after local production build.
No actual career storage, captures or cookies are part of this change.

### Full local frontend acceptance of the separate browser pilot

On exact source e396b724a9717bed28010849df1ea274aaa05edc (public
5888676bc90170ef6266c47b1d9e253aa1c918fd), all six disjoint local Vitest
partitions completed: **4,369 passes, zero failures, five intentionally
opt-in signed captures skipped** across 441 distinct files. The captures
were checked separately on the same decoder code. One initial shard
could not load a tracked Viewer QA document from the sparse checkout.
Materializing that exact document fixed the test environment, not the
source; only that unsuccessful and the not-yet-run shard were run again.
The [summary](GEN2_MANAGED_ACTION_PILOT_FULL_VITEST_20261218.json)
attests the six non-overlapping actual reports. This is not a hosted
check and the pilot still does not change the query-free default.
