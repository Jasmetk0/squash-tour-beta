# Generation II – cold reopen a Restore ve W5, W14 a S2 W6 (#2381)

**Draft / HOLD, 22. prosince 2026.** O sloučení rozhoduje Radim.
[Záznamy jednotlivých běhů](#jednotlivé-běhy) obsahují
časy, paměť a otisk identit. Bez databází, jmen hráčů a lokálních cest.

Na stejném stroji a stejné databázi trvá cold reopen kariéry s 1 040 hráči ve
W14 40,2 s místo 115,2 s (−65 %) a Restore 12,6 s místo 31,8 s (−60 %).
Saved identity, otisky i cíl obnovy jsou shodné. Špička paměti stoupla
z 5 249 na 5 349 MiB, limit je 8 192 MiB. Ve druhé sezoně (S2 W6) trvá cold
reopen 83,0 s místo 155,3 s (−47 %) a Restore 161,7 s místo 261,8 s (−38 %).

## Měření

A je `57b9f9bcd4c2da2e3659fdfd99989cad0f2f6876`, B je `fcad28f1`. Pořadí ABBA,
každý běh v novém procesu nad vlastní kopií téže databáze, žádná souběžná zátěž.
4 vCPU Intel Xeon 2,30 GHz, 15 GB RAM, CPython 3.12. Příznaky odpovídají běhu
GitHub Actions 51133877534. Obě varianty mají kompilovaný zapisovač.
W5 má 458 zápasů a 151 MB, W14 má 1 493 zápasů, 222 Saved příkazů a 287 MB.

| Průměr dvou běhů (s) | W5 A | W5 B | změna | W14 A | W14 B | změna |
|---|---:|---:|---:|---:|---:|---:|
| Cold reopen | 27,41 | 8,53 | −69 % | 115,16 | 40,19 | −65 % |
| Druhé otevření ve stejném procesu | 23,91 | 9,38 | −61 % | 114,12 | 41,39 | −64 % |
| Audit checkpointu | 3,91 | 1,71 | −56 % | 8,16 | 4,26 | −48 % |
| Restore | 12,06 | 7,22 | −40 % | 31,76 | 12,60 | −60 % |
| Otevření po Restore | 2,26 | 1,59 | −30 % | 3,47 | 2,95 | −15 % |
| Nejvyšší špička paměti (MiB) | 1 523 | 1 580 | +4 % | 5 249 | 5 349 | +2 % |

Po opravách z review (`a99d4705`) proběhl jeden kontrolní běh na každé kariéře:
cold reopen 9,04 s a 39,97 s, Restore 6,49 s a 12,91 s, stejné identity.

Restore míří u každé kariéry vždy na stejnou revizi, na přechod týdne sedm týdnů
zpět. Otisk identit zahrnuje HEAD, komponenty, souhrn, otisky checkpointu a Tour,
žebříček a výsledek auditu před Restore i po něm.

**Co z čísel neplyne.** Referenčních 68,07 s z GitHub Actions je z rychlejšího
stroje. Procentní úsporu nelze na něj přenést bez tamního párového měření: zde
připadalo u A na garbage collector 53 s ze 115 s. Delší kariéru popisuje další část.

## Druhá sezona: S2 W6

Kariéra z vlákna B má 683 revizí a 970 MB. A je opět `57b9f9bc`, B je `bd3a2fbb`,
B+ je `b6b0562f` se `SQUASH_GEN2_ARCHIVE_READERS=1`. Od každé varianty jeden běh
v novém procesu nad vlastní kopií. Během prvních sedmi minut B běžely vedle krátké
testy, výsledek B tím může být jen horší. Identity jsou ve všech třech bězích
shodné (`b7ac7a693a40c2654a3a5b4d973187be0e3f89e970c1618145efd628ce06025b`).

| Čas (s) | A | B | změna | B+ |
|---|---:|---:|---:|---:|
| Cold reopen | 155,30 | 82,96 | −47 % | 73,42 |
| Audit checkpointu | 27,13 | 13,16 | −51 % | 13,81 |
| Druhé otevření ve stejném procesu | 144,13 | 85,04 | −41 % | 71,60 |
| Restore | 261,76 | 161,68 | −38 % | 118,52 |
| Otevření po Restore | 127,02 | 78,67 | −38 % | 58,90 |
| Špička hlavního procesu (MiB) | 2 243 | 2 535 | +13 % | 2 110 |

Kontrola konečného kódu `b6b0562f` s vypnutým přepínačem: S2 W6 cold reopen 82,8 s,
W14 38,7 s a Restore 9,2 s, W5 7,9 s a Restore 5,3 s, identity stejné.

Při otevření s B+ měl větší z obou pomocných procesů špičku 882 MiB a celý strom
procesů 3 009 MiB (vzorkováno po 0,2 s). Zpráva commitu `bd3a2fbb` uvádí 1,7 GiB na
proces. To je chyba měření: `ru_maxrss` potomka zahrnoval paměť rodiče před spuštěním.

**Proč roste čas.** Kontrola rezervace Finals hledá čtyři zápasy a kvůli nim znovu
validuje 83 archivních slotů, dohromady 2,6 GB JSON. V profilu to bylo 77 ze 126 s.
Restore načítá kariéru dvakrát, proto se u něj cena opakuje. Špička paměti je naopak
menší než ve W14, protože záleží na velikosti otevřeného okna, ne na délce kariéry.

Přidané změny:

1. **Historie K-27** dokazuje každý týden jednou z jeho kanonických bajtů.
2. **Kompilovaný zapisovač** a znovupoužití plánů losu platí i pro archivní sloty.
3. **Dekomprese archivních textů** běží o tři napřed.
4. **Dva pomocné procesy (vypnuto).** `SQUASH_GEN2_ARCHIVE_READERS=1`. Potomek
   událost ověří a validuje stejným kódem. Smí jen potvrdit, že je platná a hledaný
   zápas neobsahuje. Vše ostatní validuje hlavní proces, chyby tedy zůstávají stejné.

Zkoušená a zahozená cesta: přeskočit validaci archivních slotů, jejichž text hledaný
zápas neobsahuje. Vynechala by kontrolu, která dnes probíhá.

## Kam čas mizel

1. **Garbage collector, u W14 52,7 → 0,4 s.** Při načítání opakovaně procházel
   celý rostoucí graf. Teď je během načítání pozastavený a hotové validované
   události jsou z něj vyjmuté. Po dekódování nenašel žádné cyklické odpady.
2. **Převod modelů na slovníky** jen kvůli kanonickému zápisu a hashi.
   Kompilovaný zapisovač čte modely přímo podle plánu odvozeného z tříd. Cokoliv
   mimo plán odmítne a použije se původní cesta.
3. **Restore** po zavření dočasného readeru vracel collectoru i haldu otevřené kariéry.
4. **Dekomprese a SHA-256** běží o tři texty napřed. Pythonu mezitím nepřekáží.
5. **Plán losu** se sestavoval pro každý slot znovu, teď jednou za načtení.

Zbývající čas je hlavně samotná stavba a validace modelů v Pydanticu. Její
vynechání by oslabilo kontroly, proto se nezkoušelo.

## Zachované kontroly

- Každý text se celý rozbalí a porovná se svým SHA-256, každý model se validuje.
- Otisk HEAD se dál počítá z validovaných modelů, ne ze zapamatovaného hashe
  textu. Nově se počítá hned po validaci každé události.
- Audit dál ověřuje návaznost segmentů, počet událostí, uložený mezistav i závěrečný otisk.
- `SQUASH_GEN2_CPP_CANONICAL=verify` porovná každý nativní zápis s Pythonem.
  Otevření W5 v tomto režimu prošlo i po opravách.

## Nezávislé review

Review nenašlo oslabenou kontrolu, ale dvě blokující chyby v novém kódu. Obě jsou
opravené a mají regresní test, který bez opravy selže.

- Zapisovač mohl porovnat klíče s už uvolněnou pamětí a zapsat je ve špatném
  pořadí. Projevilo by se to občasným falešným odmítnutím kariéry při otevření.
  Na syntetických datech 1 z 30 000 grafů, po opravě 0.
- Neúspěšné čtení poškozeného předka drželo celý dekódovaný graf, u W5 asi
  890 MB na pokus. Po opravě paměť neroste.

Menší nálezy: plán odmítá i vlastní serializaci ve sdílených definicích,
všechny chyby čtení se hlásí na svém místě a test zapisovače běží na ARM, Windows
i Pythonu 3.11. Zůstává vědomé omezení: `gc.freeze()` platí pro celý proces, takže
zavření jedné kariéry vrátí collectoru i ostatní otevřené. Tak se to chovalo i dřív.

Druhé review prošlo změny pro S2 W6 (`df9add40` až `bd3a2fbb`) čtením kódu, bez
spuštění. Nenašlo nic blokujícího ani vynechanou kontrolu. Šest menších nálezů opravuje
`b6b0562f`: selhání při startu pomocných procesů, započtení hlavního procesu do paměti,
práce navíc po nalezení zápasu, dvojí držení textu, vlákna po chybě a mezery v testech.
Samotná oprava už dalším nezávislým review neprošla. Test starých týdenních schémat v1
v K-27 chybí.

## Co ověřené není

Souběžný provoz serveru pod zátěží, prohlížeč, celá odehraná sezona na tomto kódu
a kariéry delší než S2 W6. Pomocné procesy nebyly spuštěny ve Windows.

## Jednotlivé běhy

Pořadí je pořadí spuštění na dané kariéře. Časy v sekundách, špička v MiB.

| Kariéra | Pořadí | Varianta | Cold | Audit | Druhé otevření | Restore | Po Restore | Špička |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| W5 | 1 | A | 26,90 | 3,81 | 23,65 | 12,22 | 2,30 | 1 523 |
| W5 | 2 | B | 8,65 | 1,76 | 9,18 | 6,53 | 1,60 | 1 564 |
| W5 | 3 | B | 8,40 | 1,66 | 9,57 | 7,91 | 1,58 | 1 580 |
| W5 | 4 | A | 27,92 | 4,00 | 24,16 | 11,91 | 2,23 | 1 501 |
| W5 | 5 | B po review | 9,04 | 1,76 | 8,80 | 6,49 | 1,53 | 1 582 |
| W14 | 1 | A | 117,35 | 7,84 | 114,61 | 29,66 | 3,62 | 5 221 |
| W14 | 2 | B | 42,42 | 4,23 | 39,95 | 11,59 | 2,84 | 5 349 |
| W14 | 3 | B | 37,97 | 4,28 | 42,84 | 13,61 | 3,05 | 5 323 |
| W14 | 4 | A | 112,97 | 8,48 | 113,62 | 33,85 | 3,32 | 5 249 |
| W14 | 5 | B po review | 39,97 | 3,84 | 42,19 | 12,91 | 3,18 | 5 349 |

Otisk identit je ve všech bězích téže kariéry stejný:

- W5: `36b40a5d58cc3fbcfbd86dda2ea7bd6d95e5d48a515e0ab51e7ac62f729268a7`
- W14: `98fca354515d24483ef011c9fa72f1102dbfceffb734a9ba334b179f0aa91382`
