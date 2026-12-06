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

## 5. Rozdíly proti současným kontraktům (každý = rozhodnutí vlastníka)

- **K-1** Autentizační kořen revize prototypu je `sha256(hlavička)` se
  strukturovanými digesty, ne plochý Saved `content_hash`. Původní hash je
  z prototypu přesně dopočitatelný (logický payload je bajtově identický) a
  prototyp ho v auditu/migraci ověřuje; na hot path Save se nepočítá.
- **K-2** Fyzický formát (oddělený soubor, ledger událostí, bloby) není
  produkční Saved v2. Produkční formát se nemění.
- **K-3** Okamžik odhalení poškození staré historie: v teplém procesu se
  necommitnutá cizí změna souboru mimo SQLite (např. ruční zápis bajtů do
  souboru za běhu) neodhalí dřív než při cold open/auditu.
- **K-4** Working Draft prototypu je žurnál přírůstků místo plného živého
  řádku checkpointu.
