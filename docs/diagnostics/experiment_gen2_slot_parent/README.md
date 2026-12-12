# Gen II‑L5 · druhý převod celé události v rodiči

**EXPERIMENT — DO NOT MERGE** · [Draft #2112](https://github.com/Jasmetk0/squash-tour-beta/pull/2112)

**D ponechat jako srovnávací základ. Pro celý průchod se přínos F nepotvrdil.** Na obou slotech se podařilo odstranit druhý převod celé události na kanonický JSON. Čistý slot byl ve všech čtyřech párech kratší. Celý průchod od prvního spuštění do dokončeného restartu byl ve všech čtyřech párech delší. Rozdíly při otevírání jsou větší než ušetřený čas a při dvou párech na scénář nelze z měření vyvodit, že F způsobuje pomalejší restart.

| Scénář | Slot D → F | Změna | CPU rodiče | RSS při slotu | Celkem D → F | Změna |
|---|---:|---:|---:|---:|---:|---:|
| S1W6 · 64 zápasů | 17,669 → 16,864 s | −4,56 % | −5,51 % | +20,4 MiB | 59,134 → 59,633 s | +0,84 % |
| S0W11 · 32 zápasů | 6,709 → 6,223 s | −7,26 % | −11,67 % | −14,8 MiB | 40,318 → 41,589 s | +3,15 % |

**Kam připadá původních 10,2392 s.** Nová reprodukce D na stejné hranici a stejných datech dává 10,5644 s mimo pool, z toho 10,5616 s CPU rodiče. Příprava a kontrola vstupu zabírá 4,494 s, checkpoint 2,834 s a zpracování stejné události pro ledger dalších 1,415 s. Zbývá validace Tour, další otisky, režie příkazu a GC. [Rozklad podle zdrojových volání](PROFILE.md) odděluje vlastní časy od vnořených a uvádí i výsledky pro 32 zápasů.

![Profil původní varianty D mimo pool](outside.svg)

Druhý převod v D zahrnuje i všechny rally logy. V S1W6 jde dvakrát o 73 611 427 B přesně stejného textu, v S0W11 dvakrát o 29 961 327 B. V diagnostice F druhá fáze klesla na 0,0550 a 0,0237 s. Rozdíl podporuje mechanismus optimalizace. Horní mez úspory v původních profilech činí 8,4 % a 8,0 % samotného slotu včetně poolu. Přesná velikost se nepřenáší na celý průchod.

**Další samostatná otázka pro Work.** Velkou část času restartu na obou slotech zabírá dekódování okna checkpointu. V profilovaných bězích stálo `_decode_cp` 13,293 a 12,079 s. Při výběru modelu se celý JSON načte do Pythonu a následně se stejný text předá přísné validaci. Dalším krokem je změřit samostatně cenu výběru typu pro každou událost a prověřit chování při poškozeném nebo nejednoznačném typu. Tuto druhou změnu zde nezkoušíme.

## Čisté D/F/F/D

[Ověření a všechny pokusy S1W6](late.jsonl) · [Ověření a všechny pokusy S0W11](semi.jsonl) · [Přepočet a kontrola archivu](report.py)

| Zápasy a pokus | Open | Preview | Execute | Pool | Slot | Save | Restart | Celkem | CPU slot | RSS slot | RSS workery | RSS restart |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 64 · 1D | 10,456 | 1,590 | 15,284 | 6,632 | 16,874 | 0,980 | 27,863 | 58,501 | 14,262 | 1151,9 | 453,0 | 1450,0 |
| 64 · 2F | 11,281 | 1,742 | 14,994 | 6,803 | 16,735 | 0,893 | 27,627 | 58,737 | 14,207 | 1171,4 | 454,0 | 1449,8 |
| 64 · 3F | 11,040 | 2,572 | 14,422 | 6,367 | 16,993 | 0,906 | 29,321 | 60,529 | 14,540 | 1172,6 | 453,0 | 1449,9 |
| 64 · 4D | 10,618 | 2,223 | 16,242 | 6,567 | 18,464 | 0,887 | 27,599 | 59,766 | 16,162 | 1151,2 | 453,0 | 1450,1 |
| 32 · 1D | 13,437 | 0,335 | 6,716 | 3,441 | 7,051 | 0,269 | 18,680 | 42,725 | 5,475 | 1065,2 | 415,0 | 1161,0 |
| 32 · 2F | 13,520 | 0,304 | 6,379 | 3,610 | 6,683 | 0,277 | 20,918 | 44,677 | 4,951 | 1065,0 | 415,0 | 1160,9 |
| 32 · 3F | 12,561 | 0,297 | 5,465 | 2,927 | 5,762 | 0,270 | 17,121 | 38,500 | 4,382 | 1034,9 | 415,0 | 1161,0 |
| 32 · 4D | 11,781 | 0,288 | 6,080 | 3,080 | 6,368 | 0,268 | 16,587 | 37,911 | 5,090 | 1064,4 | 415,0 | 1161,0 |

Časy v sekundách, paměť v MiB. Označení 1D až 4D udává pořadí a variantu. Slot je součet Preview a Execute. Pool je jeho součástí a zahrnuje start workerů, přenos a dekódování v `SlotPool.compute`. CPU označuje procesní čas rodiče při slotu. RSS rodiče je špička od startu procesu do konce slotu. RSS workerů je součet špiček živých procesů, které nemusely nastat současně. RSS restartu je špička druhého rodiče do otevření.

Celkem měříme od startu prvního interpretu po plné sémantické otevření ve druhém. Započítáváme první Open, slot, Save, ukončení prvního poolu a procesu, oba starty i režii ovladače. Kopírování SQLite a kontrolní součet jsou před časem. Restart používá nový proces a spojení, systémová cache se nemaže. Následná kontrola načtených zápasů a další kolo včetně Save jsou mimo tento interval. Jejich údaje jsou v JSONL. `through_next` obsahuje i kontrolu bajtů.

- **S1W6.** Změny slotu v pořadí 2F vůči 1D a 3F vůči 4D jsou −0,82 % a −7,97 %. Po odečtení interního času poolu je průměr 11,070 → 10,279 s (−7,14 %). Samotné Execute se zkrátilo o 6,70 %. Slot se Save trval 18,603 → 17,764 s (−4,51 %). Celkem +0,40 % a +1,28 % v párech. Čas Preview přitom v čistých pokusech kolísal od 1,590 do 2,572 s.
- **S0W11.** Změny slotu −5,21 % a −9,52 %. Po odečtení poolu 3,449 → 2,954 s (−14,34 %). Execute −7,44 %. Slot se Save 6,978 → 6,496 s (−6,91 %). Celkem +4,57 % a +1,56 %. Restart u stejného uloženého stavu trval mezi 16,587 a 20,918 s.
- **Citlivost na první Open.** Od konce prvního otevření do konce druhého vyšlo 48,565 → 48,441 s u 64 (−0,26 %) a 27,677 → 28,517 s u 32 (+3,04 %). V obou scénářích mění páry znaménko. Úspora na samotném slotu nepřevážila rozptyl studených otevření. Paměťový přínos také není konzistentní.
- Jde o popis dvou párů na scénář. Změny jsou poměr aritmetických průměrů z nezaokrouhlených časů. Všech osm čistých pokusů a šest důkazních včetně S0W6 skončilo úspěšně. Žádný pád, náhradní výpočet nebo retry workeru v měření. Důkazní běhy a profily nejsou součástí průměrů. Žádné opakování nebylo vyřazeno.

### Identita po uložení a po pokračování

| Průchod | Produkční otisk checkpointu K‑24 | Kořen ledgeru L5 |
|---|---|---|
| S1W6 po 64 | `f867515482a6188e20df741ed07a60f7643d5c7523e04616fe0b579ccd5fcc4a` | `9c91112cbe5d2a2f22aca9c30ef26ffed72ba270db96d034712711aa0284f029` |
| S1W6 dalších 32 | `6932d1cb45e15cfede3dc617a4a880b8d6e3c6c3ebb39ad16bd7ebe4e66d6017` | `aaa57db0af5a66087bbade3cda9440f4dd26e627e2f9ce610ff6eeda159a2571` |
| S0W11 po 32 | `89bc8fa3a02191d91c260f560e4545c127b9ed08771e95c264105b2a732a009c` | `0eb1143f6de39e54b147e59610cf789f3d768bc588d3dd693c147b34e1c48304` |
| S0W11 dalších 16 | `3b8ca0dd88e31e23d078281c98f2a2d680035d6ff12c98c2be385935069352db` | `6f72a61b6abb34218ace861c4529093ddd2d9f0ace0c48ad7d0e46bf03596ed6` |

## Co přesně se mění

- [Profil a rozklad 10,2392 s](PROFILE.md) ukázal, že `CheckpointHash._extend` pro K‑24 a pozdější `digest_of(put=True)` při sestavení okna ledgeru převádějí stejnou novou událost z modelu přes Python objekty na stejný kanonický JSON. První otisk pokračuje z prefixu checkpointu. Druhý SHA‑256 počítá samostatnou událost. Předává se pouze kanonický text. Oba výpočty otisků zůstávají.
- [L5Runtime](../../../src/beta_engine/experiment_gen2/runtime_l5.py) čte při vytvoření `G2_SLOT_TEXT`. D je dosavadní cesta bez nastavení nebo s hodnotou `0`. F používá `1`. Jeden `ContextVar` v Execute sváže vlastníka, živou referenci na první nový objekt přesného typu GlobalSlot a jeho řetězec. Při ukládání musí souhlasit runtime i konkrétní objekt podle `is`. Při neshodě se použije původní převod. Po spotřebování se hodnota zruší. `finally` obnoví předchozí kontext i při výjimce, opakování nebo vnořeném volání. Zápis do sinku se neposouvá před journal a validaci.
- Ověřená cesta je synchronní. Nový slot vytvoří interně doménové `accept_slot`. Po výpočtu checkpointu operace dokončí výsledek, přidá záznam příkazu, zapíše draft a validuje Tour. Událost v tomto úseku nikomu nepředává k úpravě. Zmrazený model nemusí znamenat hlubokou neměnnost každého vnořeného slovníku. Kontrola úplných bajtů před a po uložení a po restartu je proto součástí důkazu. Kdyby se v tomto úseku objevila možnost změnit přijatý slot zvenčí, bylo by nutné předpoklad přezkoumat. F nezavádí sdílení modelů mezi požadavky.
- Bez nových globálních přepisů metod. Starší adaptéry L2/L5 se zámkem `_STEP_LOCK` zůstaly beze změny. F nezasahuje do protokolu workerů, sportu, plnosti logů, validátorů, produkčního Saved v2, formátu L5 ani standardního runtime. Žádné nové závislosti ani datové zdroje. Rozdíl K‑21 mezi otiskem Tour v L5 a v produkci zůstává původní. Produkční checkpoint K‑24 i fyzický kořen L5 se srovnávají přesně.

## Důkazy a kontrola chyb

[Ovladač D/F](../../../scripts/experiment_gen2_slot_parent.py) před čistým měřením používá v důkazních pokusech observer poolu. Kontroluje se úplný vstup z Preview a z Execute, přesný JSON předaný workerům, pořadí vybraných ID a rozdělení čtyř dávek, úplné odpovědi včetně rally, timeline a stamina a jejich rovnost s přijatými zápasy. U každého příkazu srovnáváme otisk Preview, výsledek, checkpoint a Tour po Execute, identitu revize a kořen po Save. Po restartu se ověřuje celý kanonický blob i každý zápas a opakuje se postup pro další kolo.

Při Save se v kanonickém JSON řadí klíče, takže pořadí některých map po obnovení může být jiné. Na stejných hranicích probíhá přímé porovnání všech bajtů. Přes hranici restartu se porovnávají úplné kanonické hodnoty zápasů a doslovné bajty kanonické události. JSONL uchovává délky a SHA‑256. Dočasné plné texty se do repozitáře neukládají. Čisté běhy nemají observer ani profiler. Jejich kontrola uložených zápasů začíná až po zastavení času restartu.

[Částečný S0W6](partial.jsonl) pokračoval ze stavu s jedním dříve přijatým zápasem, dopočítal 3, po restartu další 2. Velké scénáře pokračovaly 64 → 32 a 32 → 16. Ve všech třech případech se důkazy shodují také s D z [archivu #2106](https://github.com/Jasmetk0/squash-tour-beta/tree/ba30c99a920fd3a79820d32ef4aaef86bb7506eb/docs/diagnostics/experiment_gen2_slot_returns). [Kontrola](report.py) ověřuje společná pole přímo při zadání adresáře `--previous`, samostatně také podle otisku těchto polí. Pořadí odpovídá původním slotům. Žádný rozdíl D/F v pozorovaných sportovních datech ani uložených hodnotách.

- [Test předávání a chyb](../../../tests/experiment_gen2/test_g2_k27.py) skutečně odehraje slot ve dvou workerech a v jedné odpovědi odstraní rally log. Odmítnutí nastane před vznikem nového kanonického textu. Zkouší také změnu slovníku v objektu vráceném Preview, neplatný otisk Preview, výjimku před commitem draftu, čisté opakování, vrácení zaznamenaného výsledku při opakování příkazu, obnovu draftu v novém runtime a odmítnutí podvrženého obsahu blobu při zachování klíče.
- [Dva souběžné Runy](../../../tests/experiment_gen2/test_g2_slot_isolation.py) mají různá jména a semena. Bariéra před zápisem draftu vynucuje překryv obou Execute mezi dvěma kritickými úseky. Každý Run kontroluje vlastníka kontextu, ID v události i v textu. Zapnutí jen na jedné straně v obou směrech a společné zapnutí musejí odpovídat odděleným kontrolám.
- Při samostatné revizi jsem kontroloval možnost záměny stejného čísla slotu z jiného Runu, životnost reference po chybě, identitu při novém pokusu, načtení starého slotu při restartu, pořadí validace a možné přidržení paměti. Důkaz se vztahuje na pozorované cesty a testované souběžné Runy. Pro souběžnou mutaci jednoho runtime z více vláken nevzniká nový kontrakt.

## Výsledky kontrol

- Celá místní sada `tests/experiment_gen2` na `a580448050aa804d989feae7c6bd5cecfb0fff1c` prošla. **46 passed** za 442,13 s, bez vynechaných testů. Pytest hlásí 1 397 upozornění SQLAlchemy typu `SADeprecationWarning`. Součástí je i test dvou Runů s bariérou v journalu (77,53 s). Výběr odpovídá této větvi z #2096. Sada specifická pro E v #2106 do ní nepatří.
- Před přidáním bariéry proběhl cílený výběr se 3 úspěšnými testy za 204,68 s. Obsahoval `test_l5_slot_text_is_one_shot_even_on_failure_and_recovery`, `test_l5_slot_ranking_bytes_and_partial_restart` a `test_g2_slot_isolation.py`. Konečnou verzi ověřuje celá sada výše.
- `report.py` prošel jak se samostatným archivem, tak s přímým porovnáním `--previous` s #2106. Všech šest změněných souborů Pythonu prošlo kontrolou Ruff a kompilací. Kontrola `git diff --check` je čistá.
- [Fast CI na měřeném SHA](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48983985762) uspěla včetně [Backend PR critical](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48983985762/job/150663239864). Úlohy pro frontend, World Package a čistě dokumentační kontrolu byly přeskočeny. Výsledek platí pro tento interní experiment. Žádné schválení nového produkčního kontraktu ani merge.

## Původ a reprodukce

[Zadání hlavního Worku](https://github.com/Jasmetk0/squash-tour-beta/pull/2106#issuecomment-7651967418). Ověřen `buuk` `ce1aea32c0be3caa0078559ba9a02e64388adbd5` (#2105), AGENTS.md, Master §§31.41 a 36 a pravidla pre-alpha. Při převzetí byly porovnány větve, novější PR a místní procesy. Žádný druhý rozbor tohoto slotu nebyl nalezen. Žádný celosezonní benchmark ani zásah do měření celého Enginu. Základ tvoří [L5 #2031](../EXPERIMENT_GEN2_PHASE8_BOUNDED_SIMULATION_20261210.md), [compact #2046](https://github.com/Jasmetk0/squash-tour-beta/pull/2046), [ranking #2092](../experiment_gen2_slot_ranking/README.md) a [kombinace D #2096](../experiment_gen2_slot_matrix/README.md). [Finální #2106](https://github.com/Jasmetk0/squash-tour-beta/pull/2106) má SHA `ba30c99a920fd3a79820d32ef4aaef86bb7506eb`. E zůstává mimo tento strom.

| Účel | Git SHA |
|---|---|
| Původní D a první průzkum | `77ea3b7d5ae828e5d92f04505ee96d4d04e3b2db` |
| Diagnostika D nad nezměněným runtime | `7fd9a993d3d6bc0a7f3262796717bf8f1a0bf83f` |
| Implementace F, profil F, důkaz S0W6 | `9f8efdf0d2c2ce54b1c908be9695b28571ca4936` |
| Obě velké série, D i F, stejný runtime a ovladače jako v předchozím řádku | `a580448050aa804d989feae7c6bd5cecfb0fff1c` |

Linux 6.18.64 x86_64, glibc 2.41, AMD EPYC 9V45, kvóta 4 CPU, 16 GiB RAM. CPython 3.11.16, SQLite 3.53.1, Pydantic 2.13.5, pydantic-core 2.46.5 a SQLAlchemy 2.1.4. V každém hlavním scénáři 1 040 hráčů, 16 Edic po osmi účastnících. Seed příkazu 231, semena zápasů a Edic jsou součástí identických vstupních dat.

| Vstup SQLite bez WAL | Bajtů | SHA‑256 |
|---|---:|---|
| S1W6 čtvrtfinále, g2-drive-002626 | 1 615 810 560 | `91d56ec6813b292da949c08152e0cc44b50d5ad981765309d66dff659d7cecb3` |
| S0W11 semifinále, g2-drive-000285 | 68 853 760 | `2b83873f56aea12e4f13d0b35a57dc8459519b32cc1ce9b94488360dceb5a41f` |
| S0W6 částečný, g2-drive-000026 | 1 314 816 | `08ec1d0fc16b014e417a15ebc76d2e04ad63893d85ffb6cfb5f1a66dca85b15a` |

Použity vlastní dřívější vstupy ze [stejné přípravy jako #2106](https://github.com/Jasmetk0/squash-tour-beta/blob/ba30c99a920fd3a79820d32ef4aaef86bb7506eb/docs/diagnostics/experiment_gen2_slot_returns/README.md). Vstupy nejsou součástí Gitu. Ovladače kontrolují SHA originálu a každé pracovní kopie. Při přípravě od začátku uchovejte jednu sadu pro všechny varianty a zaznamenejte skutečné SHA. Přesný důkaz vůči tomuto archivu předpokládá stejné původní bajty.

V čistém checkoutu odpovídajícího SHA s aktivovaným prostředím a prázdnými výstupními cestami. Ovladače odstraní zděděné příznaky enginu, nastaví `G2_L5=1 G2_SHARE=1 G2_INCR=1 G2_K27=1 G2_PARALLEL=4 G2_PARALLEL_TRANSFER=json G2_PARALLEL_INPUT=compact G2_SLOT_RANKING=1` a pro každou variantu hodnotu `G2_SLOT_TEXT`. Na původním D proměnná ještě nemá účinek.

```bash
set -e
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
p=scripts/experiment_gen2_parent_profile.py
m=scripts/experiment_gen2_slot_parent.py
# 7fd9a993d
for mode in spans calls; do
  python "$p" late ../slot-ready.l5 --mode "$mode" > "../parent-late-$mode.jsonl"
  python "$p" semi ../ret-semi.l5 --mode "$mode" > "../parent-semi-$mode.jsonl"
done
# 9f8efdf0d
python "$m" partial ../ret-partial2.l5 --out ../parent-partial > ../parent-partial.jsonl
python "$p" late ../slot-ready.l5 --arm 1 > ../parent-late-f.jsonl
python "$p" semi ../ret-semi.l5 --arm 1 > ../parent-semi-f.jsonl
# a58044805
python "$m" late ../slot-ready.l5 --out ../parent-late > ../parent-late.jsonl
python "$m" semi ../ret-semi.l5 --out ../parent-semi > ../parent-semi.jsonl
GITHUB_EVENT_NAME=gen2_l5_acceptance python -m pytest tests/experiment_gen2 --durations=8 --tb=short
# Kontrola přiložených výsledků v konečném stromu
python docs/diagnostics/experiment_gen2_slot_parent/report.py
```

SHA‑256 profileru `a6707e63dbffb5ce86f59f79d0671056904c9c4b1af9af20164e4eaccd956786`, ovladače srovnání `1e58b7c1968e55d47d9df21cc08a0c00ce4b785a96093526dafc25511229b357`. Skript `report.py` obojí ověřuje. Všechny pokusy proběhly místně. GitHub Actions spouštěly kontroly PR.
