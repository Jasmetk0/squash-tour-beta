# FAX — náš návrh světa a balíčků

**Stav:** dlouhodobý Draft, pracovní návrh.  
**Vlastník:** Radim + pokračování tohoto návrhového chatu.  
**Větev:** `design/fax-world-radim`.  
**Založeno:** 11. 12. 2026, Europe/Prague.  
**Výchozí stav:** `buuk@dee78893ad3e060b6481b0d86824b666088b4d93`, poslední merge #2048, Master v90.

> **OWNER-ONLY · DO NOT MERGE · DO NOT CLOSE**
> Tento prostor je vyhrazený pro společný návrh Radima a tohoto chatu.
> Work, Codex a ostatní pracovní proudy jej mají pouze číst.
> Obecné pokračování vývoje ani úklid PR nejsou povolením k zásahu.
> Přesná pravidla obsahuje [AGENTS.md](AGENTS.md).

## K čemu prostor slouží

Budeme zde postupně navrhovat obsah fiktivního squashového světa FAX:
země a geografii, jejich squashovou kulturu, historii prostředí, soutěže,
turnajové identity, sezonní kalendář a skladbu přenositelných FAX balíčků.

Návrhy zůstávají čitelné a porovnatelné v tomto PR. Potvrzená nová rozhodnutí
zaznamenáme s přesným rozsahem a později je na Radimův pokyn promítneme
do příslušného Master checkpointu a konkrétních balíčků.
Tento adresář je pracovní sešit, nikoli druhý produktový canon nebo hotový
importovatelný balíček.

**Vše je pracovní návrh.** Radimovo potvrzení zde znamená souhlas s aktuální
variantou, kterou lze kdykoliv znovu otevřít a změnit. Ani potvrzený návrh
není definitivní canon nebo pokyn k implementaci. Existující pravidla Masteru
zůstávají platná ve svém původním rozsahu. Finální schválení a převod do
produkčních balíčků jsou samostatné kroky.

## Obsah

| Soubor | Co v něm rozvíjíme |
| --- | --- |
| [FAX_CIVIL_CALENDAR_REFERENCE.md](FAX_CIVIL_CALENDAR_REFERENCE.md) | Denní kalendář FAX (roky 1–2100), ověřená rekonstrukce ročních délek a předběžný převod narození; engine nadále 61 týdnů |
| [CUSTOM_PLAYERS.md](CUSTOM_PLAYERS.md) | Autorské profily FAX: Arebady Macky Jr., Benjamin Paris, Olivier da Silva |
| [TOUR_TEST_BASELINE_V1.json](TOUR_TEST_BASELINE_V1.json) | Vlastníkem vybraný první testovací návrh původních 30 kategorií; návrhová data, ne produkční balíček |
| [TOUR_ORIGINAL_PROPOSAL_REVIEW.md](TOUR_ORIGINAL_PROPOSAL_REVIEW.md) | Radimův starší model 30 kategorií, přesný přepočet 5 248 Editions, kritika a scénáře aktivních hráčů |
| [CONTINENT_DESIGN_V1.md](CONTINENT_DESIGN_V1.md) | Autorský návrh osmi kontinentů: rozmístění, populace, rozlohy, charakter; čeká na posouzení |
| [GEOGRAPHY_BASELINE.md](GEOGRAPHY_BASELINE.md) | Velmi předběžný Woorld FAX export: inventura a otevřené geografické otázky |
| [WORLD_DESIGN.md](WORLD_DESIGN.md) | Tvůrčí osnova světa, kontrasty zemí a šablona jejich návrhu |
| [PACKAGE_PLAN.md](PACKAGE_PLAN.md) | Kam jednotlivé části obsahu patří a jak se skládají |
| [WORKING_NOTES.md](WORKING_NOTES.md) | Potvrzený kalendář a B1, rozlišení obecného kontextu, FAX katalog B2 a další návrhy |
| [AGENTS.md](AGENTS.md) | Vyhrazení práce a pravidla pro ostatní agenty |

## Ověřený výchozí podklad

| Podklad | Význam pro návrh |
| --- | --- |
| Master v90, kapitola 4 | Rozlišuje World, Category, Series, Calendar, Setup a Player Package; Player obsah a schéma zůstávají otevřené. |
| Vestavěný `official_fax_world` | Index obsahuje BOG, GER, HUN, POL. Jde o výchozí část světa; nedokládá dokončený globální katalog. |
| Master §4.4 | Jmenuje i další FAX země; starší populace a rozlohy výslovně vyžadují ověření před canonizací. |
| Country Attributes V1 | Šest schválených autorských ratingů, oddělené faktické údaje a otevřená kalibrace. |
| Referenční kalendář 80 Editions | Akceptační fixture výslovně označený `non_canonical_release_fixture`; jeho konkrétní rozpis není hotový FAX canon. |
| Master §3.2 a testovací politika | FAX default má 61 weeků a začátek sezony v Year Week 37. Existující akceptační požadavky tento návrh nemění. |

Zdroje jsou svázané s výchozím commitem:

- [Master v90](https://github.com/Jasmetk0/squash-tour-beta/blob/dee78893ad3e060b6481b0d86824b666088b4d93/SQUASH_ENGINE_MASTER_VISION.md)
- [FAX World metadata](https://github.com/Jasmetk0/squash-tour-beta/blob/dee78893ad3e060b6481b0d86824b666088b4d93/config/world_packages/official_fax_world/world.json)
- [Index FAX zemí](https://github.com/Jasmetk0/squash-tour-beta/blob/dee78893ad3e060b6481b0d86824b666088b4d93/config/world_packages/official_fax_world/countries/index.json)
- [Country Attributes V1](https://github.com/Jasmetk0/squash-tour-beta/blob/dee78893ad3e060b6481b0d86824b666088b4d93/docs/COUNTRY_ATTRIBUTES_V1.md)
- [Účel 80-Edition kalendáře](https://github.com/Jasmetk0/squash-tour-beta/blob/dee78893ad3e060b6481b0d86824b666088b4d93/docs/PRE_ALPHA_FAX_80_EDITION_CALENDAR.md)
- [Pre-alpha test policy](https://github.com/Jasmetk0/squash-tour-beta/blob/dee78893ad3e060b6481b0d86824b666088b4d93/docs/PRE_ALPHA_TEST_POLICY.md)

## Jak budeme postupovat

**Potvrzený postup od 11. 12. 2026:** tento chat předkládá krátké očíslované
bloky, Radim je potvrzuje nebo upravuje a výsledek se zapisuje do
[pracovních poznámek](WORKING_NOTES.md). Platný Master zůstává zdrojem
dosavadních rozhodnutí; nové potvrzení zachytí jejich převzetí nebo přesnou
výslovnou změnu pro náš návrh.

**Upřesnění po potvrzení B1:** další bloky se soustředí na konkrétní FAX
obsah. Obecná pravidla enginu slouží jako převzatý podklad. Například
šest country ratingů je obecný model; jejich konkrétní hodnoty pro Bogemii
v roce 2000 jsou obsahem World Package.

Pro tvorbu obsahu je navržené pořadí:

1. Vyjasníme katalog zemí a geografické vazby.
2. Vybereme první několik zemí a popíšeme jejich odlišné squashové prostředí.
3. Navrhneme jejich významné turnaje a vazby mezi turnajovými Series.
4. Sestavíme konkrétní sezonní rozpis a vyznačíme otevřená sportovní rozhodnutí.
5. Z potvrzeného obsahu připravíme přesný rozsah budoucích balíčků a předání.

Toto pořadí je doporučení tohoto chatu, nikoli nové sportovní pravidlo.
Při dalším „pokračuj“ v tomto návrhovém chatu navazujeme ve stejné větvi.
Kalendář i blok B1 jsou potvrzené; B1 má opravené rozlišení obecného
kontextu enginu a FAX defaultů. Aktuálně předložený **blok B2** obsahuje
konkrétní čtyři FAX Tours a jejich kategorie. Radim vybral původní tabulku jako první testovací variantu (FAX-TOUR-BASE-001). Teď společně navrhujeme první custom hráče; začínáme Arebadym Mackym Jr.

## Co je nyní hotové

Vznikl izolovaný dokumentační prostor se zdrojovým výchozím stavem a první
tvůrčí osnovou. V FAX-CAL-001 je převzat a potvrzen rok/sezona 2000/01:
61 weeků, start 2000 YW37 a konec 2001 YW36. Radim potvrdil B1
s připomínkou, že část popisuje obecný engine. Zápis proto obsahuje přesné
rozlišení a B2 byl převzat jako první testovací návrh původních 30 kategorií. Nové země, ratingy, jednotlivé turnajové termíny a atributy custom hráčů čekají na společný návrh. Produkční implementace a přenos obsahu jsou další,
samostatně vymezené kroky.

Ověření se týká obsahu dokumentů, odkazů a rozsahu diffu.
Runtime testy a dlouhé simulace nejsou pro tento dokumentační krok potřeba.
Případné CI kontroly Draftu nepředstavují schválení FAX obsahu ani pokyn k merge.
