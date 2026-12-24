# Generation II – první otevření a Restore dlouhé kariéry

**Draft / HOLD, 24. prosince 2026.** O sloučení i o zapnutí rozhoduje Radim.
Základ je `buuk` (`e1bed543`). Bez databází, jmen hráčů a lokálních cest.

Po třech celých sezonách FAX (1 763 revizí, 15 774 zápasů) trvá první otevření 46 s místo
153 s a Restore 42 s místo 59 s. Saved identity jsou shodné. Model důvěry ani uložený formát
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

Stejný stroj (4 jádra, 15 GiB), stejná databáze, navržený profil z #2412, předem načtená
souborová cache. Jeden běh na každé straně.

| Tři sezony | `buuk` | nově |
|---|---:|---:|
| První otevření | 152,6 s | 46,1 s |
| Restore o 7 týdnů zpět | 58,5 s | 42,4 s |
| Otevření po Restore ve stejném procesu | 24,7 s | 25,3 s |
| Špička hlavního procesu při otevření | 1 475 MiB | 1 235 MiB |
| Špička hlavního procesu při Restore | 2 313 MiB | 2 094 MiB |

Pomocné procesy měly při otevření přibližně 0,75 až 0,85 GiB každý. `FINALS_DIRECT_EVENTS=1`
trvá na stejných datech 42 s, ale validuje méně. Nový způsob je skoro stejně rychlý
bez toho ústupku.

Desetisezónní párové měření na GitHubu je připravené samostatně a výsledek se doplní sem.

## Omezení

- Otevření s délkou kariéry dál roste: Finals každé minulé sezony se při něm ověřují.
- Pro každou čtveřici Finals se dál znovu čtou a hashují uložené bajty uzavřených žebříčků
  a dokladů, jen se už nedekódují. Tahle malá část roste rychleji než lineárně a tři sezony ji
  neukážou, protože se vejdou do jedné čtveřice.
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
