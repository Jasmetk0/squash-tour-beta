# ATP Tour 2001 — pravidla mužské dvouhry
**Stav: PROZKOUMÁNO — první průchod, normativní mezery.** D = doloženo v uvedeném rozsahu, O = odvozeno, N = neověřeno, R = rozpor. [sources.md](sources.md). Pouze skutečný tenis, bez implementace a importní autority.

| Oblast | Zjištění | Evidence |
|---|---|---|
| 1. Hierarchie | Grand Slam, Tennis Masters Series (9), International Series Gold, International Series, Tennis Masters Cup; Challenger, Futures, Satellite. | D S1/S2 pro horní okruh a S3 pro nižší rekonstrukci; licence N |
| 2. Ranking | Dva souběžné systémy: kalendářní Race a klouzavý Entry System, 4 GS + 9 TMS + 5 nejlepších dalších výsledků pro způsobilé hráče. | D S1/S4, N úplné výjimky S3 |
| 3. Body | Základní matice období 2000–06 podle S3, potvrzení jednotlivých výsledků v dobovém Race leaderboardu a finálním TMC listu. Kandidátní změna Gold MD64 Q 10→5 Entry. | D S1/S5, N S3; [points.md](points.md) |
| 4. Bonusy a povinné výsledky | Žádný bonus za rank poraženého soupeře; Q bonus odlišný. Povinné sloty pro způsobilé hráče a sankční nuly; přesná eligibility N. | D S1/S6, N S3 |
| 5. Platnost | Race od nuly, Entry 52 týdnů; 2001 již bez běžného překryvu se starými výsledky 1999. Přesná expiry TMC, publish day a lower circuit delay N. | D S1/S4/S6, O běžné okno |
| 6. Finals/Race | Sydney 12.–18.11., top7 Race k 12.11. a zvláštní osmý slot pro aktuálního GS vítěze mimo top8, ale v top20. Ivanišević z ranku 13 skutečně kvalifikován, Haas rank8 náhradník. | D S1/S5/S7/S8, N více vítězů a tie-break |
| 7. Entry | Entry Ranking podklad přijetí a nasazení, nikoli Race. Wimbledon referenční ESP 18.6. pro seed; to není entry deadline. | D S4/S9, N uzávěrky a cutoffy |
| 8. Vstupy | WC/Q/LL ve skutečném losu Wimbledon a Roland Garros; vítěz Wimbledon vstoupil na WC. DA/SE/PR podmínky, kvóty a lhůty N. | D S10/S11, N normativní kvóty |
| 9. Losování | Od Wimbledonu 32 seedů místo 16, na Wimbledon povrchové přeuspořádání omezeno na 32 nejvýše postavených přijatých. Dva náhradníci dostali seed 33 a 34; 32 nominálních míst. | D S4/S9/S10/S12/S13, viz [seeding_reform.md](seeding_reform.md) |
| 10. Struktura | Roland Garros a Wimbledon MD128, Sydney osm slotů. ATP tabulkové 32/64/128 nejsou nominální skutečné velikosti všech turnajů. Q kapacity N. | D S5/S10/S11, N S3 |
| 11. Formát | Sydney RR/SF BO3, F BO5 (výhra ve třech setech). Wimbledon main BO5, pátá sada s výhodou, finále 9:7. | D S5/S10, nikoli univerzální norma |
| 12. Program | Sydney RR 12.–16. 11., SF 17. 11., F 18. 11. [Dobová avíza jednotlivých dnů](https://github.com/Jasmetk0/squash-tour-beta/blob/c2add217f5cf976b155d904d40d85dcb755b7779/docs/data/tennis_research/seasons/2001/profiles/atp_finals.md) [S23–25]. Počty 2/2/2/3/3 jsou skutečný průběh z listu S5. Wimbledon finále 9.7. mimo obvyklé nedělní okno; deblový šampionát zrušen. | D S5/S14/S15 |
| 13. Povinnost a sankce | Povinné sloty podle původní či pozdější akceptace a nuly při neúčasti — kandidátní mechanismus S3. Přesné výjimky a medical/PR N. | N S3, D základ S1/S6 |
| 14. Finance | Kategorie a finanční třídy Gold/International/nižší okruhy. Sydney fond 3.7M USD, účast 90K přímo v dobovém výsledkovém listu. | D S5/S8, N úplné nominální sazby |
| 15. Licence | Hostitel TMC Sydney, zrušení Bangalore doubles navzdory víceletým právům, viz S15. Ostatní licence, sankce a transfery N. | D konkrétní S15, N norma |
| 16. GS | Vlastní předpisy, společný červnový seeding princip; US Open skutečně použil přímé pořadí Entry, Wimbledon povrchovou formuli. | D S9/S10/S12/S13 |
| 17. Způsobilost | Minimální věk, členství, doping, zdravotní podmínky a podrobnosti PR N; žádná extrapolace současných předpisů. | N |
| 18. Změny | [changes.md](changes.md), [seeding_reform.md](seeding_reform.md). | D/N/R |
| 19. Výjimky | Zrušený deblový šampionát Bangalore 7.–11.11.; year-end doubles po Paris, náhradní challenge v lednu/únoru 2002 bez ATP bodů. Singl Sydney proběhl. | D S15/S16, pouze kontext |
| 20. Simulační potřeby | Oddělit datum účinnosti, výběr seedů od jejich pořadí, náhradnické číslo od počtu slotů, Race od Entry a GS wild-card nominaci od běžného vstupu. | O |

## Ranking a výjimky
D S1 oficiální dobový newsletter potvrzuje 4+9+5 v Race a top7 + GS výjimku. S4 reprodukuje AELTC vysvětlení Entry System. S3 sekundární kandidátní algoritmus (povinná původní DA či pozdější MD, jinak volný slot, nuly, shoda, TMC jako 19. výsledek, publikace a expiry) viz [2000/ranking_algorithm.md](../2000/ranking_algorithm.md); jde o stejný zdroj se společným časovým rozsahem 2000–08, nikoli nezávislé potvrzení všech výjimek. Přesné eligibility, minimální počet výsledků, nuly vs skutečně hrané turnaje, Q, WO, retirement, PR a tie-break N. Race body nižších okruhů v S1 chybí a ostatní výsledky popisuje jako International Series; neaplikovat Entry sazby na Race. Doložený případ nominace a součtů viz [ranking_case.md](ranking_case.md).

## Analytické důsledky
O: verze pravidla podle data/edice, nikoli pouze roku. Seeding score je samostatný dočasný výpočet a nemusí změnit Entry Ranking. Historický 2001 povrchový vzorec nesmí být nahrazen pozdějším dvouletým. Masters Cup GS výjimka používá Race a vlastní eligibility; není totéž co WC do běžného losu. Debl zůstává kontextem, nikoli rozšířením rozhodnutého ATP Earth scope (Master §4.12).
