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
[Seznam 13 cest a historických shod](triggers.json) by vybral deset
změn, z toho čtyři také vybraly Native readers. Nevynecháváme jejich
nezávislý test ani žádnou dlouhou sezonu. Jde o doplněk pro přímé změny
přípravy a její kontroly. Další produktové a nepřímé závislosti zůstávají
v dosavadních akceptacích. Platí i obecné limity filtrů cest GitHubu.

Oba celé moduly tvoří osm kontrol cold lineage a 38 kontrol dekodéru.
Celkem 31 vyžaduje připravené sloty a z toho 23 ještě syrový checkpoint.
Při spuštění je povinná shoda ID, pořadí, vazeb, skutečných providerů,
scope, vlastníka a úspěchu všech tří fází bez xfail. Jednou za session
vznikne W52, jednou za modul text a 23krát funkční vstup. Dodaný
`GLOBAL_SLOT_*` je pro tento job nepřípustný.
[Nezávislá kontrola](shared-gate-7d259b62.json) zachytila i neplatné
příkazy a chybějící důkazy. Samotné vyvolání provideru nemůže zaručit,
že jeho hodnotu tělo testu správně použilo. To vyžaduje kontrolu testu.

Jedno lokální spuštění na Pythonu 3.11.16 a SQLite 3.53.1 trvalo
298,049 s včetně ovladače, 295,449 s proces pytest, 7,095 s kolekce,
235,265 s CPU a špička 676 076 KiB. Pole odvozené z času pytest
v lokální telemetrii nevyjadřuje fakturaci. Cena tohoto nového
jobu na hostovaných runnerech je dosud neověřená.

## Reprodukce

Použijte izolovaný checkout, Python 3.11 a zámek závislostí Fast CI.
Vstupní proměnné GLOBAL_SLOT nechte nenastavené. Cíl měření musí být nový.
Ověření [archivovaných událostí](events.jsonl.gz) je pouze kontrola záznamu.

```sh
export PYTHONPATH=src:.
python docs/diagnostics/test_suite22_overnight/w52-inputs/verify.py
python -m pytest -o addopts= -q tests/api/test_global_slot_seed.py tests/api/test_checkpoint_input_isolation.py tests/api/test_storage_fault_seed.py tests/infrastructure/test_storage_fault_paths.py tests/tools/test_w52_inputs.py tests/application/test_ci_acceptance_phase_policy.py
out=$(mktemp -d)
PYTHONPATH=src:.:tests/api python -m tools.run_w52_inputs "$out/w52"
```

[Samostatná kontrola běžných cest](shared-paths-ddc502f8.json) ukázala,
že některé původní pomocné funkce stále mohou při chybném volání
přepsat obsazený cíl nebo vytvořit prázdný zdroj. V měřených bězích
k tomu nedošlo. Izolovaný návrh `ed3a848a` pro compact_copy je mimo tento
návrh. Obecné cesty vyžadují samostatný test W61, W80, Saved v2 i běžících
procesů. Nevydáváme závěr o bezpečnosti všech možných souběhů v souborovém
systému. Odmítnutí nového jobu je možné samostatně vrácením tří commitů
od `e678d797` po `7d259b62` v opačném pořadí. Pro návrat celé změny je
bezpečnější vrátit všechny vzájemně závislé změny testů a jejich cest společně.
