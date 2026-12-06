# Challenger research — pracovní vstup

Rozsah 1990–2026 (37 sezon), kontext od 1978. Pouze historický tenis. Master v90 §4.12 vylučuje Challenger z aktuální ATP Earth skladby a §31.41 řeší stávající akceptaci; tato rešerše nemění rozhodnutí, runtime, balíčky ani importní autoritu. Navazuje na PR #1919 a jeho modulární metodiku, ale devět bran se na zjednodušené Challenger kalendáře neuplatňuje.

## Obsah a pokrytí

- [history.md](history.md): první časová osa, reformy a hierarchie; rozpracováno.
- [sources.md](sources.md): první zdrojová inventura s omezeními přístupu.
- [rules/categories-1990-2008.md](rules/categories-1990-2008.md): audit 19 sezon, normativní třídy 2006/2007, dobový plán 2004 a sekundární mezery; rozpracováno. Vlastní zdrojové klíče CH-E01–07.
- [rules/categories-2009-2018.md](rules/categories-2009-2018.md): audit 10 sezon, finanční třídy a minima, bodové skupiny 2017/2018, kontrolní součty a mezery; rozpracováno. Vlastní zdrojové klíče CH-M01–15.
- [rules/categories-2019-2026.md](rules/categories-2019-2026.md): audit 8 sezon, normativní finanční tabulky, reformy losů, pandemické dodatky, změny kalendářových verzí a kontrolní součty; rozpracováno. Zdrojové klíče CH-N01–21.
- [rules/ranking-2019-2026.md](rules/ranking-2019-2026.md): dobové bodové tabulky 8 sezon, Q bonus, retroaktivita 2021, COVID ranking a otevřené výjimky. Zdrojové klíče CH-P01–17; rozpracováno.
- [rules/ranking-2009-2018.md](rules/ranking-2009-2018.md): audit 10 sezon, finanční a H varianty, dobové bodové tabulky, rozpor 2009 a Finals; rozpracováno. Zdrojové klíče CH-B01–13.
- [rules/ranking-1990-2008.md](rules/ranking-1990-2008.md): audit 19 sezon, historické bonusy, přechod Best14/18 a dobové texty 2006/2007; rozpracováno. Zdrojové klíče CH-A01–12.
- [rules/entries-2019-2026.md](rules/entries-2019-2026.md): dobové vstupní kvóty všech 8 sezon, Play-Up, ITF rezervy, Accelerator, WC/SE/LL a termíny, rozpracováno. Zdrojové klíče CH-U01–14.
- [rules/entries-2009-2018.md](rules/entries-2009-2018.md): audit 10 sezon, 5 dobových normativních tabulek MD/Q, 5 vizuálně ověřených kvalifikačních losů, Play-Up, termíny, WC/SE/LL a nasazení; rozpracováno. Zdrojové klíče CH-V01–14.
- [rules/entries-1990-2008.md](rules/entries-1990-2008.md): audit 19 sezon, normativní kvóty 2006/07, dobové cutoffy 1993, čtyři vizuální Q losy včetně 2007, historické LL/WC/SE a výjimky; rozpracováno. Zdrojové klíče CH-Z01–11.
- [rules/draws.md](rules/draws.md): syntéza MD/Q struktur 1990–2026, seed/bye, formáty singles/doubles, experiment no-let 2013, 2019 a 2026 doplňkové předpisy; rozpracováno. Zdrojové klíče CH-D01–15.
- [rules/finance.md](rules/finance.md): finanční distribuce 2016, 2019, 2022, kontrolní příklad 2026, historické poplatky, hospitality a výjimky; rozpracováno. Zdrojové klíče CH-FIN01–13.
- [special/finals.md](special/finals.md): všech 5 odehraných Finals 2011–2015, Race, výběr hráčů, skupinové tie-breaky, body a odměny, oznámené neuskutečnění 2016; rozpracováno. Zdrojové klíče CH-T01–12.
- [seasons/README.md](seasons/README.md): zdrojová a licenční brána, sémantika a validační postup.
- [seasons/1990.json](seasons/1990.json): první licencovaný sekundární pilot, 71/71 řádků vůči konkrétnímu ročnímu přehledu; ATP ID, skutečné hrací dny a původní plán zatím N.
- [seasons/2009.json](seasons/2009.json): 162 řádků sekundární tabulky, otevřený rozpor 162/163, 24 křížově kontrolovaných formátů. 
- [seasons/2019.json](seasons/2019.json): 158 řádků, dva primární losy, rozdíl CH80/90 a měnová kontrola. 
- [seasons/2020.json](seasons/2020.json): 57 odehraných, 2 přerušené a 46 hlášených zrušených termínů; 7 přesunů zaznamenáno u odehraných řádků. 
- [seasons/2023.json](seasons/2023.json): 196 řádků, shoda kategorií s EN souhrnem, pět doložených nominálních CH175 kapacit. 
- [seasons/2026.json](seasons/2026.json): neuzavřený snapshot 6.12.2026, 276 řádků, 263 aktivních kalendářových položek, odlišnosti kategorií. 
- [seasons/2021.json](seasons/2021.json): 147 odehraných a 2 zrušené termíny; shoda všech kategorií s EN souhrnem.
- [seasons/2022.json](seasons/2022.json): 183 held a 1 interrupted, dvě doložené australské finanční/losovací výjimky. 
- [seasons/2024.json](seasons/2024.json): 207 odehraných a 3 zrušené termíny, rozpor CH75/100.
- [seasons/2025.json](seasons/2025.json): 217 odehraných řádků a 4 zrušené termíny, rozpor ročního součtu 216/217. 
- [seasons/2017.json](seasons/2017.json): 155 řádků, dobový ATP součet, oprava fondu Biella.
- [seasons/2018.json](seasons/2018.json): 159 řádků, dobový ATP součet, oprava povrchu Mallorca. Celkem 12/37 sezonních souborů, 2046 řádků (1959 held, 4 interrupted, 67 cancelled, 10 scheduled, 6 unknown), 0/37 úplných nezávisle ověřených plánů. Žádné tvrzení o celkovém počtu turnajů 1990–2026.

## Evidenční pravidla

Přejímat nominální plán, oddělit skutečnost. Doloženo, odvozeno (s výpočtem), neověřeno, rozpor (obě tvrzení a zdroje); u zdroje navíc způsob přístupu. U předpisu evidovat verzi, publikaci, účinnost, rozsah působnosti, náhradu/dodatky a stranu/paragraf. Nevytvářet implicitní dědění do jiné sezony. Neznámé = null, nikoli 0. Měny v originále. Nezapisovat názvy dnešních bodových kategorií jako dobové finanční třídy.

## Návrh získávání kalendářů (první sekundární pilot proveden)

1. Pro každou sezonu nejprve získat veřejně dostupný dobový plán ATP, pokud existuje, a samostatný roční Results Archive s filtrem ch. Preferovat autorizované exporty nebo zveřejněné roční dokumenty. Ověřit podmínky užití, licence, povolenou frekvenci a možnost uchování/redistribuce. Pokud přístup není dovolen, použít ruční kontrolu nebo vyžádat oprávnění; neobcházet omezení.
2. Pilot 1990, 2009, 2019, 2020, 2023, 2026 pokryje stará data, reformy, pandemii a současnost. Zkontrolovat filtr podle skutečného obsahu (nikoli pouze query parametru), stránkování, limit, skutečný rok a alespoň první/střední/poslední položku. Archiv výsledků není plán: chybějící zrušené položky doplnit z oznámení a kalendářových revizí, nikoli z absence výsledku.
3. Dávkově extrahovat pouze metadata edic z povoleného zdroje, bez ukládání zápasů. Evidence zdrojových řádků, času získání, verze a případně hash pouze ze získaných bajtů. Z ročních přehledů ověřit kontrolní počty podle roku, regionu a kategorie; zachovat různé definice (plánované/odehrané, Finals započtené/nezapočtené).
4. Zachovat zdrojový ID a historický název; používat klíč zdroj + ID + sezona + rozlišovač edice jen v případě doložené kolize. Chybějící ID neodvozovat z pouhého města. Rozlišit opakované týdny v témže městě, přesunutou edici, změnu názvu a skutečně jinou licenci. Nejisté mapování evidovat explicitně, neslučovat automaticky.
5. Ověřit duplicity na klíči edice, souběžné termíny, rozumný rozsah dat, měnu, chybějící identitu a rozdíly v nezávislých součtech. Kalendářové počty dle kategorie/geografie agregovat deterministicky včetně unknown bucket. Historické státní označení zachovat odděleně od analytického regionu, nevnucovat dnešní hranice.
6. Cross-check z licenčně přípustných sekundárních ročních dat: jen metadata turnajů a kontrolní součty, žádný export výsledků zápasů do tohoto registru. Dataset odvozený ze zápasů nemůže prokázat nominální kapacitu ani zrušené plánované edice.

### Navržený minimální formát (ne produkční schema)

Sezonní objekt: season, scope, coverage (not_started/partial/complete_relative_to_source), expected_counts (zdroj + definice + stav), actual_row_count, source_refs, unresolved, editions. Edice: source_id, source_id_namespace, series_id (null pokud nedoloženo), edition_discriminator (pokud nutný), historical_name, season, planned_start, planned_end, actual_start/actual_end (jen pokud doloženo), calendar_status (scheduled/held/interrupted/cancelled/postponed/unknown), city, country_historical, surface, indoor_outdoor, category_as_published, financial_class_as_published, prize_money_amount, prize_money_currency, hospitality, nominal_singles_main_draw, evidence (pole tvrzení → zdroj, stav, poznámka). Výsledkový archiv nesmí sám vyplnit planned_start; alternativně ukládat archive_date s jasně označenou sémantikou. Všechna datumová pole místní civilní datum. Agregace neznámých hodnot transparentní.

První audit kategorií pokrývá všech 37 sezon, nikoli kompletní historická pravidla. Rankingový audit pokrývá 37/37 sezon, z toho 16 má alespoň dílčí dobovou ATP tabulku. Zbylých 21 má pouze sekundární rekonstrukci bodových tabulek. Prvotní vstupní audit pokrývá 37/37 sezon, z toho 15 má dobovou normativní tabulku MD/Q; dalších 8 má dobový kvalifikační los, ne ověřenou normu, a 14 jen dílčí či sekundární evidenci bez ověřené normy nebo obrazového Q losu. První syntéza losovacích a zápasových formátů hotová, s historickými mezerami. První průřez financí/hospitality hotový (nikoli každoroční normativní audit). První audit Finals 5/5 odehraných edic hotový s otevřenými otázkami. První sekundární pilot 1990 založen a strukturálně ověřen. ATP systematický sběr bez souhlasu nepoužívat; CC BY-SA metadata odděleně s atribucí. Druhý pilot 2009 založen s otevřeným rozporem kontrolních součtů. Třetí pilot 2019 založen. Čtvrtý pilot 2020 rozlišuje rozehrané a zrušené edice. Pátý pilot 2023 potvrzuje součty všech pěti kategorií. Šestý pilot 2026 založen, sezona ještě neuzavřená. Pilotní fáze 6/6 dokončena na úrovni sekundárních inventur, nikoli úplných plánů. Sezony 2021/2022 přidány. Sezony 2024/2025 přidány; moderní blok 2019–2026 má 8/8 sekundárních inventur (2026 neuzavřená). Sezony 2017/2018 přidány; roční počty potvrzeny ATP. Další krok: 2015/2016, potom zbývající sezony podle seasons/README.md; průběžně doplnit zjištěné mezery kategorií 1990–2026.

Stávající research.py/CI chrání původní ATP/GS registr; nové soubory zde nemají jeho validovaný formát. Zelené CI neprokazuje jejich historickou správnost ani úplnost. Neměnit centrální validátor bez samostatného rozhodnutí.
