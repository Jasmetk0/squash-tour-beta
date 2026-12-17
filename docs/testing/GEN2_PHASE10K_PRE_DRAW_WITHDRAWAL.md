# Gen II · explicit replacement from signed pre-Draw reserves

The reviewed staged automatic W52 Q/Main Edition now accepts an **optional**
manual batch after its frozen Main and Qualification decisions, on its exact
Draw week and before Draw. This is separate from the recurring Portfolio,
post-Draw replacements, and previously supported group W/O. It does not change
old command requests, receipt bytes or replay output when unused.

The existing Calendar Tour Preview/Execute/Save API takes action
`resolve-live-entry`, no top-level Edition, command ID
`native-entry:<edition-id>:pre-draw-withdrawal`, and data:

```json
{
  "schema_version": "native_qmain_auto_entry.v1",
  "edition_id": "<owned-reviewed-edition>",
  "stage": "pre-draw-withdrawal",
  "withdrawals": [
    {"player_id": "<current-signed-applicant>", "reason_category": "illness"}
  ]
}
```

Preview is read-only. Execute is explicitly confirmed and creates a draft;
Save authenticates the reason/category, signed pre-Draw HEAD, and both
the original and repaired field. The batch is canonically sorted and
duplicates, unsupported or foreign applications, another withdrawal or an
already-drawn Edition are rejected. The following Draw revalidates the
saved predecessor evidence and its original ranking/applications, then
binds the signed withdrawal receipt to the Draw. A real exception or
retirement that would change eligibility is not inferred by this operation.
No player action or private medical detail is synthesized.

The same Official Tournament Ranking snapshot determines Main promotion and
Qualification reserve replacement. If no real eligible reserves are left, the
existing signed insufficient-applications outcome is retained, with no
fabricated players, match or alternative geometry.

**Boundaries:** No automatic sanction or arbitrary reserve ordering, no
ordinary graphical Admin withdrawal control, no portfolio withdrawal, no
post-Draw slot repair or knock-out W/O. This reviewed synthetic source has
zero WC capacity. Existing Wild Card authority correctly requires an exact
field/version and resolved WC allocations for a WC-capable Draw. Lucky Loser
authority requires actual qualifying-loss eligibility and a later vacancy,
not a vacancy before either draw; neither is repurposed as this reserve.
Do not infer WC, Reserve WC, LL, or post-Draw replacement support from this
implementation.

**Next versioned adapters, not product claims:**

- For an edition with reviewed WC capacity, bind
  `TournamentWildCardAuthorityBuilder.build` to the repaired field hash and
  its exact sequence before calling `TournamentDrawInputAuthorityBuilder.build`.
  Preserve the ordered reserve offer/eligibility history; once Draw is
  already signed, the distinct
  `TournamentPostDrawWildCardRepairAuthorityBuilder.build` path and its
  cutoff evidence are required.
- For a real post-Qualification Main vacancy, preserve the original draw
  and played Q evidence; attach
  `TournamentLuckyLoserVacancyAuthorityBuilder.build`,
  `TournamentLuckyLoserOrderAuthorityBuilder.build` and
  `TournamentLuckyLoserFillAuthorityBuilder.build` as separate signed
  authorities. A frozen position, replayed offer/eligibility decision and
  preserved match/H2H distinction need proof before enabling any new route.

## Local evidence

```sh
PYTHONPATH="$PWD/src:$PWD" python -m pytest -q \
  tests/api/test_gen2_auto_pre_draw_withdrawal.py \
  tests/api/test_gen2_native_auto_entry.py
```

The repaired 4-Main/4-Q control withdrew one direct and one qualifying
applicant, promoted the top qualifying applicant, and promoted the next two
real reserves. It played six real matches and published seven ranked entrants;
the original two were absent from both. The cold reopen retained exact
sport evidence; all 17 successors independently replayed without an anchor
and the replay did not change SQLite bytes. Other checks reject an early,
unknown, duplicate, or after-Draw request, a mismatching retry, and Draw
before manual Save. The exhaustion control signs an insufficient field after
withdrawing all genuinely available applicants and independently replays
without a fabricated reserve, slot or match.
