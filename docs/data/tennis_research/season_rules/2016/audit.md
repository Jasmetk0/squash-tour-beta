# 2016 — závěrečný audit a předávka

Kontrola 2026-12-06. Stav PROZKOUMÁNO s otevřenými mezerami. Všech 20 oblastí v open.md; zdrojová evidence rozdělena podle témat:
- hierarchie, ranking, body, závazky, expirace, Race: rules.md, points.md, ranking.md, finals.md, bonus_pool.md;
- entry, losy, kapacity, seeds: entries_draws.md, grand_slams.md;
- formáty, rozvrh, sankce, finance, licence, GS, věk: scheduling.md, sanctions_eligibility.md, finance.md, licenses_calendar.md, grand_slams.md;
- změny a experimenty: changes.md, olympics.md; zdroje a omezení sources.md.

## Kontroly z uložených tabulek
Programově načteny skutečné Markdown řádky z HEAD před uzavřením, nikoli ručně přepsané hodnoty:
| Kontrola | Výsledek |
|---|---|
| 11 main kvót min DA + max WC/SE a max DA + min WC/SE | 11/11 |
| 6 Q řádků DA+WC=Q size; postupy × 2^kol=Q size | 6/6 |
| 3 seed geometrie: 8/16/32 jedinečných slotů, uvnitř 32/64/128 | 3/3 |
| 10 Challenger singles fondů, výplatní součet po kolech | 10/10 |
| 12 bonusových řádků, nižší = 80 % vyšší | 12/12 |
| Bonusový součet nižší/vyšší | 7200000 / 9000000 USD |

O: počet ATP 250 Q zápasů 16−4=12, oproti 2015 32−4=28. ATP Finals max 3×200+400+500=1500; Challenger Finals normativní 3×15+30+50=125, ale bez konané edice. GS main 104+16+8=128, Q 119+9=128; Rio nominální 56+6+2=64 (původní O1), jednotlivé pozdější vstupy neověřeny. Matematická konzistence není důkaz pravdivosti všech vstupních údajů. CI stávajícího registru nekontroluje historickou správnost sezonních pravidel.

## Meziroční a vnitrosezonní hranice
- 2016: žádné nové DC body, ale historická expirace nejméně jednoho doloženého výsledku až 28.11.2016; úplná instrukce N.
- Q 250 16 místo 32; advance entry. Alternate sign-in 18:00 až od 4.7.2016, nikoli od 1.1.; DA finalizace 21:00.
- Challenger Finals: existence normy neprokazuje konanou edici; dobový tisk potvrzuje nekonání.
- 2016 nové lékařské požadavky, Masters věk 30, vyšší Futures finanční hladina, bez Challenger entry fee, FX čtvrtletně.
- 2017 ohlášené změny zůstávají budoucími, nikoli účinnými v roce 2016: opakované withdrawal a Challenger předfinancování; další Futures minimum.
- Přesný seznam rozdílů v changes.md, ne úplný právní diff.

## Analytická předávka (O)
Rozlišit účinnost a publikaci, historický bodový ledger a nové awardy, typ eventu a jeho skutečnou existenci, časy entry/alternate/DA/los, schválené emergency substitution a kompenzace bez bodů, prioritu WC/SE/LL, národní kvóty a olympijskou způsobilost odděleně od ATP rankingu, jednotlivé druhy sankcí a odvolání, měnovou základnu před FX úpravou. Pro event bez historického důkazu nevyplňovat moderní default. Výjimky z pravidla držet s datem a autoritou. Žádné rozhodnutí o squash implementaci.

Další profil 2017 ve stejném Draft PR: přednost ranking/commitment, aktualizovaná Futures tabulka, změny Challenger Finals a Next Gen Finals; samostatná dobová verifikace, ne kopie 2016.

Dodatečná kontrola bodových footnotes: R v ATP 250 Q při main >32 (5 v A1 a C8, 10 v A5), bez obrazového potvrzení. Hodnota 5 v tabulce je označena R; neuzavřený rozpor není chyba matematických kontrol ani ověřená změna předpisu.
