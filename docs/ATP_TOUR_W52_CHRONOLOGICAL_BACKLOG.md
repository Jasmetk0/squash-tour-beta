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

## Stav ověřený 10. prosince 2026

Audit vychází z [`buuk fbf88d90`](https://github.com/Jasmetk0/squash-tour-beta/commit/fbf88d902d93ddc65d79f5fffc39987cef5f05d0). Stav jednotlivých větví a starších běhů je doložen samostatně.

| Vrstva | Doložený výsledek |
| --- | --- |
| Rešeršní registr | [#1919](https://github.com/Jasmetk0/squash-tour-beta/pull/1919) na `c1e8a67f` obsahuje 313 profilů, z toho 293 HOTOVO a 20 ROZPRACOVÁNO ([validace](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46645001656)). Větev #1919 čeká na merge do `buuk`. Součet s 33 sezonními Drafty je 2 553 různých klíčů (ročník, série). Drafty přidávají 2 240 klíčů a mění dva stávající profily roku 2022. |
| Ročníky pro pre-alphu | [1990](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47556529746) (#2012, `4a6a5e18`) má 79/79 profilů a [1991](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47557036202) (#2011, `95afb276`) 80/80. V obou je každý profil ROZPRACOVÁNO. U všech osmi Grand Slamů zůstávají otevřené nominální termíny a okna kol, vstup, dobová pravidla i body (T/H/E/R/B). Pro ročníky 1990–1991 audit nedoložil schválený produkční převod. |
| Podpůrné podklady | [#1891](https://github.com/Jasmetk0/squash-tour-beta/pull/1891) pokrývá 75 výskytů ATP Tour 1990 a má testovací průchod Frankfurtu. [#1904](https://github.com/Jasmetk0/squash-tour-beta/pull/1904) a [#1906](https://github.com/Jasmetk0/squash-tour-beta/pull/1906) obsahují plošné, resp. podrobné podklady pro rok 2019. [#1903](https://github.com/Jasmetk0/squash-tour-beta/pull/1903) drží oddělenou inventuru Grand Slamů a výzkumný kandidát AO 2025. Pravidla v #2027, #2028 a #2030 jsou podpůrné. ITF a další okruhy (#2026) a Challenger (#2029) jsou mimo produkční rozsah Masteru v90. |
| Uložené zdroje a plán | Na `buuk` funguje práce s historickým ATP Tour zdrojem, uloženým náhledem kalendáře a moderními sportovními profily (#1763, #1888, #1926). [Průvodce #1877](https://github.com/Jasmetk0/squash-tour-beta/pull/1877) je otevřený. [Chromium](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46050413638) na `6da569c5` proti `29784d51` prošlo od vytvoření ATP Earth Runu přes explicitní Save Earth a Tour po W52 náhled Dallasu. Společný setup ATP Tour + Grand Slamy a ověření proti aktuálnímu základu zůstávají otevřené. |
| Skutečná hra a obnova | Sloučený [#1763](https://github.com/Jasmetk0/squash-tour-beta/pull/1763) (`948d7306`) uvádí reálné HTTP/SQLite průchody ATP Finals a Next Gen 2025, každý s 15 zápasy, body podle formátu, Save a restartem. [Draft #1894](https://github.com/Jasmetk0/squash-tour-beta/pull/1894) uvádí na `09255b76` skutečných 12 Q a 31 Main zápasů Dallasu, publikaci bodů W07, Save a obnovení. Nativní knockout z tohoto Draftu čeká na integraci sdíleného runtime, Fast CI na tomto commitu skončilo chybou. Otevřená zůstává celá akceptační cesta 1990 → 1991 → W01 1992. |

### První otevřená edice

**Adelaide 1990 (`brisbane`)** sdílí první týden s Wellingtonem. Adelaide je první položka v pořadí inventury roku 1990. [Profil #2012](https://github.com/Jasmetk0/squash-tour-beta/blob/4a6a5e186d259752802801abdfa27581517de549/docs/data/tennis_research/seasons/1990/profiles/brisbane.md) dokládá I a Z, u T/H/E/D/R/B/P zůstávají blokující mezery. [#1891](https://github.com/Jasmetk0/squash-tour-beta/pull/1891) mapuje archivní okno Main 1.–7. ledna na W01 při offsetu 1. Kvalifikační termín a případný přesah před start Runu jsou otevřené. Profil rozlišuje pozorovaný hlavní los, kandidátní Q geometrii a podmíněnou bodovou tabulku. [#2028](https://github.com/Jasmetk0/squash-tour-beta/pull/2028) vede dobový předpis ATP 1990 jako chybějící podklad.

Nejbližší krok je doložit předturnajový rozpis a kvalifikaci Adelaide původním programem nebo stejně silným dobovým dokladem a zaznamenat rozsah důkazu přímo k této edici. [Katalog Victorian Collections](https://victoriancollections.net.au/collections?q=+souvenir+programmes) eviduje papírový program ve sbírce Tennis Australia. Obsah programu a možnost použití potřebných stran je třeba ověřit. Do té doby zůstává převod ve stavu čeká na podklady.

## Návaznost na historický Run

Cílový integrační scénář je souvislý ATP Earth W52 Run od roku 1990. Začíná uložením připnutých balíčků a vznikem vygenerované počáteční populace. Postupně navazuje odehrání podporovaných edic, celý ročník 1990, Save/restart, sezona 1991 a otevření W01 1992 s rankingem, historií a další generací hráčů. K úplné akceptaci §31.41 patří všech osm Grand Slamů obou sezon. První technické průchody a průběžná měření atributů, populace a síly zemí mají vlastní evidenci pokrytí a výsledků. Historické seznamy ani nouzové testovací profily se nevykazují jako plně odehraná sezona.
