# Druhý průchod — R90-12: publikace, expiry a year-end
Rešerše 2026-12-06. D = doloženo v rozsahu pramene, O = odvozeno, N = neověřeno, R = rozpor. Navazuje na [ranking_transition_2000_audit.md](ranking_transition_2000_audit.md), [finals_qualification_audit.md](finals_qualification_audit.md) a [open_inventory.md](open_inventory.md). Pouze historická evidence, žádný produkční algoritmus.

## Výsledek
R90-12 významně posílen: týdenní publikace a přerušení u velkých dvoutýdenních turnajů doloženo blízkým dobovým odborným zdrojem (1998 data); týdenní reprodukce 2002 vykazuje přesnou shodu s výjimkou TMC expiry po Paris 4.11.2002, tedy po 50 týdnech od zařazení Sydney 2001 dne 19.11.2001, ne běžných 52. Pět diskriminačních součtů před/po Paris a devět přírůstků po Shanghai má nulová rezidua. To je silná empirická evidence pro 2002, nikoli normativní důkaz celé éry 1990–2002. Originální rulebook a per-event ledgery nezískány. Futures delay a Satellite výjimky dosud N pro jednotlivé roky.

## Prameny
| ID | Zdroj / lokátor | Evidence / omezení |
|---|---|---|
| CAL-01 | [ATP, The Rankings That Changed Tennis](https://www.atptour.com/en/news/the-rankings-that-changed-tennis) | Oficiální retrospektiva 1979 týdenní režim a Best14/52 od 1990. Moderní noční ET publikace není důkaz historické hodiny publikace. |
| CAL-02 | [Clarke & Dyte, Using official ratings to simulate major tennis tournaments, 2000](https://doi.org/10.1111/j.1475-3995.2000.tb00218.x), Data collection; [textový výpis](https://www.sciencedirect.com/science/article/pii/S0969601600000368) | D blízký dobový odborný popis týdenních aktualizací, při velkém dvoutýdenním turnaji až po dvou týdnech. Práce používá data 1998, ne důkaz všech výjimek. |
| CAL-03 | [ITF, ATP and WTA points, PDF s.7](https://www.itftennis.com/media/2213/atp-and-wta-points.pdf#page=7), Men / Women | Vizuálně ověřená historická hranice year-end 1991, Race 2000. Pozor: věta o začátku týdenní publikace v březnu 1990 je ve Women, nikoli ATP. Přesné datum každého year-end N. |
| CAL-04 | Open Era Rankings [1990–92](https://openerarankings.com/RankingRules1990), [1993–95](https://www.openerarankings.com/RankingRules1993), [1996–99](https://openerarankings.com/RankingRules1996), [2000–08](https://openerarankings.com/RankingRules2000), Base Rules | N společná sekundární rodina: pondělí po dokončení, 52 týdnů od zařazení, výjimka prostředních pondělků, TMC expiry po posledním běžném ATP podniku dalšího roku, Satellite/Futures zpoždění. Nezávislost jednotlivých stránek nelze předpokládat. |
| CAL-05 | [ATP Official Rulebook 2006, reprodukce](https://www.scribd.com/document/868073508/ATP-Rulebook-2006), kap. VIII §8.01 D,F, ř.6615–6630 | D pouze pro reprodukované 2006 znění: cca 45 vydání ročně, TMC expiry po poslední ATP akci, Futures druhé pondělí, ostatní 52 týdnů od zařazení. N originální PDF, hash a přesné znění 1990–02. |
| CAL-06 | Sekundární ATP Rankings Database: [24.6.2002](https://atp-rankings.ishanjha.com/week/2002-06-24), [1.7.2002](https://atp-rankings.ishanjha.com/week/2002-07-01), [8.7.2002](https://atp-rankings.ishanjha.com/week/2002-07-08) | Top20 24.6. a 1.7. shodné pořadí a body; 8.7. změna. Týdenní stránka může být přenesený snapshot, sama neprokazuje, že ATP skutečně vydala novou listinu uprostřed GS. |
| CAL-07 | [Tennis-X, Hewitt Wimbledon results](https://www.tennis-x.com/results/wimbledon/lleyton-hewitt.php), roky 2001/2002 | Sekundární skutečné výsledky, R16 2001 a titul 2002. Podporuje výpočet výměny bodů. |
| CAL-08 | Sekundární ATP Rankings Database: [28.10.2002](https://atp-rankings.ishanjha.com/week/2002-10-28), [4.11.2002](https://atp-rankings.ishanjha.com/week/2002-11-04), [11.11.2002](https://atp-rankings.ishanjha.com/week/2002-11-11), [18.11.2002](https://atp-rankings.ishanjha.com/week/2002-11-18) | Konkrétní skutečně otevřené retrospektivní týdenní stránky, ne originální ATP listiny. |
| CAL-09 | [ATP/ITF, Sydney 2001, dobový výsledkový list](https://www.protennislive.com/posting/2001/605/mds.pdf), s.1, Race Points Won | Vizuálně znovu ověřeny body, data 12.–18.11.2001; Race→Entry faktor 5 pro TMC je kandidátní normativně, empiricky testován níže. Automatický titulek extrakce Shanghai je chybný. |
| CAL-10 | [ATP calendar 2001](https://www.atptour.com/en/scores/results-archive?year=2001), [2002](https://www.atptour.com/en/scores/results-archive?year=2002); [Paris 2001 draw](https://en.tennistemple.com/competitions/paris/2001/draw), [Paris 2002 draw](https://en.wikipedia.org/wiki/2002_BNP_Paribas_Masters_%E2%80%93_Singles) | ATP indexovaný kalendář Paris 29.10.–4.11.2001 a 28.10.–3.11.2002; sekundární losy skutečných kol. Dobové PDF Paris nebyly dostupné. Moderní štítek 1000 není tehdejší bodová sazba. |
| CAL-11 | ATP Rankings Database [5.11.2001](https://atp-rankings.ishanjha.com/week/2001-11-05), [12.11.2001](https://atp-rankings.ishanjha.com/week/2001-11-12), [19.11.2001](https://atp-rankings.ishanjha.com/week/2001-11-19) | Sekundární týdenní řady, Hewitt 3615→4365 po Sydney. 29.10.2001 se nepodařilo otevřít; nelze obdobným úplným testem potvrdit Lisabon 2000 expiry v roce 2001. |
| CAL-12 | [ATP Entry snapshot 4.12.2000](https://www.scribd.com/document/628825353/YE2000pdf), report vytvořen 6.2.2002; [UTS 30.12.2002](https://ultimatetennisstatistics.com/rankingsTable?rankType=RANK&season=2002) | Datum rankingu vs datum vytvoření reportu; prosincový snapshot 2002 není sám o sobě definice oficiálního year-end. |
| CAL-13 | [Reuters/Rediff, Kuerten, Safin out of Paris Masters, 2.11.2001](https://im.rediff.com/sports/2001/nov/02ten1.htm) | Dobově označuje Paris za poslední běžný turnaj ATP okruhu 2001. Nezmiňuje konkrétní expiry pravidlo. |

## Kontrolní případ 1 — prostřední pondělí Wimbledonu
O CAL-06: top20 v 24.6. a 1.7.2002 má stejné ranky a body. Příklady Hewitt 4260, Safin 3310, Haas 2995, Agassi 2725; k 8.7. Hewitt 5110, Safin 3095, Haas 2990, Agassi 2310. D/O CAL-07 a [2000/points.md](../2000/points.md): Hewitt 2001 R16 (kandidátní 150) → 2002 titul (1000), rozdíl 850 = 5110−4260. Sekundární 9.7.2001 listina již obsahuje výsledky Wimbledon 2001 (např. Ivanišević v top16); 8.7.2002 je 52 týdnů od 9.7.2001. O konkrétní výměna souhlasí s běžnou rolling expirací při skončení turnaje. Neprokazuje univerzální hodinu publikace, přesný okamžik v pondělí 2001, ani datum expiry při přesunu turnaje o týden. D CAL-02 popisuje přerušení aktualizace u velkého dvoutýdenního turnaje; proto přenesený snapshot není automaticky nové oficiální vydání.

## Kontrolní případ 2 — TMC Sydney 2001 → Paris 2002
D/O CAL-09: Sydney Race Hewitt 150, Grosjean 80, Kafelnikov 60, Ferrero 40; kandidátní Entry 750/400/300/200. CAL-11 Hewitt 3615→4365 k 19.11.2001, přímá shoda přírůstku 750. CAL-10 Paris 2001 vs 2002: Hewitt prohra po BYE→F, Grosjean W→R16, Kafelnikov F→R16, Ferrero R16→prohra po BYE, Safin R16→W. Kandidátní Entry sazby v [2000/points.md](../2000/points.md). O porovnání dvou týdenních součtů CAL-08:
| Hráč | 28.10. | 4.11. | Paris 2001 | Paris 2002 | Sydney 2001 | Pozorovaná Δ | Model Δ | Reziduum |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Hewitt | 4240 | 3835 | 5 | 350 | 750 | -405 | -405 | 0 |
| Grosjean | 2465 | 1640 | 500 | 75 | 400 | -825 | -825 | 0 |
| Kafelnikov | 1765 | 1190 | 350 | 75 | 300 | -575 | -575 | 0 |
| Ferrero | 2610 | 2340 | 75 | 5 | 200 | -270 | -270 | 0 |
| Safin (control) | 2420 | 2845 | 75 | 500 | 0 | 425 | 425 | 0 |

Model Δ = nová Paris − stará Paris − Sydney. Všech pět reziduí 0, včetně kontrolního hráče bez TMC 2001. Bez zvláštní expiry by predikce pro první čtyři byla o přesně 750/400/300/200 vyšší. 19.11.2001→4.11.2002 = 350 dnů = 50 týdnů, tedy dva týdny před běžnou 52týdenní hranicí 18.11.2002. 4.11. je pondělí po Paris. Významně podporuje speciální expiry TMC, ale není důkaz všech starších let. Předpoklad nezměněných ostatních započtených výsledků v tomto týdnu se ukazuje kompatibilní s daty; plný ledger N.

## Kontrolní případ 3 — Shanghai 2002, nové body
O CAL-08 11.11. a 18.11., nezávisle od předchozího auditu Race [2002/ranking_case.md](../2002/ranking_case.md). Kandidátní Entry přírůstek z Race×5 pouze pro TMC, nikoli všechny turnaje:
| Hráč | Před | Po | Očekávaný přírůstek | Reziduum |
|---|---:|---:|---:|---:|
| Hewitt | 3835 | 4485 | 650 | 0 |
| Agassi | 3395 | 3395 | 0 | 0 |
| Safin | 2845 | 2845 | 0 | 0 |
| Ferrero | 2340 | 2740 | 400 | 0 |
| Moya | 2330 | 2630 | 300 | 0 |
| Federer | 2290 | 2590 | 300 | 0 |
| Novak | 2235 | 2335 | 100 | 0 |
| Costa | 1970 | 2070 | 100 | 0 |
| Johansson | 1725 | 1725 | 0 | 0 |

Všech devět reziduí 0. Hewitt +650 odpovídá 130 Race, nikoli 90 chybně uvedeným v dobovém listu Shanghai. Tento nový Entry test posiluje dřívější Race audit. Staré body Sydney již v předchozí listině vypršely; při běžné expiry právě 18.11. by se nové body odečítaly proti starým a uvedený přírůstek by nebyl kompatibilní. Agassi bez výhry zůstává na 3395. O silný souběžný test výjimky a nových sazeb.

## Kontrolní případ 4 — roční závěr 1991 a starší body při startu 1990

### 1991 — listopadová vydání a prosincový archiv

| Datum | Zjištění | Meze důkazu |
|---|---|---|
| 18. 11. 1991 | První pondělí po singlovém finále ve Frankfurtu 17. 11. [Amigoe z 20. 11., s. 7](https://ufdcimages.uflib.ufl.edu/UF/00/10/14/47/16248/11-20-1991.pdf#page=7) výslovně datuje žebříček k 18. 11. a uvádí Kordu jako devátého s 1 550 body. [Dobová zpráva o singlovém finále](https://www.latimes.com/archives/la-xpm-1991-11-18-sp-229-story.html). | Dobový přetisk týdenního vydání před deblovým finále. |
| 25. 11. 1991 | První pondělí po deblovém finále v Johannesburgu 24. 11. podle [archivu pořadatele](https://www.nittoatpfinals.com/en/heritage/doubles-results) a [dobové zprávy](https://www.washingtonpost.com/archive/sports/1991/11/25/jarrydfitzgerald-wins/6e98a7b0-640f-4621-b558-ce9483ebcb54/). [Sekundární archiv tohoto vydání](https://atp-rankings.ishanjha.com/week/1991-11-25) má stejné pořadí první desítky jako [18. 11.](https://atp-rankings.ishanjha.com/week/1991-11-18), ale mění se pozice mimo ni: Jonas Svensson z 25. na 29. místo a Jan Siemerink z 27. na 26. | Samostatný archivní stav; hodnoty bodů chybí. Podle retrospektivy ITF (CAL-03) je 25. 11. první kandidát na oficiální year-end, jeho označení a bodový obsah čekají na dobový výtisk ATP. |
| 30. 12. 1991 | [Ultimate Tennis Statistics](https://ultimatetennisstatistics.com/rankingsTable?rankType=RANK&season=1991) uvádí Kordu stále na devátém místě, ale s 1 570 body. Edberg, Courier a Sampras mají stejné součty jako v tisku 18. 11. | Stejné pořadí ani shoda bodů vedoucích hráčů nestačí ke ztotožnění vydání. Rozdíl 20 bodů u Kordy je rozdíl mezi prameny; datum, příčina změny a případná chyba přepisu zůstávají otevřené. |

Tennis Australia eviduje fyzický [1992 ATP Tour Player Guide, 2012.664](https://victoriancollections.net.au/items/542cc4f49821f5030c9118ab). [Popis obsahu exempláře](https://tennisgallerywimbledon.com/products/1992-atp-player-guide) potvrzuje kapitolu o žebříčku. Pro další ověření hledat datovanou závěrečnou listinu za 1991, její redakční poznámku, Kordův řádek a případně listopadové vydání ATP International Tennis Weekly. Sbírkový záznam neukazuje tyto strany.

### 1990 — vydávání v průběhu US Open

[The Daily Iowan z 29. 8. 1990, s. 13](https://dailyiowan.lib.uiowa.edu/DI/1990/di1990-08-29.pdf#page=13) uvádí jako další termín zveřejnění ATP žebříčku 10. 9., den po skončení [US Open 27. 8.–9. 9.](https://www.atptour.com/en/scores/results-archive?year=1990). Sekundární archiv má pro [27. 8.](https://atp-rankings.ishanjha.com/week/1990-08-27) i [prostřední pondělí 3. 9.](https://atp-rankings.ishanjha.com/week/1990-09-03) Samprase jako dvanáctého a v [aktualizaci 10. 9.](https://atp-rankings.ishanjha.com/week/1990-09-10) po jeho titulu jako šestého. Stránka vytvořená pro každý týden sama nestačí jako doklad nového dobového vydání. Jde o konkrétní doklad plánované pauzy během US Open 1990. Přesná data připsání a propadu jednotlivých starších výsledků ani postup u jiných turnajů z něj neplynou.

### 1990 — první kontrola hypotézy resetu

Sekundární [tabulka datovaná 1. 1. 1990](https://en.wikipedia.org/wiki/1990_ATP_Tour#ATP_rankings) uvádí Lendla s 2 913 a Beckera s 2 279 body. [Archiv UTS pro 15. 1.](https://www.ultimatetennisstatistics.com/rankingsTable?date=15-01-1990&rankType=RANK) uvádí Lendla opět s 2 913 body a Beckera s 2 320 body. Údaj k 1. 1. je v napětí s interpretací, že veřejný žebříček začal nulovými součty. Oba výpisy jsou sekundární a mohou čerpat ze společného podkladu. Shoda Lendlova součtu nedokládá datum prvního přepočtu ani převod jednotlivých výsledků z roku 1989. [Retrospektiva ATP](https://www.atptour.com/en/news/the-rankings-that-changed-tennis) podporuje Best 14 z posledních 52 týdnů a pokračování bonusů. Pro retenční či převodní algoritmus je potřeba výtisk z přelomu let, rozpad na turnaje a [rulebook ATP 1990, 2012.656](https://victoriancollections.net.au/items/542cc4f39821f5030c91188b). Přesná týdenní expirace, případné výjimky, sankční nuly a rozhodování při rovnosti tím zůstávají otevřené.

[Open Era Rankings](https://openerarankings.com/RankingRules1990) nabízí konkrétní sekundární hypotézu: od 1. 1. 1990 započíst nejlepších 14 původních hodnot ze stále platných výsledků po zrušení dělitele. Retrospektiva ATP potvrzuje změnu agregace, ale postup přechodu po jednotlivých výsledcích nepopisuje. [Dobový přehled z Belému ze 17. 10. 1989, s. 9](https://hemeroteca-pdf.bn.gov.br/761036/per761036_1989_22460.pdf#page=9) výslovně označuje své hodnoty jako body Grand Prix. Tuto tabulku nelze dosadit za prosincový rozpad počítačového ATP žebříčku.

Kontrolní případ **Sydney 8.–14. 1. 1990** umožňuje rozlišit výsledek turnaje a čistou změnu žebříčku. [Associated Press z 13. 1.](https://www.latimes.com/archives/la-xpm-1990-01-13-sp-259-story.html) zachytila Lendla jako jedničku a výslovně přisuzovala Sydney dopad na Beckerovu bodovou stíhací jízdu ještě před Australian Open. Lendl ve čtvrtfinále podlehl Noahovi a Becker Steebovi. [Dobová zpráva z 15. 1.](https://www.latimes.com/archives/la-xpm-1990-01-15-sp-9-story.html) a [archiv ATP](https://www.atptour.com/en/scores/results-archive?year=1990) potvrzují Noahův titul. Sekundární [UTS ze 15. 1.](https://www.ultimatetennisstatistics.com/rankingsTable?date=15-01-1990&rankType=RANK) vykazuje u Lendla 2 913 bodů beze změny, u Beckera 2 320 (+41) a u Noaha 861 (+214, posun z 21. na 13. místo). Čistý přírůstek zahrnuje možný současný propad starších výsledků a výměnu výsledku na hranici Best 14. K odvození sazeb samotné rozdíly nestačí. Ani datum 1. 1., uvedené v sekundárních tabulkách, zatím nemá dobový výtisk.

Nejpřesnější ověření je porovnat poslední dostupný rozpad ATP z prosince 1989 s prvním lednovým rozpadem před Sydney a s vydáním z 15. 1. U stejných hráčů zkontrolovat stejné turnaje roku 1989 a jejich body před a po změně. Tím lze rozlišit ponechání původních hodnot, přecenění výsledků i přechodný agregát. [ATP Tour International Tennis Weekly, PP504-028](https://www.lit.omu.ac.jp/hircha/s/mannensha/item/13544) má katalogový rozsah 1. 12. 1989 až 11. 5. 1990 a eviduje fyzický materiál v Nakanoshima Museum of Art, Osaka. Katalog neuvádí seznam jednotlivých čísel a odkazuje uživatele při získávání oprávnění na muzeum.

## Pracovní časový model — hranice jistoty
- Datum dokončení zápasů, kreditování do rankingu, publikace, expiry a datum year-end držet odděleně. 52 týdnů = 364 dnů od zařazení, nikoli stejný civilní den následujícího roku. Přesné pravidlo pro dřívější/pozdější edice je N; příklad Paris běžné expiry s odstupem 52 týdnů je kompatibilní.
- N CAL-04: Satellite v některých obdobích komunikovány o 1–2 týdny později, Futures od 1998 kandidátní delay týden, výjimka posledního týdne roku ve zdroji pro 2000–08. CAL-05 potvrzuje druhé pondělí po turnajovém týdnu pouze pro 2006; poslední týden výslovně neřeší. Nevydávat za ověřenou 1998–02 normu. Získat jednotlivé případy Futures debutujících hráčů, původní listiny a ITF normy.
- D CAL-03: historický year-end od 1991 po závěrečných singlových a deblových šampionátech. Nepoužívat tuto obecnou historickou pasáž jako přesný kalendář 2000–02: nová Race, debl 2000 v prosinci a zrušení 2001/02 vyžadují zvláštní důkaz. Race je samostatný kalendářní agregát, nikoli rolling reset. Vydání 4.12.2000 a 30.12.2002 nejsou zaměnitelné s právně vyhlášeným year-end. N originální year-end listiny jednotlivých ročníků.
- N: prostřední pondělí pro Indian Wells/Miami v jednotlivých letech, nepravidelnosti při posunu kalendáře, přesné datum credit/expiry u nedokončených akcí, lower circuits a 1990–99 TMC. Moderní pravidla nepřenášet bez důkazu.

R90-12 zůstává otevřeno pro normativní znění všech sezon, ale zvláštní expiry TMC v 2002 má silnou kvantitativní podporu. Žádné runtime ani nové importní oprávnění.
