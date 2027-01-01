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
a jednou píše jeho kanonický text. Ta čtení jsou pojistka z CP-035 (změna zápasu v paměti se musí poznat). Nechávám je,
jen se přesouvají do chvíle, kdy hráč čte náhled.

## Co se mění

1. Jediný zápas kola dostane pomocník hned po náhledu, ale jen s volbou. Bez ní se rozdělování práce nemění.
2. Když je kolo spočítané (CP-054), připraví Admin ve vlastním kroku i výsledky turnajů, které to kolo uzavře
   (`LiveEvidence.prepare`). Kliknutí, které přijde dřív, má přednost a přípravu zruší.
3. Stránka po potvrzení je převezme za stejných podmínek jako výsledky z předchozí stránky: stejná autorita, stejný
   turnaj a stejná kola. Jinak počítá jako dnes. Co nikdo nepotvrdil, další stránka zahodí a historii se to nepředá.

Nic z toho se neukládá, jde jen o zobrazení a o místo, kde se zápas odehraje.

## Měření

MERENI
KONTROLA
## Neověřeno

Windows, 8 GiB, skutečný prohlížeč. Délka pauz hráče je předpoklad.
