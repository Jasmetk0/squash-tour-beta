# §14 · Turnajové kategorie a sezonní pravidla

[Osnova](chapter_index.md) · [Metodika](README.md) · [§4](chapter_04.md) · [§13](chapter_13.md) · [Pre-alpha](prealpha_playability.md)

23. 12. 2026 · dílčí evidence. B fa4cd02dc5227768f75b3d12d3501a40ded30a68, C ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. Oddělit testovací Official FAX katalog od invariantní datové struktury. Starší 80 World Tour edic M2647 je samostatný historický testovací scénář; nynější rozhodnutí D06 je 75 běžných edic + Finals = 76. Neodvodit pevný katalog pro ATP nebo ostatní Runy. §4.6 již má inventuru společných Category/Competition System/Tour identity požadavků, zde vazby a specifické sezonní aspekty, nepřičítat opakování nezávisle do celkového Masteru.

## FIND-14-001 · P1 · Základní sezonní body určuje pořadí zdrojových šablon

**T14-1, reprodukováno B i C.** [SeasonCategoryPointsService._baseline_by_category B/C](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_category_points_service.py#L64-L113) při nové sezoně vezme první aktivní template kategorie a další ignoruje. Nejde o kontrole již dříve schválené Category tabulky; pouze initial seed from baseline (nelze přenést na automatickou sportovní autoritu Saved nativní kariéry). Pokud dvě technicky validní aktivní šablony stejné kategorie mají rozdílné explicitní bodové hodnoty, jejich seřazení ovlivní novou autoritativně uloženou Category tabulku bez konfliktu a pojmenovaného výběru. Vlastní nový reproduktor Python 3.12.16 Linux, dva dočasné JSON registry, source template z mvp_templates PLATINUM klonovaná na audit-a a audit-b, identická kategorie a sportovní shape, jen dvě odlišné inline bodové tabulky. Při prohození pořadí stejné množiny šablon se liší výsledné body.

| Pozorování | B | C |
|---|---|---|
| AB, preview/initialize nové sezony | champion 100, finalist 60, semifinal 30, quarterfinal 10 | totéž |
| BA, preview/initialize nové sezony | champion 200, finalist 120, semifinal 60, quarterfinal 20 | totéž |
| S2 initialized z AB S1 | kopie 100/60/30/10 | totéž |
| Poté edit S1 champion 777/finalist 60 | starší volba přepsána v source; S2 zůstává 100/60/30/10 | totéž |
| preview_initialization("2000") | ValueError label musí YYYY/YY nebo YYYY/YYYY | totéž |

Reprodukční vstup: TournamentTemplatesConfigService(config_path=tmp/templates.json, calendar_dir=tmp), dva řádky odvozené z origin template 0, template_id audit-a/b, point_distribution_ref=None, point_distribution A {winner:100,finalist:60,semifinalist:30,quarterfinalist:10}, B dvojnásobek. Nonempty dummy baseline points JSON. Dva izolované SeasonCategoryPointsService s registry_path=tmp/points-ab.json a tmp/points-ba.json; preview_initialization a initialize("2000/2001") při AB/BA pořadí, následně AB initialize("2001/2002") a update S1. Žádné skutečné soubory configů nebyly změněny.

Nález je technický konflikt při authoringu, nikoli sportovní kalibrace nebo tvrzení, že současný konkrétní balíček má dvě konfliktní tabulky. Správný dílčí kontrakt: initialize nové sezony přebírá bezprostředního předchůdce a změna source S1 sama novou S2 nepřepíše. Současně obecný file registry povolí později přepsat starší S1 source, nemá Run ID ani version ancestry; neprokazuje, že už Saved sportovní snapshoty přepisuje. Nezaměnit source, Run snapshot a historickou autoritu. S1 ovladač navíc neakceptuje jednoletý W52 label, související §6/FIND-06-001.

**PROPOSAL-14-001:** pokud více templates stejné kategorie deklarují odlišné body pro výchozí sezonní tabulku, zobrazit explicitní konflikt nebo vyžadovat authorovanou Category×Season tabulku. Nikoli automatický výběr podle pořadí či výpočet průměru. Vyžadovat Run-local stable Category identity a neměnné verze pro skutečnou sportovní autoritu; staré Saved payloady ponechat. Typové odlišení modelu W52/O1 a W61/O37 používat RunCalendar season_index, ne parse UI label. Návrh je oddělený od Masteru.

## FIND-14-002 · P1/P2 · Nižší soutěže nejsou povinně detailní, ale jejich souhrnná sportovní autorita není doložena

M2649–2651 požaduje souhrnný výsledek nižších soutěží, reálné umístění/body/title, případné prize money a zátěž/čas bez vymyšlených zápasů. [B acceptance profile](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/pre_alpha_fax_acceptance_profile.py#L256-L318), [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/pre_alpha_fax_acceptance_profile.py#L316-L400) explicitně rozlišují počet World Tour a lower_tour_edition_count, nižší Tour mohou zůstat abstract v daném release testu. Vyhledání lower_tour/summary_simulation/summary_edition ve zdrojích B/C ukázalo zejména acceptance a seasonal-summary výsledkové read modely, nikoli ověřený automatický lower-tour sporting summary tok. To není důkaz absence všech alternativ, jednotlivé položky zatím U. Než testovací FAX označíme za ekonomicky a sportovně kompletní nižší okruh, zkontrolovat end-to-end athlete participation, stage→ranking ledger, travel a kariérní historie bez syntetických rally/H2H. M2647 výslovně nevyžaduje plnou detailní Elite/Challenge/Development simulaci PA, neplést s cílem 76 World Tour.

## Lokátory dalších statických důkazů

- CP · [B/C SeasonCategoryPointsService](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_category_points_service.py), [B/C router](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_seasons.py#L119-L141), [B/C dependencies](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/deps.py#L347-L365) jsou file-backed a sezona/category string, bez Run ID. [SeasonCalendarService](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_calendar_service.py#L154-L217) vyžaduje inicializovanou SeasonCategoryPoints při persisted build a kopíruje konkrétní tabulku, ne sama o sobě Run-scoped authoring; update_edition_ranking odmítne neplánovaný event (router má další lifecycle guard), neověřeno vše včetně announced prestart a historické revize. B/C soubory shodné.
- CAT · §4/C2/F6: CategoryService je odvozený read-only pohled z template names, není obecná vlastní Category identity; generická Package podporuje scope a source provenance, C má konkrétní FAX S2 Category×season cestu (viz §13 PL).
- FIX · aktuální starý zdroj [mvp_templates.json na B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/config/tournament_templates/mvp_templates.json) má čtyři šablony, dvojici World PLATINUM/GOLD a Elite ELITE_CHALLENGER/ELITE_MAJOR; není to celý Official test catalogue. [C FAX v0.3 kandidátní referenční zdroj] viz D06, neoznačovat konkrétní katalog za invariant ani detailní Elite za pre-alpha blokující.
- LAB · [TournamentTestLabService B/C](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/tournament_test_lab_service.py) a §13 QX. Samostatná Test Lab schopnost je jiná než běžná detailní Tour; konkrétní nižší turnaj v Labu potřebuje svůj doklad.
- FAX · §13/QX, [N](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L64-L76), #2391 66e8b99e, C interní 2 sezony 10 516 zápasů a samostatný experiment s 1201 shodnými revizemi. Ne ordinary Managed Admin plná akceptace a ne všechny Tour. D06 novější než M2647.


## Inventura (dílčí průřez kapitolou)

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-14-0001 | 2559 | Competition System, Tour a Category lze dodat Category Package | PARTIAL | PARTIAL | §4 CAT | Ø |
| MA-14-0002 | 2559 | Admin může Competition System vytvořit ručně | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0003 | 2559 | Admin může Tour vytvořit ručně | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0004 | 2559 | Admin může Category vytvořit ručně | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0005 | 2559 | Hierarchie a číselné identity dle §4.6 | PARTIAL | PARTIAL | CAT | Ø |
| MA-14-0006 | 2561 | Kategorie může historicky vznikat | PARTIAL | PARTIAL | CAT | Ø |
| MA-14-0007 | 2561 | Kategorie může historicky měnit konfiguraci | PARTIAL | PARTIAL | CP CAT | Ø |
| MA-14-0008 | 2561 | Kategorie může být deaktivována | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0009 | 2561 | Kategorie může být nahrazena | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0010 | 2561 | Celý systém se může změnit od nové sezony | PARTIAL | PARTIAL | CAT §4/R4H | Ø |
| MA-14-0011 | 2561 | Použitou Category nelze tvrdě smazat z historie | PARTIAL | PARTIAL | R14CAT | Ø |
| MA-14-0012 | 2563 | Stable category_id | PARTIAL | PARTIAL | §4 FIND-04-006 | Ø |
| MA-14-0013 | 2563 | Reaktivovat tutéž historickou Category pod stejným ID | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0014 | 2563 | Nová Category stejného názvu nové ID | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0015 | 2565 | Sezonní Category právě jeden Competition System | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0016 | 2565 | Nejvýše jedna Tour | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0017 | 2565 | display_order sezonní | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0018 | 2565 | tier_rank sezonní a volitelný | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0019 | 2565 | Obě hodnoty děděné a měnitelné bez přepisu historie | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0020 | 2565 | Tier srovnatelný pouze mezi sourozenci | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0021 | 2565 | Speciální nesrovnatelná Category tier=null | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0022 | 2567 | Běžná změna systému účinná od nové sezony | PARTIAL | PARTIAL | CP §6 | Ø |
| MA-14-0023 | 2567 | Simulace systémovou změnu pouze mezi sezonami | NOT IMPLEMENTED | NOT IMPLEMENTED | R14CAT §6 | Ø |
| MA-14-0024 | 2569 | Výjimečná změna od konkrétního weeku | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0025 | 2569 | Výjimka má strong warning a impact preview | NOT IMPLEMENTED | NOT IMPLEMENTED | CAT §4/R4H | Ø |
| MA-14-0026 | 2569 | Výjimka zachová historii a regeneruje dotčenou budoucnost | PARTIAL | PARTIAL | §7 §4/R4H | Ø |
| MA-14-0027 | 2571 | Pravidla Category lze měnit mezi sezonami | PARTIAL | PARTIAL | CP | Ø |
| MA-14-0028 | 2575 | Sezonní body měnitelné | PARTIAL | PARTIAL | CP | Ø |
| MA-14-0029 | 2576 | Sezonní prize money měnitelné | PARTIAL | PARTIAL | CP | Ø |
| MA-14-0030 | 2577 | Sezonní MD velikost měnitelná | PARTIAL | PARTIAL | PL §13 | Ø |
| MA-14-0031 | 2578 | Sezonní Q velikost/formát měnitelné | PARTIAL | PARTIAL | PL §13 | Ø |
| MA-14-0032 | 2579 | Další sezonní parametry měnitelné | PARTIAL | PARTIAL | CP | Ø |
| MA-14-0033 | 2581 | Tabulka vždy Category × season | PARTIAL | PARTIAL | CP T14-1 | Ø |
| MA-14-0034 | 2581 | Ranked Edition převezme tabulku své sezony | PARTIAL | PARTIAL | CP PL | Ø |
| MA-14-0035 | 2583 | Nová sezona přebere bezprostředně předchozí tabulku | PARTIAL | PARTIAL | T14-1 CP | Ø |
| MA-14-0036 | 2583 | Nová sezona samostatně upravitelná | PARTIAL | PARTIAL | CP | Ø |
| MA-14-0037 | 2583 | Nová sezonní editace nemění starou tabulku | PARTIAL | PARTIAL | CP | Ø |
| MA-14-0038 | 2583 | Nová sezonní editace nemění staré výsledky | PARTIAL | PARTIAL | R14CAT §18 | Ø |
| MA-14-0039 | 2583 | Nová sezonní editace nemění staré ranking snapshoty | PARTIAL | PARTIAL | R14CAT §18 | Ø |
| MA-14-0040 | 2585 | Prize-money tabulky časově měnitelné u Runů s penězi | PARTIAL | PARTIAL | CP §19 | Ø |
| MA-14-0041 | 2587 | Výjimečné změny MD/Q velikostí mezi sezonami | PARTIAL | PARTIAL | PL | Ø |
| MA-14-0042 | 2589 | Category barvy/badges/stickery prozatímní | UNDECIDED | UNDECIDED | M | Ø |
| MA-14-0043 | 2591 | Turnajové logo nepotřebné v současné verzi | UNDECIDED | UNDECIDED | M scope | Ø |
| MA-14-0044 | 2593 | Přesná reprezentace deaktivace, UX a hranice identity otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-14-0045 | 2599–2608 | World Tour katalog WC, Finals, Diamond, Emerald, Platinum, Gold, Silver, Bronze | PARTIAL | PARTIAL | FIX FAX | Ø |
| MA-14-0046 | 2610–2617 | Elite test katalog Copper/Cobalt/Iron/Nickel/Tin/Zinc | PARTIAL | PARTIAL | FIX | Ø |
| MA-14-0047 | 2619–2631 | Challenger test katalog 100–40 uvedené kategorie | PARTIAL | PARTIAL | R14FIX | Ø |
| MA-14-0048 | 2633–2639 | Development test katalog ISD Future 25–5 | PARTIAL | PARTIAL | R14FIX | Ø |
| MA-14-0049 | 2641 | Katalog oficiálního testu nelze zobecnit jako invariant | PARTIAL | PARTIAL | CAT | Ø |
| MA-14-0050 | 2643 | Přesné hierarchie, points/money/formáty/draw kalibrace otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-14-0051 | 2647 | World Tour celá včetně zápasů | PARTIAL | PARTIAL | FAX | Ø |
| MA-14-0052 | 2647 D06 | Platný novější FAX reference 75 běžných + Finals = 76 | PARTIAL | PARTIAL | FAX | Ø |
| MA-14-0053 | 2647 | 80 World Tour edic původní oddělený historický scénář | PARTIAL | PARTIAL | FAX | Ø |
| MA-14-0054 | 2647 | Nižší Tour v PA nemusí plně zápas po zápase | UNDECIDED | UNDECIDED | M scope | Ø |
| MA-14-0055 | 2649 | Nižší turnaj automaticky souhrnný výsledek | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0056 | 2649 | Souhrn uchová účastníky | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0057 | 2649 | Souhrn uchová konečná umístění/stage | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0058 | 2649 | Souhrn uchová body | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0059 | 2649 | Souhrn uchová titul | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0060 | 2649 | Souhrn uchová případné prize money | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0061 | 2649 | Výsledek vstupuje do společného rankingu | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0062 | 2649 | Výsledek vstupuje do hráčské historie | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0063 | 2649 | Přiměřené zatížení a travel/časové důsledky | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0064 | 2649 | Obsazenost podle dosažených kol/dnů | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0065 | 2649 | Admin smí souhrn auditovaně upravit | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0066 | 2649 | Přesná matematika/schema souhrnu otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-14-0067 | 2651 | Označit původ souhrnného výsledku | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0068 | 2651 | Souhrn nevytváří smyšlené zápasy | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0069 | 2651 | Nevytváří smyšlené rally/skóre | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0070 | 2651 | Nevytváří smyšlené H2H | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0071 | 2651 | Sportovní/bodové/finanční následky bez dvojího započtení | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0072 | 2651 | Plná/souhrnná simulace konfigurovaná dle Runu | NOT IMPLEMENTED | NOT IMPLEMENTED | R14F2 | Ø |
| MA-14-0073 | 2653 | Tournament Lab může plně testovat Elite | PARTIAL | PARTIAL | LAB | Ø |
| MA-14-0074 | 2653 | Tournament Lab může plně testovat nižší/vymyšlený turnaj | PARTIAL | PARTIAL | LAB | Ø |
| MA-14-0075 | 2653 | Tournament Lab může testovat nestandardní formát | PARTIAL | PARTIAL | LAB | Ø |
| MA-14-0076 | 2653 | Individuální MS a Finals v pre-alpha | PARTIAL | PARTIAL | FAX | Ø |
| MA-14-0077 | 2653 | Olympiáda/týmy/junioři neblokují první akceptaci | UNDECIDED | UNDECIDED | M scope | Ø |

Dílčí vzorek 77 ID, 70 účinných, B 70 / C 70 posouzených. Neuzavřeno: úplný katalog atomárně, překryvy §4, skutečné sportovní souhrny a originální Season Category identity. Další volné ID MA-14-0078.

**Residual reuse §4/R4H:** 18 dříve U v §14.1 (0002–0004, 0008–0010, 0013–0021, 0024–0026) posouzeno pouze na stejných pinech přes konkrétní category service/router/template/native edition model, nikoli další runtime. Historický Category graph a authoring/parent/tier/lifecycle/explicit mid-season change nesou deficit; dílčí season points/snapshot a history regeneration nemají vlastní category operation. [Podrobný R4H](chapter_04.md). Ponechán rozdíl mezi generic sportovními parametry a chybějícím authoringem.

## Residual R14CAT/FIX/F2 · §14.1–3 · 23.12. 18:44 CET

**R14CAT:** [B/C CategoryService](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/category_service.py#L51-L90) only derives read-only summaries from current template set by name slug; no Category hard-delete API, but when templates disappear a category can disappear from this view, which is not an immutable historical category registry. Saved sport payloads separate; absence of write endpoint is not complete history retention proof. P 0011, no observed deletion of a Saved historical result. No system-change authority to apply ordinary boundary-only reorganization (N 0023; §4 R4H no graph, §6 transition native clock guarded). [SeasonCategoryPointsService](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_category_points_service.py#L64-L106) direct source replacement for season, T14-1 independent initialized S2 unchanged after S1 source edit. Actual native Saved Edition stores explicit point table, recorded ranking source and immutable publication separate (§13/18). P 0038/39 for historical invariant: supported frozen sources exist, no generic Category×Run×Season version activation with all future dependencies and full proof; source edit not proof of actual rewritten sport. Recommend source vs Run policy separate, no generic deletion used identity, verify one actual continued Season Category policy change after writer available rather than repeat T14-1.

**R14FIX:** exact [stock UI category catalogue B/C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/tour/tournamentCategoryCatalog.ts#L201-L289) defines Challenger 100/80/60/40 (4/11 nominal MSA values, missing 90/85/70/65/55/50/45) and Future 25/15/10/5 (4/5 nominal ISD values, missing 20), labels also lack prefix. It is actual stock TS catalog plus statically authored UI tests for four Tour groups, not full Official Category Package. B/C [mvp_templates](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/config/tournament_templates/mvp_templates.json) only four World/Elite templates; [TourLevel backend](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/models.py#L18) only WORLD/ELITE. P 0047/48 due partial UI representation, not proven selectable lower-tier typed sport. Exact ATP source catalogue separate, D06 actual reference World Tour 76 vs old 80, not a requirement to add the old nominal lower list to every Run. No new names or values.

**R14F2 — actual played rollups ≠ summary sport.** Neither pin has separate lower-tour summarized simulation authority found by production source searches summary-only/aggregate-result/lower-tier simulation and actual writer reads. [C native FAX v0.3 season](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_fax_v03_season.py#L99-L106) World Tour mapping only and checks actual World Tour edition source; old full match/tournament sim and Tournament Lab separately exist. [RankingTournamentIngestion](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/ranking_tournament_ingestion.py#L25-L69) requires trusted Run/Branch, actual completed result and award fingerprints; [FullSimulationSummary](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/full_simulation_summary.py#L65-L90) projects champion/finalist/week from actual existing owned source, not generating a sport result without matches. A rollup of played tournament retains valid results, but cannot satisfy new summarized-only participant/stage/title/points/payout authority, no fake match IDs/rallies/H2H, or consequences/occupancy/travel and manual revision. N for MA-14-0055–65 and 0067–72 scoped to nonexistent Summary mode, not 17 separate confirmed incidents and not failure of normal full match history. §18/19/21 existing award, payout and history depend on correct source; §17 model-composition profile missing. Exact 14.3 M2649 is decided in principle for PA, lower-tour event counts/maths/schema open; do not silently downgrade that requirement, but D06 formal FAX reference gate counts only World Tour 76. Full Elite season specifically not required; missing aggregate ability is a broader ecosystem gap, not evidence 76-edition test has failed. D07 full logs for actually played matches retained: never substitute summary for already simulated/logged history. 
**Recommendation, not decision:** separate typed summary-sport source with participants and final stages, labeled provenance not match result, one source per Edition, immutable event-level sport/points/finance receipt ledger, optional occupancy/health/travel effects with explicit confidence scope. Keep ranking award source type and actual-match history explicitly disjoint; no invented score/length/H2H or payout tables, allow only future owner-approved configured modes. First deliver reliable World Tour career and explicit acceptance decision on lower-tour coverage; do not lock optimization to arbitrary synthetic results.

**Lokátory:** M2555 chapter scope→§4/R4H and MA-14-0001–23; M2573 mutable parameter intro→0026–34; M2597 catalogue intro→0045–50. Three aliases. All 70 recorded eligible B/C assessed, U0/0 (77 stable IDs); no new runtime tests or MA, full semantic denominator remains open. Next §26.
