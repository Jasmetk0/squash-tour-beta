# Cena uložení skutečné historie FAX

## První týden s podrobným měřením

Na W05 → W06 připadlo v jedenácti uloženích **86,6 % času a 94,4 % CPU na kompresi**. Vložení těl do SQLite trvalo dohromady 20,4 ms a jedenáct potvrzení transakce 102,2 ms. Vyplatí se oddělit cenu zápisu řádků od práce před ním. Tento konkrétní týden obsahuje 182 zápasů v sedmi slotech. Jde o jeden profilovaný průchod, ze kterého nelze určit zrychlení jiné verze.

[Agregáty a největší příkazy](../../tools/gen2_perf_lab/results/20261229/storage/save06.json) · [sonda](../../tools/gen2_perf_lab/save_probe.py) · [volitelná měření SQLite](../../tools/gen2_perf_lab/save_sql.py) · [cílené testy](../../tests/tools/test_perf_lab_save_probe.py).

| Původní volání | Počet | Wall ms | CPU ms | Podíl wall Save |
|---|---:|---:|---:|---:|
| Save včetně převzetí | 11 | 1 552,873 | 2 777,493 | 100 % |
| Příprava komponent a manifestů | 11 | 36,654 | 36,704 | 2,36 % |
| Předání fronty do úložiště | 11 | 1 370,948 | 2 648,367 | 88,28 % |
| Z toho komprese | 67 | 1 344,950 | 2 622,416 | 86,61 % |
| Z toho `INSERT OR IGNORE` do `l5_blobs` | 67 | 20,425 | 20,436 | 1,32 % |
| `BEGIN IMMEDIATE` | 11 | 0,056 | 0,056 | <0,01 % |
| Vložení dávek indexu | 11 | 0,107 | 0,108 | <0,01 % |
| Vložení revizí | 11 | 0,452 | 0,452 | 0,03 % |
| `COMMIT` | 11 | 102,173 | 49,391 | 6,58 % |
| Převzetí v `_after_save` | 11 | 29,032 | 29,041 | 1,87 % |

Fáze jsou vnořené. Čas komprese a vkládání těl je už součástí předání fronty. Jmenovatelem je celý `L5Runtime.save` až do návratu k volajícímu. Interní čítač `rt.timers["save"]` končí dříve, před převzetím. Další drobné operace jsou v datech. Medián jednoho uložení činil 74,6 ms a maximum 511,7 ms při `rev-000106`. Proces včetně prvního otevření a výpočtu dosáhl 622,9 MiB RSS. Podíl CPU zahrnuje vlákna stejného procesu.

| Druh příkazu | Save | Vstup B | Vložená těla B | Save wall ms | Komprese ms | COMMIT ms |
|---|---:|---:|---:|---:|---:|---:|
| Přihlášky | 1 | 7 255 665 | 1 250 846 | 74,6 | 63,4 | 4,2 |
| Slot | 7 | 160 294 147 | 17 327 237 | 1 313,3 | 1 160,4 | 93,7 |
| Potvrzení výsledků | 2 | 97 203 | 23 790 | 10,1 | 1,4 | 1,3 |
| Přechod týdne | 1 | 9 530 468 | 1 518 208 | 154,9 | 119,8 | 3,0 |

### Kde dochází ke kopírování

Před předáním fronty bylo sedm těl rovnou typu `bytes` s celkem 160 088 650 B. Zbývajících 60 textů se při zápisu převedlo do 17 088 833 B UTF-8. Největší tělo už mělo požadovaný typ bajtů a velikost 63 638 774 B. Změnu převodu celého slotu na bajty by tedy nebylo správné počítat jako novou úsporu.

V okamžiku vstupu do Save čekalo v součtu 34 nových těl. Při jeho přípravě přibylo 33. Už uložený obsah zabránil 15 dalším zařazením před Save a 77 během přípravy. Všechny pokusy o fyzické vložení našly nový klíč. Přesná změna mezi uzavřenými databázemi W05 a W06 činí 67 řádků a 20 120 081 B v `l5_blobs`, 13 řádků indexu a 11 revizí. Vstup do komprese představuje 177 177 483 B. Propustnost na tomto vstupu dosahuje 125,63 MiB/s samotné komprese a 108,81 MiB/s za celý Save.

### Co přesně měříme

- Původní [runner](../../tools/bench_fax_v03_full_season.py) vykonává příkazy i Save nad soukromou kopií. Sonda používá [stávající měřidlo](../../tools/gen2_perf_lab/fax_window.py). Jeho vnější časy, kontrola hlavy a otisky odpovědí zůstávají aktivní. Každý profil se označí klíčem `profile`. Přísný porovnávač ho odmítne jako časovou kontrolu.
- Průchod s `--sqlite-calls` vyžaduje samostatný CPython s volným `sys.monitoring` od verze 3.12. Vyzkoušeno na 3.12.14. Lokální události CALL a C_RETURN na skutečném připojení ohraničují příslušná volání. Měří i předání parametrů v ovladači, čekání na zámek nebo dokončení práce před návratem. Samostatnou cenu `fsync` ani fyzický provoz disku z nich určit nelze. Neprovádí se expanze SQL s vloženým BLOB. Sonda nevkládá do Save další příkazy SQL.
- `other_wall_ns` a `other_cpu_ns` odečítají přímo vnořená měření. Zbytek zahrnuje režii sondy a vše, na co nebyl nasazen dílčí časovač. `object_bytes` vyjadřuje součet mělkých velikostí Python objektů, bez slovníku a klíčů. Velikost UTF-8 se vezme až z původního volání `_put_utf8`. `inserted.body_bytes` pochází z čítače enginu. Počet nových řádků se ověří proti změně `Connection.total_changes`. Kontroluje se i situace, kdy už příslušný řádek před Save zapsal někdo jiný.
- Chyby SQLite i řízený pád před COMMIT se propagují. Komponentové testy kontrolují vrácení transakce, uchování konceptu, uvolnění časovačů, shodu databáze s neprofilovaným průchodem a odmítnutí nepodporované instrumentace. Příkaz a sestavení manifestu v komponentových testech používají malý zástupný vstup. Zveřejněná měření používají skutečnou kariéru FAX v3.

## Reprodukce

Z kořene laboratoře použijte [prostředí a výstupy referenční simulace](GEN2_DEEP_LAB_20261229.md). Zachovejte `PYTHONHASHSEED=0`, profil `fast` a omezení pomocných procesů. Adresář `D` obsahuje uzavřené kopie na pozicích 65 a 66. Pro každou sérii založte nový pracovní adresář. Bez `--sqlite-calls` funguje měření rodičovských intervalů i bez monitoru.

```bash
set -eu
P=$(mktemp -d)
taskset -c 0,4 python -m tools.gen2_perf_lab.fax_window "$D/65/fax.sqlite" \
  --target 66 --keep "$P/plain" > "$P/plain.json"
taskset -c 0,4 python -m tools.gen2_perf_lab.save_probe "$D/65/fax.sqlite" \
  --target 66 --sqlite-calls --keep "$P/probe" > "$P/probe.json"
python - "$P/plain.json" "$P/probe.json" <<'PY'
import json, sys
from pathlib import Path
a, b = [json.loads(Path(file).read_text()) for file in sys.argv[1:]]
keys = ("witnesses", "command_digest", "output_sha256", "source_sha256", "runtime")
if any(a[k] != b[k] for k in keys):
    raise ValueError("Incompatible controls")
data = b["profile"]
if len(data["commands"]) != len(a["witnesses"]) or len(a["witnesses"]) != 11:
    raise ValueError("Incomplete Save accounting")
print(data["volume"], data["phases"])
PY
python -m tools.compare_gen2_saved "$D/66/fax.sqlite" "$P/probe/fax.sqlite" --matches 458
python -m pytest -q tests/tools/test_perf_lab_save_probe.py
```

Odpovědi musí zároveň odpovídat řádkům `[104:115]` v poli `witnesses` z [kontroly celé uložené historie](../../tools/gen2_perf_lab/results/20261229/fax/receipts.json). Sonda dočasně obaluje funkce na úrovni interpreteru. Spouštějte ji samostatně v novém procesu. Při rozdílném sestavení nebo počtu použitelných CPU se může změnit fyzický obal dat. Pro tvrzení o přesné shodě celého souboru je třeba zopakovat i podmínky komprese.

## Volba úrovně komprese na všech tělech W61

[Samostatný experiment s jiným kompresorem](GEN2_LAB_ZLIB_20261229.md) ověřuje, co se stane při zachování běžného obalu zlib, když se pro těla od 1 MiB použije jiný zápis. Původní úrovně a meze při následujícím měření zůstaly beze změny.

[Diagnostika zlib nad 4 633 uloženými těly](../../tools/gen2_perf_lab/results/20261229/storage/sweep-w61.json) používá 6 809 313 150 rozbalených bajtů a 855 581 379 B v uložených tělech. Maximální rozbalená velikost činí 73 134 646 B. Vlastní průchod korpusem trval 343,32 s wall a spotřeboval 508,19 s CPU. Celý proces včetně přípravy a ověření kopie trval 355,91 s, spotřeboval 520,37 s CPU a dosáhl vrcholu 369,8 MiB. Špička platí pro postupné ověřování všech pěti úrovní.

| Úroveň | Uloženo B | Objem proti 6 | Komprese wall s | CPU s | Změna CPU | MiB/s vstupu | Čtení a ověření wall s | CPU s | Změna CPU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 179 800 154 | +37,89 % | 22,11 | 40,25 | −64,82 % | 293,65 | 23,17 | 23,10 | +6,67 % |
| 3 | 1 078 626 253 | +26,07 % | 25,39 | 47,18 | −58,77 % | 255,77 | 21,79 | 21,69 | +0,16 % |
| 4 | 989 467 814 | +15,65 % | 38,13 | 70,73 | −38,19 % | 170,31 | 22,69 | 22,44 | +3,64 % |
| 5 | 913 396 404 | +6,76 % | 46,38 | 86,31 | −24,57 % | 140,01 | 22,35 | 22,19 | +2,47 % |
| 6 | 855 581 379 | 0,00 % | 60,95 | 114,43 | 0,00 % | 106,55 | 21,74 | 21,66 | 0,00 % |

[Stávající výběr úrovně](../../tools/measure_gen2_blob_compression_20261222.py) vyžaduje současně růst objemu maximálně 2 %, pokles CPU při kompresi alespoň o 10 % a růst CPU při čtení s kontrolou nejvýše o 10 %. Kritéria používáme beze změny. Tato jednorázová diagnostika střídá pořadí všech pěti nastavení po každém řádku podle pořadí SHA-256. Po každé kompresi čte celý výsledek, ověří otisk rozbaleného obsahu a přesnou shodu bajtů s originálem. Na úrovni 6 vyžaduje i shodu **komprimovaného** těla. Kontrola původního těla a jeho UTF-8 probíhá před časováním jednotlivých úrovní. Objem těla nezahrnuje okolní stránky ani indexy SQLite.

**Žádná z nižších úrovní neprošla limitem objemu.** Při nejmenším nárůstu, úrovni 5, klesl čas CPU komprese o 24,57 %, ale přibylo 57 815 025 B (+6,76 %). Úroveň 1 přidala 324 218 775 B. Všechny výsledky po rozbalení odpovídají originálu. Pět různých velikostí se vztahuje pouze k uloženým tělům. Žádné přebalování skutečných kariér, změna výchozí úrovně, výměna knihovny ani úprava hranic do kandidáta nepatří.

### Reprodukce na původním enginu

Použijte uzavřenou W61 a stejné proměnné prostředí jako při simulaci. Z původního stromu s laboratoří na konci `PYTHONPATH` proveďte následující příkaz ve zvláštním procesu. Záměna zasahuje jen odkaz na kompresor v nástroji pro porovnání úrovní. Stávající `_inflate_bytes`, síto i pořadí výpočtu pocházejí z původního enginu.

```bash
PYTHONPATH="src:.:$LAB" PYTHONHASHSEED=0 taskset -c 0,4 python - "$D/121/fax.sqlite" <<'PY'
import json, os, sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from tools import bench_fax_v03_full_season as fax
from tools import measure_gen2_blob_compression_20261222 as old
from tools.gen2_perf_lab.fax_window import _private

fax.configure_benchmark_runtime()
from beta_engine.experiment_gen2 import threaded_deflate as td
if os.getenv(td.FLAG) != "1" or td._cpu_budget() != 2 or not __debug__:
    raise RuntimeError("Threaded deflate, two CPUs and assertions are required")
with _private(Path(sys.argv[1]), None) as (copy, sha):
    with patch.object(old, "zlib", SimpleNamespace(compress=td.compress)):
        stats = old.sweep(copy)
    assert (stats["unique_blobs"], stats["raw_bytes"], stats["stored_body_bytes"]) == (
        4633, 6809313150, 855581379
    )
    print(json.dumps({"input": sha, "stats": stats, "selected": old.select_level(stats)}))
PY
```
