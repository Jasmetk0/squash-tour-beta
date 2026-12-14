# Phase 5 · izolovaná zkouška oddělení technického původu a sportovní náhody

**Pouze pro interní rozhodnutí, neintegrovat.** Tato větev přidává diagnostické soubory nad [Phase 4](../gen2_phase4_identity/README.md) na `f8109f1e2a61d820532a24a3f001ba2217ceb09a`. Východiskem je stále tentýž v5 strom z `91a0d79e3863424b7a30bc9ca1b4381595c98148`. Při převzetí byl `buuk` na `e8fb488147ea606d6083334c53c3f381c972e970` a [předání #2177](https://github.com/Jasmetk0/squash-tour-beta/tree/09ca94130c1b62c8a15c8bf37cff24ad4e9b02f5/docs/diagnostics/gen2_phase4) na `09ca94130c1b62c8a15c8bf37cff24ad4e9b02f5`. Produkční kód ani přísná archivní kontrola se nezměnily. Staré průchody v4 nepoužíváme.

[Návrh k rozhodnutí vlastníka](proposal.md) vymezuje stávající garance, budoucí verzování, kompatibilitu a hranice přijetí. [Mapa zdrojových závislostí](dependencies.md) odkazuje na skutečné funkce.

## Dva nové Runy, skutečný Fork a opětovné otevření

[Úspěšný běh 49274691014, job 151601663562](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274691014/job/151601663562) na `b5fe8c64ba419e7682bc5a32330acda339076bad`. [Agregovaný výsledek](openings.json) odpovídá řádku `OPENING_RESULT`. [Archiv 16744456663](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274691014/artifacts/16744456663) má SHA-256 `ffa7f27a08b3158015a954d328c0d2336f1fac0bc2f7072914103f43037b3932`. Předchozí pokus 49274582866 skončil ještě při importu skriptu. Opravena importní cesta do `tempfile`.

[Řídicí skript](../../../tools/phase5_openings.py) vytvořil dvě nezávislé kopie přes produkční službu Preview → Materialize a skutečné Save do dočasné SQLite. [Workflow](../../../.github/workflows/phase5-openings.yml) používá kopii vestavěného `official_fax_world`, plán `tests/support/fax_reference_opening_v1.json`, dosavadní zkušební body z `tests/api/fax_reference_points.py` a režim `native_v87.v1`. Reprodukovatelná továrna UUID5 dává oběma Runům odlišné technické identity. Shoda všech 1 000 hráčů zahrnuje vygenerované údaje i převod na 57 atributů. Společný otisk je `36524aaf8ff396de3c619459302b57ca8fbea748ca75fdcff01c4d8c3527b8bc`.

| Stejný seed 200001 | Původní A / B | Izolovaný kandidát A / B |
| --- | ---: | ---: |
| Hráči | 1 000 / 1 000 | 1 000 / 1 000 |
| Profesionálové před W1 | 881 / 878 | 879 / 879 |
| Odlišná příslušnost k profesionálům | 89 | 0 |
| Odlišné datum u společných profesionálů | 831 z 835 | 0 z 879 |
| Vygenerované roční kohorty při cíli 200 | 184 / 187 | 193 / 193 |
| Týdny s rozdílným objemem příchozích | 46 z 61 | 0 z 61 |

Čísla 879 a 193 nejsou nové produktové cíle. Ukazují rovnost výsledků při stejných sportovních klíčích. Nové odvození se zkoušelo pouze v paměti. Původní Save obsahují skutečné původní počáteční stavy. Kohorty jsou výpočty produkčního generátoru na načtených zemích, bez zápisu a přijetí nových hráčů.

Nad prvním uloženým počátkem se vytvořila větev s vlastním Saved kořenem `saved-revision-f859bad24a8d5bf3ba06bca7bc811fc0`. Zůstala jí původní historie Turn Pro. Opakování potvrzeného příkazu vrátilo totožnou větev. Původní hlava i Viewer zůstaly beze změny. Nová instance serveru načetla oba světy a větev se shodou ověřovaných dat. Tento test končí po vytvoření populace, před rozběhnutím kalendáře. Neprovádí Fork rozehrané W60.

## Dvě skutečné historie W3 se změnou identity zdroje 004

[Úspěšný běh 49273930562, job 151599018605](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49273930562/job/151599018605) na `0448c4319a0ff84b079dc19bff790206c70e9b82`. [Agregovaný výsledek](seed-evidence.json) odpovídá řádkům `SEEDS`. [Archiv 16745111024](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49273930562/artifacts/16745111024) má SHA-256 `cef7342ac9ce32d22e472c8db29b40e10a69851259aa7633c43160ba46f69e72`.

[Workflow](../../../.github/workflows/phase5-seeds.yml) vyžaduje artefakt 16627639243, SHA-256 ZIP `50e2aa2ae8639a60577007c04a4a02e31dde59e0a9908b588e355b8c08dc5ac7`, člen `test_eleven_notice_slot_and_li0/pair.db`, SHA-256 `da7f46973544fa257e1fcbc4b4fa5207c1669ddcccce30053cae6bc225e6ba1c`. [Skript](../../../tools/phase5_seed_trial.py) zahájí ověřenou migrací a vytvoří dvě izolované kopie. Používá stejné deklarované Saved identifikátory a příkazy jako Phase 4. Jedinou záměrnou změnou vstupu je první W2 Save jako zdroj pro 004. Obě historie projdou původní logikou Preview, Execute a Save do otevření W4.

Oba původní kořeny z Phase 4 se reprodukovaly přesně. Rozdíl ve vývoji zůstává u 141 z 1 000 hráčů, celkem v 156 atributech. Potvrzeny čtyři kombinace původního výpočtu i shodný bodový průběh všech 51 zápasů. Větve se liší v původu i poté, co jsou pozdější přidělená ID opět shodná.

| Samostatný výpočet nad dokončenou W3 | Sportovní vstup kandidáta | Výsledek kandidáta | Technický důkaz |
| --- | --- | --- | --- |
| Opakování týchž vstupů | `13786314…` | `345218d4…` | shoda |
| Druhá skutečná historie 004 | `13786314…` | `345218d4…` | odlišný |
| Změna Runu, samotná změna větve i změna obojího v modelu | `13786314…` | `345218d4…` | odlišný |
| Úmyslná změna týdenního seedu 231 → 232 na větvi | `f3e775bc…` | `12ab3f57…` | odlišný |

Týdenní změna seedu ovlivnila vývoj 137 hráčů. Ze 119 způsobilých hráčů se v izolaci rozhodl pro Turn Pro jeden proti dvěma s jiným seedem. Původní explicitní model ve W3 zaznamenal nula rozhodnutí v obou uložených historiích. Při izolované náhradě ID Runu v témže původním modelu by vzniklo jedno rozhodnutí. Tato nová čísla nejsou cílová kalibrace. Řádky se změnou Runu nebo větve pro W3 jsou vstupy do čistých funkcí. Nejde o přepsání skutečného uloženého Runu ani o vytvoření dalších kariér.

### Další kontroly

- Při úplné rovnosti 32 hráčů bez bodů v samostatném vzorku Official změnil původní token při změně ID Runu pořadí všech 32 hráčů. Při změně samotné větve ovlivnil týdenní token 30 míst a token úvodního členství žádné. Se stabilními klíči se nezměnilo žádné místo. Jde o záměrně připravenou remízu, nikoliv naměřené pořadí FAX v daném týdnu.
- U dvou souběžných hlavních oken se stejných 589 vybraných přihlášek zachovalo po obrácení pořadí událostí. Po změně příslušného vstupního seedu se lišila volba u 375 hráčů. Los 004 po změně ID příkazu zachoval rozložení a změnil otisk autority. Změna draw seedu změnila rozložení.
- První zápas se stejným vstupem zopakoval celý výstup. Nová kotva změnila důkaz, nikoli průběh bodů. Při zvýšení samotného zápasového seedu o jedna se počet výměn změnil z 53 na 77. Opačné pořadí zdravotních profilů model odmítl. Nativní přenos všech 1 000 zdravotních profilů se přesně obnovil, cizí vlastník i změněný předchůdce byli odmítnuti.
- Ověření L5 odmítlo cizí Run a chybný kořen v obou kopiích. Nová diagnostická kontrola odmítla záměnu obou kopií, větve, kořene, sportovního otisku, seedu, neznámou politiku, boolean místo seedu, neznámou doménu, duplicitního hráče a změnu formy pod původním důkazem. Při kontrolované změně formy jednoho hráče zůstalo zbývajících 999 ve vývoji i obnově beze změny. Dvě úmyslně poškozená pozorování nad shodným sportovním vstupem byla označena jako regrese, včetně případu různých technických identit.

## Co přesně znamená izolace

- [Technická a sportovní vazba](../../../tools/phase5_seed_contract.py) pokrývá ověřovaný vývoj, obnovu a vstupy Turn Pro jednoho týdne. Zahrnuje historicky použité politiky a skutečné hodnoty hráčů, narození, životní cyklus, aktivitu, dostupné osobnostní rysy a již zveřejněné domácí příležitosti. Zdraví, los, přihlášky a zápas zde mají vlastní [komponentní kontroly](../../../tools/phase5_seed_models.py). Nevznikl univerzální otisk celého Runu.
- Pokus volá nezměněný vývojový algoritmus nad dočasným pohledem. V něm nahrazuje proměnný vstup do losu stabilním klíčem odvozeným z společného seedu světa a kalendářního týdne. Samotné modely nadále přidávají seed příkazu, hráče a atribut. Přesná verze experimentu používá `diagnostic.seed-address.v2`, `diagnostic.sporting-transition.v2` a `diagnostic.transition-binding.v1`.
- Pro Turn Pro se zkouší oddělené náhodné větve pro vlastní odhad a pokračování. Dočasné identifikátory vstupují pouze do čistých výpočtů. Stejnou techniku používá izolované srovnání kohort. Žádné takto odvozené rozhodnutí ani sportovní klíč nesmí nahradit ověření skutečného vlastníka. Při případném zavedení oddělit parametr náhody přímo v rozhraní modelů.
- Odlišná skutečná historie vyžaduje samostatný důkaz. [Neúplný původní archiv](../gen2_phase4_identity/archive-delta.json) zůstává červený. Dvě historická ID nejsou známa. Rozdíl v novém experimentu ani jeho úspěch nemůže přepsat původní výsledek.

## Reprodukce

Na Linuxu s Pythonem 3.11.16 použít připnuté akce, hashované závislosti a prostředí v odkazovaných workflows. První příkaz vytvoří novou dvojici Runů v dočasné složce. Druhý vyžaduje původní ověřenou `fax-verification/seed.db` a prázdný zbytek adresáře. Každý experiment se spouští v samostatném procesu. Výstupy obsahují pouze kontrolní souhrny.

```sh
export PYTHONPATH=src:. PYTHONHASHSEED=0 BETA_ENGINE_MATCH_WORKERS=0 SQUASH_GEN2_CPP_CANONICAL=off
python -u -m tools.phase5_openings
python -u -m tools.phase5_seed_trial
```

Externí vydání ani stažení archivních dat mimo autorizovaný test není předmětem změny. Viz [projektová brána](../../PRODUCT_RELEASE_COMPLIANCE_GATE.md).
