# Gen II · čas a paměť všech procesů · 29. 12. 2026

**Interní diagnostika.** Při běžném otevření W61 volí `fast` na tomto počítači tři pomocné čtenáře. Viditelná špička jednoho procesu klesne, ale celá úloha zabere více než dvojnásobek paměti. Při kapacitním plánování pro osmigigabajtový počítač je rozhodující celá úloha. Údaje z Linuxu nepředpovídají výsledek na Windows.

[Osm měření včetně časů, špiček, rozsahu vzorkování a kontrol identity](../../tools/gen2_perf_lab/results/20261229/fax/workers.json) · [vytvoření vstupů a sestavení](GEN2_DEEP_LAB_20261229.md)

| Operace | Wall fáze s | Wall úlohy s | CPU úlohy s | Nejvyšší jednotlivé RSS MiB | Max. součet RSS MiB | Max. součet PSS MiB |
|---|---:|---:|---:|---:|---:|---:|
| Admin W61 | 72,27 → 28,80 | 82,42 → 40,90 | 86,24 → 99,15 | 1 251 → 809 | 1 247 → 2 782 | 1 244 → 2 741 |
| 7 slotů W05 při postupu na W06 | 19,96 → 10,25 | 35,66 → 23,84 | 36,99 → 48,11 | 618 → 594 | 580 → 1 094 | 578 → 1 042 |

Vlevo je `fast` bez pomocných procesů, vpravo výchozí `fast` na CPU 0,1,2,3 při kvótě čtyř CPU. V obou případech zůstává povoleno více vláken pro kompresi. Mediány z ABBA bez jiného běžícího benchmarku. Dva průchody každou variantou jsou provozní sonda. Změnu výchozího nastavení nenavrhujeme.

- **Admin** měří vnitřní první otevření v novém procesu. Celá úloha zahrnuje i start, kopii, kontrolu identity, další inspekci a ukončení. Bez vynucení studené stránkové cache. Všechny čtyři identity se shodují včetně pořadí týdnů, historie, žebříčku a složek kořene s [nezávislou obnovou W61](../../tools/gen2_perf_lab/results/20261229/recovery/w61-fork.json). Čítače hlavního procesu s pracovníky vykazují jen část čtení.
- **Sloty** zahrnují 182 zápasů. Celá úloha zahrnuje také první otevření, ostatní příkazy týdne, kopii, otisky, závěrečné kontroly a ukončení. Čtyři běhy mají shodnou posloupnost a otisk 11 odpovědí i shodný soubor SQLite s [referencí W06](../../tools/gen2_perf_lab/results/20261229/fax/w06.json). Propustnost v samotných slotech stoupla z 9,1 na 17,8 zápasu/s. Úhrnný čas CPU stoupl o 30,1 %.
- **Rozsah měření** zahrnuje hlavní proces a jeho potomky včetně evidence sdílených prostředků Pythonu. Vedle hlavního procesu byl při automatické volbě pozorován správce a tři procesy `spawn_main` u Adminu, správce a čtyři u slotů. CPU je součet času uživatele a jádra po čekání na potomky pomocí `RUSAGE_CHILDREN` v čerstvém nadřazeném procesu. Největší jednotlivé RSS je maximum z téhož zdroje, vždy za celou úlohu.
- **Vzorkované součty** zachycují současně viditelné procesy. RSS může zahrnout stránku vícekrát, PSS rozdělí sdílené stránky mezi procesy. Vzorkování každých 250 ms plus režie mělo medián rozestupů 261–286 ms podle průchodu, nejdelší rozestup 786 ms. Vzorky mohou minout krátkou špičku i při měření jediného procesu. Celá úloha se měřila včetně doběhu do dalšího vzorku. Čísla neudávají velikost souborové cache stroje.

## Reprodukce

Na Linuxu v odděleném měřicím prostředí s `psutil==7.2.2` použijte následující sondu. Vystačí s cestami `BASE`, `LAB` a `D` podle [hlavní zprávy](GEN2_DEEP_LAB_20261229.md). `BASE` má nezměněný runtime `a67574fa`, nástroje čte z `LAB`. Ověřte nejdřív rezervu disku a paměti. Při měření běžel navíc vnější dohled s limity 11 000 MiB pro součet RSS, 1 750 MiB dostupné paměti a 2 150 MiB volného disku. Žádný průchod nenarazil na tyto limity.

```bash
set -eu
cd "$BASE"
export PYTHONPATH="src:.:$LAB" PYTHONHASHSEED=0 SQUASH_GEN2_PROFILE=fast
out=$(mktemp -d)
cat > "$out/watch.py" <<'PY'
import json, resource, subprocess, sys, time
import psutil
peak = [0, 0, 0, 0]
start = time.perf_counter()
p = subprocess.Popen(sys.argv[1:])
while p.poll() is None:
    try:
        job = psutil.Process(p.pid)
        procs = [job] + job.children(recursive=True)
    except psutil.NoSuchProcess:
        procs = []
    rss = pss = workers = 0
    for m in procs:
        try:
            if m.pid != p.pid and "spawn_main" in " ".join(m.cmdline()):
                workers += 1
            info = m.memory_full_info()
            rss += info.rss // 1024
            pss += info.pss // 1024
        except (psutil.NoSuchProcess, FileNotFoundError):
            continue
    peak = list(map(max, peak, [len(procs), workers, rss, pss]))
    time.sleep(0.25)
r = resource.getrusage(resource.RUSAGE_CHILDREN)
if p.returncode:
    sys.exit(p.returncode)
print(json.dumps(dict(elapsed=time.perf_counter()-start, cpu=r.ru_utime+r.ru_stime,
                      peak_kib=r.ru_maxrss, processes=peak[0], workers=peak[1],
                      sampled_rss_kib=peak[2], sampled_pss_kib=peak[3])), file=sys.stderr)
PY
for kind in admin slot
do
  n=0
  for arm in A B B A
  do
    n=$((n+1))
    (
      unset SQUASH_GEN2_MAX_READERS SQUASH_GEN2_ARCHIVE_READERS SQUASH_GEN2_MATCH_WORKERS
      unset BETA_ENGINE_MATCH_WORKERS SQUASH_GEN2_SLOT_WORKERS
      if [ "$arm" = A ]; then
        export SQUASH_GEN2_MAX_READERS=1 SQUASH_GEN2_ARCHIVE_READERS=0
        export SQUASH_GEN2_MATCH_WORKERS=0 BETA_ENGINE_MATCH_WORKERS=0 SQUASH_GEN2_SLOT_WORKERS=1
      fi
      if [ "$kind" = admin ]; then
        set -- tools.bench_gen2_recovery "$D/121/fax.sqlite" --open-only
      else
        set -- tools.gen2_perf_lab.fax_window "$D/65/fax.sqlite" --target 66
      fi
      python "$out/watch.py" taskset -c 0,1,2,3 python -u -m "$@" \
        > "$out/$kind-$n-$arm.json" 2> "$out/$kind-$n-$arm.log"
    )
  done
done
```
