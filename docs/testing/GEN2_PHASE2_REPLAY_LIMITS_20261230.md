# Dlouhá přehrání, která nestihla časový limit

Stav 30. 12. 2026, větev `claude/project-thread-326ldy`. Linux, 4 jádra. Windows neměřeno.

## Příčina

Integrátor (#2488) narazil na dva časové limity úplného přehrání (`internal audit`): velká sezona W52 a kariéra
s 1 620 turnaji, obě s limitem 1 200 s. Přehrání při každém přechodu týdne znovu zveřejňuje všechny dohrané turnaje,
které jsou ještě v otevřeném okně. Kvůli tomu znovu počítalo otisk každého jejich zápasu, asi 650 KB textu na zápas.
Balíček W52 řazený podle ID drží dohrané turnaje v okně dlouho, takže práce rostla s druhou mocninou délky sezony.

## Dvě úspory a rychlejší porovnání

Platí jen pro přehrání, bez přepínače. Hrané kariéry se nemění.

1. **Otisk dohraného turnaje se počítá jednou** (`TerminalDigests`). Přehrání ho převezme jen pro stejný obsah.
2. **Body za turnaj se počítají jednou.** Jsou čistou funkcí téhož obsahu a drží se pod jeho otiskem, každé
   s vlastním otiskem.

Při každém použití se znovu porovná celý současný obsah každého zápasu. Přehrání k tomu používá `content_guard`:
modul C++ přečte všechny třídy, pole, hodnoty, pořadí a bity čísel, 0,7 ms na zápas. Hodnota, kterou její pole
nedeklaruje, takový otisk nedostane a porovná se kanonický text. Bez modulu C++ se vždy porovnává kanonický text
a body se mezi použitími nepamatují. Tentýž objekt turnaje ale vrátí body, které už spočítal, stejně jako `buuk`. To je správné, ale pomalejší, asi 12 ms na zápas.

Otisk se čte před kanonickým textem i po něm. Zápas, který se mezitím změnil, se odmítne a nezapamatuje. Převzaté body
se vydají až po dalším porovnání všech zápasů, stejně jako při jejich výpočtu.

Kromě toho `internal audit` odkládá sběr paměti na konec kroku (`SQUASH_GEN2_STEP_GC_PAUSE`).

## Zamítnuté: odložené porovnání a zjednodušený text

První verze (CP-034, `de2b508b8`) porovnávala stejné objekty jen na začátku a na konci a bez modulu C++ používala
rychlejší text, který nerozlišil `Decimal` od stejného čísla `float`. Integrátor doložil, že v obou případech přehrání
ohlásilo úspěch, i když se hodnota při použití v paměti změnila a pak vrátila. Obojí je odstraněné.

## Čemu přehrání věří a čemu ne

- Všechny kroky se provádějí znovu, včetně každého zápasu. Každý výsledný stav se porovná s uloženým jako dřív.
- Převzaté hodnoty spočítalo totéž přehrání. Z uložené kariéry se nic nepřebírá.
- Totožnost objektu nic nedokazuje. Zápas změněný jen na dobu jediného použití se odmítne hned.
- `SQUASH_GEN2_TERMINAL_DIGEST_REUSE=0` obě úspory vypne, `SQUASH_GEN2_CONTENT_GUARD=0` vrátí porovnání textů.
  `verify` u obou každou převzatou hodnotu znovu spočítá a porovná.

## Měření

Původní testy s původním limitem na `d83c72ea5`, s modulem C++. Jednotlivé běhy na stroji, kde běžely i jiné testy.

| Přehrání | Limit | Před | Teď |
|---|---|---|---|
| Velká sezona W52, 275 kroků | 1 200 s | nestihlo (#2488) | 652 s |
| Kariéra s 1 620 turnaji, 537 kroků | 1 200 s | nestihlo (#2488) | 465 s |

Bez modulu C++ trvala kariéra s 1 620 turnaji 960 s (jeden běh). W52 bez modulu změřená není.

## Rychlejší čtení zápasu (31. 12., CP-039)

Úplné čtení dohraných zápasů tvořilo asi čtvrtinu přehrání W52. Commit `2afa556ff` ho zrychlil: malá čísla, délky
a členy výčtů mají kratší zápis a hodnoty dalších polí se předem načítají z paměti. Čte se dál celý zápas a stejně
často.

| Měření | Před | Po |
|---|---|---|
| Jeden zápas, čtení obsahu, 3.12, dvě verze v jednom procesu | 0,49 až 0,50 ms | 0,37 až 0,39 ms |
| Velikost obsahu, ze které se počítá SHA-256 | 364 kB | 264 kB |
| Celé přehrání W52, 3.11, obě verze současně, jeden průchod | 670 s | 624 s |

Na 6 000 náhodných změnách skutečného zápasu se stará a nová podoba shodly, které obsahy jsou stejné. Testy obsahu
prošly i s ASan a UBSan.

**Zamítnuto:** použít uložené odměny hned po otisku turnaje, bez druhého čtení zápasů. Přehrání trvalo 606 s (vedle
jiných testů, jeden průchod), ale zápas změněný mezi otiskem a odměnami by přestalo hlásit.

## Paměť

Zápas zabírá v paměti asi 3,6 MB a 1,9 MB z toho jsou množiny názvů polí, u tisíců objektů stejné. `internal audit`
vynechává výkonnostní profil, a proto běžel i bez existujících úsporných přepínačů. Teď si zapíná `COMPACT_HISTORY`,
které stejné množiny a stejné neměnné hodnoty drží jednou. Hodnoty se nemění, `0` ho vypne. Bez modulu C++ se nepoužije.

| W52, 275 kroků, CPython 3.11, tři přehrání najednou | Čas | Špička paměti |
|---|---|---|
| Bez úspory (dřívější běh) | 730 s | asi 7 GiB |
| Jen `SHARED_FIELD_SETS` | 782 s | 4,2 GiB |
| `COMPACT_HISTORY`, zvoleno | 846 s | 3,2 GiB |

## Verze Pythonu

Kariéra se starší náhodou závisí na verzi Pythonu: součet desetinných čísel v 3.12 počítá jinak než v 3.11. Kariéru
hranou na 3.11 je proto nutné přehrát na 3.11. Jinak přehrání skončí na `Confirmation is stale`, i když je v pořádku.

## Testy

- `test_gen2_terminal_digest_reuse.py`, `test_gen2_terminal_awards.py`, `test_gen2_content_guard.py`: obsah, změny, záměny
  typů, změna mezi dvěma čteními, vyřazení.
- `test_replay_segments.py`: skutečné přehrání, ve kterém se skóre nebo typ hodnoty změní jen na dobu jediného
  použití. Musí se hned odmítnout, s modulem C++ i bez něj.
