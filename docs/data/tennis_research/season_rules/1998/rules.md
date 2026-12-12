# ATP Tour 1998 — pravidla mužské dvouhry
**Stav: PROZKOUMÁNO — první průchod, normativní mezery.** D = doloženo v uvedeném rozsahu; O = odvozeno; N = neověřeno; R = rozpor. [sources.md](sources.md). Pouze reálný tenis; bez implementace a nové importní autority.

| Oblast | Zjištění | Evidence |
|---|---|---|
| 1. Hierarchie | Grand Slams, Super 9, Championship Series, World Series, World Championship, Challenger; ITF Satellites a nově Futures souběžně. | D S1/S2/S3/S4; N licence |
| 2. Ranking | Součet max. 14 výsledků za posledních 52 týdnů. Základní a bonusové body; týdně, s výjimkou uprostřed velkého dvoutýdenního podniku. | D S1/S5/S6; N okrajové případy |
| 3. Body | GS titul 750 potvrzen odborným zdrojem; další sazby, geometrie a Q viz [points.md](points.md). | D S5; N/R S7/S8 |
| 4. Bonusy a povinné výsledky | Bonusy za porážku top 200, maximum 100 za vítězství nad jedničkou na významném turnaji. Povinné GS podle S7 jsou v rozporu s dobovým popisem reformy a předchozím kontrolním případem. | D S1/S5/S6; R S7/S8, viz 1997/ranking_case.md |
| 5. Platnost | Rolling 52 týdnů, ATP týdenní publikace a výjimka během dvoutýdenních akcí. Year-end po Championships dle ITF (91-S6); přesný snapshot a expirace Futures N. | D S5; N S7 |
| 6. Finals/Race | Hannover 24.–29. 11., osm míst, dvě skupiny, SF a F. Dvě náhrady v RR. Postup náhradníka byl možný a jeho výhry bodované. Dvě výhry ze dvou zde nestačily proti dvěma ze tří. Kalendářní Best 14 doloženo 1997, přesné znění pro 1998 N. | D S9–S13. N uzávěrka a celý předpis pro shody a skreče. [Profil a dobové prameny](https://github.com/Jasmetk0/squash-tour-beta/blob/28821cde89819e263c948fe8877a85730a599dd4/docs/data/tennis_research/seasons/1998/profiles/atp_finals.md) · [Srovnání ročníků](../1990-2002/finals_qualification_audit.md) |
| 7. Entry | Wimbledon používá počítačové pořadí při rozdělení přímých přijetí a kvalifikace; konkrétní uzávěrky a priority N. | D S14 indexovaný dobový popis; N detaily |
| 8. Vstupy | WC/Q/LL v archivním Wimbledon lose; DA/SE/PR normativní lhůty a kvóty N. | D S15 skutečný los |
| 9. Losování | Wimbledon nadále diskreční nasazení zohledňující trávu a dřívější Wimbledon výsledky; 16 seedů. Prohra po BYE podle obou sekundárních zdrojů jen 1 bod; originál N. | D S15/S16; N S7/S8 |
| 10. Struktura | Wimbledon MD128, Finals 8 slotů/10 skutečných účastníků; kandidátní geometrie 32/64/128 nejsou vyčerpávající. Q kapacity N. | D S9/S15, N S7 |
| 11. Formát | Hannover RR/SF BO3, F BO5 (pětisetové); Wimbledon main BO5, advantage final set (např. SF 15:13). | D S9/S10/S15; ne univerzální norma |
| 12. Program | Hannover RR 24.–27.11. O, SF 28.11. a F 29.11. D; termín širšího okna v archivech odlišný od dnů zápasů. | D S9/S10/S13, O RR |
| 13. Povinnost a sankce | S8 uvádí pozdní withdrawal v pátek po 12:00 US Eastern, snížení Best N na 52 týdnů, lékařskou výjimku. S7 uvádí započítanou nulu, která může být aritmeticky ekvivalentní, pokud zabere jeden slot; právní detaily N. | N/R S7/S8 |
| 14. Finance | Finanční třídy ovlivňují body; u nižších úrovní hospitality zvyšuje bodovou váhu. Finals rozpor 3.3M ATP guide vs 3.5M ITF/dobový tisk, individuální odměny celkem 3.38M. | D S5/S9/S10/S12/S17; R výklad fondu |
| 15. Licence | Příprava nové struktury pro 2000, oznámení 1.7.1998. Skutečné licenční podmínky, přesuny a attendance sankce 1998 N. | D S6 oznámení, N detail |
| 16. GS | Vlastní předpisy, Wimbledon diskreční seeding; GS jednotná rankingová váha dle dohody 1995/96; úplné předpisy jednotlivých GS N. | D S1/S5/S15/S16 |
| 17. Způsobilost | Minimální věk, členství, doping a zdravotní podmínky N; lékařská výjimka u pozdního withdrawal pouze sekundární S8. | N |
| 18. Změny | [changes.md](changes.md) a [reform_2000_boundary.md](reform_2000_boundary.md). | D/N/R |
| 19. Výjimky | Grand Slam Cup Mnichov podzim 1998 bez ATP rankingových bodů; probíhají jednání o začlenění. ITF Futures nová soutěž, Satellite nezrušeny. | D S3/S4/S18/S19; N úplná norma |
| 20. Simulační potřeby | Oddělit ranking, kvalifikační pořadí, čas publikace, zápasový bonus, finanční třídu/hospitality, druh okruhu, počet započitatelných výsledků a náhradnické sloty. | O |

## Ranking: evidence a neuzavřené výjimky
D S5 popisuje sezonu 1998 na základě týdenních ATP dat a rozlišuje body za postup a za kvalitu soupeře. S6 dobový Reuters v červenci 1998 potvrzuje rolling Best14 a budoucí povinných 13 + 5 výsledků až 2000. S20 dobový SCMP z 20.3.1998 potvrzuje minimálně 1 bod za účast v prvním kole vyjmenovaných turnajů a bonusy, celý článek nedostupný. O: běžná agregace = seřadit body jednotlivých platných turnajů včetně bonusů, vzít nejvýše 14 a sečíst. N: minimální počet výsledků pro zařazení, přesný den expiry, shoda pořadí, sankční nuly, povinné GS, extra Finals výsledek, WO a retirement, Q bonusy a referenční ranking. S7 uvádí pondělní publikaci kromě mezilehlého pondělí dvoutýdenních akcí a pozdější připsání Futures; S5 nezávisle podporuje týdenní/čtrnáctidenní publikaci, nikoli výjimky Futures.

R: S7 požaduje čtyři GS při původní DA, S8 popisuje prostý Best14, S6 budoucí povinné GS a Super 9. Přidat protipříklad z [1997/ranking_case.md](../1997/ranking_case.md), nikoliv definitivní právní verdikt. S7 a S8 se liší v hodnotě GS QR1 (0 vs 1), v kvalifikačních bonusech a formulaci sankce. Rozlišit pravidlo započtené nuly a snížení limitu; mohou dávat stejný součet, ale liší se evidencí, tie-breakem a interakcí s povinnými výsledky. Detail [points.md](points.md).

## Finals náhradníci
D S11: před turnajem se náhradník dostal na soupisku po dvou předturnajových odstoupeních. S12/S13: při dvou RR výhrách neměl garantované SF; potřeboval výhru druhého náhradníka nad Corretjou. Ta nenastala. Jeho výsledky se započítávaly do ATP rankingu (S12). Nelze přenést moderní RR tie-break na 1998. Deset osob ≠ deset nominálních míst. N: úplný rozhodovací algoritmus a pravidlo finančních náhrad.

## Analytické důsledky
O: Futures jednotýdenní výsledek a Satellite čtyřtýdenní circuit potřebují oddělené účetnictví. Prize money, total commitment a hospitality nesmějí být sloučeny; rozpor fondů není důkaz konkrétní složky. Externí Grand Slam Cup, Challenger a ITF nižší okruhy jsou mimo aktuálně rozhodnutý ATP Earth scope (Master §4.12); evidence pouze pro budoucí analýzu, žádný import.
