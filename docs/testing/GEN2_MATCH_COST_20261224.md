# Generation II – levnější výpočet zápasu a zmrazení slotu

**Draft / HOLD, 24. prosince 2026.** O sloučení rozhoduje Radim. Základ je přímo
`buuk` po začlenění #2412 (`e1bed543f`). Žádný nový přepínač, žádná změna
formátu ani modelu důvěry. Bez databází a jmen hráčů.

## Co se mění

| Část | Dosud | Nově | Kdy platí |
|---|---|---|---|
| Náhodná čísla zápasu | Každé jednotlivé číslo založilo vlastní generátor, který hned přepočítal celý svůj stav (624 slov). | Generátor počítá slova, až když jsou potřeba. Čísla, která výměna čerpá vždy společně, se osévají najednou (`first_randoms`). Semena a hodnoty jsou stejné. | `SQUASH_GEN2_NATIVE_MATCH_RNG` |
| Kontroly výměny a herního plánu | Generátorové výrazy v Pythonu | Obyčejné smyčky se stejnými kontrolami, pořadím i texty chyb | vždy |
| Kanonický text zápasu | Stejný herní plán nebo stav únavy, na který odkazuje víc událostí, se vypsal pokaždé znovu. | Podruhé se zkopíruje z textu, který už v tomtéž převodu vznikl. Jakékoli zavolání Pythonu všechno zapomene. | přeložené C++ |
| Hráči zmrazení pro slot | Každý slot znovu přísně načetl všech 1 040 záznamů. | Načtou se jen záznamy, jejichž text se od minulého slotu změnil. Celý slot se dál ověřuje pokaždé. | `SQUASH_GEN2_DRAW_PLAN_REUSE` |
| Kontrola slotu před journalem | Dva otisky SHA-256 téhož textu | Porovnání celých textů | vždy |

## Záruky

- RNG kontrakt se nemění. `DeterministicRng` zůstává referencí, režim `verify`
  porovnává i dávky.
- Zapamatovaný záznam hráče se použije jen při shodném kanonickém textu a jeho
  vlastní text se před použitím znovu přečte. Po složení se porovnají texty
  všech záznamů výsledku se zdrojem. Neplatný slot vrátí stejnou chybu jako dosud.
  `SQUASH_GEN2_DRAW_PLAN_REUSE=verify` porovná výsledek s úplným načtením.
- **Replay** zapamatované záznamy nepoužívá.
- Porovnání celých textů je aspoň tak přísné jako porovnání jejich otisků.
- Bez přeloženého modulu běží původní cesta v Pythonu.

## Párové měření

Stejný stroj (4 vCPU, 16 GB RAM, CPython 3.12.3), kopie téže databáze, FAX s
1 040 hráči, přihlášky v2, navržený výkonnostní profil na obou stranách. A je
`buuk`, B tato větev. Všechny příkazy, revize a kořeny jsou shodné.

Celá S1 (61 týdnů, od uložené S0), konečný kód této větve, každá strana jednou po sobě:

| | A: `buuk` | B: tato větev | Rozdíl |
|---|---:|---:|---:|
| Celý běh | 511,2 s | 486,0 s | **−4,9 %** |
| Součet příkazů | 438,3 s | 412,7 s | −5,8 % |
| z toho zápasové sloty | 272,4 s | 247,7 s | −9,1 % |
| Čas procesoru všech procesů | 862,7 s | 814,1 s | −5,6 % |
| Špička paměti hlavního procesu | 2 914 MiB | 2 812 MiB | −102 MiB |

Přechody týdnů, přihlášky a losy se prakticky nezměnily. Vstup do Finals byl v B
o 1 s pomalejší (8,6 → 9,7 s). Změna se ho netýká, ale opakováním jsem to neověřil.

Části sezóny v pořadí A B B A, součet příkazů v sekundách (před opravami po kontrole):

| | A | B | B | A | Rozdíl průměrů |
|---|---:|---:|---:|---:|---:|
| S1, týdny 30–34 | 44,20 | 41,10 | 40,13 | 43,79 | −7,7 % |
| z toho zápasové sloty | 27,23 | 24,56 | 23,78 | 26,93 | −10,7 % |
| S3, týdny 1–4 | 30,20 | 27,52 | 26,46 | 28,31 | −7,7 % |
| z toho zápasové sloty | 14,77 | 12,98 | 12,44 | 14,18 | −12,2 % |

Samotný výpočet zápasu v jednom procesu, 60 zápasů, shodný otisk výsledků:
63,2 / 62,8 ms (A) proti 55,8 / 55,2 ms (B) na zápas, tedy **−12 %**.

Čísla částí a celé sezóny se nesčítají.

## Neúspěšné pokusy

- **Příprava dalšího slotu hned po Save** (vlastní přepínač `SQUASH_GEN2_SLOT_AHEAD`):
  celkem jen asi 1 % (71,9 → 71,3 s), protože vstupy dalšího slotu se smějí
  zmrazit až po Save. Odstraněno, je jen v historii větve.
- **Vynechání počítání referencí u tříd, které nevolají Python:** bez měřitelného
  přínosu a s křehčím předpokladem. Odstraněno.
- **Otisky v dalším vlákně:** nepostaveno. Vlákno by se s převodem v C++ střídalo
  o zámek interpretu.

## Nezávislá kontrola

Druhý Claude, který kód nepsal, potvrdil shodu náhodných čísel, kontrol a textů.
Jeho nálezy jsou opravené: po uvolnění velké tabulky známých objektů mohl zůstat
starý text, pokud by funkce v Pythonu během převodu změnila zmrazený objekt (v
enginu taková není), chyba neplatného slotu měla jiné číslo hráče a nové testy
nebyly správně zapojené do CI.

## Co je dobré vědět

- Měřicí nástroj volá přehled slotu mimo rozsah příkazu. V dílčích měřeních tak
  přibývá asi 15 % práce, kterou Admin nemá, protože ji dělá uvnitř příkazu.
  Tabulky výše proto uvádějí součet příkazů i celek zvlášť.
- Neměřeno: Windows, ARM, S3 v celé délce.

## Názor

Profil je teď plochý. Asi polovina práce procesoru je samotný výpočet zápasů v
Pythonu, zbytek se dělí mezi převody, otisky, přihlášky a přechody, každý v
jednotkách procent. Další drobné úpravy by přidávaly riziko za procenta. Větší
krok jsou jen dvě rozhodnutí, která čekají na Radima: výpočet zápasu v C++ a
nový formát zápasové historie, který by neopakoval hráče v každém slotu.
