# CP-054: kolo spočítané během čtení náhledu

1. 1. 2027, Linux, 4 jádra, `SQUASH_GEN2_PROFILE=fast`, skutečná kariéra FAX uprostřed 2. sezony. Součást volby
`SQUASH_GEN2_PREVIEW_AHEAD=1` (CP-052, CP-053), která zůstává vypnutá.

## Proč

Potvrzení kola bylo největší zbývající čekání, 9 z 23 s krátké hry, i když pomocníci většinu zápasů odehrají předem.
Profil sedmi potvrzení: 80 % je výpočet kola (převzetí zápasů 40 %, kontroly, otisk checkpointu, postup pavoukem,
ceny), který nic nezapisuje. Jen zbylých 20 % je deník, přijetí a otisky.

## Co se mění

1. Po náhledu Admin každých 20 ms bez čekání přebírá od pomocníků odehrané zápasy a předává jim další. Dřív hráli
   nejvýš osm na proces, teď celé kolo. Totéž dělá po náhledu připraveném během čtení stránky.
2. Když jsou zápasy všechny, dokončí výpočet kola (`L5Runtime.apply_ahead`) pro uchovaný náhled se stejným příkazem.
3. Potvrzení na něj naváže, jen když jde o přesně tentýž náhled, příkaz, polohu, stav a checkpoint. Jinak počítá jako
   dnes. Každý jiný požadavek, který přijde dřív, přípravu zruší.

Co potvrzení při navázání stále dělá samo: kontrolu příkazu, otisku náhledu a hlavy Saved, nové zakódování celého
kola a jeho porovnání s textem, který vstoupil do checkpointu, deník, validaci stavu a všechny otisky. Navíc:

- znovu přečte a ověří každý uložený text, který výpočet četl,
- ověří, že každé pole dosavadního i plánovaného stavu a checkpointu je tentýž objekt jako po výpočtu,
- porovná otisk výsledku a změněných turnajů. Nesoulad potvrzení odmítne dřív, než se cokoli zapíše do deníku.

Nic se nepřipravuje při Replay, bez pomocníků a u kola s jediným zápasem. Selhání přípravy je tiché, potvrzení výpočet
zopakuje a řekne důvod.

## Měření

34 akcí ve 3 týdnech, z toho 21 kol, pauza 1 s před náhledem a 0,7 s před potvrzením, pauzy v časech nejsou. Stejné
otisky po každé akci ve všech bězích.

| | CP-053 | CP-054 |
|---|---:|---:|
| první verze, ABBA, celá hra | 21,78 a 20,97 s | 16,16 a 16,09 s |
| první verze, potvrzení kola, průměr | 0,41 a 0,39 s | 0,15 a 0,15 s |
| první verze, nejpomalejší potvrzení kola | 1,58 a 1,55 s | 0,89 a 0,88 s |
| konečná verze, po jednom běhu, celá hra | 23,86 s | 17,75 s |
| konečná verze, potvrzení kola, průměr | 0,46 s | 0,17 s |

Stejná hra s vypnutou volbou `PREVIEW_AHEAD`, jeden běh ve stejné sérii jako konečná verze: 28,94 s. Stroj byl při
konečné sérii asi o desetinu pomalejší, srovnávat se dají jen běhy téže série.

Cena: dokončení výpočtu blokuje ostatní požadavky, u velkého kola asi 0,5 s. Kdo náhled zavře a hned otevře něco
jiného, na to počká. Kdo potvrdí dřív, čeká jen na zbytek práce, která by se dělala stejně. Spočítané kolo navíc drží
paměť jednoho kola, dokud hráč náhled nepotvrdí nebo neotevře jiný.

## Nezávislá kontrola

Obyčejné potvrzení a navázání porovnala na celém turnaji, na jednotlivém zápasu před zbytkem kola, po neúspěšném
zápisu a se dvěma okny prohlížeče. Odpovědi, otisky i všechny tabulky byly stejné a žádné odmítnutí se neztratilo.
Našla sedm slabin první verze (`a83bd1c49`), opravené v `9d07238b3`:

1. Některá pole plánovaného stavu nikdo nehlídal. Kdyby je v paměti něco změnilo, zapsala by se, nebo by se odmítla až
   po zápisu do deníku. Žádný kód, který by to dělal, nenašla.
2. Opuštěný výpočet držel kolo v paměti přes řetězec otisků checkpointu.
3. Spočítané kolo přežilo Save a potvrzení jiného příkazu.
4. Převzaté odpovědi pomocníků přežily Restore.
5. Zdraví pomocníci mohli být ukončeni, když hlavní proces dlouho zpracovával už převzaté zápasy.
6. Mrtvý pomocník mohl na Windows ukončit i ostatní (podle dokumentace CPythonu, na Windows nezkoušeno).
7. Testy nepoznaly vypnutí většiny pojistek. Teď osm záměrných zásahů do kódu testy shodí.

Zůstává: převzetí odpovědi čeká na její zbytek, když už začala přicházet. Zastavený pomocník by tak stránku zdržel,
stejně jako dnes při potvrzení. Načtení stránky během prohlížení náhledu přípravu zruší, kolo se pak spočítá jako dnes.

## Testy

Na složené sestavě s oběma volbami 26 běhů souborů, s `PREVIEW_AHEAD` i bez něj. Jediné selhání byla chyba čekání v
novém testu pomocníků na zatíženém stroji, opravená a zopakovaná čtyřikrát. Jen s `ahead` prošly tři hlavní soubory.
Plná sada testů na tomto stromu neběžela.

Sestava: `sh tools/gen2_phase2/compose_all.sh SLOZKA held ahead`, strom tehdy `540de411a`, jen `ahead` `319564917` (dnešní viz
CP-055). Bez voleb
se nemění (`8cb9dee03`).

## Neověřeno

Windows, 8 GiB, skutečný prohlížeč. Délka pauz hráče je předpoklad.
