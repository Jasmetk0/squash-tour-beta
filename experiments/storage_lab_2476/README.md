# Gen II · Úložiště dlouhých kariér · experiment 01

**NÁVRH / HOLD · 28. 12. 2026** · Základ [0320f712](https://github.com/Jasmetk0/squash-tour-beta/commit/0320f71255990451645d081be006a4d7ee0c7156). Samostatný experiment bez napojení na aplikaci. Žádné rozhodnutí o formátu, změna Masteru, výchozího RNG, pravidel populace či převod starých kariér. Produktové schválení před integrací zůstává u Radima.

Opora v Masteru v90 §§3.2, 6.9–12, 7.7, 8, 24, 31.37, 31.41 a pravidlech autoritativního Rally Logu. [Koordinace #2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476), návrhy [#2469](https://github.com/Jasmetk0/squash-tour-beta/issues/2469) a [#2470](https://github.com/Jasmetk0/squash-tour-beta/issues/2470). Části kódu níže jsou relativní k [experiment_gen2](../../src/beta_engine/experiment_gen2). Právní a release brány zůstávají otevřené. Vzorky jsou syntetické, číselné agregáty pocházejí ze stávajících měření. Neukládat sem žádný soukromý Save, log, klíč či balíček.

**Navazuje [etapa 2 · fyzické bloky detailů a shoda checkpointu](PACKING.md)** s měřením zlib, kontrolou původního výsledku v8 a přípravou případu pro Gen II.

**[Etapa 3 · historie hráče a H2H](HISTORY.md)** porovnává šest způsobů ukládání ověřitelných indexů na 25, 100 a 250 syntetických sezónách včetně testů Fork, Restore a poškození dat.

**[Etapa 4 · dvě uložení v jednom týdnu](WINDOW.md)** sleduje 40 zápasů v pěti modelových revizích a připravuje kontrolu přechodu mezi aktivním oknem a archivem v L5.

**[Etapa 5 · atomické prodloužení v SQLite](HORIZON.md)** ověřuje 5 změn horizontu, pokračování Completed, historii větvení, obnovu po chybě a objem metadat pro až 256 větví.

**[Etapa 6 · souběh zápisů, obnova a výběr větve](TRANSFER.md)** porovnává osm scénářů se dvěma připojeními, devět bodů uzavření a důkazy nutné k přenosu každé ze čtyř větví.

**[Etapa 7 · ZIP64, obnova přenosu a velikost důkazů](ZIP64.md)** ověřuje proud přes 4 GiB, menší přenos s kontrolou celého SHA-256 v SQLite a kompresi čtyř modelových výřezů.

**[Etapa 8 · stránkování inventáře](INVENTORY.md)** ověřuje hranici 65 535 členů ZIP, index 400 000 syntetických blobů, vyhledávání a varianty segmentů 16, 64 a 256 MiB.

## 1. Kapacita podle skutečných běhů

Ze stávajících logů [A](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51681204020/job/159756816937) a [B](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51681204020/job/159756816768) jsem načetl všech 38 řádků AGGREGATE season-XX.json. Starší engine 9883eee2, [měřicí kód](https://github.com/Jasmetk0/squash-tour-beta/blob/1230baacc1cba522116029405d9060d9470f4670/tools/measure_gen2_long_career.py#L307-L325). Pro S0 i S1–18 souhlasí mezi běhy HEAD root, db_bytes a celá mapa tables. S0 je příprava. Jde o jeden opakovaný scénář, s limitem popsaným v [#2454](https://github.com/Jasmetk0/squash-tour-beta/issues/2454). Na tomto základě nelze přiznat současnému kandidátovi 18 ani 25 sezón.

| Stav | Hlavní soubor GiB | Zápasy | Revize | Bloby |
|---|---:|---:|---:|---:|
| S0 | 0,091 | 0 | 68 | 3 016 |
| S1 | 0,793 | 5 258 | 635 | 6 478 |
| S5 | 3,736 | 26 290 | 2 903 | 20 329 |
| S6 | 4,478 | 31 548 | 3 470 | 23 793 |
| S10 | 7,436 | 52 580 | 5 738 | 37 644 |
| S18 | 13,174 | 94 644 | 10 274 | 65 347 |

V S18 má soubor 14 145 990 656 B. Na l5_blobs včetně indexu připadá 14 065 303 552 B, tj. **99,43 % součtu bajtů tabulek**. Z toho neplyne podíl rally. dbstat a velikost hlavního souboru se při WAL nemusí rovnat. Měřit i WAL, volné stránky a dočasné soubory. Starší [329 213 872 B](../../docs/testing/GEN2_PORTABLE_V1_FINAL_REVIEW_20261227.md) byl archiv **S1 W18** s 1 857 zápasy. Z překročení 4 GiB databází v S6 nelze určit, kdy tuto mez překročí archiv.

Hlavní soubor rostl průměrně o 744,298 MiB za sezónu. Pro S > 18 přičítáme k S18 počet dalších sezón krát minimum, průměr a maximum z 18 rozdílů db_bytes. Všechny vstupy včetně přípravy jsou ve funkci capacity.

| Scénář | Malý přírůstek | Průměrný | Velký | Jednotka |
|---|---:|---:|---:|---|
| 25 | 18,089 | 18,262 | 18,370 | GiB |
| 50 | 35,643 | 36,434 | 36,924 | GiB |
| 100 | 70,750 | 72,776 | 74,034 | GiB |
| 250 | 176,072 | 181,805 | 185,361 | GiB |

Citlivost na jediný parametr, bez statistické záruky. Jeden scénář s 5 258 zápasy za sezonu a poklesem aktivních z 1 033 na 659 nevystihuje další generace, růst populace, ATP, jinou frekvenci ukládání ani souběžné větve. Rozpočet vychází z unikátních blobů všech dosažitelných stavů, hlaviček, indexů, režie stránek a rezervy. Rozvětvení sdílí identický prefix, každá odlišná budoucnost může přidat téměř samostatnou historii. Doplnit měření po kategoriích blobů, sdílené bajty vykazovat jednou a přiřadit i kategorii více vlastníků. Srovnávat stejný Saved stav a počet zápasů.

## 2. Čtení historie a úplných logů

**Dnešní stav.** L5Store už obsahově adresuje kanonické bajty, rozpoznává zlib a XZ a má odvozený l5_index. Runtime v _close_history odděluje tour.results. V cp.events ale GlobalSlot.accepted drží celý záznam včetně výsledku. history_lookup._named_matches a without_other_matches filtrují až po načtení a rozbalení slotu. [Starší vzorek W05](../../docs/testing/GEN2_PHASE_II_20261227.md#writer-experiment-excluded-from-the-candidate) měl 65 507 862 B a 80 zápasů. L5hash vysvětluje vazbu checkpointu na ID příkazů a historický RNG. Změna reprezentace hashe by mohla změnit hru.

**Experiment.** Model slots pracuje s 80 syntetickými ASCII záznamy, 327 087 B. Seznam 6 125 B bez adres, podpisů a indexů stačil k výběru deseti zápasů hráče bez čtení detailů. Měříme délku vstupu JSON pro dekodér detailu bez společného rámce a indexu. Vše je už v paměti. Chybí měření komprese, diskového čtení, RSS a latence.

| Zápasů na blok | 1 detail B | 10 rozptýlených detailů B | Počet bloků pro 10 |
|---:|---:|---:|---:|
| 1 | 3 141 | 42 547 | 10 |
| 4 | 14 864 | 168 459 | 10 |
| 8 | 36 772 | 327 060 | 10 |
| 16 | 64 554 | 327 055 | 5 |
| 80 | 327 051 | 327 051 | 1 |

Test ověřil přesné složení syntetického slotu, odmítnutí přehozené adresy, odpojeného počtu rally a změněného těla pro každou velikost. Extrémní rozptyl je záměrný. Neobsahuje skutečný rozpis ani model zápasu.

**Doporučené pořadí.**

1. Čtecí projekce nad ověřeným stavem v1, nejdřív pouze ve stínovém režimu. Při shodě lze obsloužit seznamy a filtry. Zachovat stávající validační cesty a úplná data. Neslibovat zmenšení DB přidáním projekce.
2. Samostatný typ souhrnu s identitou sportovního vlastníka, edice, slotu, zápasu a pořadí, účastníky, výsledkem, důvodem ukončení, skóre, časem a původními fingerprinty. Vázat na otisk přesných bajtů accepted záznamu, match_log_hash a verzi projekce. Detail musí stále projít MatchResult.validate_rally_log_result včetně timeline a staminy. Nepředstírat platný doménový objekt s vynechaným polem.
3. Pro fyzický pokus uložit celé původní záznamy accepted a byte-exact rámec v jedné SQLite DB. Menší logické jednotky lze seskupit do většího kontejneru se samostatně rozbalitelnými rámci. Srovnat jeden zápas, 4/8/16, celý slot a mez v rozbalených bajtech. Nejprve zlib, případně měřit XZ a samostatně prověřit náklady a licenci zstd. Více souborů zvyšuje náklady záloh, obnovy a správy sirotků.
4. Adresa obsahu je nezávislá na kodeku. Mapa rozložení váže typ, verzi, logický digest události, pořadí, rozsahy a digests rámců, délky, kodek, otisk zabalených bajtů a projekci. Při zápisu a plném ověření přesně složit původní proud UTF-8, zkontrolovat digest události, checkpoint a projekci. Zachovat čísla, pořadí, historicky vynechaná pole i úplné logy. U neznámého tvaru zachovat celé původní tělo. Nelze zahodit původní tělo v1, dokud každý čtenář a export nerozumí novému formátu.
5. Oddělit rozpracovaný zápas s atomickým úplným Post-Rally snapshotem od publikace Saved revize. Pád uprostřed rally ponechá poslední úplnou rally. RET, zahájené DQ a ABN zachovají skutečný prefix, W/O žádné simulované rally. Respektovat inherited_match_ids a samostatné walkovers. Přehrávač zápasu čte záznamy bez RNG. Samostatný audit kariéry znovu provádí příkazy.
6. Vzor zápisu navazuje na L5Runtime.save. Připravit bloky předem, BEGIN IMMEDIATE, identita souboru, verze, CAS HEAD a deníku, bloky a vazby, revize, pointer, potvrzení, jediný COMMIT. U již existujícího digestu ověřit tělo. Projekci zveřejnit ve stejné transakci nebo verzovaně až po ní. Při chybě zachovat draft i vstupy pro opakování. Žádný nový záznam nesmí ukazovat na nedokončený soubor.
7. Deterministické pořadí například (sportovní Run, kořen výřezu, hráč, ordinal, slot, edice, match_id, pořadí). Kořen výřezu určuje sdílené stránky s copy-on-write, nekopírovat historii pro každou revizi. Vyžadovat dosažitelnost z konkrétního pointeru, okamžik zveřejnění ve Vieweru a ověření úplnosti rozsahu včetně prázdných výsledků. Odvozenému indexu samotnému nelze věřit, ani při vrácení nuly. Při nesouladu zahodit výsledek, ověřit ze zdroje, deterministicky přestavět. Cíl O(log M + K) pro K výsledků z M řádků plus načtené bloky. Ověřit shodu po přestavbě, Fork a Restore.

## 3. Pečeti sezón, checkpoint a důvěra

**Dnešní cena.** native_creation.validate_origin volá authenticated_lineage ještě před verified_heads.check. Režim stored stále ověřuje bajty archivu. ClosedSeq.load může číst všechny Bloom stránky. Ověřit i seznamy historických digestů v summary a projekci výsledků K-22. Zrychlení jediného kroku neodstraní ostatní průchody. Existující l5audit.read_anchor zrychluje navazující audit, jeho přítomnost v l5_meta nedokládá důvěryhodný import.

**Volby.** Úplná validace bez cache je referenční cesta. Řetěz předchozích pečetí usnadní sekvenční kontrolu, ale bez důvěryhodného bodu má lineární cenu. Navrhuji neměnný checkpoint uzávěrky s adresářem ověřitelných stránek. Nejdříve oddělená odvozená struktura bez oprávnění přeskočit kontrolu. Až po srovnání s plnou validací lze navrhovat změnu důvěry.

- List pečeti zahrne verzi, sportovní Run, původní root, sportovního vlastníka, větev, rozsah revizí a jejich počet, minulou pečeť, čas, epochu, closure, původní HEAD a checkpoint, kořeny příkazů, rankingů, výsledků, mapy logů a důkazů zdrojů, identitu pravidel, numeriky a RNG. Závazek může být nad již uzavřenou revizí. Nesmí být součástí výpočtu vlastního HEAD rootu.
- Pro listy a uzly odlišit kanonické typy a verze, délky, pozici a pořadí levý/pravý. Použít stávající SHA-256 z knihovny. Strom po sezónách doplnit stránkami revizí, indexů a svědků uvnitř sezóny. Samotné zahrnutí listu nedokazuje úplnost rozsahu, platnost sportovního přechodu ani aktuálnost. Počty, hranice, návaznost, identitu checkpointu a posledního listu ověřit při vytvoření.
- Úvodní přijetí na zařízení vyžaduje úplnou kontrolu zdrojů a nezávislý Replay bez anchoru. Lokální potvrzení mimo přenášenou DB váže instanci, identitu souboru, Run, pointer a vlastníka, původ, HEAD, ověřený checkpoint, verze validátorů, ABI, epochu, index a rozsah historie. Pro odolnost proti podvržení potřebuje chráněnou lokální autoritu a nejnovější přijatou generaci mimo návratný soubor. Při ztrátě použít úplnou kontrolu. Bez nezávislé evidence nelze odhalit náhradu celé DB i s potvrzením starší konzistentní kopií. Při detekci návratu vyžádat explicitní obnovu, nepřijmout starý stav automaticky.
- Rychlé otevření ověří autoritu, vazbu na konkrétní dosažitelný prefix, cestu ke checkpointu, všechny následné hrany a otevřené závislosti. Odhad O(log S + D + A) pro S sezón, D následných revizí a A velikost právě potřebných dat, pokud se stránkují všechny závislosti. D může být velké, doplnit checkpoint i podle počtu revizí nebo objemu. U Restore hledat checkpoint před cílem v jeho vlastní historii a ověřit i současného rodiče. Čtení studených dat musí kontrolovat skutečné bajty. Zobrazit rozsah a čas posledního úplného ověření. Plný průchod zůstává úměrný objemu.
- Při změně verze, kódu, schématu, ABI, původu, oprávnění, epochy, HEAD, Fork, Restore, importu, výměně souboru či nejasném výsledku COMMIT nepřenášet staré oprávnění k rychlému čtení. Oddělit poškození odvozené cache od vady autoritativního těla. Při vadě zastavit dotčenou operaci a zápis, zachovat zdroj, nabídnout ověřenou zálohu. Chybějící nepřečtený blok se může projevit až v detailu nebo při úplné kontrole. V experimentu neměnit write gate.

**Důkaz.** Model seals používá internované přesné řetězce jako identitu obsahu a důvěryhodný objekt mimo modelovanou DB. Jde o kontrolu struktury, bez kryptografického ověření, podpisů a skutečného IO. Při jednom listu na sezónu a nulovém suffixu potřeboval HEAD + checkpoint + cestu k prvnímu souhrnu celkem 3, 7, 8, 9, 10 a 11 načtení pro 1, 10, 25, 50, 100 a 250 sezón. Detail přidal jedno. Před udělením důvěry model prochází celou historii. V 21 negativních případech odmítl mimo jiné odpojený checkpoint, starý kořen, záměnu kontextu a poškození indexu. Po smazání prvního těla souhrn fungoval, detail i audit selhaly. Model neměří režii validace sportovních pravidel.

## 4. Horizont a navazující generace

**Konkrétní konflikty na základu.** native_cohorts.review_run_extension má konzistentní náhled nad větvemi, bez zápisu. Nový clock nelze plošně dosadit. closed_ranking.results a runtime_l5.closed_results odmítají staré calendar metadata, Restore v runtime_l5 přebírá pole cíle a přechod kontroluje rovnost kalendářů obou konců. Při změně musí epochy znát i native_creation.validate_origin, čtení historických ocenění, aplikace pravidel, archiv, health check, Viewer a l5audit.replay_range včetně top. Kontrola jen týdne či W nestačí.

1. Oddělit původní kalendář vzniku, kalendář zdrojové revize a účinný horizont živého HEAD. Ve starém objektu ověřit původní bounds, W, O, start, schéma a ordinal. Prokázat přechod do účinné epochy, pro nový přechod vytvořit obě souřadnice v ní. Původní objekt a jeho hash zůstanou beze změny. Vynutit RunCalendar.extend_to a meze všech čtenářů. Žádné univerzální maximum 50.
2. V náhledu zmrazit identitu instance, úplný seřazený inventář včetně archivovaných větví, vlastníky, HEADy, Viewer, stav draftů, lease a plánovaných zápisů, verzi a zdroj. Neshoda, nepodporovaná či nezapisovatelná větev blokuje celek. Pod koordinátorem Runu a BEGIN IMMEDIATE znovu ověřit vše včetně identity souboru a oprávnění. Připravit epochu se starým a novým rozsahem, hranicí old_count × W a předchůdcem. V každé větvi metadata revize s vlastním parent rootem, beze změny sportovních dat a s prázdnými kroky. CAS všech pointerů, verze, audit a potvrzení všech před/po dvojic v jedné transakci. O(B) nových záznamů pro B větví, bez přepisu historie. Příprava a kontrola zdrojů může být výrazně dražší.
3. Potvrzení mimo hashovanou epochu, unikátní (lokální instance, command_id), fingerprint náhledu i požadavku. Po nejasném COMMIT ověřit z nového připojení. Opakování téhož autorizovaného požadavku vrací původní potvrzení, jiný obsah konflikt. Starý proces odmítnout pomocí verze a CAS. Viewer a cíle úloh beze změny.
4. Zdrojová epocha může být beze změny, může pokračovat výslovná absence nebo přibýt ověřený plán. Doplnit pouze nový úsek, zachovat staré položky a ID, kontrolovat prefix v původním kontextu každé epochy. Výběr podle ordinality, shodná hranice pro všechny větve. Při prodloužení negenerovat hráče. První příjem vyžaduje zvláštní připravenou materializaci. Zachovat v1, logical-week.v2 a sport-rng.v3 podle původu. Bez přesevů a bez změny populační politiky.
5. Completed ponechá uzávěrku i ranking. Samostatný potvrzený příkaz a Save otevře W1. Vázat na HEAD, epochu, uzávěrku a záznam dokončených fází. Provést jen chybějící části vývoje, obnovy, lifecycle a publikace. Nejednoznačná uzávěrka pokračování blokuje. Restore zachová předchozí stav jako obnovitelný checkpoint, nový parent je živý HEAD, obsah náleží cíli. Fork má jako parent cíl. Oba musí doložit cestu od historické k živé epoše bez cizího sportovního předka. Replay ověří dávku i řetězec epoch a znovu vykoná příkazy z původu nezávisle na současném ukazateli.

**Důkaz.** Model epochs kontroluje W61/O37, W52/O1 a W3/O2, vždy 2→3→5→50→100→250. Celkem 29 000 ordinalů, 30 odmítnutí, v každém scénáři 9 příkazů a 16 revizí včetně dvou počátečních stavů. Test zahrnuje selhání po každém zápisu dvou větví, konflikt Vieweru, vloženou větev, draft, vnořený Fork, Restore, pokračování jednou a opakování po serializaci. Od začátku přehrává metadata stejnou přechodovou funkcí. Atomický přechod modeluje kopií stavu. Neověřuje pády procesu, skutečnou nezávislost Replay, generování hráčů ani odehrání sezón.

## 5. Portable Careers v2

**Co už existuje.** portable/archive_reader.revision_lines čte po řádcích, staging._stage_large_blob používá zeroblob a blobopen, v1 má omezení adresáře ZIP, manifestu, jednotlivých členů a kontrolu uloženého těla. Celkový limit 4 GiB, jednotlivý blob 256 MiB a 64 MiB pro metadata a adresář definuje portable/models.py. Samotné zrušení prvního limitu neřeší paměť. Pro v1 platí pro každý blob ManifestEntry i ManifestBlobEntry. Nejkratší kompaktní ASCII JSON obou záznamů vyžaduje alespoň 355 B ještě před oddělovači, ostatními poli a reálnými délkami. Pro 400 000 blobů je to nejméně 135,42 MiB. Návrh #2470 se 128 MiB a zachováním obou seznamů by tento případ nezvládl.

### Přenos a import

1. Nechat v1 beze změny. Pro v2 porovnat ZIP64 s omezenými ZIP_STORED segmenty oproti samostatnému rámcovému souboru s indexem na konci. Doporučený první pokus je ZIP64 pro dostupné knihovny a snazší inspekci. Omezit počet členů i velikost adresáře před alokací indexu. Malý kořenový manifest odkazuje na stránky inventáře. Stránky, revize a bloky streamovat v kanonickém pořadí, příslušnost a jedinečnost ověřovat dočasným diskovým indexem. Deterministické dělení na segmenty podle bajtů před kompresí. Každý záznam má digest obsahu, délky, kodek, otisk zabalených bajtů, segment a rozsah. Ověřit přesné pokrytí bez překrytí, duplicit, neznámých cest a přebytků. Nepoužívat cesty z archivu pro zápis. Nepřijímat zašifrované či nepodporované členy.
2. ZIP_STORED u zabalených blobů s poměrem 1:1 neřeší vnitřní zlib/XZ. Omezit skutečný vstup i výstup na blok, metadata, řádek, počet, celkový objem, paměť dekodéru a čas. Před parsováním vynutit mez řádku, nečekat na neomezené readline. Kontrolovat konec proudu, délky i trailing bytes. Podporovaný nadměrný záznam rozdělit před ukládáním v novém formátu, jinak odmítnout s vysvětlením. Výstup do souboru nebo proudu, žádné sestavení celého archivu v RAM.
3. Pro resumable upload zřídit oddělený privátní prostor mimo úklid .archive-jobs. Relaci vázat na správce, cílovou instanci, verzi, velikost, očekávaný SHA-256, expiraci a zámek. Přijmout pouze další přesný rozsah, ověřit délku a otisk, synchronizovat soubor, trvale uložit potvrzený offset, až pak odeslat ACK. Po ztrátě ACK dotázat offset. Při restartu ověřit vlastnictví, soubor a potvrzený prefix, odstranit nanejvýš nepotvrzený konec dočasné kopie. Při neshodě prefixu zastavit. U downloadu totéž nad neměnným artefaktem s pevnou identitou. Při záměně vynutit nový náhled.
4. Po svazcích porovnávat aktuální volné místo se součtem zbývajícího uploadu, zbývajícího stagingu včetně indexů, WAL a dočasných souborů, potřebné zálohy původní DB, souběžných rezervací a bezpečnostního minima. Zapsané bajty neodečítat podruhé. Ověřovat průběžně i před publikací a ošetřit skutečný ENOSPC. Nenahrazovat rozpočet konstantou 1,15×. Všechna data ověřit z drženého souboru, u obnovy znovu spočítat digest. Lokální metadata velikosti a času nepotvrzují obsah.
5. Diskový staging, kontrola grafu, sportovní validace postupně po větvích, nezávislý Replay, preview a explicitní potvrzení svázané s archivem, cílem a jeho verzí. Následně pod stávajícím koordinátorem znovu ověřit identitu a bránu rušení. Při Replace ověřená obnovitelná záloha, následně stávající journal, publikace a idempotentní potvrzení. Transfer a import jsou různé operace. Independent Copy zachová sporting_run_id, původní logy, RNG a důkazy. Nový local_run_id vymezuje oprávnění a nové příkazy. Žádné automatické sloučení.
6. Cíl pro transport je paměť podle velikosti bloku, stránkovaných metadat a rozpočtu indexu. O(objem) IO plus zápisy indexu a validace kariéry. Měřit maxima odděleně pro přenos, staging, sémantické otevření, Replay a swap. Malá spotřeba přenosu neprokazuje malou spotřebu importu.

**Důkaz.** Model portable provedl virtuální přenos 5 368 709 137 B po nejvýše 1 MiB, restart na 4 296 015 872 B a 5 122 zápisů včetně jednoho opakovaného, s posledními 17 B. Jedenáct odmítnutí kontroluje stav čítačů. Model používá BigInt a zástupné výsledky validace. Žádné fyzické bajty, HTTP, havárie systému ani kontrola ZIP nebo digestu.

### Rozsah a ověřitelnost

**Podmínka této práce je nezávislý Replay od původního rootu.** Proto nepřijímat režim #2470 pouze s Replay od kompaktní základny. Plný originál zůstane zachován. Nový export se nesmí tvářit jako samostatně přehratelný při chybějících vstupech. Staré kompaktní kariéry a migrované původy přiznají původní hranici, nedopočítávat jim fiktivní minulost.

| Rozsah | Co zachovat | Podmínka |
|---|---|---|
| Full | Všechny aktivní i archivované větve, každou revizi a checkpoint, sportovní data a audit | Plná dosažitelnost a obnova |
| Custom | Vybrané větve, explicitní piny, požadovanou hloubku a společné závislosti | Zobrazit doplnění a vynechání, nelze-li důkaz přenést, požadovat závislou větev nebo odmítnout |
| Compact v2 | Jeden úplný HEAD, celou jeho sportovní historii, původ a minimální ověřenou sadu vstupů a dokladů | Omezit starou technickou obnovu pouze při prokázaném Replay od původu, jinak nabídnout Full |

- Nikdy nevycházet z podmínky sequence >= base_sequence. L5Store.authenticated_lineage výslovně řeší reset čísel u Forku. Vázat schopnosti Restore a Fork na množinu dosažitelných (sportovní Run, revision_id, root) a pointer. Po Restore se může čas vrátit. Pro diskusi je recent(N) posledních N sezón současné sportovní linie včetně aktuální, přes Restore přejít na cíl, boční předchozí stavy jen přes piny nebo povinné závislosti. Technická parent linie zůstává pro audit. Toto vymezení je návrh ke schválení.
- Ověřovač znovu odvodí uzávěr závislostí nezávisle na dodaném seznamu. Zahrnout původní nezměněné hlavičky, top, příkazy, všechny pro Replay potřebné vstupy, stavy cílů Restore, vazby Fork, neměnné balíčky, verze pravidel, RNG, numeriku, původ populace, všechny logy a výsledky. Dále Saved Q/Main, Finals frame a přímý potomek se žádostí, draft promotion, ATP změny rankingu, publikace, Lucky Losers, walkovers, post-draw repair, všechny epochy a dávkové důkazy včetně vazeb na vynechané větve. Při neznámé třídě zastavit. Nespoléhat jen na trace čtení při otevření HEAD. Vyžadovat i budoucí podporované operace.
- Dokud Replay používá původní komponenty, mohou být povinné i všechny mezilehlé bloby. Pak Compact neposkytne významnou úsporu a může odhalit soukromé poznámky v hlavičkách. Před exportem zobrazit skutečně přenášená metadata, velikost, rozsahy a závislosti. Při nepřípustném zveřejnění odmítnout. Bez souhlasu neměnit podepsaná pole ani nezahazovat rally. Drafty, cache, lokální oprávnění, klíče a pomocné indexy vyloučit.
- Verze čtečky a minimum_engine kontrolovat před publikací. Původní ABI průběžného SHA kontextu v l5hash není univerzální přenosový formát. Při nekompatibilitě podporovat nové odvození z původních bajtů pouze na kopii po ověření, jinak operaci explicitně odmítnout. Bezpečná migrace je verzovaný plán, záloha, kopie, porovnání původních fingerprintů a Replay. Starší čtečka musí odmítnout novou fyzickou reprezentaci. Udržovat neměnné testovací vektory pro podporované staré formáty, W61/W52, RNG a obě cesty numeriky.

**Důkaz.** Model coverage rozlišuje kolizi sequence=4 na rozdílných revizích, zpětný Restore, výběr posledních dvou sezón a pin. Odmítnuto 33 případů včetně vynechání každé z 27 modelových závislostí. Seznam je malý ruční příklad, úplnost skutečných ověřovačů není doložena.

## 6. Reprodukce a další rozhodnutí

Z kořene experimentální větve s Node 20+ lze porovnat přesný výstup s [expected.json](expected.json).

```sh
cd experiments/storage_lab_2476
node models.cjs | diff -u expected.json -
python3 probe.py
```

[models.cjs](models.cjs) byl spuštěn v izolovaném V8 a výstup znovu porovnán. [probe.py](probe.py) prošel pouze statickým review. Python 3.12 se standardní knihovnou má ověřit pět míst rollbacku ve dvou SQLite spojeních, tři vadná těla, ZIP64 s virtuálním offsetem a zlib na syntetickém slotu. Volitelně použít --slot a --sha256 jen pro privátní kopii již ověřeného nekomprimovaného UTF-8 GlobalSlot s neprázdným accepted do 128 MiB. Vstup musí být důvěryhodný. Sonda drží celý vzorek, detail odhaduje z délky bloku a neměří špičku importu. Nenahrazuje test na fyzickém velkém souboru.

| Další krok | Náročnost | Co rozhodne |
|---|---|---|
| 1. Sonda na kopii W05 a W18, čtecí projekce v1 | Střední | Přesná shoda původních bajtů a doménových výsledků, kolik se skutečně rozbaluje a načítá pro seznam, hráče, detail a dávku. Porovnat velikost včetně adresářů a p50/p95 času, RSS a CPU |
| 2. Izolovaná databáze s fyzickým rozdělením | Vysoká | Dvě spojení a dva procesy, násilné přerušení před a po COMMIT, ENOSPC, obnova, shodné výsledky po Restore, Fork a úplném Replay bez anchoru |
| 3. Resolver epoch nad reálnou historií | Vysoká | Dvě prodloužení tří typů kalendáře, staré i nové rankingy, konflikty Save, zdroje, nulová duplicita fází Completed a srovnání s kontrolní kariérou |
| 4. Přenos Full v2, poté výběr a Compact | Vysoká | Fyzický ZIP64 přes 4 GiB, 400 tisíc položek, výpadek po ACK i před ním, výměna souboru, kontrola každého svědka, otevření na druhém zařízení a plný Replay |
| 5. Pečeť bez změny oprávnění k zápisu | Velmi vysoká | Rozdíl mezi plnou a rychlou cestou na totožných stavech, poškození i mimo čtenou cestu, ztráta důvěry, rollback, změna ABI, opakované měření na S1/S10/S18 a po schválení S25+ |

První rozhodnutí je o fyzické granularitě až po kroku 1. Všechny změny trvalých kontraktů, rozsahu Restore či důvěry vyžadují souhlas vlastníka. Zde se nemění Deep Performance, centrální větev, Master ani workflow.
