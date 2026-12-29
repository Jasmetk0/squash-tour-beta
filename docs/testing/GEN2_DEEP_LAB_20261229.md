# Gen II · výkonnostní laboratoř nad #2478 · 29. 12. 2026

**Pouze pro interní review, HOLD.** Předání pro Radima, koordinátora a Claude.
Základ [buuk po #2478](https://github.com/Jasmetk0/squash-tour-beta/commit/a67574fa6f28b89820ff3126b68d9f07d05cae7f),
strom `396870afe616931b87678a0bad18e4f2426f156a`. Platí [#2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476)
a Master v90 §§17.7–8, 24.1, 31.18, 31.41 a 36. Žádné rozhodnutí o nasazení.
Výchozí logical-week.v2, historická pravidla, atributy, populace, ATP a požadavky na úplné logy zůstávají v platnosti.

[**Konečné předání a pořadí integrace**](GEN2_LAB_HANDOFF_20261229.md) · [osm nepřerušených FAX průchodů](GEN2_LAB_LIVE_20261229.md) · [cílené testy a otevřené regrese](GEN2_LAB_REGRESSION_20261229.md).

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
for target in 65 66 71 79 92 105
do
  taskset -c 0,4 python -m tools.bench_fax_v03_full_season --sport-rng-v3 --open-next-season \
    --db "$D/fax.sqlite" --target-ordinal "$target" --no-reopen-check --json-out "$D/$target.json" || exit 1
  mkdir "$D/$target" && cp "$D/fax.sqlite" "$D/fax.meta.json" "$D/$target/" || exit 1
done
for target in 121 122
do
  taskset -c 0,4 python -m tools.bench_fax_v03_full_season --sport-rng-v3 --open-next-season \
    --db "$D/fax.sqlite" --target-ordinal "$target" --json-out "$D/$target.json" || exit 1
  mkdir "$D/$target" && cp "$D/fax.sqlite" "$D/fax.meta.json" "$D/$target/" || exit 1
done
PYTHONHASHSEED=337 taskset -c 0,4 python -m tools.gen2_perf_lab.fax_window "$D/122/fax.sqlite" \
  --reports "$D/121.json" "$D/122.json"
```

Uložené JSON obalují původní report v klíči `benchmark`. Pro kontrolu `--reports` použijte přímo původní soubory z příkazů výše. Na původním checkoutu lze zpřístupnit laboratorní nástroje přidáním cesty k jejich checkoutu **na konec** `PYTHONPATH`, například `src:.:/cesta/k/laboratori`. Ponechte původní zdroje, jejich kompilovaný modul a původní runner na prvních místech.

## Úseky na nezměněném základu

[FAX v0.3, agregáty po týdnech](../../tools/gen2_perf_lab/results/20261229/fax) · 1 040 hráčů, seed 2030001, rok 2030, W61, offset 37, 75 řádných edic a Finals. Explicitní sport-rng.v3 a sport-math.v3.candidate.1. Každý řádek začíná v novém procesu. Výsledek patří k prvnímu okamžiku uvedeného týdne. Časy zahrnují otevření a Save po každém příkazu. Sloty zahrnují vlastní Save, sloupec Save je průřez všemi typy příkazů. Součty by část práce započetly dvakrát.

| Otevřeno | Nové zápasy | Celkem | Wall s | CPU s | Sloty s | Save s | Peak MiB | DB po checkpointu B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [W05 včetně S0](../../tools/gen2_perf_lab/results/20261229/fax/w05.json) | 276 | 276 | 100,38 | 107,61 | 28,11 | 12,34 | 722 | 129 224 704 |
| [W06](../../tools/gen2_perf_lab/results/20261229/fax/w06.json) | 182 | 458 | 27,86 | 28,87 | 19,12 | 1,67 | 617 | 149 417 984 |
| [W11](../../tools/gen2_perf_lab/results/20261229/fax/w11.json) | 629 | 1 087 | 119,24 | 123,33 | 73,96 | 6,71 | 1 248 | 226 304 000 |
| [W19](../../tools/gen2_perf_lab/results/20261229/fax/w19.json) | 826 | 1 913 | 168,61 | 171,35 | 93,26 | 11,71 | 2 402 | 340 688 896 |
| [W32](../../tools/gen2_perf_lab/results/20261229/fax/w32.json) | 1 043 | 2 956 | 204,92 | 209,92 | 124,01 | 15,40 | 1 346 | 500 883 456 |
| [W45](../../tools/gen2_perf_lab/results/20261229/fax/w45.json) | 1 477 | 4 433 | 324,47 | 334,34 | 194,46 | 20,54 | 2 936 | 722 874 368 |
| [W61](../../tools/gen2_perf_lab/results/20261229/fax/w61.json) | 810 + 15 | 5 258 | 441,65 | 463,20 | 123,47 | 14,61 | 1 962 | 863 637 504 |
| [S2 W01](../../tools/gen2_perf_lab/results/20261229/fax/s2w01.json) | 0 | 5 258 | 194,25 | 207,78 | 0,00 | 0,23 | 1 425 | 865 845 248 |

Řádky jsou jednotlivé průchody na sdíleném stroji. Na ostatních jádrech běžely nezávislé sondy. Bez vyprázdnění OS cache. `worker` v JSON zahrnuje i start interpreteru a importy. `benchmark.totals` měří tělo benchmarku, procesové CPU včetně vláken a nejvyšší RSS procesu. Nuly u vypnutého opětovného otevření a auditu znamenají neměřeno. Samostatná akceptace vyžaduje celé Finals, přechod sezony, Restart, Restore a Replay.

Celkem 1 581,38 s wall a 1 646,40 s CPU za osm průchodů včetně opakovaných otevření a dvou závěrečných obnov. Na 304 slotů připadá 656,38 s včetně jejich Save. Součet Save všech 629 příkazů je 83,20 s. Nativní čítače registrují 18 107 217 volání pro 45 365 822 871 B serializace v těchto průchodech. Jde o opakované kódování i pro výpočty a ověření, objem se liší od velikosti uložené historie.

- Před W61 bylo 14 456 MiB dostupné paměti po započtení čisté uvolnitelné cache a 21 477 MiB na disku. Dohled hlídal 12 000 MiB na proces, rezervu 1 750 MiB paměti a 2 150 MiB disku. Systém nezaznamenal OOM. Tato čísla nejsou zárukou pro cílový počítač s 8 GB.
- W55 vyžadoval 80,69 s na přijetí účastníků a 3,06 s na samotných pět slotů Finals. Úplná data potvrzují 75 řádných edic, 5 243 řádných zápasů, 8 hráčů Finals a 12 + 3 zápasy. Pro přírůstek Finals používejte `weeks[].finals_matches` a pro celkový stav `sporting_counts.finals_matches_played`. Historický diagnostický údaj `diagnostic_finals_matches_played_this_session` je v tomto runneru pevně nulový.
- Na W61 trvalo opětovné otevření 82,73 s, audit 14,22 s, kopie SQLite 2,64 s a Restore k `rev-000614` 22,32 s. Na S2 W01 stejná posloupnost zabrala 74,02 / 14,77 / 3,92 / 17,28 s. Zde se znovu otevírá runtime v témže procesu. Příkaz přechodu sezóny trval 1,67 s. Většinu času posledního procesu tvoří ověřování a opětovné otevření kariéry.

## Měření na uzavřené kopii

[Match Engine a RNG](GEN2_MATCH_PROFILE_20261229.md) pokrývají skutečný vstup ze slotu a nezávislou kontrolu úplných výstupů. Zdrojem níže je soubor vzniklý v kroku 66. Nástroje pro čtení vyžadují soukromou ukončenou databázi, bez WAL či žurnálu. Pro každý příkaz vzniká nový proces. Kopie, kontrola otisku a ověření linie leží mimo vlastní měřený interval.

```bash
taskset -c 1,2 python -m tools.gen2_perf_lab.checkpoint "$D/66/fax.sqlite" corpus
taskset -c 1,2 python -m tools.gen2_perf_lab.checkpoint "$D/66/fax.sqlite" audit
```

[První průchod W06](../../tools/gen2_perf_lab/results/20261229/storage/corpus-w06.json) prošel všech 1 483 unikátních fyzických těl tabulky `l5_blobs`. Zahrnuje i data mimo checkpoint. Nekombinuje se s časem Save. Z 1 061 991 336 B původních dat vzniklo 148 044 950 B zlib. Všechna těla při stejné afinitě a úrovni 6 vyšla shodně, největší mělo po rozbalení 63 638 774 B. SQLite je tu čtení podle klíče s teplou cache, nejde o rychlost fyzického disku.

| Operace | Wall s | CPU s | MiB/s podle vstupu či výstupu |
|---|---:|---:|---:|
| SQLite, komprimovaný vstup | 0,138 | 0,138 | 1 024,8 |
| Rozbalení, ověření SHA-256 a UTF-8, původní bajty | 3,621 | 3,596 | 279,7 |
| Komprese z původních bajtů | 11,152 | 20,284 | 90,8 |

V [samostatném auditu W06](../../tools/gen2_perf_lab/results/20261229/storage/audit-w06.json) se kontrolovala hlava `rev-000115` s 87 událostmi. Bylo nutné přečíst 153 těl o 900 930 817 B po rozbalení. Tento úsek na základu zabral 2,714 s wall a 4,243 s CPU. Špička procesu dosáhla 332,7 MiB. [Párové srovnání čtenářů](GEN2_STREAMED_CHECKPOINT_20261229.md) používá další opakování na stejném zdroji.

[Celé W61](../../tools/gen2_perf_lab/results/20261229/storage/corpus-w61.json) dává stejný obraz. Všech 4 633 jedinečných těl má po rozbalení 6 809 313 150 B, po kompresi 855 581 379 B, poměr 7,96 ku 1. Největší původní tělo má 73 134 646 B. Při shodné afinitě vzniklo všech 4 633 obalů bajtově identicky. Průchod zabral 93,33 s wall a 144,70 s CPU, peak procesu 211,6 MiB. Stejný příkaz `corpus` použijte na `"$D/121/fax.sqlite"`.

| Operace W61 | Wall s | CPU s | MiB/s |
|---|---:|---:|---:|
| SQLite, čtení těl podle klíče | 1,585 | 1,573 | 514,9 |
| Rozbalení a ověření původních dat | 26,862 | 26,667 | 241,7 |
| Komprese do zlib, úroveň 6 | 62,755 | 114,382 | 103,5 |

Komprese běží i ve vláknech, proto může CPU převýšit wall. Časy tří úseků vynechávají průchod seznamem klíčů, časovací a kontrolní kód. Měření je důvod soustředit se u Save na kompresi před zápisem, u otevření na tvorbu a validaci modelů. Samo o sobě neudává výkon studeného SSD ani cenu synchronního COMMIT.

Obě kopie srovnávejte na stejné sadě CPU. Příkaz `python -m tools.compare_gen2_saved left.sqlite right.sqlite --matches 458` porovnává řádky šesti tabulek včetně přesných komprimovaných těl, potom ověřuje integritu, autoritativní linii, checkpoint a fyzické logy. Použijte samostatné soubory z nezávislých průchodů. Porovnejte i vrácenou revizi a root s oběma výstupy runneru. Shodný logický stav s jiným komprimovaným obalem nesplňuje toto přísnější fyzické srovnání.

### Serializace skutečných modelů

[Rozpad každého Save](GEN2_LAB_SAVE_20261229.md) spojuje nezávislé časovače komprese, volání SQLite a převzetí stavu s počty skutečně vložených těl. Používá stejný FAX runner.

[W06, všechna čtyři měření](../../tools/gen2_perf_lab/results/20261229/storage/writer-w06.json) vznikla v pořadí Python, nativní, nativní, Python. Každý proces nejprve úplně otevřel stejnou kariéru s profilem `fast`. V intervalech kódování zpracoval 7 slotů a 2 přechody z aktivního okna, celkem 175 357 460 B. Po každé operaci mimo interval porovnal každý bajt proti znovu načtené a ověřené uložené události. V nativním průchodu zapsal všech devět modelů přímo. Jde o již existující schopnost základu.

| Operace | Průměr wall s | Průměr CPU s | Souhrnná propustnost MiB/s | Špičky procesů MiB |
|---|---:|---:|---:|---:|
| Python `model_dump` + kanonický JSON | 7,071 | 7,002 | 23,65 | 887,8 a 887,0 |
| Nativní zápis modelu | 0,935 | 0,928 | 178,86 | 817,6 a 820,4 |

RSS zahrnuje i otevření a následné porovnání. Propustnost dělí součet původních bajtů součtem časů kódování. Výsledek nevyjadřuje zrychlení celého enginu.

```bash
for writer in encode-python encode-native encode-native encode-python
do
  taskset -c 1,2 python -m tools.gen2_perf_lab.checkpoint "$D/66/fax.sqlite" "$writer" || exit 1
done
```

### Velikost aktivního okna a restart

[Skutečná druhá cesta do W19](../../tools/gen2_perf_lab/results/20261229/fax/windows.json) má stejný výchozí soubor W11 jako první běh a jiné rozdělení dalších týdnů. V kontrolním běhu navazují mezizastávky W13 a W18. Po W18 se uzavře velká část okna. Tím lze na stejném základu sledovat náklad otevření u téměř stejné délky historie.

| Stav při otevření | Zápasů | Uzavřených + aktivních událostí | Komprimované aktivní události B | Otevření L5 s |
|---|---:|---:|---:|---:|
| W05 | 276 | 78 + 1 | 1 208 130 | 3,25 |
| W06 | 458 | 78 + 9 | 19 678 426 | 11,45 |
| W11 | 1 087 | 95 + 25 | 52 824 029 | 26,94 a 38,03 |
| W13 | 1 314 | 95 + 41 | 78 196 897 | 47,06 |
| W18 | 1 857 | 95 + 81 | 141 547 503 | 70,32 |
| W19 | 1 913 | 183 + 1 | 1 209 917 | 9,09 |
| W32 | 2 956 | 244 + 9 | 17 575 247 | 20,08 |
| W45 | 4 433 | 340 + 13 | 34 157 192 | 33,71 |
| W61 | 5 258 | 424 + 1 | 1 207 783 | 76,04 |

Používáme `l5_runtime_timings.open` **následujícího** procesu. Start interpreteru, importy a načtení Admin projekce jsou mimo interval. Jednotlivé průchody závisejí na souběhu. Okno vysvětluje část ceny otevření. W61 s jednou aktivní událostí vyžaduje také kontrolu již uložených Finals. Na W19 se obě cesty shodují v kořeni, žebříčku, všech hodnotách šesti tabulek včetně obalů a 2 400 ověřených těl. SHA-256 celých souborů se liší. Následné porovnání všech 340 688 896 bajtů souboru našlo přesně dvě změny na pozicích 27 a 95 při číslování od nuly. Jde o [čítač změn a údaj version-valid-for v hlavičce SQLite](https://www.sqlite.org/fileformat2.html#the_database_header). V prvním souboru mají oba hodnotu 6, ve druhém 8. Celý zbytek souboru je totožný. Inventura obsahuje 102 018 rally, 202 123 záznamů času a stejný počet záznamů výdrže.

```bash
taskset -c 1,2 python -m tools.gen2_perf_lab.fax_window "$D/71/fax.sqlite" --target 73 --keep "$D/w13"
taskset -c 1,2 python -m tools.gen2_perf_lab.fax_window "$D/w13/fax.sqlite" --target 78 --keep "$D/w18"
taskset -c 1,2 python -m tools.gen2_perf_lab.fax_window "$D/w18/fax.sqlite" --target 79 --keep "$D/w19b"
python -m tools.compare_gen2_saved "$D/79/fax.sqlite" "$D/w19b/fax.sqlite" --matches 1913
```

`fax_window` používá produkční runner nad soukromou kopií. Otisk odpovědí pokrývá pro každý příkaz `[id revize, akce, kořen, canonical_hash(výsledek)]` v pořadí uložení. Časovač příkazu končí před tvorbou otisku odpovědi. Souhrn běhu ji zahrnuje. Hodnota `peak_kib` je maximum od spuštění procesu a některé operace probíhají uvnitř jiných. Pro kontrolu celé sezóny `--reports` měří samostatně otevření s kontrolou reportů, checkpoint včetně inventury fyzických logů, samostatný Replay od kořene a závěrečnou kontrolu neměnnosti a integrity SQLite.

### Samostatné starty Adminu a obnova

[Přepínání v témže procesu](GEN2_LAB_ADMIN_20261229.md) odhalilo, že po zavření zůstávala dosažitelná celá čtečka. Uvolnění jejího stavu snížilo špičku RSS ve všech 14 dvojicích, podle vstupu o 26,9 až 63,4 % v mediánu. Po předchozím zavření Adminu klesla špička při následné práci s W18 a W13 z 5 079 na 3 370 MiB. Sledujte i protichůdné změny času. Dvě otevření W18 s projekcí trvala o 9,1 % déle. Následující měření startu v novém procesu neměří tento efekt.

```bash
taskset -c 2 python -m tools.bench_gen2_recovery "$D/65/fax.sqlite" --age 9 --fork --replay
taskset -c 2 python -m tools.bench_gen2_recovery "$D/121/fax.sqlite" --open-only --mode profile
```

[Úvodní W05](../../tools/gen2_perf_lab/results/20261229/recovery/w05-initial.json) použilo stejný GCC a zdroje, lokální build laboratoře s otiskem `4ba23a7a…`. V úvodu se o CPU 2 dělily dvě úlohy. Jde o první orientační rozklad a kontrolu návaznosti. Opakování a přesné páry používají jeden totožný binární modul ze základny.

| W05, první průchod | Wall s | CPU s |
|---|---:|---:|
| Admin a první projekce | 5,85 + 1,27 | 2,83 + 0,60 |
| Opětovné otevření L5 ve stejném procesu | 2,48 | 1,23 |
| Kontrola checkpointu | 4,02 | 2,84 |
| K-27, audit historie | 4,75 | 2,35 |
| Replay od kořene, 104 příkazů | 133,20 | 105,38 |
| Restore o 9 revizí, včetně zápisu | 16,92 | 14,69 |
| Z toho zápis v transakci | 0,006 | 0,001 |
| Otevření obnovené větve | 10,55 | 9,08 |
| Fork | 0,010 | 0,001 |
| První otevření odvozené větve | 9,86 | 8,77 |

Špička 1 003 MiB za celý proces s Replay. Fork kontroluje nezměněný rodičovský stav, shodu zděděné linie, všechny komponenty, checkpoint, pořadí a týden dítěte. Otevření v témže procesu může využít procesní mezipaměť.

[Samostatný profil W61](../../tools/gen2_perf_lab/results/20261229/recovery/w61-profile.json) zachytil otevření Adminu na hlavním vlákně s `cProfile`, čítači SQL a GC. Uvnitř 114,89 s startu bylo 109,14 s v `verify_live_sources`, 105,33 s v sestavení důkazů Finals, 86,58 s ve skupinovém čtení zápasů a 80,69 s v 83 voláních `decode_event`. Validátory ověřily 1 470 výsledků v těchto událostech. Cena úvodní projekce byla dalších 1,28 s. Jde o vnořené profilované časy, nikoli odhad latence bez instrumentace. Čas generátorů může zahrnovat práci spotřebitele. Z čítačů čtení ani kumulativního času generátoru nelze odvodit dobu čekání na disk.

### Výchozí profil a cena pomocných procesů

[Samostatné ABBA měření stromu procesů](GEN2_LAB_WORKERS_20261229.md) na čtyřech CPU ukazuje význam rozdílu mezi jedním a všemi procesy. U W61 vybral profil `fast` tři pomocné čtenáře. První otevření v hlavním procesu trvalo 28,80 místo 72,27 s, přitom celá úloha spotřebovala o 15,0 % více CPU a vzorkovaná špička součtu PSS vzrostla z 1 244 na 2 741 MiB. U sedmi slotů W05 to bylo 10,25 místo 19,96 s, o 30,1 % více CPU za úlohu a 1 042 místo 578 MiB. Při dimenzování je třeba vzít v úvahu i potomky. Pro srovnání samotných úprav používáme stejné omezení procesů na obou stranách.

### Co brzdí běžný týden a co Finals

[Diagnostika velkých slotů](GEN2_LAB_SLOTS_20261229.md) rozlišuje vliv fronty, vláken a dělení JSON. Uvádí i data z opačného pořadí, cenu odmítnutí poškozených vstupů a přesnou příčinu rozdílu v čítačích zapisovače. Tyto změny do kandidáta nevstupují.

[Samostatné profily](../../tools/gen2_perf_lab/results/20261229/fax/profiles.json) používají stejný interpret, profil `fast` a CPU 1,2. V každém případě se cílová revize i kořen shodují s řádkem v nezávislém W61. Uvedené časy jsou vnořené a s režií profilování. Počty operací čerpáme z uložených příkazů, počty zápasů z ověřených výsledků. Samotné statistiky volání profileru nejsou účtenky Save.

| Zaznamenaný průchod | Wall s | CPU s | Nejvyšší RSS MiB |
|---|---:|---:|---:|
| W05 → W06, 11 příkazů včetně 7 slotů | 44,37 | 44,96 | 612 |
| Z toho příkazy slotů včetně Save | 31,66 | 32,26 | — |
| W55 → W56, 9 příkazů včetně 5 slotů | 160,83 | 150,24 | 1 536 |
| Z toho přijetí účastníků Finals | 120,21 | 112,26 | — |
| Z toho příkazy vlastních slotů Finals | 5,06 | 4,58 | — |

- W05. V `_apply_slot` uplynulo 25,74 s, z toho 20,03 s v `_simulate_slot_match` pro 182 zápasů. Vnitřní simulace 9 781 výměn zabrala 7,10 s. Přes celý týden ukázal profiler ve `flush` 1,52 s včetně 1,50 s v `threaded_deflate.compress`. Interval Save z časovače runneru činil 1,77 s. Úspora v kompresi nemůže sama odstranit většinu ceny simulace.
- W55. První `resolve-live-entry` vyžadoval při náhledu důkazy kvalifikace. V `native_finals_admission._build` bylo 119,79 s, v `checked_champions` 109,35 s a ve všech devíti příkazech dohromady v `decode_event` 107,23 s. Stejná cesta je drahá i při opětovném ověřování po otevření W61. Výkon samotných 15 zápasů Finals tento problém nevysvětluje.

```bash
taskset -c 1,2 python -m tools.gen2_perf_lab.fax_window "$D/65/fax.sqlite" --target 66 --profile
taskset -c 1,2 python -m tools.gen2_perf_lab.fax_window "$D/105/fax.sqlite" --target 115 --keep "$D/w55"
taskset -c 1,2 python -m tools.gen2_perf_lab.fax_window "$D/w55/fax.sqlite" --target 116 --profile
```

### Ověření dvou sestavení na celém týdnu

Po [izolovaných zápasech](GEN2_MATCH_TRIALS_20261229.md) následovalo [osm pokračování W05 → W06](../../tools/gen2_perf_lab/results/20261229/match/fax-window.json). A je GCC 14.2.0 s výpočtem Q160 v Pythonu. B je Zig 0.13.0 s nativní aritmetikou v3. Mění se překladač celého modulu, takže vliv samotné aritmetiky odděluje až test uvnitř jedné binárky ve zprávě o zápasech.

| Mediány | GCC | Zig | Změna B vůči A |
|---|---:|---:|---:|
| 7 slotů včetně Save, wall s | 23,40 | 20,86 | −10,9 % |
| Tytéž sloty, CPU s | 24,32 | 21,68 | −10,9 % |
| Celý průchod, wall s | 32,77 | 28,89 | −11,8 % |
| Celý průchod, CPU s | 33,50 | 29,79 | −11,1 % |
| Peak procesu MiB | 617,4 | 616,9 | −0,1 % |

Rozdíly slotů v jednotlivých párech jsou −29,9 %, +5,6 %, −17,1 % a +9,9 % wall. Zisk není konzistentní. Výchozí sestavení zůstává stejné. Všech osm průchodů i referenční W06 má stejné SHA-256 SQLite `25d59e52…`. Shoduje se i otisk všech 11 odpovědí a kořenů. Samostatné porovnání prvních dvou výstupů potvrdilo šest tabulek, 116 revizí, 115 příkazů, 1 483 ověřených těl, 458 zápasů, 23 574 rally a po 46 690 záznamech času a výdrže.

[Opakování stejného pořadí](../../tools/gen2_perf_lab/results/20261229/match/fax-window-repeat.json) již ukládá i skutečná rozhodnutí o výpočetní cestě. V každém běhu A bylo pozorováno 80 volání s Pythonem a v každém B 80 s nativním backendem. Jde o výběr backendu, počet zápasů zůstává 182. Další benchmark neběžel. Mezi druhým a třetím párem se obnovilo připojení k shellu a v posledním B vznikal pracovní strom. Všech osm pozorování zůstává v datech. Sloty 19,53 → 18,81 s wall (−3,7 %), 20,46 → 19,72 s CPU (−3,6 %), pokles ve třech ze čtyř párů. Celý průchod 27,89 → 26,34 s, peak 618,0 → 617,3 MiB. Shodné otisky binárních modulů v rámci ramen, příkazů a konečné SQLite mezi rameny. Velikost efektu je citlivá na zatížení.

Připravte dvě oddělené kopie základu podle postupu pro [překlady](GEN2_MATCH_TRIALS_20261229.md). Pro celý týden ponechte ve stromech i zdrojové FAX balíky. Spusťte z nové shell relace bez limitu paměti z mikrobenchmarku zápasů, s nastavením z úvodu. `D`, `GCC_TREE` a `ZIG_TREE` jsou absolutní cesty, `LAB` je checkout této větve.

```bash
set -eu
export PYTHONPATH="src:.:$LAB"
mkdir "$D/gcc-zig"
n=0
for arm in A B B A B A A B
do
  n=$((n+1))
  tree="$GCC_TREE"
  if [ "$arm" = B ]; then tree="$ZIG_TREE"; fi
  (cd "$tree" && taskset -c 1,2 python -m tools.gen2_perf_lab.fax_window \
    "$D/65/fax.sqlite" --target 66 --keep "$D/gcc-zig/$n-$arm") > "$D/gcc-zig/$n-$arm.json"
done
cd "$LAB"
python -m tools.gen2_perf_lab.pairs "$D"/gcc-zig/*.json
python -m tools.compare_gen2_saved "$D/gcc-zig/1-A/fax.sqlite" "$D/gcc-zig/2-B/fax.sqlite" --matches 458
```

[`pairs`](../../tools/gen2_perf_lab/pairs.py) vyžaduje osm samostatných JSON v uvedeném pořadí. Před porovnáním odmítne odlišnou identitu, chybějící operaci nebo smíšení s profilem. U časů a RSS ponechá surové hodnoty, mediány obou ramen, procentní změnu mediánů a čtyři samostatné změny B vůči A v sousedních dvojicích. Souběžné úlohy na jiných CPU, propustnost sdílené paměti a teplota cache mohou ovlivnit latenci. Každé opakování musí být nový proces.

### Restore a Fork na stejném binárním modulu

[W05](../../tools/gen2_perf_lab/results/20261229/recovery/w05-fork.json) a [W61](../../tools/gen2_perf_lab/results/20261229/recovery/w61-fork.json) začínají v samostatných procesech na CPU 1 nad kopiemi stejných uzavřených vstupů jako u ostatních měření. Jde o první otevření v procesu. Kopie před otevřením prošla kontrolou SHA-256, systémová cache disku tedy může být teplá. Další úlohy využívaly jiné CPU. V každé buňce je **wall / CPU v sekundách**. Špička RSS patří celému procesu, nikoliv fázi.

| Fáze základu | W05 → rev. 95 | W61 → rev. 614 |
|---|---:|---:|
| Admin, první otevření | 3,37 / 3,30 | 80,42 / 79,47 |
| První projekce | 0,64 / 0,64 | 1,94 / 1,73 |
| L5 ve stejném procesu | 2,14 / 2,02 | 2,56 / 2,41 |
| Audit checkpointu | 3,76 / 3,67 | 21,16 / 20,91 |
| K-27, audit historie | 3,35 / 3,28 | 5,94 / 5,86 |
| Replay od kořene | 132,92 / 130,67 | měřen samostatně po rolloveru |
| Restore včetně transakce | 19,19 / 18,84 | 19,79 / 19,70 |
| Z toho zápis v transakci | 0,00308 / 0,00172 | 0,00244 / 0,00092 |
| Otevření po Restore | 12,44 / 12,24 | 2,94 / 2,94 |
| Fork | 0,00532 / 0,00289 | 0,00196 / 0,00078 |
| První otevření dítěte | 12,53 / 12,35 | 2,98 / 2,97 |
| Peak RSS v MiB | 968 | 1 312 |

Čtení při Restore činilo 438 647 984 a 1 126 727 051 rozbalených bajtů podle čítačů obchodu. Také při stejném počtu aktivních událostí zdroje (1) má velký vliv cílová revize. Při W05 se obnovuje stav s jedenácti aktivními událostmi. Pro W61 jsme zvolili odstup 14 příkazů, protože nezávislé pokračování od W45 do W55 poskytlo očekávaný kořen revize 614 a otisk žebříčku. Oba se shodují. Ověřili jsme také shodu stavu po Restore a prvního otevření dítěte včetně checkpointu, komponent, faktů, žebříčku, týdne, souhrnu a Tour. Historie rodiče zůstala po Forku beze změny.

[Profil Restore a opakování na kandidátovi](../../tools/gen2_perf_lab/results/20261229/recovery/w61-restore-check.json) mají totožnou identitu s W61 v tabulce. Z 24,42 s profilovaného Restore spadá 20,47 s do `_verify_ancestor`, včetně auditu K-27 za 7,23 s. Dvě volání `_load_head` v průběhu celé operace zabrala dohromady 16,88 s. Validace JSON v Pydanticu 14,93 s, získávání historických záznamů `_iter_keyed` 10,20 s a ověření původu 9,99 s se překrývají. Samostatnou optimalizací SQLite transakce tedy zůstane téměř celá latence Restore. Kandidát `cef4a8d17` i základ přečetly v auditu stejných 510 těl a 5 853 043 158 bajtů. Jeden kontrolní průchod neslouží k určení velikosti zrychlení. Pro vliv na peak izolovaného auditu viz [párová měření](GEN2_STREAMED_CHECKPOINT_20261229.md).

```bash
taskset -c 1 python -m tools.bench_gen2_recovery "$D/65/fax.sqlite" --age 9 --fork --replay
taskset -c 1 python -m tools.bench_gen2_recovery "$D/121/fax.sqlite" --age 14 --fork
taskset -c 1 python -m tools.bench_gen2_recovery "$D/121/fax.sqlite" --age 14 --fork --mode profile
```

### Časování uvnitř Restore

Volba `--restore-phases` v [benchmarku obnovy](../../tools/bench_gen2_recovery.py) zaznamená tři další intervaly. `verify_ancestor` zahrnuje načtení vybraného předka do oddělené čtečky a příslušné kontroly před zámkem. `adopt` měří převzetí potvrzeného stavu po COMMIT. Uvnitř `adopt` leží `adopt_checkpoint` s opětovným přečtením aktivních událostí a přepočtem otisku. `persistence` je trvání zápisové transakce. Všechny tyto intervaly už jsou zahrnuté v `restore`. Nejsou to přídavné časy. Údaj `peak_kib` je dosavadní maximum procesu, `start_kib` a `rss_kib` jsou hodnoty na hranicích intervalu.

```bash
taskset -c 0,4 python -m tools.bench_gen2_recovery "$D/79/fax.sqlite" \
    --age 14 --restore-phases > "$D/w19-back-to-w18.json"
```

Příklad používá W19 s hlavou `rev-000272` a cílem `rev-000258` ve W18. Pořadí v adresáři odpovídá kalendáři FAX. Zachovejte sériové proměnné a nativní modul podle úvodu. Volba pracuje pouze s časováním bez profileru a při skutečné obnově na soukromé kopii. Při chybějícím či opakovaném intervalu ukončí měření chybou.

### Objem dočasných objektů při obnově W61 → W55

[Samostatný diagnostický průchod](../../tools/gen2_perf_lab/results/20261229/recovery/restore-sizes.json) má celou výstupní identitu včetně obnoveného stavu a dítěte shodnou s [referencí](../../tools/gen2_perf_lab/results/20261229/recovery/w61-fork.json). Naměřené objemy pomáhají určit, kde vzniká zbytečná práce.

- Během `L5Runtime.restore` předal `history_lookup.read_all` v sekvenci `tour.receipts` celkem 462 textů o souhrnné velikosti 513 355 096 B včetně hlaviček Pythonu. Z toho bylo 36 textů mimo ASCII o objemu 115 674 458 B. Největší měl 18 942 704 B a největší dvojice sousedních textů stejného čtení 23 499 226 B. Součet alokací za průchod se nerovná současně živé paměti. Případná úspora dvou navazujících textů má omezený dosah na celkovou špičku.
- Audit K-27 načetl 116 dvojic týdenních stavů, dohromady 66 336 222 B kanonického obsahu a nejvýše 579 500 B za dvojici. Z 5,64 s v `_read_states` zabralo dalších 232 rozpoznání schématu přes `json.loads` 0,82 s wall a 0,77 s CPU. Mimo audit byla v rámci Restore ještě čtyři taková čtení za 0,009 s. To samo rozsáhlou úpravu K-27 neodůvodňuje.

Pro zopakování použijte na základu CPU 1 a stejný příkaz obnovy s `--fork --age 14`. V samostatném procesu sledujte vstup a výstup `L5Runtime.restore` a v něm `k27.audit_history`. Při iteraci `_iter_keyed` zaznamenejte `seq_name`. Pro každý výstup `read_all` přičtěte `sys.getsizeof(text)` a při `not text.isascii()` objem i do samostatného čítače. Před vyžádáním dalšího prvku uvolněte referenci a ponechte jen poslední velikost ve stejném generátoru. U `k27._read_states` sečtěte obě délky ve druhé návratové hodnotě. V `saved_week_state` měřte pouze lokální volání `json.loads`. Profily s těmito počitadly nepoužívejte k párovému srovnání latence.

### Které pokusy do kandidáta nepatří

[Vstupy, surové páry a jednorázové sondy](../../tools/gen2_perf_lab/results/20261229/recovery/discarded.json) rozlišují čas úvodního startu, první projekci a maximum od startu procesu. Následující experimenty běžely pouze v pracovních kopiích. Podklad uchovává záporný výsledek, jejich experimentální kód není součástí runtime.

- **Sdílení množin názvů polí z vyřazených výsledků.** U W61 vyžaduje ověření čtyř šampionů načíst 83 událostí s 1 455 636 756 bajty textu. Ve 1 470 výsledcích je jen 4 potřeba vrátit. Všechny ale stále vyžadují přísnou validaci. U 1 466 ostatních se dalo sdílet 7 007 356 množin. Měřeno jako `--open-only` na CPU 3, pořadí A B B A B A A B. Medián RSS procesu se snížil z 1 291 116 na 1 071 760 KiB (−17,0 %), čas prvního otevření vzrostl z 82,63 na 95,03 s (+15,0 %) a CPU z 79,80 na 89,14 s (+11,7 %). Všechna čtyři srovnání otevření byla pomalejší. Prospěch u následné projekce v desetinách sekundy to nenahradí.
- **Izolace výsledků.** První dvě varianty s `ContextVar` změnily podmínky vnořeného čtení. Byly vyřazeny. Měřená verze předávala výslovný kontext validaci jediné události a respektovala aktivní pozorovatele. V nezávislé kontrole v reálném slotu W05 se shodovaly kompletní dumpy včetně `exclude_unset` u 32 zápasů, 1 594 výměn a po 3 156 položkách časové osy a výdrže. Malý slot sám nestačí k závěru o otevření W61. Jednotlivé průchody s hranicemi 32, 48 a 56 MiB jsou diagnostika. Dva sousední kontrolní starty v této sérii samy ukazují variabilitu času.
- **Dřívější ukončení cyklů po zavření L5.** Ve dvou čerstvých procesech po třech cyklech otevření a zavření W06 nezůstal po `gc.collect()` živý žádný z devíti sledovaných objektů přes slabé odkazy. S odstraněním vazeb `cp_hash` a `receipt_ids` ve zkušebním čtenáři byly uvolněny ihned po zavření. RSS po třetím GC však činilo 679 380 KiB proti 661 056 KiB bez zásahu. Počet zmrazených objektů se pokaždé vrátil k výchozím 375. Bez doloženého přínosu není důvod zasahovat do životnosti otevřených čteček.
- **Riziko v původním přednačítání.** Při dodatečné verifikaci mimo výkonové páry jednou překročil [test pomocných čteček](../../tests/experiment_gen2/test_load_readers.py) limit 56 úloh. Izolovaně prošel. Při 24 opakováních se překročení objevilo 1× na základu a 2× v pokusu se sdílením polí. Umělé zpoždění registrace `Future.add_done_callback` až za dokončení fronty vedlo k 60 úlohám v obou verzích. Test pracuje se zástupnými daty bez nového sdílení. Tato čísla neurčují četnost v provozu. Žádné zvýšení limitu ani vypnutí testu. [Následná oprava plánování `809985b26`](GEN2_LAB_REGRESSION_20261229.md) zvládla stejnou řízenou zátěž s 54 čteními.

## Nezávislý Replay od kořene přes přechod sezóny

[Úplný výstup na základu](../../tools/gen2_perf_lab/results/20261229/fax/root-replay.json) ověřuje oba reporty, uzavřenou W61 i nově otevřenou S2 W01. `accept_fax.accept` běžel s `rollover=True`, `logs=True` a oběma výstupy původního runneru. Použili jsme `PYTHONHASHSEED=337`, CPU 0,4, jednoho čtenáře a žádné pracovní procesy pro zápasy. Inspekce sama odebere výchozí hodnoty výkonnostního profilu. Pro tento nezávislý běh jsme nezapnuli ani C++ zapisovač, ani kompakci historie. Platí historický kontrakt `sport-rng.v3`. Všech 629 kroků prošlo od prvního Save na `rev-000629`, `anchor=not-used`. Závěrečný audit K-27, kontrola integrity SQLite, neměnnost hlavy a celé vstupní kopie prošly.

| Fáze | Wall s | CPU s | Nejvyšší RSS procesu do té chvíle v MiB |
|---|---:|---:|---:|
| Kontrola Saved a obou reportů | 113,26 | 116,67 | 1 242 |
| Audit checkpointu a inventura logů dohromady | 72,21 | 78,88 | 1 242 |
| Replay od kořene | 4 278,28 | 4 197,09 | 6 198 |
| Závěrečná kontrola neměnnosti a SQLite | 2,97 | 2,41 | 6 198 |
| Celá validace po přípravě kopie | 4 467,12 | 4 395,46 | 6 198 |

Fyzická inventura potvrdila **5 258 zápasů, 288 597 rally, 571 936 událostí časové osy a 571 936 přechodů výdrže**. Úplný Replay přehrál v průměru 0,147 příkazu/s, tedy v přepočtu na počet zápasů 1,229 zápasu/s včetně všech úkonů mimo samotnou simulaci. Rozdíl proti `fast` je směsí odlišné operace, přepínačů a čtení celé historie. Proces používal na vrcholu 6,05 GiB. Nelze z toho potvrdit vhodnost pro 8GB Windows ani 25 sezón. Celý pracovní proces včetně inicializace a kontrol kopie trval 4 479,28 s. Záznam `progress` uvádí přírůstky **od dokončení první revize**. Čas posledního callbacku ještě nezahrnuje závěrečnou kontrolu K-27.

Pro doplňkový rozpad použijte `--replay-phases` při volání s `--reports`. Jde o časovače kolem původních volání na jednom procesu. Výstup `breakdown` obsahuje samostatnou inventuru logů, checkpoint, druhy příkazů včetně vnitřních čítačů, kontrolu každé revize, výpočet Finals, závěrečný audit K-27 a poslední RSS po ověřené revizi každého pořadového týdne. Časy uvnitř `execute`, `replay_check` a přijetí do Finals se překrývají. `_save_parts` při Replay slouží ke kontrole a neznamená zápis SQLite. Neúplné počty časovačů vzhledem k potvrzeným krokům a revizím nástroj odmítne. Pro vlastní přehrávání s ručními Restore používejte obecné auditní nástroje.

Volitelná instrumentace navíc rozděluje `resolve-live-entry` podle původního `command.data.stage`, zachytí každý úspěšný bod v `revision_samples` a vyčíslí dobu běhu cyklického GC po generacích. Řádek 1 patří první ověřené revizi. `end_of_ordinal` uchová poslední úspěšný stav týdne včetně dostupných čítačů sdílení a kompakce. `compact_history` v sobě může zahrnovat i `share_field_sets`. Čas GC se překrývá s časy vykonávaných činností. Měřicí kód nepřepíná režim GC, nevyvolává jeho nucený běh a po skončení odpojí pozorovatele i při výjimce. Samostatná kontrola 104 kroků W05 se zapnutou kompakcí ověřila shodný důkaz celého Replay i checkpointu, 104 vzorků, 109 volání kompakce, 860 785 zmenšených slovníků a 1 207 063 sloučených hodnot.

### Studená souborová cache

[Samostatné měření na Linuxu](../../tools/gen2_perf_lab/results/20261229/recovery/file-cache.json) řeší vliv přípravy ověřené kopie na start Adminu. Každý vstup běžel jednou z nového Pythonu, CPU 3, profil `fast` se stejnými omezeními jako v úvodu, na runtime `b5119e4af`. Po přípravě a uzavření dočasné kopie nástroj pouze pro ni provede `fsync` a `posix_fadvise(DONTNEED)`. Pomocí `mincore` ověří těsně před stopkami pokles počtu rezidentních stránek na nulu. Pokud nějaká zbývá, měření odmítne. Cache hostitele pod virtuálním strojem, řadiče a zařízení nelze tímto postupem řídit. Ve sloupci I/O je přírůstek `read_bytes` procesu v Linuxu během `fresh`, včetně případných dalších souborů procesu. Fyzickou propustnost samotného SSD z něj nelze vyčíst.

| Admin | Stránky 4 KiB před → po | Uzavřené / aktivní události | Wall s | CPU s | Max. RSS MiB | I/O čtení B | Projekce navíc s |
|---|---:|---:|---:|---:|---:|---:|---:|
| W05 | 31 549 → 0 | 78 / 1 | 3,93 | 3,27 | 290 | 23 511 040 | 1,13 |
| W18 | 80 776 → 0 | 95 / 81 | 86,45 | 84,68 | 2 244 | 183 095 296 | 1,03 |
| W19 | 83 176 → 0 | 183 / 1 | 6,96 | 6,51 | 401 | 70 328 320 | 0,95 |
| W61 | 210 849 → 0 | 424 / 1 | 95,15 | 92,58 | 1 317 | 530 178 048 | 0,99 |

Špička RSS je procesní maximum ke konci prvního otevření. W18 a W19 ukazují, jak se projeví velikost aktivního okna. W61 má po uzavření Finals také jen jednu aktivní událost, ale otevření vyžaduje důkaz o historické kvalifikaci. Hlavy, kořeny, otisky žebříčku a SHA-256 zdrojů odpovídají výstupům původního runneru. Každá řádka má jeden vzorek, ze kterého nelze izolovat kauzální efekt cache.

```bash
for input in 65 w18 79 121
do
  taskset -c 3 python -m tools.bench_gen2_recovery "$D/$input/fax.sqlite" \
    --open-only --cold-file-cache > "$D/fresh-$input.json" || exit 1
done
```

### Samostatný start každé větve po Restore a Fork

[W05 s novými interprety](../../tools/gen2_perf_lab/results/20261229/recovery/branch-w05.json) začíná stejnou kontrolou jako předchozí W05. V tomto průchodu bez Replay se všechny společné důkazy shodují včetně rodiče, obnoveného stavu, dítěte i zděděné linie. Volba `--cold-branches` po uzavření původní čtečky spustí dva samostatné interprety nad soukromou kopií. [Existující sonda Portable](../../tools/gen2_portable_cold_probe.py) zkontroluje ukazatel, vlastníka, hlavu a kořen, prázdný deník, sémantické otevření, checkpoint a na závěr aktuální uloženou hlavu. Výsledek porovnáváme s každou z obou identit získaných před uzavřením. Procesy pracují postupně. Cache souborů může zůstat teplá. Dvě samostatná čtení nedokládají společný transakční snapshot obou větví.

| W05 → rev. 95 | Celkem wall / CPU s | Sémantické otevření wall s | Audit checkpointu wall s | VmHWM MiB |
|---|---:|---:|---:|---:|
| Obnovený rodič | 14,90 / 16,27 | 12,10 | 1,40 | 637,1 |
| Potomek | 14,82 / 16,17 | 11,56 | 1,50 | 643,7 |

Celkem měří konfiguraci a importy, otevření obchodu, vyhledání hlavy a oba uvedené úseky. Start a ukončení procesu leží mimo časovač, ale uvnitř původního limitu sondy 120 s. Měřeno na CPU 0,4 s nastavením z úvodu. Na jiných jádrech běžely testy. Jde o jeden průchod každé větve. Přepínač `--keep` vytvoří výhradně nový soukromý adresář. Bez něj se kopie po průchodu odstraní.

```bash
taskset -c 0,4 python -m tools.bench_gen2_recovery "$D/65/fax.sqlite" \
  --age 9 --fork --cold-branches --keep "$D/fork05" > "$D/fork05.json"
```

[Kontrolní pokus na Linuxu](../../tools/gen2_perf_lab/results/20261229/recovery/linux-peak-control.json) ukázal, že `getrusage(RUSAGE_SELF).ru_maxrss` může po spuštění nového Pythonu přes `subprocess` přenést i maximum spouštěcího procesu. Po alokaci a uvolnění 128 MiB v rodiči měl nový interpret při vstupu `ru_maxrss` 142 208 KiB a `/proc/self/status` uváděl `VmHWM` 10 968 KiB. Po vytvoření 24 MiB v potomkovi zůstalo první číslo stejné, druhé vzrostlo na 35 588 KiB. V obou skutečných větvích by první metrika ukázala shodných 876 744 KiB. Proto sonda zachovává původní `child_peak_rss_kib` a vrací i `child_vm_hwm_kib` pro paměť po exec, pokud ji Linux zpřístupňuje. Pro testy celého stromu procesů dál platí samostatné vzorkování RSS a PSS.

### Kontrola všech odpovědí v uložené historii

[Otisky 629 kroků](../../tools/gen2_perf_lab/results/20261229/fax/receipts.json) jsou nezávislým podkladem pro porovnání živého běhu a Replay. [Sonda](../../tools/gen2_perf_lab/receipts.py) vyžaduje uzavřenou vygenerovanou kopii FAX s jedinou větví, po vzniku vždy jeden příkaz a jeden Save. Ze skutečné linie čte požadavky uložené v revizích. V aktuálním stavu zvlášť ověří kořen uzavřené sekvence `tour.receipts`, obě části akumulátoru a počet prvků. Každou odpověď validuje jako `CalendarTourReceipt` a porovná její plný požadavek s odpovídající revizí, včetně jedinečného ID příkazu. Příkaz musí v `expected_saved_head` uvést svého skutečného uloženého rodiče. Index vyhledávání k tomu nepotřebuje. Otisk odpovědi pokrývá výsledek `execute`. Odpovědi `preview` a `save` v něm nejsou.

- Na W05 bylo uzavřeno 103 odpovědí, v aktivním okně zůstala 1. V S2 W01 je poměr 628 + 1. Prvních 104 čtveřic se shoduje. Dále sedí všech šest dříve zaznamenaných souhrnných otisků kratších živých běhů. Zahrnují překryvy a opakování. Nová kontrola W05 → W06 navíc potvrdila jednotlivě všech 11 čtveřic i shodu celého souboru s dřívějším W06.
- `command_digest` je kanonický otisk seřazených čtveřic (revize, akce, kořen, otisk výsledku). `reply_digest` používá ve stejném pořadí pouze dvojice (akce, otisk výsledku). Při Replay ověřuje kořeny všech revizí původní engine. Na W05 sonda během skutečného Replay od kořene ověřila stejný otisk všech 104 navrácených odpovědí jako v uložené historii.
- Výpočet otisku následuje po zastavení časovače akce a patří do celkového času. Volba `--replay-phases` navíc počítá rozdíl čítačů nativního zapisovače před a po samotném Replay. Povolený přepínač ani přítomnost modulu nedokládají úspěšné použití za běhu. Údaje z nastavení zahrnují jen známé funkční přepínače a vybrané číselné limity.
- Shoda odpovědí doplňuje samostatný důkaz všech uložených těl a záznamů, ověření skutečných rally a úplný Replay. Nevyžaduje publikaci dat hráčů, příkazů ani výsledků zápasů.

```bash
python -m tools.gen2_perf_lab.receipts "$D/122/fax.sqlite" > "$D/saved.json"
taskset -c 0,4 python -m tools.gen2_perf_lab.fax_window "$D/65/fax.sqlite" --target 66 > "$D/live06.json"
PYTHONHASHSEED=337 taskset -c 0,4 python -m tools.gen2_perf_lab.fax_window "$D/122/fax.sqlite" \
  --reports "$D/121.json" "$D/122.json" --replay-phases > "$D/paired.json"
python - "$D" <<'PY'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
saved, live, replay = (json.loads((d / f"{n}.json").read_text()) for n in ("saved", "live06", "paired"))
if live["witnesses"] != saved["witnesses"][104:115]:
    raise ValueError("Mismatch at W06")
if replay["source_sha256"] != saved["source_sha256"] or replay["breakdown"]["reply_digest"] != saved["reply_digest"]:
    raise ValueError("Replay replies do not match Saved")
PY
```

V [navazujícím měření Portable Full](GEN2_LAB_IMPORT_20261229.md) se kontrolují první start po přenosu a obě hlavy po Restore a Fork. U W61 se po importu změní dostupnost pomocných procesů při prvním načtení.

### Samostatné sondy výpočtu a čtení

- Nové výstupy `fax_window --target` mají také `worker_results`. Udává, kolikrát rodič převzal úplný výsledek zápasu od potomka. Sonda sleduje úspěšný přírůstek `MatchWorkers.played` bez zásahu do výběru pracovníků. Při jiném rozvržení práce se počet může lišit. `runtime.sport_math_calls` měří výhradně výběr aritmetiky v rodiči. Počet současně pozorovaných procesů není počet zpracovaných zápasů.
- Časování `--restore-phases` v nástroji `tools.bench_gen2_recovery` zahrnuje ověření předka, převzetí hlavy po zápisu a vnořené načtení checkpointu. Samostatná [sonda řádků](../../tools/gen2_perf_lab/restore_rows.py) kontroluje pořadí načtených řádků, převzetí objektů a každý nový kanonický otisk. Používejte ji s aktivním nativním zapisovačem a profilem `fast`. Vypočítává další SHA-256, proto její časy nezahrnujeme do párového porovnání.

[Podrobnosti ověření a párová měření vrácení W19 na stav W18](GEN2_RESTORE_WINDOW_20261229.md).
