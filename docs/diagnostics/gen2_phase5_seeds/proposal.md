# Návrh pro vlastníka · sportovní a technická identita

**Stav k 14. 12. 2026, návrh k rozhodnutí.** Současný model je nadále jedinou platnou referencí pro existující Runy. Experiment nezapisuje změněné seedy, hráče ani rozhodnutí do produkčních tabulek. Nevzniká automatický nárok na merge ani vydání.

## Doporučení

Radime, doporučuji pro **budoucí Runy s výslovně zvolenou novou verzí** přijmout zásadu, že technické ID uložené revize, větve nebo Runu samo o sobě nezmění sportovní výsledek. Novou náhodnou alternativu má vyvolat pouze zaznamenaná volba jiného seedu pro konkrétní simulaci. Běžné uložení, obnova nebo založení kopie kariéry nemá hráči přelosovat vývoj.

Rozhodnutí má tři oddělitelné části.

1. **Identita Save.** Stejná sportovní fakta a semena mají zachovat výsledky i při odlišném technickém ID. Technická shoda zůstává povinná pro opakování téhož příkazu nad stejným Saved.
2. **Samostatné Runy.** Nabídnout přesnou sportovní reprodukci jen tehdy, když se shodují uložené světové vstupy, aktivní pravidla, verze algoritmů, stabilní sportovní klíče, příkazy a příslušné seedy. Pouhý stejný číselný seed ani stejná jména tuto podmínku nesplňují.
3. **Větev.** Běžný Fork zdědí stav a pokračování náhody. Výslovná alternativa a každá samostatná Candidate Branch použijí vlastní zaznamenaný seed od určeného dosud nerozhodnutého místa. Tím je zachováno pravidlo [Masteru o Candidate Branches](../../../SQUASH_ENGINE_MASTER_VISION.md#L1355) a [retry a alternativách](../../../SQUASH_ENGINE_MASTER_VISION.md#L3386-L3395). Volbu dědění u obyčejného Forku je třeba potvrdit.

## Co ověřujeme

| Situace | Technický důkaz | Sportovní očekávání |
| --- | --- | --- |
| Stejný uložený příkaz, retry nebo pokračování po restartu | Stejný vlastník a závazné vstupy, shoda původního potvrzení a uložených důkazů. Nevzniká další Save bez příkazu. | Shodný výsledek, pořadí bodů, logy a odvozené stavy. |
| Jiná řádně vytvořená revize se stejnými sportovními fakty | Vlastní kořen, rodič, autorita a logy. Každou historii ověřit zvlášť. | Shoda účastníků, rozhodnutí, vývoje, bodů i pořadí při rovnocenných vstupech. |
| Nezávisle založené Runy s reprodukčním záměrem | Odlišné technické identity, které se nesmějí navzájem autorizovat. | Při splnění všech podmínek shodná sportovní historie. Srovnávat podle doložené mapy sportovních klíčů. |
| Fork téže kariéry | Původní prefix zůstává neměnný a dohledatelný. Nové příkazy mají vlastní autoritu větve. | Dosavadní fakta včetně Turn Pro, tokenů a zmrazených účastníků se dědí. Stejné pokračování bez explicitní změny náhody má zůstat sportovně stejné. |
| Nový seed | Původní průchod se zachová. Zaznamenat kdo, kde, pro kterou operaci, odkdy a s jakým seedem alternativu zahájil. | Očekáváme jiný vstup do příslušného losování. Shodné skóre může být náhodná shoda. Již rozhodnuté kroky tím zpětně nepřepočítávat. |
| Přepsání ID v SQLite bez platného řetězce | Odmítnout před hrou, zápisem nebo vydáním důkazu. | Shodný sportovní otisk nepovoluje cizí historii. |

## Dva otisky, odlišná odpovědnost

**Technický otisk** patří stávajícímu ověření. Pro novou verzi musí kromě dnešní úplné hlavičky, rodiče, obsahu všech segmentů, vlastníka, pravidel, potvrzení, auditů a kontroly původu vázat také verzi a sportovní otisk operace. Původní kontrola se nesmí oslabit. Hash vypočtený z nedůvěryhodného souboru sám o sobě původ neprokazuje.

**Sportovní otisk** vzniká pro každou operaci z výslovně pojmenovaných, historicky účinných vstupů. Zpětně jej sestavit z ověřených dat. Nepřebírat hodnotu sdělenou klientem. Slouží ke srovnání sportovních vstupů a dohledání prvního rozdílu. Výstupní sportovní otisk počítat zvlášť, aby změněný výsledek nešlo mylně označit za jiný vstup.

**Vstup do konkrétního losu** používá úzkou sadu souřadnic. Není vhodné místo checkpointu vložit otisk celé sportovní historie. Při opravě formy hráče A by vznikl nový hod také všem ostatním. Stejná souřadnice naopak umožní změnit rozhodovací práh nebo sportovní vstup, aniž se přelosují nesouvisející jevy. Například změna atributů může ovlivnit jiného hráče skrze vzájemný zápas nebo pořadí.

### Návrh záznamu

| Pole | Povinný obsah nové verze |
| --- | --- |
| `seed_policy_version`, `sport_projection_version`, `technical_binding_version` | Samostatné přesné identifikátory odvození, sportovní projekce a technické vazby. Odpovídající verze jednotlivých modelů a jejich parametrů uložit vedle nich. |
| `family_seed` | Hlavní sportovní seed světa. Při přesném opakování světa jej převzít, při novém náhodném světě uložit před první generací. |
| `continuation_seed`, `effective_from`, `scope` | Seed pokračování, počátek a rozsah. Trvalé charakteristiky osobnosti ani dříve připravené losy se tím nemění. Změnu použít teprve na dosud nerozhodnuté kroky. |
| `operation_seed`, `domain`, `model_version` | Zaznamenat pořadí odvození seedu pro týden, los nebo zápas. Stejný auditní příkaz má stejné hodnoty i při opakovaném odeslání. Rozdílné modely nemohou sdílet stejný prostor bez výslovného rozhodnutí. |
| `sporting_keys` | Stabilní identita hráče, edice, uzlu a události. Mapa na technické klíče je verzovaná a krytá kontrolou původu. Chybějící, nejednoznačnou nebo kolidující mapu odmítnout. |
| `sport_input_hash`, `sport_result_hash` | Dva okamžiky téže sportovní projekce, před provedením a po něm. Vstup nesmí obsahovat výsledek ani budoucí fakta. Sportovní výstup zápasu zahrne i jednotlivé výměny, časovou osu, únavu a další modelové následky. |
| `owner`, `origin`, `source_root` a stávající důkazy | Technické svázání s konkrétním Saved, pro Fork také s původním stavem a hranicí účinnosti. Nevytvářet závislost důkazu na jeho vlastním konečném kořenu. |

Identita počátečního hráče může vycházet z verze zdroje, sportovního světa, roku, země a pořadí při generaci. Přijatý balíček potřebuje výslovnou zdrojovou identitu a ověřené mapování. Pro příchozího hráče přidat generátor kohorty, sezonu a týden. Při Forku se už přidělené klíče zdědí bez přidělování nových. Ani automatický přepočet podle pořadí importovaných řádků, ani dohledání podle jména není bezpečná náhrada.

### Jak odvozovat náhodu

V produkčním návrhu omezit typy souřadnic na konkrétní schéma. Použít kanonické UTF-8 pole s verzí, doménou a typově odlišenými souřadnicemi. Zakázat implicitní převod booleanů, desetinných čísel a prázdných identit. Seedy v exportu zapisovat v přesném celočíselném formátu, mezi jazyky přednostně jako kanonický řetězec s uvedenou šířkou či kontrolovaným rozsahem. Pro každou funkci zmrazit algoritmus, pořadí bajtů a způsob výběru z intervalu včetně hraničních testů. Nepoužívat procesní hash ani pořadí naplánovaných úloh.

- U atributu adresovat politiku, sportovní rodinu, účinný seed pokračování, dokončený týden, hráče a atribut. Sazba, směr, věk a limity vycházejí z ověřeného stavu.
- Pro Turn Pro oddělit trvalou složku vnímání hráče od týdenní odchylky a losu rozhodnutí. Turn Pro ve W1 a během sezony mají různá pravidla. Zachovat historickou dostupnost informací a vlastní nedokonalé vnímání.
- Token při úplné rovnosti uložit při vstupu do Tour, svázat se stabilním klíčem hráče a příslušným sportovním počátkem. Nepřepočítávat při každém novém žebříčku. Ověřit Official i Race včetně vazby výsledků a náhradníků.
- U zápasu rozlišit draw seed, zápasový seed a vnitřní větve pro plán, výměny, rozhodnutí pravidel a intervaly. Nedokončený souběžný slot musí při pokračování číst stejné zmrazené vstupy. Změnu náhody vztáhnout k samostatné alternativě z bodu před jejich zmrazením.
- U zdraví nevytvářet novou náhodu tam, kde model jen přenáší fakta. Pro budoucí schválenou náhodnou událost vyhradit vlastní verzi, typ, sportovní klíč a okamžik. Nepoužívat ID lékařského záznamu jako zdroj náhody.
- U nováčků řešit společně roční objem, týdenní rozdělení, přidělení identity i jednotlivé seedy profilu. Současný sdílený registr Runu se po Forku nesmí potichu rozdělit.

## Kompatibilita a hranice zavedení

1. **Existující historie.** Původní čtečku a odvození zachovat beze změny včetně absence nových polí, původních SHA a zápisu starých dat. Pokračování, Fork, Restore a přenos starého Runu dědí jeho politiku. Chybějící verzi interpretovat jako původní pouze u výslovně známých starých schémat. V4 ponechat samostatně.
2. **Nové Runy.** Teprve po schválení vlastníkem přidat verzi do vytvoření světa a všech zúčastněných zápisů. Bez znalosti verze odmítnout před zápisem. Zpětné vypnutí výchozí volby pro další Runy neumožňuje přepnout již založenou historii. V tomto návrhu není převod existujících Runů za běhu.
3. **Přísná regrese.** Původní archivní kontrola zůstává povinná a zachovává všechny porovnávané hodnoty i negativní výsledek. Nad stejným autentizovaným vstupem odlišný výsledek znamená regresi. Nad odlišnými vstupy se dá nejprve určit místo první divergence. V nové verzi ji lze označit za technicky rovnocennou až po samostatném důkazu původu, shody sportovních vstupů a shody sportovních výstupů.
4. **Před případným zavedením.** Uzamknout referenční vzorky obou verzí pro všechny platformy, reprodukovat starou W60 a nezávislý replay, projít celé dvě nové historie přes skutečně odehrané turnaje, přechod sezony, pokračování, poškození a Restore. Ověřit rozdílné pořadí zpracování souběžných slotů, cizí zápis, retry, změnu horizontu i zachování bodových příspěvků. Změřit CPU, RSS, růst databáze a čas znovuotevření. Teprve potvrzený výsledek může vést k rozhodnutí o nasazení.
5. **Interní rozsah.** Test používá fiktivní lokální data FAX, existující závislosti a izolované SQLite kopie. Neodesílá databáze ani hráčská data mimo běhové prostředí. Externí vydání podléhá samostatné bráně projektu.
