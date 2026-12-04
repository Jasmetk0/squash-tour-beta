# Měření ověření zápisu Week a Season Transition (#2005)

## Rozhodnutí

Kandidát zůstává experimentem. Profil ukazuje levnější načtení nově zapsaného Sporting checkpointu. Celý neinstrumentovaný HTTP Execute se zkrátil o 0,664 s u Week a o 0,493 s u Season. Oba rozdíly jsou menší než odchylka stejné varianty A/A na tomto runneru. V sezonním páru AB s měřením post-write fáze se navíc celý Execute lišil jen o 0,045 s. Výsledek proto nedokládá opakovaný přínos pro celý rozsah Week i Season dostatečný pro produkční draft PR.

| Execute, rozdíl wall/CPU v sekundách | A₂ − A₁ | AB s časovačem | BA s časovačem | AB bez wrapperů |
|---|---:|---:|---:|---:|
| Week W4 → W5 | +0,885/+0,909 | −1,323/−1,342 | −2,076/−2,060 | −0,664/−0,653 |
| Season W5 → S2W1 | +1,521/+1,527 | −0,045/−0,067 | −1,749/−1,699 | −0,493/−0,454 |

Pro variantu B uvádíme vždy rozdíl B−A uvnitř páru. Časovač post-write tvoří izolované měření `_verify_installed`, podrobný profil je samostatný. Pár A/A odhaduje pozorovanou odchylku tohoto runneru.

Výchozí větev `buuk` na `a7683577c22abaa9cd0b14e8b7867b99e85b5793` má strom `src` `172774011a17a2aaa4310f9e37e69b5c66c6b83f`. Kandidát při měření měl head `c13f115170142b8bb1d3a1ec9cf30b9d7af37c69`, strom `src` `652e9add2a38f040f1c5f3133f5468558582bdde`. Populace používá v87 s výchozím modelem Turn Pro a SQLite `saved_v2.rope.1`.

## Zmrazené vstupy

| Přechod | Hráči | Saved revize | Potvrzené edice | Testovací kalendář | SHA-256 SQLite |
|---|---:|---:|---:|---|---|
| Krátký S1W4 → S2W1 | 34 | 15 | 1 | W4, 2 sezony | `512547b195c49a26fa551bf26340f6e1916e2ab98ee3583842be126cba0c63ca` |
| Week S1W4 → S1W5 | 1 008 | 15 | 1 | W5, 2 sezony | `c975cd9d2b0450dfc43b1d7e1421e3a2eb3b9d471e1b02e8dec9e898bf4cc91e` |
| Season S1W5 → S2W1 | 1 012 | 16 | 1 | W5, 2 sezony | `f38da168fedbd3db242b93b7bf3bfc1b11a30b834037e6c973f0112dc88db972` |

Edici pro čtyři hráče odehrál MatchEngine přes dva globální sloty v S1W4. Oba větší vzorky pocházejí z jednoho průchodu přes produkční API s explicitními Save. Vstupy byly uzamčeny proti zápisu a ověřeny SHA-256 před každou kopií i po běhu. Rozsah měření končí na krátké testovací hranici W5 s jednou potvrzenou edicí a 16 vstupními Saved revizemi.

## Reprodukce

Na Linuxu x86-64 byl jeden cloudový runner AMD EPYC 9V74, dostupné tři logické CPU s kvótou dvou, limit paměti 8 GiB. Použil CPython 3.12.14, `.github/requirements/fast-ci-linux.lock.txt` a HTTPX 0.29.0. Páry běžely postupně, vždy v čerstvém Python procesu a na nové SQLite záloze. Měřicí procesy měly `PYTHONHASHSEED=0`, standardní klientský limit 120 s a deterministické UUID pro nové Saved a audit záznamy. Vznik fixture používá běžné produkční identifikátory. Opakované sestavení tedy vytvoří jiný SHA-256.

Z worktree přesného základu lze stejným driverem sestavit vstupy.

```bash
python scripts/profile_native_week_transition.py prepare \
  --out /tmp/issue-2005-short --players 32 --width 4 --seasons 2 \
  --born-per-week 1 --edition-size 4 --editions 1 --stop-season 0 --stop-week 4 --policy v87
python scripts/profile_native_week_transition.py prepare \
  --out /tmp/issue-2005-large --players 1000 --width 5 --seasons 2 \
  --born-per-week 4 --edition-size 4 --editions 1 --stop-season 0 --stop-week 5 --policy v87
```

Následující příkazy se spouštějí z worktree měřené varianty. Pro běžný týden se použije `week-00-04.db` a `--action transition`, pro sezonní `week-00-05.db` a `--action season-transition`. `input`, `sha` a `output` odpovídají konkrétnímu vstupu, ověřenému SHA-256 a nové výstupní složce. Wrapper `profile_detail.py` rozšiřuje fáze stávajícího driveru. Režim `post` v každém Execute měří jedinou metodu `_verify_installed` a zachytí Save odpověď. Režim `detail` rozlišuje vnořené fáze. Samostatný běh přímo přes driver nepřidává měření serverových funkcí.

```bash
PYTHONHASHSEED=0 python scripts/profile_native_week_transition.py measure \
  --input "$input" --sha256 "$sha" --root "$output" --action transition
PYTHONHASHSEED=0 WEEK_BENCH_CLOCK=post python "$profile_detail" measure \
  --input "$input" --sha256 "$sha" --root "$output" --action transition --phases
PYTHONHASHSEED=0 WEEK_BENCH_CLOCK=detail python "$profile_detail" measure \
  --input "$input" --sha256 "$sha" --root "$output" --action transition --phases
```

V každém běhu následuje studený Inspect, Preview, Execute, Draft Inspect, explicitní Save, první Saved Inspect a pak nový proces se stejnou databází. Ten provede první Inspect po restartu a Preview následujícího příkazu. Kontrola správnosti mimo časovaný průchod opakuje původní Execute, přepočítá autoritativní replay bez dodaného prefixu, porovná obsah SQLite a provede další skutečný Execute po restartu. Porovnání logického obsahu vykazuje systémové časové údaje `created_at` a `updated_at` jako závislé na čase jednotlivého běhu. Vnořené profilované fáze mají inkluzivní časy, které se nepřičítají.

## Profilování Execute

Časy jsou wall/CPU v sekundách. Fáze po zápisu byly měřeny pod `_verify_installed`, druhé `_context` je zahrnuto v tomto času. Řádek Sporting zahrnuje načtení, kontrolu otisku a dekódování hodnoty. Produkční HTTP čas zahrnuje i režii mimo serverovou metodu.

| Fáze | Week A | Week B | Season A | Season B |
|---|---:|---:|---:|---:|
| První `_context` | 2,43/2,39 | 1,98/1,97 | 2,75/2,72 | 2,68/2,66 |
| `_prepare` | 1,88/1,78 | 1,40/1,39 | 1,70/1,68 | 1,82/1,80 |
| `_install_prepared` | 1,02/1,02 | 0,74/0,74 | 1,97/1,92 | 1,17/1,16 |
| `_verify_installed` | 9,48/9,42 | 7,79/7,71 | 12,69/12,45 | 10,66/10,53 |
| Saved lineage a svět po zápisu | 0,96/0,95 | 0,89/0,88 | 1,41/1,38 | 1,06/1,04 |
| Načtení a ověření skutečného Sporting řádku | 2,68/2,65 | 1,47/1,43 | 4,62/4,44 | 1,75/1,74 |
| Načtení a ověření skutečného Tour řádku | 0,22/0,22 | 0,21/0,21 | 0,29/0,29 | 0,31/0,30 |
| Ověření spojených live komponent | 5,10/5,08 | 4,66/4,63 | 5,66/5,63 | 6,77/6,68 |
| Nezávislý replay uvnitř ověření live komponent | 2,79/2,77 | 2,47/2,45 | 2,87/2,85 | 3,70/3,64 |
| Obranné modelové kopie po zápisu, 2 volání | 0,35/0,34 | 0,25/0,25 | 0,38/0,38 | 0,31/0,31 |
| Dodatečné svázání fyzického zápisu, vlastní CPU | — | —/0,08 | — | —/0,11 |
| HTTP Execute | 15,31/15,19 | 12,30/12,27 | 19,87/19,99 | 16,74/16,67 |

Na dnešním základu během každého Execute proběhlo jedno dekódování kontrolovaného Saved zdroje, před zápisem. Po zápisu se provedlo jeho opětovné autentizování a převzetí již dekódované hodnoty. Celý nově zapsaný live Sporting checkpoint tehdy ještě prošel dalším striktním dekódováním včetně starších týdnů a zápasů. `_decode_checkpoint_row` spotřeboval 2,50 a 4,30 s CPU. Krátký kontrolní scénář s cProfile měl HTTP Execute 2,70/2,70 s a fázi po zápisu 1,50/1,49 s.

## Rozsah kandidáta a ověření dat

V produkčním `CalendarTourService.execute` může pouze `transition` nebo `season-transition` s globálním Sporting v13 a Tour v5 znovu použít svůj ověřený Sporting prefix. Po flushi čte nový řádek přímo ze SQLite. Prefix se musí přesně shodovat se serializací předchůdce a zbytek s jedinou připravenou událostí. Nová událost projde striktním dekódováním a složený checkpoint ověřením vlastnictví i kanonického otisku. Jakýkoli rozdíl bajtů spouští původní parser.

Druhý kontext stále fyzicky autentizuje Saved HEAD a Working Draft, kontroluje skutečné Tour, Sporting, Lifecycle, Health a Entry a provádí nezávislý replay i kontrolu původu příkazu. Rozdíl `SQLite total_changes` musí odpovídat oběma změněným vlastníkům, novému Lifecycle a zapsanému Health suffixu. Tour včetně účtenky a rankingu, Lifecycle a Health suffix se svazují s připraveným výsledkem. Odchylka způsobí chybu před commitem a rollback. Starší podporované formáty využijí svůj dosavadní průchod ověřením.

Větší přechody přijaly čtyři hráče každý. Week zaznamenal šest a Season osm skutečných rozhodnutí Turn Pro. Jejich hodnoty jsou součástí úplné shody Execute a autoritativního replaye. Současný profil navazuje na starší rozpad požadavku, optimalizaci Next Slot a zpřesněný live checkpoint probe. [#1938](https://github.com/Jasmetk0/squash-tour-beta/pull/1938), [#1901](https://github.com/Jasmetk0/squash-tour-beta/pull/1901), [#1957](https://github.com/Jasmetk0/squash-tour-beta/pull/1957)

## Všechny časované páry

Časy jsou wall/CPU v sekundách. Špičky RSS jsou v MiB. Režim `post` měří jedinou serverovou metodu po zápisu a režim `plain` používá driver přímo. Nejdelší z 128 měřených HTTP požadavků byl první Inspect po restartu na sezonní hranici s 40,229 s. Všechny požadavky skončily pod limitem 120 s.

| Fixture a režim | Pár a běh | Preview | Execute | Po zápisu | Draft Inspect | Save | Inspect po restartu | RSS Execute / hlavní proces / restart |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| week post | AA-1 A₁ | 3.485/3.488 | 14.304/14.316 | 9.155/9.111 | 4.891/4.887 | 8.068/8.082 | 34.861/34.972 | 1483.8/1611.6/1459.7 |
| week post | AA-1 A₂ | 4.050/4.056 | 15.189/15.225 | 10.025/9.973 | 4.929/4.934 | 8.902/8.895 | 34.967/35.071 | 1479.6/1607.5/1459.7 |
| week post | AA-1 Δ A₂−A₁ | +0.565/+0.568 | +0.885/+0.909 | +0.870/+0.862 | +0.038/+0.047 | +0.834/+0.813 | +0.106/+0.099 | -4.2/-4.1/+0.0 |
| week post | AB A | 4.434/4.434 | 15.989/16.009 | 9.373/9.324 | 4.861/4.860 | 8.141/8.138 | 34.557/34.630 | 1476.1/1611.6/1459.5 |
| week post | AB B | 3.671/3.668 | 14.666/14.667 | 9.672/9.608 | 4.789/4.796 | 9.264/9.246 | 32.545/32.614 | 1453.4/1544.1/1459.6 |
| week post | AB Δ B−A | -0.763/-0.766 | -1.323/-1.342 | +0.299/+0.284 | -0.072/-0.064 | +1.123/+1.108 | -2.012/-2.016 | -22.7/-67.5/+0.1 |
| week post | BA A | 3.776/3.778 | 15.599/15.594 | 10.185/10.100 | 4.720/4.737 | 8.608/8.624 | 33.629/33.687 | 1483.5/1611.1/1459.4 |
| week post | BA B | 4.071/4.070 | 13.523/13.534 | 8.412/8.371 | 4.767/4.771 | 8.152/8.166 | 32.475/32.508 | 1453.8/1544.4/1459.6 |
| week post | BA Δ B−A | +0.295/+0.292 | -2.076/-2.060 | -1.773/-1.728 | +0.047/+0.034 | -0.456/-0.458 | -1.154/-1.179 | -29.7/-66.7/+0.2 |
| week plain | AB A | 3.750/3.754 | 15.381/15.377 | – | 4.632/4.636 | 8.933/8.977 | 32.782/32.813 | 1477.3/1612.7/1501.6 |
| week plain | AB B | 3.889/3.891 | 14.717/14.724 | – | 5.050/5.078 | 9.035/9.049 | 33.663/33.723 | 1455.2/1545.7/1459.7 |
| week plain | AB Δ B−A | +0.139/+0.137 | -0.664/-0.653 | – | +0.418/+0.442 | +0.102/+0.072 | +0.881/+0.910 | -22.1/-67.0/-41.9 |
| season post | AA-1 A₁ | 4.588/4.589 | 16.940/16.953 | 10.795/10.746 | 5.579/5.578 | 10.134/10.158 | 36.508/36.547 | 1780.1/1937.1/1622.8 |
| season post | AA-1 A₂ | 4.309/4.325 | 18.461/18.480 | 12.435/12.290 | 5.578/5.584 | 10.301/10.336 | 37.979/38.096 | 1779.8/1936.9/1622.8 |
| season post | AA-1 Δ A₂−A₁ | -0.279/-0.264 | +1.521/+1.527 | +1.641/+1.543 | -0.001/+0.006 | +0.167/+0.178 | +1.471/+1.549 | -0.3/-0.2/+0.0 |
| season post | AB A | 4.103/4.128 | 16.249/16.289 | 10.631/10.575 | 5.564/5.589 | 11.167/11.216 | 36.771/36.780 | 1666.5/1813.8/1622.4 |
| season post | AB B | 4.389/4.392 | 16.204/16.222 | 10.091/10.037 | 5.984/5.987 | 9.945/9.971 | 37.064/37.098 | 1768.8/1848.4/1622.3 |
| season post | AB Δ B−A | +0.286/+0.264 | -0.045/-0.067 | -0.541/-0.538 | +0.420/+0.398 | -1.222/-1.245 | +0.293/+0.318 | +102.3/+34.6/-0.1 |
| season post | BA A | 4.770/4.758 | 17.717/17.673 | 11.323/11.230 | 5.485/5.487 | 10.791/10.798 | 39.503/39.602 | 1780.1/1937.4/1622.8 |
| season post | BA B | 4.158/4.165 | 15.968/15.974 | 9.709/9.651 | 5.695/5.701 | 10.313/10.339 | 37.481/37.576 | 1798.2/1848.1/1622.7 |
| season post | BA Δ B−A | -0.612/-0.593 | -1.749/-1.699 | -1.614/-1.579 | +0.210/+0.214 | -0.478/-0.459 | -2.022/-2.026 | +18.1/-89.3/-0.1 |
| season plain | AB A | 5.041/5.034 | 17.257/17.278 | – | 5.556/5.558 | 10.498/10.505 | 37.732/37.844 | 1781.5/1938.8/1622.5 |
| season plain | AB B | 4.616/4.627 | 16.764/16.824 | – | 6.329/6.331 | 10.817/10.841 | 40.229/40.257 | 1770.3/1850.1/1622.3 |
| season plain | AB Δ B−A | -0.425/-0.407 | -0.493/-0.454 | – | +0.773/+0.773 | +0.319/+0.336 | +2.497/+2.413 | -11.2/-88.7/-0.2 |

Save měl u běžného týdne v jednotlivých párech změny +1,123, −0,456 a +0,102 s. U Season to bylo −1,222, −0,478 a +0,319 s. Špička RSS hlavního procesu byla u běžného týdne nižší o 66,7–67,5 MiB. U Season se změnila o +34,6, −89,3 a −88,7 MiB. Studený Inspect po restartu měl v neinstrumentovaných párech změny +0,881 a +2,497 s.

## Správnost a regrese

U všech běhů shodného vstupu mají úplné JSON hodnoty Preview, Execute, Saved Inspect a Inspect po čerstvém restartu stejný otisk. Páry s časovačem mají i stejný celý Save receipt po vyloučení časových razítek. Porovnání zahrnulo 18 skutečných SQLite tabulek na deseti nezávislých kopiích pro každý přechod. Week skončil se 16 revizemi, 15 auditními záznamy a 3 627 Saved v2 uzly. Season skončil se 17 revizemi, 16 auditními záznamy a 4 299 uzly. Fyzicky uložené řádky včetně uzlů, Working Draftu, větve, Tour, Sporting, Health, Lifecycle a Entry jsou shodné po vyloučení `created_at` a `updated_at`. `PRAGMA quick_check` vrátilo `ok`.

Na obou větších vstupech obě varianty po skutečném Preview, Execute, Save a restartu vrátily shodnou uloženou odpověď při retry. Ověřená historie a nezávislý úplný autoritativní replay bez dodaného prefixu potvrdily shodný Sporting checkpoint, Tour a ranking. Další skutečný Preview a Execute po restartu ve všech čtyřech validačních bězích změnil Working stav a výsledky obou variant se přesně shodovaly.

Cílené regrese ověřují Week i Season včetně `include_inspection`, rollback odlišného rehashovaného Sporting checkpointu a chybějícího Health zápisu, starší Tour formát, stejný retry, ruční Save, reopen a navazující příkaz. Běh dále pokrývá vazbu dekódovaného Saved zdroje, krátkou sezonní hranici s narozením a dosavadní ověření dílčího a úplného slotu.

```bash
GITHUB_EVENT_NAME=native_tour_transition_local PYTHONHASHSEED=0 python -m pytest \
  tests/api/test_calendar_tour_transition_verification.py \
  tests/application/test_calendar_tour_saved_source_reuse.py \
  'tests/api/test_calendar_native_birth_week_execution.py::test_native_birth_week_is_atomic_signed_and_recoverable[short_year]' \
  tests/api/test_calendar_tour_appended_slot_verification.py::test_replaced_partial_slot_and_other_actions_keep_the_full_context
```

Osm cílených testů prošlo lokálně nad měřeným kandidátem.

[Surová měření a kontrolní otisky](evidence.json), [obálka s podrobnějšími fázemi](profile_detail.py), [krátký v87 cProfile](short-v87-execute-profile.txt)
