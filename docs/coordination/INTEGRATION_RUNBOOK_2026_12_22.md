# Postup integrace kandidáta Gen II do `buuk` · 22. 12. 2026

Rozhoduje Radim. Nic nebylo mergováno, zavřeno ani přepnuto na Ready. Pořadí a zařazení PR vysvětluje plán v #2380,
tento dokument popisuje jen provedení. **O konečné integraci se rozhodne až po dokončení ostatních vláken, zejména #2381
a #2379.** #2164 a #2368 zůstávají otevřené.

## Závěr

1. **Merge commit ochraně `buuk` vyhovuje.** Přesný commit #2360 lze začlenit bez výjimky z pravidel.
2. **Ochrana nezastaví červené PR.** Nevyžaduje žádnou kontrolu ani schválení. Podmínky níže je nutné ověřit ručně.
3. **#2381 a #2379 se už slévají bez konfliktu**, ale jejich spojení zatím nikdo netestoval ani nezměřil. Před integrací
   potřebují složenou větev s vlastním ověřením.

## Ověřená fakta

Stav 22. 12. 2026 kolem 22:20 (Praha).

| Co | Výsledek |
| --- | --- |
| `buuk` | `fa4cd02dc5227768f75b3d12d3501a40ded30a68` |
| Kandidát #2360 | `fb734d9d9186ad0b1545d212836a460d93d78c12`, 347 commitů napřed, 0 pozadu |
| Strom výsledného merge | `b01f19427684dff8da48e02e2ac508b882b086bd`, shodný se stromem kandidáta |
| Ruleset 24894900 „Protect buuk" | aktivní; zakazuje smazání a non-fast-forward, vyžaduje PR; bez výjimek pro kohokoli |
| Povinná schválení a kontroly | 0 a žádné |
| Povolené metody | merge, squash i rebase; lineární historie se nevyžaduje |
| Klasická ochrana větve | nezapnutá |
| Automatický merge, mazání větví po merge | vypnuto |
| Široká akceptace na `fb734d9d` | 11 ručně spuštěných workflow prošlo |

**Fast CI a celý rozdíl proti `buuk`.** Filtry z `ci.yml` jsem vyhodnotil lokálně nad všemi 921 soubory. Každý soubor má
právě jedno zařazení a rozdíl neobsahuje přejmenování. Problém, na kterém selhal #2375 („Unclassified changed paths"), tedy
u kandidáta nehrozí. Totéž vyšlo pro #2378, #2377, #2371, #2381, #2379 a #2376 proti jejich předchůdci. Jde o výpočet,
ne o skutečný běh na GitHubu.

**Zkouška merge nanečisto** (lokálně, `--no-ff`): #2360, #2378, #2377, #2371, #2381, #2379 a #2376 prošly v tomto pořadí bez
konfliktu. Dřívější konflikt #2379 (`e6ca2883`) s #2381 na nové hlavě `82bcd248` zmizel. Čisté slití neověřuje chování. `git revert -m 1` merge kandidáta vrátí přesně strom `buuk`.

## Akceptační podmínky

### A. Před merge kandidáta

- [ ] Radim potvrdí kandidáta i metodu merge commit.
- [ ] V popisu #2295 je „Fixes #2107" nahrazeno „Part of #2107".
- [ ] Integrační PR má hlavu přesně `fb734d9d` a základnu `buuk`.
- [ ] `Fast CI Final` je na tomto PR zelené.
- [ ] Prošly i dosud nespuštěné dotčené akceptace (seznam níže). Přeskočená úloha není úspěch.
- [ ] Je rozhodnuto o paměti: celosezónní špička 8 002 MB nechává při limitu 8 GiB jen malou rezervu.
- [ ] Rozdíl identit mezi Windows a Linuxem má závěr od Dot, nebo ho Radim výslovně přijal jako známé omezení.
- [ ] Skutečné kariéry jsou zálohované jako kopie SQLite mimo pracovní složku.

Podle cest v rozdílu se mají spustit i tyto workflow, které na `fb734d9d` samostatně neběžely:

- **Import, Saved a prohlížeč:** `cross-run-saved-compare`, `edition-entry-timing`, `lab-workflows-browser`,
  `manual-pair-browser-diagnostic`, `prealpha-saved-group-edition-browser`, `prealpha-saved-player-replay-browser`,
  `prealpha-shell-browser`, `saved-branch-export-browser`, `saved-branch-import-preview-browser`, `saved-v2-acceptance`,
  `viewer-exact-player-comparison-browser`, `viewer-saved-public-roster-browser`
- **Full Simulation:** `prealpha-full-sim-real-hybrid-second-week-browser`, `prealpha-full-sim-real-hybrid-week-browser`,
  `prealpha-full-sim-same-parent-restart-browser`, `prealpha-full-sim-week61-save-boundary-browser`,
  `prealpha-full-simulation-boundary-targets-browser`, `prealpha-full-simulation-controls-browser`,
  `prealpha-full-simulation-server-tasks-browser`, `prealpha-hybrid-format-browser`, `prealpha-hybrid-multiround-browser`
- **Nativní Tour a FAX:** `prealpha-fax-native-playability-audit`, `prealpha-fax-qualification-geometry`,
  `prealpha-fax-reference-preparation`, `prealpha-native-four-editions-consecutive-weeks`,
  `prealpha-native-overlapping-cross-season-signed`, `prealpha-native-season-api`, `prealpha-native-two-signed-seasons`
- **Gen II a nástroje:** `gen2-internal`, `gen2-hybrid-platform`, `diagnostic-native-saved-writer-ab`,
  `test-suite-selector-audit`, `test-suite-preflight`

### B. Před merge #2378 a #2377

- [x] CI v Draftu na přesné hlavě je zelené včetně Fast CI Final: #2378 `68083d4d` (21 kontrol prošlo, 31 přeskočeno) a
      #2377 `1dd348fa` (23 prošlo, 8 přeskočeno). Obě review jsou bez otevřeného nálezu.
- [ ] Ready akceptace na nové hlavě po přesměrování na `buuk` prošly. V Draftu se přeskakují.
- [ ] Proběhla browserová kontrola importu kalendáře. Zatím chybí.

### C. Před výkonovými PR

- [ ] #2371 má zelené CI proti novému `buuk`.
- [ ] #2381 a #2379 jsou v tomto pořadí složené v jedné nové větvi. Obě mění `canonical_writer.cpp`,
      `history_lookup.py` a `test_grouped_finals_match_history.py`, tam je potřeba výsledek slití přečíst.
- [ ] Na složené větvi prošly testy obou vláken, sestavení kompilovaného modulu a platformní testy.
- [ ] Párové měření W14 na složené větvi potvrdilo shodné identity a špičku pod 8 GiB.
- [ ] Celosezónní běh s #2376 potvrdil identity, Restore a paměť. Teprve potom samostatně rozhodnout o zapnutí přepínačů.

## Postup

### 1. Kandidát

1. Ověřit, že se nic nepohnulo. Při jiném výsledku skončit a postup přepočítat.

   ```bash
   git fetch origin buuk work/gen2-four-full-20261222
   test "$(git rev-parse origin/buuk)" = fa4cd02dc5227768f75b3d12d3501a40ded30a68 &&
   test "$(git rev-parse origin/work/gen2-four-full-20261222)" = fb734d9d9186ad0b1545d212836a460d93d78c12 &&
   test "$(git merge-tree --write-tree origin/buuk fb734d9d)" = b01f19427684dff8da48e02e2ac508b882b086bd &&
   echo OK
   ```

2. Otevřít **nové** PR z `work/gen2-four-full-20261222` do `buuk`. Změna základny u #2360 nestačí: Fast CI se spouští jen
   při otevření, novém commitu a znovuotevření.
3. Přepnout na Ready a počkat na všechny akceptace. Fast CI Final vyžaduje výsledky prohlížečových workflow z téhož PR,
   takže napoprvé pravděpodobně selže. Ručně spuštěné běhy tyto výsledky nenahradí.
4. Po doběhnutí prohlížečových workflow zopakovat neúspěšné úlohy Fast CI. Neměnit kód ani základnu.
5. Projít podmínky A a vyžádat si Radimův výslovný souhlas s tímto PR a SHA.
6. Merge s pojistkou na SHA hlavy. Nepoužít squash ani rebase.

   ```bash
   gh api -X PUT repos/Jasmetk0/squash-tour-beta/pulls/<PR>/merge \
     -f merge_method=merge -f sha=fb734d9d9186ad0b1545d212836a460d93d78c12
   ```

7. Ověřit výsledek. Bez `OK` dál nepokračovat.

   ```bash
   git fetch origin buuk
   test "$(git rev-parse 'origin/buuk^{tree}')" = b01f19427684dff8da48e02e2ac508b882b086bd &&
   test "$(git rev-parse 'origin/buuk^2')" = fb734d9d9186ad0b1545d212836a460d93d78c12 &&
   echo OK
   ```

8. Samostatným PR potom odstranit jednorázová workflow a `Fast CI Final` přidat do rulesetu jako povinnou kontrolu.
   **Ne dřív:** současné `buuk` tuto úlohu nemá, takže by požadavek zablokoval PR založená na starém `ci.yml`, například #2380.

### 2. Kalendář: #2378, potom #2377

Pro každé PR zvlášť: změnit základnu na `buuk`, tlačítkem Update branch převzít nové `buuk` (vznikne nový commit a spustí se
CI), přepnout na Ready, ověřit podmínky B a po souhlasu udělat merge commit s novým SHA hlavy. #2377 začít až po začlenění
#2378. Potom Radim rozhodne o zavření #2107 a #2110.

### 3. Výkon

Pořadí: #2371, oprava `57b9f9bc`, #2381, #2379, #2376. Oprava `57b9f9bc` už je obsažená v #2381 i #2379. Každý krok má vlastní
PR proti `buuk`, vlastní CI, souhlas a merge commit. Přepínače zůstávají vypnuté.

## Vedlejší účinek merge kandidáta

Hlavy 12 dalších otevřených PR, která míří na `buuk`, budou po merge z `buuk` dosažitelné. GitHub je proto pravděpodobně sám
označí jako **Merged**: #2261, #2270, #2295 až #2298 a #2300 až #2305. Jejich kód už v kandidátovi je. #2295 by přitom zavřel
#2107, proto je úprava popisu podmínkou předem. #2164 a #2368 mezi nimi nejsou.

## Návrat zpět

- **Před merge** stačí PR nechat otevřené, `buuk` se nezměnilo.
- **Po merge** nelze historii přepsat, ruleset to zakazuje i správci. Návrat je nové PR s `git revert -m 1 <merge commit>`.
  Pozdější opětovné začlenění pak vyžaduje nejdřív vrátit tento revert.
- Revert kódu nevrátí data. Zda původní `buuk` otevře kariéry uložené novější verzí, jsem neověřoval. Proto je záloha podmínkou.

## Moje poznámky k rizikům

- **Největší riziko není merge, ale velikost.** Kandidát mění 921 souborů. Git dokládá shodu s měřeným stromem, ne to, že ho
  někdo celý přečetl. Moje review pokrylo #2377, #2378 a seznamy k uzavření.
- **Kandidáta bych začlenil první a samostatně.** Má vlastní důkazy na přesném SHA. Přidáním #2381 nebo #2379 by se strom
  změnil a široká akceptace by se musela opakovat.
- **Zisky #2381 a #2379 nelze sčítat.** Měření #2379 už zahrnuje kodér z #2381. Rozhodovat bych se až podle čísel z nově
  složené větve.
- **#2164 bych znovu posoudil s #2375.** Obsahuje paralelní předávání ověřených výsledků, které kandidát nemá.
- **Slabé místo je ruční disciplína.** Dokud `Fast CI Final` není povinné, lze mergovat i s červeným CI.

## Omezení

Na GitHubu jsem postup neprováděl. Nepřímé označení PR jako Merged a opakování Fast CI jsem nezkoušel, vycházím z pravidel
v `ci.yml` a ze známého chování GitHubu. Zkouška merge platí pro
#2371 `84ddcd2d`, #2381 `e798d75a`, #2379 `82bcd248` a #2376 `6ca5d94f`. #2381 má ještě dostat další commit. Po každé změně
hlav je nutné zkoušku zopakovat.
