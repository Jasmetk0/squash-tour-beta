# [EXPERIMENT — DO NOT MERGE] Příkazy a data K‑27

[Výsledky, hranice porovnání a výklad sloupců](../EXPERIMENT_GEN2_K27_20261212.md)

## Rychlá kontrola uložených dat

Z kořene repozitáře na hlavě draftu stačí Python 3.11+ se standardní
knihovnou a zapnuté aserce. První příkaz prověří návaznost mezi
časovanými řadami, nezávislými kontrolami uložených výsledků, replayem,
maticí L5, opakováním Save a poslední zkouškou B/C. Druhý vypíše CSV
včetně všech vstupů do průměrů. Kontrola ověřuje konzistenci publikovaných
záznamů. Ke skutečnému opakování simulace slouží postup níže.

```bash
d=docs/diagnostics/experiment_gen2_k27
python "$d/check_evidence.py"
python "$d/report.py" "$d/bench256.jsonl.gz" "$d/bench1040.jsonl.gz"
```

`prepare.log` zachycuje přípravu obou hlavních vstupů.
`prepare-steps.jsonl.gz` zachovává 634 záznamů s časy a pamětí
i z malých scénářů. Přidává názvy `fixture` a `stage`, vynechává těla
`request` a `result` z HTTP přípravy. `small` je 32 hráčů W8 a `p32`
je W52. `initial` a `late` jsou úvodní dva týdny a 16 týdnů k profilování.
`B1` je první vývojová zkouška před zmrazením SHA B, sedm týdnů s reopen
po každém, dokončená bez chyby. Do A/B nevstupuje.

## Reprodukce se simulací

Použijte verze ze [zprávy](../EXPERIMENT_GEN2_K27_20261212.md),
aktivujte odpovídající prostředí a spusťte bloky postupně v jednom
Bashi z kořene draftu. Předpokládá se dostupná historie tří commitů
a čisté prostředí bez dřívějších `G2_*` nebo `BETA_ENGINE_*` proměnných.
Všechny pracovní SQLite soubory vznikají mimo repozitář. Při opakování
použijte nový adresář, aby zůstaly zachovány důkazy staršího pokusu.

```bash
set -euo pipefail
repo="$PWD"
diag="$PWD/docs/diagnostics/experiment_gen2_k27"
work=$(mktemp -d)
A="$work/A"
B="$work/B"
git worktree add --detach "$A" 02d8173b95afd7415e0ea51ad31add79e69d1a00
git worktree add --detach "$B" 751d6b126106bd23803a3c84d018922ee24b538e
export PYTHONHASHSEED=0 G2_INCR=1 G2_SHARE=1
export PYTHONPATH="$A/src:$A/scripts:$A"
cd "$A"
s=scripts/experiment_gen2_season.py
checkpoint_sqlite() {
  python -c 'import sqlite3, sys
db = sqlite3.connect(sys.argv[1])
assert db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0] == 0
db.close()' "$1"
}
```

### Malý scénář a profil

```bash
f="$work/short"
mkdir "$f"
export G2_L5=1
python "$s" ref-build "$f/ref.db" --log "$f/ref.jsonl" --width 8 --seasons 3 --weeks 0 --population 32
python "$s" l2-replay "$f/ref.db" "$f/orig.l2" --log "$f/import.jsonl" --start-seq 1000 --compress
python "$s" l5-migrate "$f/orig.l2" "$f/base.l5"
checkpoint_sqlite "$f/base.l5"
cp "$f/base.l5" "$f/test.l5"
G2_SPORT=1 python "$s" l2-drive "$f/test.l5" --log "$f/initial.jsonl" --weeks 2 --reopen-every 1
cp "$f/base.l5" "$f/late.l5"
python "$s" l2-drive "$f/late.l5" --log "$f/late.jsonl" --weeks 16
checkpoint_sqlite "$f/late.l5"
for name in base late; do
  python "$B/scripts/experiment_gen2_k27_profile.py" "$f/$name.l5"
done
check="$B/scripts/experiment_gen2_k27_check.py"
for mode in A B; do
  tree="$A"
  export G2_K27=0
  if [ "$mode" = B ]; then
    tree="$B"
    export G2_K27=1
  fi
  export PYTHONPATH="$tree/src:$tree/scripts:$tree"
  cp "$f/base.l5" "$f/$mode.l5"
  python "$check" trace "$f/$mode.l5" --weeks 4 > "$f/$mode.jsonl"
  python "$check" trace "$f/$mode.l5" --weeks 3 --branches --audit >> "$f/$mode.jsonl"
done
python "$check" compare "$f/A.jsonl" "$f/B.jsonl"
```

### Společné vstupy

```bash
unset G2_L5 G2_K27
export PYTHONPATH="$A/src:$A/scripts:$A"
cd "$A"
for p in 256 1040; do
  f="$work/p$p"
  mkdir "$f"
  n=8
  if [ "$p" = 1040 ]; then n=16; fi
  time python "$s" ref-build "$f/ref.db" --log "$f/ref.jsonl" \
    --width 52 --seasons 2 --weeks 1 --population "$p" --editions 2
  checkpoint_sqlite "$f/ref.db"
  time python "$s" l2-replay "$f/ref.db" "$f/orig.l2" --log "$f/import.jsonl" --start-seq 1000 --compress
  cp "$f/orig.l2" "$f/prefix.l2"
  time G2_EVICT=1 G2_EVICT_TEXT=1 PYTHONMALLOC=malloc python "$s" l2-drive "$f/prefix.l2" \
    --log "$f/prefix.jsonl" --weeks 6 --editions "$n" --size 8 --trim
  checkpoint_sqlite "$f/prefix.l2"
  time G2_L5=1 python "$s" l5-migrate "$f/prefix.l2" "$f/base.l5"
  checkpoint_sqlite "$f/base.l5"
  sha256sum "$f"/{ref.db,orig.l2,prefix.l2,base.l5}
done
```

### Sekvenční měření

```bash
cd "$B"
export PYTHONPATH="$B/src:$B/scripts:$B"
bench=scripts/experiment_gen2_k27_bench.py
python "$bench" run "$A" "$work/short/base.l5" "$work/pilot" \
  --order AB --population 32 --weeks 3 --block 2 --editions 2 --size 4 | tee "$work/pilot.log"
python "$bench" run "$A" "$work/p256/base.l5" "$work/bench256" \
  --order ABBA --population 256 --weeks 52 --block 13 --editions 8 --size 8 | tee "$work/bench256.log"
python "$bench" run "$A" "$work/p1040/base.l5" "$work/bench1040" \
  --order ABBA --population 1040 --weeks 47 --block 8 --editions 16 --size 8 | tee "$work/bench1040.log"
```

Každý soubor `TRIAL-OFFSET.jsonl` je výstup jednoho procesu. V uložených
surových datech se tyto záznamy vkládají mezi `start` a `process`
z odpovídajícího logu. Přidána jsou pouze pole `trial` a `offset`,
u neúspěšného pilotu také záznamy chyb. Časové hodnoty jsou v sekundách.

### Ověření uložených běhů bez opětovné simulace

Proměnná `diag` z inicializace ukazuje na tento adresář v hlavě draftu. Kontrolní skripty z tohoto adresáře používají
kód enginu z explicitního `PYTHONPATH`. Vstupy nejprve uzavřete, ověřte
nepřítomnost WAL a pracujte se samostatnými kopiemi.

```bash
export G2_L5=1 G2_SHARE=1 G2_INCR=1
python "$diag/report.py" "$diag/bench256.jsonl.gz" "$diag/bench1040.jsonl.gz"
for p in 256 1040; do
  d="$work/review/$p"
  mkdir -p "$d"
  for trial in 1A 2B; do
    tree="$A"
    export G2_K27=0
    if [ "$trial" = 2B ]; then
      tree="$B"
      export G2_K27=1
    fi
    export PYTHONPATH="$tree/src:$tree/scripts:$tree:$B/scripts"
    cd "$tree"
    test ! -e "$work/bench$p/$trial.sqlite-wal"
    cp "$work/bench$p/$trial.sqlite" "$d/$trial.sqlite"
    python "$diag/review.py" "$d/$trial.sqlite" "$d/$trial.headers" > "$d/$trial.jsonl"
  done
  cmp "$d/1A.headers" "$d/2B.headers"
  sha256sum "$d"/*.headers
  python - "$d" <<'PY'
import json, pathlib, sys
d = pathlib.Path(sys.argv[1])
a, b = (json.loads((d / (trial + ".jsonl")).read_text()) for trial in ("1A", "2B"))
for key in ("logical_headers", "steps", "revisions", "history"):
    assert a[key] == b[key], key
PY
done
```

### Úplné přehrání 1 040 / 2B

```bash
cd "$B"
export PYTHONPATH="$B/src:$B/scripts:$B" G2_K27=1
G2_PARALLEL=4 G2_PARALLEL_TRANSFER=json python "$diag/audit_large.py" "$work/review/1040/2B.sqlite"
```

### Kontrola opravy C

`C` je oprava opakovaného zápisu po rollbacku v opt-in režimu. Žádný
z dlouhých časovaných běhů A/B se během experimentu na C nepřepínal.

```bash
C="$work/C"
git worktree add --detach "$C" 7df9b3e8a14a587eac36126d11161f1fecb26ab6
cd "$C"
export PYTHONPATH="$C/src:$C/scripts:$C"
export G2_L5=1 G2_SHARE=1 G2_INCR=1 G2_K27=1
f="$work/short"
cp "$f/base.l5" "$f/C.l5"
python "$check" trace "$f/C.l5" --weeks 4 > "$f/C.jsonl"
cp "$f/C.l5" "$f/C.before.l5"
python "$check" trace "$f/C.l5" --weeks 3 --branches --audit >> "$f/C.jsonl"
python "$check" compare "$f/A.jsonl" "$f/C.jsonl"
unset G2_K27
cp "$f/base.l5" "$f/off.l5"
python "$check" trace "$f/off.l5" --weeks 4 > "$f/off.jsonl"
python "$check" trace "$f/off.l5" --weeks 3 --branches --audit >> "$f/off.jsonl"
python "$check" compare "$f/A.jsonl" "$f/off.jsonl"
cmp "$f/A.l5" "$f/off.l5"
cmp "$f/B.l5" "$f/C.l5"
(cd "$f" && sha256sum {A,off,B,C}.jsonl {A,off,B,C}.l5)
export G2_K27=1
```

Pro reprodukci poruchy na A, B i C použijte samostatné kopie
`$work/short/test.l5` a stejné příznaky jako ve srovnání krátkých stop.
Následující blok je určený pro jednu kopii, režim určuje `PYTHONPATH`
a `G2_K27`. Pro kontrolu čistého zápisu vynechte vynucení poruchy,
pro kontrolu zotavení před opakováním zavřete runtime a otevřete jej
znovu. [Záznamy všech variant](rollback.jsonl) uvádějí také počty řádků
a počet referencí na starší stavy po přechodu.

```python
import io
import os
from pathlib import Path
from types import SimpleNamespace
from experiment_gen2_season import _Driver
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from beta_engine.experiment_gen2.l5audit import replay_audit

driver = _Driver(SimpleNamespace(store=Path("copy.l5"), size=4, editions=2), io.StringIO())
rt = driver.rt
week = rt.cp.week.model_dump(mode="json")
driver.enter_due_editions(week)
driver.play_slots(week)
driver.confirm_results()
driver.create_editions(week)
assert not rt.transition_blockers(season=False)
driver.step("transition", "qa-late-opt-in")
os.environ["G2_FAULT"] = "save_after_entries"
try:
    rt.save("transient")
    raise AssertionError("fault did not fire")
except RuntimeError as exc:
    assert "g2 fault injection" in str(exc)
finally:
    del os.environ["G2_FAULT"]
rt.save("qa-resumed")
rt.close()
driver.store.close()

from beta_engine.experiment_gen2.l5store import L5Store
db = L5Store("copy.l5")
reopened = L5Runtime.open(db, "run", "branch")
reopened.close()
print(replay_audit(db, "run", "branch"))
db.close()
```

### Delší kontrola změny stránky

Použijte stejnou přípravu jako pro krátký scénář, s `--width 52`
a třemi sezonami. Obě varianty hrají nad kopií jediného souboru.
Ponechte výchozích 64 segmentů na stránku.

```bash
cd "$A"
export PYTHONPATH="$A/src:$A/scripts:$A" G2_K27=0
f="$work/long"
mkdir "$f"
python "$s" ref-build "$f/ref.db" --log "$f/ref.jsonl" --width 52 --seasons 3 --weeks 0 --population 32
python "$s" l2-replay "$f/ref.db" "$f/orig.l2" --log "$f/import.jsonl" --start-seq 1000 --compress
python "$s" l5-migrate "$f/orig.l2" "$f/base.l5"
checkpoint_sqlite "$f/base.l5"
for mode in A C; do
  tree="$A"
  export G2_K27=0
  if [ "$mode" = C ]; then
    tree="$C"
    export G2_K27=1
  fi
  cd "$tree"
  export PYTHONPATH="$tree/src:$tree/scripts:$tree"
  cp "$f/base.l5" "$f/$mode.l5"
  python "$check" trace "$f/$mode.l5" --weeks 60 > "$f/$mode.jsonl"
  cp "$f/$mode.l5" "$f/$mode.before.l5"
  python "$check" trace "$f/$mode.l5" --weeks 5 >> "$f/$mode.jsonl"
  cp "$f/$mode.l5" "$f/$mode.page.l5"
  python "$check" trace "$f/$mode.l5" --weeks 4 --audit >> "$f/$mode.jsonl"
done
python "$check" compare "$f/A.jsonl" "$f/C.jsonl"
python - "$f/C.before.l5" "$f/C.page.l5" "$f/C.l5" <<'PY'
import sys
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

for n, path in zip((60, 65, 69), sys.argv[1:], strict=True):
    db = L5Store(path)
    rt = L5Runtime.open(db, "run", "branch")
    for k in ("lifecycle.states", "health.states"):
        seq = rt.closed[k]
        lengths = [len(db.get_json(d)["segments"]) for d in seq.pages]
        assert lengths == [64] * (n // 64) and len(seq.tail) == n % 64
        assert seq.base == n + 3 and len(seq.segments(db)) == n
        print(rt.head_id, rt.cp_fp, k, seq.base, lengths, len(seq.tail))
    rt.close()
    db.close()
PY
```

### Matice poruch L5

```bash
cd "$C"
unset G2_INCR G2_SHARE G2_L5
G2_K27=1 G2_CHECK_VERBOSE=1 python scripts/experiment_gen2_l5_check.py "$work/short/C.before.l5" \
  --work "$work/matrix" > "$work/matrix.jsonl" 2> "$work/matrix.err"
tail -1 "$work/matrix.jsonl"
```

### Dodatečná kontrola nákladu opravy Save

Zmrazený vstup je zavřená koncová kopie `2B.sqlite` z dlouhého běhu.
B a C pracují s K‑27 již aktivním, každý proces otevírá samostatnou kopii.
Skript používá nezměněný měřicí kód z B. Spouštějte po dokončení ostatních
pokusů na stroji v jediném pořadí B/C/C/B.

```bash
p=1040
PYTHONPATH="$B/scripts" python "$diag/save_trial.py" "$B" "$C" \
  "$work/bench$p/2B.sqlite" "$work/after$p" --population "$p" > "$work/after-$p.jsonl"
```

K porovnání bajtů a úplnému načtení historie 2C po skončení měření
použijte stejný kontrolní skript jako u dvojice 1A a 2B.

```bash
(cd "$work/after$p" && sha256sum 1B.sqlite 2C.sqlite 3C.sqlite 4B.sqlite)
mkdir "$work/review-after-$p"
test ! -e "$work/after$p/2C.sqlite-wal"
cp "$work/after$p/2C.sqlite" "$work/review-after-$p/2C.sqlite"
cd "$C"
export PYTHONPATH="$C/src:$C/scripts:$C" G2_K27=1 G2_L5=1 G2_INCR=1 G2_SHARE=1
python "$diag/review.py" "$work/review-after-$p/2C.sqlite" \
  "$work/review-after-$p/2C.headers" > "$work/review-after-$p/2C.jsonl"
python - "$work/review/$p/2B.headers" "$work/review-after-$p/2C.headers" <<'PY'
import sys
from pathlib import Path
old, new = (Path(x).read_bytes() for x in sys.argv[1:])
assert new.startswith(old) and len(new) > len(old)
PY
```


### Testy a lint

Poslední testy jsou na hlavě draftu. Kód v `src` a `scripts` se proti C
nezměnil. Přibyly testy stránek, přepočteného souhrnu a opuštěné
historie ze stavu před Restore.

```bash
cd "$repo"
unset G2_K27 G2_L5 G2_SHARE G2_INCR
export PYTHONPATH="$repo/src:$repo/scripts:$repo"
GITHUB_EVENT_NAME=k27_acceptance python -m pytest tests/experiment_gen2 --durations=5
ruff check src/beta_engine/experiment_gen2/{k27,l5audit,runtime_l5}.py \
  scripts/experiment_gen2_k27_*.py tests/experiment_gen2/test_g2_k27.py "$diag"/*.py
```
