# Rychlý profil jako výchozí v aplikaci pro Windows, 25. prosince 2026

Měření vzniklo na Draft PR #2450 nad `buuk` `c0adda32`. **O začlenění rozhoduje Radim.**

Kandidát nad `buuk` `ecdf78ffa` přebírá kód z větve `review/phase2-W-windows` (`8b198cb51`), která #2450 nahrazuje
a přidává správu procesů a přesnější měření. Její zabalená aplikace prošla na Windows Server 2022 s MSVC krátkou
zkouškou (CP-008 v #2485). Všechny běhy a měření níže jsou z původního #2450 nebo #2421, tedy ze staršího enginu,
a na kandidátu se neopakovaly.

Hlavní změna: zabalená aplikace (`Spustit_Squash_Engine_Gen2.bat`) si bez výslovné volby vybere
profil `fast`. Složka `src` je beze změny, engine mimo aplikaci dál startuje bez profilu.

## Volba režimu

| Spuštění | Profil |
|---|---|
| `Spustit_Squash_Engine_Gen2.bat` | `fast` |
| totéž s `--profile off` | referenční režim |
| totéž s `--profile fast-verify` | profil s kontrolou proti běžné cestě |
| proměnná `SQUASH_GEN2_PROFILE` bez volby | podle proměnné, prázdná se nepočítá |
| jednotlivá proměnná `SQUASH_GEN2_*` | má dál přednost před profilem |

Dvě změny chování. S profilem program odmítne neznámou nebo chybnou proměnnou `SQUASH_GEN2_*` a proměnnou
`SQUASH_GEN2_READ_V2=1`. Dřív aplikace bez profilu překlep jen zapsala do logu. Hláška nově radí i `--profile off`.
A `fast-verify` nebo jednotlivá volba `verify` bez použitelného nativního modulu skončí chybou hned při startu.

## Co je ověřené

| Požadavek | Důkaz |
|---|---|
| Nová kariéra | zabalená aplikace ve Windows ji založí a hraje s výchozím profilem (běh 51804831323) |
| Existující kariéra, oba směry | tatáž kariéra: `fast`, uložení v referenčním režimu, uložení znovu s `fast`. Kořeny starších revizí beze změny (tentýž běh) |
| Restore a Fork | tentýž běh, obě větve i po restartu |
| Bez nativního modulu | modul smazaný z balíčku, výchozí profil, stejná revize a další uložení (tentýž běh). Poškozený modul: běh 51767620897 z #2421, výsledná kariéra shodná |
| Replay | profil se na něj nevztahuje. Úplný Replay sezony hrané s profilem prošel v #2421, 634 z 634 revizí, dva seedy. Na kandidátu neopakováno |
| Stejná kariéra s profilem i bez něj | celá sezona v #2421, stejná identita i kořen po Restore |
| Celá sezona ve Windows | s výchozím nastavením prošla (běh 51806360295), viz níže |

## Paměť

### Existující měření

| Zátěž | Bez profilu | S profilem |
|---|---:|---:|
| Hraní celé sezony, celý strom procesů, Linux (#2421) | 5 907 MiB | 3 487 MiB |
| Otevření po jedné sezoně, jen engine bez Adminu, Linux (#2421) | 1 333 MiB | 2 926 MiB |
| Otevření po deseti sezonách, jen engine, Linux (#2418) | neměřeno | 4 266 MiB |
| Pokračování po deseti sezonách, jen engine, Linux (#2418) | neměřeno | 4 817 MiB |

Samotný engine má tedy při otevření s profilem vyšší špičku. V aplikaci je to ale obráceně: Admin bez profilu
čte při první stránce celou historii v pomocných procesech. Po jedné sezoně ve Windows to v #2421 bylo 5 392 MiB a 183 s,
s profilem 21,5 s a i s obnovou a novou větví v téže relaci nejvýš 4 962 MiB.

### Celá sezona ve Windows s novým výchozím nastavením

Běh 51806360295 na `a9e1ffdf`, zabalená aplikace, 76 turnajů, databáze 824 MiB. Hraní trvalo 158 + 1 362 s.

| Část, vždy nový proces | Otevření | Špička všech procesů |
|---|---:|---:|
| Hraní do konce sezony | | 3 405 MiB |
| Restart, potom Restore na S2 W42 a Fork z S2 W61 | 35 s | 4 953 MiB |
| Obě větve po restartu, obnovená hraje dál | neměřeno | 3 229 MiB |
| Referenční režim, uložení | 299 s | 4 745 MiB |
| Výchozí profil bez nativního modulu, uložení | 35 s | 2 054 MiB |

Zavření trvalo nejvýš 7,2 s, nezůstal žádný proces ani soubor `-wal`.

### Tři sezony v Adminu

Referenční kariéra FAX: 1 040 hráčů, 228 turnajů, 15 774 zápasů, databáze 2,2 GiB. Skutečná stránka v Chromium
a server Adminu, Linux, 4 jádra, 16 GB. Každé měření jednou, proto časy jen orientačně.
Paměť je součet RSS celého stromu procesů, sdílené stránky se počítají u každého procesu znovu.

| Krok | `fast` | `fast` bez nativního modulu |
|---|---:|---:|
| První otevření stránky | 57 s, 3 734 MiB | 79 s, 3 725 MiB |
| Restore a Fork | 72 s, 2 482 MiB | 104 s, 3 412 MiB |
| Otevření obnovené větve po restartu | 56 s, 4 110 MiB | 75 s, 4 875 MiB |
| Přepnutí na novou větev v téže relaci | 60 s, 4 555 MiB | 104 s, 4 364 MiB |
| Návrat na obnovenou větev | 16 s, 2 508 MiB | 20 s, 3 493 MiB |

- **Málo volné paměti:** když měl počítač podle programu volné jen 4 GiB, profil nespustil žádný pomocný proces.
  Otevření trvalo 175 s a špička byla 1 472 MiB. Volná paměť byla v testu předepsaná, ne skutečně obsazená.
- **Referenční režim:** táž stránka se bez profilu otevřela až za 1 098 s a špička byla 5 418 MiB. Obnova a větvení
  se bez profilu na této kariéře neměřily, první pokus s limitem 15 minut skončil už na otevření.
- Program drží otevřenou vždy jen jednu větev, předchozí při přepnutí zavře.

## Omezení

- Delší kariéra než jedna turnajová sezona ve Windows změřená není. Aplikace dnes delší založit neumí, její jediná
  FAX kariéra končí v S2 W61. Čísla pro tři a deset sezon jsou z Linuxu.
- Laboratorní kariéru vyrobil měřicí nástroj a do Adminu byla připojená jen pro měření pod konfigurací, která zná
  76 turnajů první sezony. Přihlášky čtvrté sezony proto stránka po obnově nenabídla a hrát dál v ní nešlo, ani s modulem,
  ani bez něj. Pokračování po obnově je ověřené v kariéře založené aplikací a u deseti sezon přímo v enginu (#2418).
- Otevření velmi dlouhé kariéry dál roste, asi 27 s na sezonu s profilem.
