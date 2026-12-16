# FAX v5 · uzávěrka Race a pozice 080

**W61 je otevřená. Závěrečná edice, přechod sezony i pokračování v S2 na této historii zůstávají zablokované.**

## Co bylo skutečně uloženo

[Zkouška původního W2 na 37810fc7](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49238767615/job/151479921264) ověřila archiv 16627639243, jediný člen `test_eleven_notice_slot_and_li0/pair.db` se SHA-256 `da7f46973544fa257e1fcbc4b4fa5207c1669ddcccce30053cae6bc225e6ba1c` a původní Saved identitu `saved-revision-c8f3b91f9cb349dabdc28d3f1a8b0a89`. Všech 80 edic patří do kalendáře `calendar-2000-2001`. Kořen soutěže váže otisk balíčků `a4937b64897990487217d5e64659bc37dfdfc4a87523d2e65d6972b02e795001`.

| Údaj | Skutečná W2 a původní v5 | Volitelná zkušební konfigurace [#2084](https://github.com/Jasmetk0/squash-tour-beta/blob/93cf1df39367698039c2abce27f6866e83771097/tests/support/fax_reference_finals_v1.json) |
| --- | --- | --- |
| ID na pozici 80 | FAX-ACCEPT-WT-080 | FAX-ACCEPT-WT-FINALS |
| Kategorie | PLATINUM | FINALS |
| Hlavní soutěž / kvalifikace | 32 / 24 | 8 / 0 |
| Termín | W61 | W61 |
| Historie | Prázdný úvodní Race ve W1, běžné operace až po 079 | Vyžaduje samostatný plán, oznámení ve W60 a zmrazený Race |

Otisk 080 je `6fd7dbefd8716c6d0f853d146bf3a385dee2606037d5fc26562d89e5a399f126`. Žádný zdroj nedovoluje zpětně změnit uloženou konfiguraci edice, přepsat kořen nebo oznámit turnaj zpětně. [Rámec 005–079](https://github.com/Jasmetk0/squash-tour-beta/blob/91a0d79e3863424b7a30bc9ca1b4381595c98148/src/beta_engine/application/fax_reference_entry_schedule.py) vynechává poslední pozici záměrně. Automatický průchod W61 přes nevyřešenou událost by porušil Master §6.8. Master §26.1 nechává konkrétní parametry na sezonním nastavení.

[Zkouška migrace W2 a projekce na 812c1547](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49239181159/job/151481273877) prošla ve čtyřech případech. Původní W2 obsahuje 881 hráčů způsobilých pro publikaci, 88 bodových příspěvků edic 001 a 002 a celkem 19 613 bodů. Diagnostický Race má otisk `9218b765aba831ea961e2690b3bb2220ac95de693e35d5458ac519787047ee2a`. Výběr účastníků na W2 se odmítá.

[Na finálním kódu 1ab777a2](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49239912488/job/151483671610) prošlo šest testů. I při novém vnitřním otisku odpojené kopie s přejmenovanou 080 odmítla produkční kontrola nesoulad s kořenem soutěže. Migrace reprodukovala stejný výsledek W2. Samostatný syntetický test ověřil jedno místo pro dvojnásobného vítěze, pořadí podle Race, odmítnutí první nabídky, přijetí druhé a zákaz potvrzení zastaralé nabídky. Žádné rozhodnutí z této zkoušky nevstoupilo do v5.

## Změna kalendáře před založením Runu

[Párová kontrola 49240192486 / 151484565861](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49240192486/job/151484565861) na `99c5861857fefa9e418c5c12cafdc078f8a50ac7` použila na oddělené kopii zdrojů jen generátor kalendáře a definici plánu ze #2084 na `93cf1df39367698039c2abce27f6866e83771097`. Vstupy zahrnují původní testovací bodování kvalifikace a plán úvodu FAX.

Původní varianta reprodukovala přesný otisk 080 načtený z v5. Se zapnutou volbou Finals se shoduje všech 75 plánů pro 005–079. U prvních 79 edic zůstaly uspořádání i hodnoty stejné s jedinou výjimkou. Každá edice obsahuje `calendar_fingerprint` celé sezony. Při výměně 080 se proto změnilo **79 ze 79 dřívějších otisků**. Porovnání neříká, jak by dopadly samotné zápasy na nových vstupech.

| Předstartovní dokument | Zdrojový otisk |
| --- | --- |
| Běžná 080 | `5e1a3a1d5d875c0875f83fafb01f024be3c88bdc3034128c29490f6fac2e1c94` |
| Varianta s Finals | `8e34ba0142a04cae97f702fab5d3da8dd0ffa1cbd092094bba153672678fbb51` |

Párová kontrola končí před vznikem nového Runu. Jde o předstartovní dokumenty, které mají jiný rozsah než otisk celého uloženého balíčku. [Přesné vstupy, skripty a výsledky](fax_finals.json).

## Reprodukce na izolované kopii

Základ je `91a0d79e3863424b7a30bc9ca1b4381595c98148` a [původní běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49181250025/job/151294422772). Z jeho workflow zachovat stejné vstupy, ID i běh po W60. Se zavřenou databází v adresáři `fax-verification` se soubory `seed.db`, `migrated.db` a `weeks.json` spustit příslušnou variantu v okamžiku daného checkpointu.

```sh
export PYTHONPATH=src:. PYTHONHASHSEED=0 BETA_ENGINE_MATCH_WORKERS=0
python -u tools/gen2_fax_finals.py --through 5
python -u tools/gen2_fax_finals.py --through 13
python -u tools/gen2_fax_finals.py --through 60
```

Každý příkaz kontroluje pouze svůj vstup. W60 vyžaduje otevřenou W61 s hlavou `gen2-saved-ec7b64c2081a5c3fb401b50b1a4f597e`, kořenem `6121e4e03adef59f132b3c713636e7d60593975ca3eb5bc5b87ede0e846e7adb`, 330 revizemi po migraci a 722 uloženými příkazy. Byte hash databáze vykazuje zvlášť. Nezávislý replay zůstává samostatnou povinnou kontrolou.

`finals-080.json` popisuje jen diagnostickou projekci. Kód používá zkušební vstupy #2084, originál Git blob `b003aa8fc15319e1ed892c7e413e44c3ba2c68d5`. Ověřuje plné přidělené body včetně kvalifikace proti příspěvkům z uložené historie, profesionály k rozhodnému týdnu a samostatný Race Best 15. Publikace W60 vychází z odehraných W1–W59, tedy 001–078. Výsledek 079 z W60 nabývá účinku až při otevření W61. Přímý vstup vychází ze skutečných finálových zápasů 003 a 004. Pořadí dalších hráčů nepředstavuje dostupnost, skutečnou nabídku ani rozhodnutí náhradníka. Skript nemá příkaz pro zápis účasti, náhradníků, losu nebo přechodu. Výsledkem úspěšné záporné kontroly je odmítnutí Preview dalšího slotu i přechodu sezony.

## Samostatná nová historie

1. Připravit nový identifikovaný testovací vstup s #2084 již v náhledu kalendáře před založením kořene. Všechny výsledky a otisky této varianty měřit odděleně. Původní W2, W60 i v4 zůstávají zachované.
2. Ověřit skutečnou publikaci W60, oznámení a uzávěrku Race. Uchovat všechny přímé vstupy, důvody odstoupení, nabídky, odmítnutí a přijetí podle §26.1. Prověřit kolize s aktivními edicemi.
3. Připojit ověřený v10/v11 Draw a Main-only rozpis přes společnou autoritu, viz [#2089](https://github.com/Jasmetk0/squash-tour-beta/pull/2089) a [#2091](https://github.com/Jasmetk0/squash-tour-beta/pull/2091). Odehrát 4+2+1 na skutečném MatchEngine a uložit výsledek.
4. Uskutečnit přechod do S2 až s kompletními závislostmi, zkontrolovat neměnnost uzávěrky W61 a jediné zveřejnění každého příspěvku v S2 W1. Po dalším restartu ověřit S2 W2, sezónní souhrn, replay a časy Adminu.

Pouze pro interní zkoušky fiktivního FAX. Bez nových závislostí, externích dat, změn pravidel nebo souhlasu s vydáním.
