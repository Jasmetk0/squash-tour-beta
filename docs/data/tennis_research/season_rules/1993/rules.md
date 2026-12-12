# ATP Tour 1993 — pravidla mužské dvouhry
**Stav: PROZKOUMÁNO — první průchod, normativní mezery.** D = doloženo v uvedeném rozsahu, O = odvozeno, N = neověřeno, R = rozpor. Prameny [sources.md](sources.md); žádný převod na squash.

| Oblast | Zjištění | Evidence |
|---|---|---|
| 1. Hierarchie | IBM ATP Tour: Championship Series Single Week, Championship Series, World Series, samostatné GS a World Championship, Challenger a Satellite. | D režim S1/S2, N přesná dobová licenční norma |
| 2. Ranking | Best 14 za klouzavých 52 týdnů; součet bodů. Dobový hráčský popis potvrzuje význam 14. výsledku. | D S1/S3/S4 |
| 3. Body | Závislost na finanční velikosti turnaje, kategorii a dosaženém kole. Nová World/Challenger pásma; viz [points.md](points.md). | D princip S3, N sazby S5 |
| 4. Bonusy a povinné výsledky | Bonusové body podle poraženého soupeře; existence potvrzena hráčem. Povinné GS, sankční nuly a přesné sazby sporné či N. | D S1/S3, R S5/S6 |
| 5. Platnost | 52 týdnů; year-end po singlovém a deblovém šampionátu v listopadu, ne automaticky poslední prosincové vydání. | D S1/S7, N přesný den expirace |
| 6. Finals/Race | Frankfurt 16.–21. 11., osm míst, dvě skupiny po čtyřech, křížová SF a F. Rozhovor uvádí 21 bodů mezi Ivaniševićem a Musterem, v publikovaném pořadí vychází 55. Champions Race až 2000. | D S3/S8/S9/S7, R S3 proti S18/19, N rozhodná listina a pravidla shod. [Profil a dobové prameny](https://github.com/Jasmetk0/squash-tour-beta/blob/a669af2800659ac5843266493f1cd1ba4c8ad878/docs/data/tennis_research/seasons/1993/profiles/atp_finals.md) · [Srovnání ročníků](../1990-2002/finals_qualification_audit.md) |
| 7. Entry | Ranking ovlivňuje přijetí; exact acceptance list, deadline, freeze a priority N. | N detail |
| 8. Vstupy | WC a Q přímo v losu Wimbledon. Ostatní mechanismy DA/LL/SE/PR a nominální kvóty N. | D S10 konkrétní los |
| 9. Losování | Wimbledon 16 seedů, plný los 128. S5 navrhuje body prvního kola při první odehrané prohře po BYE; normativní podklad N. | D S10, N S5 |
| 10. Struktura | Wimbledon 128, Frankfurt 8, kandidátní ATP tabulky 32/64/128 nejsou vyčerpávající seznam povolených losů; Q kapacity N. | D S8/S10, N S5 |
| 11. Formát | Frankfurt RR/SF BO3 (skutečné výsledky), F BO5 (čtyřsetové finále); Wimbledon BO5, rozhodující set např. 10:8. | D S8/S10/S11/S12; ne univerzální norma |
| 12. Program | Frankfurt RR 16.–19.11. O, SF 20.11. a F 21.11. D; ATP results archive širší okno od 15.11. | D/O/R S8/S9/S12/S13 |
| 13. Povinnost a sankce | S5 pozdní odstoupení jako počítaná nula; N normativně. Povinná účast, výjimky a sankční limity N. | N/R S5/S6 |
| 14. Finance | Frankfurt 2.75M USD (S8/S9), Grand Slam Cup 6M USD (S14); skutečné odměny a jejich odvození viz body. | D konkrétní edice, N obecná distribuce |
| 15. Licence | Konečný licenční předpis N; historický kalendář nemůže nahradit normu změn kategorie. | N |
| 16. GS | Vlastní předpisy; Wimbledon doložen BO5 a advantage final set. Dobové oznámení prosinec 1993 dokládá bodovou reformu až od AO 1994. | D S10/S15 |
| 17. Způsobilost | Minimální věk, členství, omezení a zdravotní podmínky N. | N |
| 18. Změny | Viz [changes.md](changes.md). | D/N |
| 19. Výjimky | Grand Slam Cup Mnichov 7.–12.12.; samostatné pozvání na základě GS a bez ATP bodů, poslední dvě kola BO5 podle sekundární evidence. Pětisetové finále potvrzeno dobovým tiskem. | D S13/S14, N přesná nominační norma S16 |
| 20. Simulační potřeby | Oddělit sezonní ranking snapshot, expiraci, event weight, bonus, finanční třídu, Q a circuit body, nominální los a skutečný průběh. | O |

## Ranking: kandidátní algoritmus
D: Best 14 v posledních 52 týdnech (S1/S4), s odděleným bonusem a vahou financí (S3). S3 dokládá i obranu bodů a diskusi hráčů o větší váze GS. Nepovažovat za důkaz libovolného výběru všech 14 výsledků.

N/R: S5 uvádí povinné čtyři GS při původní DA a doplnění do 14, nuly za pozdní odstoupení, pondělní vydání s výjimkou uprostřed dvoutýdenního turnaje, odložené Satellite body, rovnost nejprve menším počtem akcí a pak základními body mimo 14, kvalifikační bonus a zvláštní započtení World Championship. S6 popisuje volnější Best 14; spor neuzavřen. S5 obsahuje zmínku o Futures v obecné pasáži pro 1993–95: bez dobové evidence ji nepřenášet do 1993. S5 tvrdí, že při přechodu z roku 1992 nebylo zvláštní přechodné pravidlo; N. Minimální počet výsledků, nuly, WO, retirement, bonusový referenční ranking a datum expirace jednotlivých akcí N.

## Analytický důsledek
O: World/Championship finanční třídy se mohou bodově překrývat; nelze odvodit váhu pouze z názvu kategorie. Circuit Points nejsou přímo ATP body; převod patří až k výsledku celého circuitu (kandidátní S5). Oddělit změnu 1994 od 1993 a uložit účinné sazby zvlášť, nikoli přepočítávat starší výsledky bez důkazu. Grand Slam Cup mimo aktuálně rozhodnutý ATP Earth scope (Master §4.12), pouze historický kontext. Bez implementace.
