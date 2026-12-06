# 2015 — otevřená rešerše

Stav ROZPRACOVÁNO. Neověřená hodnota není nula ani moderní default.

| Oblast zadání | Stav | Konkrétní další krok |
|---|---|---|
| 1 kategorie | částečně D | ověřit kapitolu I a oficiální seznam kategorií/licencí; počty podle dobového kalendáře |
| 2 algoritmus | částečně D | ranking.md dokládá §9.03 C–F; ověřit absolutní remízu, zaokrouhlení PR, přesnou aplikaci výjimky a trvání sankčních nul |
| 3 bodové tabulky | částečně D | s.196 a Davis Cup doplněny v points.md; ověřit obraz tabulky, detail nižších Q a expiraci Davis Cup bonusů; 40000 bez H není v dobovém §9.02 standardně způsobilé |
| 4 závazky/bonusy | částečně D | ranking.md a bonus_pool.md doplněny; ověřit rozpor data výplaty, přesnou aplikaci úplné výjimky a pozdější revize |
| 5 perioda/expirace | částečně D | §9.01 doloženo v ranking.md; ověřit skutečný kalendář vydání, rollover a případné odchylky |
| 6 Race/Finals | částečně D | §4.01 a §4.03 doplněny v finals.md; ověřit průběžný Race, WC referenční ranking a pozdější revize |
| 7 entry | částečně D | úplný §7.03–04 v lednu/červenci/září, Masters/500 Q advance deadlines a cutoff, automatické vstupy |
| 8 vstupy | částečně D | §7.10/12/20: SE způsobilé kategorie, WC limity, LL pořadí, změny během roku |
| 9 los | částečně D | §7.14–20: počty seedů, sloty, Q a LL sign-in, přesuny seedů po odhlášení |
| 10 draw | částečně D | §7.08 E tabulky Q kapacit a WC, GS konkrétní kvóty, výjimky podle edition profilů číst pouze selektivně |
| 11 formáty | částečně D | §7.24 ATP singles a tiebreaky; GS 2015 event factsheets (AO/RG/WIM/USO rozhodující set, Wimbledon Q BO5); Finals RR doložen v finals.md |
| 12 scheduling | N | §7.11/21, G1 I.T,W,X: deadlines draw, minimum rest, nominální pořadí |
| 13 penalizace | částečně D | §9.03 C a §1.09 doloženy; extrahovat §7.05 a §8: withdrawal/late/no-show, peněžní pokuty a procesní lhůty |
| 14 finance | částečně D | bonus_pool.md doplněn; kapitola III a Exhibit J, prize-money tier minima, procenta podle draw a měny |
| 15 licence | N | kapitola I, podmínky sanction/relocation, 2015 kalendář a změny kategorií |
| 16 GS | částečně D | G1 I.Z s.23–33 detail DA/PR/Q/LL, seeds a BYE, jednotlivá pravidla |
| 17 věk | částečně D | kompletní §7.02, časový interval věkových limitů a výjimky |
| 18 změny | částečně D | 2014 rulebook, porovnat s lednovým, červencovým a zářijovým zněním; data účinnosti jednotlivých dodatků |
| 19 experimenty | částečně D | další A3 notices, nezaměňovat dobovou výjimku s nominální normou |
| 20 analýza | částečně O | doplnit historické edge cases po dokončení evidence; žádná implementace |

Priorita: nyní dostupný souvislý indexovaný lednový ATP rulebook použít pro vstupy, LL, seeds, scheduling a finance; obrazové ověření stále chybí. Nové soubory nejsou součástí ověření historické pravdivosti stávajícím research.py.

## Stav po třetím bloku
Oblasti 7–10: podstatně doplněny v entries_draws.md. Zbývá přesná slotová tabulka §7.16, úplné priority shodných rankingů, detail vacancy před Q, regiony SE a GS vlastní vstupy/LL. Starší položky inventury číst s tímto doplněním. Další priorita: Grand Slam předpis, plánování a zápasové formáty §7.21–24, finance a licence. Obrazový audit ATP PDF nadále N.

## Stav po čtvrtém bloku
Oblasti 9, 10, 11, 12, 16 rozšířeny v grand_slams.md a scheduling.md; GS seed sloty vizuálně ověřeny. Zbývají ATP seed sloty, GS PR detail, primární eventové Q formáty AO/RG/WIM, některé scheduling výjimky, konkrétní peněžní sankce, věkové výjimky, finance a licence. Priorita dalšího bloku: kapitoly I–III/VIII a Exhibit J; poté audit 2014→2015 a uzavření inventury. 2015 stále rozpracováno.

## Stav po pátém bloku
Oblasti 13–15 a 17 mají doložené jádro v sanctions_eligibility.md, finance.md a licenses_calendar.md. Oblast 12 navíc Exhibit K. Zbývá úplné §8.03 J/K (zejména Masters waiver/appeal), ověření ročních počítadel, věkové období, dobové Bylaws a převody licencí, kompletní ATP finanční rozpisy podle kategorií, obrazový audit Challenger tabulky (všech 10 řádků prošlo aritmetickou kontrolou), rozpor 48-draw 250 Q v Exhibit K a konflikt §8.03 I.2 / §7.05 D.2. Priorita: závěrečný audit všech 20 oblastí, cílená kontrola 2014 a 2015 ranking/entry tabulek a explicitní evidence všech zbývajících mezer; teprve poté označit prozkoumanou sezonu. CI nepokrývá historickou správnost.
