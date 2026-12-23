# Generation II – rychlost celosezónní simulace (#2395)

**Draft / HOLD, 23. prosince 2026.** O sloučení rozhoduje Radim. Oba přepínače
jsou ve výchozím stavu vypnuté.

Celá 1. FAX sezóna (1 040 hráčů, 5 243 zápasů, W1 až konec včetně Finals) trvá
23 min 10 s místo 28 min 13 s (−18 %). Zápasové sloty jsou rychlejší o 24 %. Prvních sedm
týdnů 3. sezóny trvá 274 s místo 324 s (−15 %). Všech 567 a 63 uložených revizí,
jejich kořeny i konečný otisk stavu jsou shodné. Špička paměti se nemění.

## Co profil ukázal

py-spy nad složením #2391, #2392, #2393 a tohoto kandidáta, všechny dosavadní
přepínače zapnuté:

| Podíl na čase příkazů | S1 W7–W10 | S3 W1–W4 |
|---|---:|---:|
| Výpočet zápasů (`MatchEngine`) | 38 % | 26 % |
| Kódování modelů pro otisky | 16 % | 10 % |
| Přihlášky | 6 % | 20 % |
| Validace JSON | 5 % | 11 % |
| Save | 6 % | 8 % |
| Úklid na konci kroku | 4 % | neměřeno zvlášť |

Napříč tím bral automatický cyklický úklid paměti Pythonu 16,4 s z asi 98 s
(S1 W7–W10). Našel při tom kolem 4 000 objektů, nejvýš 42 najednou.
S přepínačem trvá zbylý úklid 4,1 s.

Přihlášky ve 3. sezóně řeší nový formát v #2392. Souběžný výpočet zápasů je #2375.

## Co se změnilo

1. `SQUASH_GEN2_NATIVE_MATCH_RNG=1|verify`. Jeden zápas odvodí asi 3 300 seedů a
   vytvoří 2 500 generátorů, většinou kvůli jedinému číslu. C++ počítá stejné
   seedy (BLAKE2b) a stejné hodnoty MT19937 jako `DeterministicRng`, který zůstává
   výchozí a referenční. `verify` porovná každou hodnotu a při odchylce zastaví.
   Replay používá v režimu `1` vždy referenční Python, takže je na C++ nezávislý.
2. `SQUASH_GEN2_STEP_GC_PAUSE=1`. Uvnitř kroku se nespouští automatický cyklický
   úklid. Uvolňování podle počtu odkazů a úplný úklid na konci kroku zůstávají.

## Párová měření

Stejný stroj (4 vCPU Intel Xeon 2,10 GHz, 16 GB RAM, CPython 3.12), kopie téže
databáze, stejný kód, liší se jen oba přepínače. Obě strany mají ostatní přepínače
zapnuté. Měřená kariéra má původní formát přihlášek (v1).

| Čas (s) | S1 celá, vypnuto | S1 celá, zapnuto | změna | S3 W1–W7, vypnuto | S3 W1–W7, zapnuto | změna |
|---|---:|---:|---:|---:|---:|---:|
| Zápasové sloty | 1 098,2 | 832,0 | −24 % | 126,4 | 97,0 | −23 % |
| Rozhodnutí o přihláškách | 157,0 | 136,7 | −13 % | 60,2 | 46,3 | −23 % |
| Losování | 58,0 | 53,1 | −9 % | 25,5 | 21,3 | −16 % |
| Přechody týdne | 144,8 | 141,0 | −3 % | 20,5 | 19,4 | −5 % |
| Potvrzení výsledků | 60,7 | 63,4 | +4 % | 7,4 | 7,4 | +1 % |
| Vstup do Finals | 78,5 | 69,6 | −11 % | – | – | – |
| Příkazy celkem | 1 599,8 | 1 298,2 | −19 % | 240,1 | 191,7 | −20 % |
| Celý běh včetně otevření a kontrol | 1 692,7 | 1 390,0 | −18 % | 323,9 | 274,4 | −15 % |
| Špička paměti (MiB) | 2 950 | 2 958 | 0 % | 2 056 | 2 048 | 0 % |

Příspěvek jednotlivých změn na S1 W7–W10 (52 příkazů, stejné identity), sloty:
náhodná čísla 80,1 → 69,5 s (−13 %), úklid navíc 71,3 → 59,5 s (−17 %).

**Omezení měření.** Od každé varianty jeden běh. Obě strany páru běžely souběžně
a vedle nich se střídaly další úlohy (testy, krátká měření). Posledních asi šest
minut pomalejší strany S1 běželo bez rychlejší strany, zato vedle páru S3.
CPU čas ukazuje stejný rozdíl (−19 % a −20 %). S1 je
změřená na `90c6d63ce` s úpravou pro slučování, tedy před opravami z review, S3 už
s nimi (`398c93ef`). Měření na prázdném stroji chybí.

## Zkoušel jsem a zahodil

- Komprese odehraného slotu na druhém vlákně, ještě než přijde Save. Bajty i
  identity stejné, ale čtyři běhy ABBA daly dohromady 269,5 → 267,5 s, tedy méně
  než 1 %. Za další vlákno to nestojí.
- Souběžná komprese uvnitř Save. Bez přínosu, Save zapisuje jeden velký text.

## Testy

- `test_gen2_match_rng.py`: seedy, hodnoty, meze `randint`, chybové stavy, `verify`
  a shodné celé zápasy proti referenci. V CI běží na Linuxu, ARM a Windows.
- `test_gen2_hybrid_handoff.py`: Draft, obnova rozpracovaného Draftu, Save,
  poškozená data a úplný Replay s oběma přepínači.
- Nezávislé review našlo pět věcí a všechny jsou opravené. Nejdůležitější: přetečení
  `randint` na Windows a Replay, který původně nebyl na C++ nezávislý.

## Co ověřené není

- Rychlost na Windows (správnost ano).
- Úplný Replay celé FAX sezóny vytvořené s těmito přepínači. Prošel jen malý.
- Souhra s paralelním výpočtem zápasů z #2375.

## Můj komentář

- Doporučuji oba přepínače zapnout spolu s #2379 až po Replay celé sezóny. Úklid
  paměti je nejjednodušší a na délce kariéry nezávislý zisk.
- Zbylé náklady jsou rozdrobené. Největší samostatná rezerva je dál výpočet zápasů,
  tedy #2375, nebo přepis smyčky výměn do C++. Přepis je velký a rizikový,
  protože musí zachovat každou hodnotu na všech platformách.
- Asi 12 % času berou opakované důkazy otisků turnajů. Část by šla odstranit jen
  změnou modelu důvěry, a tu bez Radimova souhlasu nenavrhuji.
- Vstup do Finals trvá 70 s v jediném příkazu. Hráč si toho všimne víc než
  rozprostřených úspor, takže by to byl můj další cíl.
