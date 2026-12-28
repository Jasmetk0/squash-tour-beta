# Experiment 03 · Historie hráče, H2H a ověřené stránky

**28. 12. 2026 · HOLD** · Experimentální odvozený index nad syntetickými daty. Kód a protokoly se týkají této složky. Výchozí engine zůstává na 0320f712. Bez aktivace v Adminu či Vieweru, změny uložených kariér, Masteru, důvěry nebo RNG.

## Rozhodovací otázka

Chceme zobrazit historii hráče nebo jeho vzájemné zápasy s konkrétním soupeřem bez opakovaného průchodu všemi starými edicemi a bez rozbalení detailů rally. Odvozená data musí být znovu sestavitelná z původních zdrojů. Při poškození nebo ztrátě oprávnění nesmí vzniknout falešně prázdný výsledek.

[Master v90](../../SQUASH_ENGINE_MASTER_VISION.md) §§6.3, 16.3, 21.1–2 určuje historickou viditelnost a H2H. Ověřená implementace v základním stromě má užší záběr.

- [gen2_saved_player_results.py](../../src/beta_engine/api/gen2_saved_player_results.py) pro potvrzené edice při chybějící cache prochází staré i živé podklady. Jeho přehled není úplným seznamem H2H rozehrané sezóny.
- [gen2_managed_viewer_results.py](../../src/beta_engine/api/gen2_managed_viewer_results.py) vyžaduje publikovaný los i potvrzenou edici. [gen2_managed_viewer.py](../../src/beta_engine/api/gen2_managed_viewer.py) vylučuje po Restore překonanou budoucnost a omezuje podporované větve. Rozšíření tohoto pilotu vyžaduje samostatnou implementaci. Index nesmí povolit nic nad rámec konkrétního volajícího.
- Podle Masteru patří do aktuálního týdne i již dokončené a uložené zápasy. U historického řezu je horní hranicí konec zvoleného týdne včetně. Zachovat oddělené okamžiky odehrání, Save, zveřejnění a potvrzení edice. Odložené nebo neznámé události neodhalit ani počty a stránkováním. V produkci je třeba navíc ověřit jednotlivé přírůstky accepted v rámci stejného slotu, přesun otevřeného okna do archivu, soutěže přes hranici sezóny a historické opravy.
- Cílem této projekce jsou zápasové výhry/prohry a H2H. Zahájené RET a DQ s oficiálním výsledkem se počítají. W/O včetně skupinového, předstartovní DQ, BYE, Suspended a ABN se nepočítají. Ponechat skutečný průběh přerušeného zápasu a jiné důsledky mimo H2H. Historie dokončených zápasů se nesmí filtrovat jen podle rankingových bodů. Výsledek bez individuálního zápasu nevytváří H2H.

## Co bylo provedeno

[history.cjs](history.cjs) staví skutečná binární pole s ověřením SHA-256. Jeden rok vzorku obsahuje 5 258 **syntetických událostí**, včetně nepočítaných stavů, při 1 040 stálých identifikátorech hráčů. Z toho je 4 983 výsledků za rok. Největší vzorek má 1 314 500 událostí za 250 modelových sezón. Počet vstupních řádků na sezónu je inspirován [starším během FAX](README.md), obsah řádků je vytvořen pro tuto zkoušku. Není simulována skutečná populace, kalendář turnajů, ranking ani fyzika zápasu.

- Zdrojové slovo má 4 B, pozice je dána pořadím. Obsahuje dva hráče, status, vítěznou stranu a zpoždění zveřejnění. Jde o předem uložené události s jedním lineárním časem. Viditelnost je zjednodušená, bez souběžných slotů a rozlišení více publikačních pravidel. Žádné skutečné rally nejsou součástí tohoto měření.
- Blok obsahuje 1 041 offsetů a dva 8B odkazy na započítaný výsledek, vždy jeden pro každého hráče. Odkaz obsahuje časovou pozici, protihráče, status, výhru a zpoždění. Čas a pozice platí jen uvnitř ověřeného výřezu. Little endian, pevné lokální identifikátory. Pro skutečné L5 je třeba svázat každý záznam s ověřeným zdrojem, edicí, ID, pozicí v události a verzí kontraktu. Velikost tohoto úsporného vzorku není odhad kompletního produkčního schématu.
- Z listů po 4 096 B se tvoří strom se 128 dětmi na stránku. SHA-256 váže verzi, úroveň, pozici, délku a skutečné bajty. Pečeť rozsahu zahrnuje Run a vlastníka v modelu, politiku, počátek, počet, původní digest, délku indexu a kořen stromu. Souvislé pokrytí i pořadí pečetí se ověřuje proti vnějšímu otisku výřezu.
- Při vzniku indexu jiný průchod spotřebuje přesně obě seřazené řady pro každou rozhodnou událost. Ověří i chybějící či přebytečné položky. Teprve nad takto přijatým indexem může čtečka věřit autentizovaným hranicím, včetně prázdného seznamu. Pro dotaz se kontrolují konkrétní cesty a celé potřebné stránky. Pro každý režim se historie konkrétního hráče na konci a v polovině porovnává se samostatným průchodem. H2H se ověřuje v obou směrech včetně obrácených výher.
- H2H je filtr historie jednoho hráče. Nepotřebuje další index přes všechny dvojice, ale také nemá cenu úměrnou jen počtu nalezených duelů. Například za 250 sezón je u kontrolního hráče 2 389 výsledků a proti danému soupeři čtyři. Čtení obou dotazů zde vyžaduje shodné stránky. Změřit rozložení četnosti skutečných dotazů před rozhodnutím o druhém indexu.
- Jedna pečeť rozsahu je zde ověřovací záznam pomocného indexu. Plnohodnotná Season Seal by navíc musela vázat příkazy, původní a poslední revizi, skutečný checkpoint, uzávěrku, pravidla, generace, numeriku, RNG a závislosti popsané v [etapě 1](README.md). Stávající Replay od rootu i všechna pravidla zápisu zůstávají nedotčena.

## Srovnání rozvrhů

**Doporučený první kandidát pro reálný pokus je binární slučování s horní hranicí 32 sezón na skupinu.** Jde o parametr experimentu. Nijak neomezuje délku kariéry. Při větší hustotě zápasů má mít přednost velikost v bajtech před počtem sezón.

- Po 100 sezónách klesl medián dat pro celou historii jednoho hráče z 912 143 na 65 553 B (−92,81 %) oproti samostatným blokům pro každou sezónu. Po 250 sezónách z 2 280 352 na 164 976 B (−92,77 %).
- Při 250 sezónách by jediná společná tabulka omezila čtení na 38 438 B, ale každoroční nová stavba by vytvořila kumulativně přibližně 2,52 GB. Varianta do 32 potřebuje podle modelu 69,75 MB a na jeden krok nejvýše 2,58 MB. Binární slučování bez stropu čte méně (106 589 B), ale připouští krok kolem 10,29 MB.
- Při přísnějším rozpočtu zápisu stojí za srovnání uzavírání deseti sezón dávkově. Proti průběžnému přestavování každé neúplné desítky dává ve 100. a 250. sezóně shodný hotový index za podstatně méně zápisů. Uprostřed desítky zvyšuje počet stránek ke čtení.
- Jeden velký blok umožní rychlé čtení za cenu opakovaných přestaveb. Trvalý strop naopak vede u velmi dlouhé kariéry k růstu počtu skupin zhruba úměrně délce historie dělené stropem. Výsledek neprokazuje konstantní cenu otevření kariéry.


| Sezóny | Rozvrh | Bloky | Medián čtení B | P95 čtení B | Aktuální index B | Celkem vytvořeno B | Největší krok B |
|---:|---|---:|---:|---:|---:|---:|---:|
| 25 | Po sezónách | 25 | 228 067 | 244 451 | 2 114 100 | 2 114 100 | 84 564 |
| 25 | Po deseti průběžně | 3 | 40 998 | 45 350 | 2 021 532 | 10 149 620 | 807 780 |
| 25 | Po deseti dávkově | 7 | 74 984 | 79 336 | 2 038 380 | 3 560 532 | 807 780 |
| 25 | Binární | 3 | 38 533 | 42 629 | 2 021 564 | 5 649 620 | 1 289 924 |
| 25 | Binární do 32 | 3 | 38 533 | 42 629 | 2 021 564 | 5 649 620 | 1 289 924 |
| 25 | Celek | 1 | 16 835 | 20 931 | 2 013 108 | 26 221 108 | 2 013 108 |
| 100 | Po sezónách | 100 | 912 143 | 977 679 | 8 456 400 | 8 456 400 | 84 564 |
| 100 | Po deseti průběžně | 10 | 138 460 | 164 316 | 8 077 800 | 44 616 560 | 807 780 |
| 100 | Po deseti dávkově | 10 | 138 460 | 164 316 | 8 077 800 | 15 688 560 | 807 780 |
| 100 | Binární | 3 | 52 492 | 57 100 | 8 048 172 | 30 633 936 | 5 146 980 |
| 100 | Binární do 32 | 4 | 65 553 | 73 745 | 8 052 368 | 28 062 544 | 2 575 588 |
| 100 | Celek | 1 | 25 412 | 25 412 | 8 039 812 | 406 219 184 | 8 039 812 |
| 250 | Po sezónách | 250 | 2 280 352 | 2 440 096 | 21 141 000 | 21 141 000 | 84 564 |
| 250 | Po deseti průběžně | 25 | 344 014 | 414 798 | 20 194 500 | 111 541 400 | 807 780 |
| 250 | Po deseti dávkově | 25 | 344 014 | 414 798 | 20 194 500 | 39 221 400 | 807 780 |
| 250 | Binární | 6 | 106 589 | 115 965 | 20 114 232 | 82 611 608 | 10 289 764 |
| 250 | Binární do 32 | 10 | 164 976 | 189 552 | 20 131 016 | 69 754 648 | 2 575 588 |
| 250 | Celek | 1 | 38 438 | 38 438 | 20 093 188 | 2 522 218 360 | 20 093 188 |

## Co znamenají metriky

| Rozvrh | Jak vzniká aktuální index |
|---|---|
| Po sezónách | Jeden neměnný blok na sezónu. Přidává se jen nový blok. |
| Po deseti průběžně | Desetileté skupiny, poslední otevřená skupina se sestaví znovu po každé sezóně. |
| Po deseti dávkově | Posledních 1–9 sezón má samostatné bloky. Teprve při desáté vznikne celá skupina. |
| Binární | Dva stejně velké sousední rozsahy lze sloučit. Sto sezón tvoří skupiny 64 + 32 + 4. |
| Binární do 32 | Stejný způsob s nejvýše 32 sezónami na blok. Zastropuje velikost jedné přestavby. |
| Celek | V každé sezóně vznikne celý index znovu. Jde o kontrolní variantu pro cenu čtení. |

**Čtení.** Model studeného dotazu na celou historii jednoho hráče. Zahrnuje různé 4KiB stránky včetně ověřovacích cest čtené jednou za dotaz, zkrácenou poslední stránku, serializovaný seznam pečetí s kontextem a 32 B vnějšího otisku. Rozložení přes všech 1 040 hráčů počítá hranice z fyzicky vytvořených dat se stejnou vahou hráčů. Pro jednoho hráče v každé variantě se porovnává se skutečným počítadlem čtečky nad bajty v paměti. P95 je 988. hodnota po vzestupném seřazení. Jde o objem logických dat, bez měření času, OS cache, SQLite, otevření L5, průchodu lineage či autentizace volajícího. Aplikační rozhraní nesmí zveřejňovat interní počty kandidátů.

**Zápis.** Počet bajtů nově sestavených rozsahů při přidávání vždy jedné sezóny. Rozvrh a přesné velikosti se počítají z ověřeného počtu řádků za sezónu, který je pro toto měření konstantní. Při více sloučeních v jednom kroku se účtuje pouze konečný rozsah. Celkem je kumulativní práce, špička největší nový objem v jediném kroku. Aktuální velikost zahrnuje adresáře a strom, nezahrnuje pečeti, další kopie pro staré revize, WAL ani mezivýsledky. Nejde o zapsané stránky na fyzickém disku. Uživatel nesmí o starý Saved stav přijít kvůli kompakci odvozeného indexu.

## Větvení, poškození a důvěra

- Stejný prefix je v paměti sdílený. Fork a vnořený Fork dostaly odlišný výsledek na stejné pozici. Původní větev před Restore měla 6 rozhodných výsledků a 5 výher. Po návratu na starší cíl zůstaly 3 výsledky. Po novém pokračování je 6 výsledků a 4 výhry. Admin má přístup k původní revizi, aktivní cesta Vieweru přeskočí nahrazenou budoucnost. Role v laboratoři modelují výběr revize a nemodelují plnou oddělenou datovou politiku.
- Kontrola přístupu považuje registr revizí, nejnovější HEAD a lokální generaci za důvěryhodné. Každé nové oprávnění znovu porovnává seznamy pečetí s publikovanými kořeny. Při změně souboru, epochy, generace, Vieweru, vybraného času nebo HEAD musí staré oprávnění selhat. Obsah stránky lze sdílet, oprávnění se nepřenáší. Záměna celé databáze včetně důvěryhodného registru vyžaduje nezávislý místní zdroj důvěry. Hash bez takového zdroje nedokazuje původ ani aktuálnost.
- 37 očekávaných odmítnutí zahrnuje mimo jiné záměnu platného seznamu pečetí jiné větve při novém oprávnění, přeskočení hranice, falešně prázdnou historii, změněné či duplicitní záznamy, poškozenou vnitřní stránku, chybnou délku, záměnu revize, opačné pořadí při spojování a změnu obsahu před sloučením. Chyba nečteného listu nemusí být zjištěna při cizím dotazu. Úplná kontrola v pokusu tuto chybu odmítla. Čtečka nekontroluje znovu celý autoritativní zdroj při každém dotazu. Při poruše se nesmí vrátit neúplná odpověď. Použít stávající ověřené čtení a následně obnovit pomocný index, při poškození zdroje zastavit dotčené operace.
- V samostatné osmisezónní zkoušce proběhlo sedm skutečných sloučení v paměti. Pro každého hráče se spojily sousední seřazené rozsahy a po každém spojení se ověřil celý výsledek i identický kořen proti nezávislé nové stavbě. Všech osm dřívějších výřezů bylo po sloučení dostupných a testovaný dotaz se shodoval s průchodem zdrojů. Součet velikostí finálně publikovaných nových bloků přes osm kroků byl 1 640 736 B a odpovídal výpočtu. Tato zkouška nedokládá trvalou atomicitu ani odolnost při pádu.

## Reprodukce a další rozhodnutí

Z kořene experimentální větve s Node 20+ bez doinstalování balíčků.

```sh
node experiments/storage_lab_2476/history.cjs
```

[history.json](history.json) je očekávaný výsledek pro všech 18 konfigurací. Program při spuštění porovná celý objekt včetně kořenů s uloženým výstupem. Zde byly testy provedeny v samostatných dávkách JavaScriptu v izolovaném V8. SHA-256 poskytoval [js-sha256 0.11.0](https://github.com/emn178/js-sha256/blob/dbb7a10027ee30304116a9ff8d8b810e0d1e6c7f/src/sha256.js) s kontrolním vektorem abc. V Node se používá vestavěná knihovna crypto. Spuštění celého příkazu v Node, reálného L5 a SQLite nad tímto rozvrhem zůstává neověřené. Kód externí knihovny není součástí repozitáře.

**Další krok.** Nad oddělenou testovací kariérou [gen2_case.py](gen2_case.py) nejprve porovnat skutečné Saved záznamy ve dvou revizích téhož týdne. Pro každý řádek kontrolovat vlastnictví, správnou větev, skutečný slot, identitu výsledku a zveřejnění. Při přechodu mezi aktivním a uzavřeným stavem prokázat absenci duplicit i vynechání. Teprve potom srovnat rozvrhy po jedné sezóně, binární do 32 a dávky po deseti na totožných kopiích. Měřit čtení SQLite, objem WAL, čas pod zámkem, skutečné p95 latence, špičku paměti, audit reprodukce od původu a náklady po obnově. Nové trvalé schéma nebo změna důvěry zůstává HOLD do schválení vlastníkem.
