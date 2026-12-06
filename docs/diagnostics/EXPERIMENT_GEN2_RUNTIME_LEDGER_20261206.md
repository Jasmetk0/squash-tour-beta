# [EXPERIMENT — DO NOT MERGE] Generace II-L: runtime stav oddělený od autentizovaného ledgeru (6. 12. 2026)

Výchozí strom: `buuk` `ca842d20095f91bc2e47e31d65a016a301a8e9e6` (merge PR #2020,
5. 12. 2026). Předchozí etapa: PR #1991 (S/F/H/X/Y), uzavřená jako
zdokumentovaný experiment. Tento dokument neschvaluje žádné produktové
pravidlo a nemění Master, AGENTS, produkční Saved formát ani definici
existujících Saved hashů. Prototyp žije výhradně v `beta_engine.experiment_gen2`
a ve **vlastním odděleném SQLite souboru**; produkční tabulky ani výchozí
cesta enginu se nemění.

## 1. Výchozí důkazy (z #1991, `5df7a29`)

| fakt | hodnota |
|---|---|
| W16 krok (next-slot + Save + 3 Inspect), A / X / Y | 394,7 / 403,6 / 395,3 s |
| podíl MatchEngine/simulace na kroku W16 | ~4 % |
| Σ logických znaků 97 Saved revizí W16 / odlišné uložené znaky | 10,6 G / 106 M |
| Save W16 | 62 s: čtení živého checkpointu 13 s, capture 11 s, flush 8,5 s, původy 6,5 s, závislosti 6 s |
| execute next-slot W16 | 60 s: `_verify_installed` 33 s, `_context` 17 s, instalace 8,6 s |

Anatomie Saved payloadu (p32c1 HEAD, 10,9 M znaků): `checkpoint.state.events`
~85 % a je **striktně append-only** (krok přidá 1 událost); `calendar_tour_authority`
~0,2 M a mění se každý krok; ostatních 10 komponent se mezi kroky nemění.

Klíčová strukturní fakta:

1. **Fingerprint checkpointu** je plochý SHA-256 kanonického JSON celého
   checkpointu. Události jsou na konci pole `events` a za nimi jsou jen
   `run_id`/`schema_version` → SHA-256 mezistav po prefixu událostí dává
   **přesně stejný fingerprint v O(Δ)** (doména to už dělá uvnitř replay scope).
2. **Saved `content_hash`** = `sha256(canonical_json(envelope))`, kde
   `payload` je uprostřed obálky a fingerprint checkpointu je v textu **před**
   událostmi. Plochý content hash nové revize je proto nutně O(H) (změřeno:
   společný prefix sousedních revizí jen 48 %).
3. Sportovní krok je čistá doménová cesta `freeze_slot` → `accept_slot`
   (`apply_global_slot(..., persist=False, native_inputs=...)` nepotřebuje DB).

## 2. Srovnání architektonických směrů

Označení: H = velikost historie (znaky událostí), Δ = přírůstek kroku,
S = velikost aktuálního sportovního stavu bez historie, N = počet revizí,
D = odlišný uložený obsah (≈ H + Σ změněných komponent).

| kritérium | A: Merkle uzly | B: append-only ledger + hash-chain + checkpointy | C: persistentní struktury s autentizovanými přírůstky | D: oddělený materializovaný runtime stav | E (zvolený): B + D + content-addressed komponenty |
|---|---|---|---|---|---|
| hot krok (teplý proces) | O(Δ log H) ověření cesty; stav se dál dekóduje | O(Δ) ověření; stav se musí odněkud vzít | O(Δ log H) | O(S + Δ), pokud je stav v paměti | **O(S + Δ)**: stav v paměti, přírůstek do ledgeru |
| explicitní Save | O(Δ log H) nových vnitřních uzlů | O(Δ) | O(Δ log H) | O(S) zápis snapshotu | **O(Δ + změněné komponenty)** |
| cold Inspect | O(D) (každý uzel jednou) | O(H) průchod řetězem | O(D) | O(S) bez důkazu původu; s důkazem O(H) | **O(D)** integrita (každý uzel/komponenta jednou) + jeden striktní dekód HEAD |
| RAM | dekódovaný stav ~ H | ~H, pokud se drží celé | sdílení mezi verzemi | S | dnes ~H (doména drží historii v checkpointu); cíl S po refaktoru domény |
| velikost SQLite | D + vnitřní uzly | D | D + vnitřní uzly | D + snapshoty | D (komponenty dedup., ledger 1× pro všechny revize a forky) |
| restore / fork | O(1) ukazatel | O(1) ukazatel na prefix | O(1) | kopie snapshotu O(S) | **O(1)** (hlavička revize odkazuje na článek ledgeru a digesty) |
| autentizace historie | kořen nad stromem | kořen = poslední článek řetězu | kořen struktury | jen snapshot, původ chybí | kořen revize = hash hlavičky vázané na článek ledgeru, digesty komponent a rodiče |
| audit celé historie | O(D) | O(H) | O(D) | nelze bez replaye | **O(D)** integrita; plný sportovní replay O(H) výpočtu volitelně |
| kompatibilita se Saved v2 | nová definice kořene | nová definice | nová | nová | logický payload **přesně rekonstruovatelný**; původní `content_hash` dopočitatelný na požádání O(H) |
| migrace | O(Σ revizí) jednou | O(Σ revizí) jednou | totéž | totéž | O(Σ revizí) jednou, každá revize ověřena bajtovou rekonstrukcí |
| riziko | složitá serializace stromu, granularita uzlů ≠ doménové události | lineární audit, náhodný přístup O(H) | velký zásah do domény i serializace | bez vazby na historii nedůvěryhodné | dvojí reprezentace (runtime vs. ledger) musí být prokazatelně svázaná |

Závěr: A a C mění hlavně granularitu fyzického hashování (to v2 rope už z
velké části dělá) a samy neodstraní dekódování/rekonstrukci stavu v každém
kroku. D bez vazby na historii by porušilo autoritu. **E kombinuje append-only
ledger doménových událostí (B), content-addressed komponenty (A na úrovni
komponent) a materializovaný runtime (D)**, protože data ukazují, že historie
je právě append-only sekvence událostí checkpointu a zbytek payloadu je malý
nebo neměnný.

## 3. Zvolený návrh E: „Gen II-L“

Fyzicky (oddělený SQLite soubor, formát `g2.ledger.v1`):

- `g2_entries(run_id, link, parent_link, seq, entry_digest, body)` — jedna
  událost checkpointu = přesný kanonický text, `entry_digest = sha256(body)`,
  `link = sha256("g2.link.v1" ‖ run_id ‖ parent_link ‖ seq ‖ entry_digest)`.
  Strom článků (fork = jiný potomek téhož článku), sdílený všemi revizemi a
  branchemi Runu.
- `g2_blobs(run_id, digest, body)` — kanonický text každé jiné komponenty
  (`branch`, `run`, 11 komponent obsahu, rám checkpointu bez událostí);
  nezměněná komponenta se neukládá znovu.
- `g2_revisions(run_id, revision_id, …, header, root)` — kanonická hlavička:
  identita revize (id, branch, sequence, rodič, kind, change_summary,
  payload_schema_version), **kořen rodiče**, digesty komponent, fingerprint
  checkpointu, `ledger.link` a `ledger.length`. `root = sha256(header)`.
- `g2_branches(run_id, branch_id, head_revision_id, head_root)`.
- `g2_draft(run_id, branch_id, base_root, seq, link, delta)` — Working/Recovery
  Draft jako hash-řetězený žurnál přírůstků (O(Δ) na krok).

Runtime (v paměti procesu): dekódované doménové vstupy kroku (checkpoint,
Tour autorita, svět, zdraví, lifecycle, zdroj prospectů), ověřený článek
ledgeru a kořen HEAD, dlouhodobý replay scope s mezistavem fingerprintu.

## 4. Důkazní model

**Autoritativní** jsou skutečné bajty v SQLite: těla událostí, těla komponent,
hlavičky revizí a ukazatele branchí. Žádný uložený hash, kořen ani příznak
„ověřeno“ není autoritou sám o sobě; každý se přepočítává z bajtů, kterým
odpovídá.

| otázka | odpověď v Gen II-L |
|---|---|
| vznik kořene | `root = sha256(canonical(header))`; hlavička váže digesty všech komponent, článek ledgeru (který tranzitivně váže všechny předchozí události) a kořen rodičovské revize |
| vazba přírůstku na rodiče | nový článek = `sha256(… ‖ parent_link ‖ seq ‖ sha256(body))`; `parent_link` musí být článek, který tento proces ověřil z bajtů, nebo se ověří celý řetěz |
| ověření uložených bajtů | každé čtené tělo se re-hashuje; článek se přepočítá; hlavička se re-hashuje a porovná s kořenem branche/potomka |
| správnost runtime stavu | runtime vzniká jen striktním dekódem ověřených bajtů (stejné produkční validátory); fingerprint checkpointu se přepočítá z ověřených těl událostí a musí se rovnat fingerprintu v hlavičce; volitelný audit přepočítá i původní Saved `content_hash` všech revizí |
| kdy plná validace | cold open procesu (každý odlišný uzel/komponenta jednou, O(D)); po zjištění cizího zápisu (`PRAGMA data_version` se změnil) ; explicitní audit |
| invalidace důkazů | důkazy existují jen v paměti procesu, klíčované identitou ověřených bajtů; cizí commit (jiné spojení) → zahodit runtime a ověřit znovu; nic se neperzistuje jako „ověřeno“ |
| poškození uzlu, který krok nepotřebuje | **uvnitř teplého procesu se neodhalí dřív než při dalším cold open/auditu**, pokud poškození nepřišlo commitem přes SQLite (pak ho zachytí `data_version`). Dnešní engine poškozenou starou revizi odhalí při každém cold čtení lineage. → **potenciální změna kontraktu (K-3)** |
| pád / přerušený zápis | Save je jedna SQLite transakce (`BEGIN IMMEDIATE`): články + bloby + revize + ukazatel branche + vyprázdnění žurnálu draftu, nebo nic. Žurnál draftu je hash-řetězený; neúplný/poškozený konec žurnálu se odmítne (Recovery Draft se nabídne jen v ověřené délce) |
| cizí/podvržený Run/Branch | `run_id` je součástí každého článku a hlavičky; články/bloby se hledají jen v rámci Runu; branch musí ukazovat na revizi téhož Runu a branche (nebo deklarovaného forku) |

Garance podle hranice:

- **uvnitř jedné transakce:** čtení vidí konzistentní snapshot; Save ověří, že
  ukazatel branche a kořen HEAD jsou ty, ze kterých runtime vychází
  (optimistická kontrola), a přírůstek se ověří z bajtů před commitem;
- **mezi transakcemi v témž procesu:** platí ověření z dřívějších transakcí,
  pokud `PRAGMA data_version` nezaznamenal cizí commit a hlavička HEAD je
  bajtově stejná; jinak plné ověření;
- **po restartu:** žádná důvěra; cold open ověří vše dosažitelné z ukazatele
  branche (O(D)) a znovu dekóduje runtime.

## 5. Prototyp (vertikální průřez)

Kód: `src/beta_engine/experiment_gen2/` (`ledger.py`, `migrate.py`, `runtime.py`),
skripty `scripts/experiment_gen2_slice.py`, `experiment_gen2_tamper.py`,
`experiment_gen2_bench.sh`, `experiment_gen2_report.py`, testy
`tests/experiment_gen2/`. Žádný produkční modul prototyp neimportuje.

Skutečně provedené kroky (každá fáze je samostatný proces):

1. **Načtení autentizovaného Runu:** produkční fixture se otevře jen pro čtení;
   každá revize se materializuje produkčním v2 autentizátorem.
2. **Alternativní reprezentace (migrace):** revize se rozloží na ledger událostí,
   komponenty a hlavičky. Přijme se jen tehdy, když
   - složený text payloadu se bajtově rovná produkčnímu;
   - streamovaný původní `content_hash` se rovná uloženému;
   - (u p32) se s ním shoduje i produkční `saved_revision_content_hash`.
3. **Skutečná sportovní operace:** `next-slot` produkční doménovou cestou
   `prepare_global_slot` → `accept_slot` → `apply_global_slot(persist=False)`,
   tytéž guardy jako `_prepare_from_context` pro `next-slot`, tentýž preview
   fingerprint a receipt.
4. **Explicitní Save:** jedna transakce `BEGIN IMMEDIATE` s optimistickou
   kontrolou ukazatele branche. Ověří skutečné bajty rodičovského článku
   ledgeru, vloží Δ události, Tour komponentu a hlavičku, přesune ukazatel,
   smaže žurnál draftu a před COMMIT znovu přečte a re-hashuje vše, co zapsala.
5. **Autentizace přírůstku:** nový článek = hash(rodičovský článek, pozice,
   sha256(tělo)). Fingerprint checkpointu se počítá SHA-256 mezistavem v O(Δ)
   a musí se rovnat fingerprintu, který nezávisle spočítala doména.
6. **Zápis do SQLite:** vlastní soubor prototypu.
7. **Konec procesu.**
8. **Nový proces a obnovení:** cold open ověří vše dosažitelné z ukazatele
   branche (každý odlišný uzel jednou), dekóduje HEAD striktními produkčními
   dekodéry a provede úplný sportovní fold HEAD (`verify_competition_payload`).
   Neuložený draft se obnoví jen přehráním žurnálovaných příkazů a shodou
   jejich výsledků.
9. **Inspect:** produkční `_inspection_from_context` nad hodnotami runtime +
   `save_projection_fingerprint` streamovaný z ledgeru.
10. **Restore:** nová revize kind `branch_restore` s produkčním `change_summary`;
    runtime vznikne novým ověřeným dekódem cíle (včetně sportovního foldu).
11. **Další skutečná operace** z obnoveného stavu: ledger se v daném článku
    větví, prefix se sdílí.

**Nepodporované cesty** (prototyp je odmítne jako `G2Unsupported`, nic
neemuluje):

- všechny ostatní příkazy Tour (transition, season-transition, play,
  create-edition, …);
- forky branchí;
- native fork runtime;
- Full Simulation;
- veřejné/Viewer projekce mimo Tour Inspect;
- více Runů v jednom procesu.

Fixture proto vznikají skutečným produkčním Restore na revizi uvnitř týdne,
odkud je dostupný `next-slot`.

### 5.0 Ekvivalence s referenčním enginem

| fixture | revize | příkazy | výsledky | Inspect pohledy | Saved `content_hash` | Restore |
|---|---|---|---|---|---|---|
| p32c1-r23 (32 hráčů) | 28 → 32 | 3× next-slot + Restore | identické | identické (vč. `save_projection_fingerprint`) | všech 32 revizí identických | identický `content_hash` revize Restore |
| W16 (1 040 hráčů, vstup `41755a18…`) | 97 → 99 | 2× next-slot přes restart | identické | identické | všech 99 revizí identických | — (viz níže) |

Každá fáze je samostatný proces:

- A: cold open, krok, Save, konec;
- B: cold open, krok/Restore, Save, konec;
- C: cold open, audit všech hashů.

Jediné odchylky jsou fyzické a hlásí se zvlášť: `draft_version` (vlastní čítač
prototypu) a fyzické tabulky. Kořeny revizí prototypu jsou experimentálně
nové (K-1). Původní `content_hash`, fingerprint checkpointu, fingerprint Tour,
preview fingerprint a `save_projection_fingerprint` zůstávají **identické**.

**Produkční nález (W16):** produkční Restore na W16 (98 revizí) byl ve 15GB
kontejneru ukončen OOM killerem při 13,9 GB RSS, i jako jediná operace v
čerstvém procesu. Jednoprocesová reference (Inspect → krok → Save → Restore)
skončila stejně. Restore je proto na W16 v referenci neověřitelný; ekvivalence
Restore je doložena na p32. Nález patří agentovi produkčních optimalizací;
zde se neopravuje.

### 5.1 Tamper / recovery matice (p32c1-r23, 20 případů ve 12 kategoriích: 20/20)

`scripts/experiment_gen2_tamper.py`. Každý případ běží na vlastní kopii čerstvě
importovaného úložiště. Pády jsou skutečné smrti procesu (`os._exit` v
potomkovi na pojmenovaném místě). Výsledek: `$S/g2/tamper-p32c1-r23.json`.

| # | kategorie | případ | výsledek |
|---|---|---|---|
| 1 | změněný historický uzel | bajt v události seq 1 (krok ji nepotřebuje) | odmítnuto při cold open: `Ledger entry … does not authenticate` |
| 2 | chybějící uzel | smazaná komponenta, na kterou odkazuje jen **stará** revize | odmítnuto: `Component … is missing` |
| 3 | podvržená delta | poslední událost změněna (`current_form`+1) a **všechny** hashe/články/kořeny/Tour vazba přepočítány | integrity-only open: **přijato** (K-7); open se sportovním foldem: **odmítnuto** (`Native sporting week differs from genuine match counts/development`) |
| 4 | neplatný hash | sloupec `entry_digest`; sloupec `root` při nezměněné hlavičce | odmítnuto (obojí) |
| 5 | podvržený rodič | HEAD přepodepsán s `parent_root` prarodiče | odmítnuto: kořen rodiče nesouhlasí |
| 6 | cizí Run/Branch | řádky přepsané na jiný `run_id`; ukazatel `branch-2` na revizi `branch` | odmítnuto (obojí) |
| 7 | poškozený runtime podklad | rám checkpointu; tělo žurnálu draftu | odmítnuto; HEAD zůstal nedotčen a draft se nenabídl |
| 8 | runtime vs. historie | fingerprint v hlavičce ≠ události; Tour s jiným `checkpoint_fingerprint` (validně hashovaná); žurnál tvrdí jiný výsledek než replay | odmítnuto (všechny tři) |
| 9 | přerušený Save | smrt procesu před COMMIT a po zápisu článků | HEAD beze změny; draft obnoven replayem; nový Save dá **původní** `content_hash` reference |
| 10 | opakovaný Save | druhý Save; přesný retry příkazu; souběžný zastaralý writer | „Nothing to Save“; retry vrátí receipt (idempotence); zastaralý writer: cizí commit zjištěn (`data_version`) → přenačtení, jeho Save odmítnut |
| 11 | rollback | chyba po zápisu revize před COMMIT | úložiště beze změny, runtime drží draft, opakovaný Save dá původní hash |
| 12 | restart uprostřed operace | smrt uvnitř zápisu draftu; konec procesu s neuloženým draftem | bez draftu a HEAD beze změny, re-execute = reference; draft obnoven replayem a Save = reference |

## 6. Rozdíly proti současným kontraktům (každý = samostatné rozhodnutí vlastníka)

- **K-1 Autentizační kořen.** Kořen revize prototypu je `sha256(hlavička)` se
  strukturovanými digesty, ne plochý Saved `content_hash`. Původní hash je
  z prototypu přesně dopočitatelný (logický payload je bajtově identický).
  Prototyp ho ověřuje při migraci a auditu; na hot path Save se nepočítá.
- **K-2 Fyzický formát.** Oddělený soubor, ledger událostí a bloby nejsou
  produkční Saved v2. Produkční formát se nemění.
- **K-3 Okamžik odhalení poškození staré historie.**
  - Cold open ověří všechny uzly dosažitelné z branche (tedy i staré).
  - V teplém procesu se mezi kroky staré uzly znovu nehashují. Cizí commit
    přes SQLite zachytí `PRAGMA data_version` (plné znovuověření); změnu bajtů
    souboru mimo SQLite odhalí až další cold open nebo audit.
  - Dnešní engine re-autentizuje lineage při každém cold čtení v každém
    požadavku.
- **K-4 Working/Recovery Draft.** Prototyp ukládá žurnál příkazů s digesty
  výsledků; recovery je přehrává deterministicky. Dnešní engine persistuje
  plné živé řádky.
- **K-5 Rozsah sémantického ověření.**
  - Cold open dělá úplný sportovní/Tour fold jen pro **HEAD** (a pro cíl Restore).
  - Starší revize jsou ověřené integritně a jejich checkpoint je ověřeným
    prefixem ledgeru HEAD. Jejich ostatní komponenty se sémanticky neověřují,
    dokud se nestanou runtime stavem (Restore).
  - Dnešní lineage validátor foldovuje všechny revize (s memo prefixů).
- **K-6 `save_projection_fingerprint`.** Je to plochý hash celého pracovního
  payloadu s měnícím se prefixem, takže je O(H) na každý Inspect i v prototypu
  (měřeno zvlášť). Řádová změna by vyžadovala nahradit ho strukturovaným
  kořenem, což je změna veřejné projekce.
- **K-7 Integrita vs. padělání.** Hash-chain bez tajného klíče chrání proti
  poškození a nekonzistentním zápisům, **ne** proti útočníkovi, který přepočítá
  všechny hashe. To stejně platí pro dnešní `content_hash`. Proti takovému
  padělku chrání sportovní fold (tamper případ „forged delta re-signed“). Bez
  foldu (integrity-only open) by se padělek přijal. Klíčovaný MAC nebo podpis
  by fold na cold open nahradil jen po rozhodnutí vlastníka o správě klíčů.

## 7. Plán migrace a kompatibility (návrh, nic z toho není schváleno)

1. **Dual-write (stín).** Produkce zůstává autoritou. Po každém produkčním Save
   se revize importuje do Gen II-L a porovná se bajtová rekonstrukce i
   `content_hash` (přesně to dělá `migrate.py`). Rozdíl = alarm, ne chyba
   uživatele.
2. **Stínové čtení.** Inspect/next-slot se počítají oběma cestami a porovnají
   (jako `phase`). Měří se pokrytí podporovaných příkazů.
3. **Rozšíření příkazů** (transition, play, …) a fork/native-fork. Ledger lze
   rozšířit i na append-only seznamy `player_lifecycle.states` a
   `player_health_state.states`, které rostou po týdnech.
4. **Přepnutí autority** jen po rozhodnutí vlastníka o K-1 až K-7. Export do
   Saved v2 zůstává dostupný (bajtově přesná rekonstrukce), takže existující
   Runy a jejich hashe zůstávají ověřitelné.
5. **Historické Runy se nepřepisují ani nepřepodepisují**; migrace je jen
   čtení plus nový soubor.

## 8. Rizika a podmínky produkční integrace

- **Dvojí reprezentace.** Runtime a ledger musí zůstat svázané; prototyp to
  vynucuje fingerprintem z bajtů, kanonickým round-tripem a foldem při open.
- **Pokrytí příkazů.** Prototyp umí jen `next-slot`/`next-match`; každý další
  příkaz musí mít vlastní přírůstkovou cestu nebo poctivý O(H) fallback.
- **RAM.** Doména dál drží celou historii checkpointu v paměti (O(H)).
  Ohraničení RAM na potřebná data vyžaduje refaktor domény, aby krok nečetl
  celé `events`. Prototyp to neřeší.
- **Determinismus recovery.** Recovery přehráním příkazů spoléhá na
  determinismus simulace, stejně jako produkční ověřovací replay.
- **Souběh.** Prototyp je jednoprocesový runtime na branch; více procesů hlídá
  jen optimisticky (`data_version`, kontrola ukazatele).
- **Podmínky integrace:**
  - schválení K-1 až K-7 vlastníkem;
  - celý gate (HTTP/SQLite/restart/rollback/fork) proti Gen II-L;
  - pokrytí všech příkazů;
  - stínový provoz bez rozdílu na reálných Runech;
  - měření RAM po refaktoru domény.
