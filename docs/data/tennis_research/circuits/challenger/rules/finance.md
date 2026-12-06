# Challenger — finance, odměny a hospitality

Stav ROZPRACOVÁNO; audit 2026-12-06. Navazuje na [historii](../history.md), [kategorie 1990–2008](categories-1990-2008.md), [2009–2018](categories-2009-2018.md), [2019–2026](categories-2019-2026.md) a [losy](draws.md). D = doloženo konkrétním dokumentem, O = odvozeno, N = neověřeno, R = rozpor. Níže jsou nominální dobové šablony, nikoli výplaty konkrétních hráčů, čisté příjmy či produkční konfigurace. Částky nezahrnují automaticky hospitality.

## 1. Sémantika a kontrola

On-site prize money = hrubý fond odměn; financial commitment = fond a předepsané poplatky dle §3.01 v 2023/26, nikoli úplný provozní rozpočet. Hospitality je samostatné plnění. Cena hotelu, cestovné, pojištění, zaměstnanci a náklady kurtů se nedají odvodit z nominálního prize money. Historické finanční označení s +H může určovat rankingovou třídu, nikoli samo přirážku k penězům. Měnu zachovat podle dokumentu, nepoužívat současný kurz ke zpětnému přiřazení.

Ve vektorech W/F/SF/QF/R16/R32 jsou odměny za konečnou fázi, nikoli součet všech vyhraných kol. Doubles vektory W/F/SF/QF/R16 jsou za tým, ne jednotlivého hráče. Q2/Q1 znamenají porážku v příslušném kvalifikačním kole; pro úspěšného kvalifikanta nepočítat automaticky oba příspěvky k výhře v MD. LL je zvláštní případ §3.08. Při plném MD32 je kontrolní vážený součet W+F+2SF+4QF+8R16+16R32; při MD48 přibývá 16R48; při Q24/6 postupů je 6Q2+12Q1. Pro D16 W+F+2SF+4QF+8R16. Vážený součet je kontrola nominální distribuce, ne důkaz skutečných plateb. Prázdný údaj není automaticky nula ve všech režimech.

## 2. Dobové distribuční šablony (výběr)

### 2016 Exhibit J — USD a EUR

CH-FIN01 (kap. X s.281, verze 8Jan1720, textové zrcadlo). MD32, D16. Q není v této tabulce samostatným fondem; nelze z toho dovodit pravidlo pro každou mimořádnou edici.

| Celkový fond | Singles W/F/SF/QF/R16/R32 | Doubles W/F/SF/QF/R16 |
|---|---|---|
| USD 40 000 | 5750/3390/2010/1170/690/415 | 2480/1440/860/510/290 |
| USD 50 000 | 7200/4240/2510/1460/860/520 | 3100/1800/1080/640/360 |
| USD 75 000 | 10800/6360/3765/2190/1290/780 | 4650/2700/1620/960/540 |
| USD 100 000 | 14400/8480/5020/2920/1720/1040 | 6200/3600/2160/1280/720 |
| USD 125 000 | 18000/10600/6275/3650/2150/1300 | 7750/4500/2700/1600/900 |
| EUR 35 000 | 5035/2975/1760/1020/600/365 | 2155/1255/750/460/250 |
| EUR 42 500 | 6150/3600/2130/1245/730/440 | 2650/1500/920/540/310 |
| EUR 64 000 | 9200/5400/3250/1850/1100/660 | 3950/2350/1380/850/460 |
| EUR 85 000 | 12250/7200/4260/2480/1460/885 | 5250/3100/1840/1090/610 |
| EUR 106 500 | 15300/9000/5375/3100/1830/1110 | 6600/3850/2300/1360/770 |

USD 100k kontrola: MD75 000, D25 000, podíly 75 %/25 %; vítěz 14,4 % celého fondu. Stejná finanční úroveň s H nepřidává nový peněžní vektor v Exhibit J. EUR tabulka zachovává zaokrouhlení dokumentu, jednotlivé měny nesmí být počítány z USD násobkem.

### 2019 Exhibit J — rozšířený hlavní los

CH-FIN02 s.301, normativní šablona 48–56, Q4, D16. Níže USD; vektor singles má navíc R48. R56 je ve zdroji prázdné, nikoli doložená samostatná výplata. Žádné samostatné Q výplatní řádky v této tabulce.

| CH | Celkem USD | Singles W/F/SF/QF/R16/R32/R48 | Doubles W/F/SF/QF/R16 |
|---:|---:|---|---|
| 80 | 54160 | 7200/4240/2510/1460/860/520/260 | 3100/1800/1080/640/360 |
| 90 | 81240 | 10800/6360/3765/2190/1290/780/390 | 4650/2700/1620/960/540 |
| 100 | 108320 | 14400/8480/5020/2920/1720/1040/520 | 6200/3600/2160/1280/720 |
| 110 | 135400 | 18000/10600/6275/3650/2150/1300/650 | 7750/4500/2700/1600/900 |
| 125 | 162480 | 21600/12720/7530/4380/2580/1560/780 | 9300/5400/3240/1920/1080 |

O: CH100 MD48 = 83 320 (75 000 + 16×520), D25 000; celkem 108 320. V MD56 by bylo 24 poražených v prvním kole, ne 16; nelze mechanicky rozpočítat stejný vektor a zachovat stejný fond. Konkrétní alternativní šablona MD56/úprava fondu N. R32 při MD48 je druhé kolo, při MD32 první. EUR tabulka je v témže zdroji, úplný přepis této verze odložen.

### 2022 Exhibit J — oddělené vyplácení kvalifikace

CH-FIN03, 21.9.2022, s.306–307, MD32/Q24/D16. Dle kontrolního součtu hlášený singles subtotal již zahrnuje Q subtotal (O), nepřičítat jej podruhé. Vektory MD W/F/SF/QF/R16/R32, Q Q2/Q1, D W/F/SF/QF/R16.

| CH | Celkem USD | MD | Q | D |
|---:|---:|---|---|---|
| 50 | 37520 | 5150/3050/1800/1050/620/375 | 190/115 | 2000/1160/700/410/230 |
| 80 | 53120 | 7200/4240/2510/1460/860/520 | 260/130 | 3100/1800/1080/640/360 |
| 90 | 79680 | 10800/6360/3765/2190/1290/780 | 390/195 | 4650/2700/1620/960/540 |
| 100 | 106240 | 14400/8480/5020/2920/1720/1040 | 520/260 | 6200/3600/2160/1280/720 |
| 110 | 132800 | 18000/10600/6275/3650/2150/1300 | 650/325 | 7750/4500/2700/1600/900 |
| 125 | 159360 | 21600/12720/7530/4380/2580/1560 | 780/390 | 9300/5400/3240/1920/1080 |

| CH | Celkem EUR | MD | Q | D |
|---:|---:|---|---|---|
| 50 | 32160 | 4400/2640/1550/900/530/320 | 160/100 | 1700/1000/600/350/200 |
| 80 | 45730 | 6190/3650/2160/1260/730/450 | 225/115 | 2670/1550/930/550/310 |
| 90 | 67960 | 9200/5400/3250/1850/1100/660 | 330/165 | 3950/2350/1380/850/460 |
| 100 | 90280 | 12250/7200/4260/2480/1460/885 | 440/220 | 5250/3100/1840/1090/610 |
| 110 | 112600 | 15270/8990/5320/3090/1820/1100 | 550/275 | 6580/3820/2290/1360/770 |
| 125 | 134920 | 18290/10770/6370/3710/2180/1320 | 660/330 | 7870/4570/2740/1630/920 |

O: CH100 USD MD75 000 + Q6240 (6×520+12×260) + D25 000 =106 240. Q 5,87 % fondu. 2016 → 2019 → 2022 základní MD a D hodnoty ve srovnaných 100k/CH100 řádcích shodné, změna fondů kvůli kapacitě a Q. Nevyvozovat, že CH100 2016 je dobový název, nebo že Q se začala vyplácet přesně až v 2022; první účinnost N. U 2020/21 existují pandemické tabulky/odchylky, úplný rozpad zatím N.

### 2026: doklad konkrétní edice, ne univerzální tabulka

Pořadatel Lille [CH-FIN04] uvádí 2026 CH125, EUR odměny MD 30460/17850/10605/6160/3530/2045, Q 1035/525, D 9010/5220/3140/1840/1050. O: kontrolní součet: MD = 30460+17850+21210+24640+28240+32720 =155120; Q = 6210+6300=12510; D = 9010+5220+6280+7360+8400=36270; celkem 203900 EUR. To přesně souhlasí s nominálním EUR CH125 v kalendáři. Pořadatel současně uvádí USD236250+H; sémantika a kurz proti EUR fondu N. Na stránce nesouhlasí Q rankingové sloupce se standardním pravidlem 2026 (u Q1 3, Q2 5); nepřebírat je, jde o zdroj financí a křížovou kontrolu, ne rankingovou autoritu. ATP Aix 2026 [CH-FIN05] uvádí fond EUR272720 a W EUR43635; další kola N z důvodu nedostupnosti plné stránky. Úplná standardní tabulka všech 2023–2026 tříd z ATP zatím N. Nepřepočítávat tyto edice na jiné měny.

## 3. Poplatky pořadatele a peněžní závazek

| Dobové doklady | Poplatek ATP | Zdroj |
|---|---|---|
| 2006, 2007 | 15 % prize money | CH-FIN06, §2.04 |
| 2012, 2013, 2016, 2017, 2019 | 15 % prize money | CH-FIN07/08/09/02, §3.04 |
| 2023 23Feb | 5 % celkového prize money | CH-FIN10, §3.04 |
| 2026 19Dec25 | odkaz na 2026 Application Form podle kategorie | CH-FIN11, §3.04, vizuálně |

Roky mezi doloženými vydáními a přesný okamžik změny 15→5 % N. 2026 přihláška nezískána, hodnotu nepředpokládat. O: při fondu USD100k a 15% sazbě je fond+ATP poplatek 115k, nikoli úplný rozpočet. 2023 při 130k a 5 % je obdobná částka 136500 USD. Schválené výjimky jsou možné. Dle 2026 §3.04 poplatek s přihláškou, při zpoždění počáteční 2 % a dalších 2 % každých 30 dnů; přesnou právní bázi kumulace neodvozovat.

2019, 2023 a 2026 §3.08 B(2) samostatně potvrzují zálohu 100 % prize money před turnajem: nový žadatel 6 týdnů, existující podnik 4 týdny. ATP nebo určený zástupce vyplácí na konci podniku; ATP může požadovat další finanční záruky. Termín zálohy není další výdaj navíc. 2026 §3.06 minimální limit odpovědnostního pojištění: při prize money USD100k a více EUR1m, pod hranicí EUR500k. Jde o pojistné krytí, nikoli cenu pojistky. §3.09 minimum USD63000/EUR56700, odděleně ubytování; §3.10 USD mimo evropský region, v evropském EUR. Kurzová úprava ATP Tour se na Challenger nevztahuje. §3.13 umožňuje jen vymezené srážky (daň z příjmu, nečlenský servisní poplatek, pokuty, zálohy a další ATP určené výdaje). Nejsou obsaženy sazby individuálních daní. Nevytvářet odhady čistých výplat.

## 4. Hospitality: oddělené plnění

- 2006/07 §1.02 a hospitality v kap. I (CH-FIN06): povinné u dvou nejnižších finančních tříd, od 50k USD volitelné. Při splnění poskytování pro MD singles/doubles zvyšuje bodovou třídu. Podrobnosti nejstarších sezon N.
- 2016 CH-FIN08 kap. I s.20–21: povinné při 40k USD, od 50k volitelné; pokoj pro hráče a jednoho hosta. MD singles nejméně pět nocí od soboty (nejpozději od pondělí), případně do noci posledního zápasu, pokud později. MD doubles od soboty do noci posledního zápasu, bez pětinočního minima. Úterní start posouvá začátek na neděli. Q bez MD akceptace má nárok na hráčskou cenu při včasné rezervaci, nikoli zde prokázaný bezplatný pokoj. 2017/18 minimum 50k+H viz kategorie; zvláštní historické podmínky 2018 doplnit.
- 2019 CH-FIN02 kap. I s.20: povinné ve všech Challenger turnajích; schválený pokoj pro hráče a jednoho hosta. Podmínky kvalifikantů/LL odlišit od přímého vstupu a od moderního Q plnění. 2021 specifická 48/4 versus 32/16 hotelová pravidla viz [categories-2019-2026.md](categories-2019-2026.md). Kompletní přechod 2019–2022 otevřený.
- 2026 CH-FIN12 kap. I s.28–29, vizuálně: bezplatný dvoulůžkový pokoj v ATP schváleném hotelu a snídaně. Singles MD min. 5 nocí od soboty do středy nebo do noci posledního singles/doubles zápasu, podle toho co je později. Q/LL od soboty do noci posledního zápasu; po akceptaci do MD započtení již využitých Q nocí do minima. Doubles-only individuální pokoj od neděle do úterý (nebo poslední zápas), sdílený pokoj min. 6 nocí neděle–pátek (nebo poslední zápas). Schválený sobotní/úterní start posouvá příslušné termíny. Rezervace advance-entry MD singles 10 dní, doubles-only 5 dní před startem, do 23:59 místního času. Lékařsky potvrzené on-site odstoupení MD: do noci vyšetření. Nadstandardní výdaje a dodatečné osoby platí hráč. Nejde o hotovostní příspěvek na libovolný hotel. Dubnové vydání 2026 [CH-FIN13] index potvrzuje stejné hlavní podmínky, screenshot neproveden (pouze indexové potvrzení, ne úplný audit revize).

## 5. Výjimky z běžné distribuce

2019 a 2026 §3.08 B(3): pokud nelze odehrát finále, oba finalisté obdrží odměnu poraženého finalisty. Pro finanční účely se zápas může počítat jako odehraný při retirement/default/walkover/no-show, i když nebyl fyzicky dokončen. Nelze použít tuto definici pro statistiku zápasů. On-site odstoupení před prvním MD zápasem v 2019 po startu Q umožňuje náhradu za první kolo (druhé při bye), pokud hráč fyzicky na místě a nezpůsobilost potvrdí turnajový lékař; nejvýše dva nesousedící turnaje za kalendářní rok, zvláštní podmínky po dlouhé pauze. 2019 LL nahrazující takového hráče dostane odměnu posledního Q kola + MD výsledek minus vyplacenou náhradu odstoupivšímu; případ více odstoupení a bye má zvláštní postup. 2026 vizuálně §3.08 B(3) rozšiřuje popis na singles Q po páteční 10:00 freeze; dvě nesousedící akce celkem singles/doubles, COVID zvláštní výjimka z počtu při nesousedících týdnech. Úplný moderní LL a doubles výpočet a časová chronologie N. Výplata po bye může být vyšší než body za první prohru (draws.md). Nezaplacená odměna při defaultu za nesportovní jednání podléhá zvláštnímu režimu; konkrétní finanční záznamy neodvozovat z výsledku zápasu.

## 6. Zdroje

- CH-FIN01 [2016 ATP Rulebook Exhibit J, 8Jan1720](https://paperzz.com/doc/7628360/2016-rulebook_8jan1720.indd), s.281, načtené HTML zrcadlo.
- CH-FIN02 [2019 ATP Rulebook na ITF](https://www.itftennis.com/media/2206/2019-atp-rule-book.pdf#page=301), kap. I s.20, III §3.04/08, X s.301, načtený PDF text, screenshot tabulky selhal.
- CH-FIN03 [2022 ATP Rulebook 21 Sep](https://www.atptour.com/-/media/files/rulebook/2022/2022-atp-rulebook_21sep.pdf#page=154), Exhibit J s.306–307, textové tabulky, screenshot selhal.
- CH-FIN04 [Play In Challenger Lille, presentation](https://playinchallenger.com/en/tournament/presentation/), načtený HTML, tabulka 2026, audit 6.12.2026.
- CH-FIN05 [ATP Aix 2026](https://www.atptour.com/en/news/aix-en-provence-challenger-2026-dates-draw-schedule/), index, přímé otevření nedostupné.
- CH-FIN06 [2006 Rulebook](https://www.scribd.com/document/868073508/ATP-Rulebook-2006), [2007 Rulebook](https://www.scribd.com/document/36161354/ATP-Rulebook-2007), kap. I/II §2.04, dříve načtené textové kopie, aktuální index; viz CH-E04/05.
- CH-FIN07 [2012 ATP Rulebook §3.04](https://www.yumpu.com/en/document/view/13775913/atp-tennis-rules-jogo-equipment/30), index; [2013 rulebook](https://doczz.net/doc/8539748/2013-atp-rulebook_11dec1258_posting.indd), dřívější textový audit CH-M03.
- CH-FIN08 [2016 ATP Official Rulebook](https://paperzz.com/doc/8185401/the-2016-atp%C2%AE-official-rulebook), kap. I hospitality s.20–21 text, §3.04 index.
- CH-FIN09 [2017 ATP Rulebook 3Feb](https://www.scribd.com/document/452135153/2017-Atp-Rulebook-3feb17), §3.04 index.
- CH-FIN10 [2023 ATP Rulebook 23Feb](https://studylib.net/doc/26110577/2023-atp-rulebook-23feb), kap. III §3.01/04/08/09 s.34–44, načtené HTML zrcadlo.
- CH-FIN11 [2026 ATP chapter III, 19Dec25](https://www.atptour.com/-/media/files/rulebook/2026/2026-rulebook-chapter-3_financial_19dec25.pdf), s.43,44,46 vizuálně, další pasáže §3.09–13 text.
- CH-FIN12 [2026 ATP chapter I, 19Dec25](https://www.atptour.com/-/media/files/rulebook/2026/2026-rulebook-chapter-1_atp-circuit-regulations19dec25.pdf#page=20), s.28–29 vizuálně.
- CH-FIN13 [2026 ATP Rulebook 27 Apr](https://www.atptour.com/-/media/files/rulebook/2026/2026-rulebook_27apr26.pdf#page=15), indexový výřez hospitality.

Hash žádného PDF neověřen. Otevřeno: úplné historické distribuční tabulky 1990–2015/2017–18/2020–21/2023–26, EUR 2019, alternativní MD56, přesná chronologie poplatků a Q plnění, 2026 application form, skutečné provozní rozpočty. Finanční modul je první průřez, nikoli 37 ověřených sezon. Další etapa: Challenger Tour Finals, následně povolený kalendářový pilot. Žádné sezonní edice, runtime ani importní autorita.
