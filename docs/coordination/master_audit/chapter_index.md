# Rejstřík Masteru v90

[Metodika](README.md) · [Zdroje a rozhodnutí](source_registry.md) · [§1](chapter_01.md) · [§2](chapter_02.md) · [§3](chapter_03.md) · [§4 (rozpracováno)](chapter_04.md) · [§5 (rozpracováno)](chapter_05.md) · [§6 (rozpracováno)](chapter_06.md) · [§12 (rozpracováno)](chapter_12.md) · [§13 (rozpracováno)](chapter_13.md) · [§14 (rozpracováno)](chapter_14.md) · [§15 (rozpracováno)](chapter_15.md) · [§16 (rozpracováno)](chapter_16.md) · [§17 (rozpracováno)](chapter_17.md) · [§18 (rozpracováno)](chapter_18.md) · [§19](chapter_19.md) · [§20](chapter_20.md) · [§21 (rozpracováno)](chapter_21.md) · [§22 (rozpracováno)](chapter_22.md) · [§23 (rozpracováno)](chapter_23.md) · [§24 (rozpracováno)](chapter_24.md) · [§25 (rozpracováno)](chapter_25.md) · [§26 (rozpracováno)](chapter_26.md) · [§27 (rozpracováno)](chapter_27.md) · [§31 (rozpracováno)](chapter_31.md) · [Pre-alpha](prealpha_playability.md) · [§7](chapter_07.md) · [§8](chapter_08.md) · [§9](chapter_09.md) · [§10](chapter_10.md) · [§11](chapter_11.md)

[M · celý Master](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md) má 7 324 řádků. Zachyceno 411/411 nadpisů (100 %), z toho pět v úvodu, 36 názvů kapitol a 370 podřízených nadpisů. Rozpad podle Markdownu je 37 H1, 318 H2 a 56 H3. Formální číslování ponecháváme i tam, kde se liší od úrovně značky. Obsah mezi dvěma nadpisy patří předchozímu, včetně tabulek, poznámek a výjimek. Konec bloku je řádek před dalším nadpisem stejné nebo vyšší úrovně. U §31 byla zachycena označení PAQ-001 až PAQ-157, v §35 IMP-001 až IMP-021. Tyto odkazy nejsou samostatným počtem požadavků. Přehled zachovává i nečíslované oddíly.

## Pokrytí

**Audit obnoven na žádost vlastníka 23. 12. 2026 v 11:32 CET.** Soupis požadavků je dokončen pro 8/36 kapitol (22,2 % kapitol). V dosud inventarizovaných kapitolách: N 2 961, E 2 645; audit B 2645/2645 (100,0 %), C 2645/2645 (100,0 %); ověřená shoda B 267/2645 (10,1 %), C 225/2645 (8,5 %). Zbývá 28 kapitol bez atomární inventury (plus úvod), v již inventarizovaných účinných položkách B 0 a C 0 NOT YET AUDITED. Jde o výřez, nikoli celý Master. Celkový počet požadavků a procenta za celý produkt jsou **neznámé**. Úvod je samostatný zdroj mimo 36 kapitol. Sloupec H udává počet všech zachycených nadpisů oddílu včetně jeho názvu. N je počet inventarizovaných položek, E počet hodnotitelných. Audit a ověření mají jmenovatel E. Otazník znamená neznámý jmenovatel, pomlčka nevyčíslitelné procento. Nula v N znamená, že v této dávce nebyla přidělena žádná ID.

**Závěrečný stav zapsaného vzorku:** 6 147 unikátních MA, E5 597; B/C 5 596 posouzených, V306/264, U1/1 (MA-04-0368 D03). Osm kompletních kapitol beze změny. Všechny tematické oblasti pokryty, ne celý atomární denominator. Jednotlivé níže uvedené starší poznámky jsou historie checkpointů. [Praktický plán](prealpha_execution_plan.md).

| Kód a oddíl | M řádky | H | N | E | Audit B | Audit C | Ověřeno B | Ověřeno C |
|---|---|---:|---:|---:|---|---|---|---|
| [00 · Preambule (reconciliation)](chapter_00.md) | 1–260 | 5 | 0 | ? | — | — | — | — |
| [01 · Hlavní vize a rozsah produktu](chapter_01.md) | 261–325 | 5 | 93 | 88 | 88/88 (100,0 %) | 88/88 (100,0 %) | 1/88 (1,1 %) | 1/88 (1,1 %) |
| [02 · Viewer a Admin mód](chapter_02.md) | 326–411 | 6 | 218 | 195 | 195/195 (100,0 %) | 195/195 (100,0 %) | 10/195 (5,1 %) | 9/195 (4,6 %) |
| [03 · Run model](chapter_03.md) | 412–630 | 12 | 480 | 464 | 464/464 (100,0 %) | 464/464 (100,0 %) | 166/464 (35,8 %) | 129/464 (27,8 %) |
| [04 · Packages a jejich skládání (částečně)](chapter_04.md) | 631–888 | 13 | 368* | ? | 343* | 343* | — | — |
| [05 · Země, populace a generování talentu (částečně)](chapter_05.md) | 889–1024 | 6 | 150* | ? | 135* | 135* | — | — |
| [06 · Čas, sezony a aktuální bod historie (částečně)](chapter_06.md) | 1025–1257 | 13 | 266* | ? | 257* | 257* | 21* | 21* |
| [07 · Branch a checkpoint model](chapter_07.md) | 1258–1430 | 11 | 349 | 317 | 317/317 (100,0 %) | 317/317 (100,0 %) | 17/317 (5,4 %) | 13/317 (4,1 %) |
| [08 · Ukládání a ochrana neuložené práce](chapter_08.md) | 1431–1490 | 4 | 87 | 73 | 73/73 (100,0 %) | 73/73 (100,0 %) | 2/73 (2,7 %) | 2/73 (2,7 %) |
| [09 · Generování hráčů](chapter_09.md) | 1491–1703 | 11 | 542 | 484 | 484/484 (100,0 %) | 484/484 (100,0 %) | 1/484 (0,2 %) | 1/484 (0,2 %) |
| [10 · Hráčský profil a identita](chapter_10.md) | 1704–1840 | 5 | 273 | 240 | 240/240 (100,0 %) | 240/240 (100,0 %) | 6/240 (2,5 %) | 6/240 (2,5 %) |
| [11 · Schopnosti, potenciál, vývoj a hráčská AI](chapter_11.md) | 1841–2135 | 7 | 919 | 784 | 784/784 (100,0 %) | 784/784 (100,0 %) | 64/784 (8,2 %) | 64/784 (8,2 %) |
| [12 · Věk, stárnutí a retirement (částečně)](chapter_12.md) | 2136–2193 | 6 | 45* | ? | 41* | 41* | — | — |
| [13 · Turnaje, identity a kalendář (částečně)](chapter_13.md) | 2194–2552 | 15 | 251* | ? | 240* | 240* | — | — |
| [14 · Turnajové kategorie a sezonní pravidla (částečně)](chapter_14.md) | 2553–2656 | 8 | 77* | ? | 70* | 70* | — | — |
| [15 · Přihlášky, kvalifikace a losy (částečně)](chapter_15.md) | 2657–3134 | 20 | 336* | ? | 318* | 318* | — | — |
| [16 · Formát a výsledek zápasu (částečně)](chapter_16.md) | 3135–3279 | 10 | 130* | ? | 126* | 126* | — | — |
| [17 · Simulační model a rozsahy simulace (částečně)](chapter_17.md) | 3280–3631 | 16 | 315* | ? | 282* | 282* | — | — | — |
| [18 · Rankingy (částečně)](chapter_18.md) | 3632–3877 | 13 | 148* | ? | 134* | 134* | — | — |
| [19 · Prize money a finance (částečně)](chapter_19.md) | 3878–3952 | 3 | 65* | ? | 59* | 59* | — | — |
| [20 · Disciplína a doping (částečně)](chapter_20.md) | 3953–3982 | 3 | 20* | ? | 15* | 15* | — | — |
| [21 · Statistiky, H2H, historie a ocenění (částečně)](chapter_21.md) | 3983–4073 | 8 | 73* | ? | 65* | 65* | — | — |
| [22 · Predikce (částečně)](chapter_22.md) | 4074–4327 | 17 | 169* | ? | 147* | 147* | — | — |
| [23 · Viewer navigace a stránky (částečně)](chapter_23.md) | 4328–4492 | 10 | 106* | ? | 99* | 99* | — | — |
| [24 · Export, import a přenositelnost (částečně)](chapter_24.md) | 4493–4579 | 4 | 68* | ? | 64* | 64* | — | — |
| [25 · Audit, bezpečné mutace a validace (částečně)](chapter_25.md) | 4580–4755 | 9 | 148* | ? | 139* | 139* | — | — |
| [26 · Velké samostatné soutěže (částečně)](chapter_26.md) | 4756–4881 | 11 | 132* | ? | 118* | 118* | — | — |
| [27 · Design a UX (částečně)](chapter_27.md) | 4882–5255 | 26 | 288* | ? | 272* | 272* | — | — |
| [28 · Přehled nyní pevně rozhodnutých základů (411 souhrnných aliasů)](chapter_28.md) | 5256–5675 | 1 | 0 | ? | — | — | — | — |
| [29 · Prozatímní pracovní pravidla (88 aliasů)](chapter_29.md) | 5676–5770 | 1 | 0 | ? | — | — | — | — |
| [30 · Hlavní otevřené a odložené otázky (69 OQ, #2188)](chapter_30.md) | 5771–5867 | 7 | 12* | ? | 10* | 10* | — | — |
| [31 · Rozhodovací brána první pre-alpha verze (částečně)](chapter_31.md) | 5868–6434 | 62 | 19* | ? | 17* | 17* | — | — |
| [32 · Procentuální audit stavu specifikace (reconciliation)](chapter_32.md) | 6435–6589 | 7 | 0 | ? | — | — | — | — |
| [33 · Zásady pro další rozhodování (reconciliation)](chapter_33.md) | 6590–6610 | 1 | 0 | ? | — | — | — | — |
| [34 · Definice produktu jednou větou (reconciliation)](chapter_34.md) | 6611–6616 | 1 | 0 | ? | — | — | — | — |
| [35 · Ověřený stav implementace (21 IMP aliasů, všech 43 podsekcí)](chapter_35.md) | 6617–7263 | 44 | 0 | ? | — | — | — | — |
| [36 · AI-Assisted Development / Development Operating Model (reconciliation)](chapter_36.md) | 7264–7324 | 10 | 0 | ? | — | — | — | — |

\* §4: 368 ID, 344 účinných, 216/216 B/C posouzených v rozpracovaném vzorku. Součty osmi kompletně inventarizovaných kapitol neměníme. Další volné ID MA-04-0369.

\* §6: 266 ID, 257 účinných, 257 B / 257 C posouzených v rozpracovaném vzorku, 21/21 ověřených včetně převzatých výpočtů §3. Nepřičítat duplicitní pravidla do celku. Další volné ID MA-06-0267.

\* §13: 251 ID, 240 účinných (včetně stále rozhodnutých budoucích kontraktů mimo PA), 240 B / 240 C posouzených v rozpracovaném vzorku. Další volné ID MA-13-0252.

\* §14: 77 ID, 70 účinných, 70/70 B/C posouzených. Další volné ID MA-14-0078. §15.1–15.15: 336 ID, 318 účinných, 318 B / 318 C posouzených. Další volné ID MA-15-0337. Výřezy, nikoli celý denominator.

\* §16: 130 ID, 126 účinných, 126 B / 126 C posouzených. Další volné ID MA-16-0131.

\* §17.1–17.9: 315 ID, 282 účinných, 282 B / 282 C posouzených. Další volné ID MA-17-0316.

\* §18: 148 ID, 134 účinných, 134 B / 134 C posouzených. Další volné ID MA-18-0149.

\* §19: 61 ID, 55 účinných, 54 B / 54 C posouzených. Další volné ID MA-19-0062.

\* §20: 20 ID, 15 účinných, 13 B / 13 C posouzených. Další volné ID MA-20-0021.

\* §21: 73 ID, 65 účinných, 44 B / 44 C posouzených. Další volné ID MA-21-0074.
\* §12: 45 ID, 41 účinných, 34 B / 34 C posouzených; další volné MA-12-0046; native voluntary retirement, inactive, comeback gap.
\* §5: 150 ID, 135 účinných, 116 B / 116 C posouzených; další volné MA-05-0151; §5.1–5.5 pokryty výřezy, zbývající U a atomizace otevřené.
\* §22: 169 ID, 147 účinných (budoucí směry mimo PA), 44 B / 44 C posouzených; další volné MA-22-0170; §22.1–16 výřezy, zbývající U/atomizace otevřené.
\* §23: 106 ID, 99 účinných (převážně Viewer po PA), 60 B / 62 C posouzených; další volné MA-23-0107. Zvlášť povinný Admin PA Replay.
\* §24: 68 ID, 64 účinných, 59 B / 59 C posouzených; další volné MA-24-0069; §3 V34–47 důkazy neopakovány, stock archivy vs private L5 CLI.
\* §25: 148 ID, 139 účinných, 105 B / 108 C posouzených; další volné MA-25-0149; §25.1–6.1 + D09 pokryty výřezy, zbývající U a atomizace otevřené.
\* §26: 132 ID, 118 účinných, 118 B / 118 C posouzených; další volné MA-26-0133. Team WC a olympiáda mimo PA, viz [§26](chapter_26.md).

\* §27.17–20: 90 ID, 87 účinných, 75 B / 75 C posouzených; další volné MA-27-0091.

\* §27.21–25: +134 ID, celkem 224, 216 účinných, 180 B / 180 C posouzených. Další volné MA-27-0225.

\* §27.1–16: +64 ID, celkem 288, 272 účinných, 233 B / 233 C posouzených. Další volné MA-27-0289.

\* §31.41: 11 ID, 10 účinných, 5 B / 8 C posouzených; aliasy mimo denominator, další MA-31-0012.

\* §31 PAQ-001–045: mapováno 45/157 historických aliasů, bez přidávání duplicitních MA ID.

\* §31 PAQ-046–090: dalších 45 aliasů, celkem 90/157, bez nových MA.

\* §31 PAQ-091–135: dalších 45 aliasů, celkem 135/157, bez nových MA.

\* §31 PAQ-136–157: všech 157/157 historických aliasů, bez nových MA, §31.25–40 konsolidace zbývá.

\* §31.25–40: +8 ID, §31 celkem 19, 17 účinných, 12 B / 15 C posouzených včetně W30 P, další MA-31-0020; 157 PAQ aliases.

## První kapitola

93 položek, 5 otevřených. Audit B 88/88 (100,0 %), C 88/88 (100,0 %). Ověřeno B 1/88 (1,1 %), C 1/88 (1,1 %). Čtyři ze čtyř podkapitol jsou rozloženy na jednotlivé položky.

- §1.1 — 31 položek, 0 otevřených. Audit B 6/31 (19,4 %), C 16/31 (51,6 %). Ověřeno B 1/31 (3,2 %), C 1/31 (3,2 %).
- §1.2 — 23 položek, 5 otevřených. Audit B 2/18 (11,1 %), C 2/18 (11,1 %). Ověřeno B 0/18 (0,0 %), C 0/18 (0,0 %).
- §1.3 — 4 položek, 0 otevřených. Audit B 2/4 (50,0 %), C 2/4 (50,0 %). Ověřeno B 0/4 (0,0 %), C 0/4 (0,0 %).
- §1.4 — 35 položek, 0 otevřených. Audit B 0/35 (0,0 %), C 0/35 (0,0 %). Ověřeno B 0/35 (0,0 %), C 0/35 (0,0 %).

## Prioritní problémy

Podrobné důkazy a omezení jsou v [§1](chapter_01.md), [§2](chapter_02.md), [§3](chapter_03.md), [§7](chapter_07.md), [§8](chapter_08.md), [§9](chapter_09.md), [§10](chapter_10.md) a [§11](chapter_11.md). Pořadí vyjadřuje úsudek auditora.

1. P0 · FIND-01-001 · Úplný Replay po S2 překročil paměťovou mez. Nejdříve oddělit paměť obnovy a přehrání při zachování historie.
2. P1 · FIND-01-002 · V běžném katalogu Managed Admin chybí cesta k referenční sezoně. Ověřit volbu balíčku až po restart.
3. P1 · FIND-01-003 · Větev ze samostatného uloženého zápasu končí 409. Vymezit podporovaný druh revize před posouzením obecného pravidla §7.
4. P1 · FIND-07-001 · Některé Fork cesty vytvoří nové HEAD ID; přesný kontrakt totožnosti ověřit bez záměny za sportovní odchylku.
5. P1 · FIND-07-002 · L5 Restore nevede samostatný požadovaný checkpoint; ověřit retenci důkazu a export.
6. P1 · FIND-08-001 · Managed Tour Save bez potvrzovacího diffu.
7. P1 · FIND-08-002 · Obnova draftu před volbou obnovit/náhled/zahodit; neprokázáno přepsání Saved.
8. P1 · FIND-09-001 · Regenerace mění uzamčené pole stejného hráče, 99 → 60 na B i C.
9. P1 · FIND-09-002 · Omezení země u prázdného registru ztraceno, cíl se tiše přepíše; netýká se potvrzení pevné kvóty jako celku.
10. P1 · FIND-09-003 · Startovní a příchozí generace nemají shodnou cestu od věku 15.
11. P1 · FIND-09-004 · Nativní C cesta bez budoucího zdroje doplňování ročníků postrádá (statický nález; ověřit cíleně).
12. P1 · FIND-09-005 · Nový hráč mimo vstupní množinu turn-pro ve stejném týdnu; ověřit hranice a zdravotní lifecycle.
13. P1 · FIND-02-001 · Legacy B zveřejňuje interní OVR i atributy; C na testovaných cestách skrývá, další veřejné cesty neověřeny. · Potvrzuje též FIND-10-001.
14. P1 · FIND-10-002 · Neúplný hráčský profil přijat a použit v zápase; cíleně ověřit hranice validace.
15. P1 · FIND-10-003 · Historická Sporting Representation není doložena; C přijímá kód země bez reference v exhibici.
16. P1 · FIND-10-004 · Jmenovci identitně odkazují správně, klient je však nerozlišuje.
17. P1 · FIND-10-005 · Důkazní mezera atomického odmítnutí přestupu, ne prokázaná chyba.
18. P1 · FIND-03-001 · Shodná explicitní konfigurace se v HTTP náhledu označí jako zděděná; riziko chování při aktualizaci rodiče.
19. P1 · FIND-03-003 · Export/obnova zachovává identitu a nelze je zaměnit za samostatnou produktovou kopii.
20. P1 · FIND-11-001 · Odlišné dovednosti se ztrácí agregací do zápasové reprezentace; jde o technický kontrakt, ne kalibraci.
21. P1 · FIND-11-002 · Kalendářní růst se při dosažení potenciálu zastaví; průlomy a jejich frekvence jsou samostatná otázka.
22. P1 · FIND-11-003 · Koncové fyzické rezervy se do dalšího utkání nepřenášejí beze ztráty.
23. P1 · FIND-11-004 · Zdravotní účinky a dynamická psychika nejsou plně doloženy.
24. P1 · FIND-11-005 · Chybí sdílená kapacita a oba zdroje přípravy či důkaz zkušenosti z minulých střetů.
25. P2 · FIND-01-004 · Referenční skript končí u 49 sportovních sezon. Vyřešit před rozšířeným měřením 50 sezon.
26. P2 · FIND-07-003 · Admin/Viewer potřebuje jasný ukazatel skutečně publikované revize.
27. P2 · FIND-09-006 · Rozlišit vlastní změnu cíle a automatický zbytek pevného součtu.
28. P2 · FIND-09-007 · Test viditelnosti selhal před kontrolou soukromí; ani únik ani jeho vyloučení neprokázány.
29. P2 · FIND-09-008 · Odlišné konvence jmen pro úvodní a pozdější dávky.
30. P2 · FIND-02-002 · Přepínač Viewer/Admin ztrácí objekt a čas; cílový Viewer, mimo povinný přepínač první pre-alphy.
31. P2 · FIND-02-003 · Bezpečné čtení checkpointu není úplná navigace libovolného týdne.
32. P2 · FIND-02-004 · Zastaralá informace o datovaných ročnících ATP v rozcestníku; neznamená schválenou hratelnost.
33. P2 · FIND-10-006 · Časová platnost a režimy fyzických údajů nejsou úplné.
34. P2 · FIND-03-002 · Vnitřní mezní týdny v náhledu chybí.
35. P2 · FIND-03-004 · Rychlý přepínač nabízí sedm Runů přes limit pěti.
36. P2 · FIND-03-005 · Dlouhodobá škálovatelnost katalogu a otevření revize neprokázána.

### Nové nálezy §4

- P1 · FIND-04-001 · Náhled celého Setupu neodpovídá částečnému výběru (B/C reprodukováno).
- P1 · FIND-04-002 · Správa Player Package chybí (B/C staticky).
- P1 · FIND-04-003 · World authoring nevytváří novou verzi (B/C staticky).
- P1 · FIND-04-004 · Native C creation přijímá omezené kompletní dokumenty (staticky).

- P2 · FIND-04-005 · Základní FAX World má jen čtyři země (obsah, nikoli engine chyba).
- P1 · FIND-04-006 · Rename mění odvozené Category/Tournament ID (B/C reprodukováno).
- P1 · FIND-04-007 · ATP reference explicitně vylučuje Slamy; společný hratelný průchod nedoložen.

### Nové nálezy §6

- P1 · FIND-06-001 · Earth label 2000 import projde, Entry Timing jej odmítne (B/C reprodukováno).
- P1 · FIND-06-002 · B importuje neodpovídající datum; C explicitně opraví event, calendar projekce však stále nese source W/O (B/C reprodukováno).
- P1 · FIND-06-003 · W62+ má explicitní modelové hranice navzdory širšímu plánovacímu clocku (statické omezení, ne prohra sportovní simulace).

### Nové nálezy §13

- P1 · FIND-13-001 · Obecný Viewer kalendář ukáže Saved interní plán před announcementem, i Ranked bez bodové tabulky (B/C reprodukováno). Nativní C projekce má samostatnou notice kontrolu.
- P1 · FIND-13-002 · C FAX S2 fixture má částečnou Series/Plan identity; není obecná materializace ani číslování actual-first-rally.

### Nové nálezy §14–15

- P1 · FIND-14-001 · Pořadí dvou různých šablon téže kategorie mění počáteční body (B/C reprodukováno). S2 copy zůstane beze změny.
- P1/P2 · FIND-14-002 · Nižší Tour souhrnná sportovní autorita nedoložena; plná Elite tour není PA podmínka.
- P1 · FIND-15-001 · Odstranění starých přihlášek z výsledku priority může měnit čísla; jde o explicitní pravidlo a formát, ne cache fix.
- P1 · FIND-15-002 · Earth jednoletý season identifikátor ve vstupu dalších entry služeb (navazuje T06-1/T14-1).

## Úplná osnova M

### [Squash Engine / FAX Squash / MSA World Tour](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1)

- L3 · Kompletní průběžná specifikace a registr rozhodnutí
- L166 · Jak číst stav jednotlivých bodů
  - L197 · Dvě nezávislé osy: stav rozhodnutí a rozsah pravidla
  - L231 · Pravidlo přednosti

### [1. Hlavní vize a rozsah produktu](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L261)

- L263 · 1.1 Co má Squash Engine být
- L278 · 1.2 Současný sportovní rozsah
- L296 · 1.3 Produkt pro jednoho uživatele
- L302 · 1.4 Co nyní není součástí enginu

### [2. Viewer a Admin mód](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L326)

- L328 · 2.1 Dvě části jednoho produktu
- L339 · 2.2 Viewer mód
- L353 · 2.3 Admin mód
- L378 · 2.4 Kontextové přepínání Viewer ↔ Admin
- L394 · 2.5 Zobrazování skrytých informací

### [3. Run model](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L412)

- L414 · 3.1 Co je Run
- L431 · 3.2 Vlastní kalendář a rozsah Runu — rozhodnutí v82
- L447 · 3.3 Vytvoření a zahájení Runu
- L467 · 3.4 Počet Runů a názvy
- L477 · 3.5 Lokální a vestavěné Runy
  - L493 · Vestavěný Match Test Lab
- L505 · 3.6 Kopírování Runu
- L525 · 3.7 Archivace a odstranění Runu
- L535 · 3.8 Dokončený Run
- L553 · 3.9 Výchozí Run a globální přepínání
- L581 · 3.10 Konfigurace Runu a Official Run defaulty

### [4. Packages a jejich skládání](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L631)

- L635 · 4.1 Princip
- L649 · 4.2 Potvrzené typy, vestavěné a lokální balíčky
- L671 · 4.3 Obsah World Package
- L686 · 4.4 Official FAX World
- L701 · 4.5 Real World
- L707 · 4.6 Category Package
- L770 · 4.7 Series Package a Calendar Package
- L789 · 4.8 Měkké závislosti a neúplné skladby
- L816 · 4.9 Setup Package
- L834 · 4.10 Vytvoření balíčku z Runu
- L844 · 4.11 Identity, verze a bezpečné aktualizace Packages
- L879 · 4.12 ATP Earth a Grand Slamy — rozhodnutí v90 (26. 11. 2026)

### [5. Země, populace a generování talentu](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L889)

- L893 · 5.1 Populační historie
- L903 · 5.2 Změny populačních dat
- L911 · 5.3 Country Model V1: sampling a conversion
- L948 · 5.4 CSV/XLSX import zemí a populace
- L983 · 5.5 Zjednodušená geografie, cestování a časová pásma

### [6. Čas, sezony a aktuální bod historie](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1025)

- L1029 · 6.1 Časová identita
- L1044 · 6.2 Dokončený týden
- L1056 · 6.3 Viewer time machine
- L1073 · 6.4 Zobrazení současného časového bodu
- L1100 · 6.5 Week Transition
- L1132 · 6.6 Globální časová osa a Simulation Slots
- L1174 · 6.7 Vnitřní procesní okna weeku
- L1188 · 6.8 Season Transition
- L1226 · 6.9 Věk, dlouhodobý vývoj a jednotky pravidel — v82
- L1236 · 6.10 Prodloužení Runu, branche a cíle simulace — v82
- L1244 · 6.11 Balíčky a konfliktní kalendáře — v82
- L1250 · 6.12 Kompatibilita starých Runů a implementační hranice — v82

### [7. Branch a checkpoint model](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1258)

- L1260 · 7.1 Branch
- L1278 · 7.2 Viewer Branch
- L1290 · 7.3 Vytvoření branche
- L1310 · 7.4 Změna minulosti
- L1345 · 7.5 Archivace branche
- L1353 · 7.6 Více alternativních simulací
- L1371 · 7.7 Obnovitelné verze po uložení
- L1389 · 7.8 Compare States
- L1408 · 7.9 Mapa branchí a Historie Runu
- L1423 · 7.10 Bez slučování rozdílných simulovaných historií

### [8. Ukládání a ochrana neuložené práce](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1431)

- L1433 · 8.1 Ruční ukládání
- L1459 · 8.2 Varování při odchodu
- L1479 · 8.3 Undo potvrzených neuložených změn

### [9. Generování hráčů](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1491)

- L1495 · 9.1 Počáteční hráčský pool
- L1513 · 9.2 Pravidelný příchod nových hráčů
  - L1523 · Přechod mezi profesionály — rozhodnutí v87
- L1593 · 9.3 Ruční hráči, lock a regenerace
- L1617 · 9.4 Jednotné generování a podmínky — schválený pre-alpha kontrakt v77
- L1637 · 9.5 Budoucí profily — výslovná opt-in vrstva Adminu v77
- L1646 · 9.6 Doplňky jednotného generátoru — rozhodnutí v78
- L1661 · 9.7 Práce s celou dávkou a výběrem — rozhodnutí v79
- L1672 · 9.8 Počáteční svět ze stejných generací jako Run — rozhodnutí v83
- L1690 · 9.9 Přesné kvóty, odchylky a místní regenerace — rozhodnutí v84

### [10. Hráčský profil a identita](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1704)

- L1708 · 10.1 Identita
- L1742 · 10.2 Základní fyzické údaje
- L1772 · 10.3 Původ, Sporting Representation a zařazení do Tour
- L1833 · 10.4 Fotografie a média

### [11. Schopnosti, potenciál, vývoj a hráčská AI](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1841)

- L1847 · 11.1 Interní schopnosti a skutečný stav
- L1885 · 11.2 Potenciál
- L1922 · 11.3 OVR
- L1934 · 11.4 Vývoj během kariéry a historický stav
- L1977 · 11.5 Forma, Match Sharpness, únava, zdraví a rozhodnutí nastoupit
- L2094 · 11.6 Herní styl, gameplan, znalost soupeře a Match Preparation

### [12. Věk, stárnutí a retirement](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L2136)

- L2140 · 12.1 Stárnutí
- L2146 · 12.2 Automatický retirement
- L2154 · 12.3 Návrat z retirementu
- L2168 · 12.4 Inactive stav a dobrovolný retirement
- L2188 · 12.5 Bez hráčských licencí

### [13. Turnaje, identity a kalendář](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L2194)

- L2198 · 13.1 Trvalá identita turnaje
- L2240 · 13.2 Přerušení, návrat a zrušení
  - L2261 · Cancelled před zahájením
  - L2267 · Postponed
  - L2280 · Suspended
  - L2290 · Abandoned po zahájení
- L2306 · 13.3 Sezonní kalendář
  - L2371 · 13.3.1 Hromadná práce s Tournament Series
- L2385 · 13.4 Délka a fáze turnaje
- L2454 · 13.5 Kurty a venues
- L2458 · 13.6 Paralelní turnaje
- L2472 · 13.7 Prestiž turnaje
- L2488 · 13.8 Lifecycle Tournament Edition
- L2518 · 13.9 Veřejná znalost turnaje a announcement

### [14. Turnajové kategorie a sezonní pravidla](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L2553)

- L2557 · 14.1 Kategorie řízené balíčkem
- L2595 · 14.2 Současný oficiální testovací katalog tour a kategorií
  - L2599 · World Tour
  - L2610 · Elite Tour
  - L2619 · Challenger Tour
  - L2633 · Development Tour
- L2645 · 14.3 Rozsah detailní simulace tour

### [15. Přihlášky, kvalifikace a losy](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L2657)

- L2661 · 15.1 Entry systém
- L2760 · 15.2 Kapacita pavouku a počet nasazených
- L2800 · 15.3 Idealizované sloty a rozmístění hráčů
- L2831 · 15.4 BYE
- L2855 · 15.5 Q sloty v hlavním pavouku
- L2865 · 15.6 Pavoukové kvalifikace
- L2891 · 15.7 Skupinové kvalifikace
- L2911 · 15.8 Lucky loseři
- L2937 · 15.9 Odhlášení a náhrady – již rozhodnuté části
- L2961 · 15.10 Qualification/Main Draw Freeze a procesní okna
- L2996 · 15.11 Ruční úpravy a regenerace losu
- L3030 · 15.12 Simulate a Manual
- L3038 · 15.13 Konfigurace a označení hráčů
- L3064 · 15.14 Obecné skupiny a kombinace skupin s pavoukem
  - L3072 · Pravidla, formát zápasu a nasazení
  - L3082 · Pořadí a body do skupinové tabulky
  - L3105 · Odstoupení ze skupiny a W/O
  - L3113 · Postup do pavouku
- L3125 · 15.15 Rozhodnutá pravidla, férovost a sezonní verze

### [16. Formát a výsledek zápasu](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L3135)

- L3139 · 16.1 Výchozí formát
- L3147 · 16.2 Žádná remíza
- L3161 · 16.3 Nenormální výsledky
  - L3165 · RET – retirement po zahájení
  - L3175 · W/O – walkover před zahájením
  - L3191 · DQ – diskvalifikace
  - L3199 · ABN / No Contest
  - L3210 · Důvody a jejich zadávání
- L3229 · 16.4 Ukládaný detail

### [17. Simulační model a rozsahy simulace](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L3280)

- L3284 · 17.1 Rozsahy
- L3337 · 17.2 Simulace turnaje
- L3343 · 17.3 Potvrzení a průběh
- L3386 · 17.4 Determinismus
- L3398 · 17.5 Task Center a práce na pozadí
- L3430 · 17.6 Plánování Candidate Branches
- L3445 · 17.6.1 Automatická simulace a režim se zásahy (v71)
- L3457 · 17.6.2 Vysvětlení AI, realističnost a historie rozhodnutí (v71)
- L3467 · 17.7 Podrobnost a výkon simulace
- L3477 · 17.8 Základní kontrakt Match Enginu
  - L3485 · 17.8.1 Granularita a průběh rally
  - L3528 · 17.8.2 Podání a začátek rally
  - L3534 · 17.8.3 Terminální příčina a oficiální vyřešení
  - L3580 · 17.8.4 Zdravotní a časové události
- L3584 · 17.9 Match Reconstruction ručně zadaného výsledku

### [18. Rankingy](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L3632)

- L3636 · 18.1 MSA Official Ranking
- L3680 · 18.2 Platnost a počet výsledků
- L3724 · 18.3 Zobrazení hráčů
- L3740 · 18.4 Protected Ranking
  - L3746 · 18.4.1 Nárok a započítávání absence
  - L3760 · 18.4.2 Sezonní Protected Ranking Policy a PR Case
  - L3778 · 18.4.3 Hodnota PR
  - L3796 · 18.4.4 Použití PR
- L3835 · 18.5 Historie rankingu
  - L3843 · 18.5.1 Season Closing Ranking
- L3849 · 18.6 Official a Live Ranking
- L3864 · 18.7 Další rankingy

### [19. Prize money a finance](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L3878)

- L3882 · 19.1 Prize money
- L3920 · 19.2 Financial Level

### [20. Disciplína a doping](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L3953)

- L3957 · 20.1 Disciplinární případy
- L3975 · 20.2 Doping

### [21. Statistiky, H2H, historie a ocenění](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L3983)

- L3987 · 21.1 Automatické statistiky
- L3999 · 21.2 H2H
  - L4005 · 21.2.1 Rivality
- L4023 · 21.3 Rekordy
  - L4042 · 21.3.1 Výchozí rekordy a jejich pořadí — rozhodnutí v84
- L4054 · 21.4 Awards
- L4064 · 21.5 Osobní milníky a kariérní historie — rozhodnutí v85

### [22. Predikce](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L4074)

- L4078 · 22.1 Absolute a Viewer perspektiva
- L4089 · 22.2 Univerzální index odchylky a překvapivosti
- L4107 · 22.3 Nezávazný Forecast Engine
- L4123 · 22.4 Počet pokusů, přesnost, výkon a report
- L4147 · 22.5 Hypotetické scénáře a porovnání
- L4153 · 22.6 Forecast Markets, kurzy a historie pravděpodobností
- L4180 · 22.7 Future Locks a jejich použití
- L4195 · 22.8 Granularita a typy podmínek
- L4201 · 22.9 Proveditelnost, absolutní pravděpodobnost a síla vynucení
- L4217 · 22.10 Více locků, varování a konflikty
- L4232 · 22.11 Scenario Direction jako odlišný běžný směr
- L4242 · 22.12 Forecast seed, identita vzorku a přesné opakování
- L4257 · 22.13 Adaptivní Forecast Visualizer
- L4274 · 22.14 Filtry, podmíněné pohledy a Rare Event Accelerator
- L4294 · 22.15 Scenario Inspector, připnuté scénáře a převod na branch
- L4311 · 22.16 Vysvětlení scénáře a counterfactual analýza

### [23. Viewer navigace a stránky](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L4328)

- L4330 · 23.1 Globální vyhledávání
- L4351 · 23.2 Profily hráčů
- L4361 · 23.3 Juniorský / prospect profil
- L4406 · 23.4 MSA navbar
- L4429 · 23.5 Viewer jako prostředí více veřejných webů
- L4439 · 23.6 Historická MSA homepage
- L4453 · 23.7 Run switcher a výchozí kontext
- L4463 · 23.8 Osobní navigace
- L4481 · 23.9 Scores a Match Replay

### [24. Export, import a přenositelnost](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L4493)

- L4495 · 24.1 Úplný export Runu
- L4533 · 24.2 Import Runu
- L4556 · 24.3 Obecný princip přenositelnosti

### [25. Audit, bezpečné mutace a validace](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L4580)

- L4582 · 25.1 Audit
- L4610 · 25.2 Bezpečné změny
- L4629 · 25.3 Úložiště
- L4651 · 25.4 Automatická validita Runu
- L4671 · 25.5 Osobní Admin poznámky
- L4693 · 25.5.1 Hromadné editace, duplikace a šablony (v71)
- L4701 · 25.6 World Event Log a Notification Center
- L4747 · 25.6.1 Milníky ve sledování hráčů a zemí — rozhodnutí v85

### [26. Velké samostatné soutěže](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L4756)

- L4762 · 26.1 World Tour Finals
- L4786 · 26.2 Individual World Championship
- L4794 · 26.3 Team World Championship
  - L4802 · Rankingový snapshot, soupiska a sestava
  - L4818 · Mimořádné náhrady po roster locku
  - L4828 · Neúplná sestava a technické W/O
- L4848 · 26.4 Kontinentální mistrovství
- L4860 · 26.5 Národní mistrovství
- L4868 · 26.6 IFSL a ligový squash
- L4874 · 26.7 Olympijské hry

### [27. Design a UX](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L4882)

- L4897 · 27.1 Jazyk
- L4907 · 27.2 Jednotky a měny
- L4913 · 27.3 Vzhled a přístupnost
- L4923 · 27.4 Podporovaná zařízení
- L4929 · 27.5 Hromadný výběr v Adminu
- L4937 · 27.6 Globální horní lišta
- L4953 · 27.7 Rychlý Branch switcher
- L4959 · 27.8 Úplné přehledy Runů a branchí
- L4969 · 27.9 Admin sidebar
- L4997 · 27.10 Viewer navbar a veřejné weby
- L5005 · 27.11 Kontextové přepínání Viewer/Admin
- L5011 · 27.12 Globální kořen a hierarchie log
- L5030 · 27.13 Globální a Runový Admin scope
- L5039 · 27.14 Run Home
- L5049 · 27.15 Přehledové stránky kategorií a World
- L5066 · 27.16 Rankings & Analytics jako pracovní kategorie
- L5079 · 27.17 Schválený frontendový základ první pre-alpha (10. 10. 2026, v75)
- L5106 · 27.18 Runs a Packages — schválený frontendový tok (11. 10. 2026, v76)
- L5124 · 27.19 Players, generátor a World — schválený frontendový kontrakt v77
- L5143 · 27.20 Stránka generování — schválené rozložení v78
- L5148 · 27.21 Navazující Admin stránky — schválený frontendový kontrakt v79
- L5177 · 27.22 Rekordy zemí, historie branchí a rozhodovací pauzy — schválený kontrakt v80 (12. 10. 2026)
- L5204 · 27.23 Ovládání simulace, sledování a diagnostické podklady — schválený kontrakt v81 (14. 10. 2026)
- L5232 · 27.24 Rekordy, kombinovatelné filtry a Saved Views — rozhodnutí v84
- L5241 · 27.25 Kariérní a sezonní souhrny — rozhodnutí v85

### [28. Přehled nyní pevně rozhodnutých základů](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5256)

Bez samostatných podnadpisů.

### [29. Prozatímní pracovní pravidla](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5676)

Bez samostatných podnadpisů.

### [30. Hlavní otevřené a odložené otázky](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5771)

- L5779 · Runy, ukládání a branche
- L5790 · Packages, země a populace
- L5799 · Hráči
- L5811 · Turnaje a zápasy
- L5831 · Rankingy, historie a predikce
- L5842 · Technika a UX

### [31. Rozhodovací brána první pre-alpha verze](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5868)

- L5870 · 31.1 Účel a hranice
- L5882 · 31.2 Pravidlo uzavření
- L5892 · 31.3 Rozsah a definice hotové pre-alpha
- L5901 · 31.4 Datový model, identity a historická pravda
- L5911 · 31.5 Runy, ukládání, branche a návraty
- L5922 · 31.6 Packages, import, export a Setup
- L5933 · 31.7 Čas, Simulation Slots a přechody
- L5944 · 31.8 Hráčský pool, generování a identita
- L5954 · 31.9 Atributy, potenciál, forma, development a trénink
- L5966 · 31.10 Fatigue, stamina, mentální stav, zdraví a travel
- L5978 · 31.11 Rally-by-rally Match Engine
- L5992 · 31.12 Tournament model, kalendář a lifecycle
- L6004 · 31.13 Přihlášky, kvalifikace, los a náhrady
- L6019 · 31.14 Ranking, body, prize money a disciplína
- L6030 · 31.15 Match Reconstruction
- L6041 · 31.16 Hráčská AI a rozhodování
- L6052 · 31.17 Minimální Admin a Viewer UX
- L6063 · 31.18 Technická integrita, determinismus, testy a výkon
- L6074 · 31.19 Minimální FAX testovací šablona pro akceptační průchod
- L6087 · 31.20 Doplňkové průřezové mechanismy pre-alpha
- L6098 · 31.21 Pokrytí kapitol Masteru pre-alpha bránou
- L6117 · 31.22 Co tuto bránu vědomě neblokuje
- L6123 · 31.23 Dodatečně objevené pre-alpha otázky ve verzích 49–52
- L6133 · 31.24 Souhrn rozhodovací brány
- L6153 · 31.25 Konsolidace rozhodnutí z 29.–30. 9. 2026 (v69)
  - L6157 · Turnaje, skupiny a los
  - L6165 · Globální Test Lab a automatizované ověřování
  - L6173 · Runy, zálohy, agenti a kompatibilita
  - L6181 · Rozhraní, Replay a vydávání verzí
- L6192 · 31.26 Konsolidace navazujících rozhodnutí do 2. 10. 2026 (v70)
  - L6196 · FAX šablona, pool a sezonní rozsah
  - L6204 · Lab, přenos scénářů a reálné Runy
  - L6210 · Country data, očekávání a kalibrace
  - L6218 · Další potvrzené hranice
- L6224 · 31.27 Konsolidace produktového bloku po v70 (2. 10. 2026)
- L6244 · 31.28 Úplná konsolidace rozhodnutí po v71 (2. 10. 2026, v72)
  - L6248 · AI, náhrady a PR
  - L6256 · Zdraví, start a kariéra
  - L6264 · Globální Test Lab
  - L6272 · Zadaný svět a vědomé odklady
  - L6280 · Akceptace a statusová evidence
- L6288 · 31.29 Konsolidace schváleného bloku po v72 (3. 10. 2026, v73)
  - L6292 · Uzávěrka a odhlášení
  - L6296 · Protected Ranking
  - L6306 · RWC, import a živý zápas
  - L6314 · Sjednocení a hranice evidence
- L6320 · 31.30 Frontendová konsolidace v75 (10. 10. 2026)
- L6326 · 31.31 Frontendová konsolidace v76 (11. 10. 2026)
- L6331 · 31.32 Konsolidace schváleného bloku v77 (11. 10. 2026)
- L6338 · 31.33 Konsolidace schváleného bloku v78 (11. 10. 2026)
- L6345 · 31.34 Konsolidace schváleného bloku v79 (11. 10. 2026)
- L6352 · 31.35 Konsolidace schváleného bloku v80 (12. 10. 2026)
- L6359 · 31.36 Konsolidace schváleného bloku v81 (14. 10. 2026)
- L6367 · 31.37 Konsolidace kalendáře a rozsahu v82 (15. 10. 2026)
- L6375 · 31.38 Příprava a připravenost Runu — rozhodnutí v83 (16. 10. 2026)
- L6389 · 31.39 Konsolidace rozhodnutí v84 (17. 10. 2026)
- L6397 · 31.40 Konsolidace rozhodnutí v85 (17. 10. 2026)
- L6407 · 31.41 Rozsah první hratelné pre-alphy — rozhodnutí v89 a upřesnění ATP ve v90
  - L6411 · Hratelné průchody
  - L6417 · Rozsah rozhraní a práce s daty
  - L6430 · Výkon a velikost testů

### [32. Procentuální audit stavu specifikace](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6435)

- L6437 · 32.1 Metodika
- L6496 · 32.2 Odhad podle oblastí
- L6513 · 32.3 Historický stav zmapovaného rozsahu (v65)
- L6532 · 32.4 Poctivější odhad celého budoucího enginu
- L6553 · 32.5 Co tvoří známou část dosud neprojednaných témat
- L6570 · 32.6 Odhad počtu zbývajících rozhodovacích otázek

### [33. Zásady pro další rozhodování](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6590)

Bez samostatných podnadpisů.

### [34. Definice produktu jednou větou](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6611)

Bez samostatných podnadpisů.

### [35. Ověřený stav implementace](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6617)

- L6619 · 35.1 Význam a autorita registru
- L6632 · 35.2 IMP-001 – kanonický prázdný kořen Runu
- L6651 · 35.3 IMP-002 – počáteční Saved Revision a čistý Working Draft
- L6669 · 35.4 IMP-003 – běžná branch z libovolné Saved Revision
- L6689 · 35.5 IMP-004 – první skutečný Working Draft → Save cyklus
- L6708 · 35.6 IMP-005 – validovaná read-only Saved Revision History
- L6725 · 35.7 IMP-006 – bezpečné obnovení Saved Revision a první Admin historie
- L6745 · 35.8 IMP-007 – validovaná read-only Saved Revision recovery activity
- L6761 · 35.9 IMP-008 – Effective Match Format Snapshot
- L6772 · 35.10 IMP-009 – neměnný Match Input Snapshot
- L6782 · 35.11 IMP-010 – autoritativní Rally Log a uložený Replay
- L6794 · 35.12 IMP-011 – autoritativní časová osa zápasu
- L6807 · 35.13 IMP-012 – dynamická fyzická stamina a její historie
- L6818 · 35.14 IMP-013 – kauzální vliv stamina na výkon rally
- L6830 · 35.15 IMP-014 – individuální úsilí a asymetrický workload
- L6842 · 35.16 IMP-015 – jeden kauzální skrytý průběh rally
- L6855 · 35.17 IMP-016 – Active Gameplan V1
- L6870 · 35.18 IMP-017 – Rally Rules Resolver V1, Yes Let a objektivní přerušení
- L6890 · 35.19 Současná schémata a historická kompatibilita
- L6913 · 35.20 Mapa hotového základu a zbývajících pre-alpha mezer
- L6934 · 35.21 Stav ověření a technický dluh po PR #686
- L6948 · 35.22 Historická hranice v63 a pokračovací režim
- L6962 · 35.23 IMP-018 – oprava bodových stages a turnajová integrace
- L6973 · 35.24 IMP-019 – čistý výpočet Official Rankingu V1
- L6991 · 35.25 IMP-020 – reprodukovatelný audit 3 000 zápasů
- L7018 · 35.26 IMP-021 – diagnostika tempa a zakončení V2
- L7035 · 35.27 Aktuální pre-alpha priorita a doporučené navázání
- L7054 · 35.28 Auditní uzávěrka v64 a GitHub handoff
- L7066 · 35.29 Synchronizovaný stav po #720
- L7083 · 35.30 Audit driftu a ověření v65
- L7092 · 35.31 Cesta k pre-alpha a první navazující řez
- L7100 · 35.32 Checkpoint v70 — audit po PR #1093
- L7110 · 35.33 Frontendový checkpoint v76 — audit po PR #1358 (11. 10. 2026)
- L7125 · 35.34 Frontendový audit v77 — PR #1360–1365 (11. 10. 2026)
- L7136 · 35.35 Frontendový checkpoint v78 — PR #1367–1374 (11. 10. 2026)
- L7152 · 35.36 Frontendový checkpoint v79 — PR #1376–1383 (11. 10. 2026)
- L7170 · 35.37 Integrační a frontendový audit v80 — po #1414 (12. 10. 2026)
- L7193 · 35.38 Integrační audit v81 — po #1453 (14. 10. 2026)
- L7207 · 35.39 Integrační audit v82 — po #1488 (15. 10. 2026)
- L7219 · 35.40 Integrační audit v83 — po #1506 (16. 10. 2026)
- L7230 · 35.41 Integrační audit v84 — po #1519 (17. 10. 2026)
- L7241 · 35.42 Integrační audit a opravy v85 — po #1525 (17. 10. 2026)
- L7253 · 35.43 Kontrola Claude kandidátů a předání v87 — 12. 11. 2026

### [36. AI-Assisted Development / Development Operating Model](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L7264)

- L7268 · 36.1 Role a autorita
- L7276 · 36.2 Jednoduchá trvalá paměť
- L7282 · 36.3 Výběr práce a autonomní rozhodování
- L7288 · 36.4 Codex zadání, Definition of Done a review
- L7296 · 36.5 Integrační checkpointy
- L7300 · 36.6 Nástroje a předání
- L7307 · 36.7 ChatGPT a volitelné předání Codexu (14. 10. 2026)
- L7314 · 36.8 Úsporná práce a pokračování při vyčerpání kreditů (15. 10. 2026)
- L7320 · 36.9 Sjednocené ChatGPT a konsolidace práce (15. 12. 2026)

## Odlišné nadpisy v oddělených návrzích

Doplňují frontu pro další čtení. Nezvyšují počet nadpisů M. Úprava textu existujícího oddílu nezakládá nový nadpis. Změny §31.41 jsou proto v registru zdrojů.

### [#2256](https://github.com/Jasmetk0/squash-tour-beta/pull/2256) · [samostatná verze](https://github.com/Jasmetk0/squash-tour-beta/blob/a0f19c7eec16f34934017f5c7bae97e42838821e/SQUASH_ENGINE_MASTER_VISION.md)

- L4758 · H2 · 25.6.2 Odložená konfigurace a připomínání — rozhodnutí vlastníka 16. 12. 2026
- L7338 · H2 · 36.10 Hlavní koordinátor a rozdělení práce (16. 12. 2026)
- L7346 · H2 · 36.10.1 Přímý Gen II a historická kompatibilita (16. 12. 2026)

### [#2188](https://github.com/Jasmetk0/squash-tour-beta/pull/2188) · [samostatná verze](https://github.com/Jasmetk0/squash-tour-beta/blob/3760fee5a58dfe9b8bbc901b832a58e9e542a53d/SQUASH_ENGINE_MASTER_VISION.md)

- L5869 · H2 · 30.1 Nové otevřené směry vlastníka — 14. 12. 2026 (v91)
- L5873 · H3 · 30.1.1 Runový Squash Level — popularita a velikost squashového ekosystému
- L5887 · H3 · 30.1.2 Extrémně atypické Runy — univerzálnost a odolnost enginu
- L5897 · H4 · Doporučený rozsah pro pre-alpha — návrh ChatGPT k pozdějšímu projednání
- L5909 · H3 · 30.1.3 Squash Engine Archive — pracovní metodika
- L5913 · H3 · 30.1.4 Nastavitelné využití výkonu zařízení — výpočetní profily
- L5924 · H4 · Doporučený minimální rozsah pro pre-alpha — návrh ChatGPT k pozdějšímu projednání
- L5935 · H3 · 30.1.5 Multi-Season Planning & Simulation Readiness — plánování více sezon

V #2188 chybí proti M §36.9. Opuštění platného rozhodnutí z toho nevyplývá.

§4 residual 17:05 CET: 13 neadresovaných lokátorů jsou vysvětlené alias/hlavičky; 24 U přehodnoceno na obou pinech, nyní 240/240 assessed z 344 effective; atomizace a překryvy stále otevřené.

§4 další residual: R4H/X/V 81 U assessed B/C, nyní 321/344 (v neúplném vzorku). §14 sdílený evidence reuse 18 U, 47/70 assessed.

§4 residual R4S: 22 U assessed (343/344 each, D03 explicit remaining U). §13 5 U reuse (130 B/149 C). Cross-chapter semantic overlap still open; not full denominator.

**§30/31 final:** §30 10/10 E; §31 17/17 E posouzeno na obou pinech, V0 nových. D03 jako jediný skutečně chybějící evidence U/U. Detailní statusy a hranice viz [residual queue](residual_queue.md).
