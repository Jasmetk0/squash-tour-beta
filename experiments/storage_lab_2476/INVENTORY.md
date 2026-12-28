# Experiment 08 · Inventář 400 000 blobů a limit počtu členů ZIP

**28. 12. 2026 · HOLD** · [Výchozí kandidát](https://github.com/Jasmetk0/squash-tour-beta/commit/0320f71255990451645d081be006a4d7ee0c7156) · [Master v90 §24](../../SQUASH_ENGINE_MASTER_VISION.md) · [Návrh #2470](https://github.com/Jasmetk0/squash-tour-beta/issues/2470). Laboratoř nijak nemění soubory kariér, čtečku v1 ani oprávnění k importu. Nový fyzický formát zůstává k rozhodnutí vlastníka.

**Doporučení pro další měření.** Oddělit velikost datového segmentu, potvrzovaného přenosového bloku a stránky inventáře. Pro první srovnání na diskové kopii použít segmenty do 64 MiB s výjimkou jednotlivého většího blobu, potvrzování nejvýše po 256 KiB a stránky inventáře do 64 KiB. Neodstraňovat ochrany v1. Před nasazením řešit globální evidenci dosažitelnosti a kontrolu skutečných těl blobů i plný Replay.

## 1. Kde se v1 zastaví

[Modely](../../src/beta_engine/experiment_gen2/portable/models.py#L61) a [writer](../../src/beta_engine/experiment_gen2/portable/container.py#L177) evidují každý blob dvakrát. Cesta je `blobs/` následovaná 64 hexadecimálními číslicemi. Při d desetinných číslicích zabalené délky má ManifestEntry 165 + d bajtů a ManifestBlobEntry 186 + d + délka názvu kodeku. Při přidání N blobů do již existujících metadat je v prvním seznamu N dalších čárek a ve druhém N − 1. Přírůstek v kompaktním JSON tedy odpovídá součtu 353 + 2d + délka názvu kodeku za každý blob, sníženému o jeden bajt.

- Už teoretické minimum při jednociferných délkách a dvoupísmenném xz je pro 400 000 položek 142 799 999 B (136,18 MiB). Jde o dolní mez bez zbytku manifestu. Skutečné zabalené tělo xz bude větší. Odhad 128 MiB z #2470 tedy nestačí ani v ideálním případě.
- Na modelové distribuci byl pro každý řádek sestaven pár JSON objektů se syntetickými 64místnými identifikátory. Součet včetně oddělovačů činil 146 033 985 B (139,27 MiB). Pouhé položky překročily 64 MiB při 183 818. a 128 MiB při 367 635. záznamu. Úplný manifest může limit překročit dříve. Limit celého archivu 4 GiB je samostatná překážka.
- Přidání čtyř členů pro meta, branches, revisions a manifest znamená, že počtu 65 535 a 65 536 členů odpovídá 65 531 a 65 532 blobů. Počet členů a 64bitové offsety je nutné ověřovat zvlášť.

## 2. Skutečně generované ZIP adresáře

[member_count.cjs](member_count.cjs) generuje přesný binární obsah na vyžádání. Každý člen má 70bajtové jméno a jediný datový bajt se známým CRC32. Jména v tomto testu slouží pouze k ověření pořadí. Nejde o adresování skutečných blobů ani manifest v1. Kontrola porovnává lokální hlavičky se všemi příslušnými záznamy adresáře, jmény, datovým bajtem a offsety. Drží vždy dvojici oken pro 512 členů, dohromady nejvýše 111 104 B pro tato dvě pole. Výsledek nezahrnuje ostatní režii JS a knihoven.

| Členů | Klasický údaj počtu | Adresář B | Celý vzorek B |
|---:|---:|---:|---:|
| 65534 | 65534 | 7601944 | 14220976 |
| 65535 | 65535 | 7602060 | 14221193 |
| 65536 | 65535 | 7602176 | 14221410 |
| 400000 | 65535 | 46400000 | 86800098 |

[Deset negativních kontrol](member_count.json) zahrnuje nesoulad 64bitových počtů, klasického údaje, polohy, délky, příznaků, jména a centrálního ukazatele. [Nezávislá kontrola](member_count_interop.json) přečetla všechny položky přes [zip.js](https://github.com/gildas-lormeau/zip.js/blob/508373146af65e990ce4bc6fee892652b0077b62/dist/zip-core.js). Pro 65 535 byl navíc vytvořen klasický ZIP bez ZIP64. Hodnota 0xffff zde může být legitimním počtem. V profilu ZIP64 je třeba číst záznam ZIP64 a porovnat obě reprezentace. Při 65 536 čtečka získala přesný počet a při 400 000 vyžádala v jednom volání 46 400 000 B. Předávání členů po jednom tak samo neomezuje velikost požadavku na adresář.

U 400 000 větších blobů ve druhém testu vychází odhad podílu samotných blobů na centrálním adresáři v1 na 50 865 368 až 51 200 000 B. Počítá se 116 B na jméno s hlavičkou a dalších 12 B pro rozšířené offsety nad 2³¹ − 1 podle [CPython 3.12.8](https://github.com/python/cpython/blob/v3.12.8/Lib/zipfile/__init__.py). Místní hlavičky blobů přidávají dalších 40 000 000 B. V tomto druhém odhadu nejsou započteny čtyři metadata soubory. Čísla nelze zaměnit s testem jednobajtových členů.

## 3. Jediný inventář a tři rozvrhy

[inventory.cjs](inventory.cjs) vytvořil a poté znovu načetl generované binární stránky pro 400 000 záznamů. Součet deklarovaných zabalených velikostí byl 20 393 896 315 B (18,99 GiB). **Těla této velikosti se negenerovala.** Čas, skutečné I/O, RSS a výsledek importu L5 nelze z hodnot odvozovat. Obsah tabulek je syntetický. Velikosti zahrnují hraniční záznamy a opakovanou směs 85 malých, 14 středních a jednoho většího blobu na stovku. Skutečnou distribuci bude nutné změřit na kopiích kariér.

- Každá položka zabírá 84 B. Obsahuje 32 B klíče, 32 B druhého otisku, osmibajtový logický offset, délky před a po zabalení po 4 B, bajt kodeku a tři vyhrazené nulové bajty. Offset směřuje do souvislého prostoru dat bez ZIP hlaviček. Identifikátory mají syntetickou výplň, nepředstavují skutečné hashe sportovních dat.
- Stránka má 32 B hlavičku a nejvýše 768 položek. Vzniklo 521 stránek, největší měla 64 544 B. Na stránku připadá 80 B v adresáři pro první klíč, skutečný SHA-256 stránky a dva krajní offsety. Tabulka datových segmentů má na záznam 24 B pro oba offsety, první pořadí a počet.
- Každá varianta má samostatný otisk layoutPin nad verzí, hranicemi, počtem, otiskem adresáře a vybranou segmentovou tabulkou. Společný pin pro srovnávací běh váže všechny tři varianty. Pro dotaz se vyžaduje externě ověřený otisk ze dřívějšího úplného auditu. Otisk přibalený do téhož neověřeného archivu nestačí.
- Úplná kontrola vyžaduje vzestupné klíče uvnitř stránky i přes hranice, žádné mezery či překryvy a souhlas všech položek se závěrečným rozsahem. Větší jednotlivý blob má samostatný člen, nejvýše 256 MiB v zabalené podobě. Při 256 MiB + 1 B se zápis odmítne. Pro extrémní rozbalené délky se kontroluje horní hranice 2 GiB podle [L5](../../src/beta_engine/experiment_gen2/l5store.py). Samotná délka v hlavičce nenahrazuje ověření skutečného výstupu, limitů dekodéru a obou otisků přes [packed_blob.py](../../src/beta_engine/experiment_gen2/portable/packed_blob.py).

| Cíl segmentu | Datové segmenty | Z nich větší jednotlivé | Všechny členy modelu | Index B | Centrální adresář ZIP B | Režie nad daty B |
|---|---:|---:|---:|---:|---:|---:|
| 16 MiB | 1240 | 6 | 1762 | 33688112 | 134546 | 33909094 |
| 64 MiB | 303 | 3 | 825 | 33665624 | 63201 | 33769348 |
| 256 MiB | 77 | 0 | 599 | 33660200 | 46015 | 33735664 |

[Protokol](inventory.json) uvádí objem jedné varianty bez obálky kořene. Všechny členy modelu tvoří datové segmenty, 521 stránek a jeden adresář. Výpočet režie zahrnuje nekomprimované stránky, jejich adresář, tabulku segmentů, místní i centrální hlavičky s 19bajtovými jmény a ZIP64 konec. Nezapočítává sportovní revize, manifest Runu ani metadata dalších důkazů. Velikost datového indexu pro 64 MiB je 33 665 624 B, tedy o 76,95 % méně než nekomprimovaný příspěvek položek v1. Toto srovnání neudává úsporu celého výsledného ZIPu.

## 4. Dotazy, poruchy a opakovaný přenos

[inventory_lookup.cjs](inventory_lookup.cjs) před zkopírováním adresářů ověří jejich rozměry a po zkopírování porovná otisk. Uvnitř soukromé kopie vyhledá stránku binárně. Po kontrole SHA-256 vyhledá záznam, následně segment a lokální rozsah. Při poškození stránky zastaví dotaz. Výsledek bez nálezu je přípustný jen po důvěryhodném předchozím ověření celku. První načtení archivu stále vyžaduje úplný audit.

[Dotazový protokol](inventory_lookup.json) zahrnuje 29 zásahů, z toho 15 nad 4 GiB, a tři dotazy na neexistující klíče. Celkem bylo vyžádáno 31 stránek o souhrnné délce 1 925 600 B, u každého zásahu jedna. Před nejnižším klíčem stačil samotný adresář. Samostatně byl ověřen poslední záznam každé varianty pod jejím vlastním otiskem. Pro běžnou variantu 64 MiB mají pole adresáře 48 952 B a největší stránka 64 544 B. Nejsou to měřené paměťové špičky procesu.

[Poruchová sada](inventory_faults.cjs) má [48 očekávaných odmítnutí](inventory_faults.json). Osm případů hlídá prostředky a meze, devět vazbu na kořen a stránky, 23 vnitřní konzistenci i při novém otisku vadných dat a osm přímé dotazy. Po nezávislé revizi byla odstraněna závislost na tom, že slice vytvoří kopii. U Node Buffer může jít o sdílený pohled. Testy napodobují toto chování podtřídou Uint8Array a mění původní adresář i znovu používaný stránkový buffer. Privátní kopie včetně posledního klíče předchozí stránky musí změny přežít.

### Model ceny obnovy

Předpokládáme jedno přerušení před rovnoměrně náhodně vybraným bajtem zabalených dat. Při obnově od poslední potvrzené hranice se znovu posílá dosavadní část přerušené jednotky. Pro délku L je součet přes všechny pozice L × (L − 1) / 2. Výsledky jsou vážené počtem bajtů a zaokrouhlené na bajty. U kratších potvrzovaných bloků se počítá i poslední neúplný blok každého segmentu.

| Cíl | Po celých členech B | Po 1 MiB B | Po 256 KiB B |
|---|---:|---:|---:|
| 16 MiB | 11572979 | 520395 | 130747 |
| 64 MiB | 35700329 | 523254 | 130991 |
| 256 MiB | 133302060 | 524032 | 131054 |

Zvětšení cíle z 64 na 256 MiB šetří jen 33 684 B režie. Při obnově celých členů však roste očekávaný opakovaný přenos z 34,05 na 127,13 MiB. S potvrzením po 256 KiB očekávaná ztráta klesá přibližně na 128 KiB u všech tří variant. Tento výpočet nezahrnuje dobu synchronizace, latenci, náklady kontroly prefixu, kompresi ani ztrátu potvrzení. Protokol z [etapy 7](ZIP64.md) ověřil skutečnou obnovu pouze malého syntetického vzorku po 64 KiB.

## 5. Reprodukce a další rozhodnutí

Provedeno ve V8 s [js-sha256](https://github.com/emn178/js-sha256/blob/dbb7a10027ee30304116a9ff8d8b810e0d1e6c7f/src/sha256.js) po ověření vektoru abc, [CRC32](https://github.com/SheetJS/js-crc32/blob/01cafc98c3785ac15fd36c731e35b660add07898/crc32.js) a stejným adaptérem prostředí zip.js jako v etapě 7. Pro reprodukci v Node 22.13+ z kořene repozitáře jsou připraveny následující příkazy. Poslední vyžaduje dostupný modul @zip.js/zip.js.

```sh
node experiments/storage_lab_2476/member_count.cjs
node experiments/storage_lab_2476/inventory.cjs
node experiments/storage_lab_2476/inventory_lookup.cjs
node experiments/storage_lab_2476/inventory_faults.cjs
node experiments/storage_lab_2476/member_count.cjs --external
```

Nativní příkazy a Python zůstávají neověřené. Limity 400 000 řádků a 8 192 segmentů jsou pouze bezpečnostní meze experimentu. Vyšší objemy budou potřebovat další úroveň stránkování. Globální paměť importu zůstává otevřená. [archive_reader.py](../../src/beta_engine/experiment_gen2/portable/archive_reader.py#L241) drží slovníky a množiny cest, [staging.py](../../src/beta_engine/experiment_gen2/portable/staging.py#L165) sleduje ID a množinu přítomných blobů a [blobs.py](../../src/beta_engine/experiment_gen2/portable/blobs.py#L235) počítá úplnou dosažitelnost. Stránkování jednoho inventáře tyto struktury samo neodstraňuje.

**Další nejhodnotnější krok.** Porovnat průběžnou kontrolu proti soukromému pracovnímu indexu SQLite pro množiny očekávaných, uložených a dosažitelných identifikátorů. Zkoušet chybějící, nadbytečné, duplicitní a osiřelé bloby včetně výřezů přes Fork a Restore. Před změnou kontraktu změřit skutečnou spotřebu RAM a disku včetně dočasných souborů a nákladů na ověření grafu ve skutečném Gen II.
