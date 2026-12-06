# Sezonní kalendáře — výzkumné datové soubory

První pilot 2026-12-06. Obsahuje pouze metadata skutečného historického tenisu; žádné zápasy, skóre, runtime ani produkční importní autorita.

## Zdrojová a licenční brána

- ATP [Terms and Conditions](https://www.atptour.com/en/terms-and-conditions): indexovaný text výslovně zakazuje systematické získávání obsahu k tvorbě databáze bez předchozího písemného souhlasu. Přímé otevření stránky se nezdařilo. ATP archiv není schváleným zdrojem dávkového přebírání. Neobcházet omezení přes API, cache, proxy ani alternativní rozhraní. Případné individuální referenční ověření nenahrazuje souhlas s kompilací databáze.
- Wikimedia [Developer App Guidelines](https://foundation.wikimedia.org/wiki/Legal:Wikimedia_Developer_App_Guidelines/en) a [Terms of Use](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use/cs): adaptované údaje z Wikipedie ukládat samostatně s přiznáním autorství, odkazem na konkrétní revizi, popisem úprav a CC BY-SA 4.0. Ověřit podmínky každého dalšího zdroje, nezahrnovat cizí obrázky nebo zvlášť licencovaný obsah.
- Jeff Sackmann / Tennis Abstract: [licence v dochovaném README](https://github.com/azhou5849/tennis-atp-sackmann-data/blob/master/README.md?plain=1) CC BY-NC-SA 4.0. Žádné převzetí dat v pilotu, protože komerční využitelnost a kompatibilita nejsou vyjasněny. Zrcadlo není doklad nového oprávnění.
- CC BY-SA soubory jsou oddělené od ostatního repozitáře, s licenčním blokem v každém adaptovaném sezonním souboru; [licence](https://creativecommons.org/licenses/by-sa/4.0/). Není to rozhodnutí o licenci enginu ani schválení jeho budoucí distribuce. Před produkčním použitím musí být samostatně posouzena licence a původ dat.

## První pilot

[1990.json](1990.json): všech 71 řádků německého ročního sekundárního přehledu, vybrané kontroly anglickou verzí. Oba zdroje mají shodný hlášený počet, ale jejich společný původ nevylučuje chyby. Zaznamenány konflikty v názvech/místech a dobové územní označení Ljubljany. Nepřevzaty výsledky a jména hráčů. Soubor úplný pouze vzhledem k dané sekundární tabulce.

- `reported_main_draw_start` je retrospektivně uváděný začátek bez kvalifikace; není původní plán ani doložené datum skutečného prvního zápasu. `planned_start`, `planned_end`, `actual_start`, `actual_end` zůstávají null.
- `reported_singles_draw_size` a `reported_doubles_draw_size` jsou hlášené velikosti, nikoli nezávisle potvrzené nominální kapacity. `nominal_singles_main_draw` zůstává null.
- `record_key` je lokální klíč zdrojové revize, nikoli ATP ID, trvalá identita série nebo produkční identifikátor; `source_id` a `series_id` nevyplňovat odhadem. `calendar_status: held` je odvozeno z přítomnosti výsledku v sekundárním přehledu.
- Agregace `checks` jsou deterministické součty řádků, nikoli nezávislé historické kontrolní součty. `by_country_or_territory` zahrnuje území a historická označení, ne počet suverénních států.
- Nezjištěné údaje null; chybějící H neznamená neexistenci hospitality. Finanční částka není automaticky bodová kategorie.

## Podmínka rozšíření

Další piloty 2009, 2019, 2020, 2023, 2026: nejprve ověřit dostupný roční sekundární seznam, licenci, revizi, úplnost měsíců, skutečný rok a alespoň první/střední/poslední položku. Pro plánované/zrušené edice používat pouze doložený plán nebo oznámení s odpovídajícím oprávněním k převzetí. Nelze označit nepřítomnost výsledku za zrušení. U různých definic ročního počtu uchovávat oba kontrolní součty. Validovat počet řádků, lokální klíče, kolize data/místa (zvlášť vyhodnotit skutečné souběžné edice), rozsahy dat, měny, povinné zdrojové odkazy a stav neznámých hodnot.

Pilot: 1/37 sezonních souborů, 71 sekundárně doložených řádků, 0 sezon s úplným nezávisle ověřeným plánem. Další krok: 2009, poté další reformní/pandemické piloty.
