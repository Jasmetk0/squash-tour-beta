# [EXPERIMENT — DO NOT MERGE] Generace II — fáze 7: segmentovaná historie a škálovatelný cold open (9. 12. 2026)

Navazuje na `EXPERIMENT_GEN2_PHASE6_BOUNDED_RUNTIME_20261208.md`. Vše je
opt-in a izolované v `src/beta_engine/experiment_gen2/` a
`scripts/experiment_gen2_*`. Produkční kód, `buuk`, Master, AGENTS a ATP
rešerše se nemění. Žádný z nových kontraktů není schválen.

Logy a výstupy kontrol: `docs/diagnostics/experiment_gen2_p7/`.

## Shrnutí

⟨SHRNUTI⟩

## 1. Kde vznikala paměťová špička cold open

Fáze 6 měřila na úložišti w19 (32 hráčů, 19 týdnů, 93 událostí, 180 zápasů,
150 MB historie): otevření L3 měl špičku 2,2 GB a po otevření držel 1,36 GB.
Příčina byla strukturální, ne alokátor:

1. **Fyzické ověření** (`verify_lineage`) četlo VŠECHNY bloby a texty všech
   položek řetězu dosažitelných z HEAD do slovníků a drželo je až do konce
   otevření.
2. **Dekódování** (`parse_checkpoint_json`) vyrobilo z celého textu
   checkpointu jeden JSON strom a z něj kompletní modely všech událostí,
   tedy úplný detail (rally, timeline, stamina log) všech historických
   zápasů naráz. Vyřazení detailu (L3, `G2_EVICT`) přišlo až PO této špičce.
3. **Sémantický fold** (`verify_competition_payload`, K-5) přehrál celou
   historii a držel přehraný checkpoint s kompletním detailem všech zápasů.

Každá z těch tří fází je O(H) v RAM, kde H je délka historie. Malloc+trim
z fáze 6 vracel paměť po špičce, špičku samotnou ale neodstranil.

## 2. Gen II-L4: tři oddělené úrovně ověření

`G2_L4=1` (vyžaduje `G2_EVICT=1` a `G2_EVICT_TEXT=1`). Fyzický formát
úložiště je stejný `g2.ledger.l2.v1` jako u L2 a L3, takže L2, L3 i L4 otevírají
bajtově shodná úložiště a baseline zůstávají reprodukovatelné. Kód:
`runtime_l4.py`, `audit_l4.py`, `l2.py` (`walk_links`, `walk_headers`).

Úroveň, kterou otevření skutečně provedlo, je vidět v `runtime.levels`
(např. `{"physical": "complete", "decode": "complete", "semantic": "stream"}`).

### 2.1 Fyzická úroveň (bajty)

`verify_lineage_bounded`:

- hlavičky revizí se ověří a projdou celou linií jako dosud;
- bloby HEAD se přečtou a ověří; **historické bloby** (dosažitelné jen
  z předků) se po dávkách 64 zahashují proti digestům a **zahodí**;
- řetěz událostí checkpointu se ověří **strukturálně** (`walk_links`:
  `link = H(run, parent, seq, entry_digest)` pro každý řádek, bez čtení
  těl). Tělo každé položky se pak při dopředném dekódování znovu zahashuje
  proti digestu vázanému v řetězu (`verify_entry`);
- ostatní (malé) sekvence HEAD a odlišné historické sufixy se procházejí
  jako dosud.

Fyzická úroveň tedy pořád ověří **každý bajt** dosažitelný z HEAD, ale
v RAM drží jen bajty HEAD.

### 2.2 Úroveň dekódování (doménové objekty)

`L4Runtime._decode_checkpoint` streamuje události HEAD jednu po druhé:

1. přečte a ověří tělo položky (pozice i rodič v řetězu);
2. dekóduje ji **přesně jako produkce**: striktní `model_validate_json`
   podle `schema_version` (GlobalSlot, CalendarNativeSportingWeek,
   CalendarFollowupKnockout); kořen soutěže přes `parse_checkpoint_json`;
3. text přidá do produkčního prefixového hashe (`hashlib` midstate po
   každé události);
4. při každé změně týdne **usadí** uzavřený týden: dokud jsou zápasy
   kompletní, spočítá `completed_tournaments` a oba fingerprinty jejich
   výsledků, pak týdnu odebere detail (`evict_detail(partial=True)`).
   V RAM tak zůstávají sportovní výsledky, `_Evicted` tripwire místo logů
   a `_TextRef` místo textu;
5. na konci provede vnější `GlobalCompetitionCheckpoint.model_validate`
   (musí zachovat identitu událostí i kořene, jinak `G2Unsupported`).
   Fingerprint modelu **i** hash uloženého textu musí oba odpovídat
   deklarovanému fingerprintu.

Nepodporované vstupy selžou uzavřeně (`G2Unsupported`): checkpoint jiný než
`calendar_sporting_checkpoint.v13`, nesplitnutá sekvence událostí, události
nebo kořen bez `schema_version` (produkce je validuje přes Union celé
struktury; L4 tento legacy vstupní kontrakt nestreamuje).

**Index historie**: `match_index` (match id → pozice události) se plní při
dekódování; `match_detail` jde přímo na pozici, znovu přečte a ověří položku
a dekóduje ji. Dekódované historické události drží omezená LRU
(`G2_L4_LRU`, výchozí 4). Po revizi K-14 (§5.2) LRU drží jen **autentizovaný
text** (neměnný `str`) a vrací vždy nový model.

### 2.3 Sémantická úroveň (`G2_L4_AUDIT`)

| režim | co dělá | RAM | čas |
|---|---|---|---|
| `full` | produkční `verify_competition_payload` nad znovu přečtenou celou HEAD | O(H) | O(H) |
| `stream` | **K-18**: omezený fold (`audit_l4.stream_fold`) | O(týden) | O(H) |
| `defer` | **K-20**: `stream` v samostatném procesu; čtení hned, zápisy čekají | O(týden) ve druhém procesu | O(H), mimo kritickou cestu čtení |
| `none` | bez sportovní re-derivace; runtime **není ověřený**, atestace se nezapisuje | — | 0 |

Hlavní benchmarky běží s `stream` nebo `none`, **bez atestace K-17**
(zadání §4).

## 3. Nové kontrakty (všechny neschválené)

### K-18: omezený sémantický fold

`stream_fold` je řádek po řádku kopie produkční smyčky
`_verify_competition_payload`. Každá odchylka je v kódu označena `K-18`:

1. Přehraná událost se s HEAD porovnává **kanonickým kódováním**:
   SHA-256 `u_text(event.model_dump(mode="json"))` se musí rovnat
   `entry_digest`, který ledger váže na danou pozici. Produkce porovnává
   modely operátorem `!=`. Rovnost kanonického kódování modelů téhož
   produkčního typu je základem každého produkčního fingerprintu. Není to
   ale totéž co `!=`, protože pole vyloučená z dumpu by se neporovnala.
2. Konečné `cp != checkpoint` se nahrazuje: stejný počet událostí,
   identický objekt kořene soutěže, každá pozice porovnaná podle (1)
   a každá porovnaná přehraná událost je pořád tentýž objekt (nebo jeho
   vyřazená kopie). Pozdější přepis uzavřeného týdne se tak odhalí.
3. `verified_states` (důkazy zdroje pro pozdější čtenáře Saved) se
   nestaví; produkce je staví jen při `source_proofs`.
4. `ctx` nese payload HEAD **bez** komponenty checkpointu (stejně jako
   kontext kroku v L2 a L3).

Přehrávání drží jen přehraný stav (`_Replayer`) s vlastním step scope.
Při změně týdne porovná uzavřené události s ledgerem, odvodí dokončené
turnaje a odebere detail. RAM tak drží zhruba jeden týden kompletních
zápasů, ne celou historii.

**Čas zůstává O(H)**: fold znovu simuluje každý zápas historie produkčním
MatchEngine. To je cena sémantického ověření, ne implementace.

### K-19: detail zápasu jako deterministická rekonstrukce (návrh, neimplementováno v úložišti)

Viz §4. Varianta C mění, co je autentizovaný obsah. Fingerprint checkpointu
je dnes SHA-256 **úplného** kanonického textu, takže uložení jen kompaktní
formy by vyžadovalo buď nový kontrakt fingerprintu (hash kompaktní formy +
manifest enginu), nebo rekonstrukci všech zápasů při každém cold open. Ani
jedno není schválené; v úložišti L4 se detail dál ukládá úplně (A).

### K-20: odložený audit s blokací zápisů

- Otevření s `defer` provede fyzickou úroveň i dekódování synchronně.
  `stream` fold **přesně téže HEAD** (`rid`, `root`) spustí v podřízeném
  procesu (`python -m beta_engine.experiment_gen2.runtime_l4 audit …`).
- Čtení (Tour view, Preview, detail) odpovídají hned; runtime je do konce
  auditu `_verified = False`.
- Execute, Save, Fork a Restore nejdřív volají `await_audit()`. Pokud
  audit selhal, skončil s jinou HEAD nebo se HEAD mezitím změnila, zápis
  se **odmítne** (`G2IntegrityError`) a runtime zůstane neověřený.
- Sonda Restore (fold cílové revize **před** jakýmkoli zápisem) běží
  i v režimu `defer` synchronně jako `stream`.

Co to **nedokazuje**: Preview zobrazený před koncem auditu může vycházet
z historie, kterou audit později odmítne. Zápis z něj ale nevznikne.
Pro UI by to znamenalo stav „ověřuje se“.

### K-17 v2: atestace vázaná na kód validátoru (dál NEschválená)

Fáze 6 vázala HMAC jen na `(run, ukazatel, sportovní větev, revize, kořen)`.
V2 (`g2_attest2`, formát `g2.attest.v2`) přidává:

- `validator_manifest()`: SHA-256 všech `.py` souborů `beta_engine` plus
  verze Pythonu a pydantic. Jakákoli změna kódu enginu, pravidel nebo
  validačního kontraktu atestaci zneplatní a vynutí nový fold. To je
  zároveň cesta migrace: staré atestace se neopravují, jen ignorují;
- označení ověřovatele (`production-fold`, `l4-stream`, …), takže je vidět,
  jakým kontraktem byla HEAD ověřena;
- řádky v1 se ignorují.

Správa klíčů zůstává otevřená. Klíč mimo soubor ledgeru nebrání padělání
uživatelem, který klíč čte (týž uživatel OS). Rotace klíče = nový fold všech
HEAD. Revokace jednotlivé atestace neexistuje (jen smazání řádku).
**Alternativa bez změny modelu důvěry je K-20** (odložený audit s blokací
zápisů): čtení jsou okamžitá, zápisy ověřené, nic se nepodepisuje.

Kontrola `experiment_gen2_attest_check.py` pod L4: 11/11
(`fc-attest.json`), včetně `same_code_attestation_skips_fold`
a `other_validator_code_folds`.

## 4. Velikost detailu zápasů: A / B / C

`scripts/experiment_gen2_detail_abc.py`, úložiště w19 (60 slotů, 180 zápasů):

| varianta | bajtů na zápas | poměr k A | cena čtení / rekonstrukce | ověření |
|---|---:|---:|---|---|
| A úplný kanonický text | 787 849 | 1× | — | — |
| B zlib-6 | 85 502 | 9,2× | 0,25 s / 180 zápasů | bezeztrátové, bajt po bajtu |
| B zlib-9 | 81 837 | 9,6× | 0,24 s / 180 | bezeztrátové |
| B zlib-9 se slovníkem předchozího slotu | 81 225 | 9,7× | 0,23 s / 180 | bezeztrátové |
| B lzma-6 | 52 054 | 15× | 0,48 s / 180 | bezeztrátové |
| C kompaktní (bez komprese) | 58 489 | 13× | **35,6 s / 180 (≈ 0,2 s na zápas)** | 180/180 bajtově shodných |
| C kompaktní + zlib-9 | 9 115 | **86×** | totéž | totéž |

**C** = událost slotu, ve které je `accepted` nahrazeno seřazeným seznamem
match id. Vstupy (zmrazené projekce hráčů, zdraví, seedy položek) jsou
v události už uloženy. Rekonstrukce spustí produkční
`calculate_match(slot, item)` a výsledný kanonický text se musí bajtově
rovnat uloženému. Shodují se tedy všechny rally, timeline, stamina logy,
statistiky, efekty i výsledky.

**Reprodukovatelnost po změně enginu** (zadání §2):

- C váže **manifest enginu**: SHA-256 zdroje každého modulu `beta_engine`,
  který rekonstrukce importuje (127 souborů), plus verze Pythonu, pydantic
  a pydantic_core. Čtenář s jiným manifestem odmítne (fail closed).
- Simulovaná budoucí změna enginu (jiný `upset_roll`): naivní re-simulace
  dá **jiné** zápasy (oba testované sloty se liší), manifest odmítne.
  Archivovaný balík zdrojů enginu (`--archive`, 127 souborů, 1,5 MB,
  288 KB zlib) zrekonstruuje všech 180 zápasů **přesně**, i když je
  „aktuální“ engine jiný.
- Samotný seed a hash vstupů nestačí. Nutné jsou původní vstupy (v události
  jsou), přesná verze algoritmu (archivovaný zdroj) a runtime. Na Python
  a pydantic je C pořád vázané; archiv je neobsahuje.

**Dopad na audit**: sémantický fold zápasy znovu simuluje tak jako tak
(K-5, K-18). Pro audit je tedy C „zdarma“. Pro detail zápasu na vyžádání
stojí ≈ 0,2 s CPU místo ≈ 0,03 s (A, čtení a dekódování). Pro cold open
bez auditu by C znamenalo rekonstrukci všech zápasů (čas O(H × cena
zápasu)), pokud se nezmění kontrakt fingerprintu (K-19).

**Doporučení**: B (lzma nebo zlib se slovníkem) je bezeztrátové,
bez změny kontraktu a hned snižuje úložiště 10–15×. C (86×) je správná
dlouhodobá volba, ale až po rozhodnutí o K-19 a o archivaci enginu.
Odhad pro cíl (50 sezón × ⟨zápasy⟩): ⟨ODHAD⟩.

## 5. Bezpečnost a produkční ekvivalence

### 5.1 Matice integrity

`scripts/experiment_gen2_l4_check.py` poškodí kopii úložiště a otevře ji na
každé úrovni (L4 `none`, `stream`, `full`, `defer` a L3 `full`). Každý
případ má očekávaný výsledek:

| poškození | L4 none | L4 stream | L4 full | L4 defer | L3 full |
|---|---|---|---|---|---|
| čisté úložiště | otevře | otevře | otevře | otevře | otevře |
| padělaná poslední událost, **přepodepsaná** (nový digest, link, kořen) | otevře ✱ | odmítne | odmítne | odmítne (při zápisu) | odmítne |
| padělaný uzavřený týden, přepodepsaný | otevře ✱ | odmítne | odmítne | odmítne | odmítne |
| změněné bajty uzavřené položky | odmítne | odmítne | odmítne | odmítne | odmítne |
| změněný blob jen předka | odmítne | odmítne | odmítne | odmítne | odmítne |
| smazaný řádek řetězu | odmítne | odmítne | odmítne | odmítne | odmítne |

✱ Očekávané: bez sémantické úrovně nic nerozliší konzistentně
přepodepsanou falešnou historii (K-7: integrita ≠ ochrana proti padělání).

Výsledky: `try.l2` 30/30 (`l4check-try.json`), w19 30/30
(`l4check-w19.json`), finální hlava ⟨FINAL⟩.

### 5.2 Revize K-13, K-14, K-16, K-17 a hranic Restore

- **K-13 (sportovní identita forku)**: beze změny. Ledger fork izoluje
  ukazatel, obsah obou větví nese stejné Branch id. Produkční nativní fork
  vydává novou sportovní identitu (`native_fork_saved_root.v2`). Kontrola
  forku pod L4: OK (`fc-fork.json`). Rozdíl kontraktu trvá.
- **K-14 (tranzitivní neměnnost)**: revize našla **nové riziko** a to je
  opravené. LRU historických událostí L4 vracela volajícím **sdílený**
  dekódovaný model. Produkční modely událostí (`GlobalSlot` a další)
  **nejsou** `frozen`, takže změna takového modelu volajícím by změnila
  každou další odpověď. LRU teď drží jen autentizovaný text a vrací vždy
  nový model. Tour modely, na které spoléhá inkrementální validace, jsou
  `frozen`; modely událostí ne. Tranzitivní neměnnost tedy **nelze
  předpokládat** pro nic, co pochází z checkpointu. Zbytkové riziko
  z fáze 6 (obejití `frozen` přes `object.__setattr__`) trvá; odhalí ho jen
  běh s `G2_CHECK=1`.
- **K-16 (Full Simulation)**: beze změny. Bez invocation lease (souběh
  brání jeden Working Draft na ukazatel) a se zúženými closure fakty
  Season Transition. Restart po pádu pod L4: OK (`fc-crash.json`). Úplná
  produkční closure fakta potřebují relační Saved a v ledgeru nejsou.
- **K-17**: v2 (§3). Hlavní benchmarky běží bez atestace.
- **Hranice Restore**: pod L4 stejně jako ve fázi 6 30 podporovaných
  hranic z 37 a restore s pokračováním shodné (`fc-rc.json`). 7
  nepodporovaných hranic (checkpoint `v3` z doby před v13, který L4 navíc
  ani nestreamuje) se odmítne `G2Unsupported` **před** jakýmkoli zápisem.
  Dál nepodporované (K-12): Restore přes uzavření sezóny a při
  nekompatibilních hodinách. Restore na hranici před v13 by vyžadoval
  migraci checkpointu, kterou produkce provádí v relačním Saved; v ledgeru
  ji nikdo nenavrhl.
- **Ledger root ≠ produkční ekvivalence.** Shoda kořene ledgeru mezi L2,
  L3 a L4 dokazuje jen, že varianty zapsaly tytéž bajty. Ekvivalenci
  s produkcí dokazují jiné věci: replay referenční produkční historie
  s `G2_CHECK=1` (každý krok porovnaný s plnou produkční validací), fold
  `full` a porovnání se samostatně spočtenými produkčními fingerprinty.
  Nepokrytá zůstává HTTP/SQLite cesta a relační Saved (§7.2).

### 5.3 Funkční kontroly pod L4

Pět kontrol fáze 6, každá spuštěná s `G2_L4=1 G2_L4_AUDIT=stream`:

| kontrola | výsledek |
|---|---|
| Full Simulation + pád a restart (`experiment_gen2_fullsim_crash.py`) | OK, shodné kořeny |
| Fork a izolace větví (`experiment_gen2_fork_check.py`) | OK |
| Restore na každou hranici + pokračování (`experiment_gen2_restore_continue.py`) | OK, 30 podporovaných, 7 odmítnutých |
| Re-hydratace detailu (`experiment_gen2_detail_check.py`) | 7/7. Napoprvé selhala: referenční plné otevření s `G2_EVICT=0` L4 odmítá. Reference je teď vždy úplné L2. |
| Atestace v2 (`experiment_gen2_attest_check.py`) | 11/11 |

Replay referenční historie s L4 (od sekvence 60, `G2_CHECK=1`, fold
`full`): 65/65 revizí shodných v obsahu i souhrnu (`eq-l4.jsonl`).
⟨EQ-STREAM⟩

## 6. Paralelní simulace zápasů slotu

`G2_PARALLEL=N` (`parallel_slots.py`) obalí produkční `accept_slot`:

- vybrané zápasy slotu spočítá `ProcessPoolExecutor` (forkserver)
  s N workery;
- worker dostane kanonický JSON slotu a vrátí kanonický JSON každého
  zápasu; rodič ho striktně dekóduje;
- nezměněný produkční `accept_slot` pak provede všechny kontroly a seřadí
  podle match id. Pořadí zápisu je tedy deterministické a nezávisí na
  pořadí dokončení.

Retry: pád workeru (`BrokenProcessPool`) restartuje pool a chybějící dávky
se spočítají znovu (stejné seedy, stejné vstupy). Po 2 restartech je
spočítá rodič. `G2_PARALLEL_CHECK=1` porovná každý paralelní zápas se
sekvenčním výpočtem bajt po bajtu.

Kontrola (`try.l2`, 2 týdny, L4 `stream`, reopen každý týden): bez poolu,
N=2 s kontrolou a N=2 s jedním pádem workeru končí na **stejném kořeni**
`b031ad88…`. 48/48 zápasů shodných se sekvenčním výpočtem, 1 restart,
0 výpočtů v rodiči.

⟨B3⟩

## 7. Měření

Prostředí: 4 vCPU, 15 GB RAM, CPython 3.13, výchozí pymalloc, pokud není
uvedeno `malloc`. Jeden měřený proces naráz, bez souběžné zátěže. Kód
`98ee322` ze zmrazeného worktree. Vše jsou in-process benchmarky; HTTP/SQLite
cesta se v této fázi neměřila.

⟨MERENI⟩

## 8. Neúspěšné hypotézy a slepé uličky

1. **„Produkční fold lze zúžit na týden jen vyřazením detailu“.** První
   `stream_fold` vynechal produkční výřez receiptů
   (`state.receipts[len(previous.receipts):]`) a selhal na receiptu
   `initialize` („command differs from its preceding owners“). Kopie
   produkční smyčky musí zůstat doslovná; proto ji refaktor nerozdělil.
2. **„Replayer může volat `close()`“.** `close()` runtime rozmrazí haldu
   (`gc.unfreeze`) celého procesu; replayer proto jen nastaví
   `_persist = None`.
3. **„Midstate SHA-256 lze uložit a cold open nemusí hashovat historii“.**
   Python `hashlib` midstate neserializuje a produkční fingerprint
   checkpointu je plochý SHA-256 celého textu. Bez nového kontraktu
   fingerprintu (segmentový Merkle strom, K-19) musí cold open přečíst
   každý bajt historie. Čas otevření proto zůstává O(H), omezená je jen
   paměť.
4. **„Simulace budoucího enginu změnou jednoho řádku“.** První pokus změnil
   kód, který reprezentativní zápasy nepoužívají, a mismatch nevznikl.
   Změna se musí trefit do skutečně provedené cesty (`adjusted_a +=
   upset_roll`). Lekce: „žádný rozdíl“ po změně enginu není důkaz
   reprodukovatelnosti.
5. **„Padělání stačí udělat přepsáním čísla v textu“.** Striktní validátory
   modelů (součty timeline, navázání na rally log) odmítnou většinu
   naivních padělků už při dekódování. Testovací padělek musí hledat
   výskyt, který strict model přijme (`_forgeries`); jinak test zkouší
   validátor, ne sémantickou úroveň.
6. **„LRU dekódovaných modelů je bezpečná, protože historie je neměnná“.**
   Ledger je neměnný, dekódované modely ne (§5.2, K-14).
7. **„Reference v kontrole detailu může být libovolný runtime“.** Pod L4
   musí být reference úplné L2, jinak se porovnává L4 samo se sebou (nebo,
   jako napoprvé, otevření selže).
⟨HYP⟩

## 9. Handoff pro Work

⟨HANDOFF⟩
