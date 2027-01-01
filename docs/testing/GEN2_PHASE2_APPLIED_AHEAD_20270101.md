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
- porovná otisk výsledku, změněných turnajů a kurzoru. Změněný turnaj by jinak prošel, ověřil to záměrně poškozený test.

Nic se nepřipravuje při Replay, bez pomocníků a u kola s jediným zápasem. Selhání přípravy je tiché, potvrzení výpočet
zopakuje a řekne důvod.

## Měření

34 akcí ve 3 týdnech, z toho 21 kol, pauza 1 s před náhledem a 0,7 s před potvrzením, pauzy v časech nejsou. Pořadí
A B B A, stejné otisky po každé akci.

MERENI

Cena: dokončení výpočtu blokuje ostatní požadavky, u velkého kola asi 0,5 s. Kdo náhled zavře a hned otevře něco
jiného, na to počká. Kdo potvrdí dřív, čeká jen na zbytek práce, která by se dělala stejně. Spočítané kolo navíc drží
paměť jednoho kola, dokud hráč náhled nepotvrdí nebo neotevře jiný.

KONTROLA

## Neověřeno

Windows, 8 GiB, skutečný prohlížeč. Délka pauz hráče je předpoklad.
