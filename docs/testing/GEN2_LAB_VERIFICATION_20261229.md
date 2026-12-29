# Nezávislé ověření auditu Gen II a zápisu ZIP · 29. 12. 2026

Tento záznam se vztahuje na pracovní verzi po opravě chybového uvolnění paměti. [Navazující série](GEN2_STREAMED_CHECKPOINT_20261229.md) rozlišují pozdější velikosti dávek a absolutní pozici chyby UTF-8. Celá ověření W05 a W61 s oběma příjemci důkazů byla zopakována i na výsledné implementaci.

**Interní experiment, HOLD.** Porovnání s `a67574fa` po #2478 proběhlo v oddělených interpretech na Linuxu, CPython 3.12.14, CPU 1, `MALLOC_ARENA_MAX=2`. Ověřený obsah souborů má SHA-256 začínající `3aeeffd2d5ce` pro [checkpoint_events.py](../../src/beta_engine/experiment_gen2/checkpoint_events.py) a `2d7c4bc3ab42` pro [portable/container.py](../../src/beta_engine/experiment_gen2/portable/container.py). Souběžně běžely další úlohy. Z těchto kontrol neodvozuji zrychlení ani splnění bran CI.

## Shoda uložené historie

Na každé uzavřené databázi se shodly všechny kontrolované fingerprinty, čítače čtení, `read_trace` i pořadí všech dvojic digestu obsahu a digestu komprimovaných bajtů předaných `learn_packed`. Počet čtení zahrnuje opakování. Peak RSS je maximum celého procesu v KiB při zapnutých obou záznamech důkazů.

| Vstup a rozsah auditu | Události v HEAD | Čtení | Rozbaleno B | RSS základ → kandidát | Opakování dle postupu níže |
|---|---:|---:|---:|---:|---:|
| [Syntetický rozpis](../../tests/tools/test_compare_gen2_saved.py), skutečný L5, všech 40 revizí | 23 | 725 | 353 320 795 | 59 072 → 50 648 | 61 408 → 52 256 |
| [Referenční FAX v3](../../tools/gen2_perf_lab/results/20261229/fax/w05.json), začátek W05, pouze HEAD ze 105 revizí | 79 | 145 | 733 180 860 | 237 260 → 92 000 | 208 880 → 89 296 |

Ve W05 odpovídá `rev-000104` checkpointu `e90844d8b4a7e37b8c5d5e26433889f6138be3d589d26dc6d7dbe5752c6b2479`. [Samostatná fyzická kontrola](../../tools/compare_gen2_saved.py) dvou kopií téhož vstupu ověřila 1 416 blobů, 104 příkazů, 276 zápasů, 13 793 rally, 27 310 časových událostí a 27 310 přechodů výdrže. Opakované čtení stejného vstupu neprokazuje determinismus dvou simulací. Ten vyžaduje samostatné průchody a Replay.

## Chybové stavy a souběh

- [Testy událostí](../../tests/experiment_gen2/test_checkpoint_events.py) odhalily dva cykly odkazů přes traceback. Při vypnutém cyklickém GC a po zahození chyby držel první návrh zavřený store. U zkráceného zlib nebo neshody digestu nad 6 MiB + 32 KiB zůstalo podle `tracemalloc` 6,35–6,39 MB, po odstranění odkazů na `future` a `invalid` 4,3–4,5 kB. Tři případy `test_failed_read_releases_reader_without_cyclic_gc` před opravou selhaly a po ní prošly včetně neplatného UTF-8. Používají `weakref`, bez prahu závislého na stroji.
- `test_wal_writer_between_reads_of_the_same_event` vkládá mezi dvě čtení skutečný zápis jiným připojením. Otevřená transakce vidí původní verzi, mimo ni čtení ověří nový obal nebo odmítne změnu obsahu. Rozšířená lokální matice 80 párů se shodla i při selhání zdroje či příjemce důkazu, pro zlib, XZ a `READ_AHEAD` 1, 2, 3 a 5.
- [Ověřování Portable](../../tests/experiment_gen2/test_gen2_portable_stream_verification.py) zachovalo při 6 400 syntetických porovnáních obou kodeků výsledek, kód i zprávu chyby a okamžik zrušení. V samotném auditu L5 se u poškozených vstupů může změnit diagnostika. Pozice v `UnicodeDecodeError` se vztahuje k bloku dekodéru. Při vadném kontrolním součtu a současném překročení uměle sníženého limitu se může lišit text `G2IntegrityError`. Ve 48 hraničních případech zůstala shodná třída chyby i stav důkazů a čítačů.

## Zápis Portable

[Úplný archiv](../../tests/experiment_gen2/test_gen2_portable_full_archive.py) prošel 36 testy včetně reálného Save, Fork, Restore, importu, Replay obou větví bez kotvy a pokračování po otevření. Dalších 18 testů `test_gen2_portable_member_window.py` pokrývá mj. mutovatelné vstupy, neúplné zápisy a chybu flush. Syntetická kontrola proti `zipfile` potvrdila shodu bajtů kolem 256 KiB pro tři limity ZIP64. Dalších 800 změn pozice a přepisů souhlasilo s `BytesIO`.

U zkušebního exportu bez souboru kleslo maximum nových alokací Pythonu z 16 780 091 na 3 665 B. Pro opakování alokujte `body = b"x" * (16 << 20)` před `tracemalloc.start()`. Vytvořte `window = _MemberWindowHashStream(None)` a nad ním `zipfile.ZipFile` v režimu zápisu. Přes `write_zip_member` uložte tělo pod cestou `blobs/` s jeho SHA-256 a parametrem `window=window`. Po uzavření ZIP a `window.finalize()` odečtěte `tracemalloc.get_traced_memory()[1]`. Výstup měl v obou případech 16 777 454 B a stejný SHA-256. RSS celé operace závisí také na otevření historie, ověřování a SQLite.

## Reprodukce

Z kořene kandidáta použijte [prostředí laboratoře](GEN2_DEEP_LAB_20261229.md) a v `BASE` cestu k samostatnému checkoutu základu. Pro W05 nastavte `DB="$D/65/fax.sqlite"` a `MODE=head` po prvním kroku referenční simulace. Pro menší vstup vytvořte uzavřenou databázi následujícím testem. Oba zdroje mají jednu větev a žádný aktivní zápis.

```bash
export MALLOC_ARENA_MAX=2 PYTHONPATH=src:.
T=$(mktemp -d)
python -m pytest -q --basetemp="$T/tests" \
  tests/tools/test_compare_gen2_saved.py::test_pair_includes_actual_logs_and_ignores_sqlite_page_layout
DB="$T/tests/paired0/source.sqlite"
MODE=all
```

Porovnejte oba výpisy kromě posledního řádku s měřeným RSS. Zde se používá i kontrola SQLite ze společného nástroje. Syntetická historie má otisk všech 40 výsledků `85ed0dbbce2eb80575fa853cbc7dd4630eabd7da7a54f32d044ee7766faab02b`.

```bash
set -eu
for tree in "$BASE" .
do
  PYTHONPATH="$tree/src:." taskset -c 1 python - "$DB" "$MODE" "$tree" <<'PY'
import resource, sys
from pathlib import Path
from tools.compare_gen2_saved import _snapshot
from tools.phase6_checkpoint_verify import _fingerprint
from beta_engine.experiment_gen2 import l5audit
assert Path(l5audit.__file__).resolve().is_relative_to((Path(sys.argv[3]) / "src").resolve())
assert sys.argv[2] in {"head", "all"}
seen = []
class Proofs:
    def learn_packed(self, digest, packed):
        seen.append((digest, packed.hex()))
with _snapshot(Path(sys.argv[1]).resolve()) as (store, sha):
    store.archive_facts, store.read_trace = Proofs(), {}
    rows = store.db.execute("SELECT revision_id,root FROM l5_revisions ORDER BY sequence").fetchall()
    if sys.argv[2] == "head":
        rows = rows[-1:]
    audits = [l5audit.audit_checkpoint(store, store.run_id, *r) for r in rows]
    print(sha, audits[-1], _fingerprint(audits), _fingerprint(seen))
    print(_fingerprint({k:v.hex() for k,v in store.read_trace.items()}), store.counters.as_dict())
print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
PY
done
```

Pro cílené regrese spusťte po zařazení obou změn `python -m pytest -q tests/experiment_gen2/test_{checkpoint_events,gen2_portable_stream_verification,gen2_portable_member_window,gen2_portable_full_archive}.py` v Bash.

## Profily zapisovače a staré historie

Nezávislou kontrolu jsme rozšířili na strom zdrojů `be896f78b6ae7d80227f704ffda2b2875e6b24d0` (audit, ZIP a převzetí checkpointu po Restore). Testy probíhaly souběžně na oddělených CPU. Časy této části nepoužíváme k porovnání rychlosti.

- [FAX v3, W05 → W06](../../tools/gen2_perf_lab/results/20261229/fax/w06-profiles.json) zachoval postupně všech 11 příkazů, odpovědí a kořenů při 182 nových zápasech. Ve všech třech procesech souhlasilo také všech šest tabulek s původní W06. Celá historie k revizi 115 má 1 483 ověřených těl, 458 zápasů, 23 574 rally a po 46 690 událostech a přechodech výdrže. I celý uzavřený soubor měl pokaždé SHA-256 `25d59e52aa925220a2dcbce0a4cb26a8897caa43a54d1b231944b25fcae4fa46`.
- Ve `fast` (seed 0) jsme pozorovali 309 822 volání nativního zápisu. Ve `fast-verify` (337) proběhla kontrola všech 347 517 volání. Ve třetím procesu (7921) byly nativní zápis i nativní RNG vypnuté. V této konfiguraci zůstaly ve statistice serializace jen údaje pythonového [skládání slotů](../../src/beta_engine/experiment_gen2/slot_encoding.py), 14 složení a 364 vložení již ověřeného výsledku. To nejsou počty nových zápasů. Všude se pro sportovní aritmetiku v3 použila stejná záložní cesta (80 vstupů do kontextu).
- [Předchozí historie](../../tools/gen2_perf_lab/results/20261229/recovery/legacy-profiles.json) vycházejí ze zmrazených databází `c0adda32e6f395b9d2a374657316fba438ca16db`. Ověřili jsme obě délky kalendáře, 52 týdnů u `checkpoint.v1` a 61 u `logical-week.v2`, při rozehraném úvodu kariéry. Tyto testy nedokládají odehrání celých starších sezón. V každém ze tří profilů se shodovalo původní losování, stav zdrojové větve i obnovené dítě po dalším hraní. Replay bez kotvy ověřil 6, 10 a 14 kroků. Úmyslnou změnu uloženého kořene ovladač zachytil. Kontrolní soubory i testovací ovladač zůstaly beze změny.

### Jak kontroly zopakovat

Pro pokračování W05 → W06 začněte s uzavřenými soubory na pozicích 65 a 66 z [referenční simulace](GEN2_DEEP_LAB_20261229.md). Nastavte stejné přepínače pomocníků jako tam. Vlastní přepínače režimů zapisovače mezi procesy neděďte. U čistě pythonového výpočtu držíme stejný obal zlib, počet CPU a hranici paralelní komprese kvůli porovnání souborů.

```bash
set -eu
export PYTHONPATH=src:. BETA_ENGINE_MATCH_WORKERS=0
export SQUASH_GEN2_MAX_READERS=1 SQUASH_GEN2_SLOT_WORKERS=1
export SQUASH_GEN2_ARCHIVE_READERS=0 SQUASH_GEN2_MATCH_WORKERS=0
P=$(mktemp -d)
for item in fast-0 fast-verify-337 off-7921
do
  (
    export PYTHONHASHSEED="${item##*-}" SQUASH_GEN2_PROFILE="${item%-*}"
    if [ "$SQUASH_GEN2_PROFILE" = off ]
    then
      export SQUASH_GEN2_CPP_CANONICAL=off SQUASH_GEN2_NATIVE_MATCH_RNG=0 SQUASH_GEN2_THREADED_DEFLATE=1
    fi
    taskset -c 0,4 python -m tools.gen2_perf_lab.fax_window "$D/65/fax.sqlite" \
      --target 66 --keep "$P/$item" >"$P/$item.json"
    taskset -c 0,4 python -m tools.compare_gen2_saved \
      "$D/66/fax.sqlite" "$P/$item/fax.sqlite" --matches 458 >"$P/$item.check.json"
  )
done
python - "$P" <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
d = Path("tools/gen2_perf_lab/results/20261229/fax")
load = lambda f: json.loads(f.read_text())
expected = load(d / "receipts.json")["witnesses"][104:115]
seen = []
for k in ("fast-0", "fast-verify-337", "off-7921"):
    run = load(p / (k + ".json"))
    check = load(p / (k + ".check.json"))
    seen.append(run["output_sha256"])
    if run["witnesses"] != expected or check["files_sha256"] != [seen[-1]] * 2:
        raise ValueError(k)
if len(set(seen)) != 1:
    raise ValueError("Files differ")
PY
```

Na starších formátech používáme již existující kontroly [zmrazených vstupů](../../tests/experiment_gen2/test_gen2_legacy_saved_rng.py) a jejich [ovladač](../../tests/support/gen2_legacy_rng.py). Běžné spuštění pytestu záměrně čistí proměnné prostředí a nastavuje vlastní seed. Pro ověření ostatních režimů proto voláme stejný ovladač v samostatných procesech s určeným nastavením. Všechny pokusy probíhají na nových kopiích.

<details>
<summary>Dodatečné ověření historických formátů ve třech profilech</summary>

```bash
export PYTHONPATH=src:. BETA_ENGINE_MATCH_WORKERS=0
export SQUASH_GEN2_MAX_READERS=1 SQUASH_GEN2_SLOT_WORKERS=1
export SQUASH_GEN2_ARCHIVE_READERS=0 SQUASH_GEN2_MATCH_WORKERS=0
for item in fast-337 fast-verify-7921 off-0
do
  PYTHONHASHSEED="${item##*-}" SQUASH_GEN2_PROFILE="${item%-*}" taskset -c 1,3 python - <<'PY'
"""Additional compatibility check using the existing immutable pre-v3 controls."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from tests.experiment_gen2.test_gen2_legacy_saved_rng import (
    BASE,
    MODES,
    _compare,
    _fixture,
)

if not __debug__:
    raise RuntimeError("Enable assertions")


def fingerprint(data):
    raw = json.dumps(
        data, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()
    return hashlib.sha256(raw).hexdigest()


def check(mode):
    expected, raw = _fixture(mode)
    run, source = (expected["owner"][k] for k in ("run", "source"))

    def execute(phase, path):
        return json.loads(
            subprocess.check_output(
                [
                    sys.executable,
                    "-m",
                    "tests.support.gen2_legacy_rng",
                    phase,
                    str(path),
                    mode,
                    run,
                    source,
                ],
                timeout=120,
            )
        )

    with tempfile.TemporaryDirectory() as name:
        path = Path(name) / "generated.sqlite"
        path.write_bytes(raw)
        assert execute("corrupt", path) is None and path.read_bytes() == raw
        initial = execute("source", path)
        child = execute("child", path)
        _compare(initial["sport"], child, "restore")
        both = execute("verify", path)
        actual = {
            "draw": initial,
            "source": both[source],
            "restored_child": both["cup-child"],
        }
        checks = {}
        for stage, record in actual.items():
            _compare(expected[stage], record, stage)
            assert expected[stage] == record and record["audit"]["anchor"] == "not-used"
            checks[stage] = {
                "sha256": fingerprint(record),
                "steps": record["audit"]["steps"],
                "revisions": record["audit"]["revisions"],
            }
        return {"opening": expected["sqlite_sha256"], "checks": checks}


print(
    json.dumps(
        {
            "baseline": BASE,
            "hash_seed": os.environ["PYTHONHASHSEED"],
            "profile": os.environ["SQUASH_GEN2_PROFILE"],
            "verified": {mode: check(mode) for mode in MODES},
        },
        sort_keys=True,
    )
)
PY
done
```

</details>
