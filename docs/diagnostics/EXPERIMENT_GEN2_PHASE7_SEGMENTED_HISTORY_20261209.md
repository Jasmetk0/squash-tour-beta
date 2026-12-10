# [EXPERIMENT — DO NOT MERGE] Generace II — fáze 7: segmentovaná historie a škálovatelný cold open (9. 12. 2026)

Navazuje na `EXPERIMENT_GEN2_PHASE6_BOUNDED_RUNTIME_20261208.md`. Vše je
opt-in a izolované v `src/beta_engine/experiment_gen2/` a
`scripts/experiment_gen2_*`. Produkční kód, `buuk`, Master, AGENTS a ATP
rešerše se nemění. Žádný z nových kontraktů není schválen.

Logy a výstupy kontrol: `docs/diagnostics/experiment_gen2_p7/`.

## Shrnutí

- **Hlavní cíl splněn: strukturální příčina paměťové špičky cold open je
  odstraněná.** Nová varianta **Gen II-L4** otevírá úložiště ve třech
  oddělených úrovních: fyzické ověření bajtů, streamované produkční
  dekódování a sémantický audit. Detail historických zápasů (≈ 95 % bajtů)
  se při otevření nikdy nedrží v RAM celý.
- Na stejných úložištích je špička otevření se sémantickým auditem
  **3,5–6,6× nižší než u L3**: 7,6 GB → 1,5 GB při 1 040 hráčích,
  5,5 GB → 0,85 GB na 60 týdnech historie. Na 60 týdnech běhu 32 hráčů
  klesla špička z 4,9 GB na 1,1 GB a ledger je bajtově shodný s L2/L3.
- Dvě další příčiny paměti, které odhalila měření, jsou opravené:
  duplicitní kostry událostí (průběžné sdílení) a trojí parsování autority
  Tour při otevření.
- **Co zůstává O(H)**: čas otevření (každý bajt se hashuje, audit znovu
  simuluje každý zápas), paměť aktuálního stavu (autorita Tour se všemi
  receipty, kostry událostí, lifecycle) a **teplý krok**. Ten při 256
  hráčích zpomalí za 24 týdnů 3× (validace a kódování celé autority
  Tour v každém kroku). Odstranit to jde jen segmentací Tour a událostí
  a segmentovým fingerprintem. Obojí mění produkční kontrakty, rozhoduje
  vlastník (§9.3).
- **Detail zápasu A/B/C**: B (komprese) 9–15× menší bez změny kontraktu;
  C (deterministická rekonstrukce s archivem zdrojů enginu) 86× menší,
  ověřeno bajt po bajtu i po simulované změně enginu, ale vyžaduje nový
  kontrakt fingerprintu (K-19).
- **Paralelní zápasy slotu**: korektní a deterministické (retry, pád
  workeru, shoda se sekvenčním během), ale bez užitečného zrychlení
  (4 workery −7 % v `apply`). Brzdou není přenos.
- Nové kontrakty K-18, K-19, K-20 a K-17 v2 jsou **neschválené**. Hlavní
  benchmarky běží bez atestace. Shoda ledger rootu není důkaz produkční
  ekvivalence.
- Škálovací běhy: B2 (32 hráčů, 60 týdnů) je s L4 omezené: špička
  1,1 GB, ledger shodný s L2/L3. Větší populace ukazují, že **teplý běh
  roste s historií**: týden zpomalí 2,3–3× (B5, B6) a RSS roste o
  190–500 MB za týden (B4, B5). Celou sezónu 1 040 hráčů se změřit nepodařilo:
  po 34 ze 46 týdnů má cold open i bez auditu špičku 10,7 GB, týden je
  5,7× pomalejší a zbytek do Season Transition se do 15 GB nevejde (§7.8).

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
(`G2_L4_LRU`, výchozí 4). LRU drží jen **autentizovaný text** (neměnný
`str`) a vrací vždy nový model (§5.2, K-14).

### 2.3 Sémantická úroveň (`G2_L4_AUDIT`)

| režim | co dělá | RAM | čas |
|---|---|---|---|
| `full` | produkční `verify_competition_payload` nad znovu přečtenou celou HEAD | O(H) | O(H) |
| `stream` | **K-18**: omezený fold (`audit_l4.stream_fold`) | O(týden) | O(H) |
| `defer` | **K-20**: `stream` v samostatném procesu; čtení hned, zápisy čekají | O(týden) ve druhém procesu | O(H), mimo kritickou cestu čtení |
| `none` | bez sportovní re-derivace; runtime **není ověřený**, atestace se nezapisuje | — | 0 |

Hlavní benchmarky běží s `stream` nebo `none`, **bez atestace K-17**
(zadání §4).

### 2.4 Průběžné sdílení hodnot (oprava po B6)

B6 (256 hráčů, 24 týdnů) ukázalo, že první verze L4 omezila detail, ale
ne kostry událostí. Profil otevření úložiště z týdne 24
(`scripts/experiment_gen2_l4_memphase.py`, 121 událostí, 1 278 receiptů):

- během streamu rostly živé objekty ze 4,0 na 17,7 milionu bloků (RSS 2,8 GB);
- `share_values` z L3 běží až na konci otevření a sníží je z 22,7 na
  6,3 milionu. **72 % objektů jsou duplikáty**, hlavně snímek všech hráčů
  (`GlobalSlot.players`) v každém slotu;
- špička tak vznikne dřív, než se duplikáty sloučí, a RSS kvůli
  fragmentaci pymalloc už neklesne.

Oprava (`intern.StreamShare`, `G2_L4_STREAM_SHARE`, výchozí zapnuto):

- každá událost se sdílí hned po dekódování proti jedné kanonické tabulce
  otevření;
- tabulka `seen` se po každé události maže, takže nic nedrží původní
  duplikáty;
- pole `accepted` (záznamy zápasů s detailem) se nevstupuje: zápasy jsou
  unikátní a tabulka nesmí držet naživu detail, který se pak vyřazuje.

Pravidla shody jsou táž jako v L3 (`intern.py`): přesná rovnost
`frozen` hodnot, float podle bitů, měnitelné kontejnery se nikdy nesdílejí.
Tabulka žije jedno otevření.

**Dva neúspěšné pokusy o totéž ve `stream` foldu** (fold staví vlastní kopii
koster uzavřených týdnů):

1. Nahradit porovnané přehrané události objekty HEAD a přesměrovat identitní
   memo jako `evict_detail`. Další krok přehrávání pak přepočítával výsledek
   turnaje nad zápasy HEAD, jejichž memo přehrávač neměl, a tripwire
   vyřazeného detailu otevření **uzavřeně zastavil** (`G2EvictedDetail`).
   Správně, ale nepoužitelně.
2. Sdílet jen `players` uzavřených přehraných událostí s tabulkou HEAD.
   Korektní (matice 30/30), ale špička se nezměnila: 4,58 GB proti
   4,63 GB. Odstraněno. Špička foldu tedy nevzniká ze snímků hráčů, ale
   z dalších přehrávaných struktur (plánované zápasy, autority, přehrávaný
   stav Tour s rankingy). Jejich sloučení s HEAD vyžaduje sjednotit memo
   přehrávače a runtime (§9.3).

Měření: úložiště B6 po týdnu 24 (256 hráčů, 121 událostí, 1 278 receiptů,
`p256-w24`), jedno otevření, pymalloc
(`mem-p256w24-*.json`):

| | sdílení na konci (první L4) | průběžné sdílení |
|---|---:|---:|
| `none`: RSS na konci streamu | 2 820 MB | **1 318 MB** |
| `none`: živé bloky na konci streamu | 17,7 M | **5,0 M** |
| `none`: špička otevření (VmHWM) | 4 539 MB | **2 696 MB** |
| `none`: RSS po otevření | 3 776 MB | **2 150 MB** |
| `none`: čas otevření | 340 s | 390 s |
| `stream`: špička otevření | — | 4 634 MB |
| `stream`: čas otevření (z toho fold) | — | 1 471 s (1 060 s) |

Zbývající špička bez auditu vzniká po streamu, v produkčním dekódování
autority Tour a jejích 1 278 receiptů (5,0 → 10,0 M bloků). S auditem
dominuje `stream` fold (+1,9 GB), který staví vlastní kopii koster
uzavřených týdnů.

### 2.5 Jedno parsování autority Tour na otevření (oprava po profilu)

Profil (§7.6) ukázal, že produkční otevření parsuje autoritu Tour třikrát
ze stejného textu (`json.dumps(component["state"])`): v dekódování runtime
a dvakrát v `load_saved_lifecycle`. Každé parsování validuje všechny
receipty a znovu postaví jejich losy.

`runtime_l4.tour_parse_memo` (`G2_L4_TOUR_MEMO`, výchozí zapnuto) po dobu
**jednoho** otevření (`_load_head`) nahradí `calendar_tour.parse_tour_json`
memem podle přesného textu:

- výsledek je čistá funkce textu, pokud neběží `replay_value_scope`
  (jeho identitní memo je kontext); uvnitř scope se memo obchází;
- ukládá se jen úspěch a jen výsledek `frozen` typu (všechny stavy Tour
  jsou `FrozenInput`), sdílení je tedy stejné jako u L3 sdílení hodnot;
- po otevření se memo vyprázdní a původní funkce vrátí; ve vnořeném
  otevření (sonda Restore) se nevnořuje.

Měření (p256-w24, `none`, `mem-p256w24-none-tm.json` proti `-none-ss`):

| | jen průběžné sdílení | + jedno parsování Tour |
|---|---:|---:|
| špička otevření (VmHWM) | 2 696 MB | **2 245 MB** |
| RSS po otevření | 2 150 MB | **1 912 MB** |
| dekódování Tour, lifecycle a health po streamu | 42,6 s | 21,7 s |
| čas otevření | 390 s | 355 s |
| parsování Tour (volání / zásahy memo, try.l2 se `stream`) | 7 / 0 | 7 / 5 |

Na referenčním replayi (`eq-l4-tourmemo-check.jsonl`, `stream` fold,
`G2_CHECK=1`, 65/65) klesla špička otevření z 857 na 554 MB.
Zbývající skok po streamu (5,0 → 10,0 M bloků) je dekódování jediné
autority Tour s 1 278 receipty a lifecycle/health se 35 týdenními stavy.
To je O(H) v aktuálním stavu, které odstraní jen segmentace Tour (§9.3).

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
Odhad pro cíl (50 sezón × 200 turnajů × 31 zápasů ≈ 310 000 zápasů,
odhad z fáze 6; velikost zápasu z w19, větší populace mají větší sloty):

| varianta | úložiště detailu | čtení všech zápasů |
|---|---:|---|
| A | ≈ 245 GB | — |
| B lzma-6 | ≈ 16 GB | ≈ 14 min CPU dekomprese |
| B zlib-9 | ≈ 25 GB | ≈ 7 min |
| C + zlib-9 | ≈ 2,8 GB + archiv enginu (≈ 0,3 MB na verzi) | ≈ 17 h CPU (re-simulace) |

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
(`l4check-w19.json`). Na hlavě `3c2ae07` (s průběžným sdílením, §2.4)
`try.l2` **30/30** (`l4check-try-streamshare.json`).

### 5.2 Revize K-13, K-14, K-16, K-17 a hranic Restore

- **K-13 (sportovní identita forku)**: beze změny. Ledger fork izoluje
  ukazatel, obsah obou větví nese stejné Branch id. Produkční nativní fork
  vydává novou sportovní identitu (`native_fork_saved_root.v2`). Kontrola
  forku pod L4: OK (`fc-fork.json`). Rozdíl kontraktu trvá.
- **K-14 (tranzitivní neměnnost)**: LRU historických událostí L4 vracela
  volajícím **sdílený** dekódovaný model. Při revizi jsem to nejdřív
  vyhodnotil jako nové riziko s odůvodněním, že modely událostí nejsou
  `frozen`. **To bylo chybné**: `GlobalSlot` (přes `FrozenInput`) i všechny
  jeho vnořené typy (`PlayerSportingRecord`, `CalendarEditionAuthority`,
  plánované zápasy, `CalendarContinuationMatch`, …) `frozen` jsou. Ověřeno
  dotazem na `model_config` všech typů polí. Sdílený model z LRU je tedy
  stejně bezpečný jako každý jiný sdílený objekt runtime. LRU přesto drží
  jen autentizovaný text a vrací nový model: nezávisí to na předpokladu
  neměnnosti a stojí to jen dekódování při zásahu (§7.1). Zbytkové riziko
  z fáze 6 trvá: obejití `frozen` přes `object.__setattr__` nebo změna
  vnořeného měnitelného kontejneru. Odhalí ho jen běh s `G2_CHECK=1`.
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
Finální kontrakt (`stream` fold, K-18) na hlavě `68b1274`: replay sekvencí
61–125 s `G2_L4_AUDIT=stream G2_CHECK=1`, **65/65** revizí shodných
v receiptu, souhrnu i content hash (`eq-l4-stream-check.jsonl`). Otevření
13,8 s, špička 860 MB. Na hlavě `3c2ae07` znovu **65/65**
(`eq-l4-streamshare-check.jsonl`, otevření 9,6 s, špička 857 MB) a všech
pět funkčních kontrol výše znovu OK (`fc-*.json`).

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
0 výpočtů v rodiči. Na hlavě `3c2ae07` znovu: přenos `json` i `pickle`
(s pádem workeru, 1 restart), `G2_PARALLEL_CHECK` 12/12 v posledním
otevření, kořen `b031ad88…` (`parallel-{json,pickle}-n2-*.jsonl`).

Přenos `pickle` (`G2_PARALLEL_TRANSFER=pickle`) vrací z workeru
pickle produkčního modelu místo kanonického JSON a rodič ho nevaliduje
(kontroluje jen typ). Není to nová hranice důvěry (stejný kód, stejný
uživatel, podřízený proces), ale vypouští striktní dekódování;
`G2_PARALLEL_CHECK` zůstává jediným porovnáním se sekvenčním výpočtem.

Měření na p1040 jsou v §7.3. Závěr: korektní, ale při dnešním přenosu
detailu (≈ 0,8 MB JSON na zápas) téměř bez zrychlení.

## 7. Měření

Prostředí: 4 vCPU, 15 GB RAM, CPython 3.13, výchozí pymalloc, pokud není
uvedeno `malloc`. Jeden měřený proces naráz, bez souběžné zátěže. Kód
`98ee322` ze zmrazeného worktree. Vše jsou in-process benchmarky; HTTP/SQLite
cesta se v této fázi neměřila.

### 7.1 Cold open: stejná úložiště, L4 / L3 / L2 (B1)

Úložiště z fáze 6 (bajtově shodný formát pro všechny varianty), jedno otevření
v čerstvém procesu (`scripts/experiment_gen2_open_bench.py --queries`),
pymalloc. **L4n** = L4 se sémantickou úrovní `none` (není ověřeno), **L4s** =
L4 se `stream` foldem (K-18), **L3** a **L2** = úplný produkční fold. Žádná
varianta nepoužívá atestaci K-17. „detail“ = `match_detail` prvního,
prostředního a znovu prvního zápasu historie. Kód `98ee322` (B1m: `68b1274`,
liší se jen strukturou).

| úložiště (MB, událostí) | varianta | open (s) | VmHWM (MB) | RSS po (MB) | dekódování (s) | sémantika (s) | detail (s) |
|---|---|---:|---:|---:|---:|---:|---|
| w19 (173, 93) | L4n | 19,9 | **433** | 409 | 15,6 | — | 0,12 / 0,14 / 0,12 |
| | L4s | 58,8 | **504** | 470 | 15,7 | 39,0 | 0,11 / 0,13 / 0,12 |
| | L3 | 87,5 | 2 606 | 1 814 | | 50,5 | 0,12 / 0,14 / 0,13 |
| | L2 | 87,5 | 2 605 | 1 865 | | 50,7 | 0,13 / 0,17 / 0,12 |
| l3b-s60 (383, 182) | L4n | 53,9 | **918** | 827 | 33,5 | — | 0,16 / 0,24 / 0,16 |
| | L4s | 165,3 | **1 137** | 1 046 | 32,4 | 120,9 | 0,13 / 0,16 / 0,12 |
| | L3 | 237,1 | 5 536 | 3 492 | | 153,5 | 0,13 / 0,15 / 0,13 |
| | L2 | 226,7 | 5 536 | 3 728 | | 153,0 | 0,14 / 0,18 / 0,13 |
| p256 (226, 25) | L4n | 34,8 | **727** | 679 | 27,1 | — | 0,22 / 0,58 / 0,19 |
| | L4s | 75,0 | **813** | 751 | 26,6 | 43,9 | 0,16 / 0,43 / 0,15 |
| | L3 | 108,7 | 3 336 | 2 056 | | 57,1 | 0,15 / 0,43 / 0,17 |
| | L2 | 109,8 | 3 336 | 2 015 | | 59,8 | 0,16 / 0,43 / 0,16 |
| p1040 (569, 25) | L4n | 103,8 | **1 828** | 1 518 | 80,7 | — | 0,23 / 1,06 / 0,29 |
| | L4s | 215,2 | **2 058** | 1 671 | 74,1 | 122,7 | 0,22 / 0,95 / 0,23 |
| | L3 | 295,7 | 7 645 | 4 279 | | 163,9 | 0,23 / 0,99 / 0,27 |
| | L2 | 305,8 | 7 646 | 4 362 | | 182,1 | 0,26 / 0,99 / 0,31 |
| p2000 (644, 17) | L4n | 111,4 | **2 737** | 2 042 | 85,6 | — | 0,31 / 1,86 / 0,30 |
| | L4s | 217,0 | **2 824** | 2 187 | 75,8 | 120,8 | 0,29 / 1,72 / 0,30 |
| | L3 | 270,7 | 8 178 | 4 402 | | 153,9 | 0,30 / 1,68 / 0,31 |
| | L2 | 250,7 | 8 178 | 4 506 | | 149,5 | 0,29 / 1,64 / 0,31 |

Vliv allocatoru (B1m, týž kód, `PYTHONMALLOC=malloc`):

| | pymalloc | malloc |
|---|---|---|
| p1040 L4s: open / VmHWM / RSS po | 215 s / 2 058 / 1 671 MB | 373 s / 2 078 / 1 838 MB |
| w19 L4s | 58,8 s / 504 / 470 MB | 96,6 s / 519 / 491 MB |
| w19 L3 | 87,5 s / 2 606 / 1 814 MB | 105,9 s / 2 686 / 2 657 MB |

**Finální kód (`3c2ae07`, průběžné sdílení §2.4)**, táž úložiště, týž postup
(`b1-cold-open-streamshare.jsonl`). Kořeny shodné s řádky výše:

| úložiště | L4n open (s) | L4n VmHWM (MB) | L4n RSS po | L4s open (s) | L4s VmHWM (MB) | L4s RSS po |
|---|---:|---:|---:|---:|---:|---:|
| w19 | 19,7 | **340** (433) | 324 | 68,0 | **433** (504) | 401 |
| l3b-s60 | 47,7 | **728** (918) | 637 | 180,6 | **991** (1 137) | 849 |
| p256 | 32,8 | **669** (727) | 615 | 78,4 | **727** (813) | 678 |
| p1040 | 120,2 | **1 421** (1 828) | 1 222 | 250,8 | **1 620** (2 058) | 1 366 |
| p2000 | 135,2 | **2 354** (2 737) | 1 879 | 271,1 | **2 356** (2 824) | 1 955 |

V závorce první L4 (`98ee322`). Špička klesla o dalších 8–22 %, proti L3
celkem 3,3–7,7×.

**Finální hlava (`27e5090`, + jedno parsování Tour §2.5)**
(`b1-cold-open-final.jsonl`, kořeny opět shodné):

| úložiště | L4n open (s) | L4n VmHWM | L4s open (s) | L4s VmHWM | L4s RSS po | L3 VmHWM | L3 / L4s |
|---|---:|---:|---:|---:|---:|---:|---:|
| w19 | 19,2 | 306 | 60,7 | **397** | 375 | 2 606 | 6,6× |
| l3b-s60 | 42,5 | 604 | 170,0 | **845** | 739 | 5 536 | 6,6× |
| p256 | 36,3 | 653 | 77,9 | **685** | 647 | 3 336 | 4,9× |
| p1040 | 116,7 | 1 423 | 243,4 | **1 549** | 1 329 | 7 645 | 4,9× |
| p2000 | 115,5 | 2 354 | 266,0 | **2 352** | 1 889 | 8 178 | 3,5× |

(MB.) Proti první L4 klesla špička L4s o 17–26 % na úložištích s delší
historií (w19, l3b-s60, p1040) a o 16 % u p256. U p2000 (17 událostí)
se nezměnila: tam dominuje aktuální populace, ne historie. Časy L4s jsou
o 1–11 % kratší než na `3c2ae07`, ale o 3–23 % delší než u první L4
(cena průběžného sdílení, část je šum). Proti L3 zůstává L4s 1,0–1,5×
rychlejší a pořád 2,0–4,0× nad L4n kvůli O(H) sémantickému foldu. Historický detail zápasu stojí 0,1–2,1 s
(velikost slotu), u všech variant stejně. Časy otevření jsou o 0–25 % delší. Část rozdílu je šum
prostředí: `stream` fold, který se mezi verzemi nezměnil, se na w19
změřil jednou 39,0 s a podruhé 47,1 s. Dvě opakovaná otevření p256-w24
(`mem-p256w24-stream-ss*.json`) se naopak lišila jen o 1,7 % v čase
a 1,2 % ve VmHWM. Rozdíly časů pod ≈ 20 % mezi běhy v různých hodinách
proto nepovažuji za průkazné; rozdíly paměti této velikosti ano.

Čtení:

- **Paměťová špička cold open už neroste s detailem historie.** L4 ji
  snižuje 3–6×: na l3b-s60 z 5,5 GB na 1,1 GB, na p1040 ze 7,6 GB na
  2,1 GB. Špička L4 je jen o 7–34 % nad RSS po otevření, zatímco L3 a L2
  mají přechodnou špičku 1,4–1,9× vyšší, než kolik nakonec drží.
- **Neroste ale ani přesně O(1).** Mezi w19 (93 událostí) a l3b-s60 (182
  událostí) vzroste RSS L4 po otevření ze 470 na 1 046 MB. Rostou kostry
  uzavřených událostí slotů (zmrazené projekce hráčů, plán; detail zápasů
  už ne) a autorita Tour s receipty (7 → 23 MB textu; tabulka v §7.4).
  To je **zbývající O(H) v RAM**, viz §9.3.
- Při 2 000 hráčích dominuje **současná populace**: L4n drží 2 GB už při
  17 událostech.
- **Čas otevření zůstává O(H).** Dekódování streamuje každou událost,
  sémantický fold znovu simuluje každý zápas (`stream` je ≈ 1,3× rychlejší
  než produkční fold v L3, ale pořád lineární). L4n je 2,4–4,4× rychlejší
  než L3, ovšem bez sémantického ověření.
- **malloc pod L4 nepomáhá.** Pod malloc je otevření o 21–73 % pomalejší
  a RSS nesnižuje. Fáze 6 malloc potřebovala kvůli fragmentaci po obří
  špičce, kterou L4 odstranila. Škálovací běhy B4–B6 proto běží
  s pymalloc; B2 s malloc kvůli srovnání s L3b z fáze 6.
- Pořadí měření: pro každé úložiště běželo jako první L4n se studenou
  diskovou cache (fyzická úroveň 2,5–7,9 s proti 0,06–0,3 s u dalších
  běhů). Ostatní časy to neovlivnilo víc než o tuto hodnotu.
- Historický dotaz na detail zápasu stojí u všech variant stejně
  (0,1–1,9 s, roste s velikostí slotu). LRU textu ušetří jen čtení
  a re-hash, dekódování ne (§5.2).

### 7.2 32 hráčů, 60 týdnů, reopen každých 13 týdnů (B2)

Týž plán jako v §5.1 fáze 6 (báze `try.l2`, 2 edice × los 4, `--trim`,
`PYTHONMALLOC=malloc` pro srovnání s L3b):

| | L2 (f. 6) | L3b (f. 6) | **L4 stream** |
|---|---:|---:|---:|
| kroky celkem (s) | 952,2 | 190,3 | **155,1** |
| reopen týden 18 / 31 / 44 / 5 (s) | 44 / 87 / 136 / 202 | 53 / 115 / 206 / 255 | **34 / 69 / 145 / 215** |
| reopeny celkem (s) | 469,0 | 629,7 | **461,7** |
| end-to-end (s) | 1 426,3 | 827,9 | **651,0** |
| VmHWM (špička, MB) | 4 718 | 4 944 | **1 094** |
| max RSS kroků (MB) | 3 739 | 1 087 | 1 068 |
| RSS na konci (MB) | 3 455 | 653 | 605 |
| úložiště (MB) | 382,5 | 382,5 | 382,6 |
| kořen | `bbf8d7f0…` | `bbf8d7f0…` | **`bbf8d7f0…`** |

L4 zapsala bajtově shodný ledger jako L2 a L3 (stejná HEAD
`g2-drive-000547`). Reopen týdne 5 druhé sezóny: dekódování 49 s,
`stream` fold 150 s. Sémantický fold tvoří 70 % času reopenu a roste
lineárně s historií. **Špička paměti klesla 4,5×** a s historií roste jen
mírně: 392 → 566 → 834 → 1 094 MB (L3b: až 4,9 GB).

### 7.3 Paralelní simulace zápasů (B3)

p1040, 2 týdny (16 edicí × los 8, 224 zápasů v 6 slotech), audit `none`,
pymalloc. Všechny čtyři běhy končí na **stejném kořeni** `28cc888f…`.

| workery | kroky (s) | `apply` (s) | z toho pool (s) | přenos (MB) | VmHWM rodiče (MB) |
|---|---:|---:|---:|---:|---:|
| 0 (sekvenčně) | 69,8 | 38,7 | — | — | 1 762 |
| 1 | 107,4 | 72,2 | 55,7 | 211 | 1 752 |
| 2 | 82,0 | 47,7 | 32,3 | 246 | 1 764 |
| 4 | 66,8 | 36,1 | 22,2 | 316 | 1 756 |

Čtení:

- Determinismus a pořadí zápisu drží (stejný kořen, `G2_PARALLEL_CHECK`
  48/48 na `try.l2`, restart po pádu workeru).
- **Zrychlení je zanedbatelné** (4 workery: −7 % v `apply`, −4 %
  v krocích). N=1 ukazuje režii ≈ 0,13 s na zápas: worker serializuje
  každý zápas do kanonického JSON (≈ 0,8 MB s rally logem), rodič ho
  striktně dekóduje, a každá dávka navíc nese JSON celého slotu (≈ 6 MB).
  Výpočet zápasu sám stojí řádově stejně, takže přenos detailu sežere
  zisk.
- Amdahl: `apply` tvoří ≈ 55 % kroků. I dokonalý paralelismus zápasů by
  kroky zkrátil nejvýš ≈ 2×. Zbytek (`accept_slot`, validace, Save)
  je sekvenční produkční práce.
- RAM workerů tato tabulka nezahrnuje (VmHWM je jen rodič).

**B3b: přenos `pickle`** (hlava `3c2ae07`, jinak týž plán; kořen opět
`28cc888f…`, `b3b-pickle-par{1,4}.jsonl`):

| workery | přenos | kroky (s) | `apply` (s) | z toho pool (s) | přeneseno (MB) | VmHWM workerů celkem (MB) |
|---|---|---:|---:|---:|---:|---:|
| 1 | json (B3) | 107,4 | 72,2 | 55,7 | 211 | — |
| 1 | pickle | 127,3 | 72,3 | 55,2 | 137 | 173 |
| 4 | json (B3) | 66,8 | 36,1 | 22,2 | 316 | — |
| 4 | pickle | 95,0 | 41,3 | 23,2 | 242 | 584 |

Pickle přenese o 25–35 % méně bajtů a rodič zápas nevaliduje, čas poolu se
ale **nezměnil** (55,2 proti 55,7 s). Režie poolu tedy není přenos ani
striktní dekódování v rodiči. Zbývá strana workeru: každá dávka znovu
validuje JSON celého slotu (≈ 6 MB, snímek všech hráčů), a serializace
detailu. Rozdíl celkových kroků (95 proti 67 s) při stejném `apply` je
mimo pool a v rozmezí šumu mezi běhy (§7.1). Čtyři workery stojí ≈ 580 MB
RAM navíc. Paralelismus po zápasech je proto při dnešním tvaru slotu
slepá ulička. Rozumnější jednotkou je celý turnaj nebo týden
(§9).

### 7.4 Co v HEAD roste s historií (zdroj zbývajícího O(H) v RAM)

Velikost textu komponent HEAD (`compsize.py`, MB) a délky jejich sekvencí:

| komponenta | w19 (93 událostí) | l3b-s60 (182 událostí) | v RAM L4 |
|---|---:|---:|---|
| `calendar_player_sporting_checkpoint` | 142,8 | 291,4 | kostry událostí; detail zápasů a texty ne |
| `calendar_tour_authority` (receipty 401 → 777) | 7,3 | 23,3 | celá, dekódovaná |
| `player_lifecycle` (35 → 66 týdenních stavů) | 0,49 | 0,97 | celá |
| `player_health_state` (35 → 66) | 0,11 | 0,21 | celá |
| ostatní | 2,5 | 2,6 | celá |

Detail zápasů (≈ 95 % bajtů checkpointu) L4 v RAM nedrží. Zbytek
historie ale ano: kostry událostí slotů (projekce hráčů, plán, výsledky),
receipty Tour s plnými requesty a výsledky a týdenní stavy lifecycle
a health. Všechno lineární s H, jen s menší konstantou než detail.

### 7.5 256 hráčů, rostoucí historie (B6)

Báze `p256-l3.l2` z fáze 6 (sezóna 0, týden 10, 25 událostí), 24 týdnů,
každý týden 8 edicí × los 8 (56 zápasů), L4 `stream`, `G2_PARALLEL=4`,
reopen každých 8 týdnů, pymalloc. Kód první L4 (`98ee322`, **bez**
průběžného sdílení; to vzniklo právě z tohoto běhu, §2.4).
`b6-p256-w24.jsonl`.

| týden | kroky týdne (s) | `preview` | `apply` | `increment` | `validate` | RSS (MB) | událostí / receiptů |
|---|---:|---:|---:|---:|---:|---:|---|
| 11 | 14,6 | 0,7 | 7,6 | 2,3 | 0,4 | 910 | 28 / 265 |
| 18 | 22,7 | 1,6 | 10,0 | 3,2 | 1,0 | 1 226 | 56 / 573 |
| 19 (po reopenu) | 25,4 | 1,7 | 11,0 | 4,0 | 1,2 | 2 507 | 60 / 617 |
| 26 | 35,2 | 2,7 | 13,3 | 5,0 | 2,0 | 2 511 | 88 / 925 |
| 27 (po reopenu) | 37,2 | 3,0 | 14,5 | 5,5 | 2,4 | 3 884 | 92 / 969 |
| 34 | 45,3 | 4,2 | 14,7 | 7,3 | 3,0 | 3 751 | 120 / 1 277 |

| | |
|---|---|
| úvodní otevření | 84 s, VmHWM 939 MB |
| reopen týden 18 / 26 | 336 s / 747 s (dekódování 104 / 195 s, fold 211 / 503 s) |
| VmHWM běhu | 4 474 MB (reopen týdne 26) |
| kroky celkem / otevření celkem / end-to-end | 725 s / 1 167 s / 1 893 s |
| úložiště | 237 MB → 2 324 MB (≈ 1,6 MB na zápas při 256 hráčích) |

Čtení:

- **Teplý krok pod L4 není nezávislý na historii.** Náklad týdne se při
  stejné sportovní zátěži ztrojnásobil. `preview` a `validate` rostou
  ≈ 6–10×, `increment` 3×, `apply` 2× (§7.6).
- RSS po každém reopenu skočí a zůstane (910 → 2 507 → 3 884 MB). To byla
  kostra událostí bez průběžného sdílení; na tomtéž úložišti po týdnu 24
  dnes otevření `none` drží 2,15 GB místo 3,78 GB a špičku má 2,70 GB
  (tabulka v §2.4).
- Reopen roste rychleji než lineárně v H (336 → 747 s za +8 týdnů), protože
  roste i velikost slotů s 256 hráči.

### 7.6 Kam jde čas teplého kroku (profil)

`cProfile` jednoho týdne (44 kroků) nad úložištěm B6 po týdnu 24, L4 `none`,
hlava `3c2ae07` (`scripts/experiment_gen2_season.py` pod `-m cProfile`):

- Kroky týdne 51,5 s (bez profilu ≈ 45 s), otevření 517 s.
- **Otevření parsovalo autoritu Tour třikrát** (`parse_tour_json`,
  18,3 s každé): jednou v dekódování runtime a dvakrát v produkčním
  `load_saved_lifecycle`, pokaždé ze stejného textu. Každé parsování
  validuje všech 1 278 receiptů a znovu postaví jejich losy
  (`validate_sources` → `build_draw`, 1 508 volání). Opraveno memem
  s životností jednoho otevření (§2.5).
- V otevření dále: `_settle` 36 s (`completed_tournaments` a fingerprinty
  výsledků uzavřených týdnů), `StreamShare` 93 s, striktní
  `model_validate_json` událostí 260 s.
- V krocích rostou s historií: `preview` → `_prepare_from_context` →
  `carrier_validate` → `_validate_tour` (validace stavu Tour s rostoucími
  receipty a publikovanými výsledky, `validate_state`), a `_increment`
  (inkrementální fingerprinty a kódování komponent, jejichž velikost
  roste s receipty). Obojí je O(receiptů), ne O(změny).

**Strukturální příčina**: autorita Tour je jeden produkční model, který
obsahuje celou historii receiptů, rankingů a výsledků. Každý krok ji
validuje, mění a kóduje jako celek. L3 odstranila opakování pro
nezměněné komponenty, ale Tour se mění v každém kroku. Řešením je
segmentace Tour: uzavřené receipty a rankingy jako autentizované
segmenty, aktuální stav jako malý snapshot (§9.3). To je stejný krok
jako u koster událostí a vyžaduje změnu produkčního tvaru autority Tour.

### 7.7 2 000 hráčů, 8 týdnů realistické zátěže (B5)

Báze `p2000-l3.l2` z fáze 6 (sezóna 0, týden 8, 17 událostí), 8 týdnů,
každý týden 32 edic × los 8 (224 zápasů), L4 `stream`, `G2_PARALLEL=4`,
hlava `27e5090`, pymalloc (`b5-p2000.jsonl`). Během týdne 13 se kontejner
restartoval. Běh pokračoval nad svým úložištěm, rozpracovaný krok
dokončilo obnovení Working Draftu. Restart je tak zároveň test obnovy při
plné zátěži.

| týden | kroky týdne (s) | `preview` | `apply` | `increment` | `validate` | `save` | max RSS (MB) | událostí / receiptů |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 9 | 119,3 | 4,7 | 60,0 | 16,0 | 3,1 | 10,8 | 2 484 | 20 / 585 |
| 10 | 140,4 | 9,7 | 63,3 | 17,8 | 4,3 | 12,0 | 2 868 | 24 / 749 |
| 11 | 164,6 | 12,5 | 69,3 | 21,4 | 5,8 | 12,6 | 3 470 | 28 / 913 |
| 12 | 184,2 | 14,2 | 74,5 | 24,3 | 7,7 | 13,6 | 4 082 | 32 / 1 077 |
| 13 (restart) | 212,9 | 17,5 | 84,5 | 30,5 | 9,7 | 15,0 | 4 449 | 36 / 1 241 |
| 14 | 254,7 | 24,6 | 102,4 | 36,2 | 11,7 | 13,6 | 4 508 | 40 / 1 405 |
| 15 | 264,8 | 22,4 | 100,0 | 38,0 | 13,2 | 16,0 | 5 301 | 44 / 1 569 |
| 16 | 277,1 | 23,0 | 105,1 | 41,8 | 15,0 | 16,6 | 6 274 | 48 / 1 733 |

| | |
|---|---|
| úvodní otevření (17 událostí) | 251 s, VmHWM 2 617 MB |
| otevření po restartu (33 událostí, 1 078 receiptů) | **1 351 s, VmHWM 4 927 MB**, RSS po 4 305 MB |
| závěrečný reopen ve stejném procesu (49 událostí) | **ukončen pro nedostatek paměti** (exit 137) po ≈ 42 min, RSS procesu 11,9 GB |
| kroky 8 týdnů | 1 636 s |
| úložiště | 644 MB → 5 759 MB (≈ 2,3 MB na zápas při 2 000 hráčích) |

Čtení:

- **Teplý běh při 2 000 hráčích není paměťově omezený.** RSS roste
  ≈ 500 MB za týden, i když se detail všech zápasů každý týden vyřadí
  (+224 vyřazených zápasů za týden, ověřeno počítadlem `evicted`). Živé
  objekty rostou o ≈ 3 milióny bloků za týden. Jsou to nové kostry
  událostí (snímek 2 000 hráčů v každém slotu) a receipty Tour
  (164 za týden, každý s polem a rankingem). V teplém běhu se nesdílejí,
  průběžné sdílení (§2.4) běží jen při otevření. Doporučení: sdílení
  nových hodnot při uzavření týdne. Vyžaduje ale ověřit, že identitní
  mema produkce (`replay_scope`, prefixové řetězy) výměnu vnořených
  objektů snesou. To jsem v této fázi neudělal, proto to není zapnuté.
- **Čas týdne se za 8 týdnů zvýšil 2,3×** při stejné zátěži. Rostou
  všechny složky kromě simulace zápasů: `preview` 5×, `validate` 5×,
  `increment` 2,6×. Příčina je stejná jako v §7.6: celá autorita Tour
  v každém kroku.
- **Reopen ve stejném procesu po 8 týdnech teplého běhu se nevešel do
  15 GB.** Zavřený runtime uvolní objekty, ale pymalloc vrátí systému
  jen prázdné arény. Fragmentovaná halda teplého běhu (≈ 6 GB) tak zůstane
  a nové otevření (špička ≈ 5 GB už při 33 událostech) se k ní přičte.
  Produkčně to znamená: dlouhý teplý běh velké populace by měl reopen
  dělat v novém procesu. B4 proto běží po segmentech v nových procesech.
- **Otevření roste rychleji než historie.** 17 → 33 událostí znamená
  5,4× delší otevření a 1,9× vyšší špičku. Při 2 000 hráčích jsou
  hlavním O(H) stavem receipty Tour, ne detail zápasů.

### 7.8 1 040 hráčů, cíl jedna celá sezóna (B4) — 34 ze 46 týdnů, Season Transition nedosaženo

Plán: báze `p1040-l3.l2` (sezóna 0, týden 10, 25 událostí), 46 týdnů
včetně Season Transition (týden 52), každý týden 16 edic × los 8
(112 zápasů), `G2_PARALLEL=4`, hlava `27e5090`. Běh je rozdělený na
segmenty v nových procesech (po OOM v B5), takže každé pokračování je
skutečný cold open. První dvě otevření používala audit `stream`, další
kvůli ceně obnovy po restartech `none` (teplé kroky to neovlivňuje).
`b4-p1040.jsonl`.

**Výsledek: 34 dokončených týdnů (do týdne 45 sezóny 0), Season Transition
nedosaženo.** Prostředky na zbytek nestačí:

- cold open po 34 týdnech (bez auditu) má špičku **10,7 GB** a trvá
  27 min;
- teplý běh přidává ≈ 520 MB RSS za týden (po 13 týdnech segmentu
  11,4 GB);
- zbylých 12 týdnů se tak do 15 GB nevejde ani v jednom, ani ve dvou
  segmentech.

Dalšími omezeními byly tři restarty kontejneru a tři chyby obnovy driveru
(níže).

| týden | kroky týdne (s) | `preview` | `apply` | `increment` | `validate` | max RSS (MB) | událostí / receiptů |
|---|---:|---:|---:|---:|---:|---:|---|
| 11 | 38,2 | 1,9 | 18,3 | 5,6 | 1,3 | 1 702 | 28 / 481 |
| 15 | 47,4 | 3,9 | 17,9 | 7,4 | 2,1 | 2 353 | 44 / 817 |
| 19 | 97,0 | 7,3 | 41,3 | 14,8 | 4,5 | 2 694 | 60 / 1 153 |
| 23 | 99,8 | 8,7 | 34,4 | 16,5 | 6,2 | 4 248 | 76 / 1 489 |
| 27 | 129,5 | 12,5 | 41,2 | 22,0 | 6,9 | 6 041 | 92 / 1 825 |
| 31 | 159,4 | 14,5 | 51,6 | 25,2 | 9,1 | 8 029 | 108 / 2 161 |
| 35 | 165,0 | 16,0 | 44,4 | 34,1 | 9,3 | 5 396 | 124 / 2 497 |
| 39 | 184,4 | 15,8 | 59,4 | 33,7 | 9,5 | 7 696 | 140 / 2 833 |
| 43 | 218,9 | 22,9 | 60,4 | 42,3 | 12,8 | 10 222 | 156 / 3 169 |

| cold open (nový proces) | audit | čas | VmHWM | RSS po |
|---|---|---:|---:|---:|
| týden 10, báze (25 událostí) | stream | 181 s | 1 707 MB | 1 569 MB |
| týden 16 (≈ 48 událostí, 901 receiptů) | stream | 706 s | 3 866 MB | 3 326 MB |
| týden 16 | none | 276 s | 2 149 MB | 1 954 MB |
| týden 31 (≈ 108 událostí, 2 161 receiptů) | none | 952 s | 5 322 MB | 4 502 MB |
| týden 45 (≈ 160 událostí, 3 300 receiptů) | none | **1 597 s** | **10 718 MB** | 8 206 MB |

| | |
|---|---|
| kroky 34 týdnů | 4 621 s (77 min) |
| cold openy celkem (7, včetně neúspěšných pokusů o obnovu) | 7 115 s |
| úložiště | 597 MB → 11 983 MB (≈ 3,0 MB na zápas včetně kostry) |

Čtení:

- **Při stejné zátěži zpomalil týden 5,7×** (38 → 219 s za 32 týdnů).
  Simulace zápasů (`apply`, většinou pool) rostla 3,3×, validace a kódování
  stavu Tour (`preview`, `increment`, `validate`) 8–12×.
- **Cold open bez auditu roste superlineárně.** Mezi týdnem 31 a 45
  vzrostl počet událostí 1,5× a špička 2×. Tvoří ji dekódovaný aktuální stav
  (autorita Tour se 3 300 receipty, kostry událostí s projekcemi 1 040
  hráčů, týdenní lifecycle/health), ne detail zápasů. L4 detail drží
  omezený.
- **Teplá RAM roste lineárně** (≈ 520 MB za týden), jako v B5.
- **Chyby driveru `l2-drive` při obnově, ne runtime.** Produkce ve všech
  třech případech správně odmítla nekonzistentní příkaz:
  - `Edition identity already exists` (znovu založená edice);
  - `Command ID already has a different payload` u přihlášky;
  - totéž u čísla slotu.

  Driver teď přeskočí kroky, které už mají receipt (`7fdacbc`, `e28f37e` a
  poslední commit). Obnovený běh může přihlásit hráče jinak než běh bez
  přerušení, proto se kořen B4 nesrovnává s referencí.

## 7A. Stav kódu a složitost

Cyklomatická složitost změřená nástrojem `radon` (CodeScene samotný v této
session nemám). Refaktory fáze 7, chování beze změny (ověřeno stejnými
kořeny a maticí):

- `L2Runtime.evict_detail` F (54) → C (19), `_prune_scope` E (40) →
  pod C. Rozdělení na `_prune_identity`, `_prune_tour_json`,
  `_evict_texts`, `_repoint_knockouts` a modulové pomocníky;
- `runtime_l4`: dekódování rozdělené na `_checkpoint_frame`, `_read_event`,
  `_stream_events`, `_decode_checkpoint`; `audit_l4`: `_ClosedWeeks`;
- skripty: `_Driver` (`l2-drive`), `run_case`, `child_main`.

Zbývající místa se složitostí D a horší (nepotlačená):

| funkce | složitost | proč zůstává |
|---|---|---|
| `audit_l4.stream_fold` | F (60) | Záměrně doslovná kopie produkční `_verify_competition_payload` (sama F 90) s označenými odchylkami K-18. Rozdělení by zničilo porovnatelnost řádek po řádku; první pokus o zjednodušení selhal (§8.1). Správné řešení je přesunout omezený fold do produkce. |
| `L2Runtime.save` | E (31) | Zápis revize s kontrolami ukazatele, rodiče a Working Draftu; kandidát na další refaktor. |
| `l2.import_run_l2`, `migrate.import_run` | E (35), D (30) | Jednorázová migrace z relačního Saved. |
| `experiment_gen2_fullsim.run` | E (34) | Testovací skript s injekcí pádů. |
| `_Pass.walk`, `L2Runtime._decode` | D (22) | Rozvětvení podle typů hodnot / komponent. |

Rozsah fáze 7 proti `e7c410d`: 20 souborů v `src` a `scripts`,
+2 332 / −326 řádků, vše pod `experiment_gen2`.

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
6. **„Modely událostí nejsou `frozen`“ (moje chyba při revizi K-14).** Tvrzení
   jsem napsal bez ověření, opravu LRU jsem na něm postavil a uvedl ho
   i v commitu `98ee322`. Ověření `model_config` ukázalo opak (§5.2).
   Oprava LRU zůstává jako obrana, která na neměnnosti nezávisí. Lekce
   z fáze 6 platí i pro mě: tvrzení o neměnnosti se ověřují, ne předpokládají.
7. **„Reference v kontrole detailu může být libovolný runtime“.** Pod L4
   musí být reference úplné L2, jinak se porovnává L4 samo se sebou (nebo,
   jako napoprvé, otevření selže).
8. **„Sdílení hodnot na konci otevření (L3 `share_values`) stačí“.** Sníží
   živé objekty z 22,7 na 6,3 milionu, ale až po špičce. Pymalloc
   uvolněné arény po fragmentaci nevrátí, takže RSS zůstane na úrovni
   špičky. Sdílet se musí průběžně (§2.4).
9. **„malloc pod L4 sníží RSS jako ve fázi 6“.** Nesníží a otevření
   zpomalí o 21–73 % (§7.1). Fáze 6 ho potřebovala kvůli obří špičce, kterou
   L4 odstranila.
10. **„Paralelní zápasy brzdí JSON přenos detailu“.** Pickle přenese o třetinu
    méně bajtů bez validace v rodiči a čas poolu je stejný (§7.3, B3b).
    Režie je na straně workeru (validace JSON celého slotu v každé dávce
    a serializace detailu).
11. **„Špičku `stream` foldu tvoří snímky hráčů“.** Sdílení `players`
    uzavřených přehraných událostí s HEAD špičku nezměnilo (4,58 proti
    4,63 GB). Převzetí objektů HEAD do přehrávání skončilo uzavřeně
    (`G2EvictedDetail`) (§2.4).
12. **„Teplý krok L3/L4 je nezávislý na historii“.** Fáze 6 to ukázala pro
    Preview na 32 hráčích. Při 256 hráčích a 44 receiptech týdně roste
    týden ze 14,6 s na 45 s za 24 týdnů (§7.5). Validace a kódování
    autority Tour jsou O(receiptů).
13. **„Zbývající špičku bez auditu tvoří jen kostry událostí“.** Velkou část
    tvořilo trojí parsování téže autority Tour (§2.5, §7.6).


## 9. Handoff pro Work

### 9.1 Výsledek

- **Gen II-L4** (`G2_L4=1`) odděluje tři úrovně otevření: fyzické
  ověření bajtů (historie se zahashuje a zahodí), streamované produkční
  dekódování s týdenním vyřazením detailu a sémantickou úroveň
  `none | stream | defer | full`.
- **Strukturální příčina paměťové špičky cold open je odstraněna.**
  Detail zápasů historie se při otevření nikdy nedrží celý. Špička je
  3,5–6,6× nižší než u L3 na stejných úložištích (L4 se `stream` auditem; bez auditu až 8,5×; §7.1).
  Na 60 týdnech 32 hráčů klesla špička běhu ze 4,9 GB (L3b) na 1,1 GB,
  při bajtově shodném ledgeru (§7.2).
- Profil a B6 odhalily dvě další příčiny paměti a času a obě jsou
  opravené: duplicitní kostry událostí (průběžné sdílení, §2.4) a trojí
  parsování autority Tour (§2.5).
- Varianty detailu zápasu A/B/C jsou změřené. C je ověřené bajt po bajtu
  i po simulované změně enginu (s archivem zdrojů) (§4).
- Paralelní zápasy slotu jsou korektní (deterministické, retry, pád
  workeru), ale bez užitečného zrychlení (§6, §7.3).
- L2 a L3 zůstávají reprodukovatelné: stejný formát úložiště, stejné
  kořeny.

### 9.2 Nové kontrakty (všechny neschválené, rozhoduje vlastník)

| | co mění | stav |
|---|---|---|
| K-18 | sémantický fold po týdnech; porovnání kanonickým kódováním a digestem ledgeru místo `!=` modelů | implementováno, 65/65 s `G2_CHECK=1` |
| K-19 | detail jako deterministická rekonstrukce + manifest/archiv enginu; nový kontrakt fingerprintu | jen návrh a měření |
| K-20 | odložený audit v podřízeném procesu; zápisy čekají a selžou uzavřeně | implementováno |
| K-17 v2 | atestace vázaná na manifest validátoru | implementováno, **neschváleno**, mimo benchmarky |
| L4 sdílení | průběžné sdílení `frozen` hodnot; memo parsování Tour na jedno otevření | experimentální optimalizace, stejná pravidla jako L3 |

Bez změny: K-13 (fork nevydává novou sportovní identitu), K-16 (bez
invocation lease, zúžená closure fakta), 7 nepodporovaných hranic
Restore (checkpoint v3). Shoda ledger rootu **není** důkaz produkční
ekvivalence (§5.2).

### 9.3 Omezení a doporučení pro další fázi

1. **Segmentovat autoritu Tour a kostry uzavřených událostí.** Zbývající
   O(H) v RAM i čas teplého kroku pochází z produkčních modelů, které
   nesou celou historii: Tour (receipty, rankingy, publikované výsledky),
   kostry událostí slotů a týdenní stavy lifecycle a health (§7.4–7.6).
   Návrh: aktuální snapshot (otevřené edice, poslední ranking, aktuální
   hráči) a uzavřené segmenty po týdnech. Každý segment má digest
   a výsledky, které z něj potřebují pozdější kroky (dokončené turnaje,
   body, ranking k datu). Vyžaduje to změnu produkčního tvaru Tour
   a pravidel validace receiptů. **Rozhodnutí vlastníka.**
2. **Paměť teplého běhu velké populace.** Při 2 000 hráčích roste RSS
   ≈ 500 MB za týden (§7.7), protože nové kostry a receipty se nesdílejí
   a s historií rostou. Krátkodobě: sdílení nových hodnot při uzavření
   týdne (nejdřív ověřit identitní mema produkce) a reopen v novém
   procesu místo ve stejném. Dlouhodobě to řeší bod 1.
3. **Segmentový fingerprint (Merkle) místo plochého SHA-256 checkpointu.**
   Bez něj musí cold open přečíst a zahashovat každý bajt historie (čas
   O(H)). Spolu s bodem 1 je to jediná cesta k otevření nezávislému na
   délce historie. Je to zároveň předpoklad varianty C.
4. **Sémantický audit**: `stream` zůstává O(H) v čase, protože znovu
   simuluje všechny zápasy. Doporučuji K-20 (čtení hned, zápisy po auditu)
   jako výchozí místo K-17. S body 1 a 3 lze ukládat výsledek auditu
   po segmentech, takže nový audit projde jen nové segmenty.
5. **Detail zápasu**: hned B (lzma nebo zlib se slovníkem, bezeztrátové,
   10–15× méně místa, bez změny kontraktu). C (86×) až po K-19
   a rozhodnutí o archivaci enginu a vazbě na verzi Pythonu a pydantic.
6. **Paralelismus**: ne po zápasech. Kandidáti jsou celé turnaje nebo
   týdny nezávislých edicí, nebo sdílený slot ve workeru (poslat slot
   jednou, ne v každé dávce). Amdahl: simulace zápasů tvoří jen ≈ 55 %
   kroků.
7. **Limit 4 096 událostí** v prefixovém řetězu produkčního checkpointu
   (`_incremental_checkpoint_fingerprint`): nad ním L3 i L4 vrací
   `G2Unsupported`. Událost je slot nebo sportovní týden, ne turnaj:
   v našich plánech vzniká 4–5 událostí za týden (B6: 121 událostí po
   34 týdnech), takže limit přijde zhruba po 17–19 sezónách. Cíl 50
   sezón ho tedy překročí. Bod 3 ho odstraní.
8. Nezměřeno: celá sezóna 1 040 hráčů včetně Season Transition (B4 34 ze 46 týdnů; cold open po 34 týdnech 10,7 GB, §7.8), HTTP/SQLite cesta, relační Saved, produkční testovací
   sada (produkční kód se nemění).

### 9.4 Testy na finální hlavě

Kód na `27e5090`; pozdější commity mění jen dokumentaci a měření.
Všechny běhy jsou in-process nad dočasnými kopiemi úložišť.

| kontrola | výsledek | výstup |
|---|---|---|
| pyflakes `experiment_gen2` + skripty `experiment_gen2_*` | čisté | — |
| `pytest tests/experiment_gen2` (ledger, l2z, pravidla Restore; jednotkové testy z fází 4–6) | 19 passed | — |
| matice integrity (`experiment_gen2_l4_check.py`, `try.l2`, 6 případů × 5 úrovní) | **30/30** | `l4check-try-tourmemo.json` |
| replay referenční produkční historie, sekvence 61–125, `G2_CHECK=1`, `stream` fold | **65/65** (receipt, souhrn, content hash) | `eq-l4-tourmemo-check.jsonl` |
| 2 týdny `l2-drive` s reopen každý týden | kořen `b031ad88…` | — |
| paralelně N=2 `json` + `G2_PARALLEL_CHECK` | 12/12, kořen `b031ad88…` | — |
| paralelně N=2 `pickle` + kontrola + pád workeru | 1 restart, 12/12, kořen `b031ad88…` | — |
| Full Simulation, pád a restart | OK (4 běhy s pádem, fingerprinty shodné s referencí) | `fc-crash.json` |
| Fork a izolace větví | OK (13 kontrol) | `fc-fork.json` |
| Restore na každou hranici + pokračování | OK (10 kontrol; 30 podporovaných, 7 odmítnutých hranic) | `fc-rc.json` |
| Rehydratace detailu proti úplnému L2 | 7/7 | `fc-detail.json` |
| Atestace v2 | 11/11 | `fc-attest.json` |

Nespuštěno: produkční testovací sada (produkční kód se nemění), HTTP/SQLite
cesta, prohlížeč. Na předchozí hlavě `3c2ae07` prošla stejná sada se stejnými
výsledky (`l4check-try-streamshare.json`, `eq-l4-streamshare-check.jsonl`).

### 9.5 Soubory

- Kód: `src/beta_engine/experiment_gen2/runtime_l4.py`, `audit_l4.py`,
  `intern.py` (`StreamShare`), `parallel_slots.py`, `l2.py`
  (`walk_links`, `walk_headers`), `runtime_l2.py` (refaktor vyřazení).
- Skripty: `scripts/experiment_gen2_l4_check.py`,
  `experiment_gen2_detail_abc.py`, `experiment_gen2_l4_memphase.py`,
  `experiment_gen2_season.py` (`l2-drive`), `experiment_gen2_open_bench.py`.
- Měření a výstupy kontrol: `docs/diagnostics/experiment_gen2_p7/`.

