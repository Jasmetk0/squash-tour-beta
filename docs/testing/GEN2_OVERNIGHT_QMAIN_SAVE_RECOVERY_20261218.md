# Native qualification: restart within real shared slots

Two additive tests changed no runtime, selection policy, or default. Each ran
on the same native product source `96a3281df54ddcb3a26aaa4657853602585dc85e`
(public runtime counterpart `6ba09bde6ef34b1a3960b78ab12d95c08bc7ca02`)
and its individual test delta. Linux, generated source-owned W52 inputs,
local HTTP and SQLite only. This branch contains both test-only deltas; their
previously separate runs must not be counted as a new combined suite.

- `c22f7af51b0da96fad7b3d29de5f23884fb3e9c3`, 1 passed in 37.32 s:
  interrupt the Save **before** SQLite COMMIT after two real Q1 matches.
  Cold-recover the exact Draft, repeat the same Execute and compare all six
  L5 table contents before/after. Same receipt and match logs; one later Saved
  child, empty journal, existing Q2 still next; five independent replay steps.
- `79902b43e5418197d8202756bc18842dffcd5ab5`, 1 passed in 68.18 s:
  mixed geometry W4 slot 2 played four ordinary Main matches and a cross-week
  Q final; Save and cold restart preserved exact head and sporting evidence,
  with only the expected process-local Draft counter reset. The next slot
  played exactly its two never-before-played match IDs. Existing rejection of
  a double-booked entrant (409), actual Q winner into W5 Main, all 15 real
  records, exclusive ranking awards and 15-step anchor-free replay passed.

Ruff and whitespace checks passed on the separate exact test sources. No
hosted run, public stored-career bytes, or operating change is involved.
