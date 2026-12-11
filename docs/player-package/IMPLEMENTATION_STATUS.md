# Player Package V0.1 — implementace a pokračování

## Schválený rozsah

Platí [kontrakt V0.1, D1–D5](PLAYER_PACKAGE_V1_PROPOSAL.md), schválený Radimem
11. 12. 2026. Větev `feat/player-package-import-20261211`, jeden
[PR #2081](https://github.com/Jasmetk0/squash-tour-beta/pull/2081).
Výchozí audit `b23afeb8f98c57fa02907094b2f16fa046cfddc5`; integrovaný buuk
`8d86164a658bda191a5a1391fe7c390316a2f3cc` včetně Saved identity #2065 a rosteru #2068.
PR vznikl jako Draft; pro finální gates podle testovací politiky je Ready.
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
| [Player Chromium / HTTP / SQLite](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48883721776/job/150331751029) | PASS: CS CSV i EN XLSX, opravy polí, partial source v1, opravená v2, export/reimport, stale 409, oba runtime clocky a fyzický restart. |
| [Browser evidence](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48883721776/artifacts/16574665430) | SQLite, evidence.json, screenshots a traces; SHA256 `977e85a6fead865c3b8b77324baafd394f89a7a7d00ace0431df7e41377b3f17`. |
| W52 browser | Výslovné přemapování W61 zdroje, Confirm Working, Save, no-op import, skutečný zápas, generic Save a replay po restartu. |
| W61 browser | Původní kalendář, Confirm Working, Save, no-op import, skutečný zápas, Save přes stávající match panel a replay po restartu. |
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


## Pokračovací řez

Nejbližší řez: ověřit CSV CR regresi na Python 3.11.0 a dokončit všechny
relevantní review gates na headu, který obsahuje aktuální buuk i tuto opravu.
Skutečný průchod CSV/XLSX → oprava → source → nezávislé Runy → Working →
explicitní Save → zápas → Save → restart je doložen výše. Teprve kompletní
finální-head kontroly umožní handoff Radimovi k merge.

Navazující funkční řez: explicitně ověřené zapojení authored populací do
Runových týdenních/sportovních služeb a přidávání do běžícího Runu.
Konkrétní podporovaný rozsah musí vycházet z aktuálních autorit, bez
obcházení verzovaných capability guards a bez nové hráčské AI v tomto úkolu.

## Koordinace

ATP PR #2073 a Work #2063 dostaly vlastnický handoff. Sdílené dotyky slouží
pouze novému Player typu/version dispatch. Existující FAX/ATP šablony,
vyhrazená data #2056, import Run archivů #2055, nativní editace atributů a
hráčská AI zůstávají mimo tento PR. Příklady a testovací obsah jsou syntetické.
