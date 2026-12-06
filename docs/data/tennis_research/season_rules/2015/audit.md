# 2015 — závěrečný audit a předávka

Datum kontroly 2026-12-06. Stav PROZKOUMÁNO s otevřenými mezerami. Přehled všech 20 oblastí a jejich konkrétní nedostatky v open.md. Rozsah pouze historický mužský tenis. Kontrolní vazby:
- hierarchie, hlavní ranking, body, závazky, expirace, Race: rules.md, ranking.md, points.md, finals.md, bonus_pool.md;
- entry, vstupní statusy, los, kapacity: entries_draws.md a grand_slams.md;
- formáty, rozvrh, sankce, finance, licence, GS, věk: scheduling.md, sanctions_eligibility.md, finance.md, licenses_calendar.md, grand_slams.md;
- změny a experimenty: changes.md; zdroje a omezení: sources.md.

## Kontroly odvozených hodnot (nikoli ověření všech historických předpokladů)
- Hlavní nominal entry kvóty: při max SE a případné extra WC zvolit min DA, při nulovém SE a základní WC max DA. Součty pro M1000 48/56/96, ATP 500 32/48/56, ATP 250 28/32/48/56, Challenger 32 odpovídají nominálním kapacitám.
- Q počet přijatých minus počet postupujících odpovídá zápasům plného knockout Q: 16→4 =12, 24→6 =18, 28→7 =21, 48→12 =36, 32→4 =28, GS 128→16 =112.
- BYE = bracket kapacita minus nominal main účastníci; 28/32/48/56/96 → 4/0/16/8/32. Sloty seedů ATP ověřeny na jedinečnost a rozsah (8/16/32).
- Finals maximum 3×200+400+500=1500; Challenger Finals 3×15+30+50=125; Davis Cup 2×(40+65+70+75)+125=625.
- 10 Challenger prize-money řádků aritmeticky konzistentních (finance.md). Není to obrazový audit.
- Q geometrie a Exhibit K nejsou ve všech případech konzistentní; neuzavřený rozpor zůstává v open.md.
- Úplný 2014 rulebook nedostupný, sekundární porovnání v changes.md. ATP obrazový audit jen částečný; GS obrazová kontrola u vybraných stran.

## Analytická předávka pro budoucí simulaci (O; bez rozhodnutí o squash)
Potřebné nezávislé datové dimenze: efektivní interval pravidla i uvnitř sezony; autorita soutěže; disciplinární a rankingový ledger; závazková skupina a datum jejího vzniku; uvolnitelnost rankingového slotu; období a zánik výsledku; entry snapshot, seed snapshot a PR; rezervovaná kapacita vs skutečné obsazení; pozice v bracketu a BYE; okamžik vacancy a LL priority; turnajový plán vs skutečný průběh; podmínky hry a match formát; nominální odměna vs hráčský fond, měna a hospitality. Neřešit neznámou historickou hodnotu fiktivním výchozím nastavením. Udržovat zdrojovou stopu i při pozdější agregaci.

## Další sezona
2016 je další logický profil v tomto PR. Priorita: primární rulebook kapitoly I, IV, VII, IX a dokument změn; explicitní meziroční diff a přechod Davis Cup výsledků, nikoli kopie 2015 bez ověření. Rozsah dalších chatů (1990–2014, Challenger, ITF) zůstává nedotčen.
