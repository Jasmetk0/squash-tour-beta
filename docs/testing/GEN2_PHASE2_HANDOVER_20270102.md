# Gen II, fáze 2: předání práce 2. ledna 2027

Platný stav, pořadí kandidátů a další kroky jsou v komentáři RESUME v issue #2480. Tady jsou poznámky, které
jinak existovaly jen v pracovním prostředí: postupy, pasti, hypotézy a slepé cesty.

## Jak znovu postavit laboratoř
- Kandidáta složí `sh tools/gen2_phase2/compose_*.sh SLOŽKA`. Modul C++: `python -I tools/build_gen2_canonical.py --replace`.
  Při kopírování modulu mezi složkami zkopírovat i `_g2_canonical.build.json`, jinak engine tiše běží bez něj.
- `serve-managed` potřebuje `web/dist`, nebo `--api-only`.
- Kariéra FAX: `tools.bench_fax_v03_full_season --sport-rng-v3` do ordinálu 65, 78 nebo 121. Kariéry žily jen v laboratoři.
- Hra 45 kroků s pauzami: `tools/gen2_phase2/review_probes/timing_45_steps.sh` a `timing_45_steps_sum.py`. Skripty v této
  složce mají místní cesty a jsou to sondy, ne hotové nástroje.
- Měření vždy ABBA a nikdy dvě najednou, šum stroje je až 20 %. Testy nejvýš čtyři procesy najednou, při sedmi
  vznikala falešná selhání. Pro `test_gen2_l5_resilience.py` jsou potřeba aspoň 2 GiB volného disku.

## Pasti
- Ve Windows `terminate()` ukončí server okamžitě a databáze zůstane neuzavřená. Kopírovat ji jen přes
  `sqlite3.Connection.backup`, nikdy samotný soubor. Na Linuxu to napodobí náhrada `Popen.terminate` za `kill`.
- Halda se po každém kroku zmrazí (`gc.freeze`). Jakýkoli kruhový odkaz na runtime drží celou opuštěnou kariéru
  v paměti. Zkoušet slabým odkazem a `gc.disable()` na velké kariéře, malé testy to přehlédly.
- Místní proměnná, která ukazuje na starou čtečku během načítání nové, drží v paměti obě (CP-077).
- Pamatovaný výsledek nesmí záviset jen na čísle revize. Stejná revize může být na disku poškozená, řádek se musí
  při každém čtení ověřit znovu. Přesně tuto chybu má dnes `public_scores` u přihlášek (CP-078).
- Kontrola, která může krok odmítnout, musí proběhnout před žurnálem, jinak zůstane Draft, který nejde zahodit.
- Události vzniklé hraním se nedají půjčit načítání: text je stejný, ale liší se typy čísel a množiny zadaných polí.
- Porovnání uložených kariér mezi běhy: nejdřív vymazat názvy `gen2-saved-*`, `gen2-restore-*` a otisky o 64 znacích.
- Rezerva paměti pro pomocníky nesmí počítat růst, který má proces za sebou, ani cizí pomocníky.
- `NATIVE_MATCH_RNG` nemá v Replay žádný účinek. Sondy s procesy potřebují `if __name__ == "__main__"`.
- Testy, které spouštějí procesy, potřebují absolutní `PYTHONPATH`. Pro běžné testy nesmí být `SQUASH_GEN2_PROFILE` nastavený.
- Samotné spojení sad zachytí jen společné testy: `test_reader_children.py` selhal až po spojení CP-069 a CP-070.

## Otevřené hypotézy
- První starší pozice po přechodu týdne (42 až 45 s) a první otevření uprostřed sezony (42 až 45 s) jsou přísné
  dekódování zápasů. Kratší by byly jen se změnou důvěry jako u `HELD_WEEKS`, kterou Radim nechal vypnutou.
- `FieldSets` není bezpečné pro dvě vlákna najednou. Dnes ho chrání zámky kroků. Nové souběžné použití by je potřebovalo.
- Uložené tělo typu TEXT místo BLOB vrátí chybu 500 místo 409 (`packed_digest`). Starší než tyto sady, neopravené.
- Čtyři testy selhávají s `fast` i na `buuk` z neznámého důvodu: `test_gen2_internal`, `test_gen2_native_creation`,
  `test_gen2_startup`, `test_gen2_weekly_rng_v2`.
- Bez modulu C++ může být čtení čerstvého turnaje s CP-071 dražší. Nezměřeno.

## Slepé cesty, neopakovat
- Ponechat zápasy uzavřeného týdne v paměti i po přechodu: pomůže jen hned po otevření a stojí paměť při hře.
- Slučovat stejné hodnoty v Pythonu bez modulu: podle odhadu by otevření výrazně prodloužilo.
- Hledat úspory v jednotlivých krocích hry: profil je plochý, medián asi 0,3 s na krok.
- Čtení archivovaných turnajů dopředu v pomocném procesu: až 1,55 GiB na turnaj a paměť se nevrátí.
- Nové spuštění čtenářů zabitých zvenčí: vzácné a bez vlivu na data.
- Časový limit přenosu řešit dalším vláknem na celý fond: časovač stojí asi 0,11 ms na zprávu, v měření se ztrácí v šumu.

Starší slepé cesty jsou v RESUME a v jednotlivých checkpointech CP-001 až CP-067.
