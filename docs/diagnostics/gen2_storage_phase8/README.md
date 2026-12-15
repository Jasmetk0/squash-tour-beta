# Phase 8 · Soukromé checkpointy, přenos a obnova

**Rozhodnutí pro interní pilot** — ponechat ověřené bloky 64 KiB, zlib 6 a neměnné balíky do 4 MiB. Záloha obsahuje plný index vybrané reference. Další checkpoint přidá jen nová data a nový index. Katalog se vydává odděleně po ověření dat. Tato varianta má skutečnou kontrolu enginem na FAX a testy obnovy na Windows i Linuxu. Nemění sportovní pravidla, databázové schéma, seedy ani autoritu historie Saved.

**Vzdáleně ověřených kariér je nula.** Provozní cloudový zápis zůstává zastavený. Dostupná metadata neposkytují úplné účetnictví všech verzí, rezervací, historie a prostoru účtu. Chybí privátní spouštěč s propojením ověřené binární kopie a příslušného přístupu. Žádná uživatelská data nejsou v těchto podkladech. Samotné logy ani kontrolní součty neobnoví zaniklou SQLite.

[Práce s archivem a podmínky Drive](../../GEN2_PRIVATE_TRANSPORT_V2.md) · [Všechna porovnání](comparisons.md) · [Měření kodeků a L5](measurements.jsonl) · [Balíky](packs.json) · [Obnovy a přesné verze](evidence.json) · [Modely](projections.json)

## Co bylo skutečně změřeno

[Samostatný běh FAX](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49411871132/job/152089067650) používal čistý checkout `c72f21e599d526de55a8995652e6032fce4559d8` a [diagnostický ovladač](https://github.com/Jasmetk0/squash-tour-beta/blob/5a049f1914d4446c0de3863dfaf97f824a003a1c/p8_fax.py). Běžel bez přístupu k soukromému cloudu na Linuxu s Pythonem 3.11.16. Všechna měření byla provedena na dočasných testovacích databázích. Původní pokus zastavila kontrola smíšeného checkoutu. Opakování použilo `python -P` a explicitní cestu k nástrojům správného enginu. Žádná verifikační podmínka se nevypínala.

| Vstup dvou generací | Původní B | Balíky a oba indexy B | Přírůstek druhého B | Soubory | Úspora |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nativní FAX, 1 000 hráčů | 511 811 584 | 62 578 194 | 39 088 214 | 18 | 87,77 % |
| L5, 1 000 hráčů, W2 otevřená až W5 dokončená | 66 248 704 | 49 867 985 | 34 136 419 | 15 | 24,73 % |

Počítáme každý uložený soubor jednou podle jeho délky. Tyto částky zahrnují oba indexy, nezahrnují širší katalog, pracovní prostor ani cloudové verze. [Předchozí nativní měření](https://github.com/Jasmetk0/squash-tour-beta/blob/038348c85d13369fbbd9b2c5f1c0adb5c29e003b/docs/diagnostics/gen2_phase7/storage.json) uvádělo 62 779 847 B a 5 790 samostatných objektů. Při shodných velikostech vstupů a ověřené linii se nyní ukládá o 99,69 % méně objektů. Rozdíl ve velikosti je jen 201 653 B. Přínosem seskupení je hlavně počet přenosů. Otisk manifestu verzuje i checkout, takže nejde o archiv téže binární verze enginu.

### Úplné lokální obnovy

| Bod | Bloky | Index B | Již známé komprimované B | Zápis s | Obnova s | Kontrola |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Předstart | 2 224 | 105 461 | 0 | 1,600 | 6,605 | 5 revizí |
| Po losu | 5 587 | 262 515 | 21 299 444 | 4,005 | 14,928 | 14 revizí |
| Otevřená W2 | 244 | 14 383 | 0 | 0,293 | 7,645 | Migrace a otevření |
| Po W5 | 768 | 39 084 | 15 680 132 | 0,959 | 103,459 | 23 revizí, 48 příkazů |

Všechny čtyři obnovené soubory odpovídají SHA-256 uložené SQLite. Všechny pokusy o opakované uložení přidaly nulu. Nativní příprava pokračovala z obnoveného předstartu přes validaci a los. Po migraci se z nové samostatné obnovy W2 provedlo sportovní pokračování s opakovaným Save, novými procesy ve W2 a při postupu do W5 a ověřením původní linie. Restart procesů využil stejné nezměněné diagnostické doklady. Vlastní W5 byla znovu obnovena s replayem bez kotvy. Nepřidával se další týden po W5.

Časy obnovy obsahují ověření původním nástrojem v novém procesu. U W5 připadlo 103,05 s CPU na potomky a 0,24 s CPU na rodičovský proces. Pouhé sestavení a bajtová kontrola v ostatních velikostech trvaly přibližně 0,22 s bez plné validace. Snížení počtu souborů tedy samo nevyřeší čas replaye. Kontrolu kvůli rychlosti nevypínat.

### Velikost transportních celků

V obou tabulkách je sloupec Objektů součet unikátních souborů obou generací bez katalogu. Čtení je počet mediálních přenosů pro obnovu druhého bodu s prázdnou cache, tedy balíky, vybraný index a jeden katalog. Poslední sloupec uvádí délky potřebných balíků a indexu bez dosud nevydaného katalogu. Model HTTP předpokládá kontrolu dvou složek před i po čtení, dvě kontroly metadat objektu a jedno čtení média. Jde o výpočet pro stávající adaptér, bez opakování, autorizace a inventury. Skutečné požadavky na Drive ani propustnost sítě se neměřily.

#### Nativní dvojice

| MiB | Uloženo B | Úspora | Disk B | První B | Druhý navíc B | Indexy B | Objektů | Čtení | HTTP odhad | Stažené B |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 62 580 960 | 87,77 % | 62 681 088 | 23 490 756 | 39 090 204 | 370 742 | 63 | 62 | 434 | 61 428 036 |
| 4 | 62 578 194 | 87,77 % | 62 619 648 | 23 489 980 | 39 088 214 | 367 976 | 18 | 18 | 126 | 62 472 733 |
| 8 | 62 577 404 | 87,77 % | 62 590 976 | 23 489 861 | 39 087 543 | 367 186 | 10 | 10 | 70 | 62 472 062 |
| 16 | 62 577 354 | 87,77 % | 62 590 976 | 23 489 853 | 39 087 501 | 367 136 | 7 | 7 | 49 | 62 472 020 |

#### Migrovaná dvojice

| MiB | Uloženo B | Úspora | Disk B | První B | Druhý navíc B | Indexy B | Objektů | Čtení | HTTP odhad | Stažené B |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 49 869 873 | 24,72 % | 49 958 912 | 15 732 021 | 34 137 852 | 55 355 | 51 | 51 | 357 | 49 855 035 |
| 4 | 49 867 985 | 24,73 % | 49 897 472 | 15 731 566 | 34 136 419 | 53 467 | 15 | 15 | 105 | 49 853 602 |
| 8 | 49 867 626 | 24,73 % | 49 881 088 | 15 731 463 | 34 136 163 | 53 108 | 9 | 9 | 63 | 49 853 346 |
| 16 | 49 867 526 | 24,73 % | 49 881 088 | 15 731 430 | 34 136 096 | 53 008 | 6 | 6 | 42 | 49 853 279 |

Všechny čtyři velikosti prošly přesným sestavením celkem 16 databází. Plná validace Phase 6 s požadovaným replayem L5 proběhla u 4 MiB. Menší balíky snižují přenos nesouvisejících částí původních dat, ale na nativní dvojici by 1 MiB vyžadoval 62 mediálních čtení místo 18. Další síťové srovnání má zahrnout také 8 MiB. U 16 MiB může opakování přerušeného čtení přenášet až čtyřnásobek výchozí velikosti. Doporučené 4 MiB jsou otestovaná výchozí volba před skutečným pilotem. Nejde o prokázané síťové optimum.

## Komprese a opětovné využití částí SQLite

[Porovnání všech variant](comparisons.md) obsahuje 20 variant pro každou ze tří dvojic a tři doplňkové varianty přeskupení pro každou ze dvou dvojic L5. Celkem 66 běhů porovnalo shodu 132 rekonstruovaných databází. [Malá dvojice](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49411880003/job/152089101361) je samostatný test osmi hráčů. Experimentální jednotný index je odlišný od plného privátního archivního formátu.

- **Nativní vstupy** měly nejmenší součet při Zstandard 1 a blocích 1 MiB. Naměřeno 43 183 727 B a 1,036 s pro zápis. Proti zlib 6 s 64 KiB ve stejném experimentu je to o 31,07 % méně bajtů. Bloky 64 KiB se společnou kompresí po 1 MiB skončily těsně za nimi s 43 348 857 B. Volitelná systémová knihovna byla použita pouze pro měření na Linuxu. Před zavedením ověřit distribuci pro Windows, ABI, licence, dlouhodobý dekodér a samostatnou migraci. Žádná nová povinná závislost.
- **L5** vykázala při kontrole staršího měření zlib 6 po 256 KiB přesně 65 473 893 B před deduplikací a 50 129 045 B po ní. To je 1,17 % a 24,33 % bez indexů. Po přidání 15 794 B indexů má tato varianta 50 144 839 B. [Kontrolní měření Phase 7](https://github.com/Jasmetk0/squash-tour-beta/blob/038348c85d13369fbbd9b2c5f1c0adb5c29e003b/docs/diagnostics/gen2_phase7/fax-prefix.json).
- **Neměnné části** obsahovaly ve W2 celkem 56 těl blobů s 15 758 185 B. Ve W5 zůstalo všech 15 758 185 B přesně shodných z celkového payloadu 49 739 299 B. Čtyři původní uzavřené segmenty zabíraly jen 5 265 B. Velká část obsahu je v odkazovaných prvcích. V tabulce l5_payload_only se skupiny překrývají, proto se nesčítají.
- **Přeskupení fyzických záznamů L5** přineslo 49 355 946 B včetně inverzní mapy. Nejlepší běžná varianta se Zstandard 1, 64 KiB a skupinami 1 MiB měla 49 590 974 B. Úspora dalších 235 028 B odpovídá 0,47 %. Špička RSS přitom vzrostla z 33 772 na 89 452 KiB a pracovní prostor z 99 906 238 na 150 134 694 B. Pro tuto dvojici složitější cestu do provozu nezařazovat. Rozhodnutí lze přezkoumat na pozdních skutečných snímcích. Autoritou zůstává ověřená SQLite.

## Ověření obnovy

[Samostatný běh Windows a Linux](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49415408986) na `02435f9d873e16d923234ef0b2c8996ce5d10f53` prošel na obou systémech. Každý provedl stejných 116 testů. Rozdělení bylo 114 cílených kontrol a dva úplné průchody s izolovanými SQLite osmi hráčů, reálným API a Save. Běhy na předchozích revizích se nesčítají.

| Systém | Původní SQLite celkem | Místní první přírůstek | Místní druhý přírůstek | Součet šesti objektů | Obnovy shodné po bajtech |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Windows, Python 3.12](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49415408986/job/152101533797) | 995 328 B | 299 757 B | 321 700 B | 621 457 B | 2 ze 2 |
| [Linux, Python 3.11.16](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49415408986/job/152101534148) | 995 328 B | 296 566 B | 317 568 B | 614 134 B | 2 ze 2 |

Oba průchody CLI použily samostatné procesy pro vytvoření trezoru, předběžnou kalkulaci, uložení, výpis a obnovu. Kalkulace se u obou generací rovnala skutečnému přírůstku a nepřidala záznam do seznamu. Šest objektů zahrnuje dva balíky, dva indexy a dva katalogy. Nezapočítává lokální konfigurační soubor, oddělené důvěryhodné doklady, cache a pracovní DB. Při obnově se kontroloval engine, Run, Branch, Saved HEAD, kořen, přesné bajty a historie L5 bez kotvy. Následoval Preview, skutečný další slot s vybranými zápasy, Execute, Save a nový server s kontrolou nové čisté hlavy. Obnovená byla i předchozí generace. Každá platforma použila vlastní vstupy a shodné prostředí při zápisu i obnově. Tento test nedokládá přenos mezi OS nebo verzemi.

Samostatný průchod s paměťovou náhradou přenosu a skutečnou herní vrstvou vyžádal z chladné cache čtyři objekty a ověřil jeden příkaz replaye. Obnova trvala na Linuxu 2,95112 s a na Windows 4,047 s. Délka nereprezentuje skutečnou síť. Odlišné délky malých archivů mezi průchody nelze přisoudit pouze platformě. Jde o nezávislé vstupy.

| Skupina | Případů na systém | Doložený rozsah |
| --- | ---: | --- |
| Katalog a transport | 39 | Chybějící či poškozený balík, záměna řezu, podvrh indexu, změna manifestu, cizí identita a verze, mez dekomprese, disk, symlinky, přerušení, souběh, neúplná inventura, duplicita a ověření dřívější generace |
| Rozhraní Drive | 37 | Offline náhrada HTTP, neúplný přenos, rozsahy, odmítnutí oprávnění, jiné umístění a vlastnictví, změny během čtení, kontrola stavu po ztrátě odpovědi |
| Inventura a kapacita | 29 | Identita klienta, přímé umístění, stránkování, revize, koš, nevydané soubory, rezervace, zamítnutí při neznámém stavu a překročení limitu, model růstu |
| Diagnostiky komprese a L5 | 9 | Porovnání kodeků, mapování původních stránek, přetečení záznamů, obnovení bez dřívějšího indexu, detekce poškození |
| Trezor a příkazová řádka | 2 | Izolace autority, odhad bez zápisu, kontrola lokální kopie, Save a restart |

[První ověření s předchůdci Phase 6 a 7](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49411880003) mělo 103 případů na revizi `c72f21e599d526de55a8995652e6032fce4559d8`. [Následné ověření](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49412517454) na `4c3b901a` zahrnulo 112 případů a [meziverze na obou platformách](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49413489568) 115 na `db70f976`. Po revizi byly doplněny kontroly příslušnosti inventury, nepoužitých výřezů, umístění starších souborů, dříve odeslaných rezervací a kapacity pro prázdnou cache. Samostatný běh nenahrazuje Fast CI nebo produktové schválení.

## Kapacita a citlivost na četnost záloh

[Phase 6](https://github.com/Jasmetk0/squash-tour-beta/blob/038348c85d13369fbbd9b2c5f1c0adb5c29e003b/docs/diagnostics/gen2_phase6/fax-verified.json) zaznamenala osm migrovaných checkpointů od W2 do S2 W2. Jejich logický součet je 2 973 384 704 B, s nativním předstartovním bodem 3 119 095 808 B. Jde o součty tehdejších nekomprimovaných souborů. Všech devět položek uvádí `retained=false`. Samotné kontrolní součty neumožňují znovu změřit kompresi W13, W26, W39, W52 ani Finals.

Pouze pro plánování používáme přírůstek první sezony 575 021 056 − 15 933 440 = 559 087 616 B u 1 000 hráčů. V tabulce je **model v desetinných GB**, nezávislý na kompresi úvodního FAX. Předpokládá stejný další roční přírůstek a změnu 1 % již existujících bajtů při každém snímku. Populace se modeluje proporčně. Každá kariéra má vlastní výchozí bod. Větve se liší od druhé sezony a dále nesdílejí přírůstky. Režie indexu je modelová. Chybí další účtované položky projektu včetně katalogů. Žádné číslo není rezervací ani příslibem kapacity.

| Kariéry | Větví od S2 | Hráčů | Bodů za sezonu | S1 | S2 | S5 | S10 | S25 | S50 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 1000 | 1 | 0,58 | 1,14 | 2,88 | 5,92 | 16,03 | 36,22 |
| 1 | 1 | 1000 | 4 | 0,59 | 1,18 | 3,14 | 6,93 | 22,31 | 61,31 |
| 1 | 1 | 1000 | 13 | 0,62 | 1,31 | 3,90 | 9,96 | 41,15 | 136,59 |
| 1 | 1 | 1000 | 61 | 0,79 | 1,97 | 7,96 | 26,09 | 141,64 | 538,06 |
| 2 | 1 | 1000 | 4 | 1,17 | 2,37 | 6,28 | 13,86 | 44,62 | 122,63 |
| 5 | 1 | 1000 | 4 | 2,94 | 5,92 | 15,69 | 34,65 | 111,56 | 306,57 |
| 1 | 3 | 1000 | 4 | 0,59 | 2,38 | 8,24 | 19,61 | 65,76 | 182,77 |
| 1 | 1 | 500 | 4 | 0,29 | 0,59 | 1,57 | 3,46 | 11,16 | 30,66 |
| 1 | 1 | 2000 | 4 | 1,17 | 2,37 | 6,28 | 13,86 | 44,62 | 122,62 |

**Nejcitlivější je míra přepisování starých dat.** U jedné kariéry s tisícem hráčů a čtyřmi snímky za rok dává pro S25 čisté přidávání 15,38 GB. Při přepisu 1 % vychází 22,31 GB. Při přepisu 5 % a růstu nového ročního přírůstku o 2 % je to 60,28 GB. Ani příznivý případ nedokládá volnou kapacitu pro celý projekt. Četnost ukládání a retence zůstávají na rozhodnutí vlastníka. [Strojové scénáře](projections.json) včetně úplných kopií lze obnovit pomocí `python -m tools.phase8_budget scenarios`.

## Opakování a omezení

Pro měřicí experiment používej pouze dvě ověřené neaktivní kopie bez WAL a žurnálu. V čistém checkoutu je spusť příkazem `python -m tools.phase8_bench DB1 DB2 --label l5` a u samostatného L5 také `python -m tools.phase8_payload DB1 DB2 --label l5`. Žádný diagnostický index nepoužívej jako dlouhodobý archiv. Záznamy FAX a testy CLI vznikly na různých uvedených SHA. Stejná verze pro vytvoření a obnovu byla vyžadována uvnitř každého běhu. Neexistuje schválená migrace mezi nimi.

Dlouhodobá evidence je pouze agregovaná. Veřejný testovací hostitel nemá dostat privátní data ani oprávnění. Přístup k reálné službě, souhlas vlastníka, pravidla retence a jakékoli externí vydání podléhají samostatnému posouzení. Společný limit projektu zahrnuje i Archive. Nevydávat lokální výsledky nebo součet z neúplného výčtu za zůstatek cloudového rozpočtu.

## Kontrola změn projektu během přenosu

[Kontrolní běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49491128045) na Linuxu spustil totožný soubor testů proti dvěma verzím. Na [původním vydavateli s novými testy](https://github.com/Jasmetk0/squash-tour-beta/commit/e3952f2ce3cf9e348694a20fc967cbdbe3696de4) všech 16 nových případů skončilo chybějícím odmítnutím. Na [opravě](https://github.com/Jasmetk0/squash-tour-beta/commit/b8b1a9c9eb8d346c849d471db66da978d6ecc9e8) prošlo 130 rychlých případů na Linuxu i Windows. Tento běh vyřadil dvě delší zkoušky obnovy. Jejich výsledek se posuzuje zvlášť.

- Jeden případ vrací snímek připravený před získáním zámku. Druhý vyčerpá prostor účtu po zápisu objektů, kdy zbývá nahrát katalog.
- Sedm změn se zkouší ve dvou okamžicích. Jde o neočekávaný přírůstek, chybějící původní katalog, změnu obsahu, přesun, novou starší verzi, překročení limitu a neúplné pokrytí historie. Testy po každém zamítnutí obnoví předchozí syntetický obsah, potom dokončí opakovaný přenos bez duplicitních zápisů. Simulují vrstvu herní obnovy.
- Samostatný test `test_phase8_drive_recovery.py` spouští skutečný herní server a SQLite. Nahrazuje metodu `Drive._exchange` a čekání při opakování. Po uložení prvního objektu vrátí HTTP 503. Další výpadek zabrání závěrečnému odečtu kvóty. Test vyžaduje prázdný důvěryhodný ukazatel, zachování rezervací, nulový nový přenos při dalším pokusu a obnovu klientem pouze pro čtení. Dále kontroluje SHA-256, replay bez kotvy, další sportovní slot, Save a restart. Síť, skutečný účet, autorizaci ani přenos mezi hostiteli tím ověřit nelze.

Pro opakování použij na stejném čistém SHA uzamčené závislosti a spusť `python -m pytest -sv tests/experiment_gen2/test_phase8_catalog.py tests/experiment_gen2/test_phase8_drive_recovery.py tests/experiment_gen2/test_phase8_reference.py`. Pro měření nákladů rozlišuj přenos obsahu od čtení metadat a rezervací ID. Počet volání v syntetickém testu zahrnuje i umělé stránkování. [Postup při výpadku](../../GEN2_PRIVATE_TRANSPORT_V2.md) počítá se zachováním všech již nahraných dat.
