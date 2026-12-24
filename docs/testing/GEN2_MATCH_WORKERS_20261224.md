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

Kariéra založená od začátku, S0 a celá S1: 634 příkazů a revizí, 5 243 zápasů.
Obě strany běžely po sobě na jinak nečinném stroji.

| Čas (s) | #2406 | tato větev | změna |
|---|---:|---:|---:|
| **Celý běh od založení** | **1 298,9** | **657,4** | **−49 %** |
| Zápasové sloty S1 (304) | 818,1 | 328,1 | −60 % |
| Potvrzení turnajů S1 (76) | 60,1 | 21,6 | −64 % |
| Přechody týdne S1 včetně Save (60) | 134,2 | 71,3 | −47 % |
| Rozhodnutí o přihláškách S1 (49) | 78,5 | 55,8 | −29 % |
| Losy S1 (75) | 40,4 | 31,3 | −23 % |
| Vstup do Finals S1 | 10,7 | 10,3 | −4 % |
| Přechody týdne S0 (60) | 41,9 | 33,6 | −20 % |

Všech 634 příkazů, uložených revizí i konečný otisk stavu je shodných. Špička
paměti hlavního procesu je 2 942 místo 2 997 MiB.

Třetí sezóna téže velikosti, S3 týdny 1 až 15 z uložené kariéry, tentokrát v
opačném pořadí (nejdřív tato větev). Všech 169 příkazů a konečný otisk shodné:

| Čas (s) | #2406 | tato větev | změna |
|---|---:|---:|---:|
| **Příkazy celkem** | **319,3** | **168,5** | **−47 %** |
| Zápasové sloty (84) | 224,4 | 100,9 | −55 % |
| Potvrzení turnajů (26) | 16,6 | 6,6 | −60 % |
| Přechody týdne včetně Save (15) | 37,7 | 23,8 | −37 % |
| Rozhodnutí o přihláškách (15) | 24,1 | 21,7 | −10 % |
| Losy (29) | 15,5 | 14,3 | −8 % |

Špička paměti celého stromu procesů v tomto úseku je 2 973 místo 2 533 MiB
(+17 %), vzorkovaná jednou za sekundu. Limit 8 GiB má velkou rezervu. Toto
měření je z verze před následující úpravou.

### Menší pomocné procesy

Pomocný proces potřebuje jen MatchEngine a zápis výsledku, jeden import mu ale
načítal celou databázovou vrstvu. Bez ní má po startu 45 místo 100 MiB. Párově
proti předchozí hlavě `5fe16e8e5`, špička součtu PSS celého stromu procesů se
čtyřmi pomocnými procesy, vzorkovaná po půl sekundě:

| Úsek | před | po | příkazy (s) |
|---|---:|---:|---:|
| S1 W30 až W32, první dvojice | 2 358 MiB | 2 173 MiB | 62,2 / 61,5 |
| S1 W30 až W32, opačné pořadí | 2 370 MiB | 2 177 MiB | 65,8 / 61,7 |
| S3 W1 až W4, jeden pár | 1 555 MiB | 1 351 MiB | 82,5 / 77,9 |

Špička jednoho pomocného procesu klesla ze 113 až 115 na 64 až 65 MiB. Všechny
příkazy jsou shodné. Rozdíl času neberu jako zrychlení. Největší pomocný proces je
teď předběžné ověření Finals z #2403, až 746 MiB. Drží jeden celý archivní slot
(až 61 MB textu a jeho model), menší by byl jen s ověřováním po zápasech.

### Windows

Runner GitHubu `windows-2022`, 4 jádra, CPython 3.12.10. Nová kariéra S0 a první
týdny S1 (cíl ordinal 70, 866 zápasů), čtyři běhy v pořadí A B B A na jednom
stroji. Obě strany mají stejný kód této větve, liší se jen čtyři nové přepínače.
Workflow `gen2-match-workers-bench.yml`, všechny čtyři kariéry shodné:

| Čas (s) | vypnuto (2 běhy) | zapnuto (2 běhy) | změna průměru |
|---|---:|---:|---:|
| **Celý běh** | 228,8 / 224,0 | 158,0 / 155,8 | **−31 %** |
| Zápasové sloty | 117,2 / 114,1 | 65,6 / 63,9 | −44 % |
| Potvrzení turnajů | 7,4 / 7,3 | 3,4 / 3,3 | −54 % |
| Přechody týdne včetně Save | 67,4 / 66,5 | 53,5 / 53,4 | −20 % |

Úsek obsahuje celou S0 bez zápasů, proto je celkový zisk menší než u celé S1.

### Kolik pomocných procesů

S1 W30 až W36 na čtyřech jádrech, vždy stejné identity, po jednom běhu. Zápasové
sloty trvaly se dvěma procesy 56,2 s, se třemi 47,0 s a se čtyřmi 48,5 s. Na
čtyřech jádrech tedy stačí tři (`SQUASH_GEN2_MAX_READERS=3`), ušetří paměť a
nechají jádro volné pro Admin.

### Úplný Replay a kontrolní běh

- Úplný Replay S0 a S1 odehraných s novými přepínači, sám bez jediného přepínače
  a bez audit anchoru: všech 634 revizí v pořádku, 1 447 s, špička stromu procesů
  5 890 MiB.
- S3 týdny 1 až 9 se všemi třemi režimy `verify`: každý zápas, důkaz i plán se
  počítal i původní cestou. Žádný rozdíl, 92 příkazů shodných.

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

Společné spojení s #2406 a #2407 pak odhalilo šestou, i s vypnutými přepínači:
zavření úložiště načítalo celý engine také v procesech, které ho načíst nesmějí.
Je opravená s testem.

## Meze

- Na Windows je změřený jen začátek kariéry, ne celá sezóna ani desktopová
  aplikace. Funkce tam ověřuje `gen2-hybrid-platform.yml`.
- Zisk závisí na volných jádrech. Na jednom nebo dvou jádrech procesy nevzniknou
  nebo pomohou málo.
- Dvě výchozí čtečky historie v Adminu kontrolují jen volnou paměť, ne celý strom
  procesů. Nečinné pomocné procesy k nim přidají asi 0,5 GB.

## Zkusil jsem a zahodil

- Přímý nativní zápis seznamu hráčů pro otisk slotu místo sdílených textů:
  9,6 → 6,7 ms na volání, celkem kolem 1 %.
- Druhé kódování slotu před zápisem do journalu by šlo nahradit binárním důkazem.
  Podle profilu by to ušetřilo jen 1 až 2 %, proto jsem ho nechal.
- Komprese slotů na pozadí před Save (dřívější pokus): méně než 1 %.

## Co zbývá a můj názor

Profil příkazů je teď plochý, žádná položka nepřesahuje asi 15 %. Slot stojí
zhruba 0,55 s bez ohledu na počet zápasů a dalších 31 ms za zápas (odhad z
proložení sedmi týdnů S1). Samotný MatchEngine nemá jedno horké místo, zápas trvá
asi 79 ms. Větší skok by vyžadoval buď zápasový výpočet v C++, nebo rozhodnutí,
že se zmrazený hotový zápas v jednom příkazu nemusí dokazovat opakovaně. To druhé
mění model důvěry a patří Radimovi.

Doporučené pořadí: nejdřív #2399, pak #2406 a #2407, potom tato větev. Přepínače
bych zapínal po jednom, `CONTENT_GUARD` a `DRAW_PLAN_REUSE` jako první, protože
nemají pomocné procesy. `MATCH_WORKERS` až po delším používání ve skutečné
desktopové aplikaci.

**Co mě znepokojuje**

- Přepínačů výkonu je už přes patnáct a některé fungují jen v kombinaci. Testuje
  se hlavně „vše vypnuto“ a „vše zapnuto“. Doporučuji jeden pojmenovaný profil,
  který by po ověření nahradil jednotlivé přepínače.
- Zrychlení často jen obchází opakované dokazování téhož obsahu. Kdyby události
  držely svůj ověřený kanonický text, většina otisků by odpadla bez dalších
  pamětí a přepínačů. Je to ale zásah do architektury a potřebuje rozhodnutí.
- Únik paměti přes nativní modul nezachytil žádný test ani měření paměti hlavního
  procesu, našla ho až nezávislá kontrola. Delší kariéry by měly mít v CI
  hlídaný růst paměti na zápas.
