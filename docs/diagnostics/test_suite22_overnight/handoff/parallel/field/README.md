# Ověření souběhu změn testů, historie a úložiště

Na [další sestavě s FAX a rozšířeným úložištěm](reference/README.md)
prošlo všech 454 případů. Tato stránka popisuje předchozí dva stromy.
Na druhém prošlo 273 různých případů. Zachovávám i 35 samostatných výsledků před rozšířením.
Tyto dvě sady se překrývají a každá má vlastní SHA. Jde o lokální kontrolu
vybraných kombinací. Všechny samostatné PR vyžadují kontroly na své verzi.

## Původ jednotlivých stromů

1. [První zkouška úložiště](../combined.json) obsahuje piny #2189 → #2194
   → #2207 spolu s #2216, #2217, starší verzí #2221 na `72c4602a`,
   #2223 a přípravou W52 na `7d259b62`. Přesná verze #2207 je
   `4c2951eb3248352bc934bb88bf9a3ccd2db96825`.
2. [Doplňující změny](check/pins.json) přidávají #2198, #2204, #2206,
   #2195, #2225 a změny spouštěče W52 z `89688b12`. Jen `runtime_l5.py`
   ovlivnily dvě dílčí změny. Aplikace přesných rozdílů v obou pořadích
   dala stejný strom a inverze vrátila původní strom.
   Na `e5d0b2a8724b7ca3a04d6f78e65b4a44b5dd79a5` prošlo všech
   [35 kontrol](check/series.json) indexů, Finals a projekce zdroje forku.
   Čas procesu byl 5,444 s a CPU 4,374 s.
3. [Další čtyři soubory](transfer/pins.json) z #2230 odpovídají přesnému
   rozdílu `7e726802ab09f596d27d478dd8e96bfdfecf45ad` →
   `ff84826ed881a7b401d427fcad280312e02c5330`. U každého se kontroloval
   původní i konečný objekt. Stejnou sadu 35 případů jsem spustil znovu.

Nevznikla žádná vlastní úprava produkčního kódu ani zápis do větve jiného
vývojáře. Lokální commity zůstávají mimo vzdálené větve. Pro reprodukci
jsou rozhodující zdrojové SHA, pořadí změn a výsledné otisky stromů.
Autorské údaje a čas lokálních commitů mohou být jiné.

## Druhý strom včetně #2230

[Pořadí a rozsah](transfer/series.json) platí pro místní commit
`9a8e1b95ef71e95c76071edbc9c91d3dc99e9cb9`, strom
`22eba8559316259c46367d51cf5d080920aad4d8`. Všech sedm procesů zvlášť
použilo nové dočasné adresáře, Linux x86_64, CPython 3.11.16, pytest 9.2.0,
SQLite 3.53.1, Fast CI lock, `PYTHONHASHSEED=0` a `BETA_ENGINE_MATCH_WORKERS=0`.
Všechny tři fáze každého vybraného ID prošly. V každém JSON jsou argumenty,
prostředí, časy sběru, výsledek, CPU, RSS a Linux inblock/oublock.
Soubor stejného jména s příponou `.jsonl.gz` obsahuje všechny události.
Součet trvání procesů byl 3 153,813 s a CPU 2 466,811 s. Fronta ani
účtování runnerů zde nevznikají.

| Skupina | ID | Doba procesu v s | Pytest v s | CPU v s | Max RSS KiB |
|---|---:|---:|---:|---:|---:|
| [Indexy](transfer/indexes.json) | 35 | 4,346 | 3,467 | 3,465 | 128 224 |
| [Vlastník, Restore a předání historie](transfer/owners.json) | 32 | 160,053 | 156,567 | 135,881 | 452 584 |
| [Adresář historie](transfer/directory.json) | 11 | 3,119 | 2,591 | 2,245 | 60 140 |
| [Interní Admin a migrace](transfer/admin.json) | 24 | 304,871 | 301,499 | 210,877 | 775 748 |
| [Saved v2 a L5](transfer/pair.json) | 1 | 449,357 | 446,519 | 380,840 | 806 424 |
| [Osm modulů úložiště](transfer/storage.json) | 126 | 640,045 | 637,004 | 505,410 | 494 424 |
| [Kratší scénáře archivů](transfer/seasons.json) | 44 | 1 592,023 | 1 589,404 | 1 228,092 | 1 617 444 |

- [Párová kontrola](transfer/pair-observed.json) znovu doložila šest
  zápasů, 22 revizí Saved v2 a replay L5 s osmi kroky a devíti revizemi.
  Po obnovení S1W5 a pokračování do S1W6 zmizelo dokončení sezony z aktivní
  pozice. Zavřený předešlý stav byl kontrolován před Restore.
- `owners` zahrnuje i případy mimo kritický marker ze tří větví a novou
  kontrolu `test_gen2_inspection_transfer.py`. Žádné současné čtení v okně
  skutečného Chrome se zde neměřilo. Z těchto dat nelze potvrdit odezvu
  uživatelského rozhraní ve W61.
- `seasons` spustilo oba celé soubory s filtrem `not long_season`.
  W52, W61 a W80 potřebují vlastní dlouhá ověření. Starší úspěch #2225
  nelze přenášet mezi stromy.
- Testy úložiště kontrolují předepsaný izolovaný testovací tok. Nepoužívají
  přihlašovací údaje k uživatelskému Disku a nedokládají živé cloudové API.

Kontrolu shody ID, pořadí, fází, počtů i otisků uložených dat provede
`python verify.py` z tohoto adresáře. Archiv neumožňuje vykazovat budoucí
kontrolu jako již vykonanou.
