# [EXPERIMENT — DO NOT MERGE] Generace II — fáze 5: škálovatelný simulační backend (6. 12. 2026)

Navazuje na `EXPERIMENT_GEN2_RUNTIME_LEDGER_20261206.md` (Gen II-L, Draft PR
#2031). Výchozí strom zůstává `buuk` `ca842d20`; srovnávací běh používá i
aktuální `buuk` `0d7064e` (včetně #2016), jen jako čtený detached worktree.
Tento dokument **nic neschvaluje**: nemění Master, AGENTS, ATP rešerši,
produkční Saved formát, sportovní pravidla ani historická data. Všechno
nové žije v `beta_engine.experiment_gen2` (+ `scripts/experiment_gen2_*`) a
ve vlastním SQLite souboru. Původní Gen II-L (`ledger.py`, `runtime.py`,
`migrate.py`) a jeho výsledky zůstávají beze změny reprodukovatelné;
jediný zásah do `ledger.py` je identitní kodek těla (beze změny chování,
testy procházejí).

## 0. Shrnutí (poctivě)

- **Funkční vertikální řez skutečnou sezónou.** Runtime Gen II-L2 sám
  odehrál celou 52týdenní sezónu (32 hráčů, 2 turnaje týdně: přihlášky,
  schválení, nasazení, sloty, potvrzení výsledků, tvorba turnajů, Week
  Transition) **včetně Season Transition** do 2. sezóny: 60 týdnů plánu
  (S0 W6 → S1 W14), 756 příkazů, 1 000 s kroků + Save a 536 s na 4 cold
  reopeny (reference: odhad ~15 h jen pro 1. sezónu). Používá produkční
  doménu (`CalendarTourService._prepare_from_context/_apply`, globální sloty,
  zápasový engine) — žádná paralelní sportovní logika.
- **Ekvivalence s referenčním enginem přes Season Transition.** Přehrání
  přesně týchž revidovaných příkazů referenčního běhu (krátká sezóna 8
  týdnů, 3 sezóny) přes L2: **116/116 revizí (seq 10–125) se shoduje v
  původním Saved `content_hash`**, ve výsledku příkazu i v `change_summary`,
  včetně **obou** `season-transition`, s vyřazováním detailu zápasů a s
  křížovou kontrolou `G2_CHECK=1` (§3).
- **Stejná práce, měřená cesta:** 112 zarovnaných revizí (seq 14–125)
  trvalo referenci end-to-end (HTTP API + produkční SQLite) **3 162 s**, L2
  (runtime v procesu + vlastní SQLite ledger) **32,9 s** (dřívější průběžný
  řez seq 14–67: 840,5 s vs 13,4 s). To je poměr pro
  tento 32hráčový workload, **ne tvrzení „celý engine N× rychlejší“** — viz
  §5.1 (rozpad podle druhu kroku, výhrady, co do čísla nepatří).
- **Největší strukturální překážky (změřené):**
  1. **Detail zápasů** (rally/timeline/stamina log) tvoří ~98 % bajtů
     sportovní historie: 0,6–1,2 MB JSON na zápas, v RAM ~9× víc. Doména ho
     drží celý v paměti napořád.
  2. **Snímek všech hráčů v každé sportovní události** (`GlobalSlot.players`,
     týdenní události): O(hráči × sloty) — při 1 040 hráčích ~15 MB nového
     ledgeru týdně, i když hrálo 8 hráčů.
  3. **Tour stav je zároveň historie** (receipts, rankingy, edice); produkční
     preview ho při každém příkazu celý znovu validuje
     (`model_validate_json`) — ~1,1 s v týdnu 30.
  4. **Reference je kvadratická**: produkční 52týdenní běh 37 s/týden v
     týdnu 4 → 382 s/týden v týdnu 13, RSS 2,1 GB; celá sezóna by trvala
     řádově 15 h (zastaveno, data uložena).
- **Aktuální `buuk` (`0d7064e`, vč. #2016)** je na téže práci prakticky
  stejně rychlý jako původní engine (14 týdnů: 2 046 s vs 2 168 s) se
  shodnými `content_hash` (74/74) — §7.
- **RAM ohraničená není.** Teplý krok roste pomalu (+20 k bloků/týden s
  vyřazením), ale cold open zdvojuje neměnné hodnoty a RSS po každém
  reopenu skokově roste (5,4 GB v S1 W5); teplý krok dál roste kvůli
  produkční validaci celého Tour (týden S1 W13: 43,7 s). §5.2.
- **Co se podařilo odstranit z teplého kroku:** úniky paměti v replay scope,
  O(H) re-derivace všech dokončených turnajů u každého příkazu, O(H) hash
  celého checkpointu, 1–2s pauzy GC, a (opt-in) vyřazení detailu dokončených
  zápasů z RAM s tripwire, která brání tichému použití.
- **Bezpečnost:** 16 scénářů (zastaralý/cizí runtime, nahrazený soubor,
  poškození přes SQLite i mimo SQLite, staré uzly, rollback, skutečné pády
  procesu ve 4 bodech, 3 souběžné procesy, Restore, plně přepodepsaný
  padělek). `PRAGMA data_version` se nepoužívá k ničemu. Dvě reálné díry
  nalezené a opravené (page cache, nahrazený soubor), jedna regrese mnou
  zavedená a opravená (zámek při velkém Save).
- **Neimplementováno:** fork / native fork, nativní Full Simulation task
  (driver emuluje její smyčku krok+Save), ATP-like 200 turnajů/sezónu.
  Cílová ambice (50 sezón × 200 turnajů × 2 000 hráčů za hodinu) **není
  dosažitelná v současném kontraktu dat** — viz §6.

## 1. Architektura Gen II-L2 (co je nové proti Gen II-L)

| vrstva | Gen II-L (fáze 4) | Gen II-L2 (fáze 5) |
|---|---|---|
| uložení | revize = hlavička s digesty komponent; ledger událostí checkpointu | totéž + **dělené komponenty**: rámec (kanonický text se sentinely) + části `seq` (hash-řetězec prvků se sdíleným prefixem) / `sub` (content-addressed blob) pro checkpoint `events`/`competition_root`, Tour `editions/rankings/receipts/transitions`, `player_lifecycle.states`, `player_health_state.states` |
| příkazy | `next-slot`, `next-match` | + `transition`, `season-transition`, `submit`, `approve`, `draw`, `confirm-result`, `create-edition` (produkční `_prepare_from_context`/`_apply` nad in-memory zrcadlem; zápisy checkpointu/lifecycle/health zachycené jako přírůstky) |
| přírůstek | nová událost ledgeru | jen změněné prvky/rámce; fingerprinty z bajtů (prefix-hash, SHA midstate) |
| Save | CAS ukazatele větve, re-hash nezměněných blobů | totéž + čerstvé spojení pro re-hash (§4), identita souboru, jen jeden Working Draft na větev |
| Restore | — | autentizovaný předek → nová revize; ověřeno pokračováním a cold auditem |
| formát | `g2.ledger.v1` | `g2.ledger.l2.v1`; volitelně `g2.ledger.l2z.v1` (zlib) |

Soubory: `src/beta_engine/experiment_gen2/l2.py` (úložiště, import, kanonické
skládání), `runtime_l2.py` (runtime), `scripts/experiment_gen2_season.py`
(`ref-build`, `l2-replay`, `l2-drive`), `scripts/experiment_gen2_l2_security.py`,
testy `tests/experiment_gen2/`.

## 2. Profilování a opravy (chronologicky, včetně slepých uliček)

| # | hypotéza / nález | měření | výsledek |
|---|---|---|---|
| 1 | dlouhožijící produkční replay scope roste | +45 MB RSS/týden | potvrzeno: scope drží každý mezistav |
| 2 | **scope pro každý krok zvlášť** | 4 týdny 28,7 s (dříve 8,3 s), RSS stále +30 MB/týden | **slepá ulička**: ztratí prefix-hash checkpointu (0,9 s na next-slot) a paměť neřeší |
| 3 | perzistentní scope prořezaný na HEAD po každém kroku | 12,6 s / 4 týdny, RSS jako u #2 | ponecháno |
| 4 | prořez mazal memo dokončených knockoutů (porovnával s edicemi Tour, ale memo je klíčované autoritami ze slotů) | lehký příkaz 2 s v týdnu 19 | oprava → 0,33 s |
| 5 | náhodné 1–2s špičky = GC generace 2 nad ~10⁷ zmrazenými objekty | špičky 1,3–2,2 s | `gc.freeze()` po open a po kroku → zmizely |
| 6 | detail zápasů dominuje bajtům i RAM | 0,6–1,2 MB/zápas, ~98 % bajtů slotu | §2.1 vyřazení detailu |
| 7 | po vyřazení detail dál žil | `G2_HIST=2` sledování referencí: `composite` tabulka replay value scope (`published_edition_results`) | prořez všech tabulek → zůstávají jen 3 fixní logy úvodního knockoutu |
| 8 | ověření fingerprintu checkpointu hashovalo všechny texty | O(H) bajtů na krok | midstate po nezměněném prefixu |
| 9 | driver volal `_transition_blockers` mimo scope | tiše O(H) hash; s vyřazením tripwire | metoda runtime uvnitř scope |
| 10 | zbývající růst teplého kroku | profil týden 30: produkční preview validuje celý Tour (`validate_sources`, `validate_snapshot` rankingů) | **otevřené** (doménový refaktor, §6) |
| 12 | **re-hash nezměněných komponent při Save přes hlavní spojení** | poškození bajtů mimo SQLite teplý Save přijal (page cache) | **slepá ulička / díra** → čerstvé read-only spojení |
| 13 | **čerstvé spojení uvnitř zápisové transakce** | velký Save (týden ~52): „database is locked“ (po přelití cache drží zapisovatel EXCLUSIVE) — běhy padaly | **slepá ulička** → čerstvý re-hash před `BEGIN IMMEDIATE` + re-hash pod zámkem vlastním spojením (zbytkové okno §4) |
| 11 | cold open po týdnu 31: 3,8 M bloků vs 2,3 M teplých | `CalendarRankingWeek` 39 954 objektů / 31 hodnot; `PlayerSportingRecord` 5 604 / 1 199; `CalendarRankingRow` 5 072 / 635 | **otevřené**: interning neměnných hodnot při dekódování (arm Y z fáze 3) |

### 2.1 Vyřazení detailu zápasů z RAM (`G2_EVICT=1`, opt-in)

- Po posunu týdne se u slotů starších týdnů, jejichž turnaje už jsou
  odvozené (memo dokončených knockoutů), nahradí `rally_log`, `timeline_log`,
  `stamina_log` objektem-**tripwire**. Výsledek zápasu, hráči a autority
  zůstávají. Autentizované bajty detailu zůstávají v ledgeru.
- Před vyřazením se z **plných** objektů spočítá produkční prefix-hash řetězec
  checkpointu a oba fingerprinty každého memoizovaného výsledku turnaje;
  memo se přesměrují na nové objekty.
- Tripwire: jakékoli čtení atributu, `model_dump` (python i json) nebo JSON
  kódování vyhodí `G2EvictedDetail` (podtřída `BaseException`, aby ji
  nespolkl žádný `except ValueError/Exception` fallback). Během vývoje
  zachytila dvě skutečné cesty, které by jinak tiše hashovaly z RAM
  (cold open bez prefix řetězce; blokátory mimo scope) — obě opraveny,
  žádná tichá odchylka.
- Efekt (stejný plán, 6 týdnů, `--trim`): živé bloky **+20 k/týden** proti
  +160 k/týden bez vyřazení; po cold open 1,31 M vs 3,01 M bloků.
- Ekvivalence s vyřazením: zkušební reference 14/14 a sezónní reference
  58/58 `content_hash`.

## 3. Ekvivalence s referenčním enginem

Metoda: reference (`ref-build`) jede přes HTTP API testovacího serveru a
produkční SQLite s deterministickými ID. Její Tour receipts obsahují přesné
revidované požadavky; `l2-replay` je provede v L2 se stejnými ID revizí a
porovná výsledek, `change_summary` a **původní produkční `content_hash`**
(L2 ho umí bajtově přesně dopočítat z ledgeru).

| reference | revize | příkazy | výsledek |
|---|---|---|---|
| zkušební (52týdenní kalendář, 2 týdny) | seq 10–23 (14) | transition, submit/approve/draw, next-slot, confirm-result, create-edition | 14/14 shodných (opakováno po každé změně runtime, s `G2_CHECK=1`, i s `G2_EVICT=1`) |
| krátká sezóna (8 týdnů/sezónu, 3 sezóny, 32 hráčů) — průběžně | seq 10–67 (58) | vše výše + **season-transition** | 58/58 shodných, `G2_EVICT=1`, `G2_CHECK=1` |
| táž reference, snímek po doběhnutí do S2 W4 | **seq 10–125 (116)**: 16× transition, 24× submit/approve/draw, 24× next-slot, 24× confirm-result, 26× create-edition, **2× season-transition** (seq 46, 102) | | **116/116 shodných** (výsledek, `change_summary`, `content_hash`), `G2_EVICT=1`, `G2_CHECK=1`; RSS L2 na konci 813 MB vs reference 2 444 MB |

Pozn.: první přehrávaná revize je vždy po importu prefixu (seq ≤ 9) — import
sám je bajtově ověřený proti produkčnímu `content_hash` každé revize.

## 4. Bezpečnost a autorita

`scripts/experiment_gen2_l2_security.py BASE OUT.json` — každý případ na
vlastní kopii; pády jsou skutečné `os._exit` v podprocesu; závod jsou
skutečné souběžné procesy (spawn) nad jedním souborem. Výsledek:
`docs/diagnostics/experiment_gen2_p5/l2_security_matrix.json`.

| případ | výsledek |
|---|---|
| zastaralý runtime bez neuložené práce, jiný proces uložil | další krok znovu načte HEAD (plné ověření); starý potvrzený preview **odmítnut** („review again“) |
| druhý zapisovatel, zatímco první má Working Draft | **odmítnut** `G2ConflictError` (žurnál připouští jeden draft na větev); první uloží; po reopen se jeho pozdější draft obnoví |
| soubor nahrazen / odstraněn pod běžícím runtime (#2024 třída) | **odmítnuto** před krokem i v Save (dev/inode cesty ≠ otevřený soubor) |
| poškození nezměněné komponenty commitem přes SQLite | Save **odmítnut** (re-hash) |
| totéž poškození **mimo SQLite** (bajty souboru, bez change counteru) | dříve: teplý Save **prošel** (bajty šly z page cache spojení) — **díra**; nyní: re-hash přes čerstvé spojení před zámkem → **odmítnut**; cold audit také odmítá |
| poškození STARÉHO uzlu ledgeru pod teplým runtime | teplý Save **prošel** (staré uzly se mezi kroky nehashují — K-3); cold open **odmítnut** |
| výjimka v Save po zápisu revize | ROLLBACK, HEAD beze změny, opakovaný Save projde, cold audit OK |
| pád procesu: `draft_before_commit` / `save_after_entries` / `save_after_revision` / `save_before_commit` | HEAD vždy beze změny; draft (byl-li commitnut) se po reopen deterministicky obnoví a uloží; cold audit OK |
| 3 procesy × 5 příkazů souběžně, retry při konfliktu | 15/15 uloženo, žádná ztracená aktualizace, lineární řetězec, cold audit OK |
| Restore předka → pokračování → Save | komponenty = cíl; non-ancestor **odmítnut**; cold audit OK |
| plně přepodepsaný padělek sportovní hodnoty (K-7) | integrity-only open **přijme**; open se sportovním foldem **odmítne** |
| cizí Run | **odmítnut** |

Zásady, které z toho plynou:

- **`PRAGMA data_version` se nepoužívá** — ani jako důkaz integrity, ani
  jako signál. Aktuálnost runtime = jeden indexovaný řádek ukazatele větve
  přečtený před každým krokem + identita souboru. Integrita bajtů = re-hash
  při čtení / Save / cold open.
- **Kryptografická integrita ≠ sportovní správnost.** Hash-řetězec bez klíče
  nechrání před útočníkem, který vše přepočítá; padělek odhalí jen sportovní
  fold (re-derivace z modelů). Integrity-only open je proto audit režim,
  ne autorita.
- Zbytková rizika: (a) re-hash při Save čte nezměněné komponenty čerstvým
  spojením **před** zámkem; mezi tím a zámkem chrání re-hash pod zámkem na
  vlastním spojení (commit přes SQLite), ne však úprava bajtů mimo SQLite v
  tomto okně; (b) kontrola rodičovského prvku řetězce a re-read po zápisu
  jdou přes vlastní spojení; (c) staré uzly se v teplém procesu neověřují
  (K-3); (d) jeden Working Draft na větev je nová vlastnost (K-9).

### 4.1 K-1 … K-7 (aktualizace) a nové odchylky

- **K-1 až K-7** platí, jak jsou popsány v dokumentu fáze 4. Změny:
  K-3 — re-hash nezměněných komponent při Save nyní čte skutečné bajty
  souboru (čerstvé spojení); K-7 — potvrzeno znovu nad L2 (§4).
- **K-8 Vyřazení detailu zápasů z RAM (opt-in).** Detail zůstává v ledgeru,
  ale runtime ho nemá v paměti; každé jeho použití selže uzavřeně. Pohledy na
  detail historického zápasu by ho musely re-hydratovat z ledgeru
  (neimplementováno). Kontrakt dat se nemění.
- **K-9 Jeden Working Draft na větev.** Druhý souběžný zapisovatel je
  odmítnut už při prvním kroku, ne až při Save.
- **K-10 Komprimovaný formát `l2z`.** Uložené tělo = zlib(6) kanonických
  bajtů; digesty a odkazy vždy nad dekódovanými bajty; omezená dekomprese
  (256 MB), zkrácené/přeplněné/nedekódovatelné tělo selže uzavřeně.
- **K-11 Identita souboru.** Runtime odmítne pracovat, pokud cesta už
  neukazuje na otevřený soubor (nahrazení, přesun).

## 5. Měření

Prostředí: 4 CPU, Python 3.13, jeden kontejner. **Běhy se často překrývaly
(2–5 procesů na 4 jádrech)** — absolutní časy jsou horní meze; poměry ve
stejném okně jsou spolehlivější. Paměť: `VmRSS` po `malloc_trim` (`--trim`) a
počet živých bloků `sys.getallocatedblocks()` (spolehlivější než RSS po
fragmentaci).

### 5.1 Stejná práce: reference vs L2 (přehrání týchž příkazů, shodné výsledky)

Úplný řez (seq 14–125, 112 revizí, 2× season-transition; reference běžela
souběžně s 2–4 dalšími procesy, L2 replay s 1 dalším — **poměr je proto
nadsazený**, berte ho jako řádový):

| druh revize | n | reference [s] | L2 [s] | poměr |
|---|---|---|---|---|
| submit+approve+draw* | 22 | 376,9 | 5,37 | 70 |
| confirm-result | 24 | 673,3 | 3,84 | 175 |
| create-edition | 26 | 698,5 | 4,00 | 175 |
| next-slot | 24 | 815,1 | 14,32 | 57 |
| transition | 14 | 524,6 | 4,57 | 115 |
| season-transition | 2 | 73,4 | 0,82 | 89 |
| **celkem** | 112 | **3 161,7** | **32,9** | **96** |

Průběžný řez (seq 14–67), kdy obě cesty běžely ve stejném okně zátěže:

Krátká sezóna, 32 hráčů, zarovnané revize seq 14–67 (54 revizí, včetně 1×
season-transition). Reference = HTTP API + produkční SQLite (inspect +
execute + Save); L2 = runtime v procesu + vlastní SQLite ledger (execute +
Save), `G2_EVICT=1`, `G2_CHECK=1`.

| druh revize | n | reference [s] | L2 [s] | poměr |
|---|---|---|---|---|
| submit+approve+draw* | 10 | 92,8 | 1,39 | 67 |
| confirm-result | 12 | 199,8 | 0,83 | 241 |
| create-edition | 12 | 163,1 | 0,49 | 331 |
| next-slot | 12 | 229,4 | 8,95 | 26 |
| transition | 7 | 135,2 | 1,49 | 91 |
| season-transition | 1 | 20,1 | 0,24 | 82 |
| **celkem** | 54 | **840,5** | **13,4** | **63** |

\* reference loguje u přihlášek jen čas Save (provedení tří příkazů není v
logu) → poměr je pro referenci podhodnocený.

Výhrady: (1) cesty nejsou totožné — reference zahrnuje HTTP vrstvu a
produkční Saved v2 (plné řádky, plný `content_hash`, re-autentizace lineage
při každém čtení), L2 ne; rozpad reference na doménu vs HTTP/SQLite nemáme;
(2) čísla nezahrnují cold open L2 (52–56 s v týdnu 18 52týdenní sezóny se
sportovním foldem) ani `ready()` reference (35 s); (3) `next-slot` (simulace
zápasů) je v obou cestách stejná práce zápasového enginu, proto nejnižší
poměr; (4) jen 32 hráčů a 8týdenní sezóny.

### 5.2 Růst s historií (52týdenní sezóna, 32 hráčů, týž týdenní plán)

Čas jednoho týdne plánu [s] / RSS [MB]:

| týden | reference (produkce) | L2 před opravami | L2 finální bez vyřazení | L2 finální s vyřazením |
|---|---|---|---|---|
| 6 | 78 / 800 | 1,7 / 235 | 2,2 / 235 | 1,8 / 227 |
| 10 | 230 / 1 803 | 3,7 / 363 | 3,4 / 358 | 3,7 / 249 |
| 13 | 382 / 2 125 | — | — | — |
| 15 | (zastaveno) | 7,0 / 537 | 4,9 / 506 | 5,2 / 282 |
| 20 | | | | 5,1 / 1 119 † |
| 30 | | 21,8 / 1 374 | 9,7 / 1 573 | 8,5 / 1 170 |
| 40 | | | | 19,2 / 2 289 † |
| 50 | | 56,9 / 3 942 | (zastaveno v t. 34) | 25,0 / 3 794 † |
| S1 W1 (Season Transition + 1 edice) | | 19,4 | | 9,6 / 3 782 |
| S1 W5 | | | | 30,8 / 3 835 |
| S1 W13 | | | | 43,7 / 5 377 † |

† po cold reopenu (běh reopenoval po 13 týdnech: t. 18, 31, 44, S1 W5).

Celý finální běh s vyřazením (`s60-1`, start po importu v t. 6, 60 týdnů
plánu až do S1 W14 včetně Season Transition): **756 příkazů, 1 000 s kroků
+ Save, 536 s na 4 cold reopeny**, úložiště 30 → 401 MB (~6,9 MB/týden).
Odhad pro referenci na stejném plánu: řádově 15 h jen pro 1. sezónu
(kvadratický růst, §0).

Co tato data **nepotvrzují**: ohraničenou RAM. Teplý krok roste pomalu
(+20 k bloků/týden), ale **každý cold open vytvoří zhruba dvojnásobek
objektů** (bez interningu, §2 #11) a RSS skokově roste: 282 → 1 119 MB
(t. 18), 1 170 → 2 197 (t. 31), 2 303 → 3 797 (t. 44), 3 851 → 5 444
(S1 W5). Týdny po reopenu jsou také pomalejší (t. 30 8,5 s → t. 32 22,9 s).
Zbylý růst teplého kroku je téměř celý produkční `preview`
(`_prepare_from_context`, validace celého Tour): 0,53 s/příkaz v t. 40 →
1,5 s v S1 W13; transition 1,5 → 4,1 s.

Cold open se sportovním foldem (L2 před opravami): 41 s (t. 18), 77 s
(t. 31), 172 s (t. 44); finální L2: 52–56 s (t. 18), 153 s (t. 31, pod
souběžnou zátěží). Cold open je O(H) a je dnes nejdražší jednotlivou
operací.

### 5.3 Počet hráčů (týž plán: 2 turnaje × 4 hráči týdně)

| hráči | produkce: `ready()` | produkce: příkaz v 1. týdnu (execute+Save) | L2: týden plánu | L2: přírůstek úložiště/týden |
|---|---|---|---|---|
| 32 | 35 s | 4–7 s | ~2 s | ~5 MB |
| 256 | 57 s | 7–13 s | ~3 s | ~7 MB |
| 1 040 | 124 s | 13–19 s (slot 8 s + Save 9–10 s) | ~12,5 s (transition ~5 s) | ~15 MB |
| 2 000 | 285 s | 25–47 s (execute 9–26 s + Save 16–21 s); celý týden plánu 279 s | 8–9 s (transition 4,3–5,0 s, next-slot ~2,8 s); RSS 0,7–0,8 GB | ~30 MB |

Pozn. k 1 040/2 000: L2 týdny jsou následující týdny téhož plánu (ne
tytéž revize jako reference) a běžely při jiné souběžné zátěži; měření
1 040 hráčů běželo při 4–5 souběžných procesech, 2 000 při 3 — to pravděpodobně vysvětluje, proč L2
2 000 vychází rychleji než 1 040 (neověřeno izolovaným během). Import 2 000hráčové reference do L2:
20 s; cold open se sportovním foldem 24 s; RSS po open 0,7 GB (produkce po
`ready()` 1,4 GB, po týdnu 1,8 GB).

Při stejném počtu zápasů roste cena týdne s počtem hráčů (lifecycle, health,
ranking, snímky hráčů v událostech) — O(hráči) na Week Transition a
O(hráči) bajtů na každou sportovní událost.

### 5.4 Úložiště

| data | produkční SQLite | L2 | L2z (zlib) |
|---|---|---|---|
| zkušební reference (23 revizí) | 23,3 MB | 8,5 MB | 1,2 MB |
| 256 hráčů, 1 týden | 37,9 MB | 16,6 MB | — |
| 1 040 hráčů, 1 týden | 89,0 MB | 44,9 MB | — |
| 2 000 hráčů, 1 týden | 152,1 MB (+67 MB WAL) | 79,6 MB | — |
| zlib poměr na velkých L2 souborech | | | 6,8× (1 040 h.) – 8,4× (sezóna 32 h.) |

## 6. Proč cílová ambice v současném kontraktu dat nevychází

Odhad pro 2 000 hráčů a ~200 turnajů/sezónu (řádově 6 000 zápasů/sezónu):

- detail zápasů ~0,8 MB × 6 000 ≈ **5 GB JSON/sezónu** v kanonickém
  checkpointu (50 sezón ≈ 250 GB nekomprimovaně, ~30 GB zlib);
- snímek všech hráčů v každé sportovní události: 2 000 × ~2 KB ≈ 4 MB na
  událost;
- produkční `_incremental_checkpoint_fingerprint` počítá s ≤ 4 096 událostmi
  na checkpoint — 50 sezón × 52 týdnů × několik slotů tuto mez překročí;
- Tour stav nese celou historii receipts/rankingů a validuje se celý při
  každém příkazu.

Nutné (a kontrakt měnící, tedy rozhodnutí vlastníka) směry, seřazené podle
dopadu:

1. **Oddělit detail zápasu od sportovního stavu**: v kanonickém stavu jen
   výsledek + digest detailu; detail jako content-addressed blob (stále
   autentizovaný, lazy pro pohledy). Prototyp K-8 ukazuje, že teplé kroky
   detail historických zápasů nepotřebují.
2. **Delta / reference místo snímku všech hráčů** v každé události (snímek
   jen hráčů, kteří se změnili; ostatní digestem předchozího stavu).
3. **Tour: aktuální stav vs. historie** (receipts a historické rankingy do
   ledgeru; validovat jen změněné prvky).
4. **Interning neměnných hodnot při dekódování** (bez změny kontraktu):
   39 954 → 31 objektů `CalendarRankingWeek` po cold open.
5. **Streamovaný cold open** s vyřazením po událostech (špička RAM).

## 7. Srovnání čtyř enginů na stejné práci

| engine | stav na stejném plánu (krátká sezóna, 32 hráčů) | čas |
|---|---|---|
| původní engine (`buuk` `ca842d20`, reference) | S0 W4 → S2 W1 (14 týdnů, 2× Season Transition) | 2 167,8 s (jen inspect+execute+Save, bez `ready()` 35 s) |
| aktuální optimalizovaný produkční engine (`buuk` `0d7064e`, vč. #2016) | týž plán, **74/74 revizí se stejným `content_hash`** jako původní | 2 046,3 s (−6 %, v šumu souběžné zátěže); týdny S1 se stejným růstem 170–290 s/týden |
| Gen II-L (fáze 4) | podporuje jen `next-slot`/`next-match` — celou sezónu neodehraje, **nesrovnatelné**; jeho čísla z fáze 4 platí beze změny | — |
| Gen II-L2 (tato fáze) | přehrání týchž revizí, 116/116 shodných | 32,9 s pro seq 10–125 (execute+Save; bez cold openu) |

Závěr: optimalizace v `buuk` po `ca842d20` (#2016 Task Center / native full
simulation) tuto cestu (týdenní příkazy přes API + Saved v2) měřitelně
nemění; kvadratický růst s historií zůstává. Produkční engine nebyl na
2 000 hráčích srovnáván přes víc než 1 týden (§5.3), protože 1 týden trvá
~280 s a `ready()` 285 s.

Cesta doména vs HTTP/SQLite: u reference je neodděleno (měříme end-to-end
API volání). U L2 (`timers` v logu každého kroku; driver před každým
příkazem volá i samostatný inspect preview, který časovačem měřen není —
odhadem stejně drahý jako měřený `preview`): v t. 30 execute 5,85 s =
preview 2,22 + inspect ≈2,2 + apply 0,80 + increment 0,22 + journal 0,02;
Save 0,57 s. Doména (inspect + preview + apply) je tedy ~90 % času kroku
v t. 30 i v S1 W13 (29,8 s: preview 13,0, apply 0,9); vrstva ledgeru
(increment + journal + Save) ~10 %.

## 8. Handoff pro Work

- **Větev / PR:** `experiment/gen2-runtime-ledger-20261206`, Draft PR #2031,
  EXPERIMENT — DO NOT MERGE.
- **Reprodukce** (Python 3.13 venv s balíčky repozitáře; `S` = scratch):
  - import reference do L2 (jen import, bez přehrávání): `PYTHONPATH=src python scripts/experiment_gen2_season.py l2-replay SRC.sqlite STORE.l2 --log LOG --start-seq 1000`
  - reference: `PYTHONPATH=src:.:tests/api python scripts/experiment_gen2_season.py ref-build $S/ref-w8.sqlite --log $S/ref-w8.jsonl --width 8 --seasons 3 --weeks 18`
  - ekvivalence: `G2_EVICT=1 G2_CHECK=1 PYTHONPATH=src python scripts/experiment_gen2_season.py l2-replay $S/ref-w8.sqlite $S/rw8.l2 --log $S/rw8.jsonl --start-seq 9`
  - sezóna v L2: `G2_EVICT=1 PYTHONPATH=src python scripts/experiment_gen2_season.py l2-drive STORE --log LOG --weeks 60 --reopen-every 13 --trim` (STORE = kopie importované reference)
  - bezpečnost: `PYTHONPATH=src python scripts/experiment_gen2_l2_security.py STORE OUT.json`
  - srovnání: `python scripts/experiment_gen2_compare.py same-work REFLOG REPLAYLOG`, `python scripts/experiment_gen2_compare.py engines LOG_A LOG_B`
  - `--population N` u `ref-build` pro 256/1 040/2 000 hráčů (`--weeks 1`)
  - testy: `PYTHONPATH=src python -m pytest -q tests/experiment_gen2` (16 testů)
- **Soubory:** `src/beta_engine/experiment_gen2/{l2.py,runtime_l2.py,ledger.py}`,
  `scripts/experiment_gen2_{season,l2_security,compare}.py`,
  `tests/experiment_gen2/test_g2_l2z.py`, výsledky
  `docs/diagnostics/experiment_gen2_p5/{phase5_results.json,l2_security_matrix.json}`.
  Produkční kód, Master, AGENTS, ATP rešerše a `buuk` nezměněny.
- **Skutečně spuštěno na finální hlavě:** 16 testů `tests/experiment_gen2`
  (komponentové); ekvivalence, sezóna, populace a bezpečnost jsou skutečné
  běhy přes SQLite soubory (reference navíc přes HTTP API testovacího
  serveru, ne přes prohlížeč). Browser cesta ani produkční Full Simulation
  task nebyly spuštěny.
- **Omezení:** časy z běhů souběžných na 4 CPU (horní meze); RAM není
  ohraničená (cold open, Tour validace); fork, native Full Simulation,
  re-hydratace vyřazeného detailu pro pohledy a interning neimplementovány;
  K-1 … K-11 jsou neschválené odchylky.
- **Přepínače:** `G2_EVICT=1` (vyřazení detailu), `G2_CHECK=1` (křížová
  kontrola Tour fingerprintu plným výpočtem), `G2_GC_FREEZE=0`,
  `G2_SCOPE=fresh` (scope na krok — jen pro srovnání), `G2_HIST=1|2`
  (diagnostika objektů), `G2_FAULT`/`G2_CRASH` (injekce chyb).
- **Další závislost (doporučené pořadí):** interning při dekódování (bez
  změny kontraktu) → doménové oddělení detailu zápasu (rozhodnutí
  vlastníka) → Tour aktuální stav vs historie → fork/native fork v L2 →
  nativní Full Simulation task nad L2 → ATP-like zátěž (200 turnajů).
- **Model / úsilí:** doporučeno pro další implementační krok (interning,
  doménový split) silný model na vysoké úsilí — jde o zásahy do
  identity/fingerprintů s rizikem tiché odchylky; levnější dostačující
  varianta pro pouhé opakování měření a běhů: střední model na střední
  úsilí. Aktivní model této práce byl ověřen nástrojem session (silný
  model, vysoké úsilí); placené upgrady nejsou podmínkou pokračování.
