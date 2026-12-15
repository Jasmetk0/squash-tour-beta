# Měření bezeztrátového transportu

[Závěry a zdrojové běhy](README.md) · [Přesné metriky](measurements.jsonl) · [Měření skutečného formátu v2](packs.json)

Jde o dočasný experiment s jednotným binárním indexem. První sloupec uvádí algoritmus, úroveň a velikost bloku. LZ4 bez čísla je běžná varianta, LZ4 9 používá HC. Označení raw představuje deduplikované bloky bez komprese. CDC rozhoduje podle CRC32 stránky po 4 KiB v intervalu 16 až 256 KiB. Skupina znamená společnou kompresi pouze nových bloků do rámců nejvýše 1 MiB. Výchozí velikost přenosového souboru je 4 MiB.

Uloženo je součet přesných délek všech unikátních datových souborů a obou soběstačných indexů. První přírůstek je rozdíl sloupců Uloženo a Přírůstek. Časy jsou součtem dvou bodů v každé variantě. Zápis zahrnuje čtení, kontrolní součty, deduplikaci, kompresi a zápis s fsync. Obnova znovu načítá příslušný index, ověří každý potřebný přenosový soubor, rekonstruuje SQLite a synchronizuje ji. Kontrola samostatně porovná původní a obnovenou DB po bajtech i podle SHA-256. V tabulkách je čas v sekundách. Špička RSS patří samostatnému procesu varianty. Pracovní prostor zahrnuje uloženou dvojici a největší rozpracovanou obnovu bez vstupních souborů. Operační systém mohl číst z cache. Pořadí bylo pevné, každá varianta byla měřena jednou. Malé rozdíly v čase neposuzovat jako stabilní pořadí.

## Nativní FAX

Předstartovní stav a stav po kontrole přihlášek a losu. Vstupy 145 711 104 B a 366 100 480 B.

| Varianta | Uloženo B | Úspora | Přírůstek B | Indexy B | Soubory | Zápis s | Obnova s | Kontrola s | RSS MiB | Pracovní B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw · 64 KiB | 379 680 064 | 25,82 % | 233 841 434 | 447 808 | 93 | 2,051 | 2,977 | 0,299 | 28,2 | 745 780 544 |
| zlib 1 · 64 KiB | 72 609 212 | 85,81 % | 45 141 232 | 439 695 | 20 | 2,209 | 3,037 | 0,300 | 28,1 | 438 709 692 |
| zlib 6 · 64 KiB | 62 649 668 | 87,76 % | 39 139 996 | 439 450 | 18 | 3,844 | 2,986 | 0,299 | 28,2 | 428 750 148 |
| zlib 6 · 256 KiB | 58 506 391 | 88,57 % | 36 738 841 | 111 320 | 17 | 3,956 | 3,290 | 0,298 | 27,7 | 424 606 871 |
| lz4 · 64 KiB | 97 673 478 | 80,92 % | 61 170 737 | 440 347 | 26 | 1,050 | 2,683 | 0,306 | 28,9 | 463 773 958 |
| zstd 6 · 64 KiB | 58 045 634 | 88,66 % | 36 250 732 | 439 366 | 17 | 2,164 | 2,722 | 0,305 | 29,6 | 424 146 114 |
| zstd 1 · 4 KiB | 129 843 494 | 74,63 % | 78 387 498 | 7 001 092 | 32 | 2,115 | 4,297 | 0,309 | 60,6 | 495 943 974 |
| zstd 1 · 64 KiB | 54 305 760 | 89,39 % | 33 831 974 | 439 202 | 16 | 0,981 | 2,578 | 0,299 | 28,8 | 420 406 240 |
| zstd 1 · 256 KiB | 48 009 847 | 90,62 % | 30 246 232 | 111 076 | 15 | 1,060 | 2,311 | 0,296 | 29,0 | 414 110 327 |
| zstd 1 · 1024 KiB | 43 183 727 | 91,56 % | 27 703 573 | 28 850 | 13 | 1,036 | 2,665 | 0,296 | 34,8 | 409 284 207 |
| zstd 1 · CDC | 53 190 882 | 89,61 % | 33 256 765 | 374 553 | 15 | 1,417 | 2,423 | 0,316 | 31,2 | 419 291 362 |
| zstd 1 · 4 KiB · skupina 1 MiB | 49 936 885 | 90,24 % | 32 475 303 | 6 998 890 | 13 | 1,472 | 3,214 | 0,314 | 63,1 | 416 037 365 |
| zstd 1 · 64 KiB · skupina 1 MiB | 43 348 857 | 91,53 % | 27 751 942 | 438 884 | 13 | 1,276 | 2,853 | 0,298 | 32,8 | 409 449 337 |
| zlib 9 · 64 KiB | 61 893 467 | 87,91 % | 38 681 303 | 439 449 | 18 | 5,581 | 2,975 | 0,300 | 28,3 | 427 993 947 |
| lz4 9 · 64 KiB | 87 371 049 | 82,93 % | 54 968 282 | 440 101 | 24 | 2,617 | 2,345 | 0,300 | 29,1 | 453 471 529 |
| zstd 9 · 64 KiB | 56 761 015 | 88,91 % | 35 524 536 | 439 366 | 17 | 2,679 | 2,985 | 0,305 | 29,4 | 422 861 495 |
| zlib 6 · CDC | 61 782 794 | 87,93 % | 38 681 347 | 374 879 | 18 | 4,002 | 3,004 | 0,313 | 28,3 | 427 883 274 |
| zlib 6 · 4 KiB · skupina 1 MiB | 64 284 567 | 87,44 % | 41 008 601 | 6 999 378 | 17 | 4,076 | 3,754 | 0,309 | 62,3 | 430 385 047 |
| zstd 1 · 64 KiB · 1 MiB | 54 310 101 | 89,39 % | 33 835 091 | 443 543 | 55 | 0,893 | 2,382 | 0,300 | 26,7 | 420 410 581 |
| zstd 1 · 64 KiB · 16 MiB | 54 304 712 | 89,39 % | 33 831 167 | 438 154 | 6 | 1,034 | 2,391 | 0,298 | 40,5 | 420 405 192 |

## Migrovaná L5

Otevřená W2 po uložení W1 a dokončená W5 s otevřením W6. Vstupy 15 933 440 B a 50 315 264 B.

| Varianta | Uloženo B | Úspora | Přírůstek B | Indexy B | Soubory | Zápis s | Obnova s | Kontrola s | RSS MiB | Pracovní B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw · 64 KiB | 50 512 821 | 23,75 % | 34 565 272 | 58 293 | 15 | 0,195 | 0,299 | 0,040 | 26,9 | 100 828 085 |
| zlib 1 · 64 KiB | 49 884 005 | 24,70 % | 34 148 573 | 58 295 | 15 | 0,865 | 0,356 | 0,039 | 27,1 | 100 199 269 |
| zlib 6 · 64 KiB | 49 872 813 | 24,72 % | 34 141 520 | 58 295 | 15 | 0,906 | 0,364 | 0,040 | 27,1 | 100 188 077 |
| zlib 6 · 256 KiB | 50 144 839 | 24,31 % | 34 432 520 | 15 794 | 15 | 0,995 | 0,359 | 0,039 | 27,8 | 100 460 103 |
| lz4 · 64 KiB | 50 143 201 | 24,31 % | 34 306 172 | 58 293 | 15 | 0,248 | 0,314 | 0,040 | 27,4 | 100 458 465 |
| zstd 6 · 64 KiB | 49 934 496 | 24,63 % | 34 169 414 | 58 295 | 15 | 0,267 | 0,314 | 0,040 | 29,5 | 100 249 760 |
| zstd 1 · 4 KiB | 50 907 332 | 23,16 % | 34 865 364 | 907 365 | 15 | 0,327 | 0,573 | 0,041 | 31,1 | 101 222 596 |
| zstd 1 · 64 KiB | 49 990 537 | 24,54 % | 34 195 014 | 58 295 | 15 | 0,247 | 0,314 | 0,040 | 30,6 | 100 305 801 |
| zstd 1 · 256 KiB | 50 000 316 | 24,53 % | 34 213 384 | 15 794 | 15 | 0,276 | 0,309 | 0,039 | 30,3 | 100 315 580 |
| zstd 1 · 1024 KiB | 50 555 828 | 23,69 % | 34 767 354 | 5 293 | 16 | 0,280 | 0,303 | 0,040 | 33,5 | 100 871 092 |
| zstd 1 · CDC | 49 861 801 | 24,74 % | 34 079 110 | 50 230 | 15 | 0,280 | 0,323 | 0,040 | 28,4 | 100 177 065 |
| zstd 1 · 4 KiB · skupina 1 MiB | 50 380 496 | 23,95 % | 34 375 078 | 907 533 | 16 | 0,334 | 0,365 | 0,042 | 35,6 | 100 695 760 |
| zstd 1 · 64 KiB · skupina 1 MiB | 49 590 974 | 25,14 % | 33 789 731 | 58 463 | 16 | 0,289 | 0,307 | 0,040 | 33,0 | 99 906 238 |
| zlib 9 · 64 KiB | 49 872 606 | 24,72 % | 34 141 406 | 58 295 | 15 | 0,940 | 0,372 | 0,040 | 27,2 | 100 187 870 |
| lz4 9 · 64 KiB | 50 048 695 | 24,45 % | 34 257 925 | 58 293 | 15 | 0,755 | 0,317 | 0,040 | 29,2 | 100 363 959 |
| zstd 9 · 64 KiB | 49 934 171 | 24,63 % | 34 169 193 | 58 295 | 15 | 0,275 | 0,314 | 0,039 | 29,6 | 100 249 435 |
| zlib 6 · CDC | 49 951 725 | 24,60 % | 34 227 564 | 50 230 | 15 | 1,012 | 0,369 | 0,040 | 27,6 | 100 266 989 |
| zlib 6 · 4 KiB · skupina 1 MiB | 50 679 981 | 23,50 % | 34 754 517 | 907 371 | 15 | 1,130 | 0,436 | 0,042 | 35,8 | 100 995 245 |
| zstd 1 · 64 KiB · 1 MiB | 49 994 593 | 24,53 % | 34 198 100 | 62 351 | 53 | 0,199 | 0,313 | 0,044 | 26,1 | 100 309 857 |
| zstd 1 · 64 KiB · 16 MiB | 49 989 568 | 24,54 % | 34 194 286 | 57 326 | 6 | 0,285 | 0,337 | 0,041 | 54,7 | 100 304 832 |

### Přeskupení fyzických záznamů L5

Kontrolní varianta používá společnou kompresi bloků po 4 KiB. Další dvě varianty zachovávají celé SQLite včetně nevyužitých částí stránek a účtují i zpětnou mapu a pomocný soubor při obnově. Zpracovávají jednotlivé záznamy nebo skupiny od 64 KiB. Ve všech třech případech se používá Zstandard 1 se společnými rámci 1 MiB.

| Varianta | Uloženo B | Úspora | Přírůstek B | Indexy B | Soubory | Zápis s | Obnova s | Kontrola s | RSS MiB | Pracovní B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| grouped_4KiB | 50 380 496 | 23,95 % | 34 375 078 | 907 533 | 16 | 0,311 | 0,367 | 0,042 | 36,1 | 100 695 760 |
| l5_record | 49 355 946 | 25,50 % | 33 588 649 | 33 548 | 15 | 0,343 | 0,630 | 0,042 | 87,4 | 150 134 694 |
| l5_batch_64KiB | 49 363 859 | 25,49 % | 33 583 615 | 21 118 | 15 | 0,330 | 0,640 | 0,042 | 90,9 | 150 142 607 |

## Malá testovací kariéra

Dvě samostatné zálohy migrované kariéry před a po slotu. Vstupy 356 352 B a 638 976 B.

| Varianta | Uloženo B | Úspora | Přírůstek B | Indexy B | Soubory | Zápis s | Obnova s | Kontrola s | RSS MiB | Pracovní B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw · 64 KiB | 734 558 | 26,20 % | 377 671 | 1 374 | 4 | 0,008 | 0,007 | 0,001 | 23,6 | 1 373 534 |
| zlib 1 · 64 KiB | 608 200 | 38,89 % | 314 174 | 1 376 | 4 | 0,015 | 0,007 | 0,001 | 23,8 | 1 247 176 |
| zlib 6 · 64 KiB | 607 498 | 38,97 % | 313 782 | 1 376 | 4 | 0,016 | 0,007 | 0,001 | 23,8 | 1 246 474 |
| zlib 6 · 256 KiB | 860 966 | 13,50 % | 567 429 | 682 | 4 | 0,024 | 0,008 | 0,001 | 24,0 | 1 499 942 |
| lz4 · 64 KiB | 612 297 | 38,48 % | 316 315 | 1 374 | 4 | 0,005 | 0,005 | 0,001 | 23,9 | 1 251 273 |
| zstd 6 · 64 KiB | 607 428 | 38,97 % | 313 852 | 1 376 | 4 | 0,007 | 0,005 | 0,001 | 24,4 | 1 246 404 |
| zstd 1 · 4 KiB | 585 919 | 41,13 % | 286 472 | 14 086 | 4 | 0,008 | 0,008 | 0,001 | 24,3 | 1 224 895 |
| zstd 1 · 64 KiB | 608 631 | 38,85 % | 314 421 | 1 376 | 4 | 0,005 | 0,005 | 0,001 | 24,1 | 1 247 607 |
| zstd 1 · 256 KiB | 858 956 | 13,70 % | 566 673 | 682 | 4 | 0,008 | 0,006 | 0,001 | 24,5 | 1 497 932 |
| zstd 1 · 1024 KiB | 858 413 | 13,76 % | 565 930 | 516 | 4 | 0,008 | 0,005 | 0,001 | 25,6 | 1 497 389 |
| zstd 1 · CDC | 801 725 | 19,45 % | 509 386 | 926 | 4 | 0,008 | 0,005 | 0,001 | 24,2 | 1 440 701 |
| zstd 1 · 4 KiB · skupina 1 MiB | 583 966 | 41,33 % | 286 667 | 14 092 | 4 | 0,007 | 0,006 | 0,001 | 24,5 | 1 222 942 |
| zstd 1 · 64 KiB · skupina 1 MiB | 606 379 | 39,08 % | 313 615 | 1 382 | 4 | 0,007 | 0,005 | 0,001 | 24,5 | 1 245 355 |
| zlib 9 · 64 KiB | 607 472 | 38,97 % | 313 766 | 1 376 | 4 | 0,018 | 0,007 | 0,001 | 23,7 | 1 246 448 |
| lz4 9 · 64 KiB | 610 830 | 38,63 % | 315 616 | 1 374 | 4 | 0,014 | 0,006 | 0,001 | 24,1 | 1 249 806 |
| zstd 9 · 64 KiB | 607 403 | 38,97 % | 313 837 | 1 376 | 4 | 0,007 | 0,006 | 0,001 | 24,4 | 1 246 379 |
| zlib 6 · CDC | 803 676 | 19,26 % | 510 104 | 926 | 4 | 0,023 | 0,008 | 0,001 | 23,9 | 1 442 652 |
| zlib 6 · 4 KiB · skupina 1 MiB | 585 252 | 41,20 % | 286 994 | 14 092 | 4 | 0,018 | 0,008 | 0,001 | 23,8 | 1 224 228 |
| zstd 1 · 64 KiB · 1 MiB | 608 631 | 38,85 % | 314 421 | 1 376 | 4 | 0,006 | 0,005 | 0,001 | 24,4 | 1 247 607 |
| zstd 1 · 64 KiB · 16 MiB | 608 633 | 38,85 % | 314 422 | 1 378 | 4 | 0,006 | 0,005 | 0,001 | 24,4 | 1 247 609 |

### Malá kariéra při přeskupení záznamů

| Varianta | Uloženo B | Úspora | Přírůstek B | Indexy B | Soubory | Zápis s | Obnova s | Kontrola s | RSS MiB | Pracovní B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| grouped_4KiB | 583 966 | 41,33 % | 286 667 | 14 092 | 4 | 0,007 | 0,006 | 0,001 | 24,8 | 1 222 942 |
| l5_record | 579 240 | 41,80 % | 282 113 | 6 532 | 4 | 0,010 | 0,014 | 0,001 | 25,7 | 1 859 372 |
| l5_batch_64KiB | 574 090 | 42,32 % | 279 370 | 1 382 | 4 | 0,010 | 0,011 | 0,001 | 26,1 | 1 854 222 |

## Strojový formát

V souboru [measurements.jsonl](measurements.jsonl) má každý řádek vlastní značku label. Pole case obsahuje kodek, úroveň, velikost bloku v KiB, velikost skupiny v KiB a mez balíku v MiB. Nula v poli velikosti bloku značí CDC pouze u základní matice. Řádky s layout používají místo toho velikost dávky záznamů. Dva prvky steps jsou řazeny chronologicky. Cena je v pořadí čas, CPU procesu, dosavadní špička RSS v KiB, přírůstek ru_inblock a ru_oublock. Poslední dvě hodnoty jsou čítače blokových operací operačního systému, nikoliv součet logicky přečtených bajtů. Uložené délky souborů jsou v stored, alokace souborového systému v allocated. Pole fetch a fetch_objects vyjadřují objem celých vyžadovaných balíků a indexu a jejich počet. Samotné payloady L5 v l5_payload_only nestačí k obnově. Výstupy nezahrnují privátní katalog, skutečnou síť, ověřování enginem ani změny produkčního formátu.
