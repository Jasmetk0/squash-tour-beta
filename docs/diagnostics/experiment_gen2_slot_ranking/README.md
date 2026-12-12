# [EXPERIMENT — DO NOT MERGE] Gen II‑L5 a opakovaná validace rankingu

**Na hustém slotu s 16 Edicemi se hypotéza potvrdila.** Čas CPU rodiče klesl z 26,622 na 14,820 s (−44,3 %). Čas včetně zápasů klesl z 45,085 na 33,064 s (−26,7 %). Peak RSS rodiče se snížil z 1 544,1 na 1 257,6 MiB (−18,6 %). Ve všech pokusech se shodují vstupní bajty a výsledné otisky. Samostatná kontrola 112 zápasů ve třech kolech nenašla rozdíl.

Největší úsporu přinesla validace GlobalSlot. I s kontrolním zápisem do JSON vyžadovala v průměru o 6,77 s CPU méně. Samotné sestavení mimo validaci a otisky naopak stálo o 0,59 s více. U Save se přesvědčivý rozdíl neukázal. Průměrný čas CPU pro Save byl 0,967 s na A a 0,965 s na B. Přenos do workerů se neměnil. Další rozdíly v nezměněných fázích jako zpracování výsledků mohou souviset i s paměťovou zátěží a uvolňováním objektů. Příčinu těchto vedlejších změn měření nerozlišuje.

## Osm měření jednoho slotu, 12. prosince 2026

| Pokus | CPU rodiče (s) | Uplynulo (s) | Z toho odeslání a čekání (s) | Save (s) | Peak RSS rodiče (KiB) |
|---|---:|---:|---:|---:|---:|
| [1A](1A.jsonl) | 26,3687 | 43,4098 | 17,6020 | 1,0392 | 1582012 |
| [2B](2B.jsonl) | 14,2434 | 30,9323 | 17,2122 | 0,8826 | 1286504 |
| [3B](3B.jsonl) | 14,6960 | 31,0051 | 16,8215 | 1,1089 | 1287584 |
| [4A](4A.jsonl) | 25,0937 | 43,3105 | 18,6034 | 1,2628 | 1578684 |
| [5B](5B.jsonl) | 14,9022 | 34,5628 | 20,2268 | 0,9674 | 1288568 |
| [6A](6A.jsonl) | 27,3829 | 46,5036 | 19,6753 | 0,9094 | 1582464 |
| [7A](7A.jsonl) | 27,6432 | 47,1147 | 20,0878 | 0,9150 | 1581356 |
| [8B](8B.jsonl) | 15,4396 | 35,7550 | 20,8823 | 0,9336 | 1288300 |
| Průměr A | 26,6221 | 45,0846 | 18,9921 | 1,0316 | 1581129 |
| Průměr B | 14,8203 | 33,0638 | 18,7857 | 0,9731 | 1287739 |

Každý pokus představuje samostatný proces s novým poolem a jediným příkazem `next-slot`. Měřím celý `_Driver.step` včetně Preview a Execute. Otevření obvykle vyžaduje ještě zhruba 9 až 10 s a je samostatným záznamem `open`. Kopie souboru, otevření, úvodní inspekce, Save a uzavření jsou mimo čas kroku. Save uvádím vedle něj. RSS je linuxové `ru_maxrss` rodiče od spuštění procesu do dokončení Save. Nezahrnuje paměť workerů.

Časy jsou aritmetické průměry čtyř pokusů na variantu v sekundách. Měřič používá `process_time_ns` pro proces rodiče včetně jeho vláken a `perf_counter_ns` pro uplynulý čas. Při vstupu do vnořené fáze zastaví účtování vnější fázi. Například otisky jsou oddělené od validace. `validate_slot` obsahuje i převod z JSON a v B sestavení klíče a kontrolu přesné serializace. Měření neodděluje jednotlivé operace uvnitř nativního parseru. Řádek odeslání a čekání zahrnuje start poolu, předání práce, výpočet v potomcích a převzetí textů. CPU na tomto řádku je pouze práce rodiče. V každém pokusu se použil stejný přenos 158 256 734 bajtů podle čítače poolu, bez restartu a bez náhradního výpočtu v rodiči.

| Fáze | CPU A | CPU B | Uplynulo A | Uplynulo B |
|---|---:|---:|---:|---:|
| Kontrola připraveného slotu mimo sestavení | 0,088 | 0,144 | 0,089 | 0,146 |
| Sestavení a příprava JSON ve freeze_slot | 0,732 | 1,317 | 0,735 | 1,323 |
| Validace GlobalSlot a kontrolní serializace | 9,022 | 2,254 | 9,039 | 2,256 |
| Validace Tour po provedení | 2,221 | 0,544 | 2,225 | 0,545 |
| Otisk rankingu včetně vyhledání již spočtené hodnoty | 1,587 | 0,070 | 1,589 | 0,073 |
| Otisky vazeb na turnaj včetně vloženého rankingu | 1,838 | 1,252 | 1,841 | 1,254 |
| Otisk checkpointu | 2,380 | 2,163 | 2,383 | 2,167 |
| Synchronizace oken a obsahu | 1,987 | 1,572 | 1,990 | 1,573 |
| Příprava poolu a zpracování výsledků mimo čekání | 4,249 | 3,545 | 4,256 | 3,551 |
| Odeslání práce a čekání na workery | 0,575 | 0,570 | 18,992 | 18,786 |
| Zbytek včetně správy paměti a žurnálu | 1,941 | 1,388 | 1,944 | 1,391 |
| **Celý krok** | 26,622 | 14,820 | 45,085 | 33,064 |

Všechny pokusy proběhly v pořadí ABBA, BAAB. I nejpomalejší B (35,76 s) dokončilo krok dříve než nejrychlejší A (43,31 s). Jde o popis těchto osmi měření. Do průměru jsou zahrnuta i pomalejší měření druhé řady. Žádné měření neselhalo.

## Co přesně běželo

- Kontrola A používá `ba230a36466322b129c923e74e129e430f99b7d5` (#2088).
- Varianta B používá `a52df7968d1e3500d3969e59e152930bc879ba69` s `G2_SLOT_RANKING=1`.
- Stejný [měřicí skript](../../../scripts/experiment_gen2_slot_snapshot.py) v obou případech má SHA-256 `a26c1844f7668da5440fe33c8ae23c16de56c55898fd6bddca4fd76b905cb944`. Kód enginu vybírá `PYTHONPATH`. Vstupní záznam každého procesu vypisuje skutečný commit podle cesty k importovanému modulu L5.
- Linux x86_64, AMD EPYC 9V45, kvóta 4 CPU a 16 GiB RAM. CPython 3.11.16, SQLite 3.53.1, pydantic 2.13.5, pydantic-core 2.46.5, SQLAlchemy 2.1.4. Shodná konfigurace jako u [K‑27](../EXPERIMENT_GEN2_K27_20261212.md), včetně čtyř procesů a přenosu JSON. Bez zásahu do #2046 a #2082.
- Výchozí databáze je uzavřená kopie `bench1040/2B.sqlite` z předchozího měření K‑27, `g2-drive-002610`, 1 601 802 240 bajtů, SHA-256 `eec1db7f7df510a4db6eed4ec0044141339b50d13dd8056ce63c333c3252f625`. Od W11 první sezony proběhlo 47 přechodů včetně Season Transition. V sezoně s indexem 1 v týdnu 6 doplnil původní ovladač 16 sad Submit, Approve, Draw a Save.
- Všechny pokusy o slot začaly kopií jediného souboru bez WAL, `g2-drive-002626`, 1 615 810 560 bajtů, SHA-256 `91d56ec6813b292da949c08152e0cc44b50d5ad981765309d66dff659d7cecb3`. Kořen `e743d9f6d1a43c73a6a9165c6e2dbf58d0591ec336ed52a0f7387963583eab74`. Příkaz `s1w6-slot-1` se seedem 231 řeší nejbližší slot číslo 4. Turnajová semena a vstupy jsou součástí ověřených bajtů. Populace je 1 040, ve čtvrtfinále je 128 hráčů, ranking má 391 klasifikovaných hráčů a 4 508 započtených výsledků.

[Opakování přípravy](prepare.jsonl) na A z téže uzavřené databáze 2B vedlo ke stejnému SHA-256. Shodu všech 1 615 810 560 bajtů potvrdilo i přímé porovnání souborů.

### Co se opakovalo v rodiči

Ve všech 16 Edicích byl při otevření samostatný objekt téhož rankingu. Celý JSON má 1 612 748 bajtů a SHA-256 `6c4fbbfb248ec65224cc6a99a6c95e26c7eaf41f97f682b6fae67a19b9c20994`. Rovnost všech bajtů se ověřovala i při každém sestavení a po přijetí změny Tour. Veřejný Preview, opakovaný náhled v Execute a ověření skutečných vstupů při Apply volají třikrát `freeze_slot`. Každé sestavení znovu serializuje a přísně načítá GlobalSlot se 16 vazbami. Po odehrání se změní `played_saved_head` u všech 16 Edic. Následuje dalších 16 načtení v `_validate_tour`.

| Rodič, Preview + Execute | A | B |
|---|---:|---:|
| Výskyty rankingu v JSON pro přísné zpracování slotu a Tour | 48 + 16 | 48 + 16 |
| Úplně vytvořené a validované modely rankingu | 64 | 2 |
| Kontroly řádků | 25 024 | 782 |
| Mělké kopie snapshotu / hluboké kopie snapshotu | 0 / 0 | 64 / 0 |
| Různé n-tice řádků v každém sestavení / po přijetí Tour | 16 / 16 | 1 / 1 |
| Skutečné výpočty otisku samotného rankingu | 64 | 3 |
| Výpočty otisku vazby na turnaj | 80 | 80 |
| Kontroly zdroje Edice / rozsahu vazby / sestavení pole | 64 / 64 / 64 | 64 / 64 / 64 |
| Výskyty v `model_dump_json` slotu / Edice včetně kontrolní serializace a odeslání | 64 / 16 | 112 / 32 |

[Profil A](profile-A.jsonl) a [profil B](profile-B.jsonl) používají cProfile a čítače na hranicích modelů. Pole `inclusive` udává počet volání, vlastní čas a čas včetně vnořených volání. Časy se překrývají. `copies` počítá výskyty podstromů v daném výstupu, u metod kopírování počítá volání. Nezjišťuje počet alokací ani interních kopií v Rustu. [První průzkum](discovery.log) a [pilot měřiče](pilot-A.jsonl) před implementací byly samostatné úspěšné běhy A. Pilot předchází doplnění režimu proof. Žádné diagnostické pokusy nevstupují do časového průměru.

### Jak funguje B a kde končí důkaz

[Přepínač v L5](../../../src/beta_engine/experiment_gen2/runtime_l5.py) otevírá [lokální paměť](../../../src/beta_engine/experiment_gen2/slot_ranking.py) pro jediný Preview nebo jediný Execute akcí `next-slot` a `next-match`. Uloží poslední validovaný kalendářní ranking podle celého JSON vytvořeného `to_json` z přijatého podstromu. Při jiném obsahu se znovu provede striktní validace i při shodném deklarovaném `input_fingerprint`. Každá vazba obdrží vlastní mělkou kopii modelu i vlastní slovník `run_calendar`. Řádky a vnořené neměnné modely zůstávají sdílené. Původní memoizace čistých otisků používá tři oddělené rozsahy pro náhled, aplikaci a přijetí Tour. Proto vzniknou tři výpočty otisku ze dvou validovaných modelů.

Celý vstup parseru se zachovává. **V B zůstává 64 parsování podstromu JSON** a 64 sestavení klíče přes `to_json`. Zmizelo 62 konstrukcí a validací hlubokého objektového stromu. Soukromá kopie schématu mění jedinou pozici pro ranking, ostatní validátory zůstávají. Výstup musí po serializaci přesně reprodukovat celý původní text. Pokud se liší, optimalizované schéma nevyhovuje nebo selže validace, rozhoduje původní dekodér. Historické čtení, otevření SQLite, Save, formáty dat, algoritmy otisků a kód workerů zůstávají původní. Žádný nový fyzický formát ani důkazní kontrakt.

Závislost na rozložení schématu Pydantic a dočasná výměna metod tříd patří mezi omezení. Stejně jako okolní L5 je pokus určený pro soukromý proces s jediným ovladačem. Nepokrývá současná vlákna obsluhující jiné příkazy. Při změně typů řádků se musí znovu ověřit jejich neměnnost. Jde o jeden hustý slot s konkrétní délkou historie, bez závěru o zrychlení běžného týdne, jiných populací nebo produkčního Saved v2. Interní experiment nepřidává nový externí obsah a nedává souhlas k vydání.

Doplňková kontrola s dvojicí pydantic 2.14.2 a pydantic-core 2.50.2 z Fast CI načetla v soukromém rozsahu všechny tři skutečné JSON vstupy pro workery. V každém kole ověřila přesnou zpětnou serializaci slotu. Šestnáct vazeb ze slotu a zvlášť načtená první Edice měly dohromady jednu n-tici řádků a 17 samostatných kalendářů. Tato zkouška dekodéru nemění verze použité pro měření.

### Bajtová shoda

[Kontrola A](proof-A.jsonl) vytvořila dočasné referenční soubory. [Varianta B](proof-B.jsonl) je přímo porovnala v pořadí vyhodnocení. V každém kole jde o 15 hodnot včetně všech tří sestavení, Preview, potvrzeného požadavku, skutečného JSON předaného poolu, rozdělení ID, úplného textu každého vráceného zápasu seřazeného podle ID, výsledku, hotového slotu, Edic, otisků, Save a hlavičky. Vložené texty zápasů se nepřevádějí zpět na modely pro toto porovnání. Všechny tři zmrazené sloty jsou v daném kole shodné se vstupem pro workery. Zachyceno 45 shod, celkem 680 260 179 porovnávaných bajtů na jednu stranu včetně opakování. V repozitáři jsou velikosti a SHA-256, původní texty vytvoří režim `proof` při reprodukci.

| Kolo | Zápasy | Bajty jednoho JSON pro pool | Produkční checkpoint K‑24 po Save |
|---|---:|---:|---|
| 1 | 64 | 28 214 990 | `f867515482a6188e20df741ed07a60f7643d5c7523e04616fe0b579ccd5fcc4a` |
| 2 | 32 | 28 048 954 | `6932d1cb45e15cfede3dc617a4a880b8d6e3c6c3ebb39ad16bd7ebe4e66d6017` |
| 3 | 16 | 27 964 964 | `2691e5287e7a257f769ae40114a7cbcb0ea76accfdb318da1952ac41f9f17439` |

První neshoda nenastala. Po uzavření a novém otevření se shoduje i fyzický kořen `g2-drive-002629` (`c7572c9287107bdbf76b18147f8a270a0c436e4de72385ea6b4f8228fecb0c25`) a otisk Tour K‑21 (`44be25ac2466659833599809c726529464bdf0655658e1af49810b89818cecbc`). K‑21 je experimentální otisk Tour. Oba běhy použily K‑27. Časy z ověřování se nepočítají do benchmarku.

## Reprodukce

Z kořene draftu se zapnutými asercemi ověří [report.py](report.py) kontrolní součty, párování, počty a aritmetiku publikovaných záznamů. Tato kontrola používá jen standardní knihovnu. Nový výpočet zápasů spustí až následující blok.

```bash
python docs/diagnostics/experiment_gen2_slot_ranking/report.py
```

Použijte aktivované prostředí s výše uvedenými verzemi a čistými proměnnými `G2_*` a `BETA_ENGINE_*`. Není-li k dispozici archivní lokální soubor 2B, použijte [přípravu K‑27](../experiment_gen2_k27/README.md) včetně společného vstupu W52 a sekvenčního měření 1 040 hráčů, 47 týdnů v blocích po osmi. K získání 2B stačí pořadí `--order AB`. Nově vytvořená databáze může mít jiné fyzické bajty. V takovém případě zaznamenejte novou SHA-256 a použijte jedinou fixní kopii pro celou novou řadu. Nenahrazujte jí identitu zde změřených dat.

```bash
set -euo pipefail
# K27_DB ukazuje na 2B.sqlite po řádném uzavření bez WAL.
src=$(realpath "${K27_DB:?set K27_DB}")
sha256sum "$src"
tmp=$(mktemp -d)
A="$tmp/A"
B="$tmp/B"
git worktree add --detach "$A" ba230a36466322b129c923e74e129e430f99b7d5
git worktree add --detach "$B" a52df7968d1e3500d3969e59e152930bc879ba69
export PYTHONHASHSEED=0 G2_L5=1 G2_K27=1 G2_SHARE=1 G2_INCR=1
export G2_PARALLEL=4 G2_PARALLEL_TRANSFER=json
script="$B/scripts/experiment_gen2_slot_snapshot.py"
db="$tmp/ready.sqlite"
trial() (
    arm=$1
    shift
    cd "$A"
    unset G2_SLOT_RANKING
    if [ "$arm" = B ]; then
        cd "$B"
        export G2_SLOT_RANKING=1
    fi
    export PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
    python -u "$script" "$@"
)
trial A prepare "$src" --out "$db" > "$tmp/prepare.jsonl"
sha256sum "$db"
trial A proof "$db" --record "$tmp/proof" > "$tmp/proof-A.jsonl"
trial B proof "$db" --compare "$tmp/proof" > "$tmp/proof-B.jsonl"
for arm in A B; do
    trial "$arm" profile "$db" > "$tmp/profile-$arm.jsonl"
done
for id in 1A 2B 3B 4A 5B 6A 7A 8B; do
    trial "${id:1}" bench "$db" > "$tmp/$id.jsonl"
done
```

Každý proces si před otevřením zkopíruje stejnou databázi, zapíše otisk kopie a po uzavření pracovní kopii uvolní. Porovnání je sekvenční. Na nesouladu režim `proof` vypíše první příkaz, název pole, pozici bajtu a počáteční úseky rozdílu. Běhy byly lokální, žádný benchmark neběžel na GitHub Actions.

### Testy

```bash
export PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
unset G2_L5 G2_INCR G2_SHARE G2_K27 G2_PARALLEL G2_PARALLEL_TRANSFER G2_SLOT_RANKING
GITHUB_EVENT_NAME=gen2_l5_acceptance python -m pytest tests/experiment_gen2 --durations=5
ruff check scripts/experiment_gen2_slot_snapshot.py src/beta_engine/experiment_gen2/{runtime_l5,slot_ranking}.py \
    tests/experiment_gen2/test_g2_k27.py docs/diagnostics/experiment_gen2_slot_ranking/report.py
```

[Nový regresní test](../../../tests/experiment_gen2/test_g2_k27.py) zkouší skutečný malý W6 slot ve stejném pořadí i s jiným prvním zápasem. Ověřuje opakování příkazu, zastaralé potvrzení, změnu metadat ve vráceném náhledu, částečný Save, restart a pokračování. Po zahřátí paměti zkouší změnu bodů beze změny deklarovaného vstupního otisku, cizí větev, jinou vazbu pole, změnu pořadí zápasů, cizí klíč a chybějící hodnotu rankingu. Oba dekodéry musejí tyto vstupy odmítnout.
