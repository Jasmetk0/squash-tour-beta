# Kontrola návaznosti FAX, W61 a úložiště

Na lokálním stromu `ffba8eb627983e20829d9c0886c8708c234b84fa` prošlo
**454 odlišných případů** v devíti procesech. Všech 273 dříve vybraných ID
se opakuje přímo na této kombinaci. Přibylo 99 případů FAX, 65 kvalifikace
a 17 případů úložiště. Každý případ má úspěšnou přípravu, tělo i úklid.

[Konkrétní Git objekty](pins.json) zahrnují nový #2207 na
`a8342ebdf0dac2f6995e88d8529a8f95de7e8a61`, #2205, #2232 a #2234
včetně #2211. Výchozím bodem je [druhý strom](../transfer/pins.json).
Lokální commit `75bff666838c6036bc59af01462188196b29250c` přidává
také rozdíl testů žebříčku z `6dbc56b0` a spouštěče W52 z `ac7e2c8d`.
Nová cesta workflow žebříčku a dokumentace W52 byly mimo výběr.
U jednotlivých rozdílů jsem ověřil zdrojové a cílové objekty, druhé
přípustné pořadí a obnovení původního stromu obrácenými změnami.
[Stav pěti dotčených PR](snapshot.json) pochází ze samostatného dotazu
v 08.54 UTC. #2205 a #2211 jsou zde zaznamenány pouze jako zdrojové piny.

| Skupina | ID | Doba procesu v s | Pytest v s | CPU v s | Max RSS KiB |
|---|---:|---:|---:|---:|---:|
| [FAX](fax.json) | 99 | 42,475 | 39,743 | 38,546 | 261 796 |
| [Kvalifikace](qualify.json) | 65 | 3,269 | 2,648 | 3,118 | 124 116 |
| [Indexy](indexes.json) | 35 | 4,091 | 2,795 | 3,860 | 126 396 |
| [Vlastník, Restore a předání](owners.json) | 32 | 149,418 | 147,124 | 139,148 | 454 512 |
| [Adresář historie](directory.json) | 11 | 2,168 | 1,952 | 2,051 | 60 164 |
| [Interní Admin a migrace](admin.json) | 24 | 277,816 | 274,527 | 214,888 | 773 756 |
| [Párový běh](pair.json) | 1 | 450,275 | 447,637 | 376,956 | 803 684 |
| [Úložiště](storage.json) | 143 | 825,147 | 822,862 | 660,895 | 526 968 |
| [Kratší scénáře archivů](seasons.json) | 44 | 1 559,927 | 1 556,795 | 1 216,160 | 1 662 444 |

[Celkový záznam](series.json) uvádí 3 314,585 s doby procesů a 2 655,623 s
CPU. Každý JSON má související soubor událostí se stejným názvem
a příponou `.jsonl.gz`. Běhy sdílely hostitele s jinými experimenty.
Různé rozsahy a piny neumožňují přisoudit rozdíl časů žádné optimalizaci.

[Obě větve párového běhu](pair-observed.json) skončily se stejnými otisky
po W5, W6 i přechodu sezony. Po Restore a opakovaném dokončení W6 znovu
vznikl původní otisk W6. Při přechodu je uzavřená sezona 0 ve výpisu,
po návratu před přechod je seznam znovu prázdný. To neověřuje samostatně
hlášenou ztrátu seznamu za běžného pokračování do S2W2.

Rozsah je lokální. Zahrnuje nové cílené spuštění na tomto stromu, bez živého
Google Drive, bez dlouhých sezon, bez měření skutečného UI W61 a bez
přenosu výsledků na další verze. Úplnost událostí, vazbu na oba předchozí
stromy a otisky žebříčku kontroluje `python ../verify.py`.
