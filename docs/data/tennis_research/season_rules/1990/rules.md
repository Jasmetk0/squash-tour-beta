# ATP Tour 1990 — season rules (men's singles)

**Stav: PROZKOUMÁNO — první průchod, neúplná normativní evidence.** Rozsah kalendář 1990; bez převodu na squash. D = doloženo v uvedeném rozsahu; O = odvozeno; N = neověřeno; R = rozpor. Retrospektivní rekonstrukce není rulebook. Zdrojové klíče v [sources.md](sources.md); mezery v [open.md](open.md).

| Oblast | Zjištění | Stav / zdroj |
|---|---|---|
| 1. Struktura | Od 1.1.1990 ATP Tour; čtyři samostatně spravované Grand Slamy, Championship Series (včetně devíti vrcholných podniků, historické označení Single Week), World Series, Challengers; pod nimi Satellites. ATP World Championship zvlášť. Moderní označení Masters 1000/500/250 nejsou dobové názvy. | D ATP90-1/2, N přesná dobová terminologie a licenční matice |
| 2. Ranking | Součet nejlepších 14 výsledků místo průměru. Viz níže. | D ATP90-1/3 |
| 3. Body | Kategorie, finanční třída a velikost losu; pracovní tabulka v [points.md](points.md). | D princip ATP90-1; N normativní hodnoty |
| 4. Bonusy a povinné výsledky | Bonusy za porážku soupeře podle rankingu; povinné výsledky GS a nulové sankce jsou sporné či nedoložené. | D princip ATP90-1/7; R ATP90-5/6/8 |
| 5. Platnost | Klouzavých 52 týdnů. Přesná data vydání a expirace konkrétních výsledků vyžadují archiv. | D ATP90-1, N okrajové případy |
| 6. Finals/Race | Frankfurt, 8 hráčů, dvě skupiny po čtyřech, první dva z každé do SF; 9. hráč první náhradník v dobovém příkladu. ATP Champions Race ještě neexistovala. | D ATP90-9/10/11 |
| 7. Přihlášky | Ranking slouží k akceptaci; konkrétní cutoff, uzávěrky a priority pro rok 1990 N. | D ATP90-1; N detaily |
| 8. Vstupy | WC/Q/LL ve wimbledonském losu. V Los Angeles dvě místa z předkvalifikace do Q. Na US Open oznámená WC do Q a následně značka Q v Main. V Římě dva LL a jediné chybějící nasazení. V Monte Carlu je v přepisu jeden Q až mezi hráči s BYE. | D ATP90-12 a 32–34 v rozsahu konkrétních edic, R ATP90-39/40, N obecná pravidla DA/SE/PR a náhrad |
| 9. Losování | Wimbledon: 16 pozic nasazení, nasazený č. 8 odstoupil a byl nahrazen kvalifikantem podle poznámky losu. Konkrétní realizace, nikoli obecný algoritmus. | D ATP90-12; N ATP seed/BYE/LL priority |
| 10. Losy | Wimbledon 128 míst, Frankfurt 8. Bodová rekonstrukce uvádí 32/64/128. U tří sporných velikostí Q existují různé možnosti rozložení sekcí s BYE, viz [kontrola vstupů a kvalifikací](../1990-2002/entry_acceptance_audit.md). | D ATP90-9/12, O výpočet ATP90-39, N úplný předpis |
| 11. Formát | ATP oznámila povinný tie-break včetně rozhodující sady (mimo GS); 25 s mezi body, 90 s po setu. Frankfurt skupiny BO3 a finále BO5 doloženým průběhem. Wimbledon main BO5; výsledek 13:11 v páté sadě dokládá absence TB při 6:6 v tomto případě. | D oznámení ATP90-3/4, realizace ATP90-9/10/12 |
| 12. Program | Kalendářní týden, dvoutýdenní podniky i souběžné podniky. Frankfurt: SF 17.11., F 18.11. skutečné termíny, nikoli univerzální předpis. | D ATP90-9/10/13; N obecné plánování |
| 13. Povinnost a sankce | Oznámené pokuty dokládají u dvou hráčů 11 turnajů a u veterána 10. Počet jmen přislíbených pořadateli je jiná veličina. Viz [srovnání závazků](../1990-2002/tournament_governance_audit.md). Disciplinární stupně od roku 1990 zkráceny na napomenutí, bod, default. | D ATP90-3/4/14/37 a LIC-02/03, N úplný předpis a odvolání |
| 14. Finance | Finanční třída má vliv na rankingové body. Vedle fondu a celkového závazku rozlišit hospitality, smlouvu za účast a platbu z rozpočtu ATP. Frankfurt skutečný fond 2 mil. USD, vítěz celkem 950 tis. USD včetně 600 tis. za titul. Viz [finanční kontrola](../1990-2002/financial_commitment_audit.md). | D ATP90-1/10/11/37, N distribuční předpis |
| 15. Licence | Předběžný proces přidělování týdnů popsaný v prosinci 1988, kritéria zázemí, povrch, finance a trh; konečná pravidla převodu licence N. | D plán ATP90-15, N účinnost |
| 16. Grand Slamy | ATP změny tie-breaků výslovně neplatí pro GS. Samostatná pravidla každého pořadatele; Wimbledon není šablonou všech GS. | D ATP90-3/12 |
| 17. Způsobilost | Oznámena možnost nižší zátěže pro dlouholeté profesionály (10+ let). Věkové minimum a další podmínky N. | D oznámení ATP90-4, N prováděcí text |
| 18. Změny | Viz [changes.md](changes.md). | D/R/N |
| 19. Výjimky | Současná existence ATP World Championship a ITF Grand Slam Cup; druhý není totéž co ATP Finals. Započtení do rankingu a podmínky kvalifikace Grand Slam Cup N. | D ATP90-13/16, N detaily |
| 20. Simulační potřeby | Viz analytické požadavky níže. | O |

## Ranking: oddělení potvrzeného jádra od hypotéz

D: pro datum žebříčku t vyber z výsledků klouzavých 52 týdnů nejvýše 14 nejhodnotnějších, sečti jejich hodnoty a seřaď sestupně. Toto je pouze základní model, ne plný algoritmus. Kategorie a finanční třída určují základní body. Oficiální ATP retrospektiva potvrzuje pokračování bonusů do konce 1999. [ATP90-1/7]

R: ATP90-5 popisuje povinné GS při původní přímé akceptaci (4+10) i započitatelnou nulu za pozdní odstoupení; ATP90-6 a dobová diskuse reformy ATP90-8 naopak charakterizují předreformní období volnějším výběrem. Nepoužít povinné GS ani nuly jako definitivní pravidlo 1990 bez dobového dokladu. ATP90-6 navíc popírá bonusy v 90. letech, proti ATP90-7 a dobovému ATP90-17; existence bonusů je silně doložena, přesné sazby nikoli.

N: pořadí při rovnosti, minimální počet výsledků pro zařazení, bonusový referenční ranking, kvalifikační body pro nepostupující, výjimky pro BYE, default/retirement/WO, zvláštní přičtení Finals mimo Best 14 a okamžik jeho odstranění. ATP90-5 je vodítko, nikoli uzavření těchto mezer.

## Analytické důsledky (bez implementace)

O: uchovat oddělené základní, bonusové a kvalifikační body; verzi finanční třídy a losu; datum vydání/expirace a původ výsledku. Závazek účasti nesmí být zaměněn za povinný započtený výsledek. Zvlášť evidovat výjimky Finals, náhradníky a jejich vstupní titul; skutečný los není nominální kvóta. Přechod mezi režimy nesmí automaticky nulovat historii. Neznámé hodnoty nesmí být interpretovány jako 0. Tato evidence není importní autorita.

### Wimbledon a jeho předkvalifikace

Archivní los mužské kvalifikace dokládá Q1 a Q2 hrané na dva vítězné sety a Q3 na tři vítězné sety. Oficiální retrospektiva pořadatele eviduje oddělenou předkvalifikaci LTA v Richmondu. V mužské dvouhře uvádí 48 přihlášek a 6 postupujících do kvalifikačního procesu. Hlavní kvalifikace měla 16 postupů do hlavní soutěže. Rozsah důkazu je konkrétní edice Wimbledonu. Přesná data a předpisy nominálních kvót zůstávají otevřené. [ATP90-24](sources.md)
