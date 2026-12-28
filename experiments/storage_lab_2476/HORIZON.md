# Experiment 05 · Prodloužení kariéry v jedné transakci SQLite

**28. 12. 2026 · HOLD** · Kandidát 0320f712, izolovaná laboratoř. [Master v90 §6.10](../../SQUASH_ENGINE_MASTER_VISION.md) určuje produktové chování. [#2469](https://github.com/Jasmetk0/squash-tour-beta/issues/2469) je návrh. [Koordinace logické a fyzické revize](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8148303096) zůstává otevřená. Dále uvedené tabulky jsou pomůcky experimentu, bez migrace či propojení s L5.

**Doporučení.** Ponechat prodloužení jako jednu změnu metadat pro celý Run. Uživateli po prodloužení zachovat Completed včetně uzávěrky. První týden nové sezóny otevřít až samostatně potvrzeným příkazem. Při chybě jediné větve se nesmí změnit žádná. Trvalé schéma, způsob ověřování a verzovaný přechod vyžadují rozhodnutí Radima před integrací.

## Co blokuje přímé zapojení

- [Kontrola L5](../../src/beta_engine/experiment_gen2/runtime_l5.py#L2630) vyžaduje shodné kalendáře dokončeného a cílového týdne každého přechodu. Samotné nahrazení aktivního kalendáře novým zanechá při přechodu z původního konce nesouhlas. Původní kalendář i serializaci starého týdne je nutné zachovat. Pro novou verzi ověřovat oba týdny nejprve v jejich vlastních epochách, pevnou bázi W/O/Y, navazující ordinály a úplný řetězec změn. Původní parser nesmí obecně přijmout různé kalendáře.
- [RunCalendar.extend_to](../../src/beta_engine/domain/calendar/run_calendar.py) vyžaduje verzi v1, striktní růst a meze pro počet, počáteční rok poslední sezóny a přesné JSON ordinály. Laboratoř ověřila i extrém W61/O37 od roku 2 147 483 646. Při rozšíření z jedné na dvě sezóny vychází rok začátku druhé sezóny 2 147 483 647 a rok posledního kalendářního týdne 2 147 483 648. Před vyhlášením horní meze ověřit cílové sloupce i export. Výpočet sám nedokládá poškození uložené kariéry.
- [Preflight kohort](../../src/beta_engine/experiment_gen2/native_cohorts.py) porovnává existující plochý katalog a přidává další úsek. Pro opakované rozšíření je nutná kontrola prefixu podle vstupů původní epochy. Model místo podepsaných kohort používá značku zdroje, začíná bez něj, první plán zavádí v ordinálu 2W, další v 5W a 100W. Na hranicích 3W a 50W ponechá zdroj beze změny. Prodloužení nevytváří hráče. Materializace, kolize ID a podpisy zůstávají mimo tento pokus.
- Pro [Portable v2](https://github.com/Jasmetk0/squash-tour-beta/issues/2470) je potřeba uchovat původ, řetězec epoch, doklady starých dávek a dostatek důkazů pro jejich tehdejší inventář včetně větví, které nejsou součástí výřezu. Současný seznam větví není autoritou pro minulý Save. Navržené omezení práv přenosu a formát důkazu musí projít společným review.

## Provedený pokus

[horizon.cjs](horizon.cjs) vytváří sedm tabulek v oddělené databázi. Počáteční stavy vznikají synteticky. `BEGIN IMMEDIATE` chrání kontrolu inventáře, očekávaných kořenů, instance, verze, Vieweru, příznaků Draft a lease, příkazu a jeho potvrzení. Na každé větvi se založí metadata revize. Až poté se podmíněně změnou přesného původního HEAD přepnou ukazatele. Společná epocha, formát, potvrzení a audit se publikují stejným COMMIT. Všechny pokusy proběhly v jedné connection v daném okamžiku pro každou DB.

Při opakování příkazu se nejprve ověřuje oprávnění, instance a integrita. Stejná operace vrací uložené potvrzení i po dalším Save a při nově otevřeném Draftu. Jiný obsah se stejným ID vyvolá konflikt. Oprava pořadí této kontroly vzešla z nezávislé revize prototypu. Vytvoření nového zápisu při Draftu zůstává zakázané.

| Kalendář | Postupný horizont | Poslední ordinál | Ověřené týdny na každé úplné trase |
|---|---|---:|---:|
| W61/O37 | 2 → 3 → 5 → 50 → 100 → 250 | 15 249 | 15 250 |
| W52/O1 | stejný | 12 999 | 13 000 |
| W3/O2 | stejný | 749 | 750 |

Každý scénář má 22 příkazů, 4 větve, 34 revizí, 6 verzí horizontu včetně původní a jeden samostatný bezpečnostní záznam Restore. A dohraje nejprve původní dvě sezóny a dále každý rozšířený úsek. B zůstane do posledního prodloužení na začátku a projde 250 sezón najednou. Obě trasy mají shodnou posloupnost týdnů a zdrojů podle SHA-256, počty fází i výsledný čas. Identita závěrečného příkazu se správně liší. Samostatný výpočet kalendáře s inkrementací týdne a roku ověřuje mezní otisky v sezónách 50, 100 a 250.

Přechod přes Completed kontroluje identitu původní uzávěrky a otisk markeru, pozici, aktuální epochu a již provedené fáze. Pokus používá zjednodušené čítače. Na konci má 250 uzávěrek, 250 vývojových kroků, 250 otevřených sezón a 249 obnov na hranicích. Přesné pořadí reálných fází musí doložit konkrétní podporovaný formát. Pozastavený a terminální cíl i volba Vieweru zůstaly při prodloužení beze změny.

Fork i vnořený Fork používají původní dokončenou revizi před dvěma prodlouženími. Záznam dítěte odlišuje nový fyzický kořen od vybraného cíle, dědí sportovního vlastníka a dokládá obě chybějící epochy. Restore má rodiče na aktuálním HEAD a zvlášť cíl, zachovává samostatný odkaz na záložní revizi s otiskem sportovního stavu. Ten předpokládá uchování původní revize. Nejde o samostatnou kopii všech dat. Retry starého otevření po Restore vrátí původní potvrzení bez posunutí obnovené větve. Nové otevření vyžaduje nový příkaz.

## Důkazy a meze obnovy

- V průchodu W61/O37 nastalo 29 řízených výjimek po jednotlivých SQL zápisech. Prodloužení dvou větví mělo 8 bodů, explicitní otevření 4, Restore 5 a prodloužení čtyř větví 12. Po každé výjimce proběhl rollback, export databáze, otevření z obrazu, kontrola integrity SQLite a shoda logického otisku všech sedmi tabulek s původním stavem.
- Trigger potlačil druhý podmíněný přepis HEAD. První změna byla vrácena. Další test zastropoval počet stránek na aktuální velikosti a vyžádal 1 MiB při vložení potvrzení. SQLite ohlásila plnou databázi. Po obou chybách se původní obsah ověřil před otevřením z obrazu i po něm. Je to limit databáze v paměti. Chování OS při zaplnění fyzického disku zůstává otevřené.
- Po úspěšném COMMIT se ve všech třech kalendářích simulovala ztráta odpovědi. Nová connection načetla původní potvrzení bez zápisu. Pro kontrolu očekávaného stavu se použil důvěryhodný vstupní seznam příkazů. Neprokazuje to nezávislou obnovu důvěry po ztrátě všech vnějších podkladů.
- [Výsledek](horizon.json) rozlišuje 85 očekávaných výjimek a samostatný případ plné DB. V 85 je zahrnuto 29 injekcí i 3 ztracené odpovědi po úspěšném COMMIT. Zbytek zahrnuje meze kalendáře, chyby potvrzení, změny oprávnění, inventáře a vlastníka instance, nesprávný cíl, poškození obsahu a další negativní kontroly.
- `auditBatches` vychází z původního kořene, vstupních příkazů a uložených revizí, potvrzení a auditu. Rekonstruuje historické sady větví bez volání writeru, ověřuje pět prodloužení s 2 + 2 + 4 + 4 + 4 hranami a porovná dnešní stav až na konci. Při simulovaném vynechání větve B z první dávky ji odmítl i s nově spočítaným otiskem neúplného potvrzení.
- Druhá rekonstrukce spouští ze stejného původu všechny vstupní příkazy nad prázdnou DB se stejnou přechodovou funkcí a porovná úplný obsah tabulek. Nezávislé jsou výpočet času a kontrola dávek. Jde o Replay metadat modelu. Plný sportovní Replay Gen II od původního rootu s původními příkazy a RNG musí zůstat dostupný.

## Růst s počtem větví

Samostatné měření vytvořilo metadata sourozeneckých větví přímo a prodloužilo horizont z 2 na 250 se zděděnou absencí zdroje. Po každém pokusu následovala kontrola znovu otevřené DB a porovnání původního sportovního obsahu všech větví. Počty zahrnují SQL operace měnící vždy jeden řádek. Velikosti zahrnují jen ASCII JSON těla výsledného potvrzení a nových revizí. Chybí tabulkové klíče, obal požadavku, stránkování, indexy, WAL i náklady sportovních objektů L5.

| Větve | SQL zápisy | Potvrzení B | Těla nových revizí B |
|---:|---:|---:|---:|
| 1 | 6 | 259 | 460 |
| 4 | 12 | 688 | 1849 |
| 16 | 36 | 2404 | 7405 |
| 64 | 132 | 9268 | 29629 |
| 256 | 516 | 36724 | 118525 |

**Cena zápisu je 2B + 4 pro B větví v tomto schématu.** Při B = 256 připadá na nové revize a výsledek potvrzení celkem 155 249 B. To neudává růst fyzického souboru. Prototyp používá pro testy vnější SHA-256 nad seřazeným úplným obsahem tabulek. Ověření a sestavení tohoto otisku roste s historií a v testu prodlužuje zámek. Pro produkci doporučuji ověřit těžké podklady před transakcí, v transakci znovu porovnat závazné verze, celý inventář a příslušné důkazy. Tento pokus neposkytuje žádný odhad p95, RAM ani skutečného trvání writer locku. Vnější otisk z paměti testu neřeší trvalý zdroj důvěry, ochranu proti výměně souboru ani autoritu přeneseného archivu.

## Reprodukce

Spuštěno v izolovaném V8 se [SQLite 3.22.0 přes sql.js](https://github.com/sql-js/sql.js/blob/5467112d7e0bc92f820d00903bc6a495ecb65082/js/sql.js) v paměti a [js-sha256](https://github.com/emn178/js-sha256/blob/dbb7a10027ee30304116a9ff8d8b810e0d1e6c7f/src/sha256.js) s ověřením vektoru abc. Pouze lokální syntetická data. [Adaptér pro sql.js](sqljs_driver.cjs) obsahuje rozhraní použité v pokusu. V hostiteli s již dostupnými moduly lze zavolat `experiment(sqlJsDriver(SQL), sha256)` s exporty obou místních souborů a porovnat s JSON. Historický build sloužil výhradně k laboratornímu pokusu a není přibalen ani doporučen jako závislost projektu.

Pro ověření nativním SQLite je připraven následující příkaz z kořene repozitáře s Node 22.13+ a dostupným node:sqlite. Pracuje pouze s vlastní dočasnou databází a očekává přesnou shodu s uloženým výstupem.

```sh
node experiments/storage_lab_2476/horizon.cjs
```

Nativní příkaz ani [pět kopií skutečné kariéry L5](WINDOW.md) zde nebyly spuštěny. Prostředí pro Node a Python selhalo při startu. **Další nejhodnotnější krok** je přenést poruchové body na souborovou databázi se dvěma procesy a WAL. Ukončit writer před a po COMMIT, obnovit výsledek pouze z ověřené nové connection a důvěryhodného původu, současně závodit s Fork, Save a Draft. Následně ověřit verzovaný přechod nad reálnou uzávěrkou a původním sportovním Replay v izolované kopii. Beze změny integračních větví.
