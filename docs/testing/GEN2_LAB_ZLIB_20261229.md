# Cena stejného formátu zlib při použití jiné kompresní knihovny

**Experiment mimo kandidáta.** Není potřeba instalovat žádnou knihovnu pro běh enginu, testy ani ostatní měření. Porovnáváme variantu zápisu na jednom linuxovém stroji s knihovnou libdeflate 1.23 z Debianu. Formát těla zůstává jediný proud zlib. Komprimované bajty, velikost souboru a fyzický otisk se mohou lišit. Obsah po rozbalení, identifikátory a všechny autoritativní logy se musejí shodovat.

V [živém měření Save](GEN2_LAB_SAVE_20261229.md) vyšla komprese nejdražší částí uložení. Pouhé snížení úrovně stávajícího zlib překročilo limit velikosti. Zde se liší implementace kompresoru. Stejné číslo úrovně u dvou knihoven nemá stejný význam.

## Zkouška nad úplnými uloženými těly

[Kontrolní W06 i W61 včetně všech úrovní a přepočtů](../../tools/gen2_perf_lab/results/20261229/storage/libdeflate.json). Každý průchod čte uzavřenou soukromou kopii v pořadí podle digestu. Po každém řádku se posune pořadí variant o jednu pozici. Po každé kompresi se tělo nezměněnou původní čtečkou rozbalí, ověří se jeho digest a porovná se úplný obsah s nezávisle načteným originálem. Stávající zápis navíc musí přesně reprodukovat uložené tělo.

- Kontrola používá [stávající vláknový zlib](../../src/beta_engine/experiment_gen2/threaded_deflate.py), úroveň 6, stejný profil `fast` a CPU 0 a 4 jako při vytvoření vstupů. Zpracovává díly o 512 KiB na nejvýše dvou vláknech.
- Alternativa předává **jen těla od 1 MiB** jednovláknové kompresi libdeflate s běžným obalem zlib. Menší těla zůstávají na původní cestě. Při měření probíhá vždy jedna komprese. Ke každé úrovni je vyhrazen jeden kompresor po dobu průchodu, jeho vytvoření je mimo čas jednotlivých těl. Cena vytvoření výstupního bufferu a kopie do Pythonu v čase zůstává.
- Používáme [původní výběr](../../tools/measure_gen2_blob_compression_20261222.py) beze změny. Nejdříve se uplatní všechny tři experimentální meze. Objem smí narůst o nejvýše 2 %, CPU komprese musí klesnout o alespoň 10 % a CPU kontrolního rozbalení nesmí narůst o více než 10 %. Z vyhovujících možností se vybere nejnižší CPU komprese. V datech znamená `6` kontrolu, `100 + n` novou knihovnu na úrovni n.

| Vstup | Zápis u velkých těl | Těla B | Objem | Komprese wall s | CPU s | Změna CPU | MiB/s | Čtení wall s | CPU s | Změna CPU čtení |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| W06 | vláknový zlib 6 | 148 044 950 | 0,00 % | 13,44 | 23,93 | 0,00 % | 75,36 | 4,39 | 4,38 | 0,00 % |
| W06 | libdeflate 3 | 166 680 702 | +12,59 % | 7,65 | 7,62 | −68,16 % | 132,34 | 4,75 | 4,74 | +8,13 % |
| W06 | libdeflate 4 | 161 631 291 | +9,18 % | 8,05 | 7,99 | −66,62 % | 125,86 | 4,34 | 4,29 | −2,01 % |
| W06 | libdeflate 5 | 157 062 169 | +6,09 % | 8,92 | 8,90 | −62,79 % | 113,60 | 4,01 | 3,96 | −9,51 % |
| W06 | libdeflate 6 | 150 474 876 | +1,64 % | 10,07 | 10,02 | −58,14 % | 100,61 | 3,26 | 3,26 | −25,57 % |
| W06 | libdeflate 7 | 144 088 791 | −2,67 % | 15,26 | 15,20 | −36,49 % | 66,38 | 4,14 | 4,15 | −5,39 % |
| W06 | libdeflate 8 | 133 446 115 | −9,86 % | 31,00 | 30,85 | +28,92 % | 32,67 | 4,43 | 4,36 | −0,39 % |
| W06 | libdeflate 9 | 132 808 827 | −10,29 % | 38,08 | 37,79 | +57,91 % | 26,60 | 5,77 | 5,74 | +31,02 % |
| W61 | vláknový zlib 6 | 855 581 379 | 0,00 % | 65,52 | 122,08 | 0,00 % | 99,12 | 25,76 | 25,47 | 0,00 % |
| W61 | libdeflate 6 | 827 854 286 | −3,24 % | 54,82 | 54,45 | −55,40 % | 118,45 | 23,50 | 23,45 | −7,93 % |
| W61 | libdeflate 7 | 797 712 369 | −6,76 % | 78,68 | 78,23 | −35,92 % | 82,54 | 24,74 | 24,69 | −3,05 % |

Výběr na W06 propustil úrovně 6 a 7. Na mnohem větší W61 proto porovnáváme jen tyto dvě a původní kontrolu. U každého vstupu jde o jeden úplný průchod s rotací pořadí. Procenta jsou vůči kontrole na stejném vstupu. Čas a objem vždy zahrnují i malá nezměněná těla. Propustnost je počet MiB původního obsahu za sekundu komprese. Windows ani běh bez podpory nativních instrukcí tohoto stroje zde nejsou měřeny.

U W06 připadlo na jinou cestu 99 z 1 483 těl, tedy 955 216 979 B z 1 061 991 336 B rozbaleného obsahu. Maximum za celý proces s úrovněmi na tomto vstupu bylo 339,4 MiB. U W61 připadlo na jinou cestu 590 z 4 633 těl, tedy 6 606 218 196 B z 6 809 313 150 B rozbaleného obsahu. Maximum za celý proces s úrovněmi na tomto vstupu bylo 369,1 MiB. U žádného těla nebylo potřeba druhé kolo alokace. Z maxima celého procesu nelze oddělit špičku jednotlivé úrovně.

**Výběr vyšel na obou vstupech na libdeflate 6.** U W61 se objem těl snížil o 27 727 093 B, CPU komprese o 55,40 % a čas komprese o 16,32 %. Na W06 však stejná volba objem zvýšila o 2 429 926 B. Úroveň 7 vytvořila na W61 ještě menší těla, ale komprese trvala o 20,09 % déle. Celý korpus W61 obsahuje i těla ze starších týdnů. Vzorky proto nelze chápat jako dvě nezávislé kariéry.

V měření korpusu se nezapisuje změněná databáze. Nelze z něj vyvozovat cenu celého Save ani uzavřít kompatibilitu nově zapsaného souboru při úplném Replay.

## Reprodukce laboratorního měření

Začněte s původním checkoutem `a67574fa6` v `T`, s uzavřenými FAX kopiemi z [referenčního běhu](GEN2_DEEP_LAB_20261229.md) v `D` a s odpovídajícím nativním modulem. `LAB` je checkout této větve. Kód níže patří do samostatného dočasného adresáře `P`. Ponechte zapnuté kontroly interpretu. Použitá knihovna je `libdeflate0:amd64 1.23-2` ze systémového obrazu. Sonda před načtením vyžaduje stejný SHA-256 knihovny. Používá synchronní rozhraní C, explicitní velikosti vstupů i výstupů, jednoho vlastníka a uvolnění zdrojů při ukončení. Místní úroveň neovlivní zápis do žádné běžné kariéry.

```bash
set -eu
P=$(mktemp -d)
export PYTHONPATH="$T/src:$T:$LAB" PYTHONHASHSEED=0 SQUASH_GEN2_PROFILE=fast
export BETA_ENGINE_MATCH_WORKERS=0 SQUASH_GEN2_MATCH_WORKERS=0
export SQUASH_GEN2_ARCHIVE_READERS=0 SQUASH_GEN2_MAX_READERS=1 SQUASH_GEN2_SLOT_WORKERS=1
cd "$T"
```

Uložte následující skripty pod uvedenými jmény. Knihovna samotná se nepřibaluje. Před měřením jsme ověřili 21 syntetických vstupů včetně vnitřních nul a nekomprimovatelných dat na všech dvanácti úrovních. Všech 252 kombinací se opakovaně komprimovalo stejně a prošlo kontrolou jediného úplného proudu a přesnou rovností po rozbalení. Zvlášť jsme zkontrolovali hranici 1 MiB, odmítnutí použití po uvolnění či z jiného vlákna a opakování s větším výstupním prostorem. Nejde o bezpečnostní audit knihovny.

<details>
<summary>lab_deflate.py</summary>

```python
"""Linux-only experiment using the installed libdeflate 1.23 zlib writer."""
from contextlib import contextmanager, ExitStack
from pathlib import Path
import ctypes as c
import hashlib
import threading

LIB = Path("/lib/x86_64-linux-gnu/libdeflate.so.0")
LIB_DIGEST = "1f21f19cb8406b030cdf01b598ff399e084618e53164b56c813d8c2cd6e88aca"
if hashlib.sha256(LIB.read_bytes()).hexdigest() != LIB_DIGEST:
    raise RuntimeError("The reference library is required for this measurement")
api = c.CDLL(str(LIB))
ptr, size = c.c_void_p, c.c_size_t
allocate = api.libdeflate_alloc_compressor
allocate.argtypes, allocate.restype = [c.c_int], ptr
release = api.libdeflate_free_compressor
release.argtypes, release.restype = [ptr], None
bound = api.libdeflate_zlib_compress_bound
bound.argtypes, bound.restype = [ptr, size], size
encode = api.libdeflate_zlib_compress
encode.argtypes, encode.restype = [ptr, c.c_char_p, size, ptr, size], size

@contextmanager
def providers(levels, original, minimum=1 << 20):
    """Reuse one encoder per level in a single caller. The normal level is 6."""
    with ExitStack() as lifetime:
        pool, counts = {}, {}
        owner = threading.current_thread()
        for level in levels:
            if type(level) is not int or not 1 <= level <= 12 or level in pool:
                raise ValueError(level)
            unit = allocate(level)
            if not unit:
                raise MemoryError("No compressor")
            lifetime.callback(release, unit)
            pool[level] = unit
            counts[level] = dict(calls=0, raw=0, packed=0, retries=0)
        def compress(raw, key):
            if not pool or threading.current_thread() is not owner:
                raise RuntimeError("Single caller only during the probe")
            if key == 6 or len(raw) < minimum:
                return original(raw, 6)
            if type(raw) is not bytes:
                raise TypeError("Expected bytes")
            unit, row = pool[key-100], counts[key-100]
            limit = bound(unit, len(raw))
            capacity = min(limit, max(4096, (len(raw)+3)//4))
            while True:
                buf = c.create_string_buffer(capacity)
                n = encode(unit, raw, len(raw), buf, capacity)
                if 0 < n <= capacity:
                    row["calls"] += 1
                    row["raw"] += len(raw)
                    row["packed"] += n
                    return buf[:n]
                if n != 0 or capacity == limit:
                    raise RuntimeError("Compression failed")
                row["retries"] += 1
                del buf
                capacity = limit
        try:
            yield compress, counts
        finally:
            pool.clear()
```

</details>

<details>
<summary>check_deflate_api.py</summary>

```python
"""ABI and envelope smoke, only synthetic and single-threaded."""
from lab_deflate import providers
import zlib,random,hashlib
if not __debug__:raise SystemExit('Checks required')
rng=random.Random(2030001)
corpus=[b'',b'\x00',b'a'*512,bytes(range(256))*257,('Příliš žluťoučký kůň.'*288).encode()]
for n in (4095,4096,4097,16387,65536,1048575,1048576,1048577):
    corpus.extend([rng.randbytes(n),b'x'*n])
levels=tuple(range(1,13))
tested=0
with providers(levels,zlib.compress,0) as (compress,counters):
 for item in corpus:
  assert compress(item,6)==zlib.compress(item,6)
  for level in levels:
    body=compress(item,100+level)
    reader=zlib.decompressobj()
    assert reader.decompress(body)+reader.flush()==item
    assert reader.eof and not reader.unused_data and not reader.unconsumed_tail
    assert compress(item,100+level)==body
    tested+=1
 for ctr in counters.values():
    assert ctr['calls']==2*len(corpus) and ctr['retries']>=8
with providers([5],zlib.compress) as (compress,counters):
 for raw in corpus:
    body=compress(raw,105)
    if len(raw)<1<<20:assert body==zlib.compress(raw,6)
    assert zlib.decompress(body)==raw
 assert counters[5]['calls']==4
try:compress(b'x'*1050000,105)
except RuntimeError:pass
else:raise AssertionError('After release')
from concurrent.futures import ThreadPoolExecutor
with providers([5],zlib.compress) as (compress,counts):
 with ThreadPoolExecutor(1) as pool:
    try: pool.submit(compress,b'x'*1100000,105).result()
    except RuntimeError:pass
    else:raise AssertionError('Thread reuse')
for bad in ([-1],[None],[2,2],[0],[13]):
 try:
    with providers(bad,zlib.compress):pass
 except ValueError:pass
 else:raise AssertionError(bad)
print('libdeflate API exact checks',tested, 'levels',len(levels),'corpus',len(corpus),'threshold',counters)
```

</details>

<details>
<summary>libscreen.py</summary>

```python
"""Use the existing L5 sweep. 6 = current, 100+n = libdeflate n from 1 MiB."""
from lab_deflate import LIB_DIGEST, providers
from tools import bench_fax_v03_full_season as fax
from tools.gen2_perf_lab.fax_window import _private
from tools import measure_gen2_blob_compression_20261222 as old
from tools.gen2_benchmark_memory import peak_rss_kib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json, sys, os, hashlib, platform, zlib, time
fax.configure_benchmark_runtime()
from beta_engine.experiment_gen2 import threaded_deflate as td
profile = os.environ["SQUASH_GEN2_PROFILE"]
if not __debug__ or profile != "fast" or os.getenv(td.FLAG) != "1" or td._cpu_budget() != 2:
    raise RuntimeError("Require two CPUs, threaded zlib and enabled checks")
levels = tuple(map(int, sys.argv[2:]))
source = Path(sys.argv[1])
with _private(source,None) as (copy,digest):
    before = time.perf_counter(),time.process_time()
    with providers(levels, td.compress, td.MIN_BYTES) as (compress, counts):
        with patch.object(old,"zlib",SimpleNamespace(compress=compress)), patch.object(
            old,"LEVELS",(6,)+tuple(100+k for k in levels)
        ):
            stats = old.sweep(copy)
            selected = old.select_level(stats)
    wall,cpu = time.perf_counter()-before[0],time.process_time()-before[1]
    with copy.open("rb") as f:
        assert hashlib.file_digest(f,"sha256").hexdigest()==digest
assert stats["levels"]["6"]["body_bytes"]==stats["stored_body_bytes"]
assert all(x["calls"]>0 for x in counts.values())
print(json.dumps(dict(schema="gen2.lab.zlib_providers.v1",source_sha256=digest,trial=stats,
    selected=selected,counts=counts,levels=levels,library_sha256=LIB_DIGEST,
    thresholds=dict(max_body_growth=old.MAX_BODY_GROWTH,min_compression_cpu_gain=old.MIN_COMPRESSION_CPU_GAIN,
        max_inflate_cpu_growth=old.MAX_INFLATE_CPU_GROWTH),profile=profile,affinity=sorted(os.sched_getaffinity(0)),
    thread_min_bytes=td.MIN_BYTES,part_bytes=td.PART_BYTES,python=platform.python_version(),zlib=zlib.ZLIB_RUNTIME_VERSION,
    peak_kib=peak_rss_kib(),wall=wall,cpu=cpu),indent=2,sort_keys=True))
```

</details>

```bash
taskset -c 2 python "$P/check_deflate_api.py"
taskset -c 0,4 python "$P/libscreen.py" "$D/66/fax.sqlite" 3 4 5 6 7 8 9 > "$P/w06.json"
taskset -c 0,4 python "$P/libscreen.py" "$D/121/fax.sqlite" 6 7 > "$P/w61.json"
```
