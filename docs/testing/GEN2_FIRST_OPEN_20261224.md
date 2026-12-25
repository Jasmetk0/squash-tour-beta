# Generation II – první otevření a Restore dlouhé kariéry

**Draft / HOLD, 24. prosince 2026.** O sloučení i o zapnutí rozhoduje Radim.
Základ je `buuk` (`e1bed543`). Bez databází, jmen hráčů a lokálních cest.

Po deseti celých sezonách FAX trvá první otevření 273 až 275 s místo 657 až 659 s a Restore
95 až 100 s místo 209 s (GitHub, stejný stroj, obě pořadí). Po třech sezonách na čtyřjádrovém
stroji je to 46 s místo 153 až 156 s a 42 až 47 s místo 59 až 62 s. Saved identity jsou shodné. Model důvěry ani uložený formát
se nemění a `SQUASH_GEN2_VERIFIED_HEADS=stored` k tomu potřeba není.

## Proč to bylo pomalé

První otevření znovu ověřuje Finals všech minulých sezon. U několika přímých účastníků každých
Finals to znamená přísně validovat skoro všechny sloty celé sezony. K tomu se pro každou čtveřici
Finals znovu četly a dekódovaly všechny uzavřené žebříčky a doklady, takže tahle část rostla
rychleji než lineárně.

## Co se mění

1. **Žebříčky a doklady se při jednom otevření dekódují jen jednou.** Výjimkou je to, co kontrola
   opravdu hledá: to se dekóduje a porovnává pokaždé. Platí s `SQUASH_GEN2_ARCHIVE_FACTS=1`,
   nový přepínač to nemá. Zapamatuje se jen identita a otisk už
   ověřeného žebříčku. Stejné uložené bajty se podruhé nedekomprimují, ale znovu se přečtou
   a porovnají.
2. **`SQUASH_GEN2_ARCHIVE_READERS=load`** je nová hodnota dosavadního přepínače a potřebuje
   `ARCHIVE_FACTS=1`. Sloty všech minulých Finals validují předem nejvýš tři procesy jen pro čtení,
   zatímco hlavní proces dělá zbytek. Hodnota `1` se chová jako dřív.

Výchozí stav se nemění, bez přepínačů běží dosavadní cesta.

## Záruky

| Kontrola | Stav |
|---|---|
| Otisk každého čteného slotu, přísná validace celého modelu, vlastnictví | stejný kód, jen v pomocném procesu |
| Dekódování a validace každého hledaného zápasu | dál v hlavním procesu |
| Neplatný slot, ztracený nebo zaseknutý pomocný proces | hlavní proces slot ověří sám a chybu ohlásí na stejném místě |
| Nezávislý Replay | nic z toho nepoužívá |
| `l5_index` | jen napovídá, co číst předem. Špatná nápověda stojí čas, ne správnost |

Hlavní proces přebírá od pomocného seznam ID zápasů a otisk uložených bajtů. Pomocný proces je
stejný program nad stejným souborem, stejně jako u dosavadních čtenářů historie.

## Měření

### Pět a deset sezon na GitHubu

Běh 51666684913, jeden runner `ubuntu-24.04`, oba stromy nad kopií stejných databází, celý navržený
profil. `buuk` je `e1bed543`, nově je `24ec0e99` navíc jen s `ARCHIVE_READERS=load`. Po deseti
sezonách dva běhy na každé straně v pořadí starý, nový, nový, starý. Restore míří před Finals
poslední sezony.

| | 5 sezon `buuk` | 5 sezon nově | 10 sezon `buuk` | 10 sezon nově |
|---|---:|---:|---:|---:|
| První otevření | 312,2 s | 138,1 s | 656,6 / 658,8 s | 272,9 / 275,1 s |
| Restore | 83,0 s | 49,2 s | 208,7 / 208,5 s | 95,1 / 100,1 s |
| První otevření po Restore v novém procesu | 251,8 s | 131,9 s | 595,1 / 597,6 s | 269,9 / 276,3 s |
| Audit | 45,5 s | 46,2 s | 92,9 / 95,3 s | 97,1 / 97,3 s |
| Špička hlavního procesu při otevření a auditu | 1 667 MiB | 1 626 MiB | 1 777 / 1 781 MiB | 1 777 / 1 750 MiB |
| Špička celého stromu při otevření a auditu | 1 631 MiB | 3 905 MiB | 1 769 / 1 752 MiB | 4 266 / 4 258 MiB |
| Špička celého stromu při pokračování | 2 406 MiB | 4 566 MiB | 2 504 / 2 508 MiB | 4 807 / 4 817 MiB |
| Čas CPU celého stromu při otevření a auditu | 433 s | 582 s | 903 / 904 s | 1 174 / 1 178 s |

Kořeny HEAD i obnovené revize jsou ve všech bězích shodné. Každý běh po Restore dohrál další týden.
Mezi pěti a deseti sezonami přibývá při otevření 27 s na sezonu místo 69 s.

### Tři sezony lokálně

Stejný stroj (4 jádra, 15 GiB), stejná databáze, navržený profil z #2412, předem načtená
souborová cache. První hodnota je z pořadí starý, nový, druhá z pořadí nový, starý na konečném kódu.

| Tři sezony | `buuk` | nově |
|---|---:|---:|
| První otevření | 152,6 / 155,8 s | 46,1 / 45,8 s |
| Restore o 7 týdnů zpět | 58,5 / 61,6 s | 42,4 / 46,7 s |
| Otevření po Restore ve stejném procesu | 24,7 / 25,7 s | 25,3 / 24,9 s |
| Špička hlavního procesu při otevření | 1 475 / 1 511 MiB | 1 235 / 1 234 MiB |
| Špička celého stromu za celý průběh | neměřeno / 3 090 MiB | neměřeno / 3 726 MiB |

Pomocné procesy měly při otevření přibližně 0,75 až 0,85 GiB každý. `FINALS_DIRECT_EVENTS=1`
trvá na stejných datech 42 s, ale validuje méně. Nový způsob je skoro stejně rychlý
bez toho ústupku.

## Omezení

- Otevření s délkou kariéry dál roste: Finals každé minulé sezony se při něm ověřují.
- Pro každou čtveřici Finals se dál znovu čtou a hashují uložené bajty uzavřených žebříčků
  a dokladů, jen se už nedekódují. Tahle část roste rychleji než lineárně, do deseti sezon
  ale v časech vidět není: otevření po deseti sezonách trvá dvojnásobek proti pěti.
- Delší kariéra než deset sezon změřená není.
- Na runneru GitHubu je zrychlení 2,4násobné, na lokálním stroji 3,4násobné. Práce CPU se přitom
  zvýší asi o 30 %.
- S `FINALS_DIRECT_EVENTS=1` se pomocné procesy nespouštějí, ta cesta je nepotřebuje.
- Zrychlení potřebuje volná jádra a paměť. Počet procesů se řídí společným limitem 8 GiB;
  když se nevejdou, otevření běží v jednom procesu a zůstává jen bod 1.
- Zbytek otevření a Restore je hlavně dekódování aktivního okna. To s délkou kariéry neroste.

## Co nefungovalo

- Dosavadní `ARCHIVE_READERS=1` nepřinášelo spolu s `VERIFIED_HEADS` nic, protože čtení
  se tam sleduje a čtenáři se nespustili.
- Posílat práci po jedné Edici nechávalo procesy čekat. Teď dostanou vše najednou
  a zbytečné zbylé sloty se zruší po posledním hledaném zápase.

## Testy a nezávislé review

Review nenašlo cestu, jak přijmout poškozená nebo cizí data, ani zaseknutí nebo osiřelý proces
(zabitý, zastavený i nespuštěný pomocný proces). Našlo jeden rozbitý test a šest dalších věcí,
všechny jsou opravené a každá ochrana má test, který bez ní selže. Opravy samy druhé review
neměly. `test_recovery_career` nově prochází Restore, Fork, pokračování i Replay také
s `ARCHIVE_READERS=load`. Windows a ARM běží v CI (`gen2-hybrid-platform.yml`).
