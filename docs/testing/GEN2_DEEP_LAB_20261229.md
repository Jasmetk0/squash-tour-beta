# Gen II · výkonnostní laboratoř nad #2478 · 29. 12. 2026

**Pouze pro interní review, HOLD.** Předání pro Radima, koordinátora a Claude.
Základ [buuk po #2478](https://github.com/Jasmetk0/squash-tour-beta/commit/a67574fa6f28b89820ff3126b68d9f07d05cae7f),
strom `396870afe616931b87678a0bad18e4f2426f156a`. Platí [#2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476)
a Master v90 §§17.7–8, 24.1, 31.18, 31.41 a 36. Žádné rozhodnutí o nasazení.
Výchozí logical-week.v2, historická pravidla, atributy, populace, ATP a požadavky na úplné logy zůstávají v platnosti.

## Výběr nástrojů

- [#2468](GEN2_HISTORY_COST_20261226.md) i [navazující změny](GEN2_PHASE_II_20261227.md) jsou součástí základu. Zachováváme existující FAX runner, L5, časovače, audit a ověřování v3.
- Z `perf/deep-lab-0320f712-20261228@e9eaed039` je převzata sonda distribuce RNG a zápasů s doplněním skutečného volání ze slotu a kontextu nativního zapisovače. Z měření obnovy používáme práci s I/O, profil a Fork včetně prvního otevření dítěte. Do kontrol patří i celá zděděná linie.
- Z `codex/storage-lab-2476-0320f712@4297c6753` vychází rozlišení fyzických a logických bajtů a práce nad uzavřenou kopií. Syntetické JS modely, nový formát, index ani postupy #2469/#2470 nejsou součástí enginu. [#2463](https://github.com/Jasmetk0/squash-tour-beta/pull/2463) slouží jen k formulaci hypotéz. Žádný externí kód ani aktiva.
- SQLite, WAL, ZIP a sportovní logy zůstávají lokální. Publikujeme agregáty, počty a otisky. Žádné nové runtime závislosti ani zásah do CI.

## Měřicí podmínky

Linux x86-64, AMD EPYC 9V74, kvóta 4 CPU, cpuset 0–4, 16 GiB cgroup bez swapu. Před startem 28 063 MiB volného disku. CPython 3.12.14, Pydantic 2.14.2, pydantic-core 2.50.2, SQLite 3.53.1, zlib 1.3.2, GCC 14.2.0. Lokální build základny má SHA-256 `0600a9d4d1a15da6a1e1d9ac0424ec42b083d373c2590f59155265eace38f93a`. Zapisovač zaznamenal nenulové počty modelů. Na tomto sestavení je dostupný nativní RNG, aritmetika Q160 ve v3 používá Python.

V čistém prostředí s balíky z `.github/requirements/fast-ci-linux.lock.txt` použijte prázdný soukromý adresář v proměnné `D`. Pracujte na lokálních vygenerovaných kopiích. Shodné CPU nastavení je důležité i pro fyzické porovnání, protože zlib dělí velká těla na části až od dvou dostupných CPU.

```bash
export PYTHONPATH=src:. PYTHONHASHSEED=0 BETA_ENGINE_MATCH_WORKERS=0
export SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_MAX_READERS=1
export SQUASH_GEN2_MATCH_WORKERS=0 SQUASH_GEN2_ARCHIVE_READERS=0 SQUASH_GEN2_SLOT_WORKERS=1
python tools/build_gen2_canonical.py
python tools/build_gen2_canonical.py --check
for target in 65 66 71 79
do
  taskset -c 0,4 python -m tools.bench_fax_v03_full_season --sport-rng-v3 --open-next-season \
    --db "$D/fax.sqlite" --target-ordinal "$target" --no-reopen-check --json-out "$D/$target.json" || exit 1
  mkdir "$D/$target" && cp "$D/fax.sqlite" "$D/fax.meta.json" "$D/$target/" || exit 1
done
```

## První úseky na nezměněném základu

[FAX v0.3, agregáty po týdnech](../../tools/gen2_perf_lab/results/20261229/fax) · 1 040 hráčů, seed 2030001, rok 2030, W61, offset 37, 75 řádných edic a Finals. Explicitní sport-rng.v3 a sport-math.v3.candidate.1. Každý řádek začíná v novém procesu. Výsledek patří k prvnímu okamžiku uvedeného týdne. Časy zahrnují otevření a Save po každém příkazu. Sloty zahrnují vlastní Save, sloupec Save je průřez všemi typy příkazů. Součty by část práce započetly dvakrát.

| Otevřeno | Nové zápasy | Celkem | Wall s | CPU s | Sloty s | Save s | Peak MiB | DB po checkpointu B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| W05 včetně S0 | 276 | 276 | 100,38 | 107,61 | 28,11 | 12,34 | 722 | 129 224 704 |
| W06 | 182 | 458 | 27,86 | 28,87 | 19,12 | 1,67 | 617 | 149 417 984 |
| W11 | 629 | 1 087 | 119,24 | 123,33 | 73,96 | 6,71 | 1 248 | 226 304 000 |
| W19 | 826 | 1 913 | 168,61 | 171,35 | 93,26 | 11,71 | 2 402 | 340 688 896 |

Řádky jsou jednotlivé průchody na sdíleném stroji. Na ostatních jádrech běžely nezávislé sondy. Bez vyprázdnění OS cache. `worker` v JSON zahrnuje i start interpreteru a importy. `benchmark.totals` měří tělo benchmarku, procesové CPU včetně vláken a nejvyšší RSS procesu. Nuly u vypnutého opětovného otevření a auditu znamenají neměřeno. Samostatná akceptace vyžaduje celé Finals, přechod sezony, Restart, Restore a Replay.
