# Experiment 06 · Souběžné zápisy a přenos jediné větve

**28. 12. 2026 · HOLD** · Izolovaný prototyp nad databází z [etapy 5](HORIZON.md). Beze změny aplikace, stávajících uložených kariér, Masteru, CI a dlouhodobých formátů. Požadavky vycházejí z [Masteru v90 §6.10 a §24](../../SQUASH_ENGINE_MASTER_VISION.md) a dosud neschválených návrhů [#2469](https://github.com/Jasmetk0/squash-tour-beta/issues/2469) a [#2470 §4.1](https://github.com/Jasmetk0/squash-tour-beta/issues/2470).

**Doporučení.** Při prvním nasazení exportu rozšířené kariéry přijímat jen rozsah s úplnými ověřitelnými závislostmi. Pokud chybí důkaz společné publikace, vypsat přesně chybějící větve před přenosem. Nabídnout nový výběr nebo úplný archiv. Samostatný přenos s externím otiskem zůstává pokusem pro prostředí s důvěryhodným zdrojem tohoto otisku. Nelze ho automaticky použít při přenosu mezi dvěma neznámými počítači.

## Dvě připojení ke stejnému souboru

[contention.cjs](contention.cjs) otevře dvě spojení SQLite. Každé má vlastní prázdnou hlavní DB a stejný soubor se všemi sedmi tabulkami připojený jako `shared`. Soubor zde existuje ve virtuálním souborovém systému sql.js. Režim journalu DELETE, nulová čekací lhůta. Kroky obou připojení se cíleně střídají v jednom procesu. Ve chvíli zásahu už první writer přepnul větev A a ještě nepřepnul B. První spojení vidí rozpracovanou změnu, druhé pořád vidí původní ověřený obsah.

| Druhé spojení nebo událost | Ověřené chování |
|---|---|
| Jiné prodloužení, Fork, Restore, hraní na B | Čtyři konkurenční pokusy zablokoval zámek. Po COMMIT se starým náhledem všechny skončily konfliktem. |
| Draft | Přímý zápis se zablokoval. Pozdější podmíněný zápis se starou epochou nezměnil žádný řádek. Jde o příznak v laboratoři. |
| Tentýž příkaz | Během změny zámek. Po změně shodné potvrzení bez dalšího zápisu. |
| Čtenář drží starý snapshot | První writer došel k COMMIT, kde jej zablokoval čtenář. Po ukončení transakcí, zavření a novém otevření obou spojení byl obraz původní. Nový pokus uspěl. |
| Zavření writeru při prvním přepnutí | Po znovuotevření zůstaly obě větve na původních revizích. Nový pokus uspěl. |

[Protokol osmi scénářů](contention.json) obsahuje společný výsledný SHA-256 nad seřazeným obsahem sedmi tabulek. V každém případě se kontroluje přesně jedno potvrzení E1, shoda obou spojení a výsledek integrity_check. V prvním vývojovém pokusu bez nového otevření obou spojení po blokovaném COMMIT další zápis znovu narazil na zámek. Tato varianta není ověřenou cestou obnovy. Konkrétní chování může ovlivnit i životnost připravených příkazů v ovladači.

## Přerušení zápisu

[restart.cjs](restart.cjs) používá tutéž transakci prodloužení 2 → 3 pro A a B. [Spuštěná verze](restart_close.json) zavírá zapisující spojení v devíti bodech. Osm bodů je po jednotlivých zápisech před COMMIT, poslední těsně po COMMIT. Následuje nový čtenář nad stejným virtuálním souborem, integrita DB, porovnání s původním nebo očekávaným stavem, kontrola potvrzení, opakování a ještě jedno otevření.

- Před COMMIT vždy původní obsah, žádné potvrzení a osm změn při opakování.
- Po COMMIT potvrzený obsah, shoda požadavku i vráceného výsledku a nula změn při opakování.
- Očekávaný výsledek je připnutý z předchozího experimentu souběhu. Otisky zde slouží jako kontrolní hodnoty testů. Aplikace se musí opírat o ověřené operace i vlastnictví konkrétního souboru.

Zavření připojení umožní SQLite uklidit otevřenou transakci. Samostatný nativní běh proto vytváří pro každý bod vlastní dočasný soubor a podproces. Po dosažení požadovaného bodu proces synchronně vypíše jeho číslo a ukončí sám sebe signálem SIGKILL. Rodič vyžaduje správný marker i signál. Připraveno je 9 bodů v režimu DELETE a 9 ve WAL s nastavením synchronous=FULL. **Těchto 18 pokusů nebylo spuštěno.** Také výpadek napájení má jiné důsledky než ukončení procesu.

## Jak ověřit výřez bez sportovních stavů ostatních větví

[branch_proofs.cjs](branch_proofs.cjs) vychází z téhož modelu W61/O37, 34 revizí a 22 operací. [Výstup](branch_proofs.json) má shodný otisk zdrojové DB jako [etapa 5](horizon.json). Jeden read snapshot zahrnuje kontrolu úplného auditu, kontrolu absence Draftu a všechny čtyři výřezy. U každé větve se nejprve zjišťuje, které společné dávky není možné doložit z přenášených revizí. Všechny čtyři přísné kontroly správně odmítly neúplný rozsah.

| Výběr | Chybějící důkazy větví | Původní revize v přenosu | Vynechané revize | Těla vybraných revizí B | Celý vzorek JSON B |
|---|---|---:|---:|---:|---:|
| A | B, C, D | 15 | 19 | 7495 | 18352 |
| B | A, C, D | 8 | 26 | 3589 | 13956 |
| C | A, B, D | 9 | 25 | 4435 | 15082 |
| D | A, B, C | 7 | 27 | 3328 | 13625 |

**Vnořený Fork D.** Příkaz vybíral starou revizi A přes tehdejší C. Fyzickým parentem D je vybraná revize A. V sedmi revizích D se nevyskytuje žádná revize vlastněná C. K ověření Forku tedy potřebujeme také doložit, že cíl v okamžiku výběru patřil k dostupné historii C. Dále potřebujeme dvě prodloužení, která proběhla před vznikem D, a jejich inventáře A/B. V následujících třech prodlouženích už vystupují A/B/C/D. Výřez C obsahuje navíc záznam bezpečnostního checkpointu Restore. Vybraný Viewer ve vzorku vždy ukazuje na přenášenou větev. Jde o výslovný testovací záměr. Pro uživatelskou operaci by to musela určit povolená volba v náhledu.

### Oddělený pokus s externí důvěrou

1. Po úplném auditu zdroje vznikne oddělený důvěryhodný SHA-256 nad verzí, identitou sportovního Runu, původním kořenem, kalendářem, epochami a seřazeným přehledem všech příkazů a jejich předchozích i nových kořenů. Přijímač dostane tento otisk a očekávanou volbu větve, HEAD, Vieweru a režimu mimo přenášená data. V laboratoři oba vstupy předává tentýž testovací proces.
2. Přijímač ověří otisk, rekonstruuje tehdejší inventář a pro každou operaci zkontroluje předchůdce a změny větví. U Fork a Restore sleduje dosažitelnost uvedeného cíle přes tehdejší větev. Přesná cesta vybraných revizí se odvozuje z těchto dokladů. Dále kontroluje původní kořeny, časové přechody, sekvence, zděděného vlastníka, důkazy přenosu epoch, zdroj uzávěrky a očekávané záznamy Restore.
3. Pro vybrané revize znovu provede modelové hraní a otevření sezóny. Pro ostatní větve důvěřuje oddělenému otisku z úplného auditu. Původní hash revize zahrnuje i sportovní stav. Z vynechaných těl nelze nezávisle znovu ověřit sportovní rovnost před a po prodloužení. Kontrolní součet od stejného odesílatele uvnitř archivu proto nestačí. Sdílený otisk neprokazuje sám o sobě původ, oprávnění ani aktuálnost.
4. Výsledkem je ověřený modelový výřez bez importu do Managed. Kompatibilita reálných sportovních důkazů FAX a ATP, plný Replay, první skutečný Save po importu, nová lokální identita kopie a práva Restore zůstávají otevřené. Vzorek nedává nárok na označení Full ani Compact Snapshot v2.

**Kontroly.** Čtyři odmítnutí bez potřebných dokladů, 4 × 21 dalších negativních případů a čtyři speciální případy D dávají celkem 92. Pro D je i při přepočítání důvěryhodného otisku zamítnut nedosažitelný cíl z B, neúplné členství dávky, nesprávný předchozí kořen a chybějící epocha. Oprava po review navíc vyžaduje přesně dvě položky u dvojice kořen a revize. Testy kontrolují chybějící i přidanou položku. Vstupy jsou vnitřní objekty testu. Parser neprověřených archivů a jeho limity je nutné řešit zvlášť.

**Náklady a soukromí.** Celá společná metadata zabírají 9 644 B, tedy 70,8 % výřezu D. Všechna těla revizí bez obalu mají dohromady 16 823 B. Čísla jsou délky nekomprimovaného ASCII JSON bez ZIP, logů, indexů a stránky DB. Přehled zachovává identifikátory a kroky jiných větví včetně odkazů na jejich kořeny. Záměrně neslibuje utajení jejich existence. Náklady rostou s počtem příkazů a celkovým počtem publikovaných hran. Vzorek materializuje celý přehled i vybraný řetězec v RAM a některé průchody předků opakuje. Pro delší historie změřit oddělené důkazy nad skupinami příkazů a diskový index předků. Samotné zmenšení seznamu nesmí odstranit důkaz úplnosti výběru.

## Reprodukce a další rozhodnutí

Spuštěno v izolovaném V8 se stejnou [SQLite 3.22.0 v sql.js](https://github.com/sql-js/sql.js/blob/5467112d7e0bc92f820d00903bc6a495ecb65082/js/sql.js) a [SHA-256](https://github.com/emn178/js-sha256/blob/dbb7a10027ee30304116a9ff8d8b810e0d1e6c7f/src/sha256.js) jako v etapě 5. V čerstvé instanci SQL pro každý test volat exportované funkce z contention.cjs, restart.cjs a branch_proofs.cjs s argumenty SQL a sha256. Porovnat vrácené objekty s příslušnými JSON. Opakování celé etapy 5 po zavedení testovacího rozhraní v horizon.cjs dalo shodný výsledek včetně 85 řízených výjimek a samostatného případu plné DB.

Připravené nativní příkazy z kořene repozitáře vyžadují Node 22.13+ s node:sqlite. Poslední vyžaduje POSIX a opakovaně ukončí své vlastní testovací podprocesy. Všechny zápisy směřují do vlastních dočasných adresářů. Žádný příkaz nepotřebuje soubor uživatelské kariéry.

```sh
node experiments/storage_lab_2476/contention.cjs
node experiments/storage_lab_2476/branch_proofs.cjs
node experiments/storage_lab_2476/restart.cjs
```

**Neověřeno.** Nativní příkazy, souběh více procesů, WAL a skutečné Gen II L5 se v tomto prostředí nespustily. Nejprve ověřit nativní matici, poté nad reálnou kariérou porovnat první Save po vnořeném Forku, nezávislý Replay bez kotvy a povinné závislosti přenosu. Změnu formátu a jakékoli zavedení nového modelu důvěry předložit Product Ownerovi před integrací.
