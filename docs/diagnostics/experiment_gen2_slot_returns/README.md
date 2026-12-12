# Gen II‑L5 · kdy dekódovat výsledky workerů

**EXPERIMENT — DO NOT MERGE** · [Draft #2106](https://github.com/Jasmetk0/squash-tour-beta/pull/2106)

**Ponechat D jako výchozí.** Rodič v D skutečně čeká na poslední dávku, teprve poté načítá JSON do přísně validovaných modelů. V pozdním slotu se dá překrýt jen asi půl sekundy. Varianta E začíná už po doručení první dávky. V obou párech pozdního slotu tím ušetřila přibližně 0,24 s, ale měření celého průchodu včetně Save a restartu nedoložilo úsporu ani na jednom typu slotu. E zůstává jediným vypínatelným experimentem.

| Změna E proti D | Slot | Včetně Save a restartu | CPU rodiče při slotu | Špička RSS při slotu |
|---|---:|---:|---:|---:|
| S1W6 čtvrtfinále | −1,41 % | +0,85 % | +2,81 % | +30,3 MiB |
| S0W11 semifinále | −5,24 % | +0,41 % | +1,49 % | −14,2 MiB |

Rozdíly okolo jednoho procenta při dvou párech nestačí k tvrzení, že E zhoršuje restart. Držení menšího počtu surových dávek samo nezaručuje nižší celkovou paměť. Pro další práci má smysl odděleně profilovat cenu vytváření a validace modelů s úplnými rally logy. Produkční formát a kontroly integrity zůstávají zachované. Tato data nezdůvodňují dlouhý sezonní test pouze kvůli E.

## Čisté párové srovnání

V S1W6 se přeneslo stejných 8 945 652 B vstupů a 45 396 774 B odpovědí v každém pokusu. V S0W11 to bylo 8 282 484 B vstupů a 24 523 905 B odpovědí. Obě varianty v obou scénářích používaly 1 040 hráčů, 16 Edic po osmi účastnících a čtyři workery. Po úvodním D/E s kontrolou úplných bajtů následovaly vždy čtyři samostatné měřené pokusy D/E/E/D. Žádné pády, opakování ani náhradní výpočty v měřených pokusech.

| Scénář | Pool | Slot | Save | Open | Restart | Celkem | CPU slot | RSS při slotu | RSS workerů | RSS po restartu |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 64 zápasů D | 6,349 | 16,785 | 0,886 | 10,032 | 24,746 | 54,575 | 14,324 | 1151,6 | 458,5 | 1449,5 |
| 64 zápasů E | 6,057 | 16,548 | 0,893 | 10,041 | 25,414 | 55,041 | 14,727 | 1182,0 | 459,0 | 1449,3 |
| 32 zápasů D | 3,476 | 6,797 | 0,261 | 11,882 | 18,405 | 40,139 | 5,126 | 1065,3 | 414,0 | 1160,5 |
| 32 zápasů E | 2,926 | 6,440 | 0,264 | 12,476 | 18,273 | 40,304 | 5,202 | 1051,1 | 414,0 | 1160,3 |

Aritmetické průměry dvou pokusů, časy v sekundách a špičky RSS v MiB. Pool měří `SlotPool.compute` včetně startu workerů, přenosu a dekódování. Je součástí času slotu (Preview + Execute). Celkem je čas od spuštění prvního Pythonu do plného sémantického otevření po Save v novém interpretovi. Zahrnuje ukončení prvního poolu a procesu i oba starty. Kopie SQLite a její kontrolní součet jsou mimo čas. CPU slot je procesní čas rodiče. RSS rodiče a součet maxim workerů jsou oddělené. Po restartu je uvedeno maximum nového rodiče do otevření. V pokračování se pak odehraje další slot a provede Save. `through_next` zahrnuje i ověřování bajtů a ukončení druhého procesu, proto nevstupuje do srovnání doby restartu.

- **[S1W6, čtvrtfinále](late.jsonl)**. Pool byl v obou párech kratší o 5,29 % a 3,92 %. Slot byl kratší o 1,44 % a 1,39 %. Celý průchod do restartu byl v prvním páru o 0,11 % kratší a v druhém o 1,79 % delší. Průměrné CPU rodiče během slotu vzrostlo o 2,81 % a jeho špička RSS o 30,3 MiB. Výsledek potvrzuje omezení živých textů v profilu, avšak nezaručuje snížení špičky celého procesu.
- **[S0W11, semifinále](semi.jsonl)**. První pár ukázal o 3,43 % delší slot v E, druhý o 12,99 % kratší. Druhá D měla pomalejší pool (3,842 proti 3,110 s). Samotný průměr −5,24 % by zakryl rozptyl. Průměrné CPU slotu vzrostlo o 1,49 %, RSS rodiče kleslo o 14,2 MiB. Čas včetně restartu vzrostl o 0,41 %.
- D a E souhlasí po každém Save, po novém otevření i v dalším kole. Čtvrtfinálový checkpoint S1W6 je `f867515482a6188e20df741ed07a60f7643d5c7523e04616fe0b579ccd5fcc4a` a kořen `9c91112cbe5d2a2f22aca9c30ef26ffed72ba270db96d034712711aa0284f029`. Po 32 dalších zápasech je kořen `aaa57db0af5a66087bbade3cda9440f4dd26e627e2f9ce610ff6eeda159a2571`. Kořeny S0W11 po 32 a dalších 16 zápasech jsou `0eb1143f6de39e54b147e59610cf789f3d768bc588d3dd693c147b34e1c48304` a `6f72a61b6abb34218ace861c4529093ddd2d9f0ace0c48ad7d0e46bf03596ed6`.

### Doplňková kontrola bez startu poolu

[Čtyři samostatné procesy](warm.jsonl) dostaly opět D/E/E/D nad stejným pozdním slotem. V každém jeden zahřívací a tři měřené průchody `SlotPool.accept_slot` nad totožným zmrazeným Preview a výchozím checkpointem bez zápisu do ledgeru. Před měřením proběhne úklid GC, po měření porovnání všech výsledků a kontrola nezměněné hlavy. Průměry skupin 5,564 / 5,382 / 5,181 / 5,549 s. Souhrn D 5,556 s, E 5,282 s (−4,94 %). CPU rodiče vzrostlo z 3,823 na 4,025 s (+5,27 %). Opakování uvnitř jednoho procesu sdílejí pool. Nezapočítávají se do hlavního měření.

[Ovladač](warm.py) používá archiv hlavního měření pro porovnání výsledků. Spusťte z konečného stromu se stejnými `src` a `scripts` jako v měřeném SHA.

```bash
PYTHONHASHSEED=0 PYTHONPATH="$PWD/src:$PWD/scripts:$PWD" python docs/diagnostics/experiment_gen2_slot_returns/warm.py ../slot-ready.l5 > ../ret-warm.jsonl
```

## Co leží na kritické cestě

![Časová osa skutečných dávek ve stejném pozdním slotu](timeline.svg)

[Diagnostika D](life-batch.jsonl) a [diagnostika E](life-ready.jsonl) mají vlastní režii. Časy níže patří těmto dvěma vzorkům a jsou v sekundách. Hodiny rodiče a workerů běží na stejném stroji. Každý úsek rodiče se započítá právě jednou. CPU rodiče zahrnuje i jeho vlákna.

| Úsek rodiče | D čas | D CPU | E čas | E CPU |
|---|---:|---:|---:|---:|
| Odeslání a čekání mimo dekódování | 2,5031 | 0,2176 | 1,9952 | 0,1238 |
| Přísné načtení výsledků | 3,5260 | 3,5253 | 3,7167 | 3,7364 |
| Příprava poolu a další režie včetně vstupu | 0,0161 | 0,0161 | 0,0118 | 0,0118 |
| Předání do doménového accept_slot a přijetí | 0,00054 | 0,00054 | 0,00049 | 0,00049 |
| Zbytek Preview a Execute mimo tuto cestu | 10,2392 | 10,2288 | 10,8054 | 10,7900 |
| **Slot celkem** | **16,2849** | **13,9883** | **16,5296** | **14,6623** |

D čeká na poslední odpověď, potom dekóduje 64 zápasů. V D je přepočet bajtů v režii (0,0016 s), v E probíhá při dekódování. Odeslání a čekání obsahuje také start poolu. U E se odečítají všechny intervaly dekódování, takže se souběžná práce nesčítá.

| Úsek ve čtyřech workerech | D CPU celkem | E CPU celkem |
|---|---:|---:|
| RNG a MatchEngine.simulate | 4,306 | 4,023 |
| Ostatní části calculate_match včetně sestavení a validace výsledku | 1,081 | 0,981 |
| Serializace JSON výsledků | 0,220 | 0,188 |
| Včetně načtení vstupů a režie uvnitř workerů | 6,474 | 6,042 |

Diagnostika používá lokální kopii kódu `calculate_match` se soukromým slovníkem jmen. Pouze měří původní volání `_simulate_slot_match`. Worker nemá replay cache. Do modulů ani modelů se nezapisuje. Každá dávka má 16 skutečných výpočtů. CPU workerů je samostatný součet, jeho přičtení k času rodiče by výsledek zkreslilo.

**D, poslední odpověď.** Z 2,503 s do konce sběru připadlo 0,599 s na start a cestu k workeru, 0,191 s na načtení vstupu, 1,236 s na MatchEngine, 0,309 s na zbytek výpočtu, 0,063 s na zápis JSON, 0,028 s na ostatní práci smyčky a 0,077 s od dokončení do oznámení příjmu. Ostatní dávky se s touto cestou překrývaly. První odpověď byla připravena o **0,531 s** před poslední. To je prostor pro překrytí při nezměněném průběhu přenosu, i když striktní dekódování trvalo 3,526 s.

**E, poslední odpověď.** Poslední worker skončil 2,333 s po začátku odesílání. Jeho odpověď se v rodiči ohlásila až po dalších 1,970 s. Tento interval se překrýval s načítáním předchozích dávek. Zahrnuje balení výsledku do fronty, IPC, příjem a plánování vlákna až do callbacku Future. Pouhé časové značky neurčují dílčí cenu kopírování ani příčinu pozdního naplánování. Rozestup 2,376 s mezi příjmy první a poslední dávky v E nelze vykládat jako ušetřený čas.

### Paměť a kopie

- V D po sběru drží rodič 64 různých textů (45 396 774 B UTF‑8). Seznamy Future a slovník při převzetí odkazují na stejné řetězce. Na konci dekódování vedle nich existuje všech 64 přijatých modelů. V E slabé reference sledují uvolnění každého seznamu. V tomto vzorku byla současně živá nejvýše jedna doručená dávka, tedy **16 textů a nejvýše 13 017 756 B**. Čtyři Future mohou skončit i současně, takže obecnou horní mez na jednu dávku tento experiment nezaručuje.
- RSS rodiče v D bylo 698,8 MiB při vstupu do poolu, 758,1 MiB před dekódováním a 978,7 MiB po něm. V E byly odpovídající hodnoty 698,8 / 721,5 / 952,0 MiB. Špička celého kroku činila 1 205,3 / 1 179,7 MiB. Zmenšení živého slovníku se do RSS nepromítá jedna ku jedné.
- U workeru se snímkuje RSS při vstupu (asi 60,3 MiB), po načtení vstupu (93,4 MiB), na hranicích volání MatchEngine a serializace (maxima podle dávky 102,1–106,9 MiB) a na konci smyčky. Jeden worker sestavuje až 16 řetězců a drží model právě zpracovávaného zápasu, při výměně i předchozí model. Součet VmHWM živých workerů po přenosu činil 460 MiB v obou profilech. Špičky jednotlivých procesů nemusejí nastat současně.
- Počty zahrnují objekty viditelné aplikaci. Dočasné kopie uvnitř serializátoru, OS a IPC nejsou samostatně pozorovatelné. Snímky RSS uvnitř workeru neoddělují alokace uvnitř jednoho volání. Čítače přenosu zahrnují UTF‑8 texty vstupů a odpovědí, bez obálky IPC.

## Co bylo ověřeno

[Zadání Worku](https://github.com/Jasmetk0/squash-tour-beta/pull/2096#issuecomment-7651509590) se týká návratu výsledků. Zkontrolovány aktuální vzdálené větve, novější PR, procesy na stroji a běhy na SHA #2096. Při převzetí neběželo zdejší A/C/D přes sezonu. Další dlouhý sezonní test jsem nespouštěl. Ověřen `buuk` `e3bddaf57ad44ecbe6836d25d87809dd7f4e63f9` (#2104), AGENTS.md, Master §§31.41 a 36 a politika pre-alpha. Podklady tvoří [L5 a §9 předání #2031](../EXPERIMENT_GEN2_PHASE8_BOUNDED_SIMULATION_20261210.md), [compact #2046](https://github.com/Jasmetk0/squash-tour-beta/pull/2046) a [matice #2096](../experiment_gen2_slot_matrix/README.md).

- Základ #2096 `77ea3b7d5ae828e5d92f04505ee96d4d04e3b2db`. Obě varianty v měření používají jediný strom `0204a1223a40f356238dca708c7b4cf1b5cf2dba`. [Ovladač](../../../scripts/experiment_gen2_slot_returns.py) má SHA‑256 `be413d06e14685b49b4c46711c41e79f793905bcf11f5c135b2e0d615c559f38`.
- D používá původní příjem celého slotu. E přepíná jen `G2_PARALLEL_DECODE=ready`. [SlotPool](../../../src/beta_engine/experiment_gen2/parallel_slots.py) v rodiči vyzvedává hotové dávky přes `as_completed`, odebere referenci na Future a přísně načte každou odpověď přes `CalendarContinuationMatch.model_validate_json`. Kontroluje i přesnou posloupnost doručených ID a soulad ID uvnitř výsledku. Po každé dávce pustí její texty. Výsledky předává ve stejném pořadí odeslání a opakování jako D. Produkční `accept_slot` nadále určuje konečné pořadí. Při pádu se opakují jen nedoručené dávky. Chybná data nejsou pádem workeru a nezpůsobí náhradní výpočet.
- Pokud je nastaven `SlotPool.observer`, i E zachová volání původní cesty D. Observer musí dostat jednou celý slovník surových výsledků v přesném pořadí před validací. Proto by přímé zapnutí E ve starém měřiči #2096 neměřilo průběžné načítání. E nepřijme nastavení pickle. Výchozí režim zůstává `batch`. Beze změny v produkčním runtime, sportu, Save nebo výpočtu otisků. Žádné globální přepisování funkcí či tříd v tomto přírůstku.
- [Cílené testy](../../../tests/experiment_gen2/test_g2_slot_returns.py) připravují skutečný slot přes HTTP/SQLite. Na známých odpovědích kontrolují neplatný JSON, chybějící rally log, duplicitu, vynechané a cizí ID, záměnu platného těla, obrácené dokončení, uvolnění Future a předání observeru. Při zkoušce pádu ve skutečném poolu druhý worker ukončí svůj proces teprve po potvrzeném dekódování první dávky. Na částečném slotu se porovnává úspěšný retry i vyčerpání pokusů s náhradním výpočtem jediného chybějícího zápasu, včetně čítačů, bajtů a úplného sekvenčního výsledku.

### První rozdíl a oprava měření

První kontrola na `250093d3441c8559e22eed619e5ce315b25b6eb5` skončila [před měřením](partial.jsonl) na [rozdílu v D po restartu](first-difference.txt). Při [reprodukci](reproduction.txt) se na pozici 3361 od nuly v `s0w6-0:sf2` prohodilo pořadí dvou klíčů v `result.sets_won`. SHA‑256 odpovědi začíná `20cd7ac0`, po otevření `e141aad2`. Všechna skóre a hodnoty obou JSON jsou shodné. L5 používá pro události `u_text` se seřazenými klíči. Původní porovnání zaměnilo aktuální pořadí slovníku v objektu za součást formátu Save.

Opraven byl výhradně měřič. V režimu proof zachytí skutečné vstupy i kompletní odpovědi před validací bez observeru. Každý text musí být přímo shodný s přijatým zápasem a jeho bajty musejí být totožné v D a E včetně logů. Samostatně vyžaduje i přesně stejné bajty D a E po otevření a v pokračování. Přes hranici Save → restart kontroluje úplné kanonické hodnoty přes `u_text`, pořadí zápasů, revizi, kořen ledgeru, checkpoint i Tour. Vstupy zůstaly stejné. [Původní](prep-partial.jsonl) a [opakovaná](prep-partial2.jsonl) příprava částečného slotu daly stejnou SHA‑256 SQLite. Při [opakování](partial2.jsonl) byl předem přijat jeden zápas, přes pool se dokončily zbývající tři a po restartu dvě finále.

## Vstupy a příkazy

Linux x86_64, AMD EPYC 9V45, kvóta 4 CPU, 16 GiB RAM. CPython 3.11.16, SQLite 3.53.1, Pydantic 2.13.5, pydantic-core 2.46.5 a SQLAlchemy 2.1.4. Nové procesy, sériové pokusy bez souběžného velkého benchmarku. Všechny pokusy používaly čtyři workery, K‑27, sdílený ranking, compact a JSON. Seed příkazu 231, semena zápasů a Edic jsou součástí ověřených vstupů.

| Scénář | Bajtů | SHA‑256 SQLite |
|---|---:|---|
| S1W6 čtvrtfinále, g2-drive-002626 | 1 615 810 560 | `91d56ec6813b292da949c08152e0cc44b50d5ad981765309d66dff659d7cecb3` |
| S0W11 semifinále, g2-drive-000285 | 68 853 760 | `2b83873f56aea12e4f13d0b35a57dc8459519b32cc1ce9b94488360dceb5a41f` |
| S0W6 částečný, g2-drive-000026 | 1 314 816 | `08ec1d0fc16b014e417a15ebc76d2e04ad63893d85ffb6cfb5f1a66dca85b15a` |

Použijte původní [vstupy #2096](../experiment_gen2_slot_matrix/README.md) pod stejnými názvy v nadřazeném adresáři. Ze vstupu W11 ovladač nejdřív připraví 16 Edic a odehraje úvodní čtvrtfinále ([příprava](prep-semi.jsonl)). Jeden zdrojový soubor na scénář bez WAL. Ovladač vytváří dočasné kopie a v každém pokusu ověří hash. Databáze a plné texty se do repozitáře neukládají. Při sestavení vstupů od začátku zaznamenejte skutečné SHA nové sady a zachovejte stejné bajty pro všechny čtyři pokusy.

Na čistém měřeném SHA s aktivovaným prostředím a prázdnými výstupními cestami spusťte následující příkazy. Ovladač před spuštěním potomků nastaví prostředí automaticky a zruší zděděné příznaky enginu.

```bash
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
set -e
m=scripts/experiment_gen2_slot_returns.py
python "$m" partial ../small/test.l5 --prepare ../ret-partial2.l5 > ../ret-prep-partial2.jsonl
python "$m" partial ../ret-partial2.l5 --out ../ret-partial2 > ../ret-partial2.jsonl
python "$m" semi ../p1040/base.l5 --prepare ../ret-semi.l5 > ../ret-prep-semi.jsonl
python "$m" late ../slot-ready.l5 --out ../ret-late > ../ret-late.jsonl
python "$m" semi ../ret-semi.l5 --out ../ret-semi > ../ret-semi.jsonl
```

Nejprve vždy proof D/E. Po úspěchu čisté D/E/E/D na obou velkých scénářích. Režim proof má samostatnou instrumentaci odpovědí a jeho časy jsou mimo průměry. Čisté pokusy používají původní SlotPool bez observeru. Druhý proces vyhodnotí výsledky prvního z otevřeného ledgeru až po zastavení času restartu a odehraje následující kolo se Save. V důkazech jsou SHA‑256 a délky každého výsledku, nikoli jen sportovní souhrn. [Ověření archivů](report.py) používá standardní knihovnu a porovnává také doklady #2096 a druhou hlavu S1W6 z #2092.

```bash
python docs/diagnostics/experiment_gen2_slot_returns/report.py
GITHUB_EVENT_NAME=gen2_l5_acceptance python -m pytest tests/experiment_gen2/test_g2_slot_returns.py --tb=short --durations=6
```

[Oddělená diagnostika](../../../scripts/experiment_gen2_slot_return_profile.py) s životností seznamů se měřila na `745338a49a4069d4227379ec2135da69f88f99ad`, se stejným kódem slotu jako v čistém měření. Předchozí [první D](profile1.jsonl) je z `3b2f73639836c2e82fdaf006977a56fb9addd7dc` bez přepínače. Další [E](ready.jsonl) a [D](batch.jsonl) jsou z `17c08f03d22a33b1143c2657cc92b4accc01f75a` před přidáním sledování životnosti.

```bash
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
export G2_L5=1 G2_SHARE=1 G2_INCR=1 G2_K27=1 G2_PARALLEL=4 G2_PARALLEL_TRANSFER=json G2_PARALLEL_INPUT=compact G2_SLOT_RANKING=1
for mode in batch ready; do
  G2_PARALLEL_DECODE="$mode" python scripts/experiment_gen2_slot_return_profile.py ../slot-ready.l5 > "../ret-life-$mode.jsonl"
done
```
