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
| MA-27-0014 | 5091 | World Event, AI decision history, Audit Log samostatné podstránky | PARTIAL | PARTIAL | R27UX + OLD §25 | Ø |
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
| MA-27-0031 | 5112 | Obsahové štítky hybridu | PARTIAL | PARTIAL | R27UX + PK CAT | Ø |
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
| MA-27-0054 | 5128 | Samostatný profil s Overview/Attributes/Career tabs | PARTIAL | PARTIAL | R27UX + PL; §21 | Ø |
| MA-27-0055 | 5128 | Overview základ/ranking/OVR/potential/status/participation | PARTIAL | PARTIAL | OLD §2/21 | Ø |
| MA-27-0056 | 5128 | Attributes skupiny a dostupný vývoj | PARTIAL | PARTIAL | OLD §11 | Ø |
| MA-27-0057 | 5128 | Career matches/tournaments/placements/ranking se season filtrem | PARTIAL | PARTIAL | OLD §21 | Ø |
| MA-27-0058 | 5128 | Hlavička jméno/země/věk/status a čtecí default | PARTIAL | PARTIAL | R27UX + PL | Ø |
| MA-27-0059 | 5128 | Edit explicitní a podporované otevření Player Test Lab | PARTIAL | PARTIAL | R27UX + PL | Ø |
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
| MA-27-0072 | 5134 | Počty released hráčů původ vs reprezentace separátně | NOT IMPLEMENTED | NOT IMPLEMENTED | R27WORLD + W | Ø |
| MA-27-0073 | 5134 | Šest ratingů jako volitelné sloupce | PARTIAL | PARTIAL | W | Ø |
| MA-27-0074 | 5134 | Search/filters, Přidat zemi a Import | PARTIAL | PARTIAL | W AP | Ø |
| MA-27-0075 | 5134 | Country profil Overview, Population, Sport, Talents/Players | IMPLEMENTED | PARTIAL | W N | Ø |
| MA-27-0076 | 5135 | Population graph s tabulkou roků a intervalem | PARTIAL | PARTIAL | R27WORLD + W | Ø |
| MA-27-0077 | 5135 | Population editor individual edit, vložení/import rows | PARTIAL | PARTIAL | W; §5 | Ø |
| MA-27-0078 | 5135 | Dávkový before/after diff s generation impact | PARTIAL | PARTIAL | R27WORLD + W; §5 | Ø |
| MA-27-0079 | 5135 | Chybějící rok/nearest source viditelně a fallback není explicit data | IMPLEMENTED | PARTIAL | W N | Ø |
| MA-27-0080 | 5135 | Dotčené předpřipravené profily označit v editoru | NOT IMPLEMENTED | NOT IMPLEMENTED | R27WORLD + W; §5 | Ø |
| MA-27-0081 | 5138 | Rating editor matice země × 6 ratingů, year/period | PARTIAL | PARTIAL | R27WORLD + W | Ø |
| MA-27-0082 | 5138 | Jednotlivá buňka nebo explicitní bulk selection | PARTIAL | PARTIAL | R27WORLD + W | Ø |
| MA-27-0083 | 5138 | Before/after diff včetně time/gen dopadu | PARTIAL | PARTIAL | R27WORLD + W | Ø |
| MA-27-0084 | 5138 | Interpolovaná explicitní editace vytvoří kotvu, import scale/history | PARTIAL | PARTIAL | W; §5 T05-3/4 | Ø |
| MA-27-0085 | 5145 | Samostatná stránka generátoru, nikoli modal wizard | IMPLEMENTED | PARTIAL | GEN N | Ø |
| MA-27-0086 | 5145 | Sbalitelný levý panel conditions/groups/presets rozšiřuje tabulku | PARTIAL | PARTIAL | G1 G2 | Ø |
| MA-27-0087 | 5145 | Pravý summary/varování/list | PARTIAL | PARTIAL | G1 G2 | Ø |
| MA-27-0088 | 5145 | Klik hráč otevře postranní editor, zachová pozici a kontext | PARTIAL | PARTIAL | G1 G2 | Ø |
| MA-27-0089 | 5145 | Generovat, uložit návrh, přidat do Runu odlišit od Save | PARTIAL | PARTIAL | G1 G2 | Ø |
| MA-27-0090 | 5145 | UI velké dávky, 128 není product limit | PARTIAL | PARTIAL | G1 G2 (1000 vs 10000) | Ø |

**Součet prvního výřezu:** 90 ID, 87 účinných, 75 B / 75 C posouzených, 0 nově ověřených průchodů. Další volné MA-27-0091.


## Druhý výřez §27.21–25 (M5148–5255)

Vlastní T27-1 níže. Zbytek statická kontrola. Aliasy: M5150 → §9/§27.17–20 (Keep, bulk, Undo); M5152 → MA-27-0007, 0070–0080, nově jen přesné metriky. M5156 a M5234–51 sportovní statistiky → §21, M5162/64 → §13/15, M5168 → §23/§16, M5170/5210/5220 → §17 (DR/NF/TK), M5183/85 → §7 a §24, M5214/16 → §25 a §23, M5226 → §25/Notes, M5236 → §23/Saved Views (M6424 odklad pokročilé správy). Níže konkrétní nové UX detaily; žádné nové duplicity sportovních pravidel.

### Důkazy

- **CR** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunWorldCountryRecords.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunWorldCountryRecords.tsx). Saved exact Run/Branch/revision/country, three period options, coholders a source links. L58 a L145–156 používají 61/50 a hardcoded season labels, historical profile links disabled. RunWorldPage předává time.presentSeason/week i při historical selection; neprokazuje únik budoucích výsledků, protože zdroj je pinned Saved.
- **CT** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/runWorldCountryTournaments.ts) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/runWorldCountryTournaments.ts). calendarSeasonIndex a accepted season labels 2000–2049/50 seasons, fixed 61 week validation; location from Edition payload and sorted. T27-1.
- **CP** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/runCountryRecordPeriods.ts) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/runCountryRecordPeriods.ts). validPoint, parsePeriod, sportLabel, ordinal používají pevné W61/50/2000. T27-1 reálná TS funkce, bez browseru.
- **CAL** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/SavedTourCalendarPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedTourCalendarPage.tsx). Saved Run/Branch/Revision/Season, week and list views, filter, links; weekCount=model.week_count pro data, ale 61 label a 50/2000 season selector. Nezaměnit s native Managed calendar.
- **ED** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/SavedTourEditionPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedTourEditionPage.tsx). Šest tabs, phase toggle pouze draw, relevantní ostatní sekce main/qualification anchors; ověřené group tables, links a source guard. Read-only Saved detail neplní sám canonical live authoring.
- **MATCH** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/SavedTourMatchDetailPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedTourMatchDetailPage.tsx). Shodný B/C: tabs a read-only archived score/cursor, L254 pre-match states a nonstandard termination reason explicitně nedostupné, L296 duration/physical states unavailable. M5168 fyzické/mentální události viz §23 FIND-23-002.
- **COMPARE** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/SavedStatesComparePage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedStatesComparePage.tsx). Same selected Branch reachable saved revisions, exact A/B, differences/all, source detail, read-only. Ne claims plné cross-branch/Run coverage; separate page viz §7.
- **REV** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/SavedRevisionHistoryPanel.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/SavedRevisionHistoryPanel.tsx). Explicitní fork / inspect / restore with own confirmation, Saved previous head retained. §7 V evidence already.
- **SIM** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/FullSimulationServerTasks.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/FullSimulationServerTasks.tsx). Task state, actual blockers, explicit resumed/recovered same command, native entry/result/season review, separate Save, frozen confirmations. Generic controls separate.
- **MON** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/AdminSimulationMonitor.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/AdminSimulationMonitor.tsx). Opt-in session toggle, 30s active-tab poll, no background fetch; exact Run/Branch/task links, terminal notice link, ambiguous candidates withheld. Not proof process healthy; no forced navigation.
- **PROG** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/FullSimulationTaskProgressEvidence.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/FullSimulationTaskProgressEvidence.tsx). Original native target, week transition distance not work completion, ETA unavailable, last 3 control events. No fabricated time.
- **NT** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/FullSimulationTasksNative.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/FullSimulationTasksNative.tsx). Typed native target open week or saved Run closure, operator/why, pause/stop, closure review, not general retarget. Native summary frozen start/end/revisions and Edition IDs (L146–176); expressly no names/winners/ranking changes/watched events.
- **TASK** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/full_simulation_tasks.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/full_simulation_tasks.py). Global lease claim / recovery and persistent server task. See §17/TK; source matches technical ownership, cannot infer UI branch-switch edit lock coverage.
- **FOLLOW** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/FollowAlertsPanel.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/FollowAlertsPanel.tsx). Run-based follows and alerts, exact Saved Branch/revision, filters and mark-read/hide, player/country logic. §25 notifications. No general stop-rule editor in this panel.
- **CAR** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/PlayerCareerPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/PlayerCareerPage.tsx). Trend summary, career timeline and result timeline; §21 canonical native reader schema gap remains.
- **OLD**: §17 DR/NF/TK, §21/25/23 existing scope evidence; §5/9/13/15/18 previously audited sport rules. **U** means unverified, not absence. No broad test rerun.


### T27-1 — Country records period genuinely accepts non-existent W53 and fixes year labels

Node v24.24.0, B and C both identical blobs for `runCountryRecordPeriods.ts` (SHA-256 7df9eb3d955dba43a6a73cbf0a5795193f04e6a60553a56b6ebd424598b9236e) and `runWorldCountryTournaments.ts` (0d5145cb3b23a9ad8e69794fd687450c82d8b301afe5a248502800b912d2ec37). Extracted exact C source to temp files; only extensionless import modified to explicit .ts for Node ESM; no production modification. Called real exported functions:
- `validPoint({season:0,week:53}) = true`; `validPoint({season:50,week:1}) = false`.
- `parsePeriod(new URLSearchParams('rperiod=season&rseason=0'),{season:1,week:5})` returns from S1W1 to S1W61. With custom from S1W53 to S2W5 accepted, so for W52 wrong boundary is selectable. No calendar argument exists. Correct for original W61 geometry, not all Run clocks.
- `sportLabel({season:0,week:52}) = "2000/2001 · Week 52"`; `calendarSeasonIndex("1999/2000") = null`. A 2026 start or W52 calendar cannot be bound to the correct labels by this helper. It is not proof actual results are leaked or corrupted.
- SavedTourCalendarPage unlike CP uses validated model.week_count for tiles but still displays fixed 61-week label and fixed 2000/50 season selector. Native route separate. No broad browser runs.

### Findings and proposals

- **FIND-27-004 · P1 (PA history across calendars)**: T27-1 and CR/CT/CAL prove fixed FAX historical navigation. W52 allows nonexistent boundary W53, finished season always ends W61 and displays fixed year labels; arbitrary ≥51 seasons not supported. Historical CR exact Saved data prevents actual new rows; UI passes present clock rather than selected historical clock, so period ceiling metadata needs proof. **PROPOSAL-27-004:** shared RunCalendar scope for calendar, country records/hosted Editions and ranking UI; exact view clock separate from present. Test W52, W61, start 2026, 51st season and earlier Save with same country; avoid universal hardcoded conversion. No retrospective renaming of actual saved IDs/records.
- **FIND-27-005 · P1 (PA simulation utility)**: Native target week / closure only and explicit pause/stop/resume; generic retarget already exists (see §17 DR/NF); native state frozen target. User can get terminal actual week/Edition IDs but names/winners, ranking and followed facts expressly unavailable. Monitor is opt-in polling, not permanent direct controls. Full simulation manual reviews/save already FIND-17-002, do not duplicate. **PROPOSAL-27-005:** one acceptance scenario: task runs on A; inspect B; stop in A safe boundary, retain uncommitted results, resume same target, change goal, end and inspect fully source-linked frozen summary after further simulation. Keep truthful ETA unavailable. Build general stop rules only over existing typed decision/slot authority; avoid per-event re-sim for estimating AI until mandatory gameplay is solid.
- **FIND-27-006 · P1 (PA match audit)**: Saved overview explicitly omits pre-match state and nonstandard termination reason, so from-match historical player comparison and diagnostic package need separate proof, not fulfilled by paired Lab's historical source or A/B compare (§22/§23). **PROPOSAL-27-006:** same immutable source bundle for Match Detail, Compare and Lab; include available input fields with hash/version/revision, explicit unavailable status; no substituting current values or seed-alone reproduction claim.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-27-0091 | 5152 | World identita, zvolený rok, package a Runové úpravy | PARTIAL | PARTIAL | W | Ø |
| MA-27-0092 | 5152 | Souhrn country count, světová populace, počet neúplných | IMPLEMENTED | PARTIAL | W N | Ø |
| MA-27-0093 | 5152 | Population neúplná výslovně, počet mezer jen informativní | IMPLEMENTED | PARTIAL | W N | Ø |
| MA-27-0094 | 5154 | Country šest přesně vymezených záložek | IMPLEMENTED | PARTIAL | W N | Ø |
| MA-27-0095 | 5154 | Country detail header country/year, oddělené Region/Travel/Timezone | IMPLEMENTED | PARTIAL | W N | Ø |
| MA-27-0096 | 5154 | Country detail graf/tabulka/edit provenance | PARTIAL | PARTIAL | W §5 | Ø |
| MA-27-0097 | 5154 | Players/Talent actual/forecast/intake/opt-in | PARTIAL | PARTIAL | W INT | Ø |
| MA-27-0098 | 5154 | Návrat se zachováním filtrů a scroll pozice | PARTIAL | PARTIAL | W | Ø |
| MA-27-0099 | 5156 | Rekord zobrazí hodnotu, osobu a čas/podklad | PARTIAL | PARTIAL | CR; §21 | Ø |
| MA-27-0100 | 5156 | Historická reprezentace, ne dnešní či původ | PARTIAL | PARTIAL | CR; §10/21 | Ø |
| MA-27-0101 | 5158 | Country tournaments default current season, scroll past a plán | PARTIAL | PARTIAL | CT | Ø |
| MA-27-0102 | 5158 | Jump to current season | PARTIAL | PARTIAL | CT | Ø |
| MA-27-0103 | 5158 | Místo z konkrétní Edition, ne Series | IMPLEMENTED | IMPLEMENTED | CT | Ø |
| MA-27-0104 | 5158 | Klik společný Edition detail | PARTIAL | PARTIAL | CT CAL | Ø |
| MA-27-0105 | 5160 | Kalendář weekový W podle Runu | PARTIAL | PARTIAL | CAL T27-1 | Ø |
| MA-27-0106 | 5160 | Vedle sebe souběžné turnaje, přepnout list | PARTIAL | PARTIAL | CAL | Ø |
| MA-27-0107 | 5160 | Tour/category/country filter a Edition link | IMPLEMENTED | PARTIAL | CAL N | Ø |
| MA-27-0108 | 5160 | Čtení nemění hodiny/výsledky | IMPLEMENTED | PARTIAL | CAL N | Ø |
| MA-27-0109 | 5162 | Edition hlavička jméno/season/location/status a šest tabs | IMPLEMENTED | PARTIAL | ED N | Ø |
| MA-27-0110 | 5162 | Overview skutečný stav a next step | PARTIAL | PARTIAL | ED | Ø |
| MA-27-0111 | 5162 | Entries účastníci, kvalifikanti, WC, rezervy a důvody | PARTIAL | PARTIAL | ED; §15 | Ø |
| MA-27-0112 | 5162 | Draw skutečný KO nebo group | PARTIAL | PARTIAL | ED | Ø |
| MA-27-0113 | 5162 | Schedule odehrané i plánované zápasy | PARTIAL | PARTIAL | ED | Ø |
| MA-27-0114 | 5162 | Results umístění a body, Settings pravidla/geometrie/timing | PARTIAL | PARTIAL | ED; §18 | Ø |
| MA-27-0115 | 5162 | Návrat na kalendář s původní pozicí | PARTIAL | PARTIAL | ED | Ø |
| MA-27-0116 | 5164 | Přepínač Main/Qualification pouze Draw | IMPLEMENTED | PARTIAL | ED N | Ø |
| MA-27-0117 | 5164 | Jiné relevantní sekce Main první a Qualification níže | IMPLEMENTED | PARTIAL | ED N | Ø |
| MA-27-0118 | 5164 | Phase controls jen scroll anchors a dostupné při scrollu | PARTIAL | PARTIAL | ED | Ø |
| MA-27-0119 | 5164 | Bez Q se phase controls nezobrazují | IMPLEMENTED | PARTIAL | ED N | Ø |
| MA-27-0120 | 5166 | Match detail samostatné tabs Overview/Stats/Replay | IMPLEMENTED | PARTIAL | MATCH N | Ø |
| MA-27-0121 | 5166 | Overview párové identity a skutečné skóre | IMPLEMENTED | PARTIAL | MATCH N | Ø |
| MA-27-0122 | 5166 | Overview pre-match stav a důvod nestandardního ukončení | NOT IMPLEMENTED | PARTIAL | MATCH; C separate GS §23 | Ø |
| MA-27-0123 | 5166 | Stats a průběh pouze skutečně uložené | PARTIAL | PARTIAL | MATCH | Ø |
| MA-27-0124 | 5166 | Back zachová Edition/seznam kontext | PARTIAL | PARTIAL | MATCH | Ø |
| MA-27-0125 | 5168 | Replay hlavní kurzor score/game/time a timeline events | PARTIAL | PARTIAL | MATCH; §23 | Ø |
| MA-27-0126 | 5168 | Vedle sebe fyzické a mentální archived states | NOT IMPLEMENTED | PARTIAL | MATCH; C native scope U | Ø |
| MA-27-0127 | 5168 | Skok game/rally, rozbalení detailu a playback speed | PARTIAL | PARTIAL | MATCH | Ø |
| MA-27-0128 | 5170 | Chronologický upcoming match/transitions, skutečný průběh a links | PARTIAL | PARTIAL | SIM PROG | Ø |
| MA-27-0129 | 5170 | Decision pause ukáže důvod, možnosti a doporučení | PARTIAL | PARTIAL | SIM; §17 | Ø |
| MA-27-0130 | 5170 | Automatic versus intervention mode + nastavení stop | PARTIAL | PARTIAL | SIM; §17 | Ø |
| MA-27-0131 | 5172 | Admin Official Ranking a Finals Race záložky | PARTIAL | PARTIAL | §18/26 | Ø |
| MA-27-0132 | 5172 | Posun od actual previous snapshot, no predecessor není nula | PARTIAL | PARTIAL | §18 | Ø |
| MA-27-0133 | 5172 | Zobrazení rank,name,country,points a season/ranking week selection | PARTIAL | PARTIAL | §18 | Ø |
| MA-27-0134 | 5172 | Klik name profile; klik points boční rozpis counted/excluded/reasons/expiry | PARTIAL | PARTIAL | §18 | Ø |
| MA-27-0135 | 5179 | Country records tematické skupiny, hodnota držitel/čas/source | PARTIAL | PARTIAL | CR | Ø |
| MA-27-0136 | 5179 | Boční detail s evidence a exact historical links | PARTIAL | PARTIAL | CR | Ø |
| MA-27-0137 | 5179 | Všichni shodní držitelé, ID sort není vítězství | IMPLEMENTED | IMPLEMENTED | CR CP | Ø |
| MA-27-0138 | 5179 | Zavření zachová filtry a scroll | PARTIAL | PARTIAL | CR | Ø |
| MA-27-0139 | 5181 | Whole/Season/Custom period controls | IMPLEMENTED | PARTIAL | CR N | Ø |
| MA-27-0140 | 5181 | Whole/Season period odpovídá zvolenému historickému bodu | INCORRECT | INCORRECT | CP T27-1 CR | Ø |
| MA-27-0141 | 5181 | Custom začátek/konec season/week ve skutečném Run calendar | INCORRECT | INCORRECT | CP T27-1 | Ø |
| MA-27-0142 | 5181 | Rozsah přehled i detail; data year není sportovní čas | PARTIAL | PARTIAL | CR CP | Ø |
| MA-27-0143 | 5183 | Mapa branche nahoře a reachable revision table | PARTIAL | PARTIAL | REV; §7 | Ø |
| MA-27-0144 | 5183 | Map selection zvlášť explicit active Branch | PARTIAL | PARTIAL | REV; §7 | Ø |
| MA-27-0145 | 5183 | Revision detail summary/saved datetime/sim point | PARTIAL | PARTIAL | REV | Ø |
| MA-27-0146 | 5183 | Inspect, Fork, Compare, Restore oddělené explicitní akce | IMPLEMENTED | PARTIAL | REV N | Ø |
| MA-27-0147 | 5185 | Samostatná Compare se dvěma explicitními A/B | IMPLEMENTED | PARTIAL | COMPARE N | Ø |
| MA-27-0148 | 5185 | Summary rozdílů a dostupné entity details | PARTIAL | PARTIAL | COMPARE | Ø |
| MA-27-0149 | 5185 | Differences only/All a detail rozdílu, read-only | IMPLEMENTED | PARTIAL | COMPARE N | Ø |
| MA-27-0150 | 5187 | Stop settings side panel master interventions toggle | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + SIM | Ø |
| MA-27-0151 | 5187 | Nezávislá pravidla add/edit/toggle s výběry a souhrnem | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + SIM | Ø |
| MA-27-0152 | 5187 | OR pravidel, souběh vytvoří jedinou pauzu se všemi důvody | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + §17 | Ø |
| MA-27-0153 | 5189 | Decision panel Nechat AI, continue nebo remain paused | PARTIAL | PARTIAL | R27STOP + SIM | Ø |
| MA-27-0154 | 5189 | Continue k původnímu cíli/next pause, no Save | PARTIAL | PARTIAL | SIM NT | Ø |
| MA-27-0155 | 5191 | Procenta AI action z izolovaných historických vstupů | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + §17; §22 | Ø |
| MA-27-0156 | 5191 | Deterministic choice 100 %, unsupported score/rank + honest unavailable | PARTIAL | PARTIAL | R27STOP + §17 | Ø |
| MA-27-0157 | 5193 | Asynchronní odhad neblokuje volbu | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + §17 | Ø |
| MA-27-0158 | 5193 | Per-option %, count/time/uncertainty a exact version/snapshot | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + §17 | Ø |
| MA-27-0159 | 5193 | Stale estimate hidden; no Run write/time/RNG consumption | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + §17 | Ø |
| MA-27-0160 | 5195 | Textový confidence signal red/orange/green podle actual uncertainty | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + §17 | Ø |
| MA-27-0161 | 5195 | Unrounded stability + nezávislá série, stop criteria | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + §17 | Ø |
| MA-27-0162 | 5195 | Time/count/manual/action stop, refinement same context | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + §17 | Ø |
| MA-27-0163 | 5195 | Zelená není realism ani validation | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + §17 | Ø |
| MA-27-0164 | 5197 | Numerical estimation tolerance/counts/thresholds | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0165 | 5199 | Decision archive původní estimate/state/uncertainty and selected AI/Admin | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + §17 | Ø |
| MA-27-0166 | 5199 | Neodhadnuté zůstává nevypočtené, bez zpětného current model | PARTIAL | PARTIAL | R27STOP + §17 | Ø |
| MA-27-0167 | 5199 | Volitelná rozbalitelná poznámka Admin oddělená od AI důvodu | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + §25 | Ø |
| MA-27-0168 | 5201 | Více pending decisions seznam | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0169 | 5206 | Simulation console current/target/activity/last/signals | PARTIAL | PARTIAL | SIM PROG NT | Ø |
| MA-27-0170 | 5206 | Podrobný průběh rozbalitelný | PARTIAL | PARTIAL | PROG (control events) | Ø |
| MA-27-0171 | 5206 | ETA jen měřená, jinak unavailable | IMPLEMENTED | IMPLEMENTED | PROG | Ø |
| MA-27-0172 | 5208 | Za běhu jiné stránky/branche/Runy | PARTIAL | PARTIAL | MON TASK | Ø |
| MA-27-0173 | 5208 | Trvalý panel actual Run/Branch progress/pause/link | PARTIAL | PARTIAL | MON (opt-in) | Ø |
| MA-27-0174 | 5208 | Prohlížený scope oddělený od execution scope | IMPLEMENTED | PARTIAL | SIM MON N | Ø |
| MA-27-0175 | 5208 | Refresh jen po konzistentních krocích | PARTIAL | PARTIAL | TASK; §17 | Ø |
| MA-27-0176 | 5208 | Zásah do inputs až po safe pause/revalidation | PARTIAL | PARTIAL | TASK; §17 | Ø |
| MA-27-0177 | 5208 | Decision notice s link, bez vynucené navigace | PARTIAL | PARTIAL | MON | Ø |
| MA-27-0178 | 5210 | Pause requested viditelně a nepovolí konfliktní edit | PARTIAL | PARTIAL | SIM TASK | Ø |
| MA-27-0179 | 5210 | Resume pojmenuje a zachová původní cíl | PARTIAL | PARTIAL | SIM NT | Ø |
| MA-27-0180 | 5210 | Změnit cíl za běhu či v pauze a validovat against actual state | PARTIAL | PARTIAL | OLD §17 DR/NF; native frozen target | Ø |
| MA-27-0181 | 5210 | Ukončit bezpečně, výsledky Draft a ne rollback/Save | PARTIAL | PARTIAL | SIM NT §17 | Ø |
| MA-27-0182 | 5210 | Target exact season/week + supported intra-week point | PARTIAL | PARTIAL | NT §17 | Ø |
| MA-27-0183 | 5210 | Relativní week/season a podporovaná konkrétní event boundary | PARTIAL | PARTIAL | §17 DR/NF | Ø |
| MA-27-0184 | 5210 | Stop rule pause zachová target a calendar changes fail closed | PARTIAL | PARTIAL | SIM §17 | Ø |
| MA-27-0185 | 5212 | Summary actual start/end/dosažení/důvod | IMPLEMENTED | IMPLEMENTED | NT SIM | Ø |
| MA-27-0186 | 5212 | Summary completed tournaments a vítězové | PARTIAL | PARTIAL | NT; native IDs | Ø |
| MA-27-0187 | 5212 | Summary ranking changes a watched events | NOT IMPLEMENTED | NOT IMPLEMENTED | NT SIM explicit unavailable | Ø |
| MA-27-0188 | 5212 | Summary warnings a direct links | PARTIAL | PARTIAL | NT SIM | Ø |
| MA-27-0189 | 5212 | Na jiné stránce jen completed notice + summary link | PARTIAL | PARTIAL | MON opt-in | Ø |
| MA-27-0190 | 5214 | Follow star v profilu i listu hráče/turnaje/země | PARTIAL | PARTIAL | FOLLOW; §25 | Ø |
| MA-27-0191 | 5214 | Series follow across editions a country representing players | PARTIAL | PARTIAL | FOLLOW; §25 | Ø |
| MA-27-0192 | 5214 | Group event rules: all finals / Tour finals / national matches | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + FOLLOW | Ø |
| MA-27-0193 | 5214 | Following manager edit/disable/filter/summary priority | PARTIAL | PARTIAL | FOLLOW | Ø |
| MA-27-0194 | 5214 | Dedupe multi-rule matches | PARTIAL | PARTIAL | FOLLOW; §25 | Ø |
| MA-27-0195 | 5214 | Star sama nemění sport ani nepozastavuje | PARTIAL | PARTIAL | FOLLOW; §25 | Ø |
| MA-27-0196 | 5214 | Stop-before linked same authority, watched players selection | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + FOLLOW SIM | Ø |
| MA-27-0197 | 5216 | Run-wide following versus branch independent stop copied on fork | PARTIAL | PARTIAL | FOLLOW TASK | Ø |
| MA-27-0198 | 5216 | Unknown object not applied; follows no future/other branch results | PARTIAL | PARTIAL | FOLLOW | Ø |
| MA-27-0199 | 5218 | Named Run simulation preset target/stop configuration | NOT IMPLEMENTED | NOT IMPLEMENTED | R27STOP + NT SIM | Ø |
| MA-27-0200 | 5218 | Edit before start, select not launch, relative anchored actual start | PARTIAL | PARTIAL | R27STOP + NT SIM | Ø |
| MA-27-0201 | 5220 | Jedna globální Run task a bezpečné pozastavení před jinou | PARTIAL | PARTIAL | TASK MON | Ø |
| MA-27-0202 | 5220 | Zavření browser tab neruší live server task, reopen reconnect | PARTIAL | PARTIAL | SIM TASK | Ø |
| MA-27-0203 | 5220 | Restart neautostartuje, explicit recovery a truth saved vs recovery | PARTIAL | PARTIAL | SIM TASK | Ø |
| MA-27-0204 | 5222 | Rychlý side detail z match list, full-page link | PARTIAL | PARTIAL | MATCH | Ø |
| MA-27-0205 | 5222 | Zavření zachová filtry a pozici | PARTIAL | PARTIAL | MATCH | Ø |
| MA-27-0206 | 5224 | Compare players ze zápasu použije actual pre-match state | NOT IMPLEMENTED | PARTIAL | MATCH; §22 | Ø |
| MA-27-0207 | 5224 | Current state až explicit, missing nefill, exact Run/Branch/source | PARTIAL | PARTIAL | R27MATCH + MATCH | Ø |
| MA-27-0208 | 5226 | Poznámky hráč/turnaj/zápas edit/delete s object/branch/time | NOT IMPLEMENTED | NOT IMPLEMENTED | R27MATCH + §25 | Ø |
| MA-27-0209 | 5226 | Poznámky nejsou hráčská AI znalost; opt-in diagnostics pouze explicit | PARTIAL | PARTIAL | R27MATCH + §25 | Ø |
| MA-27-0210 | 5228 | Prepare for review match/decision historical inputs/result/settings/RNG/version/source | PARTIAL | PARTIAL | §22; MATCH | Ø |
| MA-27-0211 | 5228 | Otevřít Lab nebo explicit vývojová AI, bez source mutation | PARTIAL | PARTIAL | §22 | Ø |
| MA-27-0212 | 5228 | Missing inputs/version označeny, tehdejší decision knowledge | PARTIAL | PARTIAL | §22; §17 | Ø |
| MA-27-0213 | 5230 | Nepotvrzený dual-panel Lab layout a granularita | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0214 | 5234 | Record kombinovatelné meaningful filters, přehled/detail stejná | PARTIAL | PARTIAL | CR | Ø |
| MA-27-0215 | 5234 | Visible scope a srovnatelnost historically correct rules | PARTIAL | PARTIAL | CR T27-1 | Ø |
| MA-27-0216 | 5236 | Named Saved View fixed/rolling period k selected context | PARTIAL | PARTIAL | R27MATCH + §23 | Ø |
| MA-27-0217 | 5238 | Přesný layout, filter katalog a persistence | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0218 | 5243 | Player career timeline a summary, drilldown historical sources | PARTIAL | PARTIAL | CAR; §21 | Ø |
| MA-27-0219 | 5245 | Každá dokončená season frozen world/followed player/country summary | PARTIAL | PARTIAL | §21 NT | Ø |
| MA-27-0220 | 5245 | Transparentní kritérium analytical label a žádná budoucnost | PARTIAL | PARTIAL | §21 | Ø |
| MA-27-0221 | 5247 | Home country success simplified, detail comparison, konkrétní metriky | PARTIAL | PARTIAL | CR; §21 | Ø |
| MA-27-0222 | 5249 | Compare previous/any saved Season, mark comparability and no fake zeros | PARTIAL | PARTIAL | §21 COMPARE | Ø |
| MA-27-0223 | 5251 | Auto long simulation summary each season, no pause/implicit Save | PARTIAL | PARTIAL | NT; §17/21 | Ø |
| MA-27-0224 | 5253 | Significance thresholds, criteria, filters/layout | UNDECIDED | UNDECIDED | M | Ø |

**Součet druhého výřezu:** +134 ID, 129 účinných, 105 B / 105 C posouzených. Celkem §27: 224 ID (216 účinných), 180 B / 180 C posouzených, 0 nových IMPLEMENTED & VERIFIED (T27-1 odchylka). Další MA-27-0225.


## Třetí výřez §27.1–16 (M4882–5078, včetně úvodu)

Reconciliation: no new ID for M4895/5013/5041 (MA-03-0302–0307, MA-02-0150–0154), M4945 (MA-23-0001/0002,0017/0018), M4947 (Notification Center §25), M4949–51 (MA-03-0324–0332,0357–58, §2), M4961–67 (MA-03-0311–0315/0334–0357 a §27.18), M4999–5009 (MA-23-0059–0068, §2/0160–0197), M5023–28 (MA-23-0066–0068), M5032–37 (§2, §8 navigation protection), M5043 (MA-27-0016), M5045–47 (MA-27-0019–0023 a §17.3), M5064 (§5 a MA-27-0066–0071), M5075 (MA-27-0008/0009). Starší Viewer/Mode-choice návrhy jsou odloženy či nahrazeny; UI wishlist není první PA acceptance.

### Důkazy

- **LANG** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/i18n/LanguageContext.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/i18n/LanguageContext.tsx). Language cs/en, fallback cs, localStorage squash-engine language preference; t(key) falls back to original key, no universal translation enforcement. Typ používá dvě hodnoty.
- **HEAD** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/AppShellHeader.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/AppShellHeader.tsx). Admin header Run→Branch→Time only Run; logo /admin, Pre-alpha text, task center and opt-in monitor, Language selector Admin only. Viewer header uses compact Run and ModeSwitcher; no language picker rendered there. No global Notification Center bell. C native separate Frame §27/N.
- **LOC** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/AdminBranchSelector.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/AdminBranchSelector.tsx). Shodný B/C: native select context.branches.map, no max-five/recent/favorites; current and Viewer Branch indicated. Static all branches selector not approved quick panel. Hardcoded Loading/Unavailable and Branch status, no useLanguage.
- **TIME** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/AdminTimeControl.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/AdminTimeControl.tsx). Saved checkpoint locator and explicit time select, hardcoded English states. §2 prior history check; does not itself mutate.
- **ERR** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/utils/apiErrors.ts) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/utils/apiErrors.ts). Shodný B/C: formatApiError returns server detail string/message/code or raw error.message with no language parameter. This is a safe original diagnostic but not proof fully localized user-facing validation.
- **SIM2** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunSimulationPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunSimulationPage.tsx). Literal English title/subtitle/current context/loading/error and action strings, no useLanguage; newer AuthoritativeSimulationPanel inside can be localized separately.
- **LAB** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/admin/TestLabHomePage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/admin/TestLabHomePage.tsx). Bilingual hub and no open Run required. MatchTestLabPage/PlayerTestLabPage/TournamentTestLabPage each use language choices and translated major actions; their full validation catalogs not verified.
- **NAV** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/AdminNavigation.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/AdminNavigation.tsx). Contextual nav and bottom, collapse/pin stored, click toggle. L44 initial openCategory null expands active OR Tour OR History & Branches, so not at most one. No hover category handler, only click.
- **NAV2** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/navigation/adminNavigation.ts) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/navigation/adminNavigation.ts). Stock exact seven Run items and Run Management bottom, global four Home/Runs/Packages/Lab. World Overview, Generation, country strength; Rankings snapshots/Race; separate future Analytics models not implemented merely by category.
- **CSS** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/styles.css) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/styles.css). Admin dark shell; L2135–51 overlay hover collapsed unpinned with negative margin + z-index; L2255 grid track fixed 65px and main anchored. Collapsed icons use letter markers. No browser assertion of visual quality/keyboard coverage.
- **SET** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/admin/AdminSettingsPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/admin/AdminSettingsPage.tsx). Clearly says no settings editor implemented Phase 1; search for reporting_currency in web/src no implementation. Finance reporting separate §19.
- **CLOCK** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunHomeProgress.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunHomeProgress.tsx). runHomeClock validates saved clock, malformed explicit fails closed, absent metadata legacy default; correct label for start offset 1 and arbitrary W, one segment per season/week up to 200 then progress (a bounded fallback). Useful positive contrast to T27-1.
- **OLD**: §2 W1–W4 and §3 U/S/J (stock browser/API verified), §8 Save/Draft, §19 finance, §23 navbar/visibility and §25; no new tests or rerun. M = Master.


### Findings and proposals

- **FIND-27-007 · P1 (PA bilingual validation)**: LanguageProvider persists cs/en and Test Labs have real localization support, but common Admin Branch/Time selector and Simulation wrapper show literal English loading/error/context strings in Czech; generic formatApiError returns untranslated service message. C dedicated native page has language select but is not evidence that every workflow is bilingual. M4903 and M6183 require actual Czech and English Admin/Lab/validation. Static evidence, not proof every server message is English. **PROPOSAL-27-007:** preserve original diagnostic token/detail but localize stable error_code/action guidance; target a compact Czech/English test for blocked entry/draw/Save/Restore/restart first. Don't translate user-owned names. Avoid mass snapshot cosmetics.
- **FIND-27-008 · P2**: Branch selector not five-item quick panel; multiple default-expanded categories violate M4977, pin and hover overlay partly present. User can still change branch through actual selector. This is navigational quality, not sport blocker. **PROPOSAL-27-008:** retain explicit guarded selector and rank quick choices per Run only; separate favorites/recency preferences from sport facts. Prioritize after FAX/ATP and verified data.
- **Positive evidence CLOCK**: unlike Country period T27-1, common HomeProgress already reads actual persisted clock and correctly labels one-year season, refuses malformed explicit clock. Reuse shared validated calendar type/labels rather than proliferating 61/50/2000 assumptions. For >200 segments it uses explicit bounded progress fallback, not one segment per unit; no need to change design until product requirement confirmed.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-27-0225 | 4884–4893 | Prozatímní vizuální preference, čitelnost, hierarchie, desktop, žádné zbytečné efekty | PARTIAL | PARTIAL | R27UX + CSS; subjective browser polish outside priority | Ø |
| MA-27-0226 | 4899 | Pouze UI locale cs/en | IMPLEMENTED | IMPLEMENTED | LANG | Ø |
| MA-27-0227 | 4899 | Jeden globální selector společný Viewer/Admin | PARTIAL | PARTIAL | LANG HEAD N | Ø |
| MA-27-0228 | 4901 | Systémové a uživatelské UI prvky přeloženy | PARTIAL | PARTIAL | LANG LOC TIME SIM2 | Ø |
| MA-27-0229 | 4901 | Vlastní jména hráčů, turnajů, branchí, poznámek bez automatického překladu | PARTIAL | PARTIAL | LOC; §23/25 | Ø |
| MA-27-0230 | 4903 | Zapamatovat globální volbu jazyka | IMPLEMENTED | IMPLEMENTED | LANG | Ø |
| MA-27-0231 | 4903 | Čeština i angličtina základního Adminu | PARTIAL | PARTIAL | SIM2 LOC TIME N | Ø |
| MA-27-0232 | 4903 | Čeština i angličtina globálního Test Labu | PARTIAL | PARTIAL | LAB, Lab pages | Ø |
| MA-27-0233 | 4903 | Čeština i angličtina potvrzovacích dialogů, validací a chyb | PARTIAL | PARTIAL | ERR SIM2 | Ø |
| MA-27-0234 | 4905 | Country lokalizovaný název pod stejným stable code a fallback | PARTIAL | PARTIAL | §5 W | Ø |
| MA-27-0235 | 4909 | Metrické výška cm/hmotnost kg bez imperial switch | PARTIAL | PARTIAL | §9/11 | Ø |
| MA-27-0236 | 4911 | Globální user reporting currency display setting | NOT IMPLEMENTED | NOT IMPLEMENTED | SET; §19 scope | Ø |
| MA-27-0237 | 4915 | Admin jeden tmavý motiv bez Light/Dark/System přepínače | IMPLEMENTED | PARTIAL | CSS SET N | Ø |
| MA-27-0238 | 4915 | Přesná paleta a budoucí Viewer web identity | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0239 | 4917 | Aktivní mode jasně viditelný text a akcent | PARTIAL | PARTIAL | HEAD CSS N | Ø |
| MA-27-0240 | 4919 | Warning/Error/Note/Sim status nejen barvou | PARTIAL | PARTIAL | SIM2 MON HOME; §25 | Ø |
| MA-27-0241 | 4921 | Automatické stavy stejná sémantika i/warning/blocking napříč Admin | PARTIAL | PARTIAL | §25; HOME | Ø |
| MA-27-0242 | 4925 | Desktop, nikoli povinný mobil/responsive | PARTIAL | PARTIAL | CSS | Ø |
| MA-27-0243 | 4927 | PA lokální Windows desktop supported | PARTIAL | PARTIAL | §1; report cross-platform §17/24 | Ø |
| MA-27-0244 | 4927 | Přesný accessibility/keyboard kontrakt PAQ-126 | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0245 | 4931 | Checkbox multi-select ve vhodných Admin seznamech | PARTIAL | PARTIAL | G1 W AP | Ø |
| MA-27-0246 | 4933 | Bulk akce pouze validní pro všechny aktuální selection | PARTIAL | PARTIAL | G1; §9/25 | Ø |
| MA-27-0247 | 4933 | Bulk preview/validace/confirm před zápisem | PARTIAL | PARTIAL | AP G1; §9/25 | Ø |
| MA-27-0248 | 4935 | Celá bulk akce jeden společný Undo až do Save | PARTIAL | PARTIAL | G1; §8/9 | Ø |
| MA-27-0249 | 4941 | Viewer pořadí Run→time→mode | PARTIAL | PARTIAL | HEAD N; §23 | Ø |
| MA-27-0250 | 4942 | PA Admin header Run→Branch→time bez mode volby | IMPLEMENTED | PARTIAL | HEAD N | Ø |
| MA-27-0251 | 4943 | Pozdější Admin mode switch za Run→Branch→time | PARTIAL | PARTIAL | HEAD; §2 | Ø |
| MA-27-0252 | 4955 | Branch quick panel max pět včetně active | INCORRECT | INCORRECT | LOC | Ø |
| MA-27-0253 | 4955 | Aktuální branch jednoznačně označena | IMPLEMENTED | PARTIAL | LOC N | Ø |
| MA-27-0254 | 4955 | Přednost favorite branches, doplnění recent | NOT IMPLEMENTED | NOT IMPLEMENTED | LOC | Ø |
| MA-27-0255 | 4957 | Quick panel rozlišuje Viewer Branch | IMPLEMENTED | PARTIAL | LOC N | Ø |
| MA-27-0256 | 4957 | Quick panel All branches link na úplnou správu | NOT IMPLEMENTED | NOT IMPLEMENTED | LOC (samostatný sidebar není panel) | Ø |
| MA-27-0257 | 4957 | Stavy sim/draft/validity v panelu volitelně | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0258 | 4957 | Přesný vzhled a priorita více než 5 favorites | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0259 | 4965–4967 | Pracovní údaje řádku, lifecycle/size/ordering/filter layout | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0260 | 4971 | Skrývací levý sidebar s názvy/ikonami při rozbalení a úzký pruh při sbalení | IMPLEMENTED | PARTIAL | NAV CSS N | Ø |
| MA-27-0261 | 4971 | V malém okně temporary overlay | PARTIAL | PARTIAL | CSS | Ø |
| MA-27-0262 | 4973 | Kontextový rozdílný global/Run sidebar, logo return | IMPLEMENTED | PARTIAL | HEAD NAV NAV2 N | Ø |
| MA-27-0263 | 4975 | Hover úzkého pruhu do overlay, neposune obsah | IMPLEMENTED | PARTIAL | CSS NAV N | Ø |
| MA-27-0264 | 4975 | Po opuštění celé oblasti se znovu sbalí s ochranným zpožděním | PARTIAL | PARTIAL | CSS | Ø |
| MA-27-0265 | 4977 | Hover kategorie otevře vertikální submenu a posune další | PARTIAL | PARTIAL | NAV CSS | Ø |
| MA-27-0266 | 4977 | Přechod kurzoru do submenu ho nezavře | PARTIAL | PARTIAL | NAV CSS | Ø |
| MA-27-0267 | 4977 | Nanejvýš jedna rozbalená kategorie | INCORRECT | INCORRECT | NAV L44 | Ø |
| MA-27-0268 | 4977 | Active category a page jednoznačné zvýraznění při reopen | PARTIAL | PARTIAL | NAV | Ø |
| MA-27-0269 | 4979 | Sidebar pin persistent per device | IMPLEMENTED | PARTIAL | NAV N | Ø |
| MA-27-0270 | 4979 | Dočasné rozbalení otevře current category | PARTIAL | PARTIAL | NAV | Ø |
| MA-27-0271 | 4981–4991 | Sedm Run kategorií v určeném pořadí, Run Management odděleně dole | IMPLEMENTED | PARTIAL | NAV2 N | Ø |
| MA-27-0272 | 4993 | Tour rules versus Rankings results, žádná obecná kategorie Results | IMPLEMENTED | PARTIAL | NAV2 N | Ø |
| MA-27-0273 | 4995 | Přesné submenu/icons/forms/layout PAQ-119 | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0274 | 5003 | Přesná globální lišta vs navbar rows a MSA tree | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0275 | 5017 | Engine logo vždy vede na globální Home | IMPLEMENTED | PARTIAL | HEAD N | Ø |
| MA-27-0276 | 5018 | Run ikona + name u loga, klik konkrétní Home | PARTIAL | PARTIAL | HEAD | Ø |
| MA-27-0277 | 5019 | Global scope žádná Run ikona/name | IMPLEMENTED | PARTIAL | HEAD N | Ø |
| MA-27-0278 | 5021 | Jednotná ikona, žádný nutný unique Run logo | IMPLEMENTED | IMPLEMENTED | HEAD | Ø |
| MA-27-0279 | 5037 | Přechod global Packages neztratí draft | PARTIAL | PARTIAL | §8; HEAD | Ø |
| MA-27-0280 | 5051 | Silný směr větší category overview skutečný souhrn a podstránkové bloky | PARTIAL | PARTIAL | NAV2 W | Ø |
| MA-27-0281 | 5053–5059 | Pracovní World tree Population/Demography/Talent Preview | PARTIAL | PARTIAL | NAV2 W INT | Ø |
| MA-27-0282 | 5060 | World Overview může fungovat bez mapy | IMPLEMENTED | PARTIAL | W N | Ø |
| MA-27-0283 | 5062 | Budoucí Regions/Events/Names pages jen po vzniku funkcí | UNDECIDED | UNDECIDED | M | Ø |
| MA-27-0284 | 5068 | Samostatná Run Admin Rankings & Analytics category | IMPLEMENTED | PARTIAL | NAV2 N | Ø |
| MA-27-0285 | 5070 | Budoucí Rankings explanation a diagnostics submenu | PARTIAL | PARTIAL | NAV2; §18 | Ø |
| MA-27-0286 | 5071 | Pracovní Ratings/Elo/alternative model version/scope | NOT IMPLEMENTED | NOT IMPLEMENTED | R27FUT + §18 | Ø |
| MA-27-0287 | 5072 | Pracovní Odds a bookmaker-specific models | NOT IMPLEMENTED | NOT IMPLEMENTED | R27FUT + §22, mimo PA | Ø |
| MA-27-0288 | 5073 | Pracovní Statistics/Reports filters/compare | PARTIAL | PARTIAL | §21 | Ø |

**Součet třetího výřezu:** +64 ID, 56 účinných, 53 B / 53 C posouzených. Celkem §27: 288 ID (272 účinných), 272 B / 272 C posouzených (R27). Pokryty všechny 1–25 pododdíly prvním sémantickým průchodem, stále ne úplná atomizace a U. Další MA-27-0289.

## R27 · Posledních 39 evidovaných U

**R27UX.** Stock [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/navigation/adminNavigation.ts) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/navigation/adminNavigation.ts) actual History & Branches podpoložky Branches & revisions, Bootstrap/Lineage, Season Chain, Activity, Events. P for separate events/activity, chybí plné AI Decision History a oddělený global Audit Log (§25 R25NOTE/notification, §17). Catalog [B/C CAT] má category labels z world.country_count, World/Countries, kind výlučně world; P pro skutečnou identity/content badges, N pro celý Player/Hybrid schema §4, nepředstírat hotové typy. PL a [PlayerCareerPage B/C] poskytují jednotlivé stránky, čtecí header/name/country a timeline, nikoliv kompletně Overview/Attributes/Career s age/status/explicit Edit a Player Test Lab přenosem; §10 konkrétní jmenovci; §11/21 mezery. P pro rozdělení existujících částí, ne ordinary native player editing. CSS tmavý desktop, hierarchie, oddělené preview akce v G1/AP, actual shell nav rozdílná; 0225 P pro concrete structural signals, vizualitu nelze spolehlivě prohlásit bez UX testu. Nízká priorita subjective polish.

**R27WORLD.** [RunWorldCountryHistoryPanel B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunWorldCountryHistoryPanel.tsx#L47-L87) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunWorldCountryHistoryPanel.tsx#L47-L87) reálný graf pouze explicitních bodů, tabulka a klik pro rok; L87 read-only. Ne kompletní interval/editor. Global [WorldLibraryPage B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/WorldLibraryPage.tsx#L1355-L1410) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/WorldLibraryPage.tsx#L1355-L1410) podpůrný editable single-package Country form actual populationChanges baseline→new payload, jednotlivé roky/add/remove a explicitní confirmation, conflict fingerprint, žádný generation impact report v tomto editoru. Country attributes se editují v detailu, nikoli plná Country×six ratings matrix a cross-country bulk by period. P 0076/78/81–83, N 0080 dotčené prepared profiles v editoru, nikoli ztráta dat. §5 R05DATA skutečná nekompletní official package, §9 source/frozen cohort guards. Historical Run World [L105–119](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunWorldPage.tsx#L105-L119) explicit unavailable roster pro historical revision, current roster nesubstituuje, §10 R10 missing distinct immutable origin/Sporting Representation; N pro separated counts 0072, bez privacy incidentu.

**R27STOP.** SIM/NT/TASK actual review native entry/result/season, initial target and explicit consent, pause/stop, global single lease, not umum independent decisions stop-rules editor or OR of rules, no master intervention toggle; 0150–52 N. Native approval with why/stale review and explicit manual pause is partial UI for decisions 0153, not Nechat AI + apply-and-remain-vs-continue on any actual decision. §17 R17SCOPE/AI/RCN, §22: reconstructed match/isolated Lab does not implement historical decision-counterfactual per-option estimator, deterministic 100% or subjective scores must not be relabeled probability. N for full real async estimate/uncertainty/stop/refinement/stale hide/no RNG write contract, P for explicit unavailable/no fabricated probability (0156). Existing task/entry decision evidence contains real outcome, origin/version, not original estimate and convergence/uncertainty history; 0165 N, 0166 P because stored source and no recomputation path but missing historical field. No claim measured interference; actual estimator absent. §25 no personal Admin notes, N 0167. [FollowAlertsPanel B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/FollowAlertsPanel.tsx#L32-L110) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/FollowAlertsPanel.tsx#L32-L110) explicitly player or country with toggle+scoped alerts, no group-event/stop-rule linkage; N 0192/196. FullSimulationTasksNative current target review and explicit confirmation (L46–51) real, no named Run persistent reusable preset target+stop, N 0199, P for separate review-before-start relevant 0200. M5187–99 and 5214/18 genuinely PA (not forecast/large-market permission); choose concrete supported decisions first, clarify smallest coherent target before any costly probabilistic estimate. No new action selection/calibration decision.

**R27MATCH.** [SavedTourMatchDetailPage B/C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedTourMatchDetailPage.tsx#L176-L180) source exact, profile current link allowed only when same Saved HEAD; L252–254 explicit no pre-match states/termination reason. Good honest unavailable/no substitution, P 0207, not actual compare-with-explicit-context selector. §25 R25NOTE as before, N for personal notes/CRUD (0208), P for no actual AI input plus absent explicit opt-in diagnostic/export boundary (0209). [RunsPage B/C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunsPage.tsx#L20-L51) actual browser-local named view of list filters, safe stale conflict/invalid storage handling; savedEditionShortcuts explicitly browser-local NOT canonical Saved Views/Run data. CR actual data period parser T27-1 hard-coded W61 and not named saved fixed/rolling context. P 0216, do not claim no views; no actual general scope. §23 full Viewer remains deferred.
**R27FUT.** NAV2 actual ranking and race snapshot routes, no versioned Elo/alternative Rating Analytics authority in production B/C nor Odds/bookmaker models; §18 and §22 cover same target. N 0286/87 future not PA; no external odds research, no simulated betting requirement. 

### Reconciliation of 34 physical locators

No new IDs: these are headings/intros, scope limits or already covered exact cross-chapter rules. The following mapping prevents recounting them; retain existing statuses and review those still U in their own chapter.

- M4895/5013 → MA-03-0302/0307/0324–26, MA-27-0001/0002; M4939→MA-27-0249–51/MA-03-0316–26; M4945→MA-23-0001/2/0017/18; M4947→§25 Notification Center R25NOTE+FOLLOW; M4949→MA-03-0324–30, MA-27-0250/0251; M4951→§2/3/7 above Viewer Branch, MA-27-0252–56. 
- M4961/4963 → §3.9 Run/Branch list vs selector, MA-03-0338 onward, MA-02-0171, MA-27-0252–59. M4999→MA-23-0059–62; M5001→MA-23-0064–69; M5007/5009→MA-02-0160/0172–91, §3 R03NAV; M5015→MA-27-0275–78; M5023/25/26/28→MA-23-0067–69, §2/3 context (intro+bullets same two logos), not new scope. M5032/34/35→MA-27-0262/0277, MA-03-0324–30, §2 context. M5041→MA-27-0001/0015; M5043→MA-27-0016 CLOCK; M5045→MA-27-0017–20/0191, §25 and §22; M5047→open layout/metric direction, 0021/0257. M5064→MA-05-0072–77, MA-27-0007/0281 (layout open, forecast not actual cohort); M5075→MA-27-0271/72/0284–88. 
- M5085/5093 introductions→MA-27-0007–14/0015–20. M5102 explicit release scope, D01–09/§31 and §27 prior scope. M5136 v75 updated duplicated population editor M5135→0076–80, §5. M5140 updated World summary/constraints→§27.21 + §9/5; no extra requirements. M5150→§9.7 (Keep/bulk/selection/Undo) and G1/2; M5174 release scope/capability limitations → MA-27-0023, 0084 onward and §31 acceptance; not extra sport rule. 

All 272 recorded E assessed B/C, physical rows reconciled, still semantic denominator not claimed closed (scope & cross-chapter overlaps). Important PA priorities: native ordinary Admin has one clear exact contextual authority for population/roster/match/records and common partial-state display; prioritize that over full Viewer polish or millions of prediction trials. No new tests/V.
