# Generation II – úplný Replay s výpočetními přepínači

**Experiment k issue #2480, 30. prosince 2026.** Přepínače níže nemění žádné výchozí chování ani žádnou bránu.
Dvě úspory, které běží i bez přepínačů, popisuje [GEN2_PHASE2_REPLAY_LIMITS_20261230.md](GEN2_PHASE2_REPLAY_LIMITS_20261230.md).
Bez databází, jmen hráčů a lokálních cest.

`internal audit` přehraje kariéru od první revize a každou revizi porovná s uloženou. Profil `fast`
záměrně zahodí, aby důkaz nezávisel na tom, jak se kariéra hrála. Jednotlivě nastavené přepínače ale
platí dál. Čtyři z nich jen rychleji nebo úsporněji počítají totéž a žádnou kontrolu nevynechávají:

| Přepínač | Co dělá | Co zůstává |
|---|---|---|
| `SQUASH_GEN2_CPP_CANONICAL=on` | kanonický text píše kompilovaný modul | stejné bajty, otisky se počítají znovu |
| `SQUASH_GEN2_STEP_GC_PAUSE=1` | automatický úklid paměti až mezi kroky (příkaz `audit` ho od CP-034 zapíná sám, `0` vypne) | žádná hodnota se nemění |
| `SQUASH_GEN2_SHARED_FIELD_SETS=1` | stejné množiny názvů polí drží jen jednou | jen úspora paměti |
| `SQUASH_GEN2_COMPACT_HISTORY=1` | stejné hodnoty rozehraného okna drží jen jednou | jen úspora paměti, jednomu procesu ji sníží na polovinu, bez něj tři přesáhnou 8 GiB |

```
SQUASH_GEN2_CPP_CANONICAL=on SQUASH_GEN2_STEP_GC_PAUSE=1 \
SQUASH_GEN2_SHARED_FIELD_SETS=1 SQUASH_GEN2_COMPACT_HISTORY=1 \
  python -m beta_engine.experiment_gen2.internal audit CAREER.sqlite --run RUN --branch BRANCH --workers 3
```

`--workers` rozdělí kariéru na souběžné úseky, důkaz zůstává stejný (`GEN2_REPLAY_SEGMENTS_20261224.md`).
Bez něj běží jeden proces.

Nejdřív sestavte modul: `python tools/build_gen2_canonical.py`. Bez něj běží příkaz v Pythonu.

`NATIVE_MATCH_RNG=1` tu nic nepřidá. Replay náhodná čísla i sportovní matematiku počítá vždy v Pythonu,
takže nezávislost na kompilovaných číslech zůstává.

## Čeho se to vzdává

Když kompilovaný zápis textu použije hra i audit, společná chyba modulu by se v porovnání neukázala.
Audit bez přepínačů ji ukáže, protože počítá v Pythonu. Proto:

- **rychlá varianta** pro běžnou kontrolu kariéry, po obnově ze zálohy nebo při vývoji,
- **varianta bez přepínačů** jako rozhodující důkaz, hlavně po změně modulu.

Přepínače, které v Replay znovu používají výsledky prokázané jinde, sem nepatří. Otisk a body dohraného turnaje si
Replay od CP-034 pamatuje sám, ale jen z vlastního výpočtu a s porovnáním celého obsahu při každém použití.

## Měření

Jedna sezona FAX, 1 040 hráčů, `sport-rng.v3`, 629 kroků, 5 258 zápasů. Linux, Xeon 2,30 GHz, 4 CPU, 16 GiB,
CPython 3.12.3. Každý řádek je jeden běh. Vždy souhlasilo všech 629 revizí, `anchor` byl `not-used`.

| Kód | Přepínače | Procesy | Čas | Proti `buuk` | Špička paměti |
|---|---|---:|---:|---:|---:|
| `buuk` `a67574fa6` | žádné | 1 | 2 531 s (42 min) | – | 6 026 MiB |
| `fe018254f` | kompilovaný zápis, pauza úklidu | 1 | 1 147 s (19 min) | −55 % | 5 946 MiB |
| totéž s novým výpočtem zápasu `c5a9358c` | stejné | 1 | 1 011 s (17 min) | −60 % | 5 829 MiB |
| spojená větev `24abe47a1` | navíc sdílené množiny polí a `COMPACT_HISTORY` | 1 | 972 s (16 min) | −62 % | **2 928 MiB** |
| spojená větev `24abe47a1` | navíc sdílené množiny polí | 3 | 380 s | −85 % | 8 609 MiB, celý strom |
| **spojená větev `24abe47a1`** | navíc `COMPACT_HISTORY` | 3 | **390 s (6,5 min)** | **−85 %** | **5 994 MiB, celý strom** |

U jednoho procesu běžely na dalších jádrech testy a paměť je špička RSS. U tří procesů neběželo nic jiného
a paměť je součet PSS. Windows a stroj s 8 GiB měřené nejsou.

## Odebrání

Není co odebírat. Dokument popisuje existující přepínače a příkaz.
