# Audit implementace Squash Enginu

[Rejstřík všech kapitol](chapter_index.md) · [§1](chapter_01.md) · [§2](chapter_02.md) · [§3](chapter_03.md) · [§4 (rozpracováno)](chapter_04.md) · [§6 (rozpracováno)](chapter_06.md) · [§13 (rozpracováno)](chapter_13.md) · [§14 (rozpracováno)](chapter_14.md) · [§15 (rozpracováno)](chapter_15.md) · [Pre-alpha](prealpha_playability.md) · [§7](chapter_07.md) · [§8](chapter_08.md) · [§9](chapter_09.md) · [§10](chapter_10.md) · [§11](chapter_11.md) · [Evidence modelů](model_runs.md) · [Zdroje a novější rozhodnutí](source_registry.md) · [Zadání](AUDIT_CHARTER.md)

**23. 12. 2026 · audit znovu aktivní na pokyn vlastníka v 11:32 CET · pouze dokumentace.** Radim rozhoduje o produktu a sloučení změn. Hlavní koordinátor řídí integraci. Audit sleduje důkazy a otevřené otázky v jediném [#2390](https://github.com/Jasmetk0/squash-tour-beta/pull/2390). Nepotvrzuje připravenost vydání.

## Závěrečný pracovní checkpoint · 23. 12. 2026

**[Praktický plán dalšího programování k pre-alpha](prealpha_execution_plan.md)** je vstupní dokument pro koordinátora. Podrobný [audit mechanik](prealpha_playability.md) a jednotlivé chapter evidence zůstávají podkladem.

- Všech 36 kapitol a preambule mají první tematický průchod; všechny zapsané účinné MA kromě D03 byly posouzeny na obou pinech. 6 147 unikátních MA (2 961 původních + 3 186 nových), E5 597, B/C 5 596/5 597 posouzených, V306/264. Jen MA-04-0368 U/U: konkrétní artefakt a práva; viz §4.
- Osm původních detailně atomizovaných kapitol: 2 645/2 645 E na B/C, V267/225. Ve zbývajících kapitolách kombinace detailních požadavků, lokátorových a rozhodovacích aliasů. Není prokázána úplná sémantická atomizace celého Masteru. **Není to procento implementace ani release sign-off.**
- Nejnovější oddělený #2399 97c25462 dokončil 3 FAX sportovní sezony/15 774 zápasů a 1 768 kroků no-anchor Entry v2 Replay pod paměťovou mezí. Není důkaz nynějšího složeného headu, Windows, ordinary Admin nebo 25 sezon.
- Dále doporučuji realizovat a ověřovat prioritní balíky v plánu, nikoli opakovat všechny již vykonané sondy. Rozšíření atomizace provádět cíleně z konkrétních implementačních úloh, otevřený denominator přesně eviduje [residual queue](residual_queue.md). Starší níže uvedené checkpointy jsou historické, nikoli aktuální počty.

## Co už lze doložit

- **B** je `buuk` [fa4cd02dc5227768f75b3d12d3501a40ded30a68](https://github.com/Jasmetk0/squash-tour-beta/commit/fa4cd02dc5227768f75b3d12d3501a40ded30a68). **C** je společný kandidát [ae7f73098186bfb709db4db2ce9c1b5c27e51ef3](https://github.com/Jasmetk0/squash-tour-beta/commit/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3). Jde o nezávislé sloupce i u stejného souboru. Kontrola noční regrese #2388 má jiný základ.
- Osnova pokrývá celý Master v90. Po jednotlivých rozhodnutích jsou inventarizovány §1, §2, §3, §7, §8, §9, §10 a §11 (8/36 kapitol). 2 961 položek, 2 645 účinných. Audit B 2645/2645 (100,0 %), C 2645/2645 (100,0 %). Ověřená shoda B 267/2645 (10,1 %), C 225/2645 (8,5 %). Jde pouze o dosud inventarizované kapitoly, nikoli o procento celého produktu.
- U obou verzí se podařilo odehrát a uložit jednotlivý zápas. C dokončil dvě sportovní sezony v interním měření. Úplný Replay tohoto běhu překročil paměťovou mez a výchozí katalog Managed Admin nenabídl stejný referenční profil. Podrobnosti včetně mezí viz [důkazy a nálezy](chapter_01.md#důkazy).
- §7 a §8: 32 cílených testů na B a 37 na C prošlo, ale byly doloženy odchylky identity Fork, samostatného Restore checkpointu, Save diffu a volby obnovy draftu. Viz [§7](chapter_07.md), [§8](chapter_08.md). Neprokázána ztráta uložených dat.
- §9: 13/14 cílených testů prošlo na každém pinu. Reprodukce doložila změnu uzamčené hodnoty při regeneraci a tiché přepsání cíle v omezeném registru; odlišná startovní a pozdější generace. Nativní C větev bez zdroje dalších ročníků je statický nález, nikoli výsledek dlouhého běhu. Viz [§9](chapter_09.md).
- §2: 40 cílených případů na B, 54 na C. Legacy B odhaluje interní schopnosti a OVR; na testovaných cestách C se hodnoty skrývají, úplné pokrytí všech Viewer cest zatím není. Oba klienti přijaly synteticky podvržené OVR 199. Viz [§2](chapter_02.md).
- §10: 8 cílených testů B a 11 C prošlo. Rozlišení jmenovců v popiscích není dostatečné, některé neúplné profily prošly validací a historická Sporting Representation není doložena. C v samostatné exhibici přijalo neexistující Country kód. Viz [§10](chapter_10.md), bez závěru o chování při přestupu.
- §3: 54 cílených případů B a 61 C prošlo. Odchylky jsou označování explicitní konfigurace, rychlý přepínač Runů a chybějící samostatná produktová kopie/archivace. Viz [§3](chapter_03.md). Následná dávka začala §4.
- §11: obě revize uchovávají 57 nezávislých atributů, ale kontrolovaný převod dvou rozdílných dovedností do zápasu dal shodný vstup. Kalendářní růst na potenciálu stojí, fyzické rezervy se nepřenášejí plně; odděleno od budoucí sportovní kalibrace. Viz [§11](chapter_11.md). Nedoložené pytest pokusy se nezapočítaly.
- Počet požadavků celého produktu je dosud neznámý. Zůstává 28 kapitol bez atomární inventury, preambule, a v osmi zpracovaných kapitolách 0 účinných položek bez auditu B a 0 bez auditu C. Práce navázala přesně z indexu; §4–6, §12–22 a §24–26 jsou rozpracovány a v součtech uzavřených kapitol zatím nejsou zahrnuty. Pokrytí osnovy, provedený audit, shoda s požadavkem a ověřené chování jsou čtyři různé údaje.

- **§4 rozpracováno:** 368 ID (344 účinných), 216/216 posouzených na B/C. Není kompletní jmenovatel §4. Nová cílená sonda na obou pinech prokázala mezeru preview při částečném výběru závislosti; Save/reopen reference zachoval. Dále statická mezera Player Package, source verzování World a nativní kompozice. Viz [§4](chapter_04.md) a [stručný přehled pre-alphy](prealpha_playability.md).

- **§6 rozpracováno:** 266 položek (257 účinných), 257 B / 257 C posouzených, 21/21 ověřených (včetně dřívějších přesných aritmetických důkazů §3). Reprodukován nesoulad Earth jednoletého labelu s Entry Timing a nesoulad source/effective clocku v projekci (C správně explicitně opraví event datum). Viz [§6](chapter_06.md). Přechody i Simulation Slots zatím zejména statická evidence; přímé sportovní návaznosti dále v §13–18.

- **§13 rozpracováno:** 251 položek (240 účinných), 240 B / 240 C posouzených. T13-1/2 reprodukují neoznámený plán v obecné Viewer calendar projekci, včetně neúplné Ranked edice (pouze uložený Admin stav; nativní C má notice kontrolu). C přidává fixture Series/Plan identity (ne obecnou history/materialization). Q/Main stejného i různých weeků má důkaz #2292, oddělený od skutečného FAX/ATP. Lifecycle mimořádných turnajů odložený M2302 není blocker PA. Viz [§13](chapter_13.md).

- **§14 rozpracováno:** 77 ID (70 účinných), 70/70 B/C posouzených. T14-1 reprodukoval změnu seed bodové tabulky při pouhém přeuspořádání konfliktních Category templates; prefill S2 naopak drží původní hodnoty. File authoring není Run-local sportovní autorita. [§14](chapter_14.md).
- **§15 dva výřezy:** 336 ID (318 účinných), 318 B / 318 C posouzených. Klasické losy a hlavní group kontrakt mají významnou statickou implementaci; chybí Q skupiny, RET LL eligibility a sjednocení RET skupinových cest (T15-1). §16–18 dále, pak doplnit zbývající důkazy. [§15](chapter_15.md).

- **§16 rozpracováno:** 130 ID (126 účinných), 126 B / 126 C posouzených. T16-1: RET před první rally, in-memory format alias; T16-2: generic atomický resolver funguje, native KO odmítá BO3 a jiné cíle/win_by. DQ/ABN/Suspended a full live history jsou samostatné mezery. [§16](chapter_16.md).

- **§17 dva výřezy:** 315 ID (282 účinných), 282 B / 282 C posouzených. T17-1: v4 canonical Edition v parent Full Simulation dostává chybně Play místo Next Slot (izolovaný dispatch); product full sim vyžaduje ruční Save/confirmation. T17-2: readiness ignoruje vybrané přímé health/fatigue/attribute vstupy; T17-3: společná constraint prevalidation a duration/form constraints chybí. Kontrolní rally mechanismus doložen, plné context skill role/serve intents nikoli. [§17](chapter_17.md).

- **§18 rozpracováno:** 148 ID (134 účinných), 134 B / 134 C posouzených. T18-1 Q geometry a obrácené Qualified points, T18-2 late placement conditional unlock, T18-3 native season closing ignoruje aktivní Disciplinary Zero. PR Case/entry authority chybí. [§18](chapter_18.md).

- **§19 rozpracováno:** 61 ID (55 účinných), 54 B / 54 C posouzených. T19-1 Financial Level je explicitně neimplementovaný placeholder (potvrzeno); T19-2 generic payout incomplete physical BYE geometry, prize/FX mimo PA gate. **§20:** 20 ID (15 účinných), 13 B / 13 C posouzených. Detection/zero autorita dílčí, nativní automatická discipline policy a health exemptions neprokázány, doping mimo PA. [§19](chapter_19.md), [§20](chapter_20.md).

- **§21 rozpracováno:** 73 ID (65 účinných), 44 B / 44 C posouzených. T21-1: nativní career/season reader nedokáže zpracovat canonical award schema, Q losers count a unranked evidence; H2H selected report počítá W/O jako published outcome, ne skutečné H2H. [§21](chapter_21.md).

- **§26 rozpracováno:** 132 ID (118 účinných), 118 B / 118 C posouzených. Shared Race/selection má silný statický základ; replacement candidate neověřuje availability v příslušné autoritě, legacy Finals má vlastní pevný formát a standings. D06 C skutečná reference oddělena od obecného Finals/ordinary Admin a týmového scope po PA. [§26](chapter_26.md).

- **§5 první výřez:** 84 ID (75 účinných), 68 B / 68 C posouzených. T05-1: kladná country share, ale deterministic weekly rounding dává nulovou šanci u zvolené malé země. T05-2: 11 shodných native birth profiles při změně 4 development/conversion ratings, ne důkaz pozdějšího nulového efektu. T05-3 interpolace numericky správně, native receipt ji označuje non-estimated bez anchor evidence. Druhý výřez §5.4–5: +66 ID, celkem 150 (135 účinných), 116/116 B/C posouzeno. T05-4 flat CSV import skutečně zahodí country/timeline/timezone a mění 1–10 na 1–5 v editable package; T05-5 ring správný, chybí automatic producer pro match travel/jet lag. [§5](chapter_05.md).

- **§12 rozpracováno:** 45 ID (41 účinných), 34 B / 34 C posouzených. T12-1 native lifecycle potvrzuje birthday auto retirement, explicitně odmítá dobrovolný retired před threshold a Inactive. T12-2 component Ranking správně obnovuje jen validní Best N při změně retired flag, nikoli end-to-end comeback. Locked cross-week retirement/withdrawal ještě ověřit. [§12](chapter_12.md).

- **§24 rozpracováno:** 68 ID (64 účinných), 64 B / 64 C posouzených. Převzaté V34–47 důkazy bez rerun. Stock full archive odmítá archived Branch i existenci Task history, custom zatím jen Branch selection; private Gen II CLI one-branch exact-engine checkpoint není product export/import ani cross-version compatibility. Same-Run restore/re-ID chybí. [§24](chapter_24.md).

- **§25 první výřez:** 67 ID (63 účinných), 55 B / 57 C posouzených. C L5 read-only health a safe helper existují, ABORT fault původní compaction z reportu #2298 zůstává staticky v B/C, safe helper nevázaný. Advisory-only capacity není operation reserve; unified audit/readiness nedoložené. Druhý výřez §25.5–6.1 + D09: +81 ID, celkem 148 (139 účinných), 105/108 B/C posouzeno. Follows source-linked cards dobrý základ, závisí na career schema; C private Draft attention/repair podporuje bounded set-later, ne global Notification. [§25](chapter_25.md).

- **§22 první výřez:** 108 ID (92 posouditelných budoucích směrů, NENÍ PA brána), 25/25 B/C posouzených. Match Lab batch a paired comparison využívají skutečný kernel, nejsou obecný Forecast. Legacy Talent Intake ukládá pre-generation forecast (doplněný §5 důkaz), native payload jiný. Forecast/Future Locks mimo blokující PA M6119. Druhý výřez +61 ID, celkem 169 (147 posouditelných budoucích směrů), 44/44 B/C posouzeno. Existing paired Lab a historical Saved source + filter foundation; žádný důkaz Forecast seed/session/replay/pins/weighted Rare Event nebo plného counterfactual. [§22](chapter_22.md).

**§23 rozpracováno:** 106 ID (99 posouditelných, převážně Viewer po PA), 60 B / 62 C posouzeno. Search/Home ignorují vybraný week, navzdory správnému Run/Branch scope; nativní exact Saved readers užší. PA Admin Replay má krokování, ale výslovně neexponuje health/exceptional events. [§23](chapter_23.md).

**§27 první výřez §27.17–20:** 90 ID (87 účinných), 75/75 B/C posouzeno. Stock Players explicitně nemá historickou projekci a canonical Create/Import; bohatý generátor pouze v pevné původní W61 konfiguraci, jiné kalendáře mají užší editor. [§27](chapter_27.md).

**§27 druhý výřez §27.21–25:** +134 ID, celkem 224 (216 účinných), 180/180 B/C posouzeno. T27-1 skutečný TS helper validuje W53 pro neparametrizovaný period, fixed W61/2000/50; Native summary neobsahuje vítěze/ranking/followed, Match detail nepodává pre-match/termination reason. [§27](chapter_27.md).

**§27 třetí výřez §27.1–16:** +64 ID, celkem 288 (272 účinných), 233/233 B/C posouzeno. Bilingual PA kontrolní mezery, branch quick panel a sidebar; všech 25 pododdílů první průchod, residual audit stále otevřen. [§27](chapter_27.md).

**§31.41:** 11 nových gate-specific ID (10 účinných), 5 B / 8 C posouzených, 0 nových celých gate ověřených. Alias mapa a D01/D06 scope, #2391 latest Fast CI success, #2392 nyní složený s aktuálním #2391, synthetic 50-season priority only. [§31](chapter_31.md).

**§31 PAQ-001–045:** historický status a nynější scope svázány s již existujícími MA a evidence, 45 aliasů mimo denominator. [§31](chapter_31.md).

**§31 PAQ-046–090:** dalších 45 historických aliasů, celkem 90/157. Zachován rozdíl mezi otevřenou kalibrací, schválenými sportovními pravidly a aktuálním stavem kódu. [§31](chapter_31.md).

**§31 PAQ-091–135:** dalších 45 historických aliasů, celkem 135/157. Zdůrazněn pozdější odklad Prize/FX, Live Ranking, plný Viewer a interaktivní Branch map; ne povinné PA minima. [§31](chapter_31.md).

**§31 PAQ-136–157:** dokončena mapa všech 157 historických PAQ do existujících MA, bez duplicitních ID. Oddělené #2393 nové měření Restore 297→88 s, fresh cold open beze změny; exact-head #2391/#2392 aktuální CI a složení zdokumentováno. [§31](chapter_31.md).

**§31.25–40:** +8 nezdvojených ID, §31 celkem 19 (17 účinných), 12 B / 15 C posouzených; historické W30 (#2093), W80/extension (#2099) a scoped export (#2113) exact evidence přiřazena bez přenosu PASS na piny. 157 PAQ aliasů. [§31](chapter_31.md).

**§28:** všech 411 očíslovaných souhrnných bodů tematicky propojeno s původními kapitolami a změnami rozsahu. Alias reconciliation mimo denominator; chybějící atomické detaily zůstávají součástí residual auditu, nikoli automaticky posouzené. [§28](chapter_28.md).

**§29–30:** 88 provisional a 69 OQ broad aliases propojeno, mimo denominator. Oddělené #2188 v91: 12 nových MA (10 účinných, 9 B/C posouzených), potvrzený základ Squash Level 1–10/default 5/předstartovní override/lock dosud nepřítomný v kontrolovaných produktových kontraktech. Nejedná se o nový release gate. [§29](chapter_29.md) · [§30](chapter_30.md).

**§32–35 díl 1:** [§32](chapter_32.md) přesný odečet 6 143 unikátních MA (5 593 účinných), B 3 730/C 3 812 posouzených v celém **dosud zapsaném** vzorku, V 305/263. Nejde o kompletní Master denominator nebo PA readiness; historická 82 % specifikace není implementace. [§33](chapter_33.md)–[§34](chapter_34.md) governance/vize. [§35](chapter_35.md) 21 historických IMP aliasů a exact Git ancestry ověřena, report #689/690 source commity nedostupné na remote; staré měření není current PASS.

**§35 díl 2:** všech 43 podsekcí evidence tematicky propojeno, historické #1407/1408/1413/1414 exact head browser jobs success, nikoli current V. A80-01 cross-package event identity staticky opraveno na B/C, #1376 a #1521 ancestry, #1783/#1784 později skutečně merged. [§35](chapter_35.md).

**První tematický průchod Masterem:** [preambule](chapter_00.md) a [§36](chapter_36.md) zrekonsiliovány včetně novějšího #2256 §36.10/10.1 a D05. Všech 36 kapitol i úvod nyní mají tematickou evidenci; stále pouze osm detailních kapitol úplně atomizovaných. [Residual queue](residual_queue.md) obsahuje přesné U po kapitolách/pododdílech a orientační neadresované lokátory, další stabilní ID a doporučené pořadí. Další průchod začíná §4. Nové #2391/2393/2394 head/CI a měření odděleně v [pre-alpha přehledu](prealpha_playability.md).

**§4 residual:** 13 předtím neadresovaných řádků v M vysvětleno bez duplikace ID. 24 dřívější U v ATP/Player Package staticky posouzeno na obou pinech. §4 368 ID/344 E/240 B a C assessed, 104 U each; [§4](chapter_04.md). Novější D02 template + konkrétní seznam edic nahrazuje starší per-edition checklist; skutečný GS source/preset v B/C chybí, #2258 source-only evidence odděleně.

**§4 další residual:** 81 dříve U posouzeno na obou pinech, nyní 321/344 assessed, 23 U each. §14 sdílením stejného důkazu 18 dříve U (nyní 47/70 assessed). Category/Tour graph je jen derived name/category/level view, standalone Run→canonical Package export a source version lifecycle chybí; viz R4H/X/V.

**§4 residual dokončen pro všechny dostupné konkrétní Package mechanismy:** 343/344 assessed B/C, poslední U D03 vyžaduje skutečné rights-scope evidence (ne sportovní chyba). §13 sdílený virtual plan evidence +5 P (130 B/149 C). Detail [§4 R4S](chapter_04.md), [§13](chapter_13.md). Další je §6; celý denominator a cross-chapter overlap stále otevřené.

## Jak přidat kapitolu

1. Převzít jeden dosud volný rozsah z [rejstříku](chapter_index.md). Pro kapitolu CC zapisovat jen `chapter_CC.md`. Rejstřík a součty aktualizuje jeden koordinátor po kontrole duplicit.
2. Projít text od prvního do posledního řádku, včetně výčtů, souhrnů, výjimek a odkazů. Zachovat rozhodovací značku, rozsah platnosti i časový horizont. Odlišit invariant enginu, konfiguraci konkrétního světa, první vydání a rozšířený cíl. Přednost novějšího rozhodnutí doložit odkazem a konkrétním rozporem.
3. Přidělit ID každé nezávisle posouditelné povinnosti, výjimce či otázce. Opakování spojit přes odkazy. U §28–31, §35 a preambule nejdřív hledat původní ID. Nové detaily a změny rozsahu se nesmějí ztratit. Zachovat aliasy PAQ, IMP a původní pozice. Souhrn ani jeden úspěšný dílčí test nepotvrzuje podřízené mechaniky.
4. Pro B a C dohledat vstup uživatele, volanou službu, stav před a po, trvalé uložení a odpovídající důkazy. Podle povahy pravidla prověřit chybu, hraniční stav, restart, Replay, souběh, minulost a oprávnění Vieweru. Nejdříve využít již naměřené průchody. Nové cílené kontroly patří na izolované kopie. U převzatého důkazu zaznamenat přesný testovaný strom, způsob ověření, prostředí a omezení.
5. Oddělit chování původní cesty, nativního Gen II, interního nástroje a běžného Adminu. Každý samostatný PR dostane číslo, přesnou revizi, datum, vlastní stav a odkaz. Shoda souboru nezaručuje stejný běh. Test chybějícího chování může projít. Červený test sám neurčuje příčinu.
6. Zkontrolovat rozsah druhým průchodem. Uložit rozpory, dopad a další nutný důkaz. Přepočítat unikátní ID i oba sloupce. Vydat malou dokumentační změnu na stejné větvi. Nové měření po změně revize přidat s datem vedle dosavadního závěru.

## Identita a schéma

`MA-CC-NNNN` je neměnný klíč. CC označuje původní kapitolu 01–36, 00 úvod. NNNN je pořadí přidělení od 0001 v daném prostoru. Nové položky vždy dostanou další volné vyšší číslo. Nikdy nepřečíslovat, nerecyklovat ani po přesunu, sloučení či zrušení. Změnu lokátoru doplnit k historii. Při věcné náhradě ponechat starý řádek, uvést nástupce i zdroj a založit nové ID. Při opravě členění držet staré ID jako odkaz na nástupce mimo počty, bez tvrzení o změně produktu.

| Pole | Obsah |
|---|---|
| ID, zdroj, závaznost | ID, verze a řádky Masteru nebo ID nového rozhodnutí, stav rozhodnutí, svět a vydání. Společný kontext může uvádět záhlaví oddílu. |
| Pravidlo a vazby | Jedna kontrolovatelná podmínka, včetně výjimky a důsledku. Vazby na další ID, do přidělení přesný oddíl. |
| B, C, PR | Samostatné závěry pro dva piny a případné další PR. Neposouzený PR má NOT YET AUDITED. |
| Důkaz | Klíč do místního přehledu. Pin, cesta, symbol, vstup, test nebo job, pozorování, nedoložená část a další kontrola. Rozlišit vlastní běh, čtený log, zprávu, statický závěr a domněnku. |
| Kvalita a následky | ARCH, UX Admin, UX Viewer a dlouhodobý provoz posuzovat zvlášť. Sdílené hodnocení přiřadit rozsahem ID. Neuvedenou vlastnost nelze pokládat za ověřenou. |
| Nález a návrh | `FIND-CC-NNN` uvádí důkaz, dopad a prioritu. `PROPOSAL-CC-NNN` uvádí úsudek, přínos, nevýhodu a otázku k posouzení. Obojí mimo počty, obě řady bez recyklace. Nové schválení vyžaduje samostatný zdroj. |

## Stavy

| Stav | Kdy ho použít |
|---|---|
| IMPLEMENTED & VERIFIED | Odpovídající implementace a přímý důkaz celého přesně formulovaného chování včetně rozhodujících hranic na dané revizi. |
| IMPLEMENTED | Souvislá cesta v kódu odpovídá celému pravidlu, ale chybí dostatečné provozní ověření. |
| PARTIAL | Prokazatelně funguje vymezená část. Zapsat její hranici i zbytek. |
| INCORRECT | Konkrétní projev či nevyhnutelný rozpor v kódu odporuje platnému pravidlu v jeho rozsahu. |
| NOT IMPLEMENTED | Chybějící schopnost doložena průchodem relevantních vstupů a kontrolou alternativ, nikoli jen hledáním názvu. |
| UNDECIDED | Otevřená produktová otázka bez závazné odpovědi. Samotné odložení již určeného pravidla nestačí. |
| SUPERSEDED | Novější doložené rozhodnutí nahradilo předchozí pravidlo. Zachovat vazbu oběma směry. |
| NOT YET AUDITED | Stav dosud nelze určit. Patří sem i samotný název funkce, maketa, nepřiřazený výsledek nebo neprůkazné hledání. |

## Počty a kontrola

N zahrnuje unikátní inventarizované položky včetně otevřených a nahrazených. E zahrnuje účinné povinnosti a posouditelné cíle bez UNDECIDED a SUPERSEDED. Pro každý pin dělit počet prvních pěti stavů hodnotou E. Ověřená shoda počítá pouze IMPLEMENTED & VERIFIED / E. U neúplné inventury uvést pouze počet zapsaných položek a případný poměr v označeném vzorku. Při neznámém nebo nulovém jmenovateli nezobrazovat procento. Souhrn celé specifikace vyžaduje kontrolu příloh, překryvů a novějších rozhodnutí. Nevychází z odhadů §32, počtu PAQ ani úspěšnosti CI.

Pro kontrolu §1 stačí vybrat řádky začínající `| MA-01-`, rozdělit sedm buněk podle svislítek a ověřit jedinečnost první buňky. Čtvrtá a pátá buňka jsou B a C. Klíče důkazů a odkazy nemění počty. Datum a pin vždy přebírat z konkrétního vydání registru.

**§6 residual R6A–E:** 239/239 z 257 účinných, U 18/18, šest lokátorů aliasy. Roční development má W-aware adapter, Financial Level chybí, extension při paused/running úloze záměrně blokována; původní terminal clock chráněn. Bez nových testů.

**§6 residual R6F–H:** 257/257 evidovaných účinných posouzeno na obou pinech, U0/0, V21/21. Statický další rozdíl: stock Viewer hardcoded rollover SW17 namísto FAX SW25 a bez připojeného Run clocku; explicitní Player identity transfer chybí. Neplést s plnou atomizací Masteru nebo hratelností. Další §13.

**§13 residual R13I/L:** 169/182 z 240 účinných evidovaných, U71/58, T13-3 generic overlap a duplicate plan přímo reprodukovány B/C; first-rally edition numbering chybí, mimořádné lifecycle výslovně mimo PA. Dále lazy/Inherited Plans a bulk.

**§13 residual R13P/B:** 196/202 z 240 účinných evidovaných, U44/38; legacy Season Builder má skutečný create-only apply, ale T13-4 prokázal uložený SW25 bez správného year clock a explicitní points při clean validation. Template copy-missing není lazy Series/Edition materializer. Dále Match Day/slot scheduling.

**§13 residual R13SC/AV:** 215/218 z 240 účinných evidovaných, U25/22; legacy fair-rest pouze heuristika priority 3, dalších 6 neplněno jako celek. C skutečné entry slot callers neposílají obligations/travel, konkrétní signed cutoff review má vlastní omezený same-week certificate. Další lifecycle/announcement.

**§13 residual R13LC/PUB:** všech 240/240 evidovaných E posouzeno na obou pinech, U0/0; T13-5 explicit Ranked incomplete odmítnut, legacy implicitní empty points a future unranked projdou generic batch guard až k načtení hráčů, bez dokončené AI volby. Nativní notice guard existuje, public-version lifecycle a ranked revocation ne. Ne plná atomizace. Další §15.

**§15 R15A:** 269/270 z 318 účinných evidovaných, U49/48; B legacy joint snapshot ale isolated scores, C native portfolio rank-only Q/Main path, Manual lock pouze next slot stejného týdne. Actual warnings ≠ sanction; RWC AI proposal s důvody chybí. Další BYE/LL/draw lifecycle.

**§15 R15BY/LL/WD:** 285/286 z 318 účinných evidovaných, U33/32; technický BYE read dílčí, compact mode a manual Q move chybí. LL result reason/sportovní eligibility policy/willingness neúplné; pre-draw withdraw set atomické, nikoli celý WC/LL cascade bundle. Další draw edit/badges/skupiny.

**§15 R15EDIT/MODE/BADGE/GROUP/POL:** všech 318/318 evidovaných E posouzeno na obou pinech, U0/0. Cílené frozen replacement preview ≠ selectable partial redraw/lock/swap editor. Group crossing ručně konfigurovatelný s hard validation, ale preset a complete automatic proposal i meziskupinový comparator neúplné. Entry badges v existujícím stock read porušují některé display precedence. P0 stále skutečné sportovní workflow, ne polish; dále §16.

**§16 residual:** všech 126/126 evidovaných E posouzeno na obou pinech, U0/0. Legacy live exact frozen format protects history but rejects even pre-first-rally change; native permitted nondefault formats gap T16-2. Group withdrawal category/note exists, not general RET/W/O/DQ/ABN reason contract. Actual late-rally health incident not implemented; duration stored but not fully displayed. Team W/O outside PA scope. Dále §17.

**§17 residual R17SCOPE/STEP/EFFORT/TASK/DESKTOP/CB/IV/AI:** 267/282 evidovaných E posouzeno na obou pinech, U15/15. Archive playback ≠ live Auto Play, Match Lab full-match batch only, manual pre-rally effort/gameplan controls missing. Task monitor & close/reopen summary exist; richer digest/Windows tray and actual configurable Intervene filters missing, C entry evidence and related Lab imports partial. Candidate scheduler beyond ordinary PA. Next §17.7–9.

**§17 residual R17PROFILE/CAUSE/RULES/RCN/PROB:** všech 282/282 evidovaných E posouzeno na obou pinech, U0/0. Component model/version provenance exists but no general Run detail profile; aggregate + role contributions require causal attribution, explicit constraint-attribute limits missing. Reconstruction UI drops prior candidate review on edit/regenerate despite M3602; actual full-match bounded search is not calibrated probability. No delta/alpha model or early constraint stop. Probability and richer analysis future; basic reconstruction preview retention is concrete mismatch. Dále §18.

**§18 residual R18TERM/UNR/POL/UI/PR/LIVE/FUT:** 134/134 evidovaných E posouzeno na obou pinech, U0/0. Suspended typed nonterminal guard only, no full lifecycle; Unranked history/career projection problem T21-1, future Best N inheritance only next proposal, no full retroactive impact or 10–18 advisory. Junior/30-week/PR presentation missing. Live/Country/FAX Game target scope beyond PA and honestly deferred. T18-1–3 and missing PR case remain sport priorities. Dále §14.

**§14 residual R14CAT/FIX/F2:** všech 70/70 evidovaných E posouzeno na obou pinech, U0/0. Stock UI shows only 4/11 Challenger and 4/5 Development nominal values; backend World/Elite only. Lower-tour Summary sport authority absent (not full match result rollup), broader in-principle PA gap vs narrow D06 World Tour 76 gate. D07 preserves all actual match history. Dále §26.

**§26 residual R26WC/FIN/TEAM/FUT:** všech 118/118 evidovaných E posouzeno na obou pinech, U0/0 (PR evidence independent). B generic Race/category supports configuration but no actual WC128 default source, C reference D06 exact. Explicit withdrawal/offer/repair exists, no broad mandatory/availability eligibility authority, no arbitrary manual seed override. Team/continental/national/club/Olympic future layers absent (reuse individual components only), not PA blockers. Dále systémové kapitoly.

**§3 residual R03CAL/SCOPE/L/BUILT/LAB/COPY/ARCH/DONE:** 390/464 účinných evidovaných požadavků B/C posouzeno, U74/74. Current 8 atomized chapter aggregate B1667/C1697 of2645, V unchanged; whole recorded sample MA6143/E5593 B4338 C4376 assessed, not whole engine. Prestart calendar edit dependency review absent; import name guard and transport exact scope do not establish independent copy/re-ID, no archive/delete UI. Lab builtin scenarios not full GitHub Run. Next §3 navigation & inheritance.

**§3 residual R03NAV/POL/ISO/INH/HIER/FIELD:** všech 464/464 účinných evidovaných požadavků B/C posouzeno, U0/0. Visible read-only Branch map confirmed; mode navigation loses object/time, no general nearest context. Explicit same-value override Q indistinguishable from inherited; no general field registry, Restore Inheritance or dependency impact/override inventory. Match Format is valid narrow contract exception, C concrete Series/Edition fixture not generic graph. Next §7.

**§7.1–3 residual:** B127/C132 z317 účinných evidovaných požadavků, U190/185. Scope branch-specific player/health/state partial; ordinary Viewer pointer and status guards present, branch archive rule not implemented. Saved event boundaries/capture support partial, no named checkpoints or draft→branch transfer, dangerous history edit safeguards incomplete. Existing Restore and Fork identity findings unchanged. Dále §7.4.

**§7.4 residual:** 80 B/C U došetřeno, §7 B207/C212 z317 E. Restore/Fork jsou bezpečné oddělené cesty nových revizí, nikoli obecná destruktivní změna minulosti. Tvrdý přepis již odehraného losu ani tři režimy historického vývoje atributů M1329–39 nejsou implementovány; §7 R07PAST/HARD/ATTR. Celý dosud evidovaný vzorek MA6143/E5593, assessed B4529 C4567, V306/264; nikoli celková implementace ani PA readiness.

**§7.4–8 residual:** B72/C70 U došetřeno, §7 B279/C282 z317 E. Development má základní model, nikoli společný limit pro rekonstrukci; archive lifecycle a batch Candidate Branch chybí, odložený rozsah. Native L5 delta/dedup/komprese skutečné, Compare field semantics omezené a skutečný čas neoznačený. Celý dosud evidovaný vzorek MA6143/E5593, assessed B4601 C4637, V306/264; nikoli celková implementace ani PA readiness.

**§7 všech 317/317 účinných položek posouzeno na obou pinech**, V17/13. Mapa je read-only lineage, Viewer badge chybí přímo na mapě; úplná sportovní časová osa, explicitní přenos kompatibilní změny neimplementovány. No automatic merging histories evidenced in scoped paths; no full transfer proof. MA6143/E5593, assessed B4639 C4672, V306/264; nikoli celková implementace ani PA readiness. Další §8.

**§8 všech 73/73 účinných položek posouzeno na obou pinech**, V2/2. Obecné zahození Working Draftu včetně simulovaných následků chybí (FIND-08-003); stock i native Save mají specifické cesty, chybí běžný společný diff/recovery choice/Undo-Redo; pokročilý výběrový Save odložený M6422. MA6143/E5593, assessed B4678 C4701, V306/264; nikoli celková implementace ani PA readiness. Další §24/25.

**§24/25 residual:** 64/64 a 139/139 evidovaných účinných položek na B/C posouzeno; fyzické lokátory reconciled, semantic denominator neuzavřený. Setup provenance ve stock Saved archive, nikoli full native export. Branch physical bytes/reclaim estimate, osobní notes, obecná object duplikace a integrovaný Notification Center chybí; C existující D09/Task/Follows dílčí. MA6143/E5593, assessed B4717 C4737, V306/264; nikoli celková implementace ani PA readiness. Další §9.

**§9.1–2 residual:** 74 B/C U došetřeno, §9 B298/C299 z484 E, V1/1. C zero baseline prestart a nulová Race skutečné, tři porovnatelné startovní ranking varianty chybí; health pre-start typed facts, Turn Pro skutečná pravděpodobnost bez forced entry, kalibrace a health předčasné ukončení stále mezery. NR prioritní kernel, token per application ale stejný player token mezi edicemi; nezavádět nový sport rule. MA6143/E5593 assessed B4791 C4811 V306/264.

**§9.2–4 residual:** 68B/67C U došetřeno, §9 B/C366 z484 E, V1/1. Visible prospect list je oddělený, globální search je výslovně neobsahuje. Legacy CSV override není canonical Run player import; skupinové podmínky, obecné distribuce a reusable cross-world preset chybí, Keep/Lock a předchozí vady zůstávají. Automatická materializace dalších ročníků není totéž co přijetí dříve připravených source records. MA6143/E5593 assessed B4859 C4878 V306/264.

**§9.5–7 residual:** 74 B/C U došetřeno, §9 B/C440 z484 E, V1/1. Prepared opt-in skutečné, chybí časový lifecycle detail, V původní test skončil 409 před privacy kontrolou. R09NAM/PROPOSAL/EDITOR scoped pozitivní statické důkazy. FIND-09-009: selected append potvrzení zruší zdroj nevybraného zbytku v session, proti M1667, nikoli ztráta Saved historie. MA6143/E5593 assessed B4933 C4952 V306/264.

**§9 všech 484/484 účinných položek posouzeno na obou pinech**, V1/1. Základní životní cyklus a konkrétní počáteční generace fungují dílčím způsobem; důležité mezery: verifikovat přirozený intake bez ručního ročního setupu, sjednotit model opening+intake, zachovat zámky/kvóty a nevybrané návrhy, skutečná historie a explicitní upozornění na nevalidní rozsah. MA6143/E5593 assessed B4977 C4996 V306/264; nikoli celková implementace ani PA readiness. Další §10.

**§10 všech 240/240 evidovaných účinných položek posouzeno B/C**, V6/6. Chybí typed origin/representation včetně World/Neutral a historických snapshotů skutečné účasti, zákaz pozdějšího přestupu nemá vlastní acceptance authority. Nepovažovat exhibici nebo obyčejný country code za skutečné pravidlo. Viz R10 a §14 summary-only.

**§11 R11 první residual:** E687/784 posouzeno na obou pinech, V64/64 unchanged. Native birth timing roll nominálně třetiny vs prozatímních 16/68/16; default weekly development nepodporuje návrat schopností po poklesu, viz R11POT, nikoli měření rankingového comebacku.

**§11 všech 784/784 evidovaných E posouzeno B/C**, V64/64. R11FORM opravil 0409 na INCORRECT: samostatný +0.035 momentum bonus pro vítěze předchozího setu v live i batch, Master jej zakazuje. Health descriptive only, tři rezervy se neukládají mezi zápasy, mentální bary chybí. Viz R11.

**§5 a §12:** E135/135 a 41/41 posouzeno na obou pinech. Checked-in Official FAX World v1 B/C má u všech čtyř Country pouze 2020 a null flag_asset. Neplést s interním FAX v0.3 fixture. Voluntary retirement/Inactive/comeback stále native absence; neprokázaná je zdravotní a career AI.

**§19–21:** E59/15/65 assessed B/C. Four independent payout-stage IDs doplněny za M3896/98, prize mimo PA gate. Native ordinary disciplinary policy a record katalog včetně streak, age, #1 history stále nedokončené; prior T21-1 schema mismatch a W/O vs played detail zásadní. Viz R19–21.

**§27 recorded 272/272 E posouzeno na obou pinech**. Bounded actual population graph, separate editable source form; shared native Run editor, general pause rules/decision estimates/archive/presets, full historical compare and personal notes not complete. Prioritize ordinary user play-through over CSS polish.

**§1 88/88 atomizovaných E posouzeno B/C**, V1/1. Výluky samostatných účtů/roles/coach/team entities/finance/photos a doubles ověřeny statickou kontrolou scope, skutečný Financial Level 0–10 chybí; týmový sport jako pozdější Official cíl. Nezaměnit jednotlivé P s release certifikací.

**§2 195/195 E assessed B/C**, V10/9. Všech osm úplně atomizovaných kapitol má 2645/2645 E posouzeno na obou pinech; není to shoda ani full denominator. Explicitní sportovní výjimka, candidate AI search a volba libovolné historické authority chybí v úplném rozsahu; mode-switch neváže object/time, full Viewer deferred.

**§23 recorded 99/99 E assessed both**. Actual current public profiles, local Edition bookmarks and Runs list filters exist; no comprehensive pre-Tour historical profile, global Admin search, or public news/record context authority. No new proof leakage or pass from previous invalid prospect witness; PA actual archive Replay distinct.

**§22 147/147 evidovaných E posouzeno na obou pinech**. Bounded actual Match/Tournament Lab, paired seeds and historical inputs are useful; full future Forecast/Market/Lock/Scenario/conditional rare-event sampling and materialization absent, explicitly outside first PA M6119. PA decision estimate/actual basic record truth distinct. No new tests.
