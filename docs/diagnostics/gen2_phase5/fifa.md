# FIFA · Phase 5

[PR #2187](https://github.com/Jasmetk0/squash-tour-beta/pull/2187) proti #2183. Základ `d1e69b0c134e0ed6404a05cb63a7ed8e5f36d7a3`, kandidát `f87a401d3c399ce05a7054649ca3984274cba6cf`. Původní `buuk` při převzetí `e8fb488147ea606d6083334c53c3f381c972e970`. Žádný merge. Výsledky [ve formátu JSON](fifa.json) jsou připnuté k tomuto základu. [Všech 57 kroků a časování vnořených volání](fifa-fork-spans.json).

## Export

[Linux](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274285696/job/151600265063) 23/23 a [Windows](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274285696/job/151600264405) 11/11. Řídicí SHA `89363861a24a84ee399845ef71b4474f1af8eb58`. Původní kandidát `df560161101bb88196b87d33f204bfa0c0c6fe7c` je předek PR. Dřívější [66 testů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49244001941/job/151497207628) se týká `72af0c678324a30f130168d3d4603ef12da8e822`.

| Izolované procesy na stejném runneru | #2183 | #2187 | #2187 | #2183 |
| --- | ---: | ---: | ---: | ---: |
| CLI v sekundách | 149,531 | 32,617 | 32,701 | 149,624 |

Průměr klesl ze 149,577 na 32,659 s (−78,17 %). Devět souborů i výstup na konzoli jsou shodné po bajtech. Export vytváří dvě nezávislé validace indexu, porovnává dva výpočty osmi zpráv a opakovaně kontroluje otisky vstupů. Změnu téhož manifestu mezi exporty i uprostřed výpočtu a změnu politiky po přípravě souborů odmítl. Po každé chybě všech devět dříve publikovaných souborů zůstalo beze změny. Obnovení dat vedlo ke shodě původních otisků.

Při stejné cílové cestě druhý proces rezervaci nezíská. Stará sada se vrací po selhání instalace. Při neúspěšné obnově zůstane uchovaná v rezervaci. Slabé místo při výměně existující sady je přechod mezi dvěma přejmenováními. Cesta může krátce chybět. Čtenáři přesahující okamžik zveřejnění potřebují oddělené výstupy nebo koordinaci. Export nezamyká externí editory a negarantuje detekci všech přechodných změn mezi čteními. [Provozní omezení a obnova](https://github.com/Jasmetk0/squash-tour-beta/blob/f87a401d3c399ce05a7054649ca3984274cba6cf/docs/FIFA_CALIBRATION_REVIEW_EXPORT.md).

## Fast CI

[Původní běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49175587748) · [nový běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274636754) · [ověření mapy a časů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49279652683/job/151618842086) · [agregace](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274636754/job/151618034833).

| Ukazatel | #2183 | #2187 |
| --- | ---: | ---: |
| Jedinečná ID | 5 106 | 5 116 |
| Úspěšné / přeskočené / překryvy | 5 101 / 5 / 0 | 5 111 / 5 / 0 |
| Čas do výsledku | 22:32 | 28:06 |
| Runner-minuty | 208,17 | 207,03 |
| Nejdéle běžící shard | 18:25 | 21:12 |
| Nejdelší fronta jednoho jobu | 0:03 | 10:58 |
| CLI export v preflightu | 146,24 s | 29,57 s |

[Porovnání výsledků](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49279652683/job/151618842086) na `bf6777c74d949ab53353e1d1014f2a6ee4ac62af` ověřilo každé z původních 5 106 ID i jeho stav a přesně deset nových úspěchů. Nová mapa má SHA-256 `fc424694845720028416bd32166aed9f4287ff52525042db0a3645306327c6ad`. [Po přechodu na Ready](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49280069466/job/151620286376) mělo GitHub Checks 18 úspěchů včetně SonarCloud a čtyři podmíněná přeskočení. Vůči větvi #2183 nefiguroval samostatný CodeScene ani další workflow. Při změně cíle bude nutné kontroly znovu vyhodnotit.

**Cíl pod 20 minut zůstává otevřený.** [Shard 7](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274636754/job/151603535342) čekal 3:15 a běžel 21:12. Dva nejdelší případy ATP Finals a Next Gen trvaly 243,75 s a 220,40 s. Maximální fronta patřila jinému shardu. Z těchto dvou nezávislých CI běhů nelze odvodit kauzální změnu celkového času. Žádné prahy jsme nesnížili.

## FIFA fork na přesném #2183

[Původní vzorkování](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49273085212/job/151596106187) nad diagnostikou `1c5b53d0e8159a836eecbba55397841e02842019` potvrdilo opakování čtení balíčku. Doba testu 721,629 s. Část vzorků zahrnovala spící procesní vlákno. Pro časování proto používáme [přímé měření volání](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49277271164/job/151610586795) z `edd6498f7e23431db925982e2d6e1b92ec19b604`. Oba průchody používají původní test bez změny sportovního kódu.

Přímé měření dokončilo 57 kroků za 692,230 s, z toho middleware naměřil 680,658 s. Osm hráčů, 250 zemí, původní zdroj po adopci odstraněn, uložení a restart, větev po W1, pokračování cíle do W3 a kontrola nezávislosti zdroje.

| HTTP krok | Počet | Celkem |
| --- | ---: | ---: |
| Save všech cest | 10 | 207,257 s |
| GET pozice | 7 | 122,578 s |
| Uzavření prázdného týdne | 2 | 85,346 s |
| Založení větve | 1 | 42,948 s |

Každý GET pozice třikrát řeší stejný týden přes `_group_match_schedules_for_week`. Volá jej přímo `_position`, dále skupinové plány a hybridní plány. Všech 21 volání vede do `_calendar_authority`, celkem 93,835 s (76,55 % časů pozice). Na žádost se čtyřikrát načte a ověří stav balíčku nad jediným klíčem. Čtyři kontroly identity získají jeho otisk a tři projekce kalendáře jej žádají znovu. Celkem 49 otisků za 81,562 s. Jde o vnořené časy.

Deset Save zahrnuje 38 výpočtů otisku balíčku za 64,868 s, 189 kontrol revizí za 64,107 s a 698 volání `row_text_sha256` za 17,932 s. Vnořené časy se nesčítají. Počet opakovaných klíčů sám o sobě nedokazuje totožnost ověřovaných bajtů.

Příští experiment může odvodit skupinový rozpis jednou v rámci jediného čtení pozice a předat jej oběma výpočtům plánů. U Save je třeba nejdřív prokázat hranice transakce, neměnnost obsahu a platnost každého případně sdíleného ověření. Zachovat negativní testy změn ze druhého spojení, Restore, Save, restart a plný replay. V tomto PR zůstává chování forku a načítání Runů beze změny.

Interní výzkum. Bez změny oprávnění k distribuci dat a bez externího vydání.
