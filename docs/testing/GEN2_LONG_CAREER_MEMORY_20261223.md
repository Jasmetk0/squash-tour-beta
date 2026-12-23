# Generation II – paměť a čas dlouhých kariér, úplný Replay

**Draft / HOLD, 23. prosince 2026.** O sloučení rozhoduje Radim.
Základ je `ae7f73098186bfb709db4db2ce9c1b5c27e51ef3`. Bez databází, jmen hráčů
a lokálních cest. Všechny nové cesty jsou vypnuté, dokud je nezapne přepínač.

**Úplný Replay dvou referenčních FAX sezón doběhl pod limitem.** Všech 1 201 revizí
(152 turnajů, 10 516 zápasů) je bajtově shodných, bez audit anchoru. Celý strom
procesů měl špičku 3 872 MiB a běh trval 4 231 s. Původní kód má na stejné kariéře
a stroji špičku 6 677 MiB a 4 705 s, ve vlastním stromu by se tedy do 8 GiB
vešel také.

**Desítky sezón zatím možné nejsou.** Každé rozhodnutí o přihláškách ukládá znovu
všechny přihlášky od začátku kariéry a každé otevření znovu ověřuje Finals všech
minulých sezón. Obojí potřebuje rozhodnutí Radima, viz [Desítky sezón](#desítky-sezón).

## Proč noční běh narazil na 8 GiB

[Noční běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51194203175)
pustil Replay jako potomka procesu, který předtím obě sezóny odsimuloval a svou
paměť dál držel (jeho špička byla 6 724 MiB). Limit 8 192 MiB překročil součet obou.
Tři příčiny, každá změřená zvlášť:

1. **Dlouhé otevřené okno.** Uzavírací pravidlo drží všechny sloty zpět do týdne,
   kde začal nejstarší turnaj propojený s ještě otevřeným. Turnaje FAX se přes
   týdny překrývají, takže se okno řetězí. V S1 W18 má 88 slotů, asi 1 400 zápasů
   a 1,26 GB kanonického JSON, v S1 W42 je podobné. Python ho drží 4,7× větší.
   Velikost okna určuje kalendář sezóny, neroste s délkou kariéry.
2. **Nevrácená paměť.** Po uzavření okna zůstává živých asi 150 MB, proces ale
   drží 3,7 GB. Není to únik. V každé aréně alokátoru CPythonu zbude pár
   dlouhodobých objektů, a ta se pak nemůže vrátit systému.
3. **Seznamy přihlášek.** `SQUASH_GEN2_ENTRY_EVIDENCE_REUSE` z #2379 pamatuje až 64
   výsledků. Úplný seznam přihlášek jednoho rozhodnutí má v S2 82 600 položek
   (97 MiB) a znovu se čte jen ten předchozí. V S2 W17 tak drželo 1,2 GB zbytečně.
   Noční běh měl tento přepínač vypnutý, týkalo se to tedy až jeho zapnutí.

## Proč je S2 pomalejší než S1

Zpomalení nese hlavně rozhodování o přihláškách. Při stejných prvních šesti týdnech
sezóny (ordinály 61–66 a 122–127, původní kód, Replay):

| Příkaz | S1 CPU na příkaz | S2 CPU na příkaz | rozdíl za 6 týdnů |
|---|---:|---:|---:|
| `resolve-live-entry` | 2,44 s | 7,07 s | +62,3 s |
| `transition` | 2,04 s | 3,19 s | +5,8 s |
| `next-slot` (zápasy) | 4,11 s | 3,46 s | −26,0 s |
| `confirm-result` | 0,75 s | 0,79 s | +0,3 s |

Uložený výsledek rozhodnutí (`portfolio_result.applications`) nese **všechny přihlášky
od začátku kariéry**, i pro dávno odehrané turnaje. Za sezónu jich přibude asi 67 000,
takže každé další rozhodnutí je delší: 2,3 s ve W1, 3,5 s ve W15, asi 5 s ve W40 a 7 s
v S2. Seznam se přitom znovu čte, validuje, rozhoduje, zapisuje a komprimuje.

| Rozhodnutí v týdnu (ordinál) | Přihlášek | JSON výsledku | Komprimovaně |
|---|---:|---:|---:|
| S1 W11 (71) | 26 772 | 7,0 MB | 1,5 MB |
| S1 W57 (117) | 68 363 | 17,7 MB | 3,8 MB |
| S2 W57 (178) | 135 775 | 35,2 MB | 7,2 MB |
| S3 W41 (223) | 196 077 | 50,9 MB | 9,9 MB |

V profilu S2 W3–W5 připadá 20 z 56 s na opakované dekódování starých příkazů.
Noční běh měl všechny úsporné přepínače vypnuté, opakované čtení tedy platil celé.

Druhý skok je jednorázový: výběr hráčů pro Finals stál v Replay **320 s CPU jediným
příkazem**. Replay četl zápasy vítězů po jednom a pokaždé znovu validoval stejné
archivní sloty. Živý běh je už čte společně.

## Změny

| Změna | Přepínač | Co dělá |
|---|---|---|
| Kompakce historie | `SQUASH_GEN2_COMPACT_HISTORY=1\|verify` | Stejné neměnné hodnoty jedné události jsou jeden objekt a modely sdílejí tabulku klíčů. Nic se nevynechává ani znovu nedekóduje. |
| Čtení v Replay | `SQUASH_GEN2_REPLAY_READ_REUSE=1\|verify` | Replay čte zápasy pro Finals společně a použije Entry evidence jako živý běh. |
| Hlavičky revizí | bez přepínače | Replay drží jen dvojice (revize, otisk). Cíl Restore se čte a ověřuje znovu. |
| Seznamy přihlášek | v rámci Entry evidence | Zůstávají jen dva nejnovější. |
| Měření | `tools/measure_gen2_replay_memory.py` | Úplný Replay ve vlastním stromu procesů. Paměť stromu vzorkuje po 250 ms a při překročení limitu běh ukončí. Není to tvrdý limit operačního systému, kratší špička může uniknout. |

### Zachované kontroly

- `replay_check` dál po každé revizi porovnává každou komponentu, souhrn, kroky
  i oba otisky s uloženými bajty.
- Každý archivní řádek se dál čte, rozbalí a porovná se svým SHA-256. Každý slot
  se aspoň jednou za příkaz celý validuje.
- `verify` u kompakce porovná úplný typovaný obsah události před a po, u čtení
  v Replay porovná společné čtení s jednotlivým a znovu sestaví každý fakt.
- `SQUASH_GEN2_REPLAY_READ_REUSE` vynechává opakovaná dekódování uvnitř jednoho
  Replay. Pro zcela nezávislý audit ho nechte vypnutý.

## Měření

Jeden stroj: 4 vCPU Intel Xeon 2,10 GHz, 16 GB RAM (limit příkazů 14,3 GB), CPython
3.12.3, kompilovaný zapisovač. Všechny ostatní přepínače výkonu vypnuté.

### ABBA na stejných úsecích, bez zátěže přes počet jader

Úsek se přehraje z uloženého stavu, každá revize projde `replay_check`.

| Úsek | A CPU (2 běhy) | B CPU (2 běhy) | A špička | B špička |
|---|---:|---:|---:|---:|
| S1 W5–W9, 54 revizí | 120,8 / 119,8 s | 124,9 / 125,8 s | 1 465 MiB | 870 MiB |
| S2 W3–W5, 30 revizí | 87,1 / 99,3 s | 83,5 / 86,0 s | 1 902 MiB | 1 561 MiB |

A je `ae7f7309`, B je `961edfa8` s oběma novými přepínači. V S1 stojí kompakce asi
4 % CPU navíc, v S2 ji úspora na přihláškách převáží. Druhý běh A v S2 byl pomalejší
bez známé příčiny, úsporu v S2 proto berte jako 3 až 13 %.

### Úplný Replay dvou sezón

Kariéra vznikla znovu podle nočního nastavení (1 040 hráčů, seed 2030001, RNG v2,
tři plánované sezóny). Počty se shodují s nocí: 1 201 příkazů, 152 turnajů, 10 516
zápasů. Shodu otisku s nočním během ověřit nelze, ten otisk není dostupný. Obě varianty
běžely současně, každá nad vlastní kopií, a vedle nich třetí sezóna.

| | Původní kód | Nový kód |
|---|---:|---:|
| Výsledek | 1 201 z 1 201 revizí shodných | 1 201 z 1 201 revizí shodných |
| Špička celého stromu procesů | 6 677 MiB | 3 872 MiB |
| Špička v S1 | 5 925 MiB | 3 007 MiB |
| CPU S1 | 1 943 s | 1 809 s |
| CPU S2 | 2 683 s | 2 348 s |
| Celkový čas | 4 705 s | 4 231 s |

Většina kariéry vznikla novým kódem s `961edfa8` nebo starším. Že ji původní kód
přehrál bajtově shodně, zároveň dokládá, že nové cesty nemění uložený výsledek.

### Živá simulace

Se všemi úspornými přepínači a kompakcí měla S3 (75 turnajů, Finals, 5 258 zápasů)
špičku 4 177 MiB, včetně závěrečného otevření a Restore. Noční běh měl za dvě sezóny
6 724 MiB. Před opravou seznamů přihlášek rostl stejný proces v S2 na 6 538 MiB.

### Replay do S2 W6

Jiná kariéra (starší RNG), 682 revizí, obě varianty současně, bajtově shodné.
Špička procesu 5 817 MiB původně a 2 741 MiB s kompakcí.

## Desítky sezón

Změřeno na jedné až třech dokončených sezónách. Hodnoty pro 10 a 25 sezón jsou
**odhad přímkou nebo součtem**, ne měření.

| | 1 sezóna | 2 | 3 | odhad 10 | odhad 25 |
|---|---:|---:|---:|---:|---:|
| Databáze | asi 0,9 GB | 1,89 GB | 3,01 GB | 14 GB | 63 GB |
| z toho příkazy (přihlášky) | 0,17 GB | 0,41 GB | 0,78 GB | 7,5 GB | 46 GB |
| Cold open | 101 s | 177 a 215 s | 309 s | 18 min | 44 min |
| Restore | | 260 s | 532 s | | |
| Špička Replay | 3,0 GB | 3,9 GB | | nad 8 GiB | nad 8 GiB |

Cold open za 1 sezónu je z kariéry v S2 W6, časy ovlivnila souběžná zátěž. Za sezónu přibude kolem 0,85 GB špičky
Replay, limit 8 GiB by tak padl zhruba v sedmé sezóně.

**Co s délkou kariéry neroste:** otevřené okno zápasů, historie zápasů v paměti,
souhrn revize (2 MB) ani uložené zápasy na sezónu (0,62 GB).

**Co roste a co s tím:**

1. **Úplný seznam přihlášek v každém rozhodnutí.** Roste disk (kvadraticky), čas i paměť.
   Náprava je nová verze uloženého výsledku, která nese jen přihlášky k turnajům,
   jež ještě neskončily. Musí platit jen pro nové kariéry. Pozor: potvrzené staré
   přihlášky dnes obsazují čísla priorit, takže by se nové priority lišily. Proto
   je to rozhodnutí o pravidle a formátu, ne pouhá optimalizace. Neimplementováno.
2. **Ověření Finals všech minulých sezón při každém otevření a Restore**, asi 105 s za
   sezónu. Kvůli čtyřem zápasům se validuje kolem 83 archivních slotů. Náprava je
   uložený výsledek ověření neměnného archivu, což mění model důvěry. Neimplementováno.
3. **Úplný Replay** trvá asi 40 minut CPU na sezónu a běží v jednom vlákně. Úseky
   z uložených stavů prošly `replay_check` samostatně, Replay by tedy šlo rozdělit
   do více procesů a po přerušení navázat. Je to návrh, důkaz úplnosti zatím chybí.

Doporučené pořadí je 1, 2, 3. První bod je jediný, který brání desítkám sezón
ve všech třech rozměrech: disk, čas i paměť.

## Nezávislá revize

Revize jiným agentem (kód do `98dd1a4f`) nenašla změnu hodnoty ani oslabenou kontrolu.
Prošlo 3 000 náhodných grafů na Pythonu 3.12, po 1 000 na 3.11 a pod ASan/UBSan a 500 míst
s vynucenou chybou alokace. Opraveno v `8f2baeaa`: ztracený režim `verify` sdílených
názvů polí, třídy přibývající s každým načtením a modely s vlastními `__slots__`.

Druhá revize prošla zbytek změn (`98dd1a4f` až `d0feaf38`) a měla jen tři drobné nálezy.
Opravené jsou dva: souběžný první popis stejné třídy ve dvou vláknech a měřicí nástroj,
jehož potomek přežil ukončení rodiče. Třetí je vlastnost, se kterou je třeba počítat:
se zapnutým `SQUASH_GEN2_REPLAY_READ_REUSE` skončí Replay chybou, když do stejného
souboru mezitím zapíše někdo jiný. Dlouhý audit proto pouštějte nad kopií.

Selhání kompakce (po koordinační revizi):

- **Před zápisem do žurnálu** se nic nezmění a stejný runtime pokračuje.
- **Po zápisu** je krok trvalý, ale runtime ho nepřijal celý. Takový runtime teď
  výslovně odmítne čtení, náhled, opakování, další krok, Save i Restore a žádá nové
  otevření. To krok obnoví ze žurnálu a kariéra pokračuje se stejnými otisky jako
  nepřerušená. Ochrana platí i bez kompakce.
- **Po zápisu Save nebo Restore** platí totéž. Nezávislá revize tu našla starší chybu:
  selhala-li paměť hned po zápisu, runtime pracoval dál a mohl uložit Save, který už
  úplný Replay nedokázal zopakovat. Uložená data před tím Save zůstala v pořádku.
- **Odmítne-li SQLite samotný zápis** (třeba plný disk), krok není v žurnálu, runtime zůstane
  použitelný a uživatel vidí původní chybu.
- **Při otevření** se kariéra neotevře a databáze zůstane beze změny.

Ověřuje `tests/experiment_gen2/test_gen2_compact_history_runtime.py` vloženou chybou
v samostatných procesech, spolu se čtyřmi souběžnými čtenáři během Save. Matice
Windows, Linux x64 a Linux ARM ho spouští s čerstvě sestaveným modulem a přeskočený
test bere jako chybu.
