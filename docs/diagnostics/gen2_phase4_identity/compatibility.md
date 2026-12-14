# FAX v5 · rozhodnutí o reprodukovatelnosti a kompatibilitě

**Návrh pro Radima k samostatnému rozhodnutí, 14. 12. 2026.** Produkční pravidla, seedy, historie a verze v této diagnostice zůstávají beze změny. Analýza platí pro strom `91a0d79e3863424b7a30bc9ca1b4381595c98148`. Větev s diagnostikou neintegrovat do `buuk`.

## Co platí dnes

Master §17.4 a §31.18 PAQ-127 garantují stejný výsledek při stejném Saved stavu, efektivních pravidlech a konfiguraci, kompatibilním modelu, seedu a příkazu. Retry/resume zachovává seed. Výslovná alternativa má svůj zaznamenaný seed. Tato garance sama o sobě neurčuje, které části původu smějí rozhodnout o náhodě. PAQ-128 rozebírá pravidla odvození seedů samostatně.

| Scénář | Dnešní hranice |
| --- | --- |
| Tentýž Saved stav a příkazy, stejná ID a stejný model | Musí se shodovat sportovní výsledky a výměny. Diagnostika navíc požaduje přesné otisky a kořeny. |
| Jiná technická identita zdroje, shodná sportovní fakta | Otisky původu se musí lišit. Dnešní týdenní vývoj zahrnuje i původ, takže se mohou změnit atributy a pozdější zápasy. |
| Dva nezávisle založené Runy, stejný číselný seed | Dnes nelze zaručit stejnou populaci, Turn Pro, los ani sezonu. `turn_pro_model.turn_pro_draw` výslovně čte Run i Branch a `initial_turn_pro_draw` čte Run. Předsezonní historie má i vlastní větev. |

## Doporučení k rozhodnutí

Samostatně schválit, zda má u nových Runů pouhá výměna technických identit Saved při jinak shodných sportovních vstupech zachovat sportovní výsledek. Doporučuji ano. Úplná reprodukce dvou nezávisle založených Runů vyžaduje samostatnou specifikaci společných sportovních identit. Před rozhodnutím používat pro porovnání vždy kompletní připnutou historii.

### Navržené verzování v případě schválení

1. **Stávající pravidla zachovat.** Pro dosavadní schémata ponechat přesný dosavadní algoritmus včetně otisku checkpointu. Platí také pro jejich pokračování, Fork, Restore, export/import a přenos. U starých formátů zachovat byte po bytu původní zápis, včetně absence nových polí. Nevytvářet náhradní ID chybějících archivních revizí.
2. **Nový kontrakt výslovně vybrat při založení.** Vyhradit novou verzi politiky vývoje a schémat Runu, přechodu a odvozených důkazů. Uložit identifikátor schématu odvození, verzi modelu a původ seedu. Neznámou nebo chybějící povinnou verzi nového formátu odmítnout. Starší čtečka musí cizí formát odmítnout před zápisem. Zpět lze přepnout výchozí volbu pro budoucí Runy. Existující nový Run dále potřebuje čtečku své verze.
3. **Oddělit ověření původu od losování.** Nadále ověřovat úplný checkpoint, Saved vazby a rodiče, příkazy, důkazy slotů, výměny i pravidla. U nové politiky odvozovat náhodu pro atribut pouze z předem určených sportovních klíčů. Kandidáty jsou oddělená doména vývoje a její verze, zaznamenaný seed, stabilní identita hráče, absolutní dokončený týden a název atributu. Aktuální atributy, forma, věk, pravidla a kalendář nadále určují směr, práh a výsledek. Přesné kódování i význam alternativ musí být schváleny před implementací. Nevázat los jednoho hráče na serializaci jiné edice nebo jiného hráče.
4. **Nové důkazy kontrolovat nezávisle.** Rekonstruovat sportovní klíče z autentizovaných vstupů. Ověřit shodu vývoje, obnovy, nástupu nových hráčů, zápasů a navazujících událostí. Sportovní klíč nesmí autorizovat Save ani nahradit ověření integrity. Nesouvisející technickou změnu v diagnostickém páru vytvářet řádnými příkazy na dvou izolovaných kopiích.
5. **Nezávislé Runy řešit zvlášť.** Vyžadují mapování stabilních sportovních identit, pravidla pro Fork a vědomou alternativu, zmrazené balíčky a soulad generování hráčů, vnímání, Turn Pro, přihlášek, losů a zápasů. Pouhé nahrazení otisku ve vývoji takovou garanci nedává.

## Podmínky přijetí případné změny

- Starý v5 včetně známého W60 a všech negativních kontrol musí zůstat čitelný a přehratelný se shodnými kořeny a původními ID. V4 samostatně pouze z doložených vstupů.
- U nové politiky porovnat dvě samostatně zapsané historie s jedinou kontrolovanou změnou ID. Vyžadovat odlišné otisky původu, ale totožná sportovní fakta, včetně vývoje, příspěvků, pořadí, bodů ve výměnách a vítězů. V každé historii samostatně ověřit úplné logy včetně jejich vlastních kotev.
- Ověřit pořadí souběžných slotů, retry, Save, restart, Restore, Fork a úplný replay bez kotvy v Pythonu. Ověřit i záporné případy se změnou identity na disku bez nového podpisového řetězce, cizím zápisem, záměnou politiky a manipulací se sportovním klíčem.
- Archivní bránu zachovat přísnou. Zvlášť doložit shodu nad totožnými vstupy a odlišnost neúplného archivu. Žádné vypuštění otisků, přeskočení kontroly ani přeznačení původního selhání.
- Změnu sportovního kontraktu a verzí nenasazovat bez výslovného souhlasu vlastníka. Externí vydání podléhá samostatné kontrole projektu.
