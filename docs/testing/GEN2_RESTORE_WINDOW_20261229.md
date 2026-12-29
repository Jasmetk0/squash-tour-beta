# Obnova již ověřeného okna

Při Restore z W19 do W18 se mění hlava větve z `rev-000272` na novou revizi obsahující stav předka `rev-000258`. Ve W19 je aktivní jedna událost, v cílové W18 jich je 81. Právě tato asymetrie umožňuje změřit, co se skutečně opakuje. Kontrolní i upravený kód už před začátkem pokusu znovu používaly validované modely. Odpadnout mohla ještě druhá dekomprese.

Rameno A používá kontrolní strom `b5119e4af` s původním převzetím hlavy. Rameno B mění výhradně opakované čtení okna po zápisu. V obou případech se spouští stejná verze měřicího nástroje v novém procesu.

## Co musí zůstat stejné

1. Dočasný čtenář před zápisem načte a ověří předka včetně K-27. Uloží odkazy na ověřené objekty v pořadí okna. V samostatné sondě W19 → W18 strávila výchozí verze 45,16 s validací 81 událostí a dalších 5,78 s jejich kódováním. Obojí je součástí ověření.
2. Transakce znovu kontroluje stav a zapíše novou revizi. Poté hlavní čtenář načte aktuální hlavu. I při stejném pořadí a úplné shodě celého okna **znovu čte každý řádek SQLite**. Když SHA-256 uloženého těla odpovídá dříve ověřeným bajtům, stávající `ArchiveFacts.prove_row` potvrdí jejich totožnost. Při změně balení, včetně změny z komprese zlib na XZ, se prověří celé nové tělo i původní otisk obsahu. Chybějící nebo poškozený řádek musí operaci zastavit na správném místě.
3. I v upraveném průchodu se všech 81 událostí znovu kanonicky kóduje pro výpočet otisku checkpointu. Při otevření v novém čtenáři se všech 81 znovu validuje. Do historie se nepřidává nový formát, index ani svědek. Změna se neuplatní v Replay, při běžném otevření, u čekajících zápisů, při neúplném nebo jinak seřazeném okně ani bez již ověřených uložených těl.

Opakované využití důkazů vyžaduje `SQUASH_GEN2_ARCHIVE_FACTS=1`, `SQUASH_GEN2_VERIFIED_HEADS=process` a stejnou instanci L5Store. Závisí na stejném předpokladu o identitě SHA-256 jako ostatní čtení s těmito důkazy. Režimy `verify` a `stored` zůstávají na původní cestě. Při výpadku po COMMIT může být nová revize již trvalá. Čtenář přeruší převzetí, odstraní dočasné odkazy a nesmí pokračovat v neúplném stavu.

## Jak odlišit čtení od dekomprese

Samostatná sonda kontroluje proti manifestu pořadí i SHA-256 všech znovu vytvořených kanonických těl. Počítá získané komprimované bajty ještě před rozhodnutím o opakovaném využití a prověřuje identitu převzatých objektů v paměti. Při převzetí W18 oba průchody načetly 141 547 503 komprimovaných bajtů a znovu vytvořily 1 252 523 886 bajtů. U B se při všech 81 čteních shodl otisk uloženého těla. Čítač `bytes_read` proto klesl o 1 252 523 886. Toto číslo vyjadřuje objem vynechané dekomprese při tomto převzetí. Nelze ho vydávat za ušetřenou RAM, čtení disku ani menší databázi. Zvláště po přebalení je nutné sledovat i počty ověřených řádků.

## Srovnání v samostatných procesech

Každá osmice používá pořadí A B B A B A A B. V tabulce jsou mediány čtyř měření každé varianty a počet dvojic, kde je hodnota B nižší. Změna v procentech je poměr mediánů. Vrchol RSS procesu platí od startu po dokončení Restore a zahrnuje dosavadní maximum. Časy ověření předka, zápisu a převzetí jsou uvnitř Restore. Checkpoint je uvnitř převzetí. Opětovné otevření má svůj interval po Restore. Tyto mediány nelze sečíst.

### W19 → W18, 14 revizí

[Všech osm průchodů a oddělené sondy](../../tools/gen2_perf_lab/results/20261229/recovery/restore-w19-w18.json)

| Činnost | A | B | Změna | Nižší B |
|---|---:|---:|---:|---:|
| Restore, wall s | 79,70 | 78,77 | −1,2 % | 2/4 |
| Restore, CPU s | 84,49 | 81,83 | −3,1 % | 2/4 |
| Dosavadní vrchol, MiB | 2 599,12 | 2 504,17 | −3,7 % | 4/4 |
| Ověření předka, wall s | 70,71 | 71,51 | +1,1 % | 2/4 |
| Zápis, wall ms | 2,35 | 2,42 | +2,9 % | 1/4 |
| Převzetí, wall s | 8,94 | 7,58 | −15,3 % | 4/4 |
| Převzetí, CPU s | 10,78 | 7,56 | −29,9 % | 4/4 |
| Z toho checkpoint, wall s | 7,98 | 6,39 | −19,9 % | 4/4 |
| Z toho checkpoint, CPU s | 9,84 | 6,37 | −35,2 % | 4/4 |
| Další otevření, wall s | 69,15 | 66,54 | −3,8 % | 3/4 |

- Změny v jednotlivých dvojicích pro celý Restore jsou +3,1 %, −11,7 %, +7,5 %, −4,9 %.
- Změny v jednotlivých dvojicích pro CPU checkpointu při převzetí jsou −33,8 %, −40,2 %, −26,9 %, −37,6 %.
- Změny v jednotlivých dvojicích pro vrchol RSS k okamžiku dokončení Restore jsou −2,9 %, −4,2 %, −0,4 %, −4,2 %.

### W05 → rev-000095, 9 revizí a následný Fork

[Všech osm průchodů a oddělené sondy](../../tools/gen2_perf_lab/results/20261229/recovery/restore-w05-r95.json)

| Činnost | A | B | Změna | Nižší B |
|---|---:|---:|---:|---:|
| Restore, wall s | 14,25 | 13,74 | −3,6 % | 2/4 |
| Restore, CPU s | 14,92 | 14,08 | −5,6 % | 2/4 |
| Dosavadní vrchol, MiB | 826,10 | 820,61 | −0,7 % | 3/4 |
| Ověření předka, wall s | 12,15 | 11,94 | −1,7 % | 2/4 |
| Zápis, wall ms | 3,10 | 2,51 | −19,1 % | 3/4 |
| Převzetí, wall s | 2,10 | 1,79 | −14,6 % | 4/4 |
| Převzetí, CPU s | 2,36 | 1,79 | −24,2 % | 4/4 |
| Z toho checkpoint, wall s | 1,301 | 0,991 | −23,9 % | 4/4 |
| Z toho checkpoint, CPU s | 1,561 | 0,987 | −36,8 % | 4/4 |
| Další otevření, wall s | 9,74 | 9,04 | −7,2 % | 3/4 |
| Fork, wall ms | 2,57 | 3,15 | +22,6 % | 1/4 |
| Otevření dítěte, wall s | 9,18 | 9,87 | +7,5 % | 1/4 |

- Změny v jednotlivých dvojicích pro celý Restore jsou +8,1 %, −5,3 %, +3,2 %, −5,8 %.
- Změny v jednotlivých dvojicích pro CPU checkpointu při převzetí jsou −31,8 %, −32,8 %, −38,1 %, −36,4 %.
- Změny v jednotlivých dvojicích pro vrchol RSS k okamžiku dokončení Restore jsou +0,6 %, −5,0 %, −1,2 %, −0,8 %.

## Rozhodnutí

[Změna v kandidátovi](https://github.com/Jasmetk0/squash-tour-beta/commit/66f15841fac73a700d307bfa1f7147301ccb8564) omezuje druhou dekompresi ve stávajícím režimu. Čas a CPU převzetí i vnořeného checkpointu klesly v osmi z osmi dvojic. Na W18 je úspora vrcholu RSS větší než u menšího okna. Čas celého Restore určuje především ověření předka. Na něm změna nic nemění. Nosným důvodem k zařazení je pokles práce při převzetí a mírně nižší vrchol u velkých oken. Zrychlení celého Restore nebylo konzistentní.

V cílové revizi 95 je 11 aktivních událostí. Po zápisu se i v B znovu přečetlo 19 867 978 B a znovu kódovalo 174 365 393 B. Shodu jsme ověřili proti [W05 s původním Replay](../../tools/gen2_perf_lab/results/20261229/recovery/w05-fork.json), který prošel všech 104 příkazů bez zkratky. Cílová revize i kořen ve W18 souhlasí s nezávislým pokračováním FAX a [výsledky všech 629 příkazů](../../tools/gen2_perf_lab/results/20261229/fax/receipts.json). Shoda mezi rameny pokrývá obnovenou hlavu, checkpoint, skupiny komponent, žebříček, předky, první znovuotevření a ve W05 i potomka s vlastní hlavou a správně zděděnou linií.

Po W05 byl samotný Fork v B o 0,58 ms pomalejší a medián otevření dítěte o 0,69 s vyšší. V této chvíli už nejsou žádné odkazy z předchozího Restore aktivní a používá se původní čtečka. Výsledek zachováváme. Medián součtu čtyř nepřekrývajících se intervalů v jednotlivých bězích (Restore, další otevření, Fork a otevření dítěte) je 33,124 → 33,149 s wall a 34,475 → 34,117 s CPU. U W19 bez Fork je obdobný součet dvou intervalů 149,668 → 145,305 s wall a 156,957 → 150,767 s CPU. Výpočet nezahrnuje studený start počátečního stavu, ověření prvního checkpointu, přípravu kopie ani GC mezi intervaly.

## Opakování W05 se dvěma novými interprety

[Další čtyři dvojice](../../tools/gen2_perf_lab/results/20261229/recovery/restore-repeat-w05.json) mají stejná data i časování hlavního procesu. Po ověření potomka ještě zvlášť otevřou obnoveného rodiče a dítě. Přepínač `--cold-branches` spouští pro každý ukazatel samostatný interpret. Vyžadujeme shodné hlavy, původní čítače všech intervalů pro příslušnou variantu, stejný zapisovač a shodu obnoveného i odvozeného stavu s předchozí řadou. Pořadí je opět A B B A B A A B. Výsledky jsou mediány čtyř pozorování každé verze.

| Interval | A | B | Změna | Nižší B |
|---|---:|---:|---:|---:|
| Restore, wall s | 15,470 | 15,120 | −2,3 % | 3/4 |
| Restore, CPU s | 16,004 | 15,339 | −4,2 % | 3/4 |
| Nejvyšší RSS do konce Restore, MiB | 816,2 | 769,3 | −5,7 % | 3/4 |
| Převzetí checkpointu, wall s | 1,293 | 1,020 | −21,1 % | 4/4 |
| Převzetí checkpointu, CPU s | 1,590 | 1,017 | −36,0 % | 4/4 |
| Další otevření, wall s | 9,290 | 9,701 | +4,4 % | 2/4 |
| Vznik nového ukazatele Fork, wall ms | 1,751 | 2,389 | +36,4 % | 1/4 |
| Vznik nového ukazatele Fork, CPU ms | 0,707 | 0,992 | +40,3 % | 0/4 |
| První otevření dítěte ve stejném procesu, wall s | 10,348 | 9,935 | −4,0 % | 4/4 |
| Součet Restore, otevření, Fork a otevření dítěte, wall s | 34,926 | 34,761 | −0,5 % | 3/4 |
| Totéž, CPU s | 36,025 | 35,575 | −1,2 % | 3/4 |
| Nový interpret pro rodiče, wall s | 14,682 | 14,785 | +0,7 % | 2/4 |
| Nový interpret pro dítě, wall s | 15,582 | 14,016 | −10,0 % | 3/4 |
| VmHWM nového procesu dítěte, MiB | 637,4 | 641,3 | +0,6 % | 0/4 |
| Celá úloha, wall s | 91,735 | 93,006 | +1,4 % | 3/4 |
| Celá úloha, CPU s | 96,621 | 97,656 | +1,1 % | 3/4 |
| Nejvyšší vzorkovaný součet PSS, MiB | 1 367,2 | 1 358,2 | −0,7 % | 3/4 |

Kratší čas převzetí se opakoval. Celkem byl čas i CPU samotné kontroly checkpointu při převzetí nižší ve všech 12 dvojicích ze tří sérií. U otevření dítěte ve stejném procesu se změnilo znaménko. Otevření v novém procesu žádný důkaz z předchozího Restore nepřebírá. Úsporu na této cestě nelze připsat úpravě. V obou řadách vyšel medián samotného Fork o necelou milisekundu vyšší. V této druhé řadě jednotlivé časy Fork sahají od 1,51 do 5,98 ms.

Čas nového otevření zahrnuje konfiguraci, první čtení, sémantické ověření a audit checkpointu. Celá úloha zahrnuje i přípravu kopie, původní otevření, GC, spuštění a ukončení obou nových procesů. Vzorkování přes `psutil` s požadovaným krokem 0,25 s může minout krátké špičky. V jednu chvíli byl přítomen nejvýše jeden potomek. Paměť nového procesu měříme přes `VmHWM` po `exec`, viz [kontrola na Linuxu](GEN2_DEEP_LAB_20261229.md).

## Kontrola ceny samotného Forku

Při výběru staršího zápisu ve správci kariér je uvnitř operace navíc ověření této revize. [Samostatné porovnání obou cest](GEN2_LAB_FORK_20261229.md) rozlišuje čas ověření předka, transakce a otevření dítěte.

V [samostatném opakování](../../tools/gen2_perf_lab/results/20261229/recovery/sibling-forks.json) jsme po návratu ve W05 vytvořili v každém z osmi procesů nejprve jedno dítě a poté dalších 64 přímo ze stejné hlavy. Otisk všech odpovědí byl ve všech procesech shodný. Ověřili jsme původ každého ze 65 různých potomků a neměnný počet uložených těl. Pouze jedna ze čtyř dvojic měla v B nižší medián dalších 64 volání. Změnu času samotného Forku nelze spolehlivě spojit s upraveným převzetím kontrolního bodu.

## Hranice ověření

- [Cílené testy](../../tests/experiment_gen2/test_gen2_restore_window.py) pokrývají ztrátu důkazu během čtení, jiné pořadí, duplicitu, chybějící či jiné tělo, poškozené XZ, data za obálkou a platné přebalení. Souběžný zapisovatel změnil i hlavu mezi COMMIT a převzetím. Pro odlišné okno čtenář použil původní cestu. Testy nad skutečnou migrací ověřily přerušení po zápisu, stopu přečtených řádků a uvolnění dočasných odkazů.
- SQLite může navzdory deklaraci BLOB vrátit i text nebo číslo. Obě verze nesprávný typ odmítnou jako `TypeError` ve stejném pořadí. Podrobné znění výjimky Pythonu se může lišit. Chybový test dokládá odmítnutí, typ a místo v pořadí řádků. V případě přebalení nevyjadřuje stávající čítač `bytes_read` veškerou práci uvnitř `prove_row`.
- Samostatné sondy s dodatečnými otisky slouží k ověření obsahu. U W05 probíhaly vedle testů. Všechny párové série s časováním běžely samostatně. Paměťový zisk celé aplikace na jiném zařízení z těchto dat nelze vyvozovat.
- Pro izolovaný návrat původní cesty stačí vynechat změnu `66f15841f`. Uložené databáze žádnou konverzi nepotřebují. Výchozí volby profilu a kontrolní režimy nebyly změněny.

## Reprodukce

Pro reprodukci použijte [přípravu FAX a profilu](GEN2_DEEP_LAB_20261229.md) na Linuxu. Nastavte `T` na absolutní adresář měřené verze zdrojů. Příkazy spouštějte z kořene laboratoře, kde se načítají stejné nástroje pro obě ramena. V adresáři `$T/src` musí být stejný sestavený modul. Na vstupní soubor nepatří žádný další zapisovatel. Každé spuštění používá svou soukromou kopii.

```bash
export PYTHONPATH="$T/src:." PYTHONHASHSEED=0
taskset -c 0,4 python -m tools.gen2_perf_lab.restore_rows "$D/79/fax.sqlite" --age 14
taskset -c 0,4 python -m tools.bench_gen2_recovery "$D/79/fax.sqlite" --age 14 --restore-phases
taskset -c 0,4 python -m tools.gen2_perf_lab.restore_rows "$D/65/fax.sqlite" --age 9 --fork
taskset -c 0,4 python -m tools.bench_gen2_recovery "$D/65/fax.sqlite" --age 9 --fork --restore-phases
taskset -c 0,4 python -m tools.bench_gen2_recovery "$D/65/fax.sqlite" --age 9 --fork --restore-phases --cold-branches
```

Sonda dodatečných otisků a časovací průchody mají oddělené výstupy. Ke čtyřem srovnáním se používá pouze příkaz s `--restore-phases`. Sonda `restore_rows` zpřístupňuje stejnou kontrolu jako původní lokální pozorovatel W19 včetně objemu kódování a shody každé události.

Na stromu `66f15841f` prošlo 335 testů, včetně 22 cílených testů převzetí okna. Součástí byly i scénáře s poškozenými řádky, přímým čtením historie a ověřením samotných měřicích nástrojů. Testy spouštějte z čistého prostředí bez přepínačů profilu.

```bash
PYTHONPATH=src:. PYTHONHASHSEED=0 python -m pytest -q \
  tests/tools/test_perf_lab_*.py tests/experiment_gen2/test_perf_lab_*.py \
  tests/experiment_gen2/test_{gen2_restore_window,archive_facts,recovery_history}.py \
  tests/experiment_gen2/test_{l5_streaming_decode,gen2_l5_corruption_matrix}.py \
  tests/experiment_gen2/test_{checkpoint_events,gen2_archive_decode_memos}.py
```
