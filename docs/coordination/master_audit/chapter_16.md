# §16 · Formát a výsledek zápasu (dílčí audit)

[Osnova](chapter_index.md) · [Metodika](README.md) · [§15](chapter_15.md) · [§11](chapter_11.md)

23. 12. 2026 · Master M3135–3279 · B fa4cd02dc5227768f75b3d12d3501a40ded30a68, C ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. Rozsah první dávky: celý text kapitoly, ale ještě ne kompletní atomizace/ověření. Nezaměnit klasický zápasový engine, obecnou uloženou Gen I autoritu, nativní Gen II global slot, a samostatnou výstavbu/párové testovací laboratoře. D05 vyžaduje nativní náhradu mechanik, D07 zakazuje zkrácení historie. Převzatý §1 T1 dokládá skutečný standalone match se Save/restart a replay; nenahrazuje turnajový full path.

## Důkazy

- FM · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/formats.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/formats.py); `MatchFormat` vyžaduje pozitivní lichý best-of, atomické hodnoty. `resolve_effective_match_format` nearest round→phase→Edition→official. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_match_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_match_service.py) generuje generic effective snapshot; `MatchInputSnapshot` kontroluje hodnoty kontextu. T16-2 ověřuje resolver, nikoli kompletní kariérní UX. Group rule source je samostatný (GF), který je třeba sladit s M3141/M3074.
- NAT · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_tour.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py); `CalendarTourEdition` nativní v4 povolí jen literal 5/11/2. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_global_slots.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_global_slots.py) `_prepare_match_inputs` nastavuje group best_of z efektivní konfigurace, ostatní 5, všem 11 a win_by=2. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_continuation_match.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_continuation_match.py) immutable kontext, předchozí anchor, seed, projections, state policy, health a result; validator vyžaduje skutečné logy a pevný formát mimo group v3, ale zde **není celý verzovaný EffectiveMatchFormatSnapshot s provenance ani kompletní MatchInputSnapshot**. Nativní proof není totéž co serializace generic snapshotu. B má rovněž nativní model, byť širší Q/Main workflow se mezi piny liší. T16-2.
- IN · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/inputs.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/inputs.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/working_state.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/working_state.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_slot_matches.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_slot_matches.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_live_match.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_live_match.py). Generic `MatchInputSnapshot.v11` skutečně hash chrání context, model version, format, timing, stamina, calibration, gameplans, rules, health, seed. `MatchWorkingInput` drží config a input hash. Uložení není totéž jako striktní in-memory freezing, viz T16-1b; nativní NAT má odlišné payloady a aktuální engine defaults.
- GF · §15 GF, `TournamentGroupRulesPolicy.default_match_best_of`, `TournamentFormatAuthorityStore` bere z policy, pokud chybí override. Nativní apod. mají exact Edition config. M3074 výslovně neumožňuje měnit atomický Match Format Contract; M3141 zakazuje skrytý season level. Význam season default BO3 a samostatné skupinové runtime souvislosti ověřit s vlastníkem, nezavádět nový sportovní výklad.
- MR · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/models.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/models.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py); `MatchTerminationReason` jen COMPLETED/RETIREMENT. `MatchResult.validate_rally_log_result` kontroluje identity, set/point ledger, čas i stamina. Current v6 log brání mimo jiné chybnému top-level winner labelu; bez logu legacy validator vrací dříve, nelze z toho vydávat nový zápas za validní. U nativního `CalendarContinuationMatch` naopak logy povinné. Runtime `RetirementRule` set-start explicit/probabilistic, i set=1, nikoli úplný in-rally Health/Default status. Bez umělého skóre, T16-1a. Existující statické [winner integrity testy](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/test_match_result_outcome_integrity.py) nepřeměřujeme.
- WO · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/walkover_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/walkover_authority.py); `TournamentWalkoverResult` samostatný typ, bez rally/timeline/stamina. Post-cutoff `TournamentWalkoverAuthority` vyžaduje důkaz předchozí skutečné výhry, cílový feeder a stejné účastníky; odlišná group cesta [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_group_withdrawals.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_group_withdrawals.py) má withdrawal category+note (injury, illness, personal, travel, no_show, ineligible, other). Generic `AuthoritativeWalkoverCommand` v [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_run_simulation_driver.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_run_simulation_driver.py) kategorii důvodu nemá. T16-1 RET0 není WO. Důkaz o všech ATP/FAX náhradách stále chybí.
- NC · MR/WO + [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/result_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/result_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/rally_rules.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/rally_rules.py); uložený MatchResult vyžaduje winner/loser a termination enum dvou hodnot, neobsahuje DQ, Default, ABN/No Contest ani no-winner/Suspended result; group standings má explicitní unsupported result guard (§15). Administrace a sim paths používají MatchResult nebo TournamentWalkoverResult; ukončení tasku „abandoned“ v driveru je technické, ne sportovní ABN. Rally stop enum není zápasový status. Nálezy omezené na piny, nikoli všechny nové PR.
- RA · §15 RA a §18/19: fyzické reached stage oddělené od wins/byes/walkovers; skutečné určování bodů a prize po W/O/BYE vyžaduje dalších několik kontrol. Nezdvojujeme atomizaci stejných pravidel.
- RL · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/rallies.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/rallies.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/rally_rules.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/rally_rules.py); RallyEvent obsahuje score before/after, server, primary trigger, subtype, analytical attribution, official resolution, rules_resolution, side_incidents, score_mutations, elapsed, seed, hash. Log kontroluje souvislost a anchor, final match_log_hash. `PostRallyStateSnapshot` je skórový kurzor a server, s explicitně unsupported dynamic state. Plný `MatchRallyWorkingState` (LV) je jiný objekt s dynamickou stamina/gameplan. Nativní whole-match runner necommitne každou rally do Saved stavu.
- RR · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/rally_rules.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/rally_rules.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py). Přesný katalog 11 triggerů, separátní official calls, pravidlové typed contexts/verdicts, ordered mutations; ale schema EffectiveRallyRulesSnapshot výslovně uvádí unsupported referee errors/reviews, conduct escalation, health stops, procedural stops, long suspension/rescheduling, shot geometry. Proto částečná funkčnost, nikoli všech 11 běžně vytvářených simulací. Detail §17.
- CT · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/control.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/control.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/rallies.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/rallies.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py). `RallyControlTrace` v1 opening, segments 0–24, terminal, shot count, active duration, player workloads, closing rolls a vázané součty. Verzovaný mechanismus, ale kvantitativní realism/fairness kalibraci samostatně §17, neopakovat stejné benchmarky.
- ST · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/stamina.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/stamina.py); timeline event/transition hashes a tři dynamické bary, RallyWorkingState uchová oba hráče. Přenos reserves do dalšího zápasu, healthcare a míra skutečně použitého vlivu §11; PostRallyState není kompletní plný checkpoint.
- TL · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/timeline.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/timeline.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/timing.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/timing.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py). BetweenRallyIntervalEvent max readiness, role, intents, dominant, conduct_outcome Literal NONE. GameBreakEvent source NOMINAL_RULE, ObjectiveDelayEvent důvod, elapsed = max(objective, restart readiness); total sum rally+interval+break+delay. Medical breaks a conduct escalation explicitně unsupported. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/simulation_slots.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/simulation_slots.py) duration_seconds čte result.timeline_log.total_elapsed_seconds. SeasonMatchService match_elapsed_seconds odpovídá timeline, ne náhodnému číslu. V T16-1a elapsed z reálného RET2 logu.
- LV · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/live_match_state.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/live_match_state.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_live_match.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_live_match.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_run_simulation_driver.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_run_simulation_driver.py). PersistedLiveMatchStore.simulate_next_rally v jedné transakci vypočte a nahradí working state, ověřuje input/state fingerprint, command receipt pro idempotency, stale cursor fail-closed, return points. Existující [test resumable JSON boundaries](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/test_match_engine.py) po každé rally serializuje state a porovnává s full match; nový běh neopakován. Current state + command evidence není automaticky prokázaný trvalý recovery checkpoint všech rally v native Gen II. Nativní whole-match global slot commit je odlišný od live legacy.
- HI · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/saved_player_match_history.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/saved_player_match_history.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/saved_player_match_detail.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/saved_player_match_detail.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_saved_tour_match_detail.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_saved_tour_match_detail.py). Oddělené read-only archived replay a history filtrování W/O. Detail match stats/H2H §21, bez nového běhu. Viewer playback má číst historické events bez modelu. Nezaměňovat s nezávislým determinism/replay proof, který právem přepočítává deterministický model ze známých vstupů a porovnává výsledek.
- UI · Efektivní snapshot je ve web API typech, ale to samo nedokládá celý Editor/read, reason privacy a user workflow. U zde bez přímého důkazu.

### T16-1 · start hranice a mutovatelnost formátu (nové sondy)

Python 3.12 izolované kopie, ověřeny git blobs. B/C shodný formats.py `84d63ce005e4fc617825c787ac9f97ce7d32c01b` a models.py `3b69bdd154c960c926f12443cfb5845bc3081c97`; match_engine.py B `65844bf1ae8e156a7fe0359000f6b59936afb251`, C `5197b2cadd5d2dee1f84e6be66f3b43eacbd70a0`. Žádný zápis do kariéry.

a) `MatchContext` s A/B base81 (test_match_engine._player), BO3, seed 77511, explicit RetirementRule A na začátku setu 1 resp. 2; simulate, poté MatchResult JSON roundtrip:

| Retire at set start | B | C |
|---|---|---|
| 1 | RETIREMENT, B winner, A0:B0, 0 rally, 0.000 s | totéž |
| 2 | RETIREMENT, B winner, A1:B0, 13 rally, 441.876 s | totéž |

Druhý případ prokazuje kontrolovaný post-start RET při prvním celé dokončeném setu (nikoli mid-rally). První případ je sportovní rozpor: žádný odehraný míček, a přesto oficiální RET s winner/loser. Native Continuation validator by prázdný log odmítl; nepředstírat hotovou cestu RET0 přes turnaj do rankingu. Samostatný MatchContext tento vstup dovolí a validovaný MatchResult se vrátí včetně 0s, ne W/O.

b) `parent=MatchFormat(best_of=3,games_to=15,win_by=1)`; `snap=resolve_effective_match_format(draw_type="main",round_number=1,tournament_edition_override=parent)`; `parent.games_to=21`. Oba piny: snap.format.games_to se změní na 21, původní snapshot_hash nezměněný; serializovaný objekt po nové validaci odmítnut (effective match format snapshot hash mismatch). Jde o in-memory alias a fail-closed integritu po revalidaci, **ne prokázaný retroaktivní přepis uložené historie**. Nelze model nazvat hluboce immutable pouze kvůli hash validatoru.

### T16-2 · nativní Edition odmítá platný ne-default formát (nová sonda)

B/C přesné calendar_tour.py blob `2a5224028c4219f5979d495800f4bb44d22aa049` / `795bdea96304cab9640886336cefab56ac20c2e2`. Vytvořen `CalendarTourEdition(schema_version="calendar_tournament_edition.v4",edition_id="audit-format",week=W4,announcement_week=W3,start_slot=1,main_entrant_count=8,ranked=False,point_table={},validity_weeks=52)` na RunCalendar(52,1,2000,2). Pokaždé nový objekt s celým stejným platným vstupem, změněna jen jedna část.

| Vstup | B | C |
|---|---|---|
| bez override | přijato 5/11/2 | přijato 5/11/2 |
| best_of=3 | literal_error best_of | totéž |
| games_to=15 | literal_error games_to | totéž |
| win_by=1 | literal_error win_by | totéž |

Ve stejné sondě generic resolver: Edition (3,15,1), Main phase (5,9,2), Main round2 (3,21,3). Main R1 = (5,9,2) phase_override, Main R2 = (3,21,3) round_override, Q R1 = (3,15,1) tournament_edition_override; B i C totožně. Odděleně existuje native group BO3/BO5, není to obecný override pro KO. Žádné skutečné sportovní ATP pravidlo touto umělou konfigurací nespecifikujeme.

## FIND-16-001 · P1 · Nativní KO nepřebírá schválenou variabilitu zápasového formátu

T16-2 + NAT: obecný resolver podporuje atomické Edition/phase/round pravidlo, native v4 literal omezuje obecný KO, executor skládá formát z pevných hodnot a CalendarContinuationMatch jej explicitně validačně omezuje. Generic resolver tedy není důkaz že ATP 2000–26 půjde odehrát s rozdílnými historickými formáty. Dokončit nativní podporu celého povoleného formátu včetně přesného zdroje, choice při materializaci, immutable historické evidence a match engine execution; schválit a testovat konkrétní šablony/edice dle D02. BO3 skupina special-case nenahrazuje. Tento nález není tvrzení, že konkrétní ATP formát byl schválen v tomto testu.

## FIND-16-002 · P1 · RET před prvním míčkem

T16-1a potvrzuje RET0 na obou pinech, odpor M3163 a M3177. `RetirementRule.set_number>=1` dovoluje vytvořit RET před prvním startem, běžná konzumace winner/loser může vytvářet zápasový výsledek bez odehraného zápasu. Native actual match guard prázdný log odmítá. Opravit strukturální hranici před/po první rally a přepojit předstart availability do W/O/replacement dle skutečné fáze, nikoli doplnit jeden fiktivní míček. Ověřit RET po 1. rally a po gamu, W/O před startem, H2H, stats, LL (FIND-15-004) a ranking.

## FIND-16-003 · P2 · „Immutable“ format snapshot je mutable Python alias

T16-1b. Hash chrání čtení, ne in-memory mutaci. Pro uložený JSON nedoložena ztráta historie. Použít hluboce frozen value object nebo detached copy na materializaci; regression test parent edit, immutable child, revalidation a historical Replay (nepřepisovat existující otisky). Neprovádět masovou úpravu typů bez prokázaného chování v nativním workflow.

## FIND-16-004 · P1 · Statusy DQ, ABN, Suspended nejsou totéž co rally stop ani W/O

NC prokazuje hranici typed authority: generic i native hraný zápas nemůže reprezentovat no-winner ABN se skutečným score/elapsed/history ani DQ jako oddělený status, health/procedural/conduct stops explicitně unsupported. Někdejší test lab nebo UI warning nejsou důkaz výsledkové autority. Zvlášť závazná nula bodů/prize předstartovní DQ, M3197; nečeká na dopracování sazeb po startu. Nevyžaduje implementovat všechny budoucí detailní incidence. Běžný FAX runner může úspěšně projít ročníkem bez těchto výskytů a přesto je neřešit.

## PROPOSAL-16-001 · vlastní architektonický názor

Jeden diskriminovaný immutable match lifecycle (not-started / started / suspended / resolved s přesně odlišeným sporting outcome), samostatná tournament advancement a discipline výstupní autorita. V nativním slotu udržet úplný effective input snapshot včetně verze sportovních konfigurací, případně deduplikované stabilní immutable reference s hash kontrolou; pro live rally append-only event + kompaktní snapshot místo nekontrolovaného růstu JSON celé historie v každém receipt. Samostatně měřit výkon a velikost. D07 nezahazovat žádný relevantní historický event, ani při přechodu Gen II. Nejprve sportovní správnost a opakovatelnost; broad fixture coverage až po prokázání hranic. Doporučení, nikoli nový produktový kontrakt.

## Inventura (dílčí; zachovány obecné odkazy §15 a §17–21)

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-16-0001 | 3137 | Formát podle soutěže a kola jako obecná schopnost, ne pevný jednotný formát | PARTIAL | PARTIAL | FM NAT T16-2 | Ø |
| MA-16-0002 | 3141 | Oficiální fallback atomický BO5 do11 o2 | IMPLEMENTED | IMPLEMENTED | FM T16-2 | Ø |
| MA-16-0003 | 3141 | Bez povoleného override přímo tento fallback bez skrytých meziúrovní | PARTIAL | PARTIAL | FM GF NAT | Ø |
| MA-16-0004 | 3143 | Edition-level override celého formátu | PARTIAL | PARTIAL | FM NAT T16-2 | Ø |
| MA-16-0005 | 3143 | Phase override celého formátu | PARTIAL | PARTIAL | FM NAT T16-2 | Ø |
| MA-16-0006 | 3143 | Round override celého formátu | PARTIAL | PARTIAL | FM NAT T16-2 | Ø |
| MA-16-0007 | 3143 | Nejbližší povolený override vítězí | PARTIAL | PARTIAL | FM T16-2 | Ø |
| MA-16-0008 | 3143 | Nedědit podčásti odděleně | IMPLEMENTED | IMPLEMENTED | FM T16-2 | Ø |
| MA-16-0009 | 3143 | Admin efektivní formát a přesný zdroj | PARTIAL | PARTIAL | FM UI | Ø |
| MA-16-0010 | 3145 | Materializace přesného formátu a provenance do konkrétního zápasu | PARTIAL | PARTIAL | IN NAT | Ø |
| MA-16-0011 | 3145 | Explicitní oprava před první rally, důvod a Audit Log | NOT IMPLEMENTED | NOT IMPLEMENTED | R16FMT | Ø |
| MA-16-0012 | 3145 | Od první rally format locked | PARTIAL | PARTIAL | LV IN | Ø |
| MA-16-0013 | 3145 | Pozdější edit rodiče nepřepisuje rozehraný ani historický zápas | PARTIAL | PARTIAL | FM IN NAT T16-1 | Ø |
| MA-16-0014 | 3145 | Historická varianta vyžaduje branch/regeneraci | PARTIAL | PARTIAL | §7 LV | Ø |
| MA-16-0015 | 3149 | Individuální odehraný zápas bez remízy | PARTIAL | PARTIAL | MR | Ø |
| MA-16-0016 | 3151–3159 | Vítěz nebo platný nenormální status, žádný není remíza | PARTIAL | PARTIAL | MR WO NC | Ø |
| MA-16-0017 | 3163 | Start je první skutečně odehraný míček | INCORRECT | INCORRECT | T16-1 | Ø |
| MA-16-0018 | 3167 | RET po zahájení je odehraný zápas | PARTIAL | PARTIAL | MR T16-1 | Ø |
| MA-16-0019 | 3169 | RET winner soupeř, loser odstoupivší | IMPLEMENTED | IMPLEMENTED | MR | Ø |
| MA-16-0020 | 3170 | RET počítán H2H a zápasové bilance | PARTIAL | PARTIAL | HI | Ø |
| MA-16-0021 | 3171 | RET pouze skutečně skóre a RET marker | PARTIAL | PARTIAL | MR T16-1 | Ø |
| MA-16-0022 | 3172 | RET set/point stats jen skutečně odehrané | PARTIAL | PARTIAL | MR | Ø |
| MA-16-0023 | 3173 | RET uměle nedoplňovat neodehraný zbytek | PARTIAL | PARTIAL | MR T16-1 | Ø |
| MA-16-0024 | 3177 | W/O zápas vůbec nezačne | IMPLEMENTED | IMPLEMENTED | WO | Ø |
| MA-16-0025 | 3179 | W/O soupeř postupuje | PARTIAL | PARTIAL | WO RA | Ø |
| MA-16-0026 | 3180 | W/O nevytvoří hraný zápas | IMPLEMENTED | IMPLEMENTED | WO | Ø |
| MA-16-0027 | 3181 | W/O nezapisuje zápasovou výhru/prohru | PARTIAL | PARTIAL | WO HI RA | Ø |
| MA-16-0028 | 3182 | W/O nezapisuje H2H | PARTIAL | PARTIAL | HI WO | Ø |
| MA-16-0029 | 3183 | Finishing stage, ranking a prize odděleně od bilance | PARTIAL | PARTIAL | RA §18 §19 | Ø |
| MA-16-0030 | 3187 | W/O dosažení dalšího kola, rankingová výjimka proti BYE | PARTIAL | PARTIAL | §18 PA T18-2 | Ø |
| MA-16-0031 | 3187 | Prize podle finishing stage i přes W/O | PARTIAL | PARTIAL | §19 PA | Ø |
| MA-16-0032 | 3193 | Zahájené DQ = oficiální výhra/prohra, H2H a bilance | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0033 | 3195 | DQ stage/standard body/prize před disciplinárním forfeitem | NOT IMPLEMENTED | NOT IMPLEMENTED | NC §20 | Ø |
| MA-16-0034 | 3195 | Může odebrat body/prize oddělenou policy | NOT IMPLEMENTED | NOT IMPLEMENTED | R16DQ §20 | Ø |
| MA-16-0035 | 3195 | Detail sazeb forfeitu otevřený | UNDECIDED | UNDECIDED | M | Ø |
| MA-16-0036 | 3197 | DQ před startem = W/O postup, bez výhry/prohry/H2H | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0037 | 3197 | DQ před startem nula ranking z celé edice | NOT IMPLEMENTED | NOT IMPLEMENTED | NC §18 | Ø |
| MA-16-0038 | 3197 | DQ před startem nula prize z celé edice | NOT IMPLEMENTED | NOT IMPLEMENTED | NC §19 | Ø |
| MA-16-0039 | 3201 | Externě ukončený zahájený match bez výsledku jako ABN/No Contest | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0040 | 3203 | ABN bez winner/loser a H2H/win/loss | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0041 | 3204 | ABN exact partial score | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0042 | 3204 | ABN uchová skutečný elapsed time/rally log | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0043 | 3204 | ABN uchová fyzické následky | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0044 | 3205 | Dočasný Suspended, ABN až formální rozhodnutí nekračovat | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0045 | 3206 | Budoucí nezahájený zápas zrušené části není ABN nebo H2H | PARTIAL | PARTIAL | R16NC §13 §21 | Ø |
| MA-16-0046 | 3208 | Při obnově suspended health neschopnost = RET | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0047 | 3208 | Neodůvodněné odmítnutí/no-show při obnově = Default, ne ABN | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0048 | 3212 | Povinná reason category pro RET | NOT IMPLEMENTED | NOT IMPLEMENTED | MR | Ø |
| MA-16-0049 | 3212 | Povinná reason category pro W/O | PARTIAL | PARTIAL | WO | Ø |
| MA-16-0050 | 3212 | Povinná reason category pro DQ a ABN | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0051 | 3212 | Volitelná detailní poznámka nenormálního výsledku | PARTIAL | PARTIAL | R16REASON | Ø |
| MA-16-0052 | 3214–3216 | RET Admin kontextové kódy injury/illness/unfit/other | NOT IMPLEMENTED | NOT IMPLEMENTED | R16REASON | Ø |
| MA-16-0053 | 3217 | W/O Admin kódy injury/illness/personal/travel-visa/no-show/unfit/other | PARTIAL | PARTIAL | R16REASON | Ø |
| MA-16-0054 | 3218 | DQ Admin kódy conduct/rules/manipulation/other | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0055 | 3219 | ABN Admin kódy technical/court-venue/safety/force majeure/other | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0056 | 3221 | Pevné kódy, jiné s vlastním textem | PARTIAL | PARTIAL | R16REASON | Ø |
| MA-16-0057 | 3223 | Viewer default zobrazí důvod a Admin interní poznámku | PARTIAL | PARTIAL | R16REASON | Ø |
| MA-16-0058 | 3225 | Automatický RET/W/O | PARTIAL | PARTIAL | MR WO | Ø |
| MA-16-0059 | 3225 | Ruční RET/W/O | PARTIAL | PARTIAL | WO LV | Ø |
| MA-16-0060 | 3225 | Automatické DQ/ABN vzácně, pravděpodobnosti nastavitelné | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0061 | 3225 | Admin ruční DQ/ABN | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0062 | 3227 | Přesné probabilities, vazby na health/conduct, sazby a Default/DQ otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-16-0063 | 3231 | Přesné skóre jednotlivých setů | IMPLEMENTED | IMPLEMENTED | MR T1 | Ø |
| MA-16-0064 | 3233 | Každý skutečně zahájený zápas celkovou dobu trvání v sekundách | PARTIAL | PARTIAL | TL T1 | Ø |
| MA-16-0065 | 3233 | Viewer a Admin čitelně minuty/hodiny | PARTIAL | PARTIAL | R16TIME | Ø |
| MA-16-0066 | 3235 | W/O duration null, nevzniká odehraný zápas | PARTIAL | PARTIAL | WO TL | Ø |
| MA-16-0067 | 3235 | RET skutečně odehraný čas do ukončení | PARTIAL | PARTIAL | MR TL T16-1 | Ø |
| MA-16-0068 | 3235 | DQ nebo ABN po zahájení pouze skutečný čas | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0069 | 3235 | Technický týmový W/O stejně bez individuální doby | NOT IMPLEMENTED | NOT IMPLEMENTED | R16TEAM §26 | Ø |
| MA-16-0070 | 3237 | Před rally immutable input snapshot | PARTIAL | PARTIAL | IN NAT | Ø |
| MA-16-0071 | 3237 | Oba hráči a autoritativní vstupní stavy | PARTIAL | PARTIAL | IN NAT §11 | Ø |
| MA-16-0072 | 3237 | Effective format snapshot včetně původu | PARTIAL | PARTIAL | IN FM NAT | Ø |
| MA-16-0073 | 3237 | Aktivní gameplany jako frozen input | PARTIAL | PARTIAL | IN NAT | Ø |
| MA-16-0074 | 3237 | Sportovní konfigurace a verze modelu | PARTIAL | PARTIAL | IN NAT | Ø |
| MA-16-0075 | 3237 | Seed/version provenance | PARTIAL | PARTIAL | IN NAT | Ø |
| MA-16-0076 | 3237–3239 | Každá dokončená rally atomický immutable event s výsledkem a příčinou | PARTIAL | PARTIAL | RL LV NAT | Ø |
| MA-16-0077 | 3240 | Skóre před a po, server | IMPLEMENTED | IMPLEMENTED | RL | Ø |
| MA-16-0078 | 3241 | Skutečný elapsed time a vzniklé stavové změny | PARTIAL | PARTIAL | RL TL | Ø |
| MA-16-0079 | 3242 | Rally seed nebo reprodukční provenance | IMPLEMENTED | IMPLEMENTED | RL | Ø |
| MA-16-0080 | 3243 | Kompaktní úplný post-rally state pro obnovu | PARTIAL | PARTIAL | RL LV | Ø |
| MA-16-0081 | 3245 | Snapshot po každé rally | PARTIAL | PARTIAL | LV NAT | Ø |
| MA-16-0082 | 3245 | Atomický commit, pád zahodí nedokončenou rally | PARTIAL | PARTIAL | LV | Ø |
| MA-16-0083 | 3245 | Pokračování z posledního úplného snapshotu bez napůl uloženého | PARTIAL | PARTIAL | LV | Ø |
| MA-16-0084 | 3247 | Rally Events ověřitelné hash chain | IMPLEMENTED | IMPLEMENTED | RL T1 | Ø |
| MA-16-0085 | 3247 | Final match_log_hash | IMPLEMENTED | IMPLEMENTED | RL T1 | Ø |
| MA-16-0086 | 3247 | RET uchová všechny dokončené rally | PARTIAL | PARTIAL | T16-1 RL | Ø |
| MA-16-0087 | 3247 | DQ/ABN uchová všechny dokončené rally | NOT IMPLEMENTED | NOT IMPLEMENTED | NC | Ø |
| MA-16-0088 | 3247 | W/O prázdný/žádný rally log | IMPLEMENTED | IMPLEMENTED | WO | Ø |
| MA-16-0089 | 3247 | Step Back/Forward čtou uložené event/snapshoty, nikoli RNG | PARTIAL | PARTIAL | LV HI | Ø |
| MA-16-0090 | 3247 | Viewer Replay z historických event/snapshotů bez RNG/modelu | PARTIAL | PARTIAL | HI | Ø |
| MA-16-0091 | 3249–3251 | Kompaktní záznam s jedním primárním terminálním triggerem | IMPLEMENTED | IMPLEMENTED | RL | Ø |
| MA-16-0092 | 3252 | Pravidlový kontext obsahuje potřebná fakta | PARTIAL | PARTIAL | RR | Ø |
| MA-16-0093 | 3253 | Původní a finální call při rozdílu | PARTIAL | PARTIAL | RR | Ø |
| MA-16-0094 | 3254 | Seřazené score mutations či replay | IMPLEMENTED | IMPLEMENTED | RL | Ø |
| MA-16-0095 | 3255 | Clean Winner / Forced Error / Unforced Error / Official Award / Neutral Replay | IMPLEMENTED | IMPLEMENTED | RL | Ø |
| MA-16-0096 | 3256 | Vedlejší incidenty a následky health, conduct, time, pokračování | PARTIAL | PARTIAL | RL RR TL | Ø |
| MA-16-0097 | 3258 | Celý minimální katalog přesných jedenácti triggerů | PARTIAL | PARTIAL | RR | Ø |
| MA-16-0098 | 3258 | GOOD_RETURN_UNANSWERED, SERVE_FAULT, RETURN_DOWN/OUT/NOT_UP | IMPLEMENTED | IMPLEMENTED | RR | Ø |
| MA-16-0099 | 3258 | INTERFERENCE_STOP, BALL_HIT_PLAYER | IMPLEMENTED | IMPLEMENTED | RR | Ø |
| MA-16-0100 | 3258 | BALL_COURT_OR_EXTERNAL_STOP a typ přerušení | PARTIAL | PARTIAL | RR TL | Ø |
| MA-16-0101 | 3258 | PROCEDURAL_OR_OFFICIAL_STOP, HEALTH_STOP, CONDUCT_STOP runtime | PARTIAL | PARTIAL | RR | Ø |
| MA-16-0102 | 3258 | Tin/foot fault/wet court/broken ball/health subtype | PARTIAL | PARTIAL | RR | Ø |
| MA-16-0103 | 3258 | Illegal strike ne vlastní trigger; neplatný return NOT_UP / serve FAULT | PARTIAL | PARTIAL | RR | Ø |
| MA-16-0104 | 3260 | Oddělit attribution od triggeru i od call | IMPLEMENTED | IMPLEMENTED | RL RR | Ø |
| MA-16-0105 | 3260 | RETURN_DOWN/OUT/NOT_UP může forced/unforced podle kontextu | PARTIAL | PARTIAL | RR | Ø |
| MA-16-0106 | 3260 | GOOD_RETURN_UNANSWERED může clean winner | IMPLEMENTED | IMPLEMENTED | RR | Ø |
| MA-16-0107 | 3260 | No Let/Yes Let/Stroke jsou resolution | IMPLEMENTED | IMPLEMENTED | RR | Ø |
| MA-16-0108 | 3262 | Jeden trigger a více side incidents | PARTIAL | PARTIAL | RL | Ø |
| MA-16-0109 | 3262 | Pozdní zranění neruší vzniklý sportovní výsledek | NOT IMPLEMENTED | NOT IMPLEMENTED | R16HEALTH §11 §17 | Ø |
| MA-16-0110 | 3262 | Následný conduct může přidat změnu skóre | PARTIAL | PARTIAL | RL RR | Ø |
| MA-16-0111 | 3262 | Score mutations seřazené, běžná jedna, replay žádná | IMPLEMENTED | IMPLEMENTED | RL | Ø |
| MA-16-0112 | 3264 | Rally délka, odhad úderů | IMPLEMENTED | IMPLEMENTED | RL CT | Ø |
| MA-16-0113 | 3264 | Tři stamina stavy obou hráčů po každé rally | PARTIAL | PARTIAL | ST RL | Ø |
| MA-16-0114 | 3264 | Bez povinné per-shot trajektorie a mikrostavu | IMPLEMENTED | IMPLEMENTED | RL CT | Ø |
| MA-16-0115 | 3266 | Autoritativní elapsed čas mezi rally (do kontaktu podání) | PARTIAL | PARTIAL | TL | Ø |
| MA-16-0116 | 3266 | Mezera role hráčů, restart intents, dominantní důvod | IMPLEMENTED | IMPLEMENTED | TL | Ø |
| MA-16-0117 | 3266 | Prompt nebo conduct dopad mezery | PARTIAL | PARTIAL | TL | Ø |
| MA-16-0118 | 3266 | Jeden výsledný elapsed, ne součet readiness | IMPLEMENTED | IMPLEMENTED | TL | Ø |
| MA-16-0119 | 3266 | Každý game break jedna skutečná časová událost | PARTIAL | PARTIAL | TL | Ø |
| MA-16-0120 | 3266 | Zdravotní pauza délka a pokračovat/RET | NOT IMPLEMENTED | NOT IMPLEMENTED | TL MR | Ø |
| MA-16-0121 | 3268 | External Interruption v živé rally s důvodem, časem a Yes Let | PARTIAL | PARTIAL | RR TL | Ø |
| MA-16-0122 | 3268 | Opakovaná rally po external interruption bez změny skóre | IMPLEMENTED | IMPLEMENTED | RR RL | Ø |
| MA-16-0123 | 3270 | Detailnější statistiky nad existujícím logem později | UNDECIDED | UNDECIDED | M | Ø |
| MA-16-0124 | 3272 | Doba zápasu součet rally a skutečných událostí (vč. health) | PARTIAL | PARTIAL | TL | Ø |
| MA-16-0125 | 3272 | Délka/shot count odvozeny ze skrytého průběhu | IMPLEMENTED | IMPLEMENTED | CT | Ø |
| MA-16-0126 | 3274 | Délka, shots, zátěž společně opening + 0–24 segmentů + terminál | IMPLEMENTED | IMPLEMENTED | CT | Ø |
| MA-16-0127 | 3274 | Verzované provizorní benchmarky §17.8.1 | PARTIAL | PARTIAL | CT §17 | Ø |
| MA-16-0128 | 3276 | Finální distribuce, parametry, thresholds a detail interruption model otevřený | UNDECIDED | UNDECIDED | M | Ø |
| MA-16-0129 | 3276 | Readiness model, individualita a taktické zrychlení/zpomalení | PARTIAL | PARTIAL | TL | Ø |
| MA-16-0130 | 3276 | Zákaz double count oddělený od otevřené kalibrace | IMPLEMENTED | IMPLEMENTED | TL | Ø |

Dílčí vzorek 130 ID, 126 účinných, 126 B / 126 C posouzených. Body M3185 a M3189 již evidovány v §15 (M2951/M3099–3111), bez nového ID. Další volné ID MA-16-0131. Rozdělit kombinované řádky, ověřit běžný Admin/Viewer/nativní live recovery a výjimky, navázat §17/18/19.

23.12. doplnění z §18: existující ID MA-16-0030 aktualizována na PARTIAL, [T18-2](chapter_18.md) prokáže explicitní BYE downgrade a W/O exception na komponentě; late placement bez BYE receipt nikoli. Nativní/legacy full award path zůstává k ověření.

23.12. doplnění z §19: existující ID MA-16-0031 jsou PARTIAL na základě generic physical stage payout autority a statických pre-match replacement / W/O testů. §19 T19-2 a M3918: native prize payout není release gate PA.

## Residual R16FMT/DQ/NC/REASON/TIME/TEAM/HEALTH · 23.12. 18:29 CET

**Effective format repair.** [B/C AuthoritativeLiveMatch.ensure_started](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_live_match.py#L61-L146) freezes slots, event/match/players, effective format, policies and execution fingerprint; existing working row has exact input guard and rejects changed format irrespective of whether first rally has been played. No explicit correction command with reason+Audit Log found in legacy live service/store/API; T16-1 in-memory alias is separate. N 0011; rejecting mutation protects history but misses authorized pre-first-rally correction. Nativní v4 also rejects permitted non-default formats (T16-2), same P0 class, no new test.

**DQ/ABN and discipline.** [CalendarDisciplinaryZero](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/calendar_official.py#L60-L70) accepts explicit source fingerprint/effective week/duration; it is a separate Best N slot restriction, not a DQ linked forfeiture of already awarded points or prize. §18 T18-3 closing gap, §19 prize outside PA and §20 sanction catalogue. DQ result path/specific forfeiture operation not found (N 0034, exact rates not decided). Future unplayed pair not published by existing selected Saved history (§21), but Cancelled/ABN/Suspended lifecycle absent (§13); no actual proven treatment of unstarted canceled portion, P 0045. Distinguish omission of future match from genuine no-contest result after first rally.

**Reasons and privacy.** [B/C NativeGroupWithdrawal](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_group_withdrawals.py#L14-L51) has mandatory Literal injury/illness/personal/travel/no_show/ineligible/other and optional note≤1000; resulting NativeGroupWalkover links withdrawal_fingerprint to typed nonplayed result. [Calendar native groups](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_native_groups.py#L41-L74) validates explicit category then saves source/reason, [CalendarTourPanel](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/CalendarTourPanel.tsx#L417-L425) has Admin picker and full note. Correct narrow positive for category+note (P 0051/53/56/57), but travel vs visa/ineligible vs unfit semantic contract and all ordinary W/O not ensured; C pre-draw withdrawal category is not played result reason. [MatchResult](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/models.py#L109) uses termination_reason COMPLETED/RETIREMENT, not contextual retirement reason; no Admin RET picker found (N 0052). [C public results](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_viewer_results.py#L56-L62) projects retired boolean, not injury/illness category. No evidence public private-note leak, only absent required public field. Recommendation: versioned reason types distinct from withdrawal/source and result status, project public category only, authorize private note scope separately; no new sports sanction policies.

**Time and team.** [SavedTourMatchDetailPage](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedTourMatchDetailPage.tsx#L296) explicit duration not available; [AuthoritativeSimulationPanel](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/AuthoritativeSimulationPanel.tsx#L4274-L4277) displays total elapsed seconds in technical replay. P 0065, storage already exists; no unified public/Admin human-readable match duration. No team-specific technical W/O individual result authority in production paths (N 0069, §26 team events outside PA; not P0). Generic walkover separate from played duration, not proof team result.

**Late incident.** [RallyEvent](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/rallies.py#L418) has side_incidents container but [EffectiveRallyRulesSnapshot](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/rally_rules.py#L162-L169) expressly lists health_stops unsupported; [actual engine](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L703-L755) updates rally/event, set and final result, but doesn't produce late-injury incident in that transition. Health snapshot pre-match and external later medical state (§11) are not the required post-normal-rally incident/no-score-reversal operation. N 0109, no evidence of an actual injury incorrectly deleting a rally. Add focused incident test only when actual transition implemented.

**Lokátory:** M3185 → §15 draw frozen replacement & no LL after first match; M3189 → §15 W/O and RET group scoring. Already cross-referenced, zero new IDs. All 126 recorded eligible B/C assessed, U0/0, 130 IDs; semantic full inventory not closed. No new runtime tests. Next §17.
