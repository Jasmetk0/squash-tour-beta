# Experiment 02 · Fyzické bloky detailů a shoda checkpointu

**28. 12. 2026 · izolovaná větev · HOLD** · Základ 0320f712, návaznost na [etapu 1](README.md). Cílem je vybrat kandidáty pro další měření na Gen II. Výsledek nemění pravidla, produkční čtečky ani formát ukládání.

## Stav důkazů

| Vstup | Skutečně provedeno | Hranice |
|---|---|---|
| Starší výsledek Match Engine v8 | Přesné výřezy, komprese a rozbalení, SHA-256 a porovnání všech bajtů | Jediná rally, formátovaný testovací JSON |
| Umělý slot s 80 záznamy | Komprese zlib na úrovni 6, uložení do souvislého pole bajtů, čtení bloků, kontrola integrity a přesná obnova | Data v paměti, bez fyzického čtení disku a bez sportovního modelu |
| Nativní Gen II se dvěma edicemi | Připraven [spustitelný případ](gen2_case.py) a statická kontrola rozhraní | Python, SQLite a server během této etapy neběžely |

V existující [sealed_matches.py](../../src/beta_engine/experiment_gen2/sealed_matches.py) už je volitelné úsporné dekódování výsledků potvrzené edice. I tato cesta čte celá těla pro potvrzení otisku. Tady zkoumáme fyzickou granularitu čtení. Pro skutečné užití dále vyžadovat současné ověření edice, časové osy, účastníků a oprávnění. Přístup k historické stránce nesmí povolovat sportovní rozhodnutí se slabší kontrolou.

## 1. Přesná rekonstrukce staršího výsledku

[legacy_engine_v8.json](../../tests/fixtures/matches/legacy_engine_v8.json), Git blob db5db71ebb21c525cf83439c17ba076b13cdd74e. Z pevně identifikované UTF-8 fixture o 47 299 B jsme vyřízli původní hodnotu result. Zachovali jsme mezery, desetinné zápisy i pořadí klíčů. Řezy jsou vázané na přesný hash souboru, nejde o obecný parser. Přehrání bez nového výpočtu soupeřů, skóre a RNG.

| Část | Původní B | Samostatně zlib B |
|---|---:|---:|
| Zbytek JSON včetně klíčů a oddělovačů | 670 | 274 |
| Rally | 27 560 | 3 798 |
| Časová osa | 1 551 | 573 |
| Stamina | 6 223 | 928 |
| Celek v jediném proudu | 36 004 | 4 847 |

Čtyři samostatné proudy zabraly 5 573 B (+14,98 %). Spojení tří logů do jednoho proudu a ponechání rámce zvlášť zabralo 4 953 B (+2,19 %). Čísla nezahrnují mapu řezů a adresy. Rámec s prázdnými místy není validní MatchResult. Původní a znovu složený výsledek byly shodné po bajtech, SHA-256 73450ce09dda56a19c32d613d54114702c0f79c284cdc9ae21bd65ee6b0040e6. Záměna dvou komponent při čtení selhala.

**Důsledek pro další experiment.** Zachovat detail jednoho zápasu pohromadě. Samostatnou kompresi jednotlivých typů logů měřit až u skutečných spotřebitelů vyžadujících jejich nezávislé čtení. Z této fixture nelze předpovědět kompresní poměr běžného dlouhého zápasu.

## 2. Cena jednoho detailu

[packing.cjs](packing.cjs) vytváří 80 různých syntetických řádků, 32 až 74 položek na běžný řádek a jeden odlehlý případ s 200 položkami. Zahrnuje ne-ASCII znaky i interpunkci v textových polích. Vysoký podíl syntetických otisků a malý společný rámec jsou vlastnosti tohoto konkrétního vstupu. Výběr deseti řádků je test rozptylu přístupů, nikoli odehrání deseti zápasů téhož hráče v jednom slotu.

Použita jedna souvislá oblast bajtů. Na začátku leží komprimovaný adresář s vybranými metadaty, mapou zápasů, délkami a SHA-256 před kompresí i po ní. Následují samostatné komprimované bloky. Do velikosti účtujeme navíc 36 B za externí digest adresáře a 32bitovou délku adresáře. Tato účtovaná kotva je v pokusu předána odděleně v paměti. Původní proud má 1 732 968 B a komprimovaný celek 533 123 B, bez dodatečného indexu. Všechny varianty obnovily stejné původní bajty.

| Skupina | Uloženo B | Režie oproti celku | Průměr komprimovaných B na detail | Průměr rozbalených B | P95 rozbalených B | 10 rozptýlených, rozbaleno B | 10 sousedních, rozbaleno B |
|---|---:|---:|---:|---:|---:|---:|---:|
| Původní celek | 533 123 | 0 % | 533 123 | 1 732 968 | 1 732 968 | 1 732 968 | 1 732 968 |
| 1 | 564 938 | +5,97 % | 15 520 | 42 238 | 49 261 | 230 857 | 231 998 |
| 2 | 556 793 | +4,44 % | 21 827 | 58 202 | 69 888 | 425 239 | 226 302 |
| 4 | 547 880 | +2,77 % | 33 555 | 98 631 | 114 123 | 842 470 | 317 386 |
| 8 | 542 971 | +1,85 % | 59 386 | 183 829 | 235 748 | 1 743 363 | 410 217 |
| 16 | 540 164 | +1,32 % | 112 230 | 356 412 | 409 519 | 1 742 665 | 409 519 |
| 80 | 537 968 | +0,91 % | 537 968 | 1 742 140 | 1 742 140 | 1 742 140 | 1 742 140 |
| Cíl 64 KiB | 554 460 | +4,00 % | 23 975 | 66 206 | 74 135 | 526 168 | 225 437 |

Jednotlivý zápas na rámec zvětšil uložený vzorek o 31 815 B. Při průměrném přístupu k jedinému detailu se rozbalilo o 97,56 % méně bajtů včetně adresáře. U deseti rozptýlených záznamů po osmi zápasech na blok bylo potřeba otevřít všech deset bloků. S adresářem to vyšlo dráž než původní celek. Varianta 80 je také členěná, jen s jedním tělem a adresářem.

**Význam čísel.** Průměr dává všem 80 detailům stejnou váhu. P95 je 76. hodnota po vzestupném seřazení. Počítáme z délek skutečně vytvořených a ověřených bloků. Každý samostatný požadavek započítává načtení adresáře. Sloupce s rozbalenými daty zahrnují rozbalená metadata. Pro dávku se počítá adresář jednou a každý dotčený blok jednou. Pole tests v [packing.json](packing.json) uvádí jen datová těla v pořadí počet bloků, komprimované B, rozbalené B a největší rozbalený blok B. Pole coldDetail už zahrnuje adresář. Výsledky nejsou časem, RAM ani čtením SQLite stránek. Užitečnost malého bloku může omezit režie samostatných přístupů.

Varianta 64 KiB je cíl pro seskupování. Jeden nedělitelný záznam má 79 021 B a dostane vlastní blok. Před produkčním návrhem oddělit tvrdý limit čtečky od cíle seskupování a navrhnout podporu velkých jednotlivých zápasů. Laboratorní dekodér je určen pouze pro vlastní důvěryhodné vstupy, bez ochrany obecného importu.

**Kontroly.** V každé variantě se čte běžný detail, odlehlý detail, deset sousedních, deset rozptýlených, třikrát stejný a všechny detaily. Ověřuje se shoda včetně pořadí a opakování. Každá varianta odmítá cizí ID, změněný adresář, zkrácené tělo, poškozený poslední blok při jeho čtení, odpojený počet událostí i posunutou hranici. Pokud je bloků více, detail z prvního bloku zůstává čitelný při poškození posledního. To ukazuje hranici líného ověření. Předchozí autorizace adresáře, ověření všech vstupů a přestavba projekce ze zdroje zůstávají podmínkami. Samotný hash přijatý ze stejného nedůvěryhodného souboru neprokazuje původ.

## 3. Připravené ověření s Gen II

[gen2_case.py](gen2_case.py) nemá parametr pro uživatelskou kariéru. V soukromém dočasném adresáři použije PaddedPairCase podle [existujícího integračního testu](../../tests/api/test_gen2_archived_match_batch.py). Vytvoří 128 hráčů, dvě syntetické edice, 40 zápasů, Save mezi kvalifikací a hlavní částí a přechod do W5.

1. Ověřit kariéru samostatným Replay od původu bez anchoru. SQLite backup za konzistentního čtení a zachování dvojice revision_id a root. Otevírat uzavřenou kopii bez sidecarů pomocí inspection_reader, immutable a query_only.
2. Ověřit autentizovanou linii, sportovního vlastníka, prázdný draft a uzavřené segmenty. Porovnat detail každého záznamu při plném dekódování a dávce ze stejné revize. Vyžadovat všechny tři druhy logů.
3. Přesné výřezy accepted uložit do nové dočasné SQLite DB pro každou velikost bloku. Uložit i neměnný zbytek slotu. Otisk manifestu držet mimo experimentální DB. Kontrolovat digest komprimovaných i původních dat, polohu záznamu a jeho ID.
4. Přes adaptér znovu sestavit bajty slotů pro skutečnou funkci l5audit.audit_checkpoint. Požadovat úplnou shodu s původním výsledkem a prokázat použití všech nahrazených událostí. Úmyslně poškodit blok pouze ve zkušební DB, vyžadovat odmítnutí, provést rollback a znovu ověřit. Nakonec porovnat otisk vstupní kopie.
5. Python používá jiný fyzický obal než model v paměti. Měří samostatně velikost DB, součet komprimovaných těl, velikost nekomprimovaných manifestů a rozbalované tělo pro detail. Nezahrnuje do něj čas, dekódování manifestu ani stránky indexu. Obě varianty mají stejný cíl zachování logických bajtů.

Ověření přes adaptér se týká checkpointu. Replay pracuje na původní DB a neověřuje samostatnou hratelnost z rozdělených dat. Případ není měřením výkonu a nemá právo přepsat zdroj, spustit workflow či aktivovat jiný režim enginu.

## 4. Reprodukce

Z kořene repozitáře, s původními LF bajty fixture a bez změn závislostí aplikace. Pro Node 20 použít místní kopii [pako 2.1.0](https://github.com/nodeca/pako/blob/3c06216518c259b569a5168dee867e6dabbe5160/dist/pako.js) vně repozitáře jako pako.cjs. SHA-256 souboru e3c8f46f5a741598157ba051a9a0c043bcdc879c1867d3268e4058d4fae5fe3e. V Node se používá vestavěný crypto. Při provedení v izolovaném V8 se stejnou funkcí experiment byl použit [js-sha256 0.11.0](https://github.com/emn178/js-sha256/blob/dbb7a10027ee30304116a9ff8d8b810e0d1e6c7f/src/sha256.js) a kontrolní vektor abc. Knihovny se neukládají do enginu. Žádné schválení nových produkčních závislostí nebo externího vydání.

```sh
node experiments/storage_lab_2476/packing.cjs /private/path/pako.cjs
python3 experiments/storage_lab_2476/probe.py
PYTHONPATH="$PWD/src" python3 -m experiments.storage_lab_2476.gen2_case
```

Druhý příkaz vyžaduje Python 3.12 se SQLite a zlib. Třetí také testovací prostředí projektu včetně pytest, lokálního HTTP serveru a běhu subprocessů. Spustit odděleně od uživatelských dat, bez výkonnostních experimentů a bez optimalizace -O. Konzolová část Node a oba příkazy Pythonu zatím vyžadují běhové ověření.

## 5. Doporučení

Porovnat nejdříve jeden, dva a čtyři zápasy na rámec se současným slotem. Vlastní snížení objemu čtení nelze zaměnit se zmenšením databáze. Pro přehled výsledků má mít přednost ověřená projekce, pro jednotlivý detail samostatně adresovatelný zápas. Pro dlouhé kariéry změřit i opakované čtení stejného hráče z různých slotů. Volbu velikosti ponechat otevřenou do srovnání s provozními daty, zahrnout počet čtení, p95 latence, špičku RSS, CPU, režii adresářů, WAL a shodu Replay. Nový formát i změna důvěry zůstávají na rozhodnutí vlastníka.
