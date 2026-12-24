# Předávací dokument Gen II, stav k 24. 12. 2026, 22:30 Prahy

Pro toho, kdo práci převezme a vidí jen GitHub. Dokument se průběžně doplňuje na větvi
`claude/project-thread-8526wd-handover`, mimo `buuk`. Aktuální stav každé práce je v popisu
a posledních komentářích jejího PR. Kde se liší od tohoto dokumentu, platí PR.

## 1. Kde jsme

- **`buuk` = `e1bed543f`.** Obsahuje celou společnou verzi Gen II z #2412 (strom shodný s testovaným
  `379301063`). Bod návratu je `fa4cd02d`. Úplný obsah, rizika a architektura:
  `docs/coordination/GEN2_JOINT_CANDIDATE_2026_12_24.md`.
- Všechny experimentální přepínače jsou ve výchozím stavu vypnuté.
- FAX sezonu v Adminu hrát jen s navrženým profilem. Bez něj může paměť překročit 8 GiB.
- #2405 až #2411 jsou zavřené, protože jsou celé v `buuk`. Každý má v posledním komentáři zbývající nedostatky.
- #2402, #2403 a #2404 jsou v `buuk` také celé, ale zůstaly otevřené. Radim o jejich zavření zatím nerozhodl.

## 2. Rozpracované práce, všechny Draft a HOLD

| PR | Větev | Co přináší | Co chybí |
|---|---|---|---|
| #2414 | `claude/project-thread-vadzkg` | jeden profil `SQUASH_GEN2_PROFILE=fast` místo mnoha přepínačů, výchozí stav beze změny | celá sezona a aplikace pro Windows s profilem |
| #2416 | `claude/project-thread-4d5cx1-columns` | databáze po dvou sezonách 1 562 → 770 MiB, vypnuto | vliv na čas celé sezony a úplný Replay, běh 51659367271 |
| #2417 | `claude/project-thread-3w3uki-sim2` | S1 o 4,9 % rychlejší, bez přepínače | rychlost na Windows a ARM, celá S3, kontrola CI |
| #2418 | `claude/project-thread-tbpi1h-first-open` | první otevření po třech sezonách 153 → 46 s, Restore 59 → 42 s, vypnuto | regrese se zapnutým `load`, měření po 5 a 10 sezonách |

Nativní C++ modul v aplikaci pro Windows řeší samostatné vlákno, PR zatím není.
Žádný z těchto PR nesmí do `buuk` bez Radimova výslovného souhlasu ke konkrétnímu PR.

Jiní autoři: #2415 a #2396 až #2401 (šablony ATP a zdroje). Do nich nezasahovat.

## 3. Noční testy 25 a 20 sezon

- Běh [51655264650](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51655264650), začal 24. 12. ve 20:44.
  „Career A“ je 25 sezon bez přerušení, „Career B“ 20 sezon a potom Cold Reopen, Audit, Restore a pokračování.
- Engine je přesně `379301063`. Nástroj a plán: větev `claude/project-thread-4d5cx1-long-runs`,
  `docs/testing/GEN2_LONG_CAREERS_PLAN_20261224.md`.
- **Jak vyhodnotit:** výsledek `COMPLETE` jen při dosažení celého cíle a u B i po všech kontrolách.
  Zastavení kvůli času, prostředkům nebo rozhodnutí Admina znamená neúplný test, ne úspěch.
  Platí pak jen ověřená část do poslední uložené sezony.
- Porovnat kořeny prvních deseti sezon s `docs/testing/GEN2_JOINT_TEN_SEASONS_20261224.md` a společné sezony A a B mezi sebou.
- Populace během let klesá, protože nepřibývají noví hráči. Pozdní sezony proto hodnotit podle počtu
  zápasů a aktivních hráčů. Test nedokazuje rychlost ani paměť při plné zátěži.
- Úplnou shodu ve skupině Finals nesmí nástroj rozhodnout sám. Rozhoduje Admin (Master 15.14, #2413).

## 4. Platná rozhodnutí a pravidla Radima

- Nic nezačleňovat do `buuk` bez jeho výslovného souhlasu ke konkrétnímu PR. Větve nemazat, nesouvisející PR nezavírat.
- Přepínače nechat vypnuté. `VERIFIED_HEADS=stored`, `SEALED_MATCHES`, `FINALS_DIRECT_EVENTS` a hustou
  kompresi (`DENSE_ARCHIVE`) nezapínat jako výchozí ani nedávat do profilu.
- Zachovat determinismus, Replay, Restore, Fork, integritu existujících kariér a úplnou zápasovou historii. Neoslabovat kontroly.
- Neměnit sportovní pravidla ani RNG kontrakt. Kalibrace hráčů, noví hráči, stárnutí a konce kariér budou samostatná etapa.
- Stejný seed, pravidla a vstupy mají dát stejnou kariéru na každé verzi Pythonu a každém systému.
  Udělat jako samostatný verzovaný kontrakt pro nové kariéry, zatím jen návrh:
  `docs/testing/GEN2_SPORT_RNG_INDEPENDENCE_20261224.md`.
- Nezačínat nový formát zápasové historie ani přepis MatchEnginu do C++.
- Optimalizace dokládat párovým měřením na stejném stroji, procenta z různých měření nesčítat. Limit paměti je 8 GiB na celý strom procesů.
- Po integraci má přednost pomalé otevírání dlouhých kariér.

## 5. Otevřená rozhodnutí

1. Začlenit #2414, #2416, #2417 a #2418, každý zvlášť, až budou ověřené.
2. Kdy udělat profil výchozím nastavením.
3. Zavřít #2402, #2403 a #2404.
4. Přihlášky v2 jako výchozí formát nových kariér.
5. Označit nálezy SonarCloudu jako zkontrolované. Může jen Radim.

Starší body s možnostmi a důsledky: `docs/coordination/GEN2_NIGHT_SUMMARY_2026_12_24.md`, oddíl K rozhodnutí.

## 6. Doporučené další kroky

1. Vyhodnotit noční testy podle části 3.
2. Dokončit chybějící ověření u PR z části 2.
3. Spojit schválené PR do jedné větve nad `buuk` a spustit na ní úplnou regresi jednou.
   Dvě větve, které projdou samostatně, spolu projít nemusí.
4. Potom rozhodnout o výchozím profilu a začít kontrakt sportovní náhody.

Technické poznámky, pasti a slepé uličky doplním v další verzi.
