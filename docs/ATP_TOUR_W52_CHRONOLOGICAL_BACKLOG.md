# Historické ATP a Grand Slamy ve Squash Enginu

## Rozhodnutí vlastníka z 27. listopadu 2026

Tento postup platí pro ChatGPT, Claude, Codex i jiné AI pracující na historických balíčcích. Nejprve dokonči rešerši historických podkladů od roku 1990. Potom předkládej převod do enginu **po jedné edici**. Každý konkrétní převod musí výslovně schválit Radim, vlastník projektu. Nové rozhodnutí upravuje pořadí práce ve starších ATP zadáních. Produktový rozsah a herní pravidla vycházejí z [Masteru, zejména §4.12, §9, §31.41 a §36](../SQUASH_ENGINE_MASTER_VISION.md).

Edice je jedna série v jednom zdrojovém roce. Rozsah zahrnuje mužskou dvouhru hlavních úrovní ATP Tour, ATP Finals a Next Gen ATP Finals v příslušných letech a všechny čtyři Grand Slamy. ATP Tour a Grand Slamy mají vlastní zdrojové balíčky. Challenger, nižší okruh ITF, čtyřhra, olympijské a týmové soutěže a samostatný Grand Slam Cup jsou mimo rozsah. Pro zrušené, neúplné a budoucí ročníky eviduj stav doložený zdroji.

## Právní a licenční podmínky (29. listopadu 2026)

Před další systematickou rešerší a před jakoukoli externí distribucí postupuj podle [právní a licenční brány](TENNIS_DATA_RIGHTS_RELEASE_GATE.md). Work eviduje oprávnění ke sběru a distribuci odděleně od sportovní úplnosti a schválení W52. U omezených či právně nejasných zdrojů pozastav systematické získávání do doložení oprávnění nebo právně posouzeného základu. Nevyřešené balíčky se nesmějí veřejně šířit; interní technická akceptace a fiktivní FAX zůstávají samostatné.

## 1. Rešerše původních tenisových dat

- Ověř aktuální `buuk`, [AGENTS.md](../AGENTS.md), [stav projektu](../CURRENT_STATE.md), [historickou referenci ATP Tour](ATP_TOUR_1990_2026_REFERENCE_PACKAGES.md) a skutečné commity a soubory aktivních PR. Odvoď inventuru z ročních seznamů, stabilních identit Category/Series a kalendářních výskytů. Současný název stabilního ID sám nedokládá dobový název ani místo.
- Hlavní chronologická řada začíná sezonou 1990. Dílčí rešerše mohou probíhat souběžně v různých ročnících. Používej [historický registr reálného tenisu](https://github.com/Jasmetk0/squash-tour-beta/pull/1919) jako společný přehled pokrytí a před novou rešerší dohledávej existující zdroje i rozpracované edice. PR mohou mít rozdílné dílčí výstupy pro stejný rok. Před převodem slaď zdrojová tvrzení podle stejného stabilního výskytu a eviduj rozpory.
- Pro každou edici hledej dobové ATP/ATP Tour podklady, oficiální dokumenty pořadatele, Grand Slamu či ITF a příslušná pravidla. Zaznamenej konkrétní zdroj, vydání nebo stránku, co dokládá, a mezery. Sekundární podklady označ podle jejich skutečné úrovně. Když úplný originál potřebný pro platný produkční profil chybí, zapiš překážku. SHA-256 může pocházet pouze z úplných bajtů dokumentu.

| Oblast | Záznam pro každou edici |
| --- | --- |
| Identita | Dobová kategorie, série a název, ročník, místo, povrch a místní časové pásmo |
| Termíny | Plánovaný začátek a konec kvalifikace a hlavní soutěže, den nebo interval každého kola, plánované překryvy a přestávky |
| Vstup a los | Kapacita a nominální kvóty hlavní soutěže i kvalifikace, nasazení, WC, přímé vstupy, postupová místa, BYE, skupiny a pravidla náhrad; zveřejněné termíny přihlášek a losování |
| Pravidla | Dobový formát zápasů, body a odměny po fázích včetně kvalifikace a relevantní výjimky |
| Provenience | Odkazy, datum/verze, podložené hodnoty, rozpory, nepublikované údaje a zbývající překážky |

**Pro budoucí převod je referencí plán konkrétní edice.** Kapacita 32 zůstává 32, i když se nakonec dostavilo 31 hráčů. Počet přidělených WC se odlišuje od počtu využitých WC. Dva zápasy přesunuté kvůli dešti nemění plánovaný den kola. Pokud původní program rozložil kolo na dva dny, uchovej celé plánované okno. Přesný počet zápasů na jednotlivé dny zapisuj, když jej dokládá zdroj. Skutečné mimořádné změny uchovej odděleně jako kontext. Jména, skóre ani skuteční vítězové nejsou součástí simulovaných edic.

Pokrytí znamená doložený nominální rozsah podle tabulky, s výslovným stavem nekonaných, neaplikovatelných a veřejně nedoložitelných údajů. Doložený interval kola může být dostatečným podkladem i při nepublikovaných časech jednotlivých zápasů. Otevřený údaj, který mění formát nebo plán edice, se vede jako mezera. Přepočítej pokrytí z aktuálních souborů. Kalendářní položka sama uzavírá jen identitu a kalendář, který skutečně dokládá.

## 2. Návrh převodu jedné edice

Po dokončení zdrojové etapy vezmi jednu edici, počínaje od roku 1990. Rutinní převod a datovou práci dělej v běžných ChatGPT chatech bez čerpání Codex kreditů. Složité společné formáty a změny enginu koordinuje Work podle Masteru §36.

Předlož vlastníkovi jeden kontrolovatelný návrh se stabilním ID edice a konkrétními verzemi zdrojů. U každého převáděného údaje ukaž **dobový plán → hodnotu pro engine → odůvodnění volby**. Rozepiš Category/Series/Edition, kvalifikaci a hlavní soutěž, W52 týdny a dny kol, počty hráčů, WC, nasazení, BYE, postupy, bodování a všechny squashové adaptace. Použij [stávající W52 pravidla](ATP_EARTH_WEEK_MAPPING_V1.md) a [kontrakt sportovních profilů](ATP_SQUASH_SPORTING_PROFILES_V1.md). Zdrojový rok a datum ponech vedle výsledné Run Season/Week. Výslovně ukaž nejasnosti kolem překryvů, hranic sezon, ISO W53 a formátů, které engine neumí vyjádřit. Zkušební projekce ve výzkumných souborech je diagnostika. Produkční sloty a adaptace získají platnost schválením podle další části.

## 3. Výslovné schválení vlastníkem

Před zapsáním edice do produkčního katalogu nebo balíčku musí Radim výslovně potvrdit její konkrétní návrh, i když se všechny hodnoty převezmou beze změny. Zaznamenej edici, odkaz na potvrzený návrh nebo jeho revizi, datum a kde rozhodnutí padlo. Příkaz k pokračování ve výzkumu, zelené CI, testovací fixture nebo souhlas s jinou edicí schválení nenahrazují. Změna schváleného formátu, slotů nebo bodů vyžaduje nové potvrzení změny.

Dosavadní výzkumné návrhy a testovací profily zůstávají podklady. Při práci s verzemi už publikovaných balíčků zachovej historické payloady, identity, fingerprinty a Saved replay. Společné technické testy nad nimi lze dál používat jako regresi.

## 4. Implementace a ověření

Po potvrzení edice uplatni schválený návrh ve stávajícím verzovaném modelu Category/Series/Calendar/Setup. Pracuj v kontrolovatelných Draft dávkách a před úpravou sdíleného katalogu zkontroluj ostatní otevřené PR. Více předem schválených edic smí být v jedné datové dávce. Každý souhlas zůstává dohledatelný k jednotlivé edici. Work vlastní koordinaci sdíleného runtime a integrační ověření. Radim rozhoduje o merge.

Ověř stabilní identitu, vazbu profilu na skutečný výskyt, správný W52 kalendář včetně podporovaného posunu, Preview, Confirm, explicitní Save a plánování z připnutého Saved zdroje po restartu. Pro stav **odehráno a obnoveno** musí skutečný HTTP/SQLite Run projít Entry, kvalifikací podle formátu, hlavní soutěží, publikací bodů, Save a opětovným otevřením. Testovací kandidáty a produkční ověření vykazuj podle jejich skutečného rozsahu. Používej cílené testy a příslušné existující audity.

```bash
PYTHONPATH=src python -m scripts.audit_atp_calendar_full_roster --check
PYTHONPATH=src python -m scripts.audit_atp_earth_week_mapping_v1 --check
```

V přehledu a PR dolož zvlášť **inventarizováno**, **zdrojový nominální rozsah doložen**, **převod navržen**, **převod schválen**, **profil importován**, **plán ověřen** a **odehráno a obnoveno**. Uveď přesný commit, běhy kontrol a konkrétní překážky. Zrušenou edici eviduj jako nekonanou. Pokud runtime nepodporuje doložený formát, předej Workovi nejmenší konkrétní případ, zdroj a očekávaný kontrakt.

## Výchozí stav z 10. prosince 2026

Audit vychází z [`buuk fbf88d90`](https://github.com/Jasmetk0/squash-tour-beta/commit/fbf88d902d93ddc65d79f5fffc39987cef5f05d0). Stav jednotlivých větví a starších běhů je doložen samostatně.

| Vrstva | Doložený výsledek |
| --- | --- |
| Rešeršní registr | [#1919](https://github.com/Jasmetk0/squash-tour-beta/pull/1919) na `c1e8a67f` obsahuje 313 profilů, z toho 293 HOTOVO a 20 ROZPRACOVÁNO ([validace](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46645001656)). Větev #1919 čeká na merge do `buuk`. Součet s 33 sezonními Drafty je 2 553 různých klíčů (ročník, série). Drafty přidávají 2 240 klíčů a mění dva stávající profily roku 2022. |
| Ročníky pro pre-alphu | [1990](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47556529746) (#2012, `4a6a5e18`) má 79/79 profilů a [1991](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47557036202) (#2011, `95afb276`) 80/80. V obou je každý profil ROZPRACOVÁNO. V tomto starším snímku byly u všech osmi Grand Slamů otevřené T/H/E/R/B. Pro US Open 1990 viz pozdější revizi níže. Pro ročníky 1990–1991 audit nedoložil schválený produkční převod. |
| Podpůrné podklady | [#1891](https://github.com/Jasmetk0/squash-tour-beta/pull/1891) pokrývá 75 výskytů ATP Tour 1990 a má testovací průchod Frankfurtu. [#1904](https://github.com/Jasmetk0/squash-tour-beta/pull/1904) a [#1906](https://github.com/Jasmetk0/squash-tour-beta/pull/1906) pokrývají plošně roky 1991–2019 a samostatně detail roku 2019. [#1903](https://github.com/Jasmetk0/squash-tour-beta/pull/1903) drží oddělenou inventuru Grand Slamů a výzkumný kandidát AO 2025. Pravidla v #2027, #2028 a #2030 jsou podpůrné. ITF a další okruhy (#2026) a Challenger (#2029) jsou mimo produkční rozsah Masteru v90. |
| Uložené zdroje a plán | Na `buuk` funguje práce s historickým ATP Tour zdrojem, uloženým náhledem kalendáře a moderními sportovními profily (#1763, #1888, #1926). [Průvodce #1877](https://github.com/Jasmetk0/squash-tour-beta/pull/1877) je otevřený. [Chromium](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46050413638) na `6da569c5` proti `29784d51` prošlo od vytvoření ATP Earth Runu přes explicitní Save Earth a Tour po W52 náhled Dallasu. Společný setup ATP Tour + Grand Slamy a ověření proti aktuálnímu základu zůstávají otevřené. |
| Skutečná hra a obnova | Sloučený [#1763](https://github.com/Jasmetk0/squash-tour-beta/pull/1763) (`948d7306`) uvádí reálné HTTP/SQLite průchody ATP Finals a Next Gen 2025, každý s 15 zápasy, body podle formátu, Save a restartem. [Draft #1894](https://github.com/Jasmetk0/squash-tour-beta/pull/1894) uvádí na `09255b76` skutečných 12 Q a 31 Main zápasů Dallasu, publikaci bodů W07, Save a obnovení. Nativní knockout z tohoto Draftu čeká na integraci sdíleného runtime, Fast CI na tomto commitu skončilo chybou. Otevřená zůstává celá akceptační cesta 1990 → 1991 → W01 1992. |

### První otevřená edice

**Adelaide 1990 (`brisbane`)** sdílí první týden s Wellingtonem. Adelaide je první položka v pořadí inventury roku 1990. [Profil #2012](https://github.com/Jasmetk0/squash-tour-beta/blob/ed67883a58459f42a4357d7e6e6be5c2849b682a/docs/data/tennis_research/seasons/1990/profiles/brisbane.md) dokládá I a Z, u T/H/E/D/R/B/P zůstávají blokující mezery. [#1891](https://github.com/Jasmetk0/squash-tour-beta/pull/1891) mapuje archivní okno Main 1.–7. ledna na W01 při offsetu 1. Kvalifikační termín a případný přesah před start Runu jsou otevřené. Profil rozlišuje pozorovaný hlavní los, kandidátní Q geometrii a podmíněnou bodovou tabulku. [#2028](https://github.com/Jasmetk0/squash-tour-beta/pull/2028) vede dobový předpis ATP 1990 jako chybějící podklad.

Tennis Australia eviduje [program Adelaide 1990, 2012.219](https://victoriancollections.net.au/items/542cc4979821f5030c911067). Pro doložení nominálního plánu je potřeba ověřit předturnajový rozpis, termíny a los kvalifikace a další potřebné stránky přímo v tomto svazku. [Dobový předpis ATP Tour 1990, 2012.656](https://victoriancollections.net.au/items/542cc4f39821f5030c91188b) je samostatný cíl pro pravidla a bodové tabulky. Oba záznamy dokládají existenci fyzických dokumentů. Převod zůstává ve stavu čeká na podklady.

## Kontrola vazeb a vstupů 12. prosince 2026

Výchozí [buuk `674e17ef`](https://github.com/Jasmetk0/squash-tour-beta/commit/674e17efc7ad745eba161169dca327fdcbaa6633). Ověřeno proti souborům v [#2012 `8898c834`](https://github.com/Jasmetk0/squash-tour-beta/commit/8898c83474ef5fac3ac2c5f6d1ed578b0d92a02b), [#2011 `30d3ac05`](https://github.com/Jasmetk0/squash-tour-beta/commit/30d3ac0566b5adaee4bbcdfe769518279d105aa8), [#1891 `e9a90f3e`](https://github.com/Jasmetk0/squash-tour-beta/commit/e9a90f3ed344ee3321c181ab42a29214c957f14d), [#1904 `82325457`](https://github.com/Jasmetk0/squash-tour-beta/commit/82325457c2398796fd8cbdf65f49357d6a3ddf8d) a [#2028 `664de24f`](https://github.com/Jasmetk0/squash-tour-beta/commit/664de24f6d9d1d42d5b520db828746203df88e4d). Vycházíme z uložených podkladů. Kontrola nepřidává nový sběr z externích databází ani nové ověření bajtů originálů.

**Přístup a oprávnění.** GitHub hlásí veřejný repozitář. Work a vlastník musí prověřit stávající veřejnou dostupnost historických dat včetně větví a artefaktů podle [licenční brány](TENNIS_DATA_RIGHTS_RELEASE_GATE.md). Oprávnění k distribuci zůstává nevyřešené. Nastavení přístupu zůstalo beze změny.

### Rozsah a skutečné zdroje enginu

- Sjednocení cest profilů z #1919 a 33 sezonních PR pro 1990–2022 po odstranění duplicit dává 2 553 klíčů. Roky 2023–2026 jsou v #1919. Pro #1972 a #1973 je doložena validace na push ([2012](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46931959931), [2013](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46929884356)), na těchto hlavách chybí výsledek události pull_request. Seznam cest neprokazuje správnost každého profilu.
- Základ #1919 eviduje pro 2020 a 2021 jen 13 a 7 nekonaných edic. Sezonní větve evidují 38 a 12 vedle 32 a 62 uskutečněných. Viz kontrola níže. U Next Gen 2026 je statický štítek BUDOUCÍ vzhledem k uloženému oknu 9.–13. 12. už zastaralý. Ověřit aktuální stav z povoleného podkladu před změnou klasifikace.
- Všechny položky 1990 a 1991 mají profil a záznam mezer. Devět sloupců po přepočtu odpovídá tabulce níže. Zůstává 159 rozpracovaných profilů. Doloženo včetně položek s výhradou (✓*) je 160 ze 711 oblastí ročníku 1990 a 161 ze 720 v roce 1991. Oblast E zůstává otevřená u všech 159 edic.
- Pro všech 151 výskytů ATP souhlasí stabilní ID, kategorie a začátek i konec kalendářního okna mezi sezonní inventurou, podklady #1891/#1904 a zdroji [adaptéru](https://github.com/Jasmetk0/squash-tour-beta/blob/674e17efc7ad745eba161169dca327fdcbaa6633/src/beta_engine/application/atp_historical_calendar_adapter.py). Kontrola zahrnula `series.json`, `category.json`, `seasons_1990_2026.json`, `calendar_dates_v1.json` a `calendar.json`. Katalog `squash_sporting_profiles_v1.json` verze 6 má 23 profilů pro 2024–2025 a žádný pro 1990–1991.
- Osm oken Main Grand Slamů odpovídá [testovacím datům #2073](https://github.com/Jasmetk0/squash-tour-beta/blob/386882e4699ecad9178f9f0f5c4bea88a38a313d/tests/api/test_atp_1990_reference_run_setup.py). Tento test používá samostatný zdroj. Není dokladem produkčního převodu, kvalifikace ani odehrání osmi edic.

Úspěšné běhy [1990](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48957670451) a [1991](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48957064327) zahrnují po sedmi testech registru a validaci. Fast CI obou sezon prošlo. [CI opravy #1904](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48956837456) zahrnuje [čtyři úspěšné regresní případy](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48956837456/job/150577009302) pro vazby, pořadí vstupů a ročníky bodových podkladů.

### Stav sezon podle validace profilů

U každé větve ověřen `source_commit` z výstupu `TENNIS_RESEARCH_STATE` úspěšného jobu `validate`. Pro roky 1990–2022 se započítává pouze příslušný rok z jeho sezonní větve. Roky 2023–2026 pocházejí z #1919. Celkem je **584 z 2 553 profilů (22,9 %) označeno HOTOVO**, zbylých **1 969** je rozpracovaných. Jde o součet stavů na oddělených větvích. Validátor ověřuje formát a konzistenci evidence. Správnost každého historického tvrzení, oprávnění k použití, schválení převodu i hratelnost se ověřují samostatně.

<details>
<summary>Jednotlivé ročníky a přesné běhy validace</summary>

| Ročník | PR a ověřený commit | HOTOVO | ROZPRACOVÁNO |
| --- | --- | ---: | ---: |
| 1990 | [#2012 `a706c708`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48961739459) | 0 | 79 |
| 1991 | [#2011 `95a2ff2a`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48959588648) | 0 | 80 |
| 1992 | [#2009 `6163fedb`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47556224693) | 0 | 82 |
| 1993 | [#2010 `fde5bc55`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47560762812) | 0 | 88 |
| 1994 | [#2008 `c64706da`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47561399334) | 0 | 89 |
| 1995 | [#2001 `52ab5523`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47515737977) | 0 | 84 |
| 1996 | [#1999 `1ae1e871`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47505332722) | 0 | 82 |
| 1997 | [#2003 `c934c792`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47515677236) | 0 | 79 |
| 1998 | [#2002 `6476ab9e`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47509901561) | 0 | 78 |
| 1999 | [#2000 `bdc5d1ff`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47390088525) | 0 | 70 |
| 2000 | [#1998 `c658625a`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47388578823) | 0 | 69 |
| 2001 | [#1997 `8da65a7d`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47387360009) | 0 | 69 |
| 2002 | [#2007 `65d37f80`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48958300188) | 0 | 66 |
| 2003 | [#1995 `824219cc`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47504853439) | 0 | 67 |
| 2004 | [#1993 `6f0fd2e4`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47383818238) | 0 | 67 |
| 2005 | [#1994 `25e538c5`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47384473938) | 0 | 67 |
| 2006 | [#1996 `14cd6071`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47408352555) | 17 | 50 |
| 2007 | [#1978 `ef0248c8`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47350699583) | 1 | 65 |
| 2008 | [#1977 `45be11d0`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47350371542) | 2 | 63 |
| 2009 | [#1976 `69a7e280`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47349275459) | 0 | 65 |
| 2010 | [#1974 `a80c53ea`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46931332071) | 0 | 65 |
| 2011 | [#1975 `9fe02d83`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46933335838) | 0 | 65 |
| 2012 | [#1972 `3a1393bb`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46931959931) | 7 | 58 |
| 2013 | [#1973 `5e097612`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46929884356) | 17 | 48 |
| 2014 | [#1971 `93027ce7`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46928435741) | 0 | 64 |
| 2015 | [#1968 `2fc98f29`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46934053155) | 15 | 51 |
| 2016 | [#1969 `8dee98dd`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46940422107) | 54 | 12 |
| 2017 | [#1965 `dc39fe67`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46713354028) | 27 | 41 |
| 2018 | [#1964 `dbf9c045`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46711036094) | 42 | 26 |
| 2019 | [#1966 `2cd28e4c`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46711974829) | 60 | 7 |
| 2020 | [#1963 `bab814ee`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48959702573) | 31 | 1 |
| 2021 | [#1962 `8b6f55cf`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48959862944) | 7 | 55 |
| 2022 | [#1961 `9597949e`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48959867491) | 68 | 1 |
| 2023 | [#1919 `c1e8a67f`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46645001656) | 62 | 4 |
| 2024 | [#1919 `c1e8a67f`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46645001656) | 65 | 1 |
| 2025 | [#1919 `c1e8a67f`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46645001656) | 60 | 1 |
| 2026 | [#1919 `c1e8a67f`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46645001656) | 49 | 10 |
| Celkem | 37 sezon | 584 | 1 969 |

</details>

### Termíny a návaznost na další sezony

U [US Open 1990](https://github.com/Jasmetk0/squash-tour-beta/blob/8898c83474ef5fac3ac2c5f6d1ed578b0d92a02b/docs/data/tennis_research/seasons/1990/profiles/grand_slam_us_open.md) se uzavírá jen T. Dobový předturnajový záznam AP z 21. 8. uvedený v Z vymezuje mužskou kvalifikaci 22.–25. 8. a Main 27. 8.–9. 9. Přesná okna kol a přestávek patří do H a zůstávají otevřená. Změna vychází z již evidovaného dokladu. U New Havenu 1990 zkontrolovat položku 82 katalogu Dockery proti samotnému plakátu. U Finals 1991 odlišit skutečné výsledkové okno od předturnajového plánu.

Rozšířená kontrola párovala podle ročníku a stabilní série všech 2 407 datovaných výskytů kalendáře ATP s inventurami. Všechny mají shodné datum začátku a konce. U 2 338 lze porovnat i ID výskytu, kategorii a obě data s #1891, #1904 a [#1898](https://github.com/Jasmetk0/squash-tour-beta/commit/50824dd4c47e713f24a54da14f86d91c190bfd2b). V porovnatelných polích nebyl nalezen rozdíl. Tato kontrola odhalí nesoulad mezi soubory, historická správnost vyžaduje samostatný důkaz.

- V #1898 má rok 2020 samostatné záznamy fází pro 16 z 29 ATP a rok 2021 pro 58 z 58 ATP. Rok 2026 s 56 kalendářními výskyty ATP je mimo rozsah tohoto srovnání fází.
- V [#1903](https://github.com/Jasmetk0/squash-tour-beta/commit/4174cc9993f155c5f30178fb9b1e6f4de219004c) obsahuje pole `inventory` všech osm ročníků Grand Slamů 1990–1991 se shodnými okny Main a počátečními týdny pro offset 1. Data Q v těchto osmi položkách chybějí. Převody neprovádět automaticky.
- Všech 24 identit ATP v `known_not_held_series_ids` má odpovídající statický záznam. Tento výčet pokrývá jen část nekonaných ročníků. Wimbledon 2020 je samostatný záznam Grand Slamu.

### Kontrola kalendářů 2020–2022 ze dne 12. 12. 2026

| Zdroj | Profily | Nekonané v #1919 | Nekonané v sezonní větvi | Rozsah kontroly |
| --- | ---: | ---: | ---: | --- |
| [#1963 `bab814ee`](https://github.com/Jasmetk0/squash-tour-beta/commit/bab814eecb8d4c58b2ab57f85cc6dc0d8eef38e2) | 32 | 13 | 38 | 29 ATP, 3 GS, zrušený Wimbledon zvlášť. Opraven odkaz na US Open v profilu Cincinnati. |
| [#1962 `8b6f55cf`](https://github.com/Jasmetk0/squash-tour-beta/commit/8b6f55cfb3d9924e05946efef2552f497322301c) | 62 | 7 | 12 | 58 ATP, 4 GS. Doplněny Auckland, New York, Pune, Marrakech a Libéma Open. |
| [#1961 `9597949e`](https://github.com/Jasmetk0/squash-tour-beta/commit/9597949e303f6de6448af0fc6164411bc193e5b5) | 69 | 4 | 5 | Cílená kontrola návazností a inventury. Auckland 2022 doplněn podle historické řady v profilu 2023. |

**Při integraci** sloučit inventury po dvojicích rok a stabilní ID. Všechny tři větve mají vlastní součet v `baseline/inventory-intro.md`. Přepočítat ho jednou pro sjednocený obsah. S Bangalore 2008 vychází 1 + 38 + 12 + 5 = **56 známých nekonaných** (55 ATP a Wimbledon) a 2 675 řádků včetně 64 budoucích a 2 předběžných v dosavadním soupisu. Počet historických profilů zůstává 2 553. Úplnost všech původně ohlášených sezonních kalendářů zůstává otevřená, zejména osud Japan Open v Tokiu 2021. U mezer v historických řadách doplnit z povolených pramenů datum rozhodnutí a původní plán. Z nekonání samotného neodvozovat důvod.

U 94 dvojic profil a otevřené položky za 2020–2021 byla zkontrolována vazba na inventuru a sloupce I/T/H/E/D/R/B/P/Z. Roku 2020 zůstává otazník v H u Australian Open. V roce 2021 jsou počty otazníků v témže pořadí **0 / 2 / 5 / 55 / 0 / 12 / 2 / 6 / 0**. Jde o kontrolu evidovaných stavů. Žádná další oblast se tím neuzavřela. Ve všech 31 vyřazovacích profilech roku 2020 odpovídají nominální součty počtům příjemců násobeným sazbami jednotlivých kol. Kontrola částek nepotvrzuje jejich zdrojovou správnost.

- Pro všech 87 uskutečněných ATP sedí stabilní ID, kategorie a obě archivní data s referencí. V #1898 chybí pro rok 2020 záznamy fází u `almaty`, `atp_finals`, `brussels`, `cologne_1_2020`, `cologne_2_2020`, `hamburg`, `kitzbuhel`, `paris_masters`, `rome`, `sardinia_2020`, `sofia`, `st_petersburg` a `vienna`. Všech 13 má vlastní profil. Při další kontrole začít Kitzbühelem a Římem, oddělit plán a odehrané dny.
- U 70 ze 74 záznamů fází má #1898 kvalifikační geometrii. Počet kol a postupů souhlasí s profily. Porovnání dnů Q se liší v Antalyi a Ženevě 2021, kde odklady zasáhly do původních oken. V Lyonu (`lyon_old`) souhlasí skutečné dny, revize předturnajového plánu zůstává otevřená. Zbylé čtyři případy jsou obě Finals 2021 a dvě Melbourne ATP 250 se zrušenou Q.
- U [Great Ocean Road Open](https://github.com/Jasmetk0/squash-tour-beta/blob/8b6f55cfb3d9924e05946efef2552f497322301c/docs/data/tennis_research/seasons/2021/profiles/melbourne_1_2021.md) zachovat vazbu na Adelaide přes ATP 8998 při odlišných interních klíčích. Dvě souběžné Melbourne ATP 250 mají samostatné identity. V letech 2021 a 2022 u klíče `hangzhou` patří nekonaná edice do Zhuhai.
- Ze všech osmi záznamů GS v #1903 je sedm uskutečněných. Při porovnání s profily využít u AO 2020 `actual_mens_final_evidence`, protože konec archivního okna zahrnuje další pondělí. U US Open 2020 chybí Q z rozhodnutí pořadatele. U AO 2021 evidovat zvlášť mužskou Q v Dauhá a Main v Melbourne. Roland Garros v obou letech porovnávat s revidovaným plánem.

### 1990 — pozorované vstupy a nasazení

U 75 výskytů #1891 souhlasí součet značek včetně neoznačených s počtem různých účastníků. Frankfurt se skupinami se posuzuje zvlášť. Pro zbývajících 74 losů použít `secondary_match_dataset_reconciliation_2026_11_26.rows` podle `occurrence_id`, nikoli souhrn rozdílů starších přepisů uvnitř #1891. Vstupní štítky Main se sčítají jednou za účastníka. Nasazení je druhá vlastnost, BYE je volná pozice. Chybějící značka nedokládá DA ani nulovou rezervu PR.

| Kontrola proti profilům #2012 | Výsledek |
| --- | --- |
| 71 porovnatelných rozpadů | 42 stejných součtů, 29 s rozdílem. Shoda počtů neprokazuje stejné osoby. Pro Queen’s Club použita varianta EN se čtyřmi WC. U DE zůstává otevřená pátá WC u nasazeného č. 3. |
| Q a WC | Počty Q se shodují v 71 případech. U Monte Carla podle jednotlivých pozic, hlavička se liší. WC se liší v 25 případech, z toho ve 24 je jich v profilu více a v Monte Carlu méně. Starší srovnání uvnitř #1891 uvádí 21 rozdílů WC. Navíc jsou tu Estoril, Itaparica, Janov a Memphis. |
| LL a SE | LL se liší v Båstadu a Tokiu. SE jsou v pěti profilech navíc (`eastbourne`, `kitzbuhel`, `rome`, `singapore_march_1992`, `sydney_2019`). Tři z těchto rozdílů se překrývají s WC. |
| Tři neúplné rozpady | San Marino a Toulouse nemají přiřazení u jednotlivých hráčů, São Paulo má rozpor u LL č. 7. Nepřevádět chybějící údaje na nuly. |
| Nasazení | Ve 13 edicích chybí celkem 16 čísel proti počtu nasazení v #1891. Každý profil a jeho otevřená položka nyní odkazují na kontrolu. Priorita pro revizní losy je Båstad č. 5, San Francisco č. 7, Rosmalen č. 7 a Sydney Indoor č. 11 a 14. Absence čísla v datech sama neprokazuje odstoupení. |

### 1991 — souběžné turnaje a dvojí značení

- Ve všech 80 profilech zkontrolovány části E a D. Z 76 výskytů ATP má #1904 u 66 geometrii Main, u 55 počet nasazení a jen u dvou současně počet Q a WC (Auckland a Moskva). Oba odpovídají značkám v profilech. Velikost kvalifikačního losu tento soubor neuvádí u žádného výskytu. Pro 1991 zde chybí celoroční rozpad vstupů srovnatelný s #1891.
- Čtyři opravené vazby zdrojů zasáhly šest řádků. Milán patří k `sofia`, Palermo k `palermo`. Únorové Guarujá a zářijové Brisbane po odebrání cizího zdroje nemají v #1904 náhradní ověření. U Berlína a Tokyo Indoor byly podklady prohozené. Berlín má 32 hráčů bez BYE, Tokio 48 hráčů a 16 BYE. Po opravě odpovídá geometrie všech 66 dostupných podkladů profilům.
- V části E je dohledatelných nejméně 28 případů souběhu WC a nasazení v 18 edicích včetně sporných. Cincinnati má doklad pořadatele, Řím navíc dobový doklad o počtu přidělených WC. U San Marina, Schenectady a Washingtonu zůstává rozpor mezi přepisy. U Manchesteru (`eastbourne`) a Memphisu (`rio`) prověřovat také souběh Q s nasazením. Umag potřebuje revizi Q proti LL, Newport porovnání hlavičky s pozicemi a náhradami.
- Memphis 1991 v #2028 souhlasí s oběma pracovními scénáři pro finalistu v #2011. Při bonusu 48 vychází 164 + 48 = 212 nebo 135 + 48 = 183. Čistý přírůstek 186 sám neurčuje použitý sazebník. Pro ověření chybí bodový rozpad včetně případně vytlačeného výsledku a definice finančního pásma.

### Oprava #1904 a další technické ověření

Kontrola všech 1 943 řádků z let 1991–2019 proti sezonním inventurám odhalila 19 nesprávných vazeb v devíti letech. Oprava se týká 28 řádků, devět zůstalo bez srovnávacího zdroje. Přesunul se vždy celý doklad včetně geometrie, revizí, otisků a sporu o datum. Množina 1 684 přiřazených dokladů včetně četností zůstala zachována. Záznam mezery v bodování nově odkazuje na příslušnou sezonu. Dříve 1 880 starších řádků odkazovalo na rok 2019. Bodové sazby tím nejsou ověřeny.

[#2094 `5c3952ad`](https://github.com/Jasmetk0/squash-tour-beta/commit/5c3952ad332dbf407fc7d0e15dec9f8e835dd592) má [úspěšné Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48950218497). Přepočet kalendáře na buuk potvrdil 28 výskytů přes hranici roku včetně Adelaide a Wellingtonu 1991. Kód této opravy dosud není součástí ověřeného buuk.

[#2059 `c3ec2828`](https://github.com/Jasmetk0/squash-tour-beta/commit/c3ec2828c1424247ee28c60c01062e37b7ccee70) prošel [prvním přechodem](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48838266561). [#2064 `3cc1848f`](https://github.com/Jasmetk0/squash-tour-beta/commit/3cc1848fefd0217b0a49ccda8a2275bd904db2eb) a [#2074 `a21abd06`](https://github.com/Jasmetk0/squash-tour-beta/commit/a21abd063af5848e1d7f5993bd12841c1f58d041) nadále končí při prvním Inspectu po obnovení W01 1991 ([dvě sezony](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48853148904), [diagnostika](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48868833855)). Diagnostika uvádí 120,122 s do timeoutu a zachytila ověřování historie a výpočet otisku balíčků. Výkon a vícetýdenní návaznost Q/Main v [#2079 `8b50026f`](https://github.com/Jasmetk0/squash-tour-beta/commit/8b50026fe7c785cd5e1c5200420206530de4bfe8) a [#2089 `0851a240`](https://github.com/Jasmetk0/squash-tour-beta/commit/0851a2407ee50b101ee6daf1fa0944df79518362) koordinuje hlavní Work. W01 1992 a úplné odehrání obou sezon zůstávají bez důkazu.

**Doplnění pro hlavní Work 12. 12. 2026.** [#2097 `9d378977`](https://github.com/Jasmetk0/squash-tour-beta/commit/9d37897799cd5891af2baf410fc3d824aa106a81) má v [párovém běhu A/B/B/A](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48956995585/job/150577219074) na 1990/W05 medián prvního Inspectu 15,813 → 10,182 s (−35,6 %). Všechna čtyři měření mají stejný otisk odpovědi. Pro kontrolu překážky po W52 sledovat [samostatný běh W01 1991](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48957659025/job/150579323467) se stejným limitem 120 s. Při zápisu ještě běžel. I po úspěšném prvním čtení ověřit zvlášť dokončení #2064 včetně expirace Best 14 do W01 1992. Výkonovou změnu nadále koordinuje hlavní Work.

**Další postup.** Začít čtyřmi spornými seznamy nasazení 1990 výše. V roce 1991 prioritně dohledat původní nebo revidované losy pro Umag, Newport a souběhy WC a nasazení. Současně zachovat odděleně I/T/H/E/D/R/B/P/Z a právní stav. Ke schválení ani importu produkční edice tento krok nevede.

### Wimbledon 1990–2002 a další hledání dobových dokumentů

Revize 12. 12. 2026 navazuje na výše uvedený stav. [Pravidla #2028](https://github.com/Jasmetk0/squash-tour-beta/blob/c33a162fa71dbf8ee829e929ca1c459911296130/docs/data/tennis_research/season_rules/1990-2002/entry_acceptance_audit.md) propojují podklady všech 13 edic s přesnými sezonními profily. V [roce 2002 #2007](https://github.com/Jasmetk0/squash-tour-beta/blob/65d37f80127e306d460850382a2e34c8a5e6e0e3/docs/data/tennis_research/seasons/2002/profiles/grand_slam_wimbledon.md) byla opravena klasifikace Q3. Zápas na tři vítězné sety odpovídal standardu. Výjimky při dešti 1993, 1997 a 1998 jsou uložené odděleně od nominálu. Tři kontroly pozic Q/WC/LL (1990, 1991, 1994) neukázaly duplicitní pozici. Souběh postupu a chybějící či sporné značky v letech 1995 a 1996 dál vyžaduje revidované losy. Žádné nově uzavřené oblasti ani schválené převody.

Další pátrání má cílit na konkrétní dokumenty. Pro Adelaide 1990 ověřit, zda existuje přístupná stránka programu s původními termíny a strukturou kvalifikace. Pro ATP 1990 a 1991 získat přesné vydání a strany předpisu pro bonusy, nahrazení výsledku v Best 14 a rozhodný žebříček. Katalogový záznam identifikuje dokument, bez jeho obsahu nelze převzít pravidlo. Před systematickým získáváním obsahu ověřit oprávnění podle licenční brány.

### Předání tří rešerší 1990–1991 dne 12. 12. 2026

Kontrola se týká 33 různých edic. U osmi Grand Slamů z let 1990–1991 jsme porovnali zprávu s profily a otevřenými otázkami. U dalších 14 turnajů ATP jsme prověřili sporné vstupy a nasazení. U jedenácti dalších Wimbledonů 1992–2002 šlo jen o sazby. Zprávy slouží k hledání rozporů, zejména tam, kde čerpají ze stejných sekundárních pramenů jako profily.

- **[Wimbledon 1990, #2012](https://github.com/Jasmetk0/squash-tour-beta/blob/a706c708118035f713a5ff8aef96fca8410e767c/docs/data/tennis_research/seasons/1990/profiles/grand_slam_wimbledon.md).** Opraveny tři částky za prohru v kvalifikaci. Mužský Main i Q jsou v kompendiu 2019 na s. 308, ženská tabulka na s. 313 byla použita omylem. Model Q vzrostl z 85 520 na 110 400 GBP. Zkontrolováno všech 143 sazeb proti [pravidlům](https://github.com/Jasmetk0/squash-tour-beta/blob/444c982508e3b2c8cc56948be81863e07685d70f/docs/data/tennis_research/season_rules/1990-2002/wimbledon_prize_money_1990_2002.md) a přepočteno 26 součtů pro 13 ročníků. Po opravě žádná neshoda. Skutečné vyúčtování LL a úspěšných kvalifikantů zůstává otevřené.
- **Ostatní Grand Slamy.** Pět úplných přepisů ze zprávy (Main všech čtyř turnajů 1990, Wimbledon 1991 a u obou Wimbledonů rovněž Q) se po opravě shoduje v 46 ze 46 částek s profily. Těchto 46 zahrnuje i 22 z předchozí kontroly. Model Main při obsazení 128 míst používá váhy 1, 1, 2, 4, 8, 16, 32 a 64 od W po R128. Australian Open 1990 dává 1 694 400 AUD, US Open 1990 dává 1 914 672 USD. U Roland-Garros 1990 trvá rozdíl 2 034 000 proti 2 026 400 USD. Ověřit World of Tennis 1991, s. 75. Plán 104 + 8 + 16 z Paříže 1991 nelze přenést na rok 1990. U US Open 1990 ponechat devět oznámených Q WC a jen osm dohledaných jmen odděleně.
- **[Vstupy #2028](https://github.com/Jasmetk0/squash-tour-beta/blob/444c982508e3b2c8cc56948be81863e07685d70f/docs/data/tennis_research/season_rules/1990-2002/entry_acceptance_audit.md).** Kontrola sedmi případů v každém roce včetně oprav v [předávce #2012](https://github.com/Jasmetk0/squash-tour-beta/commit/b0191d96c035740f37ca0810a3390cc1c47ed1eb). Båstad č. 5 a Rosmalen č. 7 zůstávají bez identifikace. Manchester 1991 dokládá souběh Q a nasazení č. 2. Při dalším porovnání sledovat konkrétní pozici, původní a revidovaný los a zvlášť vstupní status.
- **[Bodové tabulky](https://github.com/Jasmetk0/squash-tour-beta/blob/444c982508e3b2c8cc56948be81863e07685d70f/docs/data/tennis_research/season_rules/1990/points.md) a [Memphis](https://github.com/Jasmetk0/squash-tour-beta/blob/444c982508e3b2c8cc56948be81863e07685d70f/docs/data/tennis_research/season_rules/1990-2002/ranking_calendar_expiry_audit.md).** Shoda 24 + 41 řádků a deseti bonusových intervalů při kontrole přepisu. Dvanáct dalších návrhů MD64 pro rok 1990 čeká na ověření. U Sticha kombinace 155 a 212 v modelu s jediným připsáním a jedinou expirací předpovídá 969 místo 959 bodů k 4. 3. 1991. K rozlišení příčin hledat i výsledky mimo započtených čtrnáct.

[Validace #2012](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48961739459) a [validace #2028](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48961919729) prošly po sedmi testech, obě Fast CI uspěly. V šesti profilech změněných od předchozího přepočtu roku 1990 jsou stavy všech devíti polí beze změny. Rok 1991 zůstává na stejném SHA. V této dávce **0 nově uzavřených oblastí a 0 převodů**. U samotné ATP 1990 zůstává 151 z 675 polí bez otazníku. Výsledek druhé sezony nadále vyžaduje samostatný důkaz.

### Přepočet oblastí všech edic 1990–1991

Spárováno všech 159 stabilních ID z inventur s profily a samostatnými záznamy otevřených položek. Rozsah je připnutý na [1990 `a706c708`](https://github.com/Jasmetk0/squash-tour-beta/tree/a706c708118035f713a5ff8aef96fca8410e767c/docs/data/tennis_research/seasons/1990) a [1991 `95a2ff2a`](https://github.com/Jasmetk0/squash-tour-beta/tree/95a2ff2a8affc3246153e9d7121b678bb65aeb86/docs/data/tennis_research/seasons/1991). Všech 159 profilů má alespoň jeden odkaz na zdroj a u každého jsou evidovány mezery. Při původní kontrole se všech sedm součtů výslovně zapsaných jako sčítání celých čísel aritmeticky shodovalo. Historická správnost jednotlivých hodnot vyžaduje kontrolu proti příslušnému zdroji.

| Povinná oblast s otevřenou položkou | 1990 (79) | 1991 (80) |
| --- | ---: | ---: |
| I — identita a místo/povrch | 1 | 3 |
| T — nominální termíny Main a Q | 77 | 79 |
| H — předturnajová okna kol a přestávky | 79 | 80 |
| E — vstupní kvóty, uzávěrky a losování | 79 | 80 |
| D — geometrie losu Main a Q, nasazení a postupy | 78 | 78 |
| R — dobový sportovní předpis | 79 | 80 |
| B — dobové body a výjimky | 79 | 80 |
| P — nominální odměny a výjimky | 78 | 79 |
| Z — zdrojová opora v požadované míře | 0 | 0 |

**Aktualizace po kontrole změn v 5 + 7 profilech.** [Casablanca 1990](https://github.com/Jasmetk0/squash-tour-beta/blob/ec8fd0709d11ce861aef2a79008e2ff85d97a4ac/docs/data/tennis_research/seasons/1990/profiles/marrakech.md) v #2012 nově splňuje Z podle dobové dubnové reportáže. Podklad neuzavírá termíny, rozpis, vstup, los, pravidla, body ani odměny. Bez otazníku je nyní 161 ze 711 polí pro rok 1990 a 161 ze 720 pro rok 1991, celkem **322 z 1 431** včetně položek s hvězdičkou. Všech 159 profilů má dosud mezery.

[Pravidla 1991](https://github.com/Jasmetk0/squash-tour-beta/blob/04dee8edd447de5dc8b357351fdc5a57f709f30f/docs/data/tennis_research/season_rules/1991/points.md) v [#2028 `04dee8ed`](https://github.com/Jasmetk0/squash-tour-beta/commit/04dee8edd447de5dc8b357351fdc5a57f709f30f) převzala zpřesnění z [Frankfurtu 1991](https://github.com/Jasmetk0/squash-tour-beta/blob/95a2ff2a8affc3246153e9d7121b678bb65aeb86/docs/data/tennis_research/seasons/1991/profiles/atp_finals.md). Čtyři složky doložené dobovou zprávou podle auditu #2011 vysvětlují všech osm jednotlivých odměn a 2 225 000 USD v součtu. Rozdíl 25 000 USD proti deklarovanému fondu nelze vyřešit jiným rozdělením dvanácti skupinových výher. Ponechat otevřené 91-O05 a 91-O09 včetně pravidel rezerv, odstoupení a úplné finanční tabulky. [Validace pravidel](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48960119663).

Kód s otazníkem znamená alespoň jednu otevřenou položku v oblasti. V řadě profilů už existuje dílčí dobový důkaz. Vstupní kvóty či sazby doložené pro sousední ročník nestačí k uzavření edice.

| Potřebný dobový doklad | Ověřená stopa | Co v ní konkrétně ověřit |
| --- | --- | --- |
| Přehled ATP Tour 1990 | [Evans, Year One, OBNB GB9308984](https://obnb.uk/p10088706-the-atp-tour-year-one-1990-the-official-illustrated-guide-to-the-77-tournaments-in-the-new-atp-tour-with-the-full-results), ISBN 0747509123. | Obsah a strany pro jednotlivé turnaje, zejména identifikaci, výsledky, případné Q losy a finanční tabulky. Porovnat rozsah knihy se sezonní inventurou. |
| Přehled ATP Tour 1991 | [Evans, Year Two, CiNii BA48771342](https://ci.nii.ac.jp/ncid/BA48771342), ISBN 0747511284, Kóbe Shōin University, exemplář 11119513. | Stejné ověření pro druhý ročník. Bibliografický popis uvádí 78 turnajů. Rozsah porovnat s inventurou. |
| Ročenky ITF | [World of Tennis 1991](https://openlibrary.org/books/OL14874076M/World_of_tennis.) a [World of Tennis 1992](https://openlibrary.org/books/OL14874079M/World_of_Tennis.). | Vyžádat konkrétní strany odkazované v profilech. Ověřit původní měnu, oddělené Main/Q tarify, termíny a vydání. |
| Týdeník ATP z prvních měsíců 1990 | [ATP Tour International Tennis Weekly, Mannensha Collection PP504-028](https://www.lit.omu.ac.jp/hircha/s/mannensha/item/13544), katalogové okno 1.12.1989–11.5.1990. | Ověřit seznam dochovaných čísel a možnosti přístupu u Nakanoshima Museum of Art, Osaka. Priorita jsou znění pravidel, datum a hodnoty rankingu, výsledky a informace o nadcházejících turnajích. Obsah jednotlivých čísel ani úplnost řady katalog nepotvrzuje. |
| ATP a Grand Slam předpisy účinné v obou letech | [International Tennis Hall of Fame, Information Research Center](https://www.tennisfame.com/museum-and-grounds/information-research-center/library-collection) poskytuje archivní rešeršní službu. Fond konkrétních předpisů zbývá potvrdit. | Hledat přesné revize ATP Tour a ITF/Grand Slam, včetně příloh k bodům, bonusům, losům, náhradám a finančním třídám. |
| Dobové programy, losy a jednotlivé turnajové podklady | [Bud Collins Papers, Boston University](https://www.bu.edu/library/wp-assets/finding-aids/Collins-Bud-1244.pdf#page=159) eviduje tiskoviny k tenisovým turnajům. [Tennis Australia 2012.251](https://victoriancollections.net.au/items/542cc4a49821f5030c91123b) a [2012.273](https://victoriancollections.net.au/items/542cc4a99821f5030c911293) evidují příručky Australian Open. | Nejprve ověřit dostupná čísla, konkrétní strany, přístup a podmínky použití. Jednotlivé profily vedou další stopy ke konkrétním pořadatelům a místnímu tisku. |

## Výchozí parametry ATP Earth Runu 1990–1991

Pracovní konfigurace pre-alpha scénáře. Ověřeno na [`buuk fbf88d90`](https://github.com/Jasmetk0/squash-tour-beta/commit/fbf88d902d93ddc65d79f5fffc39987cef5f05d0) a porovnáno se zdrojovými ročníky a rozpracovanými PR.

| Parametr | Hodnota pro scénář | Stav a původ |
| --- | --- | --- |
| Svět | `atp_earth` | Existující World Package. Země a počáteční generovaná populace se připravují z příslušného světa. |
| Kalendář | `weeks_per_year: 52`, `season_start_year_week: 1`, `start_year: 1990`, `season_count: 3` | Tři roky konfigurace umožní otevřít W01 1992. Akceptace vyžaduje úplné sezony 1990 a 1991, explicitní Save a restart po prvním přechodu a pokračování do W01 1992. |
| Zdroj turnajů | Stávající ATP Tour + samostatný verzovaný zdroj Grand Slamů | Zachovat identitu a verze listových dokumentů obou zdrojů. Draft #1877 má ověřený průchod pro Earth a Tour na rozsahu 2024–2026. Pro společný import ATP Tour + Grand Slamy od roku 1990 zbývá integrační průchod. |
| Body a ranking | Kandidátní historické jádro **Best 14 v klouzavých 52 týdnech** pro 1990 i 1991 | Doloženo v režimu tehdejšího ATP v [rešerši #2028](https://github.com/Jasmetk0/squash-tour-beta/pull/2028). Přesné bodové tabulky, bonusy, povinné výsledky, rozhodování při rovnosti a výjimky se ověřují po ročnících. Je potřeba ověřit použití sezonní policy při setupu a po přechodu. |
| Počáteční Official Ranking | Otevřená volba předstartovního podkladu podle Masteru §9.1 | Počáteční hráče generuje engine. Případný předsezonní ranking potřebuje vlastní provenienci a pravidlo expirace. Zachovat kontinuitu rankingu do 1991. Listopadový year-end snapshot je samostatný milník publikace a sezona končí až po W52. |

### Kategorie a historické výskyty

Mapování čtyř ATP Tour kategorií bylo ověřeno v existujícím [Category zdroji](https://github.com/Jasmetk0/squash-tour-beta/blob/fbf88d902d93ddc65d79f5fffc39987cef5f05d0/config/reference_packages/atp_tour_1990_2026/category.json). Počty byly přepočteny z kalendářních výskytů a přiřazení Series v obou ročnících. Grand Slamy mají vlastní kategorii v [podkladech #1903](https://github.com/Jasmetk0/squash-tour-beta/pull/1903). Jde o počty historických výskytů v rozsahu scénáře.

| Dobová kategorie | Klíč zdroje | 1990 | 1991 |
| --- | --- | ---: | ---: |
| ATP World Series | `atp_world_series` | 53 | 54 |
| ATP Championship Series | `atp_championship_series` | 12 | 12 |
| ATP Championship Series, Single Week | `atp_championship_single_week` | 9 | 9 |
| ATP Tour World Championships | `atp_finals` | 1 | 1 |
| Grand Slam | `grand_slam` (samostatný zdroj) | 4 | 4 |
| **Celkem** | | **79** | **80** |

Category určuje dobovou příslušnost, Series identitu turnaje a Edition konkrétní ročník. Body se odvozují od účinného sezonního pravidla a parametrů edice, včetně finanční třídy a velikosti losu. Auckland a Sydney například mohou být ve stejné kategorii a stejném týdnu. Každý turnaj si zachovává vlastní Series, kalendář a sportovní profil. Pro uvedené ročníky používáme dobové názvy uložené na Category.

### Hranice pro první technické ověření setupu

- Při offsetu 1 je Adelaide a Wellington v sezoně 1991 ve W01. Archivní počátek obou je civilně 31.12.1990, což je ISO 1991/W01. Zachovat obě hodnoty.
- Kontrolní okna hlavní soutěže osmi majorů při offsetu 1 jsou v obou letech stejná: Australian Open W03–W04, Roland Garros W22–W23, Wimbledon W26–W27 a US Open W35–W36. Jde o ověřenou projekci krajních dnů z inventury #1903. K žádné z těchto edic tato kontrola nepřiděluje dny kvalifikace, sloty ani body.
- První ověřitelný technický řez je skutečný Admin průchod založením tohoto Runu a importem obou kompatibilních zdrojů přes Preview, Confirm a Save. Po restartu zkontrolovat shodné parametry Runu, verze zdrojů, příslušnost všech 159 výskytů ke kategoriím a uvedené hranice kalendáře. Schválení a odehrání jednotlivých edic se evidují podle postupu výše.

[Draft #2045](https://github.com/Jasmetk0/squash-tour-beta/pull/2045) ověřil první část setupu na commitu `20fffc74`. [HTTP/SQLite test](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48595342612/job/149327324500) prošel. Založil W52 Run 1990–1992, potvrdil a explicitně uložil ATP Earth i ATP Tour na stejnou Timeline, po restartu načetl shodné zdrojové snapshoty a ověřil příslušnost 151 ATP výskytů z let 1990–1991 ke čtyřem historickým kategoriím. Adelaide a Wellington s původním datem 31.12.1990 patří do W01 sezony 1991. Grand Slamy a odehrání sezon mají vlastní integrační akceptaci.

Rozšířený [HTTP/SQLite test](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48800539193/job/150037733473) v #2045 na commitu `afd9eb567c31b834dbcec87acc12df0a2b801c6c` prošel za 233,23 s. Na téže Timeline přes Preview, Confirm a explicitní Save přidal oddělený testovací Setup Grand Slamů s jednou kategorií, čtyřmi sériemi a osmi kalendářními výskyty. Po restartu načetl shodné verze a obsah všech zdrojů, ověřil reference mezi typy balíčků a načetl původní mapování 151 výskytů ATP Tour. Grand Slamy používají syntetickou fixture. Produkční balíček Grand Slamů, jeho mapování, výběr v Adminu a odehrání zůstávají otevřené.

### Grand Slamy 1990–1991 v projekci W52

| Série | 1990 | 1991 | Týdny obou sezon při offsetu 1 |
| --- | --- | --- | --- |
| Australian Open | 15.1.–28.1. | 14.1.–27.1. | W03–W04 |
| Roland Garros | 28.5.–10.6. | 27.5.–9.6. | W22–W23 |
| Wimbledon | 25.6.–8.7. | 24.6.–7.7. | W26–W27 |
| US Open | 27.8.–9.9. | 26.8.–8.9. | W35–W36 |

Data vycházejí z [archivní inventury #1903 na `4174cc99`](https://github.com/Jasmetk0/squash-tour-beta/blob/4174cc9993f155c5f30178fb9b1e6f4de219004c/config/reference_packages/grand_slams_1990_2026/calendar_evidence_v1.json#L709). Jde o archivní hranice hlavní soutěže. Termíny kvalifikace a nominální okna jednotlivých kol mají vlastní důkazy v profilech.

V [#2045](https://github.com/Jasmetk0/squash-tour-beta/pull/2045) test na commitu `8791c5491bbb97bc3982f7acc8ed3775c818f47b` čte po restartu uložené payloady všech osmi oken a promítá je stejným mapovačem jednotlivých výskytů, jaký používá ATP Tour, do ověřeného Run kalendáře. Samostatný přepočet všech osmi intervalů z dat v inventuře potvrdil tabulku. [Test HTTP/SQLite](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48812428692/job/150079858646) prošel za 277,29 s na integračním commitu `1158df6` proti `buuk 048a4f50`. [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48812428692) prošla.

Pro akceptaci Admin náhledu potřebuje Grand Slam zdroj vlastní čtení z přesné Saved revize a promítnutí na stejný Run Calendar. [Stávající čtení ATP Tour](https://github.com/Jasmetk0/squash-tour-beta/blob/048a4f50b0675b8a787eb81ef106f70e6cc9b389/src/beta_engine/application/atp_saved_snapshot_week_preview.py#L28) je svázáno s jeho Calendar balíčkem a celým katalogem 2 407 výskytů. Minimální integrační scénář pro koordinaci s Workem je po restartu zobrazit osm Grand Slam oken z jejich vlastních verzovaných listů, vrátit zachované původní termíny a týdny z tabulky a ověřit shodný výstup ATP Tour. Jde o požadavek na čtení kalendáře, bez udělení oprávnění založit sportovní edici.

[Draft #2050](https://github.com/Jasmetk0/squash-tour-beta/pull/2050) doplňuje samostatný HTTP náhled nad neměnnou Saved revizí. [Integrační test](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48816540832/job/150094570687) na commitu `bad7b99a` (integrační checkout `b6317c9` proti #2045) prošel za 293,72 s. Potvrzený, dosud neuložený Grand Slam zdroj API odmítlo. Po Save a restartu náhled vrátil osm oken z tabulky, identitu, verzi a otisk balíčku na stejném Run kalendáři jako 151 výskytů ATP Tour. [Chromium](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48819099570/job/150102741020) na commitu `2301663f` ověřil panel v Adminu ve zvolené větvi. Před Save zobrazil chybu bez tabulky. Po Save a restartu FastAPI a novém otevření v prohlížeči zobrazil všech osm oken, původní data, týdny W52 a verzi balíčku. Čtení ponechalo Working Draft shodný. Ověření používá interní referenční balíček pro archivní okna hlavní soutěže.

[Navazující Chromium scénář](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48829750114/job/150140618946) v #2050 na commitu `41760010` založil Run 1990/W52/3 sezony v běžném Adminu. Vybral Česko z ATP Earth, samostatně potvrdil a uložil World a celý ATP Tour zdroj v Adminu. Oddělený testovací Grand Slam zdroj byl potvrzen a uložen přes Package API. Po restartu zobrazil náhled 75 ATP Tour výskytů ročníku 1990, 76 ročníku 1991 a všech osm Grand Slam oken. Ověřil hranici Adelaide/Wellington v 1991/W01 a neměnnost Working Draftu. [Důkazní soubory](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48829750114/artifacts/16547267877)

[Draft #2066](https://github.com/Jasmetk0/squash-tour-beta/pull/2066) umožňuje v ATP Calendar Adminu vybrat soubor Grand Slam Setup JSON pro konkrétní Run a větev, zkontrolovat změny, potvrdit je do Working Draftu a samostatně uložit. [Chromium](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48854626501/job/150228921195) na `719192e8` (checkout `e759c95` proti #2050) ověřil vytvoření Runu, výběr Česka z ATP Earth, uložení ATP Tour i import Grand Slamů výhradně v Adminu. Špatný typ souboru byl odmítnut. Náhled před Save zůstal bez Grand Slam termínů. Po restartu FastAPI a otevření nového prohlížeče vrátil 151 ATP Tour výskytů a osm oken Grand Slamů ze stejné Saved revize bez změny Working Draftu. Test použil soubor s osmi archivními okny hlavní soutěže. [Snímky a záznam](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48854626501/artifacts/16559379282).

[Draft #2067](https://github.com/Jasmetk0/squash-tour-beta/pull/2067) používá stejnou W52 projekci při náhledu souboru, potvrzení importu a čtení ze Saved revize. [Chromium](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48856916582/job/150237062697) na `365e8682` (checkout `4232875` proti #2066) ověřil, že Run 1990–1992 odmítl okno z roku 1995 při náhledu i potvrzení a Working Draft zůstal stejný. Potom přes Admin uložil kompatibilní soubor s osmi Main okny. Po restartu obnovil osm oken Grand Slamů a 151 výskytů ATP Tour. [Snímky a záznam](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48856916582/artifacts/16561036757).

[Draft #2071](https://github.com/Jasmetk0/squash-tour-beta/pull/2071) ukazuje v náhledu před potvrzením jednotlivá okna hlavní soutěže, původní data a týdny vybrané větve Runu. [Chromium](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48865737513/job/150268404582) na `7f97234a` (checkout `2e48483` proti #2067) ověřil všech osm řádků pro 1990–1991, shodu Working Draftu před a po náhledu a stejných osm projekcí po potvrzení, ručním Save a restartu. Zachována je i kontrola odmítnutí okna mimo Run a oddělené čtení 151 ATP Tour výskytů. [Záznam a snímky](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48865737513/artifacts/16563339733).

[Draft #2073](https://github.com/Jasmetk0/squash-tour-beta/pull/2073) svazuje náhled balíčku a W52 kalendář s touž Saved revizí. [Chromium](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48867434025/job/150274463182) na `386882e4` (checkout `adeb307` proti #2071) nechal druhého operátora rozpracovat jiný balíček a potom ho uložit. Zastaralá potvrzení byla odmítnuta v obou stavech bez změny souběžného Draftu nebo Saved revize. Nový náhled vyžádal nový souhlas a po Save a restartu zachoval stejných osm Grand Slam oken. [Snímky a záznam](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48867434025/artifacts/16566287521).

Při pokusu s plným výběrem ATP Earth [spadla karta Chromium při World Save](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48824927207/job/150123442814). Prošlý scénář je důkazem pro výběrový World import. V průběhu ladění [Admin odmítl verzi 7 katalogu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48828059066/job/150134619993), protože frontend povoloval jen verze 1–3. #2050 přebírá úzkou opravu z [#1877](https://github.com/Jasmetk0/squash-tour-beta/pull/1877) a zachovává validaci identity, otisku a dětských balíčků. Ověřený průchod používá standardní obrazovky Adminu.

### Best 14 při zahájení historického Runu

[Jim Courier na tiskové konferenci ATP Tour World Championship 16. listopadu 1992](https://www.asapsports.com/show_interview.php?id=23160) popsal tehdejší Best 14 a uvedl příklad, v němž po 14 dostatečně silných výsledcích mohou z rankingu vypadnout všechny čtyři prohry v prvním kole Grand Slamu. Výpověď dokládá, jak hráč chápal systém v roce 1992. Pro ročníky 1990–1991 zůstává povinné započítávání, přesný okamžik expirace a pořadí při rovnosti k ověření proti dobovým pravidlům a výpisům. Příklad je vhodný jako podklad pro rankingový test po doložení pravidel pro daný rok.

[Los Angeles Times, 3. června 1990](https://www.latimes.com/archives/la-xpm-1990-06-03-sp-1039-story.html) popisují, že se v žebříčku z června 1990 stále počítaly výsledky Roland Garros 1989 a měly vypadnout po skončení edice 1990. Jde o konkrétní dobové vodítko k přenosu výsledků přes hranici roku a k načasování expirace u jedné série. Zpráva sama neurčuje obecný algoritmus expirace ani předsezonní stav generovaných squashových hráčů.

[Draft #2052](https://github.com/Jasmetk0/squash-tour-beta/pull/2052) ve [skutečném HTTP/SQLite testu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48826770805/job/150130838785) na commitu `4a64138` vytvořil 1990/W52 Run, připravil čtyři hráče z ATP Earth a spustil nativní Tour přes existující inicializační příkaz s explicitním `best_n=14`. Po Save a znovuotevření ověřil hodnotu v konfiguraci i rankingovém snapshotu a doložil shodu uloženého otisku. Testovací nastavení ponechává historické sazby, bonusy, pravidlo expirace a přechod sezony otevřené.

[Draft #2054](https://github.com/Jasmetk0/squash-tour-beta/pull/2054) doplňuje do Adminu výslovnou volbu Best 14 před inicializací Tour u ověřené populace ATP Earth v Runu W52 se startem 1990 nebo 1991. Volba je zpočátku vypnutá a běžný příkaz dál používá výchozí Best 15. Náhled zobrazuje vybranou hodnotu a změna zneplatní dřívější souhlas. [Frontend](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48832556050/job/150150759827) a [skutečný HTTP/SQLite test](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48832556050/job/150151498098) na `435f8af8` prošly. Druhý test ověřil zdroj populace dostupný pro Admin, hodnotu v rankingu a její trvání po ručním Save a obnově. Zkouška ověřuje počet výsledků. Přesná dobová expirace, sazby, bonusy a kontinuální sezonní přechod vyžadují vlastní podklady a akceptaci.

[Skutečný průchod Chromium](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48835089310/job/150159568210) prošel na hlavě `de1e630a` v integračním checkoutu `4724da1` proti #2052. Na čtyřčlenné populaci ATP Earth v Runu 1990/W52 ve W02 ověřil výběr původně vypnuté volby, náhled `best_n=14`, potvrzení i ruční Save. Po fyzickém restartu FastAPI nad stejnou SQLite a otevření nového kontextu prohlížeče ověřil stejnou Saved revizi, otisk Tour a publikovaný ranking Best 14. [Snímky obrazovky a evidence.json](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48835089310/artifacts/16551042149).

[Draft #2059](https://github.com/Jasmetk0/squash-tour-beta/pull/2059) přidává cílenou akceptaci přechodu 1990/W52 → 1991/W01 na skutečném HTTP/SQLite. Na čtyřčlenné populaci ATP Earth prochází týdenní změny s ručními Save a v 1990/W51 hraje jeden testovací turnaj se třemi zápasy. Kontroluje body ve W52 a po změně ročníku, samostatný Save, čtení Vieweru z poslední Saved revize a shodu obnoveného rankingu v 1991/W01. [HTTP/SQLite na hlavě `c3ec2828`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48838266561/job/150170843673) prošlo v integračním checkoutu `99acf0b` proti #2052 přibližně za 65 minut. Potvrdilo 51 přechodů ze Saved W02 do W01 následující sezony. Viewer zůstal ve W52 až do ručního Save. Restart obnovil stejný Saved head, otisk Tour, identitu započtené edice a shodné body `30, 30, 60, 100` u stejných hráčů s Best 14. Turnaj i body jsou testovací a nepředstavují schválenou historickou edici.

[Draft #2064](https://github.com/Jasmetk0/squash-tour-beta/pull/2064) zkouší pokračování z obnovené 1991/W01 do 1992/W01. Zkouška současné engine policy očekává, že 52týdenní platnost bodů začne jejich první publikací v 1990/W52. Starší body se ještě počítají v 1991/W51 a v 1991/W52 vypadnou. Body z druhého testovacího turnaje mají zůstat i po Save a obnově 1992/W01. Viewer má nadále dohledat původní ranking 1990/W52. Jde o testovací konfiguraci. Přesná dobová pravidla ATP pro expiraci mají vlastní evidenci. [Cílený doménový test](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48853148904/job/150223734346) na hlavě `3cc1848f` (checkout `94942a6`) prošel spolu se stávajícími čtyřmi testy. [Celý dvousezonní test přes HTTP a SQLite](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48853148904/job/150224037059) skončil po 79 min 09 s. Na stejném checkoutu `94942a6` prošel ranking ve W52 1990, náhled a potvrzení přechodu, ruční Save W01 1991 a ověření otisků obou Saved revizí. Po znovuotevření stejné SQLite první požadavek `GET .../calendar-tour` překročil klientský limit 120 s. Kontroly obnovené W01 1991 a pokračování do W01 1992 v tomto běhu neproběhly. Pro hlavní Work je reprodukce první studený Inspect po obnovení Saved přechodu s ATP Earth, čtyřmi hráči, 51 přechody a jedním odehraným testovacím turnajem. Změřit první HTTP odezvu a čas ověření historie. Samostatný první přechod a restart prošly v #2059.

[Draft #2074](https://github.com/Jasmetk0/squash-tour-beta/pull/2074) izoluje první načtení po Save a znovuotevření SQLite na `buuk b23afeb8`. [Diagnostický běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48868833855/job/150279468911) na commitu `a21abd06` odděleně měří Save s následnou kontrolou otisku, připravenost znovu otevřeného API a první `GET .../calendar-tour`. Při čekání 110 s pořídí výpis zásobníků běžících vláken. Původní HTTP limit 120 s zůstává součástí ověření. Diagnostika timeout zopakovala na připnutém základu. Ruční Save s navazujícím warm Inspectem zabral 86,856 s, po uzavření původního API měla SQLite 4 143 357 952 B a health nového API byl připraven za 0,749 s. První studený HTTP Inspect skončil po 120,122 s bez odpovědi. Vzorek v čase 110 s zastihl vlákno v `json.dumps → canonical_hash → RunPackageState.fingerprint → load_saved_run_package_state` při ověřování Saved historie přes `_validated_branch_revision_lineage_core_in_session`. Jeden vzorek určuje místo, kde požadavek právě pracoval. Neurčuje podíl této fáze na celém čase ani počet znovu načtených balíčků.

**Návaznost pro Work a řešitele výkonu.** Použít stejnou W52 reprodukci k měření počtu volání a součtu času načtení, serializace a ověřování otisků Run Packages během jednoho studeného požadavku. Porovnat na stejném základu a se stejnou SQLite historií, se zachováním identity, otisků a odmítnutí chybné historie. [Výsledky W16 v #2043](https://github.com/Jasmetk0/squash-tour-beta/pull/2043) a [#2069](https://github.com/Jasmetk0/squash-tour-beta/pull/2069) jsou samostatné scénáře. Na [W16 kandidátovi #2077, `9b4ed4ad`](https://github.com/Jasmetk0/squash-tour-beta/pull/2077) dorazilo v limitu 0/4 prvních rozehraných odpovědí v obou variantách. Medián dokončení serveru se změnil ze 124,22 na 122,84 s. Výsledek platí pro W16. [Porovnání základu diagnostiky s `buuk 8d86164a`](https://github.com/Jasmetk0/squash-tour-beta/compare/b23afeb8f98c57fa02907094b2f16fa046cfddc5...8d86164a658bda191a5a1391fe7c390316a2f3cc) zahrnuje změny identity hráčů, inventury Saved hráčů a souvisejícího UI. Soubory pro načtení Run Packages, ověření Saved historie a endpoint Tour Inspect se v tomto rozsahu nezměnily. Jde o kontrolu zdrojového rozdílu, měřený výsledek #2074 platí pro jeho připnutý základ. Po úspěšném prvním studeném HTTP 200 v limitu 120 s znovu provést celý #2064 včetně expirace ve W52 1991, Save a restartu W01 1992 a původního snapshotu Vieweru.

## Návaznost na historický Run

Cílový integrační scénář je souvislý ATP Earth W52 Run od roku 1990. Začíná uložením připnutých balíčků a vznikem vygenerované počáteční populace. Postupně navazuje odehrání podporovaných edic, celý ročník 1990, Save/restart, sezona 1991 a otevření W01 1992 s rankingem, historií a další generací hráčů. K úplné akceptaci §31.41 patří všech osm Grand Slamů obou sezon. První technické průchody a průběžná měření atributů, populace a síly zemí mají vlastní evidenci pokrytí a výsledků. Historické seznamy ani nouzové testovací profily se nevykazují jako plně odehraná sezona.


### Australian Open 1990 — kontrola průběhu mužského Main

[Profil v #2012](https://github.com/Jasmetk0/squash-tour-beta/blob/19ca4fd3e62496b44a8ed246508154acdcd9c684/docs/data/tennis_research/seasons/1990/profiles/grand_slam_australian_open.md) doplňuje dobová svědectví pro R128, R64, R32 a R16 v týdnu W03 a pro všechna čtyři čtvrtfinále dne 24. ledna ve W04. U zápasu Sampras–Mayotte jsou zachována rozporná data a odůvodnění volby 15. ledna pro pozorovaný průběh. Samostatně je zaznamenané uplatnění třístupňového disciplinárního postupu v R16. Máme archivní lokátory k výroční zprávě Tennis Australia a složce Australian Open v Bud Collins Papers. Přesná data mužské kvalifikace a úplný předturnajový denní plán zůstávají otevřené, stejně jako schválení squashové adaptace.

[Kontrola mužské kvalifikace v profilu #2012](https://github.com/Jasmetk0/squash-tour-beta/blob/d35b7e8c52c08d614b3f74d71a524d6e7ed519aa/docs/data/tennis_research/seasons/1990/profiles/grand_slam_australian_open.md) rozlišuje tříkolový výsledkový pavouk od původního denního rozpisu. Záznam 12. ledna z Flashscore se týká ženských kvalifikačních finále. Pro mužské termíny a časový rozpis je konkrétní další archivní stopou sportovní rubrika melbournského *The Age* z 8.–15. ledna 1990, uložená na mikrofilmu i v [obrazovém archivu State Library Victoria](https://guides.slv.vic.gov.au/newspapers/victorian). Rozsah hledání se nepoužívá jako termín kvalifikace.

### První nativní akceptace Q/Main ve W52

Na `buuk b23afeb8` mají kanonické edice dvě samostatné překážky. [Autorita edice v4](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/domain/tournaments/calendar_tour.py#L203-L222) přijímá pouze zdroj s rozsahem jednoho týdne. [Validace publikace](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/domain/tournaments/native_canonical_knockout.py#L143-L147) omezuje oficiální body kanonické edice na W61, i když se kvalifikace a hlavní soutěž vejdou do jediného týdne. Funkční Best 14 v obecném nativním W52 Runu a uložený kalendář Grand Slamů tyto dvě nativní podmínky samy neověřují.

[Draft #1894](https://github.com/Jasmetk0/squash-tour-beta/pull/1894) má [referenční HTTP/SQLite scénář Dallasu 2025](https://github.com/Jasmetk0/squash-tour-beta/blob/09255b767632aaaba5beb6f1ac56a007ec0eb6cb/tests/api/test_atp_dallas_native_w52.py#L284) s 12 zápasy kvalifikace ve W05, 31 zápasy hlavní soutěže ve W06 a publikací bodů ve W07 po Save a obnově. PR uvádí 484,76 s na hlavě `09255b76` proti tehdejšímu základu `712f0b3c`. Podle [porovnání hlav](https://github.com/Jasmetk0/squash-tour-beta/compare/b23afeb8f98c57fa02907094b2f16fa046cfddc5...09255b767632aaaba5beb6f1ac56a007ec0eb6cb) má Draft pět vlastních commitů a za `buuk b23afeb8` zaostává o 488 commitů. GitHub hlásí konflikty. [Tehdejší Backend PR critical](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/45838011505/job/139974466543) ohlásil 1 339 úspěchů a jedinou chybu `test_fifa_2023_ranking_dataset_is_reproducible_and_registered` (`2081 != 1494`). Tento běh nedokládá příčinu rozdílu ani kompatibilitu současného Tour. Hlavní Work koordinuje přenesení průchodu Dallasu na aktuální základ a změny sdíleného Tour a globálních slotů.

| Scénář | Minimální průchod a důkaz |
| --- | --- |
| Body v kanonickém W52 | Malý fiktivní Ranked Q/Main zdroj v jednom týdnu W52 Runu. Standardní Entry, los, skutečné zápasy a potvrzení výsledku. Po přechodu týdne ověřit přesné body z připnutého zdroje, po Save a obnově jediné zaúčtování a shodu historie. Tento scénář izoluje podporu W52 od vícetýdenního rozpisu. |
| Q/Main přes hranici týdne | Tatáž geometrie, Q ve W05 a Main ve W06. Po kvalifikaci uložit, zavřít aplikaci a otevřít stejnou SQLite. Po přechodu ověřit stejné výsledky Q, právě jedno obsazení každého postupového slotu správným kvalifikantem a žádné odehrání Main před W06. Odejít z W06 až po potvrzení výsledku. Ve W07 zkontrolovat zveřejnění bodů a uchování historie po Save a další obnově. |

[Draft #2079 na `8b50026f`](https://github.com/Jasmetk0/squash-tour-beta/pull/2079) má [HTTP/SQLite výsledek](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48873573945/job/150297077890) pro oba scénáře. Jednotýdenní varianta odehrála 35 různých zápasů ve W05, zveřejnila správné body Q a Main ve W06 a zachovala právě jeden výsledek na hráče po Save a obnově. Vícetýdenní varianta W05/W06 pořád končí při nativním převzetí rozpisu. Test ověřil odmítnutí beze změny SQLite.

**Sdílená závislost pro Work.** [FAX Finals #2084 na `3ab3f0e3`](https://github.com/Jasmetk0/squash-tour-beta/pull/2084) ověřil los osmi hráčů z Race i náhradníky. Nativní cesta zatím vyžaduje kvalifikační fázi a v3/v12 vstup. Sousední případy používají stejný nativní rozpis s různým zdrojem pravdy pro účastníky: ATP potřebuje skutečné Q postupující uložené mezi W05 a W06, FAX Finals potřebují v10/v11 vstup s doloženým Race a řádně ověřený Main bez Q. Na připnuté FAX větvi [validátor rozpisu](https://github.com/Jasmetk0/squash-tour-beta/blob/3ab3f0e344840882196cc389f843667984c5ac06/src/beta_engine/domain/tournaments/native_canonical_knockout.py#L36-L56) vyžaduje obě fáze a [převzetí edice](https://github.com/Jasmetk0/squash-tour-beta/blob/3ab3f0e344840882196cc389f843667984c5ac06/src/beta_engine/application/native_canonical_draw_adoption.py#L195-L206) bere start z prvního kvalifikačního slotu.

Při koordinaci této změny ověřit, že první zápasový slot odpovídá první skutečné fázi ověřeného losu. Main-only povolit až po rozpoznání a ověření zdroje FAX Finals včetně Race a náhrad, se stávajícími požadavky na kvalifikaci u ATP a běžných FAX edic. Důkaz FAX zahrne sedm reálných zápasů, Save, obnovení, jeden výsledek na hráče a publikaci do S2 W1. Důkaz ATP zahrne dokončené Q ve W05, obsazení Main skutečnými postupujícími po obnovení ve W06 a jednorázovou publikaci ve W07. Předstartovní Entry a Turn Pro spravuje stávající paralelní práce. FAX větev nemá společný běh s #2079. Timeout prvního ATP cold Inspectu z #2074 evidujeme samostatně.

**Navazující společný Draft #2089.** Na [`0851a240`](https://github.com/Jasmetk0/squash-tour-beta/pull/2089) má Main-only rozpis vlastní v2, pro běžný Q/Main zůstává v1. Nativní převzetí a replay vybírají první skutečně naplánovaný slot. [Připnutý běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48889507336) má čtyři úspěšné joby pro rozpis a Saved vazbu, nativní W52 Q/Main, W61 Q/Main a W61 Turn Pro se Saved losem. [W52 job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48889507336/job/150352075150) výslovně potvrdil jednotýdenní publikaci po restartu a stále očekává odmítnutí W05/W06. Tento průchod nedosáhl hratelného vícetýdenního ATP ani nativních FAX Finals.

Na straně Finals [fixture #2084, `46b84a1d`](https://github.com/Jasmetk0/squash-tour-beta/pull/2084) připíná plánované oznámení ve W60. Work v dalším společném řezu potřebuje ověřit skutečné veřejné oznámení edice před uzamčením účastníků podle Race a jeho převzetí při pozdějším připojení Saved losu. Ověřit odmítnutí chybějícího a zastaralého oznámení. Stávající běžná cesta ATP/FAX vyžaduje oznámení do budoucna při převzetí. Akceptaci skutečného FAX Finals Runu vede #2084, změnu společné cesty koordinuje Work v návaznosti na #2089.

U obou scénářů zaznamenat přesný commit, verzi a otisk zdroje, počet skutečně odehraných zápasů a Saved revize před restartem a po něm. Oba jsou technické ověření, hodnoty pro historické edice mají vlastní schvalování.
