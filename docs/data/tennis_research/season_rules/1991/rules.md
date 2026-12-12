# ATP Tour 1991 — pravidla mužské dvouhry
**Stav: PROZKOUMÁNO — první průchod, normativní mezery.** D = doloženo v uvedeném rozsahu, O = odvozeno, N = neověřeno, R = rozpor. Prameny: [sources.md](sources.md). Nejde o importní předpis.

| Oblast | Zjištění | Evidence |
|---|---|---|
| 1. Hierarchie | IBM ATP Tour: Championship Series Single-Week (9), Championship Series, World Series; Grand Slamy zvlášť, ATP World Championship, Challengers, Satellites. Bez moderních názvů Masters 1000/500/250. | D 91-S1/S2 pro režim a S3 pro sezonní přehled; přesné licence N |
| 2. Ranking | Součet nejlepších 14 výsledků v klouzavých 52 týdnech. Detaily níže. | D S1 |
| 3. Body | Závislost na finanční třídě a kategorii; rekonstruovaná iterace 1991 rozšiřuje GS a zvyšuje Finals; viz [points.md](points.md). | D princip S1; N sazby S4 |
| 4. Bonusy a povinné výsledky | Bonus podle rankingu poraženého soupeře. Povinné GS, sankční nuly a přesné sazby sporné/neověřené. | D S1; R S4/S5 |
| 5. Platnost | 52 týdnů; od 1991 oficiální year-end po singlovém a deblovém šampionátu v listopadu, nikoli nutně poslední prosincové vydání. Přesné datum prvního použití N. | D S1/S6 |
| 6. Finals/Race | Frankfurt 12.–17.11., 8 účastníků, dvě čtyřčlenné skupiny, SF a F. Po odstoupení světové jedničky nastoupil náhradník nasazený jako č. 8. Skutečné nasazení neurčuje pořadí rezerv. Champions Race až 2000. | D S6–S10, S24–S25. Nominální cutoff N |
| 7. Entry | Ranking slouží k přijetí; datum uzávěrky, cutoff a seznam čekatelů 1991 N. | D S6 obecně, N konkrétní |
| 8. Vstupy | WC/Q/LL ve Wimbledonu. Los Angeles plánuje 32 hráčů Q, čtyři postupy a tři WC v Main. V Římě doloženo pět WC, v únorovém Stuttgartu čtyři postupy z Q. Na US Open se při shodě počtu WC rozcházejí dvě jména. Stockholm rozlišuje rezervaci WC a skutečný nástup. | D S11, S26–S27, S45, S47 a S52 pro dané edice, R S46/S53, N obecná pravidla DA/SE/PR |
| 9. Nasazení, BYE | Wimbledon 16 seedů, bez volných pozic v doloženém main losu. Sekundární rekonstrukce uvádí po prohře v prvním hraném kole po BYE body prvního kola. Normativní ATP algoritmus N. | D S11, N S4 |
| 10. Struktura | Wimbledon 128, Frankfurt 8. Tabulky uvádějí 32/64/128. Rozlišovat počet zájemců, kapacitu Q a místa vyhrazená v Main. U hráče po BYE se pořadí jeho zápasů nemusí shodovat s číslem kola. Viz [kontrola vstupů a kvalifikací](../1990-2002/entry_acceptance_audit.md). | D S7/S11/S26–S27, R S54, N úplná norma |
| 11. Formát | Frankfurt RR a SF BO3, F BO5; Wimbledon main BO5, pátá sada s výhodou (např. první kolo Champion 12:10). Nezobecňovat na všechny ATP/GS. | D S7/S8/S9/S11 |
| 12. Program | Frankfurt 11. 11. prezentace, 12. 11. začátek hry. Poslední skupinové zápasy 15. 11. a SF 16. 11. byly avizovány během turnaje. F 17. 11. Úplný rozpis před startem chybí. | D S7–S10, S24–S25, O rekonstrukce RR |
| 13. Povinnosti a sankce | Tisk popisuje preference první padesátky (11 + 3) a jejich kontrolu v dubnu. Zvlášť doloženo oznámení nižšího závazku pro osm účastníků závěrečného turnaje. Viz [srovnání závazků](../1990-2002/tournament_governance_audit.md). Pozdní odstoupení a počítaná nula podle S4 jsou N pro 1991. | D S50 a LIC-04 v rozsahu zpráv, N úplný předpis a sankce S4/S12 |
| 14. Finance | Frankfurt deklarovaný fond USD 2,250,000, dobové sazby a kontrola osmi částek v [points.md](points.md). Finanční třída ovlivňuje body. Ve Washingtonu rozpor mezi avízem a šekem za W, viz [finanční kontrola](../1990-2002/financial_commitment_audit.md). | D S1/S7/S10/S24, R S51, N hranice tříd, poplatky, H a distribuce běžných turnajů |
| 15. Licence | Předpis přidělování týdnů, změn kategorie a převodů licencí pro 1991 nenalezen. | N |
| 16. Grand Slamy | Vlastní pravidla GS; Wimbledon dokládá jiný režim rozhodující sady než oznámená ATP norma 1990. GS rankingové třídy se pravděpodobně změnily (S4). | D S11/S12, N přesná bodová norma |
| 17. Způsobilost | Minimální věk, členství, omezení podle věku a zdravotní podmínky N; nepřenášet současné předpisy. | N |
| 18. Změny | Viz [changes.md](changes.md). | D/N/R |
| 19. Výjimky | Grand Slam Cup v Mnichově 10.–15.12., samostatný los 16, bez ATP bodů dle dobového tisku. Výběr podle výkonu na GS, přesné sazby a cutoff N. | D S13/S14; N normativní kvalifikace |
| 20. Simulační potřeby | Oddělit verzi bodovací matice, publikaci rankingů, oficiální year-end snapshot a datum sezony, zvláštní kvalifikaci/bonusy a pozorovaný průběh. | O |

## Ranking: kandidátní algoritmus a hranice
D: vybrat nejlepší výsledky v posledních 52 týdnech s limitem 14, sečíst a seřadit sestupně. Kategorie a finanční třída určují základní bodovou hodnotu; kvalitu poraženého soupeře zachytit samostatně. S1 potvrzuje existenci bonusů do 1999, S5 ji chybně popírá.

N/R: S4 (Base Rules, Ties, Points) navrhuje povinné čtyři GS při původní DA a doplnění do 14, nuly za pozdní odstoupení, pondělní vydávání s výjimkou uprostřed dvoutýdenního turnaje, 52 týdnů od připsání, kvalifikační bonus k main bodům a tie-break nejprve menším počtem turnajů, pak základními body mimo Best 14. Tyto mechanismy jsou kandidátní, nikoli potvrzená dobová norma. Povinné GS jsou v rozporu s S5; termín a výjimka ATP World Championship mimo 14 nejasné. Minimální počet výsledků a zacházení se starými body při nové tabulce N.

O: výběr Finals nelze automaticky ztotožnit s konečným žebříčkem. Oficiální koncoroční snapshot je odlišný od posledního vydání v kalendářním roce; to neznamená reset bodů v listopadu. Výsledky Grand Slam Cup nemíchat s ATP rankingem. Neznámé položky nejsou nuly. Bez převodu na squash.

### Dvě různé cesty ke čtyřem místům v Main

Ověřeno 12. 12. 2026. Ani při stejném počtu postupů nelze sloučit předkvalifikaci, kvalifikaci a Main do jediné fáze.

- **[Stuttgart Indoor](https://github.com/Jasmetk0/squash-tour-beta/blob/43ced2b2764fe0660fc493f374b3991acd1fef68/docs/data/tennis_research/seasons/1991/profiles/stuttgart_indoor_feb_1995.md) (Championship Series, S26).** Reportáž uvádí 32 zájemců o čtyři místa. U konkrétního semifinalisty dokládá tři zápasy v Q a potom soupeře v prvním kole Main. Počty účastníků podle předpisu, nasazení v Q a BYE chybějí. Odstoupení nasazené jedničky v Main je v souladu s mezerou v seznamu nasazených, samo neurčuje LL.
- **[Los Angeles 1991](https://github.com/Jasmetk0/squash-tour-beta/blob/a484f6d0177d7ea12f72b8c93ee6cce65b529860/docs/data/tennis_research/seasons/1991/profiles/los_cabos.md) (World Series, S27 a S45).** Ve Studio City se hrálo o dvě místa v kvalifikaci na UCLA. Zpráva z 27. 7. udává přímo 32 hráčů v Q a čtyři postupy. Oba místní finalisté potřebovali tři výhry v Q. Páteční los Main 26. 7. již obsahoval místa pro budoucí kvalifikanty včetně soupeře čtvrtého nasazeného. Čtyři postupující byli známi v neděli 28. 7. Žádný z nich nebyl jedním ze dvou finalistů předkvalifikace. Tři WC přímo v Main jsou další, oddělená skupina.

V obou případech by čtyři plné osmimístné sekce odpovídaly třem kolům. K nominálnímu potvrzení je nutný originální los Q nebo rovnocenná dokumentace. Pro Los Angeles uchovat odděleně rozhodnutí o vstupu do Q, čtyři pozice v Main a pozdější přiřazení konkrétních hráčů. Přesná hodina ani pořadí přiřazení nejsou doložené.

### Wimbledon a jeho předkvalifikace

Archivní los mužské kvalifikace dokládá Q1 a Q2 hrané na dva vítězné sety a Q3 na tři vítězné sety. Oficiální retrospektiva pořadatele eviduje oddělenou předkvalifikaci LTA v Richmondu. V mužské dvouhře uvádí 48 přihlášek a 4 postupujících do kvalifikačního procesu. Hlavní kvalifikace měla 16 postupů do hlavní soutěže. Rozsah důkazu je konkrétní edice Wimbledonu. Přesná data a předpisy nominálních kvót zůstávají otevřené. [91-S22](sources.md)
