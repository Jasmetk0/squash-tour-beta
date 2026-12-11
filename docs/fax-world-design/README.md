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

## Obsah

| Soubor | Co v něm rozvíjíme |
| --- | --- |
| [WORLD_DESIGN.md](WORLD_DESIGN.md) | Tvůrčí osnova světa, kontrasty zemí a šablona jejich návrhu |
| [PACKAGE_PLAN.md](PACKAGE_PLAN.md) | Kam jednotlivé části obsahu patří a jak se skládají |
| [WORKING_NOTES.md](WORKING_NOTES.md) | Potvrzený kalendář 2000/01, další blok B1 a pracovní návrhy s jejich stavem |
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

Nejprve projdeme již rozhodnuté základy. Pro následnou tvorbu obsahu je
navržené pořadí:

1. Vyjasníme katalog zemí a geografické vazby.
2. Vybereme první několik zemí a popíšeme jejich odlišné squashové prostředí.
3. Navrhneme jejich významné turnaje a vazby mezi turnajovými Series.
4. Sestavíme konkrétní sezonní rozpis a vyznačíme otevřená sportovní rozhodnutí.
5. Z potvrzeného obsahu připravíme přesný rozsah budoucích balíčků a předání.

Toto pořadí je doporučení tohoto chatu, nikoli nové sportovní pravidlo.
Při dalším „pokračuj“ v tomto návrhovém chatu navazujeme ve stejné větvi.
Aktuálně předložený je **blok B1: sportovní rozsah, výchozí zápas,
ranking a vstup hráčů**. Kalendář a první sezona už mají potvrzený zápis.
Pro následnou tvorbu zůstává doporučeným tématem katalog zemí a jejich squashová kultura.

## Co je nyní hotové

Vznikl izolovaný dokumentační prostor se zdrojovým výchozím stavem a první
tvůrčí osnovou. V FAX-CAL-001 je převzat a potvrzen rok/sezona 2000/01:
61 weeků, start 2000 YW37 a konec 2001 YW36. Dalších šest existujících
rozhodnutí je v bloku B1 připraveno k převzetí; nové potvrzení tohoto bloku
zatím zaznamenáno není. Nové země, ratingy a konkrétní turnajový rozpis
čekají na společný návrh. Produkční implementace a přenos obsahu jsou další,
samostatně vymezené kroky.

Ověření se týká obsahu dokumentů, odkazů a rozsahu diffu.
Runtime testy a dlouhé simulace nejsou pro tento dokumentační krok potřeba.
Případné CI kontroly Draftu nepředstavují schválení FAX obsahu ani pokyn k merge.
