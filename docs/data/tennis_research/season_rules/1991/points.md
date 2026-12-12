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

## Basilej 1991 a přepočet obou sezon po doplnění poslední srovnávací řady

**Stav 12. 12. 2026.** [Basilej 1991](https://github.com/Jasmetk0/squash-tour-beta/blob/df101bc06420dc9fdd8c1b9b0bfa10c8b093a75f/docs/data/tennis_research/seasons/1991/profiles/basel.md) umožňuje porovnat poslední chybějící profil s konkrétní řadou. Rozhodující je shoda bodových základů z rekonstrukcí, nikoli výše fondu. Oficiální sazba za žádné kolo ani finanční strop World tím nejsou ověřeny.

### Proč součet finalisty nerozhodne

1. Pro 32 míst porovnat pět řádků World a sedm Championship z [pracovní tabulky](../1990/points.md) s šesti položkami Main v `View!D27:I27` [91-S48](sources.md). Použít přesnou rovnost bez zaokrouhlení. Řádek World 625K se liší pouze u finalisty. Ostatních jedenáct řádků se shoduje jen v základní sazbě R32.
2. U vítěze vycházejí po odečtení pěti příplatků z [91-S34](sources.md) stejné body jako v pracovní řadě. U finalisty číst dvojice pořadí a bonusu na listu Basel, sloupce C a D od semifinále zpět k R32. Jediný rozdíl je v D5 u soupeře z pásma 151–200. Buňka obsahuje přímo zadanou hodnotu. Výsledek v D7 je rozdíl mezi B2 a součtem D2 až D6. Kontrola nepoukazuje na chybu odečítání.
3. Proti původnímu výpočtu snížit jen D5 o bod podle pracovního pásma. Základ F vzroste o bod. Protože `112 + 32 = 113 + 31`, je absolutní součet při obou rozkladech stejný. Rozhodne až nezávislý údaj o základu F nebo bonusu za konkrétní zápas. Body za postup z Q se tímto výpočtem vůbec nekontrolují.

**Druhý test stejného pásma.** Podle pavouku TennisTemple v 91-S34 porazil Bruguera v prvním kole kvalifikanta a v dalším kole prohrál. Soupeř z R32 podle pořadí v Tennis.esp.br spadá do téhož pásma jako Guardiola. Na rozdíl od finalisty má v Main jedinou výhru. Pokud by samostatně doložený základ za R16 činil 19 a přičítal se jen příplatek za tuto výhru, vycházelo by 20 nebo 21. Hledat rozpis za utkání proti Engelovi. U obou poražených je značka Q, takže ani shoda obou příplatků sama neodliší obecné pravidlo pro pásmo od případné zvláštní úpravy pro kvalifikanty.

### Co přesně pokrývá 157 pracovních profilů

Přepočet z [roku 1990](https://github.com/Jasmetk0/squash-tour-beta/tree/13fb2bca94455ef5047e3c5b7643df0bb2671a58/docs/data/tennis_research/seasons/1990/profiles) a [roku 1991](https://github.com/Jasmetk0/squash-tour-beta/tree/df101bc06420dc9fdd8c1b9b0bfa10c8b093a75f/docs/data/tennis_research/seasons/1991/profiles) zachovává postup popsaný níže v oddílu „Který údaj rozliší bodové varianty 1990 a 1991“. Jedna varianta zahrnuje Main od vítěze po první kolo a jednu hodnotu za postup z Q. Nepokrývá Q porážky, násobitele ani výjimky pro LL. Samostatný sporný údaj F není druhou úplnou variantou s doloženým příplatkem za postup.

| Sezona | Edice bez Finals | Jedna řada | Dvě | Tři | Řad celkem | Počet hodnot |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1990 | 78 | 46 | 32 | 0 | 110 | 821 |
| 1991 | 79 | 34 | 43 | 2 | 126 | 946 |
| Obě | 157 | 80 | 75 | 2 | 236 | 1 767 |

Pro rok 1991 vychází 73 řad MD32, 42 MD64 a 11 MD128. Kontrolní součet je `73 × 7 + 42 × 8 + 11 × 9 = 946`. Oproti minulému přepočtu přibyla jediná podmíněná řada MD32 se sedmi položkami. Z 77 edic s více řadami se příplatek za postup z Q mezi variantami nemění u 25, mění se u 52 a rozliší všechny možnosti jen u 50. Základ za QF nadále rozliší všechny zde zaznamenané úplné řady u 77 ze 77. Otevřený rozdíl pouze v základu F v Basileji pomocí QF rozlišit nelze.

**Rozsah.** Počet variant měří úplnost srovnání. Oblast B zůstává otevřená u všech 159 edic včetně obou Finals. Následující tři kontroly uvádějí dřívější počty k jednotlivým revizím.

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

**Přepočet před kontrolou BAS91-B.** V [roce 1990](https://github.com/Jasmetk0/squash-tour-beta/tree/438d94128f08c4eb80ff6f0eed7b016c6a3bf4a7/docs/data/tennis_research/seasons/1990/profiles) je popsána nejméně jedna pracovní řada pro 78 z 78 vyřazovacích edic, v [roce 1991](https://github.com/Jasmetk0/squash-tour-beta/tree/d047865c1a7f0101f3d50485f5bfb00b58662f3a/docs/data/tennis_research/seasons/1991/profiles) pro 78 ze 79. Celkem **156 ze 157** včetně GS, bez obou Finals. Proti původním 153 edicím přibylo [Cincinnati](https://github.com/Jasmetk0/squash-tour-beta/blob/d047865c1a7f0101f3d50485f5bfb00b58662f3a/docs/data/tennis_research/seasons/1991/profiles/cincinnati.md) se dvěma variantami Championship MD64 (1M a 1.25M), poté dvě edice World MD32. V tehdejším průřezu roku 1991 bylo 72 řad MD32, 42 MD64 a 11 MD128.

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

### Pět sporných vstupů a příděl za postup, 12. 12. 2026

[Kontrola vstupních značek](../1990-2002/entry_acceptance_audit.md) dává 32 různých kombinací čtení pěti edic. Pro výpočet měnit pouze příplatek za řádný postup z Q. Základ Main a ostatní turnaje ponechat beze změny. Sazbu pro náhradníka ani příplatek za výhry v kvalifikaci tím neověřujeme.

| Přechod od výchozího čtení k alternativě | Změna počtu Q | Změna bodů za postup v pracovním modelu |
|---|---:|---:|
| [Rotterdam](https://github.com/Jasmetk0/squash-tour-beta/blob/c0ecd22e7260d603274b0667fd4b023b643bdf7b/docs/data/tennis_research/seasons/1991/profiles/rotterdam.md), vypustit obě sporné značky | −2 | −16 |
| [Newport](https://github.com/Jasmetk0/squash-tour-beta/blob/c0ecd22e7260d603274b0667fd4b023b643bdf7b/docs/data/tennis_research/seasons/1991/profiles/newport.md), použít hlavičku | −2 | −12 |
| [Umag](https://github.com/Jasmetk0/squash-tour-beta/blob/c0ecd22e7260d603274b0667fd4b023b643bdf7b/docs/data/tennis_research/seasons/1991/profiles/umag.md), přesunout jednoho hráče do LL | −1 | −6 |
| [Hamburk](https://github.com/Jasmetk0/squash-tour-beta/blob/c0ecd22e7260d603274b0667fd4b023b643bdf7b/docs/data/tennis_research/seasons/1991/profiles/hamburg.md), přidat Engela | +1 | +6 nebo +7 |
| [Hilversum](https://github.com/Jasmetk0/squash-tour-beta/blob/c0ecd22e7260d603274b0667fd4b023b643bdf7b/docs/data/tennis_research/seasons/1991/profiles/belgrade_2012.md), vynechat Furlana | −1 | −6 |

Každý řádek použít buď jednou, nebo vůbec. Změny sčítat proti 347 značkám v 71 edicích, v každém výpočtu držet jednu a tutéž třídu Hamburku. Například při 346 značkách existuje pět kombinací. S Hamburkem +6 jsou možné rozdíly −10 nebo −6, s Hamburkem +7 vycházejí −9, −6 nebo −5. Ztráta jedné značky v součtu tedy sama neříká, kterým hráčům se změnil příděl ani o kolik. Jde o body před výběrem výsledků do žebříčku. Výpočet nepředjímá skutečný příděl.

**Dva další odlišné případy.** Ve [Stockholmu](https://github.com/Jasmetk0/squash-tour-beta/blob/c0ecd22e7260d603274b0667fd4b023b643bdf7b/docs/data/tennis_research/seasons/1991/profiles/stockholm.md) už Engelův postup podporuje dobová zpráva. Značka z této události neřeší jeho případ v Hamburku. V [Queen’s Clubu](https://github.com/Jasmetk0/squash-tour-beta/blob/c0ecd22e7260d603274b0667fd4b023b643bdf7b/docs/data/tennis_research/seasons/1991/profiles/queens_club.md) má Keil dvě vyhraná utkání v Main před porážkou v R16. K jejich případným bonusům přičítat postup z Q jen jednou. Sporný počet setů proti Baurovi počet postupů nemění.

## Který údaj rozliší bodové varianty 1990 a 1991

**Kontrola 12. 12. 2026 před doplněním Basileje.** Pro ověření sporné třídy hledat především **samostatný bodový základ poraženého čtvrtfinalisty**. Mezi variantami téže edice je různý ve všech 77 případech. V přepisu sezony 1990 se navíc tato položka shoduje s pracovním výběrem podle vítěze ve všech 74 vyřazovacích turnajích ATP. U osmifinále se oba přepisy rozcházejí v 15 případech. Výběr podkladu pro archivní kontrolu sám o sobě nepotvrzuje dobový předpis.

### Jak přepočet zopakovat

1. Vzít [profily 1990](https://github.com/Jasmetk0/squash-tour-beta/tree/19d23395561b1760b73a0811fc5ee7a8deab2a77/docs/data/tennis_research/seasons/1990/profiles) a [profily 1991](https://github.com/Jasmetk0/squash-tour-beta/tree/daedd75491e590ec2c4b2e7318e9dd10d57cd26f/docs/data/tennis_research/seasons/1991/profiles). Vynechat obě Finals. V 157 profilech přečíst oddíl B, u dvou nejstarších zápisů oddíl 4. Zachovat vazbu na rok a stabilní ID. Jeden sloupec s hodnotami nebo jedna řada od W po postup z Q je jedna varianta. Příklady z roku 1992 včetně 225K v Sydney 1991 vyloučit. Kontrolní součet je 235 řad a 1 760 hodnot. Basilej 1991 zůstává bez úplné řady.
2. Vybrat 75 edic se dvěma a dvě se třemi variantami. Pro každou edici a položku zvlášť porovnat počet různých hodnot s počtem variant. Shoda obou počtů znamená, že daná položka stačí k rozlišení **všech uvedených** variant této edice. Stačí-li k vyloučení jedné ze tří, do součtu ji nezahrnout.
3. Pro první a druhé kolo číst od konce. Poslední položka je postup z Q, předposlední je vyřazení v prvním kole Main, třetí od konce vyřazení ve druhém. Při kapacitě 32, 64 a 128 to pro druhé kolo znamená R16, R32 a R64. R16 je vždy pátá a QF čtvrtá položka od W včetně. V každé edici mají všechny její řady stejnou délku.

| Rok | Edice s více variantami | Postup z Q | První kolo | Druhé kolo | R16 | QF |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1990 | 32 | 25 | 0 | 32 | 32 | 32 |
| 1991 | 45 | 25 | 0 | 44 | 45 | 45 |
| Oba roky | 77 | 50 | 0 | 76 | 77 | 77 |

**Proč se liší počty 52 a 50.** Sazba Q se u 52 edic alespoň jednou změní. U [Paříže 1991](https://github.com/Jasmetk0/squash-tour-beta/blob/daedd75491e590ec2c4b2e7318e9dd10d57cd26f/docs/data/tennis_research/seasons/1991/profiles/paris_masters.md) a [US Open 1991](https://github.com/Jasmetk0/squash-tour-beta/blob/daedd75491e590ec2c4b2e7318e9dd10d57cd26f/docs/data/tennis_research/seasons/1991/profiles/grand_slam_us_open.md) dávají vždy dvě ze tří možností shodný příplatek. Na US Open se tytéž dvě možnosti shodují i v R64. Rozliší je až R32. V Paříži už stačí R32 jako druhé kolo. Ve všech 235 řadách má porážka v prvním kole před příplatky stejnou hodnotu.

### Kontrola proti druhému přepisu

V [#1891](https://github.com/Jasmetk0/squash-tour-beta/blob/e9a90f3ed344ee3321c181ab42a29214c957f14d/config/reference_packages/atp_tour_1990_2026/historical_evidence/1990_batch_01.json) podle `series_id` spojit 74 vyřazovacích turnajů ATP 1990 s příslušnými profily. Pod `historical_evidence.edition_specific_base_points_crosscheck.base_main_points` nejprve vybrat řadu podle `champion`. Poté nezávisle na tomto výběru vyhledat všechny řady odpovídající samotné hodnotě `quarterfinal`. Stejně postupovat pro `round_of_16`. Počítat pouze přesnou rovnost bez zaokrouhlování.

| Porovnání s řadou zvolenou podle W | QF | R16 |
| --- | ---: | ---: |
| Jediná shodná řada, stejná jako podle W | 74 | 59 |
| Žádná shoda | 0 | 15 |
| Výběr jiné řady nebo více shod | 0 | 0 |

Pouze u 29 ze 74 turnajů bylo možné mezi více řadami skutečně volit. U zbývajících 45 jde jen o kontrolu jediné dostupné řady. Z uvedených 29 vede kontrola podle druhého kola ve 28 případech ke stejnému výběru. Výjimkou je [Stuttgart Indoor v únoru 1990](https://github.com/Jasmetk0/squash-tour-beta/blob/19d23395561b1760b73a0811fc5ee7a8deab2a77/docs/data/tennis_research/seasons/1990/profiles/stuttgart_indoor_feb_1995.md). V [řádku 18](https://github.com/Jasmetk0/squash-tour-beta/blob/e9a90f3ed344ee3321c181ab42a29214c957f14d/config/reference_packages/atp_tour_1990_2026/historical_evidence/1990_batch_01.json#L2864) je pro R16 30, v obou možnostech profilu 26 a 29. Vybrat bližší číslo by skrylo rozpor. Výše uvedené výsledky jsou kontrolou dvou přepisů. K jejich společným zdrojům a dalším rozdílům viz [kontrola roku 1990](../1990/points.md).

### Kdy výpis druhého kola nestačí

Ve [23 edicích s 56 účastníky](../1990-2002/entry_acceptance_audit.md#volné-první-kolo-a-skutečný-nástup-hráče-12-12-2026) má každý pavouk osm BYE. V roce 1990 je pro 12 edic 19 pracovních řad a v roce 1991 pro 11 edic 22 řad. U všech 18 edic s dvojicí variant se liší základ R32. U tří z nich, Barcelony, Washingtonu a Queen’s Clubu 1991, je přitom příplatek za postup z Q v obou variantách shodný.

[Pracovní pravidlo č. 9](rules.md) předpokládá při prohře v prvním hraném zápase po BYE pouze body prvního kola. Pokud platilo, výpis takového hráče ověří zacházení s BYE, ale nerozliší zde třídu. Zdroj pro rok 1990 je zvlášť v [#1891](https://github.com/Jasmetk0/squash-tour-beta/blob/e9a90f3ed344ee3321c181ab42a29214c957f14d/config/reference_packages/atp_tour_1990_2026/historical_evidence/1990_batch_01.json) v položce `historical_points_evidence.bye_loss_rule_secondary`. Původní znění a rozsah použití v obou letech chybějí.

- **[Barcelona 1990](https://github.com/Jasmetk0/squash-tour-beta/blob/19d23395561b1760b73a0811fc5ee7a8deab2a77/docs/data/tennis_research/seasons/1990/profiles/barcelona.md).** Zkontrolovat nasazenou osmičku na pozici 49. [La Vanguardia z 11. 4.](https://archivo.rctb1899.es/sites/default/files/press-document/document/1990_la_vanguardia_114.pdf#page=1) uvádí porážku v článku o úterním programu. Ve [čtvrtečním pavouku z 12. 4., s. 22](https://archivo.rctb1899.es/sites/default/files/press-document/document/1990_la_vanguardia_124.pdf#page=1) sledovat místa 49–52 do sloupce R16. Automatický přepis pozdější tabulky může posunout jméno do nesprávného sloupce. Při uplatnění výjimky by byl rozdíl mezi základem R32 a prvního kola 11 bodů. Srovnání ověřuje výjimku, protože v profilu je jediná řada.
- **[Barcelona 1991](https://github.com/Jasmetk0/squash-tour-beta/blob/daedd75491e590ec2c4b2e7318e9dd10d57cd26f/docs/data/tennis_research/seasons/1991/profiles/barcelona.md).** Porážku šestého nasazeného při prvním startu potvrzuje [El País z 10. 4.](https://elpais.com/diario/1991/04/10/deportes/671234402_850215.html). V [pavouku pořadatele](https://archivo.rctb1899.es/sites/default/files/draws/document/1991_individual.pdf#page=1) porovnat osmou dvojici R32 s dvojicemi 14 a 15, číslováno odshora od jedné. Poraženému z osmé dvojice by po BYE vyšel v obou řadách základ 1. Poražení ze čtrnácté a patnácté dvojice již vyhráli v R64. Jejich základ R32 by byl 12 nebo 13.
- **[Queen’s Club 1991](https://github.com/Jasmetk0/squash-tour-beta/blob/daedd75491e590ec2c4b2e7318e9dd10d57cd26f/docs/data/tennis_research/seasons/1991/profiles/queens_club.md).** Porážka třetího nasazeného po BYE a předchozí kvalifikace jeho soupeře se vztahují ke dvěma různým hráčům. Prvnímu by po uplatnění výjimky vyšel základ 1. Příplatek za postup soupeře je v obou variantách 4. Pro rozlišení hledat základ 8 nebo 9 u poraženého v R32, který předtím vyhrál v R64.

**Podmínky ověření.** Hledat rozpis jedné konkrétní edice, odděleně základ za dosažené kolo, body za kvalifikaci, bonusy za jednotlivé soupeře a důvod výjimky. Při kontrole běžného základu vybrat odehranou dvojici bez WO a bez zvláštní náhrady. Samotný týdenní rozdíl žebříčku ani celkový příděl s bonusy nestačí. Ani přesná shoda neprokazuje, že mimo soubor pracovních řad neexistovala další možnost.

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
