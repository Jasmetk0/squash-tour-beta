# Inventura historických a budoucích turnajových edic — od 1990

**Stav k 1. 12. 2026.** Úplná pracovní fronta podle dosavadního kanonického soupisu ATP a rozsahu schváleného vlastníkem. Navazuje na [hlavní rešeršní registr](REAL_TENNIS_TOURNAMENT_REGISTER.md). Nejde o nový sportovní profil, ověření všech detailů ani o převod do enginu.

## Souhrn

- 2553 historických edic k rešerši podle dosavadního soupisu (2406 ATP + 147 Grand Slamů; 2026 stále předběžný snapshot). 293 HOTOVO, 20 ROZPRACOVÁNO, 2240 NEZAHÁJENO; zbývá 2260 historických profilů.
- 64 identifikovaných budoucích edic: 1 v roce 2026, 60 v roce 2027, 3 ATP Finals 2028–2030. Dále 2 předběžné záznamy mimo jmenovatel: ATP 250 TBD 2027 a nový saúdský Masters nejdříve 2028. Budoucí záznamy nezhoršují historickou dokončenost. Soupis po roce 2027 je otevřený a neúplný.
- 25 známých nekonaných edic (24 ATP + Wimbledon 2020). Celkem 2644 řádků: 2553 historických + 64 budoucích + 2 předběžné + 25 nekonaných. Nekonané nejsou ve jmenovateli sportovní rešerše.
- 37 historických sezon a otevřený horizont budoucích edic do 2030, jedna řádka na zdrojový rok + stabilní ID; nejisté sloty mají pouze referenční klíč, nikoli produkční ID. Týmové soutěže, OH, Grand Slam Cup, Challenger, ITF a čtyřhra mimo rozsah. Next Gen Finals zůstávají výslovnou výjimkou.

## Jak číst inventuru

Stav rešerše je **výhradně stav hlavního registru v tomto PR**, nikoli stav ostatních PR nebo enginu. HOTOVO znamená nominální rozsah podle jeho devíti oblastí; ne absolutní úplnost všech podkladů. NEZAHÁJENO znamená bez samostatného profilu v tomto registru, ne bez jakýchkoli existujících zdrojů. Při dalším doplnění registru synchronizovat stav příslušného řádku podle klíče rok + ID a přepočítat souhrn. Žádné položky neslučovat jen podle názvu města (např. dvě historické edice v Tokiu nebo Sydney).

**BUDOUCÍ** = identifikovaná oficiálně oznámená edice, která ještě neproběhla; datum nebo město mohou být TBD. **PŘEDBĚŽNÉ** = nepojmenovaný slot nebo podmíněný záměr, který dosud nezakládá definitivní edici. U budoucích lze sbírat publikované plány, ale nezapočítávat je do historické míry dokončení. Po konání ověřit skutečný stav, převést do historické fronty bez duplikace a zachovat již získané plánované podklady. Při každém novém oficiálním kalendáři rozšířit horizont; nevytvářet automaticky opakované turnaje pro dosud nepublikované roky.

Sloupec označení slouží k identifikaci: přednost má název profilu nebo doložené město daného roku; [alias] je název ze zdrojového registru sérií, **nikoli tvrzení o dobovém sponzorovi nebo místě**. Pomlčka ve městě značí, že tento export nepoužívá neověřený hostitelský údaj z jiného roku. Samotné stabilní ID není dobový název. Kalendářní okno je původní ATP archive event window, nikoli termíny kvalifikace ani jednotlivých kol. Grand Slam termíny zde záměrně nedoplňujeme; předmětem tohoto kroku je pouze identifikace edic. Datum známých nekonaných edic se nevymýšlí. Řádky ATP se řadí podle zdrojového začátku, Grand Slamy jsou zvlášť na konci každé sezony, ne jako tvrzení o chronologii vůči ATP.

## Provenience a hranice

- Zdrojová [historická kalendářní reference](../ATP_TOUR_1990_2026_HISTORICAL_CALENDAR_REFERENCE.md), [schválený rozsah a postup](../ATP_TOUR_W52_CHRONOLOGICAL_BACKLOG.md). Snapshot souborů čtených z buuk: `calendar_dates_v1.json` blob `026bb1cb25ab897a38c92e38ebb8242a80f7f640`, `seasons_1990_2026.json` blob `ebc16cb2b82ec50844ddbc2a615b6b8e0f768e94`, `series.json` blob `998a96208a13b39d138db75250f054a074df6a5a`, vše v `config/reference_packages/atp_tour_1990_2026/`. Inventura přebírá jejich již zreconciliovaný ATP archive census; není novým nezávislým auditem všech 37 ročních kalendářů.
- Stav profilů: hlavní registr na commitu `45e981b38ce73df35050ecd2819838b04bd7e817`, blob `32cdb465fa999f45ec92040f1872322ae316aa20`. Všechny jeho řádky byly jednoznačně přiřazeny k inventuře; Marseille = lyon, Lyon 2024 = lyon_old, Montreal = canadian_open, Antwerp = brussels; Adelaide 1990 = brisbane a Wellington 1990 = wellington_1992. Žádný řádek profilu nezůstal bez klíče.
- Grand Slamy: čtyři série pro každý zdrojový rok; [oficiální potvrzení zrušení Wimbledonu 2020](https://www.usopen.org/en_US/news/articles/2020-04-01/2020_wimbledon_canceled_due_to_covid19_pandemic_atp_and_wta_suspension_extends_to_july.html). Roční ATP archive uveden níže; detailní Grand Slam ověřování zůstává ve frontě.
- 2026: všech 56 ATP edic je převzato z předběžného publikovaného kalendářního snapshotu, ne potvrzeno jako dokončené výsledky. [Next Gen Finals 9.–13. 12. 2026](https://www.nextgenatpfinals.com/en/event/overview) jsou k datu inventury budoucí. [Oficiální přehled 2026](https://www.atptour.com/en/news/what-is-the-2026-atp-tour-calendar) uvádí také nepojmenovaný ATP250 slot 8.–14. 11. (TBD); identita ani uskutečnění nejsou doloženy a tento slot **není započítán**. Zůstává úkolem závěrečné inventury 2026, bez umělého ID. Přímé otevření aktuálního ATP archive 2026 vracelo 403; indexovaný záznam a oficiální Next Gen stránka byly dostupné. Po skončení sezony revidovat jmenovatel a finální kalendář.

**Aktualizace pokrytí:** Madrid 2025 dokončen v registru na commitu `c3fd6f3b5962aab88c302bbb0b9d423063d101f2`; původní inventurní snapshot provenience výše zachován.

**Aktualizace pokrytí:** Rome 2025 dokončen v registru na commitu `c7605a610739a5cbd2477aee01353304ceb5e8b4`.

**Aktualizace pokrytí:** Hamburg 2025 rozpracován (E otevřeno) na commitu `ed8df720cd1e84a8628fe66f7ea1eb58b3568f86`.

**Aktualizace pokrytí:** Geneva 2025 dokončen v registru na commitu `1ec28120f00906276f8fdb5d0f09e616d1fc0de1`.

**Aktualizace pokrytí:** Stuttgart 2025 dokončen v registru na commitu `b21da51045b0d0877da23126a5b4db473d50e920`.

**Aktualizace pokrytí:** 's-Hertogenbosch 2025 dokončen v registru na commitu `32174b4cd724c99b98440233c07d63f5457cc9f1`; Stuttgart25 upřesněna NG výjimka bez změny stavu.

**Aktualizace pokrytí:** Halle 2025 dokončen v registru na commitu `1792f6e9009c709a794d8b37940948b6ffdcaddc`.

**Aktualizace pokrytí:** Queen's 2025 dokončen v registru ve stejném atomickém commitu jako tato změna inventury; původní ATP Q finanční tabulka otevřený doplněk.

**Aktualizace pokrytí:** Mallorca 2025 dokončena v registru ve stejném atomickém commitu jako tato změna inventury; oba finanční rozpisy primární vizuálně.

**Aktualizace pokrytí:** Eastbourne 2025 dokončen v registru ve stejném atomickém commitu jako tato změna inventury; Q finanční originál zůstává otevřený doplněk.

**Aktualizace pokrytí:** Båstad 2025 dokončen v registru ve stejném atomickém commitu jako inventura; Q finanční originál zůstává otevřený doplněk.

**Aktualizace pokrytí:** Gstaad 2025 dokončen v registru ve stejném atomickém commitu jako inventura; Main/Q finanční tabulky primární vizuálně.

**Aktualizace pokrytí:** Los Cabos 2025 rozpracován ve stejném atomickém commitu jako inventura; P otevřeno kvůli rozporu ceny finalisty v originálech.

**Aktualizace pokrytí:** Umag 2025 dokončen ve stejném atomickém commitu jako inventura; obě finanční tabulky primární textově. Los Cabos P po opakovaném auditu beze změny stavu.

**Aktualizace pokrytí 2026-11-29:** Kitzbühel 2025 dokončen ve stejném atomickém commitu jako inventura; originální Main acceptance, Main/Q finanční tabulky a osm OOP vizuálně.

**Aktualizace pokrytí 2026-11-29:** Washington 2025 dokončen ve stejném atomickém commitu jako inventura; dva ATP Main vizuálně, Q finanční originál zůstává otevřený doplněk.

**Aktualizace pokrytí 2026-11-29:** Toronto 2025 rozpracováno; eventová výjimka 96S/32Q s jedním kolem potvrzena, B/P otevřeny. Změna atomicky s registrem.

**Aktualizace pokrytí 2026-11-29:** Cincinnati 2025 rozpracováno (P: Q finance), nové 96S/48Q a 14 dnů doloženy. Změna atomicky s registrem.

**Aktualizace pokrytí 2026-11-29:** Winston-Salem 2025 dokončeno; oba originální losy/finance vizuálně, PB/ES pravidlo a skutečné nulové PB doloženy. Změna atomicky s registrem.

**Aktualizace pokrytí 2026-11-29:** Chengdu 2025 dokončeno; oba původní losy/finance a ATP Day1 vizuálně, Main NG a srpnová norma přímo ověřeny. Změna atomicky s registrem.

**Aktualizace pokrytí 2026-11-29:** Hangzhou 2025 dokončeno; původní plán a skutečný rozpis odděleny, Q finance sekundární shoda s P*. Změna atomicky s registrem.

**Aktualizace pokrytí 2026-11-29:** Tokyo 2025 dokončeno; předstartovní i konečné Main/Q, devět OOP a JTA kalendář vizuálně. Změna atomicky s registrem.

**Aktualizace pokrytí 2026-11-29:** Beijing 2025 dokončeno (100. nominální profil); Main a Day1 str.2 vizuálně, Q finance sekundární shoda s P*. Změna atomicky s registrem.

**Aktualizace pokrytí 2026-11-29:** Shanghai 2025 dokončeno; oba Main a původní denní plán vizuálně, Q finance sekundární shoda P*. Změna atomicky s registrem.

**Aktualizace pokrytí 2026-11-29:** Almaty 2025 dokončeno; oba finanční rozpisy primární vizuálně, konečný plán Q bez překrytí Main. Změna atomicky s registrem.

**Aktualizace pokrytí 2026-11-29:** Brussels 2025 dokončeno; původní acceptance a denní plán vizuálně, Q finance sekundární shoda P*. Změna atomicky s registrem.

**Aktualizace pokrytí 2026-11-29:** Stockholm 2025 dokončeno; Main NG a finanční tabulka primární, Q finance sekundární shoda P*. Změna atomicky s registrem.

**Aktualizace pokrytí 2026-11-29:** Basel 2025 dokončeno; oba finanční rozpisy primární, původní listina i ATP losy vizuálně. Změna atomicky s registrem.

**Aktualizace pokrytí 2026-11-29:** Vienna 2025 dokončeno; Main vizuálně, Q finanční tabulka primárně textově a oficiálním preview. Změna atomicky s registrem.

**Aktualizace pokrytí 2026-11-29:** Paris 2025 rozpracováno (8/9; P Q1 6570/6750 EUR). Main a Q originály vizuálně, Q bez finanční tabulky. Změna atomicky s registrem.

**Aktualizace pokrytí 2026-11-29:** Paris 2025 P uzavřeno ve stejném atomickém commitu; Q1 6570 EUR doložena třemi individuálními ATP záznamy a dobovými zdroji.

**Aktualizace pokrytí 2026-11-29:** Miami 2025 P uzavřeno ve stejném atomickém commitu; nominální R32 60400 USD potvrzena individuálním ATP záznamem a předturnajovým rozpisem.

**Aktualizace pokrytí 2026-11-29:** Hamburg 2025 E uzavřeno ve stejném atomickém commitu; předturnajový ATP §7.04 explicitně povoluje ročníkovou LE rezervu, 22 DA+1 LE+1 SE+4 WC+4 Q=32.

**Aktualizace pokrytí 2026-11-29:** Marseille 2024 E* uzavřeno ve stejném atomickém commitu: nominální Q14 DA+2 WC dle jmenné listiny a předpisu; opakovaný press kit rozpor archivován, konečný ATP Q vizuálně ověřen.

**Aktualizace pokrytí 2026-11-29:** P uzavřeno u Auckland 2024/2025, Santiago 2024 a Buenos Aires 2025; konečné ATP Main/Q pro všechny čtyři vizuálně ověřeny přes odkazy archivů. Registr a inventura atomicky synchronizovány.

**Aktualizace pokrytí 2026-11-30:** ATP Finals 2023 dokončeno; nominální 8 DA, 15 uzlů, dobový snapshot, primární body/finance. PDF screenshoty nedostupné. Registr a inventura atomicky synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Next Gen ATP Finals 2023 dokončeno; Day1 pp1–3 vizuálně, 7 DA+1 WC, 15 uzlů, dobové inovace a finance. Všechny 2023 profily zahájeny; čtyři rozpracované. Registr a inventura atomicky synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Adelaide 1 2022 rozpracováno (8/9, P); oba konečné ATP losy vizuálně, předstartovní a konečný finanční plán se liší. Registr a inventura atomicky synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Melbourne 2022 dokončeno; oba konečné ATP losy, Main entry a AO23.12. plán vizuálně; předturnajový denní draft textově. Registr a inventura atomicky synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Adelaide 2 2022 dokončeno; oba konečné ATP losy a finance vizuálně, předturnajové FAQ a dva OOP textově. Registr a inventura atomicky synchronizovány.

## Historické pokrytí po sezonách (bez budoucích edic)

| Rok | ATP | GS | K rešerši | Hotovo | Rozprac. | Nezahájeno | Zbývá | Nekonáno |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1990 | 75 | 4 | 79 | 0 | 2 | 77 | 79 | 0 |
| 1991 | 76 | 4 | 80 | 0 | 0 | 80 | 80 | 0 |
| 1992 | 78 | 4 | 82 | 0 | 0 | 82 | 82 | 0 |
| 1993 | 84 | 4 | 88 | 0 | 0 | 88 | 88 | 0 |
| 1994 | 85 | 4 | 89 | 0 | 0 | 89 | 89 | 0 |
| 1995 | 80 | 4 | 84 | 0 | 0 | 84 | 84 | 0 |
| 1996 | 78 | 4 | 82 | 0 | 0 | 82 | 82 | 0 |
| 1997 | 75 | 4 | 79 | 0 | 0 | 79 | 79 | 0 |
| 1998 | 74 | 4 | 78 | 0 | 0 | 78 | 78 | 0 |
| 1999 | 66 | 4 | 70 | 0 | 0 | 70 | 70 | 0 |
| 2000 | 65 | 4 | 69 | 0 | 0 | 69 | 69 | 0 |
| 2001 | 65 | 4 | 69 | 0 | 0 | 69 | 69 | 0 |
| 2002 | 62 | 4 | 66 | 0 | 0 | 66 | 66 | 0 |
| 2003 | 63 | 4 | 67 | 0 | 0 | 67 | 67 | 0 |
| 2004 | 63 | 4 | 67 | 0 | 0 | 67 | 67 | 0 |
| 2005 | 63 | 4 | 67 | 0 | 0 | 67 | 67 | 0 |
| 2006 | 63 | 4 | 67 | 0 | 0 | 67 | 67 | 0 |
| 2007 | 62 | 4 | 66 | 0 | 0 | 66 | 66 | 0 |
| 2008 | 61 | 4 | 65 | 0 | 0 | 65 | 65 | 1 |
| 2009 | 61 | 4 | 65 | 0 | 0 | 65 | 65 | 0 |
| 2010 | 61 | 4 | 65 | 0 | 0 | 65 | 65 | 0 |
| 2011 | 61 | 4 | 65 | 0 | 0 | 65 | 65 | 0 |
| 2012 | 61 | 4 | 65 | 0 | 0 | 65 | 65 | 0 |
| 2013 | 61 | 4 | 65 | 0 | 0 | 65 | 65 | 0 |
| 2014 | 60 | 4 | 64 | 0 | 0 | 64 | 64 | 0 |
| 2015 | 62 | 4 | 66 | 0 | 0 | 66 | 66 | 0 |
| 2016 | 62 | 4 | 66 | 0 | 0 | 66 | 66 | 0 |
| 2017 | 64 | 4 | 68 | 0 | 0 | 68 | 68 | 0 |
| 2018 | 64 | 4 | 68 | 0 | 0 | 68 | 68 | 0 |
| 2019 | 63 | 4 | 67 | 0 | 0 | 67 | 67 | 0 |
| 2020 | 29 | 3 | 32 | 0 | 0 | 32 | 32 | 13 |
| 2021 | 58 | 4 | 62 | 0 | 0 | 62 | 62 | 7 |
| 2022 | 65 | 4 | 69 | 57 | 2 | 10 | 12 | 4 |
| 2023 | 62 | 4 | 66 | 62 | 4 | 0 | 4 | 0 |
| 2024 | 62 | 4 | 66 | 65 | 1 | 0 | 1 | 0 |
| 2025 | 57 | 4 | 61 | 60 | 1 | 0 | 1 | 0 |
| 2026 | 55 | 4 | 59 | 49 | 10 | 0 | 10 | 0 |
| **Celkem** | **2406** | **147** | **2553** | **293** | **20** | **2240** | **2260** | **25** |

Next Gen Finals 2026 je níže v ročníku 2026 jako BUDOUCÍ, nikoli v historickém součtu.

## Seznam jednotlivých edic

### 1990

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=1990) · 79 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | [Adelaide](REAL_TENNIS_TOURNAMENT_REGISTER.md#adelaide-1990) | Adelaide | World Series | 1990-01-01 – 1990-01-07 | ROZPRACOVÁNO |
| `wellington_1992` | [Wellington](REAL_TENNIS_TOURNAMENT_REGISTER.md#wellington-1990) | Wellington | World Series | 1990-01-01 – 1990-01-07 | ROZPRACOVÁNO |
| `auckland` | Auckland | Auckland | World Series | 1990-01-08 – 1990-01-14 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | World Series | 1990-01-08 – 1990-01-14 | NEZAHÁJENO |
| `dallas` | San Francisco | San Francisco | World Series | 1990-02-05 – 1990-02-11 | NEZAHÁJENO |
| `maceio_1992` | Guarujá | Guarujá | World Series | 1990-02-05 – 1990-02-11 | NEZAHÁJENO |
| `sofia` | Milan | Milan | World Series | 1990-02-05 – 1990-02-11 | NEZAHÁJENO |
| `brussels_championship_1992` | Brussels | Brussels | Championship Series | 1990-02-12 – 1990-02-18 | NEZAHÁJENO |
| `toronto_indoor_1990` | Toronto | Toronto | Championship Series | 1990-02-12 – 1990-02-18 | NEZAHÁJENO |
| `philadelphia_1998` | Philadelphia | Philadelphia | Championship Series | 1990-02-19 – 1990-02-25 | NEZAHÁJENO |
| `stuttgart_indoor_feb_1995` | Stuttgart | Stuttgart | Championship Series | 1990-02-19 – 1990-02-25 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | World Series | 1990-02-26 – 1990-03-04 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | World Series | 1990-02-26 – 1990-03-04 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Championship Series Single Week | 1990-03-05 – 1990-03-11 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | World Series | 1990-03-05 – 1990-03-11 | NEZAHÁJENO |
| `miami` | Key Biscayne | Key Biscayne | Championship Series Single Week | 1990-03-16 – 1990-03-25 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | World Series | 1990-04-02 – 1990-04-08 | NEZAHÁJENO |
| `orlando_1991` | Orlando | Orlando | World Series | 1990-04-02 – 1990-04-08 | NEZAHÁJENO |
| `rio_carpet_1990` | Rio de Janeiro | Rio de Janeiro | World Series | 1990-04-02 – 1990-04-08 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | Championship Series | 1990-04-09 – 1990-04-15 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | Championship Series | 1990-04-09 – 1990-04-15 | NEZAHÁJENO |
| `hong_kong` | Nice | Nice | World Series | 1990-04-16 – 1990-04-22 | NEZAHÁJENO |
| `seoul_1996` | Seoul | Seoul | World Series | 1990-04-16 – 1990-04-22 | NEZAHÁJENO |
| `hong_kong_salem_2002` | Hong Kong | Hong Kong | World Series | 1990-04-23 – 1990-04-29 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Championship Series Single Week | 1990-04-23 – 1990-04-29 | NEZAHÁJENO |
| `madrid_clay_1994` | Madrid | Madrid | World Series | 1990-04-30 – 1990-05-06 | NEZAHÁJENO |
| `munich` | Munich | Munich | World Series | 1990-04-30 – 1990-05-06 | NEZAHÁJENO |
| `singapore_march_1992` | Singapore | Singapore | World Series | 1990-04-30 – 1990-05-06 | NEZAHÁJENO |
| `birmingham_1994` | Kiawah Island | Kiawah Island | World Series | 1990-05-07 – 1990-05-13 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Championship Series Single Week | 1990-05-07 – 1990-05-13 | NEZAHÁJENO |
| `rome` | Rome | Rome | Championship Series Single Week | 1990-05-14 – 1990-05-20 | NEZAHÁJENO |
| `umag` | Umag | Umag | World Series | 1990-05-14 – 1990-05-20 | NEZAHÁJENO |
| `bologna_1998` | Bologna | Bologna | World Series | 1990-05-21 – 1990-05-27 | NEZAHÁJENO |
| `florence_1994` | Florence | Florence | World Series | 1990-06-11 – 1990-06-17 | NEZAHÁJENO |
| `queens_club` | London | London | World Series | 1990-06-11 – 1990-06-17 | NEZAHÁJENO |
| `s_hertogenbosch` | Rosmalen | Rosmalen | World Series | 1990-06-11 – 1990-06-17 | NEZAHÁJENO |
| `eastbourne` | Manchester | Manchester | World Series | 1990-06-18 – 1990-06-24 | NEZAHÁJENO |
| `poertschach_2008` | Genoa | Genoa | World Series | 1990-06-18 – 1990-06-24 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | World Series | 1990-07-09 – 1990-07-15 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | World Series | 1990-07-09 – 1990-07-15 | NEZAHÁJENO |
| `newport` | Newport | Newport | World Series | 1990-07-09 – 1990-07-15 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | Championship Series | 1990-07-16 – 1990-07-22 | NEZAHÁJENO |
| `washington` | Washington | Washington | Championship Series | 1990-07-16 – 1990-07-22 | NEZAHÁJENO |
| `belgrade_2012` | Hilversum | Hilversum | World Series | 1990-07-23 – 1990-07-29 | NEZAHÁJENO |
| `canadian_open` | Toronto | Toronto | Championship Series Single Week | 1990-07-23 – 1990-07-29 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | World Series | 1990-07-30 – 1990-08-05 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | World Series | 1990-07-30 – 1990-08-05 | NEZAHÁJENO |
| `san_remo_1990` | San Remo | San Remo | World Series | 1990-07-30 – 1990-08-05 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Championship Series Single Week | 1990-08-06 – 1990-08-12 | NEZAHÁJENO |
| `prague_1999` | Prague | Prague | World Series | 1990-08-06 – 1990-08-12 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | Championship Series | 1990-08-13 – 1990-08-19 | NEZAHÁJENO |
| `new_haven_1998` | New Haven | New Haven | Championship Series | 1990-08-13 – 1990-08-19 | NEZAHÁJENO |
| `san_marino_2000` | San Marino | San Marino | World Series | 1990-08-20 – 1990-08-26 | NEZAHÁJENO |
| `schenectady_1994` | Schenectady | Schenectady | World Series | 1990-08-20 – 1990-08-26 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | World Series | 1990-08-20 – 1990-08-26 | NEZAHÁJENO |
| `bordeaux_1995` | Bordeaux | Bordeaux | World Series | 1990-09-10 – 1990-09-16 | NEZAHÁJENO |
| `cologne_1992_clay` | Geneva | Geneva | World Series | 1990-09-10 – 1990-09-16 | NEZAHÁJENO |
| `basel` | Basel | Basel | World Series | 1990-09-24 – 1990-09-30 | NEZAHÁJENO |
| `brisbane_autumn_1992` | Brisbane | Brisbane | World Series | 1990-09-24 – 1990-09-30 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | World Series | 1990-09-24 – 1990-09-30 | NEZAHÁJENO |
| `athens_1994` | Athens | Athens | World Series | 1990-10-01 – 1990-10-07 | NEZAHÁJENO |
| `sydney_indoor_1994` | Sydney | Sydney | Championship Series | 1990-10-01 – 1990-10-07 | NEZAHÁJENO |
| `toulouse_2000` | Toulouse | Toulouse | World Series | 1990-10-01 – 1990-10-07 | NEZAHÁJENO |
| `berlin_1991` | Berlin | Berlin | World Series | 1990-10-08 – 1990-10-14 | NEZAHÁJENO |
| `tel_aviv_1996` | Tel Aviv | Tel Aviv | World Series | 1990-10-08 – 1990-10-14 | NEZAHÁJENO |
| `tokyo_indoor_1995` | Tokyo | Tokyo | Championship Series | 1990-10-08 – 1990-10-14 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | World Series | 1990-10-15 – 1990-10-21 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | World Series | 1990-10-15 – 1990-10-21 | NEZAHÁJENO |
| `sao_paulo_1993` | São Paulo | São Paulo | World Series | 1990-10-22 – 1990-10-28 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | Championship Series Single Week | 1990-10-22 – 1990-10-28 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Championship Series Single Week | 1990-10-29 – 1990-11-04 | NEZAHÁJENO |
| `itaparica_1990` | Itaparica | Itaparica | World Series | 1990-11-05 – 1990-11-11 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | World Series | 1990-11-05 – 1990-11-11 | NEZAHÁJENO |
| `wembley_1990` | Wembley | Wembley | World Series | 1990-11-05 – 1990-11-11 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Frankfurt | ATP Finals | 1990-11-12 – 1990-11-18 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 1991

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=1991) · 80 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | World Series | 1990-12-31 – 1991-01-06 | NEZAHÁJENO |
| `wellington_1992` | Wellington | Wellington | World Series | 1990-12-31 – 1991-01-06 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | World Series | 1991-01-07 – 1991-01-13 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | World Series | 1991-01-07 – 1991-01-13 | NEZAHÁJENO |
| `dallas` | San Francisco | San Francisco | World Series | 1991-02-04 – 1991-02-10 | NEZAHÁJENO |
| `maceio_1992` | Guarujá | Guarujá | World Series | 1991-02-04 – 1991-02-10 | NEZAHÁJENO |
| `sofia` | Milan | Milan | World Series | 1991-02-04 – 1991-02-10 | NEZAHÁJENO |
| `brussels_championship_1992` | Brussels | Brussels | Championship Series | 1991-02-11 – 1991-02-17 | NEZAHÁJENO |
| `philadelphia_1998` | Philadelphia | Philadelphia | Championship Series | 1991-02-11 – 1991-02-17 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | Championship Series | 1991-02-18 – 1991-02-24 | NEZAHÁJENO |
| `stuttgart_indoor_feb_1995` | Stuttgart | Stuttgart | Championship Series | 1991-02-18 – 1991-02-24 | NEZAHÁJENO |
| `chicago_1991` | Chicago | Chicago | World Series | 1991-02-25 – 1991-03-03 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | World Series | 1991-02-25 – 1991-03-03 | NEZAHÁJENO |
| `copenhagen_2003` | Copenhagen | Copenhagen | World Series | 1991-03-04 – 1991-03-10 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Championship Series Single Week | 1991-03-04 – 1991-03-10 | NEZAHÁJENO |
| `miami` | Key Biscayne | Key Biscayne | Championship Series Single Week | 1991-03-15 – 1991-03-24 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | World Series | 1991-04-01 – 1991-04-07 | NEZAHÁJENO |
| `hong_kong_salem_2002` | Hong Kong | Hong Kong | World Series | 1991-04-01 – 1991-04-07 | NEZAHÁJENO |
| `orlando_1991` | Orlando | Orlando | World Series | 1991-04-01 – 1991-04-07 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | Championship Series | 1991-04-08 – 1991-04-14 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | Championship Series | 1991-04-08 – 1991-04-14 | NEZAHÁJENO |
| `hong_kong` | Nice | Nice | World Series | 1991-04-15 – 1991-04-21 | NEZAHÁJENO |
| `seoul_1996` | Seoul | Seoul | World Series | 1991-04-15 – 1991-04-21 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Championship Series Single Week | 1991-04-22 – 1991-04-28 | NEZAHÁJENO |
| `singapore_march_1992` | Singapore | Singapore | World Series | 1991-04-22 – 1991-04-28 | NEZAHÁJENO |
| `houston` | Tampa | Tampa | World Series | 1991-04-29 – 1991-05-05 | NEZAHÁJENO |
| `madrid_clay_1994` | Madrid | Madrid | World Series | 1991-04-29 – 1991-05-05 | NEZAHÁJENO |
| `munich` | Munich | Munich | World Series | 1991-04-29 – 1991-05-05 | NEZAHÁJENO |
| `birmingham_1994` | Charlotte | Charlotte | World Series | 1991-05-06 – 1991-05-12 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Championship Series Single Week | 1991-05-06 – 1991-05-12 | NEZAHÁJENO |
| `rome` | Rome | Rome | Championship Series Single Week | 1991-05-13 – 1991-05-19 | NEZAHÁJENO |
| `umag` | Umag | Umag | World Series | 1991-05-13 – 1991-05-19 | NEZAHÁJENO |
| `bologna_1998` | Bologna | Bologna | World Series | 1991-05-20 – 1991-05-26 | NEZAHÁJENO |
| `florence_1994` | Florence | Florence | World Series | 1991-06-10 – 1991-06-16 | NEZAHÁJENO |
| `queens_club` | London | London | World Series | 1991-06-10 – 1991-06-16 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | World Series | 1991-06-10 – 1991-06-16 | NEZAHÁJENO |
| `eastbourne` | Manchester | Manchester | World Series | 1991-06-17 – 1991-06-23 | NEZAHÁJENO |
| `poertschach_2008` | Genoa | Genoa | World Series | 1991-06-17 – 1991-06-23 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | World Series | 1991-07-08 – 1991-07-14 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | World Series | 1991-07-08 – 1991-07-14 | NEZAHÁJENO |
| `newport` | Newport | Newport | World Series | 1991-07-08 – 1991-07-14 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | Championship Series | 1991-07-15 – 1991-07-21 | NEZAHÁJENO |
| `washington` | Washington | Washington | Championship Series | 1991-07-15 – 1991-07-21 | NEZAHÁJENO |
| `belgrade_2012` | Hilversum | Hilversum | World Series | 1991-07-22 – 1991-07-28 | NEZAHÁJENO |
| `canadian_open` | Montreal | Montreal | Championship Series Single Week | 1991-07-22 – 1991-07-28 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | World Series | 1991-07-29 – 1991-08-04 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | World Series | 1991-07-29 – 1991-08-04 | NEZAHÁJENO |
| `san_marino_2000` | San Marino | San Marino | World Series | 1991-07-29 – 1991-08-04 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Championship Series Single Week | 1991-08-05 – 1991-08-11 | NEZAHÁJENO |
| `prague_1999` | Prague | Prague | World Series | 1991-08-05 – 1991-08-11 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | Championship Series | 1991-08-12 – 1991-08-18 | NEZAHÁJENO |
| `new_haven_1998` | New Haven | New Haven | Championship Series | 1991-08-12 – 1991-08-18 | NEZAHÁJENO |
| `schenectady_1994` | Schenectady | Schenectady | World Series | 1991-08-19 – 1991-08-25 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | World Series | 1991-08-19 – 1991-08-25 | NEZAHÁJENO |
| `bordeaux_1995` | Bordeaux | Bordeaux | World Series | 1991-09-09 – 1991-09-15 | NEZAHÁJENO |
| `brasilia_1991` | Brasília | Brasília | World Series | 1991-09-09 – 1991-09-15 | NEZAHÁJENO |
| `cologne_1992_clay` | Geneva | Geneva | World Series | 1991-09-09 – 1991-09-15 | NEZAHÁJENO |
| `basel` | Basel | Basel | World Series | 1991-09-23 – 1991-09-29 | NEZAHÁJENO |
| `brisbane_autumn_1992` | Brisbane | Brisbane | World Series | 1991-09-23 – 1991-09-29 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | World Series | 1991-09-23 – 1991-09-29 | NEZAHÁJENO |
| `athens_1994` | Athens | Athens | World Series | 1991-09-30 – 1991-10-06 | NEZAHÁJENO |
| `sydney_indoor_1994` | Sydney | Sydney | Championship Series | 1991-09-30 – 1991-10-06 | NEZAHÁJENO |
| `toulouse_2000` | Toulouse | Toulouse | World Series | 1991-09-30 – 1991-10-06 | NEZAHÁJENO |
| `berlin_1991` | Berlin | Berlin | World Series | 1991-10-07 – 1991-10-13 | NEZAHÁJENO |
| `tel_aviv_1996` | Tel Aviv | Tel Aviv | World Series | 1991-10-07 – 1991-10-13 | NEZAHÁJENO |
| `tokyo_indoor_1995` | Tokyo | Tokyo | Championship Series | 1991-10-07 – 1991-10-13 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | World Series | 1991-10-14 – 1991-10-20 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | World Series | 1991-10-14 – 1991-10-20 | NEZAHÁJENO |
| `guaruja_1992` | Guarujá | Guarujá | World Series | 1991-10-21 – 1991-10-27 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | Championship Series Single Week | 1991-10-21 – 1991-10-27 | NEZAHÁJENO |
| `buzios_1992` | Búzios | Búzios | World Series | 1991-10-28 – 1991-11-03 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Championship Series Single Week | 1991-10-28 – 1991-11-03 | NEZAHÁJENO |
| `birmingham_indoor_1991` | Birmingham | Birmingham | World Series | 1991-11-04 – 1991-11-10 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | World Series | 1991-11-04 – 1991-11-10 | NEZAHÁJENO |
| `sao_paulo_1993` | São Paulo | São Paulo | World Series | 1991-11-04 – 1991-11-10 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Frankfurt | ATP Finals | 1991-11-12 – 1991-11-17 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 1992

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=1992) · 82 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | World Series | 1991-12-30 – 1992-01-05 | NEZAHÁJENO |
| `wellington_1992` | Wellington | Wellington | World Series | 1991-12-30 – 1992-01-05 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | World Series | 1992-01-06 – 1992-01-12 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | World Series | 1992-01-06 – 1992-01-12 | NEZAHÁJENO |
| `dallas` | San Francisco | San Francisco | World Series | 1992-02-03 – 1992-02-09 | NEZAHÁJENO |
| `maceio_1992` | Maceió | Maceió | World Series | 1992-02-03 – 1992-02-09 | NEZAHÁJENO |
| `sofia` | Milan | Milan | World Series | 1992-02-03 – 1992-02-09 | NEZAHÁJENO |
| `brussels_championship_1992` | Brussels | Brussels | Championship Series | 1992-02-10 – 1992-02-16 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | Championship Series | 1992-02-10 – 1992-02-16 | NEZAHÁJENO |
| `philadelphia_1998` | Philadelphia | Philadelphia | Championship Series | 1992-02-17 – 1992-02-23 | NEZAHÁJENO |
| `stuttgart_indoor_feb_1995` | Stuttgart | Stuttgart | Championship Series | 1992-02-17 – 1992-02-23 | NEZAHÁJENO |
| `las_vegas_2008` | Scottsdale | Scottsdale | World Series | 1992-02-24 – 1992-03-01 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | World Series | 1992-02-24 – 1992-03-01 | NEZAHÁJENO |
| `copenhagen_2003` | Copenhagen | Copenhagen | World Series | 1992-03-02 – 1992-03-08 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Championship Series Single Week | 1992-03-02 – 1992-03-08 | NEZAHÁJENO |
| `miami` | Key Biscayne | Key Biscayne | Championship Series Single Week | 1992-03-13 – 1992-03-22 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | World Series | 1992-03-16 – 1992-03-22 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | World Series | 1992-03-30 – 1992-04-05 | NEZAHÁJENO |
| `johannesburg_1995` | Johannesburg | Johannesburg | World Series | 1992-03-30 – 1992-04-05 | NEZAHÁJENO |
| `singapore_march_1992` | Singapore | Singapore | World Series | 1992-03-30 – 1992-04-05 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | Championship Series | 1992-04-06 – 1992-04-12 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | Championship Series | 1992-04-06 – 1992-04-12 | NEZAHÁJENO |
| `hong_kong` | Nice | Nice | World Series | 1992-04-13 – 1992-04-19 | NEZAHÁJENO |
| `hong_kong_salem_2002` | Hong Kong | Hong Kong | World Series | 1992-04-13 – 1992-04-19 | NEZAHÁJENO |
| `houston` | Tampa | Tampa | World Series | 1992-04-13 – 1992-04-19 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Championship Series Single Week | 1992-04-20 – 1992-04-26 | NEZAHÁJENO |
| `seoul_1996` | Seoul | Seoul | World Series | 1992-04-20 – 1992-04-26 | NEZAHÁJENO |
| `atlanta_verizon_2001` | Atlanta | Atlanta | World Series | 1992-04-27 – 1992-05-03 | NEZAHÁJENO |
| `madrid_clay_1994` | Madrid | Madrid | World Series | 1992-04-27 – 1992-05-03 | NEZAHÁJENO |
| `munich` | Munich | Munich | World Series | 1992-04-27 – 1992-05-03 | NEZAHÁJENO |
| `birmingham_1994` | Charlotte | Charlotte | World Series | 1992-05-04 – 1992-05-10 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Championship Series Single Week | 1992-05-04 – 1992-05-10 | NEZAHÁJENO |
| `rome` | Rome | Rome | Championship Series Single Week | 1992-05-11 – 1992-05-17 | NEZAHÁJENO |
| `bologna_1998` | Bologna | Bologna | World Series | 1992-05-18 – 1992-05-24 | NEZAHÁJENO |
| `florence_1994` | Florence | Florence | World Series | 1992-06-08 – 1992-06-14 | NEZAHÁJENO |
| `queens_club` | London | London | World Series | 1992-06-08 – 1992-06-14 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | World Series | 1992-06-08 – 1992-06-14 | NEZAHÁJENO |
| `eastbourne` | Manchester | Manchester | World Series | 1992-06-15 – 1992-06-21 | NEZAHÁJENO |
| `poertschach_2008` | Genoa | Genoa | World Series | 1992-06-15 – 1992-06-21 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | World Series | 1992-07-06 – 1992-07-12 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | World Series | 1992-07-06 – 1992-07-12 | NEZAHÁJENO |
| `newport` | Newport | Newport | World Series | 1992-07-06 – 1992-07-12 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | Championship Series | 1992-07-13 – 1992-07-19 | NEZAHÁJENO |
| `washington` | Washington | Washington | Championship Series | 1992-07-13 – 1992-07-19 | NEZAHÁJENO |
| `belgrade_2012` | Hilversum | Hilversum | World Series | 1992-07-20 – 1992-07-26 | NEZAHÁJENO |
| `canadian_open` | Toronto | Toronto | Championship Series Single Week | 1992-07-20 – 1992-07-26 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | World Series | 1992-07-20 – 1992-07-26 | NEZAHÁJENO |
| `san_marino_2000` | San Marino | San Marino | World Series | 1992-07-27 – 1992-08-02 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | World Series | 1992-08-03 – 1992-08-09 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Championship Series Single Week | 1992-08-10 – 1992-08-16 | NEZAHÁJENO |
| `prague_1999` | Prague | Prague | World Series | 1992-08-10 – 1992-08-16 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | Championship Series | 1992-08-17 – 1992-08-23 | NEZAHÁJENO |
| `new_haven_1998` | New Haven | New Haven | Championship Series | 1992-08-17 – 1992-08-23 | NEZAHÁJENO |
| `schenectady_1994` | Schenectady | Schenectady | World Series | 1992-08-24 – 1992-08-30 | NEZAHÁJENO |
| `umag` | Umag | Umag | World Series | 1992-08-24 – 1992-08-30 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | World Series | 1992-08-24 – 1992-08-30 | NEZAHÁJENO |
| `bordeaux_1995` | Bordeaux | Bordeaux | World Series | 1992-09-14 – 1992-09-20 | NEZAHÁJENO |
| `cologne_1992_clay` | Cologne | Cologne | World Series | 1992-09-14 – 1992-09-20 | NEZAHÁJENO |
| `basel` | Basel | Basel | World Series | 1992-09-28 – 1992-10-04 | NEZAHÁJENO |
| `brisbane_autumn_1992` | Brisbane | Brisbane | World Series | 1992-09-28 – 1992-10-04 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | World Series | 1992-09-28 – 1992-10-04 | NEZAHÁJENO |
| `athens_1994` | Athens | Athens | World Series | 1992-10-05 – 1992-10-11 | NEZAHÁJENO |
| `sydney_indoor_1994` | Sydney | Sydney | Championship Series | 1992-10-05 – 1992-10-11 | NEZAHÁJENO |
| `toulouse_2000` | Toulouse | Toulouse | World Series | 1992-10-05 – 1992-10-11 | NEZAHÁJENO |
| `bolzano_1993` | Bolzano | Bolzano | World Series | 1992-10-12 – 1992-10-18 | NEZAHÁJENO |
| `tel_aviv_1996` | Tel Aviv | Tel Aviv | World Series | 1992-10-12 – 1992-10-18 | NEZAHÁJENO |
| `tokyo_indoor_1995` | Tokyo | Tokyo | Championship Series | 1992-10-12 – 1992-10-18 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | World Series | 1992-10-19 – 1992-10-25 | NEZAHÁJENO |
| `taipei_1992` | Taipei | Taipei | World Series | 1992-10-19 – 1992-10-25 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | World Series | 1992-10-19 – 1992-10-25 | NEZAHÁJENO |
| `guaruja_1992` | Guarujá | Guarujá | World Series | 1992-10-26 – 1992-11-01 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | Championship Series Single Week | 1992-10-26 – 1992-11-01 | NEZAHÁJENO |
| `buzios_1992` | Búzios | Búzios | World Series | 1992-11-02 – 1992-11-08 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Championship Series Single Week | 1992-11-02 – 1992-11-08 | NEZAHÁJENO |
| `antwerp_1998` | Antwerp | Antwerp | World Series | 1992-11-09 – 1992-11-15 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | World Series | 1992-11-09 – 1992-11-15 | NEZAHÁJENO |
| `sao_paulo_1993` | São Paulo | São Paulo | World Series | 1992-11-09 – 1992-11-15 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Frankfurt | ATP Finals | 1992-11-16 – 1992-11-22 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 1993

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=1993) · 88 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | World Series | 1993-01-04 – 1993-01-10 | NEZAHÁJENO |
| `doha` | Doha | Doha | World Series | 1993-01-04 – 1993-01-10 | NEZAHÁJENO |
| `kuala_lumpur_jan_1993` | Kuala Lumpur | Kuala Lumpur | World Series | 1993-01-04 – 1993-01-10 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | World Series | 1993-01-11 – 1993-01-17 | NEZAHÁJENO |
| `jakarta_1996` | Jakarta | Jakarta | World Series | 1993-01-11 – 1993-01-17 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | World Series | 1993-01-11 – 1993-01-17 | NEZAHÁJENO |
| `dallas` | San Francisco | San Francisco | World Series | 1993-02-01 – 1993-02-07 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | World Series | 1993-02-01 – 1993-02-07 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | World Series | 1993-02-01 – 1993-02-07 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | Championship Series | 1993-02-08 – 1993-02-14 | NEZAHÁJENO |
| `sofia` | Milan | Milan | Championship Series | 1993-02-08 – 1993-02-14 | NEZAHÁJENO |
| `philadelphia_1998` | Philadelphia | Philadelphia | Championship Series | 1993-02-15 – 1993-02-21 | NEZAHÁJENO |
| `stuttgart_indoor_feb_1995` | Stuttgart | Stuttgart | Championship Series | 1993-02-15 – 1993-02-21 | NEZAHÁJENO |
| `acapulco` | Mexico City | Mexico City | World Series | 1993-02-22 – 1993-02-28 | NEZAHÁJENO |
| `las_vegas_2008` | Scottsdale | Scottsdale | World Series | 1993-02-22 – 1993-02-28 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | World Series | 1993-02-22 – 1993-02-28 | NEZAHÁJENO |
| `copenhagen_2003` | Copenhagen | Copenhagen | World Series | 1993-03-01 – 1993-03-07 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Championship Series Single Week | 1993-03-01 – 1993-03-07 | NEZAHÁJENO |
| `zaragoza_1994` | Zaragoza | Zaragoza | World Series | 1993-03-08 – 1993-03-21 | NEZAHÁJENO |
| `miami` | Key Biscayne | Key Biscayne | Championship Series Single Week | 1993-03-12 – 1993-03-21 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | World Series | 1993-03-15 – 1993-03-21 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | World Series | 1993-03-29 – 1993-04-04 | NEZAHÁJENO |
| `johannesburg_1995` | Durban | Durban | World Series | 1993-03-29 – 1993-04-04 | NEZAHÁJENO |
| `osaka_1994` | Osaka | Osaka | World Series | 1993-03-29 – 1993-04-04 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | Championship Series | 1993-04-05 – 1993-04-11 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | Championship Series | 1993-04-05 – 1993-04-11 | NEZAHÁJENO |
| `birmingham_1994` | Charlotte | Charlotte | World Series | 1993-04-12 – 1993-04-18 | NEZAHÁJENO |
| `hong_kong` | Nice | Nice | World Series | 1993-04-12 – 1993-04-18 | NEZAHÁJENO |
| `hong_kong_salem_2002` | Hong Kong | Hong Kong | World Series | 1993-04-12 – 1993-04-18 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Championship Series Single Week | 1993-04-19 – 1993-04-25 | NEZAHÁJENO |
| `seoul_1996` | Seoul | Seoul | World Series | 1993-04-19 – 1993-04-25 | NEZAHÁJENO |
| `atlanta_verizon_2001` | Atlanta | Atlanta | World Series | 1993-04-26 – 1993-05-02 | NEZAHÁJENO |
| `madrid_clay_1994` | Madrid | Madrid | World Series | 1993-04-26 – 1993-05-02 | NEZAHÁJENO |
| `munich` | Munich | Munich | World Series | 1993-04-26 – 1993-05-02 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Championship Series Single Week | 1993-05-03 – 1993-05-09 | NEZAHÁJENO |
| `houston` | Tampa | Tampa | World Series | 1993-05-03 – 1993-05-09 | NEZAHÁJENO |
| `delray_beach` | Coral Springs | Coral Springs | World Series | 1993-05-10 – 1993-05-16 | NEZAHÁJENO |
| `rome` | Rome | Rome | Championship Series Single Week | 1993-05-10 – 1993-05-16 | NEZAHÁJENO |
| `bologna_1998` | Bologna | Bologna | World Series | 1993-05-17 – 1993-05-23 | NEZAHÁJENO |
| `florence_1994` | Florence | Florence | World Series | 1993-06-07 – 1993-06-13 | NEZAHÁJENO |
| `queens_club` | London | London | World Series | 1993-06-07 – 1993-06-13 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | World Series | 1993-06-07 – 1993-06-13 | NEZAHÁJENO |
| `eastbourne` | Manchester | Manchester | World Series | 1993-06-14 – 1993-06-20 | NEZAHÁJENO |
| `halle` | Halle | Halle | World Series | 1993-06-14 – 1993-06-20 | NEZAHÁJENO |
| `poertschach_2008` | Genoa | Genoa | World Series | 1993-06-14 – 1993-06-20 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | World Series | 1993-07-05 – 1993-07-11 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | World Series | 1993-07-05 – 1993-07-11 | NEZAHÁJENO |
| `newport` | Newport | Newport | World Series | 1993-07-05 – 1993-07-11 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | Championship Series | 1993-07-19 – 1993-07-25 | NEZAHÁJENO |
| `washington` | Washington | Washington | Championship Series | 1993-07-19 – 1993-07-25 | NEZAHÁJENO |
| `belgrade_2012` | Hilversum | Hilversum | World Series | 1993-07-26 – 1993-08-01 | NEZAHÁJENO |
| `canadian_open` | Montreal | Montreal | Championship Series Single Week | 1993-07-26 – 1993-08-01 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | World Series | 1993-08-02 – 1993-08-08 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | World Series | 1993-08-02 – 1993-08-08 | NEZAHÁJENO |
| `prague_1999` | Prague | Prague | World Series | 1993-08-02 – 1993-08-08 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Championship Series Single Week | 1993-08-09 – 1993-08-15 | NEZAHÁJENO |
| `san_marino_2000` | San Marino | San Marino | World Series | 1993-08-09 – 1993-08-15 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | Championship Series | 1993-08-16 – 1993-08-22 | NEZAHÁJENO |
| `new_haven_1998` | New Haven | New Haven | Championship Series | 1993-08-16 – 1993-08-22 | NEZAHÁJENO |
| `schenectady_1994` | Schenectady | Schenectady | World Series | 1993-08-23 – 1993-08-29 | NEZAHÁJENO |
| `umag` | Umag | Umag | World Series | 1993-08-23 – 1993-08-29 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | World Series | 1993-08-23 – 1993-08-29 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | World Series | 1993-09-13 – 1993-09-19 | NEZAHÁJENO |
| `bordeaux_1995` | Bordeaux | Bordeaux | World Series | 1993-09-13 – 1993-09-19 | NEZAHÁJENO |
| `basel` | Basel | Basel | World Series | 1993-09-27 – 1993-10-03 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | World Series | 1993-09-27 – 1993-10-03 | NEZAHÁJENO |
| `singapore_1999` | Kuala Lumpur | Kuala Lumpur | World Series | 1993-09-27 – 1993-10-03 | NEZAHÁJENO |
| `athens_1994` | Athens | Athens | World Series | 1993-10-04 – 1993-10-10 | NEZAHÁJENO |
| `sydney_indoor_1994` | Sydney | Sydney | Championship Series | 1993-10-04 – 1993-10-10 | NEZAHÁJENO |
| `toulouse_2000` | Toulouse | Toulouse | World Series | 1993-10-04 – 1993-10-10 | NEZAHÁJENO |
| `bolzano_1993` | Bolzano | Bolzano | World Series | 1993-10-11 – 1993-10-17 | NEZAHÁJENO |
| `tel_aviv_1996` | Tel Aviv | Tel Aviv | World Series | 1993-10-11 – 1993-10-17 | NEZAHÁJENO |
| `tokyo_indoor_1995` | Tokyo | Tokyo | Championship Series | 1993-10-11 – 1993-10-17 | NEZAHÁJENO |
| `beijing_1997` | Beijing | Beijing | World Series | 1993-10-18 – 1993-10-24 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | World Series | 1993-10-18 – 1993-10-24 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | World Series | 1993-10-18 – 1993-10-24 | NEZAHÁJENO |
| `santiago_1998` | Santiago | Santiago | World Series | 1993-10-25 – 1993-10-31 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | Championship Series Single Week | 1993-10-25 – 1993-10-31 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Championship Series Single Week | 1993-11-01 – 1993-11-07 | NEZAHÁJENO |
| `sao_paulo_1993` | São Paulo | São Paulo | World Series | 1993-11-01 – 1993-11-07 | NEZAHÁJENO |
| `antwerp_1998` | Antwerp | Antwerp | World Series | 1993-11-08 – 1993-11-14 | NEZAHÁJENO |
| `buenos_aires_1995` | Buenos Aires | Buenos Aires | World Series | 1993-11-08 – 1993-11-14 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | World Series | 1993-11-08 – 1993-11-14 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Frankfurt | ATP Finals | 1993-11-15 – 1993-11-21 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 1994

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=1994) · 89 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | World Series | 1994-01-03 – 1994-01-09 | NEZAHÁJENO |
| `doha` | Doha | Doha | World Series | 1994-01-03 – 1994-01-09 | NEZAHÁJENO |
| `oahu_1994` | Oahu | Oahu | World Series | 1994-01-03 – 1994-01-09 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | World Series | 1994-01-10 – 1994-01-16 | NEZAHÁJENO |
| `jakarta_1996` | Jakarta | Jakarta | World Series | 1994-01-10 – 1994-01-16 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | World Series | 1994-01-10 – 1994-01-16 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | World Series | 1994-01-31 – 1994-02-06 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | World Series | 1994-01-31 – 1994-02-06 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | World Series | 1994-01-31 – 1994-02-06 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | Championship Series | 1994-02-07 – 1994-02-13 | NEZAHÁJENO |
| `sofia` | Milan | Milan | Championship Series | 1994-02-07 – 1994-02-13 | NEZAHÁJENO |
| `philadelphia_1998` | Philadelphia | Philadelphia | Championship Series | 1994-02-14 – 1994-02-20 | NEZAHÁJENO |
| `stuttgart_indoor_feb_1995` | Stuttgart | Stuttgart | Championship Series | 1994-02-14 – 1994-02-20 | NEZAHÁJENO |
| `acapulco` | Mexico City | Mexico City | World Series | 1994-02-21 – 1994-02-27 | NEZAHÁJENO |
| `las_vegas_2008` | Scottsdale | Scottsdale | World Series | 1994-02-21 – 1994-02-27 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | World Series | 1994-02-21 – 1994-02-27 | NEZAHÁJENO |
| `copenhagen_2003` | Copenhagen | Copenhagen | World Series | 1994-02-28 – 1994-03-06 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Championship Series Single Week | 1994-02-28 – 1994-03-06 | NEZAHÁJENO |
| `miami` | Key Biscayne | Key Biscayne | Championship Series Single Week | 1994-03-07 – 1994-03-20 | NEZAHÁJENO |
| `zaragoza_1994` | Zaragoza | Zaragoza | World Series | 1994-03-07 – 1994-03-20 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | World Series | 1994-03-14 – 1994-03-20 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | World Series | 1994-03-28 – 1994-04-03 | NEZAHÁJENO |
| `johannesburg_1995` | Sun City | Sun City | World Series | 1994-03-28 – 1994-04-03 | NEZAHÁJENO |
| `osaka_1994` | Osaka | Osaka | World Series | 1994-03-28 – 1994-04-03 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | Championship Series | 1994-04-04 – 1994-04-10 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | Championship Series | 1994-04-04 – 1994-04-10 | NEZAHÁJENO |
| `birmingham_1994` | Birmingham | Birmingham | World Series | 1994-04-11 – 1994-04-17 | NEZAHÁJENO |
| `hong_kong` | Nice | Nice | World Series | 1994-04-11 – 1994-04-17 | NEZAHÁJENO |
| `hong_kong_salem_2002` | Hong Kong | Hong Kong | World Series | 1994-04-11 – 1994-04-17 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Championship Series Single Week | 1994-04-18 – 1994-04-24 | NEZAHÁJENO |
| `seoul_1996` | Seoul | Seoul | World Series | 1994-04-18 – 1994-04-24 | NEZAHÁJENO |
| `atlanta_verizon_2001` | Atlanta | Atlanta | World Series | 1994-04-25 – 1994-05-01 | NEZAHÁJENO |
| `madrid_clay_1994` | Madrid | Madrid | World Series | 1994-04-25 – 1994-05-01 | NEZAHÁJENO |
| `munich` | Munich | Munich | World Series | 1994-04-25 – 1994-05-01 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Championship Series Single Week | 1994-05-02 – 1994-05-08 | NEZAHÁJENO |
| `houston` | Pinehurst | Pinehurst | World Series | 1994-05-02 – 1994-05-08 | NEZAHÁJENO |
| `delray_beach` | Coral Springs | Coral Springs | World Series | 1994-05-09 – 1994-05-15 | NEZAHÁJENO |
| `rome` | Rome | Rome | Championship Series Single Week | 1994-05-09 – 1994-05-15 | NEZAHÁJENO |
| `bologna_1998` | Bologna | Bologna | World Series | 1994-05-16 – 1994-05-22 | NEZAHÁJENO |
| `florence_1994` | Florence | Florence | World Series | 1994-06-06 – 1994-06-12 | NEZAHÁJENO |
| `queens_club` | London | London | World Series | 1994-06-06 – 1994-06-12 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | World Series | 1994-06-06 – 1994-06-12 | NEZAHÁJENO |
| `eastbourne` | Manchester | Manchester | World Series | 1994-06-13 – 1994-06-19 | NEZAHÁJENO |
| `halle` | Halle | Halle | World Series | 1994-06-13 – 1994-06-19 | NEZAHÁJENO |
| `poertschach_2008` | St. Pölten | St. Pölten | World Series | 1994-06-13 – 1994-06-19 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | World Series | 1994-07-04 – 1994-07-10 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | World Series | 1994-07-04 – 1994-07-10 | NEZAHÁJENO |
| `newport` | Newport | Newport | World Series | 1994-07-04 – 1994-07-10 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | Championship Series | 1994-07-18 – 1994-07-24 | NEZAHÁJENO |
| `washington` | Washington | Washington | Championship Series | 1994-07-18 – 1994-07-24 | NEZAHÁJENO |
| `belgrade_2012` | Hilversum | Hilversum | World Series | 1994-07-25 – 1994-07-31 | NEZAHÁJENO |
| `canadian_open` | Toronto | Toronto | Championship Series Single Week | 1994-07-25 – 1994-07-31 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | World Series | 1994-08-01 – 1994-08-07 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | World Series | 1994-08-01 – 1994-08-07 | NEZAHÁJENO |
| `prague_1999` | Prague | Prague | World Series | 1994-08-01 – 1994-08-07 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Championship Series Single Week | 1994-08-08 – 1994-08-14 | NEZAHÁJENO |
| `san_marino_2000` | San Marino | San Marino | World Series | 1994-08-08 – 1994-08-14 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | Championship Series | 1994-08-15 – 1994-08-21 | NEZAHÁJENO |
| `new_haven_1998` | New Haven | New Haven | Championship Series | 1994-08-15 – 1994-08-21 | NEZAHÁJENO |
| `schenectady_1994` | Schenectady | Schenectady | World Series | 1994-08-22 – 1994-08-28 | NEZAHÁJENO |
| `umag` | Umag | Umag | World Series | 1994-08-22 – 1994-08-28 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | World Series | 1994-08-22 – 1994-08-28 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | World Series | 1994-09-12 – 1994-09-18 | NEZAHÁJENO |
| `bogota_colombia_2001` | Bogota | Bogota | World Series | 1994-09-12 – 1994-09-18 | NEZAHÁJENO |
| `bordeaux_1995` | Bordeaux | Bordeaux | World Series | 1994-09-12 – 1994-09-18 | NEZAHÁJENO |
| `basel` | Basel | Basel | World Series | 1994-09-26 – 1994-10-02 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | World Series | 1994-09-26 – 1994-10-02 | NEZAHÁJENO |
| `singapore_1999` | Kuala Lumpur | Kuala Lumpur | World Series | 1994-09-26 – 1994-10-02 | NEZAHÁJENO |
| `athens_1994` | Athens | Athens | World Series | 1994-10-03 – 1994-10-09 | NEZAHÁJENO |
| `sydney_indoor_1994` | Sydney | Sydney | Championship Series | 1994-10-03 – 1994-10-09 | NEZAHÁJENO |
| `toulouse_2000` | Toulouse | Toulouse | World Series | 1994-10-03 – 1994-10-09 | NEZAHÁJENO |
| `ostrava_1998` | Ostrava | Ostrava | World Series | 1994-10-10 – 1994-10-16 | NEZAHÁJENO |
| `tel_aviv_1996` | Tel Aviv | Tel Aviv | World Series | 1994-10-10 – 1994-10-16 | NEZAHÁJENO |
| `tokyo_indoor_1995` | Tokyo | Tokyo | Championship Series | 1994-10-10 – 1994-10-16 | NEZAHÁJENO |
| `beijing_1997` | Beijing | Beijing | World Series | 1994-10-17 – 1994-10-23 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | World Series | 1994-10-17 – 1994-10-23 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | World Series | 1994-10-17 – 1994-10-23 | NEZAHÁJENO |
| `santiago_1998` | Santiago | Santiago | World Series | 1994-10-24 – 1994-10-30 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | Championship Series Single Week | 1994-10-24 – 1994-10-30 | NEZAHÁJENO |
| `montevideo_1995` | Montevideo | Montevideo | World Series | 1994-10-31 – 1994-11-06 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Championship Series Single Week | 1994-10-31 – 1994-11-06 | NEZAHÁJENO |
| `antwerp_1998` | Antwerp | Antwerp | World Series | 1994-11-07 – 1994-11-13 | NEZAHÁJENO |
| `buenos_aires_1995` | Buenos Aires | Buenos Aires | World Series | 1994-11-07 – 1994-11-13 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | World Series | 1994-11-07 – 1994-11-13 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Frankfurt | ATP Finals | 1994-11-15 – 1994-11-20 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 1995

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=1995) · 84 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | World Series | 1995-01-02 – 1995-01-08 | NEZAHÁJENO |
| `doha` | Doha | Doha | World Series | 1995-01-02 – 1995-01-08 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | World Series | 1995-01-09 – 1995-01-15 | NEZAHÁJENO |
| `jakarta_1996` | Jakarta | Jakarta | World Series | 1995-01-09 – 1995-01-15 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | World Series | 1995-01-09 – 1995-01-15 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | World Series | 1995-02-06 – 1995-02-12 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | World Series | 1995-02-06 – 1995-02-12 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | World Series | 1995-02-06 – 1995-02-12 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | Championship Series | 1995-02-13 – 1995-02-19 | NEZAHÁJENO |
| `sofia` | Milan | Milan | Championship Series | 1995-02-13 – 1995-02-19 | NEZAHÁJENO |
| `philadelphia_1998` | Philadelphia | Philadelphia | Championship Series | 1995-02-20 – 1995-02-26 | NEZAHÁJENO |
| `stuttgart_indoor_feb_1995` | Stuttgart | Stuttgart | Championship Series | 1995-02-20 – 1995-02-26 | NEZAHÁJENO |
| `acapulco` | Mexico City | Mexico City | World Series | 1995-02-27 – 1995-03-05 | NEZAHÁJENO |
| `las_vegas_2008` | Scottsdale | Scottsdale | World Series | 1995-02-27 – 1995-03-05 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | World Series | 1995-02-27 – 1995-03-05 | NEZAHÁJENO |
| `copenhagen_2003` | Copenhagen | Copenhagen | World Series | 1995-03-06 – 1995-03-12 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Championship Series Single Week | 1995-03-06 – 1995-03-12 | NEZAHÁJENO |
| `miami` | Key Biscayne | Key Biscayne | Championship Series Single Week | 1995-03-13 – 1995-03-26 | NEZAHÁJENO |
| `st_petersburg` | Saint Petersburg | Saint Petersburg | World Series | 1995-03-13 – 1995-03-26 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | World Series | 1995-03-20 – 1995-03-26 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | World Series | 1995-04-03 – 1995-04-09 | NEZAHÁJENO |
| `johannesburg_1995` | Johannesburg | Johannesburg | World Series | 1995-04-03 – 1995-04-09 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | Championship Series | 1995-04-10 – 1995-04-16 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | Championship Series | 1995-04-10 – 1995-04-16 | NEZAHÁJENO |
| `bermuda_1996` | Bermuda | Bermuda | World Series | 1995-04-17 – 1995-04-23 | NEZAHÁJENO |
| `hong_kong` | Nice | Nice | World Series | 1995-04-17 – 1995-04-23 | NEZAHÁJENO |
| `hong_kong_salem_2002` | Hong Kong | Hong Kong | World Series | 1995-04-17 – 1995-04-23 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Championship Series Single Week | 1995-04-24 – 1995-04-30 | NEZAHÁJENO |
| `seoul_1996` | Seoul | Seoul | World Series | 1995-04-24 – 1995-04-30 | NEZAHÁJENO |
| `atlanta_verizon_2001` | Atlanta | Atlanta | World Series | 1995-05-01 – 1995-05-07 | NEZAHÁJENO |
| `munich` | Munich | Munich | World Series | 1995-05-01 – 1995-05-07 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Championship Series Single Week | 1995-05-08 – 1995-05-14 | NEZAHÁJENO |
| `houston` | Pinehurst | Pinehurst | World Series | 1995-05-08 – 1995-05-14 | NEZAHÁJENO |
| `delray_beach` | Coral Springs | Coral Springs | World Series | 1995-05-15 – 1995-05-21 | NEZAHÁJENO |
| `rome` | Rome | Rome | Championship Series Single Week | 1995-05-15 – 1995-05-21 | NEZAHÁJENO |
| `bologna_1998` | Bologna | Bologna | World Series | 1995-05-22 – 1995-05-28 | NEZAHÁJENO |
| `porto_1996` | Porto | Porto | World Series | 1995-06-12 – 1995-06-18 | NEZAHÁJENO |
| `queens_club` | London | London | World Series | 1995-06-12 – 1995-06-18 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | World Series | 1995-06-12 – 1995-06-18 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | World Series | 1995-06-19 – 1995-06-25 | NEZAHÁJENO |
| `halle` | Halle | Halle | World Series | 1995-06-19 – 1995-06-25 | NEZAHÁJENO |
| `poertschach_2008` | St. Pölten | St. Pölten | World Series | 1995-06-19 – 1995-06-25 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | World Series | 1995-07-10 – 1995-07-16 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | World Series | 1995-07-10 – 1995-07-16 | NEZAHÁJENO |
| `newport` | Newport | Newport | World Series | 1995-07-10 – 1995-07-16 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | Championship Series | 1995-07-17 – 1995-07-23 | NEZAHÁJENO |
| `washington` | Washington | Washington | Championship Series | 1995-07-17 – 1995-07-23 | NEZAHÁJENO |
| `belgrade_2012` | Amsterdam | Amsterdam | World Series | 1995-07-24 – 1995-07-30 | NEZAHÁJENO |
| `canadian_open` | Montreal | Montreal | Championship Series Single Week | 1995-07-24 – 1995-07-30 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | World Series | 1995-07-31 – 1995-08-06 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | World Series | 1995-07-31 – 1995-08-06 | NEZAHÁJENO |
| `prague_1999` | Prague | Prague | World Series | 1995-07-31 – 1995-08-06 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Championship Series Single Week | 1995-08-07 – 1995-08-13 | NEZAHÁJENO |
| `san_marino_2000` | San Marino | San Marino | World Series | 1995-08-07 – 1995-08-13 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | Championship Series | 1995-08-14 – 1995-08-20 | NEZAHÁJENO |
| `new_haven_1998` | New Haven | New Haven | Championship Series | 1995-08-14 – 1995-08-20 | NEZAHÁJENO |
| `umag` | Umag | Umag | World Series | 1995-08-21 – 1995-08-27 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | World Series | 1995-08-21 – 1995-08-27 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | World Series | 1995-09-11 – 1995-09-17 | NEZAHÁJENO |
| `bogota_colombia_2001` | Bogotá | Bogotá | World Series | 1995-09-11 – 1995-09-17 | NEZAHÁJENO |
| `bordeaux_1995` | Bordeaux | Bordeaux | World Series | 1995-09-11 – 1995-09-17 | NEZAHÁJENO |
| `basel` | Basel | Basel | World Series | 1995-09-25 – 1995-10-01 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | World Series | 1995-09-25 – 1995-10-01 | NEZAHÁJENO |
| `brussels` | Valencia | Valencia | World Series | 1995-10-02 – 1995-10-08 | NEZAHÁJENO |
| `singapore_1999` | Kuala Lumpur | Kuala Lumpur | World Series | 1995-10-02 – 1995-10-08 | NEZAHÁJENO |
| `toulouse_2000` | Toulouse | Toulouse | World Series | 1995-10-02 – 1995-10-08 | NEZAHÁJENO |
| `ostrava_1998` | Ostrava | Ostrava | World Series | 1995-10-09 – 1995-10-15 | NEZAHÁJENO |
| `tel_aviv_1996` | Tel Aviv | Tel Aviv | World Series | 1995-10-09 – 1995-10-15 | NEZAHÁJENO |
| `tokyo_indoor_1995` | Tokyo | Tokyo | Championship Series | 1995-10-09 – 1995-10-15 | NEZAHÁJENO |
| `beijing_1997` | Beijing | Beijing | World Series | 1995-10-16 – 1995-10-22 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | World Series | 1995-10-16 – 1995-10-22 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | World Series | 1995-10-16 – 1995-10-22 | NEZAHÁJENO |
| `essen_masters` | Essen | Essen | Championship Series Single Week | 1995-10-23 – 1995-10-29 | NEZAHÁJENO |
| `santiago_1998` | Santiago | Santiago | World Series | 1995-10-23 – 1995-10-29 | NEZAHÁJENO |
| `montevideo_1995` | Montevideo | Montevideo | World Series | 1995-10-30 – 1995-11-05 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Championship Series Single Week | 1995-10-30 – 1995-11-05 | NEZAHÁJENO |
| `buenos_aires_1995` | Buenos Aires | Buenos Aires | World Series | 1995-11-06 – 1995-11-12 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | World Series | 1995-11-06 – 1995-11-12 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | World Series | 1995-11-06 – 1995-11-12 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Frankfurt | ATP Finals | 1995-11-14 – 1995-11-19 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 1996

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=1996) · 82 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | World Series | 1996-01-01 – 1996-01-07 | NEZAHÁJENO |
| `doha` | Doha | Doha | World Series | 1996-01-01 – 1996-01-07 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | World Series | 1996-01-08 – 1996-01-14 | NEZAHÁJENO |
| `jakarta_1996` | Jakarta | Jakarta | World Series | 1996-01-08 – 1996-01-14 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | World Series | 1996-01-08 – 1996-01-14 | NEZAHÁJENO |
| `bangalore_2008` | Shanghai | Shanghai | World Series | 1996-01-29 – 1996-02-04 | NEZAHÁJENO |
| `split_1998` | Zagreb | Zagreb | World Series | 1996-01-29 – 1996-02-04 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | World Series | 1996-02-12 – 1996-02-18 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | World Series | 1996-02-12 – 1996-02-18 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | World Series | 1996-02-12 – 1996-02-18 | NEZAHÁJENO |
| `antwerp_1998` | Antwerp | Antwerp | Championship Series | 1996-02-19 – 1996-02-25 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | Championship Series | 1996-02-19 – 1996-02-25 | NEZAHÁJENO |
| `philadelphia_1998` | Philadelphia | Philadelphia | Championship Series | 1996-02-26 – 1996-03-03 | NEZAHÁJENO |
| `sofia` | Milan | Milan | Championship Series | 1996-02-26 – 1996-03-03 | NEZAHÁJENO |
| `acapulco` | Mexico City | Mexico City | World Series | 1996-03-04 – 1996-03-10 | NEZAHÁJENO |
| `las_vegas_2008` | Scottsdale | Scottsdale | World Series | 1996-03-04 – 1996-03-10 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | World Series | 1996-03-04 – 1996-03-10 | NEZAHÁJENO |
| `copenhagen_2003` | Copenhagen | Copenhagen | World Series | 1996-03-11 – 1996-03-17 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Championship Series Single Week | 1996-03-11 – 1996-03-17 | NEZAHÁJENO |
| `miami` | Key Biscayne | Key Biscayne | Championship Series Single Week | 1996-03-18 – 1996-03-31 | NEZAHÁJENO |
| `st_petersburg` | Saint Petersburg | Saint Petersburg | World Series | 1996-03-18 – 1996-03-31 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | World Series | 1996-03-25 – 1996-03-31 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | World Series | 1996-04-08 – 1996-04-14 | NEZAHÁJENO |
| `hong_kong` | New Delhi | New Delhi | World Series | 1996-04-08 – 1996-04-14 | NEZAHÁJENO |
| `hong_kong_salem_2002` | Hong Kong | Hong Kong | World Series | 1996-04-08 – 1996-04-14 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | Championship Series | 1996-04-15 – 1996-04-21 | NEZAHÁJENO |
| `bermuda_1996` | Bermuda | Bermuda | World Series | 1996-04-15 – 1996-04-21 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | Championship Series | 1996-04-15 – 1996-04-21 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Championship Series Single Week | 1996-04-22 – 1996-04-28 | NEZAHÁJENO |
| `seoul_1996` | Seoul | Seoul | World Series | 1996-04-22 – 1996-04-28 | NEZAHÁJENO |
| `atlanta_verizon_2001` | Atlanta | Atlanta | World Series | 1996-04-29 – 1996-05-05 | NEZAHÁJENO |
| `munich` | Munich | Munich | World Series | 1996-04-29 – 1996-05-05 | NEZAHÁJENO |
| `prague_1999` | Prague | Prague | World Series | 1996-04-29 – 1996-05-05 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Championship Series Single Week | 1996-05-06 – 1996-05-12 | NEZAHÁJENO |
| `houston` | Pinehurst | Pinehurst | World Series | 1996-05-06 – 1996-05-12 | NEZAHÁJENO |
| `delray_beach` | Coral Springs | Coral Springs | World Series | 1996-05-13 – 1996-05-19 | NEZAHÁJENO |
| `rome` | Rome | Rome | Championship Series Single Week | 1996-05-13 – 1996-05-19 | NEZAHÁJENO |
| `poertschach_2008` | St. Pölten | St. Pölten | World Series | 1996-05-20 – 1996-05-26 | NEZAHÁJENO |
| `porto_1996` | Porto | Porto | World Series | 1996-06-10 – 1996-06-16 | NEZAHÁJENO |
| `queens_club` | London | London | World Series | 1996-06-10 – 1996-06-16 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | World Series | 1996-06-10 – 1996-06-16 | NEZAHÁJENO |
| `bologna_1998` | Bologna | Bologna | World Series | 1996-06-17 – 1996-06-23 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | World Series | 1996-06-17 – 1996-06-23 | NEZAHÁJENO |
| `halle` | Halle | Halle | World Series | 1996-06-17 – 1996-06-23 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | World Series | 1996-07-08 – 1996-07-14 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | World Series | 1996-07-08 – 1996-07-14 | NEZAHÁJENO |
| `newport` | Newport | Newport | World Series | 1996-07-08 – 1996-07-14 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | Championship Series | 1996-07-15 – 1996-07-21 | NEZAHÁJENO |
| `washington` | Washington | Washington | Championship Series | 1996-07-15 – 1996-07-21 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | World Series | 1996-07-22 – 1996-07-28 | NEZAHÁJENO |
| `belgrade_2012` | Amsterdam | Amsterdam | World Series | 1996-07-29 – 1996-08-04 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | World Series | 1996-07-29 – 1996-08-04 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Championship Series Single Week | 1996-08-05 – 1996-08-11 | NEZAHÁJENO |
| `san_marino_2000` | San Marino | San Marino | World Series | 1996-08-05 – 1996-08-11 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | Championship Series | 1996-08-12 – 1996-08-18 | NEZAHÁJENO |
| `new_haven_1998` | New Haven | New Haven | Championship Series | 1996-08-12 – 1996-08-18 | NEZAHÁJENO |
| `umag` | Umag | Umag | World Series | 1996-08-12 – 1996-08-18 | NEZAHÁJENO |
| `canadian_open` | Toronto | Toronto | Championship Series Single Week | 1996-08-19 – 1996-08-25 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | World Series | 1996-08-19 – 1996-08-25 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | World Series | 1996-09-09 – 1996-09-15 | NEZAHÁJENO |
| `bogota_colombia_2001` | Bogotá | Bogotá | World Series | 1996-09-09 – 1996-09-15 | NEZAHÁJENO |
| `brighton_2000` | Bournemouth | Bournemouth | World Series | 1996-09-09 – 1996-09-15 | NEZAHÁJENO |
| `basel` | Basel | Basel | World Series | 1996-09-23 – 1996-09-29 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | World Series | 1996-09-23 – 1996-09-29 | NEZAHÁJENO |
| `brussels` | Marbella | Marbella | World Series | 1996-09-30 – 1996-10-06 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | World Series | 1996-09-30 – 1996-10-06 | NEZAHÁJENO |
| `singapore_1999` | Singapore | Singapore | World Series | 1996-09-30 – 1996-10-06 | NEZAHÁJENO |
| `beijing_1997` | Beijing | Beijing | World Series | 1996-10-07 – 1996-10-13 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | Championship Series | 1996-10-07 – 1996-10-13 | NEZAHÁJENO |
| `ostrava_1998` | Ostrava | Ostrava | World Series | 1996-10-14 – 1996-10-20 | NEZAHÁJENO |
| `tel_aviv_1996` | Tel Aviv | Tel Aviv | World Series | 1996-10-14 – 1996-10-20 | NEZAHÁJENO |
| `toulouse_2000` | Toulouse | Toulouse | World Series | 1996-10-14 – 1996-10-20 | NEZAHÁJENO |
| `stuttgart_indoor_masters` | Stuttgart | Stuttgart | Championship Series Single Week | 1996-10-21 – 1996-10-27 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Championship Series Single Week | 1996-10-28 – 1996-11-03 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | World Series | 1996-11-04 – 1996-11-10 | NEZAHÁJENO |
| `santiago_1998` | Santiago | Santiago | World Series | 1996-11-04 – 1996-11-10 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | World Series | 1996-11-04 – 1996-11-10 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Hannover | ATP Finals | 1996-11-19 – 1996-11-24 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 1997

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=1997) · 79 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | World Series | 1996-12-30 – 1997-01-05 | NEZAHÁJENO |
| `doha` | Doha | Doha | World Series | 1996-12-30 – 1997-01-05 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | World Series | 1997-01-06 – 1997-01-12 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | World Series | 1997-01-06 – 1997-01-12 | NEZAHÁJENO |
| `bangalore_2008` | Shanghai | Shanghai | World Series | 1997-01-27 – 1997-02-02 | NEZAHÁJENO |
| `split_1998` | Zagreb | Zagreb | World Series | 1997-01-27 – 1997-02-02 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | World Series | 1997-02-10 – 1997-02-16 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | World Series | 1997-02-10 – 1997-02-16 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | World Series | 1997-02-10 – 1997-02-16 | NEZAHÁJENO |
| `antwerp_1998` | Antwerp | Antwerp | Championship Series | 1997-02-17 – 1997-02-23 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | Championship Series | 1997-02-17 – 1997-02-23 | NEZAHÁJENO |
| `philadelphia_1998` | Philadelphia | Philadelphia | Championship Series | 1997-02-24 – 1997-03-02 | NEZAHÁJENO |
| `sofia` | Milan | Milan | Championship Series | 1997-02-24 – 1997-03-02 | NEZAHÁJENO |
| `las_vegas_2008` | Scottsdale | Scottsdale | World Series | 1997-03-03 – 1997-03-09 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | World Series | 1997-03-03 – 1997-03-09 | NEZAHÁJENO |
| `copenhagen_2003` | Copenhagen | Copenhagen | World Series | 1997-03-10 – 1997-03-16 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Championship Series Single Week | 1997-03-10 – 1997-03-16 | NEZAHÁJENO |
| `miami` | Miami | Miami | Championship Series Single Week | 1997-03-17 – 1997-03-30 | NEZAHÁJENO |
| `st_petersburg` | Saint Petersburg | Saint Petersburg | World Series | 1997-03-17 – 1997-03-30 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | World Series | 1997-03-24 – 1997-03-30 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | World Series | 1997-04-07 – 1997-04-13 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | World Series | 1997-04-07 – 1997-04-13 | NEZAHÁJENO |
| `hong_kong_salem_2002` | Hong Kong | Hong Kong | World Series | 1997-04-07 – 1997-04-13 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | Championship Series | 1997-04-14 – 1997-04-20 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | Championship Series | 1997-04-14 – 1997-04-20 | NEZAHÁJENO |
| `houston` | Orlando | Orlando | World Series | 1997-04-21 – 1997-04-27 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Championship Series Single Week | 1997-04-21 – 1997-04-27 | NEZAHÁJENO |
| `atlanta_verizon_2001` | Atlanta | Atlanta | World Series | 1997-04-28 – 1997-05-04 | NEZAHÁJENO |
| `munich` | Munich | Munich | World Series | 1997-04-28 – 1997-05-04 | NEZAHÁJENO |
| `prague_1999` | Prague | Prague | World Series | 1997-04-28 – 1997-05-04 | NEZAHÁJENO |
| `delray_beach` | Coral Springs | Coral Springs | World Series | 1997-05-05 – 1997-05-11 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Championship Series Single Week | 1997-05-05 – 1997-05-11 | NEZAHÁJENO |
| `rome` | Rome | Rome | Championship Series Single Week | 1997-05-12 – 1997-05-18 | NEZAHÁJENO |
| `poertschach_2008` | St. Pölten | St. Pölten | World Series | 1997-05-19 – 1997-05-25 | NEZAHÁJENO |
| `bologna_1998` | Bologna | Bologna | World Series | 1997-06-09 – 1997-06-15 | NEZAHÁJENO |
| `halle` | Halle | Halle | World Series | 1997-06-09 – 1997-06-15 | NEZAHÁJENO |
| `queens_club` | London | London | World Series | 1997-06-09 – 1997-06-15 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | World Series | 1997-06-16 – 1997-06-22 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | World Series | 1997-06-16 – 1997-06-22 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | World Series | 1997-07-07 – 1997-07-13 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | World Series | 1997-07-07 – 1997-07-13 | NEZAHÁJENO |
| `newport` | Newport | Newport | World Series | 1997-07-07 – 1997-07-13 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | Championship Series | 1997-07-14 – 1997-07-20 | NEZAHÁJENO |
| `washington` | Washington | Washington | Championship Series | 1997-07-14 – 1997-07-20 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | World Series | 1997-07-21 – 1997-07-27 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | World Series | 1997-07-21 – 1997-07-27 | NEZAHÁJENO |
| `umag` | Umag | Umag | World Series | 1997-07-21 – 1997-07-27 | NEZAHÁJENO |
| `belgrade_2012` | Amsterdam | Amsterdam | World Series | 1997-07-28 – 1997-08-03 | NEZAHÁJENO |
| `canadian_open` | Montreal | Montreal | Championship Series Single Week | 1997-07-28 – 1997-08-03 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Championship Series Single Week | 1997-08-04 – 1997-08-10 | NEZAHÁJENO |
| `san_marino_2000` | San Marino | San Marino | World Series | 1997-08-04 – 1997-08-10 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | Championship Series | 1997-08-11 – 1997-08-17 | NEZAHÁJENO |
| `new_haven_1998` | New Haven | New Haven | Championship Series | 1997-08-11 – 1997-08-17 | NEZAHÁJENO |
| `boston_1999` | Boston | Boston | World Series | 1997-08-18 – 1997-08-24 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | World Series | 1997-08-18 – 1997-08-24 | NEZAHÁJENO |
| `bangkok_2013` | Tashkent | Tashkent | World Series | 1997-09-08 – 1997-09-14 | NEZAHÁJENO |
| `brighton_2000` | Bournemouth | Bournemouth | World Series | 1997-09-08 – 1997-09-14 | NEZAHÁJENO |
| `brussels` | Marbella | Marbella | World Series | 1997-09-08 – 1997-09-14 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | World Series | 1997-09-22 – 1997-10-05 | NEZAHÁJENO |
| `toulouse_2000` | Toulouse | Toulouse | World Series | 1997-09-22 – 1997-10-05 | NEZAHÁJENO |
| `basel` | Basel | Basel | World Series | 1997-09-29 – 1997-10-05 | NEZAHÁJENO |
| `beijing_1997` | Beijing | Beijing | World Series | 1997-09-29 – 1997-10-05 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | World Series | 1997-09-29 – 1997-10-05 | NEZAHÁJENO |
| `singapore_1999` | Singapore | Singapore | Championship Series | 1997-10-06 – 1997-10-12 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | Championship Series | 1997-10-06 – 1997-10-12 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | World Series | 1997-10-13 – 1997-10-19 | NEZAHÁJENO |
| `ostrava_1998` | Ostrava | Ostrava | World Series | 1997-10-13 – 1997-10-19 | NEZAHÁJENO |
| `acapulco` | Mexico City | Mexico City | World Series | 1997-10-20 – 1997-10-26 | NEZAHÁJENO |
| `stuttgart_indoor_masters` | Stuttgart | Stuttgart | Championship Series Single Week | 1997-10-20 – 1997-10-26 | NEZAHÁJENO |
| `bogota_colombia_2001` | Bogota | Bogota | World Series | 1997-10-27 – 1997-11-02 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Championship Series Single Week | 1997-10-27 – 1997-11-02 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | World Series | 1997-11-03 – 1997-11-09 | NEZAHÁJENO |
| `santiago_1998` | Santiago | Santiago | World Series | 1997-11-03 – 1997-11-09 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | World Series | 1997-11-03 – 1997-11-09 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Hannover | ATP Finals | 1997-11-10 – 1997-11-16 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 1998

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=1998) · 78 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | World Series | 1998-01-05 – 1998-01-11 | NEZAHÁJENO |
| `doha` | Doha | Doha | World Series | 1998-01-05 – 1998-01-11 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | World Series | 1998-01-12 – 1998-01-18 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | World Series | 1998-01-12 – 1998-01-18 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | World Series | 1998-02-02 – 1998-02-08 | NEZAHÁJENO |
| `split_1998` | Split | Split | World Series | 1998-02-02 – 1998-02-08 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | World Series | 1998-02-09 – 1998-02-15 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | World Series | 1998-02-09 – 1998-02-15 | NEZAHÁJENO |
| `st_petersburg` | St. Petersburg | St. Petersburg | World Series | 1998-02-09 – 1998-02-15 | NEZAHÁJENO |
| `antwerp_1998` | Antwerp | Antwerp | Championship Series | 1998-02-16 – 1998-02-22 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | Championship Series | 1998-02-16 – 1998-02-22 | NEZAHÁJENO |
| `philadelphia_1998` | Philadelphia | Philadelphia | Championship Series | 1998-02-23 – 1998-03-01 | NEZAHÁJENO |
| `sofia` | London | London | Championship Series | 1998-02-23 – 1998-03-01 | NEZAHÁJENO |
| `las_vegas_2008` | Scottsdale | Scottsdale | World Series | 1998-03-02 – 1998-03-08 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | World Series | 1998-03-02 – 1998-03-08 | NEZAHÁJENO |
| `copenhagen_2003` | Copenhagen | Copenhagen | World Series | 1998-03-09 – 1998-03-15 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Championship Series Single Week | 1998-03-09 – 1998-03-15 | NEZAHÁJENO |
| `miami` | Miami | Miami | Championship Series Single Week | 1998-03-16 – 1998-03-29 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | World Series | 1998-03-23 – 1998-03-29 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | World Series | 1998-04-06 – 1998-04-12 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | World Series | 1998-04-06 – 1998-04-12 | NEZAHÁJENO |
| `hong_kong_salem_2002` | Hong Kong | Hong Kong | World Series | 1998-04-06 – 1998-04-12 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | Championship Series | 1998-04-13 – 1998-04-19 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | Championship Series | 1998-04-13 – 1998-04-19 | NEZAHÁJENO |
| `houston` | Orlando | Orlando | World Series | 1998-04-20 – 1998-04-26 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Championship Series Single Week | 1998-04-20 – 1998-04-26 | NEZAHÁJENO |
| `atlanta_verizon_2001` | Atlanta | Atlanta | World Series | 1998-04-27 – 1998-05-03 | NEZAHÁJENO |
| `munich` | Munich | Munich | World Series | 1998-04-27 – 1998-05-03 | NEZAHÁJENO |
| `prague_1999` | Prague | Prague | World Series | 1998-04-27 – 1998-05-03 | NEZAHÁJENO |
| `delray_beach` | Delray Beach | Delray Beach | World Series | 1998-05-04 – 1998-05-10 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Championship Series Single Week | 1998-05-04 – 1998-05-10 | NEZAHÁJENO |
| `rome` | Rome | Rome | Championship Series Single Week | 1998-05-11 – 1998-05-17 | NEZAHÁJENO |
| `poertschach_2008` | St. Pölten | St. Pölten | World Series | 1998-05-18 – 1998-05-24 | NEZAHÁJENO |
| `bologna_1998` | Bologna | Bologna | World Series | 1998-06-08 – 1998-06-14 | NEZAHÁJENO |
| `halle` | Halle | Halle | World Series | 1998-06-08 – 1998-06-14 | NEZAHÁJENO |
| `queens_club` | London | London | World Series | 1998-06-08 – 1998-06-14 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | World Series | 1998-06-15 – 1998-06-21 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | World Series | 1998-06-15 – 1998-06-21 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | World Series | 1998-07-06 – 1998-07-12 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | World Series | 1998-07-06 – 1998-07-12 | NEZAHÁJENO |
| `newport` | Newport | Newport | World Series | 1998-07-06 – 1998-07-12 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | Championship Series | 1998-07-20 – 1998-07-26 | NEZAHÁJENO |
| `washington` | Washington | Washington | Championship Series | 1998-07-20 – 1998-07-26 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | World Series | 1998-07-27 – 1998-08-02 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | World Series | 1998-07-27 – 1998-08-02 | NEZAHÁJENO |
| `umag` | Umag | Umag | World Series | 1998-07-27 – 1998-08-02 | NEZAHÁJENO |
| `belgrade_2012` | Amsterdam | Amsterdam | World Series | 1998-08-03 – 1998-08-08 | NEZAHÁJENO |
| `canadian_open` | Toronto | Toronto | Championship Series Single Week | 1998-08-03 – 1998-08-09 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Championship Series Single Week | 1998-08-10 – 1998-08-16 | NEZAHÁJENO |
| `san_marino_2000` | San Marino | San Marino | World Series | 1998-08-10 – 1998-08-16 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | Championship Series | 1998-08-17 – 1998-08-23 | NEZAHÁJENO |
| `new_haven_1998` | New Haven | New Haven | Championship Series | 1998-08-17 – 1998-08-23 | NEZAHÁJENO |
| `boston_1999` | Boston | Boston | World Series | 1998-08-24 – 1998-08-30 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | World Series | 1998-08-24 – 1998-08-30 | NEZAHÁJENO |
| `bangkok_2013` | Tashkent | Tashkent | World Series | 1998-09-14 – 1998-09-20 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | World Series | 1998-09-14 – 1998-09-20 | NEZAHÁJENO |
| `brighton_2000` | Bournemouth | Bournemouth | World Series | 1998-09-14 – 1998-09-20 | NEZAHÁJENO |
| `brussels` | Mallorca | Mallorca | World Series | 1998-09-28 – 1998-10-04 | NEZAHÁJENO |
| `toulouse_2000` | Toulouse | Toulouse | World Series | 1998-09-28 – 1998-10-04 | NEZAHÁJENO |
| `bangalore_2008` | Shanghai | Shanghai | World Series | 1998-10-05 – 1998-10-11 | NEZAHÁJENO |
| `basel` | Basel | Basel | World Series | 1998-10-05 – 1998-10-11 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | World Series | 1998-10-05 – 1998-10-11 | NEZAHÁJENO |
| `singapore_1999` | Singapore | Singapore | Championship Series | 1998-10-12 – 1998-10-18 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | Championship Series | 1998-10-12 – 1998-10-18 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | World Series | 1998-10-19 – 1998-10-25 | NEZAHÁJENO |
| `ostrava_1998` | Ostrava | Ostrava | World Series | 1998-10-19 – 1998-10-25 | NEZAHÁJENO |
| `acapulco` | Mexico City | Mexico City | World Series | 1998-10-26 – 1998-11-01 | NEZAHÁJENO |
| `stuttgart_indoor_masters` | Stuttgart | Stuttgart | Championship Series Single Week | 1998-10-26 – 1998-11-01 | NEZAHÁJENO |
| `bogota_colombia_2001` | Bogota | Bogota | World Series | 1998-11-02 – 1998-11-08 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Championship Series Single Week | 1998-11-02 – 1998-11-08 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | World Series | 1998-11-09 – 1998-11-15 | NEZAHÁJENO |
| `santiago_1998` | Santiago | Santiago | World Series | 1998-11-09 – 1998-11-15 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | World Series | 1998-11-09 – 1998-11-15 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Hannover | ATP Finals | 1998-11-23 – 1998-11-29 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 1999

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=1999) · 70 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | World Series | 1999-01-04 – 1999-01-10 | NEZAHÁJENO |
| `doha` | Doha | Doha | World Series | 1999-01-04 – 1999-01-10 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | World Series | 1999-01-11 – 1999-01-17 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | World Series | 1999-01-11 – 1999-01-17 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | World Series | 1999-02-01 – 1999-02-07 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | World Series | 1999-02-08 – 1999-02-14 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | World Series | 1999-02-08 – 1999-02-14 | NEZAHÁJENO |
| `st_petersburg` | Saint Petersburg | Saint Petersburg | World Series | 1999-02-08 – 1999-02-14 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | Championship Series | 1999-02-15 – 1999-02-21 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | Championship Series | 1999-02-15 – 1999-02-21 | NEZAHÁJENO |
| `sofia` | London | London | Championship Series | 1999-02-22 – 1999-02-28 | NEZAHÁJENO |
| `copenhagen_2003` | Copenhagen | Copenhagen | World Series | 1999-03-01 – 1999-03-07 | NEZAHÁJENO |
| `las_vegas_2008` | Scottsdale | Scottsdale | World Series | 1999-03-01 – 1999-03-07 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Championship Series Single Week | 1999-03-08 – 1999-03-14 | NEZAHÁJENO |
| `miami` | Miami | Miami | Championship Series Single Week | 1999-03-15 – 1999-03-28 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | World Series | 1999-03-22 – 1999-03-28 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | World Series | 1999-04-05 – 1999-04-11 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | World Series | 1999-04-05 – 1999-04-11 | NEZAHÁJENO |
| `hong_kong_salem_2002` | Hong Kong | Hong Kong | World Series | 1999-04-05 – 1999-04-11 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | Championship Series | 1999-04-12 – 1999-04-18 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | Championship Series | 1999-04-12 – 1999-04-18 | NEZAHÁJENO |
| `houston` | Orlando | Orlando | World Series | 1999-04-19 – 1999-04-25 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Championship Series Single Week | 1999-04-19 – 1999-04-25 | NEZAHÁJENO |
| `atlanta_verizon_2001` | Atlanta | Atlanta | World Series | 1999-04-26 – 1999-05-02 | NEZAHÁJENO |
| `munich` | Munich | Munich | World Series | 1999-04-26 – 1999-05-02 | NEZAHÁJENO |
| `prague_1999` | Prague | Prague | World Series | 1999-04-26 – 1999-05-02 | NEZAHÁJENO |
| `delray_beach` | Delray Beach | Delray Beach | World Series | 1999-05-03 – 1999-05-09 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Championship Series Single Week | 1999-05-03 – 1999-05-09 | NEZAHÁJENO |
| `rome` | Rome | Rome | Championship Series Single Week | 1999-05-10 – 1999-05-16 | NEZAHÁJENO |
| `poertschach_2008` | St. Pölten | St. Pölten | World Series | 1999-05-17 – 1999-05-23 | NEZAHÁJENO |
| `halle` | Halle | Halle | World Series | 1999-06-07 – 1999-06-13 | NEZAHÁJENO |
| `merano_1999` | Merano | Merano | World Series | 1999-06-07 – 1999-06-13 | NEZAHÁJENO |
| `queens_club` | London | London | World Series | 1999-06-07 – 1999-06-13 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | World Series | 1999-06-14 – 1999-06-20 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | World Series | 1999-06-14 – 1999-06-20 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | World Series | 1999-07-05 – 1999-07-11 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | World Series | 1999-07-05 – 1999-07-11 | NEZAHÁJENO |
| `newport` | Newport | Newport | World Series | 1999-07-05 – 1999-07-11 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | Championship Series | 1999-07-19 – 1999-07-25 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | Championship Series | 1999-07-26 – 1999-08-01 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | World Series | 1999-07-26 – 1999-08-01 | NEZAHÁJENO |
| `umag` | Umag | Umag | World Series | 1999-07-26 – 1999-08-01 | NEZAHÁJENO |
| `belgrade_2012` | Amsterdam | Amsterdam | World Series | 1999-08-02 – 1999-08-08 | NEZAHÁJENO |
| `canadian_open` | Montreal | Montreal | Championship Series Single Week | 1999-08-02 – 1999-08-08 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Championship Series Single Week | 1999-08-09 – 1999-08-15 | NEZAHÁJENO |
| `san_marino_2000` | San Marino | San Marino | World Series | 1999-08-09 – 1999-08-15 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | Championship Series | 1999-08-16 – 1999-08-22 | NEZAHÁJENO |
| `washington` | Washington | Washington | Championship Series | 1999-08-16 – 1999-08-22 | NEZAHÁJENO |
| `boston_1999` | Boston | Boston | World Series | 1999-08-23 – 1999-08-29 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | World Series | 1999-08-23 – 1999-08-29 | NEZAHÁJENO |
| `bangkok_2013` | Tashkent | Tashkent | World Series | 1999-09-13 – 1999-09-19 | NEZAHÁJENO |
| `brighton_2000` | Bournemouth | Bournemouth | World Series | 1999-09-13 – 1999-09-19 | NEZAHÁJENO |
| `brussels` | Mallorca | Mallorca | World Series | 1999-09-13 – 1999-09-19 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | World Series | 1999-09-27 – 1999-10-03 | NEZAHÁJENO |
| `toulouse_2000` | Toulouse | Toulouse | World Series | 1999-09-27 – 1999-10-03 | NEZAHÁJENO |
| `bangalore_2008` | Shanghai | Shanghai | World Series | 1999-10-04 – 1999-10-10 | NEZAHÁJENO |
| `basel` | Basel | Basel | World Series | 1999-10-04 – 1999-10-10 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | World Series | 1999-10-04 – 1999-10-10 | NEZAHÁJENO |
| `singapore_1999` | Singapore | Singapore | Championship Series | 1999-10-11 – 1999-10-17 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | Championship Series | 1999-10-11 – 1999-10-17 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | World Series | 1999-10-18 – 1999-10-24 | NEZAHÁJENO |
| `stuttgart_indoor_masters` | Stuttgart | Stuttgart | Championship Series Single Week | 1999-10-25 – 1999-10-31 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Championship Series Single Week | 1999-11-01 – 1999-11-07 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | World Series | 1999-11-08 – 1999-11-14 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | World Series | 1999-11-08 – 1999-11-14 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Hannover | ATP Finals | 1999-11-22 – 1999-11-28 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2000

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2000) · 69 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | International Series | 2000-01-03 – 2000-01-09 | NEZAHÁJENO |
| `doha` | Doha | Doha | International Series | 2000-01-03 – 2000-01-09 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | International Series | 2000-01-03 – 2000-01-09 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | International Series | 2000-01-10 – 2000-01-16 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | International Series | 2000-01-10 – 2000-01-16 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | International Series | 2000-02-07 – 2000-02-13 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | International Series | 2000-02-07 – 2000-02-13 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | International Series | 2000-02-07 – 2000-02-13 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | International Series Gold | 2000-02-14 – 2000-02-20 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | International Series Gold | 2000-02-14 – 2000-02-20 | NEZAHÁJENO |
| `acapulco` | Mexico City | Mexico City | International Series Gold | 2000-02-21 – 2000-02-27 | NEZAHÁJENO |
| `sofia` | London | London | International Series Gold | 2000-02-21 – 2000-02-27 | NEZAHÁJENO |
| `copenhagen_2003` | Copenhagen | Copenhagen | International Series | 2000-02-28 – 2000-03-05 | NEZAHÁJENO |
| `cordoba` | Santiago | Santiago | International Series | 2000-02-28 – 2000-03-05 | NEZAHÁJENO |
| `delray_beach` | Delray Beach | Delray Beach | International Series | 2000-02-28 – 2000-03-05 | NEZAHÁJENO |
| `bogota_colombia_2001` | Bogotá | Bogotá | International Series | 2000-03-06 – 2000-03-12 | NEZAHÁJENO |
| `las_vegas_2008` | Scottsdale | Scottsdale | International Series | 2000-03-06 – 2000-03-12 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Masters Series | 2000-03-13 – 2000-03-19 | NEZAHÁJENO |
| `miami` | Miami | Miami | Masters Series | 2000-03-20 – 2000-04-02 | NEZAHÁJENO |
| `atlanta_verizon_2001` | Atlanta | Atlanta | International Series | 2000-04-10 – 2000-04-16 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | International Series | 2000-04-10 – 2000-04-16 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | International Series | 2000-04-10 – 2000-04-16 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Masters Series | 2000-04-17 – 2000-04-23 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | International Series Gold | 2000-04-24 – 2000-04-30 | NEZAHÁJENO |
| `brussels` | Mallorca | Mallorca | International Series | 2000-05-01 – 2000-05-07 | NEZAHÁJENO |
| `houston` | Orlando | Orlando | International Series | 2000-05-01 – 2000-05-07 | NEZAHÁJENO |
| `munich` | Munich | Munich | International Series | 2000-05-01 – 2000-05-07 | NEZAHÁJENO |
| `rome` | Rome | Rome | Masters Series | 2000-05-08 – 2000-05-14 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Masters Series | 2000-05-15 – 2000-05-21 | NEZAHÁJENO |
| `poertschach_2008` | St. Pölten | St. Pölten | International Series | 2000-05-22 – 2000-05-28 | NEZAHÁJENO |
| `halle` | Halle | Halle | International Series | 2000-06-12 – 2000-06-18 | NEZAHÁJENO |
| `queens_club` | London | London | International Series | 2000-06-12 – 2000-06-18 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | International Series | 2000-06-19 – 2000-06-25 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | International Series | 2000-06-19 – 2000-06-25 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | International Series | 2000-07-10 – 2000-07-16 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | International Series | 2000-07-10 – 2000-07-16 | NEZAHÁJENO |
| `newport` | Newport | Newport | International Series | 2000-07-10 – 2000-07-16 | NEZAHÁJENO |
| `belgrade_2012` | Amsterdam | Amsterdam | International Series | 2000-07-17 – 2000-07-23 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | International Series Gold | 2000-07-17 – 2000-07-23 | NEZAHÁJENO |
| `umag` | Umag | Umag | International Series | 2000-07-17 – 2000-07-23 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | International Series Gold | 2000-07-24 – 2000-07-30 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | International Series | 2000-07-24 – 2000-07-30 | NEZAHÁJENO |
| `san_marino_2000` | San Marino | San Marino | International Series | 2000-07-24 – 2000-07-30 | NEZAHÁJENO |
| `canadian_open` | Toronto | Toronto | Masters Series | 2000-07-31 – 2000-08-06 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Masters Series | 2000-08-07 – 2000-08-13 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | International Series Gold | 2000-08-14 – 2000-08-20 | NEZAHÁJENO |
| `washington` | Washington | Washington | International Series Gold | 2000-08-14 – 2000-08-20 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | International Series | 2000-08-21 – 2000-08-27 | NEZAHÁJENO |
| `bangkok_2013` | Tashkent | Tashkent | International Series | 2000-09-11 – 2000-09-17 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | International Series | 2000-09-11 – 2000-09-17 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | International Series | 2000-09-25 – 2000-10-01 | NEZAHÁJENO |
| `hong_kong_salem_2002` | Hong Kong | Hong Kong | International Series | 2000-10-02 – 2000-10-08 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | International Series Gold | 2000-10-09 – 2000-10-15 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | International Series Gold | 2000-10-09 – 2000-10-15 | NEZAHÁJENO |
| `bangalore_2008` | Shanghai | Shanghai | International Series | 2000-10-16 – 2000-10-22 | NEZAHÁJENO |
| `toulouse_2000` | Toulouse | Toulouse | International Series | 2000-10-16 – 2000-10-22 | NEZAHÁJENO |
| `basel` | Basel | Basel | International Series | 2000-10-23 – 2000-10-29 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | International Series | 2000-10-23 – 2000-10-29 | NEZAHÁJENO |
| `stuttgart_indoor_masters` | Stuttgart | Stuttgart | Masters Series | 2000-10-30 – 2000-11-05 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | International Series | 2000-11-06 – 2000-11-12 | NEZAHÁJENO |
| `st_petersburg` | Saint Petersburg | Saint Petersburg | International Series | 2000-11-06 – 2000-11-12 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Masters Series | 2000-11-13 – 2000-11-19 | NEZAHÁJENO |
| `brighton_2000` | Brighton | Brighton | International Series | 2000-11-20 – 2000-11-26 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | International Series | 2000-11-20 – 2000-11-26 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Lisbon | ATP Finals | 2000-11-27 – 2000-12-03 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2001

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2001) · 69 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | International Series | 2001-01-01 – 2001-01-07 | NEZAHÁJENO |
| `doha` | Doha | Doha | International Series | 2001-01-01 – 2001-01-07 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | International Series | 2001-01-01 – 2001-01-07 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | International Series | 2001-01-08 – 2001-01-14 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | International Series | 2001-01-08 – 2001-01-14 | NEZAHÁJENO |
| `bogota_colombia_2001` | Bogotá | Bogotá | International Series | 2001-01-28 – 2001-02-03 | NEZAHÁJENO |
| `sofia` | Milan | Milan | International Series | 2001-01-29 – 2001-02-04 | NEZAHÁJENO |
| `copenhagen_2003` | Copenhagen | Copenhagen | International Series | 2001-02-12 – 2001-02-18 | NEZAHÁJENO |
| `cordoba` | Viña del Mar | Viña del Mar | International Series | 2001-02-12 – 2001-02-18 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | International Series | 2001-02-12 – 2001-02-18 | NEZAHÁJENO |
| `buenos_aires` | Buenos Aires | Buenos Aires | International Series | 2001-02-19 – 2001-02-25 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | International Series Gold | 2001-02-19 – 2001-02-25 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | International Series Gold | 2001-02-19 – 2001-02-25 | NEZAHÁJENO |
| `acapulco` | Acapulco | Acapulco | International Series Gold | 2001-02-26 – 2001-03-04 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | International Series | 2001-02-26 – 2001-03-04 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | International Series Gold | 2001-02-26 – 2001-03-04 | NEZAHÁJENO |
| `delray_beach` | Delray Beach | Delray Beach | International Series | 2001-03-05 – 2001-03-11 | NEZAHÁJENO |
| `las_vegas_2008` | Scottsdale | Scottsdale | International Series | 2001-03-05 – 2001-03-11 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Masters Series | 2001-03-12 – 2001-03-18 | NEZAHÁJENO |
| `miami` | Miami | Miami | Masters Series | 2001-03-19 – 2001-04-01 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | International Series | 2001-04-09 – 2001-04-15 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | International Series | 2001-04-09 – 2001-04-15 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Masters Series | 2001-04-16 – 2001-04-22 | NEZAHÁJENO |
| `atlanta_verizon_2001` | Atlanta | Atlanta | International Series | 2001-04-23 – 2001-04-29 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | International Series Gold | 2001-04-23 – 2001-04-29 | NEZAHÁJENO |
| `brussels` | Mallorca | Mallorca | International Series | 2001-04-30 – 2001-05-06 | NEZAHÁJENO |
| `houston` | Houston | Houston | International Series | 2001-04-30 – 2001-05-06 | NEZAHÁJENO |
| `munich` | Munich | Munich | International Series | 2001-04-30 – 2001-05-06 | NEZAHÁJENO |
| `rome` | Rome | Rome | Masters Series | 2001-05-07 – 2001-05-13 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Masters Series | 2001-05-14 – 2001-05-20 | NEZAHÁJENO |
| `poertschach_2008` | St. Pölten | St. Pölten | International Series | 2001-05-21 – 2001-05-27 | NEZAHÁJENO |
| `halle` | Halle | Halle | International Series | 2001-06-11 – 2001-06-17 | NEZAHÁJENO |
| `queens_club` | London | London | International Series | 2001-06-11 – 2001-06-17 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | International Series | 2001-06-18 – 2001-06-24 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | International Series | 2001-06-18 – 2001-06-24 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | International Series | 2001-07-09 – 2001-07-15 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | International Series | 2001-07-09 – 2001-07-15 | NEZAHÁJENO |
| `newport` | Newport | Newport | International Series | 2001-07-09 – 2001-07-15 | NEZAHÁJENO |
| `belgrade_2012` | Amersfoort | Amersfoort | International Series | 2001-07-16 – 2001-07-22 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | International Series Gold | 2001-07-16 – 2001-07-22 | NEZAHÁJENO |
| `umag` | Umag | Umag | International Series | 2001-07-16 – 2001-07-22 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | International Series Gold | 2001-07-23 – 2001-07-29 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | International Series | 2001-07-23 – 2001-07-29 | NEZAHÁJENO |
| `warsaw_2008` | Sopot | Sopot | International Series | 2001-07-23 – 2001-07-29 | NEZAHÁJENO |
| `canadian_open` | Montreal | Montreal | Masters Series | 2001-07-30 – 2001-08-05 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Masters Series | 2001-08-06 – 2001-08-12 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | International Series | 2001-08-13 – 2001-08-19 | NEZAHÁJENO |
| `washington` | Washington | Washington | International Series | 2001-08-13 – 2001-08-19 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | International Series | 2001-08-20 – 2001-08-26 | NEZAHÁJENO |
| `bangkok_2013` | Tashkent | Tashkent | International Series | 2001-09-10 – 2001-09-16 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | International Series | 2001-09-10 – 2001-09-16 | NEZAHÁJENO |
| `sao_paulo` | Costa do Sauípe | Costa do Sauípe | International Series | 2001-09-10 – 2001-09-16 | NEZAHÁJENO |
| `bangalore_2008` | Shanghai | Shanghai | International Series | 2001-09-17 – 2001-09-23 | NEZAHÁJENO |
| `hong_kong_salem_2002` | Hong Kong | Hong Kong | International Series | 2001-09-24 – 2001-09-30 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | International Series | 2001-09-24 – 2001-09-30 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | International Series | 2001-10-01 – 2001-10-07 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | International Series Gold | 2001-10-01 – 2001-10-07 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | International Series | 2001-10-08 – 2001-10-14 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | International Series Gold | 2001-10-08 – 2001-10-14 | NEZAHÁJENO |
| `stuttgart_indoor_masters` | Stuttgart | Stuttgart | Masters Series | 2001-10-15 – 2001-10-21 | NEZAHÁJENO |
| `basel` | Basel | Basel | International Series | 2001-10-22 – 2001-10-28 | NEZAHÁJENO |
| `st_petersburg` | Saint Petersburg | Saint Petersburg | International Series | 2001-10-22 – 2001-10-28 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | International Series | 2001-10-22 – 2001-10-28 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Masters Series | 2001-10-29 – 2001-11-04 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Sydney | ATP Finals | 2001-11-12 – 2001-11-18 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2002

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2002) · 66 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | International Series | 2001-12-31 – 2002-01-06 | NEZAHÁJENO |
| `doha` | Doha | Doha | International Series | 2001-12-31 – 2002-01-06 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | International Series | 2001-12-31 – 2002-01-06 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | International Series | 2002-01-07 – 2002-01-13 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | International Series | 2002-01-07 – 2002-01-13 | NEZAHÁJENO |
| `sofia` | Milan | Milan | International Series | 2002-01-28 – 2002-02-03 | NEZAHÁJENO |
| `copenhagen_2003` | Copenhagen | Copenhagen | International Series | 2002-02-11 – 2002-02-17 | NEZAHÁJENO |
| `cordoba` | Viña del Mar | Viña del Mar | International Series | 2002-02-11 – 2002-02-17 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | International Series | 2002-02-11 – 2002-02-17 | NEZAHÁJENO |
| `buenos_aires` | Buenos Aires | Buenos Aires | International Series | 2002-02-18 – 2002-02-24 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | International Series Gold | 2002-02-18 – 2002-02-24 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | International Series Gold | 2002-02-18 – 2002-02-24 | NEZAHÁJENO |
| `acapulco` | Acapulco | Acapulco | International Series Gold | 2002-02-25 – 2002-03-03 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | International Series | 2002-02-25 – 2002-03-03 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | International Series Gold | 2002-02-25 – 2002-03-03 | NEZAHÁJENO |
| `delray_beach` | Delray Beach | Delray Beach | International Series | 2002-03-04 – 2002-03-10 | NEZAHÁJENO |
| `las_vegas_2008` | Scottsdale | Scottsdale | International Series | 2002-03-04 – 2002-03-10 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Masters Series | 2002-03-11 – 2002-03-17 | NEZAHÁJENO |
| `miami` | Miami | Miami | Masters Series | 2002-03-18 – 2002-03-31 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | International Series | 2002-04-08 – 2002-04-14 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | International Series | 2002-04-08 – 2002-04-14 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Masters Series | 2002-04-15 – 2002-04-21 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | International Series Gold | 2002-04-22 – 2002-04-28 | NEZAHÁJENO |
| `houston` | Houston | Houston | International Series | 2002-04-22 – 2002-04-28 | NEZAHÁJENO |
| `brussels` | Mallorca | Mallorca | International Series | 2002-04-29 – 2002-05-05 | NEZAHÁJENO |
| `munich` | Munich | Munich | International Series | 2002-04-29 – 2002-05-05 | NEZAHÁJENO |
| `rome` | Rome | Rome | Masters Series | 2002-05-06 – 2002-05-12 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Masters Series | 2002-05-13 – 2002-05-19 | NEZAHÁJENO |
| `poertschach_2008` | St. Pölten | St. Pölten | International Series | 2002-05-20 – 2002-05-26 | NEZAHÁJENO |
| `halle` | Halle | Halle | International Series | 2002-06-10 – 2002-06-16 | NEZAHÁJENO |
| `queens_club` | London | London | International Series | 2002-06-10 – 2002-06-16 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | International Series | 2002-06-17 – 2002-06-23 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | International Series | 2002-06-17 – 2002-06-23 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | International Series | 2002-07-08 – 2002-07-14 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | International Series | 2002-07-08 – 2002-07-14 | NEZAHÁJENO |
| `newport` | Newport | Newport | International Series | 2002-07-08 – 2002-07-14 | NEZAHÁJENO |
| `belgrade_2012` | Amersfoort | Amersfoort | International Series | 2002-07-15 – 2002-07-21 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | International Series Gold | 2002-07-15 – 2002-07-21 | NEZAHÁJENO |
| `umag` | Umag | Umag | International Series | 2002-07-15 – 2002-07-21 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | International Series Gold | 2002-07-22 – 2002-07-28 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | International Series | 2002-07-22 – 2002-07-28 | NEZAHÁJENO |
| `warsaw_2008` | Sopot | Sopot | International Series | 2002-07-22 – 2002-07-28 | NEZAHÁJENO |
| `canadian_open` | Toronto | Toronto | Masters Series | 2002-07-29 – 2002-08-04 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Masters Series | 2002-08-05 – 2002-08-11 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | International Series | 2002-08-12 – 2002-08-18 | NEZAHÁJENO |
| `washington` | Washington | Washington | International Series | 2002-08-12 – 2002-08-18 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | International Series | 2002-08-19 – 2002-08-25 | NEZAHÁJENO |
| `bangkok_2013` | Tashkent | Tashkent | International Series | 2002-09-09 – 2002-09-15 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | International Series | 2002-09-09 – 2002-09-15 | NEZAHÁJENO |
| `sao_paulo` | Costa do Sauipe | Costa do Sauipe | International Series | 2002-09-09 – 2002-09-15 | NEZAHÁJENO |
| `hong_kong_salem_2002` | Hong Kong | Hong Kong | International Series | 2002-09-23 – 2002-09-29 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | International Series | 2002-09-23 – 2002-09-29 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | International Series | 2002-09-30 – 2002-10-06 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | International Series Gold | 2002-09-30 – 2002-10-06 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | International Series | 2002-10-07 – 2002-10-13 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | International Series Gold | 2002-10-07 – 2002-10-13 | NEZAHÁJENO |
| `madrid` | Madrid | Madrid | Masters Series | 2002-10-14 – 2002-10-20 | NEZAHÁJENO |
| `basel` | Basel | Basel | International Series | 2002-10-21 – 2002-10-27 | NEZAHÁJENO |
| `st_petersburg` | Saint Petersburg | Saint Petersburg | International Series | 2002-10-21 – 2002-10-27 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | International Series | 2002-10-21 – 2002-10-27 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Masters Series | 2002-10-28 – 2002-11-03 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Shanghai | ATP Finals | 2002-11-11 – 2002-11-17 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2003

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2003) · 67 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | International Series | 2002-12-30 – 2003-01-05 | NEZAHÁJENO |
| `doha` | Doha | Doha | International Series | 2002-12-30 – 2003-01-05 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | International Series | 2002-12-30 – 2003-01-05 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | International Series | 2003-01-06 – 2003-01-12 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | International Series | 2003-01-06 – 2003-01-12 | NEZAHÁJENO |
| `sofia` | Milan | Milan | International Series | 2003-01-27 – 2003-02-02 | NEZAHÁJENO |
| `cordoba` | Viña del Mar | Viña del Mar | International Series | 2003-02-10 – 2003-02-16 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | International Series | 2003-02-10 – 2003-02-16 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | International Series | 2003-02-10 – 2003-02-16 | NEZAHÁJENO |
| `buenos_aires` | Buenos Aires | Buenos Aires | International Series | 2003-02-17 – 2003-02-23 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | International Series Gold | 2003-02-17 – 2003-02-23 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | International Series Gold | 2003-02-17 – 2003-02-23 | NEZAHÁJENO |
| `acapulco` | Acapulco | Acapulco | International Series Gold | 2003-02-24 – 2003-03-02 | NEZAHÁJENO |
| `copenhagen_2003` | Copenhagen | Copenhagen | International Series | 2003-02-24 – 2003-03-02 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | International Series Gold | 2003-02-24 – 2003-03-02 | NEZAHÁJENO |
| `delray_beach` | Delray Beach | Delray Beach | International Series | 2003-03-03 – 2003-03-09 | NEZAHÁJENO |
| `las_vegas_2008` | Scottsdale | Scottsdale | International Series | 2003-03-03 – 2003-03-09 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Masters Series | 2003-03-10 – 2003-03-16 | NEZAHÁJENO |
| `miami` | Miami | Miami | Masters Series | 2003-03-17 – 2003-03-30 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | International Series | 2003-04-07 – 2003-04-13 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | International Series | 2003-04-07 – 2003-04-13 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Masters Series | 2003-04-14 – 2003-04-20 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | International Series Gold | 2003-04-21 – 2003-04-27 | NEZAHÁJENO |
| `houston` | Houston | Houston | International Series | 2003-04-21 – 2003-04-27 | NEZAHÁJENO |
| `brussels` | Valencia | Valencia | International Series | 2003-04-28 – 2003-05-04 | NEZAHÁJENO |
| `munich` | Munich | Munich | International Series | 2003-04-28 – 2003-05-04 | NEZAHÁJENO |
| `rome` | Rome | Rome | Masters Series | 2003-05-05 – 2003-05-11 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Masters Series | 2003-05-12 – 2003-05-18 | NEZAHÁJENO |
| `poertschach_2008` | St. Pölten | St. Pölten | International Series | 2003-05-19 – 2003-05-25 | NEZAHÁJENO |
| `halle` | Halle | Halle | International Series | 2003-06-09 – 2003-06-15 | NEZAHÁJENO |
| `queens_club` | London | London | International Series | 2003-06-09 – 2003-06-15 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | International Series | 2003-06-16 – 2003-06-22 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | International Series | 2003-06-16 – 2003-06-22 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | International Series | 2003-07-07 – 2003-07-13 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | International Series | 2003-07-07 – 2003-07-13 | NEZAHÁJENO |
| `newport` | Newport | Newport | International Series | 2003-07-07 – 2003-07-13 | NEZAHÁJENO |
| `belgrade_2012` | Amersfoort | Amersfoort | International Series | 2003-07-14 – 2003-07-20 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | International Series Gold | 2003-07-14 – 2003-07-20 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | International Series | 2003-07-21 – 2003-07-27 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | International Series Gold | 2003-07-21 – 2003-07-27 | NEZAHÁJENO |
| `umag` | Umag | Umag | International Series | 2003-07-21 – 2003-07-27 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | International Series | 2003-07-28 – 2003-08-03 | NEZAHÁJENO |
| `warsaw_2008` | Sopot | Sopot | International Series | 2003-07-28 – 2003-08-03 | NEZAHÁJENO |
| `washington` | Washington | Washington | International Series | 2003-07-28 – 2003-08-03 | NEZAHÁJENO |
| `canadian_open` | Montreal | Montreal | Masters Series | 2003-08-04 – 2003-08-10 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Masters Series | 2003-08-11 – 2003-08-17 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | International Series | 2003-08-18 – 2003-08-24 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | International Series | 2003-09-08 – 2003-09-14 | NEZAHÁJENO |
| `sao_paulo` | Costa do Sauípe | Costa do Sauípe | International Series | 2003-09-08 – 2003-09-14 | NEZAHÁJENO |
| `bangalore_2008` | Shanghai | Shanghai | International Series | 2003-09-22 – 2003-09-28 | NEZAHÁJENO |
| `bangkok_2013` | Bangkok | Bangkok | International Series | 2003-09-22 – 2003-09-28 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | International Series | 2003-09-22 – 2003-09-28 | NEZAHÁJENO |
| `metz` | Metz | Metz | International Series | 2003-09-29 – 2003-10-05 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | International Series | 2003-09-29 – 2003-10-05 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | International Series Gold | 2003-09-29 – 2003-10-05 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | International Series | 2003-10-06 – 2003-10-12 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | International Series Gold | 2003-10-06 – 2003-10-12 | NEZAHÁJENO |
| `madrid` | Madrid | Madrid | Masters Series | 2003-10-13 – 2003-10-19 | NEZAHÁJENO |
| `basel` | Basel | Basel | International Series | 2003-10-20 – 2003-10-26 | NEZAHÁJENO |
| `st_petersburg` | Saint Petersburg | Saint Petersburg | International Series | 2003-10-20 – 2003-10-26 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | International Series | 2003-10-20 – 2003-10-26 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Masters Series | 2003-10-27 – 2003-11-02 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Houston | ATP Finals | 2003-11-10 – 2003-11-16 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2004

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2004) · 67 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | International Series | 2004-01-05 – 2004-01-11 | NEZAHÁJENO |
| `doha` | Doha | Doha | International Series | 2004-01-05 – 2004-01-11 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | International Series | 2004-01-05 – 2004-01-11 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | International Series | 2004-01-12 – 2004-01-18 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | International Series | 2004-01-12 – 2004-01-18 | NEZAHÁJENO |
| `cordoba` | Viña del Mar | Viña del Mar | International Series | 2004-02-09 – 2004-02-15 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | International Series | 2004-02-09 – 2004-02-15 | NEZAHÁJENO |
| `sofia` | Milan | Milan | International Series | 2004-02-09 – 2004-02-15 | NEZAHÁJENO |
| `buenos_aires` | Buenos Aires | Buenos Aires | International Series | 2004-02-16 – 2004-02-22 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | International Series Gold | 2004-02-16 – 2004-02-22 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | International Series Gold | 2004-02-16 – 2004-02-22 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | International Series | 2004-02-23 – 2004-02-29 | NEZAHÁJENO |
| `sao_paulo` | Costa do Sauípe | Costa do Sauípe | International Series | 2004-02-23 – 2004-02-29 | NEZAHÁJENO |
| `acapulco` | Acapulco | Acapulco | International Series Gold | 2004-03-01 – 2004-03-07 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | International Series Gold | 2004-03-01 – 2004-03-07 | NEZAHÁJENO |
| `las_vegas_2008` | Scottsdale | Scottsdale | International Series | 2004-03-01 – 2004-03-07 | NEZAHÁJENO |
| `indian_wells` | Indian Wells | Indian Wells | Masters Series | 2004-03-08 – 2004-03-21 | NEZAHÁJENO |
| `miami` | Miami | Miami | Masters Series | 2004-03-22 – 2004-04-04 | NEZAHÁJENO |
| `brussels` | Valencia | Valencia | International Series | 2004-04-12 – 2004-04-18 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | International Series | 2004-04-12 – 2004-04-18 | NEZAHÁJENO |
| `houston` | Houston | Houston | International Series | 2004-04-12 – 2004-04-18 | NEZAHÁJENO |
| `monte_carlo` | Monte Carlo | Monte Carlo | Masters Series | 2004-04-19 – 2004-04-25 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | International Series Gold | 2004-04-26 – 2004-05-02 | NEZAHÁJENO |
| `munich` | Munich | Munich | International Series | 2004-04-26 – 2004-05-02 | NEZAHÁJENO |
| `rome` | Rome | Rome | Masters Series | 2004-05-03 – 2004-05-09 | NEZAHÁJENO |
| `hamburg` | Hamburg | Hamburg | Masters Series | 2004-05-10 – 2004-05-16 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | International Series | 2004-05-17 – 2004-05-23 | NEZAHÁJENO |
| `poertschach_2008` | St. Pölten | St. Pölten | International Series | 2004-05-17 – 2004-05-23 | NEZAHÁJENO |
| `halle` | Halle | Halle | International Series | 2004-06-07 – 2004-06-13 | NEZAHÁJENO |
| `queens_club` | London | London | International Series | 2004-06-07 – 2004-06-13 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | International Series | 2004-06-14 – 2004-06-20 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | International Series | 2004-06-14 – 2004-06-20 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | International Series | 2004-07-05 – 2004-07-11 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | International Series | 2004-07-05 – 2004-07-11 | NEZAHÁJENO |
| `newport` | Newport | Newport | International Series | 2004-07-05 – 2004-07-11 | NEZAHÁJENO |
| `belgrade_2012` | Amersfoort | Amersfoort | International Series | 2004-07-12 – 2004-07-18 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | International Series | 2004-07-12 – 2004-07-18 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | International Series Gold | 2004-07-12 – 2004-07-18 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | International Series | 2004-07-19 – 2004-07-25 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | International Series Gold | 2004-07-19 – 2004-07-25 | NEZAHÁJENO |
| `umag` | Umag | Umag | International Series | 2004-07-19 – 2004-07-25 | NEZAHÁJENO |
| `canadian_open` | Toronto | Toronto | Masters Series | 2004-07-26 – 2004-08-01 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Masters Series | 2004-08-02 – 2004-08-08 | NEZAHÁJENO |
| `warsaw_2008` | Sopot | Sopot | International Series | 2004-08-09 – 2004-08-15 | NEZAHÁJENO |
| `washington` | Washington | Washington | International Series | 2004-08-16 – 2004-08-22 | NEZAHÁJENO |
| `winston_salem` | Long Island | Long Island | International Series | 2004-08-23 – 2004-08-29 | NEZAHÁJENO |
| `beijing` | Beijing | Beijing | International Series | 2004-09-13 – 2004-09-19 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | International Series | 2004-09-13 – 2004-09-19 | NEZAHÁJENO |
| `delray_beach` | Delray Beach | Delray Beach | International Series | 2004-09-13 – 2004-09-19 | NEZAHÁJENO |
| `bangalore_2008` | Shanghai | Shanghai | International Series | 2004-09-27 – 2004-10-03 | NEZAHÁJENO |
| `bangkok_2013` | Bangkok | Bangkok | International Series | 2004-09-27 – 2004-10-03 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | International Series | 2004-09-27 – 2004-10-03 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | International Series | 2004-10-04 – 2004-10-10 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | International Series Gold | 2004-10-04 – 2004-10-10 | NEZAHÁJENO |
| `metz` | Metz | Metz | International Series | 2004-10-11 – 2004-10-17 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | International Series | 2004-10-11 – 2004-10-17 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | International Series Gold | 2004-10-11 – 2004-10-17 | NEZAHÁJENO |
| `madrid` | Madrid | Madrid | Masters Series | 2004-10-18 – 2004-10-24 | NEZAHÁJENO |
| `basel` | Basel | Basel | International Series | 2004-10-25 – 2004-10-31 | NEZAHÁJENO |
| `st_petersburg` | Saint Petersburg | Saint Petersburg | International Series | 2004-10-25 – 2004-10-31 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | International Series | 2004-10-25 – 2004-10-31 | NEZAHÁJENO |
| `paris_masters` | Paris | Paris | Masters Series | 2004-11-01 – 2004-11-07 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | Houston | ATP Finals | 2004-11-15 – 2004-11-21 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2005

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2005) · 67 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | International Series | 2005-01-03 – 2005-01-09 | NEZAHÁJENO |
| `doha` | Doha | Doha | International Series | 2005-01-03 – 2005-01-09 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | International Series | 2005-01-03 – 2005-01-09 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | International Series | 2005-01-10 – 2005-01-16 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | International Series | 2005-01-10 – 2005-01-16 | NEZAHÁJENO |
| `cordoba` | Viña del Mar | Viña del Mar | International Series | 2005-01-31 – 2005-02-06 | NEZAHÁJENO |
| `delray_beach` | Delray Beach | Delray Beach | International Series | 2005-01-31 – 2005-02-06 | NEZAHÁJENO |
| `sofia` | Milan | Milan | International Series | 2005-01-31 – 2005-02-06 | NEZAHÁJENO |
| `buenos_aires` | Buenos Aires | Buenos Aires | International Series | 2005-02-07 – 2005-02-13 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | International Series | 2005-02-07 – 2005-02-13 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | International Series | 2005-02-07 – 2005-02-13 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | International Series Gold | 2005-02-14 – 2005-02-20 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | International Series Gold | 2005-02-14 – 2005-02-20 | NEZAHÁJENO |
| `sao_paulo` | Costa do Sauípe | Costa do Sauípe | International Series | 2005-02-14 – 2005-02-20 | NEZAHÁJENO |
| `acapulco` | Acapulco | Acapulco | International Series Gold | 2005-02-21 – 2005-02-27 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | International Series Gold | 2005-02-21 – 2005-02-27 | NEZAHÁJENO |
| `las_vegas_2008` | Scottsdale | Scottsdale | International Series | 2005-02-21 – 2005-02-27 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters Series | 2005-03-07 – 2005-03-20 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters Series | 2005-03-21 – 2005-04-03 | NEZAHÁJENO |
| `brussels` | Valencia | Valencia | International Series | 2005-04-04 – 2005-04-10 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | International Series | 2005-04-04 – 2005-04-10 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters Series | 2005-04-11 – 2005-04-17 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | International Series Gold | 2005-04-18 – 2005-04-24 | NEZAHÁJENO |
| `houston` | Houston | Houston | International Series | 2005-04-18 – 2005-04-24 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | International Series | 2005-04-25 – 2005-05-01 | NEZAHÁJENO |
| `munich` | Munich | Munich | International Series | 2005-04-25 – 2005-05-01 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters Series | 2005-05-02 – 2005-05-08 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | Masters Series | 2005-05-09 – 2005-05-15 | NEZAHÁJENO |
| `poertschach_2008` | St. Pölten | St. Pölten | International Series | 2005-05-16 – 2005-05-22 | NEZAHÁJENO |
| `halle` | Halle | Halle | International Series | 2005-06-06 – 2005-06-12 | NEZAHÁJENO |
| `queens_club` | London | London | International Series | 2005-06-06 – 2005-06-12 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | International Series | 2005-06-13 – 2005-06-19 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | International Series | 2005-06-13 – 2005-06-19 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | International Series | 2005-07-04 – 2005-07-10 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | International Series | 2005-07-04 – 2005-07-10 | NEZAHÁJENO |
| `newport` | Newport | Newport | International Series | 2005-07-04 – 2005-07-10 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | International Series | 2005-07-18 – 2005-07-24 | NEZAHÁJENO |
| `belgrade_2012` | Amersfoort | Amersfoort | International Series | 2005-07-18 – 2005-07-24 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | International Series Gold | 2005-07-18 – 2005-07-24 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | International Series Gold | 2005-07-25 – 2005-07-31 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | International Series | 2005-07-25 – 2005-07-31 | NEZAHÁJENO |
| `umag` | Umag | Umag | International Series | 2005-07-25 – 2005-07-31 | NEZAHÁJENO |
| `warsaw_2008` | Sopot | Sopot | International Series | 2005-08-01 – 2005-08-07 | NEZAHÁJENO |
| `washington` | Washington | Washington | International Series | 2005-08-01 – 2005-08-07 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters Series | 2005-08-08 – 2005-08-14 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters Series | 2005-08-15 – 2005-08-21 | NEZAHÁJENO |
| `winston_salem` | New Haven | New Haven | International Series | 2005-08-22 – 2005-08-28 | NEZAHÁJENO |
| `beijing` | Beijing | Beijing | International Series | 2005-09-12 – 2005-09-18 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | International Series | 2005-09-12 – 2005-09-18 | NEZAHÁJENO |
| `bangalore_2008` | Ho Chi Minh City | Ho Chi Minh City | International Series | 2005-09-26 – 2005-10-02 | NEZAHÁJENO |
| `bangkok_2013` | Bangkok | Bangkok | International Series | 2005-09-26 – 2005-10-02 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | International Series | 2005-09-26 – 2005-10-02 | NEZAHÁJENO |
| `metz` | Metz | Metz | International Series | 2005-10-03 – 2005-10-09 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | International Series Gold | 2005-10-03 – 2005-10-09 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | International Series | 2005-10-10 – 2005-10-16 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | International Series | 2005-10-10 – 2005-10-16 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | International Series Gold | 2005-10-10 – 2005-10-16 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters Series | 2005-10-17 – 2005-10-23 | NEZAHÁJENO |
| `basel` | Basel | Basel | International Series | 2005-10-24 – 2005-10-30 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | International Series | 2005-10-24 – 2005-10-30 | NEZAHÁJENO |
| `st_petersburg` | Saint Petersburg | Saint Petersburg | International Series | 2005-10-24 – 2005-10-30 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters Series | 2005-10-31 – 2005-11-06 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2005-11-14 – 2005-11-20 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2006

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2006) · 67 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | International Series | 2006-01-02 – 2006-01-08 | NEZAHÁJENO |
| `doha` | Doha | Doha | International Series | 2006-01-02 – 2006-01-08 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | International Series | 2006-01-02 – 2006-01-08 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | International Series | 2006-01-09 – 2006-01-15 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | International Series | 2006-01-09 – 2006-01-15 | NEZAHÁJENO |
| `cordoba` | Viña del Mar | Viña del Mar | International Series | 2006-01-30 – 2006-02-05 | NEZAHÁJENO |
| `delray_beach` | Delray Beach | Delray Beach | International Series | 2006-01-30 – 2006-02-05 | NEZAHÁJENO |
| `sofia` | Zagreb | Zagreb | International Series | 2006-01-30 – 2006-02-05 | NEZAHÁJENO |
| `buenos_aires` | Buenos Aires | Buenos Aires | International Series | 2006-02-13 – 2006-02-19 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | International Series | 2006-02-13 – 2006-02-19 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | International Series | 2006-02-13 – 2006-02-19 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | International Series Gold | 2006-02-20 – 2006-02-26 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | International Series Gold | 2006-02-20 – 2006-02-26 | NEZAHÁJENO |
| `sao_paulo` | Costa do Sauípe | Costa do Sauípe | International Series | 2006-02-20 – 2006-02-26 | NEZAHÁJENO |
| `acapulco` | Acapulco | Acapulco | International Series Gold | 2006-02-27 – 2006-03-05 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | International Series Gold | 2006-02-27 – 2006-03-05 | NEZAHÁJENO |
| `las_vegas_2008` | Las Vegas | Las Vegas | International Series | 2006-02-27 – 2006-03-05 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters Series | 2006-03-06 – 2006-03-19 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters Series | 2006-03-20 – 2006-04-02 | NEZAHÁJENO |
| `brussels` | Valencia | Valencia | International Series | 2006-04-10 – 2006-04-16 | NEZAHÁJENO |
| `houston` | Houston | Houston | International Series | 2006-04-10 – 2006-04-16 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters Series | 2006-04-17 – 2006-04-23 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | International Series Gold | 2006-04-24 – 2006-04-30 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | International Series | 2006-04-24 – 2006-04-30 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | International Series | 2006-05-01 – 2006-05-07 | NEZAHÁJENO |
| `munich` | Munich | Munich | International Series | 2006-05-01 – 2006-05-07 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters Series | 2006-05-08 – 2006-05-14 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | Masters Series | 2006-05-15 – 2006-05-21 | NEZAHÁJENO |
| `poertschach_2008` | Pörtschach | Pörtschach | International Series | 2006-05-22 – 2006-05-28 | NEZAHÁJENO |
| `halle` | Halle | Halle | International Series | 2006-06-12 – 2006-06-18 | NEZAHÁJENO |
| `queens_club` | London | London | International Series | 2006-06-12 – 2006-06-18 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | International Series | 2006-06-19 – 2006-06-25 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | International Series | 2006-06-19 – 2006-06-25 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | International Series | 2006-07-10 – 2006-07-16 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | International Series | 2006-07-10 – 2006-07-16 | NEZAHÁJENO |
| `newport` | Newport | Newport | International Series | 2006-07-10 – 2006-07-16 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | International Series | 2006-07-17 – 2006-07-23 | NEZAHÁJENO |
| `belgrade_2012` | Amersfoort | Amersfoort | International Series | 2006-07-17 – 2006-07-23 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | International Series Gold | 2006-07-17 – 2006-07-23 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | International Series Gold | 2006-07-24 – 2006-07-30 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | International Series | 2006-07-24 – 2006-07-30 | NEZAHÁJENO |
| `umag` | Umag | Umag | International Series | 2006-07-24 – 2006-07-30 | NEZAHÁJENO |
| `warsaw_2008` | Sopot | Sopot | International Series | 2006-07-31 – 2006-08-06 | NEZAHÁJENO |
| `washington` | Washington | Washington | International Series | 2006-07-31 – 2006-08-06 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters Series | 2006-08-07 – 2006-08-13 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters Series | 2006-08-14 – 2006-08-20 | NEZAHÁJENO |
| `winston_salem` | New Haven | New Haven | International Series | 2006-08-21 – 2006-08-27 | NEZAHÁJENO |
| `beijing` | Beijing | Beijing | International Series | 2006-09-11 – 2006-09-17 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | International Series | 2006-09-11 – 2006-09-17 | NEZAHÁJENO |
| `bangalore_2008` | Mumbai | Mumbai | International Series | 2006-09-25 – 2006-10-01 | NEZAHÁJENO |
| `bangkok_2013` | Bangkok | Bangkok | International Series | 2006-09-25 – 2006-10-01 | NEZAHÁJENO |
| `palermo` | Palermo | Palermo | International Series | 2006-09-25 – 2006-10-01 | NEZAHÁJENO |
| `metz` | Metz | Metz | International Series | 2006-10-02 – 2006-10-08 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | International Series Gold | 2006-10-02 – 2006-10-08 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | International Series | 2006-10-09 – 2006-10-15 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | International Series | 2006-10-09 – 2006-10-15 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | International Series Gold | 2006-10-09 – 2006-10-15 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters Series | 2006-10-16 – 2006-10-22 | NEZAHÁJENO |
| `basel` | Basel | Basel | International Series | 2006-10-23 – 2006-10-29 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | International Series | 2006-10-23 – 2006-10-29 | NEZAHÁJENO |
| `st_petersburg` | Saint Petersburg | Saint Petersburg | International Series | 2006-10-23 – 2006-10-29 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters Series | 2006-10-30 – 2006-11-05 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2006-11-13 – 2006-11-19 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2007

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2007) · 66 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | International Series | 2007-01-01 – 2007-01-07 | NEZAHÁJENO |
| `doha` | Doha | Doha | International Series | 2007-01-01 – 2007-01-07 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | International Series | 2007-01-01 – 2007-01-07 | NEZAHÁJENO |
| `auckland` | Auckland | Auckland | International Series | 2007-01-08 – 2007-01-14 | NEZAHÁJENO |
| `sydney_2019` | Sydney | Sydney | International Series | 2007-01-08 – 2007-01-14 | NEZAHÁJENO |
| `delray_beach` | Delray Beach | Delray Beach | International Series | 2007-01-28 – 2007-02-04 | NEZAHÁJENO |
| `cordoba` | Viña del Mar | Viña del Mar | International Series | 2007-01-29 – 2007-02-04 | NEZAHÁJENO |
| `sofia` | Zagreb | Zagreb | International Series | 2007-01-29 – 2007-02-04 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | International Series | 2007-02-12 – 2007-02-18 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | International Series | 2007-02-12 – 2007-02-18 | NEZAHÁJENO |
| `sao_paulo` | Costa do Sauípe | Costa do Sauípe | International Series | 2007-02-12 – 2007-02-18 | NEZAHÁJENO |
| `buenos_aires` | Buenos Aires | Buenos Aires | International Series | 2007-02-19 – 2007-02-25 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | International Series Gold | 2007-02-19 – 2007-02-25 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | International Series Gold | 2007-02-19 – 2007-02-25 | NEZAHÁJENO |
| `acapulco` | Acapulco | Acapulco | International Series Gold | 2007-02-26 – 2007-03-04 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | International Series Gold | 2007-02-26 – 2007-03-04 | NEZAHÁJENO |
| `las_vegas_2008` | Las Vegas | Las Vegas | International Series | 2007-02-26 – 2007-03-04 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters Series | 2007-03-05 – 2007-03-18 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters Series | 2007-03-19 – 2007-04-01 | NEZAHÁJENO |
| `brussels` | Valencia | Valencia | International Series | 2007-04-09 – 2007-04-15 | NEZAHÁJENO |
| `houston` | Houston | Houston | International Series | 2007-04-09 – 2007-04-15 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters Series | 2007-04-15 – 2007-04-22 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | International Series Gold | 2007-04-23 – 2007-04-29 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | International Series | 2007-04-23 – 2007-04-29 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | International Series | 2007-04-29 – 2007-05-06 | NEZAHÁJENO |
| `munich` | Munich | Munich | International Series | 2007-04-30 – 2007-05-06 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters Series | 2007-05-07 – 2007-05-13 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | Masters Series | 2007-05-14 – 2007-05-20 | NEZAHÁJENO |
| `poertschach_2008` | Pörtschach | Pörtschach | International Series | 2007-05-20 – 2007-05-27 | NEZAHÁJENO |
| `halle` | Halle | Halle | International Series | 2007-06-11 – 2007-06-17 | NEZAHÁJENO |
| `queens_club` | London | London | International Series | 2007-06-11 – 2007-06-17 | NEZAHÁJENO |
| `s_hertogenbosch` | 's-Hertogenbosch | 's-Hertogenbosch | International Series | 2007-06-17 – 2007-06-24 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | International Series | 2007-06-18 – 2007-06-24 | NEZAHÁJENO |
| `bastad` | Båstad | Båstad | International Series | 2007-07-09 – 2007-07-15 | NEZAHÁJENO |
| `gstaad` | Gstaad | Gstaad | International Series | 2007-07-09 – 2007-07-15 | NEZAHÁJENO |
| `newport` | Newport | Newport | International Series | 2007-07-09 – 2007-07-15 | NEZAHÁJENO |
| `belgrade_2012` | Amersfoort | Amersfoort | International Series | 2007-07-16 – 2007-07-22 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | International Series | 2007-07-16 – 2007-07-22 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | International Series Gold | 2007-07-16 – 2007-07-22 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | International Series | 2007-07-23 – 2007-07-29 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | International Series Gold | 2007-07-23 – 2007-07-29 | NEZAHÁJENO |
| `umag` | Umag | Umag | International Series | 2007-07-23 – 2007-07-29 | NEZAHÁJENO |
| `washington` | Washington | Washington | International Series | 2007-07-29 – 2007-08-05 | NEZAHÁJENO |
| `warsaw_2008` | Sopot | Sopot | International Series | 2007-07-30 – 2007-08-05 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters Series | 2007-08-05 – 2007-08-12 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters Series | 2007-08-13 – 2007-08-19 | NEZAHÁJENO |
| `winston_salem` | New Haven | New Haven | International Series | 2007-08-19 – 2007-08-26 | NEZAHÁJENO |
| `beijing` | Beijing | Beijing | International Series | 2007-09-10 – 2007-09-16 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | International Series | 2007-09-10 – 2007-09-16 | NEZAHÁJENO |
| `bangalore_2008` | Mumbai | Mumbai | International Series | 2007-09-24 – 2007-09-30 | NEZAHÁJENO |
| `bangkok_2013` | Bangkok | Bangkok | International Series | 2007-09-24 – 2007-09-30 | NEZAHÁJENO |
| `metz` | Metz | Metz | International Series | 2007-10-01 – 2007-10-07 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | International Series Gold | 2007-10-01 – 2007-10-07 | NEZAHÁJENO |
| `stockholm` | Stockholm | Stockholm | International Series | 2007-10-07 – 2007-10-14 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | International Series Gold | 2007-10-07 – 2007-10-14 | NEZAHÁJENO |
| `moscow` | Moscow | Moscow | International Series | 2007-10-08 – 2007-10-14 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters Series | 2007-10-15 – 2007-10-21 | NEZAHÁJENO |
| `basel` | Basel | Basel | International Series | 2007-10-22 – 2007-10-28 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | International Series | 2007-10-22 – 2007-10-28 | NEZAHÁJENO |
| `st_petersburg` | Saint Petersburg | Saint Petersburg | International Series | 2007-10-22 – 2007-10-28 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters Series | 2007-10-28 – 2007-11-04 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2007-11-12 – 2007-11-18 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2008

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2008) · 65 edic k rešerši; 1 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Adelaide | Adelaide | International Series | 2007-12-31 – 2008-01-06 | NEZAHÁJENO |
| `doha` | Qatar ExxonMobil Open [alias] | — | International Series | 2007-12-31 – 2008-01-06 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | International Series | 2007-12-31 – 2008-01-06 | NEZAHÁJENO |
| `auckland` | ASB Classic [alias] | — | International Series | 2008-01-07 – 2008-01-13 | NEZAHÁJENO |
| `sydney_2019` | Sydney International 2019 [alias] | — | International Series | 2008-01-07 – 2008-01-13 | NEZAHÁJENO |
| `cordoba` | Viña del Mar | Viña del Mar | International Series | 2008-01-28 – 2008-02-03 | NEZAHÁJENO |
| `delray_beach` | Delray Beach Open [alias] | — | International Series | 2008-02-11 – 2008-02-17 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | International Series | 2008-02-11 – 2008-02-17 | NEZAHÁJENO |
| `sao_paulo` | Costa do Sauípe | Costa do Sauípe | International Series | 2008-02-11 – 2008-02-17 | NEZAHÁJENO |
| `buenos_aires` | Argentina Open [alias] | — | International Series | 2008-02-18 – 2008-02-24 | NEZAHÁJENO |
| `dallas` | Dallas Open [alias] | — | International Series | 2008-02-18 – 2008-02-24 | NEZAHÁJENO |
| `rotterdam` | Rotterdam | Rotterdam | International Series Gold | 2008-02-18 – 2008-02-24 | NEZAHÁJENO |
| `acapulco` | Acapulco | Acapulco | International Series Gold | 2008-02-25 – 2008-03-02 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | International Series Gold | 2008-02-25 – 2008-03-02 | NEZAHÁJENO |
| `sofia` | Zagreb | Zagreb | International Series | 2008-02-25 – 2008-03-02 | NEZAHÁJENO |
| `dubai` | Dubai | Dubai | International Series Gold | 2008-03-03 – 2008-03-09 | NEZAHÁJENO |
| `las_vegas_2008` | Tennis Channel Open Las Vegas [alias] | — | International Series | 2008-03-03 – 2008-03-09 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters Series | 2008-03-13 – 2008-03-23 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters Series | 2008-03-27 – 2008-04-06 | NEZAHÁJENO |
| `brussels` | Valencia | Valencia | International Series | 2008-04-14 – 2008-04-20 | NEZAHÁJENO |
| `estoril` | Millennium Estoril Open [alias] | — | International Series | 2008-04-14 – 2008-04-20 | NEZAHÁJENO |
| `houston` | U.S. Men’s Clay Court Championship [alias] | — | International Series | 2008-04-14 – 2008-04-20 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters Series | 2008-04-20 – 2008-04-27 | NEZAHÁJENO |
| `barcelona` | Barcelona | Barcelona | International Series Gold | 2008-04-28 – 2008-05-04 | NEZAHÁJENO |
| `munich` | BMW Open [alias] | — | International Series | 2008-04-28 – 2008-05-04 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters Series | 2008-05-05 – 2008-05-11 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | Masters Series | 2008-05-11 – 2008-05-18 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | International Series | 2008-05-18 – 2008-05-25 | NEZAHÁJENO |
| `poertschach_2008` | Hypo Group Tennis International Pörtschach [alias] | — | International Series | 2008-05-18 – 2008-05-25 | NEZAHÁJENO |
| `halle` | Terra Wortmann Open [alias] | — | International Series | 2008-06-09 – 2008-06-15 | NEZAHÁJENO |
| `queens_club` | Queen’s Club Championships [alias] | — | International Series | 2008-06-09 – 2008-06-15 | NEZAHÁJENO |
| `warsaw_2008` | Warsaw | Warsaw | International Series | 2008-06-09 – 2008-06-15 | NEZAHÁJENO |
| `s_hertogenbosch` | Libema Open [alias] | — | International Series | 2008-06-15 – 2008-06-22 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | International Series | 2008-06-16 – 2008-06-22 | NEZAHÁJENO |
| `bastad` | Nordea Open [alias] | — | International Series | 2008-07-07 – 2008-07-13 | NEZAHÁJENO |
| `gstaad` | Swiss Open Gstaad [alias] | — | International Series | 2008-07-07 – 2008-07-13 | NEZAHÁJENO |
| `newport` | Hall of Fame Open Newport [alias] | — | International Series | 2008-07-07 – 2008-07-13 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | International Series Gold | 2008-07-07 – 2008-07-13 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | International Series | 2008-07-14 – 2008-07-20 | NEZAHÁJENO |
| `belgrade_2012` | Amersfoort | Amersfoort | International Series | 2008-07-14 – 2008-07-20 | NEZAHÁJENO |
| `kitzbuhel` | Kitzbühel | Kitzbühel | International Series Gold | 2008-07-14 – 2008-07-20 | NEZAHÁJENO |
| `umag` | Croatia Open [alias] | — | International Series | 2008-07-14 – 2008-07-20 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters Series | 2008-07-21 – 2008-07-27 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters Series | 2008-07-28 – 2008-08-03 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | International Series | 2008-08-04 – 2008-08-10 | NEZAHÁJENO |
| `washington` | Mubadala Citi DC Open [alias] | — | International Series | 2008-08-10 – 2008-08-17 | NEZAHÁJENO |
| `winston_salem` | New Haven | New Haven | International Series | 2008-08-17 – 2008-08-24 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | International Series | 2008-09-08 – 2008-09-14 | NEZAHÁJENO |
| `bangkok_2013` | Thailand Open Bangkok 2013 [alias] | — | International Series | 2008-09-22 – 2008-09-28 | NEZAHÁJENO |
| `beijing` | China Open [alias] | — | International Series | 2008-09-22 – 2008-09-28 | NEZAHÁJENO |
| `metz` | Moselle Open [alias] | — | International Series | 2008-09-29 – 2008-10-05 | NEZAHÁJENO |
| `tokyo` | Tokyo | Tokyo | International Series Gold | 2008-09-29 – 2008-10-05 | NEZAHÁJENO |
| `moscow` | Kremlin Cup [alias] | — | International Series | 2008-10-06 – 2008-10-12 | NEZAHÁJENO |
| `stockholm` | Stockholm Open [alias] | — | International Series | 2008-10-06 – 2008-10-12 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | International Series Gold | 2008-10-06 – 2008-10-12 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters Series | 2008-10-12 – 2008-10-19 | NEZAHÁJENO |
| `basel` | Swiss Indoors Basel [alias] | — | International Series | 2008-10-20 – 2008-10-26 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | International Series | 2008-10-20 – 2008-10-26 | NEZAHÁJENO |
| `st_petersburg` | St. Petersburg Open [alias] | — | International Series | 2008-10-20 – 2008-10-26 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters Series | 2008-10-26 – 2008-11-02 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2008-11-09 – 2008-11-16 | NEZAHÁJENO |
| `bangalore_2008` | Bangalore Open (moved from Mumbai, cancelled 2008) [alias] | — | International Series | — | NEKONÁNO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2009

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2009) · 65 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Brisbane | Brisbane | ATP 250 | 2009-01-04 – 2009-01-11 | NEZAHÁJENO |
| `doha` | Qatar ExxonMobil Open [alias] | — | ATP 250 | 2009-01-05 – 2009-01-11 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | ATP 250 | 2009-01-05 – 2009-01-11 | NEZAHÁJENO |
| `auckland` | ASB Classic [alias] | — | ATP 250 | 2009-01-12 – 2009-01-18 | NEZAHÁJENO |
| `sydney_2019` | Sydney International 2019 [alias] | — | ATP 250 | 2009-01-12 – 2009-01-18 | NEZAHÁJENO |
| `cordoba` | Viña del Mar | Viña del Mar | ATP 250 | 2009-02-02 – 2009-02-08 | NEZAHÁJENO |
| `johannesburg_2011` | SA Tennis Open Johannesburg (2010–2011) [alias] | — | ATP 250 | 2009-02-02 – 2009-02-08 | NEZAHÁJENO |
| `sofia` | Zagreb | Zagreb | ATP 250 | 2009-02-02 – 2009-02-08 | NEZAHÁJENO |
| `dallas` | Dallas Open [alias] | — | ATP 250 | 2009-02-09 – 2009-02-15 | NEZAHÁJENO |
| `rotterdam` | ABN AMRO Open [alias] | — | ATP 500 | 2009-02-09 – 2009-02-15 | NEZAHÁJENO |
| `sao_paulo` | Costa do Sauípe | Costa do Sauípe | ATP 250 | 2009-02-09 – 2009-02-15 | NEZAHÁJENO |
| `buenos_aires` | Argentina Open [alias] | — | ATP 250 | 2009-02-16 – 2009-02-22 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | ATP 250 | 2009-02-16 – 2009-02-22 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | ATP 500 | 2009-02-16 – 2009-02-22 | NEZAHÁJENO |
| `acapulco` | Abierto Mexicano Telcel [alias] | — | ATP 500 | 2009-02-23 – 2009-03-01 | NEZAHÁJENO |
| `delray_beach` | Delray Beach Open [alias] | — | ATP 250 | 2009-02-23 – 2009-03-01 | NEZAHÁJENO |
| `dubai` | Dubai Duty Free Tennis Championships [alias] | — | ATP 500 | 2009-02-23 – 2009-03-01 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters 1000 | 2009-03-12 – 2009-03-22 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters 1000 | 2009-03-25 – 2009-04-05 | NEZAHÁJENO |
| `houston` | U.S. Men’s Clay Court Championship [alias] | — | ATP 250 | 2009-04-06 – 2009-04-12 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | ATP 250 | 2009-04-06 – 2009-04-12 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters 1000 | 2009-04-12 – 2009-04-19 | NEZAHÁJENO |
| `barcelona` | Barcelona Open Banc Sabadell [alias] | — | ATP 500 | 2009-04-20 – 2009-04-26 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters 1000 | 2009-04-27 – 2009-05-03 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | ATP 250 | 2009-05-03 – 2009-05-10 | NEZAHÁJENO |
| `munich` | BMW Open [alias] | — | ATP 250 | 2009-05-03 – 2009-05-10 | NEZAHÁJENO |
| `belgrade_2012` | Belgrade | Belgrade | ATP 250 | 2009-05-04 – 2009-05-10 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters 1000 | 2009-05-10 – 2009-05-17 | NEZAHÁJENO |
| `kitzbuhel` | Generali Open [alias] | — | ATP 250 | 2009-05-17 – 2009-05-24 | NEZAHÁJENO |
| `halle` | Terra Wortmann Open [alias] | — | ATP 250 | 2009-06-08 – 2009-06-14 | NEZAHÁJENO |
| `queens_club` | Queen’s Club Championships [alias] | — | ATP 250 | 2009-06-08 – 2009-06-14 | NEZAHÁJENO |
| `eastbourne` | Eastbourne | Eastbourne | ATP 250 | 2009-06-14 – 2009-06-21 | NEZAHÁJENO |
| `s_hertogenbosch` | Libema Open [alias] | — | ATP 250 | 2009-06-14 – 2009-06-21 | NEZAHÁJENO |
| `newport` | Hall of Fame Open Newport [alias] | — | ATP 250 | 2009-07-06 – 2009-07-12 | NEZAHÁJENO |
| `bastad` | Nordea Open [alias] | — | ATP 250 | 2009-07-13 – 2009-07-19 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | ATP 250 | 2009-07-13 – 2009-07-19 | NEZAHÁJENO |
| `atlanta` | Indianapolis | Indianapolis | ATP 250 | 2009-07-19 – 2009-07-26 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | ATP 500 | 2009-07-19 – 2009-07-26 | NEZAHÁJENO |
| `gstaad` | Swiss Open Gstaad [alias] | — | ATP 250 | 2009-07-26 – 2009-08-02 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | ATP 250 | 2009-07-27 – 2009-08-02 | NEZAHÁJENO |
| `umag` | Croatia Open [alias] | — | ATP 250 | 2009-07-27 – 2009-08-02 | NEZAHÁJENO |
| `washington` | Mubadala Citi DC Open [alias] | — | ATP 500 | 2009-08-02 – 2009-08-09 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters 1000 | 2009-08-10 – 2009-08-16 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters 1000 | 2009-08-16 – 2009-08-23 | NEZAHÁJENO |
| `winston_salem` | New Haven | New Haven | ATP 250 | 2009-08-23 – 2009-08-30 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | ATP 250 | 2009-09-21 – 2009-09-27 | NEZAHÁJENO |
| `metz` | Moselle Open [alias] | — | ATP 250 | 2009-09-21 – 2009-09-27 | NEZAHÁJENO |
| `bangkok_2013` | Thailand Open Bangkok 2013 [alias] | — | ATP 250 | 2009-09-28 – 2009-10-04 | NEZAHÁJENO |
| `chengdu` | Kuala Lumpur | Kuala Lumpur | ATP 250 | 2009-09-28 – 2009-10-04 | NEZAHÁJENO |
| `beijing` | China Open [alias] | — | ATP 500 | 2009-10-05 – 2009-10-11 | NEZAHÁJENO |
| `tokyo` | Japan Open [alias] | — | ATP 500 | 2009-10-05 – 2009-10-11 | NEZAHÁJENO |
| `shanghai` | Rolex Shanghai Masters [alias] | — | Masters 1000 | 2009-10-11 – 2009-10-18 | NEZAHÁJENO |
| `moscow` | Kremlin Cup [alias] | — | ATP 250 | 2009-10-19 – 2009-10-25 | NEZAHÁJENO |
| `stockholm` | Stockholm Open [alias] | — | ATP 250 | 2009-10-19 – 2009-10-25 | NEZAHÁJENO |
| `st_petersburg` | St. Petersburg Open [alias] | — | ATP 250 | 2009-10-25 – 2009-11-01 | NEZAHÁJENO |
| `montpellier` | Lyon | Lyon | ATP 250 | 2009-10-26 – 2009-11-01 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | ATP 250 | 2009-10-26 – 2009-11-01 | NEZAHÁJENO |
| `basel` | Swiss Indoors Basel [alias] | — | ATP 500 | 2009-11-02 – 2009-11-08 | NEZAHÁJENO |
| `brussels` | Valencia | Valencia | ATP 500 | 2009-11-02 – 2009-11-08 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters 1000 | 2009-11-08 – 2009-11-15 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2009-11-22 – 2009-11-29 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2010

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2010) · 65 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Brisbane International [alias] | — | ATP 250 | 2010-01-03 – 2010-01-10 | NEZAHÁJENO |
| `doha` | Qatar ExxonMobil Open [alias] | — | ATP 250 | 2010-01-04 – 2010-01-09 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | ATP 250 | 2010-01-04 – 2010-01-10 | NEZAHÁJENO |
| `auckland` | ASB Classic [alias] | — | ATP 250 | 2010-01-11 – 2010-01-16 | NEZAHÁJENO |
| `sydney_2019` | Sydney International 2019 [alias] | — | ATP 250 | 2010-01-11 – 2010-01-16 | NEZAHÁJENO |
| `cordoba` | Santiago | Santiago | ATP 250 | 2010-02-01 – 2010-02-07 | NEZAHÁJENO |
| `johannesburg_2011` | SA Tennis Open Johannesburg (2010–2011) [alias] | — | ATP 250 | 2010-02-01 – 2010-02-07 | NEZAHÁJENO |
| `sofia` | Zagreb | Zagreb | ATP 250 | 2010-02-01 – 2010-02-07 | NEZAHÁJENO |
| `dallas` | Dallas Open [alias] | — | ATP 250 | 2010-02-08 – 2010-02-14 | NEZAHÁJENO |
| `rotterdam` | ABN AMRO Open [alias] | — | ATP 500 | 2010-02-08 – 2010-02-14 | NEZAHÁJENO |
| `sao_paulo` | Costa do Sauípe | Costa do Sauípe | ATP 250 | 2010-02-08 – 2010-02-14 | NEZAHÁJENO |
| `buenos_aires` | Argentina Open [alias] | — | ATP 250 | 2010-02-15 – 2010-02-21 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | ATP 250 | 2010-02-15 – 2010-02-21 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | ATP 500 | 2010-02-15 – 2010-02-21 | NEZAHÁJENO |
| `acapulco` | Abierto Mexicano Telcel [alias] | — | ATP 500 | 2010-02-22 – 2010-02-27 | NEZAHÁJENO |
| `delray_beach` | Delray Beach Open [alias] | — | ATP 250 | 2010-02-22 – 2010-02-28 | NEZAHÁJENO |
| `dubai` | Dubai Duty Free Tennis Championships [alias] | — | ATP 500 | 2010-02-22 – 2010-02-27 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters 1000 | 2010-03-11 – 2010-03-21 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters 1000 | 2010-03-24 – 2010-04-04 | NEZAHÁJENO |
| `houston` | U.S. Men’s Clay Court Championship [alias] | — | ATP 250 | 2010-04-05 – 2010-04-11 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | ATP 250 | 2010-04-05 – 2010-04-11 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters 1000 | 2010-04-11 – 2010-04-18 | NEZAHÁJENO |
| `barcelona` | Barcelona Open Banc Sabadell [alias] | — | ATP 500 | 2010-04-19 – 2010-04-25 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters 1000 | 2010-04-25 – 2010-05-02 | NEZAHÁJENO |
| `munich` | BMW Open [alias] | — | ATP 250 | 2010-05-02 – 2010-05-09 | NEZAHÁJENO |
| `belgrade_2012` | Belgrade | Belgrade | ATP 250 | 2010-05-03 – 2010-05-09 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | ATP 250 | 2010-05-03 – 2010-05-09 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters 1000 | 2010-05-09 – 2010-05-16 | NEZAHÁJENO |
| `lyon_old` | Nice | Nice | ATP 250 | 2010-05-16 – 2010-05-22 | NEZAHÁJENO |
| `halle` | Terra Wortmann Open [alias] | — | ATP 250 | 2010-06-07 – 2010-06-13 | NEZAHÁJENO |
| `queens_club` | Queen’s Club Championships [alias] | — | ATP 250 | 2010-06-07 – 2010-06-13 | NEZAHÁJENO |
| `eastbourne` | Eastbourne | Eastbourne | ATP 250 | 2010-06-13 – 2010-06-19 | NEZAHÁJENO |
| `s_hertogenbosch` | Libema Open [alias] | — | ATP 250 | 2010-06-13 – 2010-06-19 | NEZAHÁJENO |
| `newport` | Hall of Fame Open Newport [alias] | — | ATP 250 | 2010-07-05 – 2010-07-11 | NEZAHÁJENO |
| `bastad` | Nordea Open [alias] | — | ATP 250 | 2010-07-12 – 2010-07-18 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | ATP 250 | 2010-07-12 – 2010-07-18 | NEZAHÁJENO |
| `atlanta` | Atlanta Open [alias] | — | ATP 250 | 2010-07-19 – 2010-07-25 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | ATP 500 | 2010-07-19 – 2010-07-25 | NEZAHÁJENO |
| `gstaad` | Swiss Open Gstaad [alias] | — | ATP 250 | 2010-07-25 – 2010-08-01 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | ATP 250 | 2010-07-26 – 2010-08-01 | NEZAHÁJENO |
| `umag` | Croatia Open [alias] | — | ATP 250 | 2010-07-26 – 2010-08-01 | NEZAHÁJENO |
| `washington` | Mubadala Citi DC Open [alias] | — | ATP 500 | 2010-08-01 – 2010-08-08 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters 1000 | 2010-08-09 – 2010-08-15 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters 1000 | 2010-08-15 – 2010-08-22 | NEZAHÁJENO |
| `winston_salem` | New Haven | New Haven | ATP 250 | 2010-08-22 – 2010-08-28 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | ATP 250 | 2010-09-20 – 2010-09-26 | NEZAHÁJENO |
| `metz` | Moselle Open [alias] | — | ATP 250 | 2010-09-20 – 2010-09-26 | NEZAHÁJENO |
| `bangkok_2013` | Thailand Open Bangkok 2013 [alias] | — | ATP 250 | 2010-09-27 – 2010-10-03 | NEZAHÁJENO |
| `chengdu` | Kuala Lumpur | Kuala Lumpur | ATP 250 | 2010-09-27 – 2010-10-03 | NEZAHÁJENO |
| `beijing` | China Open [alias] | — | ATP 500 | 2010-10-04 – 2010-10-10 | NEZAHÁJENO |
| `tokyo` | Japan Open [alias] | — | ATP 500 | 2010-10-04 – 2010-10-10 | NEZAHÁJENO |
| `shanghai` | Rolex Shanghai Masters [alias] | — | Masters 1000 | 2010-10-10 – 2010-10-17 | NEZAHÁJENO |
| `moscow` | Kremlin Cup [alias] | — | ATP 250 | 2010-10-18 – 2010-10-24 | NEZAHÁJENO |
| `stockholm` | Stockholm Open [alias] | — | ATP 250 | 2010-10-18 – 2010-10-24 | NEZAHÁJENO |
| `montpellier` | Open Occitanie [alias] | — | ATP 250 | 2010-10-25 – 2010-10-31 | NEZAHÁJENO |
| `st_petersburg` | St. Petersburg Open [alias] | — | ATP 250 | 2010-10-25 – 2010-10-31 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | ATP 250 | 2010-10-25 – 2010-10-31 | NEZAHÁJENO |
| `brussels` | Valencia | Valencia | ATP 500 | 2010-10-31 – 2010-11-07 | NEZAHÁJENO |
| `basel` | Swiss Indoors Basel [alias] | — | ATP 500 | 2010-11-01 – 2010-11-07 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters 1000 | 2010-11-07 – 2010-11-14 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2010-11-21 – 2010-11-28 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2011

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2011) · 65 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Brisbane International [alias] | — | ATP 250 | 2011-01-02 – 2011-01-09 | NEZAHÁJENO |
| `doha` | Qatar ExxonMobil Open [alias] | — | ATP 250 | 2011-01-03 – 2011-01-08 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | ATP 250 | 2011-01-03 – 2011-01-09 | NEZAHÁJENO |
| `auckland` | ASB Classic [alias] | — | ATP 250 | 2011-01-10 – 2011-01-15 | NEZAHÁJENO |
| `sydney_2019` | Sydney International 2019 [alias] | — | ATP 250 | 2011-01-10 – 2011-01-15 | NEZAHÁJENO |
| `cordoba` | Santiago | Santiago | ATP 250 | 2011-01-31 – 2011-02-06 | NEZAHÁJENO |
| `johannesburg_2011` | SA Tennis Open Johannesburg (2010–2011) [alias] | — | ATP 250 | 2011-01-31 – 2011-02-06 | NEZAHÁJENO |
| `sofia` | Zagreb | Zagreb | ATP 250 | 2011-01-31 – 2011-02-06 | NEZAHÁJENO |
| `dallas` | Dallas Open [alias] | — | ATP 250 | 2011-02-07 – 2011-02-13 | NEZAHÁJENO |
| `rotterdam` | ABN AMRO Open [alias] | — | ATP 500 | 2011-02-07 – 2011-02-13 | NEZAHÁJENO |
| `sao_paulo` | Costa do Sauípe | Costa do Sauípe | ATP 250 | 2011-02-07 – 2011-02-12 | NEZAHÁJENO |
| `buenos_aires` | Argentina Open [alias] | — | ATP 250 | 2011-02-14 – 2011-02-20 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | ATP 250 | 2011-02-14 – 2011-02-20 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | ATP 500 | 2011-02-14 – 2011-02-20 | NEZAHÁJENO |
| `acapulco` | Abierto Mexicano Telcel [alias] | — | ATP 500 | 2011-02-21 – 2011-02-26 | NEZAHÁJENO |
| `delray_beach` | Delray Beach Open [alias] | — | ATP 250 | 2011-02-21 – 2011-02-27 | NEZAHÁJENO |
| `dubai` | Dubai Duty Free Tennis Championships [alias] | — | ATP 500 | 2011-02-21 – 2011-02-26 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters 1000 | 2011-03-10 – 2011-03-20 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters 1000 | 2011-03-23 – 2011-04-03 | NEZAHÁJENO |
| `houston` | U.S. Men’s Clay Court Championship [alias] | — | ATP 250 | 2011-04-04 – 2011-04-10 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | ATP 250 | 2011-04-04 – 2011-04-10 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters 1000 | 2011-04-10 – 2011-04-17 | NEZAHÁJENO |
| `barcelona` | Barcelona Open Banc Sabadell [alias] | — | ATP 500 | 2011-04-18 – 2011-04-24 | NEZAHÁJENO |
| `munich` | BMW Open [alias] | — | ATP 250 | 2011-04-24 – 2011-05-01 | NEZAHÁJENO |
| `belgrade_2012` | Belgrade | Belgrade | ATP 250 | 2011-04-25 – 2011-05-01 | NEZAHÁJENO |
| `estoril` | Estoril | Estoril | ATP 250 | 2011-04-25 – 2011-05-01 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters 1000 | 2011-05-01 – 2011-05-08 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters 1000 | 2011-05-08 – 2011-05-15 | NEZAHÁJENO |
| `lyon_old` | Nice | Nice | ATP 250 | 2011-05-15 – 2011-05-21 | NEZAHÁJENO |
| `halle` | Terra Wortmann Open [alias] | — | ATP 250 | 2011-06-06 – 2011-06-12 | NEZAHÁJENO |
| `queens_club` | Queen’s Club Championships [alias] | — | ATP 250 | 2011-06-06 – 2011-06-12 | NEZAHÁJENO |
| `eastbourne` | Eastbourne | Eastbourne | ATP 250 | 2011-06-12 – 2011-06-18 | NEZAHÁJENO |
| `s_hertogenbosch` | Libema Open [alias] | — | ATP 250 | 2011-06-12 – 2011-06-18 | NEZAHÁJENO |
| `newport` | Hall of Fame Open Newport [alias] | — | ATP 250 | 2011-07-04 – 2011-07-10 | NEZAHÁJENO |
| `bastad` | Nordea Open [alias] | — | ATP 250 | 2011-07-11 – 2011-07-17 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | ATP 250 | 2011-07-11 – 2011-07-17 | NEZAHÁJENO |
| `atlanta` | Atlanta Open [alias] | — | ATP 250 | 2011-07-18 – 2011-07-24 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | ATP 500 | 2011-07-18 – 2011-07-24 | NEZAHÁJENO |
| `gstaad` | Swiss Open Gstaad [alias] | — | ATP 250 | 2011-07-25 – 2011-07-31 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | ATP 250 | 2011-07-25 – 2011-07-31 | NEZAHÁJENO |
| `umag` | Croatia Open [alias] | — | ATP 250 | 2011-07-25 – 2011-07-31 | NEZAHÁJENO |
| `kitzbuhel` | Generali Open [alias] | — | ATP 250 | 2011-07-31 – 2011-08-06 | NEZAHÁJENO |
| `washington` | Mubadala Citi DC Open [alias] | — | ATP 500 | 2011-07-31 – 2011-08-07 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters 1000 | 2011-08-08 – 2011-08-14 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters 1000 | 2011-08-14 – 2011-08-21 | NEZAHÁJENO |
| `winston_salem` | Winston-Salem Open [alias] | — | ATP 250 | 2011-08-21 – 2011-08-27 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | ATP 250 | 2011-09-19 – 2011-09-25 | NEZAHÁJENO |
| `metz` | Moselle Open [alias] | — | ATP 250 | 2011-09-19 – 2011-09-25 | NEZAHÁJENO |
| `bangkok_2013` | Thailand Open Bangkok 2013 [alias] | — | ATP 250 | 2011-09-26 – 2011-10-02 | NEZAHÁJENO |
| `chengdu` | Kuala Lumpur | Kuala Lumpur | ATP 250 | 2011-09-26 – 2011-10-02 | NEZAHÁJENO |
| `beijing` | China Open [alias] | — | ATP 500 | 2011-10-03 – 2011-10-09 | NEZAHÁJENO |
| `tokyo` | Japan Open [alias] | — | ATP 500 | 2011-10-03 – 2011-10-09 | NEZAHÁJENO |
| `shanghai` | Rolex Shanghai Masters [alias] | — | Masters 1000 | 2011-10-09 – 2011-10-16 | NEZAHÁJENO |
| `moscow` | Kremlin Cup [alias] | — | ATP 250 | 2011-10-17 – 2011-10-23 | NEZAHÁJENO |
| `stockholm` | Stockholm Open [alias] | — | ATP 250 | 2011-10-17 – 2011-10-23 | NEZAHÁJENO |
| `st_petersburg` | St. Petersburg Open [alias] | — | ATP 250 | 2011-10-24 – 2011-10-30 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | ATP 250 | 2011-10-24 – 2011-10-30 | NEZAHÁJENO |
| `basel` | Swiss Indoors Basel [alias] | — | ATP 500 | 2011-10-31 – 2011-11-06 | NEZAHÁJENO |
| `brussels` | Valencia | Valencia | ATP 500 | 2011-10-31 – 2011-11-06 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters 1000 | 2011-11-07 – 2011-11-13 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2011-11-20 – 2011-11-27 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2012

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2012) · 65 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Brisbane International [alias] | — | ATP 250 | 2012-01-01 – 2012-01-08 | NEZAHÁJENO |
| `doha` | Qatar ExxonMobil Open [alias] | — | ATP 250 | 2012-01-02 – 2012-01-07 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | ATP 250 | 2012-01-02 – 2012-01-08 | NEZAHÁJENO |
| `auckland` | ASB Classic [alias] | — | ATP 250 | 2012-01-09 – 2012-01-14 | NEZAHÁJENO |
| `sydney_2019` | Sydney International 2019 [alias] | — | ATP 250 | 2012-01-09 – 2012-01-14 | NEZAHÁJENO |
| `cordoba` | Viña del Mar | Viña del Mar | ATP 250 | 2012-01-30 – 2012-02-05 | NEZAHÁJENO |
| `montpellier` | Open Occitanie [alias] | — | ATP 250 | 2012-01-30 – 2012-02-05 | NEZAHÁJENO |
| `sofia` | Zagreb | Zagreb | ATP 250 | 2012-01-30 – 2012-02-05 | NEZAHÁJENO |
| `dallas` | Dallas Open [alias] | — | ATP 250 | 2012-02-13 – 2012-02-19 | NEZAHÁJENO |
| `rotterdam` | ABN AMRO Open [alias] | — | ATP 500 | 2012-02-13 – 2012-02-19 | NEZAHÁJENO |
| `sao_paulo` | São Paulo | São Paulo | ATP 250 | 2012-02-13 – 2012-02-19 | NEZAHÁJENO |
| `buenos_aires` | Argentina Open [alias] | — | ATP 250 | 2012-02-20 – 2012-02-26 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | ATP 250 | 2012-02-20 – 2012-02-26 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | ATP 500 | 2012-02-20 – 2012-02-26 | NEZAHÁJENO |
| `acapulco` | Abierto Mexicano Telcel [alias] | — | ATP 500 | 2012-02-27 – 2012-03-03 | NEZAHÁJENO |
| `delray_beach` | Delray Beach Open [alias] | — | ATP 250 | 2012-02-27 – 2012-03-04 | NEZAHÁJENO |
| `dubai` | Dubai Duty Free Tennis Championships [alias] | — | ATP 500 | 2012-02-27 – 2012-03-03 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters 1000 | 2012-03-08 – 2012-03-18 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters 1000 | 2012-03-21 – 2012-04-01 | NEZAHÁJENO |
| `houston` | U.S. Men’s Clay Court Championship [alias] | — | ATP 250 | 2012-04-09 – 2012-04-15 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | ATP 250 | 2012-04-09 – 2012-04-15 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters 1000 | 2012-04-15 – 2012-04-22 | NEZAHÁJENO |
| `barcelona` | Barcelona Open Banc Sabadell [alias] | — | ATP 500 | 2012-04-23 – 2012-04-29 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | ATP 250 | 2012-04-23 – 2012-04-29 | NEZAHÁJENO |
| `belgrade_2012` | Belgrade | Belgrade | ATP 250 | 2012-04-30 – 2012-05-06 | NEZAHÁJENO |
| `estoril` | Oeiras | Oeiras | ATP 250 | 2012-04-30 – 2012-05-06 | NEZAHÁJENO |
| `munich` | BMW Open [alias] | — | ATP 250 | 2012-04-30 – 2012-05-06 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters 1000 | 2012-05-06 – 2012-05-13 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters 1000 | 2012-05-13 – 2012-05-20 | NEZAHÁJENO |
| `lyon_old` | Nice | Nice | ATP 250 | 2012-05-20 – 2012-05-26 | NEZAHÁJENO |
| `halle` | Terra Wortmann Open [alias] | — | ATP 250 | 2012-06-11 – 2012-06-17 | NEZAHÁJENO |
| `queens_club` | Queen’s Club Championships [alias] | — | ATP 250 | 2012-06-11 – 2012-06-17 | NEZAHÁJENO |
| `s_hertogenbosch` | Libema Open [alias] | — | ATP 250 | 2012-06-17 – 2012-06-23 | NEZAHÁJENO |
| `eastbourne` | Eastbourne | Eastbourne | ATP 250 | 2012-06-18 – 2012-06-23 | NEZAHÁJENO |
| `bastad` | Nordea Open [alias] | — | ATP 250 | 2012-07-09 – 2012-07-15 | NEZAHÁJENO |
| `newport` | Hall of Fame Open Newport [alias] | — | ATP 250 | 2012-07-09 – 2012-07-15 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | ATP 250 | 2012-07-09 – 2012-07-15 | NEZAHÁJENO |
| `umag` | Croatia Open [alias] | — | ATP 250 | 2012-07-09 – 2012-07-15 | NEZAHÁJENO |
| `atlanta` | Atlanta Open [alias] | — | ATP 250 | 2012-07-16 – 2012-07-22 | NEZAHÁJENO |
| `gstaad` | Swiss Open Gstaad [alias] | — | ATP 250 | 2012-07-16 – 2012-07-22 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | ATP 500 | 2012-07-16 – 2012-07-22 | NEZAHÁJENO |
| `kitzbuhel` | Generali Open [alias] | — | ATP 250 | 2012-07-22 – 2012-07-28 | NEZAHÁJENO |
| `los_cabos` | Los Angeles | Los Angeles | ATP 250 | 2012-07-23 – 2012-07-29 | NEZAHÁJENO |
| `washington` | Mubadala Citi DC Open [alias] | — | ATP 500 | 2012-07-30 – 2012-08-05 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters 1000 | 2012-08-06 – 2012-08-12 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters 1000 | 2012-08-12 – 2012-08-19 | NEZAHÁJENO |
| `winston_salem` | Winston-Salem Open [alias] | — | ATP 250 | 2012-08-19 – 2012-08-25 | NEZAHÁJENO |
| `metz` | Moselle Open [alias] | — | ATP 250 | 2012-09-17 – 2012-09-23 | NEZAHÁJENO |
| `st_petersburg` | St. Petersburg Open [alias] | — | ATP 250 | 2012-09-17 – 2012-09-23 | NEZAHÁJENO |
| `bangkok_2013` | Thailand Open Bangkok 2013 [alias] | — | ATP 250 | 2012-09-24 – 2012-09-30 | NEZAHÁJENO |
| `chengdu` | Kuala Lumpur | Kuala Lumpur | ATP 250 | 2012-09-24 – 2012-09-30 | NEZAHÁJENO |
| `beijing` | China Open [alias] | — | ATP 500 | 2012-10-01 – 2012-10-07 | NEZAHÁJENO |
| `tokyo` | Japan Open [alias] | — | ATP 500 | 2012-10-01 – 2012-10-07 | NEZAHÁJENO |
| `shanghai` | Rolex Shanghai Masters [alias] | — | Masters 1000 | 2012-10-07 – 2012-10-14 | NEZAHÁJENO |
| `moscow` | Kremlin Cup [alias] | — | ATP 250 | 2012-10-15 – 2012-10-21 | NEZAHÁJENO |
| `stockholm` | Stockholm Open [alias] | — | ATP 250 | 2012-10-15 – 2012-10-21 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | ATP 250 | 2012-10-15 – 2012-10-21 | NEZAHÁJENO |
| `brussels` | Valencia | Valencia | ATP 500 | 2012-10-21 – 2012-10-28 | NEZAHÁJENO |
| `basel` | Swiss Indoors Basel [alias] | — | ATP 500 | 2012-10-22 – 2012-10-28 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters 1000 | 2012-10-29 – 2012-11-04 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2012-11-05 – 2012-11-12 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2013

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2013) · 65 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Brisbane International [alias] | — | ATP 250 | 2012-12-30 – 2013-01-06 | NEZAHÁJENO |
| `doha` | Qatar ExxonMobil Open [alias] | — | ATP 250 | 2012-12-31 – 2013-01-05 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | ATP 250 | 2012-12-31 – 2013-01-06 | NEZAHÁJENO |
| `auckland` | ASB Classic [alias] | — | ATP 250 | 2013-01-07 – 2013-01-12 | NEZAHÁJENO |
| `sydney_2019` | Sydney International 2019 [alias] | — | ATP 250 | 2013-01-07 – 2013-01-12 | NEZAHÁJENO |
| `cordoba` | Viña del Mar | Viña del Mar | ATP 250 | 2013-02-04 – 2013-02-10 | NEZAHÁJENO |
| `montpellier` | Open Occitanie [alias] | — | ATP 250 | 2013-02-04 – 2013-02-10 | NEZAHÁJENO |
| `sofia` | Zagreb | Zagreb | ATP 250 | 2013-02-04 – 2013-02-10 | NEZAHÁJENO |
| `dallas` | San Jose | San Jose | ATP 250 | 2013-02-11 – 2013-02-17 | NEZAHÁJENO |
| `rotterdam` | ABN AMRO Open [alias] | — | ATP 500 | 2013-02-11 – 2013-02-17 | NEZAHÁJENO |
| `sao_paulo` | Brasil Open São Paulo [alias] | — | ATP 250 | 2013-02-11 – 2013-02-17 | NEZAHÁJENO |
| `buenos_aires` | Argentina Open [alias] | — | ATP 250 | 2013-02-18 – 2013-02-24 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | ATP 250 | 2013-02-18 – 2013-02-24 | NEZAHÁJENO |
| `rio` | Memphis | Memphis | ATP 500 | 2013-02-18 – 2013-02-24 | NEZAHÁJENO |
| `acapulco` | Abierto Mexicano Telcel [alias] | — | ATP 500 | 2013-02-25 – 2013-03-02 | NEZAHÁJENO |
| `delray_beach` | Delray Beach Open [alias] | — | ATP 250 | 2013-02-25 – 2013-03-03 | NEZAHÁJENO |
| `dubai` | Dubai Duty Free Tennis Championships [alias] | — | ATP 500 | 2013-02-25 – 2013-03-02 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters 1000 | 2013-03-07 – 2013-03-17 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters 1000 | 2013-03-20 – 2013-03-31 | NEZAHÁJENO |
| `houston` | U.S. Men’s Clay Court Championship [alias] | — | ATP 250 | 2013-04-08 – 2013-04-14 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | ATP 250 | 2013-04-08 – 2013-04-14 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters 1000 | 2013-04-14 – 2013-04-21 | NEZAHÁJENO |
| `barcelona` | Barcelona Open Banc Sabadell [alias] | — | ATP 500 | 2013-04-22 – 2013-04-28 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | ATP 250 | 2013-04-22 – 2013-04-28 | NEZAHÁJENO |
| `estoril` | Oeiras | Oeiras | ATP 250 | 2013-04-29 – 2013-05-05 | NEZAHÁJENO |
| `munich` | BMW Open [alias] | — | ATP 250 | 2013-04-29 – 2013-05-05 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters 1000 | 2013-05-05 – 2013-05-12 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters 1000 | 2013-05-12 – 2013-05-19 | NEZAHÁJENO |
| `geneva` | Düsseldorf | Düsseldorf | ATP 250 | 2013-05-19 – 2013-05-25 | NEZAHÁJENO |
| `lyon_old` | Nice | Nice | ATP 250 | 2013-05-19 – 2013-05-25 | NEZAHÁJENO |
| `halle` | Terra Wortmann Open [alias] | — | ATP 250 | 2013-06-10 – 2013-06-16 | NEZAHÁJENO |
| `queens_club` | Queen’s Club Championships [alias] | — | ATP 250 | 2013-06-10 – 2013-06-16 | NEZAHÁJENO |
| `s_hertogenbosch` | Libema Open [alias] | — | ATP 250 | 2013-06-16 – 2013-06-22 | NEZAHÁJENO |
| `eastbourne` | Eastbourne | Eastbourne | ATP 250 | 2013-06-17 – 2013-06-22 | NEZAHÁJENO |
| `bastad` | Nordea Open [alias] | — | ATP 250 | 2013-07-08 – 2013-07-14 | NEZAHÁJENO |
| `newport` | Hall of Fame Open Newport [alias] | — | ATP 250 | 2013-07-08 – 2013-07-14 | NEZAHÁJENO |
| `stuttgart` | Stuttgart | Stuttgart | ATP 250 | 2013-07-08 – 2013-07-14 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | ATP 500 | 2013-07-15 – 2013-07-21 | NEZAHÁJENO |
| `los_cabos` | Bogotá | Bogotá | ATP 250 | 2013-07-15 – 2013-07-21 | NEZAHÁJENO |
| `atlanta` | Atlanta Open [alias] | — | ATP 250 | 2013-07-22 – 2013-07-28 | NEZAHÁJENO |
| `gstaad` | Swiss Open Gstaad [alias] | — | ATP 250 | 2013-07-22 – 2013-07-28 | NEZAHÁJENO |
| `umag` | Croatia Open [alias] | — | ATP 250 | 2013-07-22 – 2013-07-28 | NEZAHÁJENO |
| `kitzbuhel` | Generali Open [alias] | — | ATP 250 | 2013-07-28 – 2013-08-03 | NEZAHÁJENO |
| `washington` | Mubadala Citi DC Open [alias] | — | ATP 500 | 2013-07-29 – 2013-08-04 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters 1000 | 2013-08-05 – 2013-08-11 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters 1000 | 2013-08-11 – 2013-08-18 | NEZAHÁJENO |
| `winston_salem` | Winston-Salem Open [alias] | — | ATP 250 | 2013-08-18 – 2013-08-24 | NEZAHÁJENO |
| `metz` | Moselle Open [alias] | — | ATP 250 | 2013-09-16 – 2013-09-22 | NEZAHÁJENO |
| `st_petersburg` | St. Petersburg Open [alias] | — | ATP 250 | 2013-09-16 – 2013-09-22 | NEZAHÁJENO |
| `bangkok_2013` | Thailand Open Bangkok 2013 [alias] | — | ATP 250 | 2013-09-23 – 2013-09-29 | NEZAHÁJENO |
| `chengdu` | Kuala Lumpur | Kuala Lumpur | ATP 250 | 2013-09-23 – 2013-09-29 | NEZAHÁJENO |
| `beijing` | China Open [alias] | — | ATP 500 | 2013-09-30 – 2013-10-06 | NEZAHÁJENO |
| `tokyo` | Japan Open [alias] | — | ATP 500 | 2013-09-30 – 2013-10-06 | NEZAHÁJENO |
| `shanghai` | Rolex Shanghai Masters [alias] | — | Masters 1000 | 2013-10-07 – 2013-10-13 | NEZAHÁJENO |
| `moscow` | Kremlin Cup [alias] | — | ATP 250 | 2013-10-14 – 2013-10-20 | NEZAHÁJENO |
| `stockholm` | Stockholm Open [alias] | — | ATP 250 | 2013-10-14 – 2013-10-20 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | ATP 250 | 2013-10-14 – 2013-10-20 | NEZAHÁJENO |
| `basel` | Swiss Indoors Basel [alias] | — | ATP 500 | 2013-10-21 – 2013-10-27 | NEZAHÁJENO |
| `brussels` | Valencia | Valencia | ATP 500 | 2013-10-21 – 2013-10-27 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters 1000 | 2013-10-28 – 2013-11-03 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2013-11-04 – 2013-11-11 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2014

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2014) · 64 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Brisbane International [alias] | — | ATP 250 | 2013-12-29 – 2014-01-05 | NEZAHÁJENO |
| `doha` | Qatar ExxonMobil Open [alias] | — | ATP 250 | 2013-12-30 – 2014-01-04 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | ATP 250 | 2013-12-30 – 2014-01-05 | NEZAHÁJENO |
| `auckland` | ASB Classic [alias] | — | ATP 250 | 2014-01-06 – 2014-01-11 | NEZAHÁJENO |
| `sydney_2019` | Sydney International 2019 [alias] | — | ATP 250 | 2014-01-06 – 2014-01-11 | NEZAHÁJENO |
| `cordoba` | Viña del Mar | Viña del Mar | ATP 250 | 2014-02-03 – 2014-02-09 | NEZAHÁJENO |
| `montpellier` | Open Occitanie [alias] | — | ATP 250 | 2014-02-03 – 2014-02-09 | NEZAHÁJENO |
| `sofia` | Zagreb | Zagreb | ATP 250 | 2014-02-03 – 2014-02-09 | NEZAHÁJENO |
| `buenos_aires` | Argentina Open [alias] | — | ATP 250 | 2014-02-10 – 2014-02-16 | NEZAHÁJENO |
| `dallas` | Memphis | Memphis | ATP 250 | 2014-02-10 – 2014-02-16 | NEZAHÁJENO |
| `rotterdam` | ABN AMRO Open [alias] | — | ATP 500 | 2014-02-10 – 2014-02-16 | NEZAHÁJENO |
| `delray_beach` | Delray Beach Open [alias] | — | ATP 250 | 2014-02-17 – 2014-02-23 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | ATP 250 | 2014-02-17 – 2014-02-23 | NEZAHÁJENO |
| `rio` | Rio de Janeiro | Rio de Janeiro | ATP 500 | 2014-02-17 – 2014-02-23 | NEZAHÁJENO |
| `acapulco` | Abierto Mexicano Telcel [alias] | — | ATP 500 | 2014-02-24 – 2014-03-01 | NEZAHÁJENO |
| `dubai` | Dubai Duty Free Tennis Championships [alias] | — | ATP 500 | 2014-02-24 – 2014-03-01 | NEZAHÁJENO |
| `sao_paulo` | Brasil Open São Paulo [alias] | — | ATP 250 | 2014-02-24 – 2014-03-02 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters 1000 | 2014-03-06 – 2014-03-16 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters 1000 | 2014-03-19 – 2014-03-30 | NEZAHÁJENO |
| `houston` | U.S. Men’s Clay Court Championship [alias] | — | ATP 250 | 2014-04-07 – 2014-04-13 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | ATP 250 | 2014-04-07 – 2014-04-13 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters 1000 | 2014-04-13 – 2014-04-20 | NEZAHÁJENO |
| `barcelona` | Barcelona Open Banc Sabadell [alias] | — | ATP 500 | 2014-04-21 – 2014-04-27 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | ATP 250 | 2014-04-21 – 2014-04-27 | NEZAHÁJENO |
| `estoril` | Oeiras | Oeiras | ATP 250 | 2014-04-28 – 2014-05-04 | NEZAHÁJENO |
| `munich` | BMW Open [alias] | — | ATP 250 | 2014-04-28 – 2014-05-04 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters 1000 | 2014-05-04 – 2014-05-11 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters 1000 | 2014-05-11 – 2014-05-18 | NEZAHÁJENO |
| `geneva` | Düsseldorf | Düsseldorf | ATP 250 | 2014-05-18 – 2014-05-24 | NEZAHÁJENO |
| `lyon_old` | Nice | Nice | ATP 250 | 2014-05-18 – 2014-05-24 | NEZAHÁJENO |
| `halle` | Terra Wortmann Open [alias] | — | ATP 250 | 2014-06-09 – 2014-06-15 | NEZAHÁJENO |
| `queens_club` | Queen’s Club Championships [alias] | — | ATP 250 | 2014-06-09 – 2014-06-15 | NEZAHÁJENO |
| `s_hertogenbosch` | Libema Open [alias] | — | ATP 250 | 2014-06-15 – 2014-06-21 | NEZAHÁJENO |
| `eastbourne` | Eastbourne | Eastbourne | ATP 250 | 2014-06-16 – 2014-06-21 | NEZAHÁJENO |
| `bastad` | Nordea Open [alias] | — | ATP 250 | 2014-07-07 – 2014-07-13 | NEZAHÁJENO |
| `newport` | Hall of Fame Open Newport [alias] | — | ATP 250 | 2014-07-07 – 2014-07-13 | NEZAHÁJENO |
| `stuttgart` | Stuttgart (clay) | Stuttgart (clay) | ATP 250 | 2014-07-07 – 2014-07-13 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | ATP 500 | 2014-07-14 – 2014-07-20 | NEZAHÁJENO |
| `los_cabos` | Bogotá | Bogotá | ATP 250 | 2014-07-14 – 2014-07-20 | NEZAHÁJENO |
| `atlanta` | Atlanta Open [alias] | — | ATP 250 | 2014-07-21 – 2014-07-27 | NEZAHÁJENO |
| `gstaad` | Swiss Open Gstaad [alias] | — | ATP 250 | 2014-07-21 – 2014-07-27 | NEZAHÁJENO |
| `umag` | Croatia Open [alias] | — | ATP 250 | 2014-07-21 – 2014-07-27 | NEZAHÁJENO |
| `kitzbuhel` | Generali Open [alias] | — | ATP 250 | 2014-07-27 – 2014-08-02 | NEZAHÁJENO |
| `washington` | Mubadala Citi DC Open [alias] | — | ATP 500 | 2014-07-28 – 2014-08-03 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters 1000 | 2014-08-04 – 2014-08-10 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters 1000 | 2014-08-10 – 2014-08-17 | NEZAHÁJENO |
| `winston_salem` | Winston-Salem Open [alias] | — | ATP 250 | 2014-08-17 – 2014-08-23 | NEZAHÁJENO |
| `metz` | Moselle Open [alias] | — | ATP 250 | 2014-09-15 – 2014-09-21 | NEZAHÁJENO |
| `chengdu` | Kuala Lumpur | Kuala Lumpur | ATP 250 | 2014-09-22 – 2014-09-28 | NEZAHÁJENO |
| `shenzhen_2018` | Shenzhen Open (2018) [alias] | — | ATP 250 | 2014-09-22 – 2014-09-28 | NEZAHÁJENO |
| `beijing` | China Open [alias] | — | ATP 500 | 2014-09-29 – 2014-10-05 | NEZAHÁJENO |
| `tokyo` | Japan Open [alias] | — | ATP 500 | 2014-09-29 – 2014-10-05 | NEZAHÁJENO |
| `shanghai` | Rolex Shanghai Masters [alias] | — | Masters 1000 | 2014-10-05 – 2014-10-12 | NEZAHÁJENO |
| `moscow` | Kremlin Cup [alias] | — | ATP 250 | 2014-10-13 – 2014-10-19 | NEZAHÁJENO |
| `stockholm` | Stockholm Open [alias] | — | ATP 250 | 2014-10-13 – 2014-10-19 | NEZAHÁJENO |
| `vienna` | Vienna | Vienna | ATP 250 | 2014-10-13 – 2014-10-19 | NEZAHÁJENO |
| `basel` | Swiss Indoors Basel [alias] | — | ATP 500 | 2014-10-20 – 2014-10-26 | NEZAHÁJENO |
| `brussels` | Valencia | Valencia | ATP 500 | 2014-10-20 – 2014-10-26 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters 1000 | 2014-10-27 – 2014-11-02 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2014-11-09 – 2014-11-16 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2015

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2015) · 66 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Brisbane International [alias] | — | ATP 250 | 2015-01-04 – 2015-01-11 | NEZAHÁJENO |
| `doha` | Qatar ExxonMobil Open [alias] | — | ATP 250 | 2015-01-05 – 2015-01-10 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | ATP 250 | 2015-01-05 – 2015-01-11 | NEZAHÁJENO |
| `sydney_2019` | Sydney International 2019 [alias] | — | ATP 250 | 2015-01-11 – 2015-01-17 | NEZAHÁJENO |
| `auckland` | ASB Classic [alias] | — | ATP 250 | 2015-01-12 – 2015-01-17 | NEZAHÁJENO |
| `cordoba` | Quito | Quito | ATP 250 | 2015-02-02 – 2015-02-08 | NEZAHÁJENO |
| `montpellier` | Open Occitanie [alias] | — | ATP 250 | 2015-02-02 – 2015-02-08 | NEZAHÁJENO |
| `sofia` | Zagreb | Zagreb | ATP 250 | 2015-02-02 – 2015-02-08 | NEZAHÁJENO |
| `dallas` | Memphis | Memphis | ATP 250 | 2015-02-09 – 2015-02-15 | NEZAHÁJENO |
| `rotterdam` | ABN AMRO Open [alias] | — | ATP 500 | 2015-02-09 – 2015-02-15 | NEZAHÁJENO |
| `sao_paulo` | Brasil Open São Paulo [alias] | — | ATP 250 | 2015-02-09 – 2015-02-15 | NEZAHÁJENO |
| `delray_beach` | Delray Beach Open [alias] | — | ATP 250 | 2015-02-16 – 2015-02-22 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | ATP 250 | 2015-02-16 – 2015-02-22 | NEZAHÁJENO |
| `rio` | Rio Open [alias] | — | ATP 500 | 2015-02-16 – 2015-02-22 | NEZAHÁJENO |
| `acapulco` | Abierto Mexicano Telcel [alias] | — | ATP 500 | 2015-02-23 – 2015-02-28 | NEZAHÁJENO |
| `buenos_aires` | Argentina Open [alias] | — | ATP 250 | 2015-02-23 – 2015-03-01 | NEZAHÁJENO |
| `dubai` | Dubai Duty Free Tennis Championships [alias] | — | ATP 500 | 2015-02-23 – 2015-02-28 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters 1000 | 2015-03-12 – 2015-03-22 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters 1000 | 2015-03-25 – 2015-04-05 | NEZAHÁJENO |
| `houston` | U.S. Men’s Clay Court Championship [alias] | — | ATP 250 | 2015-04-06 – 2015-04-12 | NEZAHÁJENO |
| `marrakech` | Casablanca | Casablanca | ATP 250 | 2015-04-06 – 2015-04-12 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters 1000 | 2015-04-12 – 2015-04-19 | NEZAHÁJENO |
| `barcelona` | Barcelona Open Banc Sabadell [alias] | — | ATP 500 | 2015-04-20 – 2015-04-26 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | ATP 250 | 2015-04-20 – 2015-04-26 | NEZAHÁJENO |
| `estoril` | Millennium Estoril Open [alias] | — | ATP 250 | 2015-04-27 – 2015-05-03 | NEZAHÁJENO |
| `istanbul_2018` | Istanbul Open (2018) [alias] | — | ATP 250 | 2015-04-27 – 2015-05-03 | NEZAHÁJENO |
| `munich` | BMW Open [alias] | — | ATP 250 | 2015-04-27 – 2015-05-03 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters 1000 | 2015-05-03 – 2015-05-10 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters 1000 | 2015-05-10 – 2015-05-17 | NEZAHÁJENO |
| `geneva` | Geneva | Geneva | ATP 250 | 2015-05-17 – 2015-05-24 | NEZAHÁJENO |
| `lyon_old` | Nice | Nice | ATP 250 | 2015-05-17 – 2015-05-24 | NEZAHÁJENO |
| `s_hertogenbosch` | Libema Open [alias] | — | ATP 250 | 2015-06-08 – 2015-06-14 | NEZAHÁJENO |
| `stuttgart` | BOSS OPEN [alias] | — | ATP 250 | 2015-06-08 – 2015-06-14 | NEZAHÁJENO |
| `halle` | Terra Wortmann Open [alias] | — | ATP 500 | 2015-06-15 – 2015-06-21 | NEZAHÁJENO |
| `queens_club` | Queen’s Club Championships [alias] | — | ATP 500 | 2015-06-15 – 2015-06-21 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | ATP 250 | 2015-06-21 – 2015-06-28 | NEZAHÁJENO |
| `newport` | Hall of Fame Open Newport [alias] | — | ATP 250 | 2015-07-13 – 2015-07-19 | NEZAHÁJENO |
| `bastad` | Nordea Open [alias] | — | ATP 250 | 2015-07-20 – 2015-07-26 | NEZAHÁJENO |
| `los_cabos` | Bogotá | Bogotá | ATP 250 | 2015-07-20 – 2015-07-26 | NEZAHÁJENO |
| `umag` | Croatia Open [alias] | — | ATP 250 | 2015-07-20 – 2015-07-26 | NEZAHÁJENO |
| `atlanta` | Atlanta Open [alias] | — | ATP 250 | 2015-07-27 – 2015-08-02 | NEZAHÁJENO |
| `gstaad` | Swiss Open Gstaad [alias] | — | ATP 250 | 2015-07-27 – 2015-08-02 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | ATP 500 | 2015-07-27 – 2015-08-02 | NEZAHÁJENO |
| `kitzbuhel` | Generali Open [alias] | — | ATP 250 | 2015-08-03 – 2015-08-08 | NEZAHÁJENO |
| `washington` | Mubadala Citi DC Open [alias] | — | ATP 500 | 2015-08-03 – 2015-08-09 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters 1000 | 2015-08-10 – 2015-08-16 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters 1000 | 2015-08-16 – 2015-08-23 | NEZAHÁJENO |
| `winston_salem` | Winston-Salem Open [alias] | — | ATP 250 | 2015-08-23 – 2015-08-30 | NEZAHÁJENO |
| `metz` | Moselle Open [alias] | — | ATP 250 | 2015-09-21 – 2015-09-27 | NEZAHÁJENO |
| `st_petersburg` | St. Petersburg Open [alias] | — | ATP 250 | 2015-09-21 – 2015-09-27 | NEZAHÁJENO |
| `chengdu` | Kuala Lumpur | Kuala Lumpur | ATP 250 | 2015-09-28 – 2015-10-04 | NEZAHÁJENO |
| `shenzhen_2018` | Shenzhen Open (2018) [alias] | — | ATP 250 | 2015-09-28 – 2015-10-04 | NEZAHÁJENO |
| `beijing` | China Open [alias] | — | ATP 500 | 2015-10-05 – 2015-10-11 | NEZAHÁJENO |
| `tokyo` | Japan Open [alias] | — | ATP 500 | 2015-10-05 – 2015-10-11 | NEZAHÁJENO |
| `shanghai` | Rolex Shanghai Masters [alias] | — | Masters 1000 | 2015-10-11 – 2015-10-18 | NEZAHÁJENO |
| `moscow` | Kremlin Cup [alias] | — | ATP 250 | 2015-10-19 – 2015-10-25 | NEZAHÁJENO |
| `stockholm` | Stockholm Open [alias] | — | ATP 250 | 2015-10-19 – 2015-10-25 | NEZAHÁJENO |
| `vienna` | Erste Bank Open [alias] | — | ATP 500 | 2015-10-19 – 2015-10-25 | NEZAHÁJENO |
| `basel` | Swiss Indoors Basel [alias] | — | ATP 500 | 2015-10-26 – 2015-11-01 | NEZAHÁJENO |
| `brussels` | Valencia | Valencia | ATP 250 | 2015-10-26 – 2015-11-01 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters 1000 | 2015-11-02 – 2015-11-08 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2015-11-15 – 2015-11-22 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2016

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2016) · 66 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Brisbane International [alias] | — | ATP 250 | 2016-01-04 – 2016-01-10 | NEZAHÁJENO |
| `doha` | Qatar ExxonMobil Open [alias] | — | ATP 250 | 2016-01-04 – 2016-01-10 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | ATP 250 | 2016-01-04 – 2016-01-10 | NEZAHÁJENO |
| `auckland` | ASB Classic [alias] | — | ATP 250 | 2016-01-11 – 2016-01-17 | NEZAHÁJENO |
| `sydney_2019` | Sydney International 2019 [alias] | — | ATP 250 | 2016-01-11 – 2016-01-17 | NEZAHÁJENO |
| `cordoba` | Quito | Quito | ATP 250 | 2016-02-01 – 2016-02-07 | NEZAHÁJENO |
| `montpellier` | Open Occitanie [alias] | — | ATP 250 | 2016-02-01 – 2016-02-07 | NEZAHÁJENO |
| `sofia` | Sofia | Sofia | ATP 250 | 2016-02-01 – 2016-02-07 | NEZAHÁJENO |
| `buenos_aires` | Argentina Open [alias] | — | ATP 250 | 2016-02-08 – 2016-02-14 | NEZAHÁJENO |
| `dallas` | Memphis | Memphis | ATP 250 | 2016-02-08 – 2016-02-14 | NEZAHÁJENO |
| `rotterdam` | ABN AMRO Open [alias] | — | ATP 500 | 2016-02-08 – 2016-02-14 | NEZAHÁJENO |
| `delray_beach` | Delray Beach Open [alias] | — | ATP 250 | 2016-02-15 – 2016-02-21 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | ATP 250 | 2016-02-15 – 2016-02-21 | NEZAHÁJENO |
| `rio` | Rio Open [alias] | — | ATP 500 | 2016-02-15 – 2016-02-21 | NEZAHÁJENO |
| `acapulco` | Abierto Mexicano Telcel [alias] | — | ATP 500 | 2016-02-22 – 2016-02-27 | NEZAHÁJENO |
| `dubai` | Dubai Duty Free Tennis Championships [alias] | — | ATP 500 | 2016-02-22 – 2016-02-27 | NEZAHÁJENO |
| `sao_paulo` | Brasil Open São Paulo [alias] | — | ATP 250 | 2016-02-22 – 2016-02-28 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters 1000 | 2016-03-10 – 2016-03-20 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters 1000 | 2016-03-23 – 2016-04-03 | NEZAHÁJENO |
| `houston` | U.S. Men’s Clay Court Championship [alias] | — | ATP 250 | 2016-04-04 – 2016-04-10 | NEZAHÁJENO |
| `marrakech` | Marrakech | Marrakech | ATP 250 | 2016-04-04 – 2016-04-10 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters 1000 | 2016-04-10 – 2016-04-17 | NEZAHÁJENO |
| `barcelona` | Barcelona Open Banc Sabadell [alias] | — | ATP 500 | 2016-04-18 – 2016-04-24 | NEZAHÁJENO |
| `belgrade_clay_2021` | Bucharest | Bucharest | ATP 250 | 2016-04-18 – 2016-04-24 | NEZAHÁJENO |
| `estoril` | Millennium Estoril Open [alias] | — | ATP 250 | 2016-04-25 – 2016-05-01 | NEZAHÁJENO |
| `istanbul_2018` | Istanbul Open (2018) [alias] | — | ATP 250 | 2016-04-25 – 2016-05-01 | NEZAHÁJENO |
| `munich` | BMW Open [alias] | — | ATP 250 | 2016-04-25 – 2016-05-01 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters 1000 | 2016-05-01 – 2016-05-08 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters 1000 | 2016-05-08 – 2016-05-15 | NEZAHÁJENO |
| `geneva` | Geneva Open [alias] | — | ATP 250 | 2016-05-15 – 2016-05-21 | NEZAHÁJENO |
| `lyon_old` | Nice | Nice | ATP 250 | 2016-05-15 – 2016-05-21 | NEZAHÁJENO |
| `s_hertogenbosch` | Libema Open [alias] | — | ATP 250 | 2016-06-06 – 2016-06-13 | NEZAHÁJENO |
| `stuttgart` | BOSS OPEN [alias] | — | ATP 250 | 2016-06-06 – 2016-06-13 | NEZAHÁJENO |
| `halle` | Terra Wortmann Open [alias] | — | ATP 500 | 2016-06-13 – 2016-06-19 | NEZAHÁJENO |
| `queens_club` | Queen’s Club Championships [alias] | — | ATP 500 | 2016-06-13 – 2016-06-19 | NEZAHÁJENO |
| `eastbourne` | Nottingham | Nottingham | ATP 250 | 2016-06-19 – 2016-06-25 | NEZAHÁJENO |
| `bastad` | Nordea Open [alias] | — | ATP 250 | 2016-07-11 – 2016-07-17 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | ATP 500 | 2016-07-11 – 2016-07-17 | NEZAHÁJENO |
| `newport` | Hall of Fame Open Newport [alias] | — | ATP 250 | 2016-07-11 – 2016-07-17 | NEZAHÁJENO |
| `gstaad` | Swiss Open Gstaad [alias] | — | ATP 250 | 2016-07-18 – 2016-07-24 | NEZAHÁJENO |
| `kitzbuhel` | Generali Open [alias] | — | ATP 250 | 2016-07-18 – 2016-07-23 | NEZAHÁJENO |
| `umag` | Croatia Open [alias] | — | ATP 250 | 2016-07-18 – 2016-07-24 | NEZAHÁJENO |
| `washington` | Mubadala Citi DC Open [alias] | — | ATP 500 | 2016-07-18 – 2016-07-24 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters 1000 | 2016-07-25 – 2016-07-31 | NEZAHÁJENO |
| `atlanta` | Atlanta Open [alias] | — | ATP 250 | 2016-08-01 – 2016-08-07 | NEZAHÁJENO |
| `los_cabos` | Los Cabos | Los Cabos | ATP 250 | 2016-08-08 – 2016-08-13 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters 1000 | 2016-08-14 – 2016-08-21 | NEZAHÁJENO |
| `winston_salem` | Winston-Salem Open [alias] | — | ATP 250 | 2016-08-21 – 2016-08-27 | NEZAHÁJENO |
| `metz` | Moselle Open [alias] | — | ATP 250 | 2016-09-19 – 2016-09-25 | NEZAHÁJENO |
| `st_petersburg` | St. Petersburg Open [alias] | — | ATP 250 | 2016-09-19 – 2016-09-25 | NEZAHÁJENO |
| `chengdu` | Chengdu | Chengdu | ATP 250 | 2016-09-26 – 2016-10-02 | NEZAHÁJENO |
| `shenzhen_2018` | Shenzhen Open (2018) [alias] | — | ATP 250 | 2016-09-26 – 2016-10-02 | NEZAHÁJENO |
| `beijing` | China Open [alias] | — | ATP 500 | 2016-10-03 – 2016-10-09 | NEZAHÁJENO |
| `tokyo` | Japan Open [alias] | — | ATP 500 | 2016-10-03 – 2016-10-09 | NEZAHÁJENO |
| `shanghai` | Rolex Shanghai Masters [alias] | — | Masters 1000 | 2016-10-09 – 2016-10-16 | NEZAHÁJENO |
| `brussels` | Antwerp | Antwerp | ATP 250 | 2016-10-17 – 2016-10-23 | NEZAHÁJENO |
| `moscow` | Kremlin Cup [alias] | — | ATP 250 | 2016-10-17 – 2016-10-23 | NEZAHÁJENO |
| `stockholm` | Stockholm Open [alias] | — | ATP 250 | 2016-10-17 – 2016-10-23 | NEZAHÁJENO |
| `basel` | Swiss Indoors Basel [alias] | — | ATP 500 | 2016-10-24 – 2016-10-30 | NEZAHÁJENO |
| `vienna` | Erste Bank Open [alias] | — | ATP 500 | 2016-10-24 – 2016-10-30 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters 1000 | 2016-10-31 – 2016-11-06 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2016-11-13 – 2016-11-20 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2017

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2017) · 68 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Brisbane International [alias] | — | ATP 250 | 2017-01-01 – 2017-01-08 | NEZAHÁJENO |
| `doha` | Qatar ExxonMobil Open [alias] | — | ATP 250 | 2017-01-02 – 2017-01-07 | NEZAHÁJENO |
| `hong_kong` | Chennai | Chennai | ATP 250 | 2017-01-02 – 2017-01-08 | NEZAHÁJENO |
| `sydney_2019` | Sydney International 2019 [alias] | — | ATP 250 | 2017-01-08 – 2017-01-14 | NEZAHÁJENO |
| `auckland` | ASB Classic [alias] | — | ATP 250 | 2017-01-09 – 2017-01-14 | NEZAHÁJENO |
| `cordoba` | Quito | Quito | ATP 250 | 2017-02-06 – 2017-02-12 | NEZAHÁJENO |
| `montpellier` | Open Occitanie [alias] | — | ATP 250 | 2017-02-06 – 2017-02-12 | NEZAHÁJENO |
| `sofia` | Sofia Open [alias] | — | ATP 250 | 2017-02-06 – 2017-02-12 | NEZAHÁJENO |
| `buenos_aires` | Argentina Open [alias] | — | ATP 250 | 2017-02-13 – 2017-02-19 | NEZAHÁJENO |
| `dallas` | Memphis | Memphis | ATP 250 | 2017-02-13 – 2017-02-19 | NEZAHÁJENO |
| `rotterdam` | ABN AMRO Open [alias] | — | ATP 500 | 2017-02-13 – 2017-02-19 | NEZAHÁJENO |
| `delray_beach` | Delray Beach Open [alias] | — | ATP 250 | 2017-02-20 – 2017-02-26 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | ATP 250 | 2017-02-20 – 2017-02-26 | NEZAHÁJENO |
| `rio` | Rio Open [alias] | — | ATP 500 | 2017-02-20 – 2017-02-26 | NEZAHÁJENO |
| `acapulco` | Abierto Mexicano Telcel [alias] | — | ATP 500 | 2017-02-27 – 2017-03-04 | NEZAHÁJENO |
| `dubai` | Dubai Duty Free Tennis Championships [alias] | — | ATP 500 | 2017-02-27 – 2017-03-04 | NEZAHÁJENO |
| `sao_paulo` | Brasil Open São Paulo [alias] | — | ATP 250 | 2017-02-27 – 2017-03-06 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters 1000 | 2017-03-09 – 2017-03-19 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters 1000 | 2017-03-22 – 2017-04-02 | NEZAHÁJENO |
| `houston` | U.S. Men’s Clay Court Championship [alias] | — | ATP 250 | 2017-04-10 – 2017-04-16 | NEZAHÁJENO |
| `marrakech` | Grand Prix Hassan II [alias] | — | ATP 250 | 2017-04-10 – 2017-04-16 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters 1000 | 2017-04-16 – 2017-04-23 | NEZAHÁJENO |
| `barcelona` | Barcelona Open Banc Sabadell [alias] | — | ATP 500 | 2017-04-24 – 2017-04-30 | NEZAHÁJENO |
| `belgrade_clay_2021` | Budapest | Budapest | ATP 250 | 2017-04-24 – 2017-04-30 | NEZAHÁJENO |
| `estoril` | Millennium Estoril Open [alias] | — | ATP 250 | 2017-05-01 – 2017-05-07 | NEZAHÁJENO |
| `istanbul_2018` | Istanbul Open (2018) [alias] | — | ATP 250 | 2017-05-01 – 2017-05-07 | NEZAHÁJENO |
| `munich` | BMW Open [alias] | — | ATP 250 | 2017-05-01 – 2017-05-07 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters 1000 | 2017-05-07 – 2017-05-14 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters 1000 | 2017-05-14 – 2017-05-21 | NEZAHÁJENO |
| `geneva` | Geneva Open [alias] | — | ATP 250 | 2017-05-21 – 2017-05-27 | NEZAHÁJENO |
| `lyon_old` | Lyon | Lyon | ATP 250 | 2017-05-21 – 2017-05-27 | NEZAHÁJENO |
| `s_hertogenbosch` | Libema Open [alias] | — | ATP 250 | 2017-06-12 – 2017-06-18 | NEZAHÁJENO |
| `stuttgart` | BOSS OPEN [alias] | — | ATP 250 | 2017-06-12 – 2017-06-18 | NEZAHÁJENO |
| `halle` | Terra Wortmann Open [alias] | — | ATP 500 | 2017-06-19 – 2017-06-25 | NEZAHÁJENO |
| `queens_club` | Queen’s Club Championships [alias] | — | ATP 500 | 2017-06-19 – 2017-06-25 | NEZAHÁJENO |
| `antalya_2019` | Antalya Open 2019 (grass) [alias] | — | ATP 250 | 2017-06-25 – 2017-07-01 | NEZAHÁJENO |
| `eastbourne` | Eastbourne | Eastbourne | ATP 250 | 2017-06-26 – 2017-07-01 | NEZAHÁJENO |
| `bastad` | Nordea Open [alias] | — | ATP 250 | 2017-07-17 – 2017-07-23 | NEZAHÁJENO |
| `newport` | Hall of Fame Open Newport [alias] | — | ATP 250 | 2017-07-17 – 2017-07-23 | NEZAHÁJENO |
| `umag` | Croatia Open [alias] | — | ATP 250 | 2017-07-17 – 2017-07-23 | NEZAHÁJENO |
| `atlanta` | Atlanta Open [alias] | — | ATP 250 | 2017-07-24 – 2017-07-30 | NEZAHÁJENO |
| `gstaad` | Swiss Open Gstaad [alias] | — | ATP 250 | 2017-07-24 – 2017-07-30 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | ATP 500 | 2017-07-24 – 2017-07-30 | NEZAHÁJENO |
| `kitzbuhel` | Generali Open [alias] | — | ATP 250 | 2017-07-31 – 2017-08-05 | NEZAHÁJENO |
| `los_cabos` | Los Cabos Open [alias] | — | ATP 250 | 2017-07-31 – 2017-08-05 | NEZAHÁJENO |
| `washington` | Mubadala Citi DC Open [alias] | — | ATP 500 | 2017-07-31 – 2017-08-06 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters 1000 | 2017-08-07 – 2017-08-13 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters 1000 | 2017-08-13 – 2017-08-20 | NEZAHÁJENO |
| `winston_salem` | Winston-Salem Open [alias] | — | ATP 250 | 2017-08-20 – 2017-08-26 | NEZAHÁJENO |
| `metz` | Moselle Open [alias] | — | ATP 250 | 2017-09-18 – 2017-09-24 | NEZAHÁJENO |
| `st_petersburg` | Saint Petersburg | Saint Petersburg | ATP 250 | 2017-09-18 – 2017-09-24 | NEZAHÁJENO |
| `chengdu` | Chengdu Open [alias] | — | ATP 250 | 2017-09-25 – 2017-10-01 | NEZAHÁJENO |
| `shenzhen_2018` | Shenzhen Open (2018) [alias] | — | ATP 250 | 2017-09-25 – 2017-10-01 | NEZAHÁJENO |
| `beijing` | China Open [alias] | — | ATP 500 | 2017-10-02 – 2017-10-08 | NEZAHÁJENO |
| `tokyo` | Japan Open [alias] | — | ATP 500 | 2017-10-02 – 2017-10-08 | NEZAHÁJENO |
| `shanghai` | Rolex Shanghai Masters [alias] | — | Masters 1000 | 2017-10-08 – 2017-10-15 | NEZAHÁJENO |
| `brussels` | Antwerp | Antwerp | ATP 250 | 2017-10-16 – 2017-10-22 | NEZAHÁJENO |
| `moscow` | Kremlin Cup [alias] | — | ATP 250 | 2017-10-16 – 2017-10-22 | NEZAHÁJENO |
| `stockholm` | Stockholm Open [alias] | — | ATP 250 | 2017-10-16 – 2017-10-22 | NEZAHÁJENO |
| `basel` | Swiss Indoors Basel [alias] | — | ATP 500 | 2017-10-23 – 2017-10-29 | NEZAHÁJENO |
| `vienna` | Erste Bank Open [alias] | — | ATP 500 | 2017-10-23 – 2017-10-29 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters 1000 | 2017-10-30 – 2017-11-05 | NEZAHÁJENO |
| `next_gen_atp_finals` | Next Gen ATP Finals | — | Next Gen Finals | 2017-11-07 – 2017-11-11 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2017-11-12 – 2017-11-19 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2018

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2018) · 68 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Brisbane International [alias] | — | ATP 250 | 2017-12-31 – 2018-01-07 | NEZAHÁJENO |
| `doha` | Qatar ExxonMobil Open [alias] | — | ATP 250 | 2018-01-01 – 2018-01-06 | NEZAHÁJENO |
| `hong_kong` | Pune | Pune | ATP 250 | 2018-01-01 – 2018-01-06 | NEZAHÁJENO |
| `sydney_2019` | Sydney International 2019 [alias] | — | ATP 250 | 2018-01-07 – 2018-01-13 | NEZAHÁJENO |
| `auckland` | ASB Classic [alias] | — | ATP 250 | 2018-01-08 – 2018-01-13 | NEZAHÁJENO |
| `cordoba` | Quito | Quito | ATP 250 | 2018-02-05 – 2018-02-11 | NEZAHÁJENO |
| `montpellier` | Open Occitanie [alias] | — | ATP 250 | 2018-02-05 – 2018-02-11 | NEZAHÁJENO |
| `sofia` | Sofia Open [alias] | — | ATP 250 | 2018-02-05 – 2018-02-11 | NEZAHÁJENO |
| `buenos_aires` | Argentina Open [alias] | — | ATP 250 | 2018-02-12 – 2018-02-18 | NEZAHÁJENO |
| `dallas` | New York | New York | ATP 250 | 2018-02-12 – 2018-02-18 | NEZAHÁJENO |
| `rotterdam` | ABN AMRO Open [alias] | — | ATP 500 | 2018-02-12 – 2018-02-18 | NEZAHÁJENO |
| `delray_beach` | Delray Beach Open [alias] | — | ATP 250 | 2018-02-19 – 2018-02-25 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | ATP 250 | 2018-02-19 – 2018-02-25 | NEZAHÁJENO |
| `rio` | Rio Open [alias] | — | ATP 500 | 2018-02-19 – 2018-02-25 | NEZAHÁJENO |
| `acapulco` | Abierto Mexicano Telcel [alias] | — | ATP 500 | 2018-02-26 – 2018-03-03 | NEZAHÁJENO |
| `dubai` | Dubai Duty Free Tennis Championships [alias] | — | ATP 500 | 2018-02-26 – 2018-03-03 | NEZAHÁJENO |
| `sao_paulo` | Brasil Open São Paulo [alias] | — | ATP 250 | 2018-02-26 – 2018-03-04 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters 1000 | 2018-03-08 – 2018-03-18 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters 1000 | 2018-03-21 – 2018-04-01 | NEZAHÁJENO |
| `houston` | U.S. Men’s Clay Court Championship [alias] | — | ATP 250 | 2018-04-09 – 2018-04-15 | NEZAHÁJENO |
| `marrakech` | Grand Prix Hassan II [alias] | — | ATP 250 | 2018-04-09 – 2018-04-15 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters 1000 | 2018-04-15 – 2018-04-22 | NEZAHÁJENO |
| `barcelona` | Barcelona Open Banc Sabadell [alias] | — | ATP 500 | 2018-04-23 – 2018-04-29 | NEZAHÁJENO |
| `belgrade_clay_2021` | Budapest | Budapest | ATP 250 | 2018-04-23 – 2018-04-29 | NEZAHÁJENO |
| `estoril` | Millennium Estoril Open [alias] | — | ATP 250 | 2018-04-30 – 2018-05-06 | NEZAHÁJENO |
| `istanbul_2018` | Istanbul Open (2018) [alias] | — | ATP 250 | 2018-04-30 – 2018-05-06 | NEZAHÁJENO |
| `munich` | BMW Open [alias] | — | ATP 250 | 2018-04-30 – 2018-05-06 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters 1000 | 2018-05-06 – 2018-05-13 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters 1000 | 2018-05-13 – 2018-05-20 | NEZAHÁJENO |
| `lyon_old` | Open Parc Auvergne-Rhône-Alpes Lyon (pre-2025 edition) [alias] | — | ATP 250 | 2018-05-20 – 2018-05-26 | NEZAHÁJENO |
| `geneva` | Geneva Open [alias] | — | ATP 250 | 2018-05-21 – 2018-05-26 | NEZAHÁJENO |
| `s_hertogenbosch` | Libema Open [alias] | — | ATP 250 | 2018-06-11 – 2018-06-17 | NEZAHÁJENO |
| `stuttgart` | BOSS OPEN [alias] | — | ATP 250 | 2018-06-11 – 2018-06-17 | NEZAHÁJENO |
| `halle` | Terra Wortmann Open [alias] | — | ATP 500 | 2018-06-18 – 2018-06-24 | NEZAHÁJENO |
| `queens_club` | Queen’s Club Championships [alias] | — | ATP 500 | 2018-06-18 – 2018-06-24 | NEZAHÁJENO |
| `antalya_2019` | Antalya Open 2019 (grass) [alias] | — | ATP 250 | 2018-06-24 – 2018-06-30 | NEZAHÁJENO |
| `eastbourne` | Eastbourne Open [alias] | — | ATP 250 | 2018-06-25 – 2018-06-30 | NEZAHÁJENO |
| `bastad` | Nordea Open [alias] | — | ATP 250 | 2018-07-16 – 2018-07-22 | NEZAHÁJENO |
| `newport` | Hall of Fame Open Newport [alias] | — | ATP 250 | 2018-07-16 – 2018-07-22 | NEZAHÁJENO |
| `umag` | Croatia Open [alias] | — | ATP 250 | 2018-07-16 – 2018-07-22 | NEZAHÁJENO |
| `atlanta` | Atlanta Open [alias] | — | ATP 250 | 2018-07-23 – 2018-07-29 | NEZAHÁJENO |
| `gstaad` | Swiss Open Gstaad [alias] | — | ATP 250 | 2018-07-23 – 2018-07-29 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | ATP 500 | 2018-07-23 – 2018-07-29 | NEZAHÁJENO |
| `kitzbuhel` | Generali Open [alias] | — | ATP 250 | 2018-07-30 – 2018-08-04 | NEZAHÁJENO |
| `los_cabos` | Los Cabos Open [alias] | — | ATP 250 | 2018-07-30 – 2018-08-04 | NEZAHÁJENO |
| `washington` | Mubadala Citi DC Open [alias] | — | ATP 500 | 2018-07-30 – 2018-08-05 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters 1000 | 2018-08-06 – 2018-08-12 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters 1000 | 2018-08-12 – 2018-08-19 | NEZAHÁJENO |
| `winston_salem` | Winston-Salem Open [alias] | — | ATP 250 | 2018-08-19 – 2018-08-25 | NEZAHÁJENO |
| `metz` | Moselle Open [alias] | — | ATP 250 | 2018-09-17 – 2018-09-23 | NEZAHÁJENO |
| `st_petersburg` | St. Petersburg Open [alias] | — | ATP 250 | 2018-09-17 – 2018-09-23 | NEZAHÁJENO |
| `chengdu` | Chengdu Open [alias] | — | ATP 250 | 2018-09-24 – 2018-09-30 | NEZAHÁJENO |
| `shenzhen_2018` | Shenzhen Open (2018) [alias] | — | ATP 250 | 2018-09-24 – 2018-09-30 | NEZAHÁJENO |
| `beijing` | China Open [alias] | — | ATP 500 | 2018-10-01 – 2018-10-07 | NEZAHÁJENO |
| `tokyo` | Japan Open [alias] | — | ATP 500 | 2018-10-01 – 2018-10-07 | NEZAHÁJENO |
| `shanghai` | Rolex Shanghai Masters [alias] | — | Masters 1000 | 2018-10-07 – 2018-10-14 | NEZAHÁJENO |
| `brussels` | Antwerp | Antwerp | ATP 250 | 2018-10-15 – 2018-10-21 | NEZAHÁJENO |
| `moscow` | Kremlin Cup [alias] | — | ATP 250 | 2018-10-15 – 2018-10-21 | NEZAHÁJENO |
| `stockholm` | Stockholm Open [alias] | — | ATP 250 | 2018-10-15 – 2018-10-21 | NEZAHÁJENO |
| `basel` | Swiss Indoors Basel [alias] | — | ATP 500 | 2018-10-22 – 2018-10-28 | NEZAHÁJENO |
| `vienna` | Erste Bank Open [alias] | — | ATP 500 | 2018-10-22 – 2018-10-28 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters 1000 | 2018-10-29 – 2018-11-04 | NEZAHÁJENO |
| `next_gen_atp_finals` | Next Gen ATP Finals | — | Next Gen Finals | 2018-11-06 – 2018-11-10 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2018-11-11 – 2018-11-18 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2019

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2019) · 67 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | Brisbane International [alias] | — | ATP 250 | 2018-12-31 – 2019-01-06 | NEZAHÁJENO |
| `doha` | Qatar ExxonMobil Open [alias] | — | ATP 250 | 2018-12-31 – 2019-01-05 | NEZAHÁJENO |
| `hong_kong` | Pune | Pune | ATP 250 | 2018-12-31 – 2019-01-05 | NEZAHÁJENO |
| `sydney_2019` | Sydney International 2019 [alias] | — | ATP 250 | 2019-01-06 – 2019-01-12 | NEZAHÁJENO |
| `auckland` | ASB Classic [alias] | — | ATP 250 | 2019-01-07 – 2019-01-12 | NEZAHÁJENO |
| `cordoba` | Córdoba | Córdoba | ATP 250 | 2019-02-04 – 2019-02-10 | NEZAHÁJENO |
| `montpellier` | Open Occitanie [alias] | — | ATP 250 | 2019-02-04 – 2019-02-10 | NEZAHÁJENO |
| `sofia` | Sofia Open [alias] | — | ATP 250 | 2019-02-04 – 2019-02-10 | NEZAHÁJENO |
| `buenos_aires` | Argentina Open [alias] | — | ATP 250 | 2019-02-11 – 2019-02-17 | NEZAHÁJENO |
| `dallas` | New York | New York | ATP 250 | 2019-02-11 – 2019-02-17 | NEZAHÁJENO |
| `rotterdam` | ABN AMRO Open [alias] | — | ATP 500 | 2019-02-11 – 2019-02-17 | NEZAHÁJENO |
| `delray_beach` | Delray Beach Open [alias] | — | ATP 250 | 2019-02-18 – 2019-02-24 | NEZAHÁJENO |
| `lyon` | Marseille | Marseille | ATP 250 | 2019-02-18 – 2019-02-24 | NEZAHÁJENO |
| `rio` | Rio Open [alias] | — | ATP 500 | 2019-02-18 – 2019-02-24 | NEZAHÁJENO |
| `acapulco` | Abierto Mexicano Telcel [alias] | — | ATP 500 | 2019-02-25 – 2019-03-02 | NEZAHÁJENO |
| `dubai` | Dubai Duty Free Tennis Championships [alias] | — | ATP 500 | 2019-02-25 – 2019-03-02 | NEZAHÁJENO |
| `sao_paulo` | Brasil Open São Paulo [alias] | — | ATP 250 | 2019-02-25 – 2019-03-03 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters 1000 | 2019-03-07 – 2019-03-17 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters 1000 | 2019-03-20 – 2019-03-31 | NEZAHÁJENO |
| `houston` | U.S. Men’s Clay Court Championship [alias] | — | ATP 250 | 2019-04-08 – 2019-04-14 | NEZAHÁJENO |
| `marrakech` | Grand Prix Hassan II [alias] | — | ATP 250 | 2019-04-08 – 2019-04-14 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters 1000 | 2019-04-14 – 2019-04-21 | NEZAHÁJENO |
| `barcelona` | Barcelona Open Banc Sabadell [alias] | — | ATP 500 | 2019-04-22 – 2019-04-28 | NEZAHÁJENO |
| `belgrade_clay_2021` | Budapest | Budapest | ATP 250 | 2019-04-22 – 2019-04-28 | NEZAHÁJENO |
| `estoril` | Millennium Estoril Open [alias] | — | ATP 250 | 2019-04-29 – 2019-05-05 | NEZAHÁJENO |
| `munich` | BMW Open [alias] | — | ATP 250 | 2019-04-29 – 2019-05-05 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters 1000 | 2019-05-05 – 2019-05-12 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters 1000 | 2019-05-12 – 2019-05-19 | NEZAHÁJENO |
| `geneva` | Geneva Open [alias] | — | ATP 250 | 2019-05-19 – 2019-05-25 | NEZAHÁJENO |
| `lyon_old` | Open Parc Auvergne-Rhône-Alpes Lyon (pre-2025 edition) [alias] | — | ATP 250 | 2019-05-19 – 2019-05-25 | NEZAHÁJENO |
| `s_hertogenbosch` | Libema Open [alias] | — | ATP 250 | 2019-06-10 – 2019-06-16 | NEZAHÁJENO |
| `stuttgart` | BOSS OPEN [alias] | — | ATP 250 | 2019-06-10 – 2019-06-16 | NEZAHÁJENO |
| `halle` | Terra Wortmann Open [alias] | — | ATP 500 | 2019-06-17 – 2019-06-23 | NEZAHÁJENO |
| `queens_club` | Queen’s Club Championships [alias] | — | ATP 500 | 2019-06-17 – 2019-06-23 | NEZAHÁJENO |
| `antalya_2019` | Antalya Open 2019 (grass) [alias] | — | ATP 250 | 2019-06-23 – 2019-06-29 | NEZAHÁJENO |
| `eastbourne` | Eastbourne Open [alias] | — | ATP 250 | 2019-06-24 – 2019-06-29 | NEZAHÁJENO |
| `newport` | Hall of Fame Open Newport [alias] | — | ATP 250 | 2019-07-14 – 2019-07-21 | NEZAHÁJENO |
| `bastad` | Nordea Open [alias] | — | ATP 250 | 2019-07-15 – 2019-07-21 | NEZAHÁJENO |
| `umag` | Croatia Open [alias] | — | ATP 250 | 2019-07-15 – 2019-07-21 | NEZAHÁJENO |
| `atlanta` | Atlanta Open [alias] | — | ATP 250 | 2019-07-22 – 2019-07-28 | NEZAHÁJENO |
| `gstaad` | Swiss Open Gstaad [alias] | — | ATP 250 | 2019-07-22 – 2019-07-28 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | ATP 500 | 2019-07-22 – 2019-07-28 | NEZAHÁJENO |
| `washington` | Mubadala Citi DC Open [alias] | — | ATP 500 | 2019-07-27 – 2019-08-04 | NEZAHÁJENO |
| `kitzbuhel` | Generali Open [alias] | — | ATP 250 | 2019-07-29 – 2019-08-03 | NEZAHÁJENO |
| `los_cabos` | Los Cabos Open [alias] | — | ATP 250 | 2019-07-29 – 2019-08-03 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters 1000 | 2019-08-05 – 2019-08-11 | NEZAHÁJENO |
| `cincinnati` | Cincinnati Open [alias] | — | Masters 1000 | 2019-08-11 – 2019-08-18 | NEZAHÁJENO |
| `winston_salem` | Winston-Salem Open [alias] | — | ATP 250 | 2019-08-18 – 2019-08-24 | NEZAHÁJENO |
| `metz` | Moselle Open [alias] | — | ATP 250 | 2019-09-15 – 2019-09-22 | NEZAHÁJENO |
| `st_petersburg` | St. Petersburg Open [alias] | — | ATP 250 | 2019-09-15 – 2019-09-22 | NEZAHÁJENO |
| `chengdu` | Chengdu Open [alias] | — | ATP 250 | 2019-09-23 – 2019-09-29 | NEZAHÁJENO |
| `hangzhou` | Hangzhou Open [alias] | — | ATP 250 | 2019-09-23 – 2019-09-29 | NEZAHÁJENO |
| `beijing` | China Open [alias] | — | ATP 500 | 2019-09-30 – 2019-10-06 | NEZAHÁJENO |
| `tokyo` | Japan Open [alias] | — | ATP 500 | 2019-09-30 – 2019-10-06 | NEZAHÁJENO |
| `shanghai` | Rolex Shanghai Masters [alias] | — | Masters 1000 | 2019-10-06 – 2019-10-13 | NEZAHÁJENO |
| `brussels` | Antwerp | Antwerp | ATP 250 | 2019-10-14 – 2019-10-20 | NEZAHÁJENO |
| `moscow` | Kremlin Cup [alias] | — | ATP 250 | 2019-10-14 – 2019-10-20 | NEZAHÁJENO |
| `stockholm` | Stockholm Open [alias] | — | ATP 250 | 2019-10-14 – 2019-10-20 | NEZAHÁJENO |
| `basel` | Swiss Indoors Basel [alias] | — | ATP 500 | 2019-10-21 – 2019-10-27 | NEZAHÁJENO |
| `vienna` | Erste Bank Open [alias] | — | ATP 500 | 2019-10-21 – 2019-10-27 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters 1000 | 2019-10-28 – 2019-11-03 | NEZAHÁJENO |
| `next_gen_atp_finals` | Next Gen ATP Finals | — | Next Gen Finals | 2019-11-05 – 2019-11-09 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2019-11-10 – 2019-11-17 | NEZAHÁJENO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2020

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2020) · 32 edic k rešerši; 13 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `doha` | Qatar ExxonMobil Open [alias] | — | ATP 250 | 2020-01-06 – 2020-01-11 | NEZAHÁJENO |
| `adelaide` | Adelaide International [alias] | — | ATP 250 | 2020-01-12 – 2020-01-18 | NEZAHÁJENO |
| `auckland` | ASB Classic [alias] | — | ATP 250 | 2020-01-13 – 2020-01-18 | NEZAHÁJENO |
| `cordoba` | Córdoba Open [alias] | — | ATP 250 | 2020-02-03 – 2020-02-09 | NEZAHÁJENO |
| `hong_kong` | Pune | Pune | ATP 250 | 2020-02-03 – 2020-02-09 | NEZAHÁJENO |
| `montpellier` | Open Occitanie [alias] | — | ATP 250 | 2020-02-03 – 2020-02-09 | NEZAHÁJENO |
| `buenos_aires` | Argentina Open [alias] | — | ATP 250 | 2020-02-10 – 2020-02-16 | NEZAHÁJENO |
| `dallas` | New York | New York | ATP 250 | 2020-02-10 – 2020-02-16 | NEZAHÁJENO |
| `rotterdam` | ABN AMRO Open [alias] | — | ATP 500 | 2020-02-10 – 2020-02-16 | NEZAHÁJENO |
| `delray_beach` | Delray Beach Open [alias] | — | ATP 250 | 2020-02-17 – 2020-02-23 | NEZAHÁJENO |
| `lyon` | Grand Prix Auvergne-Rhône-Alpes [alias] | — | ATP 250 | 2020-02-17 – 2020-02-23 | NEZAHÁJENO |
| `rio` | Rio Open [alias] | — | ATP 500 | 2020-02-17 – 2020-02-23 | NEZAHÁJENO |
| `acapulco` | Abierto Mexicano Telcel [alias] | — | ATP 500 | 2020-02-24 – 2020-02-29 | NEZAHÁJENO |
| `dubai` | Dubai Duty Free Tennis Championships [alias] | — | ATP 500 | 2020-02-24 – 2020-02-29 | NEZAHÁJENO |
| `santiago` | Chile Open [alias] | — | ATP 250 | 2020-02-24 – 2020-03-01 | NEZAHÁJENO |
| `cincinnati` | New York | New York | Masters 1000 | 2020-08-22 – 2020-08-29 | NEZAHÁJENO |
| `kitzbuhel` | Generali Open [alias] | — | ATP 250 | 2020-09-08 – 2020-09-13 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters 1000 | 2020-09-14 – 2020-09-21 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | ATP 500 | 2020-09-21 – 2020-09-27 | NEZAHÁJENO |
| `cologne_1_2020` | Cologne 1 (bett1HULKS Indoors 2020) [alias] | — | ATP 250 | 2020-10-12 – 2020-10-18 | NEZAHÁJENO |
| `sardinia_2020` | Forte Village Sardegna Open (2020) [alias] | — | ATP 250 | 2020-10-12 – 2020-10-18 | NEZAHÁJENO |
| `st_petersburg` | St. Petersburg Open [alias] | — | ATP 500 | 2020-10-12 – 2020-10-18 | NEZAHÁJENO |
| `brussels` | European Open [alias] | — | ATP 250 | 2020-10-19 – 2020-10-25 | NEZAHÁJENO |
| `cologne_2_2020` | Cologne 2 (bett1HULKS Championships 2020) [alias] | — | ATP 250 | 2020-10-19 – 2020-10-25 | NEZAHÁJENO |
| `almaty` | Nur-Sultan | Nur-Sultan | ATP 250 | 2020-10-26 – 2020-11-01 | NEZAHÁJENO |
| `vienna` | Erste Bank Open [alias] | — | ATP 500 | 2020-10-26 – 2020-11-01 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters 1000 | 2020-11-02 – 2020-11-08 | NEZAHÁJENO |
| `sofia` | Sofia Open [alias] | — | ATP 250 | 2020-11-08 – 2020-11-14 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2020-11-15 – 2020-11-22 | NEZAHÁJENO |
| `beijing` | China Open [alias] | — | ATP 500 | — | NEKONÁNO |
| `canadian_open` | National Bank Open [alias] | — | Masters 1000 | — | NEKONÁNO |
| `chengdu` | Chengdu Open [alias] | — | ATP 250 | — | NEKONÁNO |
| `halle` | Terra Wortmann Open [alias] | — | ATP 500 | — | NEKONÁNO |
| `hangzhou` | Hangzhou Open [alias] | — | ATP 250 | — | NEKONÁNO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters 1000 | — | NEKONÁNO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters 1000 | — | NEKONÁNO |
| `miami` | Miami Open [alias] | — | Masters 1000 | — | NEKONÁNO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters 1000 | — | NEKONÁNO |
| `next_gen_atp_finals` | Next Gen ATP Finals | — | Next Gen Finals | — | NEKONÁNO |
| `queens_club` | Queen’s Club Championships [alias] | — | ATP 500 | — | NEKONÁNO |
| `shanghai` | Rolex Shanghai Masters [alias] | — | Masters 1000 | — | NEKONÁNO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEKONÁNO |

### 2021

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2021) · 62 edic k rešerši; 7 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `antalya_2021` | Antalya Open [alias] | — | ATP 250 | 2021-01-07 – 2021-01-13 | NEZAHÁJENO |
| `delray_beach` | Delray Beach Open [alias] | — | ATP 250 | 2021-01-07 – 2021-01-13 | NEZAHÁJENO |
| `melbourne_1_2021` | Great Ocean Road Open [alias] | — | ATP 250 | 2021-02-01 – 2021-02-07 | NEZAHÁJENO |
| `melbourne_2_2021` | Murray River Open [alias] | — | ATP 250 | 2021-02-01 – 2021-02-07 | NEZAHÁJENO |
| `cordoba` | Córdoba Open [alias] | — | ATP 250 | 2021-02-22 – 2021-02-28 | NEZAHÁJENO |
| `montpellier` | Open Occitanie [alias] | — | ATP 250 | 2021-02-22 – 2021-02-28 | NEZAHÁJENO |
| `singapore_2021` | Singapore Open [alias] | — | ATP 250 | 2021-02-22 – 2021-02-28 | NEZAHÁJENO |
| `buenos_aires` | Argentina Open [alias] | — | ATP 250 | 2021-03-01 – 2021-03-07 | NEZAHÁJENO |
| `rotterdam` | ABN AMRO Open [alias] | — | ATP 500 | 2021-03-01 – 2021-03-07 | NEZAHÁJENO |
| `doha` | Qatar ExxonMobil Open [alias] | — | ATP 250 | 2021-03-08 – 2021-03-13 | NEZAHÁJENO |
| `lyon` | Grand Prix Auvergne-Rhône-Alpes [alias] | — | ATP 250 | 2021-03-08 – 2021-03-14 | NEZAHÁJENO |
| `santiago` | Chile Open [alias] | — | ATP 250 | 2021-03-08 – 2021-03-14 | NEZAHÁJENO |
| `dubai` | Dubai Duty Free Tennis Championships [alias] | — | ATP 500 | 2021-03-14 – 2021-03-20 | NEZAHÁJENO |
| `acapulco` | Abierto Mexicano Telcel [alias] | — | ATP 500 | 2021-03-15 – 2021-03-20 | NEZAHÁJENO |
| `miami` | Miami Open [alias] | — | Masters 1000 | 2021-03-24 – 2021-04-04 | NEZAHÁJENO |
| `cagliari_2021` | Sardegna Open [alias] | — | ATP 250 | 2021-04-05 – 2021-04-11 | NEZAHÁJENO |
| `marbella_2021` | Andalucia Open Marbella [alias] | — | ATP 250 | 2021-04-05 – 2021-04-11 | NEZAHÁJENO |
| `monte_carlo` | Rolex Monte-Carlo Masters [alias] | — | Masters 1000 | 2021-04-11 – 2021-04-18 | NEZAHÁJENO |
| `barcelona` | Barcelona Open Banc Sabadell [alias] | — | ATP 500 | 2021-04-19 – 2021-04-25 | NEZAHÁJENO |
| `belgrade_clay_2021` | Belgrade | Belgrade | ATP 250 | 2021-04-19 – 2021-04-25 | NEZAHÁJENO |
| `estoril` | Millennium Estoril Open [alias] | — | ATP 250 | 2021-04-26 – 2021-05-02 | NEZAHÁJENO |
| `munich` | BMW Open [alias] | — | ATP 250 | 2021-04-26 – 2021-05-02 | NEZAHÁJENO |
| `madrid` | Mutua Madrid Open [alias] | — | Masters 1000 | 2021-05-02 – 2021-05-09 | NEZAHÁJENO |
| `rome` | Internazionali BNL d’Italia [alias] | — | Masters 1000 | 2021-05-09 – 2021-05-16 | NEZAHÁJENO |
| `geneva` | Geneva Open [alias] | — | ATP 250 | 2021-05-16 – 2021-05-22 | NEZAHÁJENO |
| `lyon_old` | Open Parc Auvergne-Rhône-Alpes Lyon (pre-2025 edition) [alias] | — | ATP 250 | 2021-05-17 – 2021-05-23 | NEZAHÁJENO |
| `belgrade_2_2021` | Belgrade Open 2 [alias] | — | ATP 250 | 2021-05-23 – 2021-05-29 | NEZAHÁJENO |
| `parma_2021` | Emilia-Romagna Open [alias] | — | ATP 250 | 2021-05-23 – 2021-05-29 | NEZAHÁJENO |
| `stuttgart` | BOSS OPEN [alias] | — | ATP 250 | 2021-06-08 – 2021-06-13 | NEZAHÁJENO |
| `halle` | Terra Wortmann Open [alias] | — | ATP 500 | 2021-06-14 – 2021-06-20 | NEZAHÁJENO |
| `queens_club` | Queen’s Club Championships [alias] | — | ATP 500 | 2021-06-14 – 2021-06-20 | NEZAHÁJENO |
| `mallorca` | Mallorca Championships [alias] | — | ATP 250 | 2021-06-20 – 2021-06-26 | NEZAHÁJENO |
| `eastbourne` | Eastbourne Open [alias] | — | ATP 250 | 2021-06-21 – 2021-06-26 | NEZAHÁJENO |
| `bastad` | Nordea Open [alias] | — | ATP 250 | 2021-07-12 – 2021-07-18 | NEZAHÁJENO |
| `hamburg` | Hamburg Open [alias] | — | ATP 500 | 2021-07-12 – 2021-07-18 | NEZAHÁJENO |
| `newport` | Hall of Fame Open Newport [alias] | — | ATP 250 | 2021-07-12 – 2021-07-18 | NEZAHÁJENO |
| `gstaad` | Swiss Open Gstaad [alias] | — | ATP 250 | 2021-07-19 – 2021-07-25 | NEZAHÁJENO |
| `los_cabos` | Los Cabos Open [alias] | — | ATP 250 | 2021-07-19 – 2021-07-24 | NEZAHÁJENO |
| `umag` | Croatia Open [alias] | — | ATP 250 | 2021-07-19 – 2021-07-25 | NEZAHÁJENO |
| `atlanta` | Atlanta Open [alias] | — | ATP 250 | 2021-07-26 – 2021-08-01 | NEZAHÁJENO |
| `kitzbuhel` | Generali Open [alias] | — | ATP 250 | 2021-07-26 – 2021-07-31 | NEZAHÁJENO |
| `washington` | Mubadala Citi DC Open [alias] | — | ATP 500 | 2021-08-02 – 2021-08-08 | NEZAHÁJENO |
| `canadian_open` | National Bank Open [alias] | — | Masters 1000 | 2021-08-09 – 2021-08-15 | NEZAHÁJENO |
| `cincinnati` | Cincinnati | Cincinnati | Masters 1000 | 2021-08-15 – 2021-08-22 | NEZAHÁJENO |
| `winston_salem` | Winston-Salem Open [alias] | — | ATP 250 | 2021-08-22 – 2021-08-28 | NEZAHÁJENO |
| `almaty` | Nur-Sultan | Nur-Sultan | ATP 250 | 2021-09-20 – 2021-09-26 | NEZAHÁJENO |
| `metz` | Moselle Open [alias] | — | ATP 250 | 2021-09-20 – 2021-09-26 | NEZAHÁJENO |
| `san_diego_2021` | San Diego Open 2021 [alias] | — | ATP 250 | 2021-09-27 – 2021-10-03 | NEZAHÁJENO |
| `sofia` | Sofia Open [alias] | — | ATP 250 | 2021-09-27 – 2021-10-03 | NEZAHÁJENO |
| `indian_wells` | BNP Paribas Open [alias] | — | Masters 1000 | 2021-10-07 – 2021-10-17 | NEZAHÁJENO |
| `brussels` | European Open [alias] | — | ATP 250 | 2021-10-18 – 2021-10-24 | NEZAHÁJENO |
| `moscow` | Kremlin Cup [alias] | — | ATP 250 | 2021-10-18 – 2021-10-24 | NEZAHÁJENO |
| `st_petersburg` | St. Petersburg Open [alias] | — | ATP 250 | 2021-10-25 – 2021-10-31 | NEZAHÁJENO |
| `vienna` | Erste Bank Open [alias] | — | ATP 500 | 2021-10-25 – 2021-10-31 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters 1000 | 2021-11-01 – 2021-11-07 | NEZAHÁJENO |
| `stockholm` | Stockholm Open [alias] | — | ATP 250 | 2021-11-07 – 2021-11-13 | NEZAHÁJENO |
| `next_gen_atp_finals` | Next Gen ATP Finals | — | Next Gen Finals | 2021-11-09 – 2021-11-13 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2021-11-14 – 2021-11-21 | NEZAHÁJENO |
| `basel` | Swiss Indoors Basel [alias] | — | ATP 500 | — | NEKONÁNO |
| `beijing` | China Open [alias] | — | ATP 500 | — | NEKONÁNO |
| `chengdu` | Chengdu Open [alias] | — | ATP 250 | — | NEKONÁNO |
| `hangzhou` | Hangzhou Open [alias] | — | ATP 250 | — | NEKONÁNO |
| `houston` | U.S. Men’s Clay Court Championship [alias] | — | ATP 250 | — | NEKONÁNO |
| `rio` | Rio Open [alias] | — | ATP 500 | — | NEKONÁNO |
| `shanghai` | Rolex Shanghai Masters [alias] | — | Masters 1000 | — | NEKONÁNO |
| `grand_slam_australian_open` | Australian Open | Melbourne | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_roland_garros` | Roland Garros | Paris | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_us_open` | US Open | New York | Grand Slam | — | NEZAHÁJENO |
| `grand_slam_wimbledon` | Wimbledon | London (Wimbledon) | Grand Slam | — | NEZAHÁJENO |

### 2022

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2022) · 69 edic k rešerši; 4 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `adelaide` | [Adelaide 1](REAL_TENNIS_TOURNAMENT_REGISTER.md#adelaide-1-2022) | Adelaide | ATP 250 | 2022-01-03 – 2022-01-09 | ROZPRACOVÁNO |
| `melbourne_2022` | [Melbourne](REAL_TENNIS_TOURNAMENT_REGISTER.md#melbourne-2022) | Melbourne | ATP 250 | 2022-01-04 – 2022-01-09 | HOTOVO |
| `adelaide_2` | [Adelaide 2](REAL_TENNIS_TOURNAMENT_REGISTER.md#adelaide-2-2022) | Adelaide | ATP 250 | 2022-01-10 – 2022-01-15 | HOTOVO |
| `sydney_2022` | [Sydney Tennis Classic](REAL_TENNIS_TOURNAMENT_REGISTER.md#sydney-2022) | Sydney | ATP 250 | 2022-01-10 – 2022-01-15 | HOTOVO |
| `cordoba` | [Córdoba](REAL_TENNIS_TOURNAMENT_REGISTER.md#córdoba-2022) | Córdoba | ATP 250 | 2022-01-31 – 2022-02-06 | HOTOVO |
| `hong_kong` | [Pune](REAL_TENNIS_TOURNAMENT_REGISTER.md#pune-2022) | Pune | ATP 250 | 2022-01-31 – 2022-02-06 | HOTOVO |
| `montpellier` | [Open Sud de France](REAL_TENNIS_TOURNAMENT_REGISTER.md#montpellier-2022) | Pérols u Montpellier | ATP 250 | 2022-01-31 – 2022-02-06 | HOTOVO |
| `buenos_aires` | [Argentina Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#buenos-aires-2022) | Buenos Aires | ATP 250 | 2022-02-07 – 2022-02-13 | HOTOVO |
| `dallas` | [Dallas Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#dallas-2022) | Dallas | ATP 250 | 2022-02-07 – 2022-02-13 | HOTOVO |
| `rotterdam` | [ABN AMRO World Tennis Tournament](REAL_TENNIS_TOURNAMENT_REGISTER.md#rotterdam-2022) | Rotterdam | ATP 500 | 2022-02-07 – 2022-02-13 | HOTOVO |
| `delray_beach` | [Delray Beach Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#delray-beach-2022) | Delray Beach | ATP 250 | 2022-02-14 – 2022-02-20 | HOTOVO |
| `doha` | [Qatar ExxonMobil Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#doha-2022) | Doha | ATP 250 | 2022-02-14 – 2022-02-19 | HOTOVO |
| `lyon` | [Open 13 Provence](REAL_TENNIS_TOURNAMENT_REGISTER.md#marseille-2022) | Marseille | ATP 250 | 2022-02-14 – 2022-02-20 | ROZPRACOVÁNO |
| `rio` | [Rio Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#rio-de-janeiro-2022) | Rio de Janeiro | ATP 500 | 2022-02-14 – 2022-02-20 | HOTOVO |
| `acapulco` | [Abierto Mexicano Telcel](REAL_TENNIS_TOURNAMENT_REGISTER.md#acapulco-2022) | Acapulco | ATP 500 | 2022-02-21 – 2022-02-26 | HOTOVO |
| `dubai` | [Dubai Duty Free Tennis Championships](REAL_TENNIS_TOURNAMENT_REGISTER.md#dubai-2022) | Dubai | ATP 500 | 2022-02-21 – 2022-02-26 | HOTOVO |
| `santiago` | [Chile Dove Men+Care Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#santiago-2022) | Santiago | ATP 250 | 2022-02-21 – 2022-02-27 | HOTOVO |
| `indian_wells` | [BNP Paribas Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#indian-wells-2022) | Indian Wells | Masters 1000 | 2022-03-10 – 2022-03-20 | HOTOVO |
| `miami` | [Miami Open presented by Itaú](REAL_TENNIS_TOURNAMENT_REGISTER.md#miami-2022) | Miami Gardens | Masters 1000 | 2022-03-23 – 2022-04-03 | HOTOVO |
| `houston` | [Fayez Sarofim & Co. U.S. Men's Clay Court Championship](REAL_TENNIS_TOURNAMENT_REGISTER.md#houston-2022) | Houston | ATP 250 | 2022-04-04 – 2022-04-10 | HOTOVO |
| `marrakech` | [Grand Prix Hassan II](REAL_TENNIS_TOURNAMENT_REGISTER.md#marrakech-2022) | Marrakech | ATP 250 | 2022-04-04 – 2022-04-10 | HOTOVO |
| `monte_carlo` | [Rolex Monte-Carlo Masters](REAL_TENNIS_TOURNAMENT_REGISTER.md#monte-carlo-2022) | Roquebrune-Cap-Martin | Masters 1000 | 2022-04-10 – 2022-04-17 | HOTOVO |
| `banja_luka` | [Serbia Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#belgrade-2022) | Belgrade | ATP 250 | 2022-04-18 – 2022-04-24 | HOTOVO |
| `barcelona` | [Barcelona Open Banc Sabadell](REAL_TENNIS_TOURNAMENT_REGISTER.md#barcelona-2022) | Barcelona | ATP 500 | 2022-04-18 – 2022-04-24 | HOTOVO |
| `estoril` | [Millennium Estoril Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#estoril-2022) | Estoril (Cascais) | ATP 250 | 2022-04-25 – 2022-05-01 | HOTOVO |
| `munich` | [BMW Open by American Express](REAL_TENNIS_TOURNAMENT_REGISTER.md#munich-2022) | Munich | ATP 250 | 2022-04-25 – 2022-05-01 | HOTOVO |
| `madrid` | [Mutua Madrid Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#madrid-2022) | Madrid | Masters 1000 | 2022-05-01 – 2022-05-08 | HOTOVO |
| `rome` | [Internazionali BNL d’Italia](REAL_TENNIS_TOURNAMENT_REGISTER.md#rome-2022) | Rome | Masters 1000 | 2022-05-08 – 2022-05-15 | HOTOVO |
| `geneva` | [Gonet Geneva Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#geneva-2022) | Geneva | ATP 250 | 2022-05-15 – 2022-05-21 | HOTOVO |
| `lyon_old` | [Open Parc Auvergne-Rhône-Alpes Lyon](REAL_TENNIS_TOURNAMENT_REGISTER.md#lyon-2022) | Lyon | ATP 250 | 2022-05-15 – 2022-05-21 | HOTOVO |
| `s_hertogenbosch` | [Libéma Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#s-hertogenbosch-2022) | 's-Hertogenbosch | ATP 250 | 2022-06-06 – 2022-06-12 | HOTOVO |
| `stuttgart` | [BOSS OPEN](REAL_TENNIS_TOURNAMENT_REGISTER.md#stuttgart-2022) | Stuttgart | ATP 250 | 2022-06-06 – 2022-06-12 | HOTOVO |
| `halle` | [Terra Wortmann Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#halle-2022) | Halle | ATP 500 | 2022-06-13 – 2022-06-19 | HOTOVO |
| `queens_club` | [cinch Championships](REAL_TENNIS_TOURNAMENT_REGISTER.md#queens-club-2022) | London | ATP 500 | 2022-06-13 – 2022-06-19 | HOTOVO |
| `mallorca` | [Mallorca Championships](REAL_TENNIS_TOURNAMENT_REGISTER.md#mallorca-2022) | Santa Ponça (Calvià) | ATP 250 | 2022-06-19 – 2022-06-25 | HOTOVO |
| `eastbourne` | [Rothesay International](REAL_TENNIS_TOURNAMENT_REGISTER.md#eastbourne-2022) | Eastbourne | ATP 250 | 2022-06-20 – 2022-06-25 | HOTOVO |
| `bastad` | [Nordea Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#båstad-2022) | Båstad | ATP 250 | 2022-07-11 – 2022-07-17 | HOTOVO |
| `newport` | [Infosys Hall of Fame Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#newport-2022) | Newport | ATP 250 | 2022-07-11 – 2022-07-17 | HOTOVO |
| `gstaad` | [EFG Swiss Open Gstaad](REAL_TENNIS_TOURNAMENT_REGISTER.md#gstaad-2022) | Gstaad | ATP 250 | 2022-07-18 – 2022-07-24 | HOTOVO |
| `hamburg` | [Hamburg European Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#hamburg-2022) | Hamburg | ATP 500 | 2022-07-18 – 2022-07-24 | HOTOVO |
| `atlanta` | [Atlanta Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#atlanta-2022) | Atlanta | ATP 250 | 2022-07-25 – 2022-07-31 | HOTOVO |
| `kitzbuhel` | [Generali Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#kitzbühel-2022) | Kitzbühel | ATP 250 | 2022-07-25 – 2022-07-30 | HOTOVO |
| `umag` | [Croatia Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#umag-2022) | Umag | ATP 250 | 2022-07-25 – 2022-07-31 | HOTOVO |
| `los_cabos` | [Los Cabos Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#los-cabos-2022) | Los Cabos | ATP 250 | 2022-08-01 – 2022-08-06 | HOTOVO |
| `washington` | [Citi Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#washington-2022) | Washington | ATP 500 | 2022-08-01 – 2022-08-07 | HOTOVO |
| `canadian_open` | [National Bank Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#montreal-2022) | Montreal | Masters 1000 | 2022-08-08 – 2022-08-14 | HOTOVO |
| `cincinnati` | [Western & Southern Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#cincinnati-2022) | Mason | Masters 1000 | 2022-08-14 – 2022-08-21 | HOTOVO |
| `winston_salem` | [Winston-Salem Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#winston-salem-2022) | Winston-Salem | ATP 250 | 2022-08-21 – 2022-08-27 | HOTOVO |
| `metz` | [Moselle Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#metz-2022) | Metz | ATP 250 | 2022-09-19 – 2022-09-25 | HOTOVO |
| `san_diego_2022` | [San Diego Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#san-diego-2022) | San Diego | ATP 250 | 2022-09-19 – 2022-09-25 | HOTOVO |
| `seoul_2022` | [Eugene Korea Open Tennis Championships](REAL_TENNIS_TOURNAMENT_REGISTER.md#seoul-2022) | Seoul | ATP 250 | 2022-09-26 – 2022-10-02 | HOTOVO |
| `sofia` | [Sofia Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#sofia-2022) | Sofia | ATP 250 | 2022-09-26 – 2022-10-02 | HOTOVO |
| `tel_aviv_2022` | [Tel Aviv Watergen Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#tel-aviv-2022) | Tel Aviv | ATP 250 | 2022-09-26 – 2022-10-02 | HOTOVO |
| `almaty` | Astana | Astana | ATP 500 | 2022-10-03 – 2022-10-09 | HOTOVO |
| `tokyo` | [Rakuten Japan Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#tokyo-2022) | Tokyo | ATP 500 | 2022-10-03 – 2022-10-09 | HOTOVO |
| `florence_2022` | UniCredit Firenze Open (one-year 2022 licence) [alias] | — | ATP 250 | 2022-10-10 – 2022-10-16 | NEZAHÁJENO |
| `gijon_2022` | Gijón Open (one-year 2022 licence) [alias] | — | ATP 250 | 2022-10-10 – 2022-10-16 | NEZAHÁJENO |
| `brussels` | European Open [alias] | — | ATP 250 | 2022-10-17 – 2022-10-23 | NEZAHÁJENO |
| `naples_2022` | Tennis Napoli Cup (one-year 2022 licence) [alias] | — | ATP 250 | 2022-10-17 – 2022-10-23 | NEZAHÁJENO |
| `stockholm` | Stockholm Open [alias] | — | ATP 250 | 2022-10-17 – 2022-10-23 | NEZAHÁJENO |
| `basel` | Swiss Indoors Basel [alias] | — | ATP 500 | 2022-10-24 – 2022-10-30 | NEZAHÁJENO |
| `vienna` | Erste Bank Open [alias] | — | ATP 500 | 2022-10-24 – 2022-10-30 | NEZAHÁJENO |
| `paris_masters` | Rolex Paris Masters [alias] | — | Masters 1000 | 2022-10-31 – 2022-11-06 | NEZAHÁJENO |
| `next_gen_atp_finals` | Next Gen ATP Finals | — | Next Gen Finals | 2022-11-08 – 2022-11-12 | NEZAHÁJENO |
| `atp_finals` | ATP Finals | — | ATP Finals | 2022-11-13 – 2022-11-20 | NEZAHÁJENO |
| `beijing` | China Open [alias] | — | ATP 500 | — | NEKONÁNO |
| `chengdu` | Chengdu Open [alias] | — | ATP 250 | — | NEKONÁNO |
| `hangzhou` | Hangzhou Open [alias] | — | ATP 250 | — | NEKONÁNO |
| `shanghai` | Rolex Shanghai Masters [alias] | — | Masters 1000 | — | NEKONÁNO |
| `grand_slam_australian_open` | [Australian Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#australian-open-2022) | Melbourne | Grand Slam | — | HOTOVO |
| `grand_slam_roland_garros` | [Roland Garros](REAL_TENNIS_TOURNAMENT_REGISTER.md#roland-garros-2022) | Paris | Grand Slam | — | HOTOVO |
| `grand_slam_us_open` | [US Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#us-open-2022) | New York | Grand Slam | — | HOTOVO |
| `grand_slam_wimbledon` | [Wimbledon](REAL_TENNIS_TOURNAMENT_REGISTER.md#wimbledon-2022) | London (Wimbledon) | Grand Slam | — | HOTOVO |

### 2023

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2023) · 66 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `adelaide` | [Adelaide 1](REAL_TENNIS_TOURNAMENT_REGISTER.md#adelaide-1-2023) | Adelaide | ATP 250 | 2023-01-01 – 2023-01-08 | HOTOVO |
| `hong_kong` | [Pune](REAL_TENNIS_TOURNAMENT_REGISTER.md#pune-2023) | Pune | ATP 250 | 2023-01-02 – 2023-01-07 | HOTOVO |
| `adelaide_2` | [Adelaide 2](REAL_TENNIS_TOURNAMENT_REGISTER.md#adelaide-2-2023) | Adelaide | ATP 250 | 2023-01-09 – 2023-01-14 | HOTOVO |
| `auckland` | [Auckland](REAL_TENNIS_TOURNAMENT_REGISTER.md#auckland-2023) | Auckland | ATP 250 | 2023-01-09 – 2023-01-14 | HOTOVO |
| `cordoba` | [Córdoba](REAL_TENNIS_TOURNAMENT_REGISTER.md#córdoba-2023) | Córdoba | ATP 250 | 2023-02-06 – 2023-02-12 | HOTOVO |
| `dallas` | [Dallas](REAL_TENNIS_TOURNAMENT_REGISTER.md#dallas-2023) | Dallas | ATP 250 | 2023-02-06 – 2023-02-12 | HOTOVO |
| `montpellier` | [Montpellier](REAL_TENNIS_TOURNAMENT_REGISTER.md#montpellier-2023) | Montpellier | ATP 250 | 2023-02-06 – 2023-02-12 | HOTOVO |
| `buenos_aires` | [Buenos Aires](REAL_TENNIS_TOURNAMENT_REGISTER.md#buenos-aires-2023) | Buenos Aires | ATP 250 | 2023-02-13 – 2023-02-19 | HOTOVO |
| `delray_beach` | [Delray Beach](REAL_TENNIS_TOURNAMENT_REGISTER.md#delray-beach-2023) | Delray Beach | ATP 250 | 2023-02-13 – 2023-02-19 | HOTOVO |
| `rotterdam` | [Rotterdam](REAL_TENNIS_TOURNAMENT_REGISTER.md#rotterdam-2023) | Rotterdam | ATP 500 | 2023-02-13 – 2023-02-19 | HOTOVO |
| `doha` | [Doha](REAL_TENNIS_TOURNAMENT_REGISTER.md#doha-2023) | Doha | ATP 250 | 2023-02-20 – 2023-02-25 | HOTOVO |
| `lyon` | [Marseille](REAL_TENNIS_TOURNAMENT_REGISTER.md#marseille-2023) | Marseille | ATP 250 | 2023-02-20 – 2023-02-26 | HOTOVO |
| `rio` | [Rio de Janeiro](REAL_TENNIS_TOURNAMENT_REGISTER.md#rio-de-janeiro-2023) | Rio de Janeiro | ATP 500 | 2023-02-20 – 2023-02-26 | HOTOVO |
| `acapulco` | [Acapulco](REAL_TENNIS_TOURNAMENT_REGISTER.md#acapulco-2023) | Acapulco | ATP 500 | 2023-02-27 – 2023-03-04 | HOTOVO |
| `dubai` | [Dubai](REAL_TENNIS_TOURNAMENT_REGISTER.md#dubai-2023) | Dubai | ATP 500 | 2023-02-27 – 2023-03-04 | HOTOVO |
| `santiago` | [Santiago](REAL_TENNIS_TOURNAMENT_REGISTER.md#santiago-2023) | Santiago | ATP 250 | 2023-02-27 – 2023-03-05 | HOTOVO |
| `indian_wells` | [Indian Wells](REAL_TENNIS_TOURNAMENT_REGISTER.md#indian-wells-2023) | Indian Wells | Masters 1000 | 2023-03-08 – 2023-03-19 | HOTOVO |
| `miami` | [Miami](REAL_TENNIS_TOURNAMENT_REGISTER.md#miami-2023) | Miami | Masters 1000 | 2023-03-22 – 2023-04-02 | HOTOVO |
| `estoril` | [Estoril](REAL_TENNIS_TOURNAMENT_REGISTER.md#estoril-2023) | Estoril | ATP 250 | 2023-04-03 – 2023-04-09 | HOTOVO |
| `houston` | [Houston](REAL_TENNIS_TOURNAMENT_REGISTER.md#houston-2023) | Houston | ATP 250 | 2023-04-03 – 2023-04-09 | HOTOVO |
| `marrakech` | [Marrakech](REAL_TENNIS_TOURNAMENT_REGISTER.md#marrakech-2023) | Marrakech | ATP 250 | 2023-04-03 – 2023-04-09 | HOTOVO |
| `monte_carlo` | [Monte-Carlo](REAL_TENNIS_TOURNAMENT_REGISTER.md#monte-carlo-2023) | Roquebrune-Cap-Martin | Masters 1000 | 2023-04-09 – 2023-04-16 | HOTOVO |
| `banja_luka` | [Banja Luka](REAL_TENNIS_TOURNAMENT_REGISTER.md#banja-luka-2023) | Banja Luka | ATP 250 | 2023-04-17 – 2023-04-23 | HOTOVO |
| `barcelona` | [Barcelona](REAL_TENNIS_TOURNAMENT_REGISTER.md#barcelona-2023) | Barcelona | ATP 500 | 2023-04-17 – 2023-04-23 | HOTOVO |
| `munich` | [Munich](REAL_TENNIS_TOURNAMENT_REGISTER.md#munich-2023) | Munich | ATP 250 | 2023-04-17 – 2023-04-23 | HOTOVO |
| `madrid` | [Madrid](REAL_TENNIS_TOURNAMENT_REGISTER.md#madrid-2023) | Madrid | Masters 1000 | 2023-04-26 – 2023-05-07 | HOTOVO |
| `rome` | [Rome](REAL_TENNIS_TOURNAMENT_REGISTER.md#rome-2023) | Rome | Masters 1000 | 2023-05-10 – 2023-05-21 | HOTOVO |
| `geneva` | [Geneva](REAL_TENNIS_TOURNAMENT_REGISTER.md#geneva-2023) | Geneva | ATP 250 | 2023-05-21 – 2023-05-27 | HOTOVO |
| `lyon_old` | [Lyon](REAL_TENNIS_TOURNAMENT_REGISTER.md#lyon-2023) | Lyon | ATP 250 | 2023-05-21 – 2023-05-27 | HOTOVO |
| `s_hertogenbosch` | ['s-Hertogenbosch](REAL_TENNIS_TOURNAMENT_REGISTER.md#s-hertogenbosch-2023) | Rosmalen ('s-Hertogenbosch) | ATP 250 | 2023-06-12 – 2023-06-18 | HOTOVO |
| `stuttgart` | [Stuttgart](REAL_TENNIS_TOURNAMENT_REGISTER.md#stuttgart-2023) | Stuttgart | ATP 250 | 2023-06-12 – 2023-06-18 | ROZPRACOVÁNO |
| `halle` | [Halle](REAL_TENNIS_TOURNAMENT_REGISTER.md#halle-2023) | Halle (Westfalen) | ATP 500 | 2023-06-19 – 2023-06-25 | HOTOVO |
| `queens_club` | [Queen's Club](REAL_TENNIS_TOURNAMENT_REGISTER.md#queens-club-2023) | London | ATP 500 | 2023-06-19 – 2023-06-25 | HOTOVO |
| `mallorca` | [Mallorca](REAL_TENNIS_TOURNAMENT_REGISTER.md#mallorca-2023) | Calvià (Santa Ponça) | ATP 250 | 2023-06-24 – 2023-07-01 | HOTOVO |
| `eastbourne` | [Eastbourne](REAL_TENNIS_TOURNAMENT_REGISTER.md#eastbourne-2023) | Eastbourne | ATP 250 | 2023-06-26 – 2023-07-01 | ROZPRACOVÁNO |
| `bastad` | [Båstad](REAL_TENNIS_TOURNAMENT_REGISTER.md#båstad-2023) | Båstad | ATP 250 | 2023-07-17 – 2023-07-23 | HOTOVO |
| `gstaad` | [Gstaad](REAL_TENNIS_TOURNAMENT_REGISTER.md#gstaad-2023) | Gstaad | ATP 250 | 2023-07-17 – 2023-07-23 | HOTOVO |
| `newport` | [Newport](REAL_TENNIS_TOURNAMENT_REGISTER.md#newport-2023) | Newport | ATP 250 | 2023-07-17 – 2023-07-23 | ROZPRACOVÁNO |
| `atlanta` | [Atlanta](REAL_TENNIS_TOURNAMENT_REGISTER.md#atlanta-2023) | Atlanta | ATP 250 | 2023-07-24 – 2023-07-30 | HOTOVO |
| `hamburg` | [Hamburg](REAL_TENNIS_TOURNAMENT_REGISTER.md#hamburg-2023) | Hamburg | ATP 500 | 2023-07-24 – 2023-07-30 | HOTOVO |
| `umag` | [Umag](REAL_TENNIS_TOURNAMENT_REGISTER.md#umag-2023) | Umag | ATP 250 | 2023-07-24 – 2023-07-30 | HOTOVO |
| `kitzbuhel` | [Kitzbühel](REAL_TENNIS_TOURNAMENT_REGISTER.md#kitzbühel-2023) | Kitzbühel | ATP 250 | 2023-07-31 – 2023-08-05 | HOTOVO |
| `los_cabos` | [Los Cabos](REAL_TENNIS_TOURNAMENT_REGISTER.md#los-cabos-2023) | Los Cabos | ATP 250 | 2023-07-31 – 2023-08-05 | HOTOVO |
| `washington` | [Washington](REAL_TENNIS_TOURNAMENT_REGISTER.md#washington-2023) | Washington D.C. | ATP 500 | 2023-07-31 – 2023-08-06 | HOTOVO |
| `canadian_open` | [Toronto](REAL_TENNIS_TOURNAMENT_REGISTER.md#toronto-2023) | Toronto | Masters 1000 | 2023-08-07 – 2023-08-13 | HOTOVO |
| `cincinnati` | [Cincinnati](REAL_TENNIS_TOURNAMENT_REGISTER.md#cincinnati-2023) | Mason | Masters 1000 | 2023-08-13 – 2023-08-20 | HOTOVO |
| `winston_salem` | [Winston-Salem](REAL_TENNIS_TOURNAMENT_REGISTER.md#winston-salem-2023) | Winston-Salem | ATP 250 | 2023-08-20 – 2023-08-26 | HOTOVO |
| `chengdu` | [Chengdu](REAL_TENNIS_TOURNAMENT_REGISTER.md#chengdu-2023) | Chengdu | ATP 250 | 2023-09-20 – 2023-09-26 | HOTOVO |
| `hangzhou` | [Zhuhai](REAL_TENNIS_TOURNAMENT_REGISTER.md#zhuhai-2023) | Zhuhai | ATP 250 | 2023-09-20 – 2023-09-26 | HOTOVO |
| `almaty` | Astana | Astana | ATP 250 | 2023-09-27 – 2023-10-03 | HOTOVO |
| `beijing` | China Open | Beijing | ATP 500 | 2023-09-28 – 2023-10-04 | HOTOVO |
| `shanghai` | Rolex Shanghai Masters | Shanghai | Masters 1000 | 2023-10-04 – 2023-10-15 | HOTOVO |
| `brussels` | European Open | Antwerp | ATP 250 | 2023-10-16 – 2023-10-22 | HOTOVO |
| `stockholm` | BNP Paribas Nordic Open | Stockholm | ATP 250 | 2023-10-16 – 2023-10-22 | HOTOVO |
| `tokyo` | Japan Open | Tokyo | ATP 500 | 2023-10-16 – 2023-10-22 | HOTOVO |
| `basel` | Basel 2023 | Basel | ATP 500 | 2023-10-23 – 2023-10-29 | HOTOVO |
| `vienna` | Vienna 2023 | Vienna | ATP 500 | 2023-10-23 – 2023-10-29 | HOTOVO |
| `paris_masters` | Paris 2023 | Paris | Masters 1000 | 2023-10-30 – 2023-11-05 | HOTOVO |
| `metz` | Metz 2023 | Metz | ATP 250 | 2023-11-05 – 2023-11-11 | HOTOVO |
| `sofia` | Sofia 2023 | Sofia | ATP 250 | 2023-11-06 – 2023-11-11 | HOTOVO |
| `atp_finals` | [ATP Finals](REAL_TENNIS_TOURNAMENT_REGISTER.md#atp-finals-2023) | Turín | ATP Finals | 2023-11-12 – 2023-11-19 | HOTOVO |
| `next_gen_atp_finals` | [Next Gen ATP Finals](REAL_TENNIS_TOURNAMENT_REGISTER.md#next-gen-atp-finals-2023) | Jeddah | Next Gen Finals | 2023-11-28 – 2023-12-02 | HOTOVO |
| `grand_slam_australian_open` | [Australian Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#australian-open-2023) | Melbourne | Grand Slam | — | HOTOVO |
| `grand_slam_roland_garros` | [Roland Garros](REAL_TENNIS_TOURNAMENT_REGISTER.md#roland-garros-2023) | Paris | Grand Slam | — | HOTOVO |
| `grand_slam_us_open` | [US Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#us-open-2023) | New York | Grand Slam | — | HOTOVO |
| `grand_slam_wimbledon` | [Wimbledon](REAL_TENNIS_TOURNAMENT_REGISTER.md#wimbledon-2023) | London (Wimbledon) | Grand Slam | — | ROZPRACOVÁNO |

### 2024

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2024) · 66 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | [Brisbane](REAL_TENNIS_TOURNAMENT_REGISTER.md#brisbane-2024) | — | ATP 250 | 2023-12-31 – 2024-01-07 | HOTOVO |
| `hong_kong` | [Hong Kong](REAL_TENNIS_TOURNAMENT_REGISTER.md#hong-kong-2024) | Hong Kong | ATP 250 | 2024-01-01 – 2024-01-07 | HOTOVO |
| `adelaide` | [Adelaide](REAL_TENNIS_TOURNAMENT_REGISTER.md#adelaide-2024) | — | ATP 250 | 2024-01-08 – 2024-01-13 | HOTOVO |
| `auckland` | [Auckland](REAL_TENNIS_TOURNAMENT_REGISTER.md#auckland-2024) | — | ATP 250 | 2024-01-08 – 2024-01-13 | HOTOVO |
| `montpellier` | [Montpellier](REAL_TENNIS_TOURNAMENT_REGISTER.md#montpellier-2024) | — | ATP 250 | 2024-01-29 – 2024-02-04 | HOTOVO |
| `cordoba` | [Córdoba](REAL_TENNIS_TOURNAMENT_REGISTER.md#córdoba-2024) | — | ATP 250 | 2024-02-05 – 2024-02-11 | HOTOVO |
| `dallas` | [Dallas](REAL_TENNIS_TOURNAMENT_REGISTER.md#dallas-2024) | — | ATP 250 | 2024-02-05 – 2024-02-11 | HOTOVO |
| `lyon` | [Marseille](REAL_TENNIS_TOURNAMENT_REGISTER.md#marseille-2024) | Marseille | ATP 250 | 2024-02-05 – 2024-02-11 | HOTOVO |
| `buenos_aires` | [Buenos Aires](REAL_TENNIS_TOURNAMENT_REGISTER.md#buenos-aires-2024) | — | ATP 250 | 2024-02-12 – 2024-02-18 | HOTOVO |
| `delray_beach` | [Delray Beach](REAL_TENNIS_TOURNAMENT_REGISTER.md#delray-beach-2024) | — | ATP 250 | 2024-02-12 – 2024-02-18 | HOTOVO |
| `rotterdam` | [Rotterdam](REAL_TENNIS_TOURNAMENT_REGISTER.md#rotterdam-2024) | — | ATP 500 | 2024-02-12 – 2024-02-18 | HOTOVO |
| `doha` | [Doha](REAL_TENNIS_TOURNAMENT_REGISTER.md#doha-2024) | — | ATP 250 | 2024-02-19 – 2024-02-24 | HOTOVO |
| `los_cabos` | [Los Cabos](REAL_TENNIS_TOURNAMENT_REGISTER.md#los-cabos-2024) | — | ATP 250 | 2024-02-19 – 2024-02-24 | HOTOVO |
| `rio` | [Rio de Janeiro](REAL_TENNIS_TOURNAMENT_REGISTER.md#rio-de-janeiro-2024) | — | ATP 500 | 2024-02-19 – 2024-02-25 | HOTOVO |
| `acapulco` | [Acapulco](REAL_TENNIS_TOURNAMENT_REGISTER.md#acapulco-2024) | — | ATP 500 | 2024-02-26 – 2024-03-02 | HOTOVO |
| `dubai` | [Dubai](REAL_TENNIS_TOURNAMENT_REGISTER.md#dubai-2024) | — | ATP 500 | 2024-02-26 – 2024-03-02 | HOTOVO |
| `santiago` | [Santiago](REAL_TENNIS_TOURNAMENT_REGISTER.md#santiago-2024) | — | ATP 250 | 2024-02-26 – 2024-03-03 | HOTOVO |
| `indian_wells` | [Indian Wells](REAL_TENNIS_TOURNAMENT_REGISTER.md#indian-wells-2024) | — | Masters 1000 | 2024-03-06 – 2024-03-17 | HOTOVO |
| `miami` | [Miami](REAL_TENNIS_TOURNAMENT_REGISTER.md#miami-2024) | — | Masters 1000 | 2024-03-20 – 2024-03-31 | HOTOVO |
| `estoril` | [Estoril](REAL_TENNIS_TOURNAMENT_REGISTER.md#estoril-2024) | — | ATP 250 | 2024-04-01 – 2024-04-07 | HOTOVO |
| `houston` | [Houston](REAL_TENNIS_TOURNAMENT_REGISTER.md#houston-2024) | — | ATP 250 | 2024-04-01 – 2024-04-07 | HOTOVO |
| `marrakech` | [Marrakech](REAL_TENNIS_TOURNAMENT_REGISTER.md#marrakech-2024) | — | ATP 250 | 2024-04-01 – 2024-04-07 | HOTOVO |
| `monte_carlo` | [Monte-Carlo](REAL_TENNIS_TOURNAMENT_REGISTER.md#monte-carlo-2024) | — | Masters 1000 | 2024-04-07 – 2024-04-14 | HOTOVO |
| `barcelona` | [Barcelona](REAL_TENNIS_TOURNAMENT_REGISTER.md#barcelona-2024) | — | ATP 500 | 2024-04-15 – 2024-04-21 | HOTOVO |
| `bucharest` | [Bucharest](REAL_TENNIS_TOURNAMENT_REGISTER.md#bucharest-2024) | — | ATP 250 | 2024-04-15 – 2024-04-21 | HOTOVO |
| `munich` | [Munich](REAL_TENNIS_TOURNAMENT_REGISTER.md#munich-2024) | — | ATP 250 | 2024-04-15 – 2024-04-21 | HOTOVO |
| `madrid` | [Madrid](REAL_TENNIS_TOURNAMENT_REGISTER.md#madrid-2024) | — | Masters 1000 | 2024-04-24 – 2024-05-05 | HOTOVO |
| `rome` | [Rome](REAL_TENNIS_TOURNAMENT_REGISTER.md#rome-2024) | — | Masters 1000 | 2024-05-08 – 2024-05-19 | HOTOVO |
| `geneva` | [Geneva](REAL_TENNIS_TOURNAMENT_REGISTER.md#geneva-2024) | — | ATP 250 | 2024-05-19 – 2024-05-25 | HOTOVO |
| `lyon_old` | [Lyon](REAL_TENNIS_TOURNAMENT_REGISTER.md#lyon-2024) | — | ATP 250 | 2024-05-19 – 2024-05-25 | HOTOVO |
| `s_hertogenbosch` | ['s-Hertogenbosch](REAL_TENNIS_TOURNAMENT_REGISTER.md#s-hertogenbosch-2024) | — | ATP 250 | 2024-06-10 – 2024-06-16 | HOTOVO |
| `stuttgart` | [Stuttgart](REAL_TENNIS_TOURNAMENT_REGISTER.md#stuttgart-2024) | — | ATP 250 | 2024-06-10 – 2024-06-16 | HOTOVO |
| `halle` | [Halle](REAL_TENNIS_TOURNAMENT_REGISTER.md#halle-2024) | — | ATP 500 | 2024-06-17 – 2024-06-23 | HOTOVO |
| `queens_club` | [Queen's](REAL_TENNIS_TOURNAMENT_REGISTER.md#queens-2024) | — | ATP 500 | 2024-06-17 – 2024-06-23 | HOTOVO |
| `mallorca` | [Mallorca](REAL_TENNIS_TOURNAMENT_REGISTER.md#mallorca-2024) | — | ATP 250 | 2024-06-23 – 2024-06-29 | HOTOVO |
| `eastbourne` | [Eastbourne](REAL_TENNIS_TOURNAMENT_REGISTER.md#eastbourne-2024) | — | ATP 250 | 2024-06-24 – 2024-06-29 | HOTOVO |
| `bastad` | [Båstad](REAL_TENNIS_TOURNAMENT_REGISTER.md#båstad-2024) | — | ATP 250 | 2024-07-15 – 2024-07-21 | HOTOVO |
| `gstaad` | [Gstaad](REAL_TENNIS_TOURNAMENT_REGISTER.md#gstaad-2024) | — | ATP 250 | 2024-07-15 – 2024-07-21 | HOTOVO |
| `hamburg` | [Hamburg](REAL_TENNIS_TOURNAMENT_REGISTER.md#hamburg-2024) | — | ATP 500 | 2024-07-15 – 2024-07-21 | HOTOVO |
| `newport` | [Newport](REAL_TENNIS_TOURNAMENT_REGISTER.md#newport-2024) | — | ATP 250 | 2024-07-15 – 2024-07-21 | HOTOVO |
| `umag` | [Umag](REAL_TENNIS_TOURNAMENT_REGISTER.md#umag-2024) | — | ATP 250 | 2024-07-21 – 2024-07-27 | HOTOVO |
| `atlanta` | [Atlanta](REAL_TENNIS_TOURNAMENT_REGISTER.md#atlanta-2024) | — | ATP 250 | 2024-07-22 – 2024-07-28 | HOTOVO |
| `kitzbuhel` | [Kitzbühel](REAL_TENNIS_TOURNAMENT_REGISTER.md#kitzbühel-2024) | — | ATP 250 | 2024-07-22 – 2024-07-27 | HOTOVO |
| `washington` | [Washington](REAL_TENNIS_TOURNAMENT_REGISTER.md#washington-2024) | — | ATP 500 | 2024-07-29 – 2024-08-04 | HOTOVO |
| `canadian_open` | [Montreal](REAL_TENNIS_TOURNAMENT_REGISTER.md#montreal-2024) | Montreal | Masters 1000 | 2024-08-06 – 2024-08-12 | HOTOVO |
| `cincinnati` | [Cincinnati](REAL_TENNIS_TOURNAMENT_REGISTER.md#cincinnati-2024) | — | Masters 1000 | 2024-08-12 – 2024-08-19 | HOTOVO |
| `winston_salem` | [Winston-Salem](REAL_TENNIS_TOURNAMENT_REGISTER.md#winston-salem-2024) | — | ATP 250 | 2024-08-18 – 2024-08-24 | HOTOVO |
| `chengdu` | [Chengdu](REAL_TENNIS_TOURNAMENT_REGISTER.md#chengdu-2024) | — | ATP 250 | 2024-09-18 – 2024-09-24 | HOTOVO |
| `hangzhou` | [Hangzhou](REAL_TENNIS_TOURNAMENT_REGISTER.md#hangzhou-2024) | Hangzhou | ATP 250 | 2024-09-18 – 2024-09-24 | HOTOVO |
| `tokyo` | [Tokyo](REAL_TENNIS_TOURNAMENT_REGISTER.md#tokyo-2024) | — | ATP 500 | 2024-09-25 – 2024-10-01 | HOTOVO |
| `beijing` | [Beijing](REAL_TENNIS_TOURNAMENT_REGISTER.md#beijing-2024) | — | ATP 500 | 2024-09-26 – 2024-10-02 | HOTOVO |
| `shanghai` | [Shanghai](REAL_TENNIS_TOURNAMENT_REGISTER.md#shanghai-2024) | — | Masters 1000 | 2024-10-02 – 2024-10-13 | ROZPRACOVÁNO |
| `almaty` | [Almaty](REAL_TENNIS_TOURNAMENT_REGISTER.md#almaty-2024) | Almaty | ATP 250 | 2024-10-14 – 2024-10-20 | HOTOVO |
| `brussels` | [Antwerp](REAL_TENNIS_TOURNAMENT_REGISTER.md#antwerp-2024) | Antwerp | ATP 250 | 2024-10-14 – 2024-10-20 | HOTOVO |
| `stockholm` | [Stockholm](REAL_TENNIS_TOURNAMENT_REGISTER.md#stockholm-2024) | — | ATP 250 | 2024-10-14 – 2024-10-20 | HOTOVO |
| `basel` | [Basel](REAL_TENNIS_TOURNAMENT_REGISTER.md#basel-2024) | — | ATP 500 | 2024-10-21 – 2024-10-27 | HOTOVO |
| `vienna` | [Vienna](REAL_TENNIS_TOURNAMENT_REGISTER.md#vienna-2024) | — | ATP 500 | 2024-10-21 – 2024-10-27 | HOTOVO |
| `paris_masters` | [Paris](REAL_TENNIS_TOURNAMENT_REGISTER.md#paris-2024) | — | Masters 1000 | 2024-10-28 – 2024-11-03 | HOTOVO |
| `belgrade` | [Belgrade](REAL_TENNIS_TOURNAMENT_REGISTER.md#belgrade-2024) | Belgrade | ATP 250 | 2024-11-03 – 2024-11-09 | HOTOVO |
| `metz` | [Metz](REAL_TENNIS_TOURNAMENT_REGISTER.md#metz-2024) | — | ATP 250 | 2024-11-03 – 2024-11-09 | HOTOVO |
| `atp_finals` | [ATP Finals](REAL_TENNIS_TOURNAMENT_REGISTER.md#atp-finals-2024) | — | ATP Finals | 2024-11-10 – 2024-11-17 | HOTOVO |
| `next_gen_atp_finals` | [Next Gen ATP Finals](REAL_TENNIS_TOURNAMENT_REGISTER.md#next-gen-atp-finals-2024) | — | Next Gen Finals | 2024-12-18 – 2024-12-22 | HOTOVO |
| `grand_slam_australian_open` | [Australian Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#australian-open-2024) | Melbourne | Grand Slam | — | HOTOVO |
| `grand_slam_roland_garros` | [Roland Garros](REAL_TENNIS_TOURNAMENT_REGISTER.md#roland-garros-2024) | Paris | Grand Slam | — | HOTOVO |
| `grand_slam_us_open` | [US Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#us-open-2024) | New York | Grand Slam | — | HOTOVO |
| `grand_slam_wimbledon` | [Wimbledon](REAL_TENNIS_TOURNAMENT_REGISTER.md#wimbledon-2024) | London (Wimbledon) | Grand Slam | — | HOTOVO |

### 2025

[ATP roční archiv](https://www.atptour.com/en/scores/results-archive?year=2025) · 61 edic k rešerši; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | [Brisbane](REAL_TENNIS_TOURNAMENT_REGISTER.md#brisbane-2025) | — | ATP 250 | 2024-12-29 – 2025-01-05 | HOTOVO |
| `hong_kong` | [Hong Kong](REAL_TENNIS_TOURNAMENT_REGISTER.md#hong-kong-2025) | — | ATP 250 | 2024-12-30 – 2025-01-05 | HOTOVO |
| `adelaide` | [Adelaide](REAL_TENNIS_TOURNAMENT_REGISTER.md#adelaide-2025) | — | ATP 250 | 2025-01-06 – 2025-01-11 | HOTOVO |
| `auckland` | [Auckland](REAL_TENNIS_TOURNAMENT_REGISTER.md#auckland-2025) | — | ATP 250 | 2025-01-06 – 2025-01-11 | HOTOVO |
| `montpellier` | [Montpellier](REAL_TENNIS_TOURNAMENT_REGISTER.md#montpellier-2025) | — | ATP 250 | 2025-01-27 – 2025-02-02 | ROZPRACOVÁNO |
| `dallas` | [Dallas](REAL_TENNIS_TOURNAMENT_REGISTER.md#dallas-2025) | — | ATP 500 | 2025-02-03 – 2025-02-09 | HOTOVO |
| `rotterdam` | [Rotterdam](REAL_TENNIS_TOURNAMENT_REGISTER.md#rotterdam-2025) | — | ATP 500 | 2025-02-03 – 2025-02-09 | HOTOVO |
| `buenos_aires` | [Buenos Aires](REAL_TENNIS_TOURNAMENT_REGISTER.md#buenos-aires-2025) | — | ATP 250 | 2025-02-10 – 2025-02-16 | HOTOVO |
| `delray_beach` | [Delray Beach](REAL_TENNIS_TOURNAMENT_REGISTER.md#delray-beach-2025) | — | ATP 250 | 2025-02-10 – 2025-02-16 | HOTOVO |
| `lyon` | [Marseille](REAL_TENNIS_TOURNAMENT_REGISTER.md#marseille-2025) | Marseille | ATP 250 | 2025-02-10 – 2025-02-16 | HOTOVO |
| `doha` | [Doha](REAL_TENNIS_TOURNAMENT_REGISTER.md#doha-2025) | — | ATP 500 | 2025-02-17 – 2025-02-22 | HOTOVO |
| `rio` | [Rio de Janeiro](REAL_TENNIS_TOURNAMENT_REGISTER.md#rio-de-janeiro-2025) | — | ATP 500 | 2025-02-17 – 2025-02-23 | HOTOVO |
| `acapulco` | [Acapulco](REAL_TENNIS_TOURNAMENT_REGISTER.md#acapulco-2025) | — | ATP 500 | 2025-02-24 – 2025-03-01 | HOTOVO |
| `dubai` | [Dubai](REAL_TENNIS_TOURNAMENT_REGISTER.md#dubai-2025) | — | ATP 500 | 2025-02-24 – 2025-03-01 | HOTOVO |
| `santiago` | [Santiago](REAL_TENNIS_TOURNAMENT_REGISTER.md#santiago-2025) | — | ATP 250 | 2025-02-24 – 2025-03-02 | HOTOVO |
| `indian_wells` | [Indian Wells](REAL_TENNIS_TOURNAMENT_REGISTER.md#indian-wells-2025) | — | Masters 1000 | 2025-03-05 – 2025-03-16 | HOTOVO |
| `miami` | [Miami](REAL_TENNIS_TOURNAMENT_REGISTER.md#miami-2025) | — | Masters 1000 | 2025-03-19 – 2025-03-30 | HOTOVO |
| `bucharest` | [Bucharest](REAL_TENNIS_TOURNAMENT_REGISTER.md#bucharest-2025) | — | ATP 250 | 2025-03-31 – 2025-04-06 | HOTOVO |
| `houston` | [Houston](REAL_TENNIS_TOURNAMENT_REGISTER.md#houston-2025) | — | ATP 250 | 2025-03-31 – 2025-04-06 | HOTOVO |
| `marrakech` | [Marrakech](REAL_TENNIS_TOURNAMENT_REGISTER.md#marrakech-2025) | — | ATP 250 | 2025-03-31 – 2025-04-06 | HOTOVO |
| `monte_carlo` | [Monte-Carlo](REAL_TENNIS_TOURNAMENT_REGISTER.md#monte-carlo-2025) | — | Masters 1000 | 2025-04-06 – 2025-04-13 | HOTOVO |
| `barcelona` | [Barcelona](REAL_TENNIS_TOURNAMENT_REGISTER.md#barcelona-2025) | — | ATP 500 | 2025-04-14 – 2025-04-20 | HOTOVO |
| `munich` | [Munich](REAL_TENNIS_TOURNAMENT_REGISTER.md#munich-2025) | — | ATP 500 | 2025-04-14 – 2025-04-20 | HOTOVO |
| `madrid` | [Madrid](REAL_TENNIS_TOURNAMENT_REGISTER.md#madrid-2025) | Madrid | Masters 1000 | 2025-04-23 – 2025-05-04 | HOTOVO |
| `rome` | [Rome](REAL_TENNIS_TOURNAMENT_REGISTER.md#rome-2025) | Rome | Masters 1000 | 2025-05-07 – 2025-05-18 | HOTOVO |
| `geneva` | [Geneva](REAL_TENNIS_TOURNAMENT_REGISTER.md#geneva-2025) | Geneva | ATP 250 | 2025-05-18 – 2025-05-24 | HOTOVO |
| `hamburg` | [Hamburg](REAL_TENNIS_TOURNAMENT_REGISTER.md#hamburg-2025) | Hamburg | ATP 500 | 2025-05-18 – 2025-05-24 | HOTOVO |
| `s_hertogenbosch` | ['s-Hertogenbosch](REAL_TENNIS_TOURNAMENT_REGISTER.md#s-hertogenbosch-2025) | Rosmalen | ATP 250 | 2025-06-09 – 2025-06-15 | HOTOVO |
| `stuttgart` | [Stuttgart](REAL_TENNIS_TOURNAMENT_REGISTER.md#stuttgart-2025) | Stuttgart | ATP 250 | 2025-06-09 – 2025-06-15 | HOTOVO |
| `halle` | [Halle](REAL_TENNIS_TOURNAMENT_REGISTER.md#halle-2025) | Halle | ATP 500 | 2025-06-16 – 2025-06-22 | HOTOVO |
| `queens_club` | [Queen's](REAL_TENNIS_TOURNAMENT_REGISTER.md#queens-2025) | London | ATP 500 | 2025-06-16 – 2025-06-22 | HOTOVO |
| `mallorca` | [Mallorca](REAL_TENNIS_TOURNAMENT_REGISTER.md#mallorca-2025) | Santa Ponça | ATP 250 | 2025-06-22 – 2025-06-28 | HOTOVO |
| `eastbourne` | [Eastbourne](REAL_TENNIS_TOURNAMENT_REGISTER.md#eastbourne-2025) | Eastbourne | ATP 250 | 2025-06-23 – 2025-06-28 | HOTOVO |
| `bastad` | [Båstad](REAL_TENNIS_TOURNAMENT_REGISTER.md#båstad-2025) | Båstad | ATP 250 | 2025-07-14 – 2025-07-20 | HOTOVO |
| `gstaad` | [Gstaad](REAL_TENNIS_TOURNAMENT_REGISTER.md#gstaad-2025) | Gstaad | ATP 250 | 2025-07-14 – 2025-07-20 | HOTOVO |
| `los_cabos` | [Los Cabos](REAL_TENNIS_TOURNAMENT_REGISTER.md#los-cabos-2025) | Los Cabos | ATP 250 | 2025-07-14 – 2025-07-19 | HOTOVO |
| `umag` | [Umag](REAL_TENNIS_TOURNAMENT_REGISTER.md#umag-2025) | Umag | ATP 250 | 2025-07-20 – 2025-07-26 | HOTOVO |
| `kitzbuhel` | [Kitzbühel](REAL_TENNIS_TOURNAMENT_REGISTER.md#kitzbühel-2025) | Kitzbühel | ATP 250 | 2025-07-21 – 2025-07-26 | HOTOVO |
| `washington` | [Washington](REAL_TENNIS_TOURNAMENT_REGISTER.md#washington-2025) | Washington D.C. | ATP 500 | 2025-07-21 – 2025-07-27 | HOTOVO |
| `canadian_open` | [Toronto](REAL_TENNIS_TOURNAMENT_REGISTER.md#toronto-2025) | Toronto | Masters 1000 | 2025-07-27 – 2025-08-07 | HOTOVO |
| `cincinnati` | [Cincinnati](REAL_TENNIS_TOURNAMENT_REGISTER.md#cincinnati-2025) | Mason | Masters 1000 | 2025-08-07 – 2025-08-18 | HOTOVO |
| `winston_salem` | [Winston-Salem](REAL_TENNIS_TOURNAMENT_REGISTER.md#winston-salem-2025) | Winston-Salem | ATP 250 | 2025-08-17 – 2025-08-23 | HOTOVO |
| `chengdu` | [Chengdu](REAL_TENNIS_TOURNAMENT_REGISTER.md#chengdu-2025) | Chengdu | ATP 250 | 2025-09-17 – 2025-09-23 | HOTOVO |
| `hangzhou` | [Hangzhou](REAL_TENNIS_TOURNAMENT_REGISTER.md#hangzhou-2025) | Hangzhou | ATP 250 | 2025-09-17 – 2025-09-23 | HOTOVO |
| `tokyo` | [Tokyo](REAL_TENNIS_TOURNAMENT_REGISTER.md#tokyo-2025) | Tokyo | ATP 500 | 2025-09-24 – 2025-09-30 | HOTOVO |
| `beijing` | [Beijing](REAL_TENNIS_TOURNAMENT_REGISTER.md#beijing-2025) | Beijing | ATP 500 | 2025-09-25 – 2025-10-01 | HOTOVO |
| `shanghai` | [Shanghai](REAL_TENNIS_TOURNAMENT_REGISTER.md#shanghai-2025) | Shanghai | Masters 1000 | 2025-10-01 – 2025-10-12 | HOTOVO |
| `almaty` | [Almaty](REAL_TENNIS_TOURNAMENT_REGISTER.md#almaty-2025) | Almaty | ATP 250 | 2025-10-13 – 2025-10-19 | HOTOVO |
| `brussels` | [Brussels](REAL_TENNIS_TOURNAMENT_REGISTER.md#brussels-2025) | Brussels | ATP 250 | 2025-10-13 – 2025-10-19 | HOTOVO |
| `stockholm` | [Stockholm](REAL_TENNIS_TOURNAMENT_REGISTER.md#stockholm-2025) | Stockholm | ATP 250 | 2025-10-13 – 2025-10-19 | HOTOVO |
| `basel` | [Basel](REAL_TENNIS_TOURNAMENT_REGISTER.md#basel-2025) | Basel (Münchenstein) | ATP 500 | 2025-10-20 – 2025-10-26 | HOTOVO |
| `vienna` | [Vienna](REAL_TENNIS_TOURNAMENT_REGISTER.md#vienna-2025) | Vienna | ATP 500 | 2025-10-20 – 2025-10-26 | HOTOVO |
| `paris_masters` | [Paris](REAL_TENNIS_TOURNAMENT_REGISTER.md#paris-2025) | Paris (Nanterre) | Masters 1000 | 2025-10-27 – 2025-11-02 | HOTOVO |
| `belgrade` | [Athens](REAL_TENNIS_TOURNAMENT_REGISTER.md#athens-2025) | Athens | ATP 250 | 2025-11-02 – 2025-11-08 | HOTOVO |
| `metz` | [Metz](REAL_TENNIS_TOURNAMENT_REGISTER.md#metz-2025) | Metz | ATP 250 | 2025-11-02 – 2025-11-08 | HOTOVO |
| `atp_finals` | [ATP Finals](REAL_TENNIS_TOURNAMENT_REGISTER.md#atp-finals-2025) | Turin | ATP Finals | 2025-11-09 – 2025-11-16 | HOTOVO |
| `next_gen_atp_finals` | [Next Gen ATP Finals](REAL_TENNIS_TOURNAMENT_REGISTER.md#next-gen-atp-finals-2025) | Jeddah | Next Gen Finals | 2025-12-17 – 2025-12-21 | HOTOVO |
| `grand_slam_australian_open` | [Australian Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#australian-open-2025) | Melbourne | Grand Slam | — | HOTOVO |
| `grand_slam_roland_garros` | [Roland Garros](REAL_TENNIS_TOURNAMENT_REGISTER.md#roland-garros-2025) | Paris | Grand Slam | — | HOTOVO |
| `grand_slam_us_open` | [US Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#us-open-2025) | New York | Grand Slam | — | HOTOVO |
| `grand_slam_wimbledon` | [Wimbledon](REAL_TENNIS_TOURNAMENT_REGISTER.md#wimbledon-2025) | London (Wimbledon) | Grand Slam | — | HOTOVO |

### 2026 — předběžná sezona

[ATP roční archiv](https://www.atptour.com/en/news/what-is-the-2026-atp-tour-calendar/) · 59 historických edic k rešerši + 1 budoucí; 0 známých nekonaných.

| Stabilní ID série | Označení | Doložené město | Kategorie | ATP okno | Stav v PR #1919 |
|---|---|---|---|---|---|
| `brisbane` | [Brisbane](REAL_TENNIS_TOURNAMENT_REGISTER.md#brisbane-2026) | Brisbane | ATP 250 | [2026-01-04 – 2026-01-11](https://www.atptour.com/en/scores/results-archive?year=2026) | ROZPRACOVÁNO |
| `hong_kong` | [Hong Kong](REAL_TENNIS_TOURNAMENT_REGISTER.md#hong-kong-2026) | Hong Kong | ATP 250 | 2026-01-05 – 2026-01-11 | ROZPRACOVÁNO |
| `adelaide` | [Adelaide](REAL_TENNIS_TOURNAMENT_REGISTER.md#adelaide-2026) | Adelaide | ATP 250 | 2026-01-12 – 2026-01-17 | ROZPRACOVÁNO |
| `auckland` | [Auckland](REAL_TENNIS_TOURNAMENT_REGISTER.md#auckland-2026) | Auckland | ATP 250 | 2026-01-12 – 2026-01-17 | ROZPRACOVÁNO |
| `montpellier` | [Montpellier](REAL_TENNIS_TOURNAMENT_REGISTER.md#montpellier-2026) | Montpellier | ATP 250 | 2026-02-02 – 2026-02-08 | ROZPRACOVÁNO |
| `buenos_aires` | [Buenos Aires](REAL_TENNIS_TOURNAMENT_REGISTER.md#buenos-aires-2026) | Buenos Aires | ATP 250 | 2026-02-09 – 2026-02-15 | HOTOVO |
| `dallas` | [Dallas](REAL_TENNIS_TOURNAMENT_REGISTER.md#dallas-2026) | Dallas | ATP 500 | 2026-02-09 – 2026-02-15 | HOTOVO |
| `rotterdam` | [Rotterdam](REAL_TENNIS_TOURNAMENT_REGISTER.md#rotterdam-2026) | Rotterdam | ATP 500 | 2026-02-09 – 2026-02-15 | HOTOVO |
| `delray_beach` | [Delray Beach](REAL_TENNIS_TOURNAMENT_REGISTER.md#delray-beach-2026) | Delray Beach | ATP 250 | 2026-02-16 – 2026-02-22 | HOTOVO |
| `doha` | [Doha](REAL_TENNIS_TOURNAMENT_REGISTER.md#doha-2026) | Doha | ATP 500 | [2026-02-16 – 2026-02-21](https://www.atptour.com/en/scores/results-archive?year=2026) | HOTOVO |
| `rio` | [Rio de Janeiro](REAL_TENNIS_TOURNAMENT_REGISTER.md#rio-de-janeiro-2026) | Rio de Janeiro | ATP 500 | 2026-02-16 – 2026-02-22 | HOTOVO |
| `acapulco` | [Acapulco](REAL_TENNIS_TOURNAMENT_REGISTER.md#acapulco-2026) | Acapulco | ATP 500 | 2026-02-23 – 2026-02-28 | HOTOVO |
| `dubai` | [Dubai](REAL_TENNIS_TOURNAMENT_REGISTER.md#dubai-2026) | Dubai | ATP 500 | [2026-02-23 – 2026-02-28](https://www.atptour.com/en/scores/results-archive?year=2026) | HOTOVO |
| `santiago` | [Santiago](REAL_TENNIS_TOURNAMENT_REGISTER.md#santiago-2026) | Santiago | ATP 250 | 2026-02-23 – 2026-03-01 | HOTOVO |
| `indian_wells` | [Indian Wells](REAL_TENNIS_TOURNAMENT_REGISTER.md#indian-wells-2026) | Indian Wells | Masters 1000 | 2026-03-04 – 2026-03-15 | HOTOVO |
| `miami` | [Miami](REAL_TENNIS_TOURNAMENT_REGISTER.md#miami-2026) | Miami | Masters 1000 | 2026-03-18 – 2026-03-29 | HOTOVO |
| `bucharest` | [Bucharest](REAL_TENNIS_TOURNAMENT_REGISTER.md#bucharest-2026) | Bucharest | ATP 250 | 2026-03-30 – 2026-04-05 | HOTOVO |
| `houston` | [Houston](REAL_TENNIS_TOURNAMENT_REGISTER.md#houston-2026) | Houston | ATP 250 | 2026-03-30 – 2026-04-05 | HOTOVO |
| `marrakech` | [Marrakech](REAL_TENNIS_TOURNAMENT_REGISTER.md#marrakech-2026) | Marrakech | ATP 250 | 2026-03-30 – 2026-04-05 | HOTOVO |
| `monte_carlo` | [Monte-Carlo](REAL_TENNIS_TOURNAMENT_REGISTER.md#monte-carlo-2026) | Monte-Carlo | Masters 1000 | 2026-04-05 – 2026-04-12 | HOTOVO |
| `barcelona` | [Barcelona](REAL_TENNIS_TOURNAMENT_REGISTER.md#barcelona-2026) | Barcelona | ATP 500 | 2026-04-13 – 2026-04-19 | HOTOVO |
| `munich` | [Munich](REAL_TENNIS_TOURNAMENT_REGISTER.md#munich-2026) | Munich | ATP 500 | 2026-04-13 – 2026-04-19 | HOTOVO |
| `madrid` | [Madrid](REAL_TENNIS_TOURNAMENT_REGISTER.md#madrid-2026) | Madrid | Masters 1000 | 2026-04-22 – 2026-05-03 | HOTOVO |
| `rome` | [Rome](REAL_TENNIS_TOURNAMENT_REGISTER.md#rome-2026) | Rome | Masters 1000 | 2026-05-06 – 2026-05-17 | HOTOVO |
| `geneva` | [Geneva](REAL_TENNIS_TOURNAMENT_REGISTER.md#geneva-2026) | Geneva | ATP 250 | 2026-05-17 – 2026-05-23 | HOTOVO |
| `hamburg` | [Hamburg](REAL_TENNIS_TOURNAMENT_REGISTER.md#hamburg-2026) | Hamburg | ATP 500 | 2026-05-17 – 2026-05-23 | HOTOVO |
| `s_hertogenbosch` | ['s-Hertogenbosch](REAL_TENNIS_TOURNAMENT_REGISTER.md#s-hertogenbosch-2026) | ’s-Hertogenbosch | ATP 250 | 2026-06-08 – 2026-06-14 | HOTOVO |
| `stuttgart` | [Stuttgart](REAL_TENNIS_TOURNAMENT_REGISTER.md#stuttgart-2026) | Stuttgart | ATP 250 | 2026-06-08 – 2026-06-14 | HOTOVO |
| `halle` | [Halle](REAL_TENNIS_TOURNAMENT_REGISTER.md#halle-2026) | Halle | ATP 500 | 2026-06-15 – 2026-06-21 | HOTOVO |
| `queens_club` | [London](REAL_TENNIS_TOURNAMENT_REGISTER.md#queens-club-2026) | London | ATP 500 | 2026-06-15 – 2026-06-21 | HOTOVO |
| `mallorca` | [Mallorca](REAL_TENNIS_TOURNAMENT_REGISTER.md#mallorca-2026) | Mallorca | ATP 250 | 2026-06-21 – 2026-06-27 | HOTOVO |
| `eastbourne` | [Eastbourne](REAL_TENNIS_TOURNAMENT_REGISTER.md#eastbourne-2026) | Eastbourne | ATP 250 | 2026-06-22 – 2026-06-27 | HOTOVO |
| `bastad` | [Båstad](REAL_TENNIS_TOURNAMENT_REGISTER.md#båstad-2026) | Båstad | ATP 250 | 2026-07-13 – 2026-07-19 | HOTOVO |
| `gstaad` | [Gstaad](REAL_TENNIS_TOURNAMENT_REGISTER.md#gstaad-2026) | Gstaad | ATP 250 | 2026-07-13 – 2026-07-19 | HOTOVO |
| `umag` | [Umag](REAL_TENNIS_TOURNAMENT_REGISTER.md#umag-2026) | Umag | ATP 250 | [2026-07-13 – 2026-07-18](https://www.atptour.com/en/scores/results-archive?year=2026) | HOTOVO |
| `estoril` | [Estoril](REAL_TENNIS_TOURNAMENT_REGISTER.md#estoril-2026) | Estoril | ATP 250 | 2026-07-20 – 2026-07-26 | HOTOVO |
| `kitzbuhel` | [Kitzbühel](REAL_TENNIS_TOURNAMENT_REGISTER.md#kitzbühel-2026) | Kitzbühel | ATP 250 | [2026-07-20 – 2026-07-25](https://www.atptour.com/en/scores/results-archive?year=2026) | HOTOVO |
| `los_cabos` | [Los Cabos](REAL_TENNIS_TOURNAMENT_REGISTER.md#los-cabos-2026) | Los Cabos | ATP 250 | [2026-07-27 – 2026-08-01](https://www.atptour.com/en/scores/results-archive?year=2026) | HOTOVO |
| `washington` | [Washington, D.C.](REAL_TENNIS_TOURNAMENT_REGISTER.md#washington-2026) | Washington, D.C. | ATP 500 | 2026-07-27 – 2026-08-02 | ROZPRACOVÁNO |
| `canadian_open` | [Montreal](REAL_TENNIS_TOURNAMENT_REGISTER.md#montreal-2026) | Montreal | Masters 1000 | [2026-08-02 – 2026-08-13](https://www.atptour.com/en/scores/results-archive?year=2026) | ROZPRACOVÁNO |
| `cincinnati` | [Cincinnati](REAL_TENNIS_TOURNAMENT_REGISTER.md#cincinnati-2026) | Cincinnati | Masters 1000 | 2026-08-13 – 2026-08-23 | HOTOVO |
| `winston_salem` | [Winston-Salem](REAL_TENNIS_TOURNAMENT_REGISTER.md#winston-salem-2026) | Winston-Salem | ATP 250 | 2026-08-23 – 2026-08-29 | ROZPRACOVÁNO |
| `chengdu` | [Chengdu](REAL_TENNIS_TOURNAMENT_REGISTER.md#chengdu-2026) | Chengdu | ATP 250 | 2026-09-23 – 2026-09-29 | HOTOVO |
| `hangzhou` | [Hangzhou](REAL_TENNIS_TOURNAMENT_REGISTER.md#hangzhou-2026) | Hangzhou | ATP 250 | 2026-09-23 – 2026-09-29 | HOTOVO |
| `beijing` | [Beijing](REAL_TENNIS_TOURNAMENT_REGISTER.md#beijing-2026) | Beijing | ATP 500 | 2026-09-30 – 2026-10-06 | HOTOVO |
| `tokyo` | [Tokyo](REAL_TENNIS_TOURNAMENT_REGISTER.md#tokyo-2026) | Tokyo | ATP 500 | 2026-09-30 – 2026-10-06 | HOTOVO |
| `shanghai` | [Shanghai](REAL_TENNIS_TOURNAMENT_REGISTER.md#shanghai-2026) | Shanghai | Masters 1000 | 2026-10-07 – 2026-10-18 | HOTOVO |
| `almaty` | [Almaty](REAL_TENNIS_TOURNAMENT_REGISTER.md#almaty-2026) | Almaty | ATP 250 | 2026-10-19 – 2026-10-25 | HOTOVO |
| `brussels` | [Brussels](REAL_TENNIS_TOURNAMENT_REGISTER.md#brussels-2026) | Brussels | ATP 250 | 2026-10-19 – 2026-10-25 | HOTOVO |
| `lyon` | [Lyon](REAL_TENNIS_TOURNAMENT_REGISTER.md#lyon-2026) | Lyon | ATP 250 | 2026-10-19 – 2026-10-25 | ROZPRACOVÁNO |
| `basel` | [Basel](REAL_TENNIS_TOURNAMENT_REGISTER.md#basel-2026) | Basel | ATP 500 | 2026-10-26 – 2026-11-01 | HOTOVO |
| `vienna` | [Vienna](REAL_TENNIS_TOURNAMENT_REGISTER.md#vienna-2026) | Vienna | ATP 500 | 2026-10-26 – 2026-11-01 | HOTOVO |
| `paris_masters` | [Paris](REAL_TENNIS_TOURNAMENT_REGISTER.md#paris-2026) | Paris | Masters 1000 | 2026-11-02 – 2026-11-08 | HOTOVO |
| `stockholm` | [Stockholm](REAL_TENNIS_TOURNAMENT_REGISTER.md#stockholm-2026) | Stockholm | ATP 250 | 2026-11-08 – 2026-11-14 | HOTOVO |
| `atp_finals` | [ATP Finals](REAL_TENNIS_TOURNAMENT_REGISTER.md#atp-finals-2026) | Turin | ATP Finals | 2026-11-15 – 2026-11-22 | ROZPRACOVÁNO |
| `next_gen_atp_finals` | Next Gen ATP Finals | Reggio Calabria | Next Gen Finals | [2026-12-09 – 2026-12-13](https://www.nextgenatpfinals.com/en/news/reggio-calabria-to-host-2026-next-gen-atp-finals) | BUDOUCÍ |
| `grand_slam_australian_open` | [Australian Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#australian-open-2026) | Melbourne | Grand Slam | 2026-01-18 – 2026-02-01 | HOTOVO |
| `grand_slam_roland_garros` | [Roland Garros](REAL_TENNIS_TOURNAMENT_REGISTER.md#roland-garros-2026) | Paris | Grand Slam | 2026-05-24 – 2026-06-07 | HOTOVO |
| `grand_slam_us_open` | [US Open](REAL_TENNIS_TOURNAMENT_REGISTER.md#us-open-2026) | New York | Grand Slam | 2026-08-30 – 2026-09-13 | HOTOVO |
| `grand_slam_wimbledon` | [Wimbledon](REAL_TENNIS_TOURNAMENT_REGISTER.md#wimbledon-2026) | London (Wimbledon) | Grand Slam | 2026-06-29 – 2026-07-12 | HOTOVO |

## Budoucí edice — oficiální plán, nikoli historický výsledek

Zdroj pro 2027: [ATP kalendář zveřejněný 14. 1. 2026](https://www.atptour.com/en/news/2027-atp-tour-calendar-release), [aktualizovaný PDF, obě strany vizuálně ověřeny](https://www.atptour.com/-/media/files/calendar-pdfs/2026/2027-atp-tour-calendar-14-january-2026-updated.pdf). **Rozpor v souhrnu:** tisková zpráva uvádí 29 ATP 250; PDF má 29 pojmenovaných ATP 250 a navíc anonymní ATP 250 slot W45. Neodstraňovat žádný pojmenovaný řádek ani anonymní slot započítávat jako jistou edici. Dále 16 ATP 500, 9 Masters, 2 Finals a 4 GS. Tři týmové soutěže mimo rozsah. 56 identifikovaných ATP + 4 GS = 60 identifikovaných edic. Datum je pouze publikovaný začátek; konce, kvalifikace, odměny a detailní pravidla zatím nejsou předmětem rešerše. [Turin 2027 a Itálie do 2030](https://www.atptour.com/en/news/nitto-atp-finals-2027-turin-extension) potvrzeny červencovým oznámením ATP. Doha a Dubai zůstávají v oznámeném kalendáři, ale [ATP předseda 20. 11. 2026 upozornil na nejistotu](https://www.tennismajors.com/atp/nitto-atp-finals-atp/gulf-on-hold-saudi-on-course-fewer-250s-gaudenzi-maps-out-the-atps-future-calendar-867432.html); před konáním revidovat. Sídlo Next Gen Finals 2027 v citovaném kalendáři TBD; nepřebírat historického hostitele.

| Rok | Identifikované budoucí | Předběžné mimo jmenovatel |
|---|---:|---:|
| 2026 | 1 (záznam výše) | 0 |
| 2027 | 60 | 1 |
| 2028–2030 | 3 | 1 |
| Celkem | 64 | 2 |

### 2027 — publikovaný plán

| Stabilní ID série | Místo/označení | Kategorie | Publikovaný začátek | Stav |
|---|---|---|---|---|
| `brisbane` | Brisbane | ATP 250 | 2027-01-04 | BUDOUCÍ |
| `hong_kong` | Hong Kong | ATP 250 | 2027-01-04 | BUDOUCÍ |
| `adelaide` | Adelaide | ATP 250 | 2027-01-11 | BUDOUCÍ |
| `auckland` | Auckland | ATP 250 | 2027-01-11 | BUDOUCÍ |
| `grand_slam_australian_open` | Melbourne | Grand Slam | 2027-01-17 | BUDOUCÍ |
| `montpellier` | Montpellier | ATP 250 | 2027-02-01 | BUDOUCÍ |
| `dallas` | Dallas | ATP 500 | 2027-02-08 | BUDOUCÍ |
| `rotterdam` | Rotterdam | ATP 500 | 2027-02-08 | BUDOUCÍ |
| `buenos_aires` | Buenos Aires | ATP 250 | 2027-02-08 | BUDOUCÍ |
| `doha` | Doha | ATP 500 | 2027-02-15 | BUDOUCÍ |
| `rio` | Rio de Janeiro | ATP 500 | 2027-02-15 | BUDOUCÍ |
| `delray_beach` | Delray Beach | ATP 250 | 2027-02-15 | BUDOUCÍ |
| `acapulco` | Acapulco | ATP 500 | 2027-02-22 | BUDOUCÍ |
| `dubai` | Dubai | ATP 500 | 2027-02-22 | BUDOUCÍ |
| `santiago` | Santiago | ATP 250 | 2027-02-22 | BUDOUCÍ |
| `indian_wells` | Indian Wells | Masters 1000 | 2027-03-03 | BUDOUCÍ |
| `miami` | Miami | Masters 1000 | 2027-03-17 | BUDOUCÍ |
| `bucharest` | Bucharest | ATP 250 | 2027-03-29 | BUDOUCÍ |
| `houston` | Houston | ATP 250 | 2027-03-29 | BUDOUCÍ |
| `marrakech` | Marrakech | ATP 250 | 2027-03-29 | BUDOUCÍ |
| `monte_carlo` | Monte-Carlo | Masters 1000 | 2027-04-04 | BUDOUCÍ |
| `barcelona` | Barcelona | ATP 500 | 2027-04-12 | BUDOUCÍ |
| `munich` | Munich | ATP 500 | 2027-04-12 | BUDOUCÍ |
| `madrid` | Madrid | Masters 1000 | 2027-04-21 | BUDOUCÍ |
| `rome` | Rome | Masters 1000 | 2027-05-05 | BUDOUCÍ |
| `hamburg` | Hamburg | ATP 500 | 2027-05-16 | BUDOUCÍ |
| `geneva` | Geneva | ATP 250 | 2027-05-16 | BUDOUCÍ |
| `grand_slam_roland_garros` | Paris | Grand Slam | 2027-05-23 | BUDOUCÍ |
| `s_hertogenbosch` | 's-Hertogenbosch | ATP 250 | 2027-06-07 | BUDOUCÍ |
| `stuttgart` | Stuttgart | ATP 250 | 2027-06-07 | BUDOUCÍ |
| `halle` | Halle | ATP 500 | 2027-06-14 | BUDOUCÍ |
| `queens_club` | London (Queen's) | ATP 500 | 2027-06-14 | BUDOUCÍ |
| `mallorca` | Mallorca | ATP 250 | 2027-06-20 | BUDOUCÍ |
| `eastbourne` | Eastbourne | ATP 250 | 2027-06-21 | BUDOUCÍ |
| `grand_slam_wimbledon` | London (Wimbledon) | Grand Slam | 2027-06-28 | BUDOUCÍ |
| `bastad` | Båstad | ATP 250 | 2027-07-12 | BUDOUCÍ |
| `gstaad` | Gstaad | ATP 250 | 2027-07-12 | BUDOUCÍ |
| `umag` | Umag | ATP 250 | 2027-07-12 | BUDOUCÍ |
| `kitzbuhel` | Kitzbühel | ATP 250 | 2027-07-19 | BUDOUCÍ |
| `estoril` | Estoril | ATP 250 | 2027-07-19 | BUDOUCÍ |
| `washington` | Washington, D.C. | ATP 500 | 2027-07-26 | BUDOUCÍ |
| `los_cabos` | Los Cabos | ATP 250 | 2027-07-26 | BUDOUCÍ |
| `canadian_open` | Toronto | Masters 1000 | 2027-08-01 | BUDOUCÍ |
| `cincinnati` | Cincinnati | Masters 1000 | 2027-08-12 | BUDOUCÍ |
| `winston_salem` | Winston-Salem | ATP 250 | 2027-08-22 | BUDOUCÍ |
| `grand_slam_us_open` | New York | Grand Slam | 2027-08-29 | BUDOUCÍ |
| `chengdu` | Chengdu | ATP 250 | 2027-09-22 | BUDOUCÍ |
| `hangzhou` | Hangzhou | ATP 250 | 2027-09-22 | BUDOUCÍ |
| `tokyo` | Tokyo | ATP 500 | 2027-09-29 | BUDOUCÍ |
| `beijing` | Beijing | ATP 500 | 2027-09-29 | BUDOUCÍ |
| `shanghai` | Shanghai | Masters 1000 | 2027-10-06 | BUDOUCÍ |
| `almaty` | Almaty | ATP 250 | 2027-10-18 | BUDOUCÍ |
| `stockholm` | Stockholm | ATP 250 | 2027-10-18 | BUDOUCÍ |
| `lyon` | Lyon | ATP 250 | 2027-10-18 | BUDOUCÍ |
| `basel` | Basel | ATP 500 | 2027-10-25 | BUDOUCÍ |
| `vienna` | Vienna | ATP 500 | 2027-10-25 | BUDOUCÍ |
| `paris_masters` | Paris | Masters 1000 | 2027-11-01 | BUDOUCÍ |
| `brussels` | Brussels | ATP 250 | 2027-11-07 | BUDOUCÍ |
| `atp_finals` | Turin | ATP Finals | 2027-11-14 | BUDOUCÍ |
| `next_gen_atp_finals` | TBD | Next Gen Finals | TBD (W50) | BUDOUCÍ |
| `slot_2027_w45_tbd` | TBD (referenční klíč, nikoli ID série) | ATP 250 | W45 (listopad) | PŘEDBĚŽNÉ |

### 2028 a později — jednotlivá oznámení, ne úplný kalendář

| Rok/horizont | ID / referenční klíč | Místo/označení | Kategorie | Stav |
|---|---|---|---|---|
| 2028 | `atp_finals` | Itálie, město TBD | ATP Finals | BUDOUCÍ |
| 2029 | `atp_finals` | Itálie, město TBD | ATP Finals | BUDOUCÍ |
| 2030 | `atp_finals` | Itálie, město TBD | ATP Finals | BUDOUCÍ |
| Nejdříve 2028 | `saudi_masters_announced` (referenční klíč) | Saúdská Arábie | Masters 1000 | PŘEDBĚŽNÉ |

[ATP oznámení nového Masters v Saúdské Arábii](https://www.atptour.com/en/news/saudi-atp-masters-1000-announcement-october-2025) uvádí nejdřívější start v roce 2028, nikoli definitivní konkrétní edici; proto pouze jeden podmíněný záznam. Po roce 2027 nebyl tímto krokem potvrzen úplný roční soupis; další oznámení, včetně jednotlivých Grand Slamů a dalších pořadatelských smluv, doplnit se zdrojem, ne extrapolací. Nevyřešený slot 2026 zůstává výše jako historická inventurní nejistota, nikoli budoucí edice.

**Aktualizace pokrytí 2026-11-29:** Brisbane 2026 zahájeno; E/R otevřeny, inventura a registr synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Hong Kong 2026 zahájeno; E/R otevřeny, inventura a registr synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Adelaide 2026 zahájeno; R otevřeno, E* doloženo nominálně, inventura a registr synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Auckland 2026 zahájeno; R/P otevřeny, plán QF odlišen od dešťové odchylky, inventura a registr synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Australian Open 2026 nominálně dokončen; samostatná mužská data, kvóty, body a finance ověřeny, inventura a registr synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Montpellier 2026 zahájeno; E/R otevřeny, čtyři WC doloženy, inventura a registr synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Buenos Aires 2026 nominálně dokončen; původní Main acceptance, program, Main/Q finance a dobová NG norma ověřeny; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Dallas 2026 nominálně dokončen; Q originál a lednový rulebook vizuálně, R32/R16 překryv a rozdíl 1 USD dokumentovány; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Rotterdam 2026 nominálně dokončen; pořadatelské potvrzení třetí Q WC, primární finance, středeční a finálový OOP; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Delray Beach 2026 nominálně dokončen; oba Main vizuálně, NG přímo potvrzeno, chybný archivní Q odkaz odmítnut, Q finance sekundární shoda; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Doha 2026 nominálně dokončen; sobotní F, obě finanční tabulky a Q kvóty potvrzeny, odmítnuta chybná sekundární Q sazba; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Rio de Janeiro 2026 nominálně dokončen; kvóty pořadatele, oba finanční rozpisy, plán SF a dešťový přesun, registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Acapulco 2026 nominálně dokončen; sobotní F, R32 7+9, původní ATP finanční tabulky a vstupní kvóty doloženy; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Dubai 2026 nominálně dokončen; R32 4+12, středeční R16, oba finanční rozpisy vizuálně, finálový W/O oddělen od plánu; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Santiago 2026 nominálně dokončen; místní Pre-Qualy oddělena od ATP Q, chybné počty v předběžném programu zaznamenány, Q finance sekundární shoda; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Indian Wells 2026 nominálně dokončen; mužská Q 2.–3.3., původní Main/Q finanční tabulky vizuálně, R64 30 dle dobového rulebooku oproti 25 v losu, registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Miami 2026 nominálně dokončen; R16 24.3. proti chybě LTA, R64 30 proti25 v originálním losu, Main finance vizuálně a Q sekundární shoda, registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Bucharest 2026 nominálně dokončen; původní Q29.–30.3./Main30.3.–5.4. zachovány proti dešťovým odkladům, pořadatelem potvrzená NG kvóta a obě originální finanční tabulky, registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Houston 2026 nominálně dokončen; oba originální losy a finanční tabulky, všech devět OOP, R32/R16 překryv 1.4., rozpor soupeře v pořadatelských výsledcích a neúplné kvóty sekundárního přepisu zaznamenány; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Marrakech 2026 nominálně dokončen; Q29.–30.3. proti chybě DE Q, Main NG skutečně potvrzená originálním losem a ATP Day2, obě finanční tabulky vizuálně; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Monte-Carlo 2026 nominálně dokončen; 56/28, 76 uzlů, předstartovní Main i konečné Main/Q vizuálně, skutečný čtvrtý LL potvrzen pořadatelem proti neúplnému označení ATP losu; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Barcelona 2026 rozpracována (E); ročníkové 32/24 a 6 Q, finance z originálů, R32 0 místo25 v Day1, chybí doklad původních dvou Main rezerv; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Barcelona 2026 E uzavřena dobovou zprávou z 16.3. (21 DA/4 WC/6 Q/1 SE); Munich 2026 nominálně dokončen, 32/16, obě finanční tabulky vizuálně, Q10235/5745 místo starých9995/5605. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Madrid 2026 nominálně dokončen; 96/48, 131 uzlů, únorový plán a Main/Q finanční tabulky vizuálně, R64 30 shodně ATP los a pravidla, tři skutečné LL; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Rome 2026 nominálně dokončen; Main acceptance a oba finanční rozpisy vizuálně, Q 43+5 proti chybné sekundární hlavičce 42+6. Souhrny přepočteny z jednotlivých historických řádků (předchozí souhrn zaostával za skutečným stavem), registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Geneva 2026 nominálně dokončena; původní FR/EN program, Main, Day1 a tři OOP vizuálně, rozpor R16 10750/10570 a loňské Q sazby vyřešeny, původní Q finanční tabulka otevřený doplněk. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Hamburg 2026 nominálně dokončen; explicitní ročníková LE výjimka v §7.04 vizuálně, skutečný pozdní vstup potvrzen pořadatelem, Main finance primární a Q sekundární shoda, plán R32/R16 a skutečný split odděleny. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Roland Garros 2026 nominálně dokončen; 128/128, 239 uzlů, obě původní acceptance a finanční tabulky vizuálně, Q18.–22.5. a bonus30 potvrzeny proti odlišným údajům Wikipedie. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** 's-Hertogenbosch 2026 nominálně dokončeno; Main/Q originály a finance vizuálně, počáteční kvóty a program doloženy, NG dvouturnajová norma a rozpor předběžných WC zaznamenány. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Stuttgart 2026 nominálně dokončen; Main a Day1 vizuálně, Q finance sekundární shoda, NG Engel doložen přímo pořadatelem, chybná kvalifikační data z roku2025 odmítnuta. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Halle 2026 nominálně dokončeno; předstartovní/konečný Main a dvě OOP vizuálně, Q finance sekundární shoda, staré Q body/odměny odmítnuty, venue heristo-arena ověřeno. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Queen's Club 2026 nominálně dokončeno; LTA media guide, Main, Day1 a tři OOP vizuálně, 3/3 WC přímo LTA, Q finance sekundární shoda, DE termíny a staré Q sazby odmítnuty. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Mallorca 2026 nominálně dokončeno; Q a Day1 vizuálně, obě finanční tabulky primární, Main pořadatele, nedělní překryv Q/Main a úterní překryv R32/R16, NG výjimka Wimbledon Q zaznamenána. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Eastbourne 2026 nominálně dokončeno; oba ATP finanční rozpisy vizuálně, šest skutečných LL a dešťový přesun F na28.6. odděleny od nominálních kvót a plánovaného dne27.6.; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Wimbledon 2026 nominálně dokončen; oba originální losy, prize PDF, ranking a Q OOP vizuálně, Q22.–25.6. proti chybnému ATP datu26.6., 239 uzlů a neúplné Q/seed štítky dokumentovány. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Båstad 2026 nominálně dokončen; pořadatelský týdenní program, Main finance primárně textově, Q finance sekundární shoda, chybný ITF screenshot odmítnut, normativní SE/LE rezervy odlišeny od neúplné hlavičky. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Gstaad 2026 nominálně dokončen; původní předprodejní program a obě ATP finanční tabulky vizuálně, NG přímo doložen, dvě dešťová dokončení R16 oddělena a chybná Q data i čtvrtá WC odmítnuty. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Umag 2026 nominálně dokončen; pořadatelský program a Main los/finance vizuálně, Q finance sekundární shoda, DE chybná Q data a staré odměny odmítnuty, nominální rezervy a skutečný LL odděleny. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Estoril 2026 nominálně dokončen; kompletní denní plán a přesné vstupní kvóty od pořadatele, obě finanční tabulky a dva OOP vizuálně, rozpor150/165 bodů finalisty a Q náhradníci dokumentovány. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Kitzbühel 2026 nominálně dokončen; původní DS14.6. s explicitními NG kvótami Main/Q 1/1, obě finanční tabulky a všech osm OOP vizuálně. Denní R32 5+7, sobotní F, rozpor Q2 webového archivu evidován. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Los Cabos 2026 nominálně dokončen; dvě Main kopie, Q a tři OOP vizuálně, oba finanční rozpisy potvrzeny, staré sazby odmítnuty, NG a SE doloženy. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Washington 2026 rozpracován; 32/24 a šest Q proti staršímu 48S, E/R/B/P otevřeny kvůli výjimce a odlišným finančním tabulkám. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Washington doplňkový audit, stav beze změny. Montreal 2026 rozpracován; pořadatel potvrzuje 32Q/16 postupů v jediném kole, Main finanční chyba vyřešena, E/B/P otevřeny. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Montreal doplňkový audit, E/B/P beze změny. Cincinnati 2026 nominálně dokončeno; pořadatel potvrzuje 48Q/12 a Q11.–12.8., Main finanční originál textově a Q sekundární shoda, standardní SE rezerva odvozena z dobové normy; registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Winston-Salem 2026 rozpracován; kompletní pořadatelský plán, specifické PB a body 8/4, Main finance primární text a Q sekundární shoda; E otevřeno kvůli původní alokaci rezerv. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Winston-Salem doplňkový audit E beze změny. US Open 2026 nominálně dokončen; 128/128, 239 uzlů, Main acceptance a pravidla vizuálně, Q plán vs dešťový posun oddělen, WC Challenge v rámci 9 WC. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Chengdu 2026 nominálně dokončeno; oba předstartovní ATP losy a finance vizuálně, čínský předturnajový program, NG přímo doložen, chybný srpnový přepis Hangzhou odmítnut. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Hangzhou 2026 nominálně dokončeno; Q předstartovní originál vizuálně, Main text a ATP preview shodně, pořadatelský čínský los a harmonogram, chybný termín CanalTenis odmítnut. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Beijing 2026 nominálně dokončeno; ročníková A+ WC přímo pořadatelem, 23 DA+4 WC+1 SE+4 Q, Q meziverze vizuálně, Main/Q finance primární text. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Tokyo 2026 nominálně dokončeno; pořadatelský program a roster 24 DA+3 WC+1 SE+4 Q, Main finance primární text a Q sekundární shoda, neúplná hlavička přepisu a ITF konec odmítnuty. Roční souhrnná tabulka přepočtena z historických řádků. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Shanghai 2026 nominálně dokončeno; obě Main meziverze a Q vizuálně, ročníkové kvóty z čínského oznámení, staré R128 23760 odmítnuto proti 24335 z obou originálů, chybný finálový den v ATP preview oddělen. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Almaty 2026 nominálně dokončeno; předstartovní Q a normativní kvóty vizuálně, Main finance primární text, původní Q termíny proti rozpornému indexu KTF, neúplná hlavička DA vysvětlena rezervami. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Brussels 2026 nominálně dokončeno; obě stránky originální Main acceptance, konečný Main a Q meziverze vizuálně, obě finanční tabulky primární, tři rezervy doloženy, pořadatelský denní plán a přesun haly od QF. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Lyon 2026 rozpracován, P otevřeno pro 5 EUR za Q postup v originálech. Relokace Marseille ID496, plán str.13 a oba ATP losy vizuálně; ročníkové Q14+2 proti obecné stránce12+4, SF1000 překlep. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Basel 2026 nominálně dokončeno; obě stránky pořadatelské listiny, obě finanční tabulky a předběžný program vizuálně, čtvrtá WC a jedna SE potvrzeny, Lyon P po doplňkovém auditu otevřeno. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Vienna 2026 nominálně dokončeno; ÖTV předturnajový plán, čtyři WC a jedna SE doloženy, dobový §7.08 vizuálně, Main/Q finance primární textově, oba screenshoty losů placeholder, rozdíly v hodinách a sekundárních odměnách zaznamenány. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Paris 2026 nominálně dokončeno; obě acceptance (3 strany), předstartovní a meziverze Main, dokončený archivní Q a obě finanční tabulky vizuálně. Předstartovní R64 100 bodů odmítnuto, neslučitelné denní součty článku a FR předprodejní plán odlišeny. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Stockholm 2026 nominálně dokončeno; originální ATP DS10.10. str.1–2, předstartovní Main/Q a úterní OOP vizuálně, obě finanční tabulky primární, výměna míčů 7/7 v Main a Race2027 podle dobového pravidla. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** ATP Finals 2026 rozpracovány, E/P otevřeny (ranking/Race a seeding snapshot, 253000/253500 USD neúplná účast). Dobový §4.01 str.71–73 vizuálně, pořadatelský plán, plné sazby a los potvrzeny. 2026 historických 59/59 profilů, 49 hotových, 10 otevřených; Next Gen budoucí. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Adelaide 1 2023 nominálně dokončeno, oba ATP losy a finance vizuálně; Q31.12.–1.1. a plánovaný překryv s Main potvrzeny, dobové 2023 body a 23–25 DA/0–2 SE. Doplňkový FIN26 audit zachoval E/P otevřené. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Pune 2023 nominálně dokončeno, ATP ID891 (inventurní alias hong_kong nemění skutečnou identitu), oba originální losy a finance vizuálně, Q31.12.–1.1./Main2.–7.1., Q8 nominálních seedů proti6 skutečným. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-29:** Adelaide 2 2023 nominálně dokončeno, ATP ID8998, Main28/Q16 oproti Adelaide1 Main32, oba originální losy a finance vizuálně. Původní OOP9.1. prokazuje překryv Q2 a Main (4+5 zápasů). Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Auckland 2023 nominálně dokončen; oba originální ATP losy a finance vizuálně, chybné EN odměny odmítnuty, Q plán7.–8.1. od skutečného prodloužení do9.1. oddělen. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Australian Open 2023 nominálně dokončen; 128/128, 239 uzlů, 14 Main dnů, dobové body a finance primárně textově, oba nezávislé mužské pavouky vizuálně. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Córdoba 2023 nominálně dokončena; předstartovní Main vizuálně, chybný archivní ITF Main/Q odmítnut, Q finance sekundární shoda a překryv R32/R16 8.2. doložen. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Dallas 2023 nominálně dokončen; oba ATP losy a singlové finanční rozpisy, předprodejní zpráva vizuálně; Q2/Main a R32/R16 překryvy doloženy, rozpor celoturnajové dotace oddělen. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Montpellier 2023 nominálně dokončen; oba ATP losy a finanční rozpisy vizuálně, Q2/Main a R32/R16 překryvy doloženy; EN chybná klasifikace dotace a Q seed2 odstoupení odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Buenos Aires 2023 nominálně dokončeno; oba originální ATP losy a RFET Main vizuálně, vstupní rezervy a finance doloženy, rozpory celoturnajového commitment a hlavičky finále zaznamenány. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Delray Beach 2023 nominálně dokončen; předstartovní i konečné Main/Q ATP losy vizuálně, náhrady a Legends odděleny, obě finanční tabulky doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Rotterdam 2023 nominálně dokončen; oba ATP losy vizuálně, chybné USD symboly opraveny proti ATP Day1 EUR, Q13+3 přímo pořadatelem, překryv R32/R16 potvrzen. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Doha 2023 nominálně dokončena; předstartovní Main a oba konečné ATP losy vizuálně, finance primární, sobotní konec a 5+7 R32 potvrzeny, chybné ITF datum a TennisExplorer měna odmítnuty. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Marseille 2023 nominálně dokončena; oba konečné ATP losy vizuálně, originální acceptance23.1. a OOP22.2. textově, kvóty a oba překryvy doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Rio de Janeiro 2023 nominálně dokončeno; Main originál vizuálně, Q finance sekundární shoda, R32 15710 proti17710 potvrzeno, lednové kvóty 23+3+1A++1SE+4 a Q13+3 doloženy, původní plán kol oddělen od deště. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Acapulco 2023 nominálně dokončeno; předstartovní Main i konečné Main/Q vizuálně, obě finanční tabulky primární, Q13+3 proti neúplné hlavičce a konec4.3. proti ITF potvrzeny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Dubai 2023 nominálně dokončeno; předstartovní Main, konečné Main/Q a OOP28.2. vizuálně, 4 Q a 4 LL odděleny, nominální rezervy a obě finanční tabulky doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Santiago 2023 nominálně dokončeno; oba konečné ATP losy vizuálně, Q14+2 proti chybné italské hlavičce, obě finanční tabulky primární. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Indian Wells 2023 nominálně dokončeno; předstartovní a konečný Main obě strany, předstartovní Q vizuálně, obě finanční tabulky primární; R32 55770 a Q16/8/0 potvrzeny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Miami 2023 nominálně dokončeno; obě strany dvou průběžných Main verzí a konečný Q vizuálně, obě finanční tabulky primární; chybné záhlaví commitment odmítnuto, QF plán oddělen od deště. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Estoril 2023 nominálně dokončen; oba předstartovní ATP losy a finance i tři OOP vizuálně, celý denní plán doložen, chybná hlavička Q a ES Hurkacze odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Houston 2023 nominálně dokončen; ATP Day1 primární text, Q finance sekundární shoda, původní sobotní SF a nedělní F potvrzeny, dešťové přesuny odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Marrakech 2023 nominálně dokončen; konečný Main vizuálně, Q finance sekundární shoda, SF29355 proti29335 v Day1, GMT ramadánová výjimka a Q2/Main překryv doloženy; dešťový přesun R16 oddělen. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Monte-Carlo 2023 nominálně dokončen; oba losy, čtyři acceptance stránky a devět OOP vizuálně, 45+4+7/24+4, nominální kvóty a obě finanční tabulky primární. FR/EN rozdíl v názvech kol a předprodejní vs pre-day R16 odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Barcelona 2023 nominálně dokončena; oba konečné ATP losy vizuálně, EUR proti chybnému $, předprodejní plán a skutečné denní splity odděleny, 48+24 a ročníkové rezervy doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Banja Luka 2023 nominálně dokončena; předstartovní Main a Day1 vizuálně, Q finance sekundární shoda, historická vazba na Bělehrad a EUR potvrzeny, déšť a nominální okna odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Munich 2023 nominálně dokončen jako 200. hotový profil; předstartovní Main a oba konečné ATP losy vizuálně, obě finanční tabulky primární, středeční R32/R16 plán doložen a déšť oddělen. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Madrid 2023 nominálně dokončen; obě Main stránky, Q a RFET kopie i únorový harmonogram vizuálně, nový formát 96+48 a obě finanční tabulky potvrzeny, 201 dokončených profilů. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Rome 2023 nominálně dokončen; obě Main stránky a Q vizuálně, původní Main acceptance primárně textově, 79+5+12 bez SE, březnový plán a dešťové přesuny odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Geneva 2023 nominálně dokončena; konečný ATP Main vizuálně, původní pořadatelská listina a Day1 textově, Q finance sekundární shoda. Obnoveno 18 chybějících řádků přehledu pokrytí dříve zpracovaných edic 2023, bez změny jejich stavů. Registr a inventura synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Lyon 2023 nominálně dokončen; konečný ATP Main vizuálně, tři pořadatelské gazety textově, dobová listina a květnový rulebook potvrzují vstupní kvóty. Q finance sekundární shoda, plán R16 4+4 a skutečné dokončení 3+5 odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Roland Garros 2023 nominálně dokončen; RFET Main obě strany a ATP ranking str.244 vizuálně, mužská Q acceptance a konečný Q textově. Rozdíly ženského rank date a night session odmítnuty. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Stuttgart 2023 rozpracován (P: SF37475/37435 EUR). Předstartovní Main vizuálně, pořadatelský květnový plán a dobová listina, Q finance sekundární shoda; finance v předstartovním Main nevyplněné. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** 's-Hertogenbosch 2023 nominálně dokončen; oba ATP losy a finanční tabulky vizuálně, dobové Main/Q kvóty, gazety15./18.6. vizuálně, 17.6. textově; dešťové zpoždění F odděleno. Stuttgart P po doplňkovém auditu nadále otevřeno. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Halle 2023 nominálně dokončeno; oba ATP Main losy vizuálně, konečný pořadatelský originál a ATP Day1 potvrzují EUR a správné W/F odměny. Q finance sekundární shoda, A+/SE rezervy a plán/rekonstrukce odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Queen's Club 2023 rozpracován (P: W477795/410515 EUR). Oba Main, Q, lednový LTA dopis, Day1 str.2 a dva OOP vizuálně; primární finanční rozpor zachován, Q finance potvrzeny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Queen's Club 2023 P uzavřeno: primární ATP YTD snapshoty a tři kontrolní hráči potvrzují W410515 EUR. Mallorca 2023 nominálně dokončena, oba Main originály vizuálně, Q finance sekundární shoda, nedělní překryv a přerušení R32 odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Synchronizováno pět již existujících profilů (Eastbourne, Wimbledon, Newport rozpracované; Båstad, Gstaad hotové) bez přepisování důkazů. Atlanta 2023 nominálně dokončena; oba ATP losy a finance vizuálně, dobové Main/Q kvóty, skutečné dvě SE, pořadatelský Q roster a program doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Hamburg 2023 nominálně dokončen; oba konečné ATP losy a finance vizuálně, pořadatelský program a dobové rezervy A+/SE doloženy, nesprávné Q denní hlavičky a přesun dokončení R16 odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Umag 2023 nominálně dokončen; pořadatelský Main a úterní OOP vizuálně, Q a další denní gazety textově, Main finance primární, Q sekundární ročníková shoda. Chybný konec ATP31.7., zastaralé ceny Q2022 a dešťové posuny odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Kitzbühel 2023 nominálně dokončen; předstartovní Main, oba konečné ATP losy a finanční tabulky a všech osm OOP vizuálně; dobové kvóty, skutečný SE Popyrin nahrazený LL Cerundolem a přesný R32 split 6+6 doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Los Cabos 2023 nominálně dokončen; oba konečné ATP losy a finanční tabulky, všechny čtyři strany originálních Main/Q acceptance vizuálně; původní cutoff134/267, konečný153/600, Q29.–30.7., sobotní F a úterní OOP doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Washington 2023 nominálně dokončen; konečný ATP Main vizuálně, Q finance sekundární shoda, dobové 48+24 kvóty a 10/4/0 body potvrzeny, chybná EUR hlavička Day1 a dešťové posuny odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Toronto 2023 nominálně dokončeno; oba konečné ATP losy a finanční tabulky vizuálně, dobové Main44+4+7+1 a Q24+4, 25/16/0 Q body, R64/R32 13+11 a 1+15 doloženy. Rozpor Q cutoff42/85 a odstoupení Q seed11 odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Cincinnati 2023 nominálně dokončeno; oba předstartovní a konečné ATP losy, úterní Main, pondělní OOP revize3 a F OOP vizuálně, 44+4+7+1 a Q24+4, obě finanční tabulky primární. Nedělní překryv a pondělní déšť odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Winston-Salem 2023 nominálně dokončeno; oba konečné ATP losy a finanční tabulky vizuálně, Q nalezen v pořadatelském archivu. Dobové kvóty38+4+4+2/Q14+2, Q5/3/0 a nedělní překryv doloženy; PB2024 nepřeneseno, chybná data a Q ceny odmítnuty. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** US Open 2023 nominálně dokončeno; obě stránky obou USTA losů a Main acceptance str.1 vizuálně, dobové kvóty104+16+8/Q119+9 a body25/16/8/0 doloženy, Q plán22.–25.8. a skutečný konec26.8. odděleny, Main/Q finance25582000 USD. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Chengdu 2023 nominálně dokončeno; ATP Day1 primární text, Q finance tři shodné sekundární zdroje, čínský předturnajový plán a dobové kvóty potvrzeny, chybných 32 hráčů odděleno od 32 pozic, dešťový přesun R16 doložen. Originální losy nedostupné. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Zhuhai 2023 nominálně dokončeno; ATP Day1 primární text, originální doubles vizuálně pro GreenSet/USD/commitment, Q finance dvojí sekundární shoda, dobové kvóty a překryv potvrzeny. Identita Zhuhai ID9164 a relokace do Hangzhou od2024 odlišeny. Singlové originály nedostupné. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Astana 2023 nominálně dokončena; oba konečné ATP singlové losy a finance vizuálně, dobové Main/Q kvóty, překryvy Q2/Main a R32/R16 doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Beijing 2023 nominálně dokončen; předstartovní Main a oba konečné ATP losy vizuálně, oba finanční rozpisy primární, skutečné SE Nishioka, dobové kvóty a Q20/10/0, plán kol doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Shanghai 2023 nominálně dokončen; obě Main stránky a Q ATP originál vizuálně, obě finanční tabulky primární, nové 96+48, dobové kvóty 78–79 DA+5 WC+12 Q+0–1 SE a Q43+5, denní plán R64 14+18 proti dešťovému 14+8+10 doložen. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Antwerp 2023 nominálně dokončen; původní Main acceptance (2 strany), dubnový indikativní OOP (4 strany) a předstartovní Main vizuálně, Main finance primární, Q sekundární shoda P*. Kvóty19+3+4+2/Q14+2 a oba překryvy doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Stockholm 2023 nominálně dokončen; předstartovní Main vizuálně, konečný Main a oba kalendáře primárně textově, Q finance sekundární shoda P*. Svaz potvrdil obě Q WC z místní předkvalifikace; Machac LL zděděný BYE a změna session odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Tokyo 2023 nominálně dokončeno; dvě Main a dvě Q originální verze, pět OOP a JTA kalendář vizuálně, obě finanční tabulky primární, Top30 vstup a dobové kvóty doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Basel 2023 nominálně dokončen; původní Main acceptance, oba Main a konečný Q vizuálně, obě finanční tabulky primární, původní kvóta23+4+4+1 a Q13+3 doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Vienna 2023 nominálně dokončena; tři Main a konečný Q vizuálně, obě finanční tabulky primární; původní magazín a pořadatelské změny session, Main24+3+1+4 a Q13+3 doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Paris 2023 nominálně dokončen; tři Main a konečný Q vizuálně, stará Main finanční tabulka identifikována jako 2022 a odmítnuta po porovnání s konečným ATP/FFT a dobovým tiskem; kvóty44–45+7+4+0–1/Q24+4, 76 uzlů. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Metz 2023 nominálně dokončen; dvě dobové pořadatelské brožury, konečný Main, ATP Day1 a pondělní deník primárně textově; kvóty19+3+4+2/Q14+2, oba finanční rozpisy a původní okna kol doloženy, screenshoty nedostupné. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Sofia 2023 nominálně dokončena; ATP/federace potvrdily jednorázovou náhradu zrušeného Tel Avivu, dvě haly a skutečný singlový Main7.–11.11. vs kalendář6.–11.11.; Main finance primární text, Q finance tři sekundární shody, 39 uzlů. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Sydney 2022 nominálně dokončeno; oba ATP losy a finance, hráčský předturnajový plán 23.12.2021 a finálový OOP vizuálně, Q9.–10.1./Main10.–15.1., dobové kvóty, 39 uzlů a Q12/6/0 doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Australian Open 2022 nominálně dokončen; předturnajový Draft D 28.11.2021, obě předstartovní Main stránky a historická finanční tabulka AO vizuálně; celý plán Q10.–14.1./Main17.–30.1., 239 uzlů, 104+16+8/Q119+9 a 29682000 AUD doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Córdoba 2022 nominálně dokončena; oba konečné ATP losy a finance vizuálně, dobová Main/Q listina, rulebook a denní programy potvrzují kvóty, Q12/6/0, 39 uzlů. Předem posunutý úterní start a rozdíl obecného počtu4/8, LL zděděný BYE a agregovaná dotace odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Pune 2022 nominálně dokončeno; konečný ATP Main a F OOP vizuálně, Main finance primární, Q sekundární shoda P*, zastaralé TennisTemple tabulky odmítnuty porovnáním ročníků. Dobové kvóty, skutečné 4Q/3WC proti chybné EN hlavičce, Q2/Main překryv a listopadová obnova po říjnovém zrušení doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Montpellier 2022 nominálně dokončeno; oba ATP losy a finance vizuálně, Q2500/1250 proti EN2050/1130, dobové kvóty, Q2/Main a R32/R16 překryvy doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Buenos Aires 2022 nominálně dokončeno; oba konečné ATP losy a finance vizuálně, dobová Main/Q listina potvrzuje 19+2SE+3WC+4Q/Q14+2, ATP Day1 potvrzuje obě skutečné SE a F NB16:00, pořadatelských 32 hráčů a dešťový přesun QF odděleny. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Dallas 2022 nominálně dokončen; konečný ATP Main a F OOP vizuálně, dobová Main/Q listina potvrzuje 19+2SE+3WC+4Q/Q14+2, Q finance3800/2070 sekundární shoda P*, TennisTemple odmítnuto pro nesprávnou Main tabulku. Nedělní Q start, pondělní překryv a lokální splity doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Rotterdam 2022 nominálně dokončen; oba konečné ATP losy a finance vizuálně, pořadatel11.1. potvrzuje původní 23+3WC+1A+WC+1SE+4Q a uzávěrku, rulebook2.2. Q13+3, Q20/10/0 a Q1 3535 EUR proti sekundárním3635. Nedělní Q OOP a středeční překryv doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Delray Beach 2022 nominálně dokončen; oba konečné ATP losy a finance vizuálně, Q originál přes archiv pořadatele. Dobová listina potvrzuje 19+2SE+3WC+4Q/Q14+2, Q12/6/0 a Q3185/1735 USD, USTA plán Q/Main, lokální R32 5+7 a R16 4+4 rekonstruovány. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Doha 2022 nominálně dokončena; oba konečné ATP losy a Day1 str.2 vizuálně, dobová listina 19+2SE+3WC+4Q/Q14+2, Q12/6/0 a Q6265/3130 USD. QOC kalendář potvrzuje sobotní konec, ATP F18:00 a denní rekonstrukce 5+7 R32 a osm R16; chybných 32 hráčů a konec20.2. odmítnuty. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Rio de Janeiro 2022 nominálně dokončeno; oba konečné ATP losy a finance vizuálně, pořadatelský magazín a lednové vstupní listiny potvrzují výjimečný Main28/Q16, 39 uzlů, dobové A+/SE a Q rezervy a Q20/10/0. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Marseille 2022 rozpracována (E: Q14+2 vs12+4). Oba konečné ATP losy a finance vizuálně, pořadatelský plán, dobová vstupní listina a rulebook textově. Oba plánované překryvy a 39 uzlů doloženy; spor o Q WC zachován. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Acapulco 2022 nominálně dokončeno; oba konečné ATP losy a finance vizuálně, dobová úplná vstupní listina a pořadatel potvrzují nominální Main23+3WC+1 podmíněná WC+1SE+4Q/Q13+3, Q20/10/0, 43 uzlů a plán Q19.–20.2./Main21.–26.2. Doplňeny také dvě dříve vynechané checklistové řádky Rio/Marseille 2022 bez změny jejich stavu. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Dubai 2022 nominálně dokončeno; pořadatelský konečný ATP Main a pondělní OOP vizuálně, Q finance sekundární shoda P*, dobová úplná listina potvrzuje Main23+3WC+1 podmíněná WC+1SE+4Q/Q13+3. Q20/10/0, 43 uzlů, Q19.–20.2./Main21.–26.2., R32 5+11. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Santiago 2022 nominálně dokončeno; oba konečné ATP losy a finance vizuálně, dobový rulebook a listina potvrzují Main19+2SE+3WC+4Q/Q14+2. Q12/6/0, 39 uzlů, Q19.–20.2./Main21.–27.2., R32 4+8, R16 4+4, Main los19.2.18:30 a F27.2.18:00 místně doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Indian Wells 2022 nominálně dokončeno; obě stránky předstartovního i konečného Main a konečný Q vizuálně. Main96/128, 32 BYE, Q48/24 seedů, 12 postupů, nominální kvóty 78–79 DA+0–1 SE+5 WC+12 Q a Q43+5, 131 uzlů, dobové Q16/8/0, Main6468645+Q231060 USD. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Miami 2022 nominálně dokončeno; obě stránky konečného ATP Main, Q a F OOP vizuálně, pořadatelská listina/WC, dobový rulebook a TV plán. Main96/128, Q48, 32 BYE, 131 uzlů, Main6458645+Q231060 USD, Q16/8/0, volný singlový den2.4. a F3.4.13:00. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Houston 2022 nominálně dokončen; ATP Day1 primárně textově, dobová listina a TV plán, Q finance sekundární shoda P*, 39 uzlů. Dva zveřejněné časy F zachovány, RFET PDF 2015 odmítnut. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Marrakech 2022 nominálně dokončen; předstartovní a průběžné Main, oba Q a tři OOP vizuálně z FRMT, obě finanční tabulky primární. Main32 bez BYE, Q16, 43 uzlů, dobové kvóty, GMT a dešťový přesun Q2 doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Monte-Carlo 2022 nominálně dokončen; oba konečné ATP losy a finance, pořadatelský program9./10.4. a OOP10.4. vizuálně. 56 Main/28 Q, 76 uzlů, dobové kvóty a rozdíly odměn proti EN doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Belgrade 2022 nominálně dokončen; předstartovní a průběžný ATP Main vizuálně, Q finance sekundární shoda P*, dobový srbský plán a předpis, Q2/Main překryv, skutečné QF21.–22.4. a EUR proti chybnému záhlaví Day1 doloženy. Historický klíč banja_luka bez změny identity edice. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Barcelona 2022 nominálně dokončena; oba ATP losy, původní Main acceptance21.3., předprodejní plán a OOP22.4. vizuálně. Main48/Q24, 65 uzlů, 36+5+1+6 nominální a čtyři skutečné Main WC, Q20+4, Q10/4/0, denní plán oddělen od dešťových přesunů. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Estoril 2022 nominálně dokončen; tři Main, konečný Q a sedm OOP vizuálně, obě finanční tabulky primární. Dobová Q listina11+3+2 oddělena od normativních 14+2, Main19+2SE+3WC+4Q, 39 uzlů, R32 4+8 a F NB15:30 doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Munich 2022 nominálně dokončen; oba konečné ATP losy a finanční tabulky vizuálně, BTV kronika str.12 vizuálně, dobový rulebook a Day1 textově. Main28/Q16, 39 uzlů, Q12/6/0, dešťový přesun tří R32 na středu a EUR proti chybnému záhlaví Day1 doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Madrid 2022 nominálně dokončen; předstartovní Main a oba konečné ATP losy a finance vizuálně, dobový rulebook a Day1 textově. Main56/Q28, 76 uzlů, Q25/16/0, EUR proti chybnému dolarovému symbolu a překryv Q2/Main doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Rome 2022 nominálně dokončeno; oba konečné ATP losy a finanční tabulky, všechny čtyři stránky Main/Q originálních acceptance vizuálně. Main44+1+4+7, Q24+4 proti původní předběžné 21+3+4, cutoff42/73 a konečný47/89, 76 uzlů, Q25/16/0 a nedělní překryv doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Geneva 2022 nominálně dokončena; předstartovní a konečný pořadatelský Main vizuálně, RTS dobový plán, dobová vstupní listina a rulebook. Q finance2870/1565 EUR sekundární shoda P*, chybné staré tabulky odmítnuty. Main28/Q16, 39 uzlů, Q2/Main a skutečný úterní R32/R16 překryv odděleny od plánu. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Lyon 2022 nominálně dokončen; ATP Q a Day1 vizuálně, oba finanční rozpisy primární, dobový úplný Main/Q přepis a předturnajový program. Main28/Q16, 39 uzlů, Q2/Main překryv, plánované středeční R16 odlišeno od skutečného průběhu. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Roland Garros 2022 nominálně dokončen; obě předstartovní Main strany a původní plán FFT3.3. vizuálně, konečný Q a mužská Q acceptance textově. Main128/Q128, 239 uzlů, nový desetibodový rozhodující TB, Q25/16/8/0 a nominální Main/Q18544800 EUR (Q finance P*). Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** 's-Hertogenbosch 2022 nominálně dokončeno; konečný Main, obě Q verze, dva pořadatelské bulletiny a F OOP vizuálně. Main28/Q16, 39 uzlů, Q12/6/0, obě finanční tabulky primární; dešťové prodloužení Q do7.6. odděleno od víkendového plánu. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Stuttgart 2022 nominálně dokončen; oba konečné ATP losy a finance vizuálně, Q4.–5.6./Main6.–12.6., dobové kvóty, 39 uzlů a Q12/6/0. Doplněno 13 chybějících checklistových řádků již existujících edic 2022 bez změny jejich stavu. Registry synchronizovány.

**Aktualizace pokrytí 2026-11-30:** Halle 2022 nominálně dokončeno; dvě kopie konečného Main a předstartovní Q vizuálně, obě finanční tabulky primární, chybná EN tabulka odmítnuta. Dobové kvóty, skutečný SE, 43 uzlů, Q20/10/0, TV plán proti skutečnému středečnímu R32 doloženy. Registry synchronizovány.

**Aktualizace pokrytí 2026-12-01:** Queen's Club 2022 nominálně dokončen; konečný ATP Main a předturnajový LTA plán vizuálně, Q finance sekundární shoda P*, dobová A+/SE kvóta, Murray SE následně LL, 43 uzlů, 20.6. pouze rezervní den. Registry synchronizovány.

**Aktualizace pokrytí 2026-12-01:** Mallorca 2022 nominálně dokončena; předstartovní ATP Main vizuálně, Main finance primární, Q4755/2595 EUR sekundární shoda P*, dobová kvóta19+2SE+3WC+4Q/Q14+2, 39 uzlů a nedělní překryv doloženy. Opraven zastaralý souhrnný řádek 2022 a celkový řádek dle skutečných stavů edic. Registry synchronizovány.

**Aktualizace pokrytí 2026-12-01:** Eastbourne 2022 nominálně dokončen; ATP Day1 primární text, doubles originál vizuálně pro metadata, Q finance3740/2040 EUR sekundární shoda P*, dobová kvóta19+2SE+3WC+4Q/Q14+2, 39 uzlů, R32 6+6 a dohrávka R16 odděleny, bez Q/Main překryvu. Registry synchronizovány.

**Aktualizace pokrytí 2026-12-01:** Wimbledon 2022 nominálně dokončen; oba originální losy, finanční tabulka, části acceptance a Q1/Q2 OOP vizuálně, Q119+9 proti skutečným120+8, 239 uzlů, Middle Sunday a nový TB doloženy. Výjimečná nulová bodová sazba Main/Q potvrzena rozhodnutím ATP20.5., Main/Q finance16320000 GBP. Registry synchronizovány.

**Aktualizace pokrytí 2026-12-01:** Båstad 2022 nominálně dokončen; předstartovní a konečný Main, konečný Q a obě finanční tabulky vizuálně. Dobové kvóty19+2SE+3WC+4Q/Q14+2, 39 uzlů, pondělní překryv a R32 3+9, R16 4+4; chybná denní hlavička sekundárního zdroje opravena proti ATP Day4. Registry synchronizovány.

**Aktualizace pokrytí 2026-12-01:** Newport 2022 nominálně dokončen; oba konečné ATP losy a finance vizuálně, Q2/Main překryv, 39 uzlů, dobové cutoffy103/156 a oddělená dohrávka R16. Registry synchronizovány.

**Aktualizace pokrytí 2026-12-01:** Gstaad 2022 nominálně dokončen; oba ATP losy, únorový plán a šest OOP vizuálně, obě finanční tabulky primární. Q17.–18.7., Main18.–24.7., 39 uzlů, R16 plán4+4 vs déšť1+7, 416950 EUR singlových odměn. Registry synchronizovány.

**Aktualizace pokrytí 2026-12-01:** Hamburg 2022 nominálně dokončen; oba ATP losy vizuálně, červnová listina a dobový předpis textově potvrzují 23 DA+1 SE+3 WC+1 podmíněná WC+4 Q, Q13+3. Q16.–17.7., Main18.–24.7., 43 uzlů, 1381665 EUR nominálních singlových odměn, středeční R32 oddělen. Registry synchronizovány.

**Aktualizace pokrytí 2026-12-01:** Atlanta 2022 nominálně dokončena; oba ATP losy a Day2 str.1 vizuálně, 28/16, 8/8 nominálních seedů proti skutečným6/7, Q23.–24.7., Main25.–31.7., 39 uzlů, 552655 USD singlových odměn, chybný čtvrtý WC placeholder sekundární listiny odmítnut. Registry synchronizovány.

**Aktualizace pokrytí 2026-12-01:** Tel Aviv 2022 nominálně dokončen; ATP Day1 textově, dobový izraelský plán a listina, Q finance5090/2775 sekundární shoda P*, Q2/Main překryv a rozdíl session16:00 vs singlové F18:30. Zpětně synchronizováno 11 již hotových profilů od Kitzbühelu po Seoul včetně US Open 2022; 54/69 hotovo, 2 otevřené, 13 nezahájeno v roce 2022.

**Aktualizace pokrytí 2026-12-01:** Astana 2022 nominálně dokončena; oba konečné ATP losy a finanční tabulky, ATP Media Information 2.10. vizuálně, Main23+1SE+3+1 podmíněná WC+4Q/Q13+3, Q20/10/0, 43 uzlů a USD proti chybnému záhlaví EUR doloženy. Registry synchronizovány; opraven zastaralý součet hlavního registru a doplněna chybějící fronta Tel Aviv.

**Aktualizace pokrytí 2026-12-01:** Sofia 2022 nominálně dokončena; oba konečné ATP losy vizuálně, původní červencový denní plán, 28/16 a 39 uzlů, Q12/6/0, 416950 EUR singlových odměn, skutečné dvě Main WC proti třem nominálním. Registry synchronizovány.

**Aktualizace pokrytí 2026-12-01:** Tokyo 2022 nominálně dokončeno; oba konečné ATP losy a srpnový kalendář JTA vizuálně, Main32/Q16, 43 uzlů, Q20/10/0, 1523945 USD nominální singlové odměny. Registry synchronizovány.
