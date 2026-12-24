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

## Kam teď jde čas

Vzorkovací profil S1, týdny 30–34, navržený profil přepínačů, kód před opravami
po kontrole. Podíly se překrývají (volající zahrnuje volané), proto se nesčítají.

**Pomocné procesy, výpočet zápasu:** samotná výměna (`_simulate_hidden_control_rally`)
29 %, zakládání modelů Pydantic 28 %, zakládání objektů s otiskem 19 %, stavba
výsledku na konci zápasu 14 %, stav únavy 9 %, herní plány 9 %, balení pro hlavní
proces 9 %. Žádné jednotlivé horké místo.

**Hlavní proces, čas příkazů:** náhled 48 %, provedení 46 %. Napříč tím převod
modelů na text 19 %, otisk celého turnaje 13 %, binární důkaz nezměněných zápasů
11 %, přihlášky 19 %, zmrazení slotu 10 %, přechod týdne 9 %, načítání zápasů od
pomocných procesů 6 %.

## Slepé uličky z celé práce na simulaci (#2379, #2395, #2403, #2408, #2417)

- Komprese slotů v dalším vlákně ještě před Save: pod 1 %.
- Příprava dalšího slotu po Save: asi 1 %, viz výše.
- Čtvrtý pomocný proces na čtyřech jádrech: stejně rychlé jako tři.
- Vektorové instrukce (SIMD) pro osévání generátorů: pomalejší než obyčejná
  celá čísla vedle sebe, proto je pro ně vektorizace výslovně vypnutá.
- Měření pod profilerem nebo vedle jiné úlohy: rozdíly pod 5 % se v něm ztratí.
  Rozhodovat jen podle párů A B B A na nečinném stroji.

## Co bych dělal dál

1. **Nejdřív začlenit a zapnout, co už je.** Profil #2414 po nočních testech.
   Zisk z přepínačů (na jiném stroji 1 157 → 536 s na sezónu) je mnohem větší než
   cokoli, co zbývá v drobných úpravách.
2. **Neopakovat důkaz zmrazeného zápasu uvnitř jednoho příkazu.** Zápas se během
   svého života převádí na text asi třikrát a kontroluje pětkrát až šestkrát.
   Hranice zisku je asi pětina až čtvrtina času hlavního procesu (odhad z profilu,
   ne měření). Mění to model důvěry, rozhoduje Radim.
3. **Přihlášky:** 19 % času příkazů, plochý profil. Vyplatí se až po bodech 1 a 2.
4. **Drobnosti bez rizika, každá asi do 1 %:** držet připravený text slotu jako
   bajty místo textu a zapamatovat `counter_fit` v herních plánech.

### Úvaha o výpočtu zápasu v C++ (nezačato, čeká na Radima)

- **Proč:** zápas trvá asi 55 ms procesoru a zápasy berou zhruba polovinu veškeré
  práce procesoru. Horní hranice zisku na počítači s jedním nebo dvěma volnými
  jádry je tedy asi polovina. Na čtyřech jádrech je menší, protože pomocné procesy
  už dnes běží vedle hlavního a brzdí hlavně ten.
- **Nestačí přepsat výměnu.** Ta je jen asi 29 % zápasu. Zbytek jsou modely, otisky
  a protokol událostí. C++ by muselo vyrábět rovnou celý výsledek včetně otisků
  událostí a kanonického textu, a Python by ho načetl až při potřebě.
- **Největší riziko je shoda na poslední bit:** pořadí operací s desetinnými čísly,
  přesný součet `sum()` v CPython 3.12, `round()` a zápis čísel. Překladač nesmí
  slučovat násobení a sčítání (FMA) a výsledek musí být stejný na Windows, Linuxu
  a ARM. Generátor náhodných čísel, otisky a zápis textu v C++ už shodné jsou.
- **Postup, který bych zvolil:** Python zůstane referencí a záložní cestou, přepínač
  s režimem `verify` počítá obojí. Po částech: nejdřív únava (samostatná, 9 %), pak
  výměna, nakonec protokol a text. Každá část se porovná na tisících skutečných
  zápasů a okrajových případech. Replay musí umět běžet čistě v Pythonu.
- **Rozsah:** domény zápasu mají asi 7 200 řádků Pythonu. Je to samostatná etapa a
  zdvojnásobí místa, která se musí měnit při každé změně sportovních pravidel. Proto
  bych ji začal, až budou pravidla výměny a kalibrace stabilní.
- Související krok je nový formát historie, který by neopakoval 1 040 hráčů v každém
  slotu. Pomohl by databázi, otevírání i zmrazení slotu. Taky čeká na Radima.

## Jak navázat

- Větev `claude/project-thread-3w3uki-sim2`, základ `buuk` `e1bed543f`. Po každé
  změně `.hpp` nebo `.cpp` spustit `python tools/build_gen2_canonical.py --replace`.
- Shoda se pozná podle kořenů všech revizí stejné kariéry na stejné verzi Pythonu,
  potom úplným Replayem kódem základu.
- Testy této změny: `tests/experiment_gen2/test_gen2_shared_texts.py`,
  `tests/experiment_gen2/test_gen2_match_rng.py`, `tests/api/test_gen2_slot_records.py`.

## Názor

Profil je teď plochý. Další drobné úpravy by přidávaly riziko za procenta. Větší
krok jsou jen rozhodnutí výše: důkazy uvnitř příkazu, zápas v C++ a nový formát
historie. Engine je dnes rychlejší, ale také složitější: cest se stejným výsledkem
je mnoho a drží je pohromadě jen porovnávací režimy a testy. Po ustálení profilu
bych proto staré cesty, které už nikdo nepoužívá, raději odstranil než přidával nové.
