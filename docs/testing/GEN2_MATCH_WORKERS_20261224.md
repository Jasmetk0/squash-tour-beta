# Generation II – paralelní zápasy a levnější kontroly během simulace

**Draft / HOLD, 24. prosince 2026.** O sloučení rozhoduje Radim. Základ je
spojený kandidát #2406 (`74a9496d4`). Nové přepínače jsou ve výchozím stavu
vypnuté. Bez databází a jmen hráčů.

## Co se mění

| Přepínač | Co dělá |
|---|---|
| `SQUASH_GEN2_MATCH_WORKERS=1` | Zápasy jednoho slotu hrají nejvýš čtyři pomocné procesy. Začnou už po náhledu slotu, hlavní proces mezitím dokončuje hotové zápasy. |
| `SQUASH_GEN2_THREADED_DEFLATE=1` | Velké texty se při Save komprimují na více jádrech. Obsah a jeho SHA-256 se nemění, komprimované bajty se liší. |
| `SQUASH_GEN2_CONTENT_GUARD=1` | Důkaz, že se hotový zápas od výpočtu svého otisku nezměnil, se počítá z binární podoby celého obsahu místo z textu JSON. Potřebuje `SQUASH_GEN2_TERMINAL_DIGEST_REUSE`. |
| `SQUASH_GEN2_DRAW_PLAN_REUSE=1` | Plán losu se znovu nestaví, dokud jsou všechny jeho vstupy stejné. |

První a poslední dva přepínače mají režim `verify`, který vše počítá i původní
cestou a při rozdílu skončí chybou.

Bez přepínače je rychlejší jen zápis kanonického textu a otisků v C++ a jejich
použití na místech, která dosud psala JSON v Pythonu. Text i otisky jsou stejné.

Myšlenka paralelních zápasů navazuje na #2375. Ten běží nad starším základem a
zápasy předává jako JSON. Tady se předává přesný graf objektů, proto rodič
výsledky znovu neparsuje ani nevaliduje jejich text.

## Záruky

- Zápas je čistá funkce svého zmrazeného vstupu, seedu, anchoru a zdravotního
  stavu. Místo výpočtu ani pořadí dokončení výsledek nemění. Efekty, pořadí,
  journal a Save zůstávají v hlavním procesu.
- Výsledek rozehraný po náhledu převezme jen tentýž slot se stejnými zápasy.
  Všechno ostatní se zahodí.
- **Replay** nepoužívá pomocné procesy, plány losů ani binární důkazy.
  Přepočítává zápasy sám a porovnává kanonické texty.
- **Co se vzdává:** hlavní proces věří vlastnímu pomocnému procesu, že zápas
  spočítal správně. Přenos chrání SHA-256. Otisk výsledku pro uložené efekty
  počítá pomocný proces z výsledku, jak ho odehrál, takže pozdější Replay odhalí
  i změnu při přenosu.
- Binární důkaz pokrývá každou třídu, pole, hodnotu, typ a pořadí. Zápas s čímkoli
  jiným důkaz nedostane a kontroluje se textem jako dosud.

## Když něco nevyjde

- Na start pomocných procesů se nečeká, do té doby hraje zápasy hlavní proces.
- Proces, který skončí, neodpoví do limitu nebo pošle poškozená data, se ukončí a
  jeho zápasy odehraje hlavní proces.
- Procesy mají společný paměťový rozpočet s předběžným ověřením Finals a se
  čtečkami historie. Nespustí se, když by strom procesů mohl překročit 8 GiB.
- Zavření kariéry je ukončí. Po násilném ukončení programu skončí samy.
- Proces zastavený uprostřed odesílání odpovědi by hlavní proces zdržel. Časový
  limit platí jen do začátku odpovědi.

## Párové měření

Stejný stroj (4 vCPU Intel Xeon 2,10 GHz, 16 GB RAM, CPython 3.12), kopie téže
databáze, FAX s 1 040 hráči, přihlášky ve formátu v2. Obě strany mají zapnuté
dřívější přepínače společného kandidáta, liší se jen čtyři nové a kód této větve.

Měření celé 1. sezóny běží, výsledek bude doplněn.

### Jednotlivé části

Týdny S1 W30 až W36, 82 příkazů, vždy stejné identity. Jednotlivé běhy, část
z nich při jiné práci na stroji, takže jde o orientační hodnoty.

| Změna | Dopad |
|---|---|
| Pomocné procesy, komprese ve vláknech a rychlejší zápis | zápasové sloty 35,1 → 24,4 s (dva týdny, starší formát přihlášek) |
| Binární důkaz a plány losů | potvrzení turnaje −48 %, přechod týdne −26 % |
| Start po náhledu a průběžné dokončování | zápasové sloty 49,8 → 44,8 s (první běh s profilerem) |

## Nezávislá kontrola

Kontrola nenašla cestu, jak změnit uloženou identitu, výsledek nebo pořadí.
Rozšíření sestavené s AddressSanitizer a UBSan prošlo testy včetně 20 000
poškozených přenosů. Našla ale tyto chyby, všechny jsou opravené a mají test:

1. Každý slot nechal v paměti celý svůj přenosový slovník, asi 0,4 MiB na zápas.
   Příčinou byl cyklus přes nativní tabulku, který Python nevidí. Původní test
   únik nezachytil.
2. Replay při zapnutém přepínači používal binární důkaz. Nově porovnává texty.
3. Ctrl+C během náhledu mohlo další příkaz nechat čekat bez konce.
4. Zavření jedné kariéry mohlo přerušit slot jiné, právě simulované kariéry.
   Chyba nastala před zápisem do journalu, data nepoškodila.
5. Dotaz na sdílenou sadu jmen polí mohl zakrýt její předchozí změnu.

## Meze

- Rychlost není měřená na Windows. Funkce tam ověřuje
  `gen2-hybrid-platform.yml`.
- Zisk závisí na volných jádrech. Na jednom nebo dvou jádrech procesy nevzniknou
  nebo pomohou málo.
- Dvě výchozí čtečky historie v Adminu kontrolují jen volnou paměť, ne celý strom
  procesů. Nečinné pomocné procesy k nim přidají asi 0,5 GB.
