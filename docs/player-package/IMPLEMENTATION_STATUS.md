# Player Package V0.1 — implementace a pokračování

## Schválený rozsah

Platí [kontrakt V0.1, D1–D5](PLAYER_PACKAGE_V1_PROPOSAL.md), schválený Radimem
11. 12. 2026. Větev `feat/player-package-import-20261211`, jeden
[PR #2081](https://github.com/Jasmetk0/squash-tour-beta/pull/2081).
Výchozí audit `b23afeb8f98c57fa02907094b2f16fa046cfddc5`; integrovaný buuk
`e3bddaf57ad44ecbe6836d25d87809dd7f4e63f9` včetně #2093, #2099 a #2104.
PR vznikl jako Draft. Implementační změny se připravují v Draftu; stabilní
kandidát přechází do Ready pro finální gates podle testovací politiky.
Merge zůstává Radimovi.

Při pokračování zachovat větev i kontrakt. Nejprve ověřit aktuální head PR a
relevantní CI; starší zelený commit není důkaz novějšího runtime.

## Implementovaná cesta

1. **Global Admin / Player Packages:** import JSON, CSV nebo XLSX vytvoří
   přetrvávající staging. Preview zobrazí chyby podle řádku/pole a vybraný obsah.
   Formulář posílá pouze změněná pole; plný JSON je samostatná vědomá oprava.
   Neúplné a nevalidní řádky se nepromění v hratelného hráče.
2. **Zdroj:** explicitní potvrzení publikuje přesnou vybranou nezávislou část
   jako neměnnou verzi. Opravený zbytek vyžaduje novou verzi s návazností na
   předchozí otisk. Stejná verze/obsah je no-op, jiný obsah stejné verze kolize.
   Import samotné novější verze zachová dodaný ancestry anchor a výslovně
   přizná chybějící starší zdrojovou historii.
3. **Export:** JSON/CSV/XLSX zachovávají definici, provenance, null/absence,
   pořadí atributů a původní číselné hodnoty. Viditelné `entity_order` odděluje
   kanonické pořadí od fyzického přeřazení řádků v tabulce.
4. **Run:** samostatný Apply otevře přesnou uloženou verzi podle source
   reference. Preview/Confirm delegují na stávající Package authority a její
   Run-local allocator, kontrolu HEAD/Draft, transaction a retry receipts.
   Player funguje také jako child v Setup. Nevzniká druhá mutační authority.
5. **Working:** potvrzení přidá definice a volitelně předstartovní authored
   populaci do Working. Save je samostatná explicitní operace celého Draftu.
   Zobrazený Saved seznam hráčů se před Save nemění.
6. **První hratelný řez:** versioned `initial_world_state.v3` uchová přesných
   57 authored atributů, šest traitů, profil, baseline i záznam cílových dat.
   W52/W61 používají uloženou Run geometrii; odlišná data vyžadují výslovné
   mapování. Zápas `calendar_standalone_match.v2` použije skutečný MatchEngine
   s doloženou existující projekcí z kanonických 57 atributů.
7. **Opakování:** exact command retry vrátí původní receipt. Nový import téhož
   zdroje nevytvoří druhou populaci ani nevrátí hráče před odehraný zápas.
   Aktualizace již vytvořené definice vyžaduje reviewed `keep_run`.
   Dřívější Saved, původní source a jiný Run zůstávají nezávislé.

## Verze a hranice autority

| Oblast | Vlastník a pravidlo |
| --- | --- |
| Source document | Stávající canonical Package envelope; nový typ Player a `player.definition.v1`. |
| Staging/source SQLite | Samostatné Player-owned tabulky, explicitní inicializace při startu API. |
| Run kopie | Existující Package transakce a Run-wide monotónní identita. |
| Datum | Původní datum v source; explicitní cílové datum a kalendář ve frozen runtime. |
| Country | Rozlišený původ a sportovní reprezentace; při materializaci doložená kompatibilní Country kopie. |
| Profesionální status | Výslovný počáteční předpoklad; žádná vymyšlená historická Turn Pro událost. |
| Zdraví | Pouze schválené `fresh_without_imported_history`, nikdy reset živého Runu. |
| Locked Player | Ochrana proti regeneraci; není tvrzením o zmrazení vývoje. |
| Match | Skutečný deterministický engine a replay, vlastní versioned authored vstup; žádné 7→57 dopočítávání. |

V0.1 runtime podporuje Country reprezentaci, přípravu prázdného kořene Runu,
Save/restart a úvodní standalone zápas. **Nepotvrzuje týdenní/Tour progresi,
přidání nového hráče do běžící populace, native fork editaci ani World/Neutral
runtime reprezentaci.** Tyto cesty neodemyká a server je musí odmítnout.
Přenos zdrojové definice a runtime schopnost jsou rozdílné stavy.

## Testy a skutečné důkazy

Nový `Player Package focused acceptance` běží i na Draftu:
parsery, domain, skutečné HTTP/SQLite a Chromium se skutečným produkčním API.
Browser ukládá SQLite, trace, screenshoty a strojově čitelné důkazy. Komponentové
testy jsou samostatně označené HTTP mock kontrakty a nenahrazují tento browser.

Ověřený předchozí checkpoint `8d071dcdd296832a7a46065bb86ba0a892fdaa4a`
(základ `3757ea4f`, před opravou CR exportu a integrací #2068):

| Důkaz | Skutečný výsledek |
| --- | --- |
| [Focused parser/domain/API/SQLite](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48883721776/job/150331750481) | 251 testů PASS na CPython 3.11.18. |
| [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48883721813) | 183 PR-critical backend testů; 254 + 74 frontend testů; TypeScript a Vite build PASS. |
| [Player Chromium / HTTP / SQLite](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48883721776/job/150331751029) | PASS: CS CSV i EN XLSX, opravy polí, partial source v1, opravená v2, export/reimport, stale 409, oba runtime clocky a znovuotevření aplikace/SQLite ve stejném OS procesu. |
| [Browser evidence](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48883721776/artifacts/16574665430) | SQLite, evidence.json, screenshots a traces; SHA256 `977e85a6fead865c3b8b77324baafd394f89a7a7d00ace0431df7e41377b3f17`. |
| W52 browser | Výslovné přemapování W61 zdroje, Confirm Working, Save, no-op import, skutečný zápas, generic Save a replay po znovuotevření aplikace. |
| W61 browser | Původní kalendář, Confirm Working, Save, no-op import, skutečný zápas, Save přes stávající match panel a replay po znovuotevření aplikace. |
| Ochrana historie | Browser porovnal původní Saved payload hash a celý zdroj; oba Runy mají disjunktní runtime identity. |
| [Saved v2](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48883721527) | W52/W61/W80 PASS: dvě uzavřené sezony, 129/147/185 revizí, skutečný Save, Restore a restart. |
| [Saved writer A/B](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48883721461) | PASS: původní W12 fixture, čtyři skutečné Save, validace nové 47. revize i fyzické historie. |

Checkpoint zahrnuje opravu popisku výslovného mapování: serverový mapping je
objekt nebo null, nikoli boolean. Preview nyní ukazuje oba věky v letech i týdnech;
W61 zdroj 20 let / 1240 týdnů je v důkazu výslovně přesazen na W52 19 let /
1024 týdnů, bez změny zdrojového profilu. Browser kontroluje také tyto skutečné
viditelné hodnoty. Při `keep_run` UI používá země zmrazeného Run hráče
z téhož serverového review. Finální stav
všech kontrol patří ke konkrétnímu headu [PR #2081](https://github.com/Jasmetk0/squash-tour-beta/pull/2081/checks).
Starší zelený checkpoint neopravňuje k merge novějšího headu. Draft skip není pass.
Ready/manual gates podle testovací politiky zůstávají povinné před merge;
celá pre-alpha release akceptace je oddělená.


## CSV CR a nejnižší podporovaný Python

CSV textový codec nadále používá reverzibilní literal escape `\s`.
Samotné CR uvnitř textu však starší CPython při writeru s LF terminátorem
nemusí uzavřít do uvozovek: podmínka ve
[CPython 3.11.0](https://github.com/python/cpython/blob/v3.11.0/Modules/_csv.c#L1108-L1116)
zahrnuje pouze znaky z `lineterminator`. Proto exporter používá standardní
CRLF terminátor; CR i LF uvnitř hodnoty zůstanou součástí jediné quoted buňky.
Source dokument, jeho otisk, provenance ani datový kontrakt se nemění.

Regrese ověřuje osm literal hodnot, včetně samotného CR následovaného výrazem,
bezpečnou jedinou buňku/záznam, přesný document round-trip a deterministický
re-export. Samostatný focused CI job spouští parserový soubor na přesném
CPython 3.11.0, tedy na deklarované spodní hranici z `pyproject.toml`.
Výsledek tohoto nového jobu i ostatních gates musí pocházet z nového headu;
zelený checkpoint 8d071dc tuto opravu ani kombinaci s #2068 nedokládá.


## Ověřený kompatibilní checkpoint a doplnění restartu

Checkpoint `b3e673c619efc99ee25f57fa9e13ed9e0e8251e6` obsahuje
buuk `8d86164a`, CSV CRLF opravu a samostatné ověření minimálního Pythonu:

| Důkaz | Skutečný výsledek |
| --- | --- |
| [CPython 3.11.0](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48897120864/job/150378407652) | 42 parserových testů PASS; ověřena přesná verze interpretu. |
| [Focused parser/domain/HTTP/SQLite](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48897120864/job/150378408014) | 259 testů PASS. |
| [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48897120872) | 183 PR-critical backend testů, 254 + 74 frontend testů, TypeScript a Vite build PASS. |
| [Chromium](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48897120864/job/150378407916) | Staging CS CSV / EN XLSX, opravy, publikace, samostatný runtime Apply a Save/replay PASS; reopen byl stále ve stejném OS procesu. |

[Akceptační review](https://github.com/Jasmetk0/squash-tour-beta/pull/2081#issuecomment-7637856748)
správně odlišilo nový ApiServer od nového OS procesu. V těchto historických
checkpointech používal runtime helper samostatný syntetický source publikovaný
přes skutečné HTTP příkazy. UI staging a runtime tedy měly samostatné vstupy;
nešlo ještě o jeden souvislý UI důkaz téhož zdroje až do zápasu.

Nový browserový průchod publikuje runtime dvojici skutečnými CS CSV gesty:
upload poškozeného řádku 4, lokalizovaný Preview, oprava výšky a výslovné
potvrzení obou hráčů. Tentýž package ID, source version a fingerprint pak
vstupují do W52 i W61 Apply; kontrolují se identity a přesné authored hodnoty.
World a prázdné Runy jsou přípravou přes skutečné HTTP příkazy. Nejde o důkaz
staršího ručního editoru ani o tvrzení, že Run byl vytvořen UI gestem.

Restart řídí parent proces: první child provede import, Apply, zápasy a Save,
řádně ukončí API/browser a skončí. Teprve poté parent spustí druhý child nad
toutéž fyzickou SQLite. Důkaz musí zaznamenat odlišné PID, nulové exit codes,
živý API thread při testu, jeho ukončení, nezměněné zdroje a celou Saved historii
obou Runů. U Saved v2 samotná shoda obálek nestačí: druhý child ověří přes
stávající repository authority také úplný materializovaný obsah každé historické
revize a parent porovná přesnou množinu ověřených ID. Druhý child provede
skutečný browser replay. Stručný `PLAYER_PACKAGE_PROCESS_PROOF` v logu spojuje
PID, výsledek kontroly historie a identitu publikovaného zdroje. Tyto podmínky jsou
asercemi nového harnessu; za vykonaný PASS se vydávají až po jeho úspěšném CI.

Doplnění zůstává v Player-owned browser harnessu; nemění produkční datový
kontrakt ani sdílený ApiServer. Akceptační driver starší ruční registry
`tools.run_manual_pair_diagnostic` zůstává ve vlastnictví samostatného
acceptance tracku. Jeho zablokovaná starší cesta se nevydává za výsledek
nového Player Package importu.

## Pokračovací řez

[Průchod přes Chromium po úpravě spouštění](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48958909135/job/150583297361)
na kódu `ba115680` ověřil přenos zdroje, oba Runy a osm uložených revizí
ve dvou procesech (PID 3315 a 3697). [Doplňující testy](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48959111483/job/150583923821)
zahrnují opětovné odeslání stejného vzorce a odmítnutí změny struktury tabulky
s nevyřešenými chybami bez zápisu. Před sloučením je nutné ověřit výsledky
na konečné verzi PR.

Navazující funkční řez: explicitně ověřené zapojení authored populací do
Runových týdenních/sportovních služeb a přidávání do běžícího Runu.
Konkrétní podporovaný rozsah musí vycházet z aktuálních autorit, bez
obcházení verzovaných capability guards a bez nové hráčské AI v tomto úkolu.

## Koordinace

ATP PR #2073 a Work #2063 dostaly vlastnický handoff. Sdílené dotyky slouží
pouze novému Player typu/version dispatch. Existující FAX/ATP šablony,
vyhrazená data #2056, import Run archivů #2055, nativní editace atributů a
hráčská AI zůstávají mimo tento PR. Příklady a testovací obsah jsou syntetické.

## Technical quality follow-up — 12 December 2026

The fully accepted historical functional checkpoint is `44451f2aaefa1b210adfe4733752452d91382f74` on buuk `8d86164a` (15/15 relevant functional workflows, 259 focused tests and a two-process Chromium/SQLite restart). SonarCloud and CodeScene remained red; their findings are not dismissed or suppressed. The Sonar annotation endpoint is unavailable to the connector; Work was asked for the actual issue details.

This follow-up isolates the XLSX transport from the typed table codec, separates archive/relationship validation, worksheet location, cell decoding and row collection, and preserves the existing D1–D5 source/Run contract. No dependency or general Package authority changes.

Independent review found an amplification gap: a small sharedStrings XML part can be referenced many times, so ZIP expanded bytes alone cannot bound the text later serialized into staging. Charge each decoded cell occurrence in UTF-8 bytes against a 64 MiB total (the existing expanded archive ceiling), including headers. Count logical header-width cells in both formats, including sparse data rows, against the existing cell limit. Export enforces the same logical cell and decoded text limits. Corrupt DEFLATE streams become document-level errors rather than escaping the parser. Duplicate-ID/order diagnostics still mark every physical row, but display at most the first 20 row positions plus the omitted count; long invalid IDs are abbreviated only in the message, not in the actual candidate. No source fingerprint or value conversion changes.

The new regressions cover the exact shared-string UTF-8 byte boundary, sparse logical-cell boundary in CSV/XLSX, actual corrupt compressed stream, bounded duplicate group diagnostics and export limit. These are new technical protections, not an assertion that any unread Sonar annotation is fixed. Final-head execution must pass before merge; the old green matrix remains historical.

### Indexed staging review and malformed JSON/identity handling

A second bounded technical change extracts pure row review from the source publication service. The physical-row index, stable-ID index and parser-issue index are constructed once per Preview instead of scanning all source rows and all parser issues for every candidate. Orphan detection uses a set of covered coordinates. The original issue order and canonical/physical row distinction are retained for valid sources; after an explicit revision, only an unambiguous original string identity can claim original row coordinates.

Two independent defects are covered by regression: non-string JSON IDs (especially lists/dicts) previously reached a set membership check in partial Preview, and a finite-looking JSON number such as 1e9999 becomes an infinite Python float even when parse_constant rejects NaN/Infinity. Preview now exposes null for invalid ID metadata while retaining the complete original candidate for repair; explicit selection of another valid independent row cannot hash or select the malformed value. Nonfinite numeric values fail during JSON inspection and the upload retains a repairable document-level error before persistence. The service still enforces the same SQLite transaction, immutable revisions, CAS, receipt and source ancestry. No product rule, source fingerprint or valid-row interpretation is changed. New real SQLite tests cover these cases and exact physical coordinates of reordered duplicate CSV rows before/after repair. No unmeasured speedup or resolution of inaccessible Sonar annotations is claimed.

### Publication and authoring responsibility review

After the `c5e47f5` checkpoint (274 focused tests, 48 exact CPython 3.11.0 parser tests, real Chromium, Cross-Run Saved and Archive Restore plus Fast CI/CodeQL passed), readable CodeScene review identified `revise_stage_fields` complexity 45, `publish_stage` 30 and `create_stage` 28. Pure input preparation now owns byte normalization, parsing, one-time source identity assignment, physical-row binding, and ordered field edits. The SQLite service keeps the detached candidate, revision CAS, existing BEGIN IMMEDIATE, source publication, and receipt write in their existing authority. Explicit publication uses an internal command, unchanged request fingerprint wire shape, distinct receipt read/validation, preview recheck and atomic write. Replayed receipt metadata must also have the original types and agree with its own immutable document and explicit selection. This does not read current live state in place of the old receipt. No new sporting rules or third-party dependency are introduced.

New actual SQLite regressions cover a late invalid edit in a multi-edit batch without any revision change, and four forms of inconsistent receipt metadata even when the envelope hash is recomputed. Existing retry after later changes, rollback after source flush, lossless field edits and partial publication tests remain required. These are technical integrity changes and specific structural refactoring, not a claim that inaccessible Sonar annotations are fixed or that all CodeScene gates pass. New-head CI is required; the earlier checkpoint is historical.

### Tabular responsibility review

The remaining table-result and literal-cell hotspots are now organized by data responsibility: typed scalar encode/decode dispatch, manifest/header validation, physical-row collection, duplicate diagnostics, canonical entity ordering and coordinate localization. The leading blank-row scan no longer repeatedly copies the remaining record list. The data format, literal escapes, error codes/order and canonical source fingerprint are intended to remain identical. A mixed CSV/XLSX regression exercises blank positions, duplicate identities, invalid order and canonical/physical ordering simultaneously. No product contract, parser limits or quality threshold changes in this slice.


### Předání V0.1 a kontrola importu

Na `e53a0d65` po změně libovolného pole zmizely i nevyřešené chyby ostatních řádků.
Dva případy reprodukuje [původní běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48958458008/job/150581864517).
Samostatný [běh po opravě](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48958587455/job/150582269719)
ověřil zachování chyby, odmítnutí publikace bez zápisu, samostatný výběr platného hráče
a následnou opravu. Dílčí editace opravuje chybu dané buňky. Hodnota mimo hlavičku
nebo jiný strukturální rozpor vyžaduje kontrolu celého dokumentu v editoru JSON
nebo opravenou tabulku. Pozice vychází z indexu při načtení tabulky včetně změny pořadí.
D1–D5, původní uložené verze a pravidla aplikace do Runu zůstávají stejné.

Při lokálním spuštění testu prohlížeče použijte Vite na `http://127.0.0.1:5173`
a API na `127.0.0.1:8000`. Volitelné porty musí být odlišné v rozsahu 1024–65535.
Kontrola dostupnosti Vite nepřijímá přesměrování. Obě fáze běží přes Python
`spawn` v samostatných procesech nad stejným souborem SQLite. Rodič ověřuje
ukončení a původ obou procesů, historii a obsah všech osmi revizí. CI pro
prohlížeč používá sdílený seznam ověřených hashů linuxových Python wheels.
Výsledky pro konkrétní commit a stav externích kontrol jsou v PR #2081.

V jednom náhledu se otisk vstupního balíčku pro návrh identit počítá až při
prvním použití jeho obsahu. Sdílejí ho vybrané řádky stejného zdroje. Mezi
požadavky se otisk nepřenáší. Další náhled znovu načte obsah a ověří jeho
verzi. Pouhé zobrazení nespotřebuje identifikátory Runu.
