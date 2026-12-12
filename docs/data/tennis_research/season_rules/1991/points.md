# 1991 — pracovní bodová evidence
Bodové sazby níže N, zdroj 91-S4, Iteration 2 (1991). Nejde o oficiální tabulku. Finanční štítky pouze označení zdroje, nikoli ověřené limity ani druh fondu. Q = bonus za postup dle rekonstrukce. QR1–QR3 neověřeny.

## Grand Slam, MD128
| Třída | W | F | SF | QF | R16 | R32 | R64 | R128 | Q |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 3.5M | 500 | 375 | 250 | 125 | 63 | 32 | 16 | 1 | 8 |
| 3.25M | 490 | 368 | 245 | 123 | 62 | 31 | 16 | 1 | 8 |
| 3M | 480 | 360 | 240 | 120 | 60 | 30 | 15 | 1 | 7 |
| 2.75M | 470 | 353 | 235 | 118 | 59 | 30 | 15 | 1 | 7 |
| 2.5M | 460 | 345 | 230 | 115 | 58 | 29 | 15 | 1 | 7 |
| 2.25M | 450 | 338 | 225 | 113 | 57 | 29 | 15 | 1 | 7 |
| 2M | 440 | 330 | 220 | 110 | 55 | 28 | 14 | 1 | 7 |

## Championship / World / Challenger
S4 uvádí shodné hodnoty vybraných 32/128-draw řádků s iterací 1990. Pro tyto řádky viz [1990/points.md](../1990/points.md), sekce před bonusy; neplatí pro GS ani Finals. Následuje kompaktní doplnění 64-draw, oddělující kola od Q. Opakované identické řádky S4 deduplikovány, normativní geometrie N. Sazba F=164 u 750K zachována navzdory odlišnosti od poměru 75 %.

| Třída (MD64) | W | F | SF | QF | R16 | R32 | R64 | Q |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Championship 2M | 300 | 225 | 150 | 75 | 39 | 19 | 1 | 9 |
| Championship 1.75M | 285 | 214 | 143 | 72 | 36 | 18 | 1 | 9 |
| Championship 1.5M | 265 | 199 | 133 | 67 | 34 | 17 | 1 | 8 |
| Championship 1.25M | 250 | 188 | 125 | 63 | 32 | 16 | 1 | 8 |
| Championship 1M | 230 | 173 | 115 | 58 | 29 | 15 | 1 | 7 |
| Championship 750K | 205 | 164 | 103 | 52 | 26 | 13 | 1 | 6 |
| Championship 500K | 180 | 135 | 90 | 45 | 23 | 12 | 1 | 6 |
| World 625K | 150 | 113 | 75 | 38 | 19 | 10 | 1 | 5 |
| World 500K | 133 | 100 | 67 | 34 | 17 | 9 | 1 | 4 |
| World 375K | 115 | 87 | 58 | 29 | 15 | 8 | 1 | 4 |
| World 250K | 103 | 78 | 52 | 26 | 13 | 7 | 1 | 3 |
| World 150K | 90 | 68 | 45 | 23 | 12 | 6 | 1 | 3 |

Bonusová tabulka S4 je společná pro 1990–1992, viz [1990/points.md](../1990/points.md), bez nezávislé verifikace sazeb. Existence bonusů D podle S1, žádné bonusy ve Finals N podle S4.

## Kontrola přepisu v sezonních profilech 12. 12. 2026

Rozsah zahrnuje všech 159 edic [1990](https://github.com/Jasmetk0/squash-tour-beta/tree/a706c708118035f713a5ff8aef96fca8410e767c/docs/data/tennis_research/seasons/1990/profiles) a [1991](https://github.com/Jasmetk0/squash-tour-beta/tree/3eba8a6024931e5efb971a539fb2d81428e92873/docs/data/tennis_research/seasons/1991/profiles). Obě Finals mají vlastní skupinové schéma. Ze zbývajících 157 edic je u 153 uvedena alespoň jedna úplná pracovní posloupnost pro hlavní soutěž a postup z Q. Některé profily uvádějí alternativy. Výslovné příklady z roku 1992 v Adelaide a Aucklandu 1990 a v Adelaide a Sydney 1991 se nepočítají.

| Sezona | Edice s jednou / dvěma / třemi variantami | MD32 | MD64 | MD128 | Varianty celkem | Počet porovnaných hodnot |
|---|---|---:|---:|---:|---:|---:|
| 1990 | 46 / 32 / 0 | 68 | 33 | 9 | 110 | 821 |
| 1991 | 31 / 42 / 2 | 70 | 40 | 11 | 121 | 909 |

**Postup kontroly.** V části B (u prvních dvou edic 1990 v části 4) číst jednotlivé posloupnosti od W po první kolo včetně Q postupu, případně každý sloupec tabulky zvlášť. Šířka je 7, 8 nebo 9 hodnot podle geometrie 32, 64 nebo 128 pozic. Porovnat s řádkem příslušné kategorie a kontrolovat i přítomnost finančního štítku. Vynechat nepoužitá kola, zachovat první kolo po započtení BYE jako samostatnou otázku. Kontrola nepřiřazuje konkrétnímu hráči body po volném losu.

- **1990.** Pro 77 variant existuje protějšek v [sezonní tabulce](../1990/points.md). Dalších **33 variant z 21 edic MD64** je v profilech, přestože je sezonní tabulka kvůli možnému posunu sloupců neobsahuje. Tyto hodnoty se shodují s přepisem Iteration 1 v předané rešerši a s odpovídajícími řádky MD64 pro rok 1991. Pro rok 1990 je držet odděleně až do získání originálu.
- **1991.** Všech 121 variant má protějšek v tomto přehledu nebo v odkazovaných sdílených řádcích z roku 1990. I při jediné uvedené variantě je potřeba ověřit, že daná třída skutečně platila. Zvláště u [São Paula](https://github.com/Jasmetk0/squash-tour-beta/blob/3eba8a6024931e5efb971a539fb2d81428e92873/docs/data/tennis_research/seasons/1991/profiles/sao_paulo_1993.md) stojí za prověření rozpis vítěze zařazeného jako LL. Dvojice W/F 103 a 78 z dobového tisku podle sezonního záznamu souhlasí s World 250K/32. Shodné W/F má i řádek MD64, teprve geometrie losu je rozlišuje. Řádky se liší v bodech za R32 a za postup z Q. Z W/F nelze dopočítat bonusy ani přiznat LL body za postup z Q.
- **Čtyři mezery.** [Cincinnati](https://github.com/Jasmetk0/squash-tour-beta/blob/3eba8a6024931e5efb971a539fb2d81428e92873/docs/data/tennis_research/seasons/1991/profiles/cincinnati.md) zmiňuje dvě třídy bez posloupností. [Basilej](https://github.com/Jasmetk0/squash-tour-beta/blob/3eba8a6024931e5efb971a539fb2d81428e92873/docs/data/tennis_research/seasons/1991/profiles/basel.md) má oba hlášené fondy nad nejvyšším štítkem World 625K v dostupném přepisu. [Vídeň](https://github.com/Jasmetk0/squash-tour-beta/blob/3eba8a6024931e5efb971a539fb2d81428e92873/docs/data/tennis_research/seasons/1991/profiles/vienna.md) má tři nesjednocené částky. [Birmingham](https://github.com/Jasmetk0/squash-tour-beta/blob/3eba8a6024931e5efb971a539fb2d81428e92873/docs/data/tennis_research/seasons/1991/profiles/birmingham_indoor_1991.md) má dvě různé finanční veličiny a chybí závazné pravidlo jejich použití. Nevolit nejbližší číselný štítek.

Kontrola nenašla rozdíl v porovnaných posloupnostech. Zdroje mají společný sekundární původ. Chybí nezávislé dobové tabulky pro 91-O03, včetně porážek v Q a výjimek. B zůstává u všech 159 edic otevřené.

## Kolik variant mění body za postup z Q, 12. 12. 2026

**Aktuální přepočet.** V [roce 1990](https://github.com/Jasmetk0/squash-tour-beta/tree/438d94128f08c4eb80ff6f0eed7b016c6a3bf4a7/docs/data/tennis_research/seasons/1990/profiles) je popsána nejméně jedna pracovní řada pro 78 z 78 vyřazovacích edic, v [roce 1991](https://github.com/Jasmetk0/squash-tour-beta/tree/d047865c1a7f0101f3d50485f5bfb00b58662f3a/docs/data/tennis_research/seasons/1991/profiles) pro 78 ze 79. Celkem **156 ze 157** včetně GS, bez obou Finals. Proti původním 153 edicím přibylo [Cincinnati](https://github.com/Jasmetk0/squash-tour-beta/blob/d047865c1a7f0101f3d50485f5bfb00b58662f3a/docs/data/tennis_research/seasons/1991/profiles/cincinnati.md) se dvěma variantami Championship MD64 (1M a 1.25M), poté dvě edice World MD32. V roce 1991 je nyní 72 řad MD32, 42 MD64 a 11 MD128.

- [Vídeň](https://github.com/Jasmetk0/squash-tour-beta/blob/d047865c1a7f0101f3d50485f5bfb00b58662f3a/docs/data/tennis_research/seasons/1991/profiles/vienna.md). Při použití dobově hlášených 250K odpovídá řádek World 250K/32, včetně 6 za postup z Q. Údaje 125K a 225K samostatný řádek nemají. Stejná dvojice 225K a 250K se objevuje u [San Francisca](https://github.com/Jasmetk0/squash-tour-beta/blob/d047865c1a7f0101f3d50485f5bfb00b58662f3a/docs/data/tennis_research/seasons/1991/profiles/dallas.md).
- [Halový Birmingham](https://github.com/Jasmetk0/squash-tour-beta/blob/d047865c1a7f0101f3d50485f5bfb00b58662f3a/docs/data/tennis_research/seasons/1991/profiles/birmingham_indoor_1991.md). Jestliže rozhodoval celkový závazek 500K, odpovídá World 500K/32 včetně 8 za postup. Samotných 450K v odměnách řádek neurčuje. Srovnání nabízí [Madrid](https://github.com/Jasmetk0/squash-tour-beta/blob/d047865c1a7f0101f3d50485f5bfb00b58662f3a/docs/data/tennis_research/seasons/1991/profiles/madrid_clay_1994.md).
- [Basilej](https://github.com/Jasmetk0/squash-tour-beta/blob/d047865c1a7f0101f3d50485f5bfb00b58662f3a/docs/data/tennis_research/seasons/1991/profiles/basel.md) zůstává jedinou edicí bez úplné posloupnosti. Obě částky 675K i 750K přesahují nejvyšší uvedenou třídu World 625K. Bez opory v předpisu nepoužít strop 625K ani řádek Championship 750K.

Obě nové posloupnosti se ve všech 14 hodnotách shodují se [sdílenými řádky MD32](../1990/points.md) z rekonstrukce [91-S4](sources.md). Jde o výpočet pro přesně uvedenou částku. Chybí důkaz, kterou finanční veličinu ATP skutečně používala a jak řešila částky mezi třídami nebo nad jejich rozsahem. Viz [kontrola finančních zdrojů](../1990-2002/financial_commitment_audit.md).

| Rok | Jedna varianta | Více variant, stejná sazba Q | Více variant, rozdílná sazba Q | Bez řady | Řady | Hodnoty Main a Q |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1990 | 46 | 7 | 25 | 0 | 110 | 821 |
| 1991 | 33 | 18 | 27 | 1 | 125 | 939 |
| Oba roky | 79 | 25 | 52 | 1 | 235 | 1 760 |

Postup zopakovat podle předchozího oddílu. Pro každou edici nejprve spočítat uvedené varianty a teprve poté různé poslední hodnoty (postup z Q). V roce 1991 mají Paříž a US Open tři varianty, ale pouze dvě různé sazby za postup. Výběr finanční třídy ovlivňuje Q u 52 ze 77 edic s více variantami. Ve zbývajících 25 případech nemůže samotná sazba Q rozhodnout mezi třídami. Jediná popsaná varianta nevylučuje další třídy. Výhrada k MD64 pro rok 1990 nadále platí.

V [#1904](https://github.com/Jasmetk0/squash-tour-beta/blob/82325457c2398796fd8cbdf65f49357d6a3ddf8d/config/reference_packages/atp_tour_1990_2026/phase_calendar_evidence/1991.json) je u všech 76 výskytů včetně Frankfurtu `points.status = open`. Počet míst v kvalifikaci nebo počet postupů nelze použít jako sazbu. [Kontrola roku 1990](../1990/points.md) ukazuje stejnou mezeru i u přepisu, který jinak nabízí číselné hodnoty za Main.

### Kontroly na konkrétních případech

- [Queen’s Club](https://github.com/Jasmetk0/squash-tour-beta/blob/d047865c1a7f0101f3d50485f5bfb00b58662f3a/docs/data/tennis_research/seasons/1991/profiles/queens_club.md). U Keila je doložena cesta třemi zápasy Q a výhra nad Samprasem v R32. Obě varianty uvádějí 4 za jeden postup. Dosazení Samprasova nasazení místo světového pořadí by v pracovní tabulce způsobilo rozdíl devíti bonusových bodů. Naproti tomu v [Estorilu](https://github.com/Jasmetk0/squash-tour-beta/blob/d047865c1a7f0101f3d50485f5bfb00b58662f3a/docs/data/tennis_research/seasons/1991/profiles/estoril.md) jsou oba finalisté ve stejném pásmu. Tam by se záměna soupeře v číselném testu neprojevila. Chybí závazné datum rozhodného žebříčku.
- [São Paulo](https://github.com/Jasmetk0/squash-tour-beta/blob/d047865c1a7f0101f3d50485f5bfb00b58662f3a/docs/data/tennis_research/seasons/1991/profiles/sao_paulo_1993.md). U přímých soupeřů v rozhodujícím kole kvalifikace lze ověřovat postup vítěze a pozdější přijetí poraženého jako LL zvlášť. V [Umagu](https://github.com/Jasmetk0/squash-tour-beta/blob/d047865c1a7f0101f3d50485f5bfb00b58662f3a/docs/data/tennis_research/seasons/1991/profiles/umag.md) by obě pracovní třídy dávaly za řádný postup šest. Sporný výsledek posledního kola Q ovšem může měnit nárok vítěze na příplatek bez změny třídy.
- [Srovnání vstupních značek](../1990-2002/entry_acceptance_audit.md) pracuje s užším vzorkem bez GS. Zahrnuje pouze losy s přepočitatelnými vstupy. Změnu počtu Q a změnu pracovní sazby je nutné sledovat odděleně.

U všech edic zůstává B otevřené. Počet zkontrolovaných čísel nevyjadřuje podíl ověřených historických pravidel.

### Lze určit základ z výsledků obou finalistů Basileje?

V [Basileji 1991](https://github.com/Jasmetk0/squash-tour-beta/blob/63830ef04b4468e40c52012d2d9abf3cb0bb23aa/docs/data/tennis_research/seasons/1991/profiles/basel.md) lze kontrolovat příplatky samostatně. Na každého poraženého soupeře použít [pásma pracovní tabulky](../1990/points.md) a pořadí uvedená v [91-S34](sources.md). Při prostém součtu bez násobitele vychází za pět výher Hlaska 57 a za čtyři výhry Johna McEnroea 31. McEnroe byl ve finále osmý nasazený, v žebříčku z 23. 9. figuruje jako 25. Záměna by zvýšila výsledek Hlaskovy kontroly o 18.

Pokud by dobový výpis ATP zahrnoval jen základ za dosažené kolo a tyto příplatky, bylo by možné od součtu vítěze odečíst 57 a od finalistova 31. Rozdíl obou celkových přídělů by převyšoval rozdíl základů o 26 bodů. Chybí samotné příděly, rozhodné datum a potvrzení pravidel včetně vlivu finále BO5. Týdenní změnu v žebříčku nelze použít jako příděl za edici. Počet úplných pracovních řad se nezvyšuje.

### Dva sporné vstupy se stejným celkovým počtem Q

[Porovnání přepisů](../1990-2002/entry_acceptance_audit.md) zachycuje opačné změny u dvou hráčů. V tabulce je základ za poslední kolo Main a samostatná možnost po přičtení jednoho postupu z Q. Bez ostatních bonusů. Neoznačená účast sama nedokládá nulový příplatek.

| Edice a hráč | Třída | Základ | Při nároku za postup |
| --- | --- | ---: | ---: |
| [Hamburk](https://github.com/Jasmetk0/squash-tour-beta/blob/63830ef04b4468e40c52012d2d9abf3cb0bb23aa/docs/data/tennis_research/seasons/1991/profiles/hamburg.md), Engel, R64 | Championship 750K/64 | 1 | 1 + 6 = 7 |
| Hamburk, Engel, R64 | Championship 1M/64 | 1 | 1 + 7 = 8 |
| [Hilversum](https://github.com/Jasmetk0/squash-tour-beta/blob/63830ef04b4468e40c52012d2d9abf3cb0bb23aa/docs/data/tennis_research/seasons/1991/profiles/belgrade_2012.md), Furlan, QF | World 150K/32 | 23 | 23 + 6 = 29 |
| Hilversum, Furlan, QF | World 250K/32 | 26 | 26 + 6 = 32 |

Pokud by pouze hráči se značkou Q získali bonus za postup, přechod od obou přepisů EN k oběma přepisům TennisTemple by připsal Engelovi 6 nebo 7 a ubral Furlanovi 6. Součet by zůstal shodný nebo se zvýšil o bod. V obou případech by se změnil výpis **obou hráčů**. Podobně v [Palermu](https://github.com/Jasmetk0/squash-tour-beta/blob/63830ef04b4468e40c52012d2d9abf3cb0bb23aa/docs/data/tennis_research/seasons/1991/profiles/palermo.md) u Diega Péreze je značka Q doložená v archivu, ale pracovní třídy se liší v sazbě za jeho postup.

## ATP World Championship
O z N tabulky S4: 60 za RR výhru, dalších 125 za výhru SF, dalších 175 za výhru F. Titul při 3/2/1 RR výhrách 480/420/360; finalista 305/245/185; bez výhry SF 180/120/60/0. Hypotéza pro rok 1991; přesné započítání do 14 N.

D: skutečná singlová finanční evidence ATP S7 (vizuálně, PDF s. 20), fond akce USD 2,250,000.

| Výsledek | RR výhry | USD |
|---|---:|---:|
| W | 2 | 1,020,000 |
| F | 2 | 395,000 |
| SF porážka | 3 | 235,000 |
| SF porážka | 2 | 175,000 |
| RR | 2 | 175,000 |
| RR | 1 | 115,000 |
| RR | 0 | 55,000 (dvakrát) |

### Kontrola odměn 12. 12. 2026

**D v rozsahu dobové zprávy.** Podle [91-S24](sources.md) uvádí UPI všechny čtyři běžné složky včetně 220 000 USD za vítězství v semifinále. [Sezonní audit](https://github.com/Jasmetk0/squash-tour-beta/blob/95a2ff2a8affc3246153e9d7121b678bb65aeb86/docs/data/tennis_research/seasons/1991/profiles/atp_finals.md) pracuje s indexovaným textem. Původní finanční předpis zůstává nedostupný.

| Složka | Sazba v USD | Počet při plném programu | Součet v USD |
| --- | ---: | ---: | ---: |
| Účast | 55 000 | 8 | 440 000 |
| Výhra ve skupině | 60 000 | 12 | 720 000 |
| Výhra v semifinále | 220 000 | 2 | 440 000 |
| Výhra ve finále | 625 000 | 1 | 625 000 |
| **Celkem** | | | **2 225 000** |

**O z kontroly všech osmi částek.** Každému vyplacenému součtu v S7 odpovídá účast a počet výher podle tabulky. Vítěz se dvěma výhrami ve skupině dostal 1 020 000 USD. Třetí výhra by zvýšila jeho částku na maximum 1 080 000 USD uvedené v S24. Celkový fond tím nelze dorovnat. Při stejných osmi účastnících a úplném programu se každá z dvanácti skupinových odměn vyplatí právě jednou bez ohledu na výsledky.

**N.** Rozdíl 25 000 USD proti deklarovaným 2 250 000 USD zůstává bez doloženého příjemce a účelu. Nezapočítávat jej automaticky jako odměnu rezervy. Body, bonusy a zahrnutí do Best 14 zůstávají samostatnými otázkami.

## Satellites
S4 popisuje tři běžné legs a Masters; u 32-draw pracovní circuit points (W/F/SF/QF/R16/R32/Q bonus/Q porážka): běžné legs 21/15/10/6/3/1/1/0.5, Masters 31/23/16/10/5/1/1/0.5. N. Samostatná převodní matice podle finanční třídy není přepsána: např. 15K+H/25K má při CP16 hodnotu 4 a při CP17 hodnotu 3; nemonotónnost vyžaduje dobový zdroj. Nepoužívat pro výpočet ATP bodů bez ověření.
