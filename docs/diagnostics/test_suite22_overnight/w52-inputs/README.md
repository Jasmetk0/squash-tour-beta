# Sdílený vstup W52, jeho odběratelé a pracovní kopie SQLite

Návrh pro interní testy na základě
`642e209574408af660c8c44713e6e6133812aad9`.
Mění výrobu a ochranu testovacích vstupů. Zachovává skutečný HTTP server,
MatchEngine, nezávislé zápisy, starty procesů, pravidla simulace, staré
akceptace i podmínky vydání. Společná data jsou uzavřená záloha a neměnný
text checkpointu. Každý zapisující test dostane vlastní databázi.

## Co uniklo kontrole jednoho souboru

[Kontrola na původním kódu](baseline-wal.json) použila kopii skutečného W52.
Otevřený zapisovatel změnil user_version z 0 na 122, commit zůstal ve WAL
o 4 152 bajtech. Otisk hlavního souboru i závěrečná kontrola přípravy stále
souhlasily, zatímco další SQLite backup již získal 122. Po checkpointu
stejná kontrola chybu odhalila. Jde o řízenou demonstraci mezery v testu,
bez důkazu o poškození existující kariéry.

1. Výroba W52 ponechává skutečné volání `ready` a nezávislý Inspect.
   Producent musí skončit i při neúspěšném vstupu do jeho kontextu.
2. `SQLiteSeed.capture_w52` kontroluje identitu, skutečný příznak Saved,
   osm různých hráčů a přesný kalendář na obou místech odpovědi
   (52 týdnů, začátek 2030/1, dvě sezony, právě S1W4).
   Spojení s databází vede přes závazný Saved HEAD a kalendář uložený
   v metadatech Runu. Kontrola hráčů ověřuje počet a jedinečnost ID.
   Obsah sportovní historie dále prověřují původní testy.
3. Záloha používá SQLite backup ve čtecím režimu včetně potvrzených změn
   ve WAL. Po quick_check a uzavření se otisk souboru porovná s načtenými
   bajty. Každá další kopie musí mít nový cíl bez vedlejších souborů.
   Chyba při zápisu může zanechat neúplný soubor. Další pokus jej nesmí
   přepsat ani použít jako ověřený vstup.
4. Teardown ověří původní otisk a nezměněný obsah HTTP odpovědi.
   Evidence `seed.db` pro specializované Global Slots zůstává oddělenou
   kopií. Vlastní zdroje a jiné kalendáře pokračují původní cestou.
   Migrace si dále vyžaduje svůj skutečný W52.
5. [Dekódování checkpointu](../checkpoint/README.md) sdílí pouze původní
   text v13 a otisk. U 23 odběratelů zůstávají samostatné kopie a reset
   memoizace. Testy W6 pro poruchy úložiště navíc používají původní
   VACUUM a oddělenou kontrolu vlastního obsahu.

## Co je doloženo na kterém commitu

Přesné stromy, ID, přidané případy, markerové a fixture rozdíly uvádí
[retention.json](retention.json). V každé etapě zůstalo původních 7 859
výchozích ID i 5 159 kritických ID ve stejném relativním pořadí bez
změny názvů markerů. Jediná změna vazeb u starých ID ve finální kolekci
je přidaná závislost 23 dekodérů na `_checkpoint_input`.

| Měřený stav | Ověření a meze |
|---|---|
| `3c65b579` | [První ověření](identical.json) na reálných 25 632 768 B, stejných 112 tabulek a 13 revizí. Změna jedné kopie na 88 nezměnila druhou ani nový proces. [Pilot](pilot7.json) 7 případů, 689,850 s běhu a 181,030 s CPU. |
| `ce315241` | 21 kontrol přípravy za 62,14 s. [Úplný vymezený seznam](seed2-scope.json) má 94 odběratelů ze 14 modulů včetně pěti kritických. [Společný běh](before-gate94.json) 94/94, pytest 5 024,75 s, lokální běh 5 033,947 s, CPU 3 461,251 s a nejvyšší RSS 3 407 384 KiB. V logu bylo 4 279 varování SQLAlchemy pro PoolEvents.reset. |
| `2a1f0b94` | [Ochrana přípravy W6](../storage-seed/README.md) a doslovné cesty read-only URI. Čísla z předchozího řádku se na tuto změnu nepřenášejí. |
| `0f8d4d32` | Spojení W52, W6 a textu checkpointu. 49/49 rychlých kontrol. [Nezávislé review](shared-0f8d4d32.json) odhalilo mimo jiné chybný kalendář se stejným HEAD a neúplnou kontrolu života producenta. |
| `ddc502f8` | 69/69 kontrol po opravě. [Párový opakovaný audit](shared-ddc502f8.json) a [obě pořadí](both-orders.json) 23 skutečných odběratelů s nezměněným vstupem. Všechny fáze prošly a text souhlasil s původními daty porovnání A/B/B/A. |
| `7d259b62` | 7 955 případů ve výchozí kolekci, 5 255 kritických. 72/72 cílených kontrol politiky a obsluhy spuštění. Samostatný příkaz workflow prošel 26/26, což je podmnožina těchto 72. [Reálná dvojice modulů](real46.json) prošla na čerstvém W52 se 46/46 setup, call a teardown. |
| `8abc3d23` | 7 964 výchozích a 5 264 kritických, [změny kolekce](ordered/additions.json). 150/150 cílených kontrol. Skutečné pořadí výroby a spotřeby pro všechny výskyty včetně 38 resetů memoizace. [Nezávislé prověření](shared-gate-8abc3d23.json) zjistilo možné skrytí neočekávaného úspěchu strict xfail při zděděném `--runxfail`. |
| `89688b12` | 7 982 výchozích a 5 282 kritických, [123 nových kritických případů](latest/additions.json). 168/168 cílených kontrol za 83,52 s včetně 53 kontrol spouštění. [Nové reálné spuštění](latest/real46.json) i [události](latest/events.jsonl.gz) dokládají všech 46 případů. |

Při přehrání stejného původního záznamu rozlišil první ověřovač 328 z 583
jednotlivých chyb. [Druhý](ordered/faults.json.gz) i [další](latest/faults.json.gz)
odmítly všech 583. Každý přijal zdravou kontrolu. Nové detekce zahrnují
přesunuté zahájení fixture za spotřebitele nebo ztrátu resetu. Zkoušky
měnily pouze data v paměti. [Nezávislé review](shared-gate-89688b12.json)
navíc ověřilo 46 zdravých syntetických případů a odmítnutí sedmi poruch
prostředí i po importu, včetně změny až po všech úspěšných voláních.
Kontroly platí při spuštění, na konci kolekce, při sledovaných přípravách
a po pytestu. Neposkytují záruku zachycení každé krátké interní změny.
Při vývoji se lišil otisk YAML od historického archivu. Každá verze má
nyní vlastní kopii workflow. Ověřovač vyžaduje i shodu aktivního souboru
a čtečky s nejnovějším měřeným stavem.

První široké měření předcházelo změně dekodéru a dalším kontrolám hodin.
Evidence se váže vždy na uvedenou etapu. Zkontrolovány jsou [malé
poruchy](seed2-small.json), [WAL se skutečnou historií](seed2-w52.json),
[přerušení serveru](seed2-lifecycle.json) a [vazby workflow](seed2-workflows.json).
Izolované testy životního cyklu používají i náhradní objekty. Reálné
akceptace dále běží proti vlastním serverům a databázím.

## Dodatečné pokrytí a jeho cena

[Replay cest](impact.json) nad [118 změnami prvního rodiče](historical-paths.json.gz)
počítá průniky souborů s triggery. Zachovává všechny starší shody.
Přibyly potenciální shody Global Slots 47 → 48, Full Simulation 44 → 45,
Gen II Hybrid 12 → 15 a Gen II Internal 11 → 14. Skutečné eventy, stav
Draft a souběh mohou ovlivnit počet vykonaných jobů. Při spojení s #2221
je nutné v `gen2-internal.yml` zachovat sjednocení cest, zejména přidat
`tests/support/sqlite_seed.py` k širšímu seznamu z #2221.

Dřívější Native readers zachytí změnu samotného modulu cold lineage.
Jeho seznam nezahrnoval změnu společné přípravy #2192. Další dvě
nespárované změny souborů byly mimo těla přípravy W52 (#2047 a #2166).
Přidat tyto vstupy bez rozlišení do Native readers by mohlo spouštět i
dlouhé sezony. **Návrh k rozhodnutí vlastníka** přidává samostatný
Ready/manual job pouze pro kontrolu sdíleného vstupu.
[Prvních 13 pravidel](triggers.json) doplnil [čtrnáctý přímý vstup](ordered/triggers.json)
pro samotný modul cold lineage a dále [16 souvisejících pravidel odvozených z grafu](ordered/edges.json)
včetně testovacích importů, konfigurace a oficiálního světa FAX.
[Výsledných 30 pravidel](bound/triggers.json) by vybralo stále stejných deset
změn. Čtyři z nich současně vybraly Native readers. Nevynecháváme jejich
nezávislý test ani žádnou dlouhou sezonu. Jde o doplněk pro přímé změny
přípravy a její kontroly. Další produktové a nepřímé závislosti zůstávají
v dosavadních akceptacích. Platí i obecné limity filtrů cest GitHubu.

Oba celé moduly tvoří osm kontrol cold lineage a 38 kontrol dekodéru.
Celkem 31 vyžaduje připravené sloty a z toho 23 ještě syrový checkpoint.
Při spuštění je povinná shoda ID, pořadí, vazeb, skutečných providerů,
scope, vlastníka a úspěchu všech tří fází bez xfail. Jednou za session
vznikne W52, jednou za modul text a 23krát funkční vstup. Všech 38 testů
dekodéru musí prokázat reset memoizace. Vyžadujeme označení smoke,
zapnuté aserce a žádný marker pr_critical ani long_season.
Dodaný `GLOBAL_SLOT_*`, `BETA_ENGINE_NEW_RUN_SAVED_STORAGE`, `PYTEST_ADDOPTS`
ani `PYTEST_PLUGINS` nebo `PYTEST_DEBUG_TEMPROOT` nejsou pro tento konkrétní job přípustné.
[Nezávislá kontrola](shared-gate-7d259b62.json) zachytila i neplatné
příkazy a chybějící důkazy. Samotné vyvolání provideru nemůže zaručit,
že jeho hodnotu tělo testu správně použilo. To vyžaduje kontrolu testu.

První lokální spuštění na Pythonu 3.11.16 a SQLite 3.53.1 trvalo
298,049 s včetně ovladače, 295,449 s proces pytest, 7,095 s kolekce,
235,265 s CPU a špička 676 076 KiB. Pole odvozené z času pytest
v lokální telemetrii nevyjadřuje fakturaci. Běh `89688b12`
na témže zámku závislostí trval 236,761 s, pytest 234,780 s, kolekce
4,961 s, CPU 201,842 s a špička 694 400 KiB. Jde o nezávislé průchody
na sdíleném hostiteli s rozdílným zatížením. Jejich rozdíl nelze připsat
optimalizaci.

### Přesný výstup ověřovače

| Commit | Výchozí ID | Kritická ID | Cílené testy | Běh 46 případů v s | CPU s | Max RSS KiB |
|---|---:|---:|---:|---:|---:|---:|
| [ed59711c](review/real46.json) | 7 985 | 5 285 | 171/171 | 295,573 | 236,508 | 687 936 |
| [bd5118f5](quality/real46.json) | 7 988 | 5 288 | 174/174 | 386,879 | 241,177 | 706 924 |
| [ac7e2c8d](sealed/real46.json) | 8 003 | 5 303 | 189/189 | 336,668 | 235,408 | 709 484 |
| [65202fdc](bound/real46.json) | 8 015 | 5 315 | 201/201 | 311,794 | 244,177 | 698 716 |

Výstup nyní vede do pevného podadresáře runneru. Ovladač nebere cestu z
argumentu příkazu. Kontrola záznamů používá shodnou délku položek pro výběr
i fáze. Samostatné kontroly zdroje, odběratele a souboru zjednodušují větvení.
[První opakované review](shared-gate-ed59711c.json) zjistilo, že Python mohl
při chybějícím či neplatném TMPDIR vrátit správnou cestu z TEMP nebo z cache.
K zápisu mimo soukromý adresář nedošlo. Nyní se výslovně porovnávají oba
vstupy a skutečné umístění. [Další nezávislé review](shared-gate-bd5118f5.json)
ověřilo 59/59 testů ovladače, 46 syntetických případů a odmítnutí všech 11
chybných spuštění. Tři čtečky nad dvěma pravými archivy odmítly celkem
1 218 jednotlivých vynechání povinné události.

### Vazba na skutečné spuštění

[Kontrola `c0052daa`](shared-gate-c0052daa.json) ukázala, jak může
po neúspěšném běhu zůstat existující archiv s úspěchem ze staršího SHA.
Nový job kontroluje HEAD před spuštěním i po něm. Změny sledovaných souborů
kontroluje i při chybě. Teprve úspěch dovolí nahrát aktuální důkaz.
Zápis probíhá do nového podadresáře s přístupem pouze pro vlastníka.
Na Linuxu musí aktuální adresář patřit účtu runneru a zápis skupiny
i ostatních musí být zakázaný. Adresář musí ležet mimo checkout a nesmí
jej obsahovat. Ovladač vyžaduje shodu pracovní složky, obou absolutních
cest prostředí a cache Pythonu před změnou pracovního adresáře.

[Review `ac7e2c8d`](shared-gate-ac7e2c8d.json) potvrdilo opravu pěti
původních problémů izolace. Zjistilo ještě dvě možné pozdní změny
uvnitř procesu pytest. [Opakování na `65202fdc`](shared-gate-65202fdc.json)
potvrdilo jejich odmítnutí. Změna cache při sběru zastavila přípravu,
změna SHA či pokusu při ukončení zastavila publikaci i při všech
46 úspěšných voláních. Vedle 86 QA případů bylo odmítnuto 44 mutací
workflow a 48 poruch identity nebo počtů v souhrnu. Jde o kontrolu
nechtěných záměn. Kód checkoutu, pluginy ve stejném procesu, účet
a nadřazené složky runneru zůstávají důvěryhodnými vstupy.

Obě čtečky znovu odmítly všech 583 poruch ve
[stejném prvním záznamu](bound/faults.json.gz). [Poslední sběr](bound/bound.json.gz)
a [výchozí sběr](quality/base.json.gz) umožňují zkontrolovat zachování pořadí,
markerů a závislostí pro každé původní ID a všech [156 dodatků](bound/additions.json).
Adresáře `latest/`, `quality/` a `sealed/` jsou historická měření.
Aktuální porovnání s pracovním kódem používá `bound/`.
Všechny časy se vztahují pouze k měřeným pinům.

[První ruční spuštění na GitHubu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49492558196)
na starším `d16cf617e0bf5b620beebf9ab247907cc42be8db` prošlo 53/53
kontrol za 2,75 s a 46/46 reálných případů za 140,51 s v pytestu.
Od vytvoření workflow po jeho dokončení uplynulo 263 s, z toho 94 s
mezi vytvořením úlohy a jejím startem a 166 s práce runneru.
[Druhý ruční běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498059473)
na `447400d9ed633f95d6d63e6a16b2dc6ad723763c` měl 59/59 za 3,21 s,
46/46 za 131,43 s, celkově 160 s, z toho 154 s práce úlohy a 2 s
ve frontě. Výsledky nelze přenést na další SHA.

## Reprodukce

Použijte izolovaný checkout, Python 3.11 a zámek závislostí Fast CI.
Výše uvedené proměnné ponechte nenastavené. Cíl měření musí být nový.
Ověření [archivovaných událostí](events.jsonl.gz) je pouze kontrola záznamu.

```sh
export PYTHONPATH=src:.
python docs/diagnostics/test_suite22_overnight/w52-inputs/verify.py
python -m pytest -o addopts= -q tests/api/test_global_slot_seed.py tests/api/test_checkpoint_input_isolation.py tests/api/test_storage_fault_seed.py tests/infrastructure/test_storage_fault_paths.py tests/tools/test_w52_inputs.py tests/application/test_ci_acceptance_phase_policy.py
out=$(mktemp -d)
out=$(cd -- "$out" && pwd -P)
export PYTHONPATH="$PWD/src:$PWD:$PWD/tests/api"
export TMPDIR="$out" RUNNER_TEMP="$out"
(cd -- "$out" && python -P -m tools.run_w52_inputs)
```

[Samostatná kontrola běžných cest](shared-paths-ddc502f8.json) ukázala,
že některé původní pomocné funkce stále mohou při chybném volání
přepsat obsazený cíl nebo vytvořit prázdný zdroj. V měřených bězích
k tomu nedošlo. Izolovaný návrh `ed3a848a` pro compact_copy je mimo tento
návrh. Obecné cesty vyžadují samostatný test W61, W80, Saved v2 i běžících
procesů. Nevydáváme závěr o bezpečnosti všech možných souběhů v souborovém
systému. Při odmítnutí nového jobu lze samostatně vynechat jeho workflow,
`tools/run_w52_inputs.py`, `tools/w52_inputs.json` i `tests/tools/test_w52_inputs.py`.
Přitom je potřeba aktualizovat dokumentaci, vypustit či izolovat přehrávač
a znovu ověřit kolekci i akceptace. Pro návrat celé změny je
bezpečnější vrátit všechny vzájemně závislé změny testů a jejich cest společně.
