# Engine speed experiment 04 — DO NOT MERGE

**Experimentální Draft.** Tento PR a jeho experimentální cílová větev slouží k měření. Případná produkční změna projde samostatným PR a kontrolou vlastníka.

- Repozitář `Jasmetk0/squash-tour-beta`
- Tvoje pracovní větev `experiment/engine-speed-20261203-04`
- Experimentální cíl PR `experiment/engine-speed-20261203-baseline`
- Společný výchozí commit z `buuk` `be945627247998984b065050d9f473dd9bd172cd`

## Zadání

Sám si vyber, kde hledat největší rychlostní nebo paměťový průlom. Můžeš změnit algoritmus, datový model nebo přepsat celý subsystém. Začni vlastní hypotézou a ověř ji funkčním prototypem. K volbě směru použij vlastní profilování; výsledky ostatních experimentů si nech na společné vyhodnocení.

Přečti `AGENTS.md` a části Masteru a testovací metodiky vztahující se k cestě, kterou vybereš. Pracuj jen na své pracovní větvi a aktualizuj tento Draft. Výchozí větev, běžné PR, #1979, #1980 a ATP balíčky ponech v jejich vlastním pracovním proudu. Draft ponech otevřený bez auto-merge. Žádné zásahy do sdílených CI workflow nebo spuštění nočních matic kvůli tomuto pokusu.

## První kolo

1. Vyber skutečný bottleneck a co nejkratší opakovatelný případ, ve kterém se dá pozorovat. Použij existující harness nebo snapshot, pokud je dostupný. Zaznamenej co přesně případ měří a kolik práce se skutečně provedlo.
2. Udělej jednu funkční variantu, i kdyby vyžadovala velký přepis. První benchmarky dělej krátké a lokálně, kde je to možné. Pokud potřebuješ hostovaný běh, použij krátkou cílenou diagnostiku. Přípravný commit sám o sobě spouští jen existující GitHub kontroly podle pravidel repozitáře.
3. Porovnej A/B na stejném stroji, se stejnými vstupy, seedy a počátečním stavem. Uveď commity, příkazy, počet opakování, wall time, CPU, peak RSS a shodu ověřitelných výstupů. Započti přípravu potřebnou pro rychlou cestu. Pokud prototyp zjednodušil výsledky, přesunul práci nebo používá jiný formát, popiš přesný rozdíl a označ měření za omezený experiment.
4. Výsledek připiš do popisu PR nebo tohoto souboru. Uveď, co prokazuje a kde zatím chybí důkaz. Velký přínos navrhni k reálné integraci se zachováním sportovních pravidel, determinismu, správné historie a obnovitelnosti Save. Za zmínku stojí i ověřený negativní výsledek.

Stav při založení: připravené zadání a větev. Prototyp a měření čekají na řešitele.


## Kolo 1 — FIFO memo replay (lokální ověřený mikrobenchmark)

**Výsledek: 4,72× rychlejší saturovaná memoizace; nikoli prokázané zrychlení Tour. DO NOT MERGE.**

### Hypotéza, profil a prototyp

V produkčním `src/beta_engine/domain/replay_scope.py` má každý ze tří identity/composite/checked slovníků limit 16 384 položek. Při jeho překročení stará implementace opakovaně vytváří iterátor dict a vyhazuje první klíč pomocí `pop(next(iter(...)))`. CPython musí procházet neobsazená místa po mazání na začátku tabulky; při dlouhé sérii výměn se i samotná správa cache stává drahou. Zvolený experiment je lokální FIFO, nikoli LRU ani vypnutí validace. V instrumentovaném baseline běhu 100 000 položek měl `builtins.next` 250 850 volání a 1,502 s vlastního času z celkového 3,190 s profilu (~47 %). To prokazuje bottleneck na tomto reproduktoru, ne jeho četnost v reálném Runu.

Prototyp používá tři lazy `OrderedDict` a `popitem(last=False)`. Hit ani přepsání existujícího klíče neposouvají FIFO pořadí. Stejná hranice, klíče, silné reference, výpočty, hodnoty, výjimky a vnořené ContextVar scope; žádný nový globální cache, závislost, RNG, I/O, formát, Saved stav ani kontrola historie. Kompromis: OrderedDict má vyšší režii paměti. Master §§7.7, 8.1, 17.4, 17.7 a testovací politika zůstávají platné; měření neprokazuje plnou integraci ani oprávnění k merge.

- Výchozí commit: `be945627247998984b065050d9f473dd9bd172cd`; blob modulu `9f90147694f58d2d4937df5d8ed4d508cee26f64`.
- Prototyp: `9c794e0f01ef28e24aa3d48daf9a690c6d8c00f6`; blob `8d675607d3bed49913b025fdf0eed2a65d0ba742`.
- Reproduktor: `e7c376bfebee26395eca4b9dc545a850d7ed2b8c`, blob `3857783aeb8bda28cc6df709a2b907c0a59afb27`. Lokální soubory A, B i reproduktor ověřeny shodou Git blob SHA s repozitářem.

### Reprodukce

Na Linuxu, CPython 3.13.5, AMD EPYC 9V74, stejný stroj pro obě varianty. Každý vzorek nový Python proces. Tři opakování každé kombinace, pořadí AB/BA/AB. Žádný RNG (deterministické číslo vstupu). Příprava memo, tvorba objektů, naplnění, hit/miss, FIFO evikce, ověření výsledků a digest v měřeném úseku. Import a krátké kontraktní testy před stopkami; peak RSS je celoprocesový high-water včetně této přípravy. Nejde o izolovanou velikost cache.

```bash
git show be945627247998984b065050d9f473dd9bd172cd:src/beta_engine/domain/replay_scope.py > /tmp/experiment04-a.py
git show 9c794e0f01ef28e24aa3d48daf9a690c6d8c00f6:src/beta_engine/domain/replay_scope.py > /tmp/experiment04-b.py
for n in 8192 100000; do
  for v in a b b a a b; do
    python scripts/benchmark_replay_fifo_experiment04.py /tmp/experiment04-$v.py --items "$n"
  done
done
python scripts/benchmark_replay_fifo_experiment04.py /tmp/experiment04-a.py --items 100000 --profile
```

Každý vstup vytvoří nový frozen Value, dvě unikátní memo hodnoty a jeden check. Každý čtvrtý vstup přidá dva hity a jeden pozitivní check. Pro 100 000 položek: 200 000 skutečných callback výpočtů, 50 000 hitů hodnot, 25 000 pozitivních checků, 100 000 negativních checků a 250 848 evikcí celkem. Obě varianty mají stejné pořadí přeživších 16 384 záznamů v každém bucketu. Pro 8 192 položek bez evikcí. Levné callbacky jsou záměrné, aby se změřila režie samotného skutečného modulu, nikoli cena hashů/validací. Profil je samostatný, nezahrnutý do timing mediánů.

| Položek | Varianta | Wall median s | CPU median s | Peak RSS median KiB |
|---:|---|---:|---:|---:|
| 8 192 | A | 0.077407 | 0.077407 | 103816 |
| 8 192 | B | 0.074841 | 0.074841 | 104972 |
| 100 000 | A | 2.018630 | 2.014336 | 114972 |
| 100 000 | B | 0.427794 | 0.427783 | 118920 |

Saturovaný wall -78,81 % / 4,72×, CPU -78,76 %, peak RSS +3,43 % (+3948 KiB). Nízká zátěž -3,3 % wall, ale rozptyl malých vzorků neumožňuje tvrdit významný přínos. Raw data (wall s / CPU s / peak RSS KiB; pořadí v každé variantě podle opakování):

| N | A | B |
|---:|---|---|
|8192 r1|0.076934 / 0.076933 / 103816|0.074841 / 0.074841 / 105088|
|8192 r2|0.077407 / 0.077407 / 103816|0.071486 / 0.071485 / 104968|
|8192 r3|0.096135 / 0.096135 / 103808|0.077068 / 0.077068 / 104972|
|100000 r1|2.149882 / 2.146855 / 114972|0.427794 / 0.427783 / 118920|
|100000 r2|2.018630 / 2.014336 / 114980|0.435146 / 0.434632 / 118916|
|100000 r3|2.011056 / 2.008835 / 114972|0.426279 / 0.425884 / 118940|

Všech 12 měřených procesů prošlo kontraktními asserty: scope cleanup, nested scope, hit, FIFO bez refresh, výjimky se nememoizují, různé identity se nesdílí, limit a stejný deterministický výstup. SHA-256 shodné pro všech šest vzorků každé velikosti:

- 8192: `29242395025d9f2f241c89e7f25849947bd07ad8c3cad68cb2af599953d30068`
- 100000: `cc74daabb6c57a2aa8bb96b1387a88e7f65d1a684fe91bc8322366e5a96875d8`

### Hranice důkazu a navazující integrace

Git clone v lokálním runtime blokuje DNS; proto nebylo možné spustit repozitář, produkční HTTP/SQLite Tour scénář ani Pytest. GitHub konektor umožnil přečíst a zapsat zdroj, jehož přesná kopie je benchmarkována. Mikrobenchmark nemá reálné Run/Branch state, Save, dlouhé sportovní výpočty, autentizované checkpointy ani restart. Neznáme skutečné hit/miss/evikce v dlouhém Runu. Reálný speedup může být zanedbatelný, zejména pokud limit není dosahován nebo dominuje hashování; RAM může být nevýhodná. Nejsou tvrzeny sportovní shoda, shoda Saved fingerprintů ani úspěšné GitHub kontroly.

Doporučený druhý krok: na stejném dlouhém Saved v2 snapshotu porovnat cold Inspect a Week/Season transition + explicitní Save + restart, měřit počty evikcí v každém bucketu, wall/CPU/RSS a úplné fingerprinty. Pokud podíl času v evikcích není významný nebo RSS roste nepřijatelně, experiment odložit. Při reálném přínosu samostatný produkční PR s testy replay scope, cross-Run/Branch isolation, native Tour, Save/restore a korupčními negativními případy. Žádné CI workflow ani ostatní větve nebyly změněny.

**Stav: funkční prototyp a lokální měření dokončeny; E2E nepotvrzeno. Draft zůstává otevřený, bez merge.**


## Kolo 2 — měření četnosti evikcí v reálném replay

**Stav: měřicí nástroj funkčně ověřen; reálné počty zatím nezměřeny.** Pokračovací zadání v PR upřednostňuje reálnou četnost evikcí před dalším syntetickým speedupem.

### Nový důkaz a měřicí nástroj

Commit `775e6e0a0e239741840499f15d122374316208e2` přidává `scripts/observe_replay_fifo_experiment04.py` (Git blob `f88aa268f56fb102238dd62c62b11e8316e11721`, ověřen shodou s lokálním skriptem). Diagnostika sleduje skutečné úspěšné C-level operace pop/popitem pouze uvnitř čtyř memo funkcí a pouze na správném bucketu. Po návratu sleduje maximální obsazenost po evikci; jde o maximum dokončených operací, nikoli dočasnou položku navíc před evikcí. Nemění cache ani replay. Profilovaný běh je oddělený od čistého timing běhu; časy profileru se nesmějí použít jako produkční speedup. Počítadla pokrývají toto jednovláknové domain replay, nikoli jiné cache v enginu.

Lokální self-test na obou přesných modulech z kola 1, CPython 3.13.5 Linux: 10 objektů, dočasný limit 4, dva přístupy na hodnotu a tři na checked. Všechny čtyři samostatné procesy (A/B × plain/observe) prošly. U obou profilovaných běhů:

| Bucket | Volání uvnitř scope | Peak položek po operaci | Evikce |
|---|---:|---:|---:|
| identity | 20 | 4 | 6 |
| composite | 20 | 4 | 6 |
| checked | 30 | 4 | 6 |

Ve všech čtyřech procesech shodný kontrolní otisk self-testu `ce4c989e167067480b14577211f27abf6d88649f85794de707abdb0b57cb3e67`. Počítadla odpovídají známému přesnému workloadu; žádné výkonnostní tvrzení z těchto malých vzorků. Limit se po self-testu vrací na 16384.

```bash
python scripts/observe_replay_fifo_experiment04.py --self-test-module /tmp/experiment04-a.py --observe
python scripts/observe_replay_fifo_experiment04.py --self-test-module /tmp/experiment04-b.py --observe
```

### Reálný krátký případ a možnost odstranit blokátor

Existující `tests/domain/test_calendar_native_birth_replay.py` poskytuje `history`, `at` a původní fixture `birth_row/source`. Nový skript je používá bez mockování samotného verifieru. Vytvoří 54 lifecycle stavů (W52, offset 35, start 2030, 3 sezony, skutečný birth na ordinal 52, budoucí birth na 54), přehraje prefixy o 53, 54 a 54 stavech v jednom replay scope a porovná kompletní JSON proof i fingerprinty lifecycle. Jde o malý skutečný domain replay nad testovacím vstupem, nikoli HTTP/SQLite Tour či dlouhý Saved v2. Žádný nový RNG, data fixture určená existujícím testem.

Commit `148660b9a4a80c4dede6bb422ddbe9eca12944bf` přidává jeden Linux pr_critical test `tests/infrastructure/test_replay_fifo_experiment04.py`, který v normálním Fast CI spustí dva samostatné procesy (plain a observed), porovná digesty, sanity-check počítadel a vypíše strojově čitelný řádek `EXPERIMENT04_REAL_REPLAY` do job logu. Timeout 60 s na proces, žádné prahy výkonu, žádný nový workflow ani ruční spuštění nočních matic. Test je experimentální, nesmí se automaticky přenést do produkce. Zde zatím nebylo možné ho vykonat, protože checkout stále blokuje DNS a package beta_engine není lokálně instalována. Běžný CI běh zatím není důkaz úspěchu. Pokud normální CI tuto větev nezpracuje, běh musí proběhnout na stroji s checkoutem.

### Přesná reprodukce A/B v checkoutu bez Saved snapshotu

```bash
git worktree add --detach /tmp/exp04-real-a be945627247998984b065050d9f473dd9bd172cd
git worktree add --detach /tmp/exp04-real-b 148660b9a4a80c4dede6bb422ddbe9eca12944bf
cp /tmp/exp04-real-b/scripts/observe_replay_fifo_experiment04.py /tmp/exp04-real-a/scripts/
# Stejný Linux Python venv s připravenými projektovými/testovacími závislostmi.
for v in a b; do
  (cd /tmp/exp04-real-$v && PYTHONHASHSEED=0 python scripts/observe_replay_fifo_experiment04.py --observe)
done
for v in a b b a a b; do
  (cd /tmp/exp04-real-$v && PYTHONHASHSEED=0 python scripts/observe_replay_fifo_experiment04.py)
done
```

Obě varianty musí vykázat identické result_sha256, počty volání a evikcí. Porovnat medián čistého CPU/wall/RSS pouze na stejném stroji. Pokud žádné evikce, netvrdit zrychlení z FIFO pro tento případ. Čisté časování zahrnuje i vytvoření fixture, verifier, kontrolní otisky a digest; RSS zahrnuje celý proces. Pro rozhodnutí o skutečné integraci stále chybí dlouhý autentizovaný Tour/Saved replay a četnost evikcí na něm.

**Další konkrétní krok:** přečíst log normálního Fast CI na aktuálním HEAD a vyhodnotit řádek EXPERIMENT04_REAL_REPLAY. Pokud se neobjeví, ověřit selector a příčinu, případně provést výše uvedený příkaz v dostupném checkoutu. Kolo 2 neprokazuje reálný výkon ani skutečné saturace; neopakuje syntetický benchmark. DO NOT MERGE.
