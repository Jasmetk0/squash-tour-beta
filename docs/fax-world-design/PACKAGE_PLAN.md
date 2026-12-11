# FAX — skladba navrhovaného obsahu

**Stav:** pracovní mapa podle Masteru v90 §§4.1–4.11.
Význam již schválených typů přebíráme; konkrétní nové FAX payloady
a jejich převod do produkce zde ještě neschvalujeme.
I vlastníkem potvrzená varianta je pouze aktuálním pracovním návrhem, dokud
neproběhne samostatné výslovné finální schválení konkrétního obsahu a jeho
převodu. Toto nemění již platnou autoritu Masteru.

## Konkrétní obsah a podklad enginu

Po Radimově upřesnění 11. 12. 2026 se potvrzovací bloky soustředí na
konkrétní FAX obsah. Definice balíčkových typů, způsob importu,
rankingový mechanismus nebo obecný vznik hráčů jsou převzaté podklady.
Novým obsahem jsou například názvy FAX kategorií, konkrétní země a jejich
hodnoty, turnajové Series a první sezonní rozpis.

Tento návrh také eviduje konkrétní FAX výchozí nastavení, například
61 weeků a Best 15 v první sezoně. Evidence významu ještě neurčuje,
ve kterém souborovém schématu či konfigurační úrovni bude hodnota fyzicky
uložena; tuto hranici nadále určuje aktuální Master a podporovaný formát.

Aktuální obsahový blok B2 v [pracovních poznámkách](WORKING_NOTES.md)
předkládá čtyři FAX Tours s kategoriemi. Je to obsah Category Package;
body, kapacity a další otevřené parametry se potvrzují samostatně.

## 1. Kam co patří

| Typ balíčku | Schválený význam | Co zde můžeme navrhovat |
| --- | --- | --- |
| World Package | Země, podporovaná geografie, populační historie, šest country ratingů a generační konfigurace | FAX katalog, charakter zemí, geografické vazby a zdůvodněné časové údaje |
| Category Package | Soutěžní hierarchie a příslušná časově platná pravidla | Konkrétní FAX systém a výslovně označené varianty jeho obsahu |
| Series Package | Trvalá identita turnajových Series a dlouhodobé výchozí vlastnosti | Názvy, kontinuita, role pořadatelů a vazby Series |
| Calendar Package | Edition Plans, sezony, weeky a konkrétní overrides | Rozpis jednotlivých ročníků a sezon |
| Setup Package | Reprodukovatelná skladba vybraných konkrétních verzí balíčků | Návrh prvního přenositelného FAX sestavení a přesného zahrnutého scope |
| Player Package | Hráči jsou schváleným typem balíčku | Seznam obsahových otázek; přesné schéma, časová a sportovní data a vazba na Setup zůstávají OPEN |

„Countries Package“ lze používat jako srozumitelné označení country scope
World Package. Návrhový sešit tím nezakládá další potvrzený technický typ.
Přímé propojení s aplikací Woorld FAX není požadovanou podmínkou.

## 2. Hranice, které se při tvorbě nemění

- Package je zdroj; import vytváří nezávislou Runovou kopii s provenance.
- Změna zdrojového návrhu nebo balíčku sama nemění již vytvořený Run.
- Identitu neurčuje shoda názvu. Přejmenování a nový objekt jsou různé případy.
- Partial scope uvádí, co balíček skutečně obsahuje. Neuvedené části se nemažou.
- Nezahrnutý obsah, zachovaná unresolved reference a nevalidní data jsou různé stavy.
- Series nenese konkrétní sezonní rozpis ani výsledky. Konkrétní plány patří Calendaru.
- Setup skládá obsah a jeho verze; nepřidává nový druh sportovních pravidel.
- Nový námět nesmí bez výslovného rozhodnutí změnit otevřenou či odloženou mechaniku.
- Vestavěné zdroje, jejich kopie a Saved historie mají odlišné vlastnictví.

Podrobnosti určuje [Master](../../SQUASH_ENGINE_MASTER_VISION.md);
tento zkrácený seznam ho nenahrazuje.

## 3. Návrh autorských bloků

**[PROVISIONAL — doporučení tohoto chatu]**

| Blok | Výstup pro společné posouzení | Návaznost |
| --- | --- | --- |
| Základ světa | Přehled zemí, názvů, identit a geografických vazeb | World |
| Prostředí zemí | Karty squashové kultury a časově zasazených parametrů | World |
| Soutěžní mapa | Vazby systému, Tours a kategorií, s označením případných změn | Category |
| Turnajové identity | Seznam Series s jasnou rolí a zdrojem návrhu | Series |
| Konkrétní sezona | Edition Plans, termíny, souběhy a otevřené konflikty | Calendar |
| Vybrané sestavení | Přesný seznam zahrnutých balíčků a jejich potvrzených verzí | Setup |

Jde o pořadí tvorby podkladů, nikoli o šest nových typů balíčků,
implementační úkoly pro ostatní agenty nebo příslib konkrétního release.
Player Package se do prvního sestavení nepřidává implicitně.

## 4. Kdy se návrh smí stát zdrojovými daty

Před konkrétním převodem potřebujeme doložit:

1. Radimovo potvrzení přesného obsahu a otevřených produktových voleb.
2. Identifikovaný výchozí zdroj, stabilní identity a časovou platnost údajů.
3. Vybraný podporovaný Package formát, verzi a závislosti.
4. Vyřešený rozdíl vůči existujícímu canonu nebo výslovné nové rozhodnutí.
5. Konkrétní implementační scope a potřebnou validaci podle testovací politiky.

Převod připravíme na Radimův výslovný pokyn. Samotné schválení země
není automatickým souhlasem se všemi navrženými turnaji, ratingy či formáty.
Merge návrhového dokumentu také není automatickým importem do Runu.

## 5. Původ obsahu

V prvním kroku používáme existující projektové podklady a výslovně
označené nové návrhy tohoto chatu. Nejsou přidány cizí datové sady,
obrázky, loga, licence ani jiné assety.

Další převzaté materiály musí mít uvedený původ a použitelný rozsah.
Případné budoucí zveřejnění konkrétních balíčků se řídí již existujícím
[produktovým release gate](../PRODUCT_RELEASE_COMPLIANCE_GATE.md).
Tento pracovní prostor sám neprohlašuje novou značku či obsah za právně prověřené.
