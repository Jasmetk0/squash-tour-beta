# Generation II · Společný kandidát RNG a paměti

**Draft / HOLD · 26. prosince 2026**. Základ GitHub `buuk` po #2421
(`c0adda32e`). Rozhodnutí o sloučení má Radim. Interní technická evidence.
Bez změny pravidel, selekce zápasů, výchozího RNG nebo formátu úložiště.

## Co se porovnává

| Označení | Zdroj |
|---|---|
| B | `c0adda32e` |
| R | #2462 `a007b4c03`, v3 pouze na výslovnou volbu |
| M | #2468 `49cf76d1a` s opravou klasifikace a průchodu `22ca12ef7`, pro turnaj W61 a závěrečnou W05 i s rozdělením smyček `529747b21` |
| J0 | `f5261d8b3`, R + změny M po `22ca12ef7` |
| J1 | J0 s dřívějším uvolněním map a opětovným použitím rozbalených bajtů před posledním rozdělením smyček |
| J | `5986dfe2e`, obě optimalizace a samostatné průchody n-ticí, seznamem a slovníkem |

Na [#2468](https://github.com/Jasmetk0/squash-tour-beta/pull/2468)
selhal Fast CI Final kvůli jediné nezařazené cestě
`docs/testing/results/gen2_history_cost_20261226.json`. Stejně jako dřívější
podklady měření je výslovně v backendu. Test hlídá i odmítnutí sousedních
neznámých cest. Běh 52007998723 už hlásil úplný a klasifikovaný seznam
a aktivní backend. CodeScene na `22ca12ef7` označil místo původního `visit`
nový `visit_container`. J obsahuje i následné rozdělení cyklů. Politika
kontrol, prahy, požadavky na úplnost a spouštěče zůstávají stejné.

## Měření

Windows x64, i7-9750H, 16 GiB, CPython 3.12.10, Pydantic 2.12.5,
Zig 0.13, C++17, `-O3 -DNDEBUG -fno-fast-math -ffp-contract=off`.
Samostatné interprety s `PYTHONHASHSEED=0`, profil fast, nativní kanonický
zápis, jeden slot worker, match workers a archive readers 0, max readers 1.
V každém páru kopie stejné uzavřené SQLite s příslušnými metadaty.
Cold znamená otevření v novém procesu bez vyprázdnění systémové cache.
Sekundy z `perf_counter` a `process_time`. MiB z PeakWorkingSetSize,
GetProcessIoCounters (přenosy procesu, včetně režie) a délky DB po zavření.
Bez paměti potomků. Otevření a Save v tabulkách FAX jsou součty časovačů L5.
Celkový čas zahrnuje i kontrolní otisk odpovědí a závěrečný souhrn, bez
importů a kopírování vstupu. Výsledky nelze přepočítat na čas celé sezóny.

`tools.bench_fax_v03_full_season.run_benchmark`, 1 040 hráčů, seed 2030001,
rok 2030, W61, offset 37. Historická DB má čtyři plánované sezóny, 304
edic a chybějící weekly_rng (původní v1). Odlišné RNG se neporovnávají.
Pro každý příkaz se zaznamená [id revize, akce, kořen, canonical_hash(výsledek)].
Otisk stopy je SHA-256 UTF-8 JSON tohoto seznamu bez mezer. Porovnání zahrnuje
také sporting_counts, saved_state_digest, integritu a všechny řádky v l5_meta,
l5_blobs včetně komprimovaných dat, l5_revisions, l5_branches, l5_drafts
a l5_index. Počty logů jsou z uložených událostí po samostatném ověření
SHA-256 checkpointu a události slotu. Kontrola vyžaduje unikátní ID v úseku
a neprázdný rally, timeline i stamina log každého přijatého zápasu.

## Historické FAX

### S1 W05

Vstup `72d44cfb6954355c9b37e91ae859bc992064f2bd82fde270789741cf58779526`.
Od rev-000104 do ordinal 66, 11 příkazů, 182 zápasů, 9 726 rally
a po 19 270 položkách času a výdrže.
Pořadí odpovídá běhům v tabulce, po dokončení souběžných testů.
Kompakce je součet času uvnitř CompactHistory.share.

| Zdroj | Wall | CPU | RSS | Čtení | Zápis | DB | Open | Save | Sloty | Kompakce |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B | 30,33 | 32,59 | 810,39 | 34,84 | 40,27 | 145,13 | 2,79 | 1,18 | 21,27 | 1,92 |
| M | 27,89 | 29,97 | 702,63 | 34,84 | 40,27 | 145,13 | 2,70 | 1,12 | 19,05 | 0,92 |
| R | 28,28 | 30,31 | 810,97 | 35,09 | 40,27 | 145,13 | 2,59 | 1,11 | 19,77 | 1,74 |
| J0 | 27,43 | 29,14 | 708,36 | 34,81 | 41,43 | 145,13 | 2,75 | 1,08 | 18,40 | 0,92 |
| J | 27,25 | 29,17 | 705,43 | 35,09 | 40,27 | 145,13 | 2,64 | 1,10 | 18,46 | 0,80 |
| J | 26,98 | 28,98 | 702,84 | 35,09 | 40,27 | 145,13 | 2,56 | 1,06 | 18,65 | 0,79 |
| J0 | 26,56 | 28,45 | 702,91 | 35,09 | 40,27 | 145,13 | 2,54 | 1,10 | 18,24 | 0,88 |

Všechny řádky šesti tabulek včetně 116 revizí a 1711 blobů jsou shodné.
Stopa `f4fe1713f93a4c37fa1c6a8807b1c84ae449225b1d31c6815f19fa7f1dedbd31`.
Kořen rev-000115 `df26f1cef26c4bb58d6d8ce9b5dde8187bf5dad4e8e4870e826ab7ea7a0dc4d6`.
Vůči jedinému B činí rozdíl průměru J asi −106 MiB a −10,6 % wall.
Samostatný příspěvek dvou úprav v J ukazuje poslední čtveřice.
Kompakce 0,901 → 0,791 s (−12,1 %), celý běh 27,00 → 27,11 s.
V tomto úseku se tedy zrychlila dílčí operace. Čas celku se proti J0
nezlepšil. Velikost DB se nezměnila.

### S1 W08–W10

Vstup `4e6fca005b99459aa70c37d8a2ad734c4af08aec0ff01d781a8789857799631d`.
Do ordinal 71, 42 příkazů, 502 zápasů, 27 177 rally, 53 852 časových
záznamů a stejný počet změn výdrže. Všechny varianty se shodují včetně
stopy `de735460e2709db17a22630cb1912c56aec405594ac488a33470e64b7d516c47`
a rev-000172 `39d43ebd572865c71744519625b220d74722963a57f0d693e69b93c01f48c9be`.

| Zdroj | Wall | CPU | RSS | Čtení | Zápis | DB | Open | Save | Sloty |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B | 94,15 | 100,58 | 1318,3 | 127,50 | 118,80 | 220,04 | 2,85 | 3,79 | 65,24 |
| R | 94,09 | 100,59 | 1319,1 | 127,71 | 118,99 | 220,04 | 3,04 | 3,86 | 63,97 |
| M | 87,05 | 94,06 | 1274,2 | 127,73 | 117,91 | 220,04 | 2,99 | 3,79 | 58,35 |
| J0 | 91,36 | 98,45 | 1274,6 | 128,00 | 117,81 | 220,04 | 3,07 | 3,91 | 60,99 |
| J1 | 105,26 | 113,19 | 1274,1 | 128,00 | 117,81 | 220,04 | 3,26 | 4,39 | 70,61 |

Úspora kolem 44 MiB přetrvala. Pozdější J1 za souběhu testů byl pomalejší.
Otevření W12 s 1 222 zápasy na J1 zabralo se souhrnem 44,16 s, CPU 46,75 s,
1290,2 MiB, čtení 96,84 MiB, zápis 0, DB 236,38 MiB. Špička odpovídá
[dřívějšímu páru 1464 → 1291 MiB](GEN2_HISTORY_COST_20261226.md).
Časové zrychlení z dřívějšího páru zde nelze potvrdit.

## Opt-in FAX v3

Jediná plánovaná sezóna s otevřením další podle
[postupu #2462](GEN2_RNG_V3_REVIEW_2462.md#private-reference-acceptance),
76 edic, `sport-rng.v3` a `sport-math.v3.candidate.1`, bez dalších kohort.
Z rev-000104 do S1 W08 (ordinal 68), 26 příkazů, 309 nových zápasů,
16 401 rally a po 32 493 položkách času a výdrže. Shoda všech šesti
tabulek a stopy `b1d640b7c4dc0f6a734e1fa114fd004d8391a0560ffc62bfe0c3b424ffdf038b`.

| Zdroj | Wall | CPU | RSS | Čtení | Zápis | DB | Open | Save |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| R | 58,51 | 62,62 | 947,3 | 79,16 | 77,24 | 160,30 | 3,04 | 2,14 |
| J1 | 57,84 | 62,28 | 885,0 | 79,16 | 77,26 | 160,30 | 2,68 | 2,36 |

Na tomto páru klesla špička o 62,3 MiB. Save trval déle.
Samostatný `tools.rng_v3.accept_fax.accept(prefix=True, rollover=True)`
ověřil 585 zápasů, devět potvrzených edic, 130 kroků od kořene bez kotvy,
integritu SQLite a nezměněný rev-000130
`591f381eb0cb92a0a93b9a890ae350779520bbba10a30c39a57d295092ba8e33`.
Wall 261,45 s, CPU 261,36 s, špička 881 MiB, čtení 315 756 312 B, bez zápisu.

Další běh na J do S1 W13 a znovu po restartu do **S1 W18** (ordinal 78)
dosáhl rev-000258 `8b8fda89aa27b10d15e3ad7d1623c5cf6910b54009de74d4621c7d80e186c5bf`.
31 rozlosovaných a 29 potvrzených edic. Po úsecích 276 + 309 + 729 + 543
zápasů, celkem **1 857 zápasů, 98 911 rally a po 195 965 položkách času
a výdrže**. SQLite integrity_check prošel. Poslední úsek 150,46 s, CPU
161,47 s, otevření 42,18 s, Save 4,78 s, DB 315,52 MiB, špička 2230 MiB.

Na začátku bylo dostupných zhruba 4 GiB RAM a přes 240 GiB disku.
Lokální hlídač ukončuje kopii nad 2650 MiB RSS nebo pod 1050 MiB volné
paměti. Při W18 zbývalo v tomto rozpočtu jen asi 420 MiB. Dřívější
[celá sezóna](GEN2_FAX_FULL_SEASON_BASELINE_20261220.md) dosáhla již
v rodiči 9617 MiB. Proto zde končíme s prefixem. Na větším stroji zbývá
otevřít W61, restartovat, odehrát a ověřit Finals (8 hráčů, 12 + 3 zápasy,
vítěz), S2 W1, obě pořadí, izolovaný Restore a úplný Replay.
Syntetická zkouška přechodu W52 tento krok nenahrazuje.

## Save, Fork, Restore a Replay podle kontraktu

V každém řádku průměr dvou nových procesů na stejné W61 od rozlosování,
v pořadí B2 M2 R2 J2 J3 R3 a obráceně. V2 z `tests/fixtures/gen2_legacy_rng`
přes `tests.support.gen2_legacy_rng.play`, v3 z jedné společné kopie
`test_gen2_sport_rng_v3._create` s kohortou, `_draw` a `_finish`.
Tři skutečné zápasy, tři Save, Fork do cup-child, Restore na rozlosování
a root Replay rodiče i potomka, po deseti krocích bez kotvy. Kontrola všech
řádků šesti tabulek, očekávaných historických výsledků v2, obou kořenů
a SQLite integrity_check. V rámci každého kontraktu úplná shoda.

| Zdroj | Cold | Hra | z toho Save | Fork | Restore | Replay | CPU | RSS | Čtení | Zápis | DB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B2 | 0,659 | 2,228 | 0,050 | 0,003 | 0,201 | 2,829 | 5,961 | 255,3 | 2,555 | 0,723 | 0,750 |
| R2 | 0,798 | 2,321 | 0,048 | 0,002 | 0,225 | 2,877 | 6,227 | 257,7 | 2,803 | 0,723 | 0,750 |
| M2 | 0,634 | 2,145 | 0,050 | 0,002 | 0,238 | 2,586 | 5,602 | 257,1 | 2,556 | 0,723 | 0,750 |
| J2 | 0,716 | 2,231 | 0,050 | 0,002 | 0,195 | 2,623 | 5,773 | 257,4 | 2,804 | 0,723 | 0,750 |
| R3 | 0,899 | 1,647 | 0,047 | 0,002 | 0,376 | 2,888 | 5,789 | 239,4 | 2,980 | 0,570 | 0,625 |
| J3 | 0,793 | 1,352 | 0,042 | 0,002 | 0,285 | 2,637 | 5,023 | 238,7 | 2,973 | 0,589 | 0,625 |

CPU a přenosy sčítají měřené úseky bez dvojího započítání Save.
Mimo ně probíhá otevření potomka, zavření a kontrolní dotazy. Souběžné
testy, malý vzorek a krátké časy neumožňují závěr o zrychlení.
Otisky sportovních výsledků jsou
`ce73ffb5322521d35c81d82db1b2b71318751ac764ab363872289aa2f70ef4b7` (v2)
a `aacbed46a8cb92d1844630c1f1028d6cb0c6da8a7c6317d0cf306baf00be68ad` (v3).

## Profil a rozhodnutí o implementaci

cProfile nad `_exec_and_save` J0, S1 W05. Z 38,05 s příkazů bylo 30,86 s
v sedmi slotech. Zhruba 26,5 milionu volání a 941 247 111 B serializace.
Nativní encode_model 145 884×, vlastní čas 3,815 s. validate_python
794 759×, 2,664 s. SHA 87 696×, 1,815 s. hidden_control 9 726× včetně
potomků 6,54 s, create_with_validated_hash 48 266× 4,185 s. Nezávislé
ověření slotu 1,36 s, compact_values 8× 0,978 s, gc.collect 0,702 s.
Časy se překrývají. Přechody mezi Pythonem a C++ a opětovná materializace
zůstávají nákladem. Bez měřeného přínosu pro ně neměníme reprezentaci.

- **Kratší životnost slovníků.** Uložený GlobalSlot rev-000106
  (80 zápasů, 65 507 862 B). Validace celého modelu a dvakrát kanonický
  zápis před kompakcí i po ní, vždy shoda s původními bajty. Kompakce
  0,475 / 0,462 / 0,531 / 0,501 s oproti 0,434 / 0,446 / 0,461 / 0,486 s,
  průměr 0,492 → 0,457 s. Po úspěšné výměně drží průchod právě novou
  mapu se stejnými hodnotami. Před publikací záznamu uvolní svůj odkaz
  na starou. Vnější aliasy si drží vlastní odkazy. Kořen a zaměněné hodnoty
  zůstávají chráněny. Samostatnou úsporu RSS tímto pokusem nedokládáme.
- **Opakované rozbalení adresářů.** Syntetická W52, season_index 3,
  W11 → W40, ordinal 166 → 195, 29 přechodů se Save bez zápasů.
  V sondě 16 932 opakování ze 17 320 čtení segmentů. Dvě střídavá
  porovnání staré a nové cesty na stejném řádku během reálných příkazů
  ověřila každý výstup. 25 028 zásahů z 26 964 volání v měřené části.
  Čas rozbalení a kontroly 0,368 → 0,177 a 0,329 → 0,159 s.
  V prvních čtyřech párech celé úlohy 4,401 → 4,567, 4,917 → 4,259,
  5,051 → 4,723 a 4,768 → 5,013 s. Celkový efekt kolísá.
- **Vyřazeno.** Přímé porovnání ASCII v C++ ve druhém ověření slotu
  bez nové PyBytes zabralo v sondě 2,855 proti 2,668 s. W05 v pořadí
  základ, pokus, pokus, základ 28,11 / 28,99 / 29,85 / 28,63 s.
  Plochá tabulka ModelRecord měla průměr 0,601 proti 0,594 s za čtyři
  kompakce bez přínosu RSS. Ani jeden pokus není součástí kandidáta.

Závěrečné opakování W52 v pořadí J0, J, J, J0. Vstup
`ab59b59a7bcfeb704efab1f82cdbc2804d82393ce11e7fda9756c22b68ec40ed`.
Shodná stopa a všechny řádky včetně 309 revizí. Kořen
`83c3fef55682c7e45329ad576ea266dbd6e0959025e114f7423f5da2da699e4d`.

| Zdroj | Wall | CPU | RSS | Čtení | Zápis | DB | Open | Save |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| J0 | 4,04 | 4,17 | 234,09 | 19,15 | 12,53 | 36,30 | 1,71 | 0,51 |
| J | 3,88 | 4,06 | 234,52 | 19,15 | 12,53 | 36,30 | 1,69 | 0,50 |
| J | 3,97 | 4,11 | 232,91 | 19,15 | 12,53 | 36,30 | 1,73 | 0,51 |
| J0 | 4,09 | 4,03 | 231,48 | 19,15 | 12,53 | 36,30 | 1,74 | 0,51 |

## Kontrola konfliktů a odolnosti

- Ruční souběh změn v `CURRENT_STATE.md` a seznamu cest CI zachovává
  obě sady podkladů. V kanonickém zapisovači je vynechání záznamu pro
  nesdílený model oddělené od registrace v3. Starý otisk obnovy výdrže
  v1 nadále vynechává player_workloads. Aritmetika v3 se řídí historickou
  konfigurací. Nevyměňují se referenční soubory původních kariér.
- L5 stále nejprve ověřuje bajty, teprve poté načítá známé modely přímo
  z UTF-8. Zachovává textovou zálohu a nezávislé překódování. Sdílení
  názvů polí zůstává v příslušném vlákně. Práce se slotem nemění výběr
  RNG, vstup souběžných zápasů ani chování při výpadku pracovníka.
- Adresáře jsou lokální pro každé spojení. Maximálně 1024 položek,
  po 1024 B komprimovaných a 2048 B rozbalených dat, tedy nejvýše
  3 MiB obsahu plus objekty. Plná tabulka se vyprázdní. Klíčem jsou
  přesné komprimované bajty z právě přečteného řádku. Značka segmentu
  rozhoduje pouze o uložení. SHA-256, důkaz zabaleného obsahu, čítače,
  parsování, vlastnictví, návaznost a hranice se ověřují jako dosud.
  Žádná sdílená instance modelu, rozpracovaný zápis nebo dřívější
  rozhodnutí o platnosti. Po uzavření spojení se obsah zahodí.
- Samostatná kontrola zahrnula změnu přes druhé spojení, cizí digest
  se stejnými bajty, připojený odpad, smazání, vypuzení, změnu dříve
  vráceného objektu, dva modely se stejným slovníkem a kontrolu životnosti
  při další návštěvě. Dále poškozený draft a head, obousměrné předání
  Python/C++, výpadek pracovníka, přehrání bez kompilovaného generátoru
  a načtení starých kariér. Testy ABI s náhradami jsou kontraktové.

## Lokální ověření

- J, kontrola sestavení a 462 průchodů pytest (590 varování). Kompakce,
  kontrola obsahu, kanonický zápis, match workers, souběžní čtenáři,
  uchování slotů, streaming decode, archiv, ověřené hlavy, history audit,
  obousměrné předávání a skutečné ukládání do SQLite. Větší skupina #2468 na
  `22ca12ef7` měla 366 průchodů včetně dalších chybových scénářů.
  Samostatně 106 průchodů na `529747b21`.
- Společný zdroj před posledním rozdělením průchodu, 156 průchodů
  (312 varování), včetně testů obou historických kontraktů, v3,
  aritmetiky, kohort, workers, vlastníka při otevření, syntetických
  Finals, restartu a S2 W1. Nastaveny TEST_RNG_V3_INTEGRATION,
  TEST_RNG_V3_NATIVE, TEST_RNG_V3_COHORT, TEST_RNG_V3_LOADER
  a TEST_V3_MATH_FAST na 1. Na J znovu sestaven izolovaný O2 loader,
  11 průchodů `tests/core/test_rng_v3_loader.py`. Clang hlásil porovnání
  různých znamének v `canonical_models.hpp:213`.
- Počty testů se překrývají. Pro lokální klasifikaci použit Git Bash
  a Python 3.12. Ruff F, E9, B023 na třech souborech Pythonu změněných
  oproti J0 a `git diff --check`. Kontroly na GitHubu posuzovat podle
  konkrétního commitu. Bez celé sady pro vydání.

## Hranice

Zachovat `logical-week.v2` pro nové výchozí kariéry a původní význam
chybějícího kontraktu. V3 zůstává explicitní. Při nesouladu zastavit
dotčenou operaci, ponechat originál a v kopii přehrát historii od kořene
s Pythonem pod stejným kontraktem. Optimalizace nevyžadují migraci DB.
Při návratu změn zachovat čtečky v3 pro již založené kariéry.
Publikace prodloužených hodin v L5 zůstává otevřená dle #2462.
Bez samostatného #2465, ATP, #2469 a #2470. Bez nových závislostí,
cizích dat nebo změny oprávnění k distribuci. Žádné schválení vydání.
