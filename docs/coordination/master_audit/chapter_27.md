# §27 — Design a UX

23. 12. 2026 · Master M4882–5255. První prioritní výřez §27.17–20 (M5079–5147), schválený PA Admin. Zbývají §27.21–25 a §27.1–16. Piny B/C v [registru](source_registry.md). Stav UI a skutečné sportovní autority se hodnotí odděleně: chybný nebo prázdný UI vstup nespraví správná doménová služba a naopak. Není cílem kosmetika ani plný Viewer.

## Alias existujících požadavků bez nového ID
- M5081: MA-03-0302, 0307, 0324–0326, 0338 (neutrální Home, recent Run, kontext); §2 a §8 Save/Draft ochrana M5083.
- M5108: §3/7 a §2 kontext, Branch bez Main/Official nadřazenosti, historie a Restore.
- M5112 hybrid/Player schema a M5121–23 selektivní přenos: §4 + §8, T04-1 (nevybraný dependency), V19 §2; níže jen konkrétní zobrazení a uživatelský tok, nikoli duplicitní sportovní pravidla.
- M5130/5145 generátor: §9/U, FIND-09-001–006 a §5, stávající MA-09 IDs; níže zejména frontend parita a scope.
- M5135–38 datový kontrakt a interpolation/CSV cross-link §5 T05-3/4, neměnit původní ID. M5102 a M5140 nemění scope ani otevřenou matematiku.

## Důkazy

- **HOME** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunPage.tsx). Identita/saved HEAD/draft/clock, readiness po ověření všech identit; Next, Needs Attention, World activity (bounded Saved Calendar). Historické zobrazení otevřeně uvádí lokátory bez ostatních historických projekcí. §2/FIND-02-003 a §25 readiness; žádný nový browser běh.
- **CAT** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/admin/packageCatalog.ts) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/admin/packageCatalog.ts). Katalog odvozen jen z WorldPackage registru; de-dup key world:world_id, World+Countries jen při skutečném country_count >0, žádný synthesized hybrid. Ostatní zdroje, ATP a šablony mimo catalogFromWorlds.
- **PK** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/admin/PackagesHomePage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/admin/PackagesHomePage.tsx). Category hub, All packages a vlastní list, hybrid/Player registr označeny nedostupnými. World detail default Overview, Contents, Validation s přesnou identitou, severity/outcome/search; link na použití, custom copy/edit; source-specific export explicitně nedostupný (L292). §2 FIND-02-004 k zavádějícímu ATP textu.
- **AP** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/admin/WorldPackageApplyPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/admin/WorldPackageApplyPage.tsx). Tři kroky, explicitní Run+Branch, vytvoření Runu odkazem (pak návrat), výběr entit a conflict resolutions, preview scoped k source/head/draft/fingerprint, konkrétní diff, Confirm a zvlášť Save. §4 T04-1 dokládá, že validace neukáže určitý unresolved dependency před potvrzením; samotný wizard není zárukou správné serverové validace.
- **PL** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/PlayersPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/PlayersPage.tsx). Canonical current Saved table, name/profile link, země, age/status/OVR/Potential/Ranking/NR. Search/filters/paging, nepřevádí legacy 1–99 na OVR. L85–102: historická projekce není podporována a Create/Import nejsou napojené na canonical Working Draft. Výslovný bezpečný fail-closed, nikoli náhrada historie.
- **GEN** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunPlayerGeneratorPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunPlayerGeneratorPage.tsx). Jedna route, L30–32 a 56–63: čtyři pevné kalendářové parametry (W61, offset37, start2000, season_count50) přepnou na RunInitialWorldSetupPanel; jiné na RunCalendarPlayerPreviewPanel. §9/U již popisuje různé request shapes a vlastní API probe, neopakováno.
- **G1** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunInitialWorldSetupPanel.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx). Classic bohatý editor s podmínkami, exact country quotas, locks, proposals, bulk staged before/after a Undo, save/adopt, historical guard. §9 T a FIND-09-001/002 o skutečných omezeních, tedy nelze potvrdit celé Keep.
- **G2** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunCalendarPlayerPreviewPanel.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunCalendarPlayerPreviewPanel.tsx). L24–54 pouze World/seed/count/minAge/maxAge, 1–10000 (128 default), scope token proti delayed responses. L90–103 read-only tabulka 50 řádků, chybí individuální editor a návrhy/Keep v tomto panelu. PopulationControls samostatně review/adopt a Save.
- **INT** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/TalentIntakePage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/TalentIntakePage.tsx). Preview 15letého season cohort, search country totals, materialization explicit, persisted forecast vs generated quality, prospect list. Není automaticky actual released at chosen week; §5 zachycuje rozdíl native vs legacy annual cohort.
- **W** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunWorldPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunWorldPage.tsx). Saved Run World detail, country search a region filter, population source year, tabs overview/population/ratings/players/records/tournaments. Population incomplete label (L323–328), rating availability count rather than six optional columns; separate current/archived source. Country UI zde není plnohodnotný editor.
- **N** · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedGen2Pages.tsx): C native dedicated route L247–265 záměrně nemountuje stock Layout, má vlastní jednoduchý jazykový shell. Proto žádný ve stock UI nalezený full workflow automaticky neprokazuje C nativní Admin.
- **M** · přesný řádek Masteru. **OLD** · příslušné důkazy v již auditovaných kapitolách; žádný rerun v této dávce. Všechny výše uvedené stock UI soubory mají shodné bloby B/C.

## Nálezy a vlastní doporučení

- **FIND-27-001 · P1 · PA Admin roster**: PlayersPage záměrně blokuje historický checkpoint a neumožňuje Create/Import do canonical Working Draft. Bezpečné chování je lepší než falešná historie, ovšem nesplní schválené M5126. C má samostatný nativní browser shell a exact public player reader (§23/G), ne důkaz kompletované Admin cesty. **PROPOSAL-27-001:** jeden acceptance slice na běžném nativním Adminu: vytvořit nebo importovat jednoho hráče do konkrétního Draft, Save, historická revize před/po, otevřít profil a navázat příslušný zápas; nedostupné pole zůstane nedostupné. Nepřidávat druhý legacy zápis.
- **FIND-27-002 · P1 · parita FAX/ATP generator frontendu**: nad totožnou route bohaté generation flow v přesné původní W61 konfiguraci, pro všechny ostatní i ATP W52 pouze World/seed/count/age a read-only preview. Právě zde chybí country quotas, group/individual edit, Keep a saved proposals, které bohatý panel nabízí. §9/U dříve zachytil dispatch a field-lock defect; nyní konkrétní UI kontrakt včetně M5145. **PROPOSAL-27-002:** společný kalendářově nezávislý request + capability manifest a jediný editor, nikoli kopírovat legacy panel na každý sport; především ověřit stejné schválené constraint a Save chování v W52/W61. Náklady a pořadí řešit po stabilizaci authority, bez automatického přepisu sportovních pravidel.
- **FIND-27-003 · P2 · Packages status**: catalog dobře neduplikuje World a nepředstírá hybrid. Samostatný source-specific export chybí, detail je prakticky World-centric; ATP reference odděleně. Neoznačovat All packages za kompletní seznam všech budoucích typů. **PROPOSAL-27-003:** až budou typy skutečně implementované, zobrazit jedinou identitu s explicitním contained-types seznamem; omezit kosmetiku před podporou all mandatory career package composition.

## Matice požadavků

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-27-0001 | 5081 | Globální Home tři vstupy se skutečným stručným souhrnem | PARTIAL | PARTIAL | OLD §3/0302–0307 N | Ø |
| MA-27-0002 | 5081 | Přesné souhrnné položky a akce | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0003 | 5083 | Run Management centrální nastavení, overrides, Packages | PARTIAL | PARTIAL | OLD §2/4 N | Ø |
| MA-27-0004 | 5083 | Run Management import/export, zálohy, validace, storage | PARTIAL | PARTIAL | OLD §24/25 N | Ø |
| MA-27-0005 | 5083 | Kontextový import hráčů u Players | NOT IMPLEMENTED | PARTIAL | PL N; C native scope nedoložen | Ø |
| MA-27-0006 | 5083 | Kontextový import zemí u World | PARTIAL | PARTIAL | W AP | Ø |
| MA-27-0007 | 5086 | World zahrnuje populace, atributy, Talent Preview a forecast-realized | PARTIAL | PARTIAL | W INT N | Ø |
| MA-27-0008 | 5087 | Players zahrnuje profil, development, health, training, creation/generation | PARTIAL | PARTIAL | PL GEN N | Ø |
| MA-27-0009 | 5088 | Tour zahrnuje seasons/calendar/systémy, Series/Editions, entry/draw/match/results | PARTIAL | PARTIAL | OLD §13–17 N | Ø |
| MA-27-0010 | 5089 | Rankings & Analytics obsahuje ranking a podklady, stats/H2H/records/comparisons | PARTIAL | PARTIAL | OLD §18/21 N | Ø |
| MA-27-0011 | 5090 | Simulation ovládá rozsahy, transition, AI intervention/stop policy | PARTIAL | PARTIAL | OLD §17 N | Ø |
| MA-27-0012 | 5090 | Zápas lze krokovat z detailu | PARTIAL | PARTIAL | OLD §16/23 N | Ø |
| MA-27-0013 | 5091 | History & Branches historie, mapa, uložené verze/Compare/Restore | PARTIAL | PARTIAL | OLD §7/24 | Ø |
| MA-27-0014 | 5091 | World Event, AI decision history, Audit Log samostatné podstránky | NOT YET AUDITED | NOT YET AUDITED | OLD §25 | Ø |
| MA-27-0015 | 5094 | Home nahoře identita a draft stav | IMPLEMENTED | PARTIAL | HOME N | Ø |
| MA-27-0016 | 5095 | Dva segmentované season/week progress ukazatele | PARTIAL | PARTIAL | HOME N | Ø |
| MA-27-0017 | 5096 | Další postup nejbližší události, running/paused task a link | PARTIAL | PARTIAL | HOME N | Ø |
| MA-27-0018 | 5097 | Needs attention konkrétní errors/warnings/manual decision + přímá cesta | PARTIAL | PARTIAL | HOME N; §25 | Ø |
| MA-27-0019 | 5098 | World activity stručné skutečné výsledky, rank, health, talents, records | PARTIAL | PARTIAL | HOME N | Ø |
| MA-27-0020 | 5098 | Otevření posledního simulation summary | PARTIAL | PARTIAL | HOME N | Ø |
| MA-27-0021 | 5100 | Pravdivý empty state a prázdný Run použitelný | PARTIAL | PARTIAL | HOME N | Ø |
| MA-27-0022 | 5100 | Nedostupný zdroj není nulový počet/žádné problémy | PARTIAL | PARTIAL | HOME | Ø |
| MA-27-0023 | 5100 | Přesná paleta, velikosti, metriky a vztah progress k view time | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0024 | 5108 | Globální Runs rozbalí pouze branche konkrétního Runu | PARTIAL | PARTIAL | OLD §3/7 N | Ø |
| MA-27-0025 | 5108 | Rozbalený řádek název, skutečný season/week, akce Open; unknown není W1 | PARTIAL | PARTIAL | OLD §3/7 N | Ø |
| MA-27-0026 | 5108 | Metriky, filtry, sort, rychlé otevření poslední branche | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0027 | 5110 | Packages category hub s vlastními stránkami | IMPLEMENTED | IMPLEMENTED | PK CAT | Ø |
| MA-27-0028 | 5110 | All packages společný hledatelný/filtrovatelný seznam | PARTIAL | PARTIAL | PK CAT | Ø |
| MA-27-0029 | 5110 | Nabídka od skutečně podporovaných dat a typů | PARTIAL | PARTIAL | PK CAT | Ø |
| MA-27-0030 | 5112 | Hybrid skutečný obsah se ukáže ve všech odpovídajících kategoriích a Hybrid | NOT IMPLEMENTED | NOT IMPLEMENTED | PK CAT | Ø |
| MA-27-0031 | 5112 | Obsahové štítky hybridu | NOT YET AUDITED | NOT YET AUDITED | PK CAT | Ø |
| MA-27-0032 | 5112 | All packages jedna identita bez duplicit | PARTIAL | PARTIAL | CAT | Ø |
| MA-27-0033 | 5112 | Dependency sama neznamená contained data | IMPLEMENTED | IMPLEMENTED | CAT PK | Ø |
| MA-27-0034 | 5114 | Package detail default Overview | PARTIAL | PARTIAL | PK (World) | Ø |
| MA-27-0035 | 5115 | Overview jméno/description/version/origin a skutečný obsah | PARTIAL | PARTIAL | PK | Ø |
| MA-27-0036 | 5116 | Contents podle typu a detail položky | PARTIAL | PARTIAL | PK | Ø |
| MA-27-0037 | 5117 | Validation errors/missing/warnings s přímým dotčeným objektem | PARTIAL | PARTIAL | PK | Ø |
| MA-27-0038 | 5119 | Package detail umožňuje Apply, copy a podporovaný export | PARTIAL | PARTIAL | PK; §24 | Ø |
| MA-27-0039 | 5119 | Nedostupná akce poctivě označena | IMPLEMENTED | IMPLEMENTED | PK | Ø |
| MA-27-0040 | 5121 | Samostatná stránka Apply a tři logické kroky | PARTIAL | PARTIAL | AP | Ø |
| MA-27-0041 | 5121 | Run/Branch volba a možnost vytvořit nový Run | PARTIAL | PARTIAL | AP | Ø |
| MA-27-0042 | 5121 | Po apply otevřít cílový Run | PARTIAL | PARTIAL | AP | Ø |
| MA-27-0043 | 5123 | UI explicitně vybírá část obsahu | PARTIAL | PARTIAL | AP | Ø |
| MA-27-0044 | 5123 | UI konkrétní before-after hodnoty, selected/unselected rozlišení | PARTIAL | PARTIAL | AP | Ø |
| MA-27-0045 | 5123 | Po změně selection nový scope preview a validation | PARTIAL | PARTIAL | AP; §4 T04-1 | Ø |
| MA-27-0046 | 5123 | Stale preview invalidation po změně source/target | PARTIAL | PARTIAL | AP; §4 V19 | Ø |
| MA-27-0047 | 5123 | UI missing dependencies/conflict vysvětlí ve správném scope | PARTIAL | PARTIAL | AP; §4 T04-1 | Ø |
| MA-27-0048 | 5126 | Players tabulka se jménem a odkazem na konkrétní profil | IMPLEMENTED | PARTIAL | PL N | Ø |
| MA-27-0049 | 5126 | Země, věk, status, OVR, Potential OVR a Ranking/NR | PARTIAL | PARTIAL | PL N | Ø |
| MA-27-0050 | 5126 | Hledání a filtry | IMPLEMENTED | PARTIAL | PL N | Ø |
| MA-27-0051 | 5126 | Create/Generate/Import v toolbaru | PARTIAL | PARTIAL | PL N | Ø |
| MA-27-0052 | 5126 | Seznam a profil respektují vybraný historický čas | PARTIAL | PARTIAL | PL N; FIND-27-001 | Ø |
| MA-27-0053 | 5126 | Nedostupnou historii nenahradí současným rostery | IMPLEMENTED | PARTIAL | PL N | Ø |
| MA-27-0054 | 5128 | Samostatný profil s Overview/Attributes/Career tabs | NOT YET AUDITED | NOT YET AUDITED | PL; §21 | Ø |
| MA-27-0055 | 5128 | Overview základ/ranking/OVR/potential/status/participation | PARTIAL | PARTIAL | OLD §2/21 | Ø |
| MA-27-0056 | 5128 | Attributes skupiny a dostupný vývoj | PARTIAL | PARTIAL | OLD §11 | Ø |
| MA-27-0057 | 5128 | Career matches/tournaments/placements/ranking se season filtrem | PARTIAL | PARTIAL | OLD §21 | Ø |
| MA-27-0058 | 5128 | Hlavička jméno/země/věk/status a čtecí default | NOT YET AUDITED | NOT YET AUDITED | PL | Ø |
| MA-27-0059 | 5128 | Edit explicitní a podporované otevření Player Test Lab | NOT YET AUDITED | NOT YET AUDITED | PL | Ø |
| MA-27-0060 | 5130 | Jediná route generátoru, bez World/Custom volby | IMPLEMENTED | PARTIAL | GEN N | Ø |
| MA-27-0061 | 5130 | Frontend společné podmínky, groups, další vyhledatelné conditions | PARTIAL | PARTIAL | GEN G1 G2 | Ø |
| MA-27-0062 | 5130 | Viditelné výjimky a shrnutí | PARTIAL | PARTIAL | G1 G2 | Ø |
| MA-27-0063 | 5130 | Editovatelné preview s Keep/regenerací | PARTIAL | PARTIAL | G1 G2; §9/FIND-09-001 | Ø |
| MA-27-0064 | 5132 | Talent Intake tabulka všech zemí i 0, search/filters | PARTIAL | PARTIAL | INT | Ø |
| MA-27-0065 | 5132 | Ročník sezona 15 let a birth year uveden | PARTIAL | PARTIAL | INT | Ø |
| MA-27-0066 | 5132 | Očekávaný počet vs actual revealed k selected week | PARTIAL | PARTIAL | INT; §5 | Ø |
| MA-27-0067 | 5132 | Očekávaný a actual potential band distribution | PARTIAL | PARTIAL | INT; §5 | Ø |
| MA-27-0068 | 5132 | Rozlišený průběžný/uzavřený intake, click country actual roster | PARTIAL | PARTIAL | INT | Ø |
| MA-27-0069 | 5132 | Budoucí vrstva oddělená a nepředstírá realitu | PARTIAL | PARTIAL | INT | Ø |
| MA-27-0070 | 5134 | Run World Countries table a samostatný profil | IMPLEMENTED | PARTIAL | W N | Ø |
| MA-27-0071 | 5134 | Vlajka/název/region/populace vybraného roku | PARTIAL | PARTIAL | W | Ø |
| MA-27-0072 | 5134 | Počty released hráčů původ vs reprezentace separátně | NOT YET AUDITED | NOT YET AUDITED | W | Ø |
| MA-27-0073 | 5134 | Šest ratingů jako volitelné sloupce | PARTIAL | PARTIAL | W | Ø |
| MA-27-0074 | 5134 | Search/filters, Přidat zemi a Import | PARTIAL | PARTIAL | W AP | Ø |
| MA-27-0075 | 5134 | Country profil Overview, Population, Sport, Talents/Players | IMPLEMENTED | PARTIAL | W N | Ø |
| MA-27-0076 | 5135 | Population graph s tabulkou roků a intervalem | NOT YET AUDITED | NOT YET AUDITED | W | Ø |
| MA-27-0077 | 5135 | Population editor individual edit, vložení/import rows | PARTIAL | PARTIAL | W; §5 | Ø |
| MA-27-0078 | 5135 | Dávkový before/after diff s generation impact | NOT YET AUDITED | NOT YET AUDITED | W; §5 | Ø |
| MA-27-0079 | 5135 | Chybějící rok/nearest source viditelně a fallback není explicit data | IMPLEMENTED | PARTIAL | W N | Ø |
| MA-27-0080 | 5135 | Dotčené předpřipravené profily označit v editoru | NOT YET AUDITED | NOT YET AUDITED | W; §5 | Ø |
| MA-27-0081 | 5138 | Rating editor matice země × 6 ratingů, year/period | NOT YET AUDITED | NOT YET AUDITED | W | Ø |
| MA-27-0082 | 5138 | Jednotlivá buňka nebo explicitní bulk selection | NOT YET AUDITED | NOT YET AUDITED | W | Ø |
| MA-27-0083 | 5138 | Before/after diff včetně time/gen dopadu | NOT YET AUDITED | NOT YET AUDITED | W | Ø |
| MA-27-0084 | 5138 | Interpolovaná explicitní editace vytvoří kotvu, import scale/history | PARTIAL | PARTIAL | W; §5 T05-3/4 | Ø |
| MA-27-0085 | 5145 | Samostatná stránka generátoru, nikoli modal wizard | IMPLEMENTED | PARTIAL | GEN N | Ø |
| MA-27-0086 | 5145 | Sbalitelný levý panel conditions/groups/presets rozšiřuje tabulku | PARTIAL | PARTIAL | G1 G2 | Ø |
| MA-27-0087 | 5145 | Pravý summary/varování/list | PARTIAL | PARTIAL | G1 G2 | Ø |
| MA-27-0088 | 5145 | Klik hráč otevře postranní editor, zachová pozici a kontext | PARTIAL | PARTIAL | G1 G2 | Ø |
| MA-27-0089 | 5145 | Generovat, uložit návrh, přidat do Runu odlišit od Save | PARTIAL | PARTIAL | G1 G2 | Ø |
| MA-27-0090 | 5145 | UI velké dávky, 128 není product limit | PARTIAL | PARTIAL | G1 G2 (1000 vs 10000) | Ø |

**Součet prvního výřezu:** 90 ID, 87 účinných, 75 B / 75 C posouzených, 0 nově ověřených průchodů. Další volné MA-27-0091.
