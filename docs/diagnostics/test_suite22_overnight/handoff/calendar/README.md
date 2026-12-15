# W80 na skutečných pracovních procesech

Tento dodatek k [#2239](https://github.com/Jasmetk0/squash-tour-beta/pull/2239) odděluje výsledek původního pytestu, výsledek podřízené sondy a konečný stav celé komponenty. Každý sloupec s časy je v sekundách. Špička RSS pochází z Linux wait4 v KiB. CPU je součet uživatelského a systémového času. Údaje inblock a oublock v [lokální sérii](local.json.gz) jsou čítače blokových operací operačního systému.

| Revize | Scénář | pytest | Restart | Celkem | CPU | RSS | Výsledek |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| A | pracovník | 1 186,10 | 333,550 | 1 535,320 | 1 205,164 | 3 315 536 | prošlo |
| A | rozšíření | 1 450,05 | 492,239 | 1 949,796 | 1 540,010 | 3 864 272 | vypršel limit GET |
| A | jen opakované otevření téhož vstupu | — | — | 149,651 | 118,231 | 2 752 212 | znovu vypršel limit GET |
| B | pracovník | 1 196,50 | 430,978 | 1 644,697 | 1 308,716 | 3 364 036 | prošlo |
| B | rozšíření | 1 422,53 | 600,072 | 2 030,701 | 1 694,727 | 3 915 420 | vypršel limit procesu |
| C | pracovník | 1 120,57 | 342,118 | 1 480,196 | 1 269,500 | 3 337 604 | prošlo |
| C | rozšíření | 1 102,71 | 516,243 | 1 646,231 | 1 549,601 | 3 840 748 | prošlo |

* A je `c23742fc7cd39ed944aa564e04f9b44ca87f53b7`.
* B je `d9ce55da300e365a8f78dd9f95a319a295f35db3`.
* C je `843939cf559a3d872ea14c2f8f7a35badec8c7af`.

U A první `calendar-tour` aktivní větve trval 119,673 s. U druhého procesu osmý GET skončil po 120,101 s, opakování po 120,104 s. Chybí konečný otisk databáze sondy. U B obě sady 17 odpovědí a kladný vnitřní report existovaly, rodič ukončil podřízený proces s kódem −9. **Celý pokus zůstal neúspěšný.** Na C ověřily nové procesy 412184 a 412837 dvakrát 15 rolí, 419236 a 419877 dvakrát 17 rolí. Všechny odpovědi měly HTTP 200. Každé otevření ověřovalo i 58 souborů světa. Nejpomalejší odezvy činily 79,722 a 91,598 s u pracovníka a 80,419 a 89,915 s u rozšíření.

### Opakování

V čistém samostatném checkoutu použij Linux s CPythonem 3.11.16, závislosti z `.github/requirements/fast-ci-linux.lock.txt` s kontrolou hashů, pro každé volání nový výstup mimo checkout a komponentu `w80-worker` nebo `extension-final-w80`. Příkaz má tvar

```bash
PYTHONPATH=src:. python -m tools.run_calendar_acceptance \
  --expected-sha "$(git rev-parse HEAD)" --component w80-worker \
  --output "$(mktemp -d)/component" \
  --environment-note 'Local Linux Python 3.11.16, locked CI dependencies. Windows reference measurement pending.'
```

Strom src všech tří revizí má Git ID `41f77a2afaa75c05babbccc4b4ef52906d079c29`. Běžely také další oddělené úlohy. Limity zůstaly 120 s na požadavek, 4 500 s na hlavní příkaz a 600 s na restart. Časy ukazují variabilitu a riziko vypršení limitu. Nepřisuzuji jim zrychlení. `python -B -O verify.py` zkontroluje sedm uložených pokusů a deset záměrně poškozených kopií bez potřeby enginu.

### GitHub Actions

[Běh 49533103052](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49533103052) na C zabral 1 238 s. Součet běhu úloh byl 6 475 s, součet čekání 432 s. [Evidence stažení](artifacts.json.gz) svazuje 35 ID artefaktů s 35 ID úloh. Kontrola všech checkoutů a otisků uvedených v logu proběhla odděleně od místního čtení ZIPů.

* U 32 archivů jsem ověřil velikost i SHA-256, u 30 reportů použil skutečný validátor komponenty ze stejného SHA, dále ověřil diagnostiku importu a JUnit s 582 testy. Celkem šlo o 116 008 794 B stažených a 1 666 089 652 B rozbalených dat. Při čtení každého ZIPu jsem kontroloval jedinečnost jmen, typ souboru, velikost a cesty uvnitř odděleného dočasného adresáře. Databáze se nepředávají.
* Archivy Windows baseline, prohlížeče W80 a společného souhrnu překračují místní limit přenosu 32 MiB. Mají pouze kontrolu metadat a logů. Prohlížeč pro W80 došel do W6.
* [Pracovník](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49533103052/job/152502774415) a [rozšíření](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49533103052/job/152502774523) měly na runneru JUnit 471,720 a 766,219 s, hlavní příkaz 474,076 a 768,870 s a restart 143,506 a 276,220 s.

[Složení a stav akceptace](../hosted/README.md#native-a-calendar) zůstávají oddělené. Sběr doběhl. Vlastní požadavky skončily 14 splněnými, 9 čekajícími, 7 blokovanými a 1 selháním. Diagnostika syntetického převodu W61 na W52 stále našla událost z W58. Žádné povolení k vydání.
