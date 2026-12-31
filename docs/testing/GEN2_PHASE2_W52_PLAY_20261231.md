# Hraní velké W52 a oprava zpomalení z CP-035 (CP-038)

Stav k 31. 12. 2026, větev `claude/project-thread-326ldy`, oprava v commitu `016d11d24`. Linux, 4 jádra. W52 na Pythonu 3.11, FAX na 3.12. Windows změřené není.

## Co se měří

Syntetická W52 s deseti turnaji a balíčkem seřazeným podle ID, konec první sezony (ordinál 50 až 53). Celkem 17 kroků přes HTTP Adminu: Preview, Execute, stránka, Save, stránka. Dohrané turnaje v této kariéře zůstávají otevřené, takže každý přechod týdne je zveřejňuje všechny znovu.

| | `buuk` bez profilu | `buuk`, `fast` | větev před opravou, `fast` | větev po opravě, `fast` |
|---|---:|---:|---:|---:|
| Otevření | 82,6 s | 40,3 / 41,3 s | 37,7 / 41,3 s | 40,4 s |
| Všech 17 kroků | 194,1 s | 25,3 / 28,2 s | 22,1 / 24,3 s | **17,4 s** |
| Preview přechodu na týden 51 | 34,5 s | 3,5 / 3,4 s | 2,2 / 2,2 s | **1,3 s** |
| Preview přechodu sezony | 42,1 s | 1,5 / 1,7 s | 4,1 / 3,2 s | **1,6 s** |
| Preview přechodu na týden 53 | 24,4 s | 1,5 / 1,6 s | 2,7 / 3,6 s | **1,6 s** |

Kořen poslední uložené revize je ve všech bězích stejný (`fc38745a…`). Sloupec po opravě a běh bez profilu jsou jeden průchod, ostatní dva.

## Chyba

Bezpečné Replay z CP-035 porovná před použitím uložených odměn každý zápas dohraného turnaje ještě jednou. Totéž se spustilo i v živé hře s profilem `fast`. Tam je to zbytečné, protože dohraný turnaj je pořád tentýž objekt a svůj první výpočet odměn si drží sám, stejně jako na `buuk`. Ve W52 to při každém přechodu znamenalo druhé čtení všech zápasů dohraných turnajů.

## Oprava

- V živé kariéře se použijí odměny, které má turnaj už spočítané. Otisk celého turnaje se dál čte a porovnává při každém použití.
- Replay se nemění, každý zápas dál porovná při každém použití i kvůli odměnám.
- Test hlídá počet úplných čtení zápasu: živě jedno, v Replay dvě.

## Otevření W52

Z 40 s připadá 25 s na přísné čtení zápasů otevřeného okna, 8 s na zmenšení jejich paměti a 8 s na první stránku. Všechno běží v jednom procesu.

| | Otevření | Špička největšího procesu |
|---|---:|---:|
| `fast` | 40,2 s | 1,6 GiB |
| `fast` a `SQUASH_GEN2_WINDOW_READERS=1` | 26,6 s | 1,8 GiB |

Jeden průchod každé varianty. Pomocné procesy paměť přidají, v CP-005 to bylo asi 1,1 GiB na celý strom. `HELD_WEEKS` tady nepomůže (38 s), protože turnaje zůstávají otevřené. Skutečné řešení je chronologické pořadí balíčku z CP-002, o kterém rozhoduje vlastník ATP.

## Totéž ve FAX

Druhá sezona od ordinálu 78, 47 kroků, pořadí ABBA, jeden stroj.

| | Před opravou | Po opravě |
|---|---:|---:|
| Potvrzení výsledků, příkazy | 1,6 / 1,5 s | 1,0 / 0,9 s |
| Přechody týdne, příkazy | 5,4 / 5,4 s | 5,0 / 4,4 s |
| Všech 47 kroků | 42,4 / 42,3 s | 41,8 / 38,9 s |

Všechny otisky po Save jsou stejné. Celkový rozdíl 1 až 8 % je blízko výkyvu stroje, u potvrzení a přechodů je zřetelný.

## Opakování

```
PYTHONPATH=src:. SQUASH_GEN2_PROFILE=fast python tools/gen2_phase2/player_season.py KOPIE.sqlite RUN BRANCH 53 log.jsonl
python tools/gen2_phase2/player_season.py --compare a.jsonl b.jsonl
```
