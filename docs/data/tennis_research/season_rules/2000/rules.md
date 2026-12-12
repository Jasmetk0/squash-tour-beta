# ATP Tour 2000 — pravidla mužské dvouhry
**Stav: PROZKOUMÁNO — první průchod, normativní mezery.** D = doloženo v uvedeném rozsahu, O = odvozeno, N = neověřeno, R = rozpor. [sources.md](sources.md). Pouze reálný tenis; žádná implementace ani importní autorita.

| Oblast | Zjištění | Evidence |
|---|---|---|
| 1. Hierarchie | Grand Slams, Tennis Masters Series (9), International Series Gold, International Series, Tennis Masters Cup; Challenger, Futures, Satellite. | D S1–S5; N úplná licenční norma |
| 2. Ranking | Dva souběžné systémy: Race od nuly a rolling Entry Ranking. Modified Best18; Finals nad limit podle kandidátní normy. | D S1–S6; N detaily S7/S8 |
| 3. Body | Nové kategorické sazby, GS W 200 Race / 1000 Entry, TMS 100/500; viz [points.md](points.md). | D Race S5/S9, N Entry S7/S8 |
| 4. Bonusy a povinné výsledky | Konec bonusu za porážku soupeře; 4 GS + 9 TMS pro způsobilé hráče, dalších 5 výsledků. Q bonus je odlišný od zrušeného bonusu za soupeře. | D S1/S2/S9, N podmínky S7 |
| 5. Platnost | Race kalendářní rok, Entry 52 týdnů. Převod starých bodů na 80 % podle S7, nikoli primárně ověřen. | D S1/S2/S6; N S7/S8 |
| 6. Finals/Race | Lisabon 28.11.–3.12., 8 slotů, dvě skupiny, SF/F. Top 7 Race k 27.11., GS výjimka oznámena 8. 9. V listopadu byli všichni čtyři různí vítězové v první osmičce [S22,S23]. Postup při více vítězích mimo ni a případný limit Top 20 zůstávají N. | D S5/S10/S11/S12; N výjimky |
| 7. Entry | Rolling Entry je určující pro přijetí a nasazení; Race není jejich univerzální náhradou. Uzávěrky, cutoff a seznam priorit N. | D S2/S6, N detail |
| 8. Vstupy | WC/Q/LL v archivním Wimbledon lose; DA/SE/PR normativní kvóty, lhůty a výjimky N. | D S13, N detail |
| 9. Losování | Wimbledon MD128, 16 seedů. Kandidátní BYE bodová výjimka: při první hrané prohře body prvního kola. | D S13; N S7/S8, D Race příklad pravidla S5 |
| 10. Struktura | Wimbledon 128, Lisabon 8. TMS skutečné losy 48/64/96; tabulkové MD64/128 nejsou nominální počty účastníků. Q kapacity pro jednotlivé podniky N. | D S11/S13; N S7/S8 obecně |
| 11. Formát | Lisabon RR/SF BO3, F BO5 (3 sety). Wimbledon BO5, pátá sada s výhodou (např. 20:18). | D S11/S12/S13, ne obecná norma |
| 12. Program | Lisabon RR 28.11.–1.12. (3 zápasy denně), SF 2.12., F 3.12. Guide širší okno od 27.11.; deblový šampionát Bangalore 13.–17.12. sekundárně. | D S11/S12/S14; N nominální plán |
| 13. Povinnost a sankce | Povinné výsledky a nula při neúčasti způsobilého hráče. S7 původní DA nebo pozdější přijetí do MD včetně Q/LL/SE/WC, jinak další volný slot; úplný prováděcí text N. | D S1/S2/S9; N S7 |
| 14. Finance | TMS $2.95M total commitment, Miami $3.2M dle dobového přehledu; nižší finanční třídy a H. Lisabon fond $3.7M; účastnická odměna 90K přímo v dobovém dokumentu. | D S5/S11/S12; N úplná distribuce |
| 15. Licence | Nové společné řízení Tennis Masters Cupu; rotace hostitelů, oznámení Sydney 2001 místo São Paula. Ostatní licence a sankce N. | D S3/S10; N detail |
| 16. GS | Vlastní předpisy, jednotná bodová kategorie, Wimbledon skutečný 16-seed los; nominální předpisy všech čtyř GS N. | D S5/S13; N S7/S8 |
| 17. Způsobilost | Minimální věk, členství, antidoping, PR a lékařské výjimky N. Neaplikovat dnešní pravidla. | N |
| 18. Změny | [changes.md](changes.md) a [ranking_algorithm.md](ranking_algorithm.md). | D/N/R |
| 19. Výjimky | OH Sydney 19.–28.9. bodovaná soutěž podle dobového Race přehledu (80 za zlato); mužský Grand Slam Cup sloučen do TMC. Davis Cup bez bodů dle dobového média. World Team Cup bodový status N. | D S3/S5/S15/S16; N některé výjimky |
| 20. Simulační potřeby | Oddělit oba žebříčky, eligibility povinných slotů, převod starých hodnot, expiraci, odlišnou tabulkovou a nominální geometrii, Q a pravidlo 19. výsledku. | O |

## Rozhraní pravidel a důkazů
D: Reuters 10.1.2000 popisuje praktické použití 18 výsledků a povinnost pro způsobilé hráče, ATP retrospektiva potvrzuje změnu. Dobový listopadový přehled Race je zachován jako indexovaný text, nikoliv plně dostupný originální PDF. S7/S8 jsou sekundární rekonstrukce a zahrnují více ročníků; explicitní pozdější sazby nepřenášet na 2000. Nižší soutěže mají v Entry nenulové body; jejich absence v tabulce Race a rozpis Best Five Others podporují vyloučení z Race (O), úplná dobová norma N. N: minimální počet výsledků pro zařazení, přesné rozhodnutí tie-break, rankingové datum pro přijetí, zvláštní pravidla zranění, WO/retirement a deadline.

## Analytické důsledky
O: jeden sportovní výsledek má dvě oddělené bodové projekce; nelze globálně násobit libovolné Race body pěti (Q eliminace a nižší soutěže). Starý výsledek z 1999 může mít jinou kreditovanou hodnotu při přechodu, aniž se přepíše historické skóre. Olympic points nejsou důvod rozšířit již rozhodnutý ATP Earth scope (Master §4.12); evidence pouze analytická. Bez převodu na squash.
