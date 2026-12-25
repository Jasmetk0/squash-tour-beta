# Předávací dokument Gen II, stav k 25. 12. 2026, 16:00 Prahy

> **Nejnovější stav, má přednost před částmi 1 a 2.**
>
> - **`buuk` = `c0adda32e`**, merge #2421 na Radimův souhlas 25. 12. ve 14:44 Prahy. Strom `ec161b6f` je shodný s ověřeným `37b648e69`.
>   Návrat: `git revert -m 1 c0adda32e6f395b9d2a374657316fba438ca16db`, předchozí stav `67a572879` (merge #2420).
> - V `buuk` jsou tedy i #2414, #2417, #2418, #2419, oprava Finals #2420 a rychlé zavírání aplikace pro Windows. Výsledky, limity a rizika jsou v popisu #2421.
> - Výkonnostní profil je ve výchozím stavu vypnutý. #2416 zůstává stranou a vypnutý. #2402 až #2404 jsou zavřené.
> - **Souhlas platil jen pro tento merge.** Každý další potřebuje nový Radimův pokyn.
> - Otevřené: nálezy CodeScene (#2441), rozhodnutí o profilu `fast` jako výchozím v aplikaci pro Windows (doporučuji, dnešní výchozí stav je asi čtyřikrát
>   pomalejší a ve hře bere víc paměti), generační obměna, seed nezávislý na verzi Pythonu.
> - Radim 25. 12. v 15:56 Prahy souhlasil s přípravou samostatného PR, který v aplikaci pro Windows nastaví rychlý profil jako výchozí. Podmínky: zachovat
>   možnost vypnutí a referenční režim, ověřit existující i nové kariéry, Replay, Restore, Fork, záložní cestu bez nativního modulu a paměť při otevírání dlouhých
>   kariér, využít hotové výsledky, nemergovat. Souhlasil i se zavřením #2395 a #2379, u #2379 po ověření, že je zachovaná veškerá unikátní práce (větve zůstávají).
>   Na obojím pracují samostatná vlákna.
> - Další pořadí podle Radima: samostatný verzovaný RNG kontrakt, potom generační obměna hráčů.
> - Automatické kontroly na `buuk` `c0adda32e` (sestavení pro Windows a CodeQL) prošly.
> - Radim 25. 12. v poledne: jen středně dlouhé testy, extrémně dlouhé zatím vynechat. Dlouhé testy 20 a 25 sezon neopakovat před generační obměnou.
>   Nezačínat nový zápasový engine, formát historie ani kalibraci populace.
> - Past: Fast CI porovnává základ PR s živým `buuk`. Když se `buuk` posune, GitHub základ otevřeného PR sám neobnoví ani po dalším pushi, pomůže až začlenění `buuk` do větve.

Výsledky noci, měření a body k rozhodnutí: [GEN2_NIGHT_OVERVIEW_2026_12_25.md](GEN2_NIGHT_OVERVIEW_2026_12_25.md).

Pro toho, kdo práci převezme a vidí jen GitHub. Dokument se průběžně doplňuje na větvi
`claude/project-thread-8526wd-handover`, mimo `buuk`. Aktuální stav každé práce je v popisu
a posledních komentářích jejího PR. Kde se liší od tohoto dokumentu, platí PR.

## 1. Kde jsme

- **`buuk` = `e1bed543f`.** Obsahuje celou společnou verzi Gen II z #2412 (strom shodný s testovaným
  `379301063`). Bod návratu je `fa4cd02d`. Úplný obsah, rizika a architektura:
  `docs/coordination/GEN2_JOINT_CANDIDATE_2026_12_24.md`.
- **Známá chyba v `buuk`, není tam opravená:** Finals mohou dát podle Race místo hráči, který mezitím ukončil kariéru.
  Kariéra se pak zastaví na `Retired player cannot play` a nejde dohrát. Noční testy na ni narazily ve 14. sezoně.
  Oprava podle Masteru 12.2 a 26.1 je v Draft PR #2420. Akceptace #2412 ji nezachytila, protože nejdelší test měl deset sezon.
- Všechny experimentální přepínače jsou ve výchozím stavu vypnuté.
- **Oprava dokumentu #2412:** navržený profil v něm neobsahoval `SQUASH_GEN2_CPP_CANONICAL=on`. Měřicí nástroje
  ho zapínaly i ve sloupci „vypnuto“, Admin ani aplikace pro Windows ne. Skutečný výchozí stav Adminu je proto
  pomalejší než uvedených 1 157 s. Do profilu tento přepínač doplňuje #2414.
- FAX sezonu v Adminu hrát jen s navrženým profilem. Bez něj může paměť překročit 8 GiB.
- #2405 až #2411 jsou zavřené, protože jsou celé v `buuk`. Každý má v posledním komentáři zbývající nedostatky.
- V `buuk` jsou celé i #2360, #2391 až #2395 a #2402 až #2404, zůstaly ale otevřené. Radim o jejich zavření zatím nerozhodl.
- V `buuk` není #2375 (starší paralelní zápasy, nahradil ho #2408) ani jeden commit z #2388 (referenční základ pro měření).

## 2. Rozpracované práce, všechny Draft a HOLD

| PR | Větev | Co přináší | Co chybí |
|---|---|---|---|
| **#2420** | `claude/project-thread-4d5cx1-finals-retired` | oprava chyby: místo ve Finals dostane další hráč z Race. Uložené kariéry bez takového hráče se nemění. **Doporučeno začlenit jako první** | Fast CI Final. Nezávislá kontrola proběhla, kontroly na `00a5443cd` prošly |
| #2414 | `claude/project-thread-vadzkg` | jeden profil `SQUASH_GEN2_PROFILE=fast` místo mnoha přepínačů, výchozí stav beze změny | celá sezona a aplikace pro Windows s profilem |
| #2416 | `claude/project-thread-4d5cx1-columns` | databáze po dvou sezonách 1 562 → 770 MiB, vypnuto. Sezona −1,3 až +4,1 %, úplný Replay prošel | úplná regrese. Nedávat do profilu, převod kariéry je jednosměrný |
| #2417 | `claude/project-thread-3w3uki-sim2` | S1 o 4,9 % rychlejší, bez přepínače | úplná regrese, rychlost na Windows a ARM, celá S3. Kontroly na GitHubu na `02ac889a6` prošly. Postup měření a skript: [komentář](https://github.com/Jasmetk0/squash-tour-beta/pull/2417#issuecomment-8046763047) |
| #2418 | `claude/project-thread-tbpi1h-first-open` | první otevření po 10 sezonách 657 a 659 → 273 a 275 s, Restore 209 → 95 a 100 s, stejné kořeny (běh 51666684913). `ARCHIVE_READERS=load`, vypnuto. Paměť stromu při otevření ale 1,8 → 4,3 GiB a CPU asi o 30 % víc | úplná regrese, rychlost na Windows, víc než 10 sezon. Opravy po nezávislé kontrole další kontrolu neměly. [Poznámky](https://github.com/Jasmetk0/squash-tour-beta/pull/2418#issuecomment-8046731508) |
| #2419 | `claude/project-thread-yzu1tj-windows-native` | nativní modul v balíčku pro Windows, ověřený před načtením, jinak počítá Python. 40 kroků kariéry: 62 a 58 s s modulem, 128 a 118 s bez něj, stejné záznamy (běh 51665399168) | úplná regrese a celá sezona s tímto sestavením |

#2419 a #2414 jsou nezávislé a slučují se bez konfliktu. Kdo se začlení druhý, nahradí
v `tools/desktop/compare_native_gen2.py` import `FAST_PROFILE` za `SQUASH_GEN2_PROFILE=fast`.
Hodnotu `ARCHIVE_READERS=load` z #2418 profil z #2414 zatím odmítá, doplní ji také ten druhý. Podrobný postup je v popisu #2418.
Úvahy, slepé uličky a neověřené části profilu: [komentář v #2414](https://github.com/Jasmetk0/squash-tour-beta/pull/2414#issuecomment-8046731255).
Žádný z těchto PR nesmí do `buuk` bez Radimova výslovného souhlasu ke konkrétnímu PR.

Jiní autoři: #2415 a #2396 až #2401 (šablony ATP a zdroje). Do nich nezasahovat.

## 3. Noční testy 25 a 20 sezon

- **První běh [51655264650](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51655264650) na `379301063` je neúplný.** Obě kariéry
  zastavila ve 14. sezoně chyba, kterou opravuje #2420. Ověřených je 13 sezon: A a B jsou shodné, sezony 1 až 10 i s desetisezonním testem.
  Špička stromu 4 838 MiB, databáze asi 750 MiB za sezonu, čas na zápas mezi 2. a 13. sezonou vyšší o 7 a 11 %.
  U B prošel Audit, Restore i dohrání sezony po něm. Studené otevření trvalo 690 s.
- **Druhý běh [51681204020](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51681204020) na `9883eee24` je také neúplný.** Oprava pomohla,
  ověřených je 18 shodných sezon. V 19. sezoně nebylo dost přihlášených na pevné pozice divokých karet. Náhradní pravidlo je sportovní rozhodnutí Radima.
  Test na ubývající populaci už neopakovat, vrátit se k němu po generační obměně.
- „Career A“ je 25 sezon bez přerušení, „Career B“ 20 sezon a potom Cold Reopen, Audit, Restore a pokračování.
- Výsledky: [GEN2_LONG_CAREERS_RESULTS_20261224.md](https://github.com/Jasmetk0/squash-tour-beta/blob/claude/project-thread-4d5cx1-long-runs/docs/testing/GEN2_LONG_CAREERS_RESULTS_20261224.md).
  Nástroj a plán: větev `claude/project-thread-4d5cx1-long-runs`, `docs/testing/GEN2_LONG_CAREERS_PLAN_20261224.md`.
- **Jak vyhodnotit:** výsledek `COMPLETE` jen při dosažení celého cíle a u B i po všech kontrolách.
  Zastavení kvůli času, prostředkům nebo rozhodnutí Admina znamená neúplný test, ne úspěch.
  Platí pak jen ověřená část do poslední uložené sezony.
- Porovnat kořeny prvních deseti sezon s `docs/testing/GEN2_JOINT_TEN_SEASONS_20261224.md` a společné sezony A a B mezi sebou.
- Populace během let klesá, protože nepřibývají noví hráči. Do 18. sezony se ale počet zápasů nezměnil (5 258). Pozdní sezony proto hodnotit podle počtu
  zápasů a aktivních hráčů. Test nedokazuje rychlost ani paměť při plné zátěži.
- Úplnou shodu ve skupině Finals nesmí nástroj rozhodnout sám. Rozhoduje Admin (Master 15.14, #2413).

Podrobné předání k nočním testům, #2416 a rozboru paměti:
[GEN2_LONG_CAREERS_HANDOFF_2026_12_24.md](https://github.com/Jasmetk0/squash-tour-beta/blob/claude/project-thread-4d5cx1-long-runs/docs/coordination/GEN2_LONG_CAREERS_HANDOFF_2026_12_24.md).

## 4. Platná rozhodnutí a pravidla Radima

- Nic nezačleňovat do `buuk` bez jeho výslovného souhlasu ke konkrétnímu PR. Větve nemazat, nesouvisející PR nezavírat.
- Přepínače nechat vypnuté. `VERIFIED_HEADS=stored`, `SEALED_MATCHES`, `FINALS_DIRECT_EVENTS` a hustou
  kompresi (`DENSE_ARCHIVE`) nezapínat jako výchozí ani nedávat do profilu.
- Zachovat determinismus, Replay, Restore, Fork, integritu existujících kariér a úplnou zápasovou historii. Neoslabovat kontroly.
- Neměnit sportovní pravidla ani RNG kontrakt. Kalibrace hráčů, noví hráči, stárnutí a konce kariér budou samostatná etapa.
- Stejný seed, pravidla a vstupy mají dát stejnou kariéru na každé verzi Pythonu a každém systému.
  Udělat jako samostatný verzovaný kontrakt pro nové kariéry, zatím jen návrh:
  `docs/testing/GEN2_SPORT_RNG_INDEPENDENCE_20261224.md`.
- Nezačínat nový formát zápasové historie ani přepis MatchEnginu do C++.
- Optimalizace dokládat párovým měřením na stejném stroji, procenta z různých měření nesčítat. Limit paměti je 8 GiB na celý strom procesů.
- Po integraci má přednost pomalé otevírání dlouhých kariér.

## 5. Otevřená rozhodnutí

1. Začlenit opravu #2420 jako první a potom výkonnostní PR společně. Možnosti a důsledky: část 10 přehledu noci.
2. Kdy udělat profil výchozím nastavením.
3. Zavřít otevřené PR, které jsou celé v `buuk`: #2360, #2391 až #2395, #2402 až #2404. #2164, #2368 a #2056 nezavírat.
4. Přihlášky v2 jako výchozí formát nových kariér.
5. Označit nálezy SonarCloudu jako zkontrolované. Může jen Radim.

Starší body s možnostmi a důsledky: `docs/coordination/GEN2_NIGHT_SUMMARY_2026_12_24.md`, oddíl K rozhodnutí.

## 6. Doporučené další kroky

1. Začlenit #2420, pokud projde Fast CI Final a Radim souhlasí.
2. Spojit #2414, #2417, #2418 a #2419 do jednoho integračního PR nad `buuk`. Na něm jednou úplnou regresi, sezonu FAX
   a sezonu ve Windows s profilem. Větve, které projdou samostatně, spolu projít nemusí.
3. Přidat malou kariéru se starými a málo početnými hráči, která projde okrajové situace dlouhých kariér za minuty.
4. Potom rozhodnout o výchozím profilu a začít kontrakt sportovní náhody.

## 7. Můj názor

- Největší cena dlouhé kariéry je opakované ověřování minulosti. #2418 ho zkracuje, ale nezbavuje: otevření dál roste
  s každou sezonou. Bez změny formátu nebo modelu důvěry úplně nezmizí.
- Simulace už nemá jedno velké hrdlo. Asi polovina času procesoru je výpočet zápasu v Pythonu. Další velký krok je zápas
  v C++ nebo nový formát historie, obojí je Radimovo rozhodnutí. Dal bych přednost formátu historie: každý slot dnes opakuje
  seznam 1 040 hráčů a sloty tvoří 69 % databáze.
- Přes dvacet přepínačů je trvalá cena. Po rozhodnutí o profilu bych nevybrané cesty odstranil.
- Kontrakt sportovní náhody bych zavedl dřív, než vzniknou kariéry, které si lidé budou chtít nechat. Dnes závisí sport
  nové kariéry i na jejím názvu.
- Nejslabší místo důkazů: skoro všechna měření FAX stojí na jednom seedu `2030001`.

## 8. Technické poznámky a pasti

### Měření a identita

- Porovnávat jen kariéry se stejným názvem (`run_id`), formátem přihlášek a týdenním RNG. `checkpoint.v1` závisí i na přesné
  verzi Pythonu, `logical-week.v2` ne. ID uložených revizí jsou náhodná a vstupují do kořenů: pro bajtové srovnání dvou stromů
  nahradit `uuid4` v `api/gen2_admin.py` počítadlem v obou bězích.
- „S0 a celá S1“ znamená 61 přípravných týdnů a jednu turnajovou sezonu, ne dvě sezony. 5 258 zápasů obsahuje 15 zápasů Finals,
  starší dokumenty uvádějí 5 243 bez nich.
- Před měřením přečíst databázi do cache. Srovnávat jen čísla ze stejného stroje a stejné doby, kolísání bývá až dvojnásobné.
- `ru_maxrss` dětí zahrnuje paměť rodiče před `exec`, proto měřit `VmHWM`. Databáze pro benchmark potřebuje vedle sebe `.meta.json`.
- Krátký úsek pár týdnů skryl cenu husté komprese. Rozhodovat až podle celých sezon.
- Artefakty GitHubu nemusí být dostupné. Souhrny proto nástroje tisknou do logu úlohy.

### Testy a CI

- Testy Gen II spouštět s `PYTHONPATH=src:.`. Po změně stromu přestavět modul: `python -I tools/build_gen2_canonical.py --replace`.
- Test o jednom přepínači si ho musí nastavit sám a projít ve všech pěti režimech. `TERMINAL_DIGEST_REUSE=verify` potřebuje kompilovaný zápis.
- `runtime_l2` čte `G2_INCR` při importu. Kariéru v testu zakládat ve vlastním procesu, jinak padá s „needs G2_INCR=1“.
- Test s `pr_critical` nesmí být přeskočený a modul se nesmí přeskočit při importu. Test nesmí zapisovat do repozitáře.
- Souběžné testy berou porty z `tests/support/ports.py`.
- `test_fax_native_seven` trvá přes 2,5 hodiny a potřebuje až 15 z 16 GB. `following` a `opening` potřebují asi 10 GB. Nespouštět dva najednou.
- Každý push zruší běžící CI. Posun základní větve během běhu shodí Fast CI Final. Ten také čeká na dlouhé čtečky:
  když skončí dřív než ony, stačí ho po nich jednou zopakovat. Potřebuje PR ve stavu Ready.
- Úplná regrese `gen2-integration-regression.yml` se dá spustit přes `workflow_dispatch` na libovolné větvi.
  Po pushi běží sama jen na větvi `-joint` a celá sada jen s textem `[full regression]` ve zprávě commitu.
- Fast CI odmítá nezařazené cesty, například nový JSON pod `docs`. Rozhodnout, jestli jde tento dokument do `buuk`, a skripty z části 10 tam nedávat.
- `buuk` nemá povinné kontroly, takže GitHub dovolí začlenit i červený PR.

### Engine

- Chyba po COMMIT zablokuje runtime do nového otevření (`_adopting` v `runtime_l2.py`). Bez toho mohl další Save vytvořit nepřehratelnou historii.
- Uložené texty nikdy nepřebalovat uvnitř transakce Save. Plný disk pak shodí platný Save.
- `NaN`, `inf` a `None` zapisuje pydantic `to_json` uvnitř modelů stejně jako `null`. Strážní otisky je proto nerozliší.
- Slot vyjmenovává ID všech zápasů losu, proto hledat pole `"match_id":"…"`, ne samotné ID. Konec `authorities` nehledat textem, pole parsovat.
- Dávkové čtení dokladů kontroluje HEAD větve. Pro starší revizi použít `history_lookup.ancestor_receipts`.
- `verified_heads.check` volat jen když neplatí `rt.display_only`. Důkaz musí pokrýt vše, co ověření čte, i po Save.
- Přepínač `MATCH_WORKERS` přijímá jen `1` a `verify`, hodnota `2` znamená bez profilu tiše vypnuto.
- `HISTORY_ON_DEMAND` mění tvar přehledu, proto není v režimech regrese. Některé starší testy s ním podle návrhu neprojdou.
- Kariéra se otevírá až prvním požadavkem. Běžící server tedy neznamená otevřenou kariéru. Dlouhá čtení server blokují.
- Zbytek otevřené úlohy: Gen II runtime odmítá `withdraw-group`, tedy odstoupení hráče ze skupiny.
- `STALL_SECONDS` je 120 s. Po prvním zaseknutí pomocníka už engine do restartu žádného nespustí.

### Windows

- `long` v C má 32 bitů. Spuštěný potomek znovu importuje hlavní skript, proto je nutný `if __name__ == "__main__"`.
- Pomocný proces se nespustí, dokud rodič čte standardní vstup z roury. Řeší to spouštěč (`f34d7b1b`).
- V zabalené aplikaci je OpenSSL v `_internal`, ne v `DLLs`.
- Občasný pád testu prohlížeče s `ERR_NO_BUFFER_SPACE` je chyba Chromia. Opravuje ho Playwright 1.65.0. Druhý `--disable-features` nepřidávat.
- Kontrola skutečného balíku: `python -m tools.desktop.acceptance_gen2`. Celá sezona: `windows-preview.yml` ručně
  se vstupy `gen2_full_season` a `gen2_fast_profile`.

### Vypnuté přepínače mimo profil a proč

| Přepínač | Důvod |
|---|---|
| `VERIFIED_HEADS=stored` | věří souboru vedle kariéry, mění model důvěry |
| `SEALED_MATCHES` | stránka turnaje ověří jen otisk, ne každou výměnu |
| `FINALS_DIRECT_EVENTS` | část historie se plně validuje až při načtení |
| `DENSE_ARCHIVE` | databáze menší o 38 %, ale simulace o 3 až 8 % a Restore o 50 až 60 % pomalejší. #2416 vychází lépe |
| `COLUMN_BODIES` (#2416) | mění uložený obal, starší engine kariéru neotevře a zpětný převod není |
| `ARCHIVE_READERS=1`, `INSPECTION_FINE_PARTS`, `REPLAY_READ_REUSE` | nahrazené nebo bez jasného přínosu, `REPLAY_READ_REUSE` navíc oslabuje nezávislost auditu |

## 9. Slepé uličky, které nezkoušet znovu

- Paralelní zápasy z #2375: správné, ale bez prokazatelného zisku. Nahradil je #2408.
- Komprese slotů v dalším vlákně před Save a příprava dalšího slotu hned po Save: kolem 1 %.
- xz přímo při Save slotů a vlastní hledání shod v C++ před kompresí: pomalý Save, malý přínos.
- Dávkové čtení všech rozhodnutí o přihláškách: nepomohlo, pomohly stránky.
- Více procesů na první historii turnajů: růst neodstraní, tři čtvrtiny času je validace každé výměny. Pomohlo načítání na vyžádání.
- Přeskočit validaci nesouvisejících archivních slotů bez přepínače: zamítnuto, oslabuje kontrolu.
- Sdílení názvů polí u modelů výměn, které nenastavují všechna pole: není bezpečné.
- Vyhledávat další velkou úsporu databáze v kompresi: po #2416 zbývají skoro náhodné číslice. Další krok je jen nový formát.

Rozpracovaný nápad bez implementace: v paměti držet zápasy otevřeného okna jako stručný text a dekódovat je na vyžádání.
V S3 tvoří 2,0 z 2,35 GB živých dat.

## 10. Co není v `buuk` a kde to vzít

| Co | Kde |
|---|---|
| Nástroj a plán dlouhých testů | větev `claude/project-thread-4d5cx1-long-runs`. Spouští je push souboru `.github/gen2-long-careers.json`, bez Radimova pokynu nespouštět |
| Párové měření #2416 | větev `claude/project-thread-4d5cx1-columns-bench` |
| Měření #2418 po 5 a 10 sezonách | větev `claude/project-thread-tbpi1h-first-open-measure` |
| Skript, který odehraje FAX sezonu jen klikáním ve webu, a jeho souhrn | `docs/coordination/handover_2026_12_25/` na této větvi |

Jen v soukromé složce projektu, mimo GitHub, zůstávají databáze syntetických kariér FAX a surové záznamy měření.
Databáze se do veřejného repozitáře nedávají. **Znovu vytvořit jdou takto:**

- Kariéra po 1, 2 nebo 3 sezonách: `tools/bench_fax_v03_full_season.py`, `run_benchmark(players=1040, seed=2030001,
  planned_seasons=…, target_ordinal=…, db_path=…)`. Sezona má 61 pozic: konec S0 je 61, konec první turnajové sezony 122, druhé 183.
- Delší kariéra po sezonách s možností pokračovat: `tools/measure_gen2_long_career.py play`, kontrola `check`.
- Hra, Cold Reopen, Audit a Restore jedné kariéry v párech: `tools/measure_gen2_integration.py`.
- Násilné ukončení a pokračování: `tools/check_gen2_kill_resume.py`.
- Úplný Replay: `tools/measure_gen2_replay_memory.py` nebo příkaz `audit`.

Souhrnná čísla všech těchto měření jsou v dokumentech `docs/testing/GEN2_*_202612*.md` v `buuk`. Surové záznamy
k dalšímu postupu potřeba nejsou.
