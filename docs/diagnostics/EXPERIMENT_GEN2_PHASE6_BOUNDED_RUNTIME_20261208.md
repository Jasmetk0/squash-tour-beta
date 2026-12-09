# [EXPERIMENT — DO NOT MERGE] Generace II — fáze 6: omezený runtime a nativní Full Simulation (8. 12. 2026)

Experimentální návrh v Draft PR #2031 (větev
`experiment/gen2-runtime-ledger-20261206`, báze `buuk` `ca842d20`). Nic z toho
není schválený kontrakt. Master, AGENTS, `buuk`, ATP rešerše a větve jiných
agentů zůstaly beze změny. Všechny změny chování jsou za opt-in přepínači;
baseline Gen I, II-L a II-L2 jsou dál reprodukovatelné beze změny příkazů.

## Shrnutí

- **Noční matice 47703507868**: selhání byla skutečná chyba prototypu
  (Restore kopíroval cílové řádky Run/Branch), ne harness. Opraveno
  (K-12), p32/p128 OK.
- **RAM**: neomezený růst přes reopeny způsoboval `gc.freeze` (zmrazený
  odpad). Opraveno; kroky 60 týdnů drží ≈ 1,1 GB místo 3,7 GB.
  Fragmentace po špičce dekódování se řeší alokátorem (malloc + trim).
- **Aktuální stav vs. historie**: teplý krok L3 pracuje jen se změněnými
  prvky (validace s přesnou produkční sémantikou, fingerprinty, serializace,
  payload). 32 hráčů, 60 týdnů: kroky 190 s proti 952 s v L2, poslední
  čtvrtina 4,0 s proti 30,9 s na týden; všechny varianty dávají bajtově
  shodný ledger.
- **Funkčnost**: re-hydratace detailu, ledger fork s izolací ukazatelů,
  nativní Full Simulation (produkční plánovač, ovládání, restart po pádu),
  Restore na libovolnou podporovanou hranici s pokračováním. Vše ověřeno
  skripty.
- **Cold open** zůstává O(H). Opt-in K-17 (klíčovaná atestace,
  **neschválená změna modelu důvěry**) odstraní sportovní fold: reopeny
  −56 %, 60 týdnů end-to-end 463 s proti 1 426 s.
- **Realistická zátěž** (až 256 hráčů a 224 zápasů týdně): režie runtime
  klesla na 0,4–0,6× L2, ale dominují simulace zápasů, cold open a růst
  úložiště detailem (≈ 0,7 MB na zápas). To jsou tři strukturální
  překážky pro cíl 50 sezón; doporučení v §7.3.

## 1. Noční matice 47703507868: co selhalo a proč

Selhaly lanes `ledger-small 32` a `ledger-small 128`. Ve všech případech šlo
o kontroly po Restore:

- `content_hash:restore`;
- `view:restored` (`save_projection_fingerprint`);
- `content_hash:g2-after-restore`;
- `history:all_content_hashes`.

Klasifikace: **skutečná chyba prototypu**, ne harness ani produkce.

Produkční Restore nepřebírá cílovou revizi doslova. Řádky Run/Branch bere
z aktuální HEAD:

- `run_calendar` je aktuální hodiny;
- `run_calendar_content_origin` je historický kalendář cíle jen u populace
  `initial_world_state.v2`;
- hodiny, které nejsou kompatibilní, Restore odmítne;
- přenáší se důkaz o uzavření sezóny.

Prototyp kopíroval cílové řádky. Starší fixtures měly populaci v1, a proto
chyba dřív neprojevila.

Oprava je v commitu `a5f63a4` (`experiment_gen2/restore_rules.py`, odchylka
K-12). Ověřeno na současné hlavě:

- p32: řezy A/B/C mají 7, 15 a 3 kontroly, všechny OK;
- p128: řezy A/B/C mají 7, 15 a 3 kontroly, všechny OK;
- L2 Restore dává stejný `content_hash` jako produkce (p32 `77637a49…`,
  p128 `9ce80632…`; `scripts/experiment_gen2_restore_check.py`).

## 2. Gen II-L3: co je nové (vše opt-in)

| přepínač | účinek |
|---|---|
| `G2_SHARE=1` | při cold open sdílení hodnot (`intern.share_values`): jedna instance na rovnou hluboce neměnnou hodnotu, tabulka žije jen po dobu jednoho průchodu |
| `G2_INCR=1` | inkrementální validace Tour (jen nové/změněné prvky plnou validací) a Saved lifecycle/health loadery obsloužené z historie runtime |
| `G2_EVICT_TEXT=1` | autentizované texty vyřazených událostí opustí RAM (pracovní i HEAD kopie); `match_detail()` je re-hydratuje z re-verifikované položky ledgeru; po dekódování se uvolní historické bloby a těla sekvencí lineage |
| `G2_CHECK=1` | křížové kontroly proti úplnému produkčnímu výpočtu (O(H), jen audit) |
| `G2_ATTEST_KEY=<soubor>` | K-17 (§4.2): klíčovaná atestace ověřené HEAD; cold open přesně té HEAD přeskočí sémantický fold (ne re-hash bajtů) |

Přesnost `G2_INCR` byla ve fázi 6 přepracována (commit `dd754fd`):

- validace Tour spouští **vlastní validátory modelu** nad kopií, ve které je
  každý nový/změněný prvek nahrazen svým produkčním JSON round-tripem; pole
  procházejí striktními adaptéry. Dřívější `model_validate(dict)` znovu
  validoval všechny vnořené instance (O(H));
- výsledná (round-trip) hodnota se stává stavem runtime — stejně jako
  v produkci, kde se pokračuje s hodnotou po round-tripu;
- paměť identit fingerprintů (`replay_scope.identity_value`, strop
  `MAX_IDENTITY_VALUES = 16 384`) se mezi kroky nemaže celá, jen u objektů,
  které už nejsou živé v Tour/checkpointu;
- po Save se rozdělené komponenty payloadu znovu parsují jen v prvcích,
  jejichž text není **týž objekt řetězce** jako v předchozí HEAD.

Každý z těchto kroků má v `G2_CHECK=1` křížovou kontrolu proti úplnému
produkčnímu výpočtu; referenční historie 116/116 kroků je shodná
(`summary_equal`, `content_hash_equal`).

Mimo přepínače (neutrální vůči výsledkům):

- **Životnost haldy.** `gc.freeze` po každém kroku dřív zmrazil i cyklický
  odpad kroku. Zavřený runtime proto zůstal v paměti napořád: RSS
  0,31 → 1,07 → 2,2 GB po dvou reopenech
  (`docs/diagnostics/experiment_gen2_p6/l3-s60-prefix-leak.jsonl.gz`).
  Nyní:
  - krok nejdřív sebere vlastní odpad (`gc.collect` prochází jen objekty od
    posledního zmrazení);
  - `close()` haldu rozmrazí.
- **Ukazatel větve vs. sportovní identita.** Runtime rozlišuje `pointer_id`
  (ledgerová větev: HEAD, draft, žurnál, úlohy) a `branch_id` (identita
  vázaná v obsahu). Mimo fork jsou totožné.

### 2.1 Oddělení aktuálního stavu od historie: kde je hranice dnes

| vrstva | reprezentace v L3 | cena běžného kroku | cena cold open |
|---|---|---|---|
| autentizovaný ledger | append-only sekvence prvků na komponentu (události checkpointu; edice, rankingy, receipts, přechody Tour; lifecycle; health), řetěz linků + hlavička revize s referencemi komponent | Save zapisuje jen nové prvky a hashuje jen je (+ re-hash bajtů nezměněných komponent čerstvým čtenářem, K-11) | re-hash všech bajtů HEAD, O(H) |
| aktuální sportovní stav | produkční modely `CalendarPlayerSportingCheckpoint` a Tour v RAM; deep-immutable hodnoty sdílené (`G2_SHARE`) | serializace, validace (K-14) a fingerprinty jen nových/změněných prvků; payload jen pro změněné prvky | striktní dekódování celé HEAD, O(H) |
| historické turnaje a rankingy | prvky Tour modelu (stále v RAM, sdílené a už nevalidované) | produkční `validate_state` stále iteruje všechny rankingy (levné, s memo fingerprintů) | součást dekódování |
| detail zápasů (rally, timeline, stamina) | vyřazen z RAM (`G2_EVICT_TEXT`, K-15), re-hydratace z ověřené položky ledgeru | nula | warm-up odvodí dokončené turnaje jednou, pak vyřadí |
| sportovní re-derivace HEAD | produkční fold (K-5) | žádná | O(H) re-simulace; s K-17 přeskočena pro atestovanou HEAD |
| projekce (`save_projection_fingerprint`, produkční content hash) | na požádání z ledgeru | žádná | O(H), jen když je potřeba (K-6) |

Co z toho plyne:

- **Teplý krok** už nepracuje s celou historií v žádné z velkých položek
  (validace, fingerprinty, serializace, payload). Zbývající O(H) složky jsou
  v produkčním kódu, který L3 volá beze změny: `validate_state`
  (smyčka přes rankingy), část `_prepare_from_context` (Preview) a
  produkční výpočet bodů z dokončených turnajů. Jsou malé, ale lineární.
- **Cold open** zůstává O(H): re-hash bajtů, striktní dekódování celé
  HEAD a (bez K-17) sémantický fold. Paměťová špička otevření je dána
  plným dekódováním, ne lineage.
- **Doménová hranice.** Checkpoint i Tour jsou jeden model, jehož pole
  obsahují celou historii (n-tice událostí, edic, rankingů). Dokud je
  „aktuální stav“ definován jako tento model, nejde cold open udělat
  nezávislý na H bez změny domény. Návrh je v §7 (snapshot aktuálního
  stavu + líná historie); v tomto PR ho nezavádím, protože mění schválené
  doménové kontrakty.

## 3. Nová funkčnost

Výsledky se týkají variant spuštěných s `G2_EVICT=1 G2_SHARE=1 G2_INCR=1
G2_EVICT_TEXT=1` na kopiích úložiště 32 hráčů. Všechny kontroly jsou skripty
v `scripts/`; JSON výstupy jsou v `docs/diagnostics/experiment_gen2_p6/`.

### 3.1 Nativní Full Simulation nad ledger runtime

Implementace: `experiment_gen2/fullsim.py`. Úloha volá **produkční
rozhodovací funkci** `NativeFullSimulationDriver._plan_step` nad kontextem
obsluhovaným z runtime. Používá také produkční identitu, seed a auditní
řetěz dětí (`child_id`, `child_seed`, `append_child`,
`authenticate_children`). Rozhoduje proto totéž, co produkce:

- spouští jen běžné sportovní kroky: `next-slot`/`play`/`transition`/
  `season-transition`;
- Entry, los, výsledky, Season Transition a Save **neschvaluje**. Vrací
  produkční checkpointy `*_review_required` a `native_manual_save_required`;
- před každým krokem znovu ověří všechny zapsané děti proti skutečným
  sportovním receipts.

Ovládání: pause / resume / stop (idempotentní `control_command_id`), cílový
týden, revize a explicitní schválení přesného Season Transition.

Záznam úlohy (`g2_tasks`) je **řídicí stav, ne sportovní autorita**. Před
spuštěním dítěte se zapíše jako pending, po něm jako auditní řetěz. Po pádu
se pokračuje v **téže** úloze:

- pending dítě, jehož receipt je v obnoveném draftu, se dorovná;
- jinak se spustí identický zmrazený požadavek (stejné id, seed i
  očekávané fingerprinty).

Operátora v benchmarku zastupuje `scripts/experiment_gen2_fullsim.py`
(edice, Entry, potvrzení výsledků, schválení, explicitní Save). Jeho práce
se loguje odděleně od práce úlohy.

| kontrola | výsledek |
|---|---|
| 2 týdny (6 dětí: 4× `next-slot`, 2× `transition`), cíl dosažen | OK |
| pause → krok vrátí `operator_paused` → resume; výsledek proti běhu bez pauzy | shodný (fingerprinty, HEAD, ledger root, produkční content hash) |
| pád `fullsim_after_pending` (4. průchod), `fullsim_after_child_execute` (2. a 5.), `save_after_entries` (5.) → nový proces pokračuje | 4/4 shodné s nepřerušeným během; obnova draftu `recovered`, 1 položka |

### 3.2 Restore na libovolnou podporovanou hranici + pokračování

Postup:

- Restore nejdřív cíl plně dekóduje (se `semantic` i sportovní fold), a teprve
  potom zapisuje;
- nepodporovaná hranice (checkpoint `v3` z doby před v13) je `G2Unsupported`
  a HEAD zůstává nezměněný. Dřív to runtime chybně hlásil jako porušení
  integrity a Restore by zapsal HEAD, který L2 neotevře;
- z 37 revizí je 30 podporovaných a 7 nepodporovaných hranic.

Testované hranice: předchozí revize, střed historie (týden 5) a nejstarší
podporovaná (týden 2). Na každé:

- obnovený checkpoint a Tour fingerprint jsou shodné s nezávisle
  dekódovaným cílem;
- pokračování další novou Full Simulation úlohou o 1 týden dává na dvou
  nezávislých kopiích identický výsledek;
- úloha zapsaná na pozdější historii je odmítnuta **přesně tehdy**, když
  Restore odstranil receipt některého jejího dítěte (0 ztracených → přijata;
  6 → odmítnuta).

Výsledek: 10/10 OK (`final-restore-continue.json`, báze s úlohou `fs-a`).

### 3.3 Fork a izolace větví (ledger fork, K-13)

`L2Runtime.fork()` přidá nový ukazatel větve. Jeho první revize má za rodiče
zdrojovou HEAD a **identické** reference komponent: nic se nekopíruje ani
nepřepodepisuje. Izolační jednotkou je ukazatel:

- HEAD;
- Working Draft a žurnál;
- úlohy;
- id revizí.

Sportovní identita (Run/Branch id v obsahu) zůstává zdrojová.

Kontroly (`scripts/experiment_gen2_fork_check.py`), na finální hlavě 13/13 OK (`final-fork.json`):

- fork-1 v úložišti A, kde se mezitím hrálo na zdroji i na fork-2, je
  bajtově shodný s fork-1 v úložišti B bez další aktivity;
- zdroj v A je shodný se zdrojem v C bez forků;
- fork se od zdroje liší;
- zdrojová HEAD je ověřeným předkem každého forku a žádná lineage
  neobsahuje cizí revize;
- odmítnuto:
  - podvržený řádek ukazatele (míří na cizí revizi);
  - otevření forku pod jinou sportovní identitou;
  - pozměněná fork hlavička (kořen nesouhlasí).

### 3.4 Re-hydratace detailu historického zápasu

`match_detail(match_id)` dekóduje vyřazenou událost produkčním modelem
z autentizovaného textu ledgeru. Text se znovu přečte a ověří:

- digest;
- link;
- pozice;
- rodič = předchozí ověřený link.

Sportovní výsledek musí souhlasit se stavem v RAM.

Kontrola `scripts/experiment_gen2_detail_check.py`:

- 12 zápasů je shodných bajt po bajtu s během bez vyřazení;
- produkční content hash HEAD je shodný;
- záměna jediného bajtu uložené položky pod běžícím runtime → odmítnuto
  (`does not authenticate`); po vrácení bajtů je detail znovu dostupný.

Cena: 0,22 s na zápas (dekódování celé události týdne).

### 3.5 Těžší turnajové plány

Generátor plánu má parametry počtu edic za týden (`--editions`) a velikosti
losu (`--size`) s bodovou tabulkou pro každou fázi `required_stages(size)`.
Velikost 4 je beze změny, takže plány fází 2–5 se nemění.

Produkční exekutor dnes přijímá jen plně obsazené Ranked main-only losy
4 a 8 (`Current executor supports full Ranked main-only 4/8 fields`; los 16
selhal hned v prvním týdnu). Omezení neobcházím. Realistickou týdenní
zátěž proto skládám z více edic s losem 8 (8 / 16 / 32 edic týdně =
64 / 128 / 256 hráčů, 56 / 112 / 224 zápasů). Losy 16–128 skutečné ATP Tour
jsou produkční mezera, ne mezera L3. Výsledky jsou v §5.2.


## 4. Správnost, bezpečnost, odchylky

### 4.1 K-1 … K-11 (revize)

| K | stav ve fázi 6 |
|---|---|
| K-1 autentizační kořen | beze změny; produkční `content_hash` je dál přesně dopočitatelný a kontroly ho porovnávají |
| K-2 fyzický formát | beze změny (L2 / `l2z`) |
| K-3 okamžik odhalení poškození staré historie | rozšířeno (viz K-15): starý text se ověřuje i při každém přístupu k vyřazenému detailu |
| K-4 Recovery Draft = žurnál | použit i pro obnovu Full Simulation po pádu (§3.1) |
| K-5 sémantický fold jen HEAD | rozšířeno: fold proběhne i pro cíl Restore **před zápisem** (§3.2) |
| K-6 `save_projection_fingerprint` | beze změny, O(H) |
| K-7 integrita ≠ ochrana proti padělání | beze změny |
| K-8 vyřazení detailu | doplněna re-hydratace (§3.4) |
| K-9 jeden Working Draft na větev | nyní na **ukazatel** větve (fork) |
| K-10 `l2z` | beze změny |
| K-11 identita souboru | beze změny; kontroluje se i u fork/Restore zápisu |

### 4.2 Nové odchylky (každá vyžaduje rozhodnutí vlastníka)

- **K-12 Restore: řádky Run/Branch bere z aktuální HEAD.** Formalizuje
  produkční přepis (§1). Nepodporované kombinace selžou uzavřeně: uzavření
  sezóny a nekompatibilní hodiny.
- **K-13 Ledger fork zachovává sportovní identitu.** Produkční nativní fork
  vydává novou sportovní identitu větve (`native_fork_saved_root.v2`, cca
  5 100 řádků). Prototyp izoluje na úrovni ukazatele; obsah obou větví nese
  stejné Branch id. Pro UI a reporty je to rozdíl kontraktu.
- **K-14 Důvěra v inkrementální validaci.** Prvky Tour, které jsou **týmž
  objektem** jako dříve plně validované, se znovu nevalidují; top-level
  validátory a omezení polí se spouštějí vždy. Neměnnost se **nepředpokládá**:
  - modely jsou `frozen` a `revalidate_instances='never'`;
  - každý nový nebo změněný prvek prochází plným JSON round-tripem;
  - `G2_CHECK=1` porovnává výsledek s plnou produkční validací;
  - 116/116 kroků referenční historie je shodných.

  Zbytkové riziko: kód, který obejde `frozen` (`object.__setattr__`), by
  odhalil jen auditní běh s `G2_CHECK`.

  Doplněno ve fázi 6: stav runtime je **round-trip hodnota** (jako
  v produkci), ne plánovaný objekt. Plánovaný a round-trip receipt mají
  stejný JSON i hash, a přesto jsou to různé objekty; shoda hashů tu
  rozdíl **skryla** (§6, hypotéza 8). `G2_CHECK` proto porovnává hodnoty,
  ne hashe.
- **K-17 Klíčovaná atestace ověřené HEAD (návrh, opt-in).** Cold open dnes
  pokaždé znovu odvodí celou sportovní historii HEAD
  (`verify_competition_payload`, K-5). To je při 19 týdnech 65 ze 124 s
  otevření a roste s historií. Návrh:
  - klíč mimo soubor ledgeru (`G2_ATTEST_KEY`), HMAC-SHA256 nad
    `(run, ukazatel, sportovní větev, revize, kořen)`;
  - atestaci zapíše jen runtime, který HEAD sám plně ověřil (fold při open),
    nebo ji uložil z kroků spočtených nad ověřenou HEAD (v téže transakci
    jako Save);
  - kořen se **nebere z řádku atestace**: loader nejdřív znovu zahashuje
    bajty HEAD čerstvým čtenářem; atestace nahrazuje jen sportovní
    re-derivaci, nikdy kontrolu bajtů;
  - chybějící/cizí/poškozená atestace není chyba, jen návrat k plnému foldu.

  Co **nedokazuje**: kdo umí číst klíč (tentýž uživatel OS, zkopírovaný
  soubor klíče), umí atestaci padělat. To je změna modelu důvěry
  (K-7 dnes říká „integrita ≠ ochrana proti padělání“) a o ní musí
  rozhodnout vlastník. Bez klíče se nic nemění.

  Kontrola `scripts/experiment_gen2_attest_check.py`, 9/9 OK
  (`experiment_gen2_p6/final-attest.json`): bez klíče fold; první otevření
  s klíčem fold + atestace; druhé bez foldu a se shodným stavem; jiný klíč,
  pozměněný MAC, atestace cizího kořene a HEAD zapsaná bez klíče → fold;
  změna bajtu atestované HEAD → odmítnuto (`does not authenticate`); HEAD
  z Full Simulation Save je atestovaná a dekóduje totéž co otevření s foldem.
- **K-15 Vyřazené texty historie.** Autentizované texty vyřazených událostí
  nejsou v RAM. Při každém použití se znovu čtou a ověřují proti řetězu
  v paměti. Poškození staré položky se tak projeví:
  - při přístupu (detail, audit hash);
  - nebo při dalším cold open;

  ne při Save. Platí to stejně jako K-3.
- **K-16 Full Simulation v G2.** Odchylky od produkce:
  - bez invocation lease: souběh brání jeden Working Draft na ukazatel;
  - zavírací fakta Season Transition jsou zúžena na zdrojovou revizi a
    fingerprint checkpointu, protože produkční `closure_facts` čte
    relační Saved;
  - `source_content_hash` revize je ledgerový kořen HEAD.


## 5. Měření

Podmínky: tentýž kontejner (4 vCPU), **jeden měřený proces najednou**, bez
souběžné zátěže; každá varianta začíná z kopie stejného úložiště. Všechno
je **in-process** (runtime + SQLite soubor ledgeru, bez HTTP). Úplná
HTTP/SQLite cesta produkce byla měřena ve fázi 5 a tady se neopakuje;
čísla nejsou přímo srovnatelná. Logy a souhrny jsou
v `experiment_gen2_p6/` (`*.jsonl.gz`, `summary-*.jsonl`, souhrnný skript
`scripts/experiment_gen2_summarize.py`).

### 5.1 32 hráčů, 60 týdnů (1 celá sezóna + 13 týdnů), reopen každých 13 týdnů

Báze `try.l2` (revize 20), `l2-drive --weeks 60 --reopen-every 13 --trim`,
2 edice × los 4 týdně. Varianty:

- **L2**: `G2_EVICT=1` (baseline fáze 5, pymalloc);
- **L3m**: L3 před opravami této fáze (malloc);
- **L3b**: L3 na hlavě `7ab86b1`, `PYTHONMALLOC=malloc`, bez klíče;
- **L3k**: totéž + `G2_ATTEST_KEY` (K-17).

| | L2 | L3m | L3b | L3k |
|---|---|---|---|---|
| kroky celkem (s) | 952,2 | 1 035,8 | **190,3** | **179,4** |
| sezóna 0 (s) | 537,8 | 585,6 | 136,5 | 130,4 |
| sezóna 1, 13 týdnů (s) | 414,5 | 449,9 | 53,4 | 49,1 |
| průměr týdne, 1. čtvrtina (s) | 3,20 | 2,80 | 1,84 | 1,82 |
| průměr týdne, poslední čtvrtina (s) | 30,88 | 33,44 | **4,02** | **3,86** |
| reopen týden 18 / 31 / 44 / 5 (s) | 44 / 87 / 136 / 202 | 56 / 115 / 216 / 281 | 53 / 115 / 206 / 255 | **25 / 58 / 86 / 107** |
| reopeny celkem (s) | 469,0 | 668,1 | 629,7 | **276,2** |
| end-to-end (s) | 1 426,3 | 1 715,5 | 827,9 | **462,6** |
| max RSS kroků (MB) | 3 739 | 1 139 | 1 087 | 1 093 |
| RSS na konci (MB) | 3 455 | 624 | 653 | 648 |
| VmHWM (špička otevření, MB) | 4 718 | 4 935 | 4 944 | 4 336 |
| úložiště (MB) | 382,5 | 382,5 | 382,5 | 382,6 |

Všechny čtyři varianty skončily na **téže** HEAD `g2-drive-000547` se
shodným ledgerovým kořenem `bbf8d7f0…`. Kořen každé varianty je spočten
z jejích vlastních bajtů, takže shoda znamená bajtově shodný obsah po 547
revizích. Hodnotovou shodu s produkcí dokládá replay s `G2_CHECK=1`
(116/116).

Čtení:

- Teplý krok L3 už s historií téměř neroste: týden v poslední čtvrtině
  stojí 2,2× víc než v první, v L2 9,6×. Zbývající růst způsobují produkční
  smyčky v §2.1.
- Paměť kroků je omezená (≈ 1,1 GB proti 3,7 GB). Po reopenu se RSS vrací
  na ≈ 0,4–0,9 GB, s allocátorem malloc.
- **Cold open zůstává O(H)** v čase i ve špičce paměti (VmHWM 4,3–4,9 GB
  při 66 týdnech). K-17 odstraní sportovní fold (−56 % času reopenu),
  re-hash a striktní dekódování zůstávají.
- Save (součást „kroků“) zapisuje a hashuje jen nové prvky sekvencí.
  Bloby nezměněných komponent mimo sekvence (rámce, nedělené komponenty
  jako `calendar_standalone_match`) ale znovu hashuje čerstvým čtenářem
  (K-11). To je O(velikost těchto bloků), nikoli O(Δ).

### 5.2 Realistická týdenní zátěž: 256 / 1 040 / 2 000 hráčů

Báze `p256.l2`, `p1040.l2`, `p2000.l2` (revize 20 z fáze 5), edice s losem 8
(produkční maximum, §3.5), `--trim`. **L3** = `PYTHONMALLOC=malloc G2_EVICT=1
G2_SHARE=1 G2_INCR=1 G2_EVICT_TEXT=1` (bez K-17), **L2** = `G2_EVICT=1`
(pymalloc). „apply“ je čas produkční simulace zápasů uvnitř kroků
`next-slot`.

| | p256 L3 | p256 L2 | p1040 L3 | p1040 L2 | p2000 L3 | p2000 L2 |
|---|---|---|---|---|---|---|
| edice × los týdně (hráčů / zápasů) | 8×8 (64 / 56) | 8×8 | 16×8 (128 / 112) | 16×8 | 32×8 (256 / 224) | 32×8 |
| týdnů / reopen | 6 / po 3 | 6 / po 3 | 6 / po 3 | 6 / po 3 | 4 / po 3 | 4 / po 3 |
| kroky celkem (s) | 76,0 | 93,8 | 251,4 | 402,3 | 289,9 | 467,6 |
| z toho simulace zápasů „apply“ (s) | 42,2 | 33,4 | 122,7 | 90,8 | 136,4 | 104,8 |
| kroky bez simulace zápasů (s) | 33,8 | 60,4 | 128,7 | 311,5 | 153,5 | 362,8 |
| poslední týden (s) | 20,3 | 32,0 | 69,5 | 157,4 | 156,6 | 273,9 |
| open (s) | 6,9 | 6,0 | 21,8 | 14,9 | 59,0 | 35,1 |
| reopeny (s) | 47 / 170 | 35 / 128 | 136 / 451 | 89 / 321 | 289 | 187 |
| VmHWM posledního reopenu (MB) | 3 585 | 3 348 | 8 370 | 7 659 | 5 560 | 4 939 |
| RSS na konci (MB) | 728 | 2 057 | 1 470 | 4 194 | 1 576 | 2 624 |
| úložiště: báze → konec (MB) | 16 → 226 | 16 → 226 | 45 → 569 | 45 → 569 | 76 → 644 | 76 → 644 |
| end-to-end (s) | 295 | 258 | 843 | 814 | 581 | 656 |

Každý pár L3/L2 skončil na téže HEAD se shodným ledgerovým kořenem
(p256 `0df46d51…`, p1040 `994aef9e…`, p2000 `5351ec37…`). p2000 běžel jen
4 týdny s jedním reopenem: při 6 týdnech by podle extrapolace z p1040
(VmHWM 8,4 GB) druhý reopen překročil 15 GB RAM kontejneru. Šestitýdenní
běh byl proto zastaven hned na začátku a nahrazen kratším.

Čtení:

- **Režie runtime mimo simulaci zápasů** klesla v L3 na 0,41–0,56× L2.
  S počtem zápasů za týden ale **simulace zápasů produkčním enginem
  dominuje** (p1040: 123 s z 251 s). Pod alokátorem malloc je samotná
  simulace 1,3× pomalejší než pod pymalloc (122,7 proti 90,8 s), proto
  L3 krok s pymalloc by byl ještě rychlejší; za malloc platíme kvůli RSS
  po reopenu (hypotéza 3, 9).
- **Cold open je při realistické zátěži hlavní překážka.** Roste s objemem
  historie včetně detailu: p1040 po 6 týdnech (≈ 4,7 týdne her) 451 s
  a špička 8,4 GB. L3 je tu pomalejší než L2 (sdílení hodnot, warm-up
  vyřazení, malloc) a K-17 v těchto bězích nebyl zapnut. Bez doménového
  rozdělení (§7.3 bod 3) se cold open s historií neobejde.
- **Úložiště** roste s detailem zápasu: p256 ≈ 35 MB/týden (56 zápasů),
  p1040 ≈ 87 MB/týden (112 zápasů), tedy ≈ 0,6–0,8 MB na zápas.
  50 sezón × 200 turnajů × 31 zápasů (los 32) ≈ 310 000 zápasů ≈ 200 GB.
  To je důvod doporučení §7.3 bod 4.
- **Cíl „50 sezón do hodiny“**: 310 000 zápasů × 0,2 s (pymalloc) ≈ 17 h
  jednoho jádra jen na simulaci zápasů. I s dokonalým runtime je potřeba
  paralelizace (§7.3 bod 5) a zrychlení enginu ≈ 4–5× na 4 jádrech.

## 6. Neúspěšné hypotézy a slepé uličky

1. **„`gc.freeze` po každém kroku je zdarma.“** Neplatí.
   - Zmrazil i cyklický odpad kroku a zavřený runtime se nikdy neuvolnil.
   - RSS rostla 0,31 → 1,07 → 2,2 GB po dvou reopenech (log
     `l3-s60-prefix-leak.jsonl.gz`).
   - Opraveno sběrem před zmrazením a rozmrazením v `close()`.
2. **„Sdílení hodnot při cold open vyřeší RSS po reopenu.“** Jen částečně.
   - Počet bloků klesl (4,42 M → 3,58 M bez vyřazení, 1,49 M → 0,66 M
     s vyřazením) a dumpy zůstaly shodné.
   - RSS po reopenu přesto zůstala 2–3× nad teplým během.
3. **„Za RSS po reopenu může lineage (historické bloby a těla sekvencí).“**
   Vyvráceno měřením. Uvolnění lineage po dekódování (ponecháno, je
   neutrální) RSS po reopenu nezměnilo (846 MB, log
   `l3-s60-linrel-partial.jsonl.gz`). Census ukázal, že živých bloků je po
   reopenu tolik jako v teplém běhu.

   Skutečná příčina: **fragmentace haldy po špičce dekódování plného
   detailu** (VmHWM 1,35 → 2,6 GB). Kontrolní měření v týdnu 35, RSS po
   otevření a `malloc_trim`:

   | alokátor | RSS |
   |---|---|
   | pymalloc | 1 577 MB |
   | `PYTHONMALLOC=malloc` | 535 MB |

   Doba otevření byla o 14 % delší (140 s proti 123 s).
4. **„Restore na jakoukoli předchozí revizi stačí zkopírovat.“** Neplatí,
   a to dvakrát:
   - produkční přepis Run/Branch (§1, noční matice);
   - nejstarší revize mají checkpoint `v3`, který L2 runtime nespustí.
     Runtime to hlásil jako porušení integrity a Restore by zapsal HEAD, který
     nejde otevřít. Opraveno sondou před zápisem.
5. **„Fork lze levně převzít z produkce.“** Produkční nativní fork je
   samostatný subsystém o cca 5 100 řádcích s novou sportovní identitou.
   Místo něj ledger fork s explicitní odchylkou K-13.
6. **„Dvě větve se stejnou úlohou dají stejný sport.“** Neplatí a je to
   správně. Id revizí, a tím i zmrazená revize úlohy a seedy dětí, jsou per
   ukazatel. Determinismus se proto ověřuje na shodném ukazateli v různých
   úložištích (§3.3).
7. **„Inkrementální validace (`G2_INCR`) zrychlí pozdní týdny.“** První
   verze je nezrychlila: L3 byl v poslední čtvrtině 60 týdnů dokonce
   pomalejší než L2 (33,4 s proti 30,9 s na týden). Profil pozdního týdne
   (66 týdnů historie, 38,5 s) ukázal dvě O(H) příčiny:
   - `Model.model_validate(dict_instancí)` v pydantic **znovu spouští
     validátory všech vnořených instancí** — „jen nové prvky“ tak ve
     skutečnosti validovalo celou historii;
   - `_prune_scope` po každém kroku mazal paměť identit, takže se
     fingerprinty všech rankingů počítaly znovu (1 790 výpočtů za týden).

   Po opravě 38,5 → 10,9 s, po zahrnutí přijímací validace do scope
   → 8,0 s (`prof-late*.prof` v scratchpadu; čísla v §5).
8. **„Shodný hash = shodná hodnota.“** Neplatí pro objektový stav.
   Plánovaný receipt a jeho produkční JSON round-trip mají stejný JSON
   i fingerprint, ale `G2_CHECK` je odhalil jako různé hodnoty
   (`Production validation yields a different Tour value: ['receipts']`).
   Produkce pokračuje s round-trip hodnotou, runtime nyní také. Potvrzuje
   pokyn nepovažovat shodu deklarovaných hashů za důkaz správnosti.
9. **„Alokátor je detail.“** `PYTHONMALLOC=malloc` + `malloc_trim` snižuje RSS
   po reopenu ~3× (hypotéza 3), ale kroky jsou 1,2–1,5× pomalejší. Pro dlouhý běh
   v jednom procesu je pymalloc rychlejší, pro opakované reopeny úspornější
   malloc. Strukturální řešení je nemít špičku plného dekódování (§7).
10. **„Cold open je hlavně I/O.“** Neplatí. Profil otevření 19 týdnů (124 s):
    sémantický fold 65 s (re-simulace 180 historických zápasů), striktní
    dekódování checkpointu 22,5 s, sdílení hodnot 6,5 s, warm-up vyřazení
    6,3 s; čtení a hashování bajtů je menšina. Proto K-17 (fold) a návrh
    snapshotu aktuálního stavu (§7).


## 7. Handoff pro Work

### 7.1 Výsledek

Fáze 6 je v Draft PR #2031 (DO NOT MERGE), commity `a5f63a4` … hlava této
zprávy, přímo na `buuk` `ca842d20`. Diff se týká jen
`beta_engine.experiment_gen2`, `scripts/experiment_gen2_*`,
`tests/experiment_gen2` a `docs/diagnostics`.

Hotovo a ověřeno skripty (výstupy v `experiment_gen2_p6/`):

| oblast | stav | důkaz |
|---|---|---|
| noční matice 47703507868 | chyba prototypu (Restore), opraveno, p32/p128 OK | §1 |
| růst RAM přes reopeny | odstraněn (gc.freeze leak); kroky ≈ 1,1 GB místo 3,7 GB | §2, §5.1 |
| teplý krok nezávislý na historii | validace, fingerprinty, serializace, payload O(Δ); poslední čtvrtina 60 týdnů 3,9–4,0 s proti 30,9 s | §2.1, §5.1 |
| přesnost | replay s `G2_CHECK` 116/116; 4 varianty × 547 revizí → shodný ledger root | §2, §5.1 |
| detail zápasu | re-hydratace z ověřeného ledgeru, tamper odmítnut | §3.4 |
| Full Simulation | produkční plánovač, pause/resume/stop, 4 body pádu → shodné pokračování | §3.1 |
| Restore | libovolná podporovaná hranice, sonda před zápisem, pokračování deterministické | §3.2 |
| fork | izolace ukazatelů 13/13 | §3.3 |
| cold open bez sportovního foldu | K-17 opt-in, 9/9 kontrol, reopeny −56 % | §4.2, §5.1 |

### 7.2 Omezení (nepředstírat víc)

- **Cold open je dál O(H)** v čase i paměti (re-hash, striktní dekódování
  celé HEAD; bez K-17 i fold). Při realistické zátěži je to hlavní překážka
  (§5.2).
- **Úložiště roste s detailem zápasů** (≈ 0,6 MB na zápas, §5.2). Pro
  50 sezón × 200 turnajů to nejde ukládat.
- **Simulace zápasu** produkčním enginem dominuje teplému kroku při
  realistické zátěži (§5.2). Cíl „do hodiny“ je bez paralelizace nebo
  zrychlení enginu nedosažitelný, nezávisle na L3.
- Produkce umí jen losy 4/8; ATP losy 16–128 nejsou měřitelné.
- Měřeno in-process; HTTP/SQLite cesta produkce není v této fázi
  přeměřena.
- Full Simulation v G2 má odchylky K-16 (bez lease, zúžená closure fakta).
- Fork drží sportovní identitu (K-13); produkční nativní fork ne.
- Všechny nové chování jsou za přepínači; bez nich je L2 beze změny.

### 7.3 Doporučená architektonická rozhodnutí (pro vlastníka)

1. **Přijmout teplý krok L3 jako cílový model** (K-14 v nové, přesné
   podobě: round-trip hodnota je stav; `G2_CHECK` jako povinný auditní
   běh v CI na referenční historii).
2. **Rozhodnout K-17.** Varianty:
   - a) klíčovaná atestace (implementováno, opt-in) — změna modelu důvěry;
   - b) fold při každém open (dnešní stav) — O(H) navždy;
   - c) odložený fold: rychlé otevření jen pro čtení, zápisy (příkazy,
     Save) blokované, dokud fold na pozadí nedoběhne — bez změny modelu
     důvěry, ale bez úspory CPU.
3. **Snapshot aktuálního stavu + uzavřené segmenty historie** (doménová
   změna, mimo tento PR): checkpoint a Tour rozdělit na aktuální stav
   (hráči, otevřené edice, platná okna rankingu) a uzavřené segmenty
   (sezóny) s vlastním kořenem. Cold open pak dekóduje jen aktuální stav
   a kořeny segmentů; segmenty se dekódují líně (Restore, detail, audit).
   To je jediná cesta k cold open nezávislému na H.
4. **Detail zápasu neukládat, ale odvozovat.** Fold dokazuje, že detail je
   deterministicky reprodukovatelný ze vstupů a seedu. Uložit výsledek +
   fingerprint vstupů a detail re-hydratovat re-simulací (≈ 0,2–0,4 s na
   zápas) ověřenou proti uloženému fingerprintu výsledku. Úložiště by
   rostlo s počtem výsledků, ne s počtem výměn.
5. **Paralelní simulace zápasů jednoho slotu.** Zápasy v rámci slotu napříč
   edicemi jsou nezávislé a mají vlastní seedy; paralelní výpočet
   s deterministickým pořadím zápisu nemění výsledky. Je to podmínka cíle
   „do hodiny“.
6. **Alokátor:** pro procesy s opakovaným cold open `PYTHONMALLOC=malloc`
   + `malloc_trim`; pro dlouhý teplý běh pymalloc. Po bodu 3 přestane
   být podstatný.
7. **Produkční losy 16–128** jako samostatná sportovní práce (Master).

### 7.4 Další závislost

Bod 3 (doménové rozdělení aktuálního stavu a historie) je předpokladem
dalšího řádového zlepšení cold open a paměti. Body 4 a 5 jsou nezávislé
a lze je prototypovat v tomto experimentu bez změny sportovních pravidel.

### 7.5 Testy skutečně spuštěné na finálním kódu

Kód (`src/`, `scripts/`) je mezi `b25587d` a hlavou PR beze změny; běhy
s `G2_EVICT=1 G2_SHARE=1 G2_INCR=1 G2_EVICT_TEXT=1`:

| test | výsledek | výstup |
|---|---|---|
| `pytest -q tests/experiment_gen2` | 19 passed | — |
| replay referenční historie s `G2_CHECK=1` | 116/116 shodných kroků | `eq-replay-l3-check.jsonl.gz` |
| Full Simulation pády (4 body) | 4/4 shodné s nepřerušeným během | `final-crash.json` |
| fork | 13/13 | `final-fork.json` |
| Restore + pokračování | 10/10 | `final-restore-continue.json` |
| detail + tamper | 7/7 | `final-detail.json` |
| K-17 atestace | 9/9 | `final-attest.json` |

Poznámka k harnessu: první běh Restore kontroly na finální hlavě dostal
omylem bázi bez úlohy Full Simulation a hlásil 3 kontroly jako
„skipped“ (vyhodnoceno jako neúspěch, ne jako úspěch). Se správnou bází
(`fs/a.l2`, úloha `fs-a`) 10/10.

Nespuštěno: celá produkční testovací sada (produkční kód se nemění), HTTP/
SQLite end-to-end cesta, prohlížeč.
