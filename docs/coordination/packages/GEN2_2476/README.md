# Gen II pro integrační review #2476 · HOLD

Radim rozhoduje o integraci. [Koordinace #2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476) a [Draft PR #2472](https://github.com/Jasmetk0/squash-tour-beta/pull/2472) zůstávají samostatné. Stav předání k 27. prosinci 2026.

**Hlavní ref** `refs/heads/codex/handoff-2476-gen2`. Jeho rodič je přesný poslední výkonový kandidát. Předávací commit přidává pouze tuto složku s důkazy a dvěma samostatnými patchi. Kód obou oprav je také dostupný na [samostatném refu kvality](https://github.com/Jasmetk0/squash-tour-beta/tree/codex/handoff-2476-gen2-quality). Zdrojové větve zůstaly oddělené. Žádné společné sestavení obou větví nebylo testováno.

## Pevné body a diffy

| Rozsah | SHA na konci | Obsah |
|---|---|---|
| GitHub buuk po #2421 | `c0adda32e6f395b9d2a374657316fba438ca16db` | Integrační základ při předání |
| [#2472 vůči buuk](https://github.com/Jasmetk0/squash-tour-beta/compare/c0adda32e6f395b9d2a374657316fba438ca16db...640fc6125fe6e09f2db79ba819ecd2d5e71cbfb0) | `640fc6125fe6e09f2db79ba819ecd2d5e71cbfb0` | Společný rodič obou linií, 116 souborů |
| [Phase I](https://github.com/Jasmetk0/squash-tour-beta/compare/640fc6125fe6e09f2db79ba819ecd2d5e71cbfb0...31f0876e8a18c72537858a1a0c91d229c4e9c75d) | `31f0876e8a18c72537858a1a0c91d229c4e9c75d` | Výchozí commit Phase II |
| Numerické testy | `a46a3ec23e82ac9964c3b00a9e0e487fced1fa13` | Hraniční vstupy |
| Měřený kód | `ddc6507acfd121bd9fdde730173916c964e5cff2` | Opakovaná čtení účtenek L5 |
| [Finální Phase II vůči Phase I](https://github.com/Jasmetk0/squash-tour-beta/compare/31f0876e8a18c72537858a1a0c91d229c4e9c75d...e250e30cb00197c47b06a7dcb63a72263cab0efa) | `e250e30cb00197c47b06a7dcb63a72263cab0efa` | Poslední kandidát, poslední změna jen evidence a CURRENT_STATE |
| [Oprava argumentů](quality/accept-fax.patch) | `240f13ed798ab87bfd978334ce4b02a08a94fed4` | Přímo nad 640fc612 |
| [Oprava testu](quality/talent-timing.patch) | `9464c3a0a3cefd8be88657480810ecd5adc185d6` | Přímo nad 240f13ed, konec linie kvality |

[Celý výkonový rozdíl vůči #2472](https://github.com/Jasmetk0/squash-tour-beta/compare/640fc6125fe6e09f2db79ba819ecd2d5e71cbfb0...e250e30cb00197c47b06a7dcb63a72263cab0efa) má 22 souborů, +902/−75. [Obě opravy vůči #2472](https://github.com/Jasmetk0/squash-tour-beta/compare/640fc6125fe6e09f2db79ba819ecd2d5e71cbfb0...9464c3a0a3cefd8be88657480810ecd5adc185d6) mají 3 soubory, +33/−11. Pro review vybírat původní SHA. Patche jsou záloha stejných změn. Tento adresář je pouze pro předání.

## Co převzít

1. **Jednou převzít konsolidovaný základ #2472.** Obsahuje #2462 a práci #2468 včetně klasifikace souboru měření, rozdělení průchodů C++, úprav životnosti objektů a omezeného použití již rozbalených bajtů segmentů. [Původní matice a kontrola konfliktů](../../../testing/GEN2_NATIVE_RNG_PERF_20261226.md). Historicky chybějící kontrakt zůstává checkpoint.v1. Výchozí je logical-week.v2. Sport-rng.v3 a jeho aritmetika i kohorty jsou explicitní volba. Zachovat výběr podle uložených dat, úplné výsledky, logy a nezávislý Replay. Žádná migrace.
2. V základě jsou již [oprava použitého rodičovského RNG a akceptační nástroje](../../../testing/GEN2_MORNING_VALIDATION_20261227.md). Změna f1ae271d je zde 29e4a8f7. Při reprodukci s jedním předchozím tahem měl chybný zápas 77 rally oproti 44. Po opravě souhlasil úplný výsledek i JSON resume po každé rally pro 0, 1 a 7 předchozích tahů v Pythonu a nativním verify. Ručně vytvořený starý Working snapshot s nesprávnou kombinací v3 a legacy fixture nemá pro automatickou migraci doložený kurzor. Zachovat originál a ověřovat proti původnímu buildu a podepsanému Replay.
3. **Zahrnout obě kvalitativní opravy samostatně.** 240f13ed převádí volby na zmrazený objekt před otevřením DB. Python signatura přijímá `**options`, neznámý parametr vyvolá chybu. Párové reporty stále vyžadují rollover, logy, oba žebříčky, Restore na záloze a následný Replay. 9464c3a0 čeká na konkrétní tabulku až po inicializačním efektu. Zachovává aserce a nemění stránku ani timeout.
4. **Výkon posuzovat po vrstvách.** Phase I přidává přesně ohraničené nativní zaokrouhlování na 3, 4 a 8 míst s návratem k Pythonu, dávky po osmi nově naplánovaných výsledcích a předání kanonických bajtů až do uložení slotu. Obě serializace a porovnání zůstávají. Phase II doplňuje testy a omezený index doslovných začátků příkazů v ArchiveFacts. Znovu čte a autentizuje řádky. Odlišný zabalený obsah vyžaduje rozbalení a kontrolu digestu. Shodný či nejednoznačný začátek nenahrazuje validaci cílové účtenky. Při Replay, čekajících zápisech a verify probíhá plné čtení.

## Provedené kontroly a jejich hranice

* Původní kandidát J měl 462 průchodů pytest. Ranní validační skupina měla 108 průchodů a překrývající se kontrola nástrojů 29. [Historické důkazy](../../../testing/GEN2_MORNING_VALIDATION_20261227.md) zahrnují syntetický W52 se S2 W1, oběma rankingy a 15 zápasy Finals. Na FAX 1040 v3 W18 prošlo 1 857 zápasů, 98 911 rally a 258 kroků Replay od kořene. Restore rev-000104 na samostatné záloze prošel. Jde o výsledky dřívějších SHA.
* Na 640fc612 eviduje #2476 27 úspěšných, 33 přeskočených a 3 neúspěšné kontroly. [CodeScene](https://codescene.io/projects/88726/delta/results/9076763) označil počet argumentů accept_fax, [frontend](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52110241730/job/161131437527) selhal na 71:29, následně Fast CI Final. Nové větve nemají ověřené vzdálené CI ani CodeScene. Lokální opravy prošly 56 testy a Ruffem, diagnostikou před/po a 4 testy souboru Vitest. Časovací mezistav byl vyvolaný řízeně. Přesné plánování GitHub runneru neznáme.
* [Phase I](../../../testing/GEN2_DEEP_PERFORMANCE_20261227.md) měla 176 + 22 průchodů. W05 v pořadí ABBA snížila průměrný wall o 3,28 % u v1 a 4,04 % u v3, peak o 27,77 a 12,32 MiB. Save byl smíšený. V3 W06 prošlo nezávislým Replay 115 kroků, kontrolou 458 zápasů a Restore na záloze.
* [Phase II](../../../testing/GEN2_PHASE_II_20261227.md) měla 148 + 179 + 22 = 349 průchodů, poslední skupina 198 varování. Testy pokryly všechny tři režimy, Fork, Restore, Replay, chyby historie, pořadí slotů a paritu. Z 2 002 158 numerických vstupů odpověděl C++ 1 604 500krát shodně s Pythonem dle float.hex, ostatní předal Pythonu. Sady se mezi fázemi překrývají.

| FAX v3 | Wall s | CPU s | Open s | Entry s | Save s | Peak MiB | Čtení / zápis MiB |
|---|---|---|---|---|---|---|---|
| W13 → W14 | 53,40 → 52,40 | 57,03 → 56,00 | 35,63 → 35,21 | 3,55 → 3,09 | 0,76 → 0,75 | 1578 → 1575 | 175,21 / 28,76 |
| W18 → W19 | 77,35 → 76,30 | 82,05 → 81,00 | 61,09 → 60,94 | 2,80 → 1,94 | 0,58 → 0,59 | 2274 → 2277 | 276,48 / 20,47 |

Vlevo 31f0876e, vpravo ddc6507a. Čtení a zápis jsou přenosy procesu, shodné po zaokrouhlení. Všechny řádky šesti tabulek L5 včetně komprimovaných blobů, kořeny, stopy, rankingy a výsledky se shodují po jednotlivých vstupech. Celkem 161 nových zápasů, 8 608 rally a po 17 055 záznamech timeline a stamina. Tyto páry neobsahují vlastní Restore a Replay. Kontrolované opakované čtení účtenek kleslo přibližně o 57 %. Rozptyl kontrol přesahuje rozdíl celkových časů. Obecná úspora RAM ani zrychlení celé sezony z těchto párů neplyne.

## Reprodukce na izolovaném stroji

Příkazy níže jsou postup pro koordinátora. Při předání se měření neopakovala. Použít čerstvý pracovní strom pro každé přesné SHA, samostatné nové výstupy a shodný kontrakt. Každý příkaz musí uspět.

```powershell
git fetch origin refs/heads/codex/handoff-2476-gen2:refs/remotes/origin/codex/handoff-2476-gen2 refs/heads/codex/handoff-2476-gen2-quality:refs/remotes/origin/codex/handoff-2476-gen2-quality
git rev-parse 'origin/codex/handoff-2476-gen2^'
git rev-parse origin/codex/handoff-2476-gen2-quality
git diff --stat 640fc6125fe6e09f2db79ba819ecd2d5e71cbfb0 e250e30cb00197c47b06a7dcb63a72263cab0efa
git diff --stat 640fc6125fe6e09f2db79ba819ecd2d5e71cbfb0 9464c3a0a3cefd8be88657480810ecd5adc185d6
```

* Windows x64, CPython 3.12.10, Pydantic 2.12.5, Zig 0.13, C++17, `-O3 -DNDEBUG -fno-fast-math -ffp-contract=off`. Nainstalovat závislosti daného checkoutu, [připravit nativní loader](../../../testing/GEN2_RNG_V3_INTEGRATION.md#independent-reproduction) a ověřit původ modulu v každém stromu. [Příkazy testů a měření Phase II](phase2/README.md) a [Phase I](phase1/README.md) včetně uložených diagnostických skriptů. Pro Phase I použít na 31f0876e dvě sady začínající test_gen2_match_rounding.py a test_gen2_legacy_saved_rng.py. Sada začínající test_history_lookup.py patří Phase II.
* Do soukromé kopie příslušné složky měření dodat původní zavřenou SQLite a sousední metadata. W05 v1 a v3 podle [identit vstupů](../../../testing/GEN2_DEEP_PERFORMANCE_20261227.md#identity-and-recovery), W13 a W18 podle [ověřených hashů](../../../testing/GEN2_PHASE_II_20261227.md#equality-witnesses). DB, soukromá data a binární moduly nejsou součástí předání. Bez těchto konkrétních souborů nelze tvrdit totožný vstup. Ve výsledcích Phase II jsou finální páry Bhist a Af. [W13](phase2/p2W13.json), [W18](phase2/p2W18.json), [operace čtení](phase2/p2receipt.json). Ostatní názvy zahrnují i vyřazené pokusy.
* Na 9464c3a0 z kořene s `PYTHONPATH=src;.` spustit `python -m pytest -q -o addopts= tests/experiment_gen2/test_gen2_v3_fax_reports.py tests/experiment_gen2/test_gen2_v3_acceptance_tools.py --disable-warnings` a `python -m ruff check --select E9,F,B023 tools/rng_v3/accept_fax.py tests/experiment_gen2/test_gen2_v3_fax_reports.py`. Ve web se závislostmi podle lockfile spustit `npm.cmd run test -- src/pages/TalentCalibrationPage.test.tsx` (Vitest 4.1.12).
* Pro časování v dočasných kopiích 640fc612 a 9464c3a0 vedle testu založit kopii `TalentCalibrationPage.timing.test.tsx`, na konec připojit [původní diagnostiku](quality/effect-probe.tsx.txt). Ve web spustit `npm.cmd run test -- src/pages/TalentCalibrationPage.timing.test.tsx -t "edits, compares"`. Očekávaná chyba před opravou na 71:29, po opravě 1 průchod. Diagnostické zpoždění 175 ms nepatří do integračního kódu.

## Otevřené brány a doporučení

* Ponechat stranou zmenšení fronty přednačítání, okamžitou kompakci každého výsledku, nefiltrované dávky, přímý přepis velkého bufferu na Python bytes, dávkování při cold open, monotónní alokátor i omezený index zapisovače. [Měření a zamítnuté varianty](../../../testing/GEN2_PHASE_II_20261227.md#rejected-and-isolated-trials). Původní nativní zapisovač Phase I zůstává.
* Největší náklad je otevření a validace aktivního checkpointu. Neměnit sílu ověřování. Portable Careers bylo koordinováno odděleně. Zkontrolovat změny #2465 v l5store, runtime_l5 a native_creation, včetně ověření původu archivu a paměti. U ATP a rezerv posoudit společně obě kontroly původu, calendar_global_slots, native_entry_portfolio, runtime_l5 a pořadí simultánních zápasů. Nepřebírat celé soubory jedné strany. Kolize diskriminátoru v14 v #2473 a #2474 zůstává v gesci společné integrace. Nepřidávat samostatně #2462, #2468, #2469 a #2470. Změny CURRENT_STATE sladit podle skutečných verzí. Kalibrace zůstává odložená.
* Kompletní FAX 1040 W61, skutečné Finals a přechod S2 W1 stále čekají. [Třísezonní postup](../../../testing/GEN2_RNG_V3_REVIEW_2462.md#private-reference-acceptance) používá ordinality 121 a 122. Pro finální nezávislou kontrolu použít `python -m tools.rng_v3.accept_fax --db "$db" --rollover --logs --reports ../private-fax/closing.json ../private-fax/rollover.json` bez prefixu. Vyžadovat oba žebříčky, 75 potvrzených běžných edic, 12 skupinových a 3 vyřazovací zápasy Finals, vítěze, zálohová Restore, nezměněný soubor a Replay od kořene. Historický peak rodiče byl 9 617 MiB. Plánovací doporučení 32 GiB RAM, aspoň 20 GiB volných a 15 GiB volného disku není zaručený strop. Na tomto stroji byly při původní akceptaci přibližně 4 GiB volné RAM. Velké běhy a další CI vyžadují souhlas vlastníka.
* Společný strom vyžaduje vlastní lokální ověření a schválenou CI na přesném HEAD. Dlouhodobá odolnost, publikace prodloužených hodin pro všechny větve, ATP dvě sezony, FAX 25 sezon a schválení distribuce zůstávají samostatné brány. Žádná změna pravidel, externích dat, licence, prahů ani výchozího RNG v tomto předání.
