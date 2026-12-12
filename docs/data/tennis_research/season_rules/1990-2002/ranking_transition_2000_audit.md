# Druhý průchod — R90-08: přechod rankingových bodů 1999 → 2000
Rešerše 2026-12-06. Navazuje na [1999/reform_2000_boundary.md](../1999/reform_2000_boundary.md), [2000/ranking_algorithm.md](../2000/ranking_algorithm.md) a [open_inventory.md](open_inventory.md). D = doloženo v rozsahu pramene, O = odvozeno, N = neověřeno, R = rozpor. Žádný produkční algoritmus, změna scope nebo importní autority.

## Výsledek
R90-08: výrazně posílená evidence pro přepočet přibližně na 80 %; přesný koeficient pro každý jednotlivý výsledek, pravidlo zaokrouhlení, převod bonusů a výběr slotů normativně otevřeny. Nově datované týdenní řady zachycují změnu mezi 3. a 10.1.2000, nikoli nutně samotný den účinnosti. Nelze použít 0.8 × publikovaný součet Best14 jako univerzální převod. Přechod zahrnoval i nový limit výsledků, možné povinné sloty a běžný rolling lifecycle.

## Prameny
| ID | Zdroj / lokátor | Evidence / omezení |
|---|---|---|
| TR00-01 | [Open Era Rankings 2000–08](https://www.openerarankings.com/RankingRules2000), ř.33–54, Transition | N explicitně přepočet turnajových bodů na 80 % původní hodnoty a Best14→18; nadpis „80% reduction“ je nejednoznačný, tělo nikoli. Originální pravidlo nezískáno. |
| TR00-02 | [Tennis28, Top ATP Points 1994–2008 per Rank Group](https://tennis28.com/rankings/point_totals_rank_groups.html), pasáž nad 2000 (Best 18) Weakest | Druhá retrospektiva výslovně popisuje přibližně 15–20% pokles při přechodu, pozdější růst, a nové body top3 4135/2915/2419; datum 01/03/2000 u top3 vs 01/10/2000 u top4 je nekonzistentní s ostatními řadami. Neprokazuje přesný per-result koeficient. |
| TR00-03 | [Russia Review, vol. II no.12, 20.12.1999, PDF s.28](https://www.griffincap.com/wp-content/uploads/2020/05/r201299.pdf#page=28), Sports (continued) | D dobový tištěný údaj 5048/3465/3024 při konci 1999, vizuálně ověřen. Datum vydání dokumentu není nutně přesné datum rankingové listiny. PDF bez stažení kompletních bajtů a hashe. |
| TR00-04 | [ATP singles ranking 27.12.1999](https://www.atptour.com/en/rankings/singles?DateWeek=1999-12-27&RankRange=0-100&Region=all) | Indexovaný oficiální výpis potvrzuje Agassi 5048; otevření celé stránky selhalo. |
| TR00-05 | ATP Rankings Database: [27.12.1999](https://atp-rankings.ishanjha.com/week/1999-12-27), [3.1.2000](https://atp-rankings.ishanjha.com/week/2000-01-03), [10.1.2000](https://atp-rankings.ishanjha.com/week/2000-01-10), [31.1.2000](https://atp-rankings.ishanjha.com/week/2000-01-31) | Sekundární týdenní reprodukce, skutečné zobrazené tabulky, první 100 řádků. 27.12. a 3.1. shodných všech 100 hráčů, pořadí a body při vizuálním porovnání textových výpisů, top10 explicitně kontrolováno níže. Původní ATP lednový výtisk nedostupný; nevylučuje kopírovanou předsezonní listinu. |
| TR00-06 | [Aalto data analysis workflows, Chapter 2](https://aaltoscicomp.github.io/data-analysis-workflows-course/chapter-2-data/), příklad ATP datasetu | Sekundární reprodukce Sackmann CSV: 10.1. a 17.1. Agassi 4135, první řádek 2000 CSV je 10.1.; nejde o další nezávislou primární normu. |
| TR00-07 | [AP / Daily Star, Aussie Open Notebook, 17.1.2000](https://www.thedailystar.net/news/aussie-open-notebook), úvod | D první dva týdny Race, top4 z konce 1999 hráli nebodovanou exhibici, Hewitt 70 Race bodů ze dvou titulů. GS 200/140, zrušení bonusů. Neprokazuje přesné datum jednotlivého exhibičního zápasu ani veškerou expiraci. |
| TR00-08 | [TennisTemple Agassi](https://en.tennistemple.com/player/andre-agassi/rankings), [Sampras](https://en.tennistemple.com/player/pete-sampras/rankings), [Kafelnikov](https://en.tennistemple.com/player/yevgeny-kafelnikov/rankings), řádky 1999.11.–2000.02. | Sekundární historické řady; shoda 3.1. a 10.1. s TR00-05, ale nekonzistentní prosincové hodnoty a některé mezilehlé týdny. Nepoužívat jako primární zdroj bodů. |
| TR00-09 | [FR Wikipedia, Saison 2000 de l'ATP](https://fr.wikipedia.org/wiki/Saison_2000_de_l%27ATP), tabulka 20.12.1999; [EN Wikipedia, 1999 ATP Tour](https://en.wikipedia.org/wiki/1999_ATP_Tour), 27.12.1999 | R různé prosincové hodnoty 4059/2733/2427 vs 5048/3465/3024. První sada odpovídá nekonzistentní řadě TR00-08; druhá má dobovou oporu TR00-03 a index ATP TR00-04. N příčina rozdílu, nepředpokládat alternativní bodový systém jen podle součtů. |
| TR00-10 | [Ultimate Tennis Statistics, 31.1.2000](https://ultimatetennisstatistics.com/rankingsTable?date=31-01-2000&rankType=RANK), top3 | Indexovaný sekundární snapshot 5045/2869/2841, shoda s TR00-05. N nezávislost datového původu. |
| TR00-11 | [Tennis-X, Agassi AO výsledky](https://www.tennis-x.com/results/australian-open/andre-agassi.php), [Kafelnikov AO výsledky](https://www.tennis-x.com/results/australian-open/yevgeny-kafelnikov.php), sekce 1999/2000; [ESPN, 2000 AO final](https://a.espncdn.com/tennis/aus2000/news/2000/0129/324219.html) | D výsledky v uvedeném rozsahu, sekundární historické záznamy a dobové potvrzení finále 2000. Pro starou bonusovou matici chybí ověřený match-level referenční ranking. |

Oficiální ATP výpisy 3.1. a 10.1. nebyly získány; UTS tyto termíny také nešlo otevřít. Pokus získat veřejné CSV přes pracovní prostředí selhal kvůli nedostupnému síťovému přístupu. Uvedené týdenní hodnoty nejsou z lokálně staženého CSV. Stejné součty v různých sekundárních zrcadlech nelze vydávat za nezávislé primární důkazy.

## Kontrolní součty
O: srovnání stejných hráčů z top10 staré listiny, ne nového pořadí. TR00-05: 27.12.1999 a 3.1.2000 stejné body, 10.1. nové. Poslední sloupec je reziduum k prostému násobení celkového součtu, nikoli odhad nové bodové odměny nebo konkrétního přidaného turnaje.

| Hráč | 3.1. | 10.1. | Poměr nový/starý | Nový − 0.8 × starý |
|---|---:|---:|---:|---:|
| Agassi | 5048 | 4135 | 81,91 % | 96,60 |
| Kafelnikov | 3465 | 2915 | 84,13 % | 143,00 |
| Sampras | 3024 | 2419 | 79,99 % | -0,20 |
| Enqvist | 2606 | 2107 | 80,85 % | 22,20 |
| Kuerten | 2601 | 2169 | 83,39 % | 88,20 |
| Kiefer | 2447 | 2184 | 89,25 % | 226,40 |
| Martin | 2408 | 1929 | 80,11 % | 2,60 |
| Lapentti | 2284 | 1966 | 86,08 % | 138,80 |
| Rios | 2245 | 1846 | 82,23 % | 50,00 |
| Krajicek | 2095 | 1739 | 83,01 % | 63,00 |

O součet stejných 10 hráčů 28223 → 23409, poměr 82,94 %, nikoli přesně 80 %. Sampras 3024 × 0.8 = 2419.2, publikováno 2419; Martin 2408 × 0.8 = 1926.4, publikováno 1929, ale jeho výsledky a expirace nejsou izolovány. U Agassiho reziduum +96.6, Kafelnikova +143, Enqvista +22.2. Větší rezidua jsou slučitelná s rozšířením Best14→18, jinými mandatory sloty, expirací a novými výsledky. Bez breakdownu nelze tyto příčiny identifikovat jednotlivě. Shoda jednoho součtu po zaokrouhlení neprokazuje per-result rounding.

## Kontrolní případ: AO 2000
O: TR00-05 (10.1./31.1.) a TR00-10, TR00-11. Nové Entry body z kandidátní matice [2000/points.md](../2000/points.md), skutečné dosažené kolo. Net změna po odečtu nové odměny je souhrn dalších změn a expirací, nikoli automaticky přesná stará hodnota AO.

| Hráč | Před AO | Po AO | Nové Entry body (N) | Reziduum ostatních změn |
|---|---:|---:|---:|---:|
| Agassi | 4135 | 5045 | 1000 | -90 |
| Sampras | 2419 | 2869 | 450 | 0 |
| Kafelnikov | 2915 | 2841 | 700 | -774 |

TR00-08 podporuje stejné předturnajové hodnoty i k 17.1. Agassi AO 1999 R16, Kafelnikov W, oba se skutečnými bonusy za poražené soupeře. Rezidua jsou slučitelná s expirací přepočtených starých výsledků. Bez původních per-tournament rozpisů a match-level bonus reference nelze z rezidua samostatně vypočítat normativní 0.8, zaokrouhlení ani tvrdit, že nedošlo k jiné změně výběru. Samprasova +450 podporuje kandidátní Entry sazbu SF, nikoli celý algoritmus. Nezaměnit se 200 Race za vítězství či 90 Race za SF.

## Co zůstává otevřené
- získat původní 1999/2000 ATP Player Guide, první Entry ranking listinu a úplné breakdowny minimálně top4 před/po přechodu;
- ověřit, zda každý starý výsledek včetně bonusů dostal koeficient 0.8 a na jaké úrovni se zaokrouhlovalo;
- ověřit skutečnou hranici účinnosti a první publikace, expiry starých výsledků, zacházení se starým Finals výsledkem a sankcemi;
- odlišit změnu přepočtu od rozšíření slotů a eligibility, zejména u nehraných GS/TMS.

Předchozí sezonní dokumenty zůstávají platným inventářem; tento audit doplňuje, nikoli automaticky přepisuje jejich N/R. R90-08 a R90-12 zůstávají otevřené. Žádný runtime.
