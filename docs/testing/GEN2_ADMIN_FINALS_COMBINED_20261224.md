# #2402, #2403 a #2404 společně

Větev `claude/project-thread-8526wd-combined` stojí na kandidátovi #2399 (`9abf0938`) a spojuje tři navazující PR:

| PR | Verze | Co přináší | Přepínač |
|---|---|---|---|
| #2402 | `574ac77e` | Přehled přihlášek obsahuje jen aktuální turnaje, starší se čtou po stránkách | žádný, platí vždy |
| #2404 | `416978c8` | Starší sezony historie se čtou až po otevření | `SQUASH_GEN2_HISTORY_ON_DEMAND=1` |
| #2403 | `7d86a483` | Pomocný proces během sezony předem ověří zápasy potřebné pro Finals | `SQUASH_GEN2_FINALS_AHEAD=1` a `SQUASH_GEN2_ARCHIVE_FACTS=1` |

Přepínače jsou ve výchozím stavu vypnuté. HOLD, o začlenění rozhoduje Radim.

## Konflikt při spojení

Jediný textový konflikt byl ve výrazu `READ_TOUR` v `api/gen2_managed_admin.py`. #2402 i #2404 do něj přidávaly svou adresu pro čtení. Zůstaly obě. Bez adresy `/closed-history` spravovaný Admin starší sezonu odmítne, což hlídá test.

## Co by samostatné PR neodhalily

1. **Paměť.** Pomocný proces z #2403 žije na pozadí déle než příkaz. Čtečky Admina a archivu počítaly volnou paměť, jako by neběžel, a mohly se sečíst. Před startem čteček se teď proces ukončí, jeho hotové odpovědi se zachovají a zbytek práce pokračuje po některém dalším Save. Naopak se nespustí, dokud žijí jiné pomocné procesy, například zápasové.
2. **Ukončení procesu.** `terminate()` a neomezené `join()` mohly zablokovat hlavní proces, pokud pomocný proces neodpovídal. `end_process` čeká 5 sekund, pak proces ukončí natvrdo, čeká dalších 5 sekund a případný neúspěch zapíše do logu.

## Nezávislá revize

Revize nenašla způsob, jak by spojení mohlo ztratit nebo změnit sportovní výsledek. Nálezy a jejich vyřešení:

| Nález | Stav |
|---|---|
| Společný test nikdy nepoužil odpověď pomocného procesu ani jeho přerušení | opraveno, test nyní oboje vyžaduje |
| Pomocný proces nepočítal s jinými živými procesy (`SLOT_WORKERS`) | opraveno a testováno |
| Čtečky `READ_V2` proces nepřerušovaly | opraveno a testováno |
| Na Windows může `kill()` skončit chybou, která by shodila čtení | opraveno a testováno náhradou, ne na Windows |
| Po termínu Finals se spouštěla už zbytečná práce | opraveno a testováno |
| Dotaz na jeden turnaj zahodil rozpracované ověření ostatních | opraveno a testováno |
| Čekání na konec skupiny čteček není omezené | trvá, stejně jako v #2399 |
| #2402 nemá přepínač | trvá, viz níže |

## Testy

- `tests/api/test_gen2_admin_reads_combined.py`: dvousezonní kariéra s formátem přihlášek v2 odehraná jednou bez přepínačů a jednou se všemi. Shodují se výsledky, celý pohled Admina i seznam uložených verzí. Během hry se čte historie s čtečkami, proces se přeruší, znovu spustí a jeho odpovědi použije sestavení Finals. Přes HTTP se ověří stránky přihlášek, starší sezony, neuložený krok, Save, Restore, Fork a restart. Nakonec proběhne úplný Replay obou větví bez přepínačů a bez audit anchoru.
- `tests/experiment_gen2/test_gen2_finals_ahead.py`: přerušení, pokračování, zaseknutý proces, proces, který nejde ukončit, a rozpočet paměti.
- `tests/api/test_gen2_entry_lists.py` z #2402 nebyl v žádném workflow. Všechny tři soubory teď spouští `gen2-internal.yml`.
- `tests/api/test_gen2_native_qmain_padded_pair.py`: jeden test běží záměrně bez kompilovaného zapisovače, který režim `TERMINAL_DIGEST_REUSE=verify` vyžaduje. Test si tento přepínač vypne. Kontrola v enginu se nemění.

## Meze

- **I s vypnutými přepínači se odpověď Admina liší od #2399.** #2402 přesouvá přihlášky na turnaje minulých týdnů z přehledu na stránky a přehled je už při každém čtení znovu nekontroluje. Odpovídá to záměru #2402. Uložená data ani sportovní výsledky se nemění.
- Se zapnutým `SLOT_WORKERS` nad 1 zůstávají zápasové procesy naživu, takže předběžné ověření pro Finals nezačne. Výsledek je stejný, jen bez zrychlení.
- `HISTORY_ON_DEMAND` nejde kombinovat s `READ_V2`, engine to odmítne.
- Poškození starší sezony se projeví při jejím otevření, ne v přehledu. Celou historii dál kontroluje Replay.
- Čtení celé starší sezony jedním dotazem trvá u FAX minuty a server mezitím neobsluhuje jiné požadavky. Web ji proto otevírá po turnajích.
- Úplná FAX kariéra s touto kombinací ani skutečná aplikace na Windows zatím neběžely.
