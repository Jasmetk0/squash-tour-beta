# Experiment 07 · ZIP64, přerušený přenos a velikost důkazů

**28. 12. 2026 · HOLD** · Základ 0320f712. Rozhodnutí o formátu a zapojení do aplikace zůstává u Radima. [Master §24](../../SQUASH_ENGINE_MASTER_VISION.md) a návrh [#2470 §2](https://github.com/Jasmetk0/squash-tour-beta/issues/2470). Bez zásahu do dat kariér, integrační větve a workflow.

**Doporučení.** Pokračovat se ZIP64, s omezenými členy ZIP_STORED pro již zabalené bloby a samostatnými omezenými stránkami metadat. Prostý DEFLATE nad stránkami JSON má přednost před novým slovníkovým kodekem. Zatím ponechat limit v1. Před jeho odstraněním v novém režimu je třeba zavést rozpočty disku i dekódování, omezit velikost indexu ještě před jeho materializací a prokázat úplné ověření skutečné kariéry.

## Co skutečně prošlo

| Důkaz | Výsledek | Co nezahrnuje |
|---|---|---|
| [Velký tok](zip64_large.json) | 4 294 975 232 B, 65 členů, 16 516 paketů | Archiv nebyl uložen celý na disk. Nejde o simulaci sezón ani naměřené RSS. |
| [Kontrola adresáře jinou knihovnou](zip64_interop.json) | 65 shodných jmen, offsetů, velikostí, metod a CRC. Čtyři čtení v součtu 70 254 B. | Knihovna četla jen adresář a okolí. Obsahem všech členů prošla samostatná kontrola níže. |
| [Menší ZIP64](zip64_small.json) | 524 760 B, tři členy, 37 očekávaných odmítnutí, šest hranic offsetů | Neprověřuje jiné kombinace příznaků či metody ZIP než popsaný profil. |
| [Obnova v SQLite](resume.json) | Devět bloků, 29 očekávaných odmítnutí, konečný SHA-256 a opětovná kontrola všech tří členů | Menší vzorek. Žádné skutečné HTTP, souběžné přenosy, diskový pád nebo publikace do Managed. |
| [Důkazy](proof_size.json) | 9 644 → 2 529 B pro společná metadata. Úspora 73,78 %. | Malý deterministický model, nikoli odhad komprese celé FAX kariéry. |

### Fyzická vrstva

V [container.py](../../src/beta_engine/experiment_gen2/portable/container.py#L271) už writer povoluje ZIP64. [commit_window](../../src/beta_engine/experiment_gen2/portable/container.py#L98) stále kontroluje součet včetně právě dokončeného okna. [models.py](../../src/beta_engine/experiment_gen2/portable/models.py#L61) má 4 GiB pro archiv, 64 MiB pro metadata i adresář, 256 MiB na blob a 64 KiB pro průběžné čtení. Vstupní proud po řádcích v [archive_reader.py](../../src/beta_engine/experiment_gen2/portable/archive_reader.py#L126) je nutné doplnit mezí délky jednotlivého řádku už při čtení. Libovolně dlouhý řádek by se mohl načíst před ověřením.

[zip64.cjs](zip64.cjs) vytváří místní hlavičky, uložené členy, centrální adresář, ZIP64 EOCD, lokátor i klasické zakončení. Zpracovává pevný ASCII profil bez komentářů, šifrování, vnější komprese nebo datových deskriptorů. Malý archiv má nucený ZIP64 konec. První verzi menšího vzorku JSZip nerozpoznala kvůli chybějící rezervované hodnotě 0xffffffff pro offset adresáře v klasickém konci. Po opravě prošla kontrola celé menší sady přes JSZip včetně CRC a shody těl. U velkého vzorku byl stejný příznak přítomen již při prvním průchodu. Porovnání před a po opravě prokázalo identické zakončení pro velkou variantu.

- 64 × 64 MiB plus posledních 32 B tvoří 4 294 967 328 B samotného obsahu. Hlavička 65. členu začíná na 4 294 970 432 B, tedy 3 136 B za 4 GiB. Centrální adresář začíná na 4 294 970 513 B a má 4 621 B. Pro 33 offsetů se použilo 64bitové pole, záměrně již nad 2³¹ − 1. [Kontrolní sada](zip64_check.cjs) navíc testuje přesné uložení a načtení 2³¹ − 1, 2³¹, 2³² − 1, 2³², 2³² + 1 a 2⁵³ + 1 pomocí BigInt. Poslední hodnoty jsou testy reprezentace, ne přenos petabajtového archivu.
- Zapisovač generuje opakovatelný syntetický proud. Čtečka zkopíruje každý paket a spočítá CRC32 nad všemi bajty každého členu. U dvou opakovaných vzorů ověří první výskyt přes SHA-256 a další výskyty srovná po celém obsahu. Krátký poslední člen ověřuje přes SHA-256. Položka manifest v protokolu je SHA-256 popisu vzorku. **Celkový SHA-256 velkého archivu zde změřen nebyl.** Nativní příkaz jej počítá při průchodu.
- Maximální paket 256 KiB. Přijímací pole a dvě uložené ověřené kopie vzorů mají dohromady 768 KiB. Vedle nich existují pole generátoru, metadata členů, objekty JS, interní stav knihoven a režie runtime. Adaptér pro rozdělené příchozí bloky navíc používá jedno pole 256 KiB. Velikosti vyhrazených polí nevyjadřují špičkovou rezidentní paměť. Nezávislá kontrola adresáře si zvlášť udržuje seznam odkazů na pakety pro simulaci náhodného přístupu.
- [Nezávislá kontrola](zip64_ranges.cjs) použila [zip.js](https://github.com/gildas-lormeau/zip.js/blob/508373146af65e990ce4bc6fee892652b0077b62/dist/zip-core.js) se čtením přes readUint8Array. Ve V8 byly doplněny pouze náhrady prostředí pro ASCII a nepoužívaná rozhraní proudů. [JSZip 3.10.1](https://github.com/Stuk/jszip/blob/0f2f1e4d0509514417db83fe5b86bde90e0ffe8d/dist/jszip.min.js) nezávisle přečetla všechny tři malé členy. [CPython ZIP](https://github.com/python/cpython/blob/v3.12.8/Lib/zipfile/__init__.py) byl kontrolován ve zdrojovém kódu.

### Přenos po přerušení

[resume.cjs](resume.cjs) zkouší jednoho zapisovatele a předem známý archiv. Privátní relace váže identifikátor, vlastníka, cíl, verzi, identitu souboru, expiraci, velikost a očekávaný SHA-256. Čas a oprávnění jsou řízené hodnoty testu. Offset je udržován jako BigInt a v SQLite jako přesný desítkový text. Velký offset byl zkoušen aritmeticky. Pro vlastní přenos menšího archivu se používá 64 KiB.

1. Zkontrolovat další přesnou pozici, délku a otisk bloku. Uložit tělo v první transakci. V druhé ověřit uložené tělo a platnost relace, podmíněně změnit potvrzený offset i průběžný otisk a až potom potvrdit. Rozdělení zápisu simuluje mezeru mezi uložením dat a trvalým ACK.
2. Při ztrátě potvrzení načíst potvrzenou pozici. Při restartu znovu ověřit celý potvrzený prefix. Zachovat potvrzené bloky, odstranit nanejvýš jeden identifikovaný nepotvrzený konec. Obnova je lineární v délce potvrzeného prefixu. Prototyp předpokládá důvěryhodný stav relace mimo přenášená data.
3. Po úplném přenosu ověřit SHA-256 celého proudu, před následnou kontrolou opět prověřit velikosti při výběru z SQLite. Z bloků obnovit hranice paketů podle důvěryhodného testovacího rozvrhu a celý ZIP znovu zkontrolovat. Příznak ready platí pouze pro přenos. Přijetí kariéry nadále vyžaduje kontrolu grafu, sportovní sémantiky, náhled a potvrzení.
4. Odmítnut byl poškozený prefix i při náhradě lokálního digestu, neplatný příjemce, chybná délka, přeskok, opakování, data navíc, zkrácení, nepovolený rozsah a interně konzistentní změna odporující celkovému SHA. Po revizi přibyla expirace přímo před ACK, zákaz zápisu po expiraci a SQL kontrola velikosti před načtením BLOBu včetně testu 65 537 B. Vrácení hodin v testu slouží pouze ke kontrole nedokončeného stavu.
5. Aritmetika místa na jednom svazku počítá zbývající upload, staging, zálohu, rezervace a bezpečnostní minimum. Prošlo přesně 15 GiB, o bajt méně se zamítlo. Nešlo o skutečné přidělení místa. Produkce potřebuje opakovanou kontrolu po svazcích, reálné ENOSPC, správu rezervací a účet za WAL i dočasné soubory.

## Komprese důkazů

[proof_size.cjs](proof_size.cjs) obdržel stejné čtyři výřezy z [etapy 6](TRANSFER.md). Po přidání pozorovacího rozhraní se celý původní protokol včetně 92 očekávaných odmítnutí přesně shodoval. Testovaný slovník nahrazuje opakované řetězce se 64 hexadecimálními číslicemi pořadovým odkazem a první výskyt ukládá binárně. Dekodér kontroluje kanonickou shodu, limit výstupu a šest vadných vstupů. Všechny varianty obnovily stejné původní bajty.

| Větev | Výřez JSON B | DEFLATE B | Slovník B | Slovník + DEFLATE B | Dva oddělené proudy DEFLATE B |
|---|---:|---:|---:|---:|---:|
| A | 18352 | 3523 | 7636 | 3195 | 4275 |
| B | 13956 | 3063 | 5380 | 2787 | 3577 |
| C | 15082 | 3137 | 5782 | 2859 | 3697 |
| D | 13625 | 3037 | 5238 | 2780 | 3530 |

Oddělené proudy znamenají samostatně zabalená společná metadata a zbytek objektu bez pole meta. Tabulka nezahrnuje obálky ani ZIP. U D se celý vzorek zmenšil z 13 625 na 3 037 B. Pro samotná společná metadata dá slovník 3 461 B, prostý DEFLATE 2 529 B a jejich kombinace 2 326 B. Dodatečných 203 B na jediném společném vzorku zatím neodůvodňuje nový dlouhodobý kodek. Změřit deduplikaci napříč velkým množstvím skutečných revizí a náklady stránkování. Zmenšení dat nemění požadavky na nezávislý zdroj důvěry z předchozí etapy.

## Reprodukce a limity

Použito izolované V8, [js-sha256](https://github.com/emn178/js-sha256/blob/dbb7a10027ee30304116a9ff8d8b810e0d1e6c7f/src/sha256.js), [CRC32](https://github.com/SheetJS/js-crc32/blob/01cafc98c3785ac15fd36c731e35b660add07898/crc32.js), [pako 2.1.0](https://github.com/nodeca/pako/blob/2.1.0/dist/pako.min.js) s raw DEFLATE úrovně 6 a stejná virtuální SQLite jako v etapě 6. Tyto knihovny nejsou vložené do repozitáře. SQLite v paměti při znovuotevření kopíruje obraz malé databáze. Celková paměť testovacího hostitele tedy při této zkoušce není konstantní. Přijaté bloky jsou pro kontrolu záměrně čteny několikrát.

Připravené příkazy z kořene repozitáře pro Node 22.13+ s node:sqlite a node:zlib.crc32. Volba --full spustí i velký průchod. Poslední příkaz je volitelný a vyžaduje dostupný modul @zip.js/zip.js.

```sh
node experiments/storage_lab_2476/zip64_check.cjs --full
node experiments/storage_lab_2476/resume.cjs
node experiments/storage_lab_2476/proof_size.cjs
node experiments/storage_lab_2476/zip64_ranges.cjs
```

Nativní příkazy, skutečná kariéra L5, fyzický přenos přes HTTP, pád OS a měření RSS zůstávají neověřené. Kód je generátor a kontrola známého vzorku. **Není připraven přijímat nedůvěryhodný ZIP.** Obecný import potřebuje omezený parser bez předpokladu známého rozvrhu, omezení vnitřních kodeků i rozbalených bajtů, trvalou evidenci session, izolaci a ověření každého sportovního důkazu. ZIP_STORED sám neomezuje expanzi vnitřního zlib nebo XZ. Deflate v měření používá pouze vlastní důvěryhodný výstup testu.

**Další krok.** Změřit odděleně adresář a inventář se 400 000 identifikátory blobů. Porovnat samostatné členy se segmenty 16, 64 a 256 MiB včetně překročení hranice 65 535 položek. Stanovit mez počtu otevřených stránek, ověřit úplné pokrytí segmentů a obnovu bez načtení celého inventáře do paměti. Při dostupném nativním prostředí přednostně ověřit plný SHA-256, RSS, reálný staging a předchozí testy pádu procesu.
