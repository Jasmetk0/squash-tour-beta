# P0 integrační akceptace PR #2478

**HOLD.** Posuzovaný kód je `fdbda8dc492a0deffb9f17159fb7f7d7019834f6`
proti `buuk@c0adda32e6f395b9d2a374657316fba438ca16db`. Draft je na
`679d9e53311a8810a15f158a80f4979dc15fd39b`. Návrh pravidel je v commitu
`be1469fedb95da9dee77c41dba3a9776701e020d` nad posuzovaným kódem. Kontrolní
větev k němu přidává podklady pro nezávislé review. Pokud bude návrh přijat
do #2478, pro akceptaci se připne přesný výsledný head. Při změně
`buuk` nejprve obnovit porovnání a plán. [Předání #2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8159690997).

## CodeScene na celém rozdílu

Lokální delta prověřila 403 způsobilých souborů z 454 změněných. V reportu
je 101 nových souborů pod 10,0 a 66 existujících s poklesem skóre.
CodeScene uvádí 249 nových, 66 zhoršených, 27 zlepšených a 15 odstraněných
kategorií po souborech. U čtyř sledovaných kritických kategorií
`Brain Method`, `Bumpy Road Ahead`, `Deep, Nested Complexity` a
`Low Cohesion` je 29 výsledků. Žádný z nich lokální delta neoznačila jako
nový nebo zhoršený. V nové konfiguraci přesto musí projít vzdálená
kontrola kritických pravidel a poklesu hotspotů.

[Přesná delta](results/gen2_p0_2478_quality/fdbda8dc-vs-buuk.json) a
[seznam pro review](results/gen2_p0_2478_quality/fdbda8dc-quality-review.csv)
zachycují 177 unikátních souborů. [Výsledný záznam po souborech](results/gen2_p0_2478_quality/p0-quality-dispositions.csv)
uvádí dotčené funkce, důvod a konkrétní důkaz nebo akceptační podmínku.
Na 11 souborech byly použity dříve dokončené cílené kontroly stejného kódu,
64 strukturálních nálezů se odkládá jako neblokující dluh, 101 souborů má
jmenovitý požadavek na akceptační důkaz a jeden obsahuje otevřenou hranici
nasazení. Rozhodnutí vycházejí z rozdílu proti `buuk`. Dřívější průchod
pro část kódu se nezapočítává jako finální výsledek #2478.
Počet 101 patří tomuto porovnání. Dřívější údaj 100 označuje jen zbytek
původní skupiny z GitHub reportu. U nových podprahových souborů je review
povinné i bez předchozího skóre.

### Rozsah 51 souborů bez Code Health

Lokální CodeScene CLI 1.0.67 (`2901d618`) odmítlo u každé z 51 cest typ
souboru s hlášením `Unsupported file-type`. Cílená delta pro stejných
51 cest vyšla `no-applicable-changes` s 0 způsobilými a 0 prověřenými
soubory. Zbývajících 403 cest odpovídá počtu způsobilých i prověřených
v celé deltě. Vynechání vyplývá z podpory formátu v Code Health.

| Formát | Počet | Obsah v této deltě |
| --- | ---: | --- |
| Markdown `.md` | 35 | Projektová dokumentace a technické důkazy. |
| JSON `.json` | 12 | Sedm souborů s důkazy, dva vstupy pro review ATP, dvě metadata přípravků Saved RNG a jedna tabulka časů Fast CI. |
| YAML `.yml` | 2 | Definice workflow Fast CI a Gen II hybrid platform. |
| Gzip `.gz` | 2 | Komprimované SQLite přípravky historické kompatibility Saved RNG. |

[Přesné cesty a důvod po souborech](results/gen2_p0_2478_quality/codescene-unscored-paths.csv) ·
[Cílená delta](results/gen2_p0_2478_quality/2478-codescene-unscored-delta.json) ·
[Originální diagnostika všech 51 cest](results/gen2_p0_2478_quality/2478-codescene-unscored-review.json) ·
[Podpora formátů v CodeScene](https://www.codescene.io/docs/usage/language-support.html).

Workflow, data a přípravky dál patří do příslušného review a akceptace.
CSV se sestavilo z rozdílu přesné dvojice SHA a ověřilo proti diagnostice
CLI pro každou cestu. Soubor s vynechanými cestami lze reprodukovat z jeho
prvního sloupce a předat `cs delta BASE HEAD --file-list paths.txt --output-format json --include-metadata`.

### Soubory s prioritou při review

| Oblast prvního review | Signál z celé delty | Co doložit k uzavření |
| --- | --- | --- |
| Validace referenčního losu FAX | `fax_reference_player_draw.py` 8,14 → 6,61. `validate_source_draw` má složitost 56 → 69 a přibývá samostatné ověření oprav kvalifikace. | Porovnat platný původní los s opravou kvalifikace a doložit odmítnutí neplatných účastníků či topologie. `test_fax_reference_player_draw.py`, `test_gen2_l5_post_draw_repair_e2e.py`. |
| Počáteční divoké karty | `native_initial_wild_cards.py` 7,21 → 5,74. `_validate_ordinal_review_fields` spojuje více předpokladů autoritativního potvrzení. | Doložit přesný týden, vazbu na schválený záměr a odmítnutí změny účastníka nebo pozice. `test_gen2_native_initial_wild_cards.py`. |
| Autorita přes hranici týdne | `native_cross_week.py` 8,83 → 7,47. Propojení `_compatible_slot_authority` s plánem slotu má další podmínky. | Doložit společný vstup simultánních událostí a odmítnutí cizího nebo neúplného slotu v proudech Portfolio i Q/Main. `test_gen2_native_portfolio_cross_week.py`, `test_gen2_native_qmain_cross_week.py`. |
| Autoritativní výsledky a body | `native_canonical_ranked_awards.py` 9,41 → 8,27. `_native_result_rows` má složitost 18. | Doložit správné body a srovnání hraného zápasu, walkoveru a případu bez příspěvku do žebříčku. Použít stávající doklady z bloků 2 a 3. |
| Katalog a Portable publikace | `managed_registry.py` 7,00 → 5,86. Přibývají odpovědnosti kolem ověření stagingu a rezervací. Nový `portable/managed.py` má 9,68, především kvůli parametrům rozhraní. | Doložit opakování požadavku, nesouběžný zápis, atomickou publikaci a zachování staré kariéry při selhání. Použít `test_gen2_portable_transactional_recovery.py` a skutečný Managed HTTP přenos. |
| Nové klientské validace | `web/src/api/gen2ManagedArchives.ts` 7,11 a `BestNReview.tsx` 9,09 na nové cestě. Pod prahem kvůli odlišným nálezům. | U Portable ověřit vazbu potvrzení na review a odmítnutí cizího výsledku či neplatné úlohy. U Best N ověřit identitu uložené revize a samostatné explicitní potvrzení. Rozhodnout po jednotlivých nálezech. |

Tato místa mají konkrétní kontrolní otázku k existujícím důkazům. Teprve
výsledek review určuje, zda vyžadují opravu. Před publikováním finálního
headu použít jednotlivá rozhodnutí a před integrací uzavřít označené
akceptační podmínky podle [kvalitativní politiky](../ENGINEERING_QUALITY_POLICY.md#review-evidence).

Pilot zpřesňuje mírnější pravidlo na skutečné testovací moduly.
`tests/conftest.py`, `tests/support/ordinary_template_audit.py`,
`tests/api/gen2_native_fork_stock_oracle.py`, frontendové testovací
nastavení a spouštěče kontrol spadají do přísného pravidla. Totéž platí pro
smíšené adresáře `tests/api/**` a `tests/experiment_gen2/**`, v nichž
některé `test_*.py` současně vyrábějí důkaz jako samostatný proces
(`test_gen2_sport_rng_v3.py`, `test_gen2_legacy_saved_rng.py`), a pro
spustitelný průkaz `tests/domain/test_country_rating_history.py`. Pravidla pro
refaktoringové a dohledové cíle jsou zapnutá pro každý rozsah. Před
publikováním ověřit, že nastavení projektu zachovává schválené cíle.

## SonarCloud po jednotlivých anotacích

Cloudový seznam #2478 obsahuje 23 záznamů na dosavadním headu. Dvacet je
`OPEN`, tři `FIXED`. Devatenáct otevřených má individuální důkaz ve
prospěch `False positive`. Jeden zůstává otevřený kvůli nasazení.
Zápis stavů vyžaduje uživatele s oprávněním `Administer Issues`.
Jmenný přístup v obou SQLite připojeních dokládají [sqlite3.Row](https://docs.python.org/3/library/sqlite3.html#sqlite3.Row),
`ManagedRunRegistry._connection` a `ImportReceiptStore.connect`.

| Anotace | Navržené rozhodnutí a konkrétní důkaz |
| --- | --- |
| [FAGuY](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFGjfwCbuKuFAGuY&open=AaK4SFGjfwCbuKuFAGuY&pullRequest=2478) · S8707 | **Otevřené riziko.** `archive_input.py:24` otevírá skutečnou lokální cestu. CLI ji čte z argumentu procesu. Spravované HTTP předává vlastní `upload.stream`. [Navržený kontrakt](../ENGINEERING_QUALITY_POLICY.md#proposed-archive-cli-trust-boundary) omezuje CLI na důvěryhodného lokálního operátora. Vzdálené služby ani LLM nesmějí předávat neověřené lokální cesty procesu s širšími právy. O uzavření rozhodne doložený způsob nasazení, identita účtu a způsob výběru cesty. Při zjištění takového wrapperu musí být jeho hranice důvěry opravena a ověřena. |
| [FAGuX](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFGjfwCbuKuFAGuX&open=AaK4SFGjfwCbuKuFAGuX&pullRequest=2478) · S9152 | **False positive.** `checked_archive_stream` po úspěšném čtení ověřuje stabilitu archivu. Životnost souboru a ZIP spravují vnější kontexty, které uklízejí i při výjimce. |
| [FAGuZ](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFHlfwCbuKuFAGuZ&open=AaK4SFHlfwCbuKuFAGuZ&pullRequest=2478) · S9152 | **False positive.** V `compact_history.py` po `yield` probíhá publikace dokončené dávky. Vnitřní `observe_validated_results` uvolňuje pozorovatele a obnovuje kontext i při výjimce. |
| [FAGua](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFH9fwCbuKuFAGua&open=AaK4SFH9fwCbuKuFAGua&pullRequest=2478) · S6663 | **False positive.** `_home` čte pojmenované `storage_id` z řádku interního katalogu před ověřením slotu. |
| [FAGub](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFH9fwCbuKuFAGub&open=AaK4SFH9fwCbuKuFAGub&pullRequest=2478) · S6663 | **False positive.** Ověření uloženého slotu čte `storage_id` z `_ready_run_row`. |
| [FAGuc](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFH9fwCbuKuFAGuc&open=AaK4SFH9fwCbuKuFAGuc&pullRequest=2478) · S6663 | **False positive.** Rezervace čte `state` z katalogové transakce a odmítá zrušený stav. |
| [FAGud](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFH9fwCbuKuFAGud&open=AaK4SFH9fwCbuKuFAGud&pullRequest=2478) · S6663 | **False positive.** Druhé čtení téhož sloupce `state` rozpoznává dokončenou rezervaci při retry. |
| [FAGue](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFH9fwCbuKuFAGue&open=AaK4SFH9fwCbuKuFAGue&pullRequest=2478) · S6663 | **False positive.** `_open_published_import` ověřuje `run_id` z `_reserved_import_row`. |
| [FAGuf](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFH9fwCbuKuFAGuf&open=AaK4SFH9fwCbuKuFAGuf&pullRequest=2478) · S6663 | **False positive.** `get_ready_storage_info` promítá pojmenované `run_id` z hotového řádku. |
| [FAGug](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFH9fwCbuKuFAGug&open=AaK4SFH9fwCbuKuFAGug&pullRequest=2478) · S6663 | **False positive.** Projekce hotového řádku čte pojmenované `branch_id`. |
| [FAGuh](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFH9fwCbuKuFAGuh&open=AaK4SFH9fwCbuKuFAGuh&pullRequest=2478) · S6663 | **False positive.** Projekce hotového řádku čte pojmenované `display_name`. |
| [FAGui](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFH9fwCbuKuFAGui&open=AaK4SFH9fwCbuKuFAGui&pullRequest=2478) · S6663 | **False positive.** Projekce hotového řádku čte pojmenované `package_key`. |
| [FAGuj](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFH9fwCbuKuFAGuj&open=AaK4SFH9fwCbuKuFAGuj&pullRequest=2478) · S6663 | **False positive.** Projekce hotového řádku čte pojmenované `review_fingerprint`. |
| [FAGuk](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFH9fwCbuKuFAGuk&open=AaK4SFH9fwCbuKuFAGuk&pullRequest=2478) · S6663 | **False positive.** Projekce hotového řádku čte pojmenované `storage_id`. |
| [UNrHu](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK9NksENaG-I6tUNrHu&open=AaK9NksENaG-I6tUNrHu&pullRequest=2478) · S6663 | **False positive.** `_read_receipt` čte `receipt_json` z `r.*` v dotazu `ImportReceiptStore.lookup`. |
| [UNrHv](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK9NksENaG-I6tUNrHv&open=AaK9NksENaG-I6tUNrHv&pullRequest=2478) · S6663 | **False positive.** Stejný dotaz poskytuje `journal_state` jako explicitní alias spojení. |
| [UNrHw](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK9NksENaG-I6tUNrHw&open=AaK9NksENaG-I6tUNrHw&pullRequest=2478) · S6663 | **False positive.** Při porovnání potvrzení čte ověření `journal_state` z aliasu `t.state`. |
| [UNrHx](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK9NksENaG-I6tUNrHx&open=AaK9NksENaG-I6tUNrHx&pullRequest=2478) · S6663 | **False positive.** V témže ověření je `planned_receipt_json` jmenný sloupec vybraný z žurnálu `t`. |
| [UNrHy](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK9NksENaG-I6tUNrHy&open=AaK9NksENaG-I6tUNrHy&pullRequest=2478) · S6663 | **False positive.** V témže porovnání je `receipt_json` jmenný sloupec vybraný přes `r.*`. |
| [UNrHz](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK9NksENaG-I6tUNrHz&open=AaK9NksENaG-I6tUNrHz&pullRequest=2478) · S6663 | **False positive.** `same_request` je explicitní SQL alias porovnání identity požadavku. |
| [FAGul](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SFI8fwCbuKuFAGul&open=AaK4SFI8fwCbuKuFAGul&pullRequest=2478) · S7493 | **FIXED.** HTTP příprava nahrávky otevírá `TemporaryFile` přes `anyio.to_thread.run_sync`. Potvrdit na finálním reportu. |
| [FAGuV](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SE2OfwCbuKuFAGuV&open=AaK4SE2OfwCbuKuFAGuV&pullRequest=2478) · S8786 | **FIXED.** Browser kontroluje body kvalifikace a hlavní soutěže vzorem s pevným oddělovačem v jednom odstavci. |
| [FAGuW](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK4SE2OfwCbuKuFAGuW&open=AaK4SE2OfwCbuKuFAGuW&pullRequest=2478) · S8786 | **FIXED.** Browser kontroluje výhry a prohry vzorem s pevným oddělovačem v jednom odstavci. |

**Hranice S8707 ověřená ve zdrojích.** Argument `archive` je explicitní
`Path` v interních CLI podřízených příkazech. Větev `serve-managed`
spouští samostatnou loopback aplikaci. Obě spravované importní cesty,
synchronní i přes frontu, používají soubor vytvořený z těla požadavku
službou a předávají pouze jeho otevřený stream. `open_archive_input`
volá lokální otevření jen pro skutečný `Path`. Kontroly správného typu
a identity souboru ověřují operaci otevření. Oprávnění vyplývá z účtu
a nasazení volajícího. Jeho skutečné používání mimo tento repozitář
Product Owner zatím nemohl potvrdit. S8707 má proto stav `needs_review`
a zůstává blokátorem před schválením integrace. Uzavře ho potvrzení, že
nasazení používá pouze schválený model důvěryhodného operátora, nebo
doložená oprava a ověření konkrétního wrapperu.

Lokální skutečná závada S5754 zůstává opravená v `05799c4a6871a868f962efec6feda188d41e9d25`.
Signály přerušení při záloze projdou po úklidu pracovních souborů a
potvrzený stav zůstane čitelný. Původních šest cílených testů prošlo.
[Cloudový výsledek starého headu](https://github.com/Jasmetk0/squash-tour-beta/runs/161823365835).

## Akceptace v jednom společném cyklu

1. **Před spuštěním.** Určit finální SHA a base. Uzavřít věcné review včetně
   případného wrapperu kolem CLI. Ověřit, že případná změna oproti
   `fdbda8dc` obsahuje pouze schválené podklady a opravy. Připravit manifest
   [p0-2478-required-358.txt](results/gen2_p0_2478_quality/p0-2478-required-358.txt).
   Obsahuje přesné dříve schválené identity,
   347 původních s uloženým otiskem
   `a414c87694bf330bdba5a9fa483cdd03022fcc7b13878ec288f9d192c6b9c166`
   a 11 později přidaných. [Příkazové bloky #2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8147382550),
   [upřesnění #2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8151233032).
2. **Existující automatické kontroly po jednom schváleném posunu Draftu.**
   Běžný `synchronize` spustí Fast CI a připojené analyzátory. Zaznamenat
   skutečný pracovní strom testu, `pull_request.base.sha` a
   `pull_request.head.sha`. Když Fast CI testuje dočasný merge checkout,
   ověřit oba jeho rodiče. Pro audit použít aktuální sběr a telemetry
   z `backend-preflight`, `backend-critical-shards` a ověření matice.
   Vyžadovat 18 neprázdných oddílů bez překryvu. Na case level spárovat přesné
   node IDs se schválenou množinou 358 a ověřit průchod včetně teardown.
   Ve starém běhu bylo 336 průchodů a 22 bez úplného běhu. Jejich seznam je
   [p0-2478-prior-linux-incomplete-22.txt](results/gen2_p0_2478_quality/p0-2478-prior-linux-incomplete-22.txt).
   Staré výsledky se nezapočítají.
   [Starý běh 52322754309](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52322754309).
3. **Doplňková linuxová evidence stejného SHA.** Použít existující Linux
   x86-64 mimo GitHub Actions, pokud je autorizovaný. Recyklovat ověřené
   artefakty Fast CI z tohoto headu a spouštět pouze přesné chybějící
   případy a specifické brány. Fast CI publikuje ověřený
   `critical-results-attempt-<attempt>/results.json`. Jeho digest spárovat
   s `matrix_receipt` stejného běhu a zkontrolovat všech 358 identit proti
   manifestu podle příkazu níže. Při chybějícím překryvu použít
   výslovný seznam s `GITHUB_EVENT_NAME=critical_partition_acceptance`.
   Ověřit také dva přeskočené případy z Windows
   `test_cleanup_skips_linked_job_parent` a
   `test_sqlite_write_limit_during_import_leaves_no_partial_file`.
4. **Nativní determinismus.** Celá delta odpovídá filtrům existujícího
   workflow `Gen II hybrid platform acceptance`; zahrnuje změnu
   samotného workflow a nativního zapisovače. Stejný `synchronize` spouští
   i jeho Linux x64 job, který ověřuje dvě sestavení, jejich shodu a
   nativní ABI. `TEST_RNG_V3_INTEGRATION=1 TEST_RNG_V3_COHORT=1` musí skutečně provést
   `tests/experiment_gen2/test_gen2_sport_rng_v3.py::test_saved_sport_rng[52]`
   a odpovídající `[61]` na nativním zapisovači. Ověřit oba výsledky
   jmenovitě v logu tohoto headu. Zachovat i důkazy historických režimů a
   odmítnutí změněných Saved dat. Při existenci tohoto důkazu přeskočit
   duplicitní lokální sestavení a testy z bloku 3. Manuální
   `gen2-integration-regression.yml` představuje samostatný rozsáhlý běh.
5. **Kontrakty a frontend.** Z výsledků stejného headu vyžadovat Portable
   Full, Custom, Compact, Independent Copy, Replace, přerušení a obnovu,
   Replay, Restore, Fork a ověřené historie v API. Dále změněné ATP a
   sportovní kontrakty podle kroku review, cílený frontend a produkční
   build. Pro Managed Admin a Managed Viewer využít jejich standardní
   Chromium joby vyvolané stejným `synchronize`. Ready-only scénáře,
   například relevantní Native Global Slots, vyžadují vlastní důkaz ve
   schváleném Linuxu mimo Actions, mají-li se uzavřít v jediném
   cyklu Actions. Zůstat v Draftu a nepřepínat Ready jako druhý spouštěč.
   Neběžet znovu celé vrstvy s doloženým průchodem na stejném SHA.
6. **Konec.** Vyžadovat skutečně úspěšný Fast CI, CodeQL, CodeScene,
   SonarCloud a všechny příslušné důkazy z kroků 2 až 5. Vyhodnotit
   bezpečnostní a spolehlivostní hodnocení na novém headu. V #2476 uložit
   SHA, důkazy pro všech 358 případů, audit 18 oddílů, výsledek nativního RNG,
   přehled provedených/neprovedených bran a rozhodnutí k integraci. Pokud
   schválený rozsah nemá kde doplňkovou akceptaci provést, #2478 zůstává
   v HOLD do dalšího rozhodnutí Product Ownera. Referenční FAX a úplné
   historické ATP sezóny mají vlastní dřívější požadavky na akceptaci.

### Kontrola povinných identit z ověřeného reportu

Po ověření receipt a integrity reportu podle kroku 3 použít tento
příkaz pro schválený manifest a `results.json` z téže matice.
Vypíše právě případy, pro které chybí úplný průchod. Při neprázdném
výstupu uchovat jejich seznam pro doplňkovou linuxovou evidenci.

```bash
python3 - "$manifest" "$verified_results" <<'PY'
import json
import sys
from pathlib import Path

manifest, verified_results = map(Path, sys.argv[1:])
expected = manifest.read_text(encoding="utf-8").splitlines()
if len(expected) != 358 or len(set(expected)) != 358 or not all(expected):
    raise SystemExit("Invalid P0 manifest")
outcomes = json.loads(verified_results.read_text(encoding="utf-8"))
missing = [node for node in expected if outcomes.get(node) != "passed"]
for node in missing:
    print(node, outcomes.get(node, "missing"), sep="\t")
print(f"P0 executed successfully: {358 - len(missing)}/358", file=sys.stderr)
raise SystemExit(bool(missing))
PY
```

## Převzetí konfigurace a návrat

- **CodeScene.** Otevřít [nastavení projektu](https://codescene.io/projects/88726/config/delta-analysis)
  v existujícím přihlášeném profilu GitHubu, opsat či exportovat název
  profilu, práh nového kódu, rozsah cest a cíle. Připravený soubor
  `.codescene/custom-quality-gates.json` se načítá z PR větve. Převzetí
  proběhne schváleným posunem PR na přesný konfigurační commit. Případná
  změna v CodeScene UI vyžaduje samostatné potvrzení hodnoty. Návrat je
  revert souboru a ověření původního profilu.
- **SonarCloud.** Pro případ schválení jednotlivých nálezů se přihlásit do
  [Issues #2478](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&pullRequest=2478)
  s oprávněním **Administer Issues**, otevřít konkrétní ID, připojit jeho
  důkaz a teprve poté případně zvolit **False positive**. Otevřený S8707
  ponechat otevřený do ověření hranice důvěry. Tři již opravené anotace
  nepotřebují ruční změnu. V případě chybného rozhodnutí použít **Reopen**.
  Brána Sonar way se neupravuje.
- **GitHub.** Po potvrzení reportů použít samostatný
  [návrh rulesetu](results/gen2_p0_2478_quality/gen2-quality-github-ruleset.proposed.json). V
  [Settings → Rules → Rulesets](https://github.com/Jasmetk0/squash-tour-beta/settings/rules)
  připravit nový Branch ruleset omezený na `refs/heads/buuk`, bez bypassu,
  ve stavu **Disabled**. Přidat `Fast CI Final` od GitHub Actions,
  `CodeQL` od GitHub Advanced Security, `SonarCloud Code Analysis` od
  SonarQube Cloud a `CodeScene Code Health Review (buuk)` od CodeScene.
  Zkontrolovat ve starších a pilotních reportech, že aplikace skutečně
  dodávají kontext, včetně režimu dokumentačního PR. Historický #2244 má
  tři kontroly aplikací a předchází nynější ověřované podobě `Fast CI Final`.
  Podmínku povinného automatického přebazování ponechat vypnutou.
  Shodu s aktuální `buuk` doloží ruční kontrola přesné dvojice SHA
  před integrací. Přepnout na **Active** až po samostatném schválení.
  Návrat je opět **Disabled** na tomto novém pravidle. Stávající
  `Protect buuk` se neupravuje. [Stávající ruleset](https://github.com/Jasmetk0/squash-tour-beta/rules/24894900).
