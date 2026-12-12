# Gen II‑L5 · dekódování checkpointu při restartu

**EXPERIMENT — DO NOT MERGE** · [Draft #2114](https://github.com/Jasmetk0/squash-tour-beta/pull/2114) · [Profil validace](PROFILE.md) · [Všechna měření](RUNS.md) · [S1W6 JSONL](late.jsonl) · [S0W11 JSONL](semi.jsonl) · [Ověření archivu](report.py)

**Při restartu ušetřilo G průměrně 2,71 s na S1W6 a 2,77 s na S0W11.** Restart byl rychlejší ve všech 12 párech. Čas od spuštění prvního procesu po dokončení restartu se zkrátil v 11 z 12 párů. Přínos se soustředí na otevírání uložených dat. U dalšího slotu ani u špičky paměti se společná úspora nepotvrdila. Doporučení je ponechat G volitelné pro další experimenty s restarty.

Jediná změna `G2_CP_TAGGED=1` v [runtime L5](../../../src/beta_engine/experiment_gen2/runtime_l5.py) předá původní JSON události do diskriminované unie podle `schema_version`. Odpadá vytvoření a okamžité zahození úplného stromu Pythonu pro výběr typu. Vnořené doménové validace zůstávají a K‑24 při otevření ještě ověří kanonické bajty události. Standardně je G vypnuté. Na D navazuje bez F z uzavřeného [#2112](https://github.com/Jasmetk0/squash-tour-beta/pull/2112).

| Čisté pokusy, průměry v sekundách | D | G | Změna | Medián párové změny | G rychlejší |
|---|---:|---:|---:|---:|---:|
| S1W6 · Restart | 25,419 | 22,708 | −10,66 % | −10,80 % | 6/6 |
| S1W6 · Průchod | 53,806 | 50,947 | −5,31 % | −5,02 % | 5/6 |
| S1W6 · Další slot | 10,520 | 10,636 | +1,10 % | +3,88 % | 2/6 |
| S0W11 · Restart | 16,891 | 14,120 | −16,40 % | −15,77 % | 6/6 |
| S0W11 · Průchod | 38,676 | 34,603 | −10,53 % | −11,53 % | 6/6 |
| S0W11 · Další slot | 6,289 | 6,122 | −2,65 % | −1,93 % | 4/6 |

![Změny po dvojicích. Restart vždy zrychlil, další slot v obou směrech.](pairs.svg)

- **S1W6, 64 → 32 zápasů.** Restart v párech od −16,02 do −4,71 %. CPU rodiče 25,389 → 22,684 s, špička RSS 1 448,6 → 1 449,7 MiB. Celý průchod v jednom páru zpomalil o 0,19 %. Při měření od dokončení prvního Open vychází změna −5,47 %. Po započtení dalšího slotu a dalšího Save 64,841 → 62,084 s (−4,25 %).
- **S0W11, 32 → 16 zápasů.** Restart od −19,21 do −15,10 %. CPU rodiče 16,856 → 14,085 s, špička RSS 1 160,4 → 1 160,0 MiB. V okně je při restartu i předchozích 64 zápasů a jejich logy. Po odečtení startu a prvního Open zůstala změna průchodu −9,81 %. Po započtení dalšího slotu a dalšího Save 45,177 → 40,932 s (−9,40 %).
- **Co hlídat dál.** První slot vyšel v G průměrně o 2,19 % a 3,98 % delší. U dalšího slotu se znaménka liší mezi páry i mezi scénáři. U dalšího slotu S0W11 se do průměru promítl jeden pár s rozdílem −14,28 %. První Save trval 0,880 → 0,880 s a 0,271 → 0,261 s. Změnu výkonu simulace bez restartů z těchto dat nelze odvodit.

[Doplňkový rozklad](PROFILE.md#opakovaný-rozklad-po-čistém-měření) ve dvou samostatných blocích D/G/G/D ukázal, že `_decode_cp` kleslo z 12,762 na 10,815 s v S1W6 a z 11,054 na 8,885 s v S0W11. Samotné pomocné `json.loads` stálo průměrně 1,918 a 2,450 s. Přísná validace zůstává nejdražší částí. Uvnitř ní se pro 16 / 32 objektů se stejným obsahem rankingu počítá 48 / 96 otisků snapshotu a 64 / 128 otisků vazby. To je kandidát na samostatné měření. V této změně se jejich počet nesnížil.

Sledování [úplných sběrů paměti](PROFILE.md#jakou-část-času-zabírá-garbage-collector) navíc ukázalo, že čas příslušné funkce zahrnuje i automatickou práci Pythonu. V S0W11 se mezi dekódováním Tour a K‑24 v D uskutečnily dva úplné sběry a v G jeden. Vysvětlují 1,32 s z rozdílu 1,41 s v tomto úseku samostatné diagnostiky. Kód validace Tour zůstal stejný.

Všech 24 čistých pokusů a šest důkazních včetně S0W6 skončilo úspěšně. U platných dat žádná neshoda. Všechny pokusy jsou v archivu v původním pořadí, bez vyřazení, restartů workerů nebo převzetí jejich výpočtu rodičem.

| Revize po prvním a dalším Save | Produkční otisk checkpointu K‑24 | Kořen ledgeru L5 |
|---|---|---|
| S1W6 · g2-drive-002627 | `f867515482a6188e20df741ed07a60f7643d5c7523e04616fe0b579ccd5fcc4a` | `9c91112cbe5d2a2f22aca9c30ef26ffed72ba270db96d034712711aa0284f029` |
| S1W6 · g2-drive-002628 | `6932d1cb45e15cfede3dc617a4a880b8d6e3c6c3ebb39ad16bd7ebe4e66d6017` | `aaa57db0af5a66087bbade3cda9440f4dd26e627e2f9ce610ff6eeda159a2571` |
| S0W11 · g2-drive-000286 | `89bc8fa3a02191d91c260f560e4545c127b9ed08771e95c264105b2a732a009c` | `0eb1143f6de39e54b147e59610cf789f3d768bc588d3dd693c147b34e1c48304` |
| S0W11 · g2-drive-000287 | `3b8ca0dd88e31e23d078281c98f2a2d680035d6ff12c98c2be385935069352db` | `6f72a61b6abb34218ace861c4529093ddd2d9f0ace0c48ad7d0e46bf03596ed6` |

## Co se měřilo

- Každá řada má tři bloky D/G/G/D. Používáme poměr aritmetických průměrů `100 × (průměr G / průměr D − 1)`. Šest párových změn v každé řadě srovnává 2G s 1D a 3G se 4D v témže bloku. Uvádíme také medián těchto procent a počet rychlejších G. Záporná změna znamená nižší náklad. Při šesti párech na jediném stroji jde o popis těchto pokusů.
- [Ovladač](../../../scripts/experiment_gen2_restart.py) před každým pokusem kontroluje stejný commit, čistotu zdrojů, ovladačů i testů a SHA‑256 pracovní kopie. Pro každou variantu používá stejnou sadu voleb a mění jen `G2_CP_TAGGED` mezi 0 a 1. D má původní volání `_event_model(json.loads(text)).model_validate_json(text)` z #2096. Žádné E ani F.
- Jeden pokus používá dva nové interprety. První otevře L5, provede Preview a Execute pro `next-slot`, uloží revizi, zavře pool, runtime i SQLite a skončí. Druhý převezme stejný soubor bez WAL. Restart začíná těsně před sestavením ovladače ve druhém interpretu. Zahrnuje opožděné importy, založení poolu, spojení, sémantické Open a kontrolu připravenosti. `semantic` v JSONL je užší čas `_load_head`. Systémová cache souborů se nemaže.
- **Průchod** (`through_restart`) běží od spuštění prvního interpretu po dokončení otevření v druhém včetně obou startů, prvního slotu, Save a ukončení prvního procesu. Předchozí kopírování a kontrola vstupu jsou mimo čas. G je zapnuté na obou otevřeních. Vliv úvodního Open posuzujeme také podle doby od konce prvního otevření (`from_open`).
- **Další slot** (`next_slot`) měří celé volání `_Driver.step` včetně Preview, Execute a prvního použití nového poolu. Před ním ověříme SHA databáze po prvním Save, po návratu z otevření bez zápisu a bez obnovy draftu. Čas této kontroly není součástí žádného ze tří hlavních intervalů. Další Save uvádíme zvlášť. `incl_next` je součet průchodu, dalšího slotu a dalšího Save. `with_hash` je skutečný uplynulý čas až po druhý Save včetně mezilehlé kontroly SQLite.
- Čas je v sekundách. CPU měří proces rodiče. RSS v MiB je dosavadní maximum rodiče příslušného procesu, u dalšího slotu obsahuje i restart. V JSONL je `hwm_kib` v KiB a `worker_hwm_mb` je samostatný součet maxim workerů. Časy profilu a důkazních pokusů s kontrolou přenosu do průměrů nevstupují.

## Správnost a první odlišnost

Každému scénáři předchází dvojice 0‑1D a 0‑2G. Vedle obou velkých slotů je v [S0W6](partial.jsonl) již přijatý jeden zápas ze čtyř. Zbývající tři se odehrají před restartem a další dva po restartu. Všechny pokusy proběhly v oddělených kopiích.

1. Při důkazních průchodech pozorujeme skutečný JSON přenosu. Porovnáváme původní bajty vstupu s kompaktní serializací, seznam a pořadí ID, dělení mezi čtyři workery, vrácené bajty s přijatým zápasem a každý zápas včetně rally, timeline a staminy s D ve stejném místě. Přenosy se archivují jako délky a SHA‑256. Ověření bajt po bajtu se provádí v dočasném adresáři za běhu.
2. Sledujeme stav před operací, po přijetí a po Save. Čtveřice v JSONL je ID revize, kořen ledgeru, produkční otisk checkpointu K‑24 a otisk Tour. Kontroluje se také otisk Preview, požadavek a výsledek příkazu. Po restartu musí souhlasit uložená čtveřice i SHA‑256 SQLite. Při dalším Save se znovu porovnávají čtveřice, příkazy a logy. Celý SQLite soubor hashujeme po prvním Save.
3. Přes restart porovnáváme kompletní kanonickou událost z ledgeru s `u_text(event.model_dump(mode="json"))`. Pořadí klíčů vnořených slovníků se může při uložení změnit. Proto porovnáváme také bajty každého zápasu D/G samostatně před uložením a po načtení. V čistém měření je observer vypnutý a kontrola obsahu obou slotů běží až po druhém Save.
4. [Kontrolní skript](report.py) ověřuje i společné hodnoty proti původnímu D z [archivu #2112](https://github.com/Jasmetk0/squash-tour-beta/tree/e3bb760b2b995b64fde4ee72802fe038790b343d/docs/diagnostics/experiment_gen2_slot_parent). Bez externích souborů srovnává SHA‑256 této projekce. Parametr `--previous` zapíná přímé srovnání včetně obou vstupů do workerů, výsledků jednotlivých zápasů, obou kanonických událostí a stavů napříč restartem.

**První rozdíl vznikl až u úmyslně nejednoznačného vstupu.** [Regresní test](../../../tests/experiment_gen2/test_g2_k27.py) vloží do události druhý stejný klíč `schema_version`, přepočte digest, akumulátor okna, manifest, hlavičku i odkaz větve. D duplicitní klíč sloučí a stav přijme. G při K‑24 porovná znovu zakódovanou událost s ověřeným digestem blobu a před vrácením runtime vyhodí `G2IntegrityError`. Kontrola nepotřebuje další plnou serializaci. Ověření proběhne i u dřívějších událostí v živém okně, protože K‑24 na novém otevření začíná bez lokálního řetězce událostí.

G odmítá i protichůdné, escapované a vnořené duplicity. Testuje se zkrácený text, cizí tvar, chybějící či neznámý typ, nesprávný typ čísla, odebraný log, chybějící blob i poškozené komprimované tělo. Po návratu k původním datům následuje úspěšné načtení G, další slot, Save a načtení D. Samostatný skutečný turnaj ověřuje `calendar_followup_knockout.v6` se třemi zápasy. U všech verzí je otestovaná mapa povolených typů, pro každou starší verzi nemáme samostatnou databázi.

**Hranice kompatibility.** Zápis Save a schémata se nemění. Volitelné G vyžaduje kanonické bajty událostí v okně checkpointu. Odmítne i ručně přepsaný ekvivalentní nekanonický JSON, například s přidanou mezerou po přepočtení digestů. U chybného typu se může lišit třída chyby. Přísnější pravidlo je návrh omezený na L5. Změnu produkčního kontraktu by musel schválit vlastník. Vypnutím `G2_CP_TAGGED` se vrací dosavadní D bez migrace. Ověření uzavřené historie, jiných částí úložiště i sportovní pravidla zůstávají v původním rozsahu.

## Vstupy a opakování

Základ je [#2096](https://github.com/Jasmetk0/squash-tour-beta/pull/2096), větev `experiment/gen2-slot-ranking-compact-20261212`. Ověřený `buuk` při převzetí byl `ce1aea32c0be3caa0078559ba9a02e64388adbd5`. Žádný zásah do běžného enginu, produkčního Saved v2 nebo sdílených dat. Neproběhl celosezonní benchmark.

| Účel | Git SHA |
|---|---|
| Čisté D | `77ea3b7d5ae828e5d92f04505ee96d4d04e3b2db` |
| Příprava uložených dat a profil D nad nezměněným runtime | `9d1e97a32c83d0fa5aa92bef831d3081ce21890f` |
| Implementace a profil G | `f538d3223a09d33b4a10da510cc0eab020505257` |
| Ovladač D/G a důkaz částečného S0W6 | `1a28e4cf6e029f4d90c29dd0e36529a238914c8e` |
| Obě velké série, D a G, testy a další důkaz | `cfb5fbb34f178e91ed1175d3e7539c48539ab425` |

Linux 6.18.64 x86_64, glibc 2.41, AMD EPYC 9V45, kvóta 4 CPU, 16 GiB RAM. CPython 3.11.16, SQLite 3.53.1, Pydantic 2.13.5, pydantic-core 2.46.5 a SQLAlchemy 2.1.4. Na obou velkých vstupech je 1 040 hráčů, 16 Edic s pavoukem pro osm hráčů. Malý S0W6 má 32 hráčů, dvě Edice po čtyřech. Seed příkazu je 231, uložené konfigurace a semena Edic i zápasů se přebírají beze změny. Pokusy se spouštěly místně postupně na stejném stroji. Hlavní dvojice sérií proběhla 12. prosince 2026 mezi 15:06 a 15:35 UTC.

| SQLite | Bajtů | SHA‑256 |
|---|---:|---|
| S1W6 před 64, g2-drive-002626 | 1 615 810 560 | `91d56ec6813b292da949c08152e0cc44b50d5ad981765309d66dff659d7cecb3` |
| [S1W6 po 64](late-prep.jsonl) | 1 628 606 464 | `794a713cfd543c8fdff5122d5e2a82f4041d2b8ebcacd5b8e022be2cfd17a57a` |
| S0W11 před 32, g2-drive-000285 | 68 853 760 | `2b83873f56aea12e4f13d0b35a57dc8459519b32cc1ce9b94488360dceb5a41f` |
| [S0W11 po 32](semi-prep.jsonl) | 72 212 480 | `0c187a9457d484f00cb754ddec4e61fe8325de62115d7d0c08e73846900cfa66` |
| S0W6 částečný, g2-drive-000026 | 1 314 816 | `08ec1d0fc16b014e417a15ebc76d2e04ad63893d85ffb6cfb5f1a66dca85b15a` |

Původní SQLite jsou stejné soubory jako v [#2112](https://github.com/Jasmetk0/squash-tour-beta/pull/2112), viz [příprava #2106](https://github.com/Jasmetk0/squash-tour-beta/blob/ba30c99a920fd3a79820d32ef4aaef86bb7506eb/docs/diagnostics/experiment_gen2_slot_returns/README.md). Nejsou součástí Gitu. Pro přesné opakování nad stejnými bajty jsou nutné tyto vstupy. Celou kontrolu archivu lze provést bez nich.

V čistém checkoutu uvedeného SHA s aktivovaným prostředím a dosud neexistujícími cíli. Ovladače odstraňují zděděné příznaky enginu a používají `G2_L5=1 G2_SHARE=1 G2_INCR=1 G2_K27=1 G2_PARALLEL=4 G2_PARALLEL_TRANSFER=json G2_PARALLEL_INPUT=compact G2_SLOT_RANKING=1`. Změna mezi SHA se provádí mezi uzavřenými etapami. Profilované vstupy se připravují pouze jednou v D.

```bash
set -e
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
tmp=$(mktemp -d)
p=scripts/experiment_gen2_restart_profile.py
m=scripts/experiment_gen2_restart.py
# 9d1e97a32
for plan in late semi; do
  src=../slot-ready.l5
  if [ "$plan" = semi ]; then src=../ret-semi.l5; fi
  python "$p" "$plan" "$src" --target "$tmp/$plan.l5" > "../restart-$plan-prep.jsonl"
  for mode in spans calls; do
    python "$p" "$plan" "$tmp/$plan.l5" --mode "$mode" > "../restart-$plan-$mode.jsonl"
  done
done
# f538d3223
for plan in late semi; do
  for mode in spans calls; do
    python "$p" "$plan" "$tmp/$plan.l5" --mode "$mode" --tagged > "../restart-$plan-g-$mode.jsonl"
  done
done
# 1a28e4cf6
python "$m" partial ../ret-partial2.l5 --repeats 0 > ../restart-partial.jsonl
# cfb5fbb34
python "$m" late ../slot-ready.l5 --repeats 3 > ../restart-late.jsonl
python "$m" semi ../ret-semi.l5 --repeats 3 > ../restart-semi.jsonl
# Doplňkové profily restartu po skončení čisté série, stejný commit
p=scripts/experiment_gen2_restart_profile.py
for plan in late semi; do
  for i in 1 2; do
    for arm in 1D 2G 3G 4D; do
      printf '{"op":"start","label":"%s-%s","utc":"%s"}\n' "$i" "$arm" "$(date -u +%FT%TZ)"
      if [[ "$arm" = *G ]]; then
        python "$p" "$plan" "$tmp/$plan.l5" --mode spans --tagged
      else
        python "$p" "$plan" "$tmp/$plan.l5" --mode spans
      fi
    done
  done > "../restart-$plan-paired.jsonl"
done
```

SHA‑256 [profilovacího skriptu](../../../scripts/experiment_gen2_restart_profile.py) v D je `9ac75d9f903dc9440d1c2a03adb67855ddee984a5bf39c1f9dc70d190d0c380d`, v G `dfe23f37482af5b31960c3450c5f8488b6a3e36b7cd2b218c60b0c00374c2c67`. SHA‑256 ovladače měřené série je `bd6e51ac42a81627c73acb89c1758ccd50c4e7b0ef88e4a29581600d2a7ef23c`.

## Testy, audit a návrat k výchozímu nastavení

| Místní běh na `cfb5fbb34f178e91ed1175d3e7539c48539ab425` | Výsledek | Doba |
|---|---:|---:|
| [Gen II ve výchozím prostředí](pytest.txt) | 48 prošlo | 442,31 s |
| [Gen II s G2_CP_TAGGED=1](pytest-g.txt) | 48 prošlo | 439,73 s |

V obou případech byly vybrány všechny testy z `tests/experiment_gen2`. Žádný test nebyl vynechán. V každém běhu bylo 1 399 upozornění SQLAlchemy typu `SADeprecationWarning` na starší rozhraní `PoolEvents.reset`. Příznak se čte při vytvoření runtime. Testy rozlišující D a G ho uvnitř explicitně přepínají. Pomocné procesy, které záměrně čistí prostředí od `G2_*`, běží s vlastními hodnotami i ve druhém běhu. Proto je níže navíc samostatné srovnání obou nastavení v nových procesech.

- Tři nové [testy dekódování](../../../tests/experiment_gen2/test_g2_k27.py#L470) pokrývají výběr typu, nejednoznačnost, poškození i pokračování. Před měřením prošly první dva cíleně za 99,91 s a samostatný turnaj v6 za 3,71 s. V úplné sadě jsou i dva překrývající se Runy, historie, přehrání a skutečné procesy workerů.
- **Samostatný malý průchod D/G** používá stav před přechodem sezony ze stejné testovací fixture. [D](trace-d.jsonl) i [G](trace-g.jsonl) mají 64 bajtově shodných řádků. Celkem 25 příkazů včetně čtyř dalších slotů, čtyř Week Transition a jedné Season Transition, 21 Save a deset kontrol historie. Po rozvětvení se kontroluje izolace při pokračování, dvakrát Restore s otevřením a pokračováním. Ověření obou větví přehrálo 30 a 22 kroků. Při novém vytvoření fixture může vzniknout nové ID počáteční revize. Vždy se porovnávají kopie jediného vstupu.
- SHA‑256 vstupu `c68717b55ecf69bc67016e7fdedb3f327005669c599b03229f11e0f089c7fc10`, obou záznamů `632990536f013b866f412161fe81af7f0a3a83afe282d0c29267a5d68283bfb0`. Oba výsledné soubory SQLite bez WAL měly 2 338 816 B a SHA‑256 `888713d303c55037279e5cd31891856b6089fef0e6f2e2adeb7adfdaa051cae9`. Přímé porovnání `cmp` uspělo pro databáze i záznamy.
- Samostatná kontrola změny prověřila, kde se ověřuje digest načteného blobu, zda K‑24 projde každou událost otevřeného okna, zda nový adaptér neuchovává stav Runu a zda se neshoda projeví před vrácením runtime. Načítání v L5 začíná prázdným seznamem již zpracovaných událostí K‑24. `_remember` ukládá digest načtené události bez hotového textu. Každá proto projde kontrolou. Jedna sdílená instance adaptéru drží pouze schéma. Vlastní cache výsledků ani úprava tříd domény nepřibyla.
- [Přepočet archivu](report.py) prošel samostatně i s přímým porovnáním dat z #2112. Oba výpisy jsou shodné. Ruff, kompilace změněných souborů Pythonu a `git diff --check` prošly. [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48989386347) včetně [Backend PR critical](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48989386347/job/150680315028) a [SonarCloud](https://github.com/Jasmetk0/squash-tour-beta/runs/150680751100) na měřeném SHA uspěly. SonarCloud uvádí 0 nových nálezů. Úlohy pro frontend, World Package a čistě dokumentační kontrolu byly přeskočeny. Výsledky pokrývají tento experiment. Produkční přijetí a vydání zůstávají mimo rozsah.

Příkazy použité s aktivovaným prostředím v čistém checkoutu měřeného SHA a dočasným adresářem z přípravy. Při srovnání navazujícím na pytest používáme dvě dosud neexistující pracovní kopie.

```bash
set -e
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
GITHUB_EVENT_NAME=gen2_l5_acceptance python -m pytest tests/experiment_gen2 --durations=8 --tb=short -v --basetemp="$tmp/pytest" > ../restart-suite.log 2>&1
(
  export G2_L5=1 G2_SHARE=1 G2_INCR=1 G2_K27=1 G2_PARALLEL=4 G2_PARALLEL_TRANSFER=json G2_PARALLEL_INPUT=compact G2_SLOT_RANKING=1 G2_L5_PAGE=2
  source_db="$tmp/pytest/k270/before-season.sqlite"
  test ! -e "$source_db-wal"
  sha256sum "$source_db"
  for g in 0 1; do
    test ! -e "$tmp/trace-$g.l5"
    cp "$source_db" "$tmp/trace-$g.l5"
    cmp "$source_db" "$tmp/trace-$g.l5"
    G2_CP_TAGGED="$g" python scripts/experiment_gen2_k27_check.py trace "$tmp/trace-$g.l5" --weeks 1 --branches --audit > "../restart-trace-$g.jsonl"
    sha256sum "../restart-trace-$g.jsonl" "$tmp/trace-$g.l5"
  done
  python scripts/experiment_gen2_k27_check.py compare ../restart-trace-0.jsonl ../restart-trace-1.jsonl
  sha256sum "$source_db"
  cmp "$tmp/trace-0.l5" "$tmp/trace-1.l5"
  cmp ../restart-trace-0.jsonl ../restart-trace-1.jsonl
)
G2_CP_TAGGED=1 GITHUB_EVENT_NAME=gen2_l5_acceptance python -m pytest tests/experiment_gen2 --durations=8 --tb=short -v --basetemp="$tmp/pytest-g" > ../restart-suite-g.log 2>&1
# V konečném stromu s archivem
python docs/diagnostics/experiment_gen2_restart_decode/report.py
# Volitelně s checkoutem e3bb760b2b995b64fde4ee72802fe038790b343d v ../parent
python docs/diagnostics/experiment_gen2_restart_decode/report.py --previous ../parent/docs/diagnostics/experiment_gen2_slot_parent
```

## Uzavření #2112 a SonarCloud

[#2112](https://github.com/Jasmetk0/squash-tour-beta/pull/2112) bylo uzavřeno jako experiment. F zůstává pouze volitelnou možností `G2_SLOT_TEXT=1` na `e3bb760b2b995b64fde4ee72802fe038790b343d`. Bez merge. [SonarCloud Code Analysis 150670943122](https://github.com/Jasmetk0/squash-tour-beta/runs/150670943122) skončila **failure** na stejném SHA. Security Rating on New Code je **C**, požadováno alespoň **A**. GitHub Checks vrací [tři anotace](https://api.github.com/repos/Jasmetk0/squash-tour-beta/check-runs/150670943122/annotations) „Command Argument Injection via faulty LLM-supplied CLI arguments“.

- [experiment_gen2_parent_profile.py, series, ř. 233](https://github.com/Jasmetk0/squash-tour-beta/blob/e3bb760b2b995b64fde4ee72802fe038790b343d/scripts/experiment_gen2_parent_profile.py#L233) · `AaJqkdyEXRVGonqdmLxh` · subprocess.check_output
- [experiment_gen2_parent_profile.py, series, ř. 237](https://github.com/Jasmetk0/squash-tour-beta/blob/e3bb760b2b995b64fde4ee72802fe038790b343d/scripts/experiment_gen2_parent_profile.py#L237) · `AaJqkdyEXRVGonqdmLxi` · subprocess.run
- [experiment_gen2_slot_parent.py, invoke, ř. 166–167](https://github.com/Jasmetk0/squash-tour-beta/blob/e3bb760b2b995b64fde4ee72802fe038790b343d/scripts/experiment_gen2_slot_parent.py#L166-L167) · `AaJqlinI-s4q7tGWxrFO` · subprocess.run

Všechna tři místa spouštějí měřicí procesy s předávanými argumenty. Používají seznam argumentů a pevný interpret. Anotace se týkají předání parametrů. Neprokazují samy o sobě zneužitelnost. Přímý dotaz na SonarCloud API skončil na síťovém proxy HTTP 403. Stav, podmínka a konkrétní místa pocházejí z GitHub Checks. Nálezy ponechány viditelné, žádná výjimka ani změna měřeného kódu. Zelená Fast CI je samostatná kontrola.

V novém měřicím ovladači dostává podřízený Python pevné argumenty `-m experiment_gen2_restart --child`. Parametry pokusu čte ze standardního vstupu jako JSON. Příkazy Gitu mají také pevné argumenty. Nové měření obsahuje jen lokální diagnostiku nad stejnými experimentálními vstupy. Nepřidává závislost, nové externí zdroje, export dat nebo produktové oprávnění.
