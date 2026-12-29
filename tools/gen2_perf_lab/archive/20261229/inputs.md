# Jak obnovit pracovní podklady

[Rozcestník](README.md) · [Revize a lokální názvy](branches.md) · [Výsledky včetně chyb](outcomes.md)

## Stažení a ověření dat bez spuštění enginu

V plném klonu použijte archivní SHA z [#2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476). Níže je příprava v Bash pro Linux. První příkaz předpokládá, že `ARCHIVE_SHA` je tento úplný otisk. Několik souborů odkazuje na objekty z jiných větví, proto nestačí stažení jediného snapshotu z webu.

```bash
set -eu
: "${ARCHIVE_SHA:?Set ARCHIVE_SHA from issue 2476}"
git fetch --no-tags origin \
  refs/heads/perf/deep-lab-archive-a67574fa-20261229:refs/remotes/origin/perf/deep-lab-archive-a67574fa-20261229 \
  'refs/heads/perf/archive-2476-20261229/*:refs/remotes/origin/perf/archive-2476-20261229/*' \
  refs/heads/perf/deep-lab-0320f712-20261228:refs/remotes/origin/perf/deep-lab-0320f712-20261228
S=$(mktemp -d)
git worktree add --quiet --detach "$S/archive" "$ARCHIVE_SHA"
P="$S/archive/tools/gen2_perf_lab/archive/20261229"
E="$S/evidence"
W="$S/work"
(cd "$P" && sha256sum --quiet -c SHA256SUMS)
python3 "$P/unpack.py" --evidence "$E" --helpers "$W"
```

[unpack.py](unpack.py) čte jen data a objekty Gitu. Bez přepínačů pouze ověří [inventář](inventory.tsv). `--evidence` zachová archivované bajty, včetně původních cest v kódu. `--helpers` vytvoří oddělené pracovní zdroje, změní v nich kořen `/workspace` na `$W` a odvodí šablonu z mapy. Oba cíle musejí být nové. Pro `$W` použijte soukromou absolutní cestu bez mezer. Skripty spouštějte jednotlivě až po kontrole cest a vstupů. Některé tvoří nové kopie, přesouvají soubory nebo očekávají již existující výsledek. Nikdy jim nedávejte uživatelskou kariéru. Původní řídicí prostředí, přístupové údaje a soukromé soubory Saved nejsou potřeba k přečtení měření.

## Vazba vstupů na hlavní protokoly

- **Referenční prostředí** popisuje [metoda a příprava FAX](../../../../docs/testing/GEN2_DEEP_LAB_20261229.md). Linux x86-64, AMD EPYC 9V74, affinity 0–4 s kvótou 4 CPU, cgroup 16 GiB bez swapu, disk 32 GiB. Před W61 dostupných 14 456 MiB včetně čisté uvolnitelné cache a 21 477 MiB disku. Vzorky pro jednotlivé procesy jsou v `$E/run/logs`. Sdílený hostitel, stejný svazek pro databázi, pracovní kopie i dočasné soubory. Údaje o blocích I/O nevyjadřují přímo počet bajtů souboru.
- **Verze** zachycují `$E/run/setup/python.txt`, `python311.txt`, `$E/run/logs/case-build.txt` a [zámek balíků](../../../../.github/requirements/fast-ci-linux.lock.txt). Hlavní řada CPython 3.12.14, Pydantic 2.14.2, pydantic-core 2.50.2, SQLite 3.53.1, zlib 1.3.2, GCC 14.2.0. Rozhodující SHA-256 modulu hlavní řady je `0600a9d4d1a15da6a1e1d9ac0424ec42b083d373c2590f59155265eace38f93a`. Samostatný záznam `run/setup/local-build` pochází z přípravy. U odlišných překladů rozhoduje otisk konkrétního ramene.
- **[FAX](../../../../tools/bench_fax_v03_full_season.py)** používal 1 040 hráčů, seed světa 2030001, seed příkazu 231, počátek 2030, 61 týdnů, posun 37, `--sport-rng-v3 --open-next-season`, `sport-math.v3.candidate.1`. Zpětnou kompatibilitu včetně `logical-week.v2` pokrývá [ověření historie](../../../../docs/testing/GEN2_LAB_VERIFICATION_20261229.md). `PYTHONHASHSEED` se řídí konkrétní sondou, u hlavní série 0, u Replay od kořene 337, u porovnání profilů 0 / 337 / 7921.
- **[Match](../../../../scripts/benchmark_match_engine.py)** používá 24 vstupů `match_set()` se seedy `1000 + 7919 * i` pro `i=0..23`. [Sonda](../../match_dispatch.py) používá pro v3 kořen 803 a příslušné odvození pro fixture. V mikrosondě RNG mají opakování seed `803+i`. [Příkazy a pořadí](../../../../docs/testing/GEN2_MATCH_PROFILE_20261229.md) a [změny sestavení](../../../../docs/testing/GEN2_MATCH_TRIALS_20261229.md) doplňují původní `match-data/*.sh`, `*.patch` a `check-edge.py`.
- **Syntetické vstupy** jsou tři různé sady. `verify-data/make.py` vytváří 72 hráčů, seed 802, kalendář 52/1/2030/2 do ordinalu 10. Sonda přepínačů volá [generate](../../../../tools/make_gen2_recovery_depth.py) pro 72 hráčů, seed 802, `last=62`. [Velká kampaň](../../../../tests/api/test_gen2_ordinary_template_large_campaign.py) má 592 hráčů, [zdroj edice se seedem 891 a kariéru se seedem 802](../../../../tests/api/test_gen2_ordinary_template_package.py), kalendář Earth od 2030, `season_count=3` a testované dvě sezóny.

## Přesné vstupy místních sond

Následující příkazy jsou návod pro budoucí povolenou reprodukci. K předchozím měřením se při archivaci nepřidával další běh. Použijte aktivní prostředí 3.12.14 a postup sestavení z hlavní zprávy. Každý použitý checkout se stejnou ABI potřebuje odpovídající modul v `src/beta_engine/experiment_gen2`. Při porovnání používejte stejný ověřený soubor. Vytvořte jen pracovní kopie potřebné pro vybranou sondu.

```bash
R="$W/run"
V="$W/verify-data"
for pair in baseline:a67574fa6 lab:5dbc35719 match:47c4e250f verify:f15958146 inspect:97d3b0cd6 parts:a0611aa6e
do
  git worktree add --quiet --detach "$W/${pair%:*}" "${pair#*:}"
done
export PYTHONPATH=src:. PYTHONHASHSEED=0 TMPDIR="$R/temp"
export SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_MAX_READERS=1
export SQUASH_GEN2_MATCH_WORKERS=0 BETA_ENGINE_MATCH_WORKERS=0
export SQUASH_GEN2_ARCHIVE_READERS=0 SQUASH_GEN2_SLOT_WORKERS=1
```

**Uložení vstupů.** Ze základny `$W/baseline` vytvořte uzavřené kopie podle smyček v [metodě](../../../../docs/testing/GEN2_DEEP_LAB_20261229.md) s vlastním adresářem `$D`. Do každé dvojice patří databáze i její `fax.meta.json`. Adresáře pod `$R/db` byly `65=w05`, `66=w06`, `71=w11`, `79=w19`, `92=w32`, `105=w45`, `121=w61`, `122=s2w01`. Soubor pod `$R/results` nese odpovídající jméno s příponou `.json`, první je `s0w05.json`. Kopie 0 pro [živé FAX](../../../../docs/testing/GEN2_LAB_LIVE_20261229.md) je v `db/root0`. Pro doplnění například W18 nebo W55 pracujte na zvláštní kopii, aby se nezměnilo pořadí checkpointů v referenci.

```bash
for pair in 65:w05 66:w06 71:w11 79:w19 92:w32 105:w45 121:w61 122:s2w01
do
  n=${pair%:*}
  k=${pair#*:}
  mkdir "$R/db/$k"
  cp "$D/$n/fax.sqlite" "$D/$n/fax.meta.json" "$R/db/$k/"
  if test "$n" = 65; then k=s0w05; fi
  cp "$D/$n.json" "$R/results/$k.json"
done
```

**CPU a alokace.** Zdrojové sondy Match vracejí profily `legacy` a `v3` s běžným i pozastaveným cyklickým GC. Vstup `week05` odpovídá profilovanému pokračování 65 → 66. Následující explicitní příkaz obnovuje tento scénář, přesná historická příkazová řádka cProfile se u něj neuchovala. Pro [Memray 1.21.0](../../../../docs/testing/GEN2_STREAMED_CHECKPOINT_20261229.md) zachovejte u checkpointu režim příslušné stopy. `run/tools/group_mem.py` používá agregované alokace se vzorkováním po 50 ms a pro kontrolu očekává dříve získané `event-final-1-A.json` a u varianty F také `part-open-2-B.json`.

```bash
(
  cd "$W/match"
  bash "$W/match-data/base-run.sh"
  for stream in legacy v3; do
    for mode in python fast; do
      python "$W/match-data/match_probe.py" "$stream" "$mode"
      python "$W/match-data/probe_paused.py" "$stream" "$mode"
    done
  done
)
(
  cd "$W/baseline"
  cp -R "$R/db/w05" "$R/db/prof05"
  taskset -c 4 python -m cProfile -o "$R/profiles/week05.pstats" \
    -m tools.bench_fax_v03_full_season --sport-rng-v3 --open-next-season \
    --db "$R/db/prof05/fax.sqlite" --target-ordinal 66 --no-reopen-check \
    --json-out "$R/profiles/week05.json"
)
```

**Nezávislé sondy historie.** První dvojice porovnává všech 40 revizí malé kariéry, druhá jen hlavu W05. Pro `negative.py` se proti W06 ze dvou CPU použije už dokončený přechod `prof05` s jedním CPU. Jeho přísné odmítnutí je očekávaný výsledek. Proměnná `SOURCE` v `review_slots.py` ukazuje na místní uzavřenou W61. Pouze zde byly identifikátory upraveny na čtení z doprovodného souboru. Kontrola otisku konkrétní události zůstala zachována.

```bash
(cd "$W/verify" && python "$V/make.py")
bash "$V/audit/pair_real.sh" synthetic "$V/synthetic.sqlite" --all
bash "$V/audit/pair_real.sh" w05 "$R/db/w05/fax.sqlite"
cp "$R/db/prof05/fax.sqlite" "$V/profile05.sqlite"
cp "$R/db/w06/fax.sqlite" "$V/w06.sqlite"
(cd "$W/verify" && python "$V/negative.py")
(
  cd "$W/inspect"
  for tool in wal invalid packed_pairs leak; do
    python "$V/audit/$tool.py"
  done
)
(cd "$W/baseline" && python "$V/audit/zip_adversarial.py")
(
  cd "$W/parts"
  python "$R/tools/watch.py" slot-independent 5800 taskset -c 0,4 \
    bash -c 'exec python -Bu "$1/review_slots.py" > "$2/results/slot-independent.jsonl"' bash "$V" "$R"
)
```

**Dlouhé FAX a Portable.** Pro nové sestavení použijte samostatný [postup FAX včetně porovnání všech odpovědí](../../../../docs/testing/GEN2_LAB_LIVE_20261229.md) a [příkazy pro Full](../../../../docs/testing/GEN2_PORTABLE_SAVED_20261229.md). U osmi živých průchodů jsou přesné argumenty pod `$E/run/logs/whole-*.start.json` a revize před i po běhu v `*.runtime.json`. `WORK` označuje kořen `$W` a `CASE` jednorázový podadresář. Původní volání byla `python -u "$R/tools/whole.py" whole baseline lab 1 2` a následně `python -u "$R/tools/whole.py" whole baseline lab 3 8`. B v průchodech 2 a 3 bylo `9228ce696`, v 5 a 8 `9c1261f62`. Obě revize mají `src=66b594834c9f27435156c3b31d4369d4dd674e2d`. Skript porovnává i předchozí `save06`, `root-reference`, `root0`, `receipt629` a `saved-s2w01` z téže kampaně. Pro izolovaný export ABBA lze z `$W/lab` volat `BASE="$W/baseline" CANDIDATE="$W/lab" DB="$R/db/w61/fax.sqlite" bash "$W/portable-data/export-repro.sh"`. Uvádějte SHA zvolené implementace, protože při vývoji existovaly obě verze ZIPu.

## Izolovaná série Python 3.11

Použijte nové prostředí bez přepínačů hlavní série. [Regresní protokol](../../../../docs/testing/GEN2_LAB_REGRESSION_20261229.md) obsahuje samostatné příkazy pytest i sestavení. Pro původní dozor nastavte `OBSERVER` na absolutní cestu Pythonu 3.12 s psutil 7.2.2, Python 3.11.16 s balíky z lockfile má cestu `$R/py311/bin/python`. V obou pracovních kopiích byl stejný modul 3.11 s SHA-256 `f5343c9b19a626e57b5a499ae01ea293f559cf247dd697ab097cae7aea1c4e5e`. Interní CLI si vybírá vlastní zapisovač.

```bash
git worktree add --quiet --detach "$W/case-original" a67574fa6
git worktree add --quiet --detach "$W/case-release" 809985b26
unset GITHUB_EVENT_NAME SQUASH_GEN2_PROFILE SQUASH_GEN2_MAX_READERS
unset SQUASH_GEN2_MATCH_WORKERS BETA_ENGINE_MATCH_WORKERS
unset SQUASH_GEN2_ARCHIVE_READERS SQUASH_GEN2_SLOT_WORKERS
export PYTHONHASHSEED=0 PYTHONPATH=src:. TMPDIR="$R/temp" SQUASH_COMPILED_CANONICAL=off
for spec in original:a release:b
do
  (
    cd "$W/case-${spec%:*}"
    suffix=${spec#*:}
    taskset -c 0,1,2,3 "$OBSERVER" -u "$R/tools/caseguard.py" "switch-$suffix" switches
    taskset -c 0,1,2,3 "$OBSERVER" -u "$R/tools/caseguard.py" "case-$suffix" case || echo "exit=$?"
  )
done
(
  cd "$W/case-original"
  taskset -c 4 "$OBSERVER" -u "$R/tools/caseguard.py" switch-one switches load || echo "exit=$?"
  taskset -c 4 "$OBSERVER" -u "$R/tools/caseguard.py" switch-onep switches load-process || echo "exit=$?"
)
```

Rozhoduje skutečný status v JSON. V obou kampaních nastal timeout, zachycená revize závisí na rychlosti stroje. Následující příkazy odpovídají výhradně místnímu nálezu v `db/case-a` s WAL, 1 173 těly a revizí 142. Přesná kopie soukromé databáze se nepřenáší. Skripty budou při jiném konci správně odmítat porovnání.

```bash
(cd "$W/case-original" && "$R/py311/bin/python" "$R/tools/case_retained.py" case-a)
(
  cd "$W/case-release"
  "$OBSERVER" -u "$R/tools/watch_tree.py" restart-w52 11200 taskset -c 0,1,2,3 \
    "$R/py311/bin/python" -u "$R/tools/restart_w52.py" restart-w52
)
```
