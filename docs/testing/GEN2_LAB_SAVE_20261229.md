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
