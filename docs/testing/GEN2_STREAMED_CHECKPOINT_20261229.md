# Gen II · paměť a čas ověření checkpointu · 29. 12. 2026

**Kandidát pro interní review, HOLD.** Základ `a67574fa` po #2478. [Podmínky a vytvoření vstupů](GEN2_DEEP_LAB_20261229.md) · [64 samostatných měření a čtyři profily alokací](../../tools/gen2_perf_lab/results/20261229/storage/checkpoint-pairs.json) · [nezávislé kontroly](GEN2_LAB_VERIFICATION_20261229.md).

## Proč upravit právě audit

Ověření checkpointu musí znovu přečíst celou posloupnost událostí včetně opakovaných výskytů a úplných logů. Pro výpočet výsledného otisku stačí jejich bajty ve správném pořadí. Původní `iter_utf8_bytes` nechal rozbalit až tři celé události dopředu. Jedna z nich může mít v této sezóně přes 70 MB. V okamžiku maxima držely pracovní alokace uvnitř `_authenticated_bytes` většinu měřené paměti.

| Vstup | Události | Rozbaleno při auditu B | Peak RSS MiB A → B | Wall s A → B | CPU s A → B | MiB/s A → B |
|---|---:|---:|---:|---:|---:|---:|
| W06, 2 CPU | 87 | 900 930 817 | 325,9 → 138,3 | 2,66 → 2,22 | 4,03 → 3,44 | 323 → 387 |
| W18, 2 CPU | 176 | 2 275 040 454 | 354,3 → 167,5 | 6,23 → 6,03 | 9,06 → 8,70 | 348 → 360 |
| W61, 2 CPU | 425 | 5 853 043 158 | 415,9 → 176,4 | 15,97 → 13,35 | 22,26 → 20,51 | 349 → 418 |
| W06, 1 CPU | 87 | 900 930 817 | 333,6 → 139,4 | 3,94 → 3,86 | 3,86 → 3,53 | 218 → 223 |

A je základ, B je dávka do 24 MiB. Jednotlivé řádky jsou mediány z pořadí AB BA BA AB v čerstvých interpretech. Časovač běží pouze okolo `audit_checkpoint`. Peak zahrnuje celý proces. Čítač rozbalených bajtů zahrnuje i řídicí těla a opakovaná čtení. Propustnost dělí tento čítač mediánem wall. Špička RSS klesla ve všech 16 párech. Čas klesl ve 12 z 16, u W61 ve třech ze čtyř. U malého jednovláknového rozpočtu i při souběhu jiných úloh čas kolísal. U W61 se jeden pár prodloužil o 17,9 %. **Reprodukovatelný přínos je nižší paměťová špička samostatného auditu.** Celková špička aplikace může nastat jindy, zejména při sestavování modelů.

### Co ve špičce zůstalo živé

Memray 1.21.0 byl jen v odděleném prostředí profilování. Jeden diagnostický průchod na každé variantě a vstupu. Sleduje systémové alokace procesu včetně importů a všech jeho vláken. Čísla níže jsou živé bajty ve vrcholu sledovaných alokací. RSS měří rezidentní stránky a zahrnuje také režii alokátoru. Tyto dvě veličiny se nesčítají.

| Vstup | Všechny živé alokace v bajtech A → B | Největší zásobník rozbalování v bajtech A → B | Načtená těla SQLite v bajtech A → B |
|---|---:|---:|---:|
| W06 | 237 781 085 → 113 821 390 | 203 811 952 → 77 750 817 | 11 279 408 → 11 279 408 |
| W61 | 281 783 410 → 138 888 701 | 236 377 594 → 93 478 155 | 14 280 171 → 14 280 171 |

Ve W61 jde o přechod z `l5store._authenticated_bytes` do `l5_blocks._zlib_blocks`. Měření zachytilo stejné živé bajty ve `_read_blob_body`. Komprimované tělo stále čteme celé. Profiler při spuštění oznámil opravu adres symbolů malloc a free. Součet skupin alokací se v každém souboru rovnal jeho zaznamenanému maximu. Z časů profilovaných procesů neodvozujeme zrychlení.

## Změna a hranice správnosti

- [Audit](../../src/beta_engine/experiment_gen2/l5audit.py) používá [průběžné zpracování](../../src/beta_engine/experiment_gen2/checkpoint_events.py) pouze pro události pravého `L5Store`. Proxy, jiné implementace, klienti požadující celý model i obecný čtenář zůstávají na dosavadním rozhraní.
- SQLite, zdroj digestů, pořadí, čítače a potvrzení důkazů zůstávají na volajícím vlákně. Pracovní vlákna berou nejvýše 128 KiB komprimovaných dat najednou, rozbalují bloky do 256 KiB a ověřují velikost a digest celého obsahu. Jedna dávka má nanejvýš 96 bloků. Při `READ_AHEAD=3` mohou existovat tři čekající dávky a právě zpracovávaná dávka. Limit 24 MiB se vztahuje na obsah **jedné** dávky. Celý proces zahrnuje i komprimovaná data, buffery kodeků, SQLite a Python.
- Každá událost dostane soukromou kopii průběžného SHA-256. Do výsledku vstoupí až po ověření jednoho úplného zlib nebo XZ obalu bez dalších bajtů, nezměněného limitu, digestu a striktního UTF-8. Důkaz o komprimovaném těle a čítače mají stejnou hranici jako původně, po ověření obalu a digestu a před případnou chybou UTF-8. Kontroly uzavřeného prefixu, navázání aktivního okna a finálního otisku zůstávají v auditu.
- [Společný čtenář bloků](../../src/beta_engine/experiment_gen2/l5_blocks.py) pochází z Portable. [Portable](../../src/beta_engine/experiment_gen2/portable/packed_blob.py) nadále provádí vlastní kontrolu příjemce, limitů, zrušení a chyb. Formát, obsah, klíče, přenosové obaly a pravidla Save se nemění.
- U neplatného UTF-8 je `UnicodeDecodeError.object` omezený blok. Finální ošetření uvádí absolutní pozici v poznámce výjimky. Při několika současných vadách se může lišit text první ohlášené chyby. Poškozená data musejí být odmítnuta. [Regrese](../../tests/experiment_gen2/test_checkpoint_events.py) chrání i uvolnění objektů po selhání s vypnutým cyklickým GC, práci s WAL a hranice vícebajtových znaků.

### Varianty a změny během ověřování

Nezávislá kontrola zachytila a opravila dva cykly odkazů před převzetím do větve. Dávka do 8 MiB se vstupem 64 KiB snížila na W61 špičku o 69,3 %, prodloužila ale medián wall o 7,0 %. Širší dávka lépe využila pracovní vlákna. U hodnocení srovnáváme každou variantu s vlastním měřením A. Na sdíleném stroji byly výrazné rozdíly mezi sériemi.

V datech odpovídá SHA-256 souboru `checkpoint_events.py` začínající `45395626` pokusu do 8 MiB a `b0db8cfd` variantě do 24 MiB. Po těchto sériích přibyla k chybě UTF-8 absolutní pozice a osm kontrol tohoto chování. Diagnostické měření velikostí před touto úpravou je oddělené od kontrol kombinovaného kandidáta.

Na verzi `102e0dd6` s touto úpravou jsme proti základu zopakovali postup s oběma příjemci důkazů z [nezávislého protokolu](GEN2_LAB_VERIFICATION_20261229.md). Ve W05 (CPU 0) i W61 (CPU 1) se shoduje kompletní pořadí všech 145 a 510 důkazů, mapa záznamů, čítače i výsledný checkpoint. Peak procesu byl 222 056 → 114 648 KiB a 347 132 → 170 356 KiB, vždy se stejnou hodnotou `MALLOC_ARENA_MAX=2`. Jde o oddělené průchody s instrumentací. Při dalším ověření všech 216 trojic ze šesti možností (správná data, vadné UTF-8, chybný digest, neúplné tělo, chybějící řádek, chyba zdroje) nezůstal zavřený čtenář v paměti ani s vypnutým cyklickým GC.

### Kontrola W61 bez souběžného benchmarku

Dalších [16 samostatných běhů](../../tools/gen2_perf_lab/results/20261229/storage/checkpoint-final.json) porovnává původní runtime s `b5119e4af` po všech úpravách chybových cest. Vstup, hlava, celý výsledek auditu a čítače odpovídají také [oddělenému měření obnovy](../../tools/gen2_perf_lab/results/20261229/recovery/w61-fork.json). Při každém průchodu bylo ověřeno 425 událostí. Úplná shoda 510 důkazů se ověřovala zvlášť.

| Afinita | Wall s A → B | CPU s A → B | Peak RSS MiB A → B | Změna RSS | Párů s nižším wall / CPU / RSS |
|---|---:|---:|---:|---:|---:|
| 0,1,2,3 | 14,358 → 11,095 | 27,016 → 22,782 | 409,62 → 174,36 | −57,43 % | 4 / 4 / 4 ze čtyř |
| 1,2 | 13,696 → 13,410 | 21,112 → 21,229 | 410,56 → 171,38 | −58,26 % | 3 / 1 / 4 ze čtyř |

Při dvou CPU vychází čas prakticky vyrovnaně. Čtyři dostupné CPU zde zkrátily wall o 22,7 % a CPU čas o 15,7 %. V součtu s předchozími 16 páry vychází nižší RSS ve všech **24 z 24** dvojic se širší dávkou. Hodnoty z různých sérií ponecháváme oddělené.

## Reprodukce

Použijte exporty z [hlavní zprávy](GEN2_DEEP_LAB_20261229.md). `BASE` je checkout `a67574fa`, `LAB` kandidát a `D` adresář izolovaných kopií. V obou stromech musí být shodné prostředí a sestavení. Pro W06 a W18 nahraďte zdroj `$D/66/fax.sqlite` a `$D/w18/fax.sqlite`. Pro jeden CPU použijte `taskset -c 1`.

```bash
set -eu
export PYTHONPATH="src:.:$LAB"
input="$D/121/fax.sqlite"
out=$(mktemp -d)
n=0
for arm in A B B A B A A B
do
  n=$((n+1))
  tree="$BASE"
  if [ "$arm" = B ]; then tree="$LAB"; fi
  (cd "$tree" && taskset -c 1,2 python -m tools.gen2_perf_lab.checkpoint "$input" audit) > "$out/$n-$arm.json"
done
(cd "$LAB" && python -m tools.gen2_perf_lab.pairs "$out"/*.json)
```

Pro samostatnou diagnostiku použijte v obou stromech prostředí rozšířené o Memray 1.21.0. Ve W06 jsme zapnuli `--aggregate` a použili CPU 0. U W61 vznikl plný záznam na CPU 2. Výpis u zdrojů s relativními cestami neukládejte do repozitáře bez kontroly obsahu.

```bash
work=$(mktemp -d)
taskset -c 2 python -m memray run -q -o "$work/audit.bin" -m tools.gen2_perf_lab.checkpoint "$input" audit
python - "$work/audit.bin" <<'PY'
import sys, memray
reader = memray.FileReader(sys.argv[1])
rows = sorted(reader.get_high_watermark_allocation_records(), key=lambda x: -x.size)
assert sum(x.size for x in rows) == reader.metadata.peak_memory
print(reader.metadata.peak_memory)
for row in rows[:2]:
    print(row.size, row.stack_trace()[:3])
PY
```
