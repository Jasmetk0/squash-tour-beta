# Čtečky historie a izolované regrese #2476

[Noční hlášení](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8180406211) zahrnuje dvě různé otázky kolem výkonu. Test obnovy zjišťuje, zda se otevřel další proces pro režim `load`. Dvojice testů velkých polí sdílí jeden postup sezónami. Před nimi jsme v místních testech našli ještě závislost počtu spekulativních čtení na načasování. Tyto tři výsledky je třeba posuzovat odděleně.

## Opravené pořadí při přednačítání

[Oprava `809985b26`](https://github.com/Jasmetk0/squash-tour-beta/commit/809985b26d1056b7ab647b0bf8eff57f58c2cc2b) a [měření](../../tools/gen2_perf_lab/results/20261229/recovery/reader-dispatch.json) nad původním [testem čteček](../../tests/experiment_gen2/test_load_readers.py). V testu je jedna pomocná čtečka zastoupena vláknem. Dva segmenty po 30 událostech, poslední požadovaný zápas v každém je ve 27. události. Původní mez 56 ponechává prostor pro jednu započatou úlohu navíc na segment.

| Načasování | Základ | Po opravě |
|---|---:|---:|
| 24 samostatných instancí fixture v jednom procesu | 23× 54, 1× 57 | 24× 54 |
| Před registrací první reakce na dokončení počkat na poslední již vloženou úlohu | 60 | 54 |
| Z toho před první registrací | 60 | 1 |

Původní konstruktor připojil callbacky až po odeslání všech úloh. Rychlá čtečka tak mohla dokončit celý segment včetně nepotřebného konce. Nyní se připojí callback po každém odeslání. Krátký zámek chrání požadované identifikátory a seznam dosud známých úloh segmentu. Odeslání, připojení callbacku i rušení probíhají mimo zámek. Požadavek dokončený během odesílání zachytí druhá kontrola. Rozběhnutou úlohu může fond dokončit.

Změna se týká jen pomocné práce při čtení. Index je vodítko. Při chybějící odpovědi čte a ověřuje potřebnou událost původní čtečka sama. Skutečné podmínky zapnutí, kapacita fondu, reakce na poškození souboru, plánování zápasů i Replay zůstaly beze změny. Tato zkouška dokládá ušetřené úlohy v daném souběhu. Neurčuje četnost v provozu ani zrychlení čtení celé sezóny.

- Ze [šesti nových případů](../../tests/experiment_gen2/test_gen2_load_reader_dispatch.py) selhaly čtyři s původním modulem. Kontrolní běh importoval zdroj přímo ze základu, nový test byl v dočasné kopii mimo oba checkouty.
- Na opravě prošlo všech 48 případů tří modulů včetně zrušení mezi zveřejněním a registrací callbacku, chyb, jiné větve, poškození, ztraceného potomka a skutečně uvázlého procesu. Nezávislá statická kontrola prověřila i přechod k místnímu ověření při neaktuálním indexu.
- Pro opakování použijte na Linuxu sestavení a závislosti z [metody](GEN2_DEEP_LAB_20261229.md). Pro pytest začněte v čerstvém prostředí bez přepínačů výkonového profilu. `BASE` a `LAB` jsou absolutní cesty ke dvěma checkoutům. Změny prostředí v následující smyčce zůstávají uvnitř jednotlivých procesů.

```bash
set -eu
cd "$LAB"
export PYTHONPATH=src:. PYTHONHASHSEED=0
taskset -c 2 python -m pytest -o addopts= -q -p no:cacheprovider \
  tests/experiment_gen2/test_{gen2_load_reader_dispatch,load_readers,archive_workers}.py
for tree in "$BASE" "$LAB"
do
  (
    cd "$tree"
    taskset -c 3 python - <<'PY'
from concurrent.futures import Future
from collections import Counter
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import pytest
from tests.experiment_gen2 import test_load_readers as t

os.environ["SQUASH_GEN2_SHARED_FIELD_SETS"] = "verify"
assert Path(t.load_readers.__file__).resolve().is_relative_to(Path.cwd())

def trial(delayed):
    with TemporaryDirectory() as directory, pytest.MonkeyPatch.context() as mp:
        archive = t.archive.__wrapped__(Path(directory))
        career = t.career.__wrapped__(next(archive), mp)
        worker = t.child.__wrapped__(mp)
        child = next(worker)
        register = Future.add_done_callback
        before = []

        def observe(future, callback):
            if not before and getattr(getattr(callback, "func", None), "__name__", "") == "_finished":
                last = next(reversed(callback.func.__self__.futures.values()))
                last.result(timeout=3)
                before.append(len(child.asked))
            return register(future, callback)

        result = "pass"
        try:
            with patch.object(Future, "add_done_callback", observe if delayed else register):
                t.test_the_load_decodes_only_wanted_events_and_nobody_the_ones_after_them(career, child)
        except AssertionError:
            if len(child.asked) <= 56 or len(career[2]) != 2:
                raise
            result = "over limit"
        finally:
            worker.close()
            archive.close()
        return len(child.asked), result, tuple(before)

print(Counter(trial(False) for _ in range(24)))
print(trial(True))
PY
  )
done
```

Ovladač vypisuje i překročení limitu, aby je bylo možné spočítat. Původní test v pytestu zůstává závazný. Při běžném plánování se četnosti mohou měnit. Pro opakovatelnou regresi rozhodují řízené scénáře.
