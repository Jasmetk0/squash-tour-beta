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

## Interpretace W19

Shodly se cílový kořen, checkpoint, pořadí výsledků, žebříček, předci, obsah větve i nový start. Při zátěži velkým oknem klesl čas i CPU při převzetí ve všech dvojicích. Pokles vrcholu RSS je menší a v jedné dvojici činí jen 0,36 %. Čas celého Restore určuje především ověření předka. Na něm pokus nic nemění. Rozptyl této fáze stačí k obrácení výsledku celku.

Měření vzniklo v oddělené pracovní kopii B. Vstup A i B identifikuje SHA-256 souboru `runtime_l5.py` v příloze JSON. Kandidát k převzetí změny vyžaduje ještě zkoušku na kratším okně včetně Fork. Samotné časování nevylučuje chybu při souběhu po zápisu.

Pro reprodukci použijte [přípravu FAX a profilu](GEN2_DEEP_LAB_20261229.md) na Linuxu. Nastavte `T` na absolutní adresář měřené verze zdrojů. Příkazy spouštějte z kořene laboratoře, kde se načítají stejné nástroje pro obě ramena. V adresáři `$T/src` musí být stejný sestavený modul. Na vstupní soubor nepatří žádný další zapisovatel. Každé spuštění používá svou soukromou kopii.

```bash
export PYTHONPATH="$T/src:." PYTHONHASHSEED=0
taskset -c 0,4 python -m tools.gen2_perf_lab.restore_rows "$D/79/fax.sqlite" --age 14
taskset -c 0,4 python -m tools.bench_gen2_recovery "$D/79/fax.sqlite" --age 14 --restore-phases
```

Sonda dodatečných otisků a časovací průchody mají oddělené výstupy. Ke čtyřem srovnáním se používá jen druhý příkaz. První příkaz zpřístupňuje stejnou kontrolu jako původní lokální pozorovatel W19 včetně objemu kódování a shody každé události.
