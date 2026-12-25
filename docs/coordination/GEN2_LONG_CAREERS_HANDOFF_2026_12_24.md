# Předání: dlouhé kariéry, paměť a disk (24. 12. 2026 večer)

Průběžný stav práce tohoto vlákna, aby na ni šlo navázat jen s přístupem na GitHub. Poslední úprava 25. 12. 11:00 (Praha).
Začleněná je jen oprava #2420 (merge commit `67a572879`). Nic není zapnuté jako výchozí, o každém merge rozhoduje Radim.

**Rozhodnutí Radima 25. 12.:** #2416 zůstává samostatně a vypnutý. Dlouhé testy 20 a 25 sezón se bez generační obměny neopakují. Nový formát historie
se zatím nezačíná.

## Stav

| Práce | Kde | Stav |
|---|---|---|
| Kariéry 25 a 20 sezón, první běh | [běh 51655264650](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51655264650), [výsledky](../testing/GEN2_LONG_CAREERS_RESULTS_20261224.md) | neúplný: 13 sezón shodných, ve 14. sezóně chyba enginu u Finals |
| Oprava té chyby: hráč po konci kariéry dostal místo ve Finals | [Draft PR #2420](https://github.com/Jasmetk0/squash-tour-beta/pull/2420) | hotovo, nezávislá revize proběhla; její jediný větší nález (neuložený výběr staršího enginu) řeší commit 00a5443cd. **Začleněno do `buuk`** se souhlasem Radima |
| Kariéry 25 a 20 sezón, druhý běh s opravou `9883eee24` | [běh 51681204020](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51681204020), tato větev | neúplný: 18 sezón shodných a zkontrolovaných, v 19. málo přihlášených na jeden turnaj, viz [výsledky](../testing/GEN2_LONG_CAREERS_RESULTS_20261224.md) |
| Poloviční databáze (`SQUASH_GEN2_COLUMN_BODIES`, vypnuto) | [Draft PR #2416](https://github.com/Jasmetk0/squash-tour-beta/pull/2416) | hotovo včetně měření celých sezón, doporučuji nechat vypnuté jako samostatnou volbu |
| Měření celých sezón k #2416 | [běh 51666044433](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51666044433), větev `claude/project-thread-4d5cx1-columns-bench` (jen měření, nemergovat) | hotovo, prošlo |
| Rozbor paměti hlavního procesu | oddíl níže | zjištění, bez opravy |
| Deset sezón společného enginu | [dokument](https://github.com/Jasmetk0/squash-tour-beta/blob/3c46cba6e3a759bb70c4c8d4672eb610c933ca3e/docs/testing/GEN2_JOINT_TEN_SEASONS_20261224.md) | hotovo |
| Nezávislost náhody na Pythonu a systému | [dokument](https://github.com/Jasmetk0/squash-tour-beta/blob/b04e4c1fe5a16639bd440af65d93ba5197d5f430/docs/testing/GEN2_SPORT_RNG_INDEPENDENCE_20261224.md) | jen návrh, kód se nemění |

## Jak vyhodnotit noční běh 25 a 20 sezón

Běh skončil a je vyhodnocený v dokumentu výsledků. Postup zůstává pro kontrolu a pro příští dlouhý běh. Měřil strom #2420 (`9883eee24`).

1. **Verdikt** je v souhrnu běhu a v logu úlohy „Compare the careers“: `COMPLETE` je jediný úspěch. `INCOMPLETE` znamená zastavení
   pro čas, disk nebo rozhodnutí Admina, `DIFFERENT` je skutečný rozdíl a má přednost před vším ostatním.
2. **Čísla po sezónách** jsou v artefaktech `gen2-long-A-*` a `gen2-long-B-*` (po 1., 5., 10., 15., 20. sezóně a `final`).
   Vydrží asi do 24. března 2027. Stejná čísla vypíše na konci log každé úlohy na řádcích `AGGREGATE`.
3. Na vlastním počítači:

   ```
   git switch claude/project-thread-4d5cx1-long-runs
   gh run download 51681204020 --repo Jasmetk0/squash-tour-beta --pattern "gen2-long-*" --dir results
   python tools/measure_gen2_long_career.py compare results --plan .github/gen2-long-careers.json --baseline docs/testing/GEN2_JOINT_TEN_SEASONS_HEADS_20261224.json
   python tools/diagnostics/print_gen2_aggregates.py results/gen2-long-A-final results/gen2-long-B-final
   ```

   Bez artefaktů stačí log: `gh api repos/Jasmetk0/squash-tour-beta/actions/jobs/<ID úlohy>/logs > job.log` a druhý skript s `job.log`.
4. **Na co se dívat:**
   - kořeny HEAD po sezónách 1 až 10 mají začínat `930f3647 cc70029f 056ff07f 5fd13d50 545fe78d d2fe2513 160f7660 03afcf64 4964a623 85c4c6b7`, po 11 až 18 `c3b5fc54 37ec64a0 964d81a6 b80643ef a655ce51 c00de5a8 de135e70 ba4e0f16`,
   - špička stromu procesů pod 8 192 MiB,
   - pozdní sezóny podle času a databáze **na zápas** (`activity`), protože hráčů ubývá (`population`). Nízký čas 25. sezóny sám o sobě není zrychlení,
   - turnaje bez losu pro málo přihlášek (`not_drawn_for_few_entries`),
   - u B otevření, audit, Restore a shoda dohrané kariéry (`check-season-20.json`),
   - upozornění „history readers stopped“ v logu: pomocné procesy se vzdaly, výsledek platí, ale čas je horší.
5. **`admin_decision_required`** znamená úplnou shodu ve skupině Finals. Podle Masteru 15.14 rozhoduje Admin, nic se nemá domýšlet.
   Databáze s během zmizí, po rozhodnutí by se kariéra hrála znovu.

Význam polí a meze testu: [plán](../testing/GEN2_LONG_CAREERS_PLAN_20261224.md).

## Výsledek měření k #2416

Obě úlohy běhu 51666044433 prošly: stejné kořeny, databáze 769 místo 1 562 MiB, úplný Replay bez přepínačů a anchoru prošel (1 201 revizí, 6 486 MiB).
Sezóny vyšly o −1,3 až +4,1 % jinak (dohromady +1,6 %), Save o 17 až 18 s za sezónu pomalejší. Moje předem dané kritérium pro profil #2414
(každá sezóna do 4 %) těsně nevyšlo, proto přepínač do profilu nenavrhuji. Tabulka je v `docs/testing/GEN2_COLUMN_BODIES_20261224.md` ve větvi #2416.

Rozdíl mezi stejnými běhy je do 4 %, naměřil ho první pokus [51659367271](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51659367271),
kde se přepínač omylem nezapnul. **Jako měření sloupců ten běh neplatí.**

## Paměť hlavního procesu při hraní

Měřeno místně na skutečné FAX kariéře, 18. týden třetí sezóny, společný profil přepínačů.

- Živá data Pythonu mají 2,35 GB, z toho **2,0 GB jsou zápasy otevřeného okna**: podrobnosti čekají, dokud se neuzavřou všechny propojené turnaje.
- Od 10. týdne sezóny roste paměť procesu asi o 150 MiB za týden (1 390 → 2 870 MiB).
- Po uzavření okna zůstane asi 1,3 GB jako prázdné bloky v částečně obsazených arénách Pythonu. Je to fragmentace, ne únik; mezi sezónami nenarůstá.
- Žebříčky (zmrazené modely) nejsou v `SHARED_FIELD_SETS`, jejich množiny názvů polí mají asi 120 MB. Je to nejmenší a nejbezpečnější další krok.
- Modely výměn, které nevyplňují každé pole, mají vlastní množiny asi za 270 MB. Sdílet je bezpečně nejde, protože se liší instance od instance.

Měření zopakují `tools/diagnostics/gen2_play_memory.py` a `gen2_model_census.py` nad místní kopií kariéry. Kariéry se na GitHub nedávají, repozitář je veřejný.

## Co nevyšlo

| Pokus | Proč ne |
|---|---|
| xz místo zlib (`DENSE_ARCHIVE`) | databáze −38 %, ale sezóna o 3 až 8 % pomalejší, CPU asi +50 % a Restore o 50 až 60 % pomalejší. Sloupce jsou menší i rychlejší. |
| Vlastní hledání vzdálených shod v C++ před zlib, xz přímo při Save | opuštěno, sloupce řeší totéž jednodušeji |
| Přebalení záznamů uvnitř transakce Save | plný disk by zrušil platný Save, proto běží zvlášť po COMMIT |
| Pamatovat si minulé Finals po dobu jednoho načtení | opuštěno, nahradil to levnější dotaz `has_receipt` |
| Krátká měření po několika týdnech | skryla cenu xz, rozhodují až celé sezóny |

## Co bych dělal dál

1. Rozhodnout s Radimem, co má turnaj udělat, když je přihlášených málo na pevné pozice divokých karet referenční sezóny FAX. Dnes se kariéra
   zastaví (19. sezóna testu). Patří to k etapě generační obměny a k turnajové AI pro divoké karty, bez toho 25 sezón na této populaci dohrát nejde.
2. Zrychlit první otevření dlouhých kariér. Po 10 sezónách trvá asi 10 minut, po 18 už 15 minut, a zhruba 80 % je opakované ověřování minulých Finals.
   Pracuje na tom samostatné vlákno, bez oslabení kontrol.
3. Po schválení Radimem zařadit #2416 vypnuté, jako samostatnou volbu mimo profil #2414. Po spojení obou PR ho přesto zapsat do `SWITCHES`
   v `performance_profile.py`, aby ho profil znal. Cena je v Save; zrychlit by šlo rozklad a zpětnou kontrolu, ne je vynechat.
4. Sdílet množiny názvů polí i u žebříčků (asi 120 MB, malá změna).
5. Držet zápasy otevřeného okna jako úsporný text a rozbalovat je až při čtení. Je to největší zbývající úspora paměti (až 2 GB), ale větší zásah,
   proto až po dohodě.
6. Neopakovat seznam 1 040 hráčů v každém slotu. Vyžaduje nový verzovaný formát historie pro nové kariéry a Radimův souhlas.
7. Zopakovat dlouhý test s příchodem nových hráčů, až bude generační obměna. Dnešní pozdní sezóny takovou kariéru nezastupují.

## Rizika

- Kariéra nad 18 sezón, úplný Replay dlouhé kariéry a FAX kariéra na Windows zatím nejsou změřené.
- Červený CodeScene u #2416 hlásí jen délku a větvení funkcí. Nic jsem nepotlačil, vysvětlení je v komentáři PR.
