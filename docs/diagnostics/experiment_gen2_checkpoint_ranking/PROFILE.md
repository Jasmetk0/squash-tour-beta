# Přísná validace okna checkpointu v Gen II‑L5

**EXPERIMENT — DO NOT MERGE** · [Výsledek G/H/H/G](README.md) · [Ovladač profilu](../../../scripts/experiment_gen2_validation_profile.py) · [Přepočet archivu](report.py)

## Rozsah

Profil běží v novém procesu nad ověřenou kopií SQLite po prvním Save z [#2114](../experiment_gen2_restart_decode/README.md). Podtřída L5 měří volání původní metody `super()._decode_cp(...)`. Před měřením se kontroluje aktivní varianta. Při spuštění G byl runtime přesně z #2114. H přidává lokální tabulku otisků. G2_CP_TAGGED je zapnuté v obou případech. Všechna měření zachovávají implicitní nastavení GC.

- **clock** zachytí čas metody a všech generací garbage collectoru (GC). `gc.callbacks` zaznamenává počty cyklů, počet sebraných objektů, dobu a CPU čas. Během měření se nemění prahy ani nevynucuje sběr. Zpětné volání se odstraní i při chybě.
- **calls** používá `cProfile` s hodinami pozastavenými během GC. Velký sběr by jinak mohl být připsán funkci, která jej náhodou spustila. Hodiny profileru a každé volání mají vlastní režii, zejména u častých krátkých funkcí. Časy v této části porovnáváme jen uvnitř této diagnostiky. Tabulka `calls` uvádí počet celkových a primitivních volání, vlastní a včetně potomků měřený čas a přímé volající. Ukládají se funkce a hrany od 1 ms včetně potomků, pro oba moduly otisků i kratší.
- **memory** samostatně zapne `tracemalloc` s hloubkou 1 od vstupu do dekodéru. Měří živé a maximální současně evidované alokace. RSS tohoto pokusu zahrnuje režii traceru. `blocks_delta` zachycuje čistou změnu počtu alokovaných bloků mezi vstupem a výstupem. Součet dočasných alokací se neměří. Tyto počty nepokrývají veškerou vnitřní paměť nativních knihoven.

V každé kombinaci proběhl jeden diagnostický průchod. Žádný z nich nevstupuje do čisté série. Po zastavení hodin se kontrolují úplné kanonické události proti ověřeným blobům, porovnávají bajty rankingů i vazeb a počítají jejich různé identity. Všech šest profilů každého scénáře vrátilo stejné hodnoty i identické hlavy jako původní G.

## Jak velká část času připadá na GC

| Sekundy s výjimkou počtů | S1W6 G | S1W6 H | S0W11 G | S0W11 H |
|---|---:|---:|---:|---:|
| Celá _decode_cp | 11,7091 | 9,1514 | 9,6725 | 9,0297 |
| CPU rodiče | 11,7066 | 9,1450 | 9,6391 | 8,9983 |
| GC 0 · počet / čas | 5 598 / 0,1225 | 4 132 / 0,1035 | 3 585 / 0,1013 | 3 289 / 0,1007 |
| GC 1 · počet / čas | 508 / 0,1808 | 376 / 0,1707 | 325 / 0,1457 | 299 / 0,1367 |
| GC 2 · počet / čas | 18 / 6,4773 | 15 / 4,7400 | 11 / 5,8861 | 11 / 5,2856 |
| Čas mimo GC | 4,9285 | 4,1373 | 3,5393 | 3,5067 |

[S1W6 G](late-G-clock.jsonl) · [S1W6 H](late-H-clock.jsonl) · [S0W11 G](semi-G-clock.jsonl) · [S0W11 H](semi-H-clock.jsonl)

V S1W6 se vedle vynechaných výpočtů dostavily o tři úplné sběry méně. Na S0W11 byl počet stejný. Časy GC nelze přenášet mezi běhy. Záleží i na tom, kdy přesně je potřeba projít živý graf a do kterého intervalu sběr padne. V těchto čtyřech oknech každý zaznamenaný cyklus hlásil nula sebraných objektů. To samo o sobě neopravňuje GC vypínat. Jiná část L5 při odchodu z `_step_scope` před zmrazením paměti stávajícím způsobem volá `gc.collect()`. Tento krok leží mimo zde měřenou metodu.

## Kde se počítá stejná věc

S1W6 obsahuje týden a slot se 64 zápasy. Má 16 objektů rankingu se shodnými bajty (dohromady 25 803 968 B přes `model_dump_json`), avšak 16 různých vazeb (25 809 596 B). S0W11 obsahuje týden a sloty se 64 a 32 zápasy. Má 32 objektů s jedním obsahem rankingu (6 382 336 B) a 32 vazeb se 16 různými obsahy (6 393 688 B). Údaje se vztahují k danému scénáři. Každý snapshot má vlastní slovník kalendáře.

Původní G pro každou Edici žádá otisk rankingu třikrát při kontrole přijatého pole a podkladů losu. Otisk vazby potřebuje čtyřikrát včetně ověření vstupů slotu. Otisky obsahují úplný ranking. Oba modely už při čtení vlastnosti volají `identity_value`. Při standardním otevření bez aktivního kontextu pro přehrávání se každý požadavek vyhodnotí znovu.

| Scénář a otisk | Počet výpočtů | Celkem s | model_dump s | JSON se řazením s | SHA‑256 s |
|---|---:|---:|---:|---:|---:|
| S1W6 G · snapshot | 48 | 0,7503 | 0,2159 | 0,4598 | 0,0385 |
| S1W6 H · snapshot | 16 | 0,2320 | 0,0680 | 0,1449 | 0,0125 |
| S1W6 G · vazba | 64 | 1,1554 | 0,3571 | 0,7001 | 0,0563 |
| S1W6 H · vazba | 16 | 0,4716 | 0,1766 | 0,2704 | 0,0140 |
| S0W11 G · snapshot | 96 | 0,1467 | 0,0434 | 0,0897 | 0,0094 |
| S0W11 H · snapshot | 32 | 0,0507 | 0,0156 | 0,0304 | 0,0030 |
| S0W11 G · vazba | 128 | 0,2207 | 0,0682 | 0,1337 | 0,0126 |
| S0W11 H · vazba | 32 | 0,1160 | 0,0317 | 0,0792 | 0,0031 |

[S1W6 G](late-G-calls.jsonl) · [S1W6 H](late-H-calls.jsonl) · [S0W11 G](semi-G-calls.jsonl) · [S0W11 H](semi-H-calls.jsonl)

Celkem je včetně potomků, jednotlivé sloupce pocházejí z hran k funkcím `model_dump`, `json.dumps` a `openssl_sha256`. Drobný zbytek zahrnuje správu objektů, UTF‑8 a převod na hexadecimální řetězec. Zaokrouhlení je nezávislé. Počty žádostí o obě vlastnosti se v G a H shodují. Skutečné výpočty zabraly v profilu bez GC dohromady 1,906 → 0,704 s v S1W6 a 0,367 → 0,167 s v S0W11. V každém případě se největší část práce týká serializace. Ve všech voláních dekodéru ubylo přesně 80 / 160 volání `model_dump`, `json.dumps`, `iterencode` a SHA‑256 pro každý z těchto čtyř druhů volání.

## Co nadále ověřují jednotlivé modely

| Vnořené kontroly v profilu bez GC | S1W6 počet G = H | G → H s | S0W11 počet G = H | G → H s |
|---|---:|---:|---:|---:|
| Konzistence řádku rankingu | 6 256 | 0,097 → 0,095 | 4 992 | 0,039 → 0,039 |
| Celý snapshot | 16 | 0,805 → 0,776 | 32 | 0,185 → 0,184 |
| Run, větev, týden vazby | 16 | <0,001 → <0,001 | 32 | <0,001 → <0,001 |
| Zdroje Edice včetně otisků | 16 | 1,669 → 0,729 | 32 | 0,341 → 0,195 |
| Kanonická data slotu | 1 | 0,319 → 0,027 | 2 | 0,109 → 0,100 |
| Událost rally | 3 051 | 0,783 → 0,838 | 5 002 | 1,174 → 1,099 |
| Přechod v rally | 14 637 | 0,067 → 0,074 | 24 351 | 0,113 → 0,113 |
| Otisk na časové ose | 6 038 | 0,088 → 0,090 | 9 908 | 0,137 → 0,138 |
| Přechod staminy | 6 038 | 0,529 → 0,501 | 9 908 | 0,748 → 0,697 |
| Řetězec rally | 64 | 0,033 → 0,034 | 96 | 0,052 → 0,052 |
| Řetězec staminy | 64 | 0,067 → 0,070 | 96 | 0,108 → 0,108 |

Časy zahrnují potomky včetně serializací při kontrolách. Nelze je přičítat k předchozí tabulce. Ve všech čtyřech případech se podle `cProfile` volá přísná metoda `SchemaValidator.validate_json` i uvnitř čtení událostí. Počty 131 / 260 zůstaly v G i H stejné.

| Vlastní čas bez profilovaných potomků v s | S1W6 G | S1W6 H | S0W11 G | S0W11 H |
|---|---:|---:|---:|---:|
| Pydantic Core validate_json | 2,299 | 2,402 | 1,434 | 1,511 |
| Pydantic Core to_python | 0,891 | 0,520 | 0,506 | 0,453 |
| JSONEncoder.iterencode | 1,747 | 1,062 | 1,086 | 0,911 |
| OpenSSL SHA‑256 | 0,121 | 0,054 | 0,066 | 0,048 |

Tyto řádky zahrnují i všechny ostatní objekty v checkpointu. U nativního `validate_json` jsou v jednom čísle parser, tvorba objektů a vlastní přísná validace v knihovně. Pythonový profil je nedokáže uvnitř nativní funkce dál oddělit.

**Další náklad mimo ranking.** V H stojí validace všech rally v S0W11 1,099 s, z toho 0,345 s převod modelů a 0,568 s volání `_content_hash`. U přechodů staminy z 0,697 s připadá 0,180 s na sestavení dat pro otisk a 0,226 s na `_content_hash`. Z volajících `canonical_sha256` vychází přesně 5 002 rally + 9 908 stamina + 9 908 timeline = 24 818 výpočtů. U S1W6 obdobně 3 051 + 6 038 + 6 038 = 15 127. Je zde jeden výpočet na ověřovaný záznam každého druhu. Profil neposkytuje důkaz pro vynechání těchto kontrol nebo přenos paměti otisků z rankingu na zápasy.

## Alokace

| Samostatný tracemalloc | S1W6 G | S1W6 H | S0W11 G | S0W11 H |
|---|---:|---:|---:|---:|
| Živé alokace na konci dekódování, MiB | 432,212 | 432,219 | 478,101 | 478,110 |
| Špička evidovaných alokací, MiB | 444,818 | 441,842 | 487,726 | 487,733 |
| Rozdíl počtu bloků Pythonu | 3 489 072 | 3 489 156 | 4 061 943 | 4 062 046 |

[S1W6 G](late-G-memory.jsonl) · [S1W6 H](late-H-memory.jsonl) · [S0W11 G](semi-G-memory.jsonl) · [S0W11 H](semi-H-memory.jsonl)

Ve výsledném grafu zůstává stejný počet modelů včetně všech řádků a samostatných kalendářů. Lokální tabulka při návratu z validace zmizí. Omezení dočasných serializací se projevilo v počtu cyklů mladších generací. Z těchto měření neplyne úspora držené paměti. Celé časy a špičky RSS procesů ukazuje [čistá série](RUNS.md).
