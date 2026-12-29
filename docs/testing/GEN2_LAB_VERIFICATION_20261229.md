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
