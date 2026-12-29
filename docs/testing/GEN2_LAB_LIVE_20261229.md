# Osm úplných simulací FAX nad stejným počátečním stavem

**Výsledky všech osmi průchodů jsou shodné až po bajty uzavřené databáze.** U kandidáta vyšel medián času o 5,2 % nižší. Naměřený rozdíl se mění s pořadím i během série. V prvním páru byl kandidát o 10,9 % pomalejší, v ostatních třech o 4,2 až 12,8 % rychlejší. Pro celou sezónu z toho neslibujeme zrychlení. Medián špičky procesu klesl jen o 2,34 MiB z přibližně tří GiB. Největší přínosy paměťových změn se projevily při auditu, přenosu a opakovaných otevřeních.

[Úplná data včetně 8 průchodů, 122 týdnů a mediánů 629 příkazů](../../tools/gen2_perf_lab/results/20261229/fax/whole.json) · [referenční měření po úsecích](GEN2_DEEP_LAB_20261229.md) · [ověření starších kariér](GEN2_LAB_VERIFICATION_20261229.md).

## Co se porovnávalo

- A je `buuk@a67574fa6`. B má ve všech čtyřech případech strom `src` s otiskem `66b594834c9f27435156c3b31d4369d4dd674e2d`. Mezi dvěma uvedenými checkouty B se změnila jen externí sonda procesů, její test a dokumentace. Dodatečná oprava plánování čteček `809985b26` vznikla mimo měřený strom. V tomto srovnání byla větev kódu pro pomocné čtečky vypnuta.
- Obě varianty používají totožný [runner](../../tools/bench_fax_v03_full_season.py), stejný nativní modul, sport-rng.v3 a `PYTHONHASHSEED=0`. Zvlášť se předem vytvořil společný počáteční stav na základu. Velikost 638 976 B, SHA-256 `90951790bbd427334c7ab6465493872c15dfa2d00e2072dda340fc42424a02eb`. Každý nový proces pokračoval na jeho soukromé kopii od prázdné revize po S2 W01.
- Na CPU 0 a 4 běžel vždy jediný porovnávaný průchod. Profil `fast` bez pomocných procesů, s vláknovou kompresí. Kvóta hostitele čtyři CPU. V jednotlivých úsecích včetně čtvrtého proběhly na jiných CPU i krátké kontroly nástrojů a příprava testovacího prostředí. Nejde o výhradní fyzický stroj. Ve druhé polovině série vyrostla doba průchodu u obou variant. Nevyřadili jsme žádný běh.
- Měření začíná otevřením úvodní kopie a končí vyhodnocením stavu. Nevynucuje závěrečný Restart, Restore ani Replay. Ty mají samostatné časovače v původní referenci. Přípravu kopie a kontrolu jejího otisku odlišuje záznam `worker` s celým časem procesu.

| Pořadí | Varianta | Checkout | Wall s | CPU s | Peak RSS MiB |
| --- | --- | --- | ---: | ---: | ---: |
| 1 | A | `a67574fa6` | 1 429,32 | 1 482,49 | 3 039,2 |
| 2 | B | `9228ce696` | 1 585,68 | 1 640,30 | 3 045,1 |
| 3 | B | `9228ce696` | 1 464,06 | 1 519,14 | 3 040,7 |
| 4 | A | `a67574fa6` | 1 678,09 | 1 731,26 | 3 048,1 |
| 5 | B | `9c1261f62` | 1 705,73 | 1 761,47 | 3 040,9 |
| 6 | A | `a67574fa6` | 1 855,79 | 1 910,92 | 3 043,3 |
| 7 | A | `a67574fa6` | 1 793,65 | 1 852,88 | 3 042,9 |
| 8 | B | `9c1261f62` | 1 719,05 | 1 775,22 | 3 040,2 |

## Porovnání dvojic

V každé dvojici srovnáváme B s A bez ohledu na pořadí. Sloupec změny porovnává medián čtyř hodnot v B s mediánem čtyř hodnot v A. Směry změn jednotlivých párů a rozdíl obou mediánů se proto mohou lišit. Propustnosti počítáme uvnitř každého průchodu a potom z nich bereme medián. U sloupců s časy nebo bajty je příznivější menší hodnota, u propustnosti vyšší.

| Hodnota | A | B | Změna | Příznivější B | Změna po dvojicích |
| --- | ---: | ---: | ---: | ---: | ---: |
| Průchod, s | 1 735,87 | 1 645,71 | −5,2 % | 3/4 | +10,9 %, −12,8 %, −8,1 %, −4,2 % |
| Sezóna 1, s | 1 650,69 | 1 577,07 | −4,5 % | 3/4 | +11,4 %, −12,2 %, −7,6 %, −3,7 % |
| 304 slotů, s | 1 002,36 | 955,60 | −4,7 % | 3/4 | +12,1 %, −13,6 %, −7,8 %, −4,5 % |
| Slot p95, s | 8,125 | 8,137 | +0,2 % | 3/4 | +9,2 %, −7,0 %, −0,8 %, −3,0 % |
| W55 včetně Finals, s | 121,41 | 119,26 | −1,8 % | 3/4 | +24,7 %, −2,3 %, −11,3 %, −1,3 % |
| 629 uložení, s | 103,51 | 99,06 | −4,3 % | 3/4 | +7,4 %, −5,7 %, −9,2 %, −4,5 % |
| Save p95, ms | 398,15 | 384,18 | −3,5 % | 2/4 | +4,3 %, +2,9 %, −13,8 %, −5,2 % |
| Zápasy za sekundu průchodu | 3,032 | 3,199 | +5,5 % | 3/4 | −9,9 %, +14,6 %, +8,8 %, +4,3 % |
| Zápasy za sekundu ve slotech | 5,251 | 5,509 | +4,9 % | 3/4 | −10,8 %, +15,7 %, +8,4 %, +4,7 % |
| Sloty za sekundu ve slotech | 0,304 | 0,319 | +4,9 % | 3/4 | −10,8 %, +15,7 %, +8,4 %, +4,7 % |
| Týdny sezóny 1 za minutu | 2,22 | 2,32 | +4,7 % | 3/4 | −10,2 %, +13,9 %, +8,2 %, +3,9 % |
| Uložení za sekundu uvnitř Save | 6,09 | 6,35 | +4,3 % | 3/4 | −6,9 %, +6,1 %, +10,1 %, +4,8 % |
| Hlavní proces, CPU s | 1 792,07 | 1 700,88 | −5,1 % | 3/4 | +10,6 %, −12,3 %, −7,8 %, −4,2 % |
| Hlavní proces, špička RSS MiB | 3 043,1 | 3 040,8 | −0,1 % | 3/4 | +0,2 %, −0,2 %, −0,1 %, −0,1 % |
| Sloty CPU s | 1 037,97 | 990,93 | −4,5 % | 3/4 | +11,7 %, −13,1 %, −7,6 %, −4,4 % |
| Save CPU s | 161,92 | 155,12 | −4,2 % | 3/4 | +5,9 %, −4,9 %, −7,5 %, −4,4 % |

## Vnitřní časy podle příkazů

Čas pro Save tvoří část času každého příkazu. Uvádíme A → B. Z 629 uložení byla většina rychlá. U přechodu po W18 dosáhl medián Save v B 2,82 s. Proto je užitečné měřit i krajní případy vedle p95. Součty skupin mediánů se nemusejí rovnat mediánu součtu.

| Příkaz | Počet | Wall s | Medián jednoho s | p95 s | Nejpomalejší s | CPU s | Z toho Save wall s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Další slot | 304 | 1 002,364 → 955,604 | 2,543 → 2,409 | 8,125 → 8,137 | 14,101 → 14,003 | 1 037,97 → 990,93 | 52,01 → 51,01 |
| Vstup nebo los | 127 | 321,810 → 302,189 | 0,842 → 0,830 | 4,907 → 4,437 | 111,502 → 108,885 | 329,70 → 310,05 | 8,15 → 7,77 |
| Přechod týdne | 120 | 213,625 → 196,564 | 1,441 → 1,322 | 3,728 → 3,736 | 6,394 → 5,537 | 227,27 → 208,88 | 41,39 → 38,61 |
| Potvrzení výsledku | 76 | 51,029 → 49,252 | 0,507 → 0,474 | 1,684 → 1,919 | 2,672 → 2,424 | 50,56 → 48,93 | 1,18 → 1,17 |
| Přechod sezóny | 2 | 2,826 → 2,883 | 1,413 → 1,441 | 1,813 → 1,915 | 1,813 → 1,915 | 3,05 → 3,10 | 0,47 → 0,42 |

### Nejpomalejší kroky a paměťové maximum

Pět nejdelších příkazů podle mediánu B a první výskyt nejvyššího času Save, aktuálního RSS a dosavadního maxima RSS. Zobrazen je týden, v němž se příkaz zahájil. [Detail profilu](GEN2_DEEP_LAB_20261229.md) odděluje výpočet účastníků Finals od odehrání slotů. První dosažení konečného mediánu špičky obou variant vyšlo na přijetí účastníků v revizi 615.

| Revize | Týden | Příkaz | Wall A s | Wall B s | Z toho Save B ms | RSS po B MiB | Dosavadní špička B MiB |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 615 | S1 W55 | Vstup nebo los | 111,502 | 108,885 | 40,3 | 2 861,1 | 3 040,8 |
| 516 | S1 W43 | Další slot | 13,418 | 14,003 | 553,0 | 2 834,6 | 3 040,0 |
| 554 | S1 W47 | Další slot | 13,536 | 12,066 | 585,6 | 2 722,4 | 3 040,0 |
| 106 | S1 W05 | Další slot | 10,643 | 10,633 | 551,7 | 714,0 | 892,6 |
| 527 | S1 W44 | Další slot | 9,273 | 10,308 | 443,8 | 2 798,1 | 3 040,0 |
| 272 | S1 W18 | Přechod týdne | 4,821 | 4,863 | 2 823,4 | 2 364,5 | 2 411,7 |
| 621 | S1 W55 | Další slot | 1,097 | 1,034 | 51,2 | 2 863,5 | 3 040,8 |

## Kontroly historie

Ve všech 8 průchodech se zachovalo pořadí všech 629 příkazů, výsledků i kořenů. Živý soubor měl pokaždé 865 845 248 B a SHA-256 `5a7e9abaa4f6c9b6a309e5498ec91fac136ba45ac9a8a367a41a23bfe2e992a8`. Každé rameno se při prvním průchodu fyzicky porovnalo s původní S2 W01 pořízenou po úsecích. Souhlasí obsah všech šesti tabulek včetně všech 4 651 znovu ověřených těl a pomocného indexu. V obou porovnáních je počet odlišných bajtů celého souboru 2. Odlišné pozice při číslování od jedné jsou 28, 96. Patří ke dvěma čítačům hlavičky SQLite. Žádný soubor ani otisk jsme kvůli porovnání neupravovali.

[Nezávisle přečtená historie](../../tools/gen2_perf_lab/results/20261229/fax/receipts.json) má shodný souhrnný otisk dvojic akce a odpovědi `139cf49b83e50bf82fcc2bbe1918991c9ce40a4c449ab3d5d95b79b951829bd7`. Zvlášť jsme ověřili všech 5 258 zápasů, 288 597 rally a po 571 936 časových událostech a přechodech výdrže. Ověření sportovního výsledku se týká i pořadí, jednotlivých kořenů, účastníků a výsledků Finals a otisku žebříčku. Stejné jsou i počty činností za všech 122 týdnů. Srovnání po úsecích nepoužívá `combined_digest`. Ten navíc obsahuje údaje o aktuálním procesu.

## Jak porovnání zopakovat

Použijte uzavřenou referenci S2 W01 s původním výstupem v `$D/122`, prostředí z [hlavní zprávy](GEN2_DEEP_LAB_20261229.md) a žádné další přepínače. Spouštějte z kořene kandidáta. Uvedené cesty jsou pro Linux. Na jiném hostiteli vyberte dvě dostupná CPU a použijte vždy stejná čísla. Nejdříve ověřte dostupnou RAM a volné místo na svazku s dočasnými soubory. Úplná reference, její opakování i kontrola databáze pracují nad samostatnými kopiemi. Zachovejte vstup i dvojici prvních výstupů.

```bash
set -eu
LAB=$PWD
R=$(mktemp -d)
BASE=a67574fa6f28b89820ff3126b68d9f07d05cae7f
git worktree add --quiet --detach "$R/base" "$BASE"
git worktree add --quiet --detach "$R/candidate" 9c1261f626a57db8087e050d84013a76dab900da
git diff --exit-code "$BASE" -- tools/bench_fax_v03_full_season.py tools/rng_v3
cp "$LAB"/src/beta_engine/experiment_gen2/_g2_canonical.* "$R/base/src/beta_engine/experiment_gen2/"
cp "$LAB"/src/beta_engine/experiment_gen2/_g2_canonical.* "$R/candidate/src/beta_engine/experiment_gen2/"
export PYTHONPATH="src:.:$LAB" PYTHONHASHSEED=0 SQUASH_GEN2_PROFILE=fast
export BETA_ENGINE_MATCH_WORKERS=0 SQUASH_GEN2_MATCH_WORKERS=0
export SQUASH_GEN2_ARCHIVE_READERS=0 SQUASH_GEN2_MAX_READERS=1 SQUASH_GEN2_SLOT_WORKERS=1
mkdir "$R/zero"
(
  cd "$R/base"
  python tools/build_gen2_canonical.py --check
  taskset -c 0,4 python -m tools.bench_fax_v03_full_season --sport-rng-v3 --open-next-season \
    --db "$R/zero/fax.sqlite" --target-ordinal 0 --no-reopen-check --json-out "$R/zero.json"
)
python -m tools.gen2_perf_lab.receipts "$D/122/fax.sqlite" > "$R/receipts.json"
i=0
for arm in A B B A B A A B
do
  i=$((i + 1))
  tree="$R/candidate"
  if test "$arm" = A; then tree="$R/base"; fi
  args=()
  if test "$i" -le 2; then args=(--keep "$R/keep-$i"); fi
  (
    cd "$tree"
    taskset -c 0,4 python -m tools.gen2_perf_lab.fax_window "$R/zero/fax.sqlite" \
      --target 122 "${args[@]}" > "$R/live-$i.json"
  )
  if test "$i" -le 2; then
    taskset -c 0,4 python -m tools.compare_gen2_saved "$D/122/fax.sqlite" \
      "$R/keep-$i/fax.sqlite" --matches 5258 > "$R/proof-$i.json"
  fi
done
python -m tools.gen2_perf_lab.pairs "$R"/live-?.json > "$R/pairs.json"
python - "$R" <<'PY'
from pathlib import Path
import json, sys

directory = Path(sys.argv[1])
def read(name):
    return json.loads((directory / (name + ".json")).read_text())

proof = read("proof-1")
saved = read("receipts")
if proof != read("proof-2") or len(proof["tables"]) != 6:
    raise ValueError("Incompatible histories")
expected = {"matches": 5258, "rallies": 288597, "stamina_transitions": 571936, "timeline_events": 571936}
if proof["logs"] != expected or proof["history"]["commands"] != 629:
    raise ValueError("Incomplete history")
for i in range(1, 9):
    run = read(f"live-{i}")
    if run["witnesses"] != saved["witnesses"] or len(run["commands"]) != 629:
        raise ValueError(f"Different command or reply in run {i}")
    if [saved["source_sha256"], run["output_sha256"]] != proof["files_sha256"]:
        raise ValueError(f"Different Saved files in run {i}")
print(saved["reply_digest"], read("pairs")["metrics"])
PY
```

Dva soubory odlišné pouze hlavičkou SQLite se při `cmp -l` liší na pozicích 28 a 96 při číslování od jedné. Na této sestavě jde o poslední bajty polí `file change counter` a `version-valid-for`. Při jiném počtu nebo pořadí WAL checkpointů se může lišit i vnitřní rozložení databáze. Vždy ověřte i explicitní porovnání všech tabulek. Zde jsou hrubé otisky souborů ponechané beze změny.

### Náklady uložených příkazů

Datová sada `revision_medians.rows` vychází z časovačů příkazů v `fax_window`. Řádek s indexem 0 odpovídá `rev-000001`. Účel každého příkazu je ve stejně očíslovaném řádku [ověřených odpovědí](../../tools/gen2_perf_lab/results/20261229/fax/receipts.json). Časové údaje jsou v ms. Sloupce `rss_kib` a `peak_kib` popisují aktuální a dosavadní nejvyšší RSS hlavního procesu po příkazu. Týden v kalendáři se neodhaduje z čísla revize. `transition` a `season-transition` uzavírají týden. Počty přihlášek, losů, potvrzení, slotů i zvláštních akcí Finals jsme v každém týdnu porovnali s výstupem runneru.

Průchod vychází z již vytvořené úvodní revize a zahrnuje jediné otevření. Po každé odpovědi vyčíslí sonda ještě její otisk. Tento výpočet spadá do celkového času runneru, je mimo vnitřní stopky příkazu a Save. Hodnota `p95` odpovídá pořadí `ceil(0.95 * n)` po seřazení od nejnižší hodnoty, zvlášť pro každý běh. Do propustnosti slotů počítáme úplný čas příkazů včetně jejich Save. Údaj o týdnech za sekundu se vztahuje na 61 týdnů sezóny 1.
