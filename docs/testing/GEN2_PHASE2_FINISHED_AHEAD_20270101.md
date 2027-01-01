# CP-055: samostatné finále a stránka po uzavření turnajů předem

1. 1. 2027, Linux, 4 jádra, `SQUASH_GEN2_PROFILE=fast`, skutečná kariéra FAX uprostřed 2. sezony. Součást volby
`SQUASH_GEN2_PREVIEW_AHEAD=1` (CP-052 až CP-054), která zůstává vypnutá.

## Kde se po CP-054 ještě čeká

34 akcí, čekání 17,8 s. Běžná akce: stránka 0,07 až 0,1 s, uložení asi 0,09 s, znovu stránka 0,07 s. To je pod prahem,
který hráč vnímá, a profil je plochý. Znatelná zůstala tato místa:

| Místo | Čas | Příčina |
|---|---:|---|
| kolo s jediným zápasem (finále) | 0,47 s | pomocníci ho předem nehráli |
| stránka po kole, které uzavře turnaje | 0,3 až 0,7 s | otisk všech zápasů turnaje, body, výsledky |
| výpočet kola, které uzavře velké turnaje | 0,7 až 1,8 s | totéž při výpočtu, od CP-054 během čtení náhledu |
| přechod týdne a rozhodnutí o přihláškách | 0,3 s a stránka 0,25 s | zapisuje do databáze v paměti, předem nejde |

Uzavření dvou turnajů s 200 zápasy čte každý zápas celý třikrát při výpočtu a třikrát na stránce, asi 0,8 ms pokaždé,
a jednou píše jeho kanonický text. Ta čtení jsou pojistka z CP-035 (změna zápasu v paměti se musí poznat). Většina se
přesune do chvíle, kdy hráč čte náhled, jedno úplné čtení zůstává na stránce.

## Co se mění

1. Jediný zápas kola dostane pomocník hned po náhledu, ale jen s volbou. Kolo ho převezme, jen když už je dohraný a
   vyzvednutý. Na pomocníka se nečeká, jinak se zápas odehraje v hlavním procesu jako dnes.
2. Když je kolo spočítané (CP-054), připraví Admin ve vlastním kroku i výsledky turnajů, které to kolo uzavře
   (`LiveEvidence.prepare`). Kliknutí, které přijde dřív, má přednost a přípravu zruší.
3. Stránka po potvrzení je převezme za stejných podmínek jako výsledky z předchozí stránky (stejná autorita, turnaj a
   kola) a navíc znovu přečte celý turnaj a porovná ho s otiskem odehraného. Jinak počítá jako dnes a řekne tutéž chybu.
4. Co nikdo nepotvrdil, zahodí další náhled nebo stránka. Historii turnajů se to nepředá.

Nic z toho se neukládá, jde jen o zobrazení a o místo, kde se zápas odehraje.

## Měření

34 akcí ve 3 týdnech, z toho 21 kol, pauza 1 s před náhledem a 2 s před potvrzením, pauzy v časech nejsou. Stejné
otisky po každé akci ve všech bězích.

| | CP-054 | CP-055 |
|---|---:|---:|
| první verze, ABBA, celá hra | 15,22 a 14,84 s | 14,03 a 13,53 s |
| konečná verze, po jednom běhu, celá hra | 15,19 s | 14,02 s |
| konečná verze, potvrzení kola, průměr | 0,110 s | 0,092 s |
| konečná verze, stránka po potvrzení kola, průměr | 0,145 s | 0,106 s |

S pauzou 0,7 s před potvrzením se stránka po velkém uzavření předem nestihne, finále ano. Čísla z CP-054 mají kratší
pauzu, proto se s touto tabulkou nedají srovnávat.
## Nezávislá kontrola

Stejná hra s volbou a bez ní přes HTTP (45 akcí ve 2. sezoně a 15 akcí přes přechod sezony): každé pole každé stránky,
potvrzení, otisky i uložené kořeny stejné. Totéž po jiném seedu, Restore, neúspěšném zápisu a se dvěma okny. Nenašla
nepotvrzený výsledek na stránce ani špatné uložení. Našla čtyři slabiny první verze (`3959cad70`), všechny opravené:

1. Pomocník finále odehrál, ale kolo ho nepřevzalo a hlavní proces ho hrál znovu.
2. Změna zápasu v paměti se na první stránce po potvrzení nepoznala. Teď ji stránka odmítne jako bez volby.
3. Opuštěné spočítané kolo drželo paměť i během dalšího výpočtu.
4. Testy nepoznaly vypnutí několika pojistek ani chybějící zapojení do Adminu. Teď je hlídá i test přes HTTP.

Neověřila turnaje přes více týdnů, pořadí po úplné shodě ve skupině, Fork a změnu větve.

## Testy

Na složené sestavě s oběma volbami 28 běhů souborů, s `PREVIEW_AHEAD` i bez něj. Jeden test pomocníků selhal, protože
jeho náhrada neznala novou funkci, kód ji teď volá až při použití a soubor prošel znovu. Jen s `ahead` prošly testy této
volby. Plná sada testů na tomto stromu neběžela.

Sestava: `sh tools/gen2_phase2/compose_all.sh SLOZKA held ahead`, strom `9be92b816`, jen `ahead` `f6df5514f`. Bez voleb
se nemění (`8cb9dee03`).
## Neověřeno

Windows, 8 GiB, skutečný prohlížeč. Délka pauz hráče je předpoklad.
