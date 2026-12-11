# Player Package V0.1 — implementace a pokračování

## Schválený rozsah

Platí [kontrakt V0.1, D1–D5](PLAYER_PACKAGE_V1_PROPOSAL.md), schválený Radimem
11. 12. 2026. Větev `feat/player-package-import-20261211`, jeden
[draft PR #2081](https://github.com/Jasmetk0/squash-tour-beta/pull/2081).
Výchozí audit `b23afeb8f98c57fa02907094b2f16fa046cfddc5`; integrovaný buuk
`3757ea4f20561f2f09daec4d4172f3167d7e3bae` včetně opravy Saved identity #2065.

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

Ověřený funkční checkpoint `dfec6de5c7cffb521c53d6edaf23bfdd1f58dc03`:

| Důkaz | Skutečný výsledek |
| --- | --- |
| [Frontend CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48880600727/job/150320915175) | 254 critical + 74 changed testů; TypeScript a Vite build PASS. |
| [Player Chromium / HTTP / SQLite](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48880600753/job/150320824373) | PASS: CS CSV i EN XLSX, partial source v1, opravená v2, export/reimport, skutečný stale409, oba runtime clocky a fyzický restart. |
| [Browser evidence](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48880600753/artifacts/16571392830) | SQLite, evidence.json, screenshots a traces; artifact SHA256 `3e16b40acf3d7d7ee05750927c2362851c7e668dacb5ad26bab69d5df478bce5`. |
| W52 browser | Výslovné přemapování W61 zdroje, Confirm Working, Save, no-op import, skutečný zápas, generic Save a replay po restartu. |
| W61 browser | Původní kalendář, Confirm Working, Save, no-op import, skutečný zápas, Save přes stávající match panel a replay po restartu. |
| Ochrana historie | Browser porovnal původní Saved payload hash a celý zdroj; oba Runy mají disjunktní runtime identity. |
| Samostatný API soubor | Oprava testovacího čtení Saved obsahu z metadata-only Save DTO na skutečný repository Saved read; závěrečný běh sleduje aktuální head PR. |

Následná kontrola opravila popisek výslovného mapování: serverový mapping je
objekt nebo null, nikoli boolean. Preview nyní ukazuje oba věky v letech i týdnech;
W61 zdroj 20 let / 1240 týdnů je v důkazu výslovně přesazen na W52 19 let /
1024 týdnů, bez změny zdrojového profilu. Browser kontroluje také tyto skutečné
viditelné hodnoty. Při `keep_run` UI používá země zmrazeného Run hráče
z téhož serverového review. Finální stav
všech kontrol patří ke konkrétnímu headu [PR #2081](https://github.com/Jasmetk0/squash-tour-beta/pull/2081/checks).
Starší zelený checkpoint neopravňuje k merge novějšího headu. Draft skip není pass.
Ready/manual gates podle testovací politiky zůstávají povinné před merge;
celá pre-alpha release akceptace je oddělená.


## Pokračovací řez

Nejbližší řez: dokončit finální-head API regresi a relevantní review gates.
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
