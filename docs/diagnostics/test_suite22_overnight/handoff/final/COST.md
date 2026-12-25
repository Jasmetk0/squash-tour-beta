# Cíle, časy a meze důkazu

Poslední ověřený běh Fast CI pro každou z 20 hlav s úplnou evidencí. U 16 backendových běhů vyšel medián **20:53,5** a rozpětí 18:46 až 31:49. Pod 20 minutami bylo **3 z 16**. Čtyři samostatné frontendové běhy do tohoto výpočtu nevstupují. Vzorek obsahuje různé změny a zátěže. Není to experiment se stejnými vstupy.

| Ukazatel | Cíl | Výsledek |
| --- | --- | --- |
| Fast CI backend | stabilně pod 20 minut | Nesplněno. [#2216](https://github.com/Jasmetk0/squash-tour-beta/pull/2216) měl pět měření včetně 19:33 na posledním SHA. Pod limitem byla dvě. |
| Saved v2 W52 | pod 15 minut | Nesplněno. [49457963992](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49457963992) na #2225, úloha 29:51, pytest 1 767,99 s. |
| Saved v2 W61 | pod 15 minut | Nesplněno. Úloha 37:52, pytest 2 246,90 s. |
| Saved v2 W80 | pod 20 minut | Nesplněno. Úloha 52:06, pytest 3 098,57 s. |
| Kompletní PR | pod 25 minut | Nedoloženo. Fast CI se vešlo 15krát z 16. Drafty některé těžké úlohy přeskakují. Samostatná akceptace Native zabrala 92:13 a Saved v2 52:10. |
| Pokrytí | zachovat nebo zlepšit | Doloženo pro konkrétní testy, matice a vnesené vady. Chybí společný běh posledních SHA. Nejde o metriku pokrytých řádků enginu. |
| Duplicity | bez ztráty nezávislé kontroly | Konkrétní přípravy dat odstraněny uvnitř testů. Žádné vypnutí workflow, převzetí cizího výsledku ani smazání unikátního uzlu. |

## Poslední spuštění

Čas workflow je rozdíl updated_at a created_at po dokončení. Součet úloh používá completed_at minus started_at a obsahuje instalaci i pytest. Prodleva je součet rozdílů started_at a created_at běžících úloh. Čekání jobů se může překrývat. Součet běhu dělený 60 je zde runner-minuta bez zaokrouhlování, cen a příplatků platformy. Účtované minuty ani peníze nejsou k dispozici. Podrobnosti jsou v [prvních devatenácti hlavách](../hosted/cost.jsonl), [kontrole archivů](../hosted/fast-replay.json.gz) a [samostatné evidenci #2241](slot-ci.json.gz). [Status](STATUS.md) rozlišuje přeskočení celých úloh od přeskočení jednotlivých testů.

| PR | Fast CI | Čas | Běh úloh s | Prodleva s | Testy | Skutečný checkout |
| --- | --- | ---: | ---: | ---: | --- | --- |
| [#2216](https://github.com/Jasmetk0/squash-tour-beta/pull/2216) | [49450566871](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49450566871) | 19:33 | 11130 | 30 | 5218 + 5 přeskočeno | `188da7889d8b43462360c03dc0ab7d06a0c9863b` |
| [#2217](https://github.com/Jasmetk0/squash-tour-beta/pull/2217) | [49527207113](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49527207113) | 21:29 | 12412 | 35 | 5185 + 5 přeskočeno | `c27ffa39da7c2625204bfd34bbcf85d26c7254b4` |
| [#2219](https://github.com/Jasmetk0/squash-tour-beta/pull/2219) | [49442781674](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49442781674) | 20:26 | 11120 | 39 | 5157 + 5 přeskočeno | `007a98efe026f7edac9976ba7141e2d529abdbfd` |
| [#2221](https://github.com/Jasmetk0/squash-tour-beta/pull/2221) | [49515659862](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49515659862) | 20:34 | 11460 | 31 | 5154 + 5 přeskočeno | `513faa25dd64565714c8c9f6fb7c1465a7a4495e` |
| [#2222](https://github.com/Jasmetk0/squash-tour-beta/pull/2222) | [49450993467](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49450993467) | 1:45 | 101 | 3 | 254 + 284 web | `72d17333de2c1e9089678cc1c5a75f091f902493` |
| [#2223](https://github.com/Jasmetk0/squash-tour-beta/pull/2223) | [49455899079](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455899079) | 21:15 | 12088 | 40 | 5197 + 5 přeskočeno | `f87e6bf6ca021b209af1f3428373b82dc6b0c7fe` |
| [#2224](https://github.com/Jasmetk0/squash-tour-beta/pull/2224) | [49453045359](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045359) | 20:36 | 11523 | 29 | 5154 + 5 přeskočeno | `715a796b11580fe7ebafabbbcb4d355f57f35b7c` |
| [#2225](https://github.com/Jasmetk0/squash-tour-beta/pull/2225) | [49457937884](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49457937884) | 20:36 | 11827 | 37 | 5194 + 5 přeskočeno | `6aad8c603c13f794585e7640d1c5fc0b1b649e2e` |
| [#2226](https://github.com/Jasmetk0/squash-tour-beta/pull/2226) | [49458941360](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49458941360) | 18:46 | 10825 | 35 | 5158 + 5 přeskočeno | `883aceac0d083938daa679c16b28fef6f0f93e80` |
| [#2227](https://github.com/Jasmetk0/squash-tour-beta/pull/2227) | [49468875416](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49468875416) | 1:28 | 83 | 5 | 254 + 97 web | `f0b0cabffe0fdf1d4af0db692720d143ab0d2593` |
| [#2228](https://github.com/Jasmetk0/squash-tour-beta/pull/2228) | [49463350575](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49463350575) | 1:42 | 97 | 4 | 254 + 8 web | `c57276c02ae764788db3020ff1a664a7aa7440fa` |
| [#2229](https://github.com/Jasmetk0/squash-tour-beta/pull/2229) | [49493280865](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49493280865) | 31:49 | 12113 | 3211 | 5183 + 5 přeskočeno | `a44fe41ca57a118ddb9c6813e6874f723f7f797e` |
| [#2231](https://github.com/Jasmetk0/squash-tour-beta/pull/2231) | [49504639550](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504639550) | 22:00 | 12742 | 36 | 5310 + 5 přeskočeno | `8886e194ff8376877c592c3f920bc16fa0519d7c` |
| [#2235](https://github.com/Jasmetk0/squash-tour-beta/pull/2235) | [49504981647](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504981647) | 21:35 | 12154 | 31 | 5154 + 5 přeskočeno | `6a57e8e8c7e5b0d14ce3c556cd9f7994002e76f9` |
| [#2236](https://github.com/Jasmetk0/squash-tour-beta/pull/2236) | [49526074781](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49526074781) | 20:13 | 11838 | 34 | 5157 + 5 přeskočeno | `602933947c055294d0766447ce0b6ee703b45000` |
| [#2237](https://github.com/Jasmetk0/squash-tour-beta/pull/2237) | [49528041296](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49528041296) | 1:31 | 86 | 4 | 254 + 25 web | `688eeefa68c163b29b855fae6302770693eeb996` |
| [#2238](https://github.com/Jasmetk0/squash-tour-beta/pull/2238) | [49532353891](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49532353891) | 21:11 | 11203 | 33 | 5163 + 5 přeskočeno | `05f5b5442c05c4c37fe0c28d59588df3dcef70fe` |
| [#2239](https://github.com/Jasmetk0/squash-tour-beta/pull/2239) | [49533103009](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49533103009) | 19:52 | 11361 | 63 | 5327 + 5 přeskočeno | `458c716b86b932b50351df41a42f19227a52480f` |
| [#2240](https://github.com/Jasmetk0/squash-tour-beta/pull/2240) | [49538263588](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538263588) | 22:24 | 12304 | 38 | 5251 + 5 přeskočeno | `117afa9f32670f0bcae17a169d1dcd5d98bbf654` |
| [#2241](https://github.com/Jasmetk0/squash-tour-beta/pull/2241) | [49555352457](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49555352457) | 22:05 | 12429 | 35 | 5154 + 5 přeskočeno | `ffb0af3324eb2fe58a84b61b3d3133804cfa656a` |

Součet skutečného běhu úloh pro těchto 16 Fast CI s backendem je 188529 s, tedy 3142,15 runner-minut. Prodlevy činí dohromady 3757 s. Počet shardů celkem je 208. Tento řez nepopisuje celkové náklady všech verzí návrhů. V každém z těchto běhů zůstalo původních 5 159 ID, právě pět podmíněných přeskočení a žádný překryv uvnitř matice. Starší archiv v1 nelze vydávat za nový důkaz v2 s přísnějšími kontrolami. U webu značí součet dvě samostatná spuštění, nikoli počet různých případů.

Před dokumentační úpravou ověřovače měl #2241 na [`722537e2803e4d785eac62baaaabffebca683196`](https://github.com/Jasmetk0/squash-tour-beta/commit/722537e2803e4d785eac62baaaabffebca683196) běh [49551274726](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49551274726) za 20:15 s 11 604 s úloh a 32 s čekání. Znovu byly přečteny všechny jeho archivy. Tento pokus se nepočítá jako aktuální výsledek #2241.

## Co je skutečná úspora

| Oddělená měření | Doba a CPU | Paměť a další vlivy | Co z nich plyne |
| --- | --- | --- | --- |
| [Sedm modulů FIFA](https://github.com/Jasmetk0/squash-tour-beta/blob/5bc8b8d77e5b43a30eba12d361520235072a6c69/docs/diagnostics/test_suite22_overnight/fifa_fixtures/README.md) | ABBA, 36 případů, wall 834,747 → 298,193 s, CPU 672,633 → 236,777 s | RSS 683 816 → 686 074 KiB | O 536,554 s méně lokálně, −64,28 %. Stejných 36 případů na GitHubu 515,674 → 160,742 s a nové kontroly 0,165 s. Rozdíl 354,767 s je 5,91 min pytestu, nikoli automatická úspora účtu. |
| [Dekodéry checkpointu](https://github.com/Jasmetk0/squash-tour-beta/blob/72f0c0e3b412a078e6f21e3e8fafe63e40c10760/docs/diagnostics/test_suite22_overnight/checkpoint/README.md) | 23 případů, ABBA, wall 2 366,013 / 536,917 / 908,572 / 2 749,533 s. Průměr CPU 250,193 → 77,139 s | RSS −37,19 %, blokové zápisy +0,96 % | Obsahově stejné vrácené bajty a tři události v 92 případech. Velká variabilita wall. Pokles CPU 69,17 % platí pro tuto sadu. |
| [Změna rozložení](https://github.com/Jasmetk0/squash-tour-beta/blob/f686d5bdd7d376c8250d3ca20371ed25baf463e7/docs/diagnostics/test_suite22_overnight/scheduling/README.md) | Skutečné dílčí páry spotřebitelů vstupu 271,838 → 196,571 s a CPU 212,096 → 153,463 s | Špička 727 528 → 730 006 KiB, výstupní bloky 648 000 → 492 716. Jedna a dvě přípravy. | Rozdíl se nepřenáší na celou matici. Odhad 14 proti 13 shardům přidává 57,996 s jobů při malém poklesu špičky. Ponechat 13. |
| [W6 databáze](https://github.com/Jasmetk0/squash-tour-beta/blob/72f0c0e3b412a078e6f21e3e8fafe63e40c10760/docs/diagnostics/test_suite22_overnight/storage-seed/README.md) | Celá párová sada wall −1,19 %, CPU +3,8 % | Špička RSS +6,99 %. Zkontrolováno 96 otisků VACUUM | Přínos k rychlosti neprokázán. Přínosem zůstává izolace. |
| [Earth fork](../../earth/README.md) | ABBA, wall 1 583,432 → 1 721,820 s. CPU 1 232,364 → 1 373,842 s | Špička RSS 3 503 878 → 3 053 766 KiB | Pokus zamítnut. Více času a CPU. Další krok je práce nad dekódováním historie u vlastníka runtime. |

Původních 23 úspěšných workflow na #2192 spotřebovalo 43 699 s práce runnerů. [49381009552](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552) trval 25:13 s 12 292 s práce úloh. [49381009290](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009290) trval 56:55 s úlohami 43:10, 46:51 a 55:42. Na #2225 měly tři úlohy Saved v2 součet 7 189 s, tedy 119,82 runner-minuty. Rozdíl proti 145,72 na #2192 je 25,90 runner-minuty. Rozdílné revize, kontroly a stroje nedovolují označit rozdíl za prokázanou příčinnou úsporu. [Záznamy](../migrations/README.md) ukazují samostatně všechny pokusy a neúspěchy.

Žádnou z uvedených hodnot nesčítat s jiným experimentem. Neexistuje podklad pro tvrzení o celkovém procentu úspory CI. [Dřívější analýza 24 úplných matic](../scheduling/README.md) a [snímek 19 hlav](../hosted/README.md) se zčásti překrývají. Zahrnují i jiné SHA.
