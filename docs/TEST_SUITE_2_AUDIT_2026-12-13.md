# Test Suite 2.0

## Výchozí stav · 13. prosince 2026

Audit používá přesný commit `423242eaa1f41991f7365f48de759251e5da34aa` z větve `buuk`, Python 3.11.16 a uzamčené závislosti Fast CI. Pytest prošel celou kolekcí bez spuštění testů. Vedle ní audit prošel Python AST a doslovné odkazy na testovací moduly v GitHub Actions. [Běh auditu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49099224459) · [Inventář](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49099224459/artifacts/16670580373) · [Reprodukovatelný skript](https://github.com/Jasmetk0/squash-tour-beta/blob/3cb378fd2d69e2a2b3cd614b36ccb8a52df37798/tools/test_suite_two_inventory.py)

| Metrika | Hodnota |
| --- | ---: |
| Sesbírané případy na `buuk` | 7 762 |
| Soubory `test_*.py` v `tests/` | 798 |
| Staticky nalezené funkce `test_*` | 5 003 |
| Případy v `pr_critical` | 5 098 z 7 762, tedy 65,7 % |
| Moduly ve výběru `pr_critical` | 565 |
| Moduly se zvláštním historickým časovým odhadem | 51 z 565, tedy 9,0 % |
| Sběr celé sady na jednom runneru | 32,13 s |
| Workflow soubory | 52 |
| Testovací moduly s doslovným odkazem z více workflow | 17 |

Případy po oblastech tvoří application 2 700, domain 1 609, API 1 413, infrastructure 1 123, tools 902 a ostatní 15. Z 7 762 případů má 3 454 značku `parametrize`. Číslo 7 763 je ze staršího běhu integračního PR #2145. Tabulka používá checkout `buuk` a vlastní souborový výběr `tests/**/test_*.py`.

Příloha `cases.tsv` obsahuje každý node ID, soubor, značky a fixture closure. Další přílohy uvádějí statické shody, přeskočené funkce, definice fixtures, rozpis shardů a odkazy z workflow. Doslovný soupis workflow nepokrývá dynamické názvy, výběr přes značky a implicitní adresáře. Použitá kolekce byla omezená verzemi závislostí a Linuxem.

## Měření z CI

Na starší revizi #2145 vybralo pět shardů 935, 921, 944, 1 354 a 944 případů. Každý sbíral plnou sadu znovu za 24–33 s. Mezi dokončením kolekce a automatickým zrušením starého běhu uplynulo přibližně 21–25 minut podle shardu. Log do té doby zaznamenal 874 dokončených případů z 5 098. Jde o výřez z přerušeného běhu. Z procent dokončených případů nelze odvodit celkový čas ani pořadí všech pomalých testů. [Starý Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49096005397)

| Největší pozorované intervaly mezi výsledky případů | Čas | Zdroj |
| --- | ---: | --- |
| Uzavření osmi výsledků z podepsané historie, W80 | 472 s | [shard 0](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49096005397/job/151023798013) |
| Stejný kontrakt pro W52 | 439 s | [shard 0](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49096005397/job/151023798013) |
| Dva Earth balíčky a Runy s 1 000 hráči, Save, restart a fork | 413 s | [shard 2](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49096005397/job/151023798010) |
| Bodovaný vyřazovací turnaj pro osm hráčů, W80 a W52 | 307 s a 278 s | [shard 3](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49096005397/job/151023798018) |
| Vyřazovací turnaj pro osm hráčů s obnovou, W52 a W80 | 244 s a 217 s | [shard 4](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49096005397/job/151023798046) |
| Adopce populace ATP Earth, 1 000 hráčů | 197 s | [shard 4](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49096005397/job/151023798046) |

Intervaly z logu zahrnují případný setup a teardown. Starší explicitní `--durations` z 6. a 7. prosince ukazuje přípravu `test_v2_run_has_identical_logical_history_and_responses` za 224 s a 155 s. V těchto dvou historických bězích se samostatně vykázal čas volání testu FIFA Earth s forkem 887 s a 735 s. Je to výchozí vzorek pro výběr kandidátů k měření. Jde o joby `146058675235` a `146377302314`, které používá i [plánovač shardů](https://github.com/Jasmetk0/squash-tour-beta/blob/423242eaa1f41991f7365f48de759251e5da34aa/tools/run_pr_critical_shard.py#L12).

Plánovač odhaduje pro každý ze současných pěti shardů 3 159 s. Rovnost odhadů je výsledek balancování podle evidovaných modulů. U ostatních používá počet případů jako náhradu času. Pro posouzení skutečného vyvážení potřebujeme per-test a per-module data z dokončených běhů.

## Duplicity, zastaralé scénáře a opakovaná příprava

- **Shodné tělo ve zdrojovém kódu.** Při porovnání AST těla, podpisu a dekorátorů s vynechaným jménem funkce a docstringem vznikly dvě skupiny se sedmi funkcemi. Ruční kontrola všech čtyř souborů Admin Branch potvrdila, že jejich `_setup` volá různé endpointy pro round, tournament, week a full season. Zachovat pokrytí všech variant a případně sdílet parametrizovanou kostru. Syntaktická shoda sama o sobě neospravedlňuje odstranění případu ani úsporu běhu.
- **Překryv workflow.** `test_calendar_global_slot_contracts.py` má odkazy ze sedmi workflow. Soubory pro nativní canonical knockout a orchestrace full simulation jsou uvedené ve třech. Ověřit stejné parametry, OS, prostředí a kontrolované chování. Opakování shodné kombinace v jednom GitHub eventu je kandidát na jednu sdílenou kontrolu.
- **Opakovaná příprava.** Statický soupis našel 830 přímých volání `ApiServer`, 161 `save_tour`, 76 `setup` a 63 `copy_database` v tělech testů. Jde o místa v kódu. Skutečné počty a cenu zjišťovat časováním. První párový pokus se nabízí u Saved v2 a u přípravy populace či nativního losu. Vhodný vstup je neměnná ověřená revize s čerstvou SQLite kopií pro každý případ. Testy přípravy, autentizace vstupu, poškození uložených dat nebo rollbacku musí původní přípravu dál procházet.
- **Zastaralost.** Kolekce našla pět případů se značkou `skipif`. Ruční revizi začít důvodem podmínky, vlastníkem a dohledáním stále podporovaného volajícího. Z tohoto měření neplyne žádný schválený kandidát k odstranění. Staré Saved formáty a Gen I návrat pořád vyžadují své regrese.

## Pořadí práce po integraci Gen II

| Krok | Změna | Jak ověřit |
| --- | --- | --- |
| 1. Měření | Uložit per-case XML/JSON s časy setup, call a teardown, časem fronty, kolekcí, runnerem, commitem a počtem případů. Sečíst runner-minuty a změřit čas do první chyby. | Srovnat shodný typ změny a více doběhnutých měření. Sledovat medián, p95 a nejpomalejší modul. |
| 2. Rychlá předběžná kontrola | Jeden krátký běh pro importy, cílený determinismus, validační příkazy a malý reálný Gen II průchod s migrací, Preview, Execute, Save a restartem. Využít výsledek k brzkému selhání stejného commitu. | Ověřit na známých regresích, že kontrola selže na nesprávném zápisu nebo porušeném kontraktu. |
| 3. Sharding podle času | Experimentálně sestavit manifest vybraných node ID jednou. Spouštět moduly z manifestu a měřené váhy pravidelně obnovovat. Bez historie ponechat konzervativní odhad. Samostatně plánovat scénáře s dlouhými úlohami, vysokou RAM a Chromium. | Součet a sjednocení node ID musí přesně odpovídat referenční sadě. Shardy musí mít nulový vzájemný překryv. Měřit skutečný wall time a náklady, protože více runnerů nemusí znamenat rychlejší výsledek. |
| 4. Výběr podle změny | Udržet společný regresní základ a přidávat kontrakty podle dotčených komponent. Pro úložiště, RNG, sdílené modely, závislosti, CI a neurčenou oblast použít širší výběr. Zahrnout odstraněné a přejmenované cesty. | Nejprve jen vypisovat návrh výběru vedle dnešního CI a porovnat jej s výsledky širšího běhu. Zapnout zúžení až s doloženou konzervativní volbou. |
| 5. Gen II a drahé varianty | Převádět přenositelné kontrakty nezávisle na projektu testů pro FAX a ATP. Uživatelský režim, původní úložiště, import a rollback zůstávají pokryté v Gen I. Zachovat širší časové varianty mimo krátkou zpětnou vazbu. | Se stejným vstupem porovnat obě implementace, včetně výsledku, checkpointu, restartu a odmítání neplatných potvrzení. |
| 6. Úklid | Teprve podle evidence sdílet setup, parametrizovat duplikovanou kostru a případně vyřadit osiřelé případy. | Předem zaznamenat přesun všech unikátních tvrzení do náhradního testu. Před odstraněním nechat projít širší sadu a regresní negativní scénáře. |

Současný `tests/conftest.py` filtruje podle změněných testovacích souborů. Pokud změněné soubory neobsahují vybraný `pr_critical` případ, nechá celý kritický výběr. Pokud ho obsahují, může výběr zúžit na změněné soubory i při současné změně produkčního kódu. Při zavedení nového výběru proto vždy spojit změněné testy s dotčenými produkčními kontrakty. [Současný filtr](https://github.com/Jasmetk0/squash-tour-beta/blob/423242eaa1f41991f7365f48de759251e5da34aa/tests/conftest.py#L89) · [Plánovač shardů](https://github.com/Jasmetk0/squash-tour-beta/blob/423242eaa1f41991f7365f48de759251e5da34aa/tools/run_pr_critical_shard.py)

Jako první migrační vzorek použít malé `test_calendar_global_slots.py` scénáře pro Next Slot a společné nativní API příkazy. Pak prověřit `test_native_one_edition_operator_journey.py`, `test_native_two_editions_restart.py` a souběh mezi dvěma sezonami. Kontrakty, které ověřují vlastní formát Gen I, jeho konkrétní Save fast path nebo přípravu balíčku, ponechat v příslušném engine. Rozsah bezpečných operací Gen II dokládá [integrační PR #2145](https://github.com/Jasmetk0/squash-tour-beta/pull/2145).

Audit neprovádí změny testů, značek ani běžících kontrol #2145. Návrh úspor nepoužívá slib zrychlení, dokud nejsou k dispozici párová měření.
