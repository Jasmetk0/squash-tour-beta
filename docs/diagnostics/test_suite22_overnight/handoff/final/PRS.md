# Integrační mapa Test Suite 2.2

Základem je [`642e209574408af660c8c44713e6e6133812aad9`](https://github.com/Jasmetk0/squash-tour-beta/commit/642e209574408af660c8c44713e6e6133812aad9). Následuje pořadí technické revize pro vlastníka, nikoli souhlas se začleněním. Číslování označuje kontrolní body, ne pokyn sloučit všech dvacet větví. Přímé odkazy na SHA, CodeScene, SonarCloud a CodeQL jsou v [tabulce stavu](STATUS.md). [Mapa Git stromů](trees.json) obsahuje přesné zdroje, soubory vůči oběma základnám, návaznost na rodičovská PR a skutečné překryvy.

## Co se musí vyřešit ručně

Porovnal jsem 20 vlastních a 32 navazujících nebo referenčních větví. Všech 52 lze po obsahové stránce jednotlivě zkombinovat s ověřeným buuk. To neověřuje běh enginu. Celkem je 190 dvojic mezi vlastními návrhy a 640 dvojic vůči ostatním. Pět dvojic mění alespoň jednu stejnou cestu. Použil jsem třítečkový diff bez detekce přejmenování a pro společné cesty výpočet git merge-tree bez přepnutí větví, vytvoření integračního commitu nebo aktualizace jakékoli větve. Rozdílné cesty nevylučují logickou závislost.

| Dvojice | Překryv a postup |
| --- | --- |
| #2216 a #2190 | Konflikt v docs/TEST_SUITE_TELEMETRY.md. Oba upravují i tools/run_pr_critical_shard.py. #2190 odložit kvůli citlivosti W2 na identitu. |
| #2231 a #2190 | Konflikt v tests/api/conftest.py. Každý test musí mít nezávislou pracovní kopii. Ponechat W2 přípravu ve výchozím stavu. |
| #2223 a #2229 | Konflikt v .github/workflows/ci.yml. Uchovat šířku backendu, mapu neznámých cest, kontrolu SHA a fáze. U webu uchovat seznam závislostí výběru včetně samotného helperu, výjimky pro samostatné cesty a příkaz s potvrzením vykonání. Ověřit i výsledek smíšeného PR. |
| #2221 a #2231 | V gen2-internal.yml při simulaci nevznikl konflikt. Ověřit sjednocení spouštěcích cest, sqlite_seed.py a skutečnou párovou migraci na novém checkoutu. |
| #2225 a #2193 | Tři společné moduly v tests/api. #2193 je předek #2225. Na revizi předložit jen celé #2225 se zachovaným nezávislým Inspect. |

Předchozí lokální sestavy [9 návrhů a doplňky](review/previous-combined.json.gz) a [13 návrhů a doplňky](review/previous-matrix.json.gz) dosáhly kolekcí 8 315 / 5 366 a 8 417 / 5 468. Na druhé se skutečně dokončily jen lokální shardy 0, 11 a 8 se 2, 554 a 434 úspěchy. Záznamy obsahují původní piny a lokální identitu. Jde o vývojové kombinace, ne o složený běh všech dnešních hlav.

### 1 · [#2217](https://github.com/Jasmetk0/squash-tour-beta/pull/2217) · Inventář a audit relevance

[`fd2062faaea1074a115c4304ff8a62291ae85c04`](https://github.com/Jasmetk0/squash-tour-beta/commit/fd2062faaea1074a115c4304ff8a62291ae85c04) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/fd2062faaea1074a115c4304ff8a62291ae85c04/docs/diagnostics/test_suite22_overnight/inventory/SOURCE_REVIEW.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2217/files)

Nástroj tools.suite_inventory a kontrola zdrojů pro 1 465 modulů, pomocných souborů a ovladačů, 60 workflow a 49 položek Gen II. Pokrývá 7 899 pytest ID včetně 40 v tools/tests a 4 171 případů Vitest. Má i důkazy u duplicit a generací.

**Riziko a návaznost.** Výchozí snímek před novými testy. Kategorie se překrývají, statická vazba nedokládá spuštěný runtime. Při integraci znovu vygenerovat rozdíl. Nic automaticky nevyřazovat.

**Doporučení.** První podklad pro revizi. Žádné vypnutí podle kategorie.

Fast CI [49527207113](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49527207113) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

### 2 · [#2235](https://github.com/Jasmetk0/squash-tour-beta/pull/2235) · Samostatné importy

[`204aff626ab2ba494a416a7e498d5363c717f7c2`](https://github.com/Jasmetk0/squash-tour-beta/commit/204aff626ab2ba494a416a7e498d5363c717f7c2) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/204aff626ab2ba494a416a7e498d5363c717f7c2/docs/diagnostics/test_suite22_overnight/import-order/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2235/files)

Šest kvalifikovaných importů a odstranění dvou zásahů do vyhledávací cesty ve skupině sedmi souborů. Dříve dva moduly samostatně nešlo sesbírat. Zachováno 63 případů, 330 asercí a 199 ověřených vazeb.

**Riziko a návaznost.** Bez textové kolize. Při zavedení před #2241 znovu ověřit vazbu na test_authoritative_slot_matches, oba směry pořadí a 17 dříve blokovaných případů.

**Doporučení.** Cíleně ověřeno. Kontrola samostatné kolekce po složení.

Fast CI [49504981647](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504981647) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

### 2 · [#2236](https://github.com/Jasmetk0/squash-tour-beta/pull/2236) · Skutečný start a vypnutí API

[`e7bf1d564716557f599991f38a1353149972755f`](https://github.com/Jasmetk0/squash-tour-beta/commit/e7bf1d564716557f599991f38a1353149972755f) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/e7bf1d564716557f599991f38a1353149972755f/docs/diagnostics/test_suite22_overnight/lifespan/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2236/files)

Tři zastaralé náhrady objektu nahrazuje izolovaná aplikace se SQLite a workerem. Sedm testů včetně výjimky a zrušení, 20 negativních pokusů. Ověřují se i vedlejší účinky importu.

**Riziko a návaznost.** Vedlejší společný běh vrátil storage_busy v jednom ze 13 případů. Obě pořadí následně prošla. Po spojení s #2213 ověřit znovu celý životní cyklus.

**Doporučení.** K revizi. Neuzavírat výkyv SQLite jen úspěšným opakováním.

Fast CI [49526074781](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49526074781) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

### 2 · [#2219](https://github.com/Jasmetk0/squash-tour-beta/pull/2219) · Levnější FIFA fixtures

[`5bc8b8d77e5b43a30eba12d361520235072a6c69`](https://github.com/Jasmetk0/squash-tour-beta/commit/5bc8b8d77e5b43a30eba12d361520235072a6c69) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/5bc8b8d77e5b43a30eba12d361520235072a6c69/docs/diagnostics/test_suite22_overnight/fifa_fixtures/HOSTED.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2219/files)

Sedm modulů připraví skutečný podklad jednou na modul a předají jednotlivým testům soukromou hlubokou kopii. 28 sestavení kleslo na 8. Všech 36 případů a 246 asercí zachováno.

**Riziko a návaznost.** Týká se generování diagnostických podkladů, nikoli sportovního výpočtu nebo osmičlenného forku. Zopakovat izolaci, pořadí a kontrolu změn vstupu po spojení s #2216.

**Doporučení.** Nejsilnější změřený lokální přínos. Kandidát k časné revizi.

Fast CI [49442781674](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49442781674) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

### 3 · [#2222](https://github.com/Jasmetk0/squash-tour-beta/pull/2222) · Veřejný Saved Viewer

[`b70adf19aeb9b18443e69ee55e01bc462af3ac12`](https://github.com/Jasmetk0/squash-tour-beta/commit/b70adf19aeb9b18443e69ee55e01bc462af3ac12) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/b70adf19aeb9b18443e69ee55e01bc462af3ac12/docs/diagnostics/test_suite22_overnight/viewer/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2222/files)

Aktualizace dvou testovacích modulů. Phase 1A měla 24 selhání z 84, nyní 88 případů. Module 17 měl jedno selhání ze 196. Odložená odpověď odlišuje veřejné čtení od sedmi starších čteček. Celkem 284 případů.

**Riziko a návaznost.** Vědomá oprava starých očekávání. Nezaměnit veřejný Viewer se starší cestou Predictor. Ani tento test neřeší čtení neuloženého W3 nad uloženým W2.

**Doporučení.** K věcné revizi UI před #2227 a #2229.

Fast CI [49450993467](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49450993467) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

### 3 · [#2227](https://github.com/Jasmetk0/squash-tour-beta/pull/2227) · Ochrana Vieweru proti zápisu

[`122041197c6593ab098157b68265b91592826a2d`](https://github.com/Jasmetk0/squash-tour-beta/commit/122041197c6593ab098157b68265b91592826a2d) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/122041197c6593ab098157b68265b91592826a2d/docs/diagnostics/test_suite22_overnight/viewer-guards/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2227/files)

Pět sad odlišuje lokální navigaci, hledání a opakování čtení od skutečných zápisů. Osm selhání bylo reprodukováno na základu, zachována původní ID a přidány negativní zkoušky.

**Riziko a návaznost.** Spolu s #2222 a #2228 ověřit celé Vitest na novém pinu. Kontroly zdroje samotné nedokazují žádný zápis přes HTTP.

**Doporučení.** K revizi s původními osmi selháními a 37 mutacemi.

Fast CI [49468875416](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49468875416) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

### 3 · [#2228](https://github.com/Jasmetk0/squash-tour-beta/pull/2228) · Spouštění Admin diagnostik

[`95941031524d0da497fd79e7c4719e316776592c`](https://github.com/Jasmetk0/squash-tour-beta/commit/95941031524d0da497fd79e7c4719e316776592c) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/95941031524d0da497fd79e7c4719e316776592c/docs/diagnostics/test_suite22_overnight/admin-diagnostics/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2228/files)

Izolovaný QueryClient při připojení testované komponenty. Pět původních selhání odstraněno, tři nové kontroly, 8 platných případů a 22 odmítnutých poruch.

**Riziko a návaznost.** Překrývá se věcně s úplným běžícím webem. Zachovat oddělené klienty a kontrolu českých textů. Bez zásahu do produkčního Adminu.

**Doporučení.** K revizi před společným webovým během.

Fast CI [49463350575](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49463350575) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

### 3 · [#2237](https://github.com/Jasmetk0/squash-tour-beta/pull/2237) · Kontroly Apply a Entry

[`b340676c02fbc3166b319a6c215b2bed4160dfd0`](https://github.com/Jasmetk0/squash-tour-beta/commit/b340676c02fbc3166b319a6c215b2bed4160dfd0) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/b340676c02fbc3166b319a6c215b2bed4160dfd0/docs/diagnostics/test_suite22_overnight/web-guards/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2237/files)

Sedm nových testů ve třech UI sadách a zpřesnění dvou existujících. Ověření posledního znaku otisku, samostatného Draft a Saved HEAD i zmrazení obsazeného slotu. Sedm dříve přehlédnutých chyb zachyceno.

**Riziko a návaznost.** Chybí společný úplný Vitest se současnými #2229 a #2222. Starší společný webový důkaz tuto změnu neobsahoval.

**Doporučení.** K revizi před společným webovým během.

Fast CI [49528041296](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49528041296) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

### 4 · [#2226](https://github.com/Jasmetk0/squash-tour-beta/pull/2226) · Odkaz do země v prohlížeči

[`3fa3cd8ceaad4481e823e77b67b60a0be920bec3`](https://github.com/Jasmetk0/squash-tour-beta/commit/3fa3cd8ceaad4481e823e77b67b60a0be920bec3) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/3fa3cd8ceaad4481e823e77b67b60a0be920bec3/docs/diagnostics/test_suite22_overnight/cohort/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2226/files)

Oprava konkrétního CSS výběru řádku pro kontextový odkaz s fromCountry. Kontroly 23 stran a 552 položek POL. Samostatný reálný průchod s 1 000 hráči, SQLite, Save a restartem.

**Riziko a návaznost.** Přímo odpovídá neúspěchu #2224. Vložit před #2224 do zkušebního checkoutu. Opakovat hlavně chybovou úlohu, výsledky mezi PR nepřenášet.

**Doporučení.** Prošlo samostatně. Na společném SHA dosud neověřeno.

Fast CI [49458941360](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49458941360) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

Ruční zkoušky na této hlavě jsou [49458950730](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49458950730) success.

Přeskočená workflow na Draftu jsou [Pre-alpha Large Initial Player Cohort Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49458941335).

### 4 · [#2238](https://github.com/Jasmetk0/squash-tour-beta/pull/2238) · Sportovní body, Race a uzavření

[`6c159e0a024712df4a5b139189182a9cd3367b09`](https://github.com/Jasmetk0/squash-tour-beta/commit/6c159e0a024712df4a5b139189182a9cd3367b09) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/6c159e0a024712df4a5b139189182a9cd3367b09/docs/diagnostics/test_suite22_overnight/domain/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2238/files)

Devět nových kritických případů v pěti modulech, 28 původních zachováno. Skutečné shody při rovnosti bodů, Best N, Race, výběr Finals a opakovaný příspěvek. Kontroly závěru sezony a kalendáře.

**Riziko a návaznost.** Sdílená doména. Po #2218, #2220, #2234 porovnat s jejich aktuálním výsledkem. Sedm případů s podobným během Calendar má rozdílné prostředí. Native Full Simulation ani nespouštěla jeden z triggerujících modulů.

**Doporučení.** K revizi s vlastníkem sportovních pravidel. Žádná změna pravidel.

Fast CI [49532353891](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49532353891) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

Ruční zkoušky na této hlavě jsou [49534010349](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49534010349) success.

Přeskočená workflow na Draftu jsou [Pre-alpha Native Full Simulation](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49532353783).

### 4 · [#2240](https://github.com/Jasmetk0/squash-tour-beta/pull/2240) · Identita Full Simulation v hybridních scénářích

[`a5f3e2d693801917dbf110e984f18d53640f6b57`](https://github.com/Jasmetk0/squash-tour-beta/commit/a5f3e2d693801917dbf110e984f18d53640f6b57) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/a5f3e2d693801917dbf110e984f18d53640f6b57/docs/diagnostics/test_suite22_overnight/hybrid/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2240/files)

Šest kritických modulů ze 67 na 164 případů. Vazba na původní Preview, příkaz, horizont, tři výsledky enginu, žebříček, Save, historii a opakování. Dříve test prošel na vlastní chybě stubu. Všech 42 poruch zachyceno.

**Riziko a návaznost.** Jde o scénáře Full Simulation. Název Hybrid zde sám neoznačuje C++ či Gen II. Osm ručních běhů nelze přenést na jiné SHA. Zachovat stávající filtr šesti starších workflow.

**Doporučení.** K revizi s reálnými průchody prohlížeče.

Fast CI [49538263588](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538263588) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

Ruční zkoušky na této hlavě jsou [49538402168](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538402168) success, [49538385594](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538385594) success, [49538373265](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538373265) success, [49538362964](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538362964) success, [49538353431](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538353431) success, [49538341733](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538341733) success, [49538330676](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538330676) success, [49538319750](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538319750) success.

Přeskočená workflow na Draftu jsou [Pre-alpha Hybrid Ranking Closure Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538263648), [Pre-alpha Full Simulation Real Hybrid Week Transition Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538263645), [Pre-alpha Real Cyclic Tie Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538263853), [Pre-alpha Saved Group Edition Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538264108), [Pre-alpha Two-Round Hybrid Championship Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538263626), [Pre-alpha Full Simulation Week 61 Save Boundary Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538263763), [Pre-alpha Full Simulation Real Hybrid Second Week Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538264151), [Pre-alpha Full Simulation Same Parent Restart Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538263562).

### 5 · [#2221](https://github.com/Jasmetk0/squash-tour-beta/pull/2221) · Porovnání původního enginu a Gen II

[`45ad9567db2a0d4c3081f9f8d341c07ea5d01ba4`](https://github.com/Jasmetk0/squash-tour-beta/commit/45ad9567db2a0d4c3081f9f8d341c07ea5d01ba4) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/45ad9567db2a0d4c3081f9f8d341c07ea5d01ba4/docs/diagnostics/test_suite22_overnight/gen2/ranking/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2221/files)

Párový test W4, W5, W6 a S2 W1, párové odmítnutí, restart, Restore a opakovaná publikace. Nezávislá očekávání pro pořadí a předchozí otisky. Samostatný běh 11 + 24 + 1. Všech 104 cílených zásahů do odpovědí odmítnuto.

**Riziko a návaznost.** Ve workflow gen2-internal.yml ponechat společně s #2231 oba seznamy vstupů. Na #2189 opakovat i S2 W2 až W5. Zjištěný rozdíl v historii je mimo schválenou ekvivalenci.

**Doporučení.** Přidat jen souběžnou kontrolu. Nerušit žádný scénář Saved v2.

Fast CI [49515659862](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49515659862) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

Další běhy PR zahrnují [49515659914](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49515659914) success.

### 5 · [#2224](https://github.com/Jasmetk0/squash-tour-beta/pull/2224) · Spouštění prohlížečů podle sdílených vstupů

[`b6881bac54fe7aebef3d4c752df9b51cb6d42403`](https://github.com/Jasmetk0/squash-tour-beta/commit/b6881bac54fe7aebef3d4c752df9b51cb6d42403) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/b6881bac54fe7aebef3d4c752df9b51cb6d42403/docs/diagnostics/test_suite22_overnight/browser-inputs/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2224/files)

Osmnáct dalších doslovných cest ve čtrnácti Ready nebo ručních workflow. Zkoušky 16 skutečných spuštění nástrojů a 424 negativních případů. Stávající pravidla šesti Hybrid zůstala.

**Riziko a návaznost.** Ruční sada 13 ze 14. Neúspěšná úloha 49455216172 při 1 000 hráčích má opravu v #2226. Přidané cesty mohou spotřebu zvýšit, bez schválení je nezavádět.

**Doporučení.** Pozastavit do ověření společně s #2226 a schválení výběru.

Fast CI [49453045359](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045359) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

Ruční zkoušky na této hlavě jsou [49455326524](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455326524) success, [49455320082](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455320082) success, [49455222863](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455222863) success, [49455216172](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455216172) failure, [49455208902](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455208902) success, [49455101454](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455101454) success, [49455094500](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455094500) success, [49455087899](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455087899) success, [49455080568](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455080568) success, [49454566426](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49454566426) success, [49454558762](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49454558762) success, [49454551497](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49454551497) success, [49454543139](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49454543139) success, [49454219686](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49454219686) success.

Přeskočená workflow na Draftu jsou [Pre-alpha Hybrid Ranking Closure Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045344), [Pre-alpha Full Simulation Boundary Targets Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045367), [Pre-alpha Full Simulation Server Tasks Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045338), [Pre-alpha Real Cyclic Tie Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045366), [Pre-alpha Full Simulation Same Parent Restart Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045328), [Pre-alpha Week 2 Ranking Integrity Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045327), [Pre-alpha Full Simulation Controls Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045346), [Pre-alpha Full Simulation Real Hybrid Second Week Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045035), [Pre-alpha Shell Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045383), [Pre-alpha Two-Round Hybrid Championship Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045355), [Pre-alpha Full Simulation Week 61 Save Boundary Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045684), [Pre-alpha Large Initial Player Cohort Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045377), [Pre-alpha Selected Append Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045089), [Pre-alpha Full Simulation Real Hybrid Week Transition Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045391).

### 5 · [#2225](https://github.com/Jasmetk0/squash-tour-beta/pull/2225) · Nezávislé ověření HEAD po Save

[`82fc29ce2487251a5c9adc6ac8fb6e2cb2b70639`](https://github.com/Jasmetk0/squash-tour-beta/commit/82fc29ce2487251a5c9adc6ac8fb6e2cb2b70639) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/82fc29ce2487251a5c9adc6ac8fb6e2cb2b70639/docs/diagnostics/test_suite22_overnight/postsave/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2225/files)

Obsahuje přesnou historii #2193. Obnovuje nezávislé Inspect po Save, před dalším příkazem a na hranici sezony. Kontroluje archiv, rozšíření, Restore, restart a dvě další revize. Zachycuje všech 6 změn HEAD a 163 variant poruch.

**Riziko a návaznost.** #2193 nepřebírat zvlášť. Na #2195 nebyla současně tato kontrola. Na konečné kombinaci opakovat oba typy sezonní akceptace a cílené poruchy. Původní rychlostní přínos #2193 zde neplatí.

**Doporučení.** K revizi jako bezpečnější výsledek místo samostatného #2193.

Fast CI [49457937884](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49457937884) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

Ruční zkoušky na této hlavě jsou [49463499385](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49463499385) success, [49457963992](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49457963992) success.

Přeskočená workflow na Draftu jsou [Pre-alpha Native Tour Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49457937848), [Native career season and follow acceptance](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49457937843), [Saved v2 season acceptance](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49457937853), [Pre-alpha Native Tour API Acceptance](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49457937991).

### 5 · [#2239](https://github.com/Jasmetk0/squash-tour-beta/pull/2239) · W80 a skutečný restart

[`843939cf559a3d872ea14c2f8f7a35badec8c7af`](https://github.com/Jasmetk0/squash-tour-beta/commit/843939cf559a3d872ea14c2f8f7a35badec8c7af) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/843939cf559a3d872ea14c2f8f7a35badec8c7af/docs/diagnostics/test_suite22_overnight/restart/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2239/files)

Přísná vazba na roli odpovědi, identitu a otisky souborů včetně databáze při dvou nových procesech. 77 na 250 kontrol. Ze 36 narušení 33 původně prošlo, nyní 36 odmítnuto.

**Riziko a návaznost.** Calendar dokončil sběr, akceptace sama zůstává neúspěšná. Na dřívějších pinech vypršel limit GET a limit procesu. Chybí referenční Windows. Nezaměňovat se Saved v2 W80.

**Doporučení.** K revizi integrity důkazů. Neprokazuje připravenost kalendáře.

Fast CI [49533103009](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49533103009) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

Další běhy PR zahrnují [49533103052](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49533103052) success.

### 6 · [#2223](https://github.com/Jasmetk0/squash-tour-beta/pull/2223) · Kritická matice a selhání výběru

[`a36cabb07875ab55062b1194034d6f7ee9608a7a`](https://github.com/Jasmetk0/squash-tour-beta/commit/a36cabb07875ab55062b1194034d6f7ee9608a7a) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/a36cabb07875ab55062b1194034d6f7ee9608a7a/docs/diagnostics/test_suite22_overnight/matrix/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2223/files)

Ověření základní a zdrojové revize, rodičů checkoutu, 5 159 původních ID, 25 vazeb fixtures, 17 podtestů, povolených důvodů a fází pěti přeskočení. Neznámé změny vedou k širšímu výběru. Chyba nesmí uspět.

**Riziko a návaznost.** Ruční složení ci.yml s #2229. Zachovat všechny preflighty. Přehra 118 historických diffů vybírá dvě další změny. Cena je model, žádná vykázaná úspora.

**Doporučení.** Schválit rozšíření zvlášť a před #2229 zopakovat negativní volby.

Fast CI [49455899079](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455899079) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

Další běhy PR zahrnují [49455899094](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455899094) success, [49455899096](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455899096) success.

### 6 · [#2229](https://github.com/Jasmetk0/squash-tour-beta/pull/2229) · Důkaz výběru frontendu

[`5311c2e0df4cf6f91c752037f68a7fa33fcc45a8`](https://github.com/Jasmetk0/squash-tour-beta/commit/5311c2e0df4cf6f91c752037f68a7fa33fcc45a8) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/5311c2e0df4cf6f91c752037f68a7fa33fcc45a8/docs/diagnostics/test_suite22_overnight/frontend-proof/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2229/files)

Při selhání Gitu už nelze vrátit úspěch bez jediného npm příkazu. Kontrola SHA, obou diffů s NUL, podmínek checkoutu a vazby na vykonaný příkaz. Zachovává nezávislou stabilní i změněnou sadu.

**Riziko a návaznost.** Přímý konflikt s #2223. Přenést výstupy a výjimky z obou částí ci.yml. Nezavádět samostatný návrh zúžení grafu. Zkouška celého webu proběhla na odlišném stromu.

**Doporučení.** Podmíněno společným ověřením obou částí CI na jednom SHA.

Fast CI [49493280865](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49493280865) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

### 6 · [#2231](https://github.com/Jasmetk0/squash-tour-beta/pull/2231) · Neměnné vstupy, W52 a checkpoint

[`72f0c0e3b412a078e6f21e3e8fafe63e40c10760`](https://github.com/Jasmetk0/squash-tour-beta/commit/72f0c0e3b412a078e6f21e3e8fafe63e40c10760) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/72f0c0e3b412a078e6f21e3e8fafe63e40c10760/docs/diagnostics/test_suite22_overnight/w52-inputs/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2231/files)

Ověřený seed, soukromá záloha, ochrana WAL, W6 se soukromou VACUUM a sdílení pouze neměnného textu pro 23 dekodérů. Jeden další kontrolovaný Ready nebo ruční běh. 156 nových kritických kontrol.

**Riziko a návaznost.** Přímý konflikt s #2190 v tests/api/conftest.py. Sdílený gen2-internal.yml s #2221. Nová úloha může zvýšit cenu. W6 rychlejší prokázána nebyla. Opakovat s Phase 8 a #2207.

**Doporučení.** Podmíněno schválením vstupů a nákladů. Nezavádět další experiment s cestami.

Fast CI [49504639550](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504639550) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

Další běhy PR zahrnují [49504639395](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504639395) success, [49504639558](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504639558) success.

Ruční zkoušky na této hlavě jsou [49504715066](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504715066) success.

Přeskočená workflow na Draftu jsou [Pre-alpha Native Tour API Acceptance](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504640314), [Saved Revision Branch Review](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504639368), [Pre-alpha W52 shared input](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504639400), [Pre-alpha Native Global Slots](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504639454), [Pre-alpha Native Full Simulation](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504639422), [Pre-alpha Native Tour Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504639295), [Native Calendar Season Boundary API](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504639503).

### 7 · [#2216](https://github.com/Jasmetk0/squash-tour-beta/pull/2216) · Měřené váhy a objevování testů

[`f686d5bdd7d376c8250d3ca20371ed25baf463e7`](https://github.com/Jasmetk0/squash-tour-beta/commit/f686d5bdd7d376c8250d3ca20371ed25baf463e7) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/f686d5bdd7d376c8250d3ca20371ed25baf463e7/docs/diagnostics/test_suite22_overnight/scheduling/README.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2216/files)

Doplnění tools/tests do kolekce vrací 17 kritických a 23 dalších případů. Plánování celých modulů podle identity, úplných měření a nákladů sdílených fixtures. Zůstává 13 shardů.

**Riziko a návaznost.** Překryv s #2190 ve skriptu i dokumentaci, textový konflikt v docs/TEST_SUITE_TELEMETRY.md. Po všech přídavcích znovu změřit váhy a audit. Nepřevzít cizí odhady pro jiná ID.

**Doporučení.** Zavést až nad stabilním seznamem. Cíl pod 20 minut není stabilní.

Fast CI [49450566871](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49450566871) success. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).

Další běhy PR zahrnují [49450566877](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49450566877) success.

### 8 · [#2241](https://github.com/Jasmetk0/squash-tour-beta/pull/2241) · Čtyři obnovené scénáře slotů

[`d2150dc24cf51ee8022d7c1d037cb75e127fb11d`](https://github.com/Jasmetk0/squash-tour-beta/commit/d2150dc24cf51ee8022d7c1d037cb75e127fb11d) · [Důkaz](https://github.com/Jasmetk0/squash-tour-beta/blob/d2150dc24cf51ee8022d7c1d037cb75e127fb11d/docs/diagnostics/test_suite22_overnight/slot-recovery/handoff.md) · [změněné soubory](https://github.com/Jasmetk0/squash-tour-beta/pull/2241/files)

Skutečný uložený Draw, vlastní Health druhé větve, obě pořadí registru a původní tvar digestu. Dva moduly si ponechaly 104 ID i 55 kritických případů. Sedm dřívějších selhání kleslo na tři.

**Riziko a návaznost.** Pouze 101 ze 104 na měřené revizi. Dvě nevyřešená očekávání chyb a skutečný AttributeError při konfliktním opakování walkoveru. Poslední změna ověřovače řeší CodeScene. Zkontrolovat spolu s #2235 a #2208.

**Doporučení.** Pozastavit. Úspěch kritického běhu by uvedená tři selhání nepokryl.

Fast CI [49555352457](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49555352457) in_progress. Kontroly včetně jednotlivých přeskočení jsou v [přehledu](STATUS.md).
