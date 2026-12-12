# Inventura historických a budoucích turnajových edic — od 1990

**Stav k 1. 12. 2026.** Úplná pracovní fronta podle dosavadního kanonického soupisu ATP a rozsahu schváleného vlastníkem. Navazuje na [hlavní rešeršní registr](REAL_TENNIS_TOURNAMENT_REGISTER.md). Nejde o nový sportovní profil, ověření všech detailů ani o převod do enginu.

## Souhrn

- 2553 historických edic k rešerši podle dosavadního soupisu (2406 ATP + 147 Grand Slamů; 2026 stále předběžný snapshot). 293 HOTOVO, 20 ROZPRACOVÁNO, 2240 NEZAHÁJENO; zbývá 2260 historických profilů.
- 64 identifikovaných budoucích edic: 1 v roce 2026, 60 v roce 2027, 3 ATP Finals 2028–2030. Dále 2 předběžné záznamy mimo jmenovatel: ATP 250 TBD 2027 a nový saúdský Masters nejdříve 2028. Budoucí záznamy nezhoršují historickou dokončenost. Soupis po roce 2027 je otevřený a neúplný.
- 50 známých nekonaných edic (49 ATP + Wimbledon 2020). Celkem 2669 řádků: 2553 historických + 64 budoucích + 2 předběžné + 50 nekonaných. Navýšení o 25 doložených nekonaných edic je výsledkem samostatného auditu sezony 2020 z 2026-12-01; viz její inventura. Při souběžných auditech jiných sezon přepočítat souhrn při integraci. Nekonané nejsou ve jmenovateli sportovní rešerše.
- 37 historických sezon a otevřený horizont budoucích edic do 2030, jedna řádka na zdrojový rok + stabilní ID; nejisté sloty mají pouze referenční klíč, nikoli produkční ID. Týmové soutěže, OH, Grand Slam Cup, Challenger, ITF a čtyřhra mimo rozsah. Next Gen Finals zůstávají výslovnou výjimkou.

## Jak číst inventuru

Stav rešerše je **výhradně stav hlavního registru v tomto PR**, nikoli stav ostatních PR nebo enginu. HOTOVO znamená nominální rozsah podle jeho devíti oblastí; ne absolutní úplnost všech podkladů. NEZAHÁJENO znamená bez samostatného profilu v tomto registru, ne bez jakýchkoli existujících zdrojů. Při dalším doplnění registru synchronizovat stav příslušného řádku podle klíče rok + ID a přepočítat souhrn. Žádné položky neslučovat jen podle názvu města (např. dvě historické edice v Tokiu nebo Sydney).

**BUDOUCÍ** = identifikovaná oficiálně oznámená edice, která ještě neproběhla; datum nebo město mohou být TBD. **PŘEDBĚŽNÉ** = nepojmenovaný slot nebo podmíněný záměr, který dosud nezakládá definitivní edici. U budoucích lze sbírat publikované plány, ale nezapočítávat je do historické míry dokončení. Po konání ověřit skutečný stav, převést do historické fronty bez duplikace a zachovat již získané plánované podklady. Při každém novém oficiálním kalendáři rozšířit horizont; nevytvářet automaticky opakované turnaje pro dosud nepublikované roky.

Sloupec označení slouží k identifikaci: přednost má název profilu nebo doložené město daného roku; [alias] je název ze zdrojového registru sérií, **nikoli tvrzení o dobovém sponzorovi nebo místě**. Pomlčka ve městě značí, že tento export nepoužívá neověřený hostitelský údaj z jiného roku. Samotné stabilní ID není dobový název. Kalendářní okno je původní ATP archive event window, nikoli termíny kvalifikace ani jednotlivých kol. Grand Slam termíny se v původním exportu záměrně nedoplňovaly; samostatný audit sezony může doplnit doložené termíny. Datum známých nekonaných edic se nevymýšlí. Řádky ATP se řadí podle zdrojového začátku, Grand Slamy jsou zvlášť na konci každé sezony, ne jako tvrzení o chronologii vůči ATP.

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
@@SEASON_TOTALS@@
| **Celkem** | **2406** | **147** | **2553** | **293** | **20** | **2240** | **2260** | **25** |

Next Gen Finals 2026 je níže v ročníku 2026 jako BUDOUCÍ, nikoli v historickém součtu.

## Seznam jednotlivých edic

