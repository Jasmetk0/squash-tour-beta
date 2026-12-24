# FAX v0.3 — canonical round schedule adapter

Stacked on the blocked FAX v0.3 publication candidate (#2275). The original
80-Edition acceptance reference stays unchanged.

* Source: exact reviewed v0.3 fixture fingerprint, explicit W61/O37 Run clock.
* All 75 ordinary Editions use the existing `KnockoutRunSchedule` with Q/Main
  physical-round counts validated against the shared canonical draw-node builder.
* Slot policy `fax_v03_dense_active_days_per_week.v1`: one provisional global
  competition slot per distinct active design day, numbered densely in each
  week; overlapping Editions share that slot. The original season day is
  retained separately. The slot ordinal is **not** a civil day/rest duration.
* 29 ordinary Editions span weeks; 304 active days in 49 weeks include the five
  reserved Finals days. There are 5,243 potential ordinary matches and 15 Finals
  matches if fully played. This is not a count of simulated results.
* An externally authenticated initial Draw can be checked against exact Event
  ID, bracket trees, capacities, pending Q links, Main WC and BYE counts. The
  shared match planner excludes resolved BYEs and produces exact round positions.
  Draw authentication still belongs to the caller. This is not eligibility,
  qualification WC selection, or automatic withdrawal/replacement handling.
* Finals group rounds, semifinals and final have reserved play days only:
  group assignment, race qualification, abnormal outcomes and scoring are
  **not** activated by this adapter.

This is a non-authoritative planning and geometry adapter. It does not modify
the existing blocked Calendar Package identity, install a runtime source,
advance a Run, assign or simulate players, measure rest, change approved points,
or write Saved history. Full activation still needs the real versioned template,
matched native Gen II source and Entry/Draw authority (including Qualification
Wild Cards), concurrent competition and player-collision policy, Finals
authorities, validation across Save/Restore/restart, and measurement on the
actual season. Do not remove the package's execution blockers on this basis.

Targeted tests use independent synthetic ranking/Entry inputs and actual
canonical Draw builder + match scheduler for each ordinary reference Edition.
They do not represent authentic FAX Q-WC Entries or completed MatchEngine games.
