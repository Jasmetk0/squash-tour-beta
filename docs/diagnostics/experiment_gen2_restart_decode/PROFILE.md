# Restart L5 v místě výběru a validace události

**EXPERIMENT — DO NOT MERGE** · [Výsledek čistého D/G/G/D](README.md)

Při sémantickém otevření L5 načte a ověří každý blob podle digestu. Teprve poté předá dekódované texty do [`_decode_cp`](../../../src/beta_engine/experiment_gen2/runtime_l5.py). V D volání `_event_model(json.loads(text)).model_validate_json(text)` sestaví úplný strom Pythonu kvůli jedinému klíči `schema_version`. Strom se hned uvolní. Následuje opětovné čtení stejného textu do přísných doménových modelů. Kód pro výběr typu sám trvá méně než dvě desetitisíciny sekundy za všechny události každého scénáře.

## Původní pořadí a ceny

[Časy S1W6](late-spans.jsonl) · [Časy S0W11](semi-spans.jsonl) · [Ovladač](../../../scripts/experiment_gen2_restart_profile.py)

První diagnostika postupně měří původní volání ve specializované podtřídě. Každý řádek události je jediný skutečný text v pořadí uloženého okna. Časy jsou v sekundách. Širší okno S0W11 obsahuje i dřívější čtvrtfinále se všemi logy.

| Vstup D | UTF‑8 B | json.loads | _event_model | Uvolnění stromu | Přísná validace |
|---|---:|---:|---:|---:|---:|
| S1W6 · týden | 7 631 613 | 0,37324 | 0,000027 | 0,00691 | 0,10777 |
| S1W6 · 64 zápasů | 73 611 427 | 1,07476 | 0,000047 | 0,08615 | 9,34487 |
| S0W11 · týden | 7 634 356 | 0,49887 | 0,000029 | 0,00774 | 0,14720 |
| S0W11 · 64 zápasů | 55 628 303 | 0,83369 | 0,000077 | 0,09171 | 4,79801 |
| S0W11 · 32 zápasů | 29 961 327 | 1,17248 | 0,000030 | 0,03633 | 3,12312 |

| Nepřekrývající se práce uvnitř _decode_cp | S1W6 s | CPU s | S0W11 s | CPU s |
|---|---:|---:|---:|---:|
| Přísné načtení kořene | 0,10762 | 0,10762 | 0,15421 | 0,15407 |
| Pomocné json.loads | 1,44800 | 1,44672 | 2,50504 | 2,49963 |
| Výběr typu | 0,00007 | 0,00007 | 0,00014 | 0,00014 |
| Uvolnění pomocného stromu | 0,09306 | 0,09306 | 0,13578 | 0,13528 |
| Přísná validace událostí | 9,45264 | 9,44969 | 8,06833 | 8,05104 |
| Zařazení do okna, konstrukce, kontrola identity a režie měření | 0,00048 | 0,00047 | 0,00113 | 0,00111 |
| **Celá _decode_cp** | **11,10187** | **11,09763** | **10,86462** | **10,84126** |

`_remember`, konstrukce checkpointu, jeho zděděný validátor `identity` (shoda Runu a větve s kořenem) i sestavení okna zůstávají. Samotné volání `identity` zabralo v obou případech 6,5 µs. Evidence událostí a přidání do seznamu trvaly dohromady 18,1 / 29,8 µs, konstrukce checkpointu 48,8 / 47,6 µs a evidence kořene se sestavením okna 8,7 / 8,2 µs. Poslední položka tabulky před součtem je zbytek po odečtení pěti dražších částí a zahrnuje i režii podtřídy.

**Horní mez z těchto průchodů** je 1,5411 s za přečtení a zahození 81 243 040 B vstupního JSON v S1W6 a 2,6410 s za 93 223 986 B v S0W11. Jde o 13,9 % a 24,3 % času `_decode_cp`, přibližně 7,0 % a 15,4 % celého profilovaného otevření při nulové ceně náhrady. Bajty označují texty, skutečná velikost dočasných objektů Pythonu z nich přímo neplyne.

Mimo `_decode_cp` se při otevření také ověřuje hlavička, akumulátory, segmenty a načtené bloby. Celkem bylo přečteno 344 / 133 blobů o 129 198 571 / 108 767 121 B po rozbalení. Samostatné časy `_decode_tour` byly 5,773 / 0,312 s, validace Tour 0,046 / 1,431 s a K‑24 1,150 / 1,760 s. K‑24 znovu sestaví kanonické texty pro SHA checkpointu. První měřené otevření bylo 22,084 / 17,120 s. Měření začíná po importech při vytváření spojení a končí návratem z `open(semantic=True)`. Nezahrnuje žádný další slot.

## Co se opakuje uvnitř přísné validace

[Volání D S1W6](late-calls.jsonl) · [D S0W11](semi-calls.jsonl) · [G S1W6](late-g-calls.jsonl) · [G S0W11](semi-g-calls.jsonl)

Druhá diagnostika používá `cProfile.Profile.runcall` přímo nad původní metodou v novém procesu. Výsledek patří jinému průchodu, včetně režie profilování. Tabulka pro D uvádí vlastní čas funkce bez profilovaných potomků a čas včetně všech vnořených volání. Řádky se překrývají, nelze je sčítat.

| Funkce | S1W6 počet | vlastní s | celkem s | S0W11 počet | vlastní s | celkem s |
|---|---:|---:|---:|---:|---:|---:|
| _decode_cp | 1 | 0,0949 | 12,2637 | 1 | 0,1208 | 11,5905 |
| json.loads | 2 | <0,0001 | 1,7454 | 3 | <0,0001 | 2,3994 |
| Pydantic SchemaValidator.validate_json včetně vnořených | 131 | 2,7033 | 10,4158 | 260 | 1,4855 | 9,0588 |
| Převod modelů to_python | 17 064 | 3,0474 | 3,1211 | 28 468 | 2,4470 | 2,5682 |
| JSONEncoder.iterencode | 15 609 | 2,0717 | 2,0717 | 25 717 | 0,9773 | 0,9773 |
| CalendarEditionAuthority.validate_sources | 16 | 0,0006 | 2,6690 | 32 | 0,0006 | 0,5057 |
| CalendarOfficialRankingSnapshot.validate_snapshot | 16 | 0,0467 | 0,4743 | 32 | 0,0152 | 0,1237 |
| Výpočet otisku rankingu | 48 | 0,0134 | 1,1929 | 96 | 0,0037 | 0,1553 |
| Výpočet otisku vazby rankingu | 64 | 0,0261 | 1,6822 | 128 | 0,0058 | 0,3882 |
| GlobalSlot.canonical_evidence | 1 | 0,0001 | 1,3137 | 2 | 0,0002 | 1,3087 |
| Ověření události rally | 3 051 | 0,0450 | 1,2784 | 5 002 | 0,4797 | 2,8832 |
| Ověření přechodu rally | 14 637 | 0,0357 | 0,0498 | 24 351 | 0,0629 | 0,0865 |
| Ověření přechodu staminy | 6 038 | 0,0547 | 0,3002 | 9 908 | 0,0951 | 0,5444 |

- V S1W6 přísné načtení vytvořilo 16 objektů rankingu. Všechny mají stejný serializovaný obsah, celkem 25 803 968 B. V S0W11 má každý z obou slotů 16 takových objektů, opět jediný otisk obsahu napříč oběma sloty, celkem 6 382 336 B. Měřeno až po otevření, bez ovlivnění časů. Počty přímých volání `model_validate_json` z `_decode_cp` jsou 2 a 3. Vnořené validace reprezentují další práci.
- Ze záznamů volajících vychází na vazbu jeden výpočet otisku rankingu při sestavení vstupního pole a dva při sestavení podkladů losu. Otisk samotné vazby se počítá ještě jednou při kontrole vstupů slotu. Stejný obsah rankingu nedokazuje stejnost celé vazby Edice. Při hodnocení dalšího kroku by bylo možné samostatně změřit lokální memoizaci čistých otisků stejného objektu. V G se toto chování nemění.
- Počet `validate_event` se rovná součtu délek všech rally logů v okně. Počty kontrol Edic, rankingů, otisků, rally a staminy jsou v G stejné jako v D. Ověření řetězců rally i staminy proběhlo vždy pro všech 64 / 96 zápasů. Kontrola otisků událostí časové osy proběhla 6 038 / 9 908krát. Dřívější čtvrtfinále při restartu S0W11 patří do platného okna. Jeho vynecháním bychom přišli o kontrolu dřívějších dat.

## Jediná varianta G

Naměřená pomocná materializace vstupu je společná oběma typům slotů. Opakované otisky rankingu jsou výrazně dražší u S1W6. Proto byl pro jediný experiment zvolen výběr typu během validace.

Při `G2_CP_TAGGED=1` používá [L5Runtime](../../../src/beta_engine/experiment_gen2/runtime_l5.py) diskriminovanou unii Pydantic podle `schema_version`. Ve sdílené paměti zůstává jedině přeložené schéma. Povolené větve jsou GlobalSlot v1 až v4, CalendarNativeSportingWeek v1 a CalendarFollowupKnockout v1 až v6. Vstupem je celý původní text. Není zapotřebí odhad typu z podřetězce ani dodatečné pole v uložených datech. Původní modely a jejich vnořené validátory zůstávají. V profilovaném G už `_decode_cp` nevolá standardní `json.loads`.

Samotná validace JSON může sloučit opakované názvy. Při otevření proto G v již existujícím kroku K‑24 ověřuje také SHA‑256 kanonicky znovu sestavené události proti ověřenému digestu původního blobu. Stav s nejednoznačným textem se nedostane k volajícímu. Tato kontrola přidává práci mimo `_decode_cp`. Přísnější podmínku pro dříve tolerované nekanonické vstupy popisuje [report](README.md).

| Samostatný profil G | S1W6 | S0W11 |
|---|---:|---:|
| Sestavení schématu | 0,0045 s | 0,0042 s |
| Výběr a přísné načtení všech událostí | 11,1725 s | 8,8135 s |
| Celá _decode_cp | 11,2859 s | 8,9442 s |
| K‑24 včetně ověření digestů | 1,3857 s | 1,8500 s |
| Celé otevření v profilu | 23,5505 s | 14,2812 s |
| Max. RSS po _decode_cp, D → G | 1096,9 → 1098,0 MiB | 990,3 → 990,2 MiB |

[Časy G S1W6](late-g-spans.jsonl) a [G S0W11](semi-g-spans.jsonl) potvrzují, že odstraněný čas nelze celý odečíst od doby načtení. Vliv alokací, GC, průchodu validátorem a okamžitého zatížení se v jednotlivých vzorcích nedá oddělit. Rozhodující jsou opakované čisté pokusy.

Archiv `spans` obsahuje monotónní start `at`, uplynulý čas `wall` a CPU rodiče v sekundách, `hwm_kib` je špička RSS procesu do konce úseku. Uvnitř `calls` je pro každou funkci uveden celkový a primitivní počet volání, vlastní a včetně potomků měřený čas a přímí volající se stejnými údaji. Ukládají se funkce s alespoň 2 ms včetně potomků nebo 1 ms vlastního času a hrany od 2 ms. Sestavení této tabulky je uvnitř diagnostické obálky `decode_cp` v režimu `calls`. Pro vlastní čas původní funkce slouží přímo záznam cProfile.

## Opakovaný rozklad po čistém měření

Jednotlivý profil S1W6 vyšel v G pomaleji, zatímco všech šest párů čistého restartu vyšlo v G rychleji. Proto po uzavření čistého měření proběhly samostatně další dva bloky D/G/G/D na každém z uložených stavů, opět každý v novém procesu. Používají diagnostickou podtřídu v režimu `spans` na `cfb5fbb34f178e91ed1175d3e7539c48539ab425`. Vstupem je stejný post-Save připravený v D. Soubory [S1W6](late-paired.jsonl) a [S0W11](semi-paired.jsonl) obsahují i první D každé řady včetně nejpomalejšího vzorku. Všechny pokusy se započítávají.

| Průměr v sekundách | S1W6 D | S1W6 G | S0W11 D | S0W11 G |
|---|---:|---:|---:|---:|
| Samostatné json.loads | 1,9178 | 0 | 2,4495 | 0 |
| Výběr typu a uvolnění stromu mimo validaci | 0,0969 | 0 | 0,1328 | 0 |
| Přísná validace událostí včetně sestavení adaptéru v G | 10,6378 | 10,7062 | 8,3057 | 8,7674 |
| Kořen a zbývající práce v _decode_cp | 0,1096 | 0,1084 | 0,1656 | 0,1180 |
| **Celá _decode_cp** | **12,7621** | **10,8146** | **11,0537** | **8,8854** |
| K‑24 včetně nové kontroly v G | 1,4810 | 1,4836 | 1,7789 | 1,8259 |
| Zbytek otevírání mimo _decode_cp a K‑24 | 10,2152 | 10,0217 | 4,7472 | 3,3141 |
| **Celé profilované otevření** | **24,4583** | **22,3199** | **17,5798** | **14,0254** |

V S1W6 se zkrátilo `_decode_cp` o 1,9475 s (−15,26 %), v S0W11 o 2,1683 s (−19,62 %). Všech osm párů má stejné znaménko. Mediány párových změn jsou −12,92 % a −17,86 %. V G samotná přísná validace včetně výběru typu vyšla v průměru o 0,0684 a 0,4617 s dráž. Změny K‑24 činily +0,0026 a +0,0469 s. Změřený přínos dekódování proto nelze zaměnit ani za celý čas pomocného stromu, ani za změnu celkové doby restartu.

Za hranicí checkpointu se v S0W11 změnil čas `_validate_tour` z 1,4956 na 0,0058 s, přestože ověření Tour zůstalo v obou větvích stejné. Níže je samostatná kontrola časování garbage collectoru. Časy profilu mají užší hranice než restart v ovladači, používají zvláštní podtřídu a jinou historii alokací. Každý rozdíl proto hodnotíme uvnitř příslušné série.

## Jakou část času zabírá garbage collector

Po dvou blocích s časovými úseky následoval jeden samostatný D/G/G/D na každém post-Save se [záznamem intervalů GC generace 2](observe_gc.py). Jde o časové značky z `gc.callbacks` v jednorázovém diagnostickém procesu. Měření zachovává automatickou správu paměti s prahy 700, 10, 10. Pozorovatel sběr nevyvolává a při ukončení se odstraní. Intervaly GC se překrývají s měřenými částmi. Do časů se znovu nepřičítají.

| Průměr dvou pozorování v sekundách | S1W6 D | S1W6 G | S0W11 D | S0W11 G |
|---|---:|---:|---:|---:|
| Pomocné json.loads | 1,9570 | 0 | 2,4429 | 0 |
| Z toho GC generace 2 | 1,2300 | 0 | 1,8526 | 0 |
| Celá _decode_cp | 13,0154 | 11,2052 | 10,9946 | 8,9662 |
| Z toho GC generace 2 | 7,1718 | 6,1478 | 6,6612 | 5,4588 |
| Zbývající čas _decode_cp | 5,8436 | 5,0574 | 4,3335 | 3,5074 |
| Mezi koncem _decode_tour a začátkem K‑24 | 1,8767 | 1,8739 | 3,3706 | 1,9615 |
| Počet úplných sběrů v tomto úseku | 1 | 1 | 2 | 1 |
| Trvání těchto sběrů | 1,4615 | 1,4391 | 2,8495 | 1,5268 |
| Zbývající čas úseku | 0,4153 | 0,4348 | 0,5212 | 0,4346 |

**S0W11.** V původní sérii bez pozorovatele trval celý úsek mezi dekódováním Tour a K‑24 v D 3,3294 s a v G 1,9658 s. S pozorovatelem zůstává podobný rozdíl. V obou D připadají na daný úsek dva úplné sběry, v obou G jeden. Rozdíl součtů intervalů GC činí 1,3226 s z 1,4092 s (94 %). Samotná `_validate_tour` s pozorovatelem trvala 0,0054 / 0,0077 s. Okamžik sběru je citlivý i na alokace diagnostiky. Nelze připsat předchozích 1,49 s změně algoritmu kontrol Tour ani zpětně určit okamžik GC v nepozorovaném procesu.

**S1W6.** Ve stejném úseku mají obě varianty po jednom sběru. Rozdíl v čase `_decode_cp` při sledování GC dosáhl 1,8102 s, z toho 1,0240 s připadá na rozdíl času úplných sběrů. U S0W11 je to 1,2024 s z 2,0284 s. Zbývající čas obsahuje i sběry mladších generací. Úspora plyne i ze změny alokací při práci s velkým množstvím objektů. Nelze ji předpovídat jen z počtu bajtů JSON ani přenést na jiné verze Pythonu bez měření.

[Surové intervaly S0W11](semi-gc.jsonl) · [Surové intervaly S1W6](late-gc.jsonl) · [Výpočet překryvů](report.py)

V čistém checkoutu měřeného commitu, s `PYTHONPATH`, `PYTHONHASHSEED` a stejným `tmp` jako v [reprodukci](README.md#vstupy-a-opakování), se v uvedeném umístění použije kopie diagnostického skriptu z tohoto archivu. Jeho SHA‑256 je `089dce5005aba18702972a07ad7eca965c146147127c1d562932ba036631a646` a zaznamenává se u každého průchodu.

```bash
set -e
p=docs/diagnostics/experiment_gen2_restart_decode/observe_gc.py
for plan in semi late; do
  for arm in 1D 2G 3G 4D; do
    printf '{"op":"start","label":"%s-%s","utc":"%s"}\n' "1" "$arm" "$(date -u +%FT%TZ)"
    if [[ "$arm" = *G ]]; then
      python "$p" "$plan" "$tmp/$plan.l5" --mode spans --tagged
    else
      python "$p" "$plan" "$tmp/$plan.l5" --mode spans
    fi
  done > "../restart-$plan-gc.jsonl"
done
```
