# Dlouhá přehrání, která nestihla časový limit

Stav 30. 12. 2026, větev `claude/project-thread-326ldy`. Linux, 4 jádra. Windows neměřeno.

## Příčina

Integrátor (#2488) narazil na dva časové limity úplného přehrání (`internal audit`): velká sezona W52 a kariéra
s 1 620 turnaji, obě s limitem 1 200 s. Přehrání při každém přechodu týdne znovu zveřejňuje všechny dohrané turnaje,
které jsou ještě v otevřeném okně. Kvůli tomu znovu počítalo otisk každého jejich zápasu, asi 650 KB textu na zápas.
Balíček W52 řazený podle ID drží dohrané turnaje v okně dlouho, takže práce rostla s druhou mocninou délky sezony.

## Tři úspory

Platí jen pro přehrání, bez přepínače. Hrané kariéry se nemění.

1. **Otisk dohraného turnaje se počítá jednou** (`TerminalDigests`). Přehrání ho převezme jen pro stejný obsah.
   Bez překladače C++ porovnává obsah `strict_text`, který na rozdíl od běžného JSON rozliší `None`, `NaN` a nekonečna.
2. **Body za turnaj se počítají jednou.** Jsou čistou funkcí téhož obsahu a drží se pod jeho otiskem, každé
   s vlastním otiskem.
3. **Stejné objekty se neporovnávají každý týden, ale na začátku a na konci.** Dokud turnaj tvoří tytéž objekty
   zápasů, které přehrání samo spočítalo, porovnají se znovu, až když turnaj opustí okno, když ho paměť vyřadí,
   před Restore a před koncem přehrání. Změna v paměti skončí chybou, přehrání tedy neohlásí úspěch.

Kromě toho `internal audit` odkládá sběr paměti na konec kroku (`SQUASH_GEN2_STEP_GC_PAUSE`).

## Čemu přehrání věří a čemu ne

- Všechny kroky se provádějí znovu, včetně každého zápasu. Každý výsledný stav se porovná s uloženým jako dřív.
- Převzaté hodnoty spočítalo totéž přehrání. Z uložené kariéry se nic nepřebírá.
- Jiný objekt se stejným obsahem se porovná hned.
- Zápas změněný v paměti, použitý a pak vrácený zpět si úspora 3 nevšimne. Dřívější kód ho porovnával při každém
  použití. V kódu takové místo není a v uložených datech to nastat nemůže.
- `SQUASH_GEN2_TERMINAL_DIGEST_REUSE=0` úspory 1 až 3 vypne. `verify` každou převzatou hodnotu znovu spočítá
  a porovná (potřebuje překladač C++ a `SQUASH_GEN2_CPP_CANONICAL`).

## Měření

Jednotlivé běhy na stroji, kde běžela i jiná práce. Limity se neměnily.

| Přehrání | Limit | Před | Úspory 1 a 2 | Všechny tři |
|---|---|---|---|---|
| Velká sezona W52, 275 kroků | 1 200 s | nestihlo (#2488) | 1 318 a 1 329 s | 542 s |
| Kariéra s 1 620 turnaji, 537 kroků | 1 200 s | nestihlo (#2488) | 629 a 669 s | 454 s |
| FULL128 po Forku a Restore, 30 kroků | 120 s | 105 s | 77 s | 69 s |

Špička paměti W52 je 7,0 GiB (s úsporami 1 a 2 6,8 GiB). Je to paměť dlouho otevřeného okna W52, tyto úspory ji nesnižují.

## Verze Pythonu

Kariéra se starší náhodou závisí na verzi Pythonu: součet desetinných čísel v 3.12 počítá jinak než v 3.11. Kariéru
hranou na 3.11 je proto nutné přehrát na 3.11. Jinak přehrání skončí na `Confirmation is stale`, i když je v pořádku.

## Testy

- `test_gen2_terminal_digest_reuse.py`, `test_strict_text.py`, `test_gen2_terminal_awards.py`: obsah, změny, záměny, vyřazení.
- `test_replay_segments.py`: skutečné přehrání, ve kterém se změní zápas po posledním použití. Musí skončit chybou při
  týdenním uvolnění i na konci.
