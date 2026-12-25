# FAX — tvůrčí osnova světa

**Stav:** [PROVISIONAL] návrhy tohoto chatu pro diskusi s Radimem.
Nové náměty na této stránce čekají na potvrzení; převzaté hranice odkazují
na [zdrojový výchozí stav](README.md#ověřený-výchozí-podklad).

## 1. Jaký zážitek chceme vytvořit

**[PROVISIONAL — doporučení]** FAX by měl mít rozpoznatelnou sportovní geografii.
Při pohledu na zemi nebo turnaj má být zajímavé vědět, proč právě tam squash
vypadá daným způsobem: kdo ho hraje, jak se hledají talentovaní hráči,
jaké příležitosti mají a které události jsou pro dané prostředí důležité.

Navrhuji budovat svět pomocí vztahů a kontrastů. Velikost populace,
popularita sportu, dostupnost hry a úroveň podpory se mohou rozcházet.
Historická prestiž nemusí odpovídat současné kvalitě prostředí.
Jednotlivý výjimečný hráč může vzejít i ze slabého systému.

To odpovídá již schválenému Country V1: země ovlivňuje squashové prostředí,
nikoli vrozený talent, osobnost nebo národní herní DNA hráčů.
Konkrétní číselné hodnoty ani nové účinky tím nejsou rozhodnuté.

## 2. Země a geografie

**[OVĚŘENÝ PODKLAD]** Vestavěný index na výchozím commitu obsahuje:

| Kód | Země podle Masteru | Co potřebujeme společně rozpracovat |
| --- | --- | --- |
| BOG | Bogemia | Identita, vazby na okolí, vnitřní rozdíly a squashové prostředí |
| GER | Germanica | Stejný katalog otázek; existující velikost sama neurčuje sportovní dominanci |
| HUN | Hungarica | Odlišitelné prostředí a vztah ke společnému turnajovému systému |
| POL | Polandia | Odlišitelné prostředí a vlastní turnajové identity |

Master dále zmiňuje Anglicu, Francicu, Maghiru, Amerigu, New Anglicu,
New Francicu, Californicu a další země či regiony.
**[OPEN]** Přesný úplný katalog, jejich členění a konkrétní parametry.
Samotná zmínka v Masteru není důkazem hotového zdrojového záznamu.

**[PROVISIONAL — postup]** Nejprve sestavit přehled zemí a jejich vazeb,
potom detailně rozpracovat malou reprezentativní skupinu.
Města, tradice, instituce a případná dějinná období lze nejprve popsat
autorsky. Z tohoto popisu automaticky nevzniká požadavek na nový runtime model.

Geografické vrstvy zachováme odděleně:

| Vrstva | Co při návrhu řešíme |
| --- | --- |
| Obecný region | Geografické a přehledové členění světa |
| Travel Region | Přiřazení pro hrubou cestovní geografii podle podporovaného modelu |
| Timezone Area | Samostatnou topologii časového posunu; konkrétní FAX oblasti zůstávají otevřené |

Počet oblastí, kódy a hranice nevymýšlíme jako již rozhodnutou konfiguraci.
Existující zemské údaje z jiného projektu nebo importu vyžadují kontrolu
identity, časového základu a provenance před převzetím.

## 3. Kontrasty squashových prostředí

**[PROVISIONAL — ilustrativní náměty, zatím bez přiřazení zemím]**

| Typ prostředí | Zajímavý kontrast pro svět | Co z něj nesmíme automaticky odvodit |
| --- | --- | --- |
| Tradiční centrum | Dlouhá historie, mnoho institucí, tlak na udržení postavení | Zaručenou generaci šampionů |
| Menší země s dostupným squashem | Silná běžná účast, omezenější podpora světové kariéry | Vrozený národní herní styl |
| Nově rostoucí centrum | Nové příležitosti, kratší tradice a postupné budování prestiže | Okamžitý nárůst talentové kvality |
| Velká země s nerovným přístupem | Mnoho obyvatel, ale omezený squashový záběr | Prostou úměru obyvatelé = počet profesionálů |
| Výjimečná osobnost ve slabém prostředí | Jeden hráč přesahuje úroveň národní infrastruktury | Automatický přepis country ratingů podle výsledků |

Tyto náměty mají pomoci při psaní zemí. Nejsou novou taxonomií enginu
ani automatickým způsobem přiřazení šesti ratingů.

## 4. Pracovní karta země

Pro každou rozpracovanou zemi budeme vyplňovat:

| Položka | Návrhový obsah |
| --- | --- |
| Stav a zdroj | Existující podklad / nový návrh / potvrzení vlastníka; datum a odkaz |
| Identita | Název, pracovní kód nebo ověřená existující identita; historická jména |
| Geografie | Sousedství, členění a oddělené regionální vrstvy |
| Časový základ | Rok nebo období, ke kterému se údaje vztahují |
| Populace a rozloha | Hodnoty se zdrojem či explicitně označeným návrhem |
| Squashová kultura | Kdo hraje, dostupnost, tradice, rozvoj a mezinárodní příležitosti |
| Šest ratingů | Až zdůvodněné návrhy; každá hodnota se stavem a časovou platností |
| Turnajové identity | Možné Series, jejich role a vazba na zemi |
| Historie | Autorský kontext oddělený od skutečně simulovaných výsledků |
| Otevřené otázky | Rozpory, chybějící údaje a volby pro Radima |

Produktový cíl ratingů je 1–10 s nejvýše jedním desetinným místem.
Číselná kalibrace zůstává otevřená a podpora konkrétního exportu se musí
ověřit při jeho implementaci. Nevyplněné hodnoty nejsou nuly.
Autorské dějiny nevkládáme jako odehrané zápasy nebo falešné kariérní statistiky.

## 5. Turnaje, které mají vlastní identitu

**[PROVISIONAL — doporučení]** U každé zamýšlené Series nejprve popsat:

- proč je pro danou zemi nebo region důležitá;
- její dlouhodobý název, historii a případné změny identity;
- místo v soutěžním systému a vztah k ostatním Series;
- sezonně proměnlivé údaje, které musí zůstat oddělené od identity;
- otevřené otázky k formátu, kategorii a bodování.

Lze tak uvažovat o tradičním prestižním turnaji, dobře dostupném vstupním
turnaji nebo novém pořadateli budujícím renomé. Dokud Radim nepotvrdí
konkrétní návrh, nejde o schválené soutěže ani herní mechanismy.

Stávající katalog kategorií v Masteru §14.2 je pracovní základ.
Případné změny se předkládají výslovně. FAX default používá 61 weeků;
konkrétní rozpis, návaznosti a souběhy sestavíme až z navržených Series.
Současný 80-Edition akceptační rozpis nepřebíráme jako hotovou turnajovou mapu.

## 6. Nejbližší společný výstup

**[PROVISIONAL — doporučení]** První tvůrčí krok má dodat krátký seznam
zemí se stavem podkladů a několik srovnatelných karet zemí.
Poté vybereme první turnajové identity a ověříme, jaký obsah patří
do World, Category, Series a Calendar Package.

Nevyplněný svět nemusíme dokončit najednou. Každý blok má mít jasně
viditelný stav a být použitelným podkladem pro následující společnou diskusi.
