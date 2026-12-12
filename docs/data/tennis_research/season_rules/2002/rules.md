# ATP Tour 2002 — pravidla mužské dvouhry
**Stav: PROZKOUMÁNO — první průchod, normativní mezery.** D = doloženo v uvedeném rozsahu, O = odvozeno, N = neověřeno, R = rozpor. [sources.md](sources.md). Pouze skutečný tenis, bez implementace nebo importní autority.

| Oblast | Zjištění | Evidence |
|---|---|---|
| 1. Hierarchie | Grand Slams, Tennis Masters Series (9), International Series Gold, International Series, Tennis Masters Cup; Challenger, Futures, Satellite. | D S1/S2 pro horní okruh, N licence a nižší normy S3 |
| 2. Ranking | Dvě pořadí: kalendářní Champions Race a 52týdenní Entry System; 4 GS + 9 TMS + 5 ostatních pro způsobilé. | D S1/S4; N úplné výjimky S3 |
| 3. Body | Race sazby dobově potvrzené S1; Entry sekundární rekonstrukce S3. TMC list uvádí pro vítěze neslučitelných 90 místo vypočtených 130 Race bodů; viz [ranking_case.md](ranking_case.md). | D/R S1/S5–S7, N Entry |
| 4. Bonusy a povinné výsledky | Bez bonusu za poraženého soupeře; Q bonus jiný mechanismus. Povinné sloty pro způsobilé, přesná pravidla přijetí/nul N. | D S4, N S3 |
| 5. Platnost | Race od nuly, Entry rolling 52 týdnů. Přesná expiry TMC, publish day a lower circuit delay N. | D S4/S8, N S3 |
| 6. Finals/Race | Shanghai 12.–17.11. skutečné zápasy, 8 nominálních slotů, 9 hráčů; top7 Race a GS vítěz mimo top8 ale v top20. Costa před TMC #11, Henman #8 vyřazen; Johansson náhradník. | D S5/S6/S9/S10; N přesná hranice a RR tie-break |
| 7. Entry | Entry Ranking podklad přijetí a seedingu; Wimbledon reference 17.6. pro seed není entry deadline. | D S8/S11; N deadline/cutoff |
| 8. Vstupy | WC/Q/LL v archivním Wimbledon lose. DA/SE/PR podmínky, kvóty, lhůty N. | D S12 konkrétní los |
| 9. Losování | GS 32 seedů; Wimbledon nový dvouletý povrchový vzorec, odstoupení seedu 5 vedlo k posunu 6–32 a novému #32. | D S11/S12/S13, viz [seeding.md](seeding.md) |
| 10. Struktura | Wimbledon MD128, TMC 8 slotů; tabulkové MD32/64/128 nejsou seznam skutečných nominálních losů. Q kapacity N. | D S5/S12; N S3 |
| 11. Formát | Shanghai RR/SF BO3, F BO5 (pět setů). Wimbledon main BO5, pátá sada s výhodou (např. 6:8, 11:9); Paris TMS F BO5 doloženo výsledkem ve třech setech a retrospektivou. | D S5/S12/S10; ne univerzální norma |
| 12. Program | Shanghai 11. 11. slavnostní zahájení. Plán RR 12.–15. 11. po třech zápasech denně, SF 16. 11., F 17. 11. [S20]. Průběh odpovídá plánu. Deblový šampionát se nekonal. | D S5/S7/S14 |
| 13. Povinnost a sankce | S3 kandidátní mechanismus mandatory slotů a nul při withdrawal; úplné lékařské výjimky, pokuty, případné další povinnosti N. | D obecný režim S4; N S3 |
| 14. Finance | Dobové total commitment kategorie S1; Shanghai fond 3.7M, devět doložených odměn 3.63M. | D S1/S5/S7/S20 včetně sazeb za vítězství, O součet, N podmínky částečné účasti |
| 15. Licence | Hostitel TMC Shanghai, další licenční pravidla, relocation, televizní a attendance normy N. | D S5/S7; N obecná norma |
| 16. GS | Vlastní předpisy, společná 32-seed dohoda, Wimbledon odlišné pořadí seedů. | D S11–S13, 01-S9; N úplná norma |
| 17. Způsobilost | Minimální věk, členství, doping, zdravotní podmínky, PR N. | N |
| 18. Změny | [changes.md](changes.md) a [seeding.md](seeding.md). | D/N/R |
| 19. Výjimky | Deblový šampionát 2002 zrušen, návrat 2003 Houston; náhradní challenge za 2001 bez ATP bodů viz 01-S16. World Team Cup bodový status N. | D S14/S15; N World Team Cup |
| 20. Simulační potřeby | Oddělit časová okna, nominální slot od osoby, seed score od ranku, kvalifikační výjimky, přírůstky a originální rozpor v bodovém listu. | O |

## Ranking a výjimky
D S1 dobový newsletter ATP (11.2. a 18.3.) reprodukuje Race tabulku a leaderboard, top7 a kvalifikační výjimku. S3 sekundární kandidátní Entry algoritmus 2000–08: původní DA či pozdější přijetí do MD, nuly, doplnění do 18, TMC jako 19. výsledek, publikace a expiry; viz [2000/ranking_algorithm.md](../2000/ranking_algorithm.md). N: skutečné znění pro 2002, minimální počet výsledků, tie-break, PR, zranění, WO, retirement, Q a všechny lower circuit výjimky. S1 uvádí plánovaný cutoff 5.11., S10 retrospektivně 4.11.; dobová publikace S6 z 5.11. a český S9 z 4.11. shodně vykazují pořadí po Paris. Neztotožnit datum publikace a nominace bez normy. S10 popisuje prioritu výše postaveného GS vítěze, kterou podporuje konkrétní případ Costa/Johansson S9, plný algoritmus při více vítězích N.

## Analytické důsledky
O: datum pravidla může být vnitrosezonní; 2002 povrchový vzorec se liší od 2001. Odstoupení může změnit všechna následující čísla před dokončením losu; přesný cutoff není z tohoto případu doložen. Zachovat konfliktní originální zdrojovou hodnotu 90 v TMC i nezávislou rekonstrukci 130; neopravovat primární pramen bez záznamu. Entry a Race mají vlastní tabulky, nižší okruhy pouze analytický kontext podle Master §4.12. Žádný převod na squash.
