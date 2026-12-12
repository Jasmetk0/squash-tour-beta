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

### 5.2 Škálování podle délky historie

![Čas a RAM vůči délce historie](experiment_gen2_scaling_20261206.png)

Data: `experiment_gen2_scaling_20261206.json`; surové výstupy (časy, RAM, čítače, všechny kontroly ekvivalence a tamper matice z finálního commitu, bez velkých pohledů) jsou v `experiment_gen2_raw_results_20261206.json`; graf a souhrn vytváří
`scripts/experiment_gen2_report.py`. Fixture s N = 50/100/150 vznikly z
p32c1-r23 skutečnými cykly produkčního Restore a `next-slot` (`grow`).
HEAD mají proto stejně velký (~8 M znaků), historie roste počtem revizí. W16
má HEAD ~28× větší a v grafu je oddělený čtvercem, není bodem téže křivky.

**Reference** (produkční engine přes HTTP na kopii DB):

| fixture | N | HEAD | DB | cold Inspect | execute | Save | Inspect po Save | Restore | peak RSS |
|---|---|---|---|---|---|---|---|---|---|
| p32c1-r23 | 28 | 8 M | 34,0 MB | 26,3 s | 4,36 s | 2,63 s | 1,31 s | 13,4 s | 1 376 MiB |
| n50 | 50 | 8 M | 57,3 MB | 48,5 s | 4,14 s | 2,80 s | 1,30 s | 13,6 s | 2 334 MiB |
| n100 | 100 | 8 M | 122,2 MB | 103,1 s | 5,05 s | 4,07 s | 1,97 s | 15,2 s | 4 494 MiB |
| n150 | 150 | 8 M | 187,0 MB | 165,2 s | 6,31 s | 4,37 s | 2,06 s | 15,4 s | 6 495 MiB |
| W16 | 97 | 223 M | 533 MB | 214,1 s | 275,0 s¹ | 336,9 s¹ | 203,7 s¹ | OOM | 6 929 MiB |

¹ W16 reference ran **one process per operation**, because a single process
was OOM-killed at 13.9 GB. Each W16 figure therefore includes a cold
authentication and is not a warm time. The warm W16 reference from #1991 is
execute ~60–80 s and Save 62 s. The W16 reference ran without Restore (see 5.0)
and partly alongside the tamper matrix and the `grow` builds.

**Prototyp Gen II-L** (každá fáze vlastní proces; open = cold open z disku):

| fixture | import (1×) | open integrita / + fold | Inspect | execute | Save | Restore | peak / držené RSS | hashováno při open | hashováno Save | úložiště |
|---|---|---|---|---|---|---|---|---|---|---|
| p32c1-r23 | 6,7 s | 0,86 / 2,32 s | 0,28 s | 0,49 s | 0,024 s | 3,13 s | 250 / 190 MiB | 19 MiB | 3 MiB | 14 MiB |
| n50 | 13,2 s | 1,15 / 2,48 s | 0,28 s | 0,62 s | 0,022 s | 2,66 s | 253 / 194 MiB | 50 MiB | 3 MiB | 46 MiB |
| n100 | 31,7 s | 1,14 / 2,38 s | 0,27 s | 0,76 s | 0,028 s | 2,77 s | 258 / 199 MiB | 122 MiB | 3 MiB | 118 MiB |
| n150 | 46,6 s | 1,32 / 2,60 s | 0,26 s | 0,51 s | 0,020 s | 2,70 s | 263 / 204 MiB | 194 MiB | 3 MiB | 190 MiB |
| W16 | 322,8 s² | 21,8 / 72,3 s | 1,02 s | 1,84 s³ | 0,18 s | — | 3 940 / 1 940 MiB | 674 MiB | 24 MiB | 675 MiB |

² `import --fast` skips the extra call to the production
`saved_revision_content_hash`. The byte-exact reconstruction and the compat
`content_hash` are still checked for every revision.

³ W16 phase B (after a restart): 1.26 s. The W16 cold open within phases A/B/C
took 79.5 / 80.5 / 85.3 s, i.e. open with fold.

`save_projection_fingerprint` is measured separately (K-6):
- p32/n*: 0.018–0.019 s on an 8 M-char payload.
- W16: `None` in both engines (`run_prospect_source` is present), so the
  0.06 s is only the early return.

Rovnost hodnot je u všech fixture součástí 20/20 (p32, n*) resp. 17/17 (W16)
kontrol ekvivalence. Ve všech fázích nevznikl rozdíl.

**Interpretace.**

- Reference roste s N:
  - cold Inspect 26 → 165 s, přibližně lineárně;
  - peak RSS 1,4 → 6,5 GB.
- Prototyp je na restore-loop fixture plochý:
  - open + fold ~2,5 s;
  - krok ~0,5 s;
  - Save ~0,02 s;
  - RSS ~250 MiB.
- Krok a Save prototypu závisí na Δ a HEAD, ne na N.
- Hashované bajty při cold open rostou s počtem **odlišných** uložených bajtů
  (19 → 194 MiB). Každý uzel se hashuje jednou, nikdy N× (O(D), ne O(N·H)).
  Čas open zůstává 1–2,6 s.

**Nález – velikost úložiště a W16.**

- Prototyp není automaticky menší:
  - p32: 14 MiB proti 34 MB;
  - n150: 190 MiB proti 187 MB, protože restore smyčky dávají každé revizi
    vlastní Tour blob;
  - W16: 675 MiB proti 533 MB.
- HEAD W16 má jen **42 událostí** v ledgeru. Jeho 223 M znaků tvoří hlavně
  komponenty. Celkem 166 celých komponentních blobů zabírá 505 MB, hlavně
  `player_lifecycle` / `player_health_state`. Jejich seznam `states` roste po
  týdnech a každá změna znamená nový celý blob.
- Na W16 proto zbývají O(HEAD) náklady:
  - integritní open 21,8 s (674 MiB hashováno);
  - sportovní fold 50 s;
  - držené RSS 1,9 GB.
- Další krok návrhu je převést i tyto rostoucí seznamy na ledger nebo
  chunkované bloby (oddíl 7, bod 3). Bez toho na velkých Runech neplatí cíl
  „úložiště a cold open úměrné přírůstku“.

**Omezení měření.**

- Fixture n50–n150 mají omezené H (stejný HEAD). Prokazují škálování s počtem
  revizí, ne s délkou sezóny.
- W16 je jediný bod velkého HEAD.
- Operace Restore je na W16 neověřená (OOM reference).
- RSS prototypu na W16 (peak 3,9 GB) ukazuje, že RAM je ohraničená jen tam,
  kde je malý HEAD. Doména drží celý stav HEAD v paměti (oddíl 8).

**Reprodukce** (`S` = scratch adresář, `PY` = interpret s `PYTHONPATH=src`):

```bash
scripts/experiment_gen2_bench.sh "$PY" "$S/g2/bench" "$S/g2/fx/p32c1-r23.sqlite" "$S/g2/fx/n50.sqlite" "$S/g2/fx/n100.sqlite" "$S/g2/fx/n150.sqlite"
```

```bash
"$PY" scripts/experiment_gen2_slice.py reference "$S/g2/fx/w16.sqlite" "$S/g2/bench/w16" --steps 2 --isolated --no-restore
```

```bash
FAST_IMPORT=1 scripts/experiment_gen2_bench.sh "$PY" "$S/g2/bench" "$S/g2/fx/w16.sqlite"   # reference.json already exists, so it is not rerun
```

```bash
"$PY" scripts/experiment_gen2_tamper.py "$S/g2/fx/p32c1-r23.sqlite" "$S/g2/tamper"
```

```bash
"$PY" scripts/experiment_gen2_report.py summary.json "$S/g2/bench/"* --chart scaling.png
```

Fixture n* vznikají příkazem
`experiment_gen2_slice.py grow SRC OUT --cycles K` z p32c1-r23.

### 5.3 Stav: není produkčně použitelné

Doloženo:

- bajtová a hashová ekvivalence se všemi revizemi;
- výsledky, pohledy, Restore a restart na p32;
- 20/20 tamper/recovery případů;
- O(Δ) krok a Save nezávislé na N.

Nedoloženo:

- pokrytí ostatních příkazů (transition, play, fork…);
- Restore na W16;
- ohraničená RAM pro velký HEAD;
- O(Δ) úložiště pro rostoucí komponenty;
- vícenásobné procesy.

Nedoložené je také schválení K-1 až K-7. Prototyp je proto **experiment**, ne
kandidát na sloučení.

> **Aktualizace (fáze 5, Gen II-L2):** pokrytí příkazů celé sezóny včetně
> Week/Season Transition, Restore, vícenásobné procesy, O(Δ) úložiště pro
> rostoucí komponenty a omezení RAM (vyřazení detailu zápasů) jsou nově
> doložené nebo částečně doložené v
> `EXPERIMENT_GEN2_PHASE5_SCALABLE_BACKEND_20261206.md` (nové odchylky
> K-8 až K-11 tamtéž). Fork a nativní Full Simulation zůstávají nedoložené.
> Tento dokument a jeho čísla zůstávají beze změny jako původní baseline.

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
