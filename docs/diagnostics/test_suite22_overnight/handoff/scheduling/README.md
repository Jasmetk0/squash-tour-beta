# Jak dlouho trvá Fast CI a co změní rozdělení práce

**Doporučení je ponechat 13 shardů.** Draft [#2216](https://github.com/Jasmetk0/squash-tour-beta/pull/2216)
mění váhy a seskupuje spotřebitele dvou drahých vstupů. Záměrně zachovává
celé moduly. V posledním měření na tomto PR trval Fast CI 19 min 33 s.
Pod 20 minutami byly dva z pěti běhů. Výsledek tedy ještě není stabilní.

## Co se skutečně spustilo

Měřicí sada je uzavřená na 24 úplných maticích. Šest historických je v
původní studii #2216, osmnáct pochází z osmi pracovních PR. Jde o vybrané
úspěšné matice s dostupnými artefakty. Nezahrnuje přerušené, čistě webové
ani jiné akceptační běhy. Nelze ji vydávat za účet celé práce.

- [archive.json](archive.json) uchovává obě SHA rodičů, checkout, strom,
  jednotlivé joby s časy, přeskočené testy, otisky pořadí a výsledků
  i identitu všech 360 ZIPů. Na každém běhu souhlasilo 15 jedinečných jmen a ID,
  velikosti, SHA-256 a všechny rozbalené soubory s obsahem archivů.
- Pro každý run a attempt zvlášť se ověřily kolekce, disjunktní sjednocení
  13 shardů a byte po bytu také výstupní soubor výsledků. Dvě matice #2223
  používají přísnější důkaz v2. Starší v1 takový důkaz zpětně nezískávají.
  Ve všech 18 pracovních bězích zůstává 5 159 původních ID ve stejném
  relativním pořadí a pět jmenovitých přeskočení. Přidané testy se liší
  podle SHA. Důkazy z různých běhů se neskládají do společného průchodu.
- [study.json](study.json) fixuje vstupy a trénink #2192 a #2193.
  [module-samples.jsonl](module-samples.jsonl) uchovává celých 13 812 vzorků
  pro 124 740 výsledků ve 312 shardech. Všude Linux x86_64,
  image 20261129.15.1, Python 3.11.18 a pytest 9.2.0.
  Záznamy v2 měří i proces a ukončené potomky. Run 49452636569 měl
  součet CPU 10 776,68 s a nejvyšší RSS procesu 3 755 504 KiB,
  49455899079 pak 11 032,16 s a 3 775 784 KiB.
  RSS se přes paralelní procesy nesčítá. Blokové operace jsou počitadla rusage.

| Běh | Celkem od vytvoření do aktualizace po dokončení | Čekání posledního shardu | Součet časů všech běžících jobů |
|---|---:|---:|---:|
| #2192 [49381009552](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552) | 25:13 | 213 s | 12 292 s |
| #2216 [49423440632](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49423440632) | 64:01 | 2 249 s | 12 168 s |
| #2216 [49437913670](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49437913670) | 19:39 | 2 s | 11 480 s |
| #2216 [49442603371](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49442603371) | 20:06 | 2 s | 11 461 s |
| #2216 [49446679201](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49446679201) | 22:49 | 206 s | 12 048 s |
| #2216 [49450566871](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49450566871) | 19:33 | 1 s | 11 130 s |

Na koncovém SHA #2216 odpovídá 1 173 s součtu 122 s do zpřístupnění
shardu 4, 1 s fronty, 1 041 s práce a 9 s do dokončení. Souhrnných
185,50 runner-minut obsahuje všech 13 běžících shardů včetně instalací
137 s, procesů pytest 10 543,092 s a v nich kolekcí 352,934 s a fází
10 163,032 s, plus ostatní běžící joby. Souběžná čekání všech jobů
dávají 30 s. Fakturace není k dispozici. Pořadí ani relativní rozdíl proti
#2192 samy o sobě neprokazují úsporu na identické změně.

## Co ukazuje přepočet

[replay.json](replay.json) obsahuje pro každý běh časy fází a skutečně
placené přípravy sdílených vstupů. Na cílovém shardu se příprava
započítává jednou za použitý typ podle průměru ze stejného běhu.
Původní kritéria shody modulů a uspořádaných ID zůstávají v platnosti.
[comparison.json](comparison.json) přidává režii ze stejného běhu.
Časy změněného rozložení jsou odhady. Přesun na jiný stroj může změnit
dobu práce, dostupnost paměti i pořadí dokončení.

| Šířka | Medián nejdelšího součtu fází na 5 bězích #2216 | Medián změny součtu jobů proti šířce 13 |
|---|---:|---:|
| 9 | 1 312,227 s | −231,988 s |
| 10 | 1 193,572 s | −173,991 s |
| 11 | 1 110,076 s | −115,994 s |
| 12 | 1 023,039 s | −57,997 s |
| 13 | 986,617 s | 0 s |
| 14 | 979,021 s | +57,996 s |
| 15 | 979,021 s | +115,993 s |
| 16 | 979,021 s | +173,990 s |
| 18 | 979,021 s | +289,984 s |
| 20 | 979,021 s | +405,978 s |

U změny 13 → 14 vychází medián pěti **párových** rozdílů maxima
−3,430 s. Rozdíl dvou samostatných mediánů v tabulce má jiný význam.
Zvyšování šířky naráží na cenu nejdelšího nedělitelného modulu.

Na 13 pracovních bězích se starým plánovačem snížil přepočet #2216 při
stejné šířce maximum devětkrát, ve třech případech ho zachoval a jednou
zhoršil o 45,561 s. Medián párové změny maxima činil −50,129 s a součtu
fází −41,379 s. Při výběru jen posledního běhu každého ze sedmi PR se
maximum zlepšilo šestkrát a jednou se nezměnilo.
[fifa-cross-check.json](fifa-cross-check.json) odděluje devět pokusů
o novou kalibraci sedmi modulů #2219. Vždy se shodovaly Git objekty
sedmi testů i jejich společné přípravy. Pouze řádky označené
`forward_only` používají výhradně dřívější běhy. Výkon se v čase mění
a u 49437489470 se maximum i po přepočtu z dřívějšího běhu pohybuje
blízko původního. Další změna vah se do kandidáta nepromítla.

## Fronty a režie

[queue.json](queue.json) rekonstruuje skutečný konec ze **všech** časů
zahájení. Zohledňuje, že nejdéle běžící shard nemusí skončit poslední.
Pro různá rozdělení práce ponechává každému indexu jeho původní start
a režii. Na výše uvedených 13 bězích vychází v tomto modelu medián
změny celku −54,184 s a největší zhoršení +44,525 s.

Osmnáct pracovních matic spotřebovalo 207 584 s práce jobů a v součtu
55 104 s čekání. Pod hranici 1 200 s se dostalo šest. Odečtení všech
front shardů při zachování preflightu by stále dalo šest. U #2192
by se délka tímto zjednodušením změnila na 1 349 s. Samotné fronty cíl
nevyřeší.

Kolekce a instalace shardů dohromady představovaly 9 195,613 s
z 203 261 s práce těchto shardů. Dalších 503,547 s spotřebovala samotná
kolekce preflightů. I nereálná nulová cena instalací a kolekcí ve
shardech při původních startech by z 18 běhů dostala pod limit 11.
Zachováváme čistou instalaci s ověřenými hashi, samostatnou auditní
kolekci i kontrolu skutečné kolekce každého shardu. Cache pip
urychluje přípravu závislostí, nenahrazuje ověření prostředí.

## Reprodukce z uložených vzorků

Použijte pracovní kopii #2216 na
`f686d5bdd7d376c8250d3ca20371ed25baf463e7` a jeho uzamčené prostředí.
Proměnná D obsahuje absolutní cestu k tomuto adresáři předání.
Skripty používají běžné Python assertions a vyžadují zapnuté kontroly.

```sh
set -eu
test "$(git rev-parse HEAD)" = f686d5bdd7d376c8250d3ca20371ed25baf463e7
export PYTHONPATH=src:.
python -c 'import sys; sys.exit(0 if __debug__ else 1)'
out=$(mktemp -d)
python -m tools.critical_costs "$D/study.json" "$D" "$out/planner" --samples
cmp "$out/planner/module-samples.jsonl" "$D/module-samples.jsonl"
cmp "$out/planner/fast_ci_observed_module_seconds.json" tools/fast_ci_observed_module_seconds.json
python "$D/night_compare.py" "$D" > "$out/comparison.json"
python "$D/fifa_replay.py" > "$out/fifa-cross-check.json"
python "$D/queue_effects.py" > "$out/queue.json"
for f in comparison fifa-cross-check queue
do
    cmp "$out/$f.json" "$D/$f.json"
done
```

Základní nástroj přepočítává šířky 9 až 15. Dodaný skript ověří i šířky
16, 18 a 20. Uvedená reprodukce ověřuje aritmetiku z uchovaných
vzorků. Původní ZIPy zůstávají v Actions do expirace. Otisk výstupu
ani tento archiv nelze použít jako splněnou kontrolu dalšího SHA.
