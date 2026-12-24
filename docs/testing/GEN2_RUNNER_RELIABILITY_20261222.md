# Gen II — spolehlivost měření na hostovaných runnerech (22. 12. 2026)

**Experiment / HOLD.** Product owner upozornil na rozdílný výkon přidělovaných
GitHub runnerů. Nejde o změnu sportovního enginu nebo rozhodnutí o merge.

## Jak interpretovat výsledky

- Absolutní čas z jiného GitHub jobu, dne, image, nastavení workerů nebo jiné
  konfigurace portfolia není důkaz rychlejšího enginu. Ani stejný název CPU
  negarantuje stejný výkon (sdílené zdroje, takt, kvóty, I/O, throttling).
- Primární důkaz efektu je stejný benchmark ve stejném jobu, s přesně
  pinovanými stromy, stejným workloadem a shodou uložených výsledků.
  Jeden pár A/B neodhaduje rozptyl. U malých zisků a regresí použít ABBA
  nebo BAAB na jednom runneru (časové mediány, všechny jednotlivé vzorky).
  Drahý celosezónní pár opakovat až při skutečné potřebě.
- A/A přes dva nezávisle přidělené runnery měří přirozený rozdíl na stejném
  zdroji, nikoli změnu výkonu enginu. Dva runnery nejsou statistický odhad
  všech možných GitHub runnerů. Neopravovat výsledky mechanickým dělením
  referenčním číslem: engine má jiný profil CPU, paměti, úložiště a cache.
- Odděleně uvádět wall time, CPU time (a jeho rozsah), RSS, DB/WAL, počet
  zápasů, příkazů a edic, konfiguraci a přesný SHA. Cgroup CPU time může
  zahrnovat další procesy ve stejné cgroup; nejde o čistý engine CPU.

## Nový nástroj

`tools/gen2_benchmark_runner.py` zaznamenává allowlist metadat: model CPU,
logické/afinitní CPU, známou efektivní v2 cgroup CPU/RAM kvótu, fyzickou
paměť, image, architekturu, Python/zlib/SQLite a volný disk. Nezapisuje
hostname, IP, sériová čísla, lokální cesty ani libovolné environment proměnné.
Pokud kvótu nelze zjistit nebo není konečná, ponechá hodnotu null.

Před a po každé měřené simulaci samostatně měří tři krátké, syntetické,
deterministické kotvy (Python aritmetika, zlib + SHA-256, 64 SQLite WAL/FULL
transakcí s checkpointem do dočasného souboru), každou třikrát. Reportuje
vzorky i mediány wall/CPU, rozsah driftu a dostupné přírůstky cgroup
`cpu.stat`. Nejdou do engine časů. Varovné heuristiky: 10 % spread pro
Python/zlib, 25 % pro SQLite. Chybějící nebo nestabilní telemetrie je
výslovně označena, parity se tím neruší, výkonová evidence zůstává nejistá.
Samotné kotvy nejsou korekční koeficient pro engine.

Připojeno do budoucích full-four, feeder a compression harnessů. U
compression výchozí ohraničení zahrnuje i corpus sweep mimo engine wall
time; srovnávat jeho cgroup deltu pouze s touto kvalifikací. Early feeder
harness navíc přijímá `--order ABBA` nebo `--order BAAB`.
Dříve spuštěné pinované joby se nemění a chybějící kalibraci nelze domyslet
zpětně.

## Pilot A/A

Dva matrix joby checkoutují přesně stejný commit, Python a dependencies,
se stejnou native C++ konfigurací a jedním workerem (1040 hráčů, seed
2030001, target ordinal 66, 458 zápasů, 115 Saved příkazů). Reuse existujícího
testu, který už prokázal přesnou shodu příkazů na tomto workloadu. Každý job
vytvoří vlastní dočasný syntetický Run. Agregátor vyžaduje stejný digest
kompletní sekvence Saved hlav/kořenů a receiptů + finálního stavu a stejný
workload/config. Vydá rozdíl jednotlivých časů a poměr pomalejšího k
rychlejšímu, bez označení za zrychlení. Data kariéry ani detailní identity
se neuploadují.

## Dosavadní časy

- #2358 první dvě změny, same-job full FAX: S1 2315,93 → 1840,47 s
  (−20,53 %), 5258 zápasů, shoda týdenních Saved hranic. Jeden pár, bez
  zpětně vymyšlených runner kotev.
- #2361 same-job early FAX: 426,01 → 423,54 s (−0,58 %), 866 zápasů,
  přesná shoda všech 159 příkazů a DB velikosti, 113 regresí prošlo.
  Úspora počtu rekonstrukcí 985 → 638 v zápasových slotech je strukturální;
  desetiny procenta wall time zatím nejsou důvodem k samostatnému merge.
- #2360 a #2362: nezaměňovat probíhající pinované benchmarky za pilot A/A;
  výsledky posoudit až po doběhnutí. Jiný nezávislý multi-season benchmark
  má odlišný base/horizon a není přímo srovnatelný.
