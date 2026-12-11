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

**Adelaide 1990 (`brisbane`)** sdílí první týden s Wellingtonem. Adelaide je první položka v pořadí inventury roku 1990. [Profil #2012](https://github.com/Jasmetk0/squash-tour-beta/blob/ed67883a58459f42a4357d7e6e6be5c2849b682a/docs/data/tennis_research/seasons/1990/profiles/brisbane.md) dokládá I a Z, u T/H/E/D/R/B/P zůstávají blokující mezery. [#1891](https://github.com/Jasmetk0/squash-tour-beta/pull/1891) mapuje archivní okno Main 1.–7. ledna na W01 při offsetu 1. Kvalifikační termín a případný přesah před start Runu jsou otevřené. Profil rozlišuje pozorovaný hlavní los, kandidátní Q geometrii a podmíněnou bodovou tabulku. [#2028](https://github.com/Jasmetk0/squash-tour-beta/pull/2028) vede dobový předpis ATP 1990 jako chybějící podklad.

Tennis Australia eviduje [program Adelaide 1990, 2012.219](https://victoriancollections.net.au/items/542cc4979821f5030c911067). Pro doložení nominálního plánu je potřeba ověřit předturnajový rozpis, termíny a los kvalifikace a další potřebné stránky přímo v tomto svazku. [Dobový předpis ATP Tour 1990, 2012.656](https://victoriancollections.net.au/items/542cc4f39821f5030c91188b) je samostatný cíl pro pravidla a bodové tabulky. Oba záznamy dokládají existenci fyzických dokumentů. Převod zůstává ve stavu čeká na podklady.

### Audit všech edic 1990–1991

Spárováno všech 159 stabilních ID z inventur s profily a samostatnými záznamy otevřených položek. Rozsah je připnutý na [1990 `ab72f195`](https://github.com/Jasmetk0/squash-tour-beta/tree/ab72f1954d46e530a7ae0890fad95a0fec8b6f92/docs/data/tennis_research/seasons/1990) a [1991 `de9da280`](https://github.com/Jasmetk0/squash-tour-beta/tree/de9da280c9b2c6bcdaaf2f2f3b99f35f9b005d2b/docs/data/tennis_research/seasons/1991). Všech 159 profilů má alespoň jeden odkaz na zdroj a u každého jsou evidovány mezery. Sedm součtů výslovně zapsaných jako sčítání celých čísel se aritmeticky shoduje. Historická správnost jednotlivých hodnot vyžaduje kontrolu proti příslušnému zdroji.

| Povinná oblast s otevřenou položkou | 1990 (79) | 1991 (80) |
| --- | ---: | ---: |
| I — identita a místo/povrch | 1 | 3 |
| T — nominální termíny Main a Q | 78 | 79 |
| H — předturnajová okna kol a přestávky | 79 | 80 |
| E — vstupní kvóty, uzávěrky a losování | 79 | 80 |
| D — geometrie losu Main a Q, nasazení a postupy | 78 | 78 |
| R — dobový sportovní předpis | 79 | 80 |
| B — dobové body a výjimky | 79 | 80 |
| P — nominální odměny a výjimky | 78 | 79 |
| Z — zdrojová opora v požadované míře | 1 | 0 |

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

U obou scénářů zaznamenat přesný commit, verzi a otisk zdroje, počet skutečně odehraných zápasů a Saved revize před restartem a po něm. Oba jsou technické ověření, hodnoty pro historické edice mají vlastní schvalování.
