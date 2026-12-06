# Challenger — losovací struktury a zápasové formáty 1990–2026

Stav ROZPRACOVÁNO; audit 2026-12-06. Syntéza [vstupů 1990–2008](entries-1990-2008.md), [2009–2018](entries-2009-2018.md), [2019–2026](entries-2019-2026.md) s doplňujícími normativními zdroji. D = doložená hodnota konkrétního dokumentu, O = odvozeno, N = neověřeno, OBS = skutečný los, nikoli pravidlo. Oddělit velikost nominálního pole, počet pozic na listu, počet nasazených, strukturální bye a skutečné neobsazení. Žádné výsledky zápasů, žádná konfigurace squashe či runtime.

## Struktury hlavní soutěže

| Nominální MD | Pozic | Nasazení | Strukturální bye | Příjemci bye | Zápasy v 1. kole (O) | Výhry k titulu bez W/O (O) |
|---:|---:|---:|---:|---|---:|---|
| 28 | 32 | 8 | 4 | první 4 seedi | 12 | 4–5 |
| 32 | 32 | 8 | 0 | žádný | 16 | 5 |
| 48 | 64 | 16 | 16 | všichni seedi | 16 | 5–6 |
| 56 | 64 | 16 | 8 | první 8 seedů | 24 | 5–6 |

D pro obecný mechanismus §7.09, §7.15–18 v dobových dokumentech 2019 [CH-D01] a 2026 [CH-D02]. To NEZNAMENÁ, že všechny tyto velikosti byly v každém roce povoleny pro Challenger. V roce 2019 §7.08 C povoluje 48 a ATP-schválenou 56; v 2026 §7.08 C nominální MD32 s možností ATP schválení jiné struktury, konkrétní plány CH175 28 viz předchozí modul. Obecná pravidla obsahují také 96 pro vyšší Tour; nepřenášet na Challenger. Počty výher jsou cesta plně odehraným vyřazovacím pavoukem, nikoli počet skutečně odehraných zápasů. Celkový počet eliminací při plném poli je MD−1, ne počet pozic−1; W/O a skreč mění počty fyzicky odehraných zápasů. Při MD32 lze mít další bye při nedostatku DA; to není plánovaný MD28.

### Doplnění pilotu 1990

Sekundární roční přehledy DE a EN shodně uvádějí u Brasília Challenger II (13.8.1990) los 64S/32D, nikoli obvyklý 32S/16D. Viz [seasons/1990.json](../seasons/1990.json), zdroje DE1990/EN1990. Jde o hlášenou velikost konkrétní edice, nikoli ověřený nominální předpis nebo původní los; nelze z ní odvodit seed/bye ani další historické kvóty. Zbylých 70 řádků německého přehledu uvádí 32S/16D. Sekundární rekonstrukce MD32 pro 1990 tedy není univerzální.

### Doplnění pilotu 2023 — CH175

Dobový [ATP kalendář u RCTB1899](https://www.rctb1899.es/sites/default/files/paragraf/arxius/2023-atp-challenger-calendar-as-of-24-aug-2023_0.pdf), vnitřní verze 1.8.2023, s.2–3 obrazově ověřeny: Phoenix (týden 13.3.) nominálně 32S/24Q/16D, zatímco Aix-en-Provence a Cagliari (týden 1.5.) a Bordeaux a Turin (týden 15.5.) 28S/16Q/16D. Výjimka MD28 tedy existovala již v prvním roce CH175. N pro individuální entry kvóty, skutečné obsazení a průběh. Odkaz na [sezonní pilot](../seasons/2023.json), CAL2023. Neztotožňovat týden kalendáře se skutečným dnem startu, Phoenix/Aix/Cagliari mají uvedený úterní start.

### Doplnění pilotu 2022 — australské výjimky

Bendigo a Traralgon 3.–9.1.2022: originální losy na webu Tennis Australia potvrzují CH80, USD58 320, MD48 (64 pozic, 16 seedů) a zveřejněnou Q o osmi pozicích/čtyřech postupech. U Bendigo jeden Q bye, Traralgon osm startujících. Q8 u Traralgon obrazově ověřena, ostatní tři losy textově (screenshot nedostupný). [Sezonní inventura a zdroje](../seasons/2022.json), BEND2022/BENDQ2022/TRAR2022/TRARQ2022. Nominální schválené Q pole není potvrzeno; nelze z osmi skutečných pozic dovodit pravidlo pro celý leden nebo sezonu. Výjimky jsou důležité při přechodu z pandemických režimů na standard MD32/Q24.

## Kvalifikační struktury

| Q pole | Počet postupů | Sekcí | Pozic na sekci | Kol plné sekce | Nasazených |
|---:|---:|---:|---:|---:|---:|
| 32 | 4 | 4 | 8 | 3 | 8* |
| 4 | 2 | 2 | 2 | 1 | 2 |
| 16 | 4 | 4 | 4 | 2 | 8 |
| 24 | 6 | 6 | 4 | 2 | 12 |

Počet sekcí, jejich velikosti a kol jsou O z doložených formátů a pravidla sekčních vítězů §7.09 B. *Q32/8 seedů je doloženo specifickým Challenger pravidlem 2017 a obrazovými losy 2004–05/07–08; obecný řádek 2007 uvádí 16, viz otevřený rozpor v entries-1990-2008.md. Q4 podle 2019 §7.17 B: jeden seed na každou sekci. U Q16/Q24 podle 2026 §7.17 A dva seedi na sekci, první skupina (rank 1 až počet sekcí) na začátek jednotlivých sekcí a druhá skupina losem na jejich konec. Nenasazení do zbývajících pozic losem. Kvalifikant se losuje do připravené pozice MD až po Q; pořadí sekcí není fixní mapování do MD. Plná Q32/4 má 28 eliminací, Q4/2 dvě, Q16/4 dvanáct, Q24/6 osmnáct (O). Kvalifikace není jedním pavoukem s jediným vítězem.

Při neobsazené Q podle §7.18 C (2019 i 2026): nejprve bye nejvýše nasazeným, další po dvojicích do sekce určené losem; liché poslední bye do další sekce podle pravidla. Nelze modelovat chybějící hráče jako běžné odehrané zápasy. Výslovné zvláštní Q4 pravidlo 2019 má přednost před obecným dvouseedovým pravidlem. U MD48/56 vzniká strukturální bye bez skutečné neobsazenosti. Při odstoupení už nasazeného hráče může jeho pozici/bye získat náhradník; po finalizaci nelze kontrolovat bye pouze podle aktuálního označení seedu.

## Časová mapa a míra důkazu

| Období | Hlavní soutěž | Q | Stav |
|---|---|---|---|
| 1990–1999 | MD32 (S) | N | sekundární rekonstrukce; dobový obecný popis 1993, bez roční normy |
| 2000–2003 | MD32 (S) | Q32 (S) | sekundární rekonstrukce, bez roční normy |
| 2004/05 | MD32 (S) | Q32/4 (OBS) | obrazově doložené Q losy, ne úplná norma |
| 2006/07 | MD32 | Q32/4 | dobové textové rulebooky |
| 2008–2012 | MD32 (S) | Q32/4 (OBS jednotlivé edice) | dobová pozorování Q, ne roční norma |
| 2013, 2015–2018 | MD32 | Q32/4 | dobové tabulky každého uvedeného roku |
| 2014 | MD32 (S) | Q32/4 (OBS) | norma N |
| 2019 | MD48, schvalovaná MD56 | Q4/2 | normativní dokument; konkrétní výskyt MD56 N |
| 2020 počáteční | MD48, CH50 MD32 | Q4/2, CH50 Q24/6 | leden |
| 2020 pandemie | MD32 | Q16/4 | červenec; srpnové varianty LL také 48/4 |
| 2021 | MD32 | Q16/4 | únorový dodatek; další 48/4 protokol, výskyt N |
| 2022–2026 | MD32 | Q24/6 | dobová evidence každého roku, v 2022 už únor [CH-D03] |
| 2023 čtyři evropské CH175 | MD28 | Q16/4 (4 postupy O) | vizuální plán 1.8.2023; Phoenix MD32/Q24 |
| 2025/26 vybrané CH175 | MD28 | Q16/4 (4 postupy O z běžného sekčního schématu; specifické kvóty N) | plánované kalendáře, nikoli skutečné losy |

Tato tabulka pouze indexuje evidenci v modulech entries; nezvyšuje počet sezon s ověřenou normou nad 15/37. Neodvozuje se žádná výjimka CH50/175 pro jiný rok.

## Nasazení, změny losu, body versus prize money

2019 a 2026 §7.14–16: nejaktuálnější ranking pro nasazení, protected ranking se nepoužije. Jediný seedový seznam, definitivní až vytvořením losu. V 32pozicovém MD seed 1 na 1, seed 2 na 32; 3–4 losem na 9/24; 5–8 losem na 8/16/17/25. V 64pozicovém MD: 1/64, skupiny 3–4 na 17/48, 5–8 na 16/32/33/49, 9–12 na 9/25/40/56, 13–16 na 8/24/41/57. Po určení seedů a bye se zbývající hráči losují do volných pozic. Stejné skupinové principy doloženy pro 2017; pro starší roky přesný audit N. Výjimka Performance Bye v 2026 §7.18 A je výslovně Winston-Salem ATP250, ne Challenger.

§7.18 A/B v 2019 a 2026: hráč či tým s bye a porážkou ve druhém kole dostává prize money pro druhé kolo, ale rankingové body pro porážku v prvním kole. Rozlišit skutečně první prohru, nominální kolo a finanční nárok; starší pravidla a kvalifikační bye vyžadují zvláštní audit. §7.19 (2026, s.182): při odstoupení nejméně dvou z top8 více než 24 h před startem singles je možné ponechat los či ho znovu vytvořit. Při novém losu je povolená náhradní WC za odstoupivší WC; bez ní se místo řeší jako běžná vacancy. Oprava opomenutého kvalifikanta podle §7.09 B je možná do zahájení jeho náhradního zápasu za specifických podmínek; nevytvářet vlastní všeobecné pravidlo re-seedingu. Přesná časová historie §7.19/20, LL a W/O otevřená.

## Zápasový formát a experimenty

2006 a 2007 §1.02 (textové kopie uvedené v entries): singles na dva vítězné tie-break sety, doubles dva sety s rozhodujícím desetibodovým match tie-breakem a no-ad. Dobové nezávislé zprávy 21.11.2005 a 2./9.1.2006 [CH-D04–06] potvrzují zavedení reformy doubles pro ATP a Challenger v sezoně 2006, nikoli Grand Slam. No-ad znamená rozhodující bod při 40:40, přijímající tým volí přijímací stranu. Rozhodující match tie-break nahrazuje třetí set (10 bodů, rozdíl 2); není to desetibodový tie-break až za stavu 6:6 ve třetím setu. Starší doubles předpisy 1990–2005 N, nelze tvrdit jednotný formát celé éry. Singles formát 1990–2005 rovněž bez kompletní primární chronologie.

2019 §1.02 B a 2026 §1.02 B (2026 obrazově s.9) potvrzují standard BO3 tie-break sety včetně singles finále, doubles dva tie-break sety/no-ad/match tie-break do 10. Standardní tie-break set: šest her s rozdílem dvou, za 6:6 tie-break na 7 bodů s rozdílem dvou (ITF Rules of Tennis v Exhibit). Nelze z obecného seznamu povolených alternativ odvodit, že konkrétní Challenger používá krátké sety, BO5 či no-ad singles. Pravidla 2019 a 2026 nejsou každoroční normativní ověření zápasového formátu pro mezilehlé roky.

**2013 dočasný experiment no-let.** ATP oznámila v září 2012 test podání bez opakování při dotyku sítě pro první tři měsíce sezony 2013 výhradně v Challenger Tour [CH-D07/08]. Bergamo 2013 [CH-D09] potvrzuje skutečnou aplikaci a sběr zpětné vazby. Platný dotyk sítě při podání do správného pole se hrál dál; to není no-ad ani změna počítání setů. Retrospektiva 2018 [CH-D10] potvrzuje experiment, nikoli trvalou změnu. D pro oznámené období a konkrétní doloženou edici, přesné datum posledního použití/ukončovací předpis N; neaplikovat na celý 2013 nebo hlavní ATP Tour.

**Rozhodování čar:** 2025 a 2026 ATP předpis má zvláštní ustanovení Review ELC pro Challenger [CH-D11/12]. Elektronická kontrola na vyžádání není totéž co automatické live ELC; pravidlo pro dostupný systém neznamená povinnou instalaci ve všech edicích. Dobový článek [CH-D13] popisuje elektronický systém na Neckarcupu 2024. Oznámení z dubna 2023 [CH-D14] o plošném ELC Live od 2025 pro ATP Tour nelze vydávat za plošnou změnu Challengeru. Chronologie technického vybavení konkrétních edic N.

**Program turnaje 2026:** §1.02 A/C s.9, nominální MD pondělí–neděle, CH75–125 v týdnech před kvalifikací nebo prvním týdnem GS finále nejpozději v sobotu bez jiné ATP autorizace; jiné sobotní finále individuální schválení. Pondělní finále jen se souhlasem ATP. To není datum Q ani povinné datum zahájení každého historického turnaje. 2020/21 zvláštní 9/8denní režim je zdokumentován v entries-2019-2026.md.

## Doubles — doplňková kontrola nominálního pole

2006/07 a 2015–18 mají doložený MD16, 12–13 DA, 3 WC, volitelný 1 Q z Q4. 2026 §7.08 D(3) s.163 [CH-D02, obrazově] potvrzuje MD16, 10 advance-entry DA, 4 on-site DA, 2 WC; neobsahuje Challenger doubles Q. §7.08 F(2) v tomto vydání uvádí Q4 pro ATP500, ne Challenger. Přesná změnová chronologie doubles vstupu 2019–2025 N. Nezaměnit doubles ranking a singles ranking ani volitelnou historickou Q s moderním singles modelem. Doubles MD16 4 seedy, žádná strukturální bye; 2020 schválená pandemická výjimka D12 viz entries.

## Doplňková normativní kontrola 2019

Nově nalezený plný ATP rulebook 2019 na ITF [CH-D01] §7.07 s.102–103: top10 zákaz; top11–50 povolení ATP WC, CH80 zákaz. Limity souběh/mimo souběh: CH125 2/4, CH110 2/4, CH100 1/3, CH90 1/2, CH80 0/0. Druhý týden GS, Miami, Indian Wells spadá do druhého sloupce. CH90 případ top11–50 bez MD WC může Q s WC (nepočítá se do limitu MD), při poklesu mimo top50 běžný Q sign-in. CH80 obdobná pozdější změna rankingu nepomůže, zákaz zůstává podle rozhodného rankingu. §7.08 C s.104–105: 48 MD 40–41 DA, 5 WC, 2 Q, 0–1 SE; 56 MD 47–48 DA, 6 WC, 2 Q, 0–1 SE; Q4 pro 80–110 3 DA/1 WC, 125 2 DA/2 WC. Tato verze již neobsahuje samostatné ITF DA; odpovídá pozdějšímu režimu 2019, přesný údaj vydání N. Přímý doklad v této verzi nepřepisuje starší červencové rezervy. Aktualizovat otevřené otázky v entries-2019-2026.md, nikoli automaticky aplikovat na celou sezonu.

## Zdrojový registr

- CH-D01: [ATP 2019 Official Rulebook na ITF](https://www.itftennis.com/media/2206/2019-atp-rule-book.pdf), §1.02 B, §7.07 s.102–103, §7.08 C s.104–105, §7.15–18; načtený PDF text, pokusy screenshot selhaly. Přesný den vydání N. Vnitřní tištěná paginace a obsah se u některých výstupů liší; identifikovat podle paragrafu.
- CH-D02: [ATP 2026 Official Rulebook na ITF](https://www.itftennis.com/media/15604/atp-2026-rulebook.pdf), §1.02, §7.08–09, §7.14–20; PDF index 4,81,89–91 (zero-based) vizuálně ověřen, tištěné s.8–9,162–163,178–183. Úplná data účinnosti a následné revize N.
- CH-D03: [ATP 2022 chapter VII, 2 Feb](https://www.atptour.com/-/media/files/rulebook/2022/2022-atp-rulebook_chapter-7_the-competition-02feb.pdf#page=17), index, §7.08 C MD32/Q24/6.
- CH-D04: [IOL 21 Nov 2005](https://iol.co.za/capeargus/sport/2005-11-21-atp-to-change-doubles-format-for-2006/), dobová zpráva o rozhodnutí ATP, index.
- CH-D05: [Rediff 2 Jan 2006](https://m.rediff.com/sports/report/scoring/20060102.htm), dobový index potvrzuje rozsah.
- CH-D06: [ABC 9 Jan 2006](https://www.abc.net.au/news/2006-01-09/new-rules-to-shorten-mens-doubles-matches/776434), dobový index.
- CH-D07: [ITA archiv oznámení no-let](https://itatennis.co/ita-archives/AboutITA/News/Archived_News/2012_News_Archives/ATP_Implements_ITA__No_Let__Rule_on_Trial_Basis.html), index, 2012.
- CH-D08: [Sports Illustrated 13 Sep 2012](https://www.si.com/tennis/2012/09/13/atp-rule-changes), dobové oznámení, index.
- CH-D09: [LiveTennis, Bergamo 2013](https://www.livetennis.it/post/129006/challenger-bergamo-la-giornata-del-no-let/), dobová reportáž, index.
- CH-D10: [US Open 3 Sep 2018](https://www.usopen.org/en_US/news/articles/2018-09-03/2018-09-03_juniors_have_a_new_shot_the_netcord_ace.html), retrospektiva, index.
- CH-D11: [ATP 2025 chapter VII 19 Aug](https://www.atptour.com/-/media/files/rulebook/2025/2025-rulebook-chapter-7_the-competition_19aug.pdf#page=63), Review ELC, index.
- CH-D12: [ATP 2026 Rulebook 27 Apr](https://www.atptour.com/-/media/files/rulebook/2026/2026-rulebook_27apr26.pdf#page=104), Review ELC, index.
- CH-D13: [Tennis.com 30 May 2025, Neckarcup](https://www.tennis.com/news/articles/how-did-an-atp-challenger-in-germany-make-history-with-electronic-line-calling), index, retrospektiva konkrétní edice 2024.
- CH-D14: [ATP 28 Apr 2023 ELC Live announcement](https://www.atptour.com/en/news/electronic-line-calling-release-), index, scope ATP Tour.
- CH-D15: [Newport Beach 2019 ATP singles draw](https://www.protennislive.com/posting/2019/7845/mds.pdf), načtený textový výstup s 64 pozicemi a 16 bye; obrazová kontrola selhala. Text vykazuje nekonzistentní seedové označení/náhrady, proto pouze kandidát pro pozdější OBS kontrolu, ne ověřený skutečný počet startujících.

Hash PDF N. Neuzavřeno: 1990–2005 primární formát singles/doubles, přesné revize seedů/bye a LL, historie skutečných MD56 a výjimek CH175, normativní hranice experimentu 2013, změny doubles kvót 2019–2025, technické standardy, úplný audit jednotlivých edic. Dále finance a hospitality, následně Finals a licenčně ověřený pilot kalendářů. Žádný nový sezonní kalendář ani runtime.
