# §23 — Viewer navigace a stránky

23. 12. 2026 · Master M4328–4492 (piny B/C viz [registr](source_registry.md)). První výřez, nikoli úplná atomizace. M6183 a zejména M6424 odlišují odložený Viewer a běžné vyhledávání/filtry a základní profil v PA Adminu. M4489 naopak **výslovně vyžaduje základní PA Replay**. Nezaměnit replay zápasu (čtení uložených rally) s ověřovacím Replay příkazů (deterministický přepočet).

## Vazby bez nových ID pro stejné pravidlo

- M4455–4461: MA-03-0302, 0316, 0320, 0324–0330, 0349, 0354, 0357–0358; MA-02-0180, 0187–0189. Převzaté scope a existující důkazy v §2/3/7, nikoli nové potvrzení.
- M4485: MA-16-0090 (Viewer playback), MA-02-0141 (historický přístup k Replay), §1/T1 a V33 ze §2. Níže nové detaily požadovaného ovládání a obsahu, ne druhý obecný požadavek na Replay.
- H2H a statistické autority §21, ranking §18, public calendar §13, Race §26, Follow §25. Status dosavadních řádků se nemění.

## Důkazy (statická kontrola, bez nového běhu)

- **S** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/explore/ViewerSearchPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/explore/ViewerSearchPage.tsx). L46 a L227–280: UI i zdroj otevřeně uvádí aktuální Saved projections, ne zvolený historický týden. Query keys a GETs obsahují Run/Branch, nikoli week/revision; pouze hráči, země, kalendář a výsledky turnajů. Turnaje matchují event_name/event_id, nikoli aliasy série. Publikované turnaje odkazují na Edition, ne společnou Series. §13 T13-1/2 dokládá riziko zahrnutí neohlášených plánů v generickém kalendáři; ne nový běh Search. B a C mají různý blob, avšak stejné scope, keys a výčet prohledávaných dat.
- **N** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/ViewerTopbar.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/ViewerTopbar.tsx). Shodný B/C blob: Ctrl+K focus téhož inputu L18–57, výslovně jen Viewer. MSA link, dropdown parent je NavLink s aria-haspopup, menu pod ním, context selector; bez prokázaného click-only přístupu ke stejnému menu. §2 dřívější režimové přepnutí ztrácí objekt.
- **P** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/viewer_people_read_model.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/viewer_people_read_model.py). Saved lifecycle pro obecný Viewer roster, status active/retired, identita initial/prospect source. C public model omezuje OVR (viz §2/W); neúplné juniorské údaje a profil.
- **PC** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/ViewerRunPlayersCountriesPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/ViewerRunPlayersCountriesPage.tsx). Kanonický saved hráčský a country detail/career; aktuální projekce, nikoli libovolná historická fyzická data. URL /viewer/runs/:runId/players/:playerId/career (App); samotná stabilní cesta neprokazuje existenci profilu před vstupem, ani po celém životě.
- **H** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/ViewerHomePage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/ViewerHomePage.tsx). Shodný B/C L46–109: Home používá třikrát GET historických publikací a current branch, bez week/revision v klíči nebo argumentu. Komponenta přiznává zdroj; není historicky parametrována.
- **H2** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/viewerHomePublicSources.ts) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/viewerHomePublicSources.ts). verifiedHomeSources validuje Run/Branch/schema, potom řadí publikace podle season/week nebo week_ordinal a bere poslední; neomezuje na kontext week a nevyžaduje shodnou Saved revision tří odpovědí. Žádné World Event news input.
- **A** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/App.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/App.tsx). Viewer route /viewer/tour/matches = deferred; SavedTourMatchDetailPage a SavedPlayerMatchDetailPage pouze Admin. Legacy MSA namespace; nejde o oddělený Scores web. Samotné absence v routes nejsou důkaz neexistence každé jiné služby.
- **F** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/FollowStar.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/FollowStar.tsx). Skutečná Run follow/unfollow cesta pro player/country, §25. Rozsah není obecná osobní navigace; M6424 pokročilá správa mimo PA.
- **R** · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/SavedTourMatchDetailPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedTourMatchDetailPage.tsx). Shodný B/C blob; archivovaný cursor v URL, play/pause, 1×/2×/4×, step, game landmarks. L361–364 výslovně neobsahuje health a exceptional events. §2 V33 pro hash tampering, §16 HI; žádný nový rerun.
- **G** · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_viewer.py). C-only _saved_view a _player_page: autentizované lifecycle membership při přesné Saved revision, identita z Initial World/prospect source, public řádky age/status/entry, bez atributů; future roster source sám nezakládá viditelnost. Nepřenášet na legacy search či libovolný web. Entry week se vypisuje, ale vztah k pre-Tour stavu ještě vyžaduje přesný witness.
- **GS** · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_viewer_results.py). C-only bounded edition scores z autorizovaného Saved view, ověřuje match slot/identity; nikoli celotour Scores UI ani per-rally public replay.
- **M** · přesný řádek Masteru v tabulce. U znamená zbývající důkaz, nikoli zjištěný bug.
- **LINK** · dříve doložené uvedené §2/3/16/21/25 (včetně jejich hranic); bez nové browser akceptace.

## Nálezy a vlastní doporučení

- **FIND-23-001 · P2 (Viewer po PA)**: Search i Home respektují Run/Branch, ale nevyžadují historický week. Home navíc validuje každou projekci samostatně, nikoli jednu shodnou Saved revision; při přechodu času může být aktuální nejnovější přehled místo historického. Statický závěr S/H/H2, nikoli nově pozorovaný únik, přímý public calendar leak již evidován v §13. **PROPOSAL-23-001:** společný immutable public as-of selector (Run, Branch, revision, week, visibility policy); pro Home/search test stejného objektu před a po oznámení, retired transition a Restore. Vyhnout se každé stránce s vlastním časovým filtrem; zvážit náklady hromadného projection query na velké historii.
- **FIND-23-002 · P1 (PA Replay subset)**: běžný starší Admin má skutečný archive cursor a krokování, ale sám říká, že zdravotní a mimořádné události neexponuje. Nejde o důkaz, že je event log neumí uložit, ani o prokázaný nativní full-path defect. M4489 žádá události a fyzické/mentální stavy. **PROPOSAL-23-002:** při akceptaci první PA vzít jeden skutečný saved nativní zápas s RET/health a uloženými stavy, projít Admin detail po restartu a historickém Restore bez volání sim kernelu, ověřit hash a step oběma směry. Nepředbíhat vývojem Scores webu.
- **FIND-23-003 · P2 (Viewer po PA)**: juniorské profily a historical Series aliases chybí v deklarovaném rozsahu search. C exact player/score readers podávají užší Saved slices; nejsou důkazem úplné navigace. Návrh: až po stabilizaci public boundary použít stejný stabilní player_id a versioned public aliases bez nové paralelní identity.

## Matice požadavků

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-23-0001 | 4332 | Viewer viditelný navbarový globální Search | IMPLEMENTED | IMPLEMENTED | N | Ø |
| MA-23-0002 | 4332 | Admin viditelný navbarový globální Search | NOT YET AUDITED | NOT YET AUDITED | N; M6424 běžné lokální filtry | Ø |
| MA-23-0003 | 4336 | Search hráči | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-23-0004 | 4337 | Search turnaje | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-23-0005 | 4338 | Search země | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-23-0006 | 4339 | Search zápasy | NOT IMPLEMENTED | NOT IMPLEMENTED | S A | Ø |
| MA-23-0007 | 4341 | Series hledat současný název jako Series | PARTIAL | PARTIAL | S | Ø |
| MA-23-0008 | 4341 | Series vyhledat všechny uložené historické názvy | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-23-0009 | 4341 | Series výsledek vede na společnou historii | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-23-0010 | 4343 | Search respektuje Run | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-23-0011 | 4343 | Search respektuje Viewer Branch | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-23-0012 | 4343 | Search respektuje vybraný week | INCORRECT | INCORRECT | S | Ø |
| MA-23-0013 | 4343 | Search nezveřejní budoucí/neohlášené údaje | PARTIAL | PARTIAL | S; §13 T13-1/2 | Ø |
| MA-23-0014 | 4345 | Search najde pre-Tour prospect | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-23-0015 | 4345 | Search otevře juniorský profil | NOT IMPLEMENTED | NOT IMPLEMENTED | S | Ø |
| MA-23-0016 | 4347 | Admin search i neveřejné objekty a stránky | NOT YET AUDITED | NOT YET AUDITED | N | Ø |
| MA-23-0017 | 4349 | Viewer Ctrl+K aktivuje tentýž navbarový input | IMPLEMENTED | IMPLEMENTED | N | Ø |
| MA-23-0018 | 4349 | Admin Ctrl+K aktivuje tentýž navbarový input | NOT YET AUDITED | NOT YET AUDITED | N | Ø |
| MA-23-0019 | 4353 | Retired profil trvale dostupný | PARTIAL | PARTIAL | P PC G | Ø |
| MA-23-0020 | 4355 | Omezený profil existuje před vstupem | NOT IMPLEMENTED | PARTIAL | P PC G | Ø |
| MA-23-0021 | 4355 | Po vstupu pokračuje tentýž profil | PARTIAL | PARTIAL | P PC G; §12 | Ø |
| MA-23-0022 | 4357 | Historický věk odpovídá vybranému weeku | PARTIAL | PARTIAL | PC G | Ø |
| MA-23-0023 | 4357 | Historický status odpovídá vybranému weeku | PARTIAL | PARTIAL | PC G | Ø |
| MA-23-0024 | 4357 | Historická výška/ostatní měnící se fyzické hodnoty přesný week | NOT YET AUDITED | NOT YET AUDITED | PC G | Ø |
| MA-23-0025 | 4357 | Historický profil nezveřejní budoucí změny | PARTIAL | PARTIAL | PC G | Ø |
| MA-23-0026 | 4359 | Cílový overview hráče | PARTIAL | PARTIAL | PC | Ø |
| MA-23-0027 | 4359 | Cílový ranking a jeho historie | PARTIAL | PARTIAL | PC; §18 | Ø |
| MA-23-0028 | 4359 | Cílové výsledky a tituly | PARTIAL | PARTIAL | PC; §21 | Ø |
| MA-23-0029 | 4359 | Cílové statistiky a H2H | PARTIAL | PARTIAL | PC; §21 | Ø |
| MA-23-0030 | 4359 | Cílová sezonní timeline | PARTIAL | PARTIAL | PC; §21 | Ø |
| MA-23-0031 | 4359 | Cílové milestones a records | NOT YET AUDITED | NOT YET AUDITED | §21 | Ø |
| MA-23-0032 | 4365 | Juniorský profil jméno | PARTIAL | PARTIAL | P G; není samostatný profil | Ø |
| MA-23-0033 | 4366 | Juniorský profil země a vlajka | PARTIAL | PARTIAL | P G | Ø |
| MA-23-0034 | 4367 | Juniorský profil věk | PARTIAL | PARTIAL | P G | Ø |
| MA-23-0035 | 4368 | Juniorský profil birth_year a birth_year_week bez přesného dne | NOT YET AUDITED | NOT YET AUDITED | PC G | Ø |
| MA-23-0036 | 4369 | Juniorský profil výška | NOT YET AUDITED | NOT YET AUDITED | PC G | Ø |
| MA-23-0037 | 4370 | Juniorský profil hmotnost | NOT YET AUDITED | NOT YET AUDITED | PC G | Ø |
| MA-23-0038 | 4371 | Juniorský profil dominantní ruka | NOT YET AUDITED | NOT YET AUDITED | PC G | Ø |
| MA-23-0039 | 4372 | Juniorský profil status | PARTIAL | PARTIAL | P G | Ø |
| MA-23-0040 | 4374 | Portrét pouze placeholder nebo žádný | NOT YET AUDITED | NOT YET AUDITED | PC | Ø |
| MA-23-0041 | 4378 | Pre-Tour profil skrývá Tour ranking a body (ne nuly) | NOT YET AUDITED | NOT YET AUDITED | P G | Ø |
| MA-23-0042 | 4379 | Pre-Tour profil skrývá profi bilanci a tituly | NOT YET AUDITED | NOT YET AUDITED | P G | Ø |
| MA-23-0043 | 4380 | Pre-Tour profil skrývá prize money | NOT YET AUDITED | NOT YET AUDITED | P G | Ø |
| MA-23-0044 | 4381 | Pre-Tour profil skrývá profi formu | NOT YET AUDITED | NOT YET AUDITED | P G | Ø |
| MA-23-0045 | 4382 | Pre-Tour profil skrývá Tour H2H | NOT YET AUDITED | NOT YET AUDITED | P G | Ø |
| MA-23-0046 | 4383 | Pre-Tour profil skrývá ostatní profi statistiky | NOT YET AUDITED | NOT YET AUDITED | P G | Ø |
| MA-23-0047 | 4385 | Pre-Tour neukazuje plánovaný ani predikovaný vstup ani podmínky | NOT YET AUDITED | PARTIAL | G; entry field nutno ověřit | Ø |
| MA-23-0048 | 4389 | Juniorské WC výsledky ročníků | NOT YET AUDITED | NOT YET AUDITED | §6; PC | Ø |
| MA-23-0049 | 4390 | Juniorské WC odehrané zápasy a bilance | NOT YET AUDITED | NOT YET AUDITED | §6; PC | Ø |
| MA-23-0050 | 4391 | Juniorské WC počet účastí | NOT YET AUDITED | NOT YET AUDITED | §6; PC | Ø |
| MA-23-0051 | 4392 | Juniorské WC nejlepší výsledek | NOT YET AUDITED | NOT YET AUDITED | §6; PC | Ø |
| MA-23-0052 | 4393 | Juniorské WC tituly | NOT YET AUDITED | NOT YET AUDITED | §6; PC | Ø |
| MA-23-0053 | 4394 | Juniorské WC ostatní výhradně z této soutěže | NOT YET AUDITED | NOT YET AUDITED | §6; PC | Ø |
| MA-23-0054 | 4396 | Juniorská sekce existuje i bez účasti, přizná prázdný stav | NOT YET AUDITED | NOT YET AUDITED | PC | Ø |
| MA-23-0055 | 4398 | Stabilní URL player_id napříč statusy | PARTIAL | PARTIAL | PC G | Ø |
| MA-23-0056 | 4400 | Juniorská sekce trvale; po vstupu default profi overview | NOT YET AUDITED | NOT YET AUDITED | PC | Ø |
| MA-23-0057 | 4402 | Starší profil neukáže pozdější profi sekce/juniorské výsledky | NOT YET AUDITED | PARTIAL | G | Ø |
| MA-23-0058 | 4404 | Přesný název statusu a layout a souhrnné statistiky | UNDECIDED | UNDECIDED | M | Ø |
| MA-23-0059 | 4408 | Stálý vodorovný MSA navbar, ne Admin sidebar | IMPLEMENTED | IMPLEMENTED | N | Ø |
| MA-23-0060 | 4408 | Hover dropdown kategorií | IMPLEMENTED | IMPLEMENTED | N | Ø |
| MA-23-0061 | 4408 | Stejná nabídka kliknutím | PARTIAL | PARTIAL | N | Ø |
| MA-23-0062 | 4408 | Stejná nabídka klávesnicí | PARTIAL | PARTIAL | N | Ø |
| MA-23-0063 | 4410–4427 | Přesný strom kategorií, pořadí a starší návrhy | UNDECIDED | UNDECIDED | M | Ø |
| MA-23-0064 | 4431 | Více samostatných veřejných webů nad read-only kontextem | PARTIAL | PARTIAL | N A | Ø |
| MA-23-0065 | 4433 | MSA samostatný oficiální sportovní web | PARTIAL | PARTIAL | H N A | Ø |
| MA-23-0066 | 4433 | Další weby jejich seznam a funkce | UNDECIDED | UNDECIDED | M | Ø |
| MA-23-0067 | 4435 | Společné Viewer logo otevírá seznam webů Runu | NOT IMPLEMENTED | NOT IMPLEMENTED | N A | Ø |
| MA-23-0068 | 4435 | Logo otevřeného webu otevírá jeho Home se stejným kontextem | PARTIAL | PARTIAL | N H | Ø |
| MA-23-0069 | 4437 | Globální Run, week, mode zachovat mezi veřejnými weby | NOT YET AUDITED | NOT YET AUDITED | A; §2 | Ø |
| MA-23-0070 | 4441 | Živá historická MSA Home dle vybraného weeku | INCORRECT | INCORRECT | H H2 | Ø |
| MA-23-0071 | 4443 | Historické právě probíhající/nejbližší turnaje | PARTIAL | PARTIAL | H H2 | Ø |
| MA-23-0072 | 4443 | Historické čerstvé výsledky | INCORRECT | INCORRECT | H H2 | Ø |
| MA-23-0073 | 4443 | Historické ranking leaders | PARTIAL | PARTIAL | H H2 | Ø |
| MA-23-0074 | 4443 | Historické další public summaries bez pozdějších výsledků | PARTIAL | PARTIAL | H H2 | Ø |
| MA-23-0075 | 4445 | Automatické veřejné News | NOT IMPLEMENTED | NOT IMPLEMENTED | H H2 | Ø |
| MA-23-0076 | 4445 | News odvozena jen z konkrétních public World Event Log událostí | NOT YET AUDITED | NOT YET AUDITED | H H2 | Ø |
| MA-23-0077 | 4445 | News nevymýšlí události či důvody a budoucnost | NOT YET AUDITED | NOT YET AUDITED | H H2 | Ø |
| MA-23-0078 | 4447 | Admin upraví veřejné podání, skrývá, prioritizuje bez přepsání World Event | NOT YET AUDITED | NOT YET AUDITED | H H2 | Ø |
| MA-23-0079 | 4449–4451 | News page, archiv, filtry, layout, šablony, redakční workflow a skladba Home | UNDECIDED | UNDECIDED | M | Ø |
| MA-23-0080 | 4465 | Oblíbené hvězdička hráč a země | PARTIAL | PARTIAL | F | Ø |
| MA-23-0081 | 4465 | Oblíbené hvězdička turnaje a Series | NOT YET AUDITED | NOT YET AUDITED | F | Ø |
| MA-23-0082 | 4465 | Oblíbené hvězdička sezony, stránky a další podporované objekty | NOT YET AUDITED | NOT YET AUDITED | F | Ø |
| MA-23-0083 | 4467 | Jeden globální panel oblíbených v obou režimech skupiny dle Run | PARTIAL | PARTIAL | F; §25 | Ø |
| MA-23-0084 | 4467 | Admin follow neovlivní výpočet a stop jen volitelným pravidlem | PARTIAL | PARTIAL | F; §25 | Ø |
| MA-23-0085 | 4469 | Automatická nedávná historie v obou režimech | NOT YET AUDITED | NOT YET AUDITED | A | Ø |
| MA-23-0086 | 4469 | Otevření nedávného objektu a vymazání historie | NOT YET AUDITED | NOT YET AUDITED | A | Ø |
| MA-23-0087 | 4471 | Pojmenovaný Saved View filtr+řazení | NOT YET AUDITED | NOT YET AUDITED | A | Ø |
| MA-23-0088 | 4473 | Saved View skrýt a obnovit ve správci | NOT YET AUDITED | NOT YET AUDITED | A | Ø |
| MA-23-0089 | 4475 | Nekompatibilní Saved View skrytý v rychlé nabídce, vysvětlen ve správci | NOT YET AUDITED | NOT YET AUDITED | A | Ø |
| MA-23-0090 | 4477 | Prozatím globální napříč Runy | NOT YET AUDITED | NOT YET AUDITED | A | Ø |
| MA-23-0091 | 4479 | Přesná organizace, počet, řazení a další zkratky | UNDECIDED | UNDECIDED | M | Ø |
| MA-23-0092 | 4483 | Základní samostatný Scores web | NOT IMPLEMENTED | NOT IMPLEMENTED | A | Ø |
| MA-23-0093 | 4483 | Scores seznam veřejných simulovaných zápasů | PARTIAL | PARTIAL | A GS | Ø |
| MA-23-0094 | 4483 | Scores výsledky a podporované veřejné statistiky | PARTIAL | PARTIAL | A GS | Ø |
| MA-23-0095 | 4483 | Scores vstup do Match Replay | NOT IMPLEMENTED | NOT IMPLEMENTED | A R | Ø |
| MA-23-0096 | 4483 | Kurzy a skutečné live zveřejnění mimo tento základ | UNDECIDED | UNDECIDED | M; odložený design, nikoli zákaz mimo Scope | Ø |
| MA-23-0097 | 4485 | Public Replay postupně původní score, causes, duration, povolené stavy a události | PARTIAL | PARTIAL | A R; §16/0090 | Ø |
| MA-23-0098 | 4485 | Viewer pouze veřejné sportovní informace, Admin interní existující detaily | PARTIAL | PARTIAL | A R G GS; §2 | Ø |
| MA-23-0099 | 4485 | Replay stejný po změně enginu, match_log_hash a existující integrita | PARTIAL | PARTIAL | R; §2/V33 §1/T1 | Ø |
| MA-23-0100 | 4487 | Scores celá detailně simulovaná veřejná Tour | PARTIAL | PARTIAL | A GS | Ø |
| MA-23-0101 | 4487 | Scores juniorské WC, olympiáda, budoucí veřejné soutěže | NOT YET AUDITED | NOT YET AUDITED | A GS; §6 | Ø |
| MA-23-0102 | 4489 | PA uložená časová osa a krok dopředu/dozadu | PARTIAL | PARTIAL | R; §2/0141 | Ø |
| MA-23-0103 | 4489 | PA Replay původní skóre | PARTIAL | PARTIAL | R; §1/T1 §16 | Ø |
| MA-23-0104 | 4489 | PA Replay uložené události včetně health/time | PARTIAL | PARTIAL | R výslovně chybí health/exceptional | Ø |
| MA-23-0105 | 4489 | PA Replay zaznamenané fyzické/mentální stavy | PARTIAL | PARTIAL | R; §16 | Ø |
| MA-23-0106 | 4489 | Odložené Scores layout, třídění, filtry, katalog statistik, pokročilé replay/animace | UNDECIDED | UNDECIDED | M | Ø |

**Součet výřezu:** 106 ID, 99 posouditelných (primárně budoucí Viewer), 60 B / 62 C posouzených, 0 nově ověřených průchodů. Nejde o procento dosažené PA.
