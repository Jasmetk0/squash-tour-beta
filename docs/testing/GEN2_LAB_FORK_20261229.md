# FAX · odkud se větví kariéra

Čas pro vytvoření větve záleží především na tom, **kterou uloženou revizi hráč vybral**. Samotné založení ukazatele na otevřené hlavě neprověřuje starší sportovní stav. Volba staršího zápisu ve spravované kariéře vyžaduje ověření stavu vybrané revize a u těchto dat také audit historie K-27. Při přímém Forku zůstává stav rodiče zachován. Celý Replay při této operaci neběží.

Rozlišujeme tři různé operace.

- `--managed-fork` používá skutečné [review a execute](../../src/beta_engine/api/gen2_managed_fork.py) nad čerstvě otevřenou kariérou. Založí odvozenou větev, ponechá viditelnou původní historii a vyzkouší druhé potvrzení stejného příkazu. Níže měříme výkon této knihovní cesty. Spuštění webového serveru, HTTP a práci rozhraní nepřičítáme.
- `--fork` ve [srovnání obnovy okna](GEN2_RESTORE_WINDOW_20261229.md) nejprve provede Restore, znovu otevře rodiče a založí potomka na **nové** hlavě. Obnovená větev sama získá novou revizi. Teprve poté následuje krátký Fork.
- [Přenos více větví](GEN2_LAB_IMPORT_20261229.md) navíc zahrnuje zabalení, přijetí a další ověření obou větví. Patří k jiné uživatelské operaci.

## Přímý Fork včetně kontroly vybrané revize

[Časy, počty čtení, otisky, vnořené intervaly a RSS](../../tools/gen2_perf_lab/results/20261229/recovery/managed-fork.json) pocházejí ze samostatných procesů. Pro každou pozici proběhlo jedno měření. Základní konfigurace je Linux, profil `fast`, CPU 0 a 4, stejný nativní zapisovač, pomocné procesy vypnuté. Všechny časy v další tabulce jsou v sekundách. Počáteční otevření Adminu a první projekce již skončily.

| Zdroj a cíl | Náhled | Potvrzení wall | Potvrzení CPU | Z toho předek, wall | Z toho zápis, wall | Opakování | Otevření dítěte wall | Otevření CPU | Dosavadní špička RSS procesu po potvrzení / po otevření, MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| W05 → hlava | 0,0041 | 0,013 | 0,011 | — | 0,0029 | 0,0058 | 1,304 | 1,304 | 307,3 / 322,0 |
| W05 → rev. 95 | 0,0031 | 13,480 | 13,979 | 13,252 | 0,0044 | 0,0036 | 9,132 | 9,483 | 697,6 / 780,0 |
| W61 → W55 | 0,0210 | 9,139 | 9,080 | 9,082 | 0,0042 | 0,0186 | 2,951 | 2,961 | 1 262,6 / 1 262,6 |
| W18 → W13 | 0,0087 | 44,740 | 46,270 | 43,723 | 0,0028 | 0,0093 | 48,302 | 49,639 | 3 272,9 / 3 272,9 |

Náhled vybere cíl a vytvoří otisk. Potvrzení zahrnuje zjištění předchozího výsledku, opakování kontroly náhledu, průchod ověřenou linií, případné sémantické ověření předka a zápis. Vnořené měření zápisu zahrnuje vstup pod zámek, kontrolu zdroje, zápis, ověření souboru a dokončení transakce. Délku čekání na zámek ani samotný `fsync` z něj neodvodíme. Při měření vnitřních intervalů se vnější časovač nezastavuje. **Opakování** je nové zavolání `execute` se stejným požadavkem. Po uzavření aplikace se v tomtéž procesu otevře dítě na novém spojení.

Z W05 trvalo potvrzení na hlavě 12,6 ms. Po výběru starší revize stejné databáze se čeká v řádu sekund. Podíl ověření předka uvnitř potvrzení činil u W05 98,3 %, u W61 99,4 % a u W18 97,7 %. Větší vzdálenost v počtu revizí sama o sobě neurčuje čas. Například přechod o 14 kroků z W61 do W55 byl rychlejší než přechod o devět z W05.

RSS je maximum procesu od počátku po danou fázi. U W61 bylo dosaženo při dřívějším otevření samotného zdroje. Není z něj možné odvodit samostatný přírůstek spotřeby pro založení větve. Náklady jedné operace rovněž nelze odečítat od dříve zveřejněného času Restore. Výchozí práce a stav načtených objektů se liší.

Každá operace přidala jen jednu revizi a jeden ukazatel, žádné další tělo. Druhé potvrzení vrátilo totožný doklad a součet změněných řádků na připojení nevzrostl. V oddělené kontrole se porovnává úplné pořadí kořenů předka s [nezávisle přečtenými 629 příkazy](../../tools/gen2_perf_lab/results/20261229/fax/receipts.json). Hlavy rodiče i dítěte jsou různé. Otisky checkpointu, turné, pořadí žebříčku, souhrnu a dat o zápasech odpovídají kontrolnímu stavu v cílové revizi. Pro W13 se týden, kořen a žebříček navíc shodují s mezivýsledkem, ze kterého byla vygenerována W18. W55 porovnáváme se samostatným pokračováním od W45. Pokus používá výhradně soukromé kopie uzavřených laboratorních kariér.

V [odděleném pokusu Restore a potom Fork z W18](../../tools/gen2_perf_lab/results/20261229/recovery/branch-w18.json) se před druhým otevřením v témže procesu udrželo RSS 2 259,5 MiB. Dosavadní maximum při druhém otevření vystoupilo na 3 947,5 MiB a při Restore na 5 096,6 MiB (4,98 GiB). Samotný Restore trval 61,06 s, včetně 3,57 ms na zápis. V nových interpretech mělo otevření obnoveného rodiče maximum 1 441,9 MiB a otevření dítěte 1 445,9 MiB podle Linux `VmHWM`. Na obou zaznamenalo `ru_maxrss` po vytvoření procesu z původního programu stejných 5 218 936 KiB. Toto zděděné číslo by spotřebu samostatně spuštěných čteček nadhodnotilo. Shoda výsledku s přímým Forkem platí pro sportovní stav cíle. Ukazatele a historie větvení se podle operace liší.

### Kontrola životnosti čteček

Časy v tabulce patří k verzi `e8a820c36` a nastavení `PYTHONHASHSEED=0`. Ve druhém průchodu na `9887798b2` s hodnotou 337 se navíc při vstupu do čtečky kontrolovala přesná dvojice ID a kořene vybraného předka a zaznamenávalo se nastavení zevnitř procesu. Část dat `observed` obsahuje tyto čtyři průchody s pozorováním životnosti. Shodují se všechny hlavy, otisky, doklady, žebříčky i čítače příslušných intervalů. Na hostiteli při druhém průchodu probíhaly další diagnostické úlohy. Z časů obou skupin neodvozujeme zrychlení.

Slabé odkazy sledují runtime, úložiště, checkpoint, stav turné a obě krajní události okna. Při Forku z předka používá dočasná čtečka stejné připojení jako hlavní runtime. Při zavírání hlavního runtime už žádný ze sledovaných objektů dočasné čtečky kromě sdíleného úložiště nežil. **Po ukončení celého měření a samostatném `gc.collect()` však u všech čtyř případů zůstaly živé všechny sledované objekty čtečky původního Adminu.** Z objektů čtečky dítěte po tomto GC nezůstal žádný. Při jediném prvku okna pozorují obě krajní pozice tentýž objekt.

Po W18 → W13 samotný dodatečný průchod GC trval 21,91 s. RSS procesu před ním bylo 3 222 MiB a poté 3 100 MiB. Příčinu dále odděluje pokus s opakovaným otevíráním Adminu. Vynucený GC za koncem měření slouží pouze k rozlišení dosažitelných objektů od dosud nesebraných cyklů. Tento průchod není součástí výše uvedených časů operací.

<details>
<summary>Reprodukce pozorování po návratu z nástroje</summary>

Příklad používá W18 a cíl W13. Pro zbývající kombinace použijte stejnou databázi a vzdálenost jako v následující smyčce. Použijte runtime z `9887798b2`, stejný nativní modul, dva procesory a stejné proměnné prostředí jako níže s výjimkou `PYTHONHASHSEED`.

```bash
PYTHONHASHSEED=337 taskset -c 0,4 python - "$D/w18/fax.sqlite" 62 <<'PY'
"""Second, observed managed-Fork run. Force one collection only after the normal worker has returned."""
import gc
import json
import sys
import weakref
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tools import bench_gen2_recovery as probe
from tools.gen2_portable_cold_probe import sample

if not __debug__:
    raise RuntimeError("Enable assertions")
probe.bench.configure_benchmark_runtime()
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

start = sample()
closed, refs, points, collections = [], [], [], []
names = ["runtime", "store", "checkpoint", "state", "first", "last"]
original = L5Runtime.close


def now():
    return [x - y for x, y in zip(sample(), start, strict=True)]


def note(stage):
    points.append({
        "stage": stage,
        "ns": now(),
        "rss_kib": probe._rss(),
        "frozen": gc.get_freeze_count(),
        "alive": [[bool(ref and ref() is not None) for ref in row] for row in refs],
    })


def watched(rt):
    window = rt.cp.events
    objects = (
        rt, rt.store, rt.cp, rt.state,
        window[0] if window else None,
        window[-1] if window else None,
    )
    refs.append([weakref.ref(obj) if obj is not None else None for obj in objects])
    closed.append({
        "head": rt.head_id,
        "pointer": rt.pointer_id,
        "events": len(window),
        "borrowed": rt.borrows_heap,
    })
    del window, objects
    note("closing")
    result = original(rt)
    note("closed")
    return result


def callback(event, info):
    if info["generation"] != 2:
        return
    if event == "start":
        collections.append({"start": now()})
    else:
        collections[-1].update(
            end=now(), collected=info["collected"], uncollectable=info["uncollectable"]
        )


opts = SimpleNamespace(
    source=Path(sys.argv[1]), age=int(sys.argv[2]),
    keep=None, managed_fork=True, mode="time", replay=False,
)
assert gc.isenabled()
note("begin")
gc.callbacks.append(callback)
try:
    with patch.object(L5Runtime, "close", watched):
        result = probe._worker(opts)
    note("worker_return")
    n = gc.collect()
    note("after_explicit_collection")
finally:
    gc.callbacks.remove(callback)
assert collections[-1]["collected"] == n
assert all(row["uncollectable"] == 0 for row in collections)
assert len(refs) >= 2 and len(refs) == len(closed)
result["lifecycle"] = dict(
    close=closed, weak_fields=names, observations=points, gen2=collections,
    clock_columns=["wall_ns", "cpu_ns"], explicit_after_return=n,
)
print(json.dumps(result, sort_keys=True))
PY
```

</details>

### Příkazy

Použijte [prostředí a výstupy referenční simulace](GEN2_DEEP_LAB_20261229.md). `D` obsahuje uzavřené databáze v podadresářích `65`, `121` a `w18`. Poslední vzniká pokračováním W13 na pozici 78 přes `fax_window --keep` podle stejné zprávy. Ověřte si volnou paměť a držte stejné nastavení všech běhů.

```bash
export PYTHONPATH=src:. PYTHONHASHSEED=0 SQUASH_GEN2_PROFILE=fast
export BETA_ENGINE_MATCH_WORKERS=0 SQUASH_GEN2_MATCH_WORKERS=0
export SQUASH_GEN2_ARCHIVE_READERS=0 SQUASH_GEN2_MAX_READERS=1 SQUASH_GEN2_SLOT_WORKERS=1
R=$(mktemp -d)
for pair in 65-0 65-9 121-14 w18-62
do
  taskset -c 0,4 python -m tools.bench_gen2_recovery "$D/${pair%-*}/fax.sqlite" \
    --managed-fork --age "${pair#*-}" > "$R/fork-$pair.json"
done
```

[Časovače a kontroly](../../tools/gen2_perf_lab/fork_review.py) mají [vlastní testy](../../tests/experiment_gen2/test_perf_lab_managed_fork.py) nad oběma staršími verzemi uložené historie. Prověřují i chybějící ověření předka, přerušení zápisu, odlišnou linii, změnu hlavy či otisku a neplatné kombinace přepínačů. Spouštějte bez proměnných profilu.

```bash
PYTHONPATH=src:. python -m pytest -q tests/experiment_gen2/test_perf_lab_{managed_fork,recovery}.py
```

## Opakované založení větve na téže hlavě

V [původním měření po Restore](GEN2_RESTORE_WINDOW_20261229.md) byl ve dvou samostatných řadách medián prostého Forku v B vyšší přibližně o 0,6 ms. Ověřili jsme proto zvlášť první zápis a dalších 64 založení z téže otevřené hlavy. **Statistickou jednotkou zůstává proces.** Zápisy uvnitř jedné databáze jsou závislé. U každého procesu bereme medián a samostatně 95. percentil dalších 64 časů (61. nejnižší hodnota). Ve sloupcích A, B je vždy medián čtyř těchto hodnot. Změna vychází z poměru mediánů. U součtů měříme jen 64 volání bez kontrol mezi nimi.

[Záznamy po nanosekundách a přesné otisky zdrojů](../../tools/gen2_perf_lab/results/20261229/recovery/sibling-forks.json) obsahují pořadí A B B A B A A B. A je strom `b5119e4af`, B je `66f15841f`. Časovač je v obou případech z `e8a820c36`. Všechna měření používají WAL se synchronizací FULL. Čas zahrnuje režii odečtu časovačů.

| Interval v ms, jinak než u CPU je uveden wall | A | B | Změna | Nižší B |
|---|---:|---:|---:|---:|
| První Fork | 4,573 | 4,182 | −8,6 % | 2/4 |
| První Fork, CPU | 2,030 | 1,772 | −12,7 % | 3/4 |
| Další, medián | 0,897 | 0,688 | −23,3 % | 1/4 |
| Z toho po vstup pod zámek a kontrolu | 0,094 | 0,095 | +1,1 % | 1/4 |
| Vlastní publikace v transakci | 0,065 | 0,059 | −8,4 % | 1/4 |
| Ověření souboru, COMMIT a návrat | 0,682 | 0,513 | −24,7 % | 1/4 |
| Další, medián CPU | 0,327 | 0,282 | −13,6 % | 1/4 |
| Další, p95 | 1,847 | 1,816 | −1,7 % | 2/4 |
| Součet 64 volání | 62,593 | 53,700 | −14,2 % | 1/4 |
| Součet 64 volání, CPU | 25,183 | 19,553 | −22,4 % | 2/4 |

**Vliv změny při Restore na následný Fork jsme neprokázali.** Otisk samotné metody Fork i správy transakce je stejný. Směr u prvního volání se při opakování změnil. U dalších 64 volání sice vychází poměr mediánů časů příznivě o 23,3 %, avšak v jednotlivých dvojicích to je −46,6 %, +23,7 %, +18,6 % a +144,6 %. Rychlejší B tedy vyšlo pouze jednou. V poslední dvojici trvalo 64 volání 425 a 479 ms, zatímco v předchozích šesti procesech činil součet 33 až 82 ms. Všechna měření byla ponechána. V části série zároveň běžely krátké kontroly na jiném CPU hostitele. Změnu času nelze přisoudit jediné příčině.

Medián trvání části po posledním přístupu k hlavičce je větší než u přípravy či vlastního zápisu v transakci. Tento interval zahrnuje i ověření souboru, COMMIT a návrat. Časovač neodděluje samotné čekání na disk. Vstupní úsek obsahuje přípravu požadavku, rezervaci zápisu a opětovné ověření rodiče. Mediány částí se nemusejí sečíst na hodnotu za celé volání.

Každý proces založil 65 různých hlav. Každá zdědila celou linii 106 revizí, stejné komponenty a otisky. Původních 1 416 těl zůstalo beze změny počtu. Nevznikl žádný koncept. `integrity_check` skončil výsledkem `ok`. Všech 65 odpovědí dává ve všech procesech tentýž společný otisk. Kontrola každé odvozené linie probíhá po skončení měření. Úplné sémantické otevření se provádí jen u prvního potomka.

V prvním orientačním běhu přibyl mezi pátým a šestým procesem do nadřazeného nástroje volitelný režim pro spravovaný Fork. Při tomto pokusu byl vypnutý. Obsah časovaných metod i jejich volání zůstal shodný. Přesto jsme zopakovali celou osmici s pevnou verzí nástroje. Obě řady jsou v datech odděleně. V první řadě v části `pilot` byl první Fork 2,942 → 3,161 ms, medián dalších 0,541 → 0,628 ms a součet dalších 64 intervalů 53,34 → 45,87 ms.

<details>
<summary>Reprodukce samostatné sondy W05</summary>

Nastavte `T` na pracovní strom měřeného enginu se stejným sestaveným nativním modulem. Spouštějte z kořene laboratoře se stejnými přepínači jako výše. Následující skript doplňuje do existujícího nástroje pozorování publikační metody a vrací původnímu měření první odpověď.

```bash
export PYTHONPATH="$T/src:." PYTHONHASHSEED=0
taskset -c 0,4 python - "$D/65/fax.sqlite" <<'PY'
"""One timed primary Fork plus a separate series of 64 siblings. Generated W05 only."""

import hashlib
import inspect
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tools import bench_gen2_recovery as runner
from tools.gen2_portable_cold_probe import sample

if not __debug__:
    raise RuntimeError("Enable assertions")
runner.bench.configure_benchmark_runtime()
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

fork = L5Runtime.fork
samples, receipts = [], []


def measured(rt, pointer, revision):
    assert pointer == "perf-child" and revision == "perf-fork-head" and not samples
    store, tx = rt.store, rt._clean_branch_write
    db = store.db
    names = [(pointer, revision)] + [
        (f"sibling-{i:03d}", f"fork-{i:03d}") for i in range(64)
    ]
    rows = db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()
    pending = store.counters.as_dict()
    starts = db.total_changes
    assert rows[0] > 0
    assert not db.in_transaction
    modes = [
        db.execute("PRAGMA " + field).fetchone()[0]
        for field in ("journal_mode", "synchronous")
    ]
    active = []

    @contextmanager
    def transaction(**options):
        with tx(**options):
            active.append(sample())
            yield
            active.append(sample())

    with patch.object(rt, "_clean_branch_write", transaction):
        for name, rid in names:
            active.clear()
            before = sample()
            receipt = fork(rt, name, rid)
            end = sample()
            assert not db.in_transaction
            assert receipt["revision_id"] == rid and receipt["pointer"] == name
            assert len(active) == 2
            left, right = active
            values = []
            for i in (0, 1):
                times = before[i], left[i], right[i], end[i]
                assert sorted(times) == list(times)
                values.extend(
                    (
                        end[i] - before[i],
                        left[i] - before[i],
                        right[i] - left[i],
                        end[i] - right[i],
                    )
                )
            samples.append(values)
            receipts.append(receipt)
    assert db.total_changes - starts == len(names) * 2
    assert (
        store.counters.headers_read - pending.get("headers_read", 0) == len(names) * 2
    )
    assert store.counters.blobs_written == pending.get("blobs_written", 0)
    assert db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == rows
    assert db.execute("SELECT COUNT(*) FROM l5_branches").fetchone() == (
        1 + len(names),
    )
    assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
    source = rt.head_id, rt.head_root
    lineage = store.authenticated_lineage(
        rt.run_id, rt.pointer_id, expected_head=source
    )
    for (name, rid), receipt in zip(names, receipts, strict=True):
        head = rid, receipt["root"]
        assert tuple(store.branch_head(rt.run_id, name)) == head
        path = store.authenticated_lineage(rt.run_id, name, expected_head=head)
        assert tuple(path[0][:2]) == head and path[1:] == lineage
        record = path[0][2]
        assert (
            record["kind"] == "g2_ledger_fork"
            and record["branch_id"] == name
            and not record["steps"]
        )
        for field in (
            "components",
            "checkpoint_fingerprint",
            "tour_fingerprint",
            "summary",
        ):
            assert record[field] == rt.header[field]
    assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    detail.update(journal=modes, source=source, bodies=rows[0], lineage=len(lineage))
    return receipts[0]


def sha(fn):
    return hashlib.sha256(inspect.getsource(fn).encode()).hexdigest()


detail = {"fork": sha(fork), "transaction": sha(L5Runtime._clean_branch_write)}
params = SimpleNamespace(
    source=Path(sys.argv[1]),
    age=9,
    mode="time",
    replay=False,
    keep=None,
    open_only=False,
    fork=True,
    restore_phases=True,
)
with patch.object(L5Runtime, "fork", measured):
    report = runner._worker(params)
assert len(samples) == len(receipts) == len({row["root"] for row in receipts}) == 65
print(
    json.dumps(
        {
            "checks": detail,
            "identity": report["identity"],
            "writer_context": report["writer_context"],
            "affinity": sorted(os.sched_getaffinity(0)),
            "hash_seed": os.environ["PYTHONHASHSEED"],
            "siblings": runner.bench.canonical_hash(receipts),
            "checkpoint_counters": report["samples"]["adopt_checkpoint"]["counters"],
            "columns": [
                part + "_" + metric + "_ns"
                for metric in ("wall", "cpu")
                for part in ("total", "prepare", "body", "finish")
            ],
            "observations": samples,
        },
        sort_keys=True,
    )
)
PY
```

</details>
