# [EXPERIMENT — DO NOT MERGE] Generace II — fáze 8: omezená simulace, segmentovaná autorita Tour (10. 12. 2026)

Navazuje na `EXPERIMENT_GEN2_PHASE7_SEGMENTED_HISTORY_20261209.md` (§9.3).
Vše je opt-in a izolované v `src/beta_engine/experiment_gen2/` a
`scripts/experiment_gen2_*`. Produkční kód, `buuk`, Master, AGENTS a ATP
rešerše se nemění. **Žádný z nových kontraktů není schválen**; jsou to
experimentální návrhy pro rozhodnutí vlastníka.

Logy a výstupy kontrol: `docs/diagnostics/experiment_gen2_p8/`.

> **Rozpracováno:** benchmarky C (1 040 hráčů) a D (2 000 hráčů) běží; §7 a shrnutí se doplní po jejich dokončení. B (256 hráčů, 52 týdnů) je hotové: `experiment_gen2_p8/b-p256.jsonl.gz`.

## 1. Architektura Gen II-L5

### 1.1 Proč L4 nestačilo

Fáze 7 ukázala, že L4 sice při cold open nedrží detail zápasů, ale každý
teplý krok dál validuje, kóduje a hashuje **celou autoritu Tour** (všechny
edice, receipty, rankingy, přechody) a **všechny kostry událostí
checkpointu**. Proto při 1 040 hráčích týden zpomalil 5,7× a RSS rostla
o ≈ 520 MB týdně (B4 skončilo na 34 ze 46 týdnů).

### 1.2 Okno a uzavřená historie

L5 provádí **stejné produkční příkazy** (stejné služby, validátory,
MatchEngine), ale nad **oknem** aktuálního stavu:

| část | v okně (RAM) | uzavřeno do segmentů |
|---|---|---|
| hráči a sportovní stav | aktuální `players` (fold od první události okna) | — |
| otevřené turnaje | edice, které ještě nejsou uzavřené | uzavřené edice (`tour.editions`) |
| rankingová okna | poslední rankingy a přechody (+ ty, které ohlásily otevřenou edici) | starší rankingy, přechody |
| receipty | receipty aktuálního týdne | `tour.receipts` (klíče `cmd:<id>`) |
| výsledky | výsledky otevřených edic | `tour.results` (jen uzavřené, pro ranking input) |
| přihlášky | přihlášky okna | `tour.submissions` (všechny, produkce je váže) |
| kostry událostí checkpointu | události od sportovního týdne nejstaršího otevřeného týdne | `cp.events` (včetně detailu zápasů) |
| lifecycle / Health | **celá historie** (viz §6.1, zbývající O(H × P)) | — |

Na hranici každého týdne se vše, co z okna vypadne, **uzavře** do
autentizovaných segmentů obsahově adresovaného úložiště a opustí RAM.
Uzavírací politika `g2.l5.closing.v1` je deterministická a je součástí
kontraktu.

### 1.3 Úložiště (`l5store.py`)

- `l5_blobs`: každá hodnota jednou, pod `sha256(kanonický text)`;
  každé čtení přepočítá hash rozbaleného textu (fyzická úroveň).
- **Segment** = seznam digestů prvků + přesné klíče; **stránka** = 64
  segmentů + Bloomův filtr klíčů. `ClosedSeq` drží `base` (počet), zmrazené
  stránky a otevřenou stránku; **kořen sekvence** váže všechny tři.
- Hlavička revize váže manifesty komponent (okno), souhrn uzavřené historie
  (kořeny všech sekvencí, K-24 stav, souhrnná fakta) a kroky (požadavky
  příkazů). `root = sha256(hlavička)`; ukazatel větve drží (revize, root).
  Otevření HEAD čte **jednu** hlavičku a okno; nic z uzavřené historie.
- `l5_index` je neautentizovaná cache lokátorů; zásah se vždy ověří proti
  autentizovanému segmentu, chybění nic nedokazuje (rozhodují Bloom stránky
  a přesné klíče otevřené stránky).

### 1.4 Tři úrovně ověření

| úroveň | co dělá | cena |
|---|---|---|
| fyzická | re-hash každého čteného blobu, kořen hlavičky, identita segmentů a stránek | O(okno) při open |
| dekódování + okno | striktní produkční dekódování okna, K-23 validace okna, K-24 fingerprint okna proti uloženému stavu | O(okno) |
| sémantická (K-20) | `audit_checkpoint` (všechny uzavřené události znovu do produkčního fingerprintu) a `replay_audit` (všechny kroky znovu produkčními službami od migrační báze, každá revize bajtově) | O(H) čas, O(okno) paměť |

## 2. Nové a revidované kontrakty (všechny NESCHVÁLENÉ)

Každý kontrakt je experimentální návrh. Shoda ledger rootu ani shoda
fingerprintů **není** důkaz produkční ekvivalence; ekvivalenci
dokládáme jen tím, co je v §5 skutečně porovnáno.

### K-21: split-invariantní fingerprint Tour

Fingerprint autority Tour se počítá jako (počet, řetězený akumulátor
digestů prvků) pro každou sekvenci Tour místo plochého `canonical_hash`
celého textu. Posun hranice okno/uzavřeno fingerprint nemění.
**Tour fingerprint se tím liší od produkčního.** Ze žádného sportovního
výpočtu se neodvozuje (ověřeno: sportovní výsledky jsou shodné s L4),
takže je to čistě změna identity revize, ne sportu.

Fáze 8 zpočátku použila K-21 i pro **checkpoint** a pro **ranking input**.
To byla chyba (§8): obojí sportovní výsledky ovlivňuje, viz K-24 a K-22 v2.

### K-22 v2: bajtově přesný `input_fingerprint` oficiálního rankingu

Produkční `_hash` (`json.dumps`, `sort_keys`, ASCII escapování) hashuje
`{hráči, results: VŠECHNY výsledky včetně expirovaných, seřazené podle
(edition_id, player_id), run_calendar}`. Fingerprint snapshotu rankingu
vstupuje do `execution_fingerprint` autorit slotu, a tím do seedů zápasů.
L5 ho skládá **přesně**: výsledky okna + uzavřená sekvence `tour.results`
(texty výsledků uzavřených edic, líně, seřazené). Patchují se všechny
moduly, které funkci importují (official, calendar_tour, tour_week,
service, `calendar_native_ranking_bridge`, ranking preview, fork reducer).
`disciplinary_zeros` a změna kalendáře Runu po uzavření vrací
`G2Unsupported` (fail closed, nepodporováno).

### K-23: validace okna s uzavřenými fakty

Produkční validátory celé historie Tour běží nad oknem. Kontroly přes
hranici (kolize identit, duplicity příkazů a edic) odpovídají uzavřené
klíče a Bloom stránky; neměnné uzavřené prvky se kontrolují jednou při
uzavření.

### K-24: bajtově přesný fingerprint checkpointu (`l5hash.py`)

`GlobalCompetitionCheckpoint.fingerprint` je `canonical_hash` celého
checkpointu `{branch_id, competition_root, events:[…], run_id,
schema_version}`. Není to jen identita: **seeduje týdenní rozvojové hody**
(`develop_and_recover`) a **command id každého zápasu slotu**. L5 proto
drží surový stav OpenSSL `SHA256_CTX` (112 B) **po uzavřených událostech**
v souhrnu uzavřené historie; okno se hashuje nad ním. Cold open stav čte,
nikdy nepřepočítává. Produkční `appended_checkpoint_fingerprint`
(přírůstek o jednu událost, jinak nové zakódování celé historie) je v L5
nahrazen týmž stavem.

- **Žádný limit 4 096 událostí.** Produkční prefixová cache nad 4 096
  událostí vypíná a padá zpět na plný hash celé historie v každém kroku.
- Stav je platformně specifický (ABI OpenSSL, endianita); identita
  `openssl.sha256_ctx.v1.<byteorder>` se kontroluje a cizí se odmítne.
- Audit stav znovu odvodí ze segmentů (`audit_checkpoint`).

### K-25: `played_continuations` včetně uzavřených

Produkce čísluje pokračování `sequence = len(checkpoint.played_continuations)+i+1`.
V L5 je `played_continuations` n-tice okna, jejíž `len()` zahrnuje
uzavřený počet (`closed_played` v souhrnu). Iterace vrací jen okno;
uzavřené identity se odmítají přes uzavřené klíče.

### K-20 pro L5 + K-26: odložený audit, kotva auditu a brána zápisu

- **Replay audit** znovu provede uložené kroky produkčními službami od
  migrační báze (jejíž zdroj byl otevřen s úplnou produkční verifikací) a
  každá revize se musí přestavět **bajtově** (manifesty, souhrn s kořeny,
  K-24 stav, kroky, oba fingerprinty). Revize Restore se ověří proti již
  auditovanému cíli; fork revize bez kroků projde přirozeně.
- **K-26 kotva auditu**: úspěšný replay zapíše `(revize, root, manifest
  kódu)`. Další replay začne u kotvy a provede jen revize zapsané po ní
  (O(nové), ne O(H)). Kotva je **zastaralá** (ignoruje se a replay začne
  od báze), když se změnil manifest kódu/závislostí (`validator_manifest`:
  SHA-256 zdrojů všech modulů `beta_engine` + verze Pythonu a pydantic)
  nebo když její revize už neleží na linii větve.
- **Brána zápisu** (`G2_L5_WRITE_GATE=1`, K-20): Save je odmítnut, dokud
  HEAD nedosáhne kotva auditu. Revize, které zapsal **tento proces** nad
  auditovanou bází, jsou důvěryhodné jen v paměti procesu (soubor je
  nemůže podvrhnout); nový proces je musí znovu přehrát.
- **Omezení K-26 (záměrně ukázané v matici)**: kotva nemá klíč. Kdo může
  zapisovat do souboru, může padělat revizi **i kotvu**; kotvený replay pak
  nic nepřehraje. Odhalí to jen úplný replay od báze. Kotva tedy zkracuje
  audit jen v modelu, kde zápis do souboru má pouze runtime. Silnější
  záruka znamená buď úplný replay (O(H) čas), nebo klíč (K-17, změna modelu
  důvěry). **Hlavní benchmarky běží bez atestace i bez brány.**

### K-28: přesné inkrementální zachycení zrcadla přihlášek a triggerů

Produkční `capture_saved_application_submissions` po **každém** kroku
vypíše a validuje všechny řádky přihlášek (O(S), při 256 hráčích ve 35.
týdnu 41 volání × ≈ 1 864 řádků = 76 000 `_load`, ≈ 3,6 s na týden). L5
v `_increment` nahrazuje toto zachycení memem klíčovaným **celou
n-ticí řádku** (všechny sloupce modelu): nový řádek projde produkčním
`_load` a `model_dump`, nezměněný se vezme z mema, nezměněná komponenta
se nekóduje vůbec. Výsledný text a fingerprint komponenty jsou bajtově
stejné jako produkční zachycení (ověřeno ekvivalencí §5.1 i porovnáním
textu komponenty). Odchylka: validace řádku proběhne jen při jeho vzniku
nebo změně, ne opakovaně při každém kroku; řádek změněný mimo runtime by
se projevil novou n-ticí, a tedy novou validací. Pozdní týden 256 hráčů
42,9 → 34,6 s (přihlášky 9,9 → 4,8 s).

### Uzavřené pouze-čtené sekvence

`tour.submissions` (všechny přihlášky: produkční replay narození,
turn-pro, posun lifecycle i důkaz rankingu vážou **všechny** fingerprinty
přihlášek) a `tour.results` (pro K-22 v2) se čtou líně a cachují podle
(base, root) sekvence.

## 3. Za hranicí 4 096 událostí (`scripts/experiment_gen2_l5_beyond4096.py`)

Událost checkpointu (slot nebo sportovní týden) nese výsledky slotu včetně
detailu zápasů: v úložišti 60 týdnů × 32 hráčů má **mediánově 1,6 MB
kanonického textu** (182 událostí = 305 MB). Checkpoint s 4 096 událostmi by
tak měl ≈ 7 GB textu; v RAM ho materializovat nelze (první verze testu tím
spadla na OOM). Proto:

1. Na 48 skutečných událostech: každý uložený text je přesně produkční
   kanonické kódování a K-24 = produkční `cp.fingerprint` =
   `canonical_hash(dump)`. Produkční fingerprint 48 událostí trvá 2,3–2,6 s
   (≈ 50 ms na událost historie, v každém kroku, kde se počítá).
2. Skutečné události zopakované na N > 4 096 a **proudově**: K-24 po
   uzavření v segmentech po 64, uložení a obnovení stavu (JSON) a okně 4
   událostí = jeden plný průchod SHA-256 přes tytéž kanonické bajty, i po
   přidání další události.

| N událostí | text | shoda K-24 / plný průchod | plný průchod | K-24 přidání 1 události |
|---:|---:|---|---:|---:|
| 4 500 | 7,6 GB | ano (i po přidání) | 6,7 s | 0,2 ms |
| 12 000 | 20,1 GB | ano (i po přidání) | 17,7 s | 0,2 ms |

3. `ClosedSeq` s 5 000 a 20 000 prvky (1 a 4 zmrazené stránky): pořadí
   přesné, všechny dotazované klíče nalezeny, 0 falešných členů z 500
   (Bloom pozitivy se vždy ověří přesnými klíči segmentu), kořen se změní při
   záměně stránky i segmentu.

Výsledek: `PASS` (`experiment_gen2_p8/beyond4096.out`). Skutečný běh přes
4 096 událostí (≈ 26 sezón při 32 hráčích a ≈ 3 událostech týdně) jsem
nespouštěl; omezení viz §6.

## 4. Detail zápasů: bezeztrátová studená vrstva (B)

L5 ukládá každý blob zlib-6 (varianta B fáze 7). Nově
`L5Store.compact_cold` + `scripts/experiment_gen2_l5_compact.py` převede
**uzavřenou** historii na xz/lzma-6. Digest je nad textem, ne nad tělem,
takže komprese **nemění žádný kořen, hlavičku ani fingerprint**; každé
nové tělo se před zápisem ověří, že se rozbalí na přesný text digestu;
dávky jsou atomické.

Úložiště 60 týdnů × 32 hráčů (`compact-e60.out`):

| | bajtů |
|---|---:|
| uzavřená historie, kanonický text | 329,6 MB |
| uzavřená historie, zlib-6 | 38,7 MB (8,5×) |
| uzavřená historie, xz-6 | **23,3 MB (14,1×)** |
| celé úložiště po VACUUM před / po | 55,8 MB / 40,2 MB |
| čas kompakce / čtení celé uzavřené historie po ní | 62 s / 1,5 s |

Kompakce je offline (≈ 5 MB/s textu, lzma je pomalé), proto ji teplý krok
nedělá. Původní autoritativní detail se **nemaže** a nic se nerekonstruuje;
varianta C (deterministická rekonstrukce, 86×) zůstává návrhem K-19 z fáze 7
a čeká na kontrakt archivace enginu.

## 5. Správnost, odolnost a funkce

### 5.1 Sportovní ekvivalence s L4 (32 hráčů, 60 týdnů)

Ze stejné báze (32 hráčů) běží L4 (referenční log) a L5; porovná se každý
krok: sportovní projekce (zápasy, výsledky, rankingy, lifecycle, health) a
**produkční fingerprint checkpointu**. 60 týdnů zahrnuje Season Transition.

Na hlavě `1b2c582b` (včetně K-28): **524 / 524 kroků, 0 sportovních
neshod, 0 neshod produkčního fingerprintu checkpointu**
(`experiment_gen2_p8/eq60-k28.out`; dřívější běh před K-28:
`eq60-l4-vs-l5.out`, stejný výsledek). Báze matice (3 týdny) je proti
prefixu téhož L4 logu shodná 27 / 27. Pozor na falešný alarm: starší
referenční log `e3-4.jsonl` vznikl před přidáním pole `cp`, takže
porovnání s ním hlásí „checkpoint mismatch 27“ (porovnává `None`);
proti `e60-4.jsonl` je shoda úplná.

Ekvivalence platí vůči L4, které je samo bajtově shodné s L2/L3 a
produkčními službami (fáze 5–7). Tour fingerprint se liší (K-21) a
neporovnává se.

### 5.2 Matice integrity a provozních selhání (`scripts/experiment_gen2_l5_check.py`)

Každý případ běží na jednorázové kopii úložiště. Padělky jsou
**znovu podepsané** (nové bloby, souhrn, kořen hlavičky, posunutý ukazatel
větve), takže je odhalí jen znovuodvození.

Hlava `1b2c582b`, báze 3 týdny × 32 hráčů: **22 případů, 0 selhání**
(`experiment_gen2_p8/matrix-final.jsonl`).

| případ | open | audit | replay | výsledek |
|---|---|---|---|---|
| `clean` | ok | ok | ok | PASS |
| `byte-window-blob` | REJECT: Blob 634513372a8e does not match its digest | — | — | PASS |
| `byte-closed-event-blob` | ok | REJECT: Blob 2acde90b66f4 does not match its digest | — | PASS |
| `byte-header` | REJECT: Revision g2-drive-000050 header does not match its bound root | — | — | PASS |
| `forged-closed-played` | ok | ok | REJECT: Replay of g2-drive-000050 differs: summary | PASS |
| `forged-ranking-fact` | ok | ok | REJECT: Replay of g2-drive-000050 differs: summary | PASS |
| `forged-cp-hash-state` | REJECT: Tour authority does not bind this checkpoint/Run/Branch | — | — | PASS |
| `forged-dropped-segment` | — | — | REJECT: Replay of g2-drive-000050 differs: summary | PASS |
| `crash-save-after-entries` | ok | ok | ok | PASS |
| `crash-save-after-revision` | ok | ok | ok | PASS |
| `crash-save-before-commit` | ok | ok | ok | PASS |
| `concurrent-writer` | ok | ok | ok | PASS |
| `command-replay` | ok | — | — | PASS |
| `disk-full` | ok | ok | ok | PASS |
| `out-of-memory` | ok | ok | ok | PASS |
| `cold-compacted` | ok | ok | ok | PASS |
| `cold-xz-byte` | ok | REJECT: Blob 2acde90b66f4 does not inflate | — | PASS |
| `anchor-incremental` | ok | — | — | PASS |
| `anchor-stale-code` | ok | — | — | PASS |
| `anchor-stale-lineage` | ok | — | — | PASS |
| `write-gate` | ok | — | ok | PASS |
| `anchor-forged-limitation` | ok | — | REJECT: Replay of g2-drive-000050 differs: summary | PASS |

Co případy znamenají: `byte-*` = poškozený bajt (bez přepodepsání);
`forged-*` = přepodepsaný padělek uzavřeného faktu, rankingu, stavu hashe
checkpointu nebo vypuštěný segment; `crash-save-*` = proces ukončený
injekcí (exit 91) po zápisu položek, po zápisu revize a před commitem;
úložiště se pak otevře, projde auditem i replayem; `concurrent-writer` =
dva runtimy nad stejnou hlavou, první odehraje týden, Save druhého
(zastaralá hlava) skončí `G2ConflictError` a nepřepíše práci prvního;
`command-replay` = uzavřený příkaz se stejným obsahem je idempotentní (nic
nového k uložení), se stejným command id a jiným obsahem odmítnut;
`disk-full` (limit stránek SQLite) a `out-of-memory` (`RLIMIT_AS`,
`MemoryError`) = běh skončí chybou, hlava zůstane na své linii a úložiště
projde open, auditem i replayem; `cold-*` = §4; `anchor-*` a
`write-gate` = K-26/K-20 (§2). Padělek uzavřeného faktu projde fyzickou i
checkpointovou kontrolou a odhalí ho až replay: to je záměrné rozdělení
úrovní (§1.4) — bez replaye nebo klíče je stav **fyzicky** ověřený, ne
sémanticky.

### 5.3 Funkce: historie, fork, Restore (`scripts/experiment_gen2_l5_functions.py`)

Úložiště A (60 týdnů × 32 hráčů, `g60-5.l5`), hlava `1b2c582b`
(`experiment_gen2_p8/functions-g60.json`, `pass: true`):

| funkce | výsledek | čas |
|---|---|---:|
| historický receipt (uzavřený) | text = autentizovaný text | 1.7 ms |
| historická edice | shoda | 2.7 ms |
| historický ranking (62 uzavřených) | shoda | 1.1 ms |
| detail zápasu (rally, timeline, stamina, 584 kB) | bajtově shodný | 0.37 s |
| fork: hlavní větev nedotčena forkem / fork hlavní větví | ano / ano | |
| fork: stejný týden, stejný sportovní výsledek | **ne** (K-13, §5.4) | |
| Restore s1w15 → s0w35 (`g2-drive-000289`, 534 předků) a další týden s0w36 | ok | 3.66 s |
| replay audit hlavní větve (538 revizí, 773 kroků) | ok | 105 s |
| replay audit forku (534 revizí) | ok | 114 s |

Replay audit 60 týdnů trvá ≈ stejně jako jejich původní simulace
(128,8 s, §7.1): znovu simuluje všechny zápasy. Kotva K-26 ho zkracuje na
nové revize (`anchor-incremental`).

### 5.4 Revize odchylek K-13, K-14, K-16 a hranic Restore

- **K-13 (sportovní identita forku)**: L5 fork je nový ukazatel se stejnou
  sportovní identitou (`sporting_branch_id`) jako zdroj. Stejný týden na
  forku a na hlavní větvi přesto dává **jiný** sportovní výsledek, protože
  command id zápasů váží revizi zdroje (`source_saved_head`), která se liší.
  Produkční nativní fork mění i sportovní identitu větve a má vlastní
  remapovací fakta (`player_slot_fork_remap`); L5 to nereprodukuje.
  Odchylka trvá; fork L5 je izolovaný (§5.3), ale není to produkční fork.
- **K-14 (tranzitivní neměnnost)**: uzavřené prvky jsou v L5 neměnné
  fyzicky (obsahová adresa, re-hash při každém čtení) a logicky (kořen
  sekvence v hlavičce). Okno se po Save mutuje jen přes produkční příkazy.
  Sdílení dekódovaných hodnot (`G2_SHARE`, fáze 6) zůstává izolované po
  Runech a větvích; líné cache uzavřených sekvencí L5 jsou klíčované
  (base, kořen) sekvence. Plný důkaz tranzitivní neměnnosti produkčních
  Pydantic modelů (vnořené seznamy) to není.
- **K-16 (invocation lease a closure fakta)**: L5 hlídá souběžné zapisovatele
  přes očekávanou hlavu ve stejné transakci (`concurrent-writer` v matici),
  identitu souboru (`assert_same_file`) a deterministickou obnovu Working
  Draftu. Produkční invocation lease (časově omezený zámek vyvolání) ani
  úplná closure fakta produkčního nativního forku L5 neimplementuje.
- **Hranice Restore**: L5 obnoví **libovolnou** uloženou revizi na linii od
  migrační báze (hlavička nese úplné okno i souhrn). Revize **před**
  migrační bází obnovit nelze (linie končí u báze) — fail closed.

## 6. Co v L5 stále roste s historií

| položka | proč | dopad | návrh |
|---|---|---|---|
| lifecycle a Health (všechny týdny × všichni hráči) | produkční `prepare_native_health_history`, `verify_calendar_native_birth_history` a `health_history_fingerprint = canonical_hash(všechny Health stavy)` čtou řetěz od týdne 0; důkaz replaye narození váže `lifecycle_fingerprints` všech týdnů | RAM i čas O(H × P) každý týden; měřeno jako `life_history` (§7) | K-27: uzavřené lifecycle/Health týdny jako segmenty + stav SHA-256 seznamu Health (jako K-24) + akumulátor fingerprintů lifecycle v důkazu místo plné n-tice; mění produkční důkazy, rozhoduje vlastník |
| `tour.submissions` | produkce váže fingerprinty **všech** přihlášek (replay narození, turn-pro, důkaz rankingu) | čtou se líně, ale v kroku, který je potřebuje, celé (O(počet hráčů s přihláškou), roste pomalu) | stejný akumulátor jako K-27 |
| `_Mirror` přihlášek | obnova zrcadla SQLAlchemy při open | ≈ 0,7 s při 256 hráčích | nízká priorita |
| replay audit | znovu simuluje všechny zápasy | O(H) čas, okno RAM; K-26 kotva zkracuje na O(nové) | paralelní replay po segmentech (nezávislé týdny) |
| ranking snapshot v každé autoritě edice | `GlobalSlot.authorities` nese pro **každou** edici celý `ranking_snapshot` (256 hráčů, týden 34: 212 řádků ≈ 0,7 MB, 8 edicí = 5,5 MB); `freeze_slot` celý slot (až 30 MB JSON) znovu validuje | slot 2,6 → 5 s mezi týdny 11 a 34; roste jen v 52týdenním okně (ne O(H)), ale je to ≈ 8× duplicitní práce | sdílený snapshot podle fingerprintu v autoritě; mění produkční schéma slotu |
| `ranking_at` pro uzavřený týden | dekóduje uzavřené rankingy postupně | O(počet rankingů) | index ordinal → segment |
| úložiště | detail zápasů ≈ 0,6 MB na zápas (kanonický text) | zlib 8,5×, xz 14× (§4) | C (K-19) až po rozhodnutí o archivaci enginu |

Celkové úložiště roste lineárně s počtem zápasů (to je správné); RAM a čas
kroku by neměly. Kde to tak není, ukazuje §7.

## 7. Měření

Stejný kontejner (4 vCPU, 15 GB RAM, bez souběžné zátěže), stejný
allocator (pymalloc + glibc malloc, beze změny `MALLOC_*`), Python 3.13.
Vše **v procesu** přes `scripts/experiment_gen2_season.py l2-drive`
(produkční příkazy nad L5 úložištěm). HTTP/SQLite cestu produkce jsem
v této fázi neměřil. „Kroky týdne“ = součet `execute` + `save` všech
příkazů týdne; RSS = `VmRSS` po posledním kroku týdne. Každý segment
benchmarku je **nový proces**, takže jeho první záznam je skutečný cold open.

### 7.1 A: 32 hráčů, 60 týdnů (2 sezóny, Season Transition), L4 vs L5

Stejná báze, stejné příkazy, sportovně i checkpointově shodné (§5.1).
Výběr týdnů (`g60-5.jsonl` = L5, `e60-4.jsonl` = L4):

| týden | L4 kroky (s) | L4 RSS (MB) | L5 kroky (s) | L5 RSS (MB) | L5 life_history (s) |
|---|---:|---:|---:|---:|---:|
| s0 w7 | 1,9 | 227 | 1,6 | 186 | 0,01 |
| s0 w19 | 1,7 | 242 | 2,1 | 196 | 0,04 |
| s0 w31 | 2,3 | 308 | 2,4 | 199 | 0,15 |
| s0 w43 | 2,5 | 407 | 2,3 | 212 | 0,21 |
| s1 w1 (Season Transition) | 3,3 | 506 | 2,8 | 214 | 0,15 |
| s1 w9 | 3,1 | 578 | 2,5 | 212 | 0,33 |
| s1 w14 | 3,6 | 640 | 3,2 | 217 | 0,35 |
| **celkem 60 týdnů** | **153,0** | max 640 | **128,8** | max **219** | |
| cold open (base) | 5,8 s / HWM 227 MB | | 1,6 s / HWM 165 MB | | |

L4 drží v RAM rostoucí okno Tour (`[147, 628, 96]` událostí/receiptů/edic
ve s1w1), L5 jen aktuální okno (`[1, 1, 4]`). RSS L5 roste za 60 týdnů
o ≈ 30 MB, L4 o ≈ 415 MB. Zbývající růst času kroku L5 tvoří
`life_history` (lifecycle/Health O(H × P), §6) a vlastní růst
52týdenního rankingového okna.

⟨BENCH⟩

## 8. Neúspěšné hypotézy a slepé uličky

1. **„Fingerprint checkpointu je jen identita, stačí ho přepočítat
   segmentově (K-21).“** Ne: seeduje rozvojové hody a command id zápasů.
   S K-21 pro checkpoint se sportovní výsledky lišily od L4 hned v prvním
   týdnu (command id). Řešení: K-24, bajtově přesný produkční hash s
   uloženým stavem SHA-256.
2. **„Ranking input stačí počítat z výsledků, které ještě můžou počítat
   (K-22 v1).“** Ne: produkce hashuje i expirované výsledky (po 52
   týdnech), a ranking fingerprint vstupuje do `execution_fingerprint`
   slotu. Divergence se objevila až v s1w7 60týdenního běhu (21 neshod).
   Řešení: K-22 v2 přesně, s uzavřenou sekvencí `tour.results`.
3. **„Stačí patchovat `calculate_calendar_official_ranking` v modulu
   official.“** Ne: `calendar_native_ranking_bridge` (a další) si funkci
   importují pod vlastním jménem. Neopatchovaný most dával jiný input
   fingerprint jen v nativní cestě. Řešení: patch všech importérů.
4. **„Lifecycle a Health lze oknovat jako Tour (poslední dva týdny).“**
   Ne: produkční příprava Health vyžaduje lifecycle od týdne 0 („Native
   Health preparation requires the original lifecycle“) a replay narození
   všechny přihlášky. Zůstává O(H × P) (§6, K-27).
5. **„RSS L5 roste kvůli historii v okně.“** Při 32 hráčích ≈ 24 MB/týden
   držela produkční memo `result_match_json` (až 4 096 položek, každá
   s detailem zápasu) a memo výsledků L2. Řešení: prořezávání podle
   počtu referencí; růst klesl pod 1 MB za 4 týdny.
6. **„tracemalloc ukáže zdroj růstu při 256 hráčích.“** Zpomalení ≈ 20×,
   běh skončil na časovém limitu bez výstupu. Růst RAM jsem proto měřil
   přímo v benchmarcích po týdnech.
7. **„Test nad 4 096 událostmi postavím z modelů v RAM.“** OOM: událost má
   ≈ 1,6 MB textu. Test je proto proudový (§3). To je zároveň argument, proč
   produkční checkpoint s plnou historií v RAM pro 50 sezón neobstojí.
8. **„Kotva auditu bez klíče stačí jako důkaz.“** Ne (případ
   `anchor-forged-limitation`): kotva jen zkracuje replay v modelu, kde do
   souboru zapisuje pouze runtime.
9. **„Brána zápisu může věřit vlastním zápisům přes soubor.“** Ne: soubor
   to nemůže odlišit od padělku. Důvěra ve vlastní zápisy je jen v paměti
   procesu; první verze brány navíc odmítala i vlastní revize po reopen.

## 9. Handoff pro Work

### 9.1 Stav a commity

Větev `experiment/gen2-runtime-ledger-20261206`, Draft PR #2031
(EXPERIMENT — DO NOT MERGE). Fáze 8 = commity od `fbc3ae2` po hlavu
uvedenou v popisu PR. Diff fáze 8 se týká jen:

- `src/beta_engine/experiment_gen2/runtime_l5.py`, `l5store.py`,
  `l5hash.py`, `l5audit.py` (nové L5);
- `scripts/experiment_gen2_l5_check.py`, `_l5_beyond4096.py`,
  `_l5_compact.py`, `_l5_functions.py` (nové), `experiment_gen2_season.py`
  (`G2_L5=1`, `l5-migrate`, oprava obnovy přerušeného týdne);
- `docs/diagnostics/` (tato zpráva, `experiment_gen2_p8/`).

L2, L3 a L4 zůstávají beze změny a reprodukovatelné (`G2_L5` nenastaveno);
L5 se zapíná `G2_L5=1` a úložiště L5 vzniká migrací `l5-migrate` z L2/L3
úložiště.

### 9.2 Skutečná produkční ekvivalence — co je a co není prokázáno

Prokázáno (32 hráčů, 60 týdnů, Season Transition): každý krok L5 dává
stejné sportovní projekce a **stejný produkční fingerprint checkpointu**
jako L4, které je bajtově shodné s L2/L3 a produkčními službami. Totéž
platí pro 3týdenní bázi matice.

Neprokázáno / odchylky:

- **Tour fingerprint se liší** (K-21). Produkční Saved v2 by L5 stav
  nepřijal bez nového kontraktu.
- Fork L5 není produkční nativní fork (K-13), chybí invocation lease
  (K-16).
- Validace řádků přihlášek jen při jejich změně (K-28), validace okna místo
  celé Tour (K-23).
- Shoda produkčního fingerprintu checkpointu je silná, ale není to důkaz
  shody všech produkčních artefaktů (Saved v2 envelope, HTTP odpovědi).
  HTTP/SQLite produkční cesta v této fázi neběžela.
- Velké populace (256 / 1 040 / 2 000) se proti L4 neporovnávaly krok
  po kroku (L4 je tam paměťově neprůchozí); ověřují je replay audit a
  produkční validátory v každém kroku.

### 9.3 Testy na finální hlavě

| test | výsledek |
|---|---|
| ekvivalence L4 vs L5, 60 týdnů × 32 hráčů | 524 / 524, 0 / 0 neshod |
| matice integrity a odolnosti (22 případů) | 22 / 22 PASS |
| funkce (historické dotazy, fork, Restore, replay obou větví) | PASS |
| za hranicí 4 096 událostí (4 500 a 12 000, proudově) | PASS |
| kompakce studené vrstvy xz (60 týdnů) | PASS, kořeny beze změny |
| ruff na L5 souborech | čisto (sezónní skript: 3× SIM115 u dlouho žijících logů, ponecháno) |
| produkční testovací sada, HTTP/SQLite cesta | **nespuštěno** (produkční kód se nemění) |

### 9.4 Doporučená architektonická rozhodnutí (pro vlastníka)

1. **Přijmout princip okna + uzavřených segmentů** (§1) jako směr Gen II.
   Je to první varianta, kde paměť běžného kroku nezávisí na délce
   historie Tour.
2. **K-24 (přesný inkrementální hash checkpointu) místo prefixového
   řetězce s limitem 4 096.** Je bajtově shodný s produkcí, a přitom
   O(1) na přidanou událost. Jde o čistou změnu implementace, ne
   sportovních pravidel.
3. **K-27: segmentovat lifecycle a Health** (dnes O(H × P), jediná
   zbývající sportovní struktura rostoucí s historií v teplém kroku).
   Mění produkční důkazy narození a Health, proto rozhoduje vlastník.
4. **Sdílený ranking snapshot v autoritě edice** (dnes 8 kopií po
   0,7 MB v každém slotu při 256 hráčích; §6). Změna produkčního schématu
   slotu.
5. **K-20 + K-26 místo K-17**: odložený audit s kotvou bez klíče a
   branou zápisu. Kotva je padělatelná s přístupem k souboru; tam, kde je
   to nepřijatelné, nastupuje plný replay (paralelizovatelný po týdnech).
6. **Detail zápasů**: B (zlib v teplém kroku, xz kompakce uzavřené
   historie) je bezpečné hned. C (rekonstrukce) až po kontraktu
   archivace enginu (K-19).

### 9.5 Další fáze (návrh)

- K-27 implementovat v experimentu a změřit 1 040 / 2 000 hráčů přes
  více sezón.
- Paralelní replay audit po týdnech (nezávislé uzavřené segmenty).
- Paralelizace: ne po zápasech (fáze 7), ale po edicích/turnajích
  s workerem, který drží dekódované vstupy slotu (nová hypotéza §6 zadání).
- HTTP/SQLite end-to-end běh L5 za produkčním API.

