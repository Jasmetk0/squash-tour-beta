# §32 · Historické odhady specifikace a aktuální auditní metrika

M6435–6589 (v21–65 metodická historie, 7 nadpisů). **Žádný údaj této kapitoly není procento naprogramování ani známý jmenovatel Masteru.** Auditní ID se zde nepřidělují; jde o metodickou evidenci, ne samostatné produktové funkce. Historické odhady a staré PAQ počty zachovávají význam okamžiku vzniku. Dnešní scope: [§31](chapter_31.md), D01/D06/D07 a [pre-alpha přehled](prealpha_playability.md).

- M6435–6495: v64 výslovně odmítá tehdejší neověřený odhad 25–35 % kódu. Historie v21–63 dokumentuje přibývající rozhodnutí, nikoli implementační průchody. Např. v38 ještě otevřený okamžik přepnutí Viewer Branch, v50 již Save; v44 Week Tournament Lock později v70 nahrazen skutečnou dostupností. Číst novější detailní kontrakt.
- §32.2: váhy 12 oblastí sečteny z M: 100 %. Vážené hodnoty dle sloupců **82,25 / 10,77 / 5,02 / 1,96 %**; zaokrouhlení v §32.3 82/11/5/2 je aritmeticky konzistentní (98 % témat otevřeno; 82 + 0,5×11 ≈ 88 %), ale vstupy jsou odhady známé specifikace, nikoli měření implementace.
- §32.4 historický odhad celé budoucí vize 40/15/19/26 % výslovně bez známého jmenovatele. Nepoužívat jako readiness první PA nebo procento objemu kódu.
- §32.5–6 známé mezery a pracovní intervaly 140–240 pojmenovaných a 170–290 ještě nepojmenovaných otázek nejsou počty dnešních MA; historických 48/109 PAQ ve v63 je později aktualizováno. Všech 157 PAQ, 69 OQ, 88 provisional a 411 souhrnných bodů má vlastní mapu a není přičítáno k MA. Uzavření rozhodnutí není důkaz změny programu.

## Reprodukovatelný odečet všech dosud zapsaných atomických řádků

23.12. 16:39 CET, audit head 81da04e1000399ee0ff3a7aff34ee5be3a825fdf. Kontrola všech chapter_*.md: 6 143 řádků se sedmi buňkami, 6 143 unikátních MA; O/X souhlasí mezi B/C. 2 961 z původních osmi úplně inventarizovaných kapitol + 3 182 nových v dílčích kapitolách. E = 6 143 − 541 UNDECIDED − 9 SUPERSEDED = **5 593 účinných zapsaných řádků**.

| Stav | B | C |
|---|---:|---:|
| IMPLEMENTED & VERIFIED | 305 | 263 |
| IMPLEMENTED | 658 | 614 |
| PARTIAL | 2 080 | 2 264 |
| INCORRECT | 135 | 125 |
| NOT IMPLEMENTED | 552 | 546 |
| NOT YET AUDITED | 1 863 | 1 781 |
| UNDECIDED | 541 | 541 |
| SUPERSEDED | 9 | 9 |
| Posouzeno na zapsaném účinném vzorku | 3 730 | 3 812 |

Jde o počet nezávislých auditních řádků, **ne velikost chyby, počet bugů, procento code completion ani vážené PA skóre**. Obsahuje i dlouhodobý scope. Ne všechny tematické průřezy jsou kompletní; dosud nelze určit celý denominator. C méně V neznamená automaticky horší engine: stav vyžaduje důkaz přesné verze, generická vs nativní cesta se liší. Samostatná procenta osmi úplně inventarizovaných kapitol v README/indexu se nemění.

**PROPOSAL-32-001 (názor auditora):** pro koordinátora použít místo jediného skóre 4 oddělené metriky: rozhodnutost kontraktu, zmapování/audit nezávislých požadavků, počet doložených funkčních end-to-end gates, a P0/P1 otevřené sportovní/regresní blokery. Teprve úplná atomizace a sjednocení scope umožní odhadovat váženou implementační zralost. Kalibrační metriky (D08) nejsou ekvivalent nerealizovaného sportovního workflow.
